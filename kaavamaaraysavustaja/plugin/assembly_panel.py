"""The panel *Kaavamääräysavustaja: kaavan kokoaminen* (ADR-0029 part R3, plan chapter 5.3).

The assembler (the GIS specialist) merges the planners' theme projects into one plan and exports
the plan's Ryhti JSON for delivery. Steps: 1 Teemaprojektit (the lasting list of theme projects
and their states, *Lisää teemaprojekteja…*, *Lisää kansiosta…*, *Poista*, *Kokoa avoimesta
teemaprojektista*, *Yhdistä* or *Päivitä yhdistelmä*, the differences of the projects, the
themes and the main theme), 2 Erot (the cards of the differences and the data notes), 3 Kaava
(the plan information, the letter codes and, as an exception, *Korjaa kokoajana*: the questions
and the editing, K-4 b), 4 Tarkistus (the rules, Syke and the geometry, coverage too, with the
column Teemaprojekti, and *Lähetä havainnot ja palaute…*, part R4, ADR-0030 3.9) and 5 Vienti.

The panel reads the theme projects from their files and never writes them; the only file it writes
beside them is ``<teemaprojekti>.kokoajalta.json``: the assembler's text to the planner (*Palaute
kaavasuunnittelijalle*, written in step 1) and the tool's findings. No layers are read:
the plan is made of the objects saved in the projects (K-18), and *Kokoa uudelleen* is gone
(K-7). The panel has its own session (``plugin/session.py``), project, recovery files
(``…/palautus/kokoaminen``) and file next to the QGIS project
(``<qgis-projekti>.kokoaminen.kma.json``). The list's states are in ``core/panels.py``, the
merging in ``core/merge.py``.
"""

from __future__ import annotations

import copy
from pathlib import Path

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QFontDatabase
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja import __version__
from kaavamaaraysavustaja.core import geometry, merge, panels, plan, recovery, workflow
from kaavamaaraysavustaja.core import themes as theme_roles
from kaavamaaraysavustaja.core.model import ConversionProject
from kaavamaaraysavustaja.linking import layers as qlayers
from kaavamaaraysavustaja.plugin.plan_page import (
    ColumnFitter,
    PlanPage,
    _combo,
    _e,
    _geometry_check,
    _scroll,
    _wrapped,
)
from kaavamaaraysavustaja.plugin.review_panel import ReviewPanel
from kaavamaaraysavustaja.plugin.session import PanelSession, SessionHost
from kaavamaaraysavustaja.plugin.widgets import DimBrowser

TITLE = "Kaavamääräysavustaja: kaavan kokoaminen"
OBJECT_NAME = "KaavamaaraysavustajaKokoaminen"
SETTINGS = "kaavamaaraysavustaja/kokoaminen/"
INTRO = (
    "Kokoa kaavasuunnittelijoiden teemaprojektit yhdeksi kaavaksi: lisää ja yhdistä projektit, ratkaise "
    "erot, anna kaavan tiedot, tarkista koko kaava ja vie kaavasuunnitelman Ryhti-JSON. Tämän tekee kokoaja "
    "(pääkäyttäjä)."
)
LIST_HEADINGS = ["Teemaprojekti", "Teemat", "Valmius", "Luovutettu", "Tila", "Muistiinpano"]
LIST_HELP = (
    "Tila: uusi (ei vielä yhdistetty), ajan tasalla, muuttunut (luovutettu uudelleen yhdistämisen jälkeen), "
    "keskeneräinen (tallennettu luovutuksen jälkeen ilman uutta luovutusta), ei luovutettu, puuttuu tai ei "
    "luettavissa. Muistiinpano: kaavasuunnittelijan muistiinpano kokoajalle; valitse rivi, niin koko teksti "
    "näkyy luettelon alla. Avustaja lukee teemaprojektit tiedostoista eikä koskaan kirjoita niihin."
)
MESSAGE_HELP = (
    "Oma tekstisi valitun teemaprojektin kaavasuunnittelijalle. Se tallentuu kootun kaavan mukana ja lähtee "
    "yhdessä työkalun havaintojen kanssa, kun painat Lähetä havainnot ja palaute… (4 Tarkistus). "
    "Kaavasuunnittelija näkee sen vaiheessa 5 Luovutus."
)
FIX_HELP = (
    "Poikkeus: korjaa ryhmä täällä vain, jos toimitus ei voi odottaa. Korjauksesi säilyy, kun päivität "
    "yhdistelmän, mutta kerro siitä kaavasuunnittelijalle, jotta hän tekee saman korjauksen teemaprojektiinsa."
)
STATE_COLORS = {
    panels.CURRENT: "#e3f1df",
    panels.CHANGED: "#fff3cd",
    panels.UNFINISHED: "#fff3cd",
    panels.NEW: "#e8eef8",
    panels.NOT_HANDED: "#fff3cd",
    panels.MISSING: "#fde0dd",
    panels.UNREADABLE: "#fde0dd",
}
FEEDBACK_HELP = (
    "Kirjoittaa teemaprojekteittain tiedostoon <teemaprojekti>.kokoajalta.json teemaprojektin viereen "
    "palautteesi kaavasuunnittelijalle (1 Teemaprojektit) ja työkalun havainnot: sääntöjen virheet ja "
    "varoitukset, geometria (kahden projektin päällekkäisyys kummallekin), puuttuvat kirjaintunnukset ja "
    "kansalliset teemat, kortit, joissa valitsit toisen projektin muunnoksen, ja omat korjauksesi. Kohteet "
    "yksilöidään kaavasuunnittelijan tasoilla (teema, taso, fid). Ennen kirjoitusta näet projekteittain "
    "havaintojen määrän ja palautteen; uudet korvaavat aiemmat. Teemaprojekteihin ei kirjoiteta."
)
PLAN_INFO, PLAN_FIX = 0, 1  # the tabs of 3 Kaava
CHECK_RULES, CHECK_GEOMETRY, CHECK_JSON = 0, 1, 2  # the tabs of 4 Tarkistus


class _AssemblyHost(SessionHost):
    """What the panel provides to its session."""

    def __init__(self, panel: AssemblyPanel):
        self.panel = panel

    @property
    def page(self) -> AssemblyPage | None:
        return getattr(self.panel, "page", None)

    def show_review(self) -> None:
        if self.page is not None:
            self.page.show_review_tab()

    def show_page(self, page) -> None:
        """The views of the plan are the panel itself."""

    def rerun(self) -> None:
        if self.page is not None:
            self.page.convert()

    def plan_settings(self):
        return self.page.settings if self.page is not None else None

    def changed(self) -> None:
        if self.page is not None:
            self.page.changed()

    def busy(self, on: bool) -> None:
        if self.page is not None:
            self.page.set_busy(on)

    def export_folder(self) -> str:
        return str(QgsSettings().value(SETTINGS + "vientikansio", "") or "")

    def remember_export_folder(self, folder: str) -> None:
        QgsSettings().setValue(SETTINGS + "vientikansio", folder)

    def ask_save_on_close(self) -> bool:
        return self.page.ask_save_changes() if self.page is not None else True


