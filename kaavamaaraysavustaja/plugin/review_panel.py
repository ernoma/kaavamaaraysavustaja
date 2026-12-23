"""The question and edit part of a panel (ADR-0029, part R1; earlier the dock's tab 2 Ehdotus).

The units with status icons, the proposal in the planner's language and technically, the row
*Kirjaintunnus* of a plan (H3), its Ryhti JSON, the group edited like Arho's regulation group
form and saved as the user's version (Muokkaa, 0.4.0, ADR-0022) with language model suggestions,
and the interpretation questions with who resolved them and how the answer can be changed.

The part gets everything from its panel's session (``plugin/session.py``): the project, the
decisions, the drafts, the policy choices, the tasks and the status line. It does not know the
panel, so the dock and the panels of parts R2–R3 can each show one. All logic is in ``core``
(``core/workflow.py``, ``core/editor.py``, ``core/plan.py``); this module only builds widgets.
"""

from __future__ import annotations

import html
import time

from qgis.gui import QgsCollapsibleGroupBox
from qgis.PyQt.QtCore import QDate, QEvent, Qt, QTimer, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QCompleter,
    QDateEdit,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja.core import editor, html_text, plan, search, workflow
from kaavamaaraysavustaja.plugin.widgets import DimBrowser, NextStep, SplitterBox, with_next
from kaavamaaraysavustaja.plugin.widgets import wrapped as _wrapped

FILTERS = [
    ("kaikki", "Kaikki"),
    ("kysymys", "Avoimet kysymykset"),
    ("ongelma", "Virheet ja varoitukset"),
    ("valmis", "Valmiit"),
]
PROPOSAL_TAB = 0  # the tab Ehdotus: the group and its questions
SCOPES = [("projekti", "Kaikki samankaltaiset tässä muunnoksessa"), ("merkinta", "Vain tämä merkintä")]
SCOPE_TIP = (
    "Samankaltaisia ovat ryhmät, joilla on sama otsikko, sama kirjaintunnuksen alku (esim. c-1 ja c-2) tai sama "
    "teksti ja joilla on sama kysymys. Ryhmän oma ratkaisu säilyy."
)
TOGGLE_ROLE = Qt.ItemDataRole.UserRole + 1  # the key of a header that opens (code search)
RESULTS_MIN, RESULTS_MAX = 170, 600  # the height of the result list of the code search
ALL_GROUPS, THIS_GROUP = "otsikko", "ryhma"  # the scope of a letter code in a plan (ADR-0030 K-6 a)


def _e(text) -> str:
    return html.escape(str(text if text is not None else ""))


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _narrow(combo: QComboBox) -> QComboBox:
    """Long items must not make the dock wide: the combo shrinks, the full text is in the list."""
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(16)
    return combo


def _search_combo(placeholder: str, combo: QComboBox | None = None) -> QComboBox:
    """A code list to search by typing a part of the name (K5 codes, additional information)."""
    combo = _narrow(combo or QComboBox())
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    combo.completer().setFilterMode(Qt.MatchFlag.MatchContains)
    combo.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
    combo.lineEdit().setPlaceholderText(placeholder)
    return combo


class _PickCombo(QComboBox):
    """A list whose choice takes effect at once: the wheel and the arrow keys do not choose."""

    def wheelEvent(self, event):  # noqa: N802 (Qt API name)
        event.ignore()  # the page scrolls

    def keyPressEvent(self, event):  # noqa: N802 (Qt API name)
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            self.showPopup()
            return
        super().keyPressEvent(event)


class _UnitList(QListWidget):
    """The list of the groups. ``picked``: the user chose a row (mouse or keys), not the tool."""

    picked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.itemClicked.connect(lambda _item: self.picked.emit())

    def keyPressEvent(self, event):  # noqa: N802 (Qt API name)
        before = self.currentRow()
        super().keyPressEvent(event)
        if self.currentRow() != before:
            self.picked.emit()


class _CodeSearch(QWidget):
    """Search field, result list and description of regulation types (T-28 H1, ADR-0033). The rows
    and the description come from core/search.py (``result_rows``, ``code_details``); this widget
    keeps the choice and which headers the user has opened or closed."""

    def __init__(self, placeholder: str):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.field = QLineEdit()
        self.field.setPlaceholderText(placeholder)
        self.field.setClearButtonEnabled(True)
        self.field.setToolTip(
            "Hakee kirjaintunnuksesta, nimestä, nimen sanoista ja taivutusmuodoista, synonyymeistä (hakusanasto, "
            "Rakennetun ympäristön pääsanasto, YSO), liitteen 4 otsikoista, ruotsinkielisestä nimestä ja "
            "kuvauksesta. Yksi tai kaksi kirjainta hakee vain kirjaintunnuksia. Nuoli alas siirtyy tuloksiin, "
            "Enter valitsee ensimmäisen."
        )
        layout.addWidget(self.field)
        self.results = QListWidget()
        self.results.setWordWrap(True)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.setFixedHeight(RESULTS_MIN)  # grows with the page (_use_room)
        self._viewport: QWidget | None = None
        layout.addWidget(self.results)
        self.details = DimBrowser()  # scrolls by itself: the list stays in its place
        self.details.setOpenLinks(False)
        self.details.setFixedHeight(150)
        self.details.anchorClicked.connect(self._follow)
        layout.addWidget(self.details)
        self._timer = QTimer(self)  # a key press does not search at once (long code lists)
        self._timer.setSingleShot(True)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self.refresh)
        self.field.textChanged.connect(self._typed)
        self.field.installEventFilter(self)
        self.results.installEventFilter(self)
        self.results.currentItemChanged.connect(self._picked)
        self.results.itemClicked.connect(self._clicked)
        self._source: tuple | None = None
        self._chosen: str | None = None
        self._saved: str | None = None  # the choice shown first in the list without a query
        self._toggled: set[str] = set()
        self._branch: str | None = None  # the level whose codes are listed (ADR-0037 part D)

    def set_source(
        self, kb, plan_level: str, choices, heading: str | None = None, group_type: str = ""
    ) -> None:
        """New codes or a new group: the field is emptied and the list shows suggestions."""
        self._source = (kb, plan_level, list(choices), heading, group_type)
        self.select(None)

    def _area(self) -> QScrollArea | None:
        area = self.parentWidget()
        while area is not None and not isinstance(area, QScrollArea):
            area = area.parentWidget()
        return area

    def showEvent(self, event) -> None:  # noqa: N802 (Qt API name)
        super().showEvent(event)
        area = self._area()
        if area is not None and self._viewport is None:
            self._viewport = area.viewport()
            self._viewport.installEventFilter(self)
        self._use_room()

    def _use_room(self) -> None:
        """The field, the list and the description fill the page together, so the list and the page
        need less scrolling (ADR-0037 part C)."""
        if self._viewport is None:
            return
        room = self._viewport.height() - self.field.height() - self.details.height() - 24
        self.results.setFixedHeight(max(RESULTS_MIN, min(room, RESULTS_MAX)))

    def _typed(self, _text: str) -> None:
        self._branch = None
        self._timer.start()
        self.bring_into_view()

    def bring_into_view(self) -> None:
        """Scroll the page so that the result list is seen while the user types (palaute
        13.12.2026): the field may be at the bottom of the card or the tab. The list first, then
        the field, so that on a low dock the field stays in view and the list below it as far
        as it fits."""
        area = self._area()
        if area is not None:
            area.ensureWidgetVisible(self.results, 0, 8)
            area.ensureWidgetVisible(self.field, 0, 8)

    def refresh(self) -> None:
        self._timer.stop()
        self.results.blockSignals(True)
        self.results.clear()
        current = None
        if self._source is not None:
            kb, plan_level, choices, heading, group_type = self._source
            for row in search.result_rows(
                kb,
                plan_level,
                self.field.text(),
                choices,
                heading=heading,
                group_type=group_type,
                chosen=self._saved,
                toggled=self._toggled,
                branch=self._branch,
            ):
                item = QListWidgetItem(row.text)
                if row.toggle:
                    item.setData(TOGGLE_ROLE, row.toggle)
                elif row.header:
                    item.setFlags(Qt.ItemFlag.NoItemFlags)
                else:
                    item.setData(Qt.ItemDataRole.UserRole, row.value)
                    if row.value == self._chosen and current is None:
                        current = item
                if row.header and not row.depth:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self.results.addItem(item)
        if current is not None:
            self.results.setCurrentItem(current)
            self.results.scrollToItem(current)
        self.results.blockSignals(False)

    def toggle(self, key: str) -> None:
        """Open or close a header; the list keeps its place and the header is the current row."""
        if key == search.BACK:
            self._branch = None
            self.refresh()
            return
        self._toggled ^= {key}
        place = self.results.verticalScrollBar().value()
        self.refresh()
        self.results.blockSignals(True)
        for i in range(self.results.count()):
            if self.results.item(i).data(TOGGLE_ROLE) == key:
                self.results.setCurrentRow(i)
        self.results.blockSignals(False)
        self.results.verticalScrollBar().setValue(place)

    def _clicked(self, item) -> None:
        key = item.data(TOGGLE_ROLE)
        if key:  # after the list has handled the click: the rows are made again
            QTimer.singleShot(0, lambda: self.toggle(key))

    def _picked(self, item, _previous=None) -> None:
        value = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if value:
            self._chosen = value
            self._show_details()

    def _show_details(self) -> None:
        details = None
        if self._source is not None and self._chosen:
            kb, plan_level, choices, _heading, group_type = self._source
            details = search.code_details(kb, plan_level, self._chosen, choices, group_type)
        self.details.setHtml(search.details_html(details))

    def _follow(self, url) -> None:
        """A link in the description: a level of the hierarchy lists its codes and the choice stays;
        a narrower code becomes the choice."""
        link = url.toString()
        if not link.startswith(search.BRANCH):
            self.select(link.removeprefix(search.LINK))
            return
        self._branch = link.removeprefix(search.BRANCH)
        self.refresh()
        self.results.scrollToTop()  # the way back and the level first
        self.bring_into_view()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 (Qt API name)
        """Down moves from the field to the results; Enter in the field chooses the first code and
        on a header opens it. Enter never saves the answer (ADR-0033)."""
        if watched is self._viewport:
            if event.type() == QEvent.Type.Resize:
                self._use_room()
            return False
        if event.type() == QEvent.Type.KeyPress:
            enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            if watched is self.field and (enter or event.key() == Qt.Key.Key_Down):
                if self._timer.isActive():
                    self.refresh()
                for i in range(self.results.count()):
                    if self.results.item(i).data(Qt.ItemDataRole.UserRole):
                        self.results.setCurrentRow(i)
                        self._picked(self.results.item(i))
                        break
                if not enter:
                    self.results.setFocus()
                return True
            if watched is self.results and enter:
                item = self.results.currentItem()
                if item is not None and item.data(TOGGLE_ROLE):
                    self.toggle(item.data(TOGGLE_ROLE))
                return True
        return super().eventFilter(watched, event)

    def select(self, value: str | None) -> None:
        """Show a saved choice first in the list without a query, and its description."""
        self._chosen = self._saved = value
        self._toggled = set()
        self._branch = None
        self.field.blockSignals(True)
        self.field.clear()
        self.field.blockSignals(False)
        self.refresh()
        self._show_details()

    def value(self) -> str | None:
        return self._chosen

    def reset(self) -> None:
        self.select(None)


