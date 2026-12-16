"""The dialogs of the theme table (ADR-0028 part T2, plan chapter 5): *+ Uusi teema…* and
*Tasot…* (the layers of a theme and their roles), *Kentät…* (the fields of a cell's layers) and
*Kansalliset* (the national planning themes). The logic is in ``core/plan.py``; a dialog only
collects the choices, and the page checks them (``plan.make_theme``) before it closes."""

from __future__ import annotations

import html
from collections.abc import Callable

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from kaavamaaraysavustaja.core import plan, themes

NONE = "(ei valittu)"


def _e(text) -> str:
    return html.escape(str(text if text is not None else ""))


def _label(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    return label


def _buttons(dialog: QDialog, ok: str) -> QDialogButtonBox:
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.button(QDialogButtonBox.StandardButton.Ok).setText(ok)
    buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Peruuta")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    return buttons


class ThemeDialog(QDialog):
    """*+ Uusi teema…* (``editing`` None) or *Tasot…*: the name and the layers of the project with
    a tick and a role. The role is recognized from the layer's name; an unrecognized one is
    *valitse*. ``check(name, chosen)`` raises ``plan.PlanError`` to keep the dialog open."""

    def __init__(
        self,
        choices: list[plan.LayerChoice],
        check: Callable[[str, list[tuple[plan.LayerInfo, str]]], None],
        parent=None,
        *,
        editing: str | None = None,
    ):
        super().__init__(parent)
        self.check = check
        self.choices = choices
        self.setWindowTitle("Uusi teema" if editing is None else f"Teeman {plan.theme_label(editing)} tasot")
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit(editing or "")
        self.name.setPlaceholderText("esim. Viherverkko")
        self.name.setToolTip(
            "Teeman nimi, esim. kartan nimi (Viherverkko). Yhden teeman yleismääräykset saavat otsikon teemasta."
        )
        form.addRow("Teeman nimi", self.name)
        layout.addLayout(form)
        layout.addWidget(
            _label(
                "<small>Rastita teeman tasot. Rooli tunnistetaan tason nimestä (kaavarajaus, aluevaraukset, "
                "täydentävät, viivat, pisteet); jos nimestä ei tunnisteta, valitse rooli. Teemalla voi olla "
                "yksi rajaustaso. Harmaa taso on jo toisella teemalla.</small>"
            )
        )
        self.table = QTableWidget(len(choices), 2)
        self.table.setHorizontalHeaderLabels(["Taso", "Rooli"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.combos: list[QComboBox] = []
        for n, choice in enumerate(choices):
            item = QTableWidgetItem(choice.info.name)
            flags = Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled
            tip = f"{choice.info.name}: {choice.info.geometry or 'tuntematon geometria'}, {choice.info.count} kohdetta."
            if choice.other_theme is not None:
                flags = Qt.ItemFlag.ItemIsUserCheckable  # not enabled
                tip += f" Taso on jo teemalla {plan.theme_label(choice.other_theme)}."
            item.setFlags(flags)
            item.setCheckState(Qt.CheckState.Checked if choice.checked else Qt.CheckState.Unchecked)
            item.setToolTip(tip)
            self.table.setItem(n, 0, item)
            combo = QComboBox()
            combo.addItem(plan.CHOOSE_ROLE, "")
            for role in choice.roles:
                combo.addItem(themes.ROLE_LABELS[role], role)
            combo.setCurrentIndex(max(0, combo.findData(choice.role)))
            combo.setEnabled(choice.other_theme is None and bool(choice.roles))
            combo.setToolTip(
                "Tunnistettu tason nimestä."
                if choice.guessed
                else "Rooli ei tunnistunut nimestä: valitse se."
            )
            self.combos.append(combo)
            self.table.setCellWidget(n, 1, combo)
        layout.addWidget(self.table, 1)
        self.error = _label("")
        self.error.setStyleSheet("color: #a00;")
        self.error.setVisible(False)
        layout.addWidget(self.error)
        layout.addWidget(_buttons(self, "Lisää teema" if editing is None else "Tallenna"))
        self.resize(520, 480)

    def chosen(self) -> list[tuple[plan.LayerInfo, str]]:
        out = []
        for n, choice in enumerate(self.choices):
            if self.table.item(n, 0).checkState() == Qt.CheckState.Checked and choice.other_theme is None:
                out.append((choice.info, self.combos[n].currentData() or ""))
        return out

    def theme_name(self) -> str:
        return self.name.text()

    def accept(self) -> None:
        try:
            self.check(self.theme_name(), self.chosen())
        except plan.PlanError as error:
            self.error.setText(_e(error))
            self.error.setVisible(True)
            return
        super().accept()


class FieldsDialog(QDialog):
    """*Kentät…* of a cell: the fields of its layers (``rows``: (layer key, attribute, label,
    fields, chosen)). An empty choice is *(ei valittu)*."""

    def __init__(
        self, title: str, help_text: str, rows: list[tuple[str, str, str, list[str], str | None]], parent=None
    ):
        super().__init__(parent)
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        layout.addWidget(_label(f"<small>{_e(help_text)}</small>"))
        form = QFormLayout()
        self.combos: list[tuple[str, str, QComboBox]] = []
        shown = None
        for key, attribute, label, fields, chosen in rows:
            if key != shown and len({r[0] for r in rows}) > 1:
                form.addRow(_label(f"<b>{_e(key)}</b>"))
            shown = key
            combo = QComboBox()
            combo.addItem(NONE, None)
            for name in fields:
                combo.addItem(name, name)
            combo.setCurrentIndex(max(0, combo.findData(chosen)) if chosen else 0)
            form.addRow(label, combo)
            self.combos.append((key, attribute, combo))
        layout.addLayout(form)
        layout.addWidget(_buttons(self, "Tallenna"))

    def values(self) -> dict[str, dict[str, str | None]]:
        out: dict[str, dict[str, str | None]] = {}
        for key, attribute, combo in self.combos:
            out.setdefault(key, {})[attribute] = combo.currentData()
        return out


class NationalDialog(QDialog):
    """*Kansalliset*: the national planning themes of a theme, zero or more (K-9)."""

    def __init__(self, theme: str, choices: list[tuple[str, str, str]], chosen: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Kansalliset kaavoitusteemat: {plan.theme_label(theme)}")
        layout = QVBoxLayout(self)
        layout.addWidget(
            _label(
                "<small>Valitse kansallisen koodiston kaavoitusteemat, joihin teeman kaavamääräykset kuuluvat. "
                "Ne viedään teeman kaavamääräyksille ja -suosituksille. Voit valita useita tai jättää "
                "valitsematta, jos teemaa ei tiedetä.</small>"
            )
        )
        self.list = QListWidget()
        for uri, label, description in choices:
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, uri)
            item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            item.setCheckState(Qt.CheckState.Checked if uri in chosen else Qt.CheckState.Unchecked)
            if description:
                item.setToolTip(description)
            self.list.addItem(item)
        layout.addWidget(self.list, 1)
        layout.addWidget(_buttons(self, "Tallenna"))
        self.resize(420, 520)

    def uris(self) -> list[str]:
        return [
            self.list.item(n).data(Qt.ItemDataRole.UserRole)
            for n in range(self.list.count())
            if self.list.item(n).checkState() == Qt.CheckState.Checked
        ]
