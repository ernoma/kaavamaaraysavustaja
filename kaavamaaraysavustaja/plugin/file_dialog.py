"""The save and open dialogs of the panels: the system's own file dialogs (ADR-0032 part C) and
the folder each panel remembers. *Vain kaavan asetukset* is a choice of the buttons' menus, not of the
dialog; the system's dialog asks about replacing a file."""

from __future__ import annotations

from pathlib import Path

from qgis.core import QgsSettings
from qgis.PyQt.QtWidgets import QFileDialog

from kaavamaaraysavustaja.core import panels

PROJECT_FILTER = "Muunnosprojekti (*.kma.json)"
SETTINGS_FILTER = "Kaavan asetukset (*.yaml *.yml)"
ALL_FILTER = "Kaikki (*)"
OPEN_FILTERS = (
    "Projektit ja asetukset (*.kma.json *.palautus.json *.yaml *.yml)",
    PROJECT_FILTER,
    "Palautustiedosto (*.palautus.json)",
    SETTINGS_FILTER,
    ALL_FILTER,
)
OPEN_SETTINGS_FILTERS = (
    "Asetukset ja projektit (*.yaml *.yml *.kma.json)",
    SETTINGS_FILTER,
    PROJECT_FILTER,
    ALL_FILTER,
)
THEME_FILTER = "Teemaprojekti (*.kma.json)"


def _folder_key(panel: str) -> str:
    return f"kaavamaaraysavustaja/{panel}/tyokansio"


def last_folder(panel: str) -> str:
    """The folder the panel last saved to or opened from ("" = none, or it is gone)."""
    folder = str(QgsSettings().value(_folder_key(panel), "") or "")
    return folder if folder and Path(folder).is_dir() else ""


def remember_folder(panel: str, file: Path | str) -> None:
    """The folder of a file saved or opened in the panel's dialog."""
    QgsSettings().setValue(_folder_key(panel), str(Path(file).parent))


def ask_save(parent, title: str, start: str, what: str = panels.SAVE_PROJECT) -> panels.SaveChoice | None:
    start = str(panels.save_target(start, what))
    path, _ = QFileDialog.getSaveFileName(
        parent, title, start, SETTINGS_FILTER if what == panels.SAVE_SETTINGS else PROJECT_FILTER
    )
    return panels.chosen_save(path, what) if path else None


def ask_open(
    parent,
    title: str,
    start: str = "",
    what: str = panels.SAVE_PROJECT,
    filters: tuple[str, ...] | None = None,
) -> panels.OpenChoice | None:
    """A settings file opens as settings whatever was asked."""
    filters = filters or (OPEN_SETTINGS_FILTERS if what == panels.SAVE_SETTINGS else OPEN_FILTERS)
    path, _ = QFileDialog.getOpenFileName(parent, title, start, ";;".join(filters))
    return panels.OpenChoice(Path(path), panels.open_what(path, what)) if path else None


def ask_files(parent, title: str, start: str = "", filters: tuple[str, ...] = (THEME_FILTER,)) -> list[str]:
    paths, _ = QFileDialog.getOpenFileNames(parent, title, start, ";;".join(filters))
    return list(paths)
