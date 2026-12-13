"""The dock view *Kaava aineistosta* (ADR-0025, 4B; plan chapters 4.1–4.4, 4.6–4.7 and 8).

Steps: 1 Tasot (boundary and plan object layers, feature type and fields), 2 Määräykset (the
groups with their feature counts, near-same texts K16, selecting a group's features on the
map), 3 Muunnos (rule results by severity, letter codes; the questions and the editing are on
the dock's tab *2 Ehdotus*), 4 Kaava (plan information) and 5 Vienti (coordinate system,
outputs, local and Syke validation). The logic is in ``core/plan.py``; the QGIS layers are read
in ``linking/layers.py``; the work runs in ``QgsTask``s through the dock (``start_task``).
"""

from __future__ import annotations

import html
from pathlib import Path

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QBrush, QColor
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja.core import plan, workflow
from kaavamaaraysavustaja.core.model import BoundarySource, ConversionProject, LayerSource, PlanSource
from kaavamaaraysavustaja.linking import layers as qlayers

NONE = "(ei valittu)"
INTRO = (
    "Tee koko kaava paikkatietoaineistosta: valitse kaavan aluerajaus ja kaavakohteiden tasot, kokoa "
    "kohteiden kaavamääräykset ryhmiksi, tarkista muunnos ja vie kaava Ryhti-JSONina. Vaiheet etenevät "
    "vasemmalta oikealle."
)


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
        remove = QPushButton("Poista taso")
        remove.clicked.connect(lambda: page.remove_layer(self))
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
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._import_notice: plan.ImportNotice | None = None  # waits for the re-run after importing
        intro = _wrapped(f"<small>{_e(INTRO)}</small>")
        layout.addWidget(intro)
        # The common tool row above the steps (T-28 H4; H6 adds saving and opening the project here).
        tools = QHBoxLayout()
        tools.addWidget(
            self._button(
                "Tuo asetukset…",
                self.import_settings_file,
                "Lue tasot, kaavan tiedot, linjaukset, ratkaisut ja kirjaintunnukset asetustiedostosta (YAML, "
                "sama kuin kma kaava). Voit tuoda myös pelkät kirjaintunnukset toisesta kaavasta. Omia valintojasi "
                "ei korvata.",
            )
        )
        tools.addWidget(
            self._button(
                "Vie asetukset…",
                self.export_settings_file,
                "Kirjoita nykyiset valinnat asetustiedostoon (YAML), jota kma kaava lukee ja jonka voi tuoda "
                "toiseen kaavaan.",
            )
        )
        tools.addStretch(1)
        layout.addLayout(tools)
        self.steps = QTabWidget()
        self.steps.addTab(_scroll(self._layers_step()), "1 Tasot")
        self.steps.addTab(self._groups_step(), "2 Määräykset")
        self.convert_scroll = _scroll(self._convert_step())
        self.steps.addTab(self.convert_scroll, "3 Muunnos")
        self.steps.addTab(_scroll(self._plan_step()), "4 Kaava")
        self.steps.addTab(self._export_step(), "5 Vienti")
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
        files = QHBoxLayout()
        files.addWidget(
            self._button("Avaa projekti…", self.open_project_file, "Avaa tallennettu kaava (*.kma.json).")
        )
        files.addWidget(
            self._button(
                "Tallenna projekti…", self.save_project_file, "Tallenna tasot, ratkaisut ja kaavan tiedot."
            )
        )
        layout.addLayout(files)
        boundary = QGroupBox("Kaavan aluerajaus")
        form = QFormLayout(boundary)
        self.boundary = _combo()
        self.boundary.currentIndexChanged.connect(self._boundary_changed)
        form.addRow("Taso", self.boundary)
        self.boundary_name = _combo()
        form.addRow("Kaavan nimi", self.boundary_name)
        self.boundary_number = _combo()
        form.addRow("Kaavanumero", self.boundary_number)
        form.addRow(
            _wrapped(
                "<small>Aluerajaustasolla on oltava yksi kohde. Jos kohteita on useita, valitse kartalta "
                "yksi.</small>"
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
        self.add_layer(layer)

    def add_all_layers(self) -> None:
        added = 0
        for layer in qlayers.vector_layers():
            if layer.id() == self.boundary.currentData():
                continue
            if "title" in plan.guess_fields(qlayers.field_names(layer)) and self.add_layer(layer):
                added += 1
        self.dock.status.setText(
            f"Lisättiin {added} tasoa." if added else "Uusia tasoja, joilla on otsikkokenttä, ei löytynyt."
        )

    def remove_layer(self, row: LayerRow) -> None:
        self.rows.remove(row)
        row.hide()
        row.setParent(None)
        row.deleteLater()
        self._update_hint()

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
            path, name, self.boundary_name.currentData(), self.boundary_number.currentData()
        )
        self.settings.source = PlanSource(
            boundary,
            [row.to_source() for row in self.rows],
            self.settings.source.plan,
            self.settings.source.letter_codes,
        )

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
        rows = plan.group_rows(units, features)
        self.table.setRowCount(len(rows))
        for n, row in enumerate(rows):
            values = [
                f"{row.letter_code} {row.title}".strip(),
                plan.TYPE_LABELS.get(row.feature_type, row.feature_type),
                str(row.count),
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
            return data, plan.build(kb, settings, data, decisions=decisions, versions=versions)

        self.dock.start_task("Kaavamääräysavustaja: kaavan muunnos", work, self._converted)

    def _converted(self, task) -> None:
        notice, self._import_notice = self._import_notice, None
        if task.error is not None:
            self.dock.notify(
                f"Kaavan muunnos epäonnistui: {task.error}", warning=True, details=task.error_text
            )
            return
        self.data, result = task.result
        self.grouping = result.grouping
        self.dock.drafts = {}
        self.dock.set_project(result.project)
        self.after_project()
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
        layout.addWidget(
            _wrapped(
                "<small>Nimi ja numero tulevat aluerajaustasolta. Yleismääräyksiä ja kaavoitusteemoja ei vielä "
                "viedä. Kaavan nimi annetaan Arhossa myös tuontidialogissa.</small>"
            )
        )
        layout.addWidget(self._button("Tallenna kaavan tiedot", self.save_form))
        layout.addStretch(1)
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
        self.scale.setValue(form.scale)
        self.description.setText(form.description)
        self.description.setPlaceholderText(form.description_default)
        self.municipality.setText(form.municipality)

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
        self.dock.status.setText("Kaavan tiedot päivitetty.")

    # ==================================================================================
    # 5 Vienti ja validointi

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
        self.result.setOpenExternalLinks(True)
        layout.addWidget(self.result, 1)
        self.fill_export()
        return page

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
            written = plan.export_plan(kb, project, write[0], write[1], overwrite=write[2]) if write else None
            syke = plan.syke_plan(kb, project, key) if key else None
            return validation, written, syke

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
        validation, written, syke = task.result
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
    # Saving and opening (.kma.json)

    def save_project_file(self) -> None:
        project = self.project
        if project is None:
            self.dock.notify(
                "Muunna ensin kaava: projekti tallentaa muunnoksen ja sen ratkaisut.", warning=True
            )
            return
        self.store_form()
        start = str(Path(self.folder.text() or ".") / f"{plan.suggested_plan_stem(project)}.kma.json")
        path, _ = QFileDialog.getSaveFileName(
            self, "Tallenna kaavan projekti", start, "Muunnosprojekti (*.kma.json)"
        )
        if path:
            self.save_project(Path(path))

    def save_project(self, path: Path) -> None:
        if not path.name.endswith(".kma.json"):
            path = path.with_name(path.name.removesuffix(".json") + ".kma.json")
        plan.project_for_saving(self.project, self.settings, self.dock.decisions).save(path)
        self.dock.status.setText(f"Projekti tallennettu: {path}")

    def open_project_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Avaa kaavan projekti", "", "Muunnosprojekti (*.kma.json)"
        )
        if path:
            self.open_project(ConversionProject.load(Path(path)))

    def open_project(self, project: ConversionProject) -> None:
        """A saved plan: the layers (added to the map if missing), the choices and the result."""
        try:
            settings = plan.settings_from_project(project)
        except plan.PlanError as error:
            self.dock.notify(str(error), warning=True)
            return
        self.settings = settings
        missing, added = self._show_sources(settings.source)
        self.data, self.grouping = None, None
        dock = self.dock
        dock.previous = project
        dock.decisions = list(project.decisions)
        dock.drafts = {}
        dock.restore_policies(project)
        dock.set_project(project)
        self.after_project()
        dock.tabs.setCurrentWidget(self)
        self.steps.setCurrentIndex(2)
        if missing:
            dock.notify("Tasoja ei löytynyt: " + "; ".join(missing), warning=True)
        elif added:
            dock.status.setText(f"Projekti avattu; kartalle lisättiin tasot: {', '.join(added)}.")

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
        if "linjaukset" in notice.taken:
            changeable = {o.id for o in dock.policy_opts if o.changeable}
            for policy, option in new.overrides.items():
                box = dock.policy_boxes.get(policy)
                if box is not None and policy in changeable and box.findData(option) >= 0:
                    box.setCurrentIndex(box.findData(option))
        missing = []
        if "tasot" in notice.taken:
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