class _VerbalPicker(QWidget):
    """The verbal regulation types to tick on the question card (ADR-0035): a filter field, the
    list and the description of the current type."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.field = QLineEdit()
        self.field.setPlaceholderText("hae lajia, esim. liikenne")
        self.field.setClearButtonEnabled(True)
        self.field.textChanged.connect(self._filter)
        layout.addWidget(self.field)
        self.items = QListWidget()
        self.items.setMinimumHeight(150)
        self.items.setMaximumHeight(220)
        self.items.itemChanged.connect(lambda _item: self._show_chosen())
        self.items.currentItemChanged.connect(self._describe)
        layout.addWidget(self.items)
        self.chosen = _wrapped()
        layout.addWidget(self.chosen)
        self.description = _wrapped()
        layout.addWidget(self.description)

    def set_choices(self, choices, chosen) -> None:
        """The types of the code list, the chosen ones ticked and first."""
        self.items.blockSignals(True)
        self.items.clear()
        for choice in sorted(choices, key=lambda c: c.value not in chosen):
            item = QListWidgetItem(choice.name)
            item.setData(Qt.ItemDataRole.UserRole, choice.value)
            item.setToolTip(choice.description)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            ticked = choice.value in chosen
            item.setCheckState(Qt.CheckState.Checked if ticked else Qt.CheckState.Unchecked)
            self.items.addItem(item)
        self.items.blockSignals(False)
        self.field.clear()
        self.description.setText("")
        self._show_chosen()

    def _all(self) -> list[QListWidgetItem]:
        return [self.items.item(n) for n in range(self.items.count())]

    def _ticked(self) -> list[QListWidgetItem]:
        return [i for i in self._all() if i.checkState() == Qt.CheckState.Checked]

    def values(self) -> list[str]:
        return [i.data(Qt.ItemDataRole.UserRole) for i in self._ticked()]

    def _show_chosen(self) -> None:
        names = ", ".join(i.text() for i in self._ticked())
        self.chosen.setText(f"Valittu: <b>{_e(names)}</b>" if names else "<dim>Ei valittuja lajeja.</dim>")

    def _describe(self, item, _previous=None) -> None:
        self.description.setText(f"<dim>{_e(_short(item.toolTip()))}</dim>" if item is not None else "")

    def _filter(self, text: str) -> None:
        for item in self._all():
            item.setHidden(text.strip().casefold() not in item.text().casefold())


class _TargetPicker(QWidget):
    """The uses a sub-area is targeted at, to tick on the question card (ADR-0036): optional. The
    field searches like the code search (letter codes, synonyms), and the ticked ones are first."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.box = QgsCollapsibleGroupBox("Kohdistus käyttötarkoituksiin (valinnainen)")
        self.box.setSaveCollapsedState(False)
        inner = QVBoxLayout(self.box)
        inner.addWidget(
            _wrapped(
                "<dim>Määräys koskee vain valittuja käyttötarkoituksia. Osa-alueen ei tarvitse olla "
                "aluevarauksen sisällä.</dim>"
            )
        )
        self.field = QLineEdit()
        self.field.setPlaceholderText("hae käyttötarkoitusta, esim. asuminen tai C")
        self.field.setClearButtonEnabled(True)
        self.field.textChanged.connect(self._filter)
        inner.addWidget(self.field)
        self.items = QListWidget()
        self.items.setMinimumHeight(110)
        self.items.setMaximumHeight(180)
        self.items.itemChanged.connect(lambda _item: self._show_chosen())
        inner.addWidget(self.items)
        self.chosen = _wrapped()
        layout.addWidget(self.box)
        layout.addWidget(self.chosen)  # seen also when the box is closed
        self._source: tuple | None = None

    def set_choices(self, kb, plan_level: str, choices, chosen) -> None:
        self._source = (kb, plan_level, list(choices))
        self.items.blockSignals(True)
        self.items.clear()
        for choice in sorted(choices, key=lambda c: (c.value not in chosen, c.name.casefold())):
            item = QListWidgetItem(choice.name)
            item.setData(Qt.ItemDataRole.UserRole, choice.value)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if choice.value in chosen else Qt.CheckState.Unchecked)
            self.items.addItem(item)
        self.items.blockSignals(False)
        self.field.clear()
        self._show_chosen()

    def _all(self) -> list[QListWidgetItem]:
        return [self.items.item(n) for n in range(self.items.count())]

    def _ticked(self) -> list[QListWidgetItem]:
        return [i for i in self._all() if i.checkState() == Qt.CheckState.Checked]

    def values(self) -> list[str]:
        return [i.data(Qt.ItemDataRole.UserRole) for i in self._ticked()]

    def _show_chosen(self) -> None:
        names = ", ".join(i.text() for i in self._ticked())
        self.chosen.setText(f"Kohdistus: <b>{_e(names)}</b>" if names else "<dim>Ei kohdistusta.</dim>")

    def _filter(self, text: str) -> None:
        found = None
        if text.strip() and self._source is not None:
            rows = search.result_rows(self._source[0], self._source[1], text, self._source[2])
            found = {row.value for row in rows if row.value}
        for item in self._all():
            item.setHidden(found is not None and item.data(Qt.ItemDataRole.UserRole) not in found)


def _short(text: str, limit: int = 300) -> str:
    """A long code description shortened at a word; the whole text goes to the tooltip."""
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"


def _typed_index(combo: QComboBox) -> int:
    """The item whose text is in the editable field (-1 if the text is not a list item)."""
    return combo.findText(combo.currentText())


class _OptionRow(QWidget):
    """A radio button with a wrapping label (QRadioButton does not wrap long texts)."""

    def __init__(self, text: str):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.button = QRadioButton()
        layout.addWidget(self.button, 0, Qt.AlignmentFlag.AlignTop)
        self.label = _wrapped(_e(text))
        layout.addWidget(self.label, 1)

    def mousePressEvent(self, event):  # noqa: N802 (Qt API name)
        if self.button.isEnabled():
            self.button.setChecked(True)
        super().mousePressEvent(event)


class _CheckRow(QWidget):
    """A check box with a wrapping label (QCheckBox does not wrap: a long text widens the dock)."""

    def __init__(self, text: str, checked: bool = False):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.box = QCheckBox()
        self.box.setChecked(checked)
        layout.addWidget(self.box, 0, Qt.AlignmentFlag.AlignTop)
        self.label = _wrapped(_e(text))
        self.box.setAccessibleName(text)
        layout.addWidget(self.label, 1)

    def mousePressEvent(self, event):  # noqa: N802 (Qt API name)
        if self.box.isEnabled():
            self.box.toggle()
        super().mousePressEvent(event)


