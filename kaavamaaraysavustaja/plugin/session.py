"""The session of a panel (ADR-0029, part R1): one conversion project and what goes with it.

A panel (the dock *Tekstimuunnos* and the panels *Teemaprojekti* and *Kaavan kokoaminen*)
owns one session. The session holds the project, the previous project
(language model answers are reused on re-runs), the decisions, the drafts of the Muokkaa form,
the policy choices, the running ``QgsTask``s, the status line and notices, and the display of
unsaved changes. Sessions are independent of each other: there is no module-level state, and a
QGIS window may have several sessions at once.

The question and edit part (``plugin/review_panel.py``) gets everything from the session. What
only the owning panel can do (show the question and edit part, run the conversion again, the
language model choice, the plan settings, the export folder) the session asks from its *host*
(``SessionHost``). All conversion logic stays in ``core`` (ADR-0017).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from qgis.core import Qgis, QgsApplication
from qgis.PyQt.QtWidgets import QLabel, QMessageBox, QProgressBar, QPushButton, QSizePolicy, QWidget

from kaavamaaraysavustaja.core import editor, workflow
from kaavamaaraysavustaja.core.model import ConversionProject
from kaavamaaraysavustaja.core.recovery import UNSAVED
from kaavamaaraysavustaja.plugin.tasks import FunctionTask
from kaavamaaraysavustaja.plugin.widgets import wrapped as _wrapped


class SessionHost:
    """What the owning panel provides to its session. The defaults suit a panel without the
    text conversion: no language model and no plan settings."""

    def show_review(self) -> None:
        """Show the question and edit part (in the dock the tab *2 Ehdotus*)."""

    def show_page(self, page: QWidget) -> None:
        """Show a page of the panel (in the dock its tab)."""

    def rerun(self) -> None:
        """*Aja uudelleen ratkaisuin*: the project converted again with the decisions."""

    def provider(self) -> str:
        """The language model chosen for the session (``"ei"`` = rule-based only)."""
        return "ei"

    def run_model(self, project: ConversionProject, provider: str, only: list[str] | None) -> None:
        """*Pyydä kielimallin ehdotus* for the groups ``only``."""

    def plan_settings(self):
        """The settings of the plan from spatial data (``core.plan.PlanSettings``) or None."""
        return None

    def changed(self) -> None:
        """A change of the project to save (decisions, letter codes, versions, policies; T-28 H6)."""

    def busy(self, on: bool) -> None:
        """A task started (True) or all tasks ended (False): the panel's own buttons."""

    def project_shown(self, project: ConversionProject) -> None:
        """A new project was set (e.g. the file name suggestion of the export)."""

    def policy_changed(self, policy_id: str, value) -> None:
        """A policy choice changed in the session (e.g. a question card switched it)."""

    def export_folder(self) -> str:
        """The folder suggested for exports."""
        return ""

    def remember_export_folder(self, folder: str) -> None:
        """A folder chosen for an export, to suggest next time."""

    def ask_save_on_close(self) -> bool:
        """QGIS is closing: the panel asks about its unsaved changes. Returns whether to close."""
        return True


POLICY_SETTINGS = "kaavamaaraysavustaja/linjaukset/"  # the Asetukset window (ADR-0031)


def stored_policy_defaults() -> dict[str, str]:
    """The user's choices in the Asetukset window (QGIS settings; ids and values only)."""
    from qgis.core import QgsSettings

    settings = QgsSettings()
    settings.beginGroup(POLICY_SETTINGS.rstrip("/"))
    try:
        return {key: str(settings.value(key)) for key in settings.childKeys() if settings.value(key)}
    finally:
        settings.endGroup()


def store_policy_defaults(options: list[workflow.PolicyOption], defaults: dict[str, str]) -> None:
    """Only choices that differ from the recommendation are stored; the others are removed, so a
    later change of a recommendation reaches the user."""
    from qgis.core import QgsSettings

    settings = QgsSettings()
    for option in options:
        value = defaults.get(option.id)
        if option.changeable and value is not None and value != option.default:
            settings.setValue(POLICY_SETTINGS + option.id, value)
        else:
            settings.remove(POLICY_SETTINGS + option.id)


LLM_SETTINGS = "kaavamaaraysavustaja/telakka/"  # the same keys as before 0.21.0


