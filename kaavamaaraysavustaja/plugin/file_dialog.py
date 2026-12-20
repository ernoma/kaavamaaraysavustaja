"""The save and open dialog of the panels (ADR-0030 3.12, part S6): Qt's own file dialog with
the choice *projekti / vain asetukset*, in a theme project *Valmis kokoajalle* and the note to
the assembler, and the preview of the chosen file (``core.panels.preview_lines``)."""

from __future__ import annotations

import html
from pathlib import Path

from qgis.PyQt.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja.core import panels

PROJECT_FILTER = "Muunnosprojekti (*.kma.json)"
SETTINGS_FILTER = "Kaavan asetukset (*.yaml *.yml)"
OPEN_FILTERS = (
    "Projektit ja asetukset (*.kma.json *.palautus.json *.yaml *.yml)",
    PROJECT_FILTER,
    "Palautustiedosto (*.palautus.json)",
    SETTINGS_FILTER,
    "Kaikki (*)",
)
THEME_FILTER = "Teemaprojekti (*.kma.json)"
PROJECT_WHAT_HELP = "Projekti: koko työ tuloksineen saman kaavan jatkamiseen."
SETTINGS_WHAT_HELP = (
    "Vain asetukset: uudelleen käytettävä ”resepti” (tasot ja kentät, kaavan tiedot, linjaukset, ratkaisut ja "
    "kirjaintunnukset ilman muunnoksen tulosta) toisen kaavan pohjaksi; Muokkaa-välilehden muutokset eivät siirry."
)
READY_HELP = (
    "Valmis kokoajalle: tallennus kirjaa luovutuksen (aika, muistiinpano, valmius sekä lisäosan ja tietopohjan "
    "versio). Tekijän nimeä ei tallenneta."
)


def preview_html(path: str | Path | None) -> str:
    lines = panels.preview_lines(path)
    if not lines:
        return "<small>Valitse tiedosto, niin sen tiedot näkyvät tässä.</small>"
    head, *rest = lines
    return f"<b>{html.escape(head)}</b><br>" + "<br>".join(html.escape(line) for line in rest)


