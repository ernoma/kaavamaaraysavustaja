"""The dock tab *Kaavakohdepohjat* (ADR-0026, part 5B; plan chapters 5.1–5.3).

Only widgets and the Syke task: the logic is in ``core/template_dock.py`` (list, marks, sources
of groups, new/copy/remove, the feature type advice, saving and the recovery file) and in
``core/templates.py`` (reading, checks, writing). The dialogs are methods (``ask_…``,
``choose_…``, ``…_answer``) so that the smoke test can answer them without ``exec()``.

The library is the only storage of templates (ADR-0026). Unsaved changes go to a recovery file
in the profile folder after a pause, closing QGIS asks *Tallenna… / Älä tallenna / Peruuta*,
and the dock offers the recovery when it opens (T-28 H6). Arho's settings are never written (K-9).
"""

from __future__ import annotations

import copy
import html
from pathlib import Path

from qgis.PyQt.QtCore import Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextBrowser,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja.core import arho_library, recovery, template_dock, templates, workflow
from kaavamaaraysavustaja.core.templates import TemplateLibrary

INTRO = (
    "Kaavakohdepohja on nimetty kaavakohteen malli ilman geometriaa: kohdetyyppi, maanalaisuus ja yksi tai "
    "useampi kaavamääräysryhmä. Pohjat tallennetaan Arhon kaavakohdepohjakirjastoksi (YAML), jonka lisäät "
    "Arhossa: Hallitse kirjastoja → Kaavakohdepohjat."
)
GROUPS_HELP = (
    "Ryhmät kopioidaan pohjaan kokonaisina, kuten Arho tekee. Ryhmää ei muokata pohjassa: muuta sitä "
    "lähteessään (esim. Muokkaa-välilehdellä) ja lisää uudelleen, tai poista ja lisää toinen."
)
INCOMPLETE_HELP = (
    "Pohja, jossa on Ryhdin sääntövirheitä, jätetään oletuksena pois tiedostosta (se jää välilehdelle). "
    "Tuntematon koodi tai kohdetaso estää tallennuksen aina, koska Arho ei silloin lataa kirjastoa lainkaan."
)
YAML_FILTER = "Arhon kirjasto (*.yaml *.yml)"
RECOVERY_DELAY_MS = 2000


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


def _placeholder(combo: QComboBox, text: str) -> None:
    """The text shown when nothing is chosen (Qt 5.15 and later)."""
    if hasattr(combo, "setPlaceholderText"):
        combo.setPlaceholderText(text)


class ChoiceDialog(QDialog):
    """A list with check boxes (*Tee pohjat muunnoksesta…*, *Lisää ryhmä…*)."""

    def __init__(self, parent, title: str, intro: str, rows: list[tuple[str, str, bool]], extra=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        layout.addWidget(_wrapped(intro))
        self.items = QListWidget()
        self.items.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        layout.addWidget(self.items, 1)
        self.fill(rows)
        row = QHBoxLayout()
        for text, checked in (("Valitse kaikki", True), ("Tyhjennä", False)):
            button = QPushButton(text)
            button.clicked.connect(lambda _=False, c=checked: self.check_all(c))
            row.addWidget(button)
        if extra is not None:
            text, slot = extra
            button = QPushButton(text)
            button.clicked.connect(lambda: self.fill(slot()))
            row.addWidget(button)
        layout.addLayout(row)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(520, 420)

    def fill(self, rows: list[tuple[str, str, bool]]) -> None:
        """The rows; when filled again (another library read), the rows chosen so far stay chosen."""
        kept = {self.items.item(n).text() for n in self.chosen()}
        self.items.clear()
        for text, tooltip, checked in rows:
            item = QListWidgetItem(text)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if checked or text in kept else Qt.CheckState.Unchecked)
            item.setToolTip(tooltip)
            self.items.addItem(item)

    def check_all(self, checked: bool) -> None:
        for n in range(self.items.count()):
            self.items.item(n).setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)

    def chosen(self) -> list[int]:
        return [
            n for n in range(self.items.count()) if self.items.item(n).checkState() == Qt.CheckState.Checked
        ]


SOURCE_TEXT, SOURCE_THEME, SOURCE_ASSEMBLY, SOURCE_FILE = (
    "tekstimuunnos",
    "teemaprojekti",
    "kokoaminen",
    "tiedosto",
)
SOURCES = [
    (SOURCE_TEXT, "Tekstimuunnos (1 Syöte)"),
    (SOURCE_THEME, "Teemaprojekti (paneeli Teemaprojekti)"),
    (SOURCE_ASSEMBLY, "Koottu kaava (paneeli Kaavan kokoaminen)"),
    (SOURCE_FILE, "Muunnosprojekti tiedostosta (*.kma.json)…"),
]
SOURCE_MISSING = {
    SOURCE_TEXT: "Muunna ensin määräykset välilehdellä 1 Syöte.",
    SOURCE_THEME: "Paneelissa Teemaprojekti ei ole muunnettua teemaprojektia.",
    SOURCE_ASSEMBLY: "Paneelissa Kaavan kokoaminen ei ole koottua kaavaa.",
    SOURCE_FILE: "Valitse muunnosprojekti (*.kma.json).",
}