class LlmSettings:
    """The language model of Tekstimuunnos, chosen in the window Asetukset… (ADR-0034). The
    plugin owns one and gives it to the dock. The provider is never stored: it is *Ei kielimallia*
    after every start and *Resetoi lomake*, so a paid run does not surprise (T-28 feedback)."""

    def __init__(self):
        self.load()

    def load(self) -> None:
        from qgis.core import QgsSettings

        s = QgsSettings()
        s.remove(LLM_SETTINGS + "kielimalli")  # saved by 0.7.2 and earlier
        self.provider = workflow.NO_LLM
        self.budget = float(s.value(LLM_SETTINGS + "budjetti", 2.0))
        self.show_content = s.value(LLM_SETTINGS + "nayta_sisalto", "false") in (True, "true")

    def store(self) -> None:
        from qgis.core import QgsSettings

        s = QgsSettings()
        s.setValue(LLM_SETTINGS + "budjetti", self.budget)
        s.setValue(LLM_SETTINGS + "nayta_sisalto", "true" if self.show_content else "false")


class _StatusLabel(QLabel):
    """The status line: wrapped, and a long path (no place to wrap) does not widen the narrow
    panel; the whole text is in the tip."""

    def __init__(self):
        super().__init__()
        self.setWordWrap(True)
        policy = self.sizePolicy()
        policy.setHorizontalPolicy(QSizePolicy.Policy.Ignored)
        self.setSizePolicy(policy)

    def setText(self, text: str) -> None:  # noqa: N802 (Qt API name)
        super().setText(text)
        self.setToolTip(text)
        if self.parentWidget() is not None:  # in a panel an empty line takes no space (ADR-0036)
            self.setVisible(bool(text))


