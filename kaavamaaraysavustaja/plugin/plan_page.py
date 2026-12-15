"""The dock view *Kaava aineistosta* (ADR-0025, 4B; plan chapters 4.1–4.4, 4.6–4.7 and 8).

Steps: 1 Tasot (boundary and plan object layers, feature type and fields), 2 Määräykset (the
groups with their feature counts, near-same texts K16, selecting a group's features on the
map), 3 Muunnos (rule results by severity, letter codes; the questions and the editing are on
the dock's tab *2 Ehdotus*), 4 Kaava (plan information), 5 Geometria (the geometry checks
R-32–R-35 and Syke's geometry findings, the temporary map layers and the fixes for the export,
ADR-0025 part 4C) and 6 Vienti (coordinate system, outputs, local and Syke validation). The logic is in ``core/plan.py``; the QGIS layers are read
in ``linking/layers.py``; the work runs in ``QgsTask``s through the dock (``start_task``).
"""

from __future__ import annotations

import html
from pathlib import Path

from qgis.PyQt.QtCore import QEvent, QObject, Qt, QTimer, QUrl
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
    QLabel,
    QLineEdit,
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
    QTextBrowser,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja.core import geometry, plan, recovery, workflow
from kaavamaaraysavustaja.core.model import BoundarySource, ConversionProject, LayerSource, PlanSource
from kaavamaaraysavustaja.linking import geometry as qgeometry
from kaavamaaraysavustaja.linking import layers as qlayers

NONE = "(ei valittu)"
INTRO = (
    "Tee koko kaava paikkatietoaineistosta: valitse kaavan aluerajaus ja kaavakohteiden tasot, kokoa "
    "kohteiden kaavamääräykset ryhmiksi, tarkista muunnos ja vie kaava Ryhti-JSONina. Vaiheet etenevät "
    "vasemmalta oikealle."
)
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
    "Projekti: koko työ tuloksineen saman kaavan jatkamiseen. Asetukset: uudelleen käytettävä ”resepti” "
    "(valinnat ilman tulosta) toisen kaavan pohjaksi; Muokkaa-välilehden muutokset eivät siirry."
)
GEOMETRY_TAB = 4  # 5 Geometria
SEVERITY_COLORS = {"virhe": "#fde0dd", "varoitus": "#fff3cd"}
GEOMETRY_HELP = (
    "Tarkistus koskee vietäviä geometrioita (viennin koordinaatisto, millimetripyöristys). Raja on Syken "
    "testiympäristön mukainen: alle 1 cm:n rako, päällekkäisyys tai ylitys hyväksytään. Valitse rivi: kohde "
    "valitaan lähdetasolla ja kartta siirtyy virheeseen. Kun muutat lähdetasoa, kokoa ja muunna kaava "
    "uudelleen (2 Määräykset): tarkistus käyttää muunnoksessa luettuja geometrioita."
)
RECOVERY_DELAY_MS = 2000  # a change writes the recovery file after this pause (T-28 H6)
PROJECT_FILTER = "Muunnosprojekti (*.kma.json);;Palautustiedosto (*.palautus.json)"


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
    """Event filter of QGIS's main window: closing with unsaved changes (the plan, the templates) asks
    *Tallenna… / Älä tallenna / Peruuta*; *Peruuta* keeps QGIS open (T-28 H6, layer 4)."""

    def __init__(self, page: PlanPage, window):
        super().__init__(window)
        self.page = page
        self.window = window

    def eventFilter(self, obj, event):  # noqa: N802 (Qt API name)
        if (
            obj is self.window
            and event.type() == QEvent.Type.Close
            and not self.page.dock.ask_save_on_close()
        ):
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


def _e(text) -> str:
    return html.escape(str(text if text is not None else ""))


