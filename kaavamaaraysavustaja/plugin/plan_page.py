"""The plan view of the panels (ADR-0025, 4B; ADR-0028; ADR-0029): the base of the panels
Teemaprojekti (``plugin/theme_project_panel.py``) and Kaavan kokoaminen
(``plugin/assembly_panel.py``). Until 0.13.1 it was the dock's tab *Kaava aineistosta*.

The parts the panels place in their own steps: the theme table (the source themes with their
layers by role, the common fields, the national planning themes and the main theme; one-map data
is one theme), the groups (feature counts and themes, the copies, the general regulations by
theme, near-same texts K16, the data notes, selecting a group's features and their copies on the
map), the conversion results (rule results by severity, letter codes, the cards of the theme
projects' differences), the plan information, the geometry checks (R-32–R-35 and Syke's
geometry findings, the temporary map layers and the fixes for the export, ADR-0025 part 4C) and
the checks, the Syke validation and the export. The logic is in ``core/plan.py`` and
``core/merge.py``; the QGIS layers are read in ``linking/layers.py``. The view uses its panel's
session (``plugin/session.py``, ADR-0029 part R1): the project, decisions, drafts, policy
choices, notices and the work in ``QgsTask``s (``start_task``).
"""

from __future__ import annotations

import copy
import html
import time
from datetime import date
from pathlib import Path

from qgis.PyQt.QtCore import QCoreApplication, QEvent, QEventLoop, QObject, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QBrush, QColor, QDesktopServices
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja.core import geometry, merge, national_map, panels, plan, recovery, workflow
from kaavamaaraysavustaja.core import themes as theme_roles
from kaavamaaraysavustaja.core.model import ConversionProject, PlanSource, themes_of
from kaavamaaraysavustaja.linking import geometry as qgeometry
from kaavamaaraysavustaja.linking import layers as qlayers
from kaavamaaraysavustaja.linking import national_map as qnational
from kaavamaaraysavustaja.plugin.widgets import DimBrowser, help_label
from kaavamaaraysavustaja.plugin.widgets import wrapped as _wrapped

NONE = "(ei valittu)"
INTRO = (
    "Tee koko kaava paikkatietoaineistosta: kokoa aineiston teemat ja niiden tasot, kokoa kohteiden "
    "kaavamääräykset ryhmiksi, tarkista muunnos ja vie kaava Ryhti-JSONina. Vaiheet etenevät "
    "vasemmalta oikealle."
)
THEMES_HELP = (
    "Teema on yksi aineiston kartta (esim. Viherverkko) tasoineen: rajaus ja sen yleismääräykset sekä "
    "aluevaraukset, täydentävät aluekohteet, viivat ja pisteet. Yhden kartan aineisto on yksi teema. "
    "Solussa on tason kohdemäärä; solun valikosta voit vaihtaa tason tai valita tason omat kentät."
)
MAIN_THEME_HELP = (
    "Pääteeman aluevaraustasolla ovat kaikki aluevaraukset (myös muiden teemojen). Kaavan aluerajaus, "
    "nimi ja numero tulevat sen rajaustasolta, ja saman kohteen kopioista sen kohde on vietävä kohde. "
    "Pääteema päätellään aineistosta, jos et valitse sitä."
)
BOUNDARY_FIELD_LABELS = [
    ("name_field", "Kaavan nimi"),
    ("number_field", "Kaavanumero"),
    ("general_title_field", "Yleismääräysten otsikko"),
    ("general_text_field", "Yleismääräysten teksti"),
]
PROJECT_HELP = (
    "<b>Projekti</b> on koko työ saman kaavan jatkamiseen: valinnat, muunnoksen tulos (ryhmät ja "
    "kaavakohteet), Muokkaa-välilehden muutokset ja kielimallin vastaukset."
)
SETTINGS_HELP = (
    "<b>Asetukset</b> ovat uudelleen käytettävä ”resepti” toisen kaavan pohjaksi: tasot ja kentät, kaavan "
    "tiedot, linjaukset, ratkaisut ja kirjaintunnukset ilman muunnoksen tulosta. Muunnos ajetaan uudelleen, "
    "eivätkä Muokkaa-välilehden muutokset siirry."
)
TOOLS_HELP = (
    "Tallenna tallentaa projektin: koko työ tuloksineen saman kaavan jatkamiseen. Painikkeiden nuolista "
    "voit tallentaa tai avata vain kaavan asetukset: uudelleen käytettävä ”resepti” (valinnat ilman tulosta) toisen "
    "kaavan pohjaksi; Muokkaa-välilehden muutokset eivät siirry."
)
NATIONAL_MAP_HELP = (
    "Tekee karttatasojen alkuun ryhmän Kansallinen kaava: muunnetun kaavan kaavakohteet neljällä "
    "väliaikaisella tasolla, piirrettynä kaavamääräysten koodien mukaan Arhon tyyleillä. Kohde, jonka "
    "koodiyhdistelmälle ei ole tyyliä, on harmaa. Tasot päivittyvät jokaisen muunnoksen jälkeen. "
    "Poista ryhmä karttatasoista, kun et tarvitse sitä. Tiedostoja ei synny."
)
SEVERITY_COLORS = {"virhe": "#fde0dd", "varoitus": "#fff3cd"}
GEOMETRY_PROJECT_COLUMN = 3  # Teemaprojekti: shown in the assembly (ADR-0029 part R4)
GEOMETRY_HELP = (
    "Tarkistus koskee vietäviä geometrioita (viennin koordinaatisto, millimetripyöristys). Raja on Syken "
    "testiympäristön mukainen: alle 1 cm:n rako, päällekkäisyys tai ylitys hyväksytään. Valitse rivi: kohde "
    "valitaan lähdetasolla ja kartta siirtyy virheeseen. Kun muutat lähdetasoa, kokoa ja muunna kaava "
    "uudelleen (2 Määräykset): tarkistus käyttää muunnoksessa luettuja geometrioita."
)
GENERAL_ROLE = int(Qt.ItemDataRole.UserRole) + 2  # a row of a general regulation group
GENERAL_CODE_TIP = "Yleismääräysryhmällä ei ole Ryhdissä kirjaintunnusta."
THEMES_SHORT = (
    "Teema on yksi aineiston kartta tasoineen. Solun valikosta voit vaihtaa tason tai valita sen kentät."
)
GEOMETRY_SHORT = (
    "Valitse rivi: kohde valitaan lähdetasolla ja kartta siirtyy virheeseen. Kun muutat lähdetasoa, kokoa ja "
    "muunna kaava uudelleen."
)
RECOVERY_DELAY_MS = 2000  # a change writes the recovery file after this pause (T-28 H6)


def recovery_folder() -> Path:
    """``<QGIS profile>/kaavamaaraysavustaja/palautus``; the smoke tests point it to a temporary
    folder with ``KMA_PALAUTUSKANSIO``."""
    import os

    from qgis.core import QgsApplication

    override = os.environ.get("KMA_PALAUTUSKANSIO")
    if override:
        return Path(override)
    return Path(QgsApplication.qgisSettingsDirPath()) / "kaavamaaraysavustaja" / "palautus"


class CloseGuard(QObject):
    """Event filter of QGIS's main window: closing with unsaved changes (each panel's project, the
    templates) asks *Tallenna… / Älä tallenna / Peruuta*; *Peruuta* keeps QGIS open (T-28 H6,
    layer 4). ``ask`` returns whether to close."""

    def __init__(self, ask, window):
        super().__init__(window)
        self.ask = ask
        self.window = window

    def eventFilter(self, obj, event):  # noqa: N802 (Qt API name)
        if obj is self.window and event.type() == QEvent.Type.Close and not self.ask():
            event.ignore()
            return True
        return False


class RowFitter(QObject):
    """Fits the row heights of a table with wrapped text whenever its width changes (the
    narrow dock: the description column stretches only after the table is shown)."""

    def __init__(self, table):
        super().__init__(table)
        self.table = table
        table.setTextElideMode(Qt.TextElideMode.ElideNone)
        table.viewport().installEventFilter(self)

    def eventFilter(self, obj, event):  # noqa: N802 (Qt API name)
        if event.type() == QEvent.Type.Resize:
            QTimer.singleShot(0, self.table.resizeRowsToContents)
        return False


class ColumnFitter(QObject):
    """Fits the columns of a table into its width (the narrow dock): the first column gets the
    share ``first`` of the width, the others share the rest evenly; the full texts are in the tips."""

    def __init__(self, table, first: float):
        super().__init__(table)
        self.table = table
        self.first = first
        table.viewport().installEventFilter(self)

    def eventFilter(self, obj, event):  # noqa: N802 (Qt API name)
        if event.type() == QEvent.Type.Resize:
            self.fit()
        return False

    def fit(self) -> None:
        shown = [c for c in range(self.table.columnCount()) if not self.table.isColumnHidden(c)]
        width = self.table.viewport().width()
        if len(shown) < 2 or width <= 0:
            return
        first = int(width * self.first)
        rest = (width - first) // (len(shown) - 1)
        self.table.setColumnWidth(shown[0], width - rest * (len(shown) - 1))
        for column in shown[1:]:
            self.table.setColumnWidth(column, rest)


def _e(text) -> str:
    return html.escape(str(text if text is not None else ""))


def _combo() -> QComboBox:
    combo = QComboBox()
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(14)
    return combo


def _field_combo(fields: list[str], chosen: str | None) -> QComboBox:
    combo = _combo()
    combo.addItem(NONE, None)
    for name in fields:
        combo.addItem(name, name)
    combo.setCurrentIndex(max(0, combo.findData(chosen)) if chosen else 0)
    return combo