class TemplatesPage(QWidget):
    def __init__(self, dock):
        super().__init__()
        self.dock = dock
        # The projects of the panels (the plugin sets it): role → the panel's project or None (ADR-0029).
        self.panel_project = None
        self.file_project = None  # a conversion project read from a file (the source Tiedosto)
        self.kb = dock.kb
        self.library: TemplateLibrary | None = None
        self.checks: list[templates.TemplateCheck] = []
        self.sources: list[template_dock.GroupChoice] = []  # groups of loaded libraries
        self.current: int | None = None  # index of the template shown
        self.buttons: list[QWidget] = []
        self.busy = False
        self._filling = False
        self.tracker = recovery.ChangeTracker()
        self.recovery_written: Path | None = None
        self._recovery_timer = QTimer(self)
        self._recovery_timer.setSingleShot(True)
        self._recovery_timer.setInterval(RECOVERY_DELAY_MS)
        self._recovery_timer.timeout.connect(self.write_recovery_now)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        layout = QVBoxLayout(body)
        scroll.setWidget(body)
        outer.addWidget(scroll)

        layout.addWidget(_wrapped(f"<small>{_e(INTRO)}</small>"))
        tools = QGridLayout()
        tools.addWidget(self._button("Avaa kirjasto…", self.open_library_file, self._open_tip()), 0, 0)
        tools.addWidget(
            self._button("Uusi kirjasto", self.new_library, "Aloita tyhjä kaavakohdepohjakirjasto."), 0, 1
        )
        self.save_button = QToolButton()
        self.save_button.setText("Tallenna")
        self.save_button.setToolTip(
            "Tallenna kirjasto tiedostoonsa (ensimmäisellä kerralla kysytään nimi). Olemassa olevaa tiedostoa ei "
            "korvata kysymättä. Nuolesta Tallenna nimellä…"
        )
        self.save_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.save_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.save_button.clicked.connect(self.save)
        menu = QMenu(self.save_button)
        self.save_as_action = menu.addAction("Tallenna nimellä…")
        self.save_as_action.triggered.connect(self.save_as)
        self.save_button.setMenu(menu)
        self.buttons.append(self.save_button)
        tools.addWidget(self.save_button, 1, 0)
        self.include_incomplete = QCheckBox("Myös keskeneräiset")
        self.include_incomplete.setToolTip(INCOMPLETE_HELP)
        tools.addWidget(self.include_incomplete, 1, 1)
        tools.setColumnStretch(0, 1)
        tools.setColumnStretch(1, 1)
        layout.addLayout(tools)
        self.heading = _wrapped()
        layout.addWidget(self.heading)
        name_row = QFormLayout()
        self.library_name = QLineEdit()
        self.library_name.setPlaceholderText("Kirjaston nimi Arhossa")
        self.library_name.editingFinished.connect(self._library_name_edited)
        name_row.addRow("Kirjaston nimi:", self.library_name)
        layout.addLayout(name_row)

        # Pohjat
        box = QGroupBox("Pohjat")
        box_layout = QVBoxLayout(box)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumHeight(160)
        self.tree.currentItemChanged.connect(self._template_selected)
        box_layout.addWidget(self.tree)
        row = QHBoxLayout()
        self.new_button = self._button(
            "Uusi pohja", self.add_template, "Tyhjä pohja (kohdetyyppi aluevaraus)."
        )
        self.copy_button = self._button("Kopioi", self.copy_template, "Kopio valitusta pohjasta ryhmineen.")
        self.remove_button = self._button("Poista", self.remove_template, "Poista valittu pohja kirjastosta.")
        for button in (self.new_button, self.copy_button, self.remove_button):
            row.addWidget(button)
        box_layout.addLayout(row)
        source_row = QFormLayout()
        self.source_combo = _combo()
        for value, label in SOURCES:
            self.source_combo.addItem(label, value)
        self.source_combo.setToolTip(
            "Mistä pohjat ja ryhmät tehdään: tekstimuunnos (1 Syöte), paneelin Teemaprojekti projekti, paneelin "
            "Kaavan kokoaminen koottu kaava tai tallennettu muunnosprojekti."
        )
        self.source_combo.activated.connect(self._source_chosen)
        source_row.addRow("Lähde:", self.source_combo)
        box_layout.addLayout(source_row)
        box_layout.addWidget(
            self._button(
                "Tee pohjat muunnoksesta…",
                self.templates_from_conversion,
                "Pohja kutakin lähteen kohdetyyppiä ja ryhmää kohden; valitse rasteilla, mitkä lisätään.",
            )
        )
        layout.addWidget(box)

        # Pohja
        self.template_box = QGroupBox("Pohja")
        form = QFormLayout(self.template_box)
        self.name_field = QLineEdit()
        self.name_field.editingFinished.connect(self._form_edited)
        form.addRow("Nimi:", self.name_field)
        self.description_field = QLineEdit()
        self.description_field.setPlaceholderText("valinnainen")
        self.description_field.editingFinished.connect(self._form_edited)
        form.addRow("Kuvaus:", self.description_field)
        self.type_combo = _combo()
        for value, label in template_dock.feature_type_choices(self.kb):
            self.type_combo.addItem(label, value)
        self.type_combo.currentIndexChanged.connect(self._form_edited)
        form.addRow("Kohdetyyppi:", self.type_combo)
        self.underground_combo = _combo()
        for value, label in template_dock.underground_choices(self.kb):
            self.underground_combo.addItem(label, value)
        self.underground_combo.currentIndexChanged.connect(self._form_edited)
        form.addRow("Maanalaisuus:", self.underground_combo)
        form.addRow(_wrapped("<b>Ryhmät</b>"))
        self.group_list = QListWidget()
        self.group_list.setMinimumHeight(70)
        self.group_list.setMaximumHeight(140)
        form.addRow(self.group_list)
        row = QHBoxLayout()
        self.up_button = self._button("↑", lambda: self.move_group(-1), "Siirrä ryhmää ylös.")
        self.down_button = self._button("↓", lambda: self.move_group(1), "Siirrä ryhmää alas.")
        self.remove_group_button = self._button("Poista ryhmä", self.remove_group, "Poista ryhmä pohjasta.")
        for button in (self.up_button, self.down_button, self.remove_group_button):
            row.addWidget(button)
        form.addRow(row)
        self.add_group_button = self._button("Lisää ryhmä…", self.add_groups, GROUPS_HELP)
        form.addRow(self.add_group_button)
        self.advice = _wrapped()
        self.advice.setStyleSheet("color: #9a5b00;")
        form.addRow(self.advice)
        check_row = QHBoxLayout()
        self.check_label = _wrapped()
        check_row.addWidget(self.check_label, 1)
        self.show_button = self._button("Näytä", self.show_check, "Tarkistuksen tulos selkokielellä.")
        check_row.addWidget(self.show_button)
        form.addRow(check_row)
        layout.addWidget(self.template_box)

        self.syke_button = self._button(
            "Tarkista Sykellä",
            self.validate_syke,
            "Lähetä pohjat yhtenä synteettisenä kaavana Syken validointiin (API-avain ja ympäristö: Avaimet…).",
        )
        layout.addWidget(self.syke_button)
        self.result = QTextBrowser()
        self.result.setOpenExternalLinks(False)
        self.result.setMinimumHeight(120)
        layout.addWidget(self.result)
        layout.addStretch(1)
        self.refresh()

    # ==================================================================================
    # Helpers

    def _button(self, text: str, slot, tooltip: str = "") -> QPushButton:
        button = QPushButton(text)
        button.clicked.connect(slot)
        if tooltip:
            button.setToolTip(tooltip)
        self.buttons.append(button)
        return button

    @staticmethod
    def _open_tip() -> str:
        return (
            "Avaa Arhon kaavakohdepohjakirjasto (muodot 1 ja 2). Jos tiedosto on kaavamääräysryhmäkirjasto, sen "
            "ryhmät tulevat Lisää ryhmä… -luetteloon."
        )

    def plan_level(self) -> str:
        level = getattr(self.dock, "level", None)
        return (level.currentData() if level is not None else None) or "yleiskaava"

    def set_busy(self, busy: bool) -> None:
        """While a task runs (a conversion, Syke) the buttons stay disabled, also when the form is
        edited meanwhile (``_update_buttons`` would enable them)."""
        self.busy = busy
        self._update_buttons()

    def template(self):
        if self.library is None or self.current is None or self.current >= len(self.library.templates):
            return None
        return self.library.templates[self.current]

    def _say(self, text: str, warning: bool = False) -> None:
        self.dock.status.setText(text)
        if warning:
            self.dock.notify(text, warning=True)

    # ==================================================================================
    # Showing

    def refresh(self) -> None:
        """Check every template again and show the list, the heading and the chosen template."""
        library = self.library
        self.checks = (
            templates.check_library(self.kb, library, plan_level=self.plan_level())
            if library is not None
            else []
        )
        self._filling = True
        try:
            self.heading.setText(
                f"<b>{_e(template_dock.library_heading(library, self.tracker.has_unsaved))}</b>"
            )
            self.library_name.setText(library.name if library is not None else "")
            self.tree.clear()
            chosen = None
            if library is not None:
                for section in template_dock.template_sections(self.kb, library, self.checks):
                    top = QTreeWidgetItem([f"{section.heading} ({len(section.rows)})"])
                    top.setFlags(Qt.ItemFlag.ItemIsEnabled)
                    self.tree.addTopLevelItem(top)
                    for row in section.rows:
                        item = QTreeWidgetItem([f"{row.mark} {row.label}"])
                        item.setData(0, Qt.ItemDataRole.UserRole, row.index)
                        item.setToolTip(0, row.tooltip)
                        top.addChild(item)
                        if row.index == self.current:
                            chosen = item
                    top.setExpanded(True)
            if chosen is None and library is not None and library.templates:
                self.current = 0
                chosen = self._item_of(0)
            elif chosen is None:
                self.current = None
            if chosen is not None:
                self.tree.setCurrentItem(chosen)
        finally:
            self._filling = False
        self.show_template()

    def _item_of(self, index: int):
        for n in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(n)
            for m in range(top.childCount()):
                if top.child(m).data(0, Qt.ItemDataRole.UserRole) == index:
                    return top.child(m)
        return None

    def _template_selected(self, item, _previous=None) -> None:
        if self._filling or item is None:
            return
        index = item.data(0, Qt.ItemDataRole.UserRole)
        if index is None:
            return
        self.current = int(index)
        self.show_template()

    def check_of(self, template):
        return next((c for c in self.checks if c.template is template), None)

    def show_template(self) -> None:
        template = self.template()
        self._filling = True
        try:
            self.template_box.setEnabled(template is not None)
            self.group_list.clear()
            if template is None:
                self.template_box.setTitle("Pohja")
                for field in (self.name_field, self.description_field):
                    field.setText("")
                self.advice.setText("")
                self.check_label.setText("")
            else:
                form = template_dock.template_form(template)
                self.template_box.setTitle(f"Pohja: {template.label}")
                self.name_field.setText(form.name)
                self.description_field.setText(form.description)
                # An unknown layer or code read from a file shows empty (-1) and stays as it is until
                # the user chooses another: editing the name must not change it unseen.
                self.type_combo.setCurrentIndex(self.type_combo.findData(form.feature_type))
                self.underground_combo.setCurrentIndex(self.underground_combo.findData(form.underground))
                _placeholder(self.type_combo, f"{template.layer_name or '(puuttuu)'}: valitse kohdetyyppi")
                _placeholder(
                    self.underground_combo, f"{form.underground or '(puuttuu)'}: valitse maanalaisuus"
                )
                for n, group in enumerate(template.groups, 1):
                    item = QListWidgetItem(f"{n}. {group.label}")
                    source = (
                        "Arhon kirjastosta" if group.raw is not None else f"muunnoksesta ({group.source})"
                    )
                    item.setToolTip(
                        f"Luettu {source}" + (f"\n{'; '.join(group.problems)}" if group.problems else "")
                    )
                    self.group_list.addItem(item)
                advice = template_dock.type_advice(template)
                self.advice.setText("<br>".join(_e(a) for a in advice))
                self.advice.setVisible(bool(advice))
                check = self.check_of(template)
                state = template_dock.template_state(check) if check is not None else None
                self.check_label.setText(f"Tarkistus: {_e(state.text)}" if state is not None else "")
        finally:
            self._filling = False
        self._update_buttons()

    def _update_buttons(self) -> None:
        if self.busy:
            for button in self.buttons:
                button.setEnabled(False)
            self.save_as_action.setEnabled(False)
            return
        for button in self.buttons:  # those not handled below (Avaa, Uusi kirjasto, Tee pohjat…)
            button.setEnabled(True)
        has_library = self.library is not None
        has_template = self.template() is not None
        for button in (self.save_button, self.new_button, self.syke_button):
            button.setEnabled(has_library)
        self.save_as_action.setEnabled(has_library)
        for button in (self.copy_button, self.remove_button, self.add_group_button, self.show_button):
            button.setEnabled(has_template)
        has_group = has_template and self.group_list.count() > 0
        for button in (self.up_button, self.down_button, self.remove_group_button):
            button.setEnabled(has_group)

    def show_check(self) -> None:
        template = self.template()
        check = self.check_of(template) if template is not None else None
        if check is not None:
            self.result.setHtml(template_dock.check_html(self.kb, check))

    # ==================================================================================
    # The library: open, new

    def open_library_file(self) -> None:
        if not self.ask_save_changes():
            return
        path = self.ask_open_path()
        if path:
            self.open_path(Path(path))

    def ask_open_path(self) -> str:
        path, _ = QFileDialog.getOpenFileName(self, "Avaa Arhon kirjasto", self._folder(), YAML_FILTER)
        return path

    def _folder(self) -> str:
        if self.library is not None and self.library.path:
            return str(Path(self.library.path).parent)
        export_dir = getattr(self.dock, "export_dir", None)
        return export_dir.text() if export_dir is not None else ""

    def open_path(self, path: Path) -> bool:
        """A template library opens in the tab; a group library gives its groups to *Lisää ryhmä…*."""
        try:
            kind = arho_library.library_type(arho_library.read_file(path))
            if kind == arho_library.REGULATION_GROUP:
                return self.add_source(path)
            library = templates.load_library(self.kb, path)
        except arho_library.LibraryError as error:
            self._say(f"Kirjastoa ei voitu avata: {error}", warning=True)
            return False
        self.set_library(library)
        blocked = sum(1 for c in self.checks if c.blocking)
        self._say(
            f"Kirjasto avattu: {path.name} ({len(library.templates)} pohjaa)."
            + (f" {blocked} pohjassa on tuntematon koodi tai kohdetaso (⛔)." if blocked else "")
        )
        return True

    def add_source(self, path: Path) -> bool:
        """A group or template library read for its groups (*Lisää ryhmä…*)."""
        try:
            source = template_dock.load_group_source(self.kb, Path(path))
        except arho_library.LibraryError as error:
            self._say(f"Kirjastoa ei voitu lukea: {error}", warning=True)
            return False
        self.sources = [
            c for c in self.sources if not c.source.endswith(f": {Path(path).name}")
        ] + source.choices
        self.result.setHtml(f"<p>{_e(source.message)}</p>")
        self._say(source.message)
        return True

    def set_library(self, library: TemplateLibrary | None, *, unsaved: bool = False) -> None:
        self._recovery_timer.stop()
        recovery.remove_recovery(self.recovery_written)
        self.recovery_written = None
        self.library = library
        self.current = 0 if library is not None and library.templates else None
        self.tracker.mark_opened(Path(library.path) if library is not None and library.path else None)
        if unsaved:
            self.tracker.mark_changed()
        self.refresh()

    def new_library(self) -> None:
        if not self.ask_save_changes():
            return
        name = self.ask_library_name(template_dock.NEW_LIBRARY_NAME)
        if not name:
            return
        self.set_library(
            templates.new_library(
                name, templates.library_description(self.kb, "kaavakohdepohjat Tekstimuunnoksesta")
            )
        )
        self._say(f"Uusi kirjasto {name}: lisää pohjia (Uusi pohja tai Tee pohjat muunnoksesta…).")

    def ask_library_name(self, default: str) -> str | None:
        name, ok = QInputDialog.getText(self, "Uusi kirjasto", "Kirjaston nimi Arhossa:", text=default)
        return name.strip() if ok and name.strip() else None

    def _library_name_edited(self) -> None:
        name = self.library_name.text().strip()
        if self._filling or self.library is None or not name or name == self.library.name:
            return
        self.library.name = name
        self.changed()

    # ==================================================================================
    # Templates

    def add_template(self) -> None:
        if self.library is None:
            return
        self.current = template_dock.add_template(self.kb, self.library)
        self.changed()
        self._say("Uusi pohja lisätty: anna nimi ja kohdetyyppi ja lisää ryhmä (Lisää ryhmä…).")

    def copy_template(self) -> None:
        if self.template() is None:
            return
        self.current = template_dock.copy_template(self.library, self.current)
        self.changed()

    def remove_template(self) -> None:
        template = self.template()
        if template is None or not self.confirm(f"Poistetaanko pohja {template.label} kirjastosta?"):
            return
        template_dock.remove_template(self.library, self.current)
        self.current = min(self.current, len(self.library.templates) - 1) if self.library.templates else None
        self.changed()

    def confirm(self, text: str) -> bool:
        answer = QMessageBox.question(self, "Kaavamääräysavustaja", text)
        return answer == QMessageBox.StandardButton.Yes

    def _form_edited(self, *_args) -> None:
        """Name, description, feature type or underground status: the template is checked again at
        once, and the advice tells what to change (nothing is removed by the assistant)."""
        template = self.template()
        if self._filling or template is None:
            return
        form = template_dock.TemplateForm(
            self.name_field.text(),
            self.description_field.text(),
            self.type_combo.currentData() or "",  # nothing chosen: the template keeps its own
            self.underground_combo.currentData() or "",
        )
        before = template.feature_type
        try:
            if not template_dock.set_properties(self.kb, template, form):
                return
        except (template_dock.DockError, templates.TemplateError) as error:
            self._say(str(error), warning=True)
            self.show_template()
            return
        self.changed()
        if template.feature_type != before:
            advice = template_dock.type_advice(template)
            self._say(
                f"Kohdetyyppi vaihdettu: {template.layer_name}. "
                + (
                    "Tarkista ehdotetut muutokset pohjan alla."
                    if advice
                    else "Pohja läpäisee kohdetyypin säännöt."
                )
            )

    # ==================================================================================
    # Groups

    def source_project(self):
        """The project of the chosen source (or None)."""
        source = self.source_combo.currentData()
        if source == SOURCE_TEXT:
            return self.dock.project
        if source == SOURCE_FILE:
            return self.file_project
        return self.panel_project(source) if self.panel_project is not None else None

    def set_source(self, source: str) -> None:
        self.source_combo.setCurrentIndex(max(0, self.source_combo.findData(source)))

    def _source_chosen(self, *_args) -> None:
        if self.source_combo.currentData() == SOURCE_FILE:
            path, _ = QFileDialog.getOpenFileName(
                self, "Muunnosprojekti", self._folder(), "Muunnosprojekti (*.kma.json)"
            )
            if path:
                self.read_source_file(Path(path))

    def read_source_file(self, path: Path) -> bool:
        """The source Tiedosto: a saved conversion project (a text conversion, a theme project or an
        assembled plan)."""
        try:
            self.file_project = recovery.load_project_file(path)
        except (OSError, ValueError, recovery.RecoveryError) as error:
            self.file_project = None
            self._say(f"Muunnosprojektia ei voi lukea: {error}", warning=True)
            return False
        self.set_source(SOURCE_FILE)
        self._say(f"Lähde: {path.name}.")
        return True

    def group_choices(self) -> list[template_dock.GroupChoice]:
        return template_dock.unique_choices(
            template_dock.choices_from_project(self.source_project())
            + self.sources
            + template_dock.choices_from_library(self.library)
        )

    def add_groups(self) -> None:
        template = self.template()
        if template is None:
            return
        choices = self.group_choices()
        chosen = self.choose_groups(choices)
        if not chosen:
            return
        choices = self.group_choices()  # the dialog may have read another library
        problems, added, replaced = [], 0, 0
        for index in chosen:
            if not 0 <= index < len(choices):
                continue
            choice = choices[index]
            other = template_dock.other_versions(self.library, choice)
            answer = self.ask_replace(other.question) if other is not None else "tama"
            try:
                if answer == "kaikki":
                    replaced += template_dock.replace_group_everywhere(self.library, template, choice, other)
                    added += 1
                elif answer == "tama":
                    template_dock.add_group(template, choice)
                    added += 1
            except template_dock.DockError as error:
                problems.append(str(error))
        if added or replaced:
            self.changed()
        text = f"Pohjaan lisätty {added} ryhmää."
        if replaced:
            text += f" Eri sisältöinen ryhmä korvattu {replaced} kohdassa kirjastossa."
        self._say(text + (" " + " ".join(problems) if problems else ""))

    def ask_replace(self, text: str) -> str | None:
        """Kyllä → ``kaikki`` (replace in every template), Ei → ``tama`` (this template only),
        Peruuta → None. The smoke test replaces this."""
        buttons = (
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
        )
        answer = QMessageBox.question(self, "Kaavamääräysavustaja", text, buttons)
        return {QMessageBox.StandardButton.Yes: "kaikki", QMessageBox.StandardButton.No: "tama"}.get(answer)

    def choose_groups(self, choices: list[template_dock.GroupChoice]) -> list[int]:
        """The dialog of *Lisää ryhmä…* (the smoke test replaces it)."""

        def rows(found):
            return [(c.text, c.group.label, False) for c in found]

        def read_library():
            path, _ = QFileDialog.getOpenFileName(
                self, "Avaa ryhmä- tai pohjakirjasto", self._folder(), YAML_FILTER
            )
            if path:
                self.add_source(Path(path))
            return rows(self.group_choices())

        intro = (
            "Valitse ryhmät, jotka kopioidaan pohjaan. Lähde: valittu muunnos (tekstimuunnos, teemaprojekti, "
            "koottu kaava tai tiedosto), avattu kirjasto tai luettu ryhmä- tai pohjakirjasto. "
            + ("" if choices else "Luettelo on tyhjä: muunna ensin määräykset tai avaa kirjasto.")
        )
        dialog = ChoiceDialog(self, "Lisää ryhmä", intro, rows(choices), ("Avaa kirjasto…", read_library))
        return dialog.chosen() if dialog.exec() == QDialog.DialogCode.Accepted else []

    def remove_group(self) -> None:
        template = self.template()
        number = self.group_list.currentRow()
        if template is None or not 0 <= number < len(template.groups):
            return
        removed = template_dock.remove_group(template, number)
        self.changed()
        self._say(f"Ryhmä {removed.label} poistettu pohjasta {template.label}.")

    def move_group(self, step: int) -> None:
        template = self.template()
        number = self.group_list.currentRow()
        if template is None or not 0 <= number < len(template.groups):
            return
        target = template_dock.move_group(template, number, step)
        if target != number:
            self.changed()
            self.group_list.setCurrentRow(target)

    # ==================================================================================
    # Templates from a conversion

    def templates_from_conversion(self) -> None:
        project = self.source_project()
        if project is None:
            self._say(SOURCE_MISSING[self.source_combo.currentData()], warning=True)
            return
        found, notes = template_dock.candidates(self.kb, project, self.library, plan_level=self.plan_level())
        if not found:
            self._say("Muunnoksesta ei saa pohjia. " + " ".join(notes), warning=True)
            return
        chosen = self.choose_candidates(found, notes)
        if not chosen:
            return
        if self.library is None:
            title = project.plan.name if project.plan and project.plan.name else project.meta.title
            self.set_library(
                templates.new_library(
                    f"{title} (kaavakohdepohjat)",
                    templates.library_description(self.kb, f"pohjat muunnoksesta {title}"),
                )
            )
        added = template_dock.add_candidates(self.library, [found[i] for i in chosen if 0 <= i < len(found)])
        self.current = added[0] if added else self.current
        self.changed()
        self._say(
            f"Kirjastoon lisätty {len(added)} pohjaa muunnoksesta ({template_dock.project_source(project)})."
        )
        if notes:
            self.result.setHtml(
                "<p>Ei pohjaa:</p><ul>" + "".join(f"<li>{_e(n)}</li>" for n in notes) + "</ul>"
            )

    def choose_candidates(self, found: list[template_dock.Candidate], notes: list[str]) -> list[int]:
        """The dialog of *Tee pohjat muunnoksesta…* (the smoke test replaces it)."""
        rows = [
            (
                f"{c.template.label} — {template_dock.TYPE_LABELS.get(c.template.feature_type, '?')}"
                + (f" ({c.note})" if c.note else ""),
                ", ".join(g.label for g in c.template.groups),
                c.checked,
            )
            for c in found
        ]
        incomplete = sum(1 for c in found if not c.checked)
        intro = (
            "Pohja kutakin kohdetyyppiä ja ryhmää kohden; nimi on kirjaintunnus ja otsikko. Valmiiksi valittuina "
            "ovat valmiit pohjat, joita ei vielä ole kirjastossa. Keskeneräiset (sääntövirheitä tai ei vielä "
            "kaavamääräyksiä) ja kirjastossa jo olevat ovat luettelossa valitsemattomina; syy on suluissa."
            + (f" Valitsemattomia {incomplete}/{len(found)}." if incomplete else "")
            + (f" Ei pohjaa: {' '.join(notes)}" if notes else "")
        )
        dialog = ChoiceDialog(self, "Tee pohjat muunnoksesta", intro, rows)
        return dialog.chosen() if dialog.exec() == QDialog.DialogCode.Accepted else []

    # ==================================================================================
    # Saving

    def save(self) -> bool:
        """*Tallenna*: to the library's own file (no question); the first time the name is asked."""
        if self.library is None:
            return False
        if not self.library.path:
            return self.save_as()
        return self.save_to(Path(self.library.path), overwrite=False)

    def save_as(self) -> bool:
        if self.library is None:
            return False
        path = self.ask_save_path()
        if not path:
            return False
        path = Path(path)
        if path.suffix.lower() not in (".yaml", ".yml"):
            path = path.with_name(path.name + ".yaml")
        own = self.library.path is not None and Path(self.library.path).resolve() == path.resolve()
        overwrite = False
        if path.exists() and not own:
            if not self.confirm_overwrite(path):
                return False
            overwrite = True
        return self.save_to(path, overwrite=overwrite)

    def ask_save_path(self) -> str:
        """The dialog of *Tallenna nimellä…*: the overwrite question is ours (smoke test replaces it)."""
        name = template_dock.suggested_file_name(self.library)  # dated (ADR-0030 K-8 a)
        start = str(
            Path(self._folder() or ".") / f"{workflow.dated_stem(Path(name).stem)}{Path(name).suffix}"
        )
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Tallenna kaavakohdepohjakirjasto",
            start,
            YAML_FILTER,
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        return path

    def confirm_overwrite(self, path: Path) -> bool:
        answer = QMessageBox.question(
            self, "Kaavamääräysavustaja", f"Tiedosto {path.name} on jo olemassa. Korvataanko?"
        )
        return answer == QMessageBox.StandardButton.Yes

    def save_to(self, path: Path, *, overwrite: bool) -> bool:
        try:
            result = template_dock.save(
                self.kb,
                self.library,
                path,
                include_incomplete=self.include_incomplete.isChecked(),
                overwrite=overwrite,
                plan_level=self.plan_level(),
            )
        except (templates.TemplateError, OSError) as error:
            self._say(f"Kirjaston tallennus epäonnistui: {error}", warning=True)
            return False
        self.result.setHtml(f"<p>{_e(template_dock.save_message(result))}</p>")
        self._say(template_dock.save_message(result))
        if result.left_out:  # still in the dock only: kept in the recovery file
            self.tracker.saved_path = result.path
            self.write_recovery_now()
        else:
            self._recovery_timer.stop()
            self.tracker.mark_saved(result.path)
            recovery.remove_recovery(self.recovery_written)
            self.recovery_written = None
        self.refresh()
        return True

    # ==================================================================================
    # Syke

    def validate_syke(self) -> None:
        if self.library is None:
            return
        from kaavamaaraysavustaja.plugin import auth
        from kaavamaaraysavustaja.validation.syke_public_api import environment_name

        try:
            key, env, _origin = auth.syke_key()  # the environment chosen in API-avaimet… (0.15.4)
        except auth.AuthError as error:
            self._say(str(error), warning=True)
            return
        if not key:
            self._say(
                f"Syken {environment_name(env)}n API-avain puuttuu: tallenna se kohdassa Avaimet…",
                warning=True,
            )
            return
        kb, library = self.kb, copy.deepcopy(self.library)

        def work(task):
            return template_dock.syke_validate(kb, library, key, env=env)

        self.dock.start_task("Kaavamääräysavustaja: pohjien Syke-validointi", work, self._syke_done)

    def _syke_done(self, task) -> None:
        if task.error is not None:
            self._say(f"Syke-validointi epäonnistui: {task.error}", warning=True)
            return
        self.result.setHtml(template_dock.syke_html(task.result))
        self._say("Pohjien Syke-validointi valmis.")

    # ==================================================================================
    # Unfinished work (T-28 H6)

    def changed(self, *_args) -> None:
        """The one "changed" notice: shown again at once, the recovery file after a pause."""
        if self.tracker.mark_changed():
            self._recovery_timer.start()
        self.refresh()

    def write_recovery_now(self) -> Path | None:
        from kaavamaaraysavustaja.plugin.plan_page import recovery_folder

        self._recovery_timer.stop()
        if not self.tracker.has_unsaved or self.library is None:
            return None
        try:
            path = template_dock.write_recovery(recovery_folder(), self.library)
        except (OSError, ValueError) as error:
            self._say(f"Pohjien palautustiedoston tallennus epäonnistui: {error}", warning=True)
            return None
        self.recovery_written = path
        return path

    def offer_recovery(self) -> str | None:
        """When the dock opens: *Jatka / Aloita alusta / Näytä tiedosto*."""
        from kaavamaaraysavustaja.plugin.plan_page import recovery_folder

        if self.library is not None or self.tracker.has_unsaved:
            return None
        item = template_dock.pending_recovery(self.kb, recovery_folder())
        if item is None:
            return None
        answer = self.resume_answer(item)
        if answer == "jatka":
            self.set_library(item.library, unsaved=True)
            self.recovery_written = item.path
            self._say(f"Kesken jäänyt kaavakohdepohjakirjasto palautettu ({item.path.name}).")
        elif answer == "alusta":
            recovery.remove_recovery(item.path)
            self._say("Pohjien palautustiedosto poistettu.")
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(item.path.parent)))
            self._say(f"Pohjien palautustiedosto: {item.path}")
        return answer

    def resume_answer(self, item: template_dock.TemplateRecovery) -> str:
        box = QMessageBox(
            QMessageBox.Icon.Question,
            "Kaavamääräysavustaja",
            template_dock.resume_question(item),
            parent=self,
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
        """Before closing QGIS, opening another library or starting a new one: *Tallenna… / Älä
        tallenna / Peruuta*. Returns whether to go on."""
        if not self.tracker.has_unsaved or self.library is None:
            return True
        answer = self.save_changes_answer(template_dock.save_question(self.library))
        if answer == "tallenna":
            return self.save()
        if answer == "ala":
            self._recovery_timer.stop()
            recovery.remove_recovery(self.recovery_written)
            self.recovery_written = None
            self.tracker.mark_saved(self.tracker.saved_path)
            self.refresh()
            return True
        return False

    def save_changes_answer(self, text: str) -> str:
        box = QMessageBox(QMessageBox.Icon.Warning, "Kaavamääräysavustaja", text, parent=self)
        buttons = {
            box.addButton("Tallenna…", QMessageBox.ButtonRole.AcceptRole): "tallenna",
            box.addButton("Älä tallenna", QMessageBox.ButtonRole.DestructiveRole): "ala",
            box.addButton("Peruuta", QMessageBox.ButtonRole.RejectRole): "peruuta",
        }
        box.exec()
        return buttons.get(box.clickedButton(), "peruuta")