def _wrapped(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    return label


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


class LayerRow(QGroupBox):
    """A plan object layer: its feature type and fields (plan 4.1)."""

    def __init__(self, page: PlanPage, layer, source: LayerSource | None = None):
        super().__init__(layer.name())
        self.layer = layer
        fields = qlayers.field_names(layer)
        geometry = qlayers.geometry_kind(layer)
        guessed = plan.guess_fields(fields)
        form = QFormLayout(self)
        self.feature_type = _combo()
        for value in plan.feature_types_for(geometry):
            self.feature_type.addItem(plan.TYPE_LABELS[value], value)
        wanted = source.feature_type if source else plan.guess_feature_type(geometry, layer.name())
        self.feature_type.setCurrentIndex(max(0, self.feature_type.findData(wanted)))
        self.feature_type.setToolTip(
            "Arhon kaavakohteen tyyppi. Alueet ovat aluevarauksia tai osa-alueita (osa-alueet ovat "
            "aluevarausten päällä, esim. täydentävät aluekohteet)."
        )
        form.addRow("Kohdetyyppi", self.feature_type)

        def chosen(attribute: str, key: str | None) -> str | None:
            if source is not None:
                return getattr(source, attribute)
            return guessed.get(key) if key else None

        self.title = _field_combo(fields, chosen("title_field", "title"))
        form.addRow("Otsikko", self.title)
        self.text = _field_combo(fields, chosen("text_field", "text"))
        form.addRow("Teksti", self.text)
        self.letter_code = _field_combo(fields, chosen("letter_code_field", "letter_code"))
        form.addRow("Kirjaintunnus", self.letter_code)
        self.name = _field_combo(fields, chosen("name_field", None))
        self.name.setToolTip("Kaavakohteen nimi Ryhdissä. Ilman nimikenttää kohteille ei anneta nimeä.")
        form.addRow("Kohteen nimi", self.name)
        self.description = _field_combo(fields, chosen("description_field", None))
        form.addRow("Kohteen kuvaus", self.description)
        # ``activated`` is the user's choice only: filling the combos is not a change (H6)
        for combo in (
            self.feature_type,
            self.title,
            self.text,
            self.letter_code,
            self.name,
            self.description,
        ):
            combo.activated.connect(page.changed)
        remove = QPushButton("Poista taso")
        remove.clicked.connect(lambda: page.remove_layer(self, changed=True))
        form.addRow(remove)

    def to_source(self) -> LayerSource:
        path, name = qlayers.layer_identity(self.layer)
        return LayerSource(
            path=path,
            layer=name,
            feature_type=self.feature_type.currentData() or "",
            title_field=self.title.currentData() or "",
            text_field=self.text.currentData(),
            letter_code_field=self.letter_code.currentData(),
            name_field=self.name.currentData(),
            description_field=self.description.currentData(),
        )


class PlanPage(QWidget):
    def __init__(self, dock):
        super().__init__()
        self.dock = dock
        self.kb = dock.kb
        self.settings = plan.PlanSettings(PlanSource(), plan.default_plan_settings(self.kb))
        self.data: plan.SourceData | None = None  # the features as last read
        self.grouping: plan.Grouping | None = None
        self.rows: list[LayerRow] = []
        self.merge_groups: list[tuple[plan.MergeView, QButtonGroup]] = []
        self.buttons: list[QPushButton] = []
        self.suggestions: dict[str, plan.LetterCodeSuggestion] = {}  # of the letter code table
        self.geometry_check: geometry.GeometryCheck | None = None  # tab 5 Geometria
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._import_notice: plan.ImportNotice | None = None  # waits for the re-run after importing
        intro = _wrapped(f"<small>{_e(INTRO)}</small>")
        layout.addWidget(intro)
        # Unsaved changes and the recovery file (T-28 H6, logic in core/recovery.py).
        self.tracker = recovery.ChangeTracker()
        self.recovery_written: Path | None = None
        self._recovery_timer = QTimer(self)
        self._recovery_timer.setSingleShot(True)
        self._recovery_timer.setInterval(RECOVERY_DELAY_MS)
        self._recovery_timer.timeout.connect(self.write_recovery_now)
        self._close_guard: CloseGuard | None = None
        self._qgis_connected = False
        # The tools above the steps (T-28 H4 and H6): a row for the project and a row for the
        # settings, saving on the left and opening on the right, and what each holds.
        tools = QGridLayout()
        for row, (text, tip) in enumerate((("Projekti", PROJECT_HELP), ("Asetukset", SETTINGS_HELP))):
            label = QLabel(f"<b>{text}</b>")
            label.setToolTip(tip)
            tools.addWidget(label, row, 0)
        self.save_button = QToolButton()
        self.save_button.setText("Tallenna")
        self.save_button.setToolTip(
            f"{PROJECT_HELP}<br><br>Tallenna kirjoittaa projektin (*.kma.json). Ensimmäisellä kerralla "
            "kysytään nimi, sen jälkeen tallennetaan samaan tiedostoon. Nuolesta Tallenna nimellä…"
        )
        self.save_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.save_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.save_button.clicked.connect(self.save)
        menu = QMenu(self.save_button)
        self.save_as_action = menu.addAction("Tallenna nimellä…")
        self.save_as_action.triggered.connect(self.save_as)
        self.save_button.setMenu(menu)
        self.buttons.append(self.save_button)
        tools.addWidget(self.save_button, 0, 1)
        tools.addWidget(
            self._button(
                "Avaa projekti…",
                self.open_project_file,
                f"{PROJECT_HELP}<br><br>Avaa projekti (*.kma.json) tai palautustiedosto (*.palautus.json). "
                "Avaus korvaa näkymän sisällön; tallentamattomista muutoksista kysytään ensin.",
            ),
            0,
            2,
        )
        tools.addWidget(
            self._button(
                "Vie asetukset…",
                self.export_settings_file,
                f"{SETTINGS_HELP}<br><br>Vie asetukset kirjoittaa nykyiset valinnat tekstitiedostoon (YAML). "
                "Tasojen polut ovat suhteessa tiedostoon, joten reseptin voi siirtää aineiston mukana.",
            ),
            1,
            1,
        )
        tools.addWidget(
            self._button(
                "Tuo asetukset…",
                self.import_settings_file,
                f"{SETTINGS_HELP}<br><br>Tuo asetukset näyttää ensin yhteenvedon, ja valitset rasteilla, mitkä osat "
                "otetaan käyttöön (esim. pelkät kirjaintunnukset toisesta kaavasta). Omia valintojasi ei korvata.",
            ),
            1,
            2,
        )
        tools.setColumnStretch(1, 1)
        tools.setColumnStretch(2, 1)
        for button in self.buttons[1:]:
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addLayout(tools)
        self.tools_help = _wrapped(f"<small>{TOOLS_HELP}</small>")
        layout.addWidget(self.tools_help)
        self.steps = QTabWidget()
        self.steps.addTab(_scroll(self._layers_step()), "1 Tasot")
        self.steps.addTab(self._groups_step(), "2 Määräykset")
        self.convert_scroll = _scroll(self._convert_step())
        self.steps.addTab(self.convert_scroll, "3 Muunnos")
        self.steps.addTab(_scroll(self._plan_step()), "4 Kaava")
        self.steps.addTab(self._geometry_step(), "5 Geometria")
        self.steps.addTab(self._export_step(), "6 Vienti")
        layout.addWidget(self.steps, 1)
        self.refresh_layers()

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
        project = self.dock.project
        return project if project is not None and project.plan is not None else None

    # ==================================================================================
    # 1 Tasot

    def _layers_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        boundary = QGroupBox("Kaavan aluerajaus")
        form = QFormLayout(boundary)
        self.boundary = _combo()
        self.boundary.currentIndexChanged.connect(self._boundary_changed)
        form.addRow("Taso", self.boundary)
        self.boundary_name = _combo()
        form.addRow("Kaavan nimi", self.boundary_name)
        self.boundary_number = _combo()
        form.addRow("Kaavanumero", self.boundary_number)
        self.general_title = _combo()
        self.general_title.setToolTip(
            "Yleismääräysten otsikko (esim. YLEISMÄÄRÄYKSET). Ilman otsikkoa ryhmän otsikoksi tulee "
            f"{plan.GENERAL_TITLE}."
        )
        form.addRow("Yleismääräysten otsikko", self.general_title)
        self.general_text = _combo()
        self.general_text.setToolTip(
            "Kaavan yleismääräysten teksti: siitä tulee yksi yleismääräysryhmä, joka koskee koko kaava-aluetta. "
            f"{NONE} = kaavalla ei ole yleismääräyksiä."
        )
        form.addRow("Yleismääräysten teksti", self.general_text)
        for combo in (
            self.boundary,
            self.boundary_name,
            self.boundary_number,
            self.general_title,
            self.general_text,
        ):
            combo.activated.connect(self.changed)
        form.addRow(
            _wrapped(
                "<small>Aluerajaustasolla on oltava yksi kohde. Jos kohteita on useita, valitse kartalta "
                "yksi. Yleismääräysten kentät päätellään nimestä (yleismääräys ja otsikko tai teksti); "
                "valitse ne itse, jos nimet ovat muut.</small>"
            )
        )
        layout.addWidget(boundary)
        add = QGroupBox("Kaavakohteiden tasot")
        add_layout = QVBoxLayout(add)
        row = QHBoxLayout()
        self.add_combo = _combo()
        row.addWidget(self.add_combo, 1)
        row.addWidget(self._button("+ Lisää taso", self.add_chosen_layer))
        add_layout.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(
            self._button(
                "Lisää kaikki",
                self.add_all_layers,
                "Lisää kaikki projektin tasot, joilla on kaavamääräyksen otsikon kenttä (nimessä otsikko).",
            )
        )
        row.addWidget(
            self._button("Päivitä tasot", self.refresh_layers, "Päivitä projektin tasojen luettelo.")
        )
        add_layout.addLayout(row)
        self.layer_box = QVBoxLayout()
        add_layout.addLayout(self.layer_box)
        self.layers_hint = _wrapped()
        add_layout.addWidget(self.layers_hint)
        layout.addWidget(add)
        layout.addWidget(
            self._button(
                "Kokoa kaavamääräykset →",
                self.gather,
                "Lukee kohteet tasoilta ja kokoaa samat määräykset ryhmiksi (kohdetyyppi, otsikko ja teksti).",
            )
        )
        layout.addStretch(1)
        return page

    def refresh_layers(self) -> None:
        current = self.boundary.currentData()
        self.boundary.blockSignals(True)
        self.boundary.clear()
        self.add_combo.clear()
        for layer in qlayers.vector_layers():
            if qlayers.geometry_kind(layer) == "alue":
                self.boundary.addItem(layer.name(), layer.id())
            self.add_combo.addItem(layer.name(), layer.id())
        self.boundary.setCurrentIndex(max(0, self.boundary.findData(current)) if current else -1)
        if self.boundary.currentIndex() < 0 and self.boundary.count():
            names = [self.boundary.itemText(i).lower() for i in range(self.boundary.count())]
            guess = next((i for i, n in enumerate(names) if "rajaus" in n), 0)
            self.boundary.setCurrentIndex(guess)
        self.boundary.blockSignals(False)
        self._boundary_changed()
        self._update_hint()

    def _layer(self, layer_id):
        from qgis.core import QgsProject

        return QgsProject.instance().mapLayer(layer_id) if layer_id else None

    def _boundary_changed(self, *_args) -> None:
        layer = self._layer(self.boundary.currentData())
        fields = qlayers.field_names(layer) if layer else []
        for combo, word in ((self.boundary_name, "nimi"), (self.boundary_number, "nro")):
            old = combo.currentData()
            combo.clear()
            combo.addItem(NONE, None)
            for name in fields:
                combo.addItem(name, name)
            guess = old if old in fields else next((f for f in fields if word in f.lower()), None)
            combo.setCurrentIndex(max(0, combo.findData(guess)) if guess else 0)
        # K-4: guessed for a new boundary layer; the same layer keeps the choice, also (ei valittu)
        same = layer is not None and layer.id() == getattr(self, "_general_layer", None)
        self._general_layer = layer.id() if layer is not None else None
        guessed = plan.guess_general_fields(fields)
        for combo, key in ((self.general_title, "title"), (self.general_text, "text")):
            old = combo.currentData()
            combo.clear()
            combo.addItem(NONE, None)
            for name in fields:
                combo.addItem(name, name)
            guess = old if (same or old in fields) else guessed.get(key)
            guess = guess if guess in fields else None
            combo.setCurrentIndex(max(0, combo.findData(guess)) if guess else 0)

    def _set_general_fields(self, source: BoundarySource) -> None:
        """The general regulation fields of saved settings; ``None`` keeps the guess."""
        for combo, chosen in (
            (self.general_title, source.general_title_field),
            (self.general_text, source.general_text_field),
        ):
            if chosen is not None:
                combo.setCurrentIndex(max(0, combo.findData(chosen)) if chosen else 0)

    def add_layer(self, layer, source: LayerSource | None = None) -> LayerRow | None:
        if layer is None or any(r.layer.id() == layer.id() for r in self.rows):
            return None
        row = LayerRow(self, layer, source)
        self.rows.append(row)
        self.layer_box.addWidget(row)
        self._update_hint()
        return row

    def add_chosen_layer(self) -> None:
        layer = self._layer(self.add_combo.currentData())
        if layer is not None and layer.id() == self.boundary.currentData():
            self.dock.notify("Aluerajaustaso ei ole kaavakohteiden taso.", warning=True)
            return
        if self.add_layer(layer) is not None:
            self.changed()

    def add_all_layers(self) -> None:
        added = 0
        for layer in qlayers.vector_layers():
            if layer.id() == self.boundary.currentData():
                continue
            if "title" in plan.guess_fields(qlayers.field_names(layer)) and self.add_layer(layer):
                added += 1
        if added:
            self.changed()
        self.dock.status.setText(
            f"Lisättiin {added} tasoa." if added else "Uusia tasoja, joilla on otsikkokenttä, ei löytynyt."
        )

    def remove_layer(self, row: LayerRow, *, changed: bool = False) -> None:
        self.rows.remove(row)
        row.hide()
        row.setParent(None)
        row.deleteLater()
        self._update_hint()
        if changed:
            self.changed()

    def _update_hint(self) -> None:
        self.layers_hint.setText(
            "<small>Lisää tasot, joiden kohteilla on kaavamääräyksen otsikko (ja teksti).</small>"
            if not self.rows
            else f"<small>{len(self.rows)} kohdetasoa. Nimikenttää ei valita oletuksena: ilman sitä kohteille "
            "ei anneta nimeä.</small>"
        )

    def read_sources(self) -> None:
        """The layer choices into the settings (the plan form and letter codes are kept)."""
        layer = self._layer(self.boundary.currentData())
        if layer is None:
            raise plan.PlanError("Valitse kaavan aluerajauksen taso.")
        path, name = qlayers.layer_identity(layer)
        boundary = BoundarySource(
            path,
            name,
            self.boundary_name.currentData(),
            self.boundary_number.currentData(),
            general_title_field=self.general_title.currentData() or "",  # "" = chosen: none
            general_text_field=self.general_text.currentData() or "",
        )
        self.settings.source = PlanSource(
            boundary,
            [row.to_source() for row in self.rows],
            self.settings.source.plan,
            self.settings.source.letter_codes,
            self._geometry_fixes(),
        )

    def _geometry_fixes(self) -> list:
        """The approved fixes (K-10) of the plan, kept over a new reading or conversion."""
        source = self.project.plan_source if self.project is not None else self.settings.source
        return list(source.geometry_fixes) if source is not None else []

    def _prepared(self, srid: str | None = None):
        self.read_sources()
        boundary_layer = self._layer(self.boundary.currentData())
        pairs = [
            (row.layer, source) for row, source in zip(self.rows, self.settings.source.layers, strict=True)
        ]
        return qlayers.prepare(
            (boundary_layer, self.settings.source.boundary), pairs, srid or self._srid_setting()
        )

    def _srid_setting(self) -> str:
        return str(self.settings.plan.get("srid") or plan.export_srids(self.kb)[1])

    def layer_map(self) -> dict:
        """Layer key name → QGIS layer (for selecting features on the map)."""
        return {qlayers.key_name(row.layer): row.layer for row in self.rows}

    # ==================================================================================
    # 2 Määräykset

    def _groups_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.groups_summary = _wrapped("Kokoa ensin kaavamääräykset vaiheessa 1 Tasot.")
        layout.addWidget(self.groups_summary)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Otsikko", "Kohdetyyppi", "Kohteita", "Teksti (alku)", "Tila"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(True)
        self.table.itemSelectionChanged.connect(self._group_selected)
        self.table.setToolTip("Valitse rivi: ryhmän kohteet valitaan kartalla ja kartta siirtyy niihin.")
        layout.addWidget(self.table, 2)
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

    def show_groups(self) -> None:
        project = self.project
        if project is not None:
            units, features = project.units, project.features
        elif self.grouping is not None:
            units, features = self.grouping.units, self.grouping.features
        else:
            return
        boundary = self.data.boundary if self.data is not None else None
        source = self.settings.source.boundary
        rows = plan.group_rows(units, features)
        general = plan.general_rows(units, boundary, source)
        self.table.setRowCount(len(rows) + len(general))
        for n, row in enumerate([*rows, *general]):
            values = [
                f"{row.letter_code} {row.title}".strip(),
                plan.TYPE_LABELS.get(row.feature_type, row.feature_type),
                row.count_text,
                row.text,
                row.status,
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                item.setData(Qt.ItemDataRole.UserRole, row.unit_id)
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
        text += f"<br><small>{_e(plan.general_text(units, boundary, source))}</small>"
        if missing:
            text += (
                f"<br>✖ Kohteilta puuttuu kaavamääräyksen otsikko, joten ne jäisivät ilman ryhmää: "
                f"{_e(', '.join(missing[:8]))}{' …' if len(missing) > 8 else ''}."
            )
        self.groups_summary.setText(text)
        self.show_merges(units, features)

    def show_merges(self, units, features) -> None:
        while self.merge_box.count():
            widget = self.merge_box.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self.merge_groups = []
        views = plan.merge_views(units, features, self.dock.decisions)
        if not views:
            self.merge_box.addWidget(_wrapped("<small>Lähes samoja määräyksiä ei löytynyt.</small>"))
            return
        self.merge_box.addWidget(
            _wrapped(
                "<b>Lähes samat määräykset</b><br><small>Samalla otsikolla ja kohdetyypillä on tekstejä, jotka "
                "eroavat vähän. Oletuksena ryhmät ovat erilliset. Teksti on koskematon, joten yhdistäminen "
                "tarkoittaa toisen tekstin valitsemista. Valinta kirjataan päätöslokiin ja näkyy, kun "
                "muunnat.</small>"
            )
        )
        for view in views:
            box = QGroupBox(view.heading)
            layout = QVBoxLayout(box)
            layout.addWidget(
                _wrapped(
                    f"<small>{_e(plan.TYPE_LABELS.get(view.feature_type))}: ryhmä {_e(view.a.id)} "
                    f"({view.count_a} kohdetta) ja {_e(view.b.id)} ({view.count_b}). Ero: "
                    f"{_e(view.difference)}</small>"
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
            layout.addWidget(_wrapped(f"<small>Tila: {_e(state)}.</small>"))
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
        self.dock.decisions = plan.add_merge_decision(self.dock.decisions, decision)
        self.changed()
        self.dock._update_counts("Muunna, jotta valinta vaikuttaa ryhmiin.")
        self.dock.status.setText("Valinta tallennettu. Paina Muunna ja tarkista, jotta se vaikuttaa ryhmiin.")
        units = self.project.units if self.project else self.grouping.units
        features = self.project.features if self.project else self.grouping.features
        self.show_merges(units, features)

    def _group_selected(self) -> None:
        items = self.table.selectedItems()
        if not items:
            return
        unit_id = items[0].data(Qt.ItemDataRole.UserRole)
        features = (
            self.project.features if self.project else (self.grouping.features if self.grouping else [])
        )
        canvas = (
            self.dock.iface.mapCanvas()
            if self.dock.iface is not None and hasattr(self.dock.iface, "mapCanvas")
            else None
        )
        general = self.table.item(items[0].row(), 1).text() == plan.TYPE_LABELS[plan.GENERAL_TYPE]
        if general:  # the whole plan area: the boundary on the map
            layer = self._layer(self.boundary.currentData())
            fids = (list(layer.selectedFeatureIds()) or list(layer.allFeatureIds())) if layer else []
            if layer is not None:
                name = qlayers.key_name(layer)
                qlayers.select_features({name: fids}, {name: layer}, canvas)
            self.dock.status.setText(f"Yleismääräykset koskevat koko kaava-aluetta (ryhmä {unit_id}).")
        else:
            count = qlayers.select_features(plan.features_of(features, unit_id), self.layer_map(), canvas)
            self.dock.status.setText(f"Kartalla valittu {count} kohdetta (ryhmä {unit_id}).")
        if self.project is not None:  # the same group on the tab 2 Ehdotus
            for n in range(self.dock.units.count()):
                if self.dock.units.item(n).data(Qt.ItemDataRole.UserRole) == unit_id:
                    self.dock.units.setCurrentRow(n)
                    break

    # -- reading and converting (QgsTask) --------------------------------------------------

    def gather(self) -> None:
        try:
            prepared = self._prepared()
        except plan.PlanError as error:
            self.dock.notify(str(error), warning=True)
            return

        def work(task):
            data = qlayers.read(prepared, task.stopped)
            return data, plan.group_features(data.features)

        self.dock.start_task("Kaavamääräysavustaja: kohteiden luku", work, self._gathered)

    def _gathered(self, task) -> None:
        if task.error is not None:
            self.dock.notify(
                f"Kohteiden luku epäonnistui: {task.error}", warning=True, details=task.error_text
            )
            return
        self.data, self.grouping = task.result
        if self.project is not None:  # a new reading: the earlier conversion no longer shows it
            self.dock.project = None
            self.dock._fill_units()
        self.fill_form()
        self.show_groups()
        notes = list(self.data.warnings) + list(self.grouping.problems)
        self.dock.status.setText(
            f"Luettu {len(self.data.features)} kohdetta."
            + (f" Huomautuksia {len(notes)}: {notes[0]}" if notes else "")
        )
        self.steps.setCurrentIndex(1)

    def convert(self) -> None:
        """Read the layers and convert the plan (also *Aja uudelleen ratkaisuin* of a plan)."""
        try:
            prepared = self._prepared()
            self.store_form()
        except plan.PlanError as error:
            self.dock.notify(str(error), warning=True)
            return
        if self.dock.project is not None:
            self.dock.previous = self.dock.project
        kb, settings = self.kb, self.settings
        settings.overrides = self.dock._overrides()
        decisions, versions = list(self.dock.decisions), list(self.dock.versions())

        def work(task):
            data = qlayers.read(prepared, task.stopped)
            result = plan.build(kb, settings, data, decisions=decisions, versions=versions)
            return data, result, _geometry_check(kb, result.project, task.stopped)

        self.dock.start_task("Kaavamääräysavustaja: kaavan muunnos", work, self._converted)

    def _converted(self, task) -> None:
        notice, self._import_notice = self._import_notice, None
        if task.error is not None:
            self.dock.notify(
                f"Kaavan muunnos epäonnistui: {task.error}", warning=True, details=task.error_text
            )
            return
        self.data, result, (self.geometry_check, geometry_error) = task.result
        self.grouping = result.grouping
        self.dock.drafts = {}
        self.dock.set_project(result.project)
        self.after_project()
        if geometry_error:
            self.geometry_status.setText(f"Geometrian tarkistus epäonnistui: {geometry_error}")
        self.changed()  # a new conversion result is not saved yet
        self.dock.tabs.setCurrentWidget(self)
        self.steps.setCurrentIndex(2)
        if notice is not None:  # the conversion after Tuo asetukset…
            self.dock.status.setText(plan.import_status(notice, self.project))

    def after_project(self) -> None:
        """The views of a converted (or opened) plan."""
        project = self.project
        if project is None:
            return
        self.show_groups()
        self.show_checks()
        self.fill_form()
        self.fill_export()
        self.show_geometry()
        self.dock.status.setText(
            f"Kaava muunnettu: {len(project.features)} kaavakohdetta. {workflow.summary_text(project)}"
        )

    # ==================================================================================
    # 3 Muunnos

    def _convert_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.convert_summary = _wrapped("Muunna ensin kaava vaiheessa 2 Määräykset.")
        layout.addWidget(self.convert_summary)
        self.missing_codes = self._button(
            "",
            self.go_to_letter_codes,
            "Vie kirjaintunnusten taulukkoon. Ryhti vaatii kirjaintunnuksen ryhmältä, jossa on pääkäyttötarkoitus.",
        )
        self.missing_codes.setVisible(False)
        layout.addWidget(self.missing_codes)
        layout.addWidget(
            self._button(
                "Ratkaise kysymykset ja muokkaa ryhmiä →",
                lambda: self.dock.tabs.setCurrentIndex(1),
                "Avaa välilehden 2 Ehdotus: tulkintakysymykset (esim. kaavamääräyslaji, lähes samat) ja "
                "Muokkaa-välilehti. Tallenna ratkaisu muuntaa kaavan heti uudelleen.",
            )
        )
        self.checks = QTextBrowser()
        self.checks.setMinimumHeight(220)
        layout.addWidget(self.checks)
        codes = QGroupBox("Kirjaintunnukset ryhmille, joilla sitä ei ole")
        self.codes_box = codes
        codes_layout = QVBoxLayout(codes)
        codes_layout.addWidget(
            _wrapped(
                "<small>Muunnos ei antanut näille ryhmille kirjaintunnusta. Kirjoita tunnus (esim. A/V); sama "
                "tunnus annetaan kaikille saman otsikon ryhmille. Ryhti vaatii tunnuksen ryhmältä, jossa on "
                "pääkäyttötarkoitus (korostettu rivi). Ehdotus ei tallennu ennen kuin painat Tallenna.</small>"
            )
        )
        self.codes = QTableWidget(0, 4)
        self.codes.setHorizontalHeaderLabels(["Otsikko", "Kohdetyyppi", "Kirjaintunnus", "Ehdotus"])
        self.codes.setMinimumHeight(160)
        codes_layout.addWidget(self.codes)
        row = QHBoxLayout()
        row.addWidget(
            self._button(
                "Käytä ehdotuksia",
                self.use_suggestions,
                "Täyttää tyhjät kentät ehdotuksilla (aiempi tunnus, hyväksytyt muunnokset tai liite 4). Ei "
                "tallenna: tarkista ja paina Tallenna kirjaintunnukset.",
            )
        )
        row.addWidget(self._button("Tallenna kirjaintunnukset ja aja uudelleen", self.save_letter_codes))
        codes_layout.addLayout(row)
        layout.addWidget(codes)
        layout.addWidget(self._button("Aja muunnos uudelleen", self.convert))
        layout.addStretch(1)
        return page

    def show_checks(self) -> None:
        project = self.project
        if project is None:
            return
        lines = plan.check_lines(self.kb, project)
        self.convert_summary.setText(
            f"<b>{len(project.features)} kaavakohdetta.</b> {_e(workflow.summary_text(project))}"
        )
        self.checks.setHtml(plan.checks_html(lines))
        link = plan.missing_letter_codes_text(project)
        self.missing_codes.setText(f"{link} →" if link else "")
        self.missing_codes.setVisible(bool(link))
        rows = plan.letter_code_rows(project, self.settings)
        self.suggestions = plan.letter_code_suggestions(self.kb, project, self.settings)
        self.codes.setRowCount(len(rows))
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
        self.codes.resizeColumnsToContents()

    def letter_codes_in_table(self) -> dict[str, str]:
        return {
            self.codes.item(n, 0).text(): (self.codes.item(n, 2).text() if self.codes.item(n, 2) else "")
            for n in range(self.codes.rowCount())
        }

    def save_letter_codes(self) -> None:
        plan.set_letter_codes(self.settings, self.letter_codes_in_table())
        self.changed()
        self.convert()

    def use_suggestions(self) -> None:
        """*Käytä ehdotuksia*: only the empty fields are filled; nothing is saved."""
        table = self.letter_codes_in_table()
        filled = plan.fill_empty_letter_codes(table, self.suggestions)
        changed = 0
        for n in range(self.codes.rowCount()):
            heading = self.codes.item(n, 0).text()
            if filled[heading] != table[heading]:
                self.codes.setItem(n, 2, QTableWidgetItem(filled[heading]))
                changed += 1
        self.dock.status.setText(
            f"Ehdotukset täytetty {changed} tyhjään kenttään. Tarkista ja paina Tallenna kirjaintunnukset."
            if changed
            else "Tyhjille kentille ei ole ehdotuksia."
        )

    def go_to_letter_codes(self) -> None:
        """*Anna puuttuvat kirjaintunnukset (N)*: the table, at the first missing code."""
        self.dock.tabs.setCurrentWidget(self)
        self.steps.setCurrentWidget(self.convert_scroll)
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
        self.name = QLineEdit()
        form.addRow("Kaavan nimi", self.name)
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
        layout.addWidget(
            _wrapped(
                "<small>Nimi, numero ja yleismääräykset tulevat aluerajaustasolta. Kaavoitusteemoja ei vielä "
                "viedä. Kaavan nimi annetaan Arhossa myös tuontidialogissa.</small>"
            )
        )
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
                f"<small>⚠ {_e(c)} Avustaja noudattaa Ryhtiä; ei estä vientiä.</small>"
                for c in form.code_conflicts
            )
        )
        self.code_conflicts.setVisible(bool(form.code_conflicts))

    def fill_form(self) -> None:
        boundary = self.data.boundary if self.data is not None else None
        form = plan.plan_form(self.kb, self.settings, boundary)
        self.name.setText(form.name)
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
        units = self.project.units if self.project else (self.grouping.units if self.grouping else [])
        self.general_info.setText(
            f"<small><b>Yleismääräykset:</b> "
            f"{_e(plan.general_text(units, boundary, self.settings.source.boundary))}</small>"
        )

    def _fill_plan_types(self, form: plan.PlanForm) -> None:
        self._set_items(self.plan_type, form.plan_types, form.plan_type)
        names = dict(form.plan_types)
        self.plan_type_hint.setText(
            f"<small>Ehdotus kaavan nimestä: {_e(names[form.suggested])}.</small>"
            if form.suggested
            else "<small>Kaavan nimestä ei löytynyt kaavalajia: valitse se.</small>"
        )

    def _level_changed(self, *_args) -> None:
        values = dict(
            self.settings.plan, kaavataso=self.level.currentData(), kaavalaji=None, nimi=self.name.text()
        )
        boundary = self.data.boundary if self.data is not None else None
        form = plan.plan_form(self.kb, plan.PlanSettings(self.settings.source, values), boundary)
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
            self.dock.status.setText("Kaavan tiedot tallennettu; ne viedään, kun kaava on muunnettu.")
            return
        try:
            again = plan.update_plan_info(self.kb, project, self.settings)
        except plan.PlanError as error:
            self.dock.notify(str(error), warning=True)
            return
        if again:
            self.dock.status.setText("Kaavataso muuttui: kaava muunnetaan uudelleen.")
            self.convert()
            return
        self.show_checks()
        self.fill_export()
        self.show_geometry()  # e.g. another plan type: the check is stale
        self.dock.status.setText("Kaavan tiedot päivitetty.")

    # ==================================================================================
    # 6 Vienti ja validointi

    def _export_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.srid = _combo()
        self.srid.setToolTip(
            "Ryhdin sallimat järjestelmät. Oletus 3067 (ETRS-TM35FIN), jota Arhon oletetaan käyttävän. "
            "Geometriat muunnetaan QGISissa."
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
        self.syke = QCheckBox("Validoi myös Syken testiympäristössä (API-avain)")
        layout.addWidget(self.syke)
        layout.addWidget(
            _wrapped(
                "<small>Vienti kirjoittaa kaavan Ryhti-JSONina (.ryhti.json), muunnosprojektin (.kma.json) ja "
                "raportin (_raportti.md). Samannimisiä tiedostoja ei korvata: nimeen lisätään numero. Sama "
                "aineisto saa samat tunnisteet joka viennissä, joten Arhon uudelleentuonti korvaa saman "
                "kaavan.</small>"
            )
        )
        row = QHBoxLayout()
        row.addWidget(
            self._button("Tarkista", self.validate, "Ryhdin skeema, avustajan säännöt ja valinnaisesti Syke.")
        )
        row.addWidget(self._button("Vie", self.export))
        layout.addLayout(row)
        self.result = QTextBrowser()
        self.result.setOpenLinks(False)  # kma:geometria opens the tab 5 Geometria, files open outside
        self.result.anchorClicked.connect(self._result_link)
        layout.addWidget(self.result, 1)
        self.fill_export()
        return page

    def _result_link(self, url: QUrl) -> None:
        if url.toString() == "kma:geometria":
            self.steps.setCurrentIndex(GEOMETRY_TAB)
        else:
            QDesktopServices.openUrl(url)

    def fill_export(self) -> None:
        choices, default = plan.export_srids(self.kb)
        project = self.project
        current = project.plan.srid if project else self._srid_setting()
        self._set_items(self.srid, choices, current if any(c == current for c, _ in choices) else default)
        if not self.folder.text():
            self.folder.setText(self.dock.export_dir.text())
        if project is not None:
            self.stem.setPlaceholderText(plan.suggested_plan_stem(project))

    def choose_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Vientikansio", self.folder.text())
        if path:
            self.folder.setText(path)

    def _syke_key(self) -> str | None:
        from kaavamaaraysavustaja.plugin import auth
        from kaavamaaraysavustaja.validation.syke_public_api import api_key

        try:
            key = auth.load_api_key("syke") or api_key()
        except auth.AuthError as error:
            self.dock.notify(str(error), warning=True)
            return None
        if not key:
            self.dock.notify("Syken API-avain puuttuu: tallenna se kohdassa API-avaimet…", warning=True)
        return key

    def _work(self, srid: str, write: tuple[Path, str, bool] | None, key: str | None):
        """The task: geometries again in another coordinate system if needed, then the checks,
        the files and Syke."""
        project = self.project
        prepared = self._prepared(srid) if srid != project.plan.srid else None
        kb = self.kb

        def work(task):
            if prepared is not None:
                data = qlayers.read(prepared, task.stopped)
                plan.replace_geometries(project, data, srid)
            validation = plan.validate_local(kb, project)
            check, error = _geometry_check(kb, project, task.stopped)
            written = (
                plan.export_plan(kb, project, write[0], write[1], overwrite=write[2], geometry=check)
                if write
                else None
            )
            syke = plan.syke_plan(kb, project, key) if key else None
            if check is not None and syke is not None:
                geometry.with_syke(check, syke.issues)
            return validation, written, syke, (check, error)

        return work

    def _start(self, write) -> None:
        project = self.project
        if project is None:
            self.dock.notify("Muunna ensin kaava (vaihe 2 Määräykset → Muunna ja tarkista).", warning=True)
            return
        key = None
        if self.syke.isChecked():
            key = self._syke_key()
            if not key:
                return
        srid = self.srid.currentData() or project.plan.srid
        self.settings.plan["srid"] = srid
        try:
            work = self._work(srid, write, key)
        except plan.PlanError as error:
            self.dock.notify(str(error), warning=True)
            return
        title = "Kaavamääräysavustaja: kaavan vienti" if write else "Kaavamääräysavustaja: kaavan tarkistus"
        self.dock.start_task(title, work, self._done)

    def validate(self) -> None:
        self._start(None)

    def export(self) -> None:
        project = self.project
        if project is None:
            self.dock.notify("Muunna ensin kaava (vaihe 2 Määräykset → Muunna ja tarkista).", warning=True)
            return
        folder = self.folder.text().strip()
        if not folder:
            self.choose_folder()
            folder = self.folder.text().strip()
            if not folder:
                return
        stem = self.stem.text().strip() or plan.suggested_plan_stem(project)
        overwrite = False
        if self.overwrite.isChecked():
            existing = plan.existing_plan_exports(Path(folder), stem)
            if existing and not self.dock.confirm_overwrite(existing):
                self.dock.status.setText("Vienti peruttu: tiedostoja ei korvattu.")
                return
            overwrite = bool(existing)
        self.dock.export_dir.setText(folder)
        self.dock._save_settings()
        self._start((Path(folder), stem, overwrite))

    def _done(self, task) -> None:
        if task.error is not None:
            self.dock.notify(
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
                "projekti": "Muunnosprojekti",
                "ryhti": "Ryhti-JSON (koko kaava)",
                "markdown": "Raportti",
            }
            parts.append("<b>Viety:</b><ul>")
            parts += [
                f'<li>{_e(labels.get(k, k))}: <a href="{p.as_uri()}">{_e(p)}</a></li>'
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
        info = self.project.plan
        parts.append(f"<p>Koordinaattijärjestelmä EPSG:{_e(info.srid)}.</p>")
        parts.append(plan.validation_html(validation))
        mark = "✔" if check is not None and not check.count("virhe") else "✖"
        line = (
            geometry.export_line(check)
            if not geometry_error
            else f"Geometria: tarkistus epäonnistui ({geometry_error})."
        )
        parts.append(f'<p>{mark} <a href="kma:geometria">{_e(line)}</a></p>')
        if syke is not None:
            parts.append(plan.syke_plan_html(syke))
        self.result.setHtml("".join(parts))
        self.show_checks()
        state = "Kaava viety" if written else "Kaava tarkistettu"
        verdict = "ei virheitä" if validation.ok else f"virheitä {validation.errors}"
        if syke is not None:
            verdict += ", Syke hyväksyi" if syke.accepted else ", Syke ei hyväksynyt"
        self.dock.status.setText(f"{state}: {verdict}.")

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
        self.geometry_table = QTableWidget(0, 3)
        self.geometry_table.setHorizontalHeaderLabels(["Kohde", "Kuvaus", "Lähde"])
        self.geometry_table.verticalHeader().setVisible(False)
        self.geometry_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.geometry_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.geometry_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.geometry_table.setWordWrap(True)
        header = self.geometry_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._row_fitter = RowFitter(self.geometry_table)
        self.geometry_table.itemSelectionChanged.connect(self._geometry_selected)
        layout.addWidget(self.geometry_table, 1)
        self.geometry_detail = _wrapped(
            "<small>Valitse rivi, niin näet sen koko kuvauksen ja säännön.</small>"
        )
        layout.addWidget(self.geometry_detail)
        self.fix_button = self._button(
            "Korjaa viennissä…",
            self.fix_geometries,
            "Korjaa kelvottomat geometriat (R-35) vietäviksi: näet ensin muutokset kohteittain ja hyväksyt ne. "
            "Lähdetasoa ei muuteta.",
        )
        self.fix_button.setEnabled(False)
        layout.addWidget(self.fix_button)
        layout.addWidget(_wrapped(f"<small>{_e(GEOMETRY_HELP)} {_e(geometry.MANUAL_FIX_HELP)}</small>"))
        return page

    def show_geometry(self) -> None:
        """The list and the status of the latest check (also stale, after changes)."""
        check, project = self.geometry_check, self.project
        stale = check is not None and project is not None and geometry.is_stale(self.kb, project, check)
        self.geometry_status.setText(_e(geometry.status_text(check, stale)).replace("\n", "<br>"))
        rows = geometry.issue_rows(check) if check is not None else []
        self.geometry_table.setRowCount(len(rows))
        for n, row in enumerate(rows):
            values = [row.target, row.text, row.source]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(f"{row.severity}: {row.text}\n\n{row.tooltip}")
                item.setData(Qt.ItemDataRole.UserRole, row.index)
                if row.severity in SEVERITY_COLORS:
                    item.setBackground(QBrush(QColor(SEVERITY_COLORS[row.severity])))
                self.geometry_table.setItem(n, column, item)
        self.geometry_table.resizeRowsToContents()
        self.geometry_detail.setText("<small>Valitse rivi, niin näet sen koko kuvauksen ja säännön.</small>")
        self.fix_button.setEnabled(check is not None and bool(geometry.fixable_issues(check)) and not stale)
        self._update_map()

    def _update_map(self, *_args) -> None:
        check = self.geometry_check
        try:
            if not self.show_on_map.isChecked() or check is None:
                qgeometry.remove_issue_layers()
                return
            qgeometry.issue_layers(geometry.map_rows(check), check.srid)
        except RuntimeError as error:  # the QGIS project is closing
            self.dock.status.setText(f"Tarkistustasoja ei voitu päivittää: {error}")

    def check_geometry(self) -> None:
        project = self.project
        if project is None:
            self.dock.notify("Muunna ensin kaava (vaihe 2 Määräykset → Muunna ja tarkista).", warning=True)
            return
        kb = self.kb

        def work(task):
            return _geometry_check(kb, project, task.stopped)

        self.dock.start_task("Kaavamääräysavustaja: geometrian tarkistus", work, self._geometry_done)

    def _geometry_done(self, task) -> None:
        if task.error is not None:
            self.dock.notify(
                f"Geometrian tarkistus epäonnistui: {task.error}", warning=True, details=task.error_text
            )
            return
        check, error = task.result
        if error:
            self.dock.notify(f"Geometrian tarkistus epäonnistui: {error}", warning=True)
            return
        self.geometry_check = check
        self.show_geometry()
        self.steps.setCurrentIndex(GEOMETRY_TAB)
        self.dock.status.setText(geometry.export_line(check))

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
            f"<small>{_e(row.tooltip)}</small>"
        )
        count = qlayers.select_features(geometry.selection(issue, project), self.layer_map(), None)
        canvas = (
            self.dock.iface.mapCanvas()
            if self.dock.iface is not None and hasattr(self.dock.iface, "mapCanvas")
            else None
        )
        qgeometry.zoom_to(canvas, geometry.location_box(issue, project), check.srid)
        self.dock.status.setText(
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
                "<small>Korjausehdotukset näkyvät kartalla tasolla korjausehdotukset (ryhmä Ryhti-tarkistus). "
                f"{_e(geometry.MANUAL_FIX_HELP)}</small>"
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
            self.dock.status.setText("Korjattavia geometrioita ei ole.")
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
            self.dock.status.setText("Korjauksia ei hyväksytty: geometriat viedään sellaisinaan.")
            self._update_map()
            return
        notes = geometry.approve_fixes(project, approved)
        self.settings.source.geometry_fixes = list(project.plan_source.geometry_fixes)
        self.changed()
        self.dock.status.setText(notes[-1] if len(notes) == 1 else f"Hyväksyttiin {len(notes)} korjausta.")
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
            return plan.project_for_saving(self.project, self.settings, self.dock.decisions)
        try:
            self.read_sources()
        except plan.PlanError:  # no boundary layer chosen: the plan object layers only
            self.settings.source = PlanSource(
                None,
                [row.to_source() for row in self.rows],
                self.settings.source.plan,
                self.settings.source.letter_codes,
            )
        return plan.unconverted_project(
            self.kb, self.settings, list(self.dock.decisions), self.dock._overrides()
        )

    def has_work(self) -> bool:
        """Something to save: layers, a conversion or decisions of the plan."""
        return bool(self.rows) or self.project is not None or self.settings.source.boundary is not None

    def _start_path(self) -> str:
        if self.tracker.saved_path is not None:
            return str(self.tracker.saved_path)
        beside = recovery.sidecar_path(self._qgis_file())
        if beside is not None:
            return str(beside)
        project = self.project
        name = (
            plan.suggested_plan_stem(project) if project else workflow.file_stem(self.name.text() or "kaava")
        )
        return str(Path(self.folder.text() or ".") / f"{name}{recovery.PROJECT_SUFFIX}")

    def save(self) -> bool:
        """*Tallenna*: to the remembered file; the first time the name is asked."""
        if self.tracker.saved_path is None:
            return self.save_as()
        return self.save_project(self.tracker.saved_path) is not None

    def save_as(self) -> bool:
        path = self.ask_save_path()
        return bool(path) and self.save_project(Path(path)) is not None

    def ask_save_path(self) -> str:
        """The dialog of *Tallenna nimellä…* (the smoke test replaces it)."""
        path, _ = QFileDialog.getSaveFileName(
            self, "Tallenna kaavan projekti", self._start_path(), "Muunnosprojekti (*.kma.json)"
        )
        return path

    def save_project_file(self) -> None:  # the name of earlier versions
        self.save_as()

    def save_project(self, path: Path) -> Path | None:
        path = Path(path)
        if not path.name.endswith(recovery.PROJECT_SUFFIX):
            path = path.with_name(path.name.removesuffix(".json") + recovery.PROJECT_SUFFIX)
        try:
            recovery.save_project(self.current_state(), path)
        except OSError as error:
            self.dock.notify(f"Projektin tallennus epäonnistui: {error}", warning=True)
            return None
        self._saved(path)
        self.dock.status.setText(f"Projekti tallennettu: {path}")
        return path

    def _saved(self, path: Path | None) -> None:
        """Saved or opened: clean, the recovery file is no longer needed."""
        self._recovery_timer.stop()
        self.tracker.mark_saved(path)
        recovery.remove_recovery(self.recovery_written)
        self.recovery_written = None
        self.dock.show_unsaved(False)

    def open_project_file(self) -> None:
        if not self.ask_save_changes():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Avaa kaavan projekti", "", PROJECT_FILTER)
        if path:
            self.open_path(Path(path))

    def open_path(self, path: Path) -> bool:
        try:
            project = recovery.load_project_file(path)
        except (OSError, ValueError, recovery.RecoveryError) as error:
            self.dock.notify(f"Projektia ei voi avata: {error}", warning=True)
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
        A project saved before the conversion fills the layers and the choices only."""
        try:
            settings = plan.settings_from_project(project)
        except plan.PlanError as error:
            self.dock.notify(str(error), warning=True)
            return False
        dock = self.dock
        with self.tracker.quiet():
            self.settings = settings
            missing, added = self._show_sources(settings.source)
            self.data, self.grouping = None, None
            dock.decisions = list(project.decisions)
            dock.drafts = {}
            dock.restore_policies(project)
            if project.plan is not None:
                dock.previous = project
                dock.set_project(project)
                self.after_project()
                step = 2
            else:  # saved before the conversion
                dock.previous = None
                if dock.is_plan():
                    dock.project = None
                    dock._fill_units()
                self.fill_form()
                step = 0
            dock.tabs.setCurrentWidget(self)
            self.steps.setCurrentIndex(step)
        self._saved(path)
        if unsaved:
            self.changed()
        if missing:
            dock.notify("Tasoja ei löytynyt: " + "; ".join(missing), warning=True)
        elif added:
            dock.status.setText(f"Projekti avattu; kartalle lisättiin tasot: {', '.join(added)}.")
        return True

    # ==================================================================================
    # Unfinished work (T-28 H6): changes, the recovery file and the QGIS project

    def changed(self, *_args) -> None:
        """The one "changed" notice: the dock and the QGIS project are marked, and the recovery
        file is written after a pause. Filling the forms and opening are not changes."""
        if not self.tracker.mark_changed():
            return
        self.dock.show_unsaved(True)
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
                recovery_folder(),
                self.current_state(),
                saved_path=self.tracker.saved_path,
                qgis_project=self._qgis_file() or None,
            )
        except (OSError, RuntimeError) as error:  # RuntimeError: a layer was deleted under the view
            self.dock.notify(f"Palautustiedoston tallennus epäonnistui: {error}", warning=True)
            return None
        if self.recovery_written is not None and self.recovery_written != path:
            recovery.remove_recovery(self.recovery_written)
        self.recovery_written = path
        return path

    def pending_recovery(self) -> recovery.Recovery | None:
        """A recovery newer than its saved project, when the view is empty."""
        if self.has_work() or self.tracker.has_unsaved:
            return None
        return recovery.latest_recovery(recovery_folder())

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
                self.dock.status.setText(f"Kesken jäänyt kaava palautettu ({item.path.name}).")
        elif answer == "alusta":
            recovery.remove_recovery(item.path)
            self.dock.status.setText("Palautustiedosto poistettu; aloitetaan alusta.")
        elif answer == "nayta":
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(item.path.parent)))
            self.dock.status.setText(
                f"Palautustiedosto: {item.path}. Avaa se työkalurivin kohdasta Avaa projekti…"
            )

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
        if not self.tracker.has_unsaved:
            return True
        answer = self.save_changes_answer(recovery.save_question(self.current_state()))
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
        self.dock.show_unsaved(False)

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
        iface = self.dock.iface
        window = iface.mainWindow() if iface is not None and hasattr(iface, "mainWindow") else None
        if window is not None:
            self._close_guard = CloseGuard(self, window)
            window.installEventFilter(self._close_guard)

    def disconnect_qgis(self) -> None:
        from qgis.core import QgsProject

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
        beside = self.save_project(recovery.sidecar_path(qgis_file))
        if beside is None:
            return None
        if own is not None and own.resolve() != beside.resolve():
            self.save_project(own)
        for key, value in recovery.qgis_entries(beside, qgis_file).items():
            QgsProject.instance().writeEntry(recovery.QGIS_SCOPE, key, value)
        self.dock.status.setText(f"QGIS-projektin mukana tallennettu kaavan muunnosprojekti: {beside}")
        return beside

    def qgis_project_clearing(self) -> Path | None:
        """Another QGIS project is opened or a new one started (cannot be cancelled): unsaved
        changes go to the recovery file while the layers are still there, and the user is told.
        If QGIS's own question saved the project (writeProject), there is nothing to tell."""
        if not self.tracker.has_unsaved:
            return None
        path = self.write_recovery_now()
        if path is not None:
            self.dock.notify(recovery.recovery_notice(path))
            self.recovery_written = None  # kept: offered when the dock opens next time
        self.tracker.reset()
        self.dock.show_unsaved(False)
        return path

    def qgis_project_cleared(self) -> None:
        """The layers are gone: the view is emptied."""
        if self.has_work():
            self.forget_plan()

    def forget_plan(self) -> None:
        dock = self.dock
        if dock.is_plan() or self.rows:
            dock.decisions = []
            dock.drafts = {}
        if dock.is_plan():
            dock.project = dock.previous = None
            dock._fill_units()
            dock._update_counts()
        self.reset()

    def qgis_project_read(self, *_args) -> None:
        """A QGIS project was opened: its conversion project is offered after the reading."""
        QTimer.singleShot(0, self.offer_sidecar)

    def offer_sidecar(self) -> Path | None:
        from qgis.core import QgsProject

        if self.has_work() or self.tracker.has_unsaved:
            return None
        entry, _ = QgsProject.instance().readEntry(recovery.QGIS_SCOPE, recovery.QGIS_KEY, "")
        path = recovery.offered_sidecar(entry, self._qgis_file())
        if path is None or not self.open_sidecar_answer(path):
            return None
        return path if self.open_path(path) else None

    def _show_sources(self, source: PlanSource) -> tuple[list[str], list[str]]:
        """The boundary and the layers of saved or imported settings in step 1 (a layer missing
        from the map is added from its file). Returns (missing, added)."""
        missing, added = [], []
        boundary = None
        if source.boundary is not None:
            boundary, new = qlayers.find_or_add_layer(source.boundary)
            if boundary is None:
                missing.append(source.boundary.path)
            elif new:
                added.append(boundary.name())
        layers = []
        for layer_source in source.layers:
            layer, new = qlayers.find_or_add_layer(layer_source)
            if layer is None:
                missing.append(f"{layer_source.path} ({layer_source.layer or ''})")
            else:
                layers.append((layer, layer_source))
                if new:
                    added.append(layer.name())
        for row in list(self.rows):
            self.remove_layer(row)
        self.refresh_layers()
        if boundary is not None:
            self.boundary.setCurrentIndex(max(0, self.boundary.findData(boundary.id())))
            b = source.boundary
            self.boundary_name.setCurrentIndex(max(0, self.boundary_name.findData(b.name_field)))
            self.boundary_number.setCurrentIndex(max(0, self.boundary_number.findData(b.number_field)))
            self._set_general_fields(b)
        for layer, layer_source in layers:
            self.add_layer(layer, layer_source)
        return missing, added

    # ==================================================================================
    # Settings file (T-28 H4): *Vie asetukset…* and *Tuo asetukset…* (logic in core/plan.py)

    def _settings_folder(self) -> str:
        return self.folder.text().strip() or self.dock.export_dir.text().strip() or ""

    def export_settings_file(self) -> None:
        start = str(Path(self._settings_folder() or ".") / "kaava_asetukset.yaml")
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Vie kaavan asetukset",
            start,
            "Kaavan asetukset (*.yaml *.yml)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not path:
            return
        overwrite = False
        existing = plan.existing_settings_file(path)
        if existing is not None:
            if not self.dock.confirm_overwrite([existing]):
                self.dock.status.setText("Vienti peruttu: tiedostoa ei korvattu.")
                return
            overwrite = True
        self.export_settings(Path(path), overwrite=overwrite)

    def export_settings(self, path: Path, *, overwrite: bool = False) -> Path | None:
        """The present choices to ``path``: the layers and fields, the plan form, policies,
        decisions (also K16) and letter codes. An existing file is replaced only with
        ``overwrite`` (asked first)."""
        try:
            self.read_sources()
        except plan.PlanError:  # no boundary layer chosen: the plan object layers only
            self.settings.source = PlanSource(
                None,
                [row.to_source() for row in self.rows],
                self.settings.source.plan,
                self.settings.source.letter_codes,
            )
        self.store_form()
        text = plan.settings_to_yaml(
            self.settings, list(self.dock.decisions), self.dock._overrides(), path, project=self.project
        )
        try:
            written = plan.write_settings(path, text, overwrite=overwrite)
            what = plan.settings_parts_text(plan.settings_from_yaml(written))
        except (plan.PlanError, OSError) as error:
            self.dock.notify(f"Asetusten vienti epäonnistui: {error}", warning=True)
            return None
        self.dock.status.setText(f"Asetukset viety: {written.name} ({what}). Kansio: {written.parent}")
        return written

    def import_settings_file(self) -> None:
        from kaavamaaraysavustaja.plugin.dialogs import ImportDialog

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Tuo kaavan asetukset",
            self._settings_folder(),
            "Kaavan asetukset (*.yaml *.yml);;Kaikki (*)",
        )
        if not path:
            return
        imported = self.read_settings_file(Path(path))
        if imported is None:
            return
        dialog = ImportDialog(self.import_summary(imported), self)
        if not dialog.exec():
            self.dock.status.setText("Asetusten tuonti peruttu.")
            return
        self.import_settings(imported, dialog.chosen())

    def read_settings_file(self, path: Path) -> plan.PlanSettings | None:
        try:
            return plan.settings_from_yaml(path)
        except plan.PlanError as error:
            self.dock.notify(f"Asetustiedostoa ei voi lukea: {error}", warning=True)
            return None

    def _current_settings(self) -> plan.PlanSettings:
        """The present choices: the settings with the form, the decisions and the policies."""
        import copy

        self.store_form()
        current = copy.copy(self.settings)
        current.decisions = list(self.dock.decisions)
        current.overrides = self.dock._overrides()
        return current

    def _headings(self) -> list[str] | None:
        """The titles of the plan (None = not gathered yet: unknown titles cannot be told)."""
        project = self.project
        units = project.units if project is not None else (self.grouping.units if self.grouping else None)
        return None if units is None else [u.heading for u in units if u.heading]

    @staticmethod
    def _layer_available(source) -> bool:
        return Path(source.path).exists() or qlayers.find_layer(source) is not None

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
        dock = self.dock
        dock.decisions = list(new.decisions)
        new.decisions = []  # the decision log is the dock's (build adds settings.decisions)
        self.settings = new
        if notice.taken:
            self.changed()
        if "linjaukset" in notice.taken:
            changeable = {o.id for o in dock.policy_opts if o.changeable}
            for policy, option in new.overrides.items():
                box = dock.policy_boxes.get(policy)
                if box is not None and policy in changeable and box.findData(option) >= 0:
                    box.setCurrentIndex(box.findData(option))
        missing = []
        if "tasot" in notice.taken:
            with self.tracker.quiet():
                missing, _ = self._show_sources(new.source)
        if "kaava" in notice.taken or self.level.count():
            self.fill_form()
        if notice.details or missing:
            dock.notify(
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
            if notice.taken and workflow.rerun_after_decision(dock.run_settings()):
                self._import_notice = notice
                self.convert()
                if self._import_notice is not None and not dock.tasks:  # the re-run could not start
                    self._import_notice = None
                    dock.status.setText(plan.import_status(notice))
                return notice
        dock.status.setText(plan.import_status(notice))
        return notice

    def reset(self) -> None:
        """The view emptied (*Resetoi lomake*, another QGIS project): clean again. The recovery
        file is not removed here: saving or *Älä tallenna* already did, and after a QGIS project
        change it is offered next time."""
        self._recovery_timer.stop()
        self.tracker.reset()
        self.recovery_written = None
        self.dock.show_unsaved(False)
        with self.tracker.quiet():
            self._reset_views()

    def _reset_views(self) -> None:
        for row in list(self.rows):
            self.remove_layer(row)
        self.settings = plan.PlanSettings(PlanSource(), plan.default_plan_settings(self.kb))
        self.data = self.grouping = None
        self._import_notice = None
        self.table.setRowCount(0)
        self.codes.setRowCount(0)
        self.suggestions = {}
        self.missing_codes.setVisible(False)
        self.checks.clear()
        self.result.clear()
        self.geometry_check = None
        self.show_geometry()
        self.groups_summary.setText("Kokoa ensin kaavamääräykset vaiheessa 1 Tasot.")
        self.convert_summary.setText("Muunna ensin kaava vaiheessa 2 Määräykset.")
        self.show_merges([], [])
        self.level.clear()
        self.stem.clear()
        self.overwrite.setChecked(False)
        self.syke.setChecked(False)
        self.refresh_layers()
        self.fill_export()
        self.steps.setCurrentIndex(0)


def _geometry_check(kb, project, should_stop=None):
    """(check, error text): the geometry check in a task; an error does not stop the work."""
    try:
        return geometry.run_check(kb, project, lambda data: qgeometry.run_checks(data, should_stop)), None
    except Exception as error:  # noqa: BLE001 (shown to the user, the conversion or export goes on)
        return None, str(error)