class PanelSession:
    """The state of one panel. ``owner`` is the panel widget: the parent of dialogs and the
    window whose title shows unsaved changes (``title`` and ``UNSAVED``)."""

    def __init__(
        self,
        owner: QWidget,
        iface=None,
        *,
        title: str,
        host: SessionHost | None = None,
        unsaved_text: str = "",
        unsaved_tip: str = "",
    ):
        self.owner = owner
        self.iface = iface
        self.title = title
        self.host = host or SessionHost()
        self.review = None  # the question and edit part (plugin/review_panel.py) when there is one
        self.kb = None
        self.glossary = None
        self.policy_opts: list[workflow.PolicyOption] = []
        self._policies: dict[str, str | None] = {}  # policy id -> the chosen option
        self.default_policies: dict[str, str] = {}  # the Asetukset window's choices (ADR-0031)
        self.project: ConversionProject | None = None
        self.previous: ConversionProject | None = None  # model answers reused on re-runs
        self.decisions: list = []
        self.drafts: dict = {}  # unit id -> the group being edited on the Muokkaa tab (ADR-0022)
        self.tasks: list[FunctionTask] = []
        self.run_synchronously = False  # tests: run tasks in the calling thread
        self.last_notice = ""
        # The status line: progress, Keskeytä, the latest message and unsaved changes. The
        # panel places the widgets in its layout.
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.cancel_button = QPushButton("Keskeytä")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel)
        self.status = _StatusLabel()
        self.unsaved = _wrapped(unsaved_text)
        self.unsaved.setToolTip(unsaved_tip)
        self.unsaved.setVisible(False)
        self.task_row: QWidget | None = None  # a panel's row shown only while a task runs (ADR-0036)

    # -- the knowledge base and the policies --------------------------------------------------

    def use_knowledge(self, kb) -> None:
        """The knowledge base, its policy options with their default choices and the glossary."""
        self.kb = kb
        self.policy_opts = workflow.policy_options(kb)
        self.glossary = workflow.glossary(kb)
        # The defaults of the Asetukset window, shared by every panel (ADR-0031).
        self.default_policies = workflow.policy_defaults(self.policy_opts, stored_policy_defaults())
        self._policies = dict(self.default_policies)

    def policy_value(self, policy_id: str):
        return self._policies.get(policy_id)

    def policy_choices(self) -> dict[str, str | None]:
        return dict(self._policies)

    def reset_policies(self) -> None:
        """A new conversion: the defaults of the Asetukset window (ADR-0031)."""
        for policy_id, value in self.default_policies.items():
            self.set_policy(policy_id, value)

    def apply_policy_defaults(self, defaults: dict[str, str], changed: list[str], to_open: bool) -> bool:
        """New defaults from the Asetukset window. A session without a conversion takes them;
        an open conversion only when ``to_open`` (K-3 b). Returns whether the open conversion's
        choices changed (the caller runs it again)."""
        self.default_policies = dict(defaults)
        open_work = self.project is not None or self.previous is not None
        if open_work and not to_open:
            return False
        before = dict(self._policies)
        for policy_id in changed:
            self.set_policy(policy_id, defaults[policy_id])
        return open_work and before != self._policies

    def set_policy(self, policy_id: str, value) -> None:
        """The chosen option of a policy; the host shows it (e.g. the dock's policy choices)."""
        if self._policies.get(policy_id) == value and policy_id in self._policies:
            return
        self._policies[policy_id] = value
        self.host.policy_changed(policy_id, value)

    def choose_policy(self, policy_id: str, value) -> bool:
        """A choice from elsewhere (an imported settings file): only a changeable policy and
        one of its options. Returns whether it was taken."""
        option = next((o for o in self.policy_opts if o.id == policy_id), None)
        if option is None or not option.changeable or value not in option.options:
            return False
        self.set_policy(policy_id, value)
        return True

    def overrides(self) -> dict[str, str]:
        """The choices that differ from the recommended ones (``workflow.policy_overrides``)."""
        return workflow.policy_overrides(self.policy_opts, dict(self._policies))

    def restore_policies(self, project: ConversionProject) -> None:
        """The policy choices of an opened project (changeable policies only)."""
        options = {o.id: o for o in self.policy_opts if o.changeable}
        for choice in project.policy_choices:
            option = options.get(choice.id)
            if option is None:
                continue
            value = choice.option if choice.option in option.options else (option.options or [None])[0]
            self.set_policy(choice.id, value)

    # -- the project ------------------------------------------------------------------------

    def is_plan(self) -> bool:
        """The project is a plan from spatial data."""
        return self.project is not None and self.project.plan is not None

    def versions(self) -> list:
        """The user's versions (ADR-0022): of the shown conversion, or of an opened project."""
        source = self.project or self.previous
        return list(source.versions) if source is not None else []

    def provider(self) -> str:
        """The language model of the session (``"ei"`` = none)."""
        return self.host.provider()

    def run_settings(self) -> workflow.RunSettings:
        return workflow.RunSettings(provider=self.provider() or "ei", plan=self.is_plan())

    def set_project(self, project: ConversionProject) -> None:
        """A new result: the question and edit part shows it, and the host shows that part."""
        self.project = project
        if self.review is not None:
            self.review.project_changed()
        self.host.project_shown(project)
        self.show_review()

    def carry_drafts(self, project: ConversionProject) -> str:
        """Before :meth:`set_project` of a new conversion: the unsaved changes of the tab Muokkaa
        follow their groups (ADR-0037). The notice to show after it ("" = nothing to tell)."""
        carried = editor.carry_drafts(self.project, project, self.drafts)
        self.drafts = carried.drafts
        return carried.notice

    def refresh_units(self) -> None:
        """The list of the question and edit part again (e.g. after the project was removed)."""
        if self.review is not None:
            self.review.refresh_units()

    def refresh_counts(self, note: str = "") -> None:
        if self.review is not None:
            self.review.update_counts(note)

    def select_unit(self, unit_id: str) -> None:
        """The group ``unit_id`` selected in the question and edit part (if listed)."""
        if self.review is not None:
            self.review.select_unit(unit_id)

    def show_review(self) -> None:
        self.host.show_review()

    def show_questions(self) -> None:
        """The question and edit part with the questions in sight (its tab Ehdotus)."""
        self.host.show_review()
        if self.review is not None:
            self.review.show_questions()

    def show_page(self, page: QWidget) -> None:
        self.host.show_page(page)

    def rerun(self) -> None:
        self.host.rerun()

    def run_model(self, project: ConversionProject, provider: str, only: list[str] | None = None) -> None:
        self.host.run_model(project, provider, only)

    def plan_settings(self):
        return self.host.plan_settings()

    def changed(self) -> None:
        self.host.changed()

    def export_folder(self) -> str:
        return self.host.export_folder()

    def remember_export_folder(self, folder: str) -> None:
        self.host.remember_export_folder(folder)

    def ask_save_on_close(self) -> bool:
        return self.host.ask_save_on_close()

    # -- tasks (QgsTask) --------------------------------------------------------------------

    def start_task(
        self,
        description: str,
        function,
        on_done: Callable[[FunctionTask], None],
        *,
        row: bool = True,
        can_cancel: bool = True,
    ) -> None:
        """``row`` False: the panel shows the progress in its own place."""
        task = FunctionTask(description, function, lambda t: self._task_done(t, on_done))
        task.message.connect(self.status.setText)
        task.progressChanged.connect(lambda value: self.progress.setValue(int(value)))
        self.tasks.append(task)
        self.progress.setValue(0)
        self.progress.setVisible(True)
        self.cancel_button.setEnabled(can_cancel)
        if self.task_row is not None and row:
            self.task_row.setVisible(True)
        self.host.busy(True)
        if self.review is not None:
            self.review.set_busy(True)
        self.status.setText(description + " …")
        if self.run_synchronously:
            ok = task.run()
            task.finished(ok)
        else:
            QgsApplication.taskManager().addTask(task)

    def _task_done(self, task: FunctionTask, on_done) -> None:
        if task in self.tasks:
            self.tasks.remove(task)
        if not self.tasks:
            self.progress.setVisible(False)
            self.cancel_button.setEnabled(False)
            if self.task_row is not None:
                self.task_row.setVisible(False)
            self.host.busy(False)
            if self.review is not None:
                self.review.set_busy(False)
        on_done(task)
        if self.review is not None:
            self.review.task_finished(task)

    def cancel(self) -> None:
        for task in list(self.tasks):
            task.cancel()
        self.status.setText(
            "Keskeytetään: käsittelyssä oleva kutsu valmistuu, loput jäävät sääntöpohjaisiksi."
        )

    # -- notices and the status line ----------------------------------------------------------

    def notify(self, text: str, warning: bool = False, details: str = "") -> None:
        if self.iface is not None:
            level = Qgis.MessageLevel.Warning if warning else Qgis.MessageLevel.Info
            self.iface.messageBar().pushMessage("Kaavamääräysavustaja", text, level=level, duration=8)
            if details:
                QgsApplication.messageLog().logMessage(
                    details, "Kaavamääräysavustaja", Qgis.MessageLevel.Warning
                )
        else:
            self.status.setText(text)
        self.last_notice = text

    def done(self, text: str, folder: Path | None = None) -> None:
        """A finished task (saved, handed over, exported, validated): in QGIS's message bar, where
        it is seen, and on the status line (ADR-0030, 3.7). ``folder``: a button *Avaa kansio*."""
        self.status.setText(text)
        self.last_notice = text
        if self.iface is None:
            return
        bar = self.iface.messageBar()
        if folder is None or not hasattr(bar, "createMessage"):  # the smoke tests' bar: text only
            bar.pushMessage("Kaavamääräysavustaja", text, level=Qgis.MessageLevel.Success, duration=6)
            return
        from qgis.PyQt.QtCore import QUrl
        from qgis.PyQt.QtGui import QDesktopServices
        from qgis.PyQt.QtWidgets import QPushButton

        message = bar.createMessage("Kaavamääräysavustaja", text)
        button = QPushButton("Avaa kansio")
        button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
        message.layout().addWidget(button)
        bar.pushWidget(message, Qgis.MessageLevel.Success, 10)

    def inform(self, text: str, button: str = "", action=None) -> None:
        """Something the user should see (e.g. the assembler's feedback when a project is opened):
        the message bar with an optional button, and the status line."""
        self.status.setText(text)
        self.last_notice = text
        if self.iface is None:
            return
        bar = self.iface.messageBar()
        if not button or action is None or not hasattr(bar, "createMessage"):
            bar.pushMessage("Kaavamääräysavustaja", text, level=Qgis.MessageLevel.Info, duration=12)
            return
        from qgis.PyQt.QtWidgets import QPushButton

        message = bar.createMessage("Kaavamääräysavustaja", text)
        widget = QPushButton(button)
        widget.clicked.connect(action)
        message.layout().addWidget(widget)
        bar.pushWidget(message, Qgis.MessageLevel.Info, 15)

    def show_unsaved(self, on: bool) -> None:
        """ "• tallentamattomia muutoksia" in the panel's title and, where the panel has the row,
        under the status (T-28 H6)."""
        self.owner.setWindowTitle(f"{self.title} {UNSAVED}" if on else self.title)
        if self.unsaved.parentWidget() is not None:
            self.unsaved.setVisible(on)

    def confirm_overwrite(self, paths: list[Path]) -> bool:
        names = "\n".join(f"• {p.name}" for p in paths)
        answer = QMessageBox.question(
            self.owner,
            "Korvataanko tiedostot?",
            f"Kansiossa on jo nämä tiedostot:\n{names}\n\nKorvataanko ne? Ei peruu viennin.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes
