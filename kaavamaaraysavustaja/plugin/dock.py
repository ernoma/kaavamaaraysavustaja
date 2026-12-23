"""The dock of the testable version (vaihe 3a, ADR-0016, ADR-0017; feedback round 1 in 0.3.1).

Tabs: 1 Syöte (input, mode, plan level, summary of the policy choices), 2 Ehdotus
(the question and edit part, ``plugin/review_panel.py``: units with status icons, the proposal,
the group edited like Arho's regulation group form and saved as the user's
version, the interpretation questions) and 3 Vienti (project, report, Ryhti JSON, optional Arho
YAML, optional proposal for the approved conversions, optional Syke validation; existing files
are kept unless overwriting is chosen), and the views *Arhon
kaavakohdepohjat* and *Tekniset tiedot* (the Ryhti JSON). A plan from spatial data
is made in the panels Teemaprojekti and Kaavan kokoaminen (ADR-0029; until 0.13.1 the dock's
view *Kaava aineistosta*): a plan project opened here goes to its own panel.

The dock owns one session (``plugin/session.py``, ADR-0029 part R1): the project, decisions,
drafts, policy choices, tasks and the status line. The tab 2 Ehdotus uses the session, not the
dock. All conversion logic is in ``core/workflow.py``; this
module only builds widgets and runs the work in ``QgsTask``s (``plugin/tasks.py``). The dock
works without ``iface`` (tests).
"""

from __future__ import annotations

import copy
from pathlib import Path

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QFontDatabase
from qgis.PyQt.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja.core import editor, panels, workflow
from kaavamaaraysavustaja.core.model import ConversionProject
from kaavamaaraysavustaja.core.recovery import UNSAVED
from kaavamaaraysavustaja.plugin.review_panel import ReviewPanel, _CheckRow, _e, _narrow, _wrapped
from kaavamaaraysavustaja.plugin.session import LlmSettings, PanelSession, SessionHost
from kaavamaaraysavustaja.plugin.tasks import FunctionTask
from kaavamaaraysavustaja.plugin.widgets import DimBrowser

SETTINGS = "kaavamaaraysavustaja/telakka/"
WORK_FOLDER = "telakka"  # the folder of Avaa… and Tallenna nimellä… (plugin/file_dialog.py)
TITLE = "Kaavamääräysavustaja: tekstimuunnos"  # the panel Tekstimuunnos (ADR-0031)
MODES = [(value, text) for value, text in workflow.MODE_TEXT.items()]
LEVELS = [("yleiskaava", "Yleiskaava"), ("asemakaava", "Asemakaava"), ("maakuntakaava", "Maakuntakaava")]
INPUT_KINDS = [
    ("yksi", "Yksi määräys: otsikko ja teksti erikseen"),
    ("selite", "Liitetty teksti: otsikko ja kirjaintunnus tekstissä (yksi tai useampi merkintä)"),
]
EXPORT_LABELS = {
    "projekti": "Muunnosprojekti",
    "markdown": "Muunnosraportti (Markdown)",
    "html": "Muunnosraportti (HTML)",
    "ryhti": "Ryhti-JSON",
    "arho": "Arho-kirjasto",
    "hyvaksyttavat": "Ehdotus hyväksytyiksi muunnoksiksi",
}
SINGLE_HELP = (
    "Kirjoita otsikko ja halutessasi kirjaintunnus omiin kenttiinsä ja määräysteksti alle. "
    "Tyhjä rivi erottaa kappaleet."
)
LEGEND_HELP = (
    "Liitä teksti, jossa merkinnän otsikko on omalla rivillään ISOIN KIRJAIMIN ja kirjaintunnus "
    "otsikon alussa; määräysteksti seuraa otsikkoa. Sopii yhdelle tai usealle merkinnälle: otsikko ja "
    "tunnus luetaan tekstistä, joten niille ei ole omia kenttiä. Yleismääräykset kirjoitetaan otsikon "
    "YLEISMÄÄRÄYKSET alle."
)
SINGLE_PLACEHOLDER = (
    "Kirjoita tai liitä määräyksen teksti. Voimassa olevan määräyksen teksti siirtyy merkki merkiltä; "
    "uuden määräyksen tekstiä ei muuteta."
)
POLICY_TIP = (
    "Linjaukset ovat tulkintaperiaatteita, esimerkiksi säilytetäänkö lähteen kirjaintunnus. Ne ja kielimalli "
    "valitaan lisäosan ikkunassa Asetukset…. Linjausten valinnat ovat oletuksia kaikille paneeleille. Avatun muunnoksen omat "
    "valinnat säilyvät; kysymyskortista voi vaihtaa linjauksen tälle muunnokselle."
)
PLAN_OBJECTS_TEXT = (
    "Tekstimuunnos tekee kaavamääräysryhmät. Kaavamerkinnät muunnetaan paikkatietoaineistosta paneelissa "
    "Teemaprojekti."
)
REVIEW_TAB = 1  # the tab 2 Ehdotus
TEMPLATES_TAB = 3  # the tab Arhon kaavakohdepohjat
JSON_TAB = 4  # the tab Tekniset tiedot (Ryhti JSON, ADR-0034)
JSON_INTRO = (
    "Ryhti-JSON on tekninen tiedostomuoto. Et tarvitse sitä muunnoksessa, mutta siitä voi olla apua "
    "esimerkiksi keskustelussa kokoajan (pääkäyttäjän) kanssa."
)


class _DockHost(SessionHost):
    """What the dock provides to its session (``plugin/session.py``)."""

    def __init__(self, dock: AvustajaDock):
        self.dock = dock

    def show_review(self) -> None:
        self.dock.tabs.setCurrentIndex(REVIEW_TAB)

    def show_page(self, page: QWidget) -> None:
        self.dock.tabs.setCurrentWidget(page)

    def rerun(self) -> None:
        self.dock.rerun_current()

    def provider(self) -> str:
        return self.dock.llm.provider

    def run_model(self, project: ConversionProject, provider: str, only: list[str] | None) -> None:
        self.dock.run_model(project, provider, only=only)

    def busy(self, on: bool) -> None:
        self.dock.set_busy(on)

    def project_shown(self, project: ConversionProject) -> None:
        self.dock.suggest_stem(project)

    def policy_changed(self, policy_id: str, value) -> None:
        self.dock.show_policy(policy_id, value)

    def export_folder(self) -> str:
        return self.dock.export_dir.text()

    def remember_export_folder(self, folder: str) -> None:
        self.dock.export_dir.setText(folder)
        self.dock._save_settings()

    def ask_save_on_close(self) -> bool:
        return self.dock.ask_save_on_close()


