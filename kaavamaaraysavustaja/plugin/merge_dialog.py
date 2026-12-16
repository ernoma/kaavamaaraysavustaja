"""*Yhdistä teemaprojektit…* (ADR-0028 part T3, plan chapter 4.11): the theme projects to merge
(tiedosto, teemat, ryhmiä, kohteita, tallennettu) and what the checks found. The logic is in
``core/merge.py``; the dialog only collects the files and shows the check."""

from __future__ import annotations

import html
from collections.abc import Callable
from pathlib import Path

from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from kaavamaaraysavustaja.core import merge

HELP = (
    "Valitse teemaprojektit (*.kma.json), jotka yhdistetään yhdeksi kaavaksi. Jokainen projekti on "
    "muunnettu ja tallennettu omassa telakassaan. Yhdistäminen käyttää projekteihin tallennettuja "
    "kohteita, joten teemojen tasoja ei tarvita. Erot näytetään, mutta ne eivät estä yhdistämistä: "
    "saman kaavamääräyksen eri muunnokset ja kahdessa projektissa oleva sama teema valitaan "
    "vaiheessa 3 Muunnos."
)
HEADINGS = ["Tiedosto", "Teemat", "Ryhmiä", "Kohteita", "Tallennettu"]


def _e(text) -> str:
    return html.escape(str(text if text is not None else ""))


class MergeDialog(QDialog):
    """The files and the check; ``check(paths)`` returns the check or raises ``merge.MergeError``."""

    def __init__(
        self,
        check: Callable[[list[Path]], merge.MergeCheck],
        paths: list[Path] | None = None,
        start_folder: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Yhdistä teemaprojektit")
        self.resize(640, 420)
        self.check = check
        self.paths: list[Path] = list(paths or [])
        self.start_folder = start_folder
        self.result: merge.MergeCheck | None = None
        layout = QVBoxLayout(self)
        help_label = QLabel(f"<small>{_e(HELP)}</small>")
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        self.table = QTableWidget(0, len(HEADINGS))
        self.table.setHorizontalHeaderLabels(HEADINGS)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for column in range(2, len(HEADINGS)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table, 1)
        row = QHBoxLayout()
        add = QPushButton("Lisää teemaprojekteja…")
        add.clicked.connect(self.add_files)
        row.addWidget(add)
        remove = QPushButton("Poista valittu")
        remove.clicked.connect(self.remove_selected)
        row.addWidget(remove)
        row.addStretch(1)
        layout.addLayout(row)
        self.notes = QLabel()
        self.notes.setWordWrap(True)
        layout.addWidget(self.notes)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Yhdistä")
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Peruuta")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.refresh()

    def add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Valitse teemaprojektit", self.start_folder, "Muunnosprojekti (*.kma.json)"
        )
        self.add_paths([Path(p) for p in paths])

    def add_paths(self, paths: list[Path]) -> None:
        known = {str(p.resolve()).casefold() for p in self.paths}
        for path in paths:
            if str(path.resolve()).casefold() not in known:
                self.paths.append(path)
                known.add(str(path.resolve()).casefold())
        self.refresh()

    def remove_selected(self) -> None:
        rows = sorted({i.row() for i in self.table.selectedItems()}, reverse=True)
        names = [self.table.item(r, 0).text() for r in rows]
        self.paths = [p for p in self.paths if p.name not in names]
        self.refresh()

    def refresh(self) -> None:
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.result = None
        self.table.setRowCount(0)
        if not self.paths:
            self.notes.setText("<small>Lisää vähintään kaksi teemaprojektia.</small>")
            ok.setEnabled(False)
            return
        try:
            self.result = self.check(list(self.paths))
        except merge.MergeError as error:
            self.table.setRowCount(len(self.paths))
            for n, path in enumerate(self.paths):
                self.table.setItem(n, 0, QTableWidgetItem(path.name))
            self.notes.setText(f"✖ {_e(error)}")
            ok.setEnabled(False)
            return
        rows = self.result.rows
        self.table.setRowCount(len(rows))
        for n, row in enumerate(rows):
            tip = f"{row.file}\nVersio: {row.versions}" + "".join(f"\n• {note}" for note in row.notes)
            values = [row.file, row.themes, str(row.groups), str(row.features), row.saved]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(tip)
                self.table.setItem(n, column, item)
        self.table.resizeRowsToContents()
        parts = [f"✖ {_e(e)}" for e in self.result.errors]
        parts += [f"• {_e(n)}" for n in self.result.notes]
        if not parts:
            parts = ["✔ Ei eroja: projektit voidaan yhdistää."]
        if len(rows) < 2:
            parts.insert(0, "Yksi projekti: yhdistelmässä on vain sen teemat.")
        self.notes.setText("<small>" + "<br>".join(parts) + "</small>")
        ok.setEnabled(self.result.ok)