class _RegulationCard(QFrame):
    """A regulation card like Arho's: name, main regulation, removal, value, additional
    information inside the card, the locked text and the verbal regulation types."""

    def __init__(self, panel, card, verbal_classes, verbal_types):
        super().__init__()
        self.card = card
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        head = QHBoxLayout()
        self.title = _wrapped(f"▣ <b>{_e(card.title)}</b> <dim>({_e(card.code)})</dim>")
        self.title.setToolTip(card.description)
        head.addWidget(self.title, 1)
        self.remove_button = None
        if card.removable:
            self.remove_button = QToolButton()
            self.remove_button.setText("✕")
            self.remove_button.setToolTip("Poista kaavamääräys; sen lisätiedot poistuvat mukana.")
            self.remove_button.clicked.connect(lambda: panel.remove_regulation_card(card.index))
            head.addWidget(self.remove_button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(head)
        if card.text:
            text = _wrapped(f"<i>”{_e(_short(card.text, 400))}”</i>")
            text.setToolTip("Lähdeteksti sellaisenaan: ei muokattavissa (" + card.text[:600] + ")")
            layout.addWidget(text)
        self.type_combo = None
        if card.type_changeable:
            row = QHBoxLayout()
            row.addWidget(QLabel("Kaavamääräyslaji"))
            self.type_combo = _narrow(QComboBox())
            for choice in verbal_types:
                self.type_combo.addItem(choice.name, choice.value)
            self.type_combo.setCurrentIndex(max(0, self.type_combo.findData(card.code)))
            self.type_combo.currentIndexChanged.connect(
                lambda *_: panel.set_verbal_type(card.index, self.type_combo.currentData())
            )
            row.addWidget(self.type_combo, 1)
            layout.addLayout(row)
        self.value_boxes: list = []
        self.value_button = None
        if card.value_input:
            row = QHBoxLayout()
            row.addWidget(QLabel("Arvo"))
            count = 2 if card.value_input == "arvovali" else 1
            for n in range(count):
                if card.value_input == "desimaali":
                    box = QDoubleSpinBox()
                    box.setDecimals(2)
                    box.setRange(-1e9, 1e9)
                else:
                    box = QSpinBox()
                    box.setRange(-2_147_483_647, 2_147_483_647)
                    box.setGroupSeparatorShown(True)
                value = (
                    card.value.number_max if n and card.value else (card.value.number if card.value else None)
                )
                if value is not None:
                    box.setValue(value)
                if n:
                    row.addWidget(QLabel("–"))
                row.addWidget(box, 1)
                self.value_boxes.append(box)
            row.addWidget(QLabel(_e(card.value_unit)))
            self.value_button = QPushButton("Aseta")
            self.value_button.setToolTip("Asettaa suureen arvon (arvotyyppi ja yksikkö Arhon asetuksista).")
            self.value_button.clicked.connect(
                lambda: panel.set_card_value(card.index, *(b.value() for b in self.value_boxes))
            )
            row.addWidget(self.value_button)
            layout.addLayout(row)
        self.info_remove_buttons: list[QToolButton] = []
        for info in card.infos:
            row = QHBoxLayout()
            label = _wrapped(f"• {_e(info.label)}")
            label.setToolTip(f"{info.description} (koodi {info.code})")
            row.addWidget(label, 1)
            button = QToolButton()
            button.setText("✕")
            button.setToolTip("Poista lisätieto")
            button.clicked.connect(lambda _=False, m=info.index: panel.remove_info_row(card.index, m))
            row.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
            self.info_remove_buttons.append(button)
            layout.addLayout(row)
        self.verbal_remove_buttons: list[QToolButton] = []
        self.verbal_search = None
        self._picking = False
        if card.verbal:
            for n, (code, name) in enumerate(card.verbal_classes):
                row = QHBoxLayout()
                row.addWidget(_wrapped(f"Laji: {_e(name)} <dim>({_e(code)})</dim>"), 1)
                button = QToolButton()
                button.setText("✕")
                button.setToolTip("Poista laji")
                button.clicked.connect(lambda _=False, m=n: panel.remove_verbal_class(card.index, m))
                row.addWidget(button)
                self.verbal_remove_buttons.append(button)
                layout.addLayout(row)
            # The choice is added at once (ADR-0035): no pending choice that saving would lose.
            self.verbal_search = _search_combo("+ sanallisen määräyksen laji", _PickCombo())
            self.verbal_search.setToolTip(
                "Hae ja valitse sanallisen määräyksen laji (RY_Sanallisen_Kaavamaarayksen_Laji). Valittu laji "
                "lisätään määräykselle heti; Tallenna muutokset tallentaa sen."
            )
            for choice in verbal_classes:
                self.verbal_search.addItem(choice.name, choice.value)
            self.verbal_search.setCurrentIndex(-1)
            self.verbal_search.setEditText("")
            self.verbal_search.activated.connect(lambda *_: self._pick_verbal(panel))
            layout.addWidget(self.verbal_search)
        self.info_button = None
        if card.can_add_info:
            self.info_button = QPushButton("+ Lisätieto")
            self.info_button.setToolTip("Lisää lisätieto tähän kaavamääräykseen.")
            self.info_button.clicked.connect(lambda: panel.open_info_panel(card.index))
            layout.addWidget(self.info_button)
        self.messages = _wrapped("<br>".join(f"<dim>{_e(m)}</dim>" for m in card.messages))
        self.messages.setVisible(bool(card.messages))
        layout.addWidget(self.messages)

    def _pick_verbal(self, panel) -> None:
        """The chosen type to the regulation. After the list's own events: the cards are made
        again, and Enter in the search tells of the choice twice."""
        index = _typed_index(self.verbal_search)
        if index < 0 or self._picking:
            return
        self._picking = True
        number, code = self.card.index, self.verbal_search.itemData(index)

        def add() -> None:
            self._picking = panel.add_verbal_class(number, code)

        QTimer.singleShot(0, add)


class ReviewPanel(QWidget):
    """The question and edit part of one session (the former tab 2 Ehdotus of the dock). The
    questions are in the tab Ehdotus only (ADR-0034); ``shown`` tells that the selected group or
    its state changed (the dock's Ryhti JSON follows it)."""

    shown = pyqtSignal()

    def __init__(self, session):
        super().__init__()
        self.session = session
        session.review = self
        self.form = editor.FormView(False, "")  # the Muokkaa tab shown
        self.option_group: QButtonGroup | None = None
        self.view: workflow.QuestionView | None = None  # the question card shown
        self._saved = (
            None  # (unit, question, decision, start time) of Tallenna ratkaisu until its re-run ends
        )
        self._saved_code = None  # (title, letter code) of a saved letter code until its re-run ends (H3)
        self.lc_view = None  # the row Kirjaintunnus of a plan (H3)
        self._then = None  # what goes on after the re-run of saved changes (ADR-0037)
        self._review_tab()

    # -- what the session and the panel ask -------------------------------------------------

    def project_changed(self) -> None:
        """A new project in the session (``PanelSession.set_project``)."""
        self._fill_units()
        self._update_counts()
        self.shown.emit()

    def refresh_units(self) -> None:
        self._fill_units()

    def update_counts(self, note: str = "") -> None:
        self._update_counts(note)

    def select_unit(self, unit_id: str) -> None:
        """The group ``unit_id`` selected in the list (nothing if the filter hides it)."""
        for n in range(self.units.count()):
            if self.units.item(n).data(Qt.ItemDataRole.UserRole) == unit_id:
                self.units.setCurrentRow(n)
                break

    def clear(self) -> None:
        """Nothing shown (*Uusi muunnos*)."""
        self.units.clear()
        self.detail.clear()
        self._show_questions(None)
        self._show_edits(None)
        self.shown.emit()
        self._update_counts()

    def show_questions(self) -> None:
        """The tab Ehdotus, where the questions are."""
        self.detail_tabs.setCurrentIndex(PROPOSAL_TAB)

    def reset_choices(self) -> None:
        """The list filter and the detail tab back to their defaults."""
        self.filter.setCurrentIndex(0)
        self.detail_tabs.setCurrentIndex(0)

    def set_busy(self, busy: bool) -> None:
        """A task runs: *Aja uudelleen ratkaisuin* waits for it."""
        self.rerun.setEnabled(not busy)
        if busy:
            self.highlight_rerun(False)

    def task_finished(self, task) -> None:
        """After every task of the session: a re-run started here ends."""
        if self._saved is not None:
            self.after_rerun(task)
        if self._saved_code is not None:
            self.after_letter_code(task)
        then, self._then = self._then, None
        if then is not None and task.error is None:
            then()

    # ==================================================================================
    # The part (earlier the tab 2 Ehdotus)

    def _review_tab(self) -> None:
        layout = QVBoxLayout(self)
        self.units_box = SplitterBox()  # collapsible: more room for the card (ADR-0037 part C)
        units_layout = QVBoxLayout(self.units_box)
        top = QHBoxLayout()
        top.addWidget(QLabel("Suodata:"))
        self.filter = QComboBox()
        for value, text in FILTERS:
            self.filter.addItem(text, value)
        self.filter.currentIndexChanged.connect(self._fill_units)
        top.addWidget(self.filter, 1)
        units_layout.addLayout(top)
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)
        self.units = _UnitList()
        self.units.currentItemChanged.connect(self._unit_selected)
        self.units.picked.connect(self.show_questions)  # the user's choice only (ADR-0035)
        units_layout.addWidget(self.units, 1)
        splitter.addWidget(self.units_box)
        self.detail_tabs = QTabWidget()
        proposal_page = QSplitter(Qt.Orientation.Vertical)  # the group above, its questions below
        proposal_page.setChildrenCollapsible(False)
        self.detail = DimBrowser()
        self.detail.setOpenLinks(False)  # only the errors' links Korjaa → (ADR-0035)
        self.detail.anchorClicked.connect(self._fix_link)
        self.detail_box = SplitterBox()
        above_layout = QVBoxLayout(self.detail_box)
        above_layout.addWidget(self.detail, 1)
        proposal_page.addWidget(self.detail_box)
        to_edit = NextStep(
            "Siirry Muokkaa-välilehdelle →",
            lambda: self.detail_tabs.setCurrentIndex(self.edit_tab),
            "Seuraavaksi voit tarkistaa ja muokata valitun ryhmän rakennetta.",
        )
        self.detail_tabs.addTab(with_next(proposal_page, to_edit), "Ehdotus")
        self.to_edit = to_edit
        self.next_step = NextStep()  # the panel tells where Muokkaa leads (set_next_step)
        self.next_step.note.linkActivated.connect(lambda _link: self.show_open_questions())
        self.edit_tab = self.detail_tabs.addTab(with_next(self._edits_page(), self.next_step), "Muokkaa")
        self.detail_tabs.setTabToolTip(
            self.edit_tab,
            "Muokkaa valitun yksikön kaavamääräysryhmää kuten Arhon kaavamääräysryhmälomakkeella.",
        )
        splitter.addWidget(self.detail_tabs)
        proposal_page.addWidget(self._questions_box())
        proposal_page.setSizes([320, 320])
        splitter.setSizes([140, 640])
        layout.addWidget(splitter, 1)
        self._show_questions(None)
        self._show_edits(None)

    def set_next_step(self, text: str, slot, tip: str = "") -> None:
        """The button under the tab Muokkaa: the next step of the panel (ADR-0037 part B)."""
        self.next_step.lead(text, slot, tip)
        self._show_open_count()

    def _show_open_count(self) -> None:
        """Beside the button: one group done is not all of them."""
        project = self.session.project
        count = workflow.open_question_count(project) if project is not None else 0
        text = f"{count} {'avoin kysymys' if count == 1 else 'avointa kysymystä'}"
        self.next_step.note.setText(f'<a href="kma:avoimet">{text}</a>' if count else "")

    def show_open_questions(self) -> None:
        """The groups with open questions, the first one's card in sight."""
        self.filter.setCurrentIndex(self.filter.findData("kysymys"))
        self.show_questions()

    # -- changes of the tab Muokkaa that are not saved (ADR-0037 part B)

    def settle_edits(self, then) -> None:
        """``then()`` once the unsaved changes are saved or dropped; *Peruuta* leaves all as it is."""
        units = editor.unsaved(self.session.project, self.session.drafts)
        if not units:
            then()
            return
        answer = self.unsaved_edits_answer(editor.unsaved_question(self.session.project, units))
        if answer == "tallenna":
            self._save_all(units, then)
        elif answer == "hylkaa":
            for unit in units:
                self.session.drafts.pop(unit.id, None)
            self._show_edits(self.selected_unit())
            then()

    def unsaved_edits_answer(self, text: str) -> str:
        """The dialog (a wrapper: offscreen tests cannot run exec())."""
        box = QMessageBox(QMessageBox.Icon.Warning, "Kaavamääräysavustaja", text, parent=self)
        buttons = {
            box.addButton("Tallenna", QMessageBox.ButtonRole.AcceptRole): "tallenna",
            box.addButton("Hylkää muutokset", QMessageBox.ButtonRole.DestructiveRole): "hylkaa",
            box.addButton("Peruuta", QMessageBox.ButtonRole.RejectRole): "peruuta",
        }
        box.exec()
        return buttons.get(box.clickedButton(), "peruuta")

    def _save_all(self, units, then) -> None:
        """The changes of ``units`` as the user's versions; a letter code of a title runs the
        conversion again, and ``then`` waits for it."""
        project, selected, rerun, failed = self.session.project, self.selected_unit(), False, None
        for unit in units:
            draft = self.session.drafts[unit.id]
            only = plan.own_letter_code(project, unit)
            if unit is selected:  # as the form shows
                draft.basis = self.edit_basis.text().strip()
                only = self.group_code_scope.currentData() == THIS_GROUP
            try:
                editor.save(self.session.kb, project, unit, draft)
            except editor.EditError as error:
                failed = failed or (unit, error)
                continue
            self.session.drafts.pop(unit.id, None)
            if self.session.is_plan():
                rerun |= plan.record_group_letter_code(project, self.session.plan_settings(), unit, only)
        self.edit_basis.clear()
        self.session.changed()
        self._after_version(selected, "Muokkaukset tallennettu.")
        if failed is not None:
            unit, error = failed
            self.filter.setCurrentIndex(0)
            self.select_unit(unit.id)
            self.detail_tabs.setCurrentIndex(self.edit_tab)
            self.session.notify(f"{unit.heading or 'Ryhmä'}: {error}", warning=True)
            then = None
        if not rerun:
            if then is not None:
                then()
            return
        self._then = then
        self.session.rerun()
        if self._then is not None and not self.session.tasks:  # the re-run could not start
            self._then = None

    def _letter_code_row(self) -> QWidget:
        """*Kirjaintunnus* of a plan below the questions (H3): the code, its suggestion and Tallenna.
        The logic is in ``core/plan.py`` (``letter_code_view``); hidden in a text conversion."""
        self.lc_row = QFrame()
        self.lc_row.setObjectName("kirjaintunnusrivi")
        layout = QVBoxLayout(self.lc_row)
        layout.setContentsMargins(4, 4, 4, 4)
        self.lc_message = _wrapped()
        layout.addWidget(self.lc_message)
        row = QHBoxLayout()  # read only: the code is edited on the Muokkaa tab (ADR-0030 K-6 a)
        row.addWidget(QLabel("Kirjaintunnus"))
        self.lc_field = QLineEdit()
        self.lc_field.setReadOnly(True)
        row.addWidget(self.lc_field, 1)
        self.lc_edit = QPushButton("Muokkaa →")
        self.lc_edit.setToolTip(
            "Avaa Muokkaa-välilehden kirjaintunnuksen. Puuttuvan tunnuksen kohdalla kenttään tulee ehdotus, "
            "jonka tallennat painikkeella Tallenna muutokset."
        )
        self.lc_edit.clicked.connect(self.edit_selected_letter_code)
        row.addWidget(self.lc_edit)
        layout.addLayout(row)
        self.lc_basis = _wrapped()
        layout.addWidget(self.lc_basis)
        self.lc_row.setVisible(False)
        return self.lc_row

    def _show_letter_code(self, unit) -> None:
        view = None
        if unit is not None and self.session.is_plan():
            view = plan.letter_code_view(
                self.session.kb, self.session.project, unit, self.session.plan_settings()
            )
        self.lc_view = view
        self.lc_row.setVisible(view is not None)
        if view is None:
            return
        self.lc_message.setText(f"<b>⚠ {_e(view.message)}</b>")
        self.lc_message.setVisible(view.missing)
        self.lc_field.setText(view.code or "")
        self.lc_field.setPlaceholderText(
            f"ehdotus {view.suggestion.code}" if view.suggestion else "ei tunnusta"
        )
        self.lc_field.setCursorPosition(0)
        self.lc_basis.setText(f"<dim>{_e(view.basis)}</dim>")
        self.lc_row.setProperty("korostettu", view.missing)
        self.lc_row.setStyleSheet(
            "QFrame#kirjaintunnusrivi { background: #fde8c8; border: 2px solid #d08000; }"
            if view.missing
            else ""
        )

    def edit_selected_letter_code(self) -> None:
        """*Muokkaa →* of the row Kirjaintunnus: the Muokkaa tab; a missing code gets the
        suggestion as an unsaved change."""
        unit = self.selected_unit()
        if unit is None:
            return
        self.detail_tabs.setCurrentIndex(self.edit_tab)
        view = self.lc_view
        if view is not None and not view.code and view.suggestion is not None and self.form.available:
            code = view.suggestion.code
            self._edit(lambda d: editor.set_letter_code(d, code))
            self.session.status.setText(
                f"Kirjaintunnuksen ehdotus {code} kentässä ({view.suggestion.basis}): tallenna painikkeella "
                "Tallenna muutokset."
            )
        self.group_code.setFocus()

    def edit_letter_code(self, heading: str) -> bool:
        """The row of a title in step 3: its first group on the Muokkaa tab."""
        project = self.session.project
        if project is None:
            return False
        self.filter.setCurrentIndex(0)  # Kaikki: the group may be filtered out
        for n in range(self.units.count()):
            unit = project.unit(self.units.item(n).data(Qt.ItemDataRole.UserRole))
            if (unit.heading or "") == heading:
                self.units.setCurrentRow(n)
                self.edit_selected_letter_code()
                return True
        return False

    def _letter_code_saved(self, heading: str | None, code: str) -> None:
        self.session.changed()
        if workflow.rerun_after_decision(self.session.run_settings()):
            self._saved_code = (heading, code)
            self.session.rerun()
            if self._saved_code is not None and not self.session.tasks:  # the re-run could not start
                self._saved_code = None
                self.session.status.setText(plan.letter_code_status(heading, code, rerun=False))
            return
        self.session.status.setText(plan.letter_code_status(heading, code, rerun=False))
        self.highlight_rerun(True)

    def after_letter_code(self, task) -> None:
        """After the re-run of a saved letter code: the plain status, back on the Ehdotus tab."""
        saved, self._saved_code = self._saved_code, None
        if saved is None or task.error is not None or self.session.project is None:
            return
        heading, code = saved
        self.session.status.setText(
            plan.letter_code_status(heading, code, project=self.session.project, rerun=True)
        )
        self.session.show_review()

    def _questions_box(self) -> QWidget:
        questions = QGroupBox("Tulkintakysymykset")
        qlayout = QVBoxLayout(questions)
        self.question = _narrow(QComboBox())
        self.question.currentIndexChanged.connect(self._question_selected)
        qlayout.addWidget(self.question)
        # The heading and the list of the questions stay; the card scrolls under them (ADR-0035).
        self.questions_area = QScrollArea()
        self.questions_area.setWidgetResizable(True)
        self.questions_area.setFrameShape(QFrame.Shape.NoFrame)
        self.questions_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # texts wrap
        outer, card = qlayout, QWidget()
        qlayout = QVBoxLayout(card)
        qlayout.setContentsMargins(0, 0, 0, 0)
        self.question_text = _wrapped()
        qlayout.addWidget(self.question_text)
        self.resolution = _wrapped()
        qlayout.addWidget(self.resolution)
        self.options_box = QVBoxLayout()
        qlayout.addLayout(self.options_box)
        self.policy_switch_row = QWidget()
        switch = QVBoxLayout(self.policy_switch_row)  # one above the other: the dock may be narrow
        switch.setContentsMargins(0, 0, 0, 0)
        self.policy_switch = _narrow(QComboBox())
        switch.addWidget(self.policy_switch)
        self.policy_switch_button = QPushButton("Vaihda linjaus ja aja uudelleen")
        self.policy_switch_button.setToolTip(
            "Vaihtaa linjausvalinnan tälle muunnokselle ja ajaa muunnoksen uudelleen. Oletukset valitaan "
            "ikkunassa Asetukset…."
        )
        self.policy_switch_button.clicked.connect(self.switch_policy)
        switch.addWidget(self.policy_switch_button)
        qlayout.addWidget(self.policy_switch_row)
        # K5: the card's last choice *Valitsen kaavamääräyslajin itse* shows the search of the
        # national code list (P3-01, H2); otherwise the search is hidden.
        self.code_row = QWidget()
        code = QVBoxLayout(self.code_row)
        code.setContentsMargins(20, 0, 0, 0)
        self.code_help = _wrapped()
        code.addWidget(self.code_help)
        self.code_search = _CodeSearch("hae, esim. loma-asunto, työpaikka tai RA")
        code.addWidget(self.code_search)
        self._codes_key: tuple | None = None
        self._code_choices: dict = {}
        self.code_row.setVisible(False)
        qlayout.addWidget(self.code_row)
        self.target_picker = _TargetPicker()  # the uses a sub-area is targeted at
        self.target_picker.setVisible(False)
        qlayout.addWidget(self.target_picker)
        self.verbal_picker = _VerbalPicker()  # K18: the types of a verbal regulation
        self.verbal_picker.setVisible(False)
        qlayout.addWidget(self.verbal_picker)
        form = QFormLayout()
        self.scope = _narrow(QComboBox())
        for value, text in SCOPES:
            self.scope.addItem(text, value)
        self.scope.setToolTip(SCOPE_TIP)
        self.scope.currentIndexChanged.connect(self._show_scope)
        form.addRow("Laajuus", self.scope)
        self.scope_info = _wrapped()
        form.addRow("", self.scope_info)
        self.basis = QLineEdit()
        self.basis.setPlaceholderText("valinnainen perustelu päätöslokiin")
        form.addRow("Perustelu", self.basis)
        qlayout.addLayout(form)
        buttons = QGridLayout()  # two rows: three buttons side by side would widen a narrow dock
        self.save_answer = QPushButton("Tallenna ratkaisu")
        self.save_answer.setToolTip(
            "Tallentaa valitun vaihtoehdon tai itse valitun kaavamääräyslajin päätöslokiin ja ajaa "
            "muunnoksen heti uudelleen (maksullisen kielimallin kanssa vasta Aja uudelleen ratkaisuin)."
        )
        self.save_answer.clicked.connect(self.save_decision)
        buttons.addWidget(self.save_answer, 0, 0)
        self.remove_answer = QPushButton("Poista oma ratkaisu")
        self.remove_answer.setToolTip("Kysymys palaa avoimeksi, kun ajat muunnoksen uudelleen.")
        self.remove_answer.clicked.connect(self.remove_own_decision)
        buttons.addWidget(self.remove_answer, 0, 1)
        self.rerun = QPushButton("Aja uudelleen ratkaisuin")
        self.rerun.setToolTip(
            "Sääntöpohjainen muunnos uudelleen ratkaisujen ja käyttäjän versioiden kanssa; aiemmat "
            "kielimallin vastaukset käytetään uudelleen ilman kustannusta."
        )
        self.rerun.clicked.connect(lambda: self.session.rerun())
        buttons.addWidget(self.rerun, 1, 0, 1, 2)
        qlayout.addLayout(buttons)
        self.decision_count = _wrapped()
        qlayout.addWidget(self.decision_count)
        qlayout.addWidget(self._letter_code_row())  # below the questions (ADR-0032 part D)
        qlayout.addStretch(1)
        self.questions_area.setWidget(card)
        outer.addWidget(self.questions_area, 1)
        return questions

    def _update_counts(self, note: str = "") -> None:
        text = f"Ratkaisuja päätöslokissa: {len(self.session.decisions)}"
        versions = len(self.session.project.versions) if self.session.project else 0
        if versions:
            text += f" · käyttäjän versioita: {versions}"
        self.decision_count.setText(text + (f". {note}" if note else ""))
        self._show_open_count()

    # -- Muokkaa: the group like Arho's regulation group form, in the dock (ADR-0022) -------------
    # All logic is in core/editor.py; here only the widgets. The parts are one below the other
    # because the dock is narrow: the group, the regulation cards with their additional
    # information, the recommendations, the search to add a regulation, the check, the language
    # model suggestions and the difference to the assistant's proposal.

    def _edits_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # texts wrap
        page = QWidget()
        self.edit_page, self.edit_area = page, scroll
        layout = QVBoxLayout(page)
        self.edit_message = _wrapped()
        layout.addWidget(self.edit_message)
        self.edit_state_label = _wrapped()
        layout.addWidget(self.edit_state_label)
        self.stale_button = QPushButton("Käytä silti")
        self.stale_button.setToolTip(
            "Ottaa käyttäjän version rakenteen käyttöön muuttuneelle lähdetekstille: sanalliset määräykset "
            "tulevat uudesta tekstistä. Tallenna muutokset tallentaa sen."
        )
        self.stale_button.clicked.connect(self.use_stale_version)
        layout.addWidget(self.stale_button)

        # Ryhmän tiedot
        self.group_box = QGroupBox("Ryhmän tiedot")
        form = QFormLayout(self.group_box)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)  # a narrow panel
        self.group_title = QLineEdit()
        self.group_title.editingFinished.connect(self._title_edited)
        form.addRow("Otsikko", self.group_title)
        self.group_code = QLineEdit()
        self.group_code.setMaximumWidth(90)
        self.group_code.editingFinished.connect(self._code_edited)
        self.group_type = _narrow(QComboBox())
        self.group_type.setMinimumContentsLength(8)
        for value, label in editor.TYPE_LABELS.items():
            self.group_type.addItem(label, value)
        self.group_type.setPlaceholderText("ei valittu")
        self.group_type.setToolTip(
            "Arhon kaavamääräysryhmän tyyppi. Johdetaan geometriasta ja pääkäyttötarkoituksesta tai "
            "osa-alueesta; vaihto muuttaa geometrian ja lisätiedon (pääkäyttötarkoitus tai osa-alue)."
        )
        self.group_type.currentIndexChanged.connect(self._type_changed)
        row = QHBoxLayout()
        row.addWidget(self.group_code)
        row.addWidget(QLabel("Tyyppi"))
        row.addWidget(self.group_type, 1)
        form.addRow("Kirjaintunnus", row)
        self.group_code_scope = _narrow(QComboBox())  # a plan only (ADR-0030 K-6 a)
        self.group_code_scope.addItem("kaikille ryhmille, joilla on sama otsikko", ALL_GROUPS)
        self.group_code_scope.addItem("vain tälle ryhmälle", THIS_GROUP)
        self.group_code_scope.setToolTip(
            "Kaikille: tunnus tallentuu kaavan asetuksiin otsikolle, ja muunnos antaa sen jokaiselle saman otsikon "
            "ryhmälle. Vain tälle: tunnus tallentuu tämän ryhmän versioon."
        )
        form.addRow("Kirjaintunnus koskee", self.group_code_scope)
        self.group_source = _wrapped()
        form.addRow("Lähde", self.group_source)
        layout.addWidget(self.group_box)

        # Kaavamääräykset (cards, rebuilt after every change)
        self.cards_title = QLabel("<b>Kaavamääräykset</b>")
        layout.addWidget(self.cards_title)
        self.cards_box = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_box)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.cards_box)
        self.card_widgets: list[_RegulationCard] = []
        self._info_panel()
        self.recs_label = _wrapped()
        layout.addWidget(self.recs_label)

        # Kaavamääräyksen haku ja lisäys
        self.reg_box = QGroupBox("Lisää kaavamääräys")
        regs = QVBoxLayout(self.reg_box)
        regs.addWidget(
            _wrapped(
                "<i>Hae kaavatason koodeista (RY_Kaavamaarayslaji) tai selaa koodiston ryhmiä. Valitun koodin "
                "kuvaus on listan alla.</i>"
            )
        )
        self.reg_search = _CodeSearch("hae, esim. asumisen, loma-asunto tai RA")
        regs.addWidget(self.reg_search)
        self.add_reg_button = QPushButton("Lisää kaavamääräys")
        self.add_reg_button.clicked.connect(self.add_regulation)
        regs.addWidget(self.add_reg_button)
        self._regs_level: tuple | None = None
        self._reg_choices: dict = {}
        layout.addWidget(self.reg_box)

        # Tarkistus
        self.check_label = _wrapped()
        layout.addWidget(self.check_label)
        self.group_msgs = _wrapped()
        layout.addWidget(self.group_msgs)

        # Kielimallin ehdotukset (ADR-0022)
        self.suggest_box = QGroupBox("Kielimallin ehdotukset")
        suggest = QVBoxLayout(self.suggest_box)
        self.suggest_help = _wrapped(
            "<i>Kielimalli saa ryhmän käyttäjän versiona. Vastaus ei korvaa sitä: ota ehdotukset käyttöön "
            "yksitellen ja tallenna. Kustannusarvio näytetään ennen lähetystä.</i>"
        )
        suggest.addWidget(self.suggest_help)
        self.suggest_rows = QWidget()
        self.suggest_layout = QVBoxLayout(self.suggest_rows)
        self.suggest_layout.setContentsMargins(0, 0, 0, 0)
        suggest.addWidget(self.suggest_rows)
        self.ask_model_button = QPushButton("Pyydä kielimallin ehdotus")
        self.ask_model_button.setToolTip(
            "Lähettää tämän ryhmän kielimallille (valitaan ikkunassa Asetukset…) kustannusarvion jälkeen."
        )
        self.ask_model_button.clicked.connect(self.ask_model)
        suggest.addWidget(self.ask_model_button)
        layout.addWidget(self.suggest_box)

        # Ero, perustelu ja tallennus
        basis = QFormLayout()
        self.edit_basis = QLineEdit()
        self.edit_basis.setPlaceholderText("valinnainen, näkyy perusteluissa")
        basis.addRow("Perustelu", self.edit_basis)
        layout.addLayout(basis)
        self.diff_label = _wrapped()
        layout.addWidget(self.diff_label)
        buttons = QGridLayout()  # two rows: three buttons side by side would widen a narrow dock
        self.restore_button = QPushButton("Palauta ehdotus")
        self.restore_button.setToolTip("Poistaa käyttäjän version: avustajan ehdotus on taas tulos.")
        self.restore_button.clicked.connect(self.restore_proposal)
        buttons.addWidget(self.restore_button, 0, 0)
        self.cancel_edit_button = QPushButton("Peru")
        self.cancel_edit_button.setToolTip("Hylkää tallentamattomat muutokset.")
        self.cancel_edit_button.clicked.connect(self.cancel_edits)
        buttons.addWidget(self.cancel_edit_button, 0, 1)
        self.save_edit_button = QPushButton("Tallenna muutokset")
        self.save_edit_button.setToolTip(
            "Tallentaa käyttäjän version; tulos näkyy heti Ehdotus-välilehdellä."
        )
        self.save_edit_button.clicked.connect(self.save_edits)
        buttons.addWidget(self.save_edit_button, 1, 0, 1, 2)
        layout.addLayout(buttons)
        layout.addStretch(1)
        scroll.setWidget(page)
        return scroll

    def _info_panel(self) -> None:
        """*+ Lisätieto*: one panel, shown inside the card it adds to."""
        self.info_panel = QFrame()
        self.info_panel.setFrameShape(QFrame.Shape.StyledPanel)
        add = QVBoxLayout(self.info_panel)
        add.setContentsMargins(6, 4, 6, 4)
        add.addWidget(
            _wrapped(
                "<i>Lisätieto (RY_Kaavamaarayksen_Lisatiedonlaji); arvo, jos lisätiedolla on sellainen.</i>"
            )
        )
        self.info_search = _search_combo("hae nimellä, esim. osuus")
        self.info_search.currentIndexChanged.connect(self._info_selected)
        add.addWidget(self.info_search)
        self.info_desc = _wrapped()
        add.addWidget(self.info_desc)
        self.value_label = _wrapped()
        add.addWidget(self.value_label)
        self.value_row = QWidget()
        value = QVBoxLayout(self.value_row)
        value.setContentsMargins(0, 0, 0, 0)
        self.value_search = _search_combo("hae nimellä, esim. asumisen")
        self.value_search.currentIndexChanged.connect(self._value_selected)
        value.addWidget(self.value_search)
        self.value_desc = _wrapped()
        value.addWidget(self.value_desc)
        add.addWidget(self.value_row)
        self.number_row = QWidget()
        number = QHBoxLayout(self.number_row)
        number.setContentsMargins(0, 0, 0, 0)
        self.number_value = QSpinBox()
        self.number_value.setRange(1, 2_147_483_647)
        self.number_value.setGroupSeparatorShown(True)
        number.addWidget(self.number_value, 1)
        self.number_unit = QLabel()
        number.addWidget(self.number_unit)
        add.addWidget(self.number_row)
        self.range_row = QWidget()
        span = QHBoxLayout(self.range_row)
        span.setContentsMargins(0, 0, 0, 0)
        self.range_min, self.range_max = QSpinBox(), QSpinBox()
        for box in (self.range_min, self.range_max):
            box.setRange(-999, 9999)
            box.setValue(1)
        span.addWidget(self.range_min, 1)
        span.addWidget(QLabel("–"))
        span.addWidget(self.range_max, 1)
        self.range_unit = QLabel()
        span.addWidget(self.range_unit)
        add.addWidget(self.range_row)
        # a period; optional for a temporary regulation (ADR-0021): the dates only when ticked
        self.period_given = _CheckRow("Anna aikaväli")
        self.period_given.setToolTip(
            "Aikaväli on valinnainen: Ryhti hyväksyy väliaikaisen määräyksen ilman sitä, ja Arho-kirjastoon "
            "se ei siirry. Koodisto ohjaa antamaan aikavälin, joten ilman sitä avustaja näyttää Ryhdin ja "
            "koodiston ristiriidan (ei estä vientiä)."
        )
        self.period_given.box.toggled.connect(self._period_toggled)
        add.addWidget(self.period_given)
        self.period_row = QWidget()
        period = QFormLayout(self.period_row)
        period.setContentsMargins(0, 0, 0, 0)
        self.period_begin = QDateEdit(QDate.currentDate())
        self.period_end = QDateEdit(QDate.currentDate().addYears(3))
        for box in (self.period_begin, self.period_end):
            box.setCalendarPopup(True)
            box.setDisplayFormat("d.M.yyyy")
        period.addRow("Alkaa", self.period_begin)
        period.addRow("Päättyy", self.period_end)
        add.addWidget(self.period_row)
        row = QHBoxLayout()
        self.add_info_button = QPushButton("Lisää")
        self.add_info_button.clicked.connect(self.add_info)
        row.addWidget(self.add_info_button)
        close = QPushButton("Sulje")
        close.clicked.connect(self.close_info_panel)
        row.addWidget(close)
        add.addLayout(row)
        for widget in (
            self.value_row,
            self.number_row,
            self.range_row,
            self.period_given,
            self.period_row,
            self.value_label,
        ):
            widget.setVisible(False)
        self.info_panel.setParent(self.edit_page)
        self.info_panel.hide()
        self._info_target: int | None = None
        self._info_choices: dict[str, editor.InfoChoice] = {}
        self._infos_key: tuple | None = None
        self._values_key: tuple[str, str] | None = None

    # -- the draft and the view

    def current_draft(self):
        unit = self.selected_unit()
        if unit is None or self.session.project is None or unit.proposal is None:
            return None
        draft = self.session.drafts.get(unit.id)
        if draft is None:
            try:
                draft = editor.start(self.session.project, unit)
            except editor.EditError:
                return None
            self.session.drafts[unit.id] = draft
        return draft

    def _show_edits(self, unit) -> None:
        if unit is None or self.session.project is None:
            view = editor.FormView(False, "Muunna ensin määräys ja valitse yksikkö listalta.")
        else:
            view = editor.view(self.session.kb, self.session.project, unit, self.current_draft())
        self.form = view
        self.edit_message.setText(_e(view.message))
        self.edit_state_label.setText(f"<b>{_e(view.state)}</b>" if view.state else "")
        self.edit_state_label.setVisible(bool(view.state))
        self.stale_button.setVisible(view.stale)
        for widget in (self.group_box, self.cards_title, self.cards_box, self.reg_box, self.suggest_box):
            widget.setVisible(view.available)
        for widget in (self.diff_label, self.check_label, self.group_msgs, self.recs_label):
            widget.setVisible(view.available)
        for widget in (self.restore_button, self.cancel_edit_button, self.save_edit_button, self.edit_basis):
            widget.setVisible(view.available)
        if not view.available:
            self._clear_cards()
            self._mark_edit_tab(False)
            return
        for box, text in ((self.group_title, view.title), (self.group_code, view.letter_code)):
            box.blockSignals(True)
            box.setText(text)
            box.setCursorPosition(0)
            box.blockSignals(False)
        self.group_type.blockSignals(True)
        self.group_type.setCurrentIndex(self.group_type.findData(view.group_type))  # -1: not chosen
        self.group_type.blockSignals(False)
        in_plan = self.session.is_plan()
        self.group_code_scope.setVisible(in_plan)
        label = self.group_box.layout().labelForField(self.group_code_scope)
        if label is not None:
            label.setVisible(in_plan)
        own = in_plan and plan.own_letter_code(self.session.project, unit)
        self.group_code_scope.setCurrentIndex(
            self.group_code_scope.findData(THIS_GROUP if own else ALL_GROUPS)
        )
        self.group_source.setText(f"<dim>{_e(view.source)}</dim>")
        self._fill_cards(view)
        self.recs_label.setText(
            "<b>Suositukset</b> (lähteen mukaiset, lukittu):<br>"
            + "<br>".join(f"”{_e(r)}”" for r in view.recommendations)
            if view.recommendations
            else ""
        )
        self.recs_label.setVisible(bool(view.recommendations))
        self._fill_regs(self.session.project.meta.plan_level, view.needs_main_use, view.group_type)
        self.check_label.setText(f"<b>{_e(view.summary)}</b>")
        self.group_msgs.setText("<br>".join(_e(m) for m in view.group_messages))
        self.group_msgs.setVisible(bool(view.group_messages))
        self._fill_suggestions(view)
        diff = "<br>".join(_e(line) for line in view.diff) if view.diff else "ei eroa"
        self.diff_label.setText(f"<b>Ero ehdotukseen:</b> {diff}")
        draft = self.current_draft()
        if draft is not None and self.edit_basis.text() != draft.basis:
            self.edit_basis.setText(draft.basis)
        self.save_edit_button.setEnabled(view.dirty)
        self.cancel_edit_button.setEnabled(view.dirty)
        self.restore_button.setEnabled(view.has_version)
        self.save_edit_button.setText("Tallenna muutokset" + (" *" if view.dirty else ""))
        self._mark_edit_tab(view.dirty)

    def _mark_edit_tab(self, dirty: bool) -> None:
        self.detail_tabs.setTabText(self.edit_tab, workflow.edit_tab_text(dirty))

    def _clear_cards(self) -> None:
        self.info_panel.hide()
        self.info_panel.setParent(self.edit_page)
        while self.cards_layout.count():
            widget = self.cards_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                # not setParent(None): the sender of the click may be a child (deleted later)
                widget.deleteLater()
        self.card_widgets = []

    def _fill_cards(self, view) -> None:
        self._clear_cards()
        level = self.session.project.meta.plan_level
        verbal_classes = editor.verbal_class_choices(self.session.kb)
        verbal_types = editor.verbal_type_choices(self.session.kb, level)
        for card in view.cards:
            widget = _RegulationCard(self, card, verbal_classes, verbal_types)
            self.cards_layout.addWidget(widget)
            self.card_widgets.append(widget)
        if self._info_target is not None and self._info_target < len(self.card_widgets):
            self.card_widgets[self._info_target].layout().addWidget(self.info_panel)
            self.info_panel.show()
        else:
            self._info_target = None

    def _fill_suggestions(self, view) -> None:
        while self.suggest_layout.count():
            widget = self.suggest_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                # not setParent(None): the sender of the click may be a child (deleted later)
                widget.deleteLater()
        self.suggestion_buttons: dict[str, tuple[QPushButton | None, QPushButton | None]] = {}
        states = {"otettu": "✔ otettu käyttöön", "hylatty": "hylätty", "tehty": "✔ jo ryhmässä"}
        for row in view.suggestions:
            box = QWidget()
            line = QVBoxLayout(box)
            line.setContentsMargins(0, 2, 0, 2)
            state = states.get(row.state, "")
            line.addWidget(_wrapped(f"• {_e(row.text)}" + (f" <i>({_e(state)})</i>" if state else "")))
            take = drop = None
            if row.actionable:
                buttons = QHBoxLayout()
                take = QPushButton("Ota käyttöön")
                take.clicked.connect(lambda _=False, i=row.id: self.take_suggestion(i))
                drop = QPushButton("Hylkää")
                drop.clicked.connect(lambda _=False, i=row.id: self.dismiss_suggestion(i))
                buttons.addWidget(take)
                buttons.addWidget(drop)
                line.addLayout(buttons)
            self.suggestion_buttons[row.id] = (take, drop)
            self.suggest_layout.addWidget(box)
        if not view.suggestions:
            self.suggest_layout.addWidget(_wrapped("<dim>Ei ehdotuksia.</dim>"))

    # -- changes (each one checked at once)

    def _edit(self, change) -> bool:
        draft = self.current_draft()
        if draft is None:
            return False
        try:
            change(draft)
        except editor.EditError as error:
            self.session.notify(str(error), warning=True)
            return False
        self._show_edits(self.selected_unit())
        return True

    def _title_edited(self) -> None:
        if self.form.available and self.group_title.text() != self.form.title:
            self._edit(lambda d: editor.set_title(d, self.group_title.text()))

    def _code_edited(self) -> None:
        if self.form.available and self.group_code.text() != self.form.letter_code:
            self._edit(lambda d: editor.set_letter_code(d, self.group_code.text()))

    def _type_changed(self, *_args) -> None:
        chosen = self.group_type.currentData()
        if self.form.available and chosen and chosen != self.form.group_type:
            self._edit(lambda d: editor.set_group_type(self.session.kb, d, self.group_type.currentData()))
            if self.form.needs_main_use:  # the search of the main uses opens at once (ADR-0032 P-d)
                self.reg_search.bring_into_view()
                self.reg_search.field.setFocus()

    def remove_regulation_card(self, index: int) -> None:
        self._info_target = None
        self._edit(lambda d: editor.remove_regulation(self.session.kb, d, index))

    def remove_info_row(self, index: int, info_index: int) -> None:
        self._edit(lambda d: editor.remove_info(d, index, info_index))

    def set_card_value(self, index: int, number, number_max=None) -> None:
        self._edit(lambda d: editor.set_value(self.session.kb, d, index, number, number_max))

    def add_verbal_class(self, index: int, code) -> bool:
        return self._edit(lambda d: editor.add_verbal_class(self.session.kb, d, index, code))

    def remove_verbal_class(self, index: int, number: int) -> None:
        self._edit(lambda d: editor.remove_verbal_class(d, index, number))

    def set_verbal_type(self, index: int, code) -> None:
        if code and code != self.form.cards[index].code:
            self._edit(
                lambda d: editor.set_verbal_type(
                    self.session.kb, self.session.project.meta.plan_level, d, index, code
                )
            )

    def open_info_panel(self, index: int) -> None:
        """*+ Lisätieto* on a card: the panel opens inside it."""
        self._info_target = index
        draft = self.current_draft()
        if draft is None:
            return
        self._fill_infos(self.session.project.meta.plan_level, draft.proposal.regulations[index], index)
        self._show_edits(self.selected_unit())

    def close_info_panel(self) -> None:
        self._info_target = None
        self._show_edits(self.selected_unit())

    def _fill_regs(self, plan_level: str, main_uses: bool = False, group_type: str = "") -> None:
        """The codes to add, grouped by header-level codes as in Arho's search tree; the same
        search as on the K5 card (H1), also quantities and restrictions. ``main_uses``: an area
        reservation lacks its main use, so only the codes that can be one are shown."""
        if self._regs_level == (plan_level, main_uses, group_type):
            return
        self._reg_choices = {
            c.value: c
            for c in editor.regulation_choices(self.session.kb, plan_level)
            if c.reservation or not main_uses
        }
        self.reg_box.setTitle("Valitse pääkäyttötarkoitus" if main_uses else "Lisää kaavamääräys")
        self.reg_search.set_source(
            self.session.kb, plan_level, self._reg_choices.values(), group_type=group_type
        )
        self._regs_level = (plan_level, main_uses, group_type)

    def add_regulation(self) -> None:
        code = self.reg_search.value()
        if not code:
            self.session.notify("Valitse kaavamääräyslaji listasta.", warning=True)
            return
        if self._edit(
            lambda d: editor.add_regulation(self.session.kb, self.session.project.meta.plan_level, d, code)
        ):
            self.reg_search.reset()

    def _fill_infos(self, plan_level: str, regulation, index: int) -> None:
        key = (plan_level, regulation.type.uri, index)
        if self._infos_key == key:
            return
        self.info_search.blockSignals(True)
        self.info_search.clear()
        choices = editor.card_info_choices(self.session.kb, plan_level, regulation)
        self._info_choices = {c.value: c for c in choices}
        for choice in choices:
            self.info_search.addItem(choice.label, choice.value)
            self.info_search.setItemData(
                self.info_search.count() - 1, choice.description, Qt.ItemDataRole.ToolTipRole
            )
        self.info_search.setCurrentIndex(-1)
        self.info_search.setEditText("")
        self.info_search.blockSignals(False)
        self._infos_key = key
        self._info_selected()

    def selected_info(self) -> editor.InfoChoice | None:
        index = _typed_index(self.info_search)
        return self._info_choices.get(self.info_search.itemData(index)) if index >= 0 else None

    def _info_selected(self, *_args) -> None:
        choice = self.selected_info() if self.info_search.currentIndex() >= 0 else None
        self.info_desc.setText(f"<dim>{_e(_short(choice.description))}</dim>" if choice else "")
        self.info_desc.setToolTip(choice.description if choice else "")
        self.info_search.lineEdit().setCursorPosition(0)  # the name, not the end of a long label
        kind = choice.value_input if choice else None
        optional = bool(choice and choice.value_optional)
        self.value_label.setVisible(bool(kind))
        self.value_row.setVisible(kind == "koodi")
        self.number_row.setVisible(kind == "luku")
        self.range_row.setVisible(kind == "arvovali")
        self.period_row.setVisible(kind == "aikavali")
        self.period_given.setVisible(kind == "aikavali" and optional)
        self.period_given.box.setChecked(False)  # an optional period is given only when ticked
        self._period_toggled()
        if not kind:
            return
        hint = f" – {choice.value_hint}" if choice.value_hint else ""
        if kind == "koodi":
            self.value_label.setText(f"<i>Arvo ({_e(choice.value_kind)}) kansallisesta koodistosta:</i>")
        else:
            what = editor.INPUT_TEXT[kind] + (" (valinnainen)" if optional else "")
            self.value_label.setText(f"<i>Arvo: {_e(what)}{_e(hint)}</i>")
            self.number_unit.setText(choice.unit or "")
            self.range_unit.setText(choice.unit or "")
            return
        key = (self.session.project.meta.plan_level if self.session.project else "", choice.value)
        if self._values_key != key:
            self.value_search.blockSignals(True)
            self.value_search.clear()
            for value in editor.value_choices(self.session.kb, key[0], choice.value):
                self.value_search.addItem(value.label, value.value)
                self.value_search.setItemData(
                    self.value_search.count() - 1, value.description, Qt.ItemDataRole.ToolTipRole
                )
            self.value_search.setCurrentIndex(-1)
            self.value_search.setEditText("")
            self.value_search.blockSignals(False)
            self._values_key = key
        self._value_selected()

    def _period_toggled(self, *_args) -> None:
        """The dates are entered always when the period is required, when optional only when ticked."""
        choice = self.selected_info() if self.info_search.currentIndex() >= 0 else None
        required = not (choice and choice.value_optional)
        self.period_row.setEnabled(required or self.period_given.box.isChecked())

    def _value_selected(self, *_args) -> None:
        index = self.value_search.currentIndex()
        text = self.value_search.itemData(index, Qt.ItemDataRole.ToolTipRole) if index >= 0 else ""
        self.value_desc.setText(f"<dim>{_e(_short(text or ''))}</dim>")
        self.value_desc.setToolTip(text or "")
        self.value_search.lineEdit().setCursorPosition(0)

    def add_info(self) -> None:
        choice, target = self.selected_info(), self._info_target
        if target is None:
            return
        if choice is None:
            self.session.notify("Valitse lisätiedon laji listasta.", warning=True)
            return
        values: dict = {}
        if choice.value_input == "koodi":
            index = _typed_index(self.value_search)
            values["value"] = self.value_search.itemData(index) if index >= 0 else None
        elif choice.value_input == "luku":
            values["number"] = self.number_value.value()
        elif choice.value_input == "arvovali":
            values.update(number=self.range_min.value(), number_max=self.range_max.value())
        elif choice.value_input == "aikavali" and (
            not choice.value_optional or self.period_given.box.isChecked()
        ):
            values.update(
                begin=self.period_begin.date().toString("yyyy-MM-dd"),
                end=self.period_end.date().toString("yyyy-MM-dd"),
            )
        level = self.session.project.meta.plan_level
        if self._edit(lambda d: editor.add_info(self.session.kb, level, d, target, choice.value, **values)):
            self.info_search.setCurrentIndex(-1)
            self.info_search.setEditText("")
            self._info_selected()

    def take_suggestion(self, suggestion_id: str) -> None:
        unit = self.selected_unit()
        self._edit(lambda d: editor.take_suggestion(self.session.kb, unit, d, suggestion_id))

    def dismiss_suggestion(self, suggestion_id: str) -> None:
        unit = self.selected_unit()
        self._edit(lambda d: editor.dismiss_suggestion(unit, d, suggestion_id))

    # -- saving

    def save_edits(self) -> None:
        unit, draft = self.selected_unit(), self.current_draft()
        if unit is None or draft is None:
            return
        draft.basis = self.edit_basis.text().strip()
        only = self.group_code_scope.currentData() == THIS_GROUP  # read before the form is shown again
        try:
            editor.save(self.session.kb, self.session.project, unit, draft)
        except editor.EditError as error:
            self.session.notify(str(error), warning=True)
            return
        self.session.drafts.pop(unit.id, None)
        self.edit_basis.clear()
        self.session.changed()
        self._after_version(unit, "Käyttäjän versio tallennettu: tulos näkyy ehdotuksessa.")
        # In a plan the letter code is of every group of the title or of this group (ADR-0030 K-6 a).
        if not self.session.is_plan():
            return
        if plan.record_group_letter_code(self.session.project, self.session.plan_settings(), unit, only):
            self._letter_code_saved(unit.heading, unit.proposal.letter_code or "")
            return
        self._show_edits(unit)  # the scope as saved
        if only:
            self.session.status.setText(
                f"Kirjaintunnus {unit.proposal.letter_code or '(ei tunnusta)'} tallennettu vain tälle ryhmälle."
            )

    def cancel_edits(self) -> None:
        unit = self.selected_unit()
        if unit is not None:
            self.session.drafts.pop(unit.id, None)
            self._info_target = None
            self.edit_basis.clear()
            self._show_edits(unit)

    def confirm_restore(self) -> bool:
        answer = QMessageBox.question(
            self,
            "Palauta avustajan ehdotus",
            "Käyttäjän versio poistetaan, ja avustajan ehdotus on taas ryhmän tulos. Jatketaanko?",
        )
        return answer == QMessageBox.StandardButton.Yes

    def restore_proposal(self) -> None:
        unit = self.selected_unit()
        if unit is None or not self.confirm_restore():
            return
        editor.restore(self.session.project, unit)
        self.session.drafts.pop(unit.id, None)
        self.session.changed()
        self._after_version(unit, "Avustajan ehdotus palautettu.")

    def use_stale_version(self) -> None:
        unit = self.selected_unit()
        if unit is None:
            return
        try:
            self.session.drafts[unit.id] = editor.start_from_stale(
                self.session.kb, self.session.project, unit
            )
        except editor.EditError as error:
            self.session.notify(str(error), warning=True)
            return
        self._show_edits(unit)

    def _after_version(self, unit, note: str) -> None:
        self._info_target = None
        self._fill_units()
        self._unit_selected()
        self._update_counts()
        self.session.status.setText(note)

    def ask_model(self) -> None:
        """*Pyydä kielimallin ehdotus* for the selected group (the model of the Asetukset window)."""
        unit = self.selected_unit()
        provider = self.session.provider()
        if unit is None or self.session.project is None:
            return
        if provider == "ei":
            self.session.notify(
                "Kielimalli on käytössä vain paneelissa Tekstimuunnos."
                if self.session.is_plan()
                else "Valitse kielimalli (Claude tai Mistral) ikkunassa Asetukset…, välilehti Kielimalli.",
                warning=True,
            )
            return
        if editor.dirty(self.session.project, unit, self.session.drafts.get(unit.id)):
            self.session.notify(
                "Tallenna tai peru muutokset ensin: kielimalli saa tallennetun version.", warning=True
            )
            return
        self.session.run_model(self.session.project, provider, only=[unit.id])

    def _fill_units(self) -> None:
        current = (
            self.units.currentItem().data(Qt.ItemDataRole.UserRole) if self.units.currentItem() else None
        )
        self.units.clear()
        if self.session.project is None:
            self._show_unit_count()
            return
        wanted = self.filter.currentData()
        select = None
        self._severities = plan.group_severities(self.session.kb, self.session.project)
        for unit in self.session.project.units:
            severity = self._severities.get(unit.id, "")
            status = workflow.unit_status(unit, severity)
            asks = unit.proposal is not None and bool(unit.proposal.open_questions())
            if wanted == "kysymys" and not asks:  # also a group with an error
                continue
            if wanted == "ongelma" and status not in ("virhe", "varoitus"):
                continue
            if wanted == "valmis" and status != "valmis":
                continue
            item = QListWidgetItem(workflow.unit_label(unit, severity))
            item.setData(Qt.ItemDataRole.UserRole, unit.id)
            item.setToolTip(workflow.STATUS_TEXT[status])
            self.units.addItem(item)
            if select is None or unit.id == current:
                select = item
        self._show_unit_count()
        if select is not None:
            self.units.setCurrentItem(select)
        else:
            self.detail.clear()
            self._show_letter_code(None)
            self._show_questions(None)
            self._show_edits(None)
            self.shown.emit()

    def _show_unit_count(self) -> None:
        project = self.session.project
        title = workflow.list_heading(self.units.count(), len(project.units) if project is not None else 0)
        self.units_box.set_title(lambda _fits: title)

    def selected_unit(self):
        item = self.units.currentItem()
        if item is None or self.session.project is None:
            return None
        return self.session.project.unit(item.data(Qt.ItemDataRole.UserRole))

    def _unit_selected(self, *_args) -> None:
        unit = self.selected_unit()
        if unit is None:
            return
        self.detail.setHtml(
            workflow.detail_html(
                self.session.kb,
                unit,
                self.session.glossary,
                self._severities.get(unit.id, ""),
                plan.backgrounds(self.session.project, unit.id),
            )
        )
        self._show_letter_code(unit)
        self._show_questions(unit)
        self._show_edits(unit)
        self.shown.emit()

    def _fix_link(self, url) -> None:
        """*Korjaa →* of an error: the question, or the place on the tab Muokkaa (ADR-0035)."""
        target = workflow.FixTarget.parse(url.toString())
        if target is not None:
            self._go_to(target)

    def open_group(self, unit_id: str, target: workflow.FixTarget) -> None:
        """A group from the results of the whole plan: also when the list's filter hides it."""
        self.select_unit(unit_id)
        unit = self.selected_unit()
        if unit is None or unit.id != unit_id:
            self.filter.setCurrentIndex(0)
            self.select_unit(unit_id)
        self._go_to(target)

    def _go_to(self, target: workflow.FixTarget) -> None:
        unit = self.selected_unit()
        if unit is None:
            return
        if target.kind == "kysymys":
            index = next(
                (n for n in range(self.question.count()) if self._kind_of(unit, n) == target.question), -1
            )
            if index >= 0:
                self.question.setCurrentIndex(index)
                self._question_selected()  # from the top also when it was selected
                box = self.verbal_picker if self.view.verbal_choice else self.code_search
                box.field.setFocus()
                QTimer.singleShot(0, lambda: self._show_field(box))
            return
        if target.kind == "tunnus":
            self.edit_selected_letter_code()
            return
        self.detail_tabs.setCurrentIndex(self.edit_tab)
        if target.kind == "tyyppi":
            self.edit_area.ensureWidgetVisible(self.group_type)
            self.group_type.setFocus()
        elif target.kind == "maarays" and target.index < len(self.card_widgets):
            card = self.card_widgets[target.index]
            field = card.value_boxes[0] if card.value_boxes else card.verbal_search
            # The new page is laid out first; the cards may be made again before that.
            QTimer.singleShot(0, lambda: self._show_card(target.index))
            if field is not None:
                field.setFocus()

    def _show_field(self, box) -> None:
        """The search box, and on a low panel at least its field, is in view on the card."""
        if not box.isVisible():  # a question without a search
            return
        self.questions_area.ensureWidgetVisible(box, 0, 8)
        self.questions_area.ensureWidgetVisible(box.field, 0, 8)

    def _show_card(self, index: int) -> None:
        if index < len(self.card_widgets):
            self.edit_area.ensureWidgetVisible(self.card_widgets[index], 0, 20)

    def _kind_of(self, unit, row: int) -> str:
        qid = self.question.itemData(row)
        return next((q.kind for q in unit.proposal.questions if q.id == qid), "")

    def _question_view(self, unit, q) -> workflow.QuestionView:
        return workflow.question_view(
            self.session.kb,
            self.session.project,
            unit,
            q,
            decisions=self.session.decisions,
            options=self.session.policy_opts,
            g=self.session.glossary,
        )

    def _show_questions(self, unit) -> None:
        self.question.blockSignals(True)
        self.question.clear()
        questions = [] if unit is None or unit.proposal is None else unit.proposal.questions
        ordered = workflow.ordered_questions(questions)
        self.detail_box.set_title(lambda fits: workflow.fitted_heading(unit, fits))
        self.detail_box.setToolTip(workflow.fitted_heading(unit))
        for q in ordered:
            view = self._question_view(unit, q)
            self.question.addItem(f"{view.title} – {view.status}", q.id)
            self.question.setItemData(self.question.count() - 1, view.tooltip, Qt.ItemDataRole.ToolTipRole)
        self.question.blockSignals(False)
        if not ordered:
            self.view = None
            self.question_text.setText("Ei tulkintakysymyksiä." if unit is not None else "")
            self.resolution.setText("")
            self.policy_switch_row.setVisible(False)
            self.remove_answer.setEnabled(False)
            self._set_options(None, None)
            self.questions_area.verticalScrollBar().setValue(0)
            return
        self.question.setCurrentIndex(0)
        self._question_selected()

    def current_question(self):
        unit = self.selected_unit()
        qid = self.question.currentData()
        if unit is None or qid is None:
            return unit, None
        return unit, next((q for q in unit.proposal.questions if q.id == qid), None)

    def _question_selected(self, *_args) -> None:
        """The card: the question, who resolved it and how the answer can be changed (P1-06)."""
        self.questions_area.verticalScrollBar().setValue(0)
        unit, q = self.current_question()
        if q is None:
            self.view = None
            self._set_options(None, None)
            return
        view = self._question_view(unit, q)
        self.view = view
        self.question.setToolTip(view.tooltip)
        self.question_text.setText(
            f"<b>{_e(view.title)}</b>" + (f"<br>{_e(view.basis)}" if view.basis else "")
        )
        text = f"<b>{_e(workflow.RESOLVER_TEXT[view.resolver])}</b> – {_e(view.explanation)}"
        if view.how_to_change:
            text += f"<br><i>Muuttaminen:</i> {_e(view.how_to_change)}"
        if view.pending:
            text += f"<br>⏳ {_e(view.pending)}"
        self.resolution.setText(text)
        self.policy_switch_row.setVisible(view.policy_switchable)
        if view.policy_switchable:
            self.policy_switch.clear()
            for value, label in view.policy_choices:
                self.policy_switch.addItem(_capital(label), value)
            self.policy_switch.setCurrentIndex(max(0, self.policy_switch.findData(view.policy_value)))
        self.remove_answer.setEnabled(view.own_decision)
        self._set_options(unit, q, editable=view.editable)

    def _fill_codes(
        self, plan_level: str, heading: str | None, main_uses: bool = False, group_type: str = ""
    ) -> None:
        """The K5 search: the plan level's codes, suggestions for the group heading (H1).
        ``main_uses``: only the codes that can be a main use (ADR-0032)."""
        key = (plan_level, heading, main_uses, group_type)
        if self._codes_key == key:
            return
        self._code_choices = {
            c.value: c
            for c in workflow.code_choices(self.session.kb, plan_level)
            if c.reservation or not main_uses
        }
        self.code_search.set_source(
            self.session.kb, plan_level, self._code_choices.values(), heading, group_type
        )
        self._codes_key = key

    def _show_code_search(self, option: str | None) -> None:
        """The search of *Valitsen kaavamääräyslajin itse*, and for a sub-area the uses it is
        targeted at (optional)."""
        targeted = self.view is not None and option in self.view.target_choices
        self.target_picker.setVisible(targeted)
        if targeted:
            plan_level = self.session.project.meta.plan_level
            uses = [c for c in workflow.code_choices(self.session.kb, plan_level) if c.reservation]
            ticked = workflow.first_targets(self.view, option)
            self.target_picker.set_choices(self.session.kb, plan_level, uses, ticked)
            self.target_picker.box.setCollapsed(option == workflow.OWN_CODE and not ticked)
        searched = option == workflow.OWN_CODE and self.view is not None
        self.code_row.setVisible(searched)
        if not searched:
            return
        unit, _q = self.current_question()
        self.code_help.setText(
            "<i>Kaavamääräyslaji kansallisesta koodistosta (RY_Kaavamaarayslaji). Ehdotukset otsikon "
            "perusteella ovat ylimpänä; hae nimellä, synonyymillä tai kirjaintunnuksella.</i>"
        )
        self._fill_codes(
            self.session.project.meta.plan_level,
            html_text.one_line(unit.heading_raw) or unit.heading,
            self.view.main_use_only,
            editor.saved_type(self.session.project, unit),
        )
        chosen = self.view.chosen_code
        self.code_search.select(chosen if chosen in self._code_choices else None)

    def _set_options(self, unit, q, editable: bool = True) -> None:
        """The radio buttons of the card (core: workflow.card_choices); the last one of K5,
        *Valitsen kaavamääräyslajin itse*, shows the code search."""
        while self.options_box.count():
            widget = self.options_box.takeAt(0).widget()
            if widget is not None:  # hidden and detached at once, not only when the event loop runs
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if self.option_group is not None:
            self.option_group.deleteLater()
        self.option_group = QButtonGroup(self)
        enabled = bool(q is not None and editable and self.view is not None)
        for widget in (self.save_answer, self.scope, self.basis):
            widget.setEnabled(enabled)
        self.code_row.setVisible(False)
        self.verbal_picker.setVisible(False)
        self.target_picker.setVisible(False)
        self._select_scope(unit, q)
        if q is None or self.view is None:
            return
        self.target_picker.setEnabled(editable)
        if self.view.verbal_choice:
            self.verbal_picker.set_choices(
                editor.verbal_class_choices(self.session.kb), self.view.chosen_verbal
            )
            self.verbal_picker.setEnabled(editable)
            self.verbal_picker.setVisible(True)
        for choice in workflow.card_choices(unit, q, self.view, self.session.decisions):
            row = _OptionRow(choice.label)
            row.button.setProperty("option_id", choice.id)
            row.button.setChecked(choice.checked)
            row.setEnabled(editable)
            self.option_group.addButton(row.button)
            self.options_box.addWidget(row)
            row.button.toggled.connect(
                lambda on, option=choice.id: self._show_code_search(option) if on else None
            )
            if choice.checked:
                self._show_code_search(choice.id)

    def _select_scope(self, unit, q) -> None:
        """All similar groups, unless the saved answer says otherwise (ADR-0032 K-3 a)."""
        own = workflow.find_decision(self.session.decisions, unit, q.kind) if q is not None else None
        self._scope_units = (
            workflow.decision_units(self.session.kb, self.session.project, unit, q, self.session.decisions)
            if q is not None
            else []
        )
        self.scope.setCurrentIndex(self.scope.findData(own.scope if own is not None else "projekti"))
        self._show_scope()

    def _show_scope(self, *_args) -> None:
        units = self._scope_units
        self.scope_info.setText(
            f"<dim>{_e(workflow.scope_text(units, self.scope.currentData()))}</dim>" if units else ""
        )
        self.scope_info.setToolTip(
            "\n".join(u.heading or u.id for u in units) if self.scope.currentData() == "projekti" else ""
        )

    def chosen_option(self) -> str | None:
        button = self.option_group.checkedButton() if self.option_group is not None else None
        return button.property("option_id") if button is not None else None

    def chosen_code(self) -> str | None:
        return self.code_search.value() if self.chosen_option() == workflow.OWN_CODE else None

    def chosen_targets(self) -> list[str] | None:
        """The ticked uses; None when the chosen option cannot be targeted."""
        asked = self.view is not None and self.chosen_option() in self.view.target_choices
        return self.target_picker.values() if asked else None

    def save_decision(self) -> None:
        """*Tallenna ratkaisu*: the chosen option or own code to the decision log; then the
        conversion is run again at once, except with a paid language model (H2)."""
        unit, q = self.current_question()
        try:
            decision = workflow.choice_decision(
                unit,
                q,
                self.chosen_option(),
                code=self.chosen_code(),
                targets=self.chosen_targets(),
                default_targets=self.view.default_targets if self.view is not None else (),
                verbal_types=self.verbal_picker.values(),
                scope=self.scope.currentData(),
                basis=self.basis.text().strip(),
            )
        except workflow.InputError as error:
            self.session.notify(str(error), warning=True)
            return
        self.session.decisions = workflow.add_decision(self.session.decisions, decision)
        self.session.changed()
        self.basis.clear()
        self.shown.emit()
        if workflow.rerun_after_decision(self.session.run_settings()):
            self._saved = (unit, q, decision, time.perf_counter())
            self.session.rerun()
            if self._saved is not None and not self.session.tasks:  # the re-run could not start
                self._saved = None
                self._update_counts("Aja uudelleen, jotta ratkaisu vaikuttaa rakenteeseen.")
                self._question_selected()
            return
        self._update_counts()
        self.session.status.setText(workflow.saved_status(self.session.kb, unit, q, decision, rerun=False))
        self.highlight_rerun(True)
        self._question_selected()
        self.select_next_question(decision)

    def after_rerun(self, task) -> None:
        """After the re-run started by *Tallenna ratkaisu*: the plain status and the next open
        question in the Ehdotus tab."""
        saved, self._saved = self._saved, None
        if saved is None or task.error is not None or self.session.project is None:
            return
        unit, q, decision, started = saved
        self.session.show_review()
        self.select_next_question(decision)
        self.session.status.setText(
            workflow.saved_status(
                self.session.kb,
                unit,
                q,
                decision,
                rerun=True,
                project=self.session.project,
                seconds=time.perf_counter() - started,
            )
        )

    def select_next_question(self, decision) -> None:
        target = workflow.next_open_question(self.session.project, self.session.decisions, decision)
        if target is None:
            return
        unit_id, question_id = target
        row = next(
            (
                n
                for n in range(self.units.count())
                if self.units.item(n).data(Qt.ItemDataRole.UserRole) == unit_id
            ),
            None,
        )
        if row is None:  # hidden by the list filter
            return
        if self.units.currentRow() != row:
            self.units.setCurrentRow(row)
        index = self.question.findData(question_id)
        if index >= 0:
            self.question.setCurrentIndex(index)

    def highlight_rerun(self, on: bool) -> None:
        """*Aja uudelleen ratkaisuin* stands out while saved answers wait for it (paid model)."""
        self.rerun.setProperty("korostettu", on)
        self.rerun.setStyleSheet(
            "QPushButton { font-weight: bold; border: 2px solid #d08000; }" if on else ""
        )

    def remove_own_decision(self) -> None:
        unit, q = self.current_question()
        if q is None:
            return
        self.session.decisions = workflow.remove_decision(self.session.decisions, unit, q.kind)
        self.session.changed()
        self._update_counts("Aja uudelleen, jotta kysymys palaa avoimeksi.")
        self._question_selected()
        self.shown.emit()

    def switch_policy(self) -> None:
        """Change the policy of the shown question for this conversion and re-run (ADR-0008)."""
        view = self.view
        if view is None or not view.policy_switchable:
            return
        value = self.policy_switch.currentData()
        try:
            workflow.set_policy(self.session.policy_opts, self.session.overrides(), view.policy_id, value)
        except workflow.InputError as error:
            self.session.notify(str(error), warning=True)
            return
        self.session.set_policy(view.policy_id, value)
        self.session.rerun()