class AvustajaDock(QDockWidget):
    def __init__(self, iface=None, parent=None):
        super().__init__(TITLE, parent)
        self.setObjectName("KaavamaaraysavustajaDock")
        self.iface = iface
        self.settings = QgsSettings()
        self.session = PanelSession(
            self,
            iface,
            title=TITLE,
            host=_DockHost(self),
            unsaved_text=f"<dim><b>{UNSAVED}</b> kaavakohdepohjissa</dim>",  # T-28 H6
            unsaved_tip=(
                "Tallenna kirjasto välilehdellä Arhon kaavakohdepohjat. Muutokset tallentuvat myös palautustiedostoon, "
                "joka tarjotaan, jos QGIS suljetaan kesken."
            ),
        )
        self.request: workflow.ConversionRequest | None = None
        # The plugin sets these (ADR-0031): the window Asetukset… and the panel Teemaprojekti.
        self.open_settings = None
        self.open_theme_panel = None
        self.llm = LlmSettings()  # until the plugin gives its own (use_llm)
        self.last_report = None
        self.last_export: workflow.ExportResult | None = None
        self.project_path: Path | None = None  # Tallenna (ADR-0030 3.12)
        self._confirmed_budget = 2.0
        self._stem_suggestion: str | None = None
        self._texts: dict[str, str] = {}  # input type -> its text while the other type is shown
        self._shown_kind = INPUT_KINDS[0][0]
        self._map_timer = QTimer(self)
        self._map_timer.setSingleShot(True)
        self._map_timer.setInterval(500)
        self._map_timer.timeout.connect(self._refresh_maps)
        # Opens a plan project in its own panel (the plugin sets it): (role, path) → opened.
        self.open_plan_project = None
        self._close_guard = None

        root = QWidget()
        layout = QVBoxLayout(root)
        self.header = _wrapped()
        layout.addWidget(self.header)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        row = QHBoxLayout()
        row.addWidget(self.session.progress, 1)
        row.addWidget(self.session.cancel_button)
        layout.addLayout(row)
        layout.addWidget(self.session.status)
        layout.addWidget(self.session.unsaved)
        self.setWidget(root)

        try:
            from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

            self.session.use_knowledge(KnowledgeBase.load())
        except Exception as error:  # noqa: BLE001 - shown to the user
            self.session.kb = None
            self.header.setText(f"<b>Tietopohjaa ei voitu ladata:</b> {_e(error)}")
            return
        self.tabs.addTab(self._input_tab(), "1 Syöte")
        self.review = ReviewPanel(self.session)
        self.tabs.addTab(self.review, "2 Ehdotus")
        self.tabs.addTab(self._export_tab(), "3 Vienti")
        from kaavamaaraysavustaja.plugin.templates_page import TemplatesPage  # ADR-0026, 5B

        self.templates_page = TemplatesPage(self)
        # The checks depend on the plan level (code memberships): check again when it changes.
        self.level.currentIndexChanged.connect(lambda _=0: self.templates_page.refresh())
        self.tabs.addTab(self.templates_page, "Arhon kaavakohdepohjat")
        self.tabs.setTabToolTip(
            TEMPLATES_TAB,
            "Kaavakohdepohjat Arhon kirjastomuodossa: kohdetyyppi, maanalaisuus ja kaavamääräysryhmät; avaa, kokoa, "
            "tarkista ja tallenna kirjasto, jonka lisäät Arhossa.",
        )
        self.tabs.addTab(self._json_tab(), "Tekniset tiedot")
        self.tabs.setTabToolTip(JSON_TAB, "Muunnoksen Ryhti-JSON, esimerkiksi keskusteluun kokoajan kanssa.")
        self.review.shown.connect(self.show_json)
        self.show_json()
        self._restore_settings()
        self._update_header()
        self._install_close_guard()

    def _install_close_guard(self) -> None:
        """Closing QGIS with unsaved templates asks first (T-28 H6); removed in shutdown."""
        if self.iface is None:
            return
        from kaavamaaraysavustaja.plugin.plan_page import CloseGuard

        window = self.iface.mainWindow()
        if window is not None:
            self._close_guard = CloseGuard(self.ask_save_on_close, window)
            window.installEventFilter(self._close_guard)

    # -- the session's state, as before ADR-0029 R1 (the dock's own tabs, templates, tests) --------

    @property
    def kb(self):
        return self.session.kb

    @property
    def glossary(self):
        return self.session.glossary

    @property
    def policy_opts(self) -> list[workflow.PolicyOption]:
        return self.session.policy_opts

    @property
    def project(self) -> ConversionProject | None:
        return self.session.project

    @project.setter
    def project(self, value: ConversionProject | None) -> None:
        self.session.project = value

    @property
    def previous(self) -> ConversionProject | None:
        return self.session.previous

    @previous.setter
    def previous(self, value: ConversionProject | None) -> None:
        self.session.previous = value

    @property
    def decisions(self) -> list:
        return self.session.decisions

    @decisions.setter
    def decisions(self, value: list) -> None:
        self.session.decisions = value

    @property
    def drafts(self) -> dict:
        return self.session.drafts

    @drafts.setter
    def drafts(self, value: dict) -> None:
        self.session.drafts = value

    @property
    def tasks(self) -> list[FunctionTask]:
        return self.session.tasks

    @property
    def run_synchronously(self) -> bool:
        return self.session.run_synchronously

    @run_synchronously.setter
    def run_synchronously(self, value: bool) -> None:
        self.session.run_synchronously = value

    @property
    def status(self) -> QLabel:
        return self.session.status

    @property
    def progress(self):
        return self.session.progress

    @property
    def cancel_button(self) -> QPushButton:
        return self.session.cancel_button

    @property
    def unsaved(self) -> QLabel:
        return self.session.unsaved

    @property
    def last_notice(self) -> str:
        return self.session.last_notice

    def notify(self, text: str, warning: bool = False, details: str = "") -> None:
        self.session.notify(text, warning=warning, details=details)

    def start_task(self, description: str, function, on_done) -> None:
        self.session.start_task(description, function, on_done)

    def cancel_tasks(self) -> None:
        self.session.cancel()

    def show_unsaved(self, on: bool) -> None:
        self.session.show_unsaved(on)

    def is_plan(self) -> bool:
        """The shown conversion is a plan from spatial data (never in the dock since 0.13.1)."""
        return self.session.is_plan()

    def versions(self) -> list:
        return self.session.versions()

    def run_settings(self) -> workflow.RunSettings:
        return self.session.run_settings()

    def set_project(self, project: ConversionProject) -> None:
        self.session.set_project(project)

    def restore_policies(self, project: ConversionProject) -> None:
        self.session.restore_policies(project)

    def set_busy(self, busy: bool) -> None:
        """The session's tasks: Muunna and the views wait while one runs."""
        self.convert_button.setEnabled(not busy)
        self.templates_page.set_busy(busy)

    def suggest_stem(self, project: ConversionProject) -> None:
        """The file name suggestion of the export after a conversion."""
        stem, self._stem_suggestion = workflow.stem_after_conversion(
            self.export_stem.text(), self._stem_suggestion, project
        )
        self.export_stem.setText(stem)

    # ==================================================================================
    # 1 Syöte

    def _input_tab(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.addLayout(self._project_tools())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        layout = QVBoxLayout(inner)
        scroll.setWidget(inner)
        outer.addWidget(scroll)

        form = QFormLayout()
        self.input_form = form
        self.mode = QComboBox()
        for value, text in MODES:
            self.mode.addItem(text, value)
        self.mode.setToolTip(workflow.MODE_TIP)
        self.mode.currentIndexChanged.connect(self._update_header)
        form.addRow(workflow.MODE_LABEL, self.mode)
        self.mode_effect = _wrapped()  # what the choice does (ADR-0031 K-1)
        form.addRow(self.mode_effect)
        self.level = QComboBox()
        for value, text in LEVELS:
            self.level.addItem(text, value)
        form.addRow("Kaavataso", self.level)
        self.input_kind = _narrow(QComboBox())
        for value, text in INPUT_KINDS:
            self.input_kind.addItem(text, value)
        self.input_kind.currentIndexChanged.connect(self._update_input_fields)
        form.addRow("Syöte", self.input_kind)
        self.input_help = _wrapped()
        self.input_help.setTextFormat(Qt.TextFormat.RichText)
        form.addRow(self.input_help)
        # The format example in a marked box so that it is not mistaken for input (P2-01).
        lines = "<br>".join(_e(line) for line in workflow.LEGEND_EXAMPLE.splitlines())
        self.legend_example = _wrapped(
            f"<i>Esimerkki yhdestä merkinnästä (malli, ei syötettä):</i><br><tt>{lines}</tt>"
        )
        self.legend_example.setTextFormat(Qt.TextFormat.RichText)
        self.legend_example.setStyleSheet("QLabel { border: 1px dashed gray; padding: 4px; }")
        form.addRow(self.legend_example)
        self.group_kind = QComboBox()
        for value, text in workflow.GROUP_KIND_TEXT.items():
            self.group_kind.addItem(text, value)
        self.group_kind.setToolTip(workflow.GROUP_KIND_TIP)
        form.addRow(workflow.GROUP_KIND_LABEL, self.group_kind)
        self.heading = QLineEdit()
        self.heading.setPlaceholderText("esim. Kerrostalovaltainen asuntoalue")
        form.addRow("Otsikko", self.heading)
        self.letter_code = QLineEdit()
        self.letter_code.setPlaceholderText("valinnainen, esim. AK")
        form.addRow("Kirjaintunnus", self.letter_code)
        self.map_choice = _narrow(QComboBox())
        self.map_choice.setToolTip(
            "Rajaa muunnoksen valitun kartan merkintöihin. Kartan nimi kirjataan muunnosraporttiin ja "
            "Arho-kirjaston kuvaukseen, ja merkinnät ryhmitellään kirjastossa kartan mukaan."
        )
        form.addRow("Kartta", self.map_choice)
        self.map_help = _wrapped()
        form.addRow(self.map_help)
        layout.addLayout(form)
        layout.addWidget(QLabel("Määräysteksti (tyhjä rivi = kappaleraja):"))
        self.text = QPlainTextEdit()
        self.text.setMinimumHeight(140)
        self.text.textChanged.connect(self._text_changed)
        layout.addWidget(self.text, 1)
        files = QHBoxLayout()
        open_text = QPushButton("Avaa tekstitiedosto…")
        example = _e(workflow.LEGEND_EXAMPLE).replace("\n", "<br>")
        open_text.setToolTip(f"{_e(workflow.TEXT_FILE_HELP)}<br><br><tt>{example}</tt>")
        open_text.clicked.connect(self.open_text_file)
        files.addWidget(open_text)
        files.addStretch(1)
        layout.addLayout(files)
        layout.addWidget(self._policy_section())

        self.llm_note = _wrapped()  # the chosen paid model; hidden without one (ADR-0034)
        outer.addWidget(self.llm_note)
        self.show_llm()

        buttons = QHBoxLayout()
        self.convert_button = QPushButton("Muunna")
        self.convert_button.setDefault(True)
        self.convert_button.clicked.connect(self.convert)
        buttons.addWidget(self.convert_button)
        outer.addLayout(buttons)
        self._update_input_fields()
        return page

    def use_llm(self, llm: LlmSettings) -> None:
        """The plugin's language model choice (the window Asetukset…)."""
        self.llm = llm
        if self.kb is not None:
            self.show_llm()

    def set_provider(self, provider: str) -> None:
        self.llm.provider = provider
        self.show_llm()

    def show_llm(self) -> None:
        note = workflow.llm_note(self.llm.provider, self.llm.budget)
        self.llm_note.setText(f"<b>{_e(note)}</b>" if note else "")
        self.llm_note.setVisible(bool(note))

    def _set_row_visible(self, field: QWidget, visible: bool) -> None:
        """Qt 5 has no QFormLayout.setRowVisible: hide the label and the field."""
        label = self.input_form.labelForField(field)
        if label is not None:
            label.setVisible(visible)
        field.setVisible(visible)

    def _update_input_fields(self) -> None:
        kind = self.input_kind.currentData()
        single = kind == "yksi"
        if kind != self._shown_kind:  # each input type keeps its own text (P2-01)
            self._texts[self._shown_kind] = self.text.toPlainText()
            self.text.setPlainText(self._texts.get(kind, ""))
            self._shown_kind = kind
        for widget in (self.group_kind, self.heading, self.letter_code):
            self._set_row_visible(widget, single)
        self.legend_example.setVisible(not single)
        if single:
            self.input_help.setText(_e(SINGLE_HELP))
            self.text.setPlaceholderText(SINGLE_PLACEHOLDER)
        else:
            self.input_help.setText(_e(LEGEND_HELP))
            self.text.setPlaceholderText("Liitä teksti tähän. Muoto: ks. esimerkki yllä.")
        self._refresh_maps()

    def _text_changed(self) -> None:
        if self.input_kind.currentData() == "selite":
            self._map_timer.start()

    def _refresh_maps(self) -> None:
        """The map choice is shown only when the pasted text has several maps (P1-02, P1-03)."""
        legend = self.input_kind.currentData() == "selite"
        maps = workflow.legend_maps(self.text.toPlainText()) if legend else []
        current = self.map_choice.currentData()
        self.map_choice.blockSignals(True)
        self.map_choice.clear()
        self.map_choice.addItem("Kaikki kartat", None)
        for title in maps:
            self.map_choice.addItem(title, title)
        self.map_choice.setCurrentIndex(max(0, self.map_choice.findData(current)) if current else 0)
        self.map_choice.blockSignals(False)
        hint = workflow.map_hint(maps)
        self._set_row_visible(self.map_choice, bool(hint))
        self.map_help.setText(hint)
        self.map_help.setVisible(bool(hint))

    # -- Tekniset tiedot: the Ryhti JSON (P1-07; its own tab since 0.21.0, ADR-0034) --------------

    def _json_tab(self) -> QWidget:
        """Ryhti JSON of the group selected in 2 Ehdotus or of the whole conversion, as exported."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_wrapped(f"<dim>{_e(JSON_INTRO)}</dim>"))
        row = QHBoxLayout()
        row.addWidget(QLabel("Näytä:"))
        self.json_scope = QComboBox()
        self.json_scope.addItem("Valittu yksikkö", "yksikko")
        self.json_scope.addItem("Koko muunnos", "kaikki")
        self.json_scope.currentIndexChanged.connect(self.show_json)
        row.addWidget(self.json_scope, 1)
        copy_button = QPushButton("Kopioi")
        copy_button.setToolTip("Kopioi näkyvä Ryhti-JSON leikepöydälle.")
        copy_button.clicked.connect(self.copy_json)
        row.addWidget(copy_button)
        layout.addLayout(row)
        self.json_unit = _wrapped()  # the group is selected on another tab
        layout.addWidget(self.json_unit)
        self.json_notes = _wrapped()
        layout.addWidget(self.json_notes)
        self.json_view = QPlainTextEdit()
        self.json_view.setReadOnly(True)
        self.json_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.json_view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        layout.addWidget(self.json_view, 1)
        return page

    def show_json(self, *_args) -> None:
        one = self.json_scope.currentData() == "yksikko"
        unit = self.review.selected_unit() if one and self.project is not None else None
        self.json_unit.setText(f"<b>{_e(workflow.unit_title(unit))}</b>" if unit is not None else "")
        self.json_unit.setVisible(unit is not None)
        if self.project is None or (one and unit is None):
            self.json_notes.setText(
                "Muunna ensin määräys."
                if self.project is None
                else "Valitse yksikkö välilehden 2 Ehdotus listalta."
            )
            self.json_view.clear()
            return
        view = workflow.ryhti_view(self.project, unit.id if unit else None, decisions=self.decisions)
        icon = "⚠ " if view.open_questions or not view.included else "✔ "
        self.json_notes.setText(icon + "<br>".join(_e(note) for note in view.notes))
        self.json_view.setPlainText(view.text or "(Tätä yksikköä ei viedä Ryhti-JSONiin; syy yllä.)")

    def copy_json(self) -> None:
        if self.json_view.toPlainText():
            QApplication.clipboard().setText(self.json_view.toPlainText())
            self.status.setText("Ryhti-JSON kopioitu leikepöydälle.")

    # -- policy choices: a summary and the Asetukset window (P1-04, ADR-0031) -------------------

    def _policy_section(self) -> QWidget:
        """The choices of this conversion in one line; they are chosen in the plugin's window
        *Asetukset…* (defaults of every panel). Plan objects: the panel Teemaprojekti (P-b)."""
        box = QGroupBox()
        layout = QVBoxLayout(box)
        row = QHBoxLayout()
        self.policy_summary = _wrapped()
        self.policy_summary.setToolTip(POLICY_TIP)
        row.addWidget(self.policy_summary, 1)
        self.settings_button = QPushButton("Asetukset…")
        self.settings_button.setToolTip(POLICY_TIP)
        self.settings_button.clicked.connect(self._open_settings)
        row.addWidget(self.settings_button)
        layout.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(_wrapped(PLAN_OBJECTS_TEXT), 1)
        self.theme_panel_button = QPushButton("Siirry Teemaprojektiin")
        self.theme_panel_button.setToolTip(
            "Paneeli Teemaprojekti: kaavamerkinnät muunnetaan paikkatietoaineistosta kaavakohteiksi ja "
            "kaavamääräysryhmiksi."
        )
        self.theme_panel_button.clicked.connect(self._open_theme_panel)
        row.addWidget(self.theme_panel_button)
        layout.addLayout(row)
        self._update_policy_summary()
        return box

    def _open_settings(self) -> None:
        if self.open_settings is not None:
            self.open_settings()

    def _open_theme_panel(self) -> None:
        if self.open_theme_panel is not None:
            self.open_theme_panel()

    def show_policy(self, policy_id: str, value) -> None:
        """A choice changed in the session (the window, a question card, an opened project)."""
        self._update_policy_summary()

    def _update_policy_summary(self) -> None:
        self.policy_summary.setText(
            "<b>Linjaukset:</b> " + _e(workflow.policy_summary(self.policy_opts, self._overrides()))
        )

    def _overrides(self) -> dict[str, str]:
        return self.session.overrides()

    def _update_header(self) -> None:
        if self.kb is None:
            return
        text, details = workflow.header(self.kb, self.mode.currentData())
        self.header.setText(text)
        self.header.setToolTip(details)
        if hasattr(self, "mode_effect"):
            effect = workflow.MODE_EFFECT.get(self.mode.currentData(), "")
            self.mode_effect.setText(f"<i>Vaikutus:</i> {_e(effect)}")

    def read_request(self) -> workflow.ConversionRequest:
        legend = self.input_kind.currentData() == "selite"
        if legend:
            self._refresh_maps()  # the text may have changed just before Muunna
        return workflow.ConversionRequest(
            text=self.text.toPlainText(),
            heading=None if legend else self.heading.text(),
            letter_code=None if legend else self.letter_code.text(),
            kind=self.group_kind.currentData(),
            legend=legend,
            map=self.map_choice.currentData() if legend else None,
            mode=self.mode.currentData(),
            plan_level=self.level.currentData(),
            overrides=self._overrides(),
            decisions=list(self.decisions),
            versions=list(self.versions()),
        )

    def open_text_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Avaa tekstitiedosto", "", "Teksti (*.txt *.md);;Kaikki (*)"
        )
        if not path:
            return
        try:
            self.text.setPlainText(workflow.read_text_file(path))
        except workflow.InputError as error:
            self.notify(str(error), warning=True)

    def _project_tools(self) -> QHBoxLayout:
        """Uusi, Avaa… and Tallenna as in the panels (ADR-0030 3.12)."""
        tools = QHBoxLayout()
        new = QPushButton("Uusi")
        new.setToolTip("Uusi muunnos: tyhjentää syötteen, ratkaisut ja tuloksen.")
        new.clicked.connect(self.new_conversion)
        tools.addWidget(new, 1)
        open_button = QPushButton("Avaa…")
        open_button.setToolTip(
            "Avaa aiemman muunnoksen (*.kma.json). Ratkaisut ja "
            "kielimallin vastaukset säilyvät uudelleenajossa. Kaavan projekti (teemaprojekti tai koottu kaava) "
            "avautuu omassa paneelissaan."
        )
        open_button.clicked.connect(self.open_project_file)
        tools.addWidget(open_button, 1)
        self.save_button = QToolButton()
        self.save_button.setText("Tallenna")
        self.save_button.setToolTip(
            "Tallentaa muunnoksen (*.kma.json: ratkaisut, perustelut, muokkaukset ja kielimallin vastaukset). "
            "Ensimmäisellä kerralla kysytään nimi. Nuolesta Tallenna nimellä…"
        )
        self.save_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.save_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.save_button.clicked.connect(self.save_conversion)
        menu = QMenu(self.save_button)
        self.save_as_action = menu.addAction("Tallenna nimellä…")
        self.save_as_action.triggered.connect(self.save_conversion_as)
        self.save_button.setMenu(menu)
        tools.addWidget(self.save_button, 1)
        return tools

    def ask_open_conversion(self) -> Path | None:
        """The dialog of *Avaa…* (the smoke tests replace it)."""
        from kaavamaaraysavustaja.plugin import file_dialog

        start = file_dialog.last_folder(WORK_FOLDER) or (
            str(self.project_path.parent) if self.project_path is not None else self.export_dir.text().strip()
        )
        choice = file_dialog.ask_open(
            self, "Avaa muunnos", start, filters=(file_dialog.PROJECT_FILTER, file_dialog.ALL_FILTER)
        )
        if choice is None:
            return None
        file_dialog.remember_folder(WORK_FOLDER, choice.path)
        return choice.path

    def open_project_file(self) -> None:
        path = self.ask_open_conversion()
        if path is None:
            return
        try:
            project = ConversionProject.load(Path(path))
        except (OSError, ValueError) as error:
            self.notify(f"Muunnosta ei voi avata: {error}", warning=True)
            return
        if project.plan_source is not None:  # a plan: its own panel
            self.open_in_panel(project, Path(path))
            return
        self.load_project(project)
        self.project_path = Path(path)

    def ask_save_conversion(self) -> panels.SaveChoice | None:
        """The dialog of *Tallenna nimellä…* (the smoke tests replace it)."""
        from kaavamaaraysavustaja.plugin import file_dialog

        folder = file_dialog.last_folder(WORK_FOLDER)
        if self.project_path is not None:
            name = workflow.suggested_save_name(self.project_path)
            start = str(Path(folder or self.project_path.parent) / name)
        else:
            name = workflow.dated_stem(workflow.suggested_stem(self.project)) if self.project else "muunnos"
            start = str(Path(folder or self.export_dir.text().strip() or ".") / f"{name}.kma.json")
        choice = file_dialog.ask_save(self, "Tallenna nimellä", start)
        if choice is not None:
            file_dialog.remember_folder(WORK_FOLDER, choice.path)
        return choice

    def save_conversion(self) -> bool:
        """*Tallenna*: to the remembered file; the first time the name is asked."""
        if self.project_path is None:
            return self.save_conversion_as()
        return self.write_conversion(self.project_path) is not None

    def save_conversion_as(self) -> bool:
        if self.project is None:
            self.notify("Muunna ensin määräys.", warning=True)
            return False
        choice = self.ask_save_conversion()
        return choice is not None and self.write_conversion(choice.path, asked=choice.asked) is not None

    def write_conversion(self, path: Path, *, asked: bool = False) -> Path | None:
        if self.project is None:
            self.notify("Muunna ensin määräys.", warning=True)
            return None
        path = panels.save_target(path, panels.SAVE_PROJECT)
        same = self.project_path is not None and self.project_path.resolve() == path.resolve()
        if path.exists() and not (same or asked) and not self.confirm_overwrite([path]):
            self.status.setText("Tallennus peruttu: tiedostoa ei korvattu.")
            return None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.project.save(path)
        except OSError as error:
            self.notify(f"Muunnoksen tallennus epäonnistui: {error}", warning=True)
            return None
        self.project_path = path
        self.session.done(f"Muunnos tallennettu: {path.name}", path.parent)
        return path

    def open_in_panel(self, project: ConversionProject, path: Path | None) -> bool:
        """A plan project (a theme project or an assembled plan) in its own panel (ADR-0029)."""
        from kaavamaaraysavustaja.core import panels

        role = panels.project_role(project)
        if self.open_plan_project is not None and path is not None:
            return bool(self.open_plan_project(role, path))
        self.notify(panels.wrong_panel_text(role, panels.TEXT_ROLE), warning=True)
        return False

    def rerun_current(self) -> None:
        """*Aja uudelleen ratkaisuin*."""
        self.convert()

    def load_project(self, project: ConversionProject) -> None:
        """An earlier conversion: its decisions and model answers are kept on re-runs."""
        if project.plan is not None:  # a plan from spatial data opens in its own panel
            self.open_in_panel(project, None)
            return
        self.previous = project
        self.decisions = list(project.decisions)
        self.drafts = {}
        self.mode.setCurrentIndex(max(0, self.mode.findData(project.meta.mode)))
        self.level.setCurrentIndex(max(0, self.level.findData(project.meta.plan_level)))
        self.restore_policies(project)
        if len(project.units) == 1:
            unit = project.units[0]
            self.input_kind.setCurrentIndex(self.input_kind.findData("yksi"))
            self.heading.setText(unit.heading_raw or unit.heading or "")
            self.letter_code.setText(unit.letter_code_raw or "")
            self.group_kind.setCurrentIndex(max(0, self.group_kind.findData(unit.kind)))
            self.text.setPlainText(unit.raw_text)
        else:
            self.input_kind.setCurrentIndex(self.input_kind.findData("selite"))
            self.notify(
                "Monen yksikön muunnos avattu. Liitä teksti uudelleen Syöte-välilehdelle, jos haluat ajaa "
                "sen uudelleen (ratkaisut ja kielimallin vastaukset säilyvät)."
            )
        self.set_project(project)

    def new_conversion(self) -> None:
        self.project = self.previous = None
        self.session.reset_policies()  # the defaults of the Asetukset window (ADR-0031)
        self.project_path = None  # Tallenna asks the name again
        self.decisions = []
        self.drafts = {}
        self.heading.clear()
        self.letter_code.clear()
        self.text.clear()
        self._texts = {}
        self.review.clear()
        if self.export_stem.text() == (self._stem_suggestion or ""):
            self.export_stem.clear()
        self._stem_suggestion = None
        self.status.setText("")

    def has_work(self) -> bool:
        """Something a reset would discard: a text, a heading or a conversion."""
        texts = [self.text.toPlainText(), self.heading.text(), self.letter_code.text(), *self._texts.values()]
        return self.project is not None or self.previous is not None or any(t.strip() for t in texts)

    def has_text_work(self) -> bool:
        """Work of the text conversion (tab 1 Syöte) that a reset would discard."""
        texts = [self.text.toPlainText(), self.heading.text(), self.letter_code.text(), *self._texts.values()]
        return (self.project is not None and not self.is_plan()) or any(t.strip() for t in texts)

    def confirm_reset(self) -> bool:
        answer = QMessageBox.question(
            self,
            "Resetoi lomake",
            "Syöte, ratkaisut, muokkaukset ja tulos tyhjennetään, ja valinnat palautuvat oletuksiin. "
            "Vientiä tekemättömät muutokset menetetään. Jatketaanko?",
        )
        return answer == QMessageBox.StandardButton.Yes

    def reset_form(self) -> bool:
        """The dock as when it was opened (toolbar *Resetoi lomake*): Uusi muunnos, and the input
        type, group type, policy choices, export choices and tabs back to their defaults. The
        saved preferences (mode, plan level, budget, export folder) are read again and the
        language model is Ei kielimallia. Not while a task runs; asks first when there is something to lose."""
        if self.kb is None:
            return False
        if self.tasks:
            self.notify("Muunnos on käynnissä. Keskeytä tai odota se ensin.", warning=True)
            return False
        if self.has_work() and not self.confirm_reset():
            return False
        self._map_timer.stop()
        self.new_conversion()
        self.export_stem.clear()
        self.input_kind.setCurrentIndex(0)
        self._texts = {}
        self.text.clear()
        self.group_kind.setCurrentIndex(0)
        self.session.reset_policies()
        self._restore_settings()
        for box in self.export_checks.values():
            box.setChecked(bool(box.property("default")))
        self.include_incomplete.setChecked(False)
        self.overwrite.setChecked(False)
        self.export_result.clear()
        self.last_export = None
        self.review.reset_choices()
        self.json_scope.setCurrentIndex(0)
        self.tabs.setCurrentIndex(0)
        self._update_input_fields()
        self._update_header()
        self.notify("Lomake palautettu alkutilaan.")
        return True

    # ==================================================================================
    # Conversion (QgsTask)

    def convert(self) -> None:
        """Rule-based conversion; then, if chosen, the cost estimate and the model run."""
        try:
            request = self.read_request()
            workflow.build_units(request)
        except workflow.InputError as error:
            self.notify(str(error), warning=True)
            return
        self.request = request
        if self.project is not None:
            self.previous = self.project
        self._save_settings()
        kb = self.kb

        def work(task: FunctionTask):
            return workflow.rule_based(kb, request)

        self.start_task("Kaavamääräysavustaja: sääntöpohjainen muunnos", work, self._rule_based_done)

    def _rule_based_done(self, task: FunctionTask) -> None:
        if task.error is not None:
            self.notify(f"Muunnos epäonnistui: {task.error}", warning=True, details=task.error_text)
            return
        project = task.result
        unsaved = (
            [u for u in project.units if editor.dirty(self.project, u, self.drafts.get(u.id))]
            if self.project
            else []
        )
        self.drafts = {}
        self.set_project(project)
        if unsaved:
            self.notify(
                "Muokkaa-välilehden tallentamattomat muutokset hylättiin, kun muunnos ajettiin uudelleen."
            )
        skipped = workflow.input_warnings(project)
        note = ""
        if skipped:
            self.notify(
                "Liitetystä tekstistä ohitettiin rivejä, joita ei tunnistettu merkinnöiksi: "
                + "; ".join(skipped[:3])
                + (" …" if len(skipped) > 3 else ""),
                warning=True,
            )
            note = f" Tekstistä ohitettiin {len(skipped)} riviä (otsikkoa ei tunnistettu)."
        provider = self.llm.provider
        if provider == "ei":
            self.status.setText(workflow.summary_text(project) + " Sääntöpohjainen muunnos." + note)
            return
        self.run_model(project, provider)

    def run_model(self, project: ConversionProject, provider: str, only: list[str] | None = None) -> None:
        from kaavamaaraysavustaja.core.llm.base import LLMError
        from kaavamaaraysavustaja.core.llm.providers import create_provider
        from kaavamaaraysavustaja.plugin import auth

        summary = workflow.summary_text(project)
        try:
            key = auth.load_api_key(provider)
        except auth.AuthError as error:
            key = None
            self.notify(str(error), warning=True)
        reason = workflow.llm_unavailable_reason(provider, key)
        if reason:
            self.notify(reason, warning=True)
            self.status.setText(summary + " Sääntöpohjainen muunnos (kielimalli ei käytössä).")
            return
        plan = workflow.llm_plan(self.kb, project, provider, previous=self.previous, only=only)
        budget = self.llm.budget
        if plan.estimate.units:
            if not self.confirm_estimate(plan, project):
                self.status.setText(summary + " Kielimallia ei kutsuttu.")
                return
            budget = self._confirmed_budget
        elif only:
            pass  # the same version was sent earlier: its answer is used again
        elif not plan.reuse:
            self.status.setText(
                summary + " Kaikki yksiköt ratkesivat sääntöpohjaisesti; kielimallia ei tarvittu."
            )
            return
        try:
            model_provider = create_provider(provider, plan.model, api_key=key)
        except LLMError as error:
            self.notify(str(error), warning=True)
            return
        working = copy.deepcopy(project)
        kb, decisions = self.kb, list(self.decisions)

        def work(task: FunctionTask):
            report = workflow.run_llm(
                kb,
                working,
                model_provider,
                plan.model,
                budget=budget,
                reuse=plan.reuse,
                decisions=decisions,
                should_stop=task.stopped,
                progress=task.say,
                only=only,
            )
            return working, report

        self.start_task(f"Kaavamääräysavustaja: kielimalli {provider}", work, self._model_done)

    def confirm_estimate(self, plan, project) -> bool:
        from kaavamaaraysavustaja.plugin.dialogs import EstimateDialog

        dialog = EstimateDialog(
            plan,
            self.llm.budget,
            lambda: workflow.request_preview(self.kb, project, reuse=plan.reuse, only=plan.only),
            self.llm.show_content,
            self,
        )
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        self._confirmed_budget = dialog.budget.value()
        return accepted

    def _model_done(self, task: FunctionTask) -> None:
        if task.error is not None:
            self.notify(f"Kielimalliajo epäonnistui: {task.error}", warning=True, details=task.error_text)
            return
        project, report = task.result
        self.last_report = report
        self.set_project(project)  # the drafts of the Muokkaa tab stay (an answer is suggestions)
        t = report.totals()
        parts = [
            f"Kielimalli: {t['kutsuja']} kutsua, {t['kustannus_usd']:.2f} $",
            f"uudelleenkäytetty {t['uudelleenkaytettyja']}",
        ]
        if t["budjetin_takia_ohitettuja"]:
            parts.append(f"budjettirajan takia sääntöpohjaisiksi {t['budjetin_takia_ohitettuja']}")
        if t["keskeytettyja"]:
            parts.append(f"keskeytetty {t['keskeytettyja']}")
        if t["virheita"]:
            parts.append(f"virheitä {t['virheita']}")
        self.status.setText(workflow.summary_text(project) + " " + ", ".join(parts) + ".")

    # ==================================================================================
    # 3 Vienti

    def _export_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        row = QHBoxLayout()
        self.export_dir = QLineEdit()
        row.addWidget(self.export_dir, 1)
        choose = QPushButton("Valitse…")
        choose.clicked.connect(self.choose_export_dir)
        row.addWidget(choose)
        form.addRow("Kansio", row)
        self.export_stem = QLineEdit()
        self.export_stem.setToolTip(
            "Ehdotus tulee ehdotuksen ensimmäisen kaavamääräysryhmän otsikosta (tai kirjaintunnuksesta) ja "
            "päivittyy jokaisen muunnoksen jälkeen, ellet ole muuttanut nimeä itse."
        )
        form.addRow("Tiedostonimen alku", self.export_stem)
        layout.addLayout(form)
        self.export_checks: dict[str, QCheckBox] = {}
        for key, text, checked in [
            (
                "projekti",
                "Muunnosprojekti (*.kma.json): ratkaisut, perustelut ja kielimallin vastaukset",
                True,
            ),
            ("markdown", "Muunnosraportti (Markdown)", True),
            ("html", "Muunnosraportti (HTML)", False),
            ("ryhti", "Ryhti-JSON (kaavamääräysryhmät ja yleismääräysryhmät)", True),
            ("arho", "Arhon kaavamääräysryhmäkirjasto (YAML, valinnainen; Arhoa ei tarvita)", False),
            (
                "hyvaksyttavat",
                "Ehdotus hyväksytyiksi muunnoksiksi (YAML): muokatut ryhmät linjauksista vastaavan "
                "hyväksyttäviksi, jotta samat otsikot muuntuvat jatkossa suoraan oikein",
                False,
            ),
        ]:
            row = _CheckRow(text, checked)
            row.box.setProperty("default", checked)
            self.export_checks[key] = row.box
            layout.addWidget(row)
        row = _CheckRow("Vie Arho-kirjastoon myös ryhmät, joissa on sääntövirheitä")
        self.include_incomplete = row.box
        layout.addWidget(row)
        row = _CheckRow("Korvaa samannimiset tiedostot (kysytään ensin)")
        self.overwrite = row.box
        layout.addWidget(row)
        layout.addWidget(
            _wrapped(
                "<dim>Jos kansiossa on jo samannimisiä tiedostoja, niitä ei korvata: nimeen lisätään "
                "juokseva numero (esim. _2), ellei korvaamista ole valittu.</dim>"
            )
        )
        export = QPushButton("Vie")
        export.clicked.connect(self.export)
        layout.addWidget(export)
        syke = QGroupBox("Syken validointirajapinta (valinnainen)")
        syke.setToolTip("Syken testi- tai tuotantoympäristö ja sen avain valitaan kohdassa API-avaimet….")
        sform = QFormLayout(syke)
        self.syke_limit = QSpinBox()
        self.syke_limit.setRange(1, 50)
        self.syke_limit.setValue(5)
        sform.addRow("Validoitavia ryhmiä enintään", self.syke_limit)
        validate = QPushButton("Validoi Sykellä")
        validate.clicked.connect(self.validate_syke)
        sform.addRow(validate)
        layout.addWidget(syke)
        self.export_result = DimBrowser()
        self.export_result.setOpenExternalLinks(True)
        layout.addWidget(self.export_result, 1)
        return page

    def choose_export_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Vientikansio", self.export_dir.text())
        if path:
            self.export_dir.setText(path)

    def confirm_overwrite(self, paths: list[Path]) -> bool:
        return self.session.confirm_overwrite(paths)

    def export(self) -> None:
        if self.project is None:
            self.notify("Muunna ensin määräys.", warning=True)
            return
        directory = self.export_dir.text().strip()
        if not directory:
            self.choose_export_dir()
            directory = self.export_dir.text().strip()
            if not directory:
                return
        formats = [key for key, box in self.export_checks.items() if box.isChecked()]
        if not formats:
            self.notify("Valitse vähintään yksi vietävä tiedosto.", warning=True)
            return
        if self.export_stem.text() == self._stem_suggestion:  # today's date, not the conversion's
            self.suggest_stem(self.project)
        stem = workflow.file_stem(
            self.export_stem.text() or workflow.dated_stem(workflow.suggested_stem(self.project))
        )
        overwrite = False
        if self.overwrite.isChecked():
            existing = workflow.existing_exports(Path(directory), stem, formats)
            if existing:
                if not self.confirm_overwrite(existing):
                    self.status.setText("Vienti peruttu: tiedostoja ei korvattu.")
                    return
                overwrite = True
        try:
            result = workflow.export(
                self.kb,
                self.project,
                Path(directory),
                stem,
                formats,
                include_incomplete=self.include_incomplete.isChecked(),
                overwrite=overwrite,
            )
        except (workflow.InputError, OSError) as error:
            self.notify(f"Vienti epäonnistui: {error}", warning=True)
            return
        self.last_export = result
        self._save_settings()
        problems = workflow.schema_problems(self.kb, self.project)
        lines = ["<b>Viety:</b><ul>"]
        lines += [
            f'<li>{_e(EXPORT_LABELS.get(label, label))}: <a href="{p.as_uri()}">{_e(p)}</a></li>'
            for label, p in result.paths.items()
        ]
        lines.append("</ul>")
        if result.renamed:
            lines.append(
                f"<p>Kansiossa oli jo tiedostoja nimellä <b>{_e(result.requested_stem)}</b>, joten niitä ei "
                f"korvattu: nimeen lisättiin numero (<b>{_e(result.stem)}</b>). Jos haluat korvata tiedostot, "
                "valitse Korvaa samannimiset tiedostot.</p>"
            )
        if result.replaced:
            lines.append(f"<p>Korvattiin {len(result.replaced)} aiempaa tiedostoa.</p>")
        for note in result.notes:  # e.g. a period that the Arho library cannot carry (ADR-0021)
            lines.append(f"<p><b>Huomautus:</b> {_e(note)}</p>")
        if not problems:
            lines.append("<p>Ryhti-skeema: ei virheitä.</p>")
        elif "skeema" in problems:
            lines.append(
                "<p>Ryhti-skeema: paikallista skeematarkistusta ei tehty, koska QGISista puuttuu "
                "jsonschema-paketti. Tämä ei ole virhe. Ryhdin oman tarkistuksen saat painikkeella "
                f"<i>Validoi Sykellä</i>.<br><dim>{_e(problems['skeema'][0])}</dim></p>"
            )
        else:
            lines.append(
                "<p>Ryhti-skeema: " + _e("; ".join(f"{k}: {v[0]}" for k, v in problems.items())) + "</p>"
            )
        self.export_result.setHtml("".join(lines))
        self.status.setText(f"Viety {len(result.paths)} tiedostoa nimellä {result.stem}.")

    def validate_syke(self) -> None:
        if self.project is None:
            self.notify("Muunna ensin määräys.", warning=True)
            return
        from kaavamaaraysavustaja.plugin import auth
        from kaavamaaraysavustaja.validation.syke_public_api import environment_name

        try:
            key, env, _origin = auth.syke_key()  # the environment chosen in API-avaimet… (0.15.4)
        except auth.AuthError as error:
            self.notify(str(error), warning=True)
            return
        if not key:
            self.notify(
                f"Syken {environment_name(env)}n API-avain puuttuu: tallenna se kohdassa API-avaimet…",
                warning=True,
            )
            return
        kb, project, limit = self.kb, self.project, self.syke_limit.value()
        self._syke_env = env

        def work(task: FunctionTask):
            return workflow.syke_validate(kb, project, key, limit=limit, env=env, should_stop=task.stopped)

        self.start_task("Kaavamääräysavustaja: Syke-validointi", work, self._syke_done)

    def _syke_done(self, task: FunctionTask) -> None:
        if task.error is not None:
            self.notify(f"Syke-validointi epäonnistui: {task.error}", warning=True)
            return
        self.export_result.setHtml(workflow.syke_html(task.result, getattr(self, "_syke_env", "test")))
        self.status.setText("Syke-validointi valmis.")

    # ==================================================================================
    # Helpers

    def _restore_settings(self) -> None:
        s = self.settings
        self.mode.setCurrentIndex(max(0, self.mode.findData(s.value(SETTINGS + "tila", "laadinta"))))
        self.level.setCurrentIndex(max(0, self.level.findData(s.value(SETTINGS + "kaavataso", "yleiskaava"))))
        # The language model is not remembered (T-28 feedback, 13.12.2026): Ei kielimallia.
        self.llm.load()
        self.show_llm()
        self.export_dir.setText(s.value(SETTINGS + "vientikansio", ""))

    def _save_settings(self) -> None:
        s = self.settings
        s.setValue(SETTINGS + "tila", self.mode.currentData())
        s.setValue(SETTINGS + "kaavataso", self.level.currentData())
        s.setValue(SETTINGS + "vientikansio", self.export_dir.text())

    def shutdown(self) -> None:
        """Plugin unload: running tasks are cancelled (a call in progress finishes); the QGIS
        close filter is removed, and unsaved changes of the templates go to the recovery file at
        once (T-28 H6)."""
        self._map_timer.stop()
        self.cancel_tasks()
        if self.kb is not None:
            self.templates_page.write_recovery_now()
        if self._close_guard is not None and self.iface is not None:
            window = self.iface.mainWindow()
            if window is not None:
                window.removeEventFilter(self._close_guard)
            self._close_guard = None

    def ask_save_on_close(self) -> bool:
        """Closing QGIS: the template library asks *Tallenna… / Älä tallenna / Peruuta* when it has
        unsaved changes (T-28 H6; the panels ask for their own). Returns whether to close."""
        if self.kb is None:
            return True
        return self.templates_page.ask_save_changes()

    def offer_recoveries(self) -> None:
        """When the dock opens: unfinished work of an earlier session (the templates)."""
        if self.kb is not None:
            self.templates_page.offer_recovery()