def _scroll(widget: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(widget)
    return scroll


class PlanPage(QWidget):
    """The plan view of a panel. The panels are subclasses that build their own steps
    (:meth:`_add_steps`): Teemaprojekti (``theme_role``, ADR-0029 part R2) and Kaavan kokoaminen
    (ADR-0029 part R3)."""

    role = panels.THEME_ROLE  # the projects this page opens (core/panels.py, project_role)
    theme_role = False  # the panel Teemaprojekti: always a theme project, no merging
    can_export = True  # the panel has the export form (not Teemaprojekti, ADR-0032 K-2 a)
    intro_text = INTRO
    work_where = "Kaavan muunnoksessa"  # the question of unsaved changes
    work_what = "Kaavan muunnoksen"  # the notice of the recovery file
    panel_where = "paneelin"
    recovery_subfolder = ""  # the panel's own recovery files (ADR-0029)
    sidecar_kind = ""  # the file next to the QGIS project: <qgis-projekti>[.kind].kma.json
    qgis_key = recovery.QGIS_KEY  # its key in the QGIS project

    def __init__(self, session):
        super().__init__()
        self.session = session  # the panel's session (plugin/session.py, ADR-0029 R1)
        self.kb = session.kb
        self.settings = plan.PlanSettings(PlanSource(), plan.default_plan_settings(self.kb))
        self.settings.source.theme_project = self.theme_role
        # Opens a project of another role in its own panel (the plugin sets it): (role, path) → opened.
        self.open_elsewhere = None
        # (ISO date, ok, the number of the other findings) of the latest Syke check
        self.syke_result: tuple[str, bool, int] | None = None
        self.syke_digest = ""  # the plan the Syke check was of (``geometry.check_digest``)
        self._check_lines: tuple[int, list] | None = None  # (id of the project, plan.check_lines)
        self.data: plan.SourceData | None = None  # the features as last read
        self.grouping: plan.Grouping | None = None
        # Step 1: the themes as the user edits them (ADR-0028) and the main theme choice.
        self.themes: list = []
        self.main_choice = ""
        self.gathered_main = ""  # inferred when the features were read
        self.infos: list[plan.LayerInfo] = []
        self._qgis_layers: dict = {}
        self._read_themes: list | None = None  # the themes when the features were read
        self._read_as: tuple | None = None  # (main theme choice, srid, themes compared) of the reading
        self.data_notes: list[str] | None = None  # aineiston huomiot of the latest reading
        self.boundary_diffs: tuple[list, str] | None = None  # (differences, main) of the latest reading
        self.merge_groups: list[tuple[plan.MergeView, QButtonGroup]] = []
        self.buttons: list[QPushButton] = []
        self.suggestions: dict[str, plan.LetterCodeSuggestion] = {}  # of the letter code table
        self.geometry_check: geometry.GeometryCheck | None = None  # tab 5 Geometria
        self._merged_base: ConversionProject | None = None  # a merged plan (ADR-0028 T3)
        self.merge_card_groups: list = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._import_notice: plan.ImportNotice | None = None  # waits for the re-run after importing
        top = self._top_layout(layout)
        intro = _wrapped(f"<dim>{_e(self.intro_text)}</dim>")
        top.addWidget(intro)
        # Unsaved changes and the recovery file (T-28 H6, logic in core/recovery.py).
        self.tracker = recovery.ChangeTracker()
        self.saving = False  # a project file is being written in the background
        self.recovery_written: Path | None = None
        self._recovery_timer = QTimer(self)
        self._recovery_timer.setSingleShot(True)
        self._recovery_timer.setInterval(RECOVERY_DELAY_MS)
        self._recovery_timer.timeout.connect(self.write_recovery_now)
        self._close_guard: CloseGuard | None = None
        self._qgis_connected = False
        # The tools above the steps (ADR-0030 3.12): Uusi (the panels add it), Avaa… and Tallenna
        # with Tallenna nimellä…; only the settings are in the buttons' menus (ADR-0032 part C).
        tools = QGridLayout()
        self.save_button = QToolButton()
        self.save_button.setText("Tallenna")
        self.save_button.setToolTip(
            f"{PROJECT_HELP}<br><br>Tallenna kirjoittaa projektin (*.kma.json). Ensimmäisellä kerralla "
            "kysytään nimi, sen jälkeen tallennetaan samaan tiedostoon. Nuolesta Tallenna nimellä… ja "
            f"Tallenna vain kaavan asetukset….<br><br>{SETTINGS_HELP}"
        )
        self.save_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.save_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.save_button.clicked.connect(lambda *_: self.save(background=True))
        menu = QMenu(self.save_button)
        self.save_as_action = menu.addAction("Tallenna nimellä…")
        self.save_as_action.triggered.connect(lambda *_: self.save_as(background=True))
        self.save_settings_action = menu.addAction("Tallenna vain kaavan asetukset…")
        self.save_settings_action.triggered.connect(self.save_settings_as)
        self.save_button.setMenu(menu)
        self.buttons.append(self.save_button)
        self.open_button = QToolButton()
        self.open_button.setText("Avaa…")
        self.open_button.setToolTip(
            f"{PROJECT_HELP}<br><br>Avaa projektin (*.kma.json) tai palautustiedoston (*.palautus.json). Avaus "
            "korvaa näkymän sisällön; tallentamattomista muutoksista kysytään ensin.<br><br>"
            f"{SETTINGS_HELP}<br><br>Nuolesta Avaa vain kaavan asetukset… (asetustiedostosta *.yaml tai projektista): "
            "ensin yhteenveto, ja valitset rasteilla, mitkä osat otetaan käyttöön (esim. pelkät "
            "kirjaintunnukset toisesta kaavasta). Omia valintojasi ei korvata. Asetustiedosto avautuu aina "
            "asetuksina."
        )
        self.open_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.open_button.clicked.connect(lambda *_: self.open_file())
        open_menu = QMenu(self.open_button)
        self.open_settings_action = open_menu.addAction("Avaa vain kaavan asetukset…")
        self.open_settings_action.triggered.connect(lambda *_: self.open_file(panels.SAVE_SETTINGS))
        self.open_button.setMenu(open_menu)
        self.buttons.append(self.open_button)
        tools.addWidget(self.open_button, 0, 1)
        tools.addWidget(self.save_button, 0, 2)
        self._add_tools(tools)  # Uusi first (column 0)
        for column in range(3):
            tools.setColumnStretch(column, 1)
        for button in self.buttons[1:]:
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        top.addLayout(tools)
        self.tools_help = _wrapped(f"<dim>{TOOLS_HELP}</dim>")
        top.addWidget(self.tools_help)
        self.steps = QTabWidget()
        self._add_steps(layout)
        self.refresh_layers()

    def _top_layout(self, layout: QVBoxLayout) -> QVBoxLayout:
        """Where the intro and the tools go (the panel Teemaprojekti: a part that collapses)."""
        self._add_header(layout)
        return layout

    def _add_header(self, layout: QVBoxLayout) -> None:
        """Above the intro."""

    def _add_tools(self, tools: QGridLayout) -> None:
        """More tools on the rows of the project (the panel Teemaprojekti: *Uusi*)."""

    def _add_steps(self, layout: QVBoxLayout) -> None:
        """The steps of the panel, made of the parts below (``self.steps``)."""
        raise NotImplementedError

    def show_geometry_step(self) -> None:
        """The geometry check of the panel."""
        raise NotImplementedError

    def show_conversion_step(self) -> None:
        """The conversion results of the panel (the letter codes, the cards)."""
        raise NotImplementedError

    def show_merge_step(self) -> None:
        """After merging the theme projects (the panel Kaavan kokoaminen)."""
        self.show_conversion_step()

    def opened_step(self, converted: bool) -> int:
        """The step shown after opening a project."""
        return panels.STEP_CONVERSION if converted else panels.STEP_THEMES

    def _button(self, text: str, slot, tooltip: str = "") -> QPushButton:
        button = QPushButton(text)
        button.clicked.connect(slot)
        if tooltip:
            button.setToolTip(tooltip)
        self.buttons.append(button)
        return button

    def set_busy(self, busy: bool) -> None:
        for button in self.buttons:
            button.setEnabled(not busy)

    @property
    def project(self) -> ConversionProject | None:
        project = self.session.project
        return project if project is not None and project.plan is not None else None

    # ==================================================================================
    # 1 Tasot

    def _layers_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(help_label(THEMES_SHORT, THEMES_HELP))
        row = QHBoxLayout()
        row.addWidget(
            self._button(
                "+ Uusi teema…",
                self.new_theme_dialog,
                "Anna teemalle nimi ja rastita sen tasot. Yhden kartan aineisto on yksi teema; monen kartan "
                "aineistossa jokainen kartta on oma teemansa.",
            )
        )
        row.addWidget(
            self._button("Päivitä tasot", self.refresh_layers, "Päivitä projektin tasojen luettelo.")
        )
        layout.addLayout(row)
        fields = QGroupBox("Kentät (kaikki tasot)")
        fields.setToolTip(
            "Kaavamääräyksen otsikon, tekstin ja kirjaintunnuksen kentät kaikilla kohdetasoilla. Kohteen nimi "
            "viedään kaavakohteen nimeksi. Kuvaus (ei viedä) ei ole oikeudellisesti sitova: se näkyy vain "
            "paneelissa muunnoksen taustatietona. Tason oman kentän voi valita solun valikosta Kentät…."
        )
        form = QFormLayout(fields)
        self.common_combos: dict[str, QComboBox] = {}
        for attribute in plan.COMMON_ATTRIBUTES:
            combo = _combo()
            combo.activated.connect(lambda _index, a=attribute: self._common_changed(a))
            form.addRow(plan.FIELD_LABELS[attribute].capitalize(), combo)
            self.common_combos[attribute] = combo
        layout.addWidget(fields)
        headings = ["Teema", *(plan.ROLE_HEADINGS[r] for r in theme_roles.ROLES), "Kansalliset", "Projekti"]
        self.theme_table = QTableWidget(0, len(headings))
        self.theme_table.setHorizontalHeaderLabels(headings)
        self.theme_table.verticalHeader().setVisible(False)
        self.theme_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.theme_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.theme_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.theme_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # Narrow dock: the cells are buttons without the menu arrow, the full text in the tip.
        self.theme_table.setStyleSheet(
            "QToolButton { padding: 1px; border: none; text-align: left; }"
            "QToolButton::menu-indicator { image: none; width: 0px; }"
        )
        header = self.theme_table.horizontalHeader()
        header.setMinimumSectionSize(24)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setStretchLastSection(False)
        self._column_fitter = ColumnFitter(self.theme_table, first=0.3)
        for column, role in enumerate(theme_roles.ROLES, start=1):
            self.theme_table.horizontalHeaderItem(column).setToolTip(theme_roles.ROLE_LABELS[role])
        self.theme_table.horizontalHeaderItem(len(headings) - 2).setToolTip("Kansalliset kaavoitusteemat")
        self.theme_table.horizontalHeaderItem(len(headings) - 1).setToolTip(
            "Teemaprojekti, josta teema on yhdistetty"
        )
        self.theme_table.setColumnHidden(len(headings) - 1, True)
        layout.addWidget(self.theme_table)
        row = QHBoxLayout()
        label = QLabel("★ Pääteema")
        label.setToolTip(MAIN_THEME_HELP)
        row.addWidget(label)
        self.main_combo = _combo()
        self.main_combo.setToolTip(MAIN_THEME_HELP)
        self.main_combo.activated.connect(self._main_chosen)
        row.addWidget(self.main_combo, 1)
        self.main_row = QWidget()
        self.main_row.setLayout(row)
        layout.addWidget(self.main_row)
        self.main_text = _wrapped()
        layout.addWidget(self.main_text)
        self.layers_hint = _wrapped()
        layout.addWidget(self.layers_hint)
        layout.addWidget(
            self._button(
                "Kokoa kaavamääräykset →",
                self.gather,
                "Lukee kohteet teemojen tasoilta, yhdistää kopiot ja kokoaa samat määräykset ryhmiksi "
                "(kohdetyyppi, otsikko ja teksti).",
            )
        )
        layout.addStretch(1)
        return page

    # -- the layers of the project and the themes --------------------------------------

    def layer_infos(self) -> list[plan.LayerInfo]:
        """The vector layers of the QGIS project as the core sees them (in the panel order)."""
        infos = []
        self._qgis_layers = {}
        for layer in qlayers.vector_layers():
            info = qlayers.layer_info(layer)
            infos.append(info)
            self._qgis_layers[info.id] = layer
        return infos

    def refresh_layers(self) -> None:
        self.infos = self.layer_infos()
        self.show_themes()

    def _info(self, layer) -> plan.LayerInfo:
        return qlayers.layer_info(layer)

    def has_layers(self) -> bool:
        return bool(self.themes)

    def _themes_changed(self, notes: list[str] | None = None) -> None:
        self.show_themes()
        self.changed()
        if notes:
            self.session.status.setText(" ".join(notes))

    def new_theme(self, name: str, layers: list, roles: dict[str, str] | None = None) -> list[str]:
        """A theme of QGIS layers (the dialog's choice; the smoke test calls it directly). The
        roles are recognized from the names unless given (layer id → role)."""
        infos = [self._info(layer) for layer in layers]
        guessed = plan.guess_roles(self.kb, infos)
        chosen = [(info, (roles or {}).get(info.id, guessed[info.id])) for info in infos]
        theme = plan.make_theme(self.kb, self.themes, name, chosen)
        notes = plan.add_theme(self.themes, theme)
        self._themes_changed(notes)
        return notes

    def edit_theme(self, name: str, layers: list, roles: dict[str, str] | None = None) -> None:
        """*Tasot…*: the layers of a theme (the fields of the layers it had are kept)."""
        infos = [self._info(layer) for layer in layers]
        current = {
            plan.layer_key(source): role
            for theme in self.themes
            if theme.name == name
            for role, source in plan.theme_sources(theme)
        }
        guessed = plan.guess_roles(self.kb, infos)
        chosen = [
            (info, (roles or {}).get(info.id) or current.get(info.key) or guessed[info.id]) for info in infos
        ]
        theme = plan.make_theme(self.kb, self.themes, name, chosen, editing=name)
        plan.replace_theme(self.themes, name, theme)
        self._themes_changed()

    def new_theme_dialog(self) -> None:
        self._theme_dialog(None)

    def _theme_dialog(self, editing: str | None) -> None:
        from kaavamaaraysavustaja.plugin.theme_dialogs import ThemeDialog

        self.infos = self.layer_infos()
        choices = plan.layer_choices(self.kb, self.infos, self.themes, editing)
        if not choices:
            self.session.notify(
                "Projektissa ei ole vektoritasoja: lisää ensin aineiston tasot QGISiin.", warning=True
            )
            return
        made: list = []

        def check(name: str, chosen: list) -> None:
            made[:] = [plan.make_theme(self.kb, self.themes, name, chosen, editing=editing)]

        dialog = ThemeDialog(choices, check, self, editing=editing)
        if not dialog.exec() or not made:
            return
        if editing is None:
            self._themes_changed(plan.add_theme(self.themes, made[0]))
        else:
            plan.replace_theme(self.themes, editing, made[0])
            if self.main_choice == editing and made[0].name != editing:
                self.main_choice = made[0].name
            self._themes_changed()

    def rename_theme(self, name: str, new: str) -> None:
        self.main_choice = plan.rename_theme(self.themes, name, new, self.main_choice, self.kb)
        self._themes_changed()

    def _rename_dialog(self, name: str) -> None:
        new, ok = QInputDialog.getText(self, "Nimeä teema", "Teeman uusi nimi", text=name)
        if not ok:
            return
        try:
            self.rename_theme(name, new)
        except plan.PlanError as error:
            self.session.notify(str(error), warning=True)

    def remove_theme(self, name: str) -> None:
        self.main_choice = plan.remove_theme(self.themes, name, self.main_choice)
        self._themes_changed()

    def _remove_dialog(self, name: str) -> None:
        answer = QMessageBox.question(
            self,
            "Poista teema",
            f"Poistetaanko teema {plan.theme_label(name)} taulukosta? Tasot jäävät QGIS-projektiin.",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.remove_theme(name)

    def set_cell(self, name: str, role: str, layer) -> None:
        """The layer of a cell (``None`` = *(ei tasoa)*)."""
        info = self._info(layer) if layer is not None else None
        notes = plan.set_cell_layer(self.themes, name, role, info)
        self._themes_changed(notes)

    def _cell_chosen(self, name: str, role: str, layer_id: str | None) -> None:
        try:
            self.set_cell(name, role, self._qgis_layers.get(layer_id) if layer_id else None)
        except plan.PlanError as error:
            self.session.notify(str(error), warning=True)

    def _sources_of_cell(self, name: str, role: str) -> list:
        theme = next(t for t in self.themes if t.name == name)
        return [source for r, source in plan.theme_sources(theme) if r == role]

    def set_layer_fields(self, name: str, role: str, values: dict[str, dict[str, str | None]]) -> None:
        """*Kentät…*: layer key → attribute → field (None = not chosen)."""
        for source in self._sources_of_cell(name, role):
            for attribute, value in values.get(plan.layer_key(source), {}).items():
                if role == theme_roles.BOUNDARY_ROLE and attribute.startswith("general_"):
                    value = value or ""  # "" = chosen: none (K-4)
                elif role != theme_roles.BOUNDARY_ROLE:
                    value = plan.field_choice(attribute, value)
                setattr(source, attribute, value)
        self._themes_changed()

    def _fields_dialog(self, name: str, role: str) -> None:
        from kaavamaaraysavustaja.plugin.theme_dialogs import FieldsDialog

        fields_of = {info.key: list(info.fields) for info in self.infos}
        rows = []
        if role == theme_roles.BOUNDARY_ROLE:
            attributes = BOUNDARY_FIELD_LABELS
            help_text = (
                "Rajaustason kentät: kaavan nimi ja numero (pääteemalta) sekä teeman yleismääräysten otsikko "
                "ja teksti. Ilman tekstikenttää teemalla ei ole yleismääräyksiä."
            )
        else:
            attributes = [(a, plan.FIELD_LABELS[a].capitalize()) for a in plan.FIELD_LABELS]
            help_text = (
                "Tason omat kentät; oletuksena ovat kaikkien tasojen yhteiset kentät. Kohteen nimi viedään "
                "kaavakohteen nimeksi. Kuvaus (ei viedä) näkyy vain paneelissa muunnoksen taustatietona. "
                "Kohteen kuvaus (viedään) valitaan vain, jos kaavakohteille annetaan kuvaus Ryhdissä."
            )
        for source in self._sources_of_cell(name, role):
            key = plan.layer_key(source)
            for attribute, label in attributes:
                rows.append(
                    (key, attribute, label, fields_of.get(key, []), getattr(source, attribute) or None)
                )
        if not rows:
            return
        title = f"Kentät: {plan.theme_label(name)} · {plan.ROLE_HEADINGS[role]}"
        dialog = FieldsDialog(title, help_text, rows, self)
        if dialog.exec():
            self.set_layer_fields(name, role, dialog.values())

    def set_national(self, name: str, uris: list[str]) -> None:
        plan.set_national_themes(self.kb, self.themes, name, uris)
        self._themes_changed()

    def _national_dialog(self, name: str) -> None:
        from kaavamaaraysavustaja.plugin.theme_dialogs import NationalDialog

        theme = next(t for t in self.themes if t.name == name)
        dialog = NationalDialog(
            name, plan.national_theme_choices(self.kb), [c.uri for c in theme.national_themes], self
        )
        if dialog.exec():
            self.set_national(name, dialog.uris())

    def set_common_field(self, attribute: str, value: str | None) -> list[str]:
        fields_of = {info.key: info.fields for info in self.infos}
        notes = plan.set_common_field(self.themes, fields_of, attribute, value)
        self._themes_changed(notes)
        return notes

    def _common_changed(self, attribute: str) -> None:
        self.set_common_field(attribute, self.common_combos[attribute].currentData())

    def main_used(self) -> str:
        """The main theme in use: the user's choice, else the one inferred when reading."""
        if self.main_choice:
            return self.main_choice
        project = self.project
        if project is not None and project.plan_source is not None:
            return project.plan_source.main_theme_used or ""
        return self.gathered_main

    def set_main_theme(self, name: str) -> bool:
        """The main theme chosen ("" = inferred). A converted plan asks first: the keys of the
        area reservations come from the main theme."""
        if name == self.main_choice:
            return True
        question = plan.main_theme_change_text(self.project, name or self.main_used())
        if question and not self.confirm_main_change(question):
            self.show_themes()
            return False
        self.main_choice = name
        self._themes_changed()
        return True

    def confirm_main_change(self, question: str) -> bool:
        """The question of a main theme change (the smoke test replaces it)."""
        answer = QMessageBox.question(self, "Pääteema", question)
        return answer == QMessageBox.StandardButton.Yes

    def _main_chosen(self, *_args) -> None:
        self.set_main_theme(self.main_combo.currentData() or "")

    def _fresh(self) -> bool:
        """Whether the features as read are of the themes shown."""
        return self._read_themes is not None and self._read_themes == self.themes

    def _may_reuse(self) -> bool:
        """A saved answer converts the features already read (ADR-0036 K-2 a): not after the themes,
        the fields, the main theme or the coordinate system changed, nor for a merged plan, which is
        always made of its saved objects."""
        return (
            self.data is not None
            and self._fresh()
            and self._read_as is not None
            and self._read_as[:2] == (self.main_choice, self._srid_setting())
            and self._merged_project() is None
        )

    def show_themes(self) -> None:
        """The theme table, the common fields, the main theme and the hint."""
        project = self.project
        features = data = None
        if self._fresh():
            data = self.data
            features = project.features if project else (self.grouping.features if self.grouping else None)
        elif project is not None and self._read_themes is None:  # opened: the counts of the result
            features = project.features
        counts = {info.key: info.count for info in self.infos}
        rows = plan.theme_rows(
            self.kb, self.themes, self.main_used(), counts=counts, features=features, data=data
        )
        merged_source = project.plan_source if project is not None else self.settings.source
        files = merge.theme_files(merged_source) if merged_source is not None else {}
        table = self.theme_table
        for n in range(table.rowCount()):  # the old buttons go at once (deleted later)
            for column in range(table.columnCount()):
                widget = table.cellWidget(n, column)
                if widget is not None:
                    widget.hide()
        table.setRowCount(0)
        table.setRowCount(len(rows))
        for n, row in enumerate(rows):
            table.setCellWidget(n, 0, self._theme_button(row))
            for column, role in enumerate(theme_roles.ROLES, start=1):
                table.setCellWidget(n, column, self._cell_button(row, role))
            national = QToolButton()  # a visible button: the choice opens from it (ADR-0030)
            national.setText(f"{row.national} ✎" if row.national != "–" else "Valitse…")
            national.setToolTip(
                f"{row.national_tip}<br><br>Valitse kansalliset kaavoitusteemat napsauttamalla."
            )
            national.clicked.connect(lambda _=False, name=row.name: self._national_dialog(name))
            table.setCellWidget(n, len(theme_roles.ROLES) + 1, national)
            owner = QToolButton()
            owner.setAutoRaise(True)
            file = files.get(row.name, "")
            owner.setText(file.removesuffix(recovery.PROJECT_SUFFIX) or "–")
            owner.setToolTip(f"Teemaprojekti: {file}" if file else "Ei yhdistetty teemaprojektista.")
            table.setCellWidget(n, len(theme_roles.ROLES) + 2, owner)
        table.setColumnHidden(len(theme_roles.ROLES) + 2, not files)
        self._column_fitter.fit()
        table.resizeRowsToContents()
        height = table.horizontalHeader().height() + 2 * table.frameWidth()
        height += sum(table.rowHeight(n) for n in range(table.rowCount()))
        table.setFixedHeight(height)
        self._fill_common_fields()
        self.main_combo.blockSignals(True)
        self.main_combo.clear()
        self.main_combo.addItem("(päätellään aineistosta)", "")
        for theme in self.themes:
            if theme.name:
                self.main_combo.addItem(theme.name, theme.name)
        self.main_combo.setCurrentIndex(max(0, self.main_combo.findData(self.main_choice)))
        self.main_combo.blockSignals(False)
        many = len(self.themes) > 1
        self.main_row.setVisible(many)
        self.main_text.setVisible(many)
        main_text = plan.main_theme_text(self.themes, self.main_choice, self.main_used())
        if self.theme_role:
            main_text += " Kokoaja vahvistaa pääteeman, kun hän yhdistää teemaprojektit."
        self.main_text.setText(f"<dim>{_e(main_text)}</dim>")
        self.layers_hint.setText(f"<dim>{_e(plan.theme_table_hint(self.themes))}</dim>")

    def _theme_button(self, row: plan.ThemeRow) -> QToolButton:
        button = QToolButton()
        button.setText(row.label)
        button.setToolTip(row.tooltip + "\n\nValikosta: Tasot…, Nimeä…, Poista.")
        button.setAutoRaise(True)
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(button)
        menu.addAction("Tasot…").triggered.connect(lambda _=False, n=row.name: self._theme_dialog(n))
        menu.addAction("Kansalliset kaavoitusteemat…").triggered.connect(
            lambda _=False, n=row.name: self._national_dialog(n)
        )
        menu.addAction("Nimeä…").triggered.connect(lambda _=False, n=row.name: self._rename_dialog(n))
        menu.addAction("Poista").triggered.connect(lambda _=False, n=row.name: self._remove_dialog(n))
        button.setMenu(menu)
        return button

    def _cell_button(self, row: plan.ThemeRow, role: str) -> QToolButton:
        cell = row.cells[role]
        button = QToolButton()
        button.setText(cell.text)
        button.setToolTip(cell.tooltip)
        button.setAutoRaise(True)
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(button)
        for info in plan.cell_candidates(self.infos, role):
            action = menu.addAction(info.name)
            action.setCheckable(True)
            action.setChecked(info.key in cell.layers)
            action.triggered.connect(
                lambda _=False, n=row.name, r=role, i=info.id: self._cell_chosen(n, r, i)
            )
        menu.addSeparator()
        menu.addAction(plan.NO_LAYER).triggered.connect(
            lambda _=False, n=row.name, r=role: self._cell_chosen(n, r, None)
        )
        if cell.layers:
            menu.addSeparator()
            menu.addAction("Kentät…").triggered.connect(
                lambda _=False, n=row.name, r=role: self._fields_dialog(n, r)
            )
        button.setMenu(menu)
        return button

    def _fill_common_fields(self) -> None:
        keys = {plan.layer_key(layer) for theme in self.themes for layer in theme.layers}
        names = plan.field_union([info for info in self.infos if info.key in keys])
        common = plan.common_fields(self.themes)
        for attribute, combo in self.common_combos.items():
            chosen = common.get(attribute)
            combo.clear()
            combo.addItem(NONE, None)
            for name in dict.fromkeys([*names, *([chosen] if chosen else [])]):
                combo.addItem(name, name)
            combo.setCurrentIndex(max(0, combo.findData(chosen)) if chosen else 0)
            combo.setEnabled(bool(keys))

    # -- theme projects (ADR-0028 part T3; logic in core/merge.py) ------------------------

    def check_theme_projects(self, paths: list[Path]) -> merge.MergeCheck:
        """The differences of the theme projects to merge (raises ``merge.MergeError``)."""
        items = merge.load_theme_projects(paths)
        return merge.check_projects(self.kb, items, transform=qlayers.transform_geojson)

    def merge_theme_projects(self, paths: list[Path]) -> bool:
        """Merge the theme projects into a new plan in the view (QgsTask)."""
        try:
            items = merge.load_theme_projects(paths)
        except merge.MergeError as error:
            self.session.notify(str(error), warning=True)
            return False
        kb = self.kb

        def work(task):
            result = merge.merge_projects(kb, items, transform=qlayers.transform_geojson)
            return result, _geometry_check(kb, result.project, task.stopped)

        self.session.start_task(
            "Kaavamääräysavustaja: teemaprojektien yhdistäminen", work, lambda t: self._merged(t, False)
        )
        return True

    def update_merge(self, paths: list[Path] | None = None) -> None:
        """*Päivitä yhdistelmä*: the theme projects (``paths``, by default those merged before)
        merged again with the merger's choices."""
        project = self.project
        if not merge.is_merged(project):
            self.session.notify("Kaavaa ei ole yhdistetty teemaprojekteista.", warning=True)
            return
        state = self.current_state()
        decisions, versions = merge.merger_own(state)
        kb, values, main = self.kb, dict(self.settings.plan), self.main_choice
        overrides = self.session.overrides()
        self.session.previous = project
        wanted = [Path(p) for p in paths] if paths is not None else None

        def work(task):
            result = merge.update_merge(
                kb,
                state,
                plan_values_given=values,
                main_theme=main,
                decisions=decisions,
                versions=versions,
                overrides=overrides,
                transform=qlayers.transform_geojson,
                paths=wanted,
            )
            return result, _geometry_check(kb, result.project, task.stopped)

        self.session.start_task(
            "Kaavamääräysavustaja: yhdistelmän päivitys", work, lambda t: self._merged(t, True)
        )

    def _merged(self, task, update: bool) -> None:
        if task.error is not None:
            what = "Yhdistelmän päivitys" if update else "Teemaprojektien yhdistäminen"
            self.session.notify(f"{what} epäonnistui: {task.error}", warning=True, details=task.error_text)
            return
        result, (check, geometry_error) = task.result
        self.show_merged(result, update=update, check=check)
        if geometry_error:
            self._geometry_failed(geometry_error)

    def show_merged(self, result: merge.MergeResult, *, update: bool = False, check=None) -> None:
        """A merged plan in the view: the themes of all projects, the groups, the cards."""
        project = result.project
        settings = plan.settings_from_project(project)
        session = self.session
        with self.tracker.quiet():
            self.settings = settings
            missing, added = self._show_sources(settings.source)
            self._merged_base = project
            self.data = merge.stored_data(project, settings)
            self._read_themes = copy.deepcopy(self.themes)
            self.data_notes = self.boundary_diffs = None
            self.gathered_main = ""
            self.grouping = result.result.grouping
            self.geometry_check = check
            session.decisions = list(project.decisions)
            unsaved = session.carry_drafts(project) if update else ""
            if not update:
                session.drafts = {}
            session.restore_policies(project)
            if unsaved:
                session.notify(unsaved, warning=True)
            if not update:
                session.previous = None
            session.set_project(project)
            self.after_project()
            session.show_page(self)
            self.show_merge_step()
        if not update:
            self._saved(None)  # a new plan: Tallenna asks for its name
        self.changed()
        files = len(merge.merged_files(project))
        parts = [
            f"Päivitetty yhdistelmä ({', '.join(result.changed) or 'ei muuttuneita projekteja'})"
            if update
            else f"Yhdistetty {files} teemaprojektia",
            f"{len(project.features)} kaavakohdetta",
        ]
        if result.open_questions:
            parts.append(f"valitsematta {len(result.open_questions)} korttia (2 Erot)")
        if result.stale:
            parts.append(f"aiempia valintoja ei voitu käyttää {len(result.stale)}")
        if missing:
            parts.append(
                "teemojen tasoja ei ole tällä koneella, joten kaava muunnetaan tallennetuista kohteista"
            )
        elif added:
            parts.append(f"kartalle lisättiin tasot: {', '.join(added)}")
        session.done(f"{parts[0]}: {'; '.join(parts[1:])}.")

    def _merged_project(self) -> ConversionProject | None:
        """The merged plan whose saved objects stand in for missing layers (K-18)."""
        for project in (self.project, self._merged_base):
            if merge.is_merged(project):
                return project
        return None

    def _layers_missing(self) -> bool:
        self.read_sources()
        return any(
            qlayers.find_layer(source) is None
            for theme in themes_of(self.settings.source)
            for _, source in plan.theme_sources(theme)
        )

    def _prepared_or_stored(self, srid: str | None = None):
        """(prepared layers, None), or for a merged plan without its layers (None, the saved
        objects): *Kokoa uudelleen* reads the layers when they are there."""
        merged = self._merged_project()
        if merged is not None and self._layers_missing():
            return None, merge.stored_data(merged, self.settings)
        return self._prepared(srid), None

    # -- the themes into the settings and the QGIS layers ------------------------------

    def read_sources(self) -> None:
        """The themes into the settings (the plan form and letter codes are kept)."""
        if not self.themes:
            raise plan.PlanError("Lisää ensin teema: + Uusi teema… ja teeman tasot.")
        base = copy.copy(self.settings.source)
        base.geometry_fixes = self._geometry_fixes()
        self.settings.source = plan.source_of_themes(self.themes, self.main_choice, base)
        self._mark_role()

    def _mark_role(self) -> None:
        """The panel Teemaprojekti: the plan is always a theme project (K-19)."""
        if self.theme_role:
            self.settings.source.theme_project = True
            project = self.project
            if project is not None and project.plan_source is not None:
                project.plan_source.theme_project = True

    def _source_without_layers(self) -> None:
        """No theme yet: the settings keep the plan form and letter codes only."""
        old = self.settings.source
        self.settings.source = PlanSource(None, [], old.plan, old.letter_codes)
        self.settings.source.handover = old.handover
        self.settings.source.handover_note = old.handover_note
        self._mark_role()

    def _geometry_fixes(self) -> list:
        """The approved fixes (K-10) of the plan, kept over a new reading or conversion."""
        source = self.project.plan_source if self.project is not None else self.settings.source
        return list(source.geometry_fixes) if source is not None else []

    def _prepared(self, srid: str | None = None):
        self.read_sources()
        items, missing = [], []
        for theme in themes_of(self.settings.source):
            boundary = None
            if theme.boundary is not None:
                layer = qlayers.find_layer(theme.boundary)
                if layer is None:
                    missing.append(plan.layer_key(theme.boundary))
                boundary = (layer, theme.boundary)
            layers = []
            for source in theme.layers:
                layer = qlayers.find_layer(source)
                if layer is None:
                    missing.append(plan.layer_key(source))
                layers.append((layer, source))
            items.append((theme.name, boundary, layers))
        if missing:
            raise plan.PlanError(
                f"Tasoja ei löydy QGIS-projektista: {', '.join(missing)}. Lisää ne kartalle tai vaihda teeman tasot."
            )
        return qlayers.prepare(items, srid or self._srid_setting())

    def _srid_setting(self) -> str:
        return str(self.settings.plan.get("srid") or plan.export_srids(self.kb)[1])

    def layer_map(self) -> dict:
        """Layer key name → QGIS layer (for selecting features on the map): all layers of the
        themes, the boundaries too."""
        found = {}
        for theme in self.themes:
            for _, source in plan.theme_sources(theme):
                layer = qlayers.find_layer(source)
                if layer is not None:
                    found[qlayers.key_name(layer)] = layer
        return found

    def boundary_layers(self, names) -> dict[str, list]:
        """The features of the boundary layers of the named themes (layer → fids): the selected
        one of a boundary with several features, else all."""
        out = {}
        for theme in self.themes:
            if theme.name in names and theme.boundary is not None:
                layer = qlayers.find_layer(theme.boundary)
                if layer is not None:
                    fids = list(layer.selectedFeatureIds()) or list(layer.allFeatureIds())
                    out[qlayers.key_name(layer)] = fids
        return out

    def _main_boundary(self):
        """The boundary of the main theme as read (name, number, general regulations)."""
        if self.data is None:
            return None
        if self.data.boundaries:
            return self.data.boundaries.get(self.main_used(), self.data.boundary)
        return self.data.boundary

    # ==================================================================================
    # 2 Määräykset

    def _groups_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.groups_summary = _wrapped("Kokoa ensin kaavamääräykset vaiheessa 1 Tasot.")
        layout.addWidget(self.groups_summary)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Otsikko", "Kohdetyyppi", "Kohteita", "Teksti (alku)", "Tila", "Teemat"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(True)
        self.table.itemSelectionChanged.connect(self._group_selected)
        self.table.setToolTip("Valitse rivi: ryhmän kohteet valitaan kartalla ja kartta siirtyy niihin.")
        layout.addWidget(self.table, 2)
        self.notes_box = QGroupBox("Aineiston huomiot")
        self.notes_box.setToolTip(
            "Huomiot aineistosta, eivät sääntövirheitä: kopioiden erot, aluevarausten sijainti ja teemojen "
            "rajausten erot. Valitse rivi: kohteet ja niiden kopiot valitaan kartalla."
        )
        notes_layout = QVBoxLayout(self.notes_box)
        self.notes_list = QListWidget()
        self.notes_list.setWordWrap(True)
        self.notes_list.itemSelectionChanged.connect(self._note_selected)
        notes_layout.addWidget(self.notes_list)
        self.notes_box.setVisible(False)
        layout.addWidget(self.notes_box, 1)
        merges = QWidget()
        self.merge_box = QVBoxLayout(merges)
        layout.addWidget(_scroll(merges), 1)
        layout.addWidget(
            self._button(
                "Muunna ja tarkista →",
                self.convert,
                "Muuntaa ryhmät kaavamääräyksiksi ja tarkistaa ne (sääntöpohjainen muunnos, ratkaisut ja "
                "käyttäjän versiot).",
            )
        )
        return page

    def _source_themes(self) -> list:
        """The themes of the plan as read or converted (the settings, else the table)."""
        source = self.project.plan_source if self.project is not None else self.settings.source
        return themes_of(source) or list(self.themes)

    def show_groups(self) -> None:
        project = self.project
        if project is not None:
            units, features = project.units, project.features
        elif self.grouping is not None:
            units, features = self.grouping.units, self.grouping.features
        else:
            return
        theme_list = self._source_themes()
        general_themes = project.plan_source.general_themes if project and project.plan_source else None
        severities = plan.group_severities(self.session.kb, project) if project is not None else None
        rows = plan.group_rows(units, features, severities)
        general = plan.theme_general_rows(units, theme_list, self.data, general_themes)
        many = len(theme_list) > 1
        self.table.setColumnHidden(5, not many)
        self.table.setRowCount(len(rows) + len(general))
        for n, row in enumerate([*rows, *general]):
            values = [
                f"{row.letter_code} {row.title}".strip(),
                plan.TYPE_LABELS.get(row.feature_type, row.feature_type),
                row.count_text,
                row.text,
                row.status,
                row.themes_text,
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                item.setData(Qt.ItemDataRole.UserRole, row.unit_id)
                item.setData(Qt.ItemDataRole.UserRole + 1, list(row.themes))
                self.table.setItem(n, column, item)
        self.table.resizeColumnsToContents()
        counts: dict[str, int] = {}
        for row in rows:
            if row.count:
                counts[row.feature_type] = counts.get(row.feature_type, 0) + row.count
        by_type = ", ".join(
            f"{plan.TYPE_LABELS[t].lower()} {counts[t]}" for t in plan.FEATURE_TYPES if t in counts
        )
        missing = plan.missing_titles(features)
        text = f"<b>{len([r for r in rows if r.count])} kaavamääräysryhmää</b>, kohteita {sum(counts.values())} ({by_type})."
        copies = plan.copies_text(features)
        if copies:
            text += f"<br>{_e(copies)}"
        text += f"<br><dim>{_e(plan.theme_general_text(units, theme_list, self.data, general_themes))}</dim>"
        if missing:
            text += (
                f"<br>✖ Kohteilta puuttuu kaavamääräyksen otsikko, joten ne jäisivät ilman ryhmää: "
                f"{_e(', '.join(missing[:8]))}{' …' if len(missing) > 8 else ''}."
            )
        self.groups_summary.setText(text)
        self.show_data_notes()
        self.show_merges(units, features)

    def current_data_notes(self) -> list[str]:
        """Aineiston huomiot: of the latest reading, else those saved with the plan."""
        if self.data_notes is not None:
            return list(self.data_notes)
        return plan.data_notes_of(self.project)

    def show_data_notes(self) -> None:
        project = self.project
        features = project.features if project else (self.grouping.features if self.grouping else [])
        self.note_rows = plan.data_note_rows(self.current_data_notes(), features, self._source_themes())
        self.notes_list.clear()
        for n, row in enumerate(self.note_rows):
            item = QListWidgetItem(row.text)
            item.setToolTip(row.text)
            item.setData(Qt.ItemDataRole.UserRole, n)
            self.notes_list.addItem(item)
        self.notes_box.setTitle(f"Aineiston huomiot ({len(self.note_rows)})")
        self.notes_box.setVisible(bool(self.note_rows))

    def _canvas(self):
        iface = self.session.iface
        return iface.mapCanvas() if iface is not None and hasattr(iface, "mapCanvas") else None

    def select_note(self, index: int) -> int:
        """Select the features of a data note and their copies (and the boundaries it names)."""
        row = self.note_rows[index]
        selection = {layer: list(fids) for layer, fids in row.selection.items()}
        for layer, fids in self.boundary_layers(row.boundaries).items():
            selection.setdefault(layer, []).extend(fids)
        return qlayers.select_features(selection, self.layer_map(), self._canvas())

    def _note_selected(self) -> None:
        items = self.notes_list.selectedItems()
        if not items:
            return
        count = self.select_note(items[0].data(Qt.ItemDataRole.UserRole))
        self.session.status.setText(f"Kartalla valittu {count} kohdetta (aineiston huomio).")

    def show_merges(self, units, features) -> None:
        while self.merge_box.count():
            widget = self.merge_box.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self.merge_groups = []
        views = plan.merge_views(units, features, self.session.decisions)
        if not views:
            self.merge_box.addWidget(_wrapped("<dim>Lähes samoja määräyksiä ei löytynyt.</dim>"))
            return
        self.merge_box.addWidget(
            _wrapped(
                "<b>Lähes samat määräykset</b><br><dim>Samalla otsikolla ja kohdetyypillä on tekstejä, jotka "
                "eroavat vähän. Oletuksena ryhmät ovat erilliset. Teksti on koskematon, joten yhdistäminen "
                "tarkoittaa toisen tekstin valitsemista. Valinta kirjataan päätöslokiin ja näkyy, kun "
                "muunnat.</dim>"
            )
        )
        for view in views:
            box = QGroupBox(view.heading)
            layout = QVBoxLayout(box)
            layout.addWidget(
                _wrapped(
                    f"<dim>{_e(plan.TYPE_LABELS.get(view.feature_type))}: ryhmä {_e(view.a.id)} "
                    f"({view.count_a} kohdetta) ja {_e(view.b.id)} ({view.count_b}). Ero: "
                    f"{_e(view.difference)}</dim>"
                )
            )
            group = QButtonGroup(box)
            chosen = view.chosen or view.question.recommendation
            for option in view.question.options:
                button = QRadioButton(option.description)
                button.setProperty("option_id", option.id)
                button.setChecked(option.id == chosen)
                button.setToolTip(option.consequence or "")
                group.addButton(button)
                layout.addWidget(button)
            state = "valintasi" if view.chosen else "oletus, ei vielä valittu"
            layout.addWidget(_wrapped(f"<dim>Tila: {_e(state)}.</dim>"))
            save = QPushButton("Tallenna valinta")
            save.clicked.connect(lambda _=False, v=view, g=group: self.save_merge(v, g))
            layout.addWidget(save)
            self.merge_box.addWidget(box)
            self.merge_groups.append((view, group))

    def save_merge(self, view: plan.MergeView, group: QButtonGroup) -> None:
        button = group.checkedButton()
        if button is None:
            return
        decision = plan.merge_decision(view, button.property("option_id"))
        self.session.decisions = plan.add_merge_decision(self.session.decisions, decision)
        self.changed()
        self.session.refresh_counts("Muunna, jotta valinta vaikuttaa ryhmiin.")
        self.session.status.setText(
            "Valinta tallennettu. Paina Muunna ja tarkista, jotta se vaikuttaa ryhmiin."
        )
        units = self.project.units if self.project else self.grouping.units
        features = self.project.features if self.project else self.grouping.features
        self.show_merges(units, features)

    def _group_text(self, row: int) -> str:
        """The title of a row of the table *Kaavamääräykset koottuna*."""
        return " ".join(self.table.item(row, 0).text().split())

    def _group_selected(self) -> None:
        items = self.table.selectedItems()
        if not items:
            return
        unit_id = items[0].data(Qt.ItemDataRole.UserRole)
        features = (
            self.project.features if self.project else (self.grouping.features if self.grouping else [])
        )
        canvas = self._canvas()
        general = self.table.item(items[0].row(), 1).text() == plan.TYPE_LABELS[plan.GENERAL_TYPE]
        if general:  # the whole plan area: the boundary of the theme (else the main theme's) on the map
            names = items[0].data(Qt.ItemDataRole.UserRole + 1) or [self.main_used()]
            if not any(names):
                names = [t.name for t in self.themes if t.boundary is not None][:1]
            qlayers.select_features(self.boundary_layers(names), self.layer_map(), canvas)
            self.session.status.setText("Yleismääräykset koskevat koko kaava-aluetta.")
        else:  # the features of the group and their copies on the other themes' layers
            count = qlayers.select_features(plan.features_of(features, unit_id), self.layer_map(), canvas)
            self.session.status.setText(
                f"Kartalla valittu {count} kohdetta ({self._group_text(items[0].row())})."
            )
        if self.project is not None:  # the same group on the tab 2 Ehdotus
            self.session.select_unit(unit_id)

    # -- reading and converting (QgsTask) --------------------------------------------------

    def gather(self) -> None:
        try:
            prepared, stored = self._prepared_or_stored()
        except plan.PlanError as error:
            self.session.notify(str(error), warning=True)
            return
        kb, settings = self.kb, copy.deepcopy(self.settings)
        read_themes = copy.deepcopy(self.themes)

        def work(task):
            data = qlayers.read(prepared, task.stopped) if prepared is not None else stored
            found = plan.gather(kb, settings, data)
            differences, compared = _boundary_differences(kb, data, prepared, found.main)
            notes = plan.with_boundary_differences(found.data_notes, differences, compared, found.main)
            return data, found, (differences, found.main), notes, read_themes

        self.session.start_task("Kaavamääräysavustaja: kohteiden luku", work, self._gathered)

    def _gathered(self, task) -> None:
        if task.error is not None:
            self.session.notify(
                f"Kohteiden luku epäonnistui: {task.error}", warning=True, details=task.error_text
            )
            return
        self.data, found, self.boundary_diffs, self.data_notes, self._read_themes = task.result
        self._read_as = None  # the first conversion reads the layers again
        self.grouping, self.gathered_main = found.grouping, found.main
        if self.project is not None:  # a new reading: the earlier conversion no longer shows it
            self.session.project = None
            self.session.refresh_units()
        self.fill_form()
        self.show_groups()
        self.show_themes()
        notes = list(self.data.warnings) + list(found.notes) + list(self.grouping.problems)
        self.session.status.setText(
            f"Luettu {len(self.data.features)} lähdekohdetta, kaavakohteita {len(self.grouping.features)}."
            + (f" Huomautuksia {len(notes)}: {notes[0]}" if notes else "")
        )
        self.steps.setCurrentIndex(1)

    def convert(self, *_args, reread: bool = True) -> None:
        """Read the layers and convert the plan. ``reread=False`` (a saved answer or group): the
        features already read, if they are of the themes shown."""
        reuse = not reread and self._may_reuse()
        try:
            if reuse:
                self.read_sources()
                prepared, stored = None, self.data
            else:
                prepared, stored = self._prepared_or_stored()
            self.store_form()
        except plan.PlanError as error:
            self.session.notify(str(error), warning=True)
            return
        if self.session.project is not None:
            self.session.previous = self.session.project
        kb, settings = self.kb, self.settings
        settings.overrides = self.session.overrides()
        decisions, versions = list(self.session.decisions), list(self.session.versions())
        read_themes = copy.deepcopy(self.themes)
        read_as = (self.main_choice, self._srid_setting())
        kept = (self.boundary_diffs[0], self._read_as[2]) if reuse and self.boundary_diffs else ([], [])
        previous = self.geometry_check if reuse else None

        def work(task):
            data = qlayers.read(prepared, task.stopped) if prepared is not None else stored
            result = plan.build(kb, settings, data, decisions=decisions, versions=versions)
            main = result.project.plan_source.main_theme_used if result.project.plan_source else ""
            differences, compared = kept if reuse else _boundary_differences(kb, data, prepared, main)
            notes = plan.apply_boundary_differences(
                result.project, result.data_notes, differences, compared, main
            )
            check = _geometry_check(kb, result.project, task.stopped, (differences, main), previous)
            return data, result, check, (differences, main), notes, read_themes, (*read_as, compared)

        self.session.start_task("Kaavamääräysavustaja: kaavan muunnos", work, self._converted)

    def _converted(self, task) -> None:
        notice, self._import_notice = self._import_notice, None
        if task.error is not None:
            self.session.notify(
                f"Kaavan muunnos epäonnistui: {task.error}", warning=True, details=task.error_text
            )
            return
        self.data, result, (self.geometry_check, geometry_error), self.boundary_diffs, *read = task.result
        self.data_notes, self._read_themes, self._read_as = read
        self.grouping = result.grouping
        unsaved = self.session.carry_drafts(result.project)
        self.session.set_project(result.project)
        self.after_project()
        if unsaved:
            self.session.notify(unsaved, warning=True)
        if geometry_error:
            self._geometry_failed(geometry_error)
        self.changed()  # a new conversion result is not saved yet
        self.session.show_page(self)
        self.show_conversion_step()
        if notice is not None:  # the conversion after Tuo asetukset…
            self.session.status.setText(plan.import_status(notice, self.project))

    def after_project(self) -> None:
        """The views of a converted (or opened) plan."""
        project = self.project
        if project is None:
            return
        if merge.is_merged(project):
            self._merged_base = project
        self.show_groups()
        self.show_themes()
        self.show_checks()
        self.show_merge_cards()
        self.fill_form()
        self.fill_export()
        self.show_geometry()
        self.update_national_map()
        self.session.status.setText(
            f"Kaava muunnettu: {len(project.features)} kaavakohdetta. {workflow.summary_text(project)}"
        )

    # ==================================================================================
    # 3 Muunnos

    def _convert_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.convert_summary = _wrapped("Muunna ensin kaava vaiheessa 2 Määräykset.")
        layout.addWidget(self.convert_summary)
        self.merge_cards = QWidget()  # the differences of the theme projects (ADR-0028 T3)
        self.merge_cards_layout = QVBoxLayout(self.merge_cards)
        self.merge_cards_layout.setContentsMargins(0, 0, 0, 0)
        self.merge_cards.setVisible(False)
        layout.addWidget(self.merge_cards)
        self.missing_codes = self._button(
            "",
            self.go_to_letter_codes,
            "Vie kirjaintunnusten taulukkoon. Ryhti vaatii kirjaintunnuksen ryhmältä, jossa on pääkäyttötarkoitus.",
        )
        self.missing_codes.setVisible(False)
        layout.addWidget(self.missing_codes)
        self.review_button = self._button(
            plan.review_button_text(None),
            self.go_to_questions,
            "Avaa kysymykset ja muokkauksen: tulkintakysymykset (esim. kaavamääräyslaji, lähes samat) ja "
            "Muokkaa-välilehti. Tallenna ratkaisu muuntaa kaavan heti uudelleen.",
        )
        layout.addWidget(self.review_button)
        if self.theme_role:
            layout.addWidget(self._national_map_box())
        self.checks = DimBrowser()
        self.checks.setOpenLinks(False)
        self.checks.anchorClicked.connect(self._check_link)
        self.checks.setMinimumHeight(220)
        layout.addWidget(self.checks)
        codes = QGroupBox("Kirjaintunnukset ryhmille, joilla sitä ei ole")
        self.codes_box = codes
        codes_layout = QVBoxLayout(codes)
        codes_layout.addWidget(
            _wrapped(
                "<dim>Muunnos ei antanut näille ryhmille kirjaintunnusta. Ryhti vaatii tunnuksen ryhmältä, jossa "
                "on pääkäyttötarkoitus (korostettu rivi). Napsauta riviä: ryhmä avautuu Muokkaa-välilehdelle "
                "ehdotuksen kanssa, ja tallennat tunnuksen siellä. Käytä kaikkia ehdotuksia… tallentaa kaikki "
                "ehdotukset kerralla, kun olet nähnyt ne.</dim>"
            )
        )
        self.codes = QTableWidget(0, 4)
        self.codes.setHorizontalHeaderLabels(["Otsikko", "Kohdetyyppi", "Kirjaintunnus", "Ehdotus"])
        self.codes.setMinimumHeight(160)
        self.codes.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)  # edited on Muokkaa
        self.codes.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.codes.cellClicked.connect(self._letter_code_row_clicked)
        codes_layout.addWidget(self.codes)
        self.use_all_button = self._button(
            "Käytä kaikkia ehdotuksia…",
            self.use_all_suggestions,
            "Näyttää ehdotukset tunnuksettomille otsikoille ja tallentaa ne hyväksyttäessä kaikille saman otsikon "
            "ryhmille (kuten Muokkaa-välilehden oletus). Muunnos ajetaan sen jälkeen uudelleen.",
        )
        codes_layout.addWidget(self.use_all_button)
        layout.addWidget(codes)
        layout.addWidget(self._button("Aja muunnos uudelleen", self.convert))
        layout.addStretch(1)
        return page

    # The plan on the map with Arho's styles (ADR-0032 part F): temporary layers, no files.

    def _national_map_box(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(
            self._button("Näytä kansallinen kaava kartalla", self.show_national_map, NATIONAL_MAP_HELP)
        )
        self.national_info = _wrapped()
        self.national_info.setVisible(False)
        layout.addWidget(self.national_info)
        return box

    @property
    def _map_owner(self) -> str:
        return "teemaprojekti" if self.theme_role else "kokoaminen"

    def show_national_map(self) -> None:
        project = self.project
        if project is None or not project.features:
            self.session.notify("Muunna ensin kaava.", warning=True)
            return
        rows = national_map.map_rows(self.kb, project)
        srid = next((f.srid for f in project.features if f.srid), project.plan.srid)
        total, missing = qnational.show_layers(rows, srid, project.meta.plan_level, self._map_owner)
        text, tooltip = national_map.summary(total, missing)
        self.national_info.setText(f"<dim>{_e(text)}</dim>")
        self.national_info.setToolTip(tooltip)
        self.national_info.setVisible(True)

    def update_national_map(self) -> None:
        """A new conversion renews the layers, if they are on the map and this panel's."""
        try:
            if qnational.is_shown(self._map_owner):
                self.show_national_map()
            else:
                self.national_info.setVisible(False)
        except RuntimeError as error:  # the QGIS project is closing
            self.session.status.setText(f"Kansallisen kaavan tasoja ei voitu päivittää: {error}")

    def _remove_national_map(self) -> None:
        self.national_info.setVisible(False)
        try:
            qnational.remove_layers(self._map_owner)
        except RuntimeError:  # the QGIS project is closing: its layers go with it
            pass

    def _check_link(self, url: QUrl) -> None:
        """*Korjaa →* of the results: the group in the question and edit part (ADR-0036)."""
        link = workflow.GroupLink.parse(url.toString())
        if link is not None and self.session.review is not None:
            self.session.show_questions()
            self.session.review.open_group(link.unit_id, link.target)

    def go_to_questions(self) -> None:
        """The button of the results: the open questions, or the questions and the editing."""
        self.session.show_questions()
        if self.project is not None and workflow.open_question_count(self.project):
            self.session.review.show_open_questions()

    def show_checks(self) -> None:
        project = self.project
        if project is None:
            return
        lines = plan.check_lines(self.kb, project)
        self._check_lines = (id(project), lines)
        self.convert_summary.setText(
            f"<b>{len(project.features)} kaavakohdetta.</b> {_e(workflow.summary_text(project))}"
        )
        # The questions are the planner's: the assembler sees only their number (ADR-0037).
        questions = (
            plan.open_questions_html(self.kb, project, self.session.decisions) if self.theme_role else ""
        )
        self.checks.setHtml(
            plan.checks_html(lines, self.line_owners(lines), project=project, kb=self.kb, questions=questions)
        )
        self.review_button.setText(plan.review_button_text(project))
        self.show_check_summary()
        link = plan.missing_letter_codes_text(project)
        self.missing_codes.setText(f"{link} →" if link else "")
        self.missing_codes.setVisible(bool(link))
        rows = plan.letter_code_rows(project, self.settings)
        self.suggestions = plan.letter_code_suggestions(self.kb, project, self.settings)
        general = plan.general_code_rows(project)
        self.codes.setRowCount(len(rows) + len(general))
        highlight = QBrush(QColor("#fde8c8"))
        for n, row in enumerate(rows):
            suggestion = self.suggestions.get(row.heading)
            title = QTableWidgetItem(row.heading)
            title.setFlags(title.flags() & ~Qt.ItemFlag.ItemIsEditable)
            title.setToolTip(
                row.heading
                + ("\nRyhti vaatii kirjaintunnuksen (pääkäyttötarkoitus)." if row.required else "")
            )
            kinds = QTableWidgetItem(", ".join(plan.TYPE_LABELS[t].lower() for t in row.feature_types))
            kinds.setFlags(kinds.flags() & ~Qt.ItemFlag.ItemIsEditable)
            hint = QTableWidgetItem(f"{suggestion.code} ({suggestion.basis})" if suggestion else "")
            hint.setFlags(hint.flags() & ~Qt.ItemFlag.ItemIsEditable)
            hint.setToolTip(hint.text())
            code = QTableWidgetItem(row.code)
            code.setData(Qt.ItemDataRole.UserRole, row.required)
            if row.required and not row.code:
                code.setBackground(highlight)
                code.setToolTip(plan.LETTER_CODE_MISSING)
            self.codes.setItem(n, 0, title)
            self.codes.setItem(n, 1, kinds)
            self.codes.setItem(n, 2, code)
            self.codes.setItem(n, 3, hint)
        for n, heading in enumerate(general, len(rows)):  # last, not to edit (ADR-0032 part D)
            texts = (heading, plan.TYPE_LABELS[plan.GENERAL_TYPE].lower(), plan.GENERAL_LETTER_CODE, "")
            for column, text in enumerate(texts):
                item = QTableWidgetItem(text)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                item.setToolTip(GENERAL_CODE_TIP)
                item.setData(GENERAL_ROLE, True)
                self.codes.setItem(n, column, item)
        self.codes.resizeColumnsToContents()
        self.use_all_button.setEnabled(
            bool(plan.suggestions_to_save(self.letter_codes_in_table(), self.suggestions))
        )

    def show_merge_cards(self) -> None:
        """The cards of a merged plan: *Kaksi muunnosta samasta kaavamääräyksestä* and *Sama
        teema kahdessa teemaprojektissa*. Saving a choice merges the projects again."""
        layout = self.merge_cards_layout
        while layout.count():
            widget = layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self.merge_card_groups = []
        project = self.project
        questions = list(project.plan_source.merge_questions) if project and project.plan_source else []
        self.merge_cards.setVisible(bool(questions))
        if not questions:
            return
        open_count = sum(1 for q in questions if q.answer is None)
        layout.addWidget(
            _wrapped(
                f"<b>Teemaprojektien erot ({len(questions)}"
                + (f", valitsematta {open_count}" if open_count else "")
                + ")</b><br><dim>Teemaprojekteissa on tehty samasta asiasta eri ratkaisut. Valitse, kumpi "
                "otetaan yhdistettyyn kaavaan. Kunnes valitset, käytetään oletusta (pääteeman projekti tai "
                "viimeksi tallennettu). Valinta kirjataan päätöslokiin ja säilyy, kun päivität "
                "yhdistelmän.</dim>"
            )
        )
        for question in questions:
            box = QGroupBox()
            box_layout = QVBoxLayout(box)
            box_layout.addWidget(_wrapped(f"<b>{_e(question.question)}</b>"))
            box_layout.addWidget(_wrapped(f"<dim>{_e(question.basis)}</dim>"))
            group = QButtonGroup(box)
            chosen = question.answer or question.recommendation
            for option in question.options:
                button = QRadioButton(option.description)
                button.setProperty("option_id", option.id)
                button.setChecked(option.id == chosen)
                button.setToolTip(option.consequence or "")
                group.addButton(button)
                box_layout.addWidget(button)
                if option.consequence:
                    box_layout.addWidget(_wrapped(f"<dim>{_e(option.consequence)}</dim>"))
            state = "valintasi" if question.answer is not None else "oletus, ei vielä valittu"
            box_layout.addWidget(_wrapped(f"<dim>Tila: {_e(state)}.</dim>"))
            save = QPushButton("Tallenna valinta")
            save.clicked.connect(lambda _=False, q=question.id, g=group: self._save_merge_card(q, g))
            box_layout.addWidget(save)
            layout.addWidget(box)
            self.merge_card_groups.append((question, group))

    def _save_merge_card(self, question_id: str, group: QButtonGroup) -> None:
        button = group.checkedButton()
        if button is not None:
            self.answer_merge(question_id, button.property("option_id"))

    def answer_merge(self, question_id: str, option: str) -> bool:
        """The merger's choice on a card into the decision log; the projects are merged again
        (the other project's conversion is in its file)."""
        project = self.project
        source = project.plan_source if project is not None else None
        question = next((q for q in (source.merge_questions if source else []) if q.id == question_id), None)
        if question is None:
            return False
        try:
            decision = merge.answer_decision(question, option)
        except merge.MergeError as error:
            self.session.notify(str(error), warning=True)
            return False
        self.session.decisions = merge.with_answer(self.session.decisions, decision)
        self.changed()
        self.session.status.setText("Valinta tallennettu: yhdistelmä päivitetään.")
        self.update_merge()
        return True

    def letter_codes_in_table(self) -> dict[str, str]:
        return {
            self.codes.item(n, 0).text(): (self.codes.item(n, 2).text() if self.codes.item(n, 2) else "")
            for n in range(self.codes.rowCount())
            if not self.codes.item(n, 0).data(GENERAL_ROLE)
        }

    def use_all_suggestions(self) -> int:
        """*Käytä kaikkia ehdotuksia…*: the suggestions of the titles without a code, shown first and
        saved for every group of their titles (``letter_codes``); the conversion runs again. Returns
        the number saved."""
        chosen = plan.suggestions_to_save(self.letter_codes_in_table(), getattr(self, "suggestions", {}))
        if not chosen:
            self.session.notify("Tunnuksettomille otsikoille ei ole ehdotuksia.", warning=True)
            return 0
        if not self.confirm_suggestions(plan.suggestions_question(chosen)):
            self.session.status.setText("Ehdotuksia ei tallennettu.")
            return 0
        plan.set_letter_codes(self.settings, {heading: s.code for heading, s in chosen.items()})
        self.changed()
        self.session.done(
            f"Tallennettu {len(chosen)} kirjaintunnusta ehdotuksista: muunnos ajetaan uudelleen."
        )
        self.convert()
        return len(chosen)

    def confirm_suggestions(self, question: str) -> bool:
        """The question of *Käytä kaikkia ehdotuksia…* (the smoke test replaces it)."""
        answer = QMessageBox.question(self, "Käytä kaikkia ehdotuksia", question)
        return answer == QMessageBox.StandardButton.Yes

    def _letter_code_row_clicked(self, row: int, _column: int = 0) -> None:
        item = self.codes.item(row, 0)
        if item is None:
            return
        if item.data(GENERAL_ROLE):
            self.session.status.setText(GENERAL_CODE_TIP)
        else:
            self.edit_letter_code(item.text())

    def edit_letter_code(self, heading: str) -> bool:
        """A row of the table: the title's first group on the Muokkaa tab (ADR-0030 K-6 a)."""
        review = self.session.review
        if review is None:
            return False
        self.session.show_review()
        return review.edit_letter_code(heading)

    def current_check_lines(self) -> list:
        """The rule results of the shown plan (computed by :meth:`show_checks`)."""
        project = self.project
        if project is None:
            return []
        if self._check_lines is None or self._check_lines[0] != id(project):
            self._check_lines = (id(project), plan.check_lines(self.kb, project))
        return self._check_lines[1]

    def go_to_letter_codes(self) -> None:
        """*Anna puuttuvat kirjaintunnukset (N)*: the table, at the first missing code."""
        self.show_conversion_step()
        self.convert_scroll.ensureWidgetVisible(self.codes_box)
        for n in range(self.codes.rowCount()):
            item = self.codes.item(n, 2)
            if item is not None and not item.text().strip() and item.data(Qt.ItemDataRole.UserRole):
                self.codes.setCurrentCell(n, 2)
                self.codes.setFocus()
                break

    # ==================================================================================
    # 4 Kaava

    def _plan_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.plan_form = form
        self.name = QLineEdit()
        form.addRow("Kaavan nimi", self.name)
        self.name_hint = _wrapped()  # the name from the themes when the data has none
        self.name_hint.setVisible(False)
        form.addRow(self.name_hint)
        self.name.textChanged.connect(self._show_name_hint)
        self.number = QLineEdit()
        form.addRow("Kunnan kaavanumero", self.number)
        self.level = _combo()
        self.level.currentIndexChanged.connect(self._level_changed)
        form.addRow("Kaavataso", self.level)
        self.plan_type = _combo()
        self.plan_type.setToolTip("Koodisto RY_Kaavalaji. Ehdotus tulee kaavan nimestä; vahvista valinta.")
        form.addRow("Kaavalaji", self.plan_type)
        self.plan_type_hint = _wrapped()
        form.addRow(self.plan_type_hint)
        self._hints: dict[str, str] = {}
        self._sources: dict[str, str] = {}
        self.lifecycle = _combo()
        self.lifecycle.setProperty("perusvihje", "Kaavan ja kaavakohteiden elinkaaren tila.")
        self.lifecycle.setProperty("koodisto", plan.LIFECYCLE_CODES)
        self.lifecycle.currentIndexChanged.connect(lambda *_: self._code_tooltip(self.lifecycle))
        form.addRow("Elinkaaren tila", self.lifecycle)
        self.legal = _combo()
        self.legal.setProperty("perusvihje", "Yleiskaavan oikeusvaikutteisuus.")
        self.legal.setProperty("koodisto", plan.LEGAL_EFFECT_CODES)
        self.legal.currentIndexChanged.connect(lambda *_: self._code_tooltip(self.legal))
        form.addRow("Oikeusvaikutteisuus", self.legal)
        self.code_conflicts = _wrapped()
        self.code_conflicts.setVisible(False)
        form.addRow(self.code_conflicts)
        self.scale = QSpinBox()
        self.scale.setRange(0, 1_000_000)
        self.scale.setSingleStep(1000)
        self.scale.setPrefix("1:")
        self.scale.setGroupSeparatorShown(True)
        form.addRow("Mittakaava", self.scale)
        self.description = QLineEdit()
        form.addRow("Kuvaus", self.description)
        self.municipality = QLineEdit()
        self.municipality.setToolTip("Kuntanumero (esim. 837 Tampere); Syken validointi käyttää sitä.")
        form.addRow("Kunta", self.municipality)
        layout.addLayout(form)
        self.general_info = _wrapped()
        layout.addWidget(self.general_info)
        self.plan_note = _wrapped(
            "<dim>Nimi ja numero tulevat (pää)teeman rajaustasolta ja yleismääräykset teemojen "
            "rajaustasoilta. Kansalliset kaavoitusteemat viedään teeman kaavamääräyksille. Kaavan nimi "
            "annetaan Arhossa myös tuontidialogissa.</dim>"
        )
        layout.addWidget(self.plan_note)
        layout.addWidget(self._button("Tallenna kaavan tiedot", self.save_form))
        layout.addStretch(1)
        # the user's edits only (``textEdited``, ``activated``): filling the form is not a change
        for line in (self.name, self.number, self.description, self.municipality):
            line.textEdited.connect(self.changed)
        for combo in (self.level, self.plan_type, self.lifecycle, self.legal):
            combo.activated.connect(self.changed)
        self.scale.valueChanged.connect(self.changed)  # filled with its signals blocked
        return page

    def _set_items(
        self, combo: QComboBox, items: list[tuple[str, str]], value: str, hints: dict[str, str] | None = None
    ) -> None:
        combo.blockSignals(True)
        combo.clear()
        for data, label in items:
            combo.addItem(label, data)
            if hints and hints.get(data):
                combo.setItemData(combo.count() - 1, hints[data], Qt.ItemDataRole.ToolTipRole)
        combo.setCurrentIndex(max(0, combo.findData(value)) if items else -1)
        combo.blockSignals(False)

    def _set_codes(self, combo: QComboBox, items: list[tuple[str, str]], value: str) -> None:
        """Elinkaari or oikeusvaikutteisuus: the code list's description as the hint (H5)."""
        self._set_items(combo, items, value, self._hints)
        self._code_tooltip(combo)

    def _code_tooltip(self, combo: QComboBox) -> None:
        source = self._sources.get(str(combo.property("koodisto")), f"koodisto {combo.property('koodisto')}")
        parts = [f"{combo.property('perusvihje')} Sallitut arvot Ryhdin skeemasta, nimet: {source}."]
        description = self._hints.get(combo.currentData() or "")
        if description:
            parts.insert(0, f"<b>{_e(combo.currentText())}</b>: {_e(description)}")
        combo.setToolTip("<br>".join(parts))

    def _show_code_conflicts(self, form: plan.PlanForm) -> None:
        """Ryhti–code list conflicts (ADR-0024): apart from the checks, do not block the export."""
        self.code_conflicts.setText(
            "<br>".join(
                f"<dim>⚠ {_e(c)} Avustaja noudattaa Ryhtiä; ei estä vientiä.</dim>"
                for c in form.code_conflicts
            )
        )
        self.code_conflicts.setVisible(bool(form.code_conflicts))

    def fill_form(self) -> None:
        boundary = self._main_boundary()
        form = plan.plan_form(self.kb, self.settings, boundary)
        self.name.setPlaceholderText(form.name_default)
        self.name_hint.setText(f"<dim>ⓘ {_e(plan.default_name_hint(form.name_default))}</dim>")
        self.name.setText(form.name)
        self._show_name_hint()
        self.number.setText(form.number)
        self._set_items(self.level, form.levels, form.level)
        self._fill_plan_types(form)
        self._hints, self._sources = form.hints, form.code_sources
        self._set_codes(self.lifecycle, form.lifecycles, form.lifecycle)
        self._set_codes(self.legal, form.legal_effects, form.legal_effect)
        self.legal.setEnabled(bool(form.legal_effects))
        self._show_code_conflicts(form)
        self.scale.blockSignals(True)
        self.scale.setValue(form.scale)
        self.scale.blockSignals(False)
        self.description.setText(form.description)
        self.description.setPlaceholderText(form.description_default)
        self.municipality.setText(form.municipality)
        project = self.project
        units = project.units if project else (self.grouping.units if self.grouping else [])
        general_themes = project.plan_source.general_themes if project and project.plan_source else None
        theme_list = self._source_themes()
        text = (
            f"<dim><b>Yleismääräykset:</b> "
            f"{_e(plan.theme_general_text(units, theme_list, self.data, general_themes))}</dim>"
        )
        source = project.plan_source if project is not None else self.settings.source
        themes_text = plan.plan_themes_text(source, project)
        if themes_text:
            text += f"<br><dim><b>Teemat:</b> {_e(themes_text)}</dim>"
        merged = merge.merged_text(project)
        if merged:
            lines = "<br>".join(_e(line) for line in merged.splitlines())
            text += (
                f"<br><dim><b>Yhdistetty teemaprojekteista:</b><br>{lines}<br>Projektien kaavan tiedot "
                "voivat erota toisistaan: tämän lomakkeen tiedot ovat yhdistetyn kaavan.</dim>"
            )
        self.general_info.setText(text)

    def _show_name_hint(self, *_args) -> None:
        """The hint of the default name: an empty, shown name field (not in a theme project, K-8)."""
        self.name_hint.setVisible(
            not self.name.text().strip() and not self.name.isHidden() and bool(self.name.placeholderText())
        )

    def _fill_plan_types(self, form: plan.PlanForm) -> None:
        self._set_items(self.plan_type, form.plan_types, form.plan_type)
        names = dict(form.plan_types)
        self.plan_type_hint.setText(
            f"<dim>Ehdotus kaavan nimestä: {_e(names[form.suggested])}.</dim>"
            if form.suggested
            else "<dim>Kaavan nimestä ei löytynyt kaavalajia: valitse se.</dim>"
        )

    def _level_changed(self, *_args) -> None:
        values = dict(
            self.settings.plan, kaavataso=self.level.currentData(), kaavalaji=None, nimi=self.name.text()
        )
        form = plan.plan_form(self.kb, plan.PlanSettings(self.settings.source, values), self._main_boundary())
        self._fill_plan_types(form)
        self._set_codes(self.legal, form.legal_effects, form.legal_effect)
        self.legal.setEnabled(bool(form.legal_effects))
        self._show_code_conflicts(form)

    def store_form(self) -> None:
        """The form into the settings (``kaava`` of the settings file)."""
        if self.level.count() == 0:  # never filled: the defaults and the boundary's name
            return
        values = {
            "nimi": self.name.text().strip() or None,
            "numero": self.number.text().strip() or None,
            "kaavataso": self.level.currentData(),
            "kaavalaji": self.plan_type.currentData(),
            "elinkaari": self.lifecycle.currentData(),
            "oikeusvaikutteisuus": self.legal.currentData() if self.legal.isEnabled() else None,
            "mittakaava": self.scale.value() or None,
            "kuvaus": self.description.text().strip() or None,
            "kunta": self.municipality.text().strip() or None,
        }
        self.settings.plan.update(values)

    def save_form(self) -> None:
        self.store_form()
        self.changed()
        project = self.project
        if project is None:
            self.session.done("Kaavan tiedot tallennettu; ne viedään, kun kaava on muunnettu.")
            return
        try:
            again = plan.update_plan_info(self.kb, project, self.settings)
        except plan.PlanError as error:
            self.session.notify(str(error), warning=True)
            return
        if again:
            self.session.done("Kaavan tiedot tallennettu. Kaavataso muuttui: kaava muunnetaan uudelleen.")
            self.convert()
            return
        self.show_checks()
        self.fill_export()
        self.show_geometry()  # e.g. another plan type: the check is stale
        self.session.done("Kaavan tiedot tallennettu.")

    # ==================================================================================
    # The checks, Syke and the export

    def _result_link(self, url: QUrl) -> None:
        if url.toString() == "kma:geometria":
            self.show_geometry_step()
        else:
            QDesktopServices.openUrl(url)

    def fill_export(self) -> None:
        choices, default = plan.export_srids(self.kb)
        project = self.project
        missing = plan.national_missing_text(project.plan_source if project else self.settings.source)
        self.national_note.setText(f"<dim>⚠ {_e(missing)}</dim>" if missing else "")
        self.national_note.setVisible(bool(missing))
        if not self.can_export:
            return
        extract = plan.theme_extract_text(project) if project is not None else ""
        if not extract and project is None and self.settings.source.theme_project:
            extract = "Teemaprojekti: vienti on teeman Ryhti-JSON tarkistukseen (ei toimiteta Ryhtiin)."
        self.extract_note.setText(f"<dim>ⓘ {_e(extract)}</dim>" if extract else "")
        self.extract_note.setVisible(bool(extract))
        current = project.plan.srid if project else self._srid_setting()
        self._set_items(self.srid, choices, current if any(c == current for c, _ in choices) else default)
        if not self.folder.text():
            self.folder.setText(self.session.export_folder())
        self.show_suggested_stem()

    def show_suggested_stem(self, *_args) -> None:
        """The suggested file name with today's date: QGIS may have been open since yesterday."""
        if self.can_export and self.project is not None:
            self.stem.setPlaceholderText(plan.suggested_export_stem(self.project))

    def choose_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Vientikansio", self.folder.text())
        if path:
            self.folder.setText(path)

    def _syke_key(self) -> tuple[str, str] | None:
        """(the key, the environment) chosen in API-avaimet… (0.15.4)."""
        from kaavamaaraysavustaja.plugin import auth
        from kaavamaaraysavustaja.validation.syke_public_api import environment_name

        try:
            key, env, _origin = auth.syke_key()
        except auth.AuthError as error:
            self.session.notify(str(error), warning=True)
            return None
        if not key:
            self.session.notify(
                f"Syken {environment_name(env)}n API-avain puuttuu: tallenna se kohdassa API-avaimet…",
                warning=True,
            )
            return None
        return key, env

    def _work(
        self, srid: str, write: tuple[Path, str, bool, tuple] | None, syke_access: tuple[str, str] | None
    ):
        """The task: geometries again in another coordinate system if needed, then the checks,
        Syke and the files (the report has Syke's result)."""
        project = self.project
        prepared, transform = None, False
        if srid != project.plan.srid:
            # A merged plan without its layers: the saved geometries are transformed (K-18).
            transform = merge.is_merged(project) and self._layers_missing()
            prepared = None if transform else self._prepared(srid)
        kb = self.kb
        boundaries = self.boundary_diffs

        def work(task):
            nonlocal boundaries
            if transform:
                merge.transform_project(project, srid, qlayers.transform_geojson)
            if prepared is not None:
                data = qlayers.read(prepared, task.stopped)
                plan.replace_geometries(project, data, srid)
                main = project.plan_source.main_theme_used if project.plan_source else ""
                boundaries = (_boundary_differences(kb, data, prepared, main)[0], main)
            validation = plan.validate_local(kb, project)
            check, error = _geometry_check(kb, project, task.stopped, boundaries)
            syke = plan.syke_plan(kb, project, syke_access[0], env=syke_access[1]) if syke_access else None
            if check is not None and syke is not None:
                geometry.with_syke(check, syke.issues)
            written = (
                plan.export_plan(
                    kb,
                    project,
                    write[0],
                    write[1],
                    overwrite=write[2],
                    geometry=check,
                    formats=write[3],
                    syke=syke,
                )
                if write
                else None
            )
            return validation, written, syke, (check, error)

        return work

    def _start(self, write, syke: bool | None = None) -> None:
        """The checks (and the export, ``write``); Syke when ticked or ``syke``."""
        project = self.project
        if project is None:
            self.session.notify("Muunna ensin kaava (vaihe 2 Määräykset → Muunna ja tarkista).", warning=True)
            return
        access = None
        if syke is None:
            syke = self.can_export and self.syke.isChecked()
        if syke:
            access = self._syke_key()
            if not access:
                return
        srid = (self.srid.currentData() if self.can_export else None) or project.plan.srid
        self.settings.plan["srid"] = srid
        try:
            work = self._work(srid, write, access)
        except plan.PlanError as error:
            self.session.notify(str(error), warning=True)
            return
        title = "Kaavamääräysavustaja: kaavan vienti" if write else "Kaavamääräysavustaja: kaavan tarkistus"
        self.session.start_task(title, work, self._done)

    def validate(self) -> None:
        self._start(None)

    def validate_syke(self) -> None:
        """*Tarkista Sykellä*: the plan (a theme extract) in Syke's environment chosen in API-avaimet…, no files."""
        self._start(None, syke=True)

    def export_formats(self) -> tuple[str, ...]:
        """What the export writes (ADR-0030 3.11): the Ryhti JSON and the report; the assembly
        chooses with check boxes."""
        return plan.PLAN_EXPORT_DEFAULT

    def export(self) -> None:
        project = self.project
        if project is None:
            self.session.notify("Muunna ensin kaava (vaihe 2 Määräykset → Muunna ja tarkista).", warning=True)
            return
        folder = self.folder.text().strip()
        if not folder:
            self.choose_folder()
            folder = self.folder.text().strip()
            if not folder:
                return
        self.show_suggested_stem()
        stem = self.stem.text().strip() or plan.suggested_export_stem(project)
        formats = plan.plan_export_formats(self.export_formats())
        overwrite = False
        if self.overwrite.isChecked():
            existing = plan.existing_plan_exports(Path(folder), stem, formats)
            if existing and not self.session.confirm_overwrite(existing):
                self.session.status.setText("Vienti peruttu: tiedostoja ei korvattu.")
                return
            overwrite = bool(existing)
        self.session.remember_export_folder(folder)
        self._start((Path(folder), stem, overwrite, formats))

    def _done(self, task) -> None:
        if task.error is not None:
            self.session.notify(
                f"Kaavan tarkistus tai vienti epäonnistui: {task.error}",
                warning=True,
                details=task.error_text,
            )
            return
        validation, written, syke, (check, geometry_error) = task.result
        self.geometry_check = check
        self.show_geometry()
        parts = []
        if written is not None:
            labels = {
                "ryhti": "Teeman Ryhti-JSON (tarkistukseen)"
                if plan.is_theme_extract(self.project)
                else "Ryhti-JSON (koko kaava)",
                "markdown": "Raportti (Markdown)",
                "html": "Raportti (HTML)",
                "arho": "Arho-kirjasto (kaavamääräysryhmät)",
                "pohjat": "Kaavakohdepohjat (Arho)",
            }
            parts.append("<b>Viety:</b><ul>")
            parts += [
                f'<li>{_e(labels.get(k, k))}: <a href="{p.resolve().as_uri()}">{_e(p)}</a></li>'
                for k, p in written.paths.items()
            ]
            parts.append("</ul>")
            if written.renamed:
                parts.append(
                    f"<p>Kansiossa oli jo tiedostoja nimellä <b>{_e(written.requested_stem)}</b>, joten niitä ei "
                    f"korvattu: nimeen lisättiin numero (<b>{_e(written.stem)}</b>).</p>"
                )
            if written.replaced:
                parts.append(f"<p>Korvattiin {len(written.replaced)} aiempaa tiedostoa.</p>")
            if written.notes:
                parts.append("<p><dim>" + "<br>".join(f"ⓘ {_e(n)}" for n in written.notes) + "</dim></p>")
        info = self.project.plan
        parts.append(f"<p>Koordinaattijärjestelmä EPSG:{_e(info.srid)}.</p>")
        parts.append(plan.validation_html(validation))
        parts.append(self.geometry_html(check, geometry_error))
        syke_ok = True
        if syke is not None:
            syke_verdict, syke_ok, syke_html = self.syke_verdict(syke)
            parts.append(syke_html)
            self.syke_result = (date.today().isoformat(), syke_ok, len(syke.other_issues))
            self.syke_digest = geometry.check_digest(self.kb, self.project)
        state = "Kaava viety" if written else "Kaava tarkistettu"
        verdict = "ei virheitä" if validation.ok else f"virheitä {validation.errors}"
        if syke is not None:
            verdict += f", {syke_verdict}"
        summary = f"{state}: {verdict}."
        self._result_project = self.project  # kept until the project changes
        self.result.setHtml(f"<p><b>{_e(summary)}</b></p>" + "".join(parts))  # the summary first (ADR-0030)
        self.show_checks()
        if validation.ok and syke_ok:
            folder = (
                next(iter(written.paths.values())).parent if written is not None and written.paths else None
            )
            self.session.done(summary, folder)
        else:  # errors: a warning, not a success
            self.session.notify(summary, warning=True)
        self.after_checks()

    def show_check_summary(self) -> None:
        """Step 4's result (ADR-0030 3.3): the assistant's check and the geometry, unless it shows
        Syke's validation or an export of this very project."""
        project = self.project
        if (
            project is None
            or not hasattr(self, "result")
            or project is getattr(self, "_result_project", None)
        ):
            return
        lines = self.current_check_lines()
        check = self.geometry_check
        self.result.setHtml(
            plan.local_checks_html(lines, self.geometry_html(check) if check is not None else "")
        )

    def geometry_html(self, check, error: str | None = None) -> str:
        """The geometry in the results of the checks, with a link to the tab Geometria."""
        line = f"Geometria: tarkistus epäonnistui ({error})." if error else geometry.export_line(check)
        mark = "✔" if check is not None and not check.count("virhe") else "✖"
        return f'<p>{mark} <a href="kma:geometria">{_e(line)}</a></p>'

    def syke_verdict(self, syke) -> tuple[str, bool, str]:
        """(in the summary, is it good, HTML) of Syke's answer: the whole plan."""
        text = "Syke hyväksyi" if syke.accepted else "Syke ei hyväksynyt"
        return text, syke.accepted, plan.syke_plan_html(syke)

    def after_checks(self) -> None:
        """After a check or an export (the panel Teemaprojekti: its readiness)."""

    def line_owners(self, lines: list) -> list[str] | None:
        """The theme projects of the rule results (the assembly, part R4); None = not shown."""
        return None

    def issue_owner(self, issue) -> str:
        """The theme projects of a geometry issue (the column Teemaprojekti of the assembly)."""
        return ""

    # ==================================================================================
    # 5 Geometria (ADR-0025 part 4C; logic in core/geometry.py, QGIS in linking/geometry.py)

    def _geometry_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.geometry_status = _wrapped(_e(geometry.status_text(None)))
        layout.addWidget(self.geometry_status)
        row = QHBoxLayout()
        row.addWidget(
            self._button(
                "Tarkista geometriat",
                self.check_geometry,
                "Aluevarausten peittävyys (R-32) ja päällekkäisyys (R-33), kohteet aluerajauksen sisällä (R-34) "
                "ja geometrioiden kelvollisuus (R-35). Tarkistus tehdään myös muunnoksen jälkeen ja ennen vientiä.",
            )
        )
        self.show_on_map = QCheckBox("Näytä virheet kartalla")
        self.show_on_map.setChecked(True)
        self.show_on_map.setToolTip(
            "Väliaikainen ryhmä Ryhti-tarkistus: aukot, päällekkäisyydet, ylittävät osat ja kelvottomuuden "
            "kohdat. Uusi tarkistus korvaa tasot, eikä niitä tallenneta projektiin."
        )
        self.show_on_map.toggled.connect(self._update_map)
        row.addWidget(self.show_on_map)
        layout.addLayout(row)
        # Narrow dock: the target, the description (wrapped) and the source; the severity is the
        # colour of the row and in its tip.
        self.geometry_table = QTableWidget(0, 4)
        self.geometry_table.setHorizontalHeaderLabels(["Kohde", "Kuvaus", "Lähde", "Teemaprojekti"])
        # The assembly shows whose objects a row concerns (part R4); one project needs no column.
        self.geometry_table.setColumnHidden(GEOMETRY_PROJECT_COLUMN, self.role != panels.ASSEMBLY_ROLE)
        self.geometry_table.verticalHeader().setVisible(False)
        self.geometry_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.geometry_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.geometry_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.geometry_table.setWordWrap(True)
        header = self.geometry_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(GEOMETRY_PROJECT_COLUMN, QHeaderView.ResizeMode.ResizeToContents)
        self._row_fitter = RowFitter(self.geometry_table)
        self.geometry_table.itemSelectionChanged.connect(self._geometry_selected)
        layout.addWidget(self.geometry_table, 1)
        self.geometry_detail = _wrapped("<dim>Valitse rivi, niin näet sen koko kuvauksen ja säännön.</dim>")
        layout.addWidget(self.geometry_detail)
        self.fix_button = self._button(
            "Korjaa viennissä…",
            self.fix_geometries,
            "Korjaa kelvottomat geometriat (R-35) vietäviksi: näet ensin muutokset kohteittain ja hyväksyt ne. "
            "Lähdetasoa ei muuteta.",
        )
        self.fix_button.setEnabled(False)
        layout.addWidget(self.fix_button)
        layout.addWidget(help_label(GEOMETRY_SHORT, f"{GEOMETRY_HELP} {geometry.MANUAL_FIX_HELP}"))
        return page

    def show_geometry(self) -> None:
        """The list and the status of the latest check (also stale, after changes). Teemaprojekti has
        no list: the geometry is the assembler's (ADR-0032 P-a)."""
        if not hasattr(self, "geometry_table"):
            return
        check, project = self.geometry_check, self.project
        stale = check is not None and project is not None and geometry.is_stale(self.kb, project, check)
        self.geometry_status.setText(_e(geometry.status_text(check, stale)).replace("\n", "<br>"))
        rows = geometry.issue_rows(check) if check is not None else []
        self.geometry_table.setRowCount(len(rows))
        issues = check.all_issues if check is not None else []
        for n, row in enumerate(rows):
            values = [row.target, row.text, row.source, self.issue_owner(issues[row.index]) or "–"]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(f"{row.severity}: {row.text}\n\n{row.tooltip}")
                item.setData(Qt.ItemDataRole.UserRole, row.index)
                if row.severity in SEVERITY_COLORS:
                    item.setBackground(QBrush(QColor(SEVERITY_COLORS[row.severity])))
                self.geometry_table.setItem(n, column, item)
        self.geometry_table.resizeRowsToContents()
        self.geometry_detail.setText("<dim>Valitse rivi, niin näet sen koko kuvauksen ja säännön.</dim>")
        self.fix_button.setEnabled(check is not None and bool(geometry.fixable_issues(check)) and not stale)
        self._update_map()

    def _geometry_failed(self, error: str) -> None:
        if hasattr(self, "geometry_status"):
            self.geometry_status.setText(f"Geometrian tarkistus epäonnistui: {error}")

    def _update_map(self, *_args) -> None:
        check = self.geometry_check
        try:
            if not self.show_on_map.isChecked() or check is None:
                qgeometry.remove_issue_layers()
                return
            qgeometry.issue_layers(geometry.map_rows(check), check.srid)
        except RuntimeError as error:  # the QGIS project is closing
            self.session.status.setText(f"Tarkistustasoja ei voitu päivittää: {error}")

    def check_geometry(self) -> None:
        project = self.project
        if project is None:
            self.session.notify("Muunna ensin kaava (vaihe 2 Määräykset → Muunna ja tarkista).", warning=True)
            return
        kb = self.kb
        boundaries = self.boundary_diffs

        def work(task):
            return _geometry_check(kb, project, task.stopped, boundaries)

        self.session.start_task("Kaavamääräysavustaja: geometrian tarkistus", work, self._geometry_done)

    def _geometry_done(self, task) -> None:
        if task.error is not None:
            self.session.notify(
                f"Geometrian tarkistus epäonnistui: {task.error}", warning=True, details=task.error_text
            )
            return
        check, error = task.result
        if error:
            self.session.notify(f"Geometrian tarkistus epäonnistui: {error}", warning=True)
            return
        self.geometry_check = check
        self.show_geometry()
        self.show_check_summary()
        self.show_geometry_step()
        self.session.status.setText(geometry.export_line(check))

    def _geometry_selected(self) -> None:
        items = self.geometry_table.selectedItems()
        check, project = self.geometry_check, self.project
        if not items or check is None or project is None:
            return
        index = items[0].data(Qt.ItemDataRole.UserRole)
        issue = check.all_issues[index]
        row = geometry.issue_rows(check)[index]
        self.geometry_detail.setText(
            f"<b>{_e(row.severity)} · {_e(row.target)}</b> ({_e(row.source)}): {_e(row.text)}<br>"
            f"<dim>{_e(row.tooltip)}</dim>"
        )
        selection = geometry.selection(issue, project)
        if issue.rule_id == geometry.BOUNDARY_NOTE:  # a theme's boundary differs from the main theme's
            names = [
                t.name
                for t in self.themes
                if t.boundary is not None and plan.layer_key(t.boundary) == issue.layer
            ]
            selection = self.boundary_layers([*names, self.main_used()])
        count = qlayers.select_features(selection, self.layer_map(), None)
        qgeometry.zoom_to(self._canvas(), geometry.location_box(issue, project), check.srid)
        self.session.status.setText(
            f"{issue.target}: {issue.message}" + (f" (valittu {count} kohdetta)" if count else "")
        )

    def fix_proposals(self) -> list[geometry.FixProposal]:
        """The fixes of the invalid geometries, computed in QGIS from the exported geometry."""
        check, project = self.geometry_check, self.project
        if check is None or project is None:
            return []
        proposals = []
        for issue in geometry.fixable_issues(check):
            feature = next(f for f in project.features if f.layer == issue.layer and f.fid == issue.fid)
            fixed = qgeometry.fix_geometry(geometry.clean_geometry(feature.geometry), feature.feature_type)
            proposals.append(
                geometry.fix_proposal(
                    self.kb,
                    project,
                    feature.key,
                    fixed,
                    self_intersecting=geometry.is_self_intersection(issue),
                )
            )
        return proposals

    def ask_fixes(self, proposals: list[geometry.FixProposal]) -> list[geometry.FixProposal]:
        """The dialog: the changes by feature, the recommended ones chosen; returns the approved."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Korjaa viennissä")
        layout = QVBoxLayout(dialog)
        layout.addWidget(_wrapped(_e(geometry.fixes_summary(proposals))))
        boxes = []
        for proposal in proposals:
            box = QCheckBox(f"{proposal.layer}/{proposal.fid}: {proposal.text}")
            box.setChecked(proposal.recommended)
            box.setEnabled(proposal.geometry is not None)
            layout.addWidget(box)
            boxes.append((box, proposal))
        layout.addWidget(
            _wrapped(
                "<dim>Korjausehdotukset näkyvät kartalla tasolla korjausehdotukset (ryhmä Ryhti-tarkistus). "
                f"{_e(geometry.MANUAL_FIX_HELP)}</dim>"
            )
        )
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Hyväksy valitut")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return []
        return [proposal for box, proposal in boxes if box.isChecked()]

    def fix_geometries(self) -> None:
        project, check = self.project, self.geometry_check
        if project is None or check is None:
            return
        proposals = self.fix_proposals()
        if not proposals:
            self.session.status.setText("Korjattavia geometrioita ei ole.")
            return
        if self.show_on_map.isChecked():
            rows = geometry.map_rows(check)
            rows["korjaukset"] = [
                {
                    "geometry": p.geometry,
                    "saanto": "R-35",
                    "vakavuus": "korjaus",
                    "taso": p.layer,
                    "fid": str(p.fid),
                    "kuvaus": p.text,
                    "maara": round(p.area_after, 3),
                }
                for p in proposals
                if p.geometry is not None
            ]
            qgeometry.issue_layers(rows, check.srid)
        approved = self.ask_fixes(proposals)
        if not approved:
            self.session.status.setText("Korjauksia ei hyväksytty: geometriat viedään sellaisinaan.")
            self._update_map()
            return
        notes = geometry.approve_fixes(project, approved)
        self.settings.source.geometry_fixes = list(project.plan_source.geometry_fixes)
        self.changed()
        self.session.status.setText(notes[-1] if len(notes) == 1 else f"Hyväksyttiin {len(notes)} korjausta.")
        self.check_geometry()

    # ==================================================================================
    # Saving and opening (.kma.json)

    # The tool row (T-28 H6): *Tallenna* remembers the file, *Tallenna nimellä…* asks for a name.
    # Also before the conversion: the project then holds the layers and the choices only.

    def current_state(self) -> ConversionProject:
        """The present work as a project: the converted plan with the settings and all answers,
        or before the conversion the layers, the plan form, decisions, letter codes and policies."""
        self.store_form()
        if self.project is not None:
            return plan.project_for_saving(self.project, self.settings, self.session.decisions)
        try:
            self.read_sources()
        except plan.PlanError:  # no theme yet: the plan form and letter codes only
            self._source_without_layers()
        return plan.unconverted_project(
            self.kb, self.settings, list(self.session.decisions), self.session.overrides()
        )

    def has_work(self) -> bool:
        """Something to save: layers, a conversion or decisions of the plan."""
        return bool(self.themes) or self.project is not None or bool(themes_of(self.settings.source))

    def work_folder(self) -> str:
        """The folder the panel last saved to or opened from (ADR-0032 part C)."""
        from kaavamaaraysavustaja.plugin import file_dialog

        return file_dialog.last_folder(self.recovery_subfolder)

    def remember_work_folder(self, file: Path) -> None:
        from kaavamaaraysavustaja.plugin import file_dialog

        file_dialog.remember_folder(self.recovery_subfolder, file)

    def _start_path(self) -> str:
        folder, saved = self.work_folder(), self.tracker.saved_path
        if saved is not None:
            return str(Path(folder or saved.parent) / workflow.suggested_save_name(saved))
        beside = recovery.sidecar_path(self._qgis_file(), self.sidecar_kind)
        if beside is not None and not folder:
            return str(beside)
        project = self.project
        name = workflow.dated_stem(  # Tallenna nimellä…: dated (ADR-0030 K-8 a)
            plan.suggested_plan_stem(project) if project else workflow.file_stem(self.name.text() or "kaava")
        )
        return str(Path(folder or self._typed_folder() or ".") / f"{name}{recovery.PROJECT_SUFFIX}")

    def save(self, *, background: bool = False) -> bool:
        """*Tallenna*: to the remembered file; the first time the name is asked. ``background``:
        returns when the writing has begun."""
        if self.tracker.saved_path is None:
            return self.save_as(background=background)
        write = self.save_in_background if background else self.save_project
        return write(self.tracker.saved_path) is not None

    def save_as(self, *, background: bool = False) -> bool:
        """*Tallenna nimellä…*: the project."""
        choice = self.ask_save()
        return choice is not None and self.save_choice(choice, background=background) is not None

    def save_settings_as(self) -> bool:
        """*Tallenna vain kaavan asetukset…* in the menu of *Tallenna*."""
        choice = self.ask_save(what=panels.SAVE_SETTINGS, title="Tallenna vain kaavan asetukset")
        return choice is not None and self.save_choice(choice) is not None

    def ask_save(
        self, *, start: str = "", what: str = panels.SAVE_PROJECT, title: str = "Tallenna nimellä"
    ) -> panels.SaveChoice | None:
        """The system's save dialog (the smoke tests replace it)."""
        from kaavamaaraysavustaja.plugin import file_dialog

        return file_dialog.ask_save(self, title, start or self._start_path(), what)

    def save_choice(self, choice: panels.SaveChoice, *, background: bool = False) -> Path | None:
        """The answer of the save dialog: the settings, or the project."""
        if choice.what == panels.SAVE_SETTINGS:
            saved = self.save_settings_file(
                panels.save_target(choice.path, panels.SAVE_SETTINGS), asked=choice.asked
            )
        else:
            path = panels.save_target(choice.path, panels.SAVE_PROJECT)
            if not self.may_replace(path, choice.asked):
                self.session.status.setText("Tallennus peruttu: tiedostoa ei korvattu.")
                return None
            saved = self.save_in_background(path) if background else self.save_project(path)
        if saved is not None:
            self.remember_work_folder(saved)
        return saved

    def may_replace(self, path: Path, asked: bool) -> bool:
        """An existing other file is replaced only when the user agrees (``asked``: already did in
        the system's dialog)."""
        saved = self.tracker.saved_path
        same = saved is not None and Path(saved).resolve() == path.resolve()
        return asked or same or not path.exists() or self.session.confirm_overwrite([path])

    def save_project_file(self) -> None:  # the name of earlier versions
        self.save_as()

    def before_saving(self) -> bool:
        """What a panel does to its project first; False: there is nothing to save."""
        return True

    @staticmethod
    def _project_file(path: Path) -> Path:
        path = Path(path)
        if path.name.endswith(recovery.PROJECT_SUFFIX):
            return path
        return path.with_name(path.name.removesuffix(".json") + recovery.PROJECT_SUFFIX)

    def save_in_background(
        self, path: Path, *, then=None, failed=None, row: bool = True, handing_over: bool = False
    ) -> Path | None:
        """The button *Tallenna* and the handover (ADR-0037 part E): the project as it is now is
        written in a background task, so a slow network drive does not stop QGIS. ``then(path)`` or
        ``failed(text)`` in the end. Returns the file, or None if the saving did not begin (or, when
        tasks are run at once, failed)."""
        if self.session.tasks:
            self.session.notify("Työ on käynnissä. Odota se ensin.", warning=True)
            return None
        if not handing_over and not self.before_saving():
            return None
        path = self._project_file(path)
        project, count = self.current_state(), self.tracker.count  # a copy: the work can go on
        errors: list[str] = []

        def done(task) -> None:
            self.saving = False
            if task.error is not None:
                errors.append(f"Projektin tallennus epäonnistui: {task.error}")
                self.session.notify(errors[0], warning=True)
                self.session.status.setText(errors[0])
                if failed is not None:
                    failed(errors[0])
                return
            self._saved(path, count)
            self.session.done(f"Projekti tallennettu: {path}")
            if then is not None:
                then(path)

        self.saving = True
        self.session.start_task(
            "Tallennetaan luovutusta" if handing_over else "Tallennetaan projektia",
            lambda _task: recovery.save_project(project, path),
            done,
            row=row,
            can_cancel=False,
        )
        return None if errors else path

    def wait_for_saving(self, seconds: float = 120) -> bool:
        """Before closing QGIS, opening another project or a save at once: the file being written
        first. Returns False if it is not ready in time (the changes then count as unsaved)."""
        end = time.monotonic() + seconds
        while self.saving and time.monotonic() < end:
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents, 50)
            time.sleep(0.01)
        return not self.saving

    def save_project(self, path: Path) -> Path | None:
        """The project written at once (the questions before closing or opening, the QGIS project)."""
        if not self.wait_for_saving() or not self.before_saving():
            return None
        path = self._project_file(path)
        try:
            recovery.save_project(self.current_state(), path)
        except OSError as error:
            self.session.notify(f"Projektin tallennus epäonnistui: {error}", warning=True)
            return None
        self._saved(path)
        self.session.done(f"Projekti tallennettu: {path}")
        return path

    def _saved(self, path: Path | None, count: int | None = None) -> None:
        """Saved or opened: clean, the recovery file is no longer needed. ``count``: changes made
        after it, during a background save, are still unsaved."""
        self._recovery_timer.stop()
        self.tracker.mark_saved(path, count)
        if self.tracker.has_unsaved:
            self._recovery_timer.start()
            self.session.show_unsaved(True)
            return
        recovery.remove_recovery(self.recovery_written)
        self.recovery_written = None
        self.session.show_unsaved(False)

    def ask_open(self, what: str = panels.SAVE_PROJECT) -> panels.OpenChoice | None:
        """The system's open dialog (the smoke tests replace it)."""
        from kaavamaaraysavustaja.plugin import file_dialog

        saved = self.tracker.saved_path
        start = self.work_folder() or (str(saved.parent) if saved is not None else self._settings_folder())
        title = "Avaa vain kaavan asetukset" if what == panels.SAVE_SETTINGS else "Avaa"
        return file_dialog.ask_open(self, title, start, what)

    def open_file(self, what: str = panels.SAVE_PROJECT) -> bool:
        """*Avaa…*: a project (replaces the view; unsaved changes ask first); *Avaa vain
        asetukset…*, or a settings file: only the settings (chosen parts)."""
        choice = self.ask_open(what)
        if choice is None:
            return False
        self.remember_work_folder(choice.path)
        if choice.what == panels.SAVE_SETTINGS:
            return self.open_settings_file(choice.path)
        if not self.ask_save_changes():
            return False
        return self.open_path(Path(choice.path))

    def open_project_file(self) -> None:  # the name of earlier versions
        self.open_file()

    def open_path(self, path: Path) -> bool:
        try:
            project = recovery.load_project_file(path)
        except (OSError, ValueError, recovery.RecoveryError) as error:
            self.session.notify(f"Projektia ei voi avata: {error}", warning=True)
            return False
        if path.name.endswith(recovery.RECOVERY_SUFFIX):  # a recovery opened by hand: unsaved work
            item = recovery.read_recovery(path)
            opened = self.open_project(project, item.saved_path, unsaved=True)
            if opened:
                self.recovery_written = path  # replaced by the next recovery, removed on saving
            return opened
        return self.open_project(project, path)

    def open_project(
        self, project: ConversionProject, path: Path | None = None, *, unsaved: bool = False
    ) -> bool:
        """A saved plan: the layers (added to the map if missing), the choices and the result.
        A project saved before the conversion fills the layers and the choices only. A project of
        another role (``core/panels.py``) is offered to its own panel."""
        role = panels.project_role(project)
        if role != self.role:
            return self.open_in_other_panel(role, path)
        try:
            settings = plan.settings_from_project(project)
        except plan.PlanError as error:
            self.session.notify(str(error), warning=True)
            return False
        session = self.session
        with self.tracker.quiet():
            self.settings = settings
            self._mark_role()
            missing, added = self._show_sources(settings.source)
            self.data, self.grouping = None, None
            self._read_themes = self.data_notes = self.boundary_diffs = None
            self.gathered_main = ""
            self._merged_base = None
            session.decisions = list(project.decisions)
            session.drafts = {}
            session.restore_policies(project)
            if project.plan is not None:
                session.previous = project
                session.set_project(project)
                self.after_project()
                step = self.opened_step(True)
            else:  # saved before the conversion
                session.previous = None
                if session.is_plan():
                    session.project = None
                    session.refresh_units()
                self.fill_form()
                self.show_themes()
                step = self.opened_step(False)
            session.show_page(self)
            self.steps.setCurrentIndex(step)
        self._saved(path)
        if unsaved:
            self.changed()
        if missing and merge.is_merged(project):  # the layers are on the planners' computers
            session.status.setText(
                "Yhdistetty kaava avattu. Teemojen tasoja ei ole tällä koneella, joten kaava muunnetaan "
                "tallennetuista kohteista. " + merge.update_text(project)
            )
        elif missing:
            session.notify("Tasoja ei löytynyt: " + "; ".join(missing), warning=True)
        elif added:
            session.status.setText(f"Projekti avattu; kartalle lisättiin tasot: {', '.join(added)}.")
        doubtful = plan.description_as_text(themes_of(settings.source))
        if doubtful:  # guessed by an earlier version (ADR-0032 V-3)
            session.notify(" ".join(doubtful), warning=True)
        return True

    def open_in_other_panel(self, role: str, path: Path | None) -> bool:
        """A project of another panel: opened there when the user agrees (the plugin sets
        ``open_elsewhere``), else a notice naming the panel."""
        text = panels.wrong_panel_text(role, self.role)
        if self.open_elsewhere is not None and path is not None and self.ask_open_elsewhere(text):
            return bool(self.open_elsewhere(role, Path(path)))
        self.session.notify(panels.not_opened_text(role, self.role), warning=True)
        return False

    def ask_open_elsewhere(self, text: str) -> bool:
        """The question (a wrapper: the smoke tests replace it)."""
        answer = QMessageBox.question(self, "Kaavamääräysavustaja", f"{text} Avataanko se siellä?")
        return answer == QMessageBox.StandardButton.Yes

    # ==================================================================================
    # Unfinished work (T-28 H6): changes, the recovery file and the QGIS project

    def changed(self, *_args) -> None:
        """The one "changed" notice: the dock and the QGIS project are marked, and the recovery
        file is written after a pause. Filling the forms and opening are not changes."""
        if not self.tracker.mark_changed():
            return
        self.session.show_unsaved(True)
        self._recovery_timer.start()
        from qgis.core import QgsProject

        QgsProject.instance().setDirty(True)

    def write_recovery_now(self) -> Path | None:
        """The recovery file to the profile folder (also at once, e.g. when the QGIS project
        changes). An earlier recovery file under another plan name is removed."""
        self._recovery_timer.stop()
        if not self.tracker.has_unsaved:
            return None
        try:
            path = recovery.write_recovery(
                self.recovery_dir(),
                self.current_state(),
                saved_path=self.tracker.saved_path,
                qgis_project=self._qgis_file() or None,
            )
        except (OSError, RuntimeError) as error:  # RuntimeError: a layer was deleted under the view
            self.session.notify(f"Palautustiedoston tallennus epäonnistui: {error}", warning=True)
            return None
        if self.recovery_written is not None and self.recovery_written != path:
            recovery.remove_recovery(self.recovery_written)
        self.recovery_written = path
        return path

    def pending_recovery(self) -> recovery.Recovery | None:
        """A recovery newer than its saved project, when the view is empty."""
        if self.has_work() or self.tracker.has_unsaved:
            return None
        item = recovery.latest_recovery(self.recovery_dir())
        if item is None and self.recovery_subfolder:  # the dock's Kaava aineistosta before 0.13.1
            older = recovery.latest_recovery(recovery_folder())
            if older is not None and panels.project_role(older.project) == self.role:
                item = older
        return item

    def offer_recovery(self) -> str | None:
        """When the dock opens: *Jatka / Aloita alusta / Näytä tiedosto*."""
        item = self.pending_recovery()
        if item is None:
            return None
        answer = self.resume_answer(item)
        self.resolve_recovery(item, answer)
        return answer

    def resolve_recovery(self, item: recovery.Recovery, answer: str) -> None:
        if answer == "jatka":
            if self.open_project(item.project, item.saved_path, unsaved=True):
                self.recovery_written = item.path
                self.session.status.setText(f"Kesken jäänyt kaava palautettu ({item.path.name}).")
        elif answer == "alusta":
            recovery.remove_recovery(item.path)
            self.session.status.setText("Palautustiedosto poistettu; aloitetaan alusta.")
        elif answer == "nayta":
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(item.path.parent)))
            self.session.status.setText(f"Palautustiedosto: {item.path}. Avaa se työkalurivin kohdasta Avaa…")

    def resume_answer(self, item: recovery.Recovery) -> str:
        """The dialog (a wrapper: offscreen tests cannot run exec())."""
        box = QMessageBox(
            QMessageBox.Icon.Question, "Kaavamääräysavustaja", recovery.resume_question(item), parent=self
        )
        buttons = {
            box.addButton("Jatka", QMessageBox.ButtonRole.AcceptRole): "jatka",
            box.addButton("Aloita alusta", QMessageBox.ButtonRole.DestructiveRole): "alusta",
            box.addButton("Näytä tiedosto", QMessageBox.ButtonRole.ActionRole): "nayta",
        }
        box.setInformativeText(f"Palautustiedosto: {item.path}")
        box.exec()
        return buttons.get(box.clickedButton(), "nayta")

    def ask_save_changes(self) -> bool:
        """Before closing QGIS, *Resetoi lomake* or opening another conversion project: unsaved
        changes ask *Tallenna… / Älä tallenna / Peruuta*. Returns whether to go on."""
        self.wait_for_saving()
        if not self.tracker.has_unsaved:
            return True
        answer = self.save_changes_answer(recovery.save_question(self.current_state(), self.work_where))
        if answer == "tallenna":
            return self.save()
        if answer == "ala":
            self.discard_changes()
            return True
        return False

    def discard_changes(self) -> None:
        """*Älä tallenna*: the changes and their recovery file are dropped."""
        self._recovery_timer.stop()
        recovery.remove_recovery(self.recovery_written)
        self.recovery_written = None
        self.tracker.mark_saved(self.tracker.saved_path)
        self.session.show_unsaved(False)

    def save_changes_answer(self, text: str) -> str:
        """The dialog (a wrapper: offscreen tests cannot run exec())."""
        box = QMessageBox(QMessageBox.Icon.Warning, "Kaavamääräysavustaja", text, parent=self)
        buttons = {
            box.addButton("Tallenna…", QMessageBox.ButtonRole.AcceptRole): "tallenna",
            box.addButton("Älä tallenna", QMessageBox.ButtonRole.DestructiveRole): "ala",
            box.addButton("Peruuta", QMessageBox.ButtonRole.RejectRole): "peruuta",
        }
        box.exec()
        return buttons.get(box.clickedButton(), "peruuta")

    def open_sidecar_answer(self, path: Path) -> bool:
        """The dialog (a wrapper): open the conversion project next to the QGIS project?"""
        answer = QMessageBox.question(
            self,
            "Kaavamääräysavustaja",
            f"QGIS-projektiin kuuluu kaavan muunnosprojekti {path.name}. Avataanko se?",
        )
        return answer == QMessageBox.StandardButton.Yes

    # -- the QGIS project ---------------------------------------------------------------

    def recovery_dir(self) -> Path:
        """The recovery folder of the panel (the dock's view: the folder itself)."""
        folder = recovery_folder()
        return folder / self.recovery_subfolder if self.recovery_subfolder else folder

    @staticmethod
    def _qgis_file() -> str:
        from qgis.core import QgsProject

        return QgsProject.instance().fileName()

    def connect_qgis(self) -> None:
        """The QGIS project's signals and the close filter of the main window (removed in
        :meth:`disconnect_qgis`, so reloading the plugin leaves nothing connected)."""
        from qgis.core import QgsProject

        if self._qgis_connected:
            return
        project = QgsProject.instance()
        project.writeProject.connect(self.qgis_project_written)
        project.readProject.connect(self.qgis_project_read)
        project.aboutToBeCleared.connect(self.qgis_project_clearing)
        project.cleared.connect(self.qgis_project_cleared)
        self._qgis_connected = True
        iface = self.session.iface
        window = iface.mainWindow() if iface is not None and hasattr(iface, "mainWindow") else None
        if window is not None:
            self._close_guard = CloseGuard(self.session.ask_save_on_close, window)
            window.installEventFilter(self._close_guard)

    def disconnect_qgis(self) -> None:
        from qgis.core import QgsProject

        self.wait_for_saving()  # the task must not outlive the panel
        self._recovery_timer.stop()
        if self._qgis_connected:
            project = QgsProject.instance()
            for signal, slot in (
                (project.writeProject, self.qgis_project_written),
                (project.readProject, self.qgis_project_read),
                (project.aboutToBeCleared, self.qgis_project_clearing),
                (project.cleared, self.qgis_project_cleared),
            ):
                try:
                    signal.disconnect(slot)
                except (TypeError, RuntimeError):
                    pass
            self._qgis_connected = False
        if self._close_guard is not None:
            self._close_guard.window.removeEventFilter(self._close_guard)
            self._close_guard.deleteLater()
            self._close_guard = None

    def qgis_project_written(self, *_args) -> Path | None:
        """The QGIS project is saved: the conversion project is saved next to it
        (``<qgis-projekti>.kma.json``) and its path is written into the QGIS project, nothing
        else. A file the user saved to elsewhere is updated too and stays the one *Tallenna*
        uses."""
        from qgis.core import QgsProject

        qgis_file = self._qgis_file()
        if not qgis_file or not (self.has_work() or self.tracker.has_unsaved):
            return None
        own = self.tracker.saved_path
        beside = self.save_project(recovery.sidecar_path(qgis_file, self.sidecar_kind))
        if beside is None:
            return None
        if own is not None and own.resolve() != beside.resolve():
            self.save_project(own)
        for key, value in recovery.qgis_entries(beside, qgis_file, self.qgis_key).items():
            QgsProject.instance().writeEntry(recovery.QGIS_SCOPE, key, value)
        self.session.status.setText(f"QGIS-projektin mukana tallennettu kaavan muunnosprojekti: {beside}")
        return beside

    def qgis_project_clearing(self) -> Path | None:
        """Another QGIS project is opened or a new one started (cannot be cancelled): unsaved
        changes go to the recovery file while the layers are still there, and the user is told.
        If QGIS's own question saved the project (writeProject), there is nothing to tell."""
        self.wait_for_saving()
        if not self.tracker.has_unsaved:
            return None
        path = self.write_recovery_now()
        if path is not None:
            self.session.notify(recovery.recovery_notice(path, self.work_what, self.panel_where))
            self.recovery_written = None  # kept: offered when the dock opens next time
        self.tracker.reset()
        self.session.show_unsaved(False)
        return path

    def qgis_project_cleared(self) -> None:
        """The layers are gone: the view is emptied."""
        if self.has_work():
            self.forget_plan()

    def forget_plan(self) -> None:
        session = self.session
        if session.is_plan() or self.themes:
            session.decisions = []
            session.drafts = {}
        if session.is_plan():
            session.project = session.previous = None
            session.refresh_units()
            session.refresh_counts()
        self.reset()

    def qgis_project_read(self, *_args) -> None:
        """A QGIS project was opened: its conversion project is offered after the reading."""
        QTimer.singleShot(0, self.offer_sidecar)

    def offer_sidecar(self) -> Path | None:
        from qgis.core import QgsProject

        if self.has_work() or self.tracker.has_unsaved:
            return None
        entry, _ = QgsProject.instance().readEntry(recovery.QGIS_SCOPE, self.qgis_key, "")
        path = recovery.offered_sidecar(entry, self._qgis_file(), self.sidecar_kind)
        if path is None or not self.open_sidecar_answer(path):
            return None
        return path if self.open_path(path) else None

    def _show_sources(self, source: PlanSource) -> tuple[list[str], list[str]]:
        """The themes of saved or imported settings in the theme table (a layer missing from the
        map is added from its file). Returns (missing, added)."""
        missing, added = [], []
        for theme in themes_of(source):
            for _, layer_source in plan.theme_sources(theme):
                layer, new = qlayers.find_or_add_layer(layer_source, group=theme.name or "")
                if layer is None:
                    missing.append(f"{layer_source.path} ({layer_source.layer or ''})")
                elif new:
                    added.append(layer.name())
                else:  # a database source of 0.15.0–0.15.1: no credentials, the table's name
                    qlayers.adopt_identity(layer_source, layer)
        self.themes = plan.dock_themes(source, theme_roles.role_words(self.kb))
        self.main_choice = source.main_theme or ""
        self.refresh_layers()
        return missing, added

    # ==================================================================================
    # Settings file (T-28 H4): *Vie asetukset…* and *Tuo asetukset…* (logic in core/plan.py)

    def _settings_folder(self) -> str:
        return self._typed_folder() or self.session.export_folder().strip() or ""

    def _typed_folder(self) -> str:
        """The folder of the export, where the panel has one."""
        return self.folder.text().strip() if self.can_export else ""

    def save_settings_file(self, path: Path, *, asked: bool = False) -> Path | None:
        """*Tallenna vain kaavan asetukset…*: an existing file is replaced only when the user agrees
        (``asked``: already did in the system's dialog)."""
        overwrite = False
        existing = plan.existing_settings_file(path)
        if existing is not None:
            if not asked and not self.session.confirm_overwrite([existing]):
                self.session.status.setText("Tallennus peruttu: tiedostoa ei korvattu.")
                return None
            overwrite = True
        return self.export_settings(Path(path), overwrite=overwrite)

    def export_settings(self, path: Path, *, overwrite: bool = False) -> Path | None:
        """The present choices to ``path``: the layers and fields, the plan form, policies,
        decisions (also K16) and letter codes. An existing file is replaced only with
        ``overwrite`` (asked first)."""
        try:
            self.read_sources()
        except plan.PlanError:  # no theme yet: the plan form and letter codes only
            self._source_without_layers()
        self.store_form()
        text = plan.settings_to_yaml(
            self.settings, list(self.session.decisions), self.session.overrides(), path, project=self.project
        )
        try:
            written = plan.write_settings(path, text, overwrite=overwrite)
            what = plan.settings_parts_text(plan.settings_from_yaml(written))
        except (plan.PlanError, OSError) as error:
            self.session.notify(f"Asetusten tallennus epäonnistui: {error}", warning=True)
            return None
        self.session.done(f"Asetukset tallennettu: {written.name} ({what}).", written.parent)
        return written

    def open_settings_file(self, path: Path) -> bool:
        """*Avaa vain kaavan asetukset…*: the summary and the parts to take (a settings file or a
        project's settings)."""
        from kaavamaaraysavustaja.plugin.dialogs import ImportDialog

        imported = self.read_settings_file(Path(path))
        if imported is None:
            return False
        dialog = ImportDialog(self.import_summary(imported), self)
        if not dialog.exec():
            self.session.status.setText("Asetusten avaus peruttu.")
            return False
        self.import_settings(imported, dialog.chosen())
        return True

    def read_settings_file(self, path: Path) -> plan.PlanSettings | None:
        try:
            return plan.settings_from_file(path)
        except plan.PlanError as error:
            self.session.notify(f"Asetustiedostoa ei voi lukea: {error}", warning=True)
            return None

    def _current_settings(self) -> plan.PlanSettings:
        """The present choices: the settings with the form, the decisions and the policies."""
        self.store_form()
        if self.themes:
            self.read_sources()
        current = copy.copy(self.settings)
        current.decisions = list(self.session.decisions)
        current.overrides = self.session.overrides()
        return current

    def _headings(self) -> list[str] | None:
        """The titles of the plan (None = not gathered yet: unknown titles cannot be told)."""
        project = self.project
        units = project.units if project is not None else (self.grouping.units if self.grouping else None)
        return None if units is None else [u.heading for u in units if u.heading]

    @staticmethod
    def _layer_available(source) -> bool:
        if not plan.is_database_source(source.path) and Path(source.path).exists():
            return True
        return qlayers.find_layer(source) is not None

    def import_summary(self, imported: plan.PlanSettings) -> plan.ImportSummary:
        return plan.import_summary(
            self._current_settings(), imported, headings=self._headings(), available=self._layer_available
        )

    def import_settings(self, imported: plan.PlanSettings, chosen: set[str]) -> plan.ImportNotice:
        """Take the chosen parts: the forms and tables are filled; a converted plan is converted
        again by the rule of H2 (always in the plan view), otherwise the choices wait."""
        new, notice = plan.merge_settings(
            self._current_settings(),
            imported,
            chosen,
            headings=self._headings(),
            available=self._layer_available,
        )
        session = self.session
        session.decisions = list(new.decisions)
        new.decisions = []  # the decision log is the session's (build adds settings.decisions)
        self.settings = new
        self._mark_role()
        if notice.taken:
            self.changed()
        if "linjaukset" in notice.taken:
            for policy, option in new.overrides.items():
                session.choose_policy(policy, option)
        missing = []
        if "tasot" in notice.taken:
            with self.tracker.quiet():
                missing, _ = self._show_sources(new.source)
        if "kaava" in notice.taken or self.level.count():
            self.fill_form()
        if notice.details or missing:
            session.notify(
                f"Asetusten tuonti: ristiriitoja {len(notice.conflicts)}, tuntemattomia otsikoita "
                f"{len(notice.unknown_headings)}; omat valintasi jäivät voimaan.",
                details="\n".join([*notice.details, *missing]),
            )
        if self.grouping is not None or self.project is not None:
            units = self.project.units if self.project else self.grouping.units
            features = self.project.features if self.project else self.grouping.features
            self.show_merges(units, features)
        if self.project is not None:
            self.show_checks()
            if notice.taken and workflow.rerun_after_decision(session.run_settings()):
                self._import_notice = notice
                self.convert()
                if self._import_notice is not None and not session.tasks:  # the re-run could not start
                    self._import_notice = None
                    session.status.setText(plan.import_status(notice))
                return notice
        session.status.setText(plan.import_status(notice))
        return notice

    def reset(self) -> None:
        """The view emptied (*Resetoi lomake*, another QGIS project): clean again. The recovery
        file is not removed here: saving or *Älä tallenna* already did, and after a QGIS project
        change it is offered next time."""
        self._recovery_timer.stop()
        self.tracker.reset()
        self.recovery_written = None
        self.session.show_unsaved(False)
        with self.tracker.quiet():
            self.session.reset_policies()  # the defaults of the Asetukset window (ADR-0031)
            self._reset_views()

    def _reset_views(self) -> None:
        self.themes, self.main_choice, self.gathered_main = [], "", ""
        self._read_themes = self.data_notes = self.boundary_diffs = None
        self.settings = plan.PlanSettings(PlanSource(), plan.default_plan_settings(self.kb))
        self._mark_role()
        self.syke_result = None
        self.data = self.grouping = None
        self._merged_base = None
        self.show_merge_cards()
        self.notes_list.clear()
        self.notes_box.setVisible(False)
        self._import_notice = None
        self.table.setRowCount(0)
        self.codes.setRowCount(0)
        self.suggestions = {}
        self.missing_codes.setVisible(False)
        self.checks.clear()
        self.result.clear()
        self.geometry_check = None
        self.show_geometry()
        self._remove_national_map()
        self.groups_summary.setText("Kokoa ensin kaavamääräykset vaiheessa 1 Tasot.")
        self.convert_summary.setText("Muunna ensin kaava vaiheessa 2 Määräykset.")
        self.show_merges([], [])
        self.level.clear()
        if self.can_export:
            self.stem.clear()
            self.overwrite.setChecked(False)
            self.syke.setChecked(False)
        self.refresh_layers()
        self.fill_export()
        self.steps.setCurrentIndex(0)


def _geometry_check(kb, project, should_stop=None, boundaries=None, previous=None):
    """(check, error text): the geometry check in a task; an error does not stop the work.
    ``boundaries``: (the boundary differences of the themes, the main theme) to list as notes;
    ``previous``: the check before, used again when the geometries have not changed."""
    try:
        check = geometry.run_check(
            kb, project, lambda data: qgeometry.run_checks(data, should_stop), previous
        )
        if boundaries is not None and boundaries[0]:
            check = geometry.with_boundaries(check, geometry.boundary_issues(*boundaries))
        return check, None
    except Exception as error:  # noqa: BLE001 (shown to the user, the conversion or export goes on)
        return None, str(error)


def _boundary_differences(kb, data, prepared, main: str):
    """The other themes' boundaries against the main theme's (ADR-0028, K-6) in QGIS:
    (differences, the themes compared); nothing for one theme."""
    if prepared is None or not data.boundaries or len(data.boundaries) < 2 or not main:
        return [], []  # one theme, or a merged plan converted from its saved objects
    inner = geometry.geometry_settings(kb).inner_buffer
    return qgeometry.boundary_differences(data.boundaries, main, prepared.boundary_layers, inner)