class AssemblyPage(PlanPage):
    """The steps of the assembly: the plan view in the assembly role."""

    role = panels.ASSEMBLY_ROLE
    intro_text = INTRO
    work_where = "Kaavan kokoamisessa"
    work_what = "Kaavan kokoamisen"
    panel_where = "kaavan kokoamisen paneelin"
    recovery_subfolder = "kokoaminen"
    sidecar_kind = recovery.ASSEMBLY_KIND
    qgis_key = recovery.QGIS_ASSEMBLY_KEY

    def __init__(self, session: PanelSession):
        self.entries: list[str] = []  # the theme projects of the list (paths)
        self.rows: list[panels.AssemblyRow] = []
        self.merge_check: merge.MergeCheck | None = None
        self.given: plan.PlanSettings | None = None  # imported before the first merge
        self.messages: dict[str, str] = {}  # Palaute kaavasuunnittelijalle: message_key → text
        self._message_key = ""  # the theme project the field shows
        self._merge_on_convert = False
        # The plugin sets it: () → (the saved theme project of the panel Teemaprojekti, or None, why not).
        self.open_theme_project = None
        super().__init__(session)
        self.refresh_list()

    # -- the title row, the tools and the steps -----------------------------------------------

    def _add_header(self, layout: QVBoxLayout) -> None:
        self.title_row = _wrapped()
        self.title_row.setToolTip(
            "Tehtävä, tulos ja kootun kaavan tiedosto. ● tallentamaton: kaavassa on muutoksia, joita ei ole "
            "tallennettu."
        )
        layout.addWidget(self.title_row)

    def _add_tools(self, tools: QGridLayout) -> None:
        self.new_button = self._button(
            "Uusi",
            self.new_project,
            "Aloittaa uuden kaavan kokoamisen tässä paneelissa. Tallentamattomista muutoksista kysytään ensin.",
        )
        tools.addWidget(self.new_button, 0, 0)

    def _add_steps(self, layout: QVBoxLayout) -> None:
        # The parts of the plan view this panel shows elsewhere (or not at all): the groups and the
        # conversion results are built once and their widgets placed in the steps below.
        hidden = QWidget()
        hidden_layout = QVBoxLayout(hidden)
        hidden_layout.addWidget(self._layers_step())  # the layer forms: no layers in this panel
        hidden_layout.addWidget(self._groups_step())
        hidden_layout.addWidget(self._convert_step())
        hidden.setVisible(False)
        self.review_button.setVisible(False)
        self.steps.addTab(_scroll(self._projects_step()), panels.ASSEMBLY_STEPS[panels.STEP_PROJECTS])
        self.steps.addTab(_scroll(self._differences_step()), panels.ASSEMBLY_STEPS[panels.STEP_DIFFERENCES])
        self.steps.addTab(self._plan_tabs(), panels.ASSEMBLY_STEPS[panels.STEP_PLAN])
        self.steps.addTab(self._checks_step(), panels.ASSEMBLY_STEPS[panels.STEP_ASSEMBLY_CHECKS])
        self.steps.addTab(_scroll(self._export_tab()), panels.ASSEMBLY_STEPS[panels.STEP_EXPORT])
        self.steps.currentChanged.connect(self.show_suggested_stem)
        layout.addWidget(self.steps, 1)
        layout.addWidget(hidden)

    # -- 1 Teemaprojektit ---------------------------------------------------------------------------

    def _projects_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.list_table = QTableWidget(0, len(LIST_HEADINGS))
        self.list_table.setHorizontalHeaderLabels(LIST_HEADINGS)
        self.list_table.verticalHeader().setVisible(False)
        self.list_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.list_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.list_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_table.setToolTip(LIST_HELP)
        header = self.list_table.horizontalHeader()
        header.setMinimumSectionSize(24)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setStretchLastSection(False)
        self._list_fitter = ColumnFitter(self.list_table, first=0.3)
        self.list_table.setMinimumHeight(130)
        self.list_table.itemSelectionChanged.connect(self._list_selected)
        layout.addWidget(self.list_table)
        self.note_view = _wrapped()
        self.note_view.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.note_view.setVisible(False)
        layout.addWidget(self.note_view)
        self.message_label = QLabel("Palaute kaavasuunnittelijalle")
        self.message_label.setToolTip(MESSAGE_HELP)
        layout.addWidget(self.message_label)
        self.message_field = QPlainTextEdit()
        self.message_field.setToolTip(MESSAGE_HELP)
        self.message_field.setMaximumHeight(80)
        self.message_field.textChanged.connect(self._message_edited)
        layout.addWidget(self.message_field)
        row = QHBoxLayout()
        row.addWidget(
            self._button(
                "Lisää teemaprojekteja…",
                self.add_files_dialog,
                "Lisää teemaprojekteja (*.kma.json) luetteloon, esim. jaetusta kansiosta.",
            )
        )
        row.addWidget(
            self._button(
                "Lisää kansiosta…",
                self.add_folder_dialog,
                "Lisää kansion kaikki teemaprojektit (ei alikansioita). Kootut kaavat, tekstimuunnokset ja "
                "palautustiedostot jätetään pois.",
            )
        )
        layout.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(self._button("Poista", self.remove_selected, "Poistaa valitut rivit luettelosta."))
        row.addWidget(
            self._button(
                "Päivitä luettelo",
                self.refresh_list,
                "Lukee teemaprojektien tilan tiedostoista uudelleen (esim. uuden luovutuksen jälkeen).",
            )
        )
        layout.addLayout(row)
        self.theme_json_button = self._button(
            "Vie teeman Ryhti-JSON…",
            self.export_theme_json,
            "Valitun teemaprojektin Ryhti-JSON ja raportti tarkistusta varten (tiedostonimen loppu "
            f"{plan.THEME_EXTRACT_SUFFIX}). Sitä ei toimiteta Ryhtiin. Teemaprojektia ei muuteta.",
        )
        layout.addWidget(self.theme_json_button)
        self.theme_json_result = _wrapped()
        self.theme_json_result.setOpenExternalLinks(True)
        self.theme_json_result.setVisible(False)
        layout.addWidget(self.theme_json_result)
        self._list_selected()
        layout.addWidget(
            self._button(
                "Kokoa avoimesta teemaprojektista",
                self.from_open_theme_project,
                "Ottaa paneelin Teemaprojekti tallennetun projektin luetteloon ilman tiedostoikkunaa ja yhdistää: "
                "kun teet koko kaavan itse, teet teemaprojektin kaikista teemoista ja kokoat sen tässä.",
            )
        )
        self.merge_button = self._button(
            "Yhdistä",
            self.merge_listed,
            "Yhdistää luettelon teemaprojektit kaavaksi. Yhdistäminen käyttää projekteihin tallennettuja "
            "kohteita; teemojen tasoja ei tarvita. Päivitä yhdistelmä säilyttää valintasi (kortit, kaavan tiedot, "
            "kirjaintunnukset ja omat korjauksesi).",
        )
        layout.addWidget(self.merge_button)
        self.list_state = _wrapped()
        layout.addWidget(self.list_state)
        self.check_notes = _wrapped()
        self.check_notes.setVisible(False)
        layout.addWidget(self.check_notes)
        layout.addWidget(QLabel("<b>Teemat</b>"))
        headings = ["Teema", "Teemaprojekti", "Kansalliset", "Kohteita"]
        self.themes_table = QTableWidget(0, len(headings))
        self.themes_table.setHorizontalHeaderLabels(headings)
        self.themes_table.verticalHeader().setVisible(False)
        self.themes_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.themes_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.themes_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.themes_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.themes_table.setToolTip(
            "Kootun kaavan teemat. Teemoja ei muokata täällä: ne tulevat teemaprojekteista. Kohteita: kohdetasojen "
            "kohteet (kopiot suluissa)."
        )
        header = self.themes_table.horizontalHeader()
        header.setMinimumSectionSize(24)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setStretchLastSection(False)
        self._themes_fitter = ColumnFitter(self.themes_table, first=0.34)
        layout.addWidget(self.themes_table)
        row = QHBoxLayout()
        label = QLabel("★ Pääteema")
        row.addWidget(label)
        self.main_combo = _combo()
        self.main_combo.activated.connect(self._main_chosen)
        row.addWidget(self.main_combo, 1)
        self.main_row = QWidget()
        self.main_row.setLayout(row)
        layout.addWidget(self.main_row)
        self.main_text = _wrapped()
        layout.addWidget(self.main_text)
        layout.addStretch(1)
        return page

    def entry_paths(self) -> list[Path]:
        return [Path(p) for p in self.entries]

    def selected_row(self) -> panels.AssemblyRow | None:
        """The one selected theme project of the list (None = none or several)."""
        rows = {index.row() for index in self.list_table.selectionModel().selectedRows()}
        if len(rows) != 1:
            return None
        n = rows.pop()
        return self.rows[n] if n < len(self.rows) else None

    def _list_selected(self) -> None:
        """The selected theme project's note in full and the field of the feedback to its planner."""
        row = self.selected_row()
        note = panels.note_text(row)
        self.note_view.setText("<dim>" + "<br>".join(_e(line) for line in note.splitlines()) + "</dim>")
        self.note_view.setVisible(bool(note))
        self._message_key = panels.message_key(row.path) if row is not None else ""
        self.message_field.blockSignals(True)
        self.message_field.setPlainText(self.messages.get(self._message_key, ""))
        self.message_field.blockSignals(False)
        merged = row is not None and self._message_key in self._merged_keys()
        self.message_field.setEnabled(merged)
        if row is None:
            placeholder = "Valitse yksi teemaprojekti luettelosta."
        elif not merged:
            placeholder = "Yhdistä ensin: palaute kirjoitetaan yhdistetyille teemaprojekteille."
        else:
            placeholder = (
                f"Vapaa teksti projektin {row.file} kaavasuunnittelijalle. Tallentuu kootun kaavan mukana ja "
                "lähtee havaintojen kanssa (4 Tarkistus)."
            )
        self.message_field.setPlaceholderText(placeholder)
        self.theme_json_button.setEnabled(row is not None)

    def ask_theme_json_folder(self) -> str:
        """The folder dialog (a wrapper for the tests)."""
        return QFileDialog.getExistingDirectory(
            self, "Vie teeman Ryhti-JSON kansioon", self.session.export_folder()
        )

    def export_theme_json(self) -> None:
        """*Vie teeman Ryhti-JSON…* (ADR-0032 K-2 a): the selected theme project as it is in its file."""
        row = self.selected_row()
        if row is None:
            self.session.notify("Valitse yksi teemaprojekti luettelosta.", warning=True)
            return
        if self.session.tasks:
            self.session.notify("Työ on käynnissä. Odota se ensin.", warning=True)
            return
        try:
            item = merge.load_theme_project(row.path)
        except merge.MergeError as error:
            self.session.notify(str(error), warning=True)
            return
        folder = self.ask_theme_json_folder()
        if not folder:
            return
        self.session.remember_export_folder(folder)
        kb = self.kb
        stem = workflow.dated_stem(item.stem)

        def work(task):
            check, _error = _geometry_check(kb, item.project, task.stopped)
            validation = plan.validate_local(kb, item.project)
            written = plan.export_plan(kb, item.project, Path(folder), stem, geometry=check)
            return validation, written

        self.session.start_task(
            "Kaavamääräysavustaja: teeman Ryhti-JSON", work, lambda t: self._theme_json_done(t, item.name)
        )

    def _theme_json_done(self, task, name: str) -> None:
        if task.error is not None:
            self.session.notify(
                f"Teeman Ryhti-JSONin vienti epäonnistui: {task.error}", warning=True, details=task.error_text
            )
            return
        validation, written = task.result
        links = "<br>".join(
            f'<a href="{p.resolve().as_uri()}">{_e(p.name)}</a>' for p in written.paths.values()
        )
        self.theme_json_result.setText(f"Teeman Ryhti-JSON viety ({_e(name)}):<br>{links}")
        self.theme_json_result.setVisible(True)
        verdict = "ei virheitä" if validation.ok else f"virheitä {validation.errors}"
        self.session.done(
            f"Teeman Ryhti-JSON viety ({name}): {verdict}.", next(iter(written.paths.values())).parent
        )

    def _merged_keys(self) -> set[str]:
        return {panels.message_key(m.file) for m in merge.merged_files(self.project)}

    def set_message(self, path: Path | str, text: str) -> None:
        """*Palaute kaavasuunnittelijalle* of a theme project (sent with the findings)."""
        key = panels.message_key(path)
        self.set_message_by_key(key, text)
        if key == self._message_key and self.message_field.toPlainText() != text:
            self.message_field.blockSignals(True)
            self.message_field.setPlainText(text)
            self.message_field.blockSignals(False)

    def _message_edited(self) -> None:
        if self._message_key:
            self.set_message_by_key(self._message_key, self.message_field.toPlainText())

    def set_message_by_key(self, key: str, text: str) -> None:
        """A draft is a change of the assembled plan (saved with it, format 15)."""
        before = self.messages.get(key, "")
        if text.strip():
            self.messages[key] = text
        else:
            self.messages.pop(key, None)
        if self.messages.get(key, "") != before and key in self._merged_keys():
            self.changed()

    def current_state(self) -> ConversionProject:
        """The drafts of the feedback are saved in the plan's merged theme projects."""
        state = super().current_state()
        panels.store_messages(state.plan_source, self.messages)
        return state

    def refresh_list(self) -> None:
        """The list as the files are now, the check of their differences and the merge button."""
        if not hasattr(self, "export_result"):
            return  # still building
        project = self.project
        merged = project if merge.is_merged(project) else None
        self.rows = panels.assembly_rows(self.entries, merged, self.main_used())
        table = self.list_table
        table.setRowCount(len(self.rows))
        for n, row in enumerate(self.rows):
            values = [row.file, row.themes, row.readiness, row.handed, row.state, row.note_shown]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == len(values) - 1 and row.note:
                    item.setToolTip(row.note)
                else:
                    item.setToolTip(f"{value}\n\n{row.tip}" if column else row.tip)
                item.setData(Qt.ItemDataRole.UserRole, row.path)
                if row.state in STATE_COLORS:
                    from qgis.PyQt.QtGui import QBrush, QColor

                    item.setBackground(QBrush(QColor(STATE_COLORS[row.state])))
                table.setItem(n, column, item)
        table.resizeRowsToContents()
        self._list_fitter.fit()
        self._list_selected()
        self.merge_button.setText("Päivitä yhdistelmä" if merged is not None else "Yhdistä")
        self.list_state.setText(f"<dim>{_e(panels.assembly_state_text(self.rows, merged))}</dim>")
        readable = [Path(r.path) for r in self.rows if r.state not in (panels.MISSING, panels.UNREADABLE)]
        notes: list[str] = []
        self.merge_check = None
        if readable:
            try:
                self.merge_check = self.check_theme_projects(readable)
                notes = [*self.merge_check.errors, *self.merge_check.notes]
            except merge.MergeError as error:
                notes = [str(error)]
        self.check_notes.setText(
            "<dim>" + "<br>".join(f"• {_e(n)}" for n in notes) + "</dim>" if notes else ""
        )
        self.check_notes.setVisible(bool(notes))
        self.fill_export()
        self.show_title()

    def add_paths(self, paths: list[Path | str]) -> int:
        """Theme projects to the list (the same file once). Returns how many were added."""
        before = len(self.entries)
        self.entries, again = panels.added_paths(self.entries, paths)
        added = len(self.entries) - before
        self.refresh_list()
        text = f"Luetteloon lisätty {added} teemaprojektia."
        if again:
            text += f" Jo luettelossa: {', '.join(again)}."
        if merge.is_merged(self.project) and added:
            text += " Päivitä yhdistelmä ottaa ne kaavaan."
        self.session.status.setText(text)
        return added

    def _projects_folder(self) -> str:
        return str(QgsSettings().value(SETTINGS + "teemaprojektikansio", "") or "")

    def _remember_projects_folder(self, folder: str | Path) -> None:
        QgsSettings().setValue(SETTINGS + "teemaprojektikansio", str(folder))

    def add_files_dialog(self) -> None:
        from kaavamaaraysavustaja.plugin import file_dialog

        paths = file_dialog.ask_files(
            self, "Lisää teemaprojekteja", self._projects_folder() or self.work_folder()
        )
        if paths:
            self._remember_projects_folder(Path(paths[0]).parent)
            self.add_paths([Path(p) for p in paths])

    def add_folder_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Lisää kansiosta", self._projects_folder())
        if folder:
            self._remember_projects_folder(folder)
            self.add_folder(Path(folder))

    def add_folder(self, folder: Path) -> int:
        """*Lisää kansiosta…* (K-6 a): the folder's theme projects."""
        found, skipped = panels.theme_projects_in(folder)
        added = self.add_paths(found)
        if skipped:
            self.session.status.setText(
                f"{self.session.status.text()} Ei teemaprojekteja: {'; '.join(skipped)}."
            )
        return added

    def remove_selected(self) -> None:
        chosen = {
            self.list_table.item(index.row(), 0).data(Qt.ItemDataRole.UserRole)
            for index in self.list_table.selectionModel().selectedRows()
        }
        self.remove_paths([Path(p) for p in chosen])

    def remove_paths(self, paths: list[Path]) -> None:
        keys = {str(Path(p).resolve()).casefold() for p in paths}
        kept = [p for p in self.entries if str(Path(p).resolve()).casefold() not in keys]
        removed = len(self.entries) - len(kept)
        self.entries = kept
        self.refresh_list()
        if removed:
            self.session.status.setText(
                f"Luettelosta poistettu {removed} teemaprojektia."
                + (" Päivitä yhdistelmä poistaa ne kaavasta." if merge.is_merged(self.project) else "")
            )

    def from_open_theme_project(self) -> bool:
        """*Kokoa avoimesta teemaprojektista* (K-2 a): the panel Teemaprojekti's saved project."""
        path, why = self.open_theme_project() if self.open_theme_project is not None else (None, "")
        if path is None:
            self.session.notify(
                why or "Avaa ja tallenna ensin teemaprojekti paneelissa Teemaprojekti.", warning=True
            )
            return False
        self.add_paths([path])
        return self.merge_listed()

    def merge_listed(self) -> bool:
        """*Yhdistä* or *Päivitä yhdistelmä*: the theme projects of the list."""
        if not self.entries:
            self.session.notify(
                "Lisää ensin teemaprojektit (Lisää teemaprojekteja… tai Lisää kansiosta…).", warning=True
            )
            return False
        if self.session.tasks:
            self.session.notify("Työ on käynnissä. Odota se ensin.", warning=True)
            return False
        if merge.is_merged(self.project):
            self.update_merge(self.entry_paths())
            return True
        return self.merge_theme_projects(self.entry_paths())

    def merge_theme_projects(self, paths: list[Path]) -> bool:
        """The first merge; settings imported before it give the plan information, the main
        theme, the order of the themes, the card answers and the letter codes (as ``kma kaava
        yhdista --asetukset``)."""
        try:
            items = merge.load_theme_projects(paths)
        except merge.MergeError as error:
            self.session.notify(str(error), warning=True)
            return False
        kb, given = self.kb, self.given
        extra: dict = {"main_theme": self.main_choice}
        if given is not None:
            extra = {
                "plan_values_given": dict(given.plan) or None,
                "main_theme": self.main_choice or given.source.main_theme or "",
                "decisions": list(given.decisions) or None,
                "overrides": dict(given.overrides) or None,
                "letter_codes": dict(given.letter_codes) or None,
                "theme_order": [t.name for t in given.source.themes if t.name] or None,
            }

        def work(task):
            result = merge.merge_projects(kb, items, transform=qlayers.transform_geojson, **extra)
            return result, _geometry_check(kb, result.project, task.stopped)

        self.session.start_task(
            "Kaavamääräysavustaja: teemaprojektien yhdistäminen", work, lambda t: self._merged(t, False)
        )
        return True

    def show_merged(self, result: merge.MergeResult, *, update: bool = False, check=None) -> None:
        super().show_merged(result, update=update, check=check)
        self.given = None
        self.entries = [m.file for m in merge.merged_files(self.project)]
        self.refresh_list()

    def show_merge_step(self) -> None:
        source = self.project.plan_source if self.project is not None else None
        open_cards = source is not None and any(q.answer is None for q in source.merge_questions)
        self.steps.setCurrentIndex(panels.STEP_DIFFERENCES if open_cards else panels.STEP_PROJECTS)

    def show_themes(self) -> None:
        """The themes of the assembled plan (not edited here) and the main theme."""
        if not hasattr(self, "themes_table"):
            return
        project = self.project
        source = project.plan_source if project is not None else None
        files = merge.theme_files(source)
        rows = (
            plan.theme_rows(
                self.kb,
                self.themes,
                self.main_used(),
                features=project.features if project is not None else None,
                data=self.data,
            )
            if self.themes
            else []
        )
        table = self.themes_table
        table.setRowCount(len(rows))
        for n, row in enumerate(rows):
            cells = [row.cells[role] for role in theme_roles.ROLES[1:]]
            count, copies = sum(c.count for c in cells), sum(c.copies for c in cells)
            values = [
                (row.label, row.tooltip),
                (
                    files.get(row.name, "").removesuffix(recovery.PROJECT_SUFFIX) or "–",
                    files.get(row.name, ""),
                ),
                (row.national, row.national_tip),
                (f"{count}" + (f" ({copies})" if copies else ""), f"{count} kohdetta, kopioita {copies}"),
            ]
            for column, (text, tip) in enumerate(values):
                item = QTableWidgetItem(text)
                item.setToolTip(tip or text)
                table.setItem(n, column, item)
        self._themes_fitter.fit()
        table.resizeRowsToContents()
        height = table.horizontalHeader().height() + 2 * table.frameWidth()
        height += sum(table.rowHeight(n) for n in range(table.rowCount()))
        table.setFixedHeight(max(height, 40))
        self.main_combo.blockSignals(True)
        self.main_combo.clear()
        self.main_combo.addItem("(pääteeman projekti)", "")
        for theme in self.themes:
            if theme.name:
                self.main_combo.addItem(theme.name, theme.name)
        self.main_combo.setCurrentIndex(max(0, self.main_combo.findData(self.main_choice)))
        self.main_combo.blockSignals(False)
        many = len(self.themes) > 1
        self.main_row.setVisible(many)
        self.main_text.setVisible(many)
        self.main_text.setText(
            f"<dim>{_e(plan.main_theme_text(self.themes, self.main_choice, self.main_used()))} Vahvista "
            "pääteema: siitä tulevat kaavan aluerajaus, nimi ja numero sekä kopioiden geometria.</dim>"
        )

    def _main_chosen(self, *_args) -> None:
        name = self.main_combo.currentData() or ""
        if self.set_main_theme(name) and merge.is_merged(self.project):
            self.update_merge(self.entry_paths())

    def _show_sources(self, source) -> tuple[list[str], list[str]]:
        """The themes of the assembled plan; the planners' layers are not added to the map."""
        self.themes = plan.dock_themes(source, theme_roles.role_words(self.kb))
        self.main_choice = source.main_theme or ""
        self.show_themes()
        return [], []

    def refresh_layers(self) -> None:
        self.show_themes()

    def _layers_missing(self) -> bool:
        return True  # the plan is always made of the objects saved in the theme projects (K-18)

    def _prepared_or_stored(self, srid: str | None = None):
        merged = self._merged_project()
        if merged is None:
            raise plan.PlanError("Yhdistä ensin teemaprojektit (1 Teemaprojektit).")
        return None, merge.stored_data(merged, self.settings)

    def convert(self, *_args, reread: bool = True) -> None:
        """Again from the saved objects (letter codes, plan level, *Korjaa kokoajana*); after
        importing card answers, the projects are merged again."""
        if self._merge_on_convert:
            self._merge_on_convert = False
            self.update_merge(self.entry_paths())
            return
        super().convert(reread=reread)

    # -- 2 Erot -------------------------------------------------------------------------------------

    def _differences_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.differences_text = _wrapped()
        layout.addWidget(self.differences_text)
        layout.addWidget(self.merge_cards)  # the cards of the conversion results
        layout.addWidget(self.notes_box)  # the data notes of the groups
        self.notes_box.setMinimumHeight(140)
        layout.addStretch(1)
        return page

    def show_differences(self) -> None:
        project = self.project
        source = project.plan_source if project is not None else None
        cards = len(source.merge_questions) if source is not None else 0
        notes = len(self.current_data_notes()) if project is not None else 0
        if project is None:
            text = "Yhdistä ensin teemaprojektit (1 Teemaprojektit)."
        elif not cards and not notes:
            text = "Teemaprojekteissa ei ole eroja eikä aineiston huomioita."
        else:
            text = (
                f"Kortteja {cards}, aineiston huomioita {notes}. Kortin vihjeessä ovat projektien tallennusajat; "
                "luovutusajat ja muistiinpanot ovat luettelon vihjeessä (1 Teemaprojektit)."
            )
        self.differences_text.setText(f"<dim>{_e(text)}</dim>")

    # -- 3 Kaava --------------------------------------------------------------------------------------

    def _plan_tabs(self) -> QWidget:
        self.plan_tabs = QTabWidget()
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(self._plan_step())
        layout.addWidget(self._national_map_box())
        layout.addWidget(self.missing_codes)
        layout.addWidget(self.codes_box)
        layout.addStretch(1)
        self.plan_scroll = _scroll(page)
        self.plan_tabs.addTab(self.plan_scroll, "Kaavan tiedot")
        fix = QWidget()
        fix_layout = QVBoxLayout(fix)
        fix_layout.setContentsMargins(0, 0, 0, 0)
        fix_layout.addWidget(_wrapped(f"<dim>⚠ {_e(FIX_HELP)}</dim>"))
        self.review = ReviewPanel(self.session)
        fix_layout.addWidget(self.review, 1)
        self.plan_tabs.addTab(fix, "Korjaa kokoajana")
        return self.plan_tabs

    def show_conversion_step(self) -> None:
        self.steps.setCurrentIndex(panels.STEP_PLAN)
        self.plan_tabs.setCurrentIndex(PLAN_INFO)

    def show_review_tab(self) -> None:
        self.steps.setCurrentIndex(panels.STEP_PLAN)
        self.plan_tabs.setCurrentIndex(PLAN_FIX)

    def go_to_letter_codes(self) -> None:
        self.show_conversion_step()
        self.plan_scroll.ensureWidgetVisible(self.codes_box)
        for n in range(self.codes.rowCount()):
            item = self.codes.item(n, 2)
            if item is not None and not item.text().strip() and item.data(Qt.ItemDataRole.UserRole):
                self.codes.setCurrentCell(n, 2)
                self.codes.setFocus()
                break

    def import_settings(self, imported: plan.PlanSettings, chosen: set[str]) -> plan.ImportNotice:
        """*Tuo asetukset…*: the plan information, the card answers, the letter codes and the
        policies (as ``kma kaava yhdista --asetukset``); the layers come from the theme projects.
        Before the first merge they wait for *Yhdistä*; after it the projects are merged again."""
        chosen = set(chosen) - {"tasot"}
        if self.project is None:  # as kma kaava yhdista --asetukset: the parts chosen
            given = copy.deepcopy(imported)
            if "kaava" not in chosen:
                given.plan = {}
            if "ratkaisut" not in chosen:
                given.decisions = []
            if "linjaukset" not in chosen:
                given.overrides = {}
            if "kirjaintunnukset" not in chosen:
                given.letter_codes = {}
            self.given = given
        self._merge_on_convert = True
        try:
            notice = super().import_settings(imported, chosen)
        finally:
            self._merge_on_convert = False
        if self._import_notice is not None:  # merged again instead of converted
            self._import_notice = None
            self.session.status.setText(plan.import_status(notice))
        return notice

    # -- 4 Tarkistus ----------------------------------------------------------------------------------

    def _checks_step(self) -> QWidget:
        self.check_tabs = QTabWidget()
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()  # Tarkista Sykellä is the only check to run (ADR-0030 3.3)
        row.addWidget(
            self._button(
                "Tarkista Sykellä",
                self.validate_syke,
                "Validoi kootun kaavan Sykellä (API-avain ja ympäristö: API-avaimet…) kirjoittamatta tiedostoja.",
            )
        )
        layout.addLayout(row)
        self.feedback_button = self._button(
            "Lähetä havainnot ja palaute…",
            self.send_feedback,
            FEEDBACK_HELP,
        )
        layout.addWidget(self.feedback_button)
        self.feedback_result = _wrapped()
        self.feedback_result.setVisible(False)
        layout.addWidget(self.feedback_result)
        self.national_note = _wrapped()
        self.national_note.setVisible(False)
        layout.addWidget(self.national_note)
        self.result = DimBrowser()
        self.result.setOpenLinks(False)  # kma:geometria opens the tab Geometria, files open outside
        self.result.anchorClicked.connect(self._result_link)
        self.result.setMinimumHeight(160)
        layout.addWidget(self.result, 1)
        layout.addWidget(QLabel("<b>Säännöt vakavuuksittain</b>"))
        self.checks.setMinimumHeight(180)
        layout.addWidget(self.checks, 1)
        self.check_tabs.addTab(page, "Säännöt ja Syke")
        self.check_tabs.addTab(self._geometry_step(), "Geometria")
        self.check_tabs.addTab(self._json_tab(), "Ryhti-JSON")
        self.check_tabs.currentChanged.connect(self.show_json)
        return self.check_tabs

    # The tab Ryhti-JSON (ADR-0032 part E): made when it is looked at, as a plan is large.

    def _json_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        row.addWidget(QLabel("Näytä:"))
        self.json_scope = _combo()
        self.json_scope.activated.connect(self.show_json)
        row.addWidget(self.json_scope, 1)
        row.addWidget(self._button("Kopioi", self.copy_json, "Kopioi näkyvä Ryhti-JSON leikepöydälle."))
        layout.addLayout(row)
        self.json_note = _wrapped()
        layout.addWidget(self.json_note)
        self.json_view = QPlainTextEdit()
        self.json_view.setReadOnly(True)
        self.json_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.json_view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        layout.addWidget(self.json_view, 1)
        return page

    def show_json(self, *_args) -> None:
        if not hasattr(self, "json_view") or self.check_tabs.currentIndex() != CHECK_JSON:
            return
        project = self.project
        if project is None or project.plan is None:
            self.json_scope.clear()
            self.json_view.clear()
            self.json_note.setText("<dim>Yhdistä ensin teemaprojektit (1 Teemaprojektit).</dim>")
            return
        chosen = self.json_scope.currentData() or ""
        choices = [("", "Koko kaava")]
        for unit in project.units:
            code = unit.proposal.letter_code if unit.proposal else None
            choices.append((unit.id, " ".join(x for x in (code, unit.heading or unit.id) if x)))
        self._set_items(self.json_scope, choices, chosen if any(c == chosen for c, _ in choices) else "")
        text, note = plan.json_view(self.kb, project, self.json_scope.currentData() or "")
        self.json_note.setText(f"<dim>{_e(note)}</dim>")
        self.json_view.setPlainText(text)

    def show_checks(self) -> None:
        super().show_checks()
        self.show_json()

    def copy_json(self) -> None:
        if self.json_view.toPlainText():
            QApplication.clipboard().setText(self.json_view.toPlainText())
            self.session.status.setText("Ryhti-JSON kopioitu leikepöydälle.")

    def show_geometry_step(self) -> None:
        self.steps.setCurrentIndex(panels.STEP_ASSEMBLY_CHECKS)
        self.check_tabs.setCurrentIndex(CHECK_GEOMETRY)

    # The column Teemaprojekti (part R4): whose objects or groups a result concerns.

    def line_owners(self, lines: list) -> list[str] | None:
        project = self.project
        return [panels.line_projects(project, line) for line in lines] if merge.is_merged(project) else None

    def issue_owner(self, issue) -> str:
        project = self.project
        return panels.issue_projects(project, issue) if merge.is_merged(project) else ""

    def feedback_pairs(self) -> list:
        """The feedback of the assembled plan by theme project (``core/panels.py``)."""
        saved = self.tracker.saved_path
        return panels.feedback(
            self.kb,
            self.project,
            lines=self.current_check_lines(),
            geometry_check=self.geometry_check,
            plan_file=str(saved) if saved is not None else "",
            tool_version=__version__,
            knowledge_version=self.kb.version,
            messages=self.messages,
        )

    def confirm_feedback(self, question: str) -> bool:
        """Asked before the feedback is written (K-7 a; the smoke test replaces it)."""
        from qgis.PyQt.QtWidgets import QMessageBox

        answer = QMessageBox.question(
            self,
            "Lähetä havainnot ja palaute",
            question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def send_feedback(self) -> list[Path]:
        """*Lähetä havainnot ja palaute…*: the assembler's text and the tool's findings into
        ``<teemaprojekti>.kokoajalta.json`` next to each theme project (the only file the assembly
        writes there; the projects are not touched). Shown first, as the earlier is replaced."""
        project = self.project
        if not merge.is_merged(project):
            self.session.notify("Yhdistä ensin teemaprojektit (1 Teemaprojektit).", warning=True)
            return []
        if self.session.tasks:
            self.session.notify("Työ on käynnissä. Odota se ensin.", warning=True)
            return []
        check = self.geometry_check
        stale = check is not None and geometry.is_stale(self.kb, project, check)
        pairs = self.feedback_pairs()
        if not self.confirm_feedback(panels.feedback_question(pairs)):
            self.session.status.setText("Havaintoja ja palautetta ei lähetetty.")
            return []
        try:
            written = panels.write_feedback(pairs)
        except OSError as error:
            self.session.notify(f"Havaintoja ja palautetta ei voitu kirjoittaa: {error}", warning=True)
            return []
        lines = [
            f"<b>Havainnot ja palaute lähetetty {len(written)} teemaprojektille</b> "
            f"({_e(panels.fi_time(pairs[0][1].created))}):"
        ]
        lines += [
            f"• {_e(fb.project)}: havainnot {_e(panels.feedback_count_text(fb))}"
            + (", palaute" if fb.message else ", ei palautetta")
            + f" → {_e(panels.feedback_path(path).name)}"
            for path, fb in pairs
            if panels.feedback_path(path) in written
        ]
        missing = [fb.project for path, fb in pairs if panels.feedback_path(path) not in written]
        if missing:
            lines.append(f"⚠ Ei kirjoitettu (kansiota ei löydy): {_e(', '.join(missing))}")
        if check is None or stale:
            lines.append(
                "⚠ Geometriaa ei ole tarkistettu tai tarkistus on vanhentunut: geometrian havaintoja ei ole. "
                "Tarkista geometria ja lähetä havainnot uudelleen."
            )
        self.feedback_result.setText("<dim>" + "<br>".join(lines) + "</dim>")
        self.feedback_result.setVisible(True)
        self.session.done(
            "Havainnot ja palaute lähetetty: "
            f"{panels.feedback_summary([p for p in pairs if panels.feedback_path(p[0]) in written])}."
        )
        return written

    # -- 5 Vienti -------------------------------------------------------------------------------------

    def _export_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.srid = _combo()
        self.srid.setToolTip(
            "Ryhdin sallimat järjestelmät. Oletus 3067 (ETRS-TM35FIN). Tallennetut geometriat muunnetaan QGISissa."
        )
        form.addRow("Koordinaattijärjestelmä", self.srid)
        row = QHBoxLayout()
        self.folder = QLineEdit()
        row.addWidget(self.folder, 1)
        row.addWidget(self._button("Valitse…", self.choose_folder))
        form.addRow("Kansio", row)
        self.stem = QLineEdit()
        self.stem.setToolTip("Tiedostonimen alku; oletus kaavan nimestä.")
        form.addRow("Tiedostonimen alku", self.stem)
        layout.addLayout(form)
        self.overwrite = QCheckBox("Korvaa samannimiset tiedostot (kysytään ensin)")
        layout.addWidget(self.overwrite)
        self.syke = QCheckBox("Validoi myös Sykellä (API-avain)")
        layout.addWidget(self.syke)
        layout.addWidget(QLabel("<b>Vietävät tiedostot</b>"))
        self.export_ryhti = QCheckBox("Ryhti-JSON (toimitettava kaava, .ryhti.json)")
        self.export_ryhti.setChecked(True)
        self.export_ryhti.setEnabled(False)  # always
        layout.addWidget(self.export_ryhti)
        self.export_report = QCheckBox("Raportti (Markdown ja HTML)")
        self.export_report.setChecked(True)  # K-9 a: optional, on by default
        self.export_report.setToolTip(
            "Kootun kaavan koonti: teemaprojektit ja niiden versiot, tarkistukset, Syken tulos (kun validoit "
            "viennin yhteydessä), havainnot ja palaute teemaprojekteille, korttien valinnat ja korjaukset. "
            "Valinnainen asiakirja kaavan aineistoksi."
        )
        layout.addWidget(self.export_report)
        self.export_arho = QCheckBox("Arho-kirjasto (kaavamääräysryhmät, .arho.yaml)")
        self.export_arho.setToolTip(
            "Kootun kaavan kaavamääräysryhmät Arhon kirjastoksi (sama muoto kuin tekstimuunnoksen viennissä). "
            "Ryhmät, joissa on sääntövirheitä, jätetään pois."
        )
        layout.addWidget(self.export_arho)
        self.export_templates = QCheckBox("Kaavakohdepohjat (Arho, _pohjat.yaml)")
        self.export_templates.setToolTip(
            "Pohja kutakin kohdetyyppiä ja kaavamääräysryhmää kohden Arhon kaavakohdepohjien kirjastoksi."
        )
        layout.addWidget(self.export_templates)
        layout.addWidget(
            _wrapped(
                "<dim>Muunnosprojektia ei viedä: tallenna kokoaminen painikkeella Tallenna. Samannimisiä "
                "tiedostoja ei korvata: nimeen lisätään numero.</dim>"
            )
        )
        self.extract_note = _wrapped()  # never a theme extract here
        self.extract_note.setVisible(False)
        layout.addWidget(self.extract_note)
        self.export_notes = _wrapped()
        self.export_notes.setVisible(False)
        layout.addWidget(self.export_notes)
        layout.addWidget(self._button("Vie", self.export, "Kirjoittaa kaavasuunnitelman kansioon."))
        self.export_result = DimBrowser()
        self.export_result.setOpenLinks(False)
        self.export_result.anchorClicked.connect(self._result_link)
        self.export_result.setMinimumHeight(160)
        layout.addWidget(self.export_result, 1)
        self.fill_export()
        return page

    def export_formats(self) -> tuple[str, ...]:
        """The check boxes of 5 Vienti (ADR-0030 3.11)."""
        chosen = ["ryhti"]
        if self.export_report.isChecked():
            chosen += list(plan.REPORT_EXPORTS)
        if self.export_arho.isChecked():
            chosen.append("arho")
        if self.export_templates.isChecked():
            chosen.append("pohjat")
        return tuple(chosen)

    def fill_export(self) -> None:
        super().fill_export()
        if not hasattr(self, "export_notes"):
            return
        notes = panels.export_notes(self.rows, self.project)
        self.export_notes.setText(
            "<dim>" + "<br>".join(f"⚠ {_e(n)}" for n in notes) + "</dim>" if notes else ""
        )
        self.export_notes.setVisible(bool(notes))

    def _done(self, task) -> None:
        super()._done(task)
        if task.error is not None:
            return
        if task.result[1] is not None:  # written
            self.export_result.setHtml(self.result.toHtml())
            self.steps.setCurrentIndex(panels.STEP_EXPORT)
        else:
            self.steps.setCurrentIndex(panels.STEP_ASSEMBLY_CHECKS)
            self.check_tabs.setCurrentIndex(CHECK_RULES)

    # -- the title row and the hooks of the plan view ------------------------------------------------

    def show_title(self) -> None:
        if not hasattr(self, "title_row") or not hasattr(self, "tracker"):
            return
        saved = self.tracker.saved_path
        file = saved.name if saved is not None else "ei tallennettu"
        unsaved = " ● tallentamaton" if self.tracker.has_unsaved else ""
        count = len(self.entries)
        self.title_row.setText(
            f"<b>Kaavan kokoaminen</b> · tulos: kaavasuunnitelman Ryhti-JSON<br><dim>{_e(file)}{_e(unsaved)} · "
            f"teemaprojekteja {count}</dim>"
        )

    def has_work(self) -> bool:
        return self.project is not None

    def save_project(self, path: Path) -> Path | None:
        if not merge.is_merged(self.project):
            self.session.notify(
                "Yhdistä ensin teemaprojektit: koottu kaava tallennetaan yhdistämisen jälkeen.", warning=True
            )
            return None
        return super().save_project(path)

    def changed(self, *_args) -> None:
        super().changed()
        self.show_title()

    def _saved(self, path: Path | None) -> None:
        super()._saved(path)
        self.show_title()

    def discard_changes(self) -> None:
        super().discard_changes()
        self.show_title()

    def after_project(self) -> None:
        super().after_project()
        self.show_differences()
        self.show_title()

    def opened_step(self, converted: bool) -> int:
        return panels.STEP_PROJECTS

    def open_project(
        self, project: ConversionProject, path: Path | None = None, *, unsaved: bool = False
    ) -> bool:
        """Only assembled plans: a theme project is added to the list instead, or opened in its
        own panel (``core/panels.py``, ``project_role``)."""
        if panels.project_role(project) != self.role:
            return super().open_project(project, path, unsaved=unsaved)
        self.geometry_check = None
        self.syke_result = None
        opened = super().open_project(project, path, unsaved=unsaved)
        if opened:
            self.entries = [m.file for m in merge.merged_files(self.project)]
            self.messages = panels.saved_messages(project)  # the drafts saved with the plan
            self.refresh_list()
            self.session.status.setText(
                f"Koottu kaava avattu: {len(self.entries)} teemaprojektia. {merge.update_text(self.project)}"
            )
        return opened

    def new_project(self) -> bool:
        """*Uusi*: an empty assembly (unsaved changes ask first)."""
        if self.session.tasks:
            self.session.notify("Työ on käynnissä. Keskeytä tai odota se ensin.", warning=True)
            return False
        if not self.ask_save_changes():
            return False
        self.forget_plan()
        self.review.clear()
        self.session.status.setText("Uusi kaavan kokoaminen.")
        return True

    def reset(self) -> None:
        self.entries = []
        self.given = None
        self.messages = {}
        super().reset()
        if hasattr(self, "list_table"):
            self.refresh_list()
            self.show_differences()

    def _reset_views(self) -> None:
        super()._reset_views()
        self.export_result.clear()
        self.theme_json_result.setVisible(False)
        self.show_json()
        if hasattr(self, "feedback_result"):
            self.feedback_result.clear()
            self.feedback_result.setVisible(False)


class AssemblyPanel(QDockWidget):
    """The QGIS panel (Näytä → Paneelit) with its own session and project."""

    def __init__(self, iface=None, parent=None):
        super().__init__(TITLE, parent)
        self.setObjectName(OBJECT_NAME)
        self.iface = iface
        self.page: AssemblyPage | None = None
        self.session = PanelSession(
            self,
            iface,
            title=TITLE,
            host=_AssemblyHost(self),
            unsaved_text=f"<dim><b>{recovery.UNSAVED}</b> kaavan kokoamisessa</dim>",
            unsaved_tip=(
                "Tallenna työkalurivillä. Muutokset tallentuvat myös palautustiedostoon, joka tarjotaan, jos QGIS "
                "suljetaan kesken."
            ),
        )
        root = QWidget()
        layout = QVBoxLayout(root)
        self.setWidget(root)
        try:
            from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

            self.session.use_knowledge(KnowledgeBase.load())
        except Exception as error:  # noqa: BLE001 - shown to the user
            self.session.kb = None
            layout.addWidget(_wrapped(f"<b>Tietopohjaa ei voitu ladata:</b> {_e(error)}"))
            return
        self.page = AssemblyPage(self.session)
        layout.addWidget(self.page, 1)
        row = QHBoxLayout()
        row.addWidget(self.session.progress, 1)
        row.addWidget(self.session.cancel_button)
        layout.addLayout(row)
        layout.addWidget(self.session.status)
        layout.addWidget(self.session.unsaved)
        self.page.connect_qgis()  # removed in shutdown
        self._list_timer = QTimer(self)  # the list again when the panel is shown (new handovers)
        self._list_timer.setSingleShot(True)
        self._list_timer.setInterval(200)
        self._list_timer.timeout.connect(self.page.refresh_list)
        self.visibilityChanged.connect(lambda visible: visible and self._list_timer.start())

    @property
    def kb(self):
        return self.session.kb

    @property
    def project(self) -> ConversionProject | None:
        return self.session.project

    @property
    def status(self) -> QLabel:
        return self.session.status

    @property
    def review(self) -> ReviewPanel | None:
        return self.page.review if self.page is not None else None

    def offer_recovery(self) -> None:
        if self.page is not None:
            self.page.offer_recovery()

    def shutdown(self) -> None:
        """Plugin unload: tasks cancelled, unsaved changes to the recovery file, the QGIS
        project's signals and the close filter removed."""
        if self.page is not None:
            self._list_timer.stop()
        self.session.cancel()
        if self.page is not None:
            self.page.write_recovery_now()
            self.page.disconnect_qgis()