class ProjectFileDialog(QFileDialog):
    """``saving``: Tallenna nimellä…; otherwise Avaa…. ``what``: offer *vain asetukset*;
    ``handover``: offer *Valmis kokoajalle* (a theme project); ``many``: several files (no
    choice of what, e.g. *Lisää teemaprojekteja…*)."""

    def __init__(
        self,
        parent: QWidget | None,
        title: str,
        start: str = "",
        *,
        saving: bool = False,
        what: bool = True,
        handover: bool = False,
        ready: bool = False,
        note: str = "",
        many: bool = False,
        filters: tuple[str, ...] | None = None,
    ):
        super().__init__(parent, title)
        self.setOption(QFileDialog.Option.DontUseNativeDialog, True)
        self.saving = saving
        if saving:
            self.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
            self.setFileMode(QFileDialog.FileMode.AnyFile)
            self.setOption(QFileDialog.Option.DontConfirmOverwrite, True)  # the panel asks
            self.setNameFilters([PROJECT_FILTER])
        else:
            self.setAcceptMode(QFileDialog.AcceptMode.AcceptOpen)
            self.setFileMode(
                QFileDialog.FileMode.ExistingFiles if many else QFileDialog.FileMode.ExistingFile
            )
            self.setNameFilters(list(filters or OPEN_FILTERS))
        start_path = Path(start) if start else None
        if start_path is not None:
            if start_path.is_dir():
                self.setDirectory(str(start_path))
            else:
                self.setDirectory(str(start_path.parent))
                if saving:
                    self.selectFile(start_path.name)
        extra = QWidget()
        extra_layout = QVBoxLayout(extra)
        extra_layout.setContentsMargins(0, 0, 0, 0)
        self.project_choice = QRadioButton("Projekti")
        self.project_choice.setToolTip(PROJECT_WHAT_HELP)
        self.settings_choice = QRadioButton("Vain asetukset")
        self.settings_choice.setToolTip(SETTINGS_WHAT_HELP)
        group = QButtonGroup(self)
        group.addButton(self.project_choice)
        group.addButton(self.settings_choice)
        self.project_choice.setChecked(True)
        row = QHBoxLayout()
        row.addWidget(QLabel("Tallennettava:" if saving else "Avattava:"))
        row.addWidget(self.project_choice)
        row.addWidget(self.settings_choice)
        row.addStretch(1)
        self.what_row = QWidget()
        self.what_row.setLayout(row)
        self.what_row.setToolTip(f"{PROJECT_WHAT_HELP}\n{SETTINGS_WHAT_HELP}")
        self.what_row.setVisible(what and not many)
        extra_layout.addWidget(self.what_row)
        self.ready = QCheckBox("Valmis kokoajalle (luovuta)")
        self.ready.setToolTip(READY_HELP)
        self.ready.setChecked(ready)
        self.note = QPlainTextEdit()
        self.note.setPlaceholderText(
            "Muistiinpano kokoajalle, esim. Viherverkon aluevaraustaso on mukana kansallisten teemojen vuoksi."
        )
        self.note.setPlainText(note)
        self.note.setMaximumHeight(70)
        for widget in (self.ready, self.note):
            widget.setVisible(saving and handover)
            extra_layout.addWidget(widget)
        self.ready.toggled.connect(self._update)
        self.settings_choice.toggled.connect(self._what_changed)
        self.preview = QLabel()
        self.preview.setWordWrap(True)
        self.preview.setMinimumWidth(240)
        self.preview.setMaximumWidth(320)
        box = QGroupBox("Esikatselu")
        box_layout = QVBoxLayout(box)
        box_layout.addWidget(self.preview)
        box_layout.addStretch(1)
        layout = self.layout()
        if isinstance(layout, QGridLayout):  # Qt's own dialog: the preview right, the choices below
            rows, columns = layout.rowCount(), layout.columnCount()
            layout.addWidget(box, 0, columns, rows, 1)
            layout.addWidget(extra, rows, 0, 1, columns + 1)
        self.currentChanged.connect(self._preview)
        self._preview(start if start_path is not None and start_path.is_file() else "")
        self._update()

    def _preview(self, path: str) -> None:
        self.preview.setText(preview_html(path or None))
        if not self.saving and path and panels.is_settings_file(path):
            self.settings_choice.setChecked(True)  # a settings file opens as settings

    def _what_changed(self, settings: bool) -> None:
        if self.saving:
            self.setNameFilters([SETTINGS_FILTER if settings else PROJECT_FILTER])
            names = self.selectedFiles()
            if names:
                self.selectFile(panels.save_target(names[0], self.what()).name)
        self._update()

    def _update(self, *_args) -> None:
        project = not self.settings_choice.isChecked()
        self.ready.setEnabled(project)
        self.note.setEnabled(project and self.ready.isChecked())

    def what(self) -> str:
        return panels.SAVE_SETTINGS if self.settings_choice.isChecked() else panels.SAVE_PROJECT

    def save_choice(self) -> panels.SaveChoice | None:
        names = self.selectedFiles()
        if not names:
            return None
        what = self.what()
        ready = what == panels.SAVE_PROJECT and not self.ready.isHidden() and self.ready.isChecked()
        return panels.SaveChoice(
            panels.save_target(names[0], what), what, ready, self.note.toPlainText() if ready else ""
        )

    def open_choice(self) -> panels.OpenChoice | None:
        names = self.selectedFiles()
        if not names:
            return None
        return panels.OpenChoice(Path(names[0]), panels.open_what(names[0], self.what()))

    def chosen_files(self) -> list[str]:
        return list(self.selectedFiles())


def ask_save(parent, title: str, start: str, **options) -> panels.SaveChoice | None:
    dialog = ProjectFileDialog(parent, title, start, saving=True, **options)
    return dialog.save_choice() if dialog.exec() else None


def ask_open(parent, title: str, start: str = "", **options) -> panels.OpenChoice | None:
    dialog = ProjectFileDialog(parent, title, start, **options)
    return dialog.open_choice() if dialog.exec() else None


def ask_files(parent, title: str, start: str = "", filters: tuple[str, ...] = (THEME_FILTER,)) -> list[str]:
    dialog = ProjectFileDialog(parent, title, start, many=True, what=False, filters=filters)
    return dialog.chosen_files() if dialog.exec() else []
