"""Unfinished work is kept (T-28 feedback H6): the change tracker, the recovery file and the
conversion project next to a QGIS project. No QGIS here: the folders are given as parameters,
the plugin passes the profile folder (``…\\kaavamaaraysavustaja\\palautus\\``).

The recovery file (``<kaava>.palautus.json``) wraps the project in the unchanged ``.kma.json``
format with the time it was written and the path of the saved project. One file, written
atomically (a temporary file and ``os.replace``), so a crash never leaves a broken file. Before
the conversion the project holds only the layers, the plan form, the decisions, letter codes
and policies (:func:`plan.unconverted_project`): the same format, so ``Avaa projekti…`` and
the older versions read it; the H4 settings file (YAML) would lose the user's versions and the
model answers of a converted plan, and the timestamp would not be data.

The QGIS project gets only the path of its conversion project (:func:`qgis_entries`), never
keys or other settings (CLAUDE.md rule 7)."""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from kaavamaaraysavustaja.core.model import ConversionProject

RECOVERY_SUFFIX = ".palautus.json"
PROJECT_SUFFIX = ".kma.json"
RECOVERY_VERSION = 1
QGIS_SCOPE = "kaavamaaraysavustaja"
QGIS_KEY = "muunnosprojekti"
# The assembled plan next to the QGIS project (ADR-0029 part R3): ``<qgis-projekti>.kokoaminen.kma.json``
# with its own key, so the panels Teemaprojekti and Kaavan kokoaminen never write the same file.
ASSEMBLY_KIND = "kokoaminen"
QGIS_ASSEMBLY_KEY = "kokoaminen"
DEFAULT_NAME = "kaava"
UNSAVED = "• tallentamattomia muutoksia"  # the dock's title and status (layer 2)


class RecoveryError(Exception):
    pass


# -- unsaved changes ------------------------------------------------------------------------------


@dataclass
class ChangeTracker:
    """ "Clean or changed": the path the project was saved to or opened from, and the time of
    the last change. Changes inside :meth:`quiet` (filling the forms, opening) are not changes."""

    saved_path: Path | None = None
    changed: bool = False
    last_change: datetime | None = None
    count: int = 0  # the changes so far: a save tells which of them it has
    _quiet: int = field(default=0, repr=False)

    @property
    def has_unsaved(self) -> bool:
        return self.changed

    @property
    def is_quiet(self) -> bool:
        return self._quiet > 0

    def mark_changed(self, now: datetime | None = None) -> bool:
        """Returns whether the change counted (not inside :meth:`quiet`)."""
        if self._quiet:
            return False
        self.changed = True
        self.count += 1
        self.last_change = now or datetime.now()
        return True

    def mark_saved(self, path: Path | None, count: int | None = None) -> None:
        """``count``: the value of :attr:`count` when a background save began; changes made after
        it stay unsaved (ADR-0037 part E)."""
        self.saved_path = Path(path) if path else None
        self.changed = count is not None and self.count > count

    def mark_opened(self, path: Path | None) -> None:
        self.mark_saved(path)

    def reset(self) -> None:
        self.saved_path, self.changed, self.last_change = None, False, None

    @contextlib.contextmanager
    def quiet(self) -> Iterator[None]:
        self._quiet += 1
        try:
            yield
        finally:
            self._quiet -= 1


# -- writing files --------------------------------------------------------------------------------


def write_atomic(path: Path, text: str) -> Path:
    """Write ``text`` to a temporary file in the same folder and replace ``path`` with it: a
    crash or a full disk leaves the old file (or none), never a half-written one."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp)
        raise
    return path


def save_project(project: ConversionProject, path: Path) -> Path:
    """*Tallenna*: the project in its unchanged format, written atomically. A merged plan also
    records its theme projects relative to ``path`` (:func:`set_relative_paths`)."""
    set_relative_paths(project, Path(path))
    return write_atomic(Path(path), project.to_json())


def load_project_file(path: Path) -> ConversionProject:
    """*Avaa projekti…*: a ``.kma.json`` project, or the project of a recovery file. A merged
    plan's theme projects are looked up beside it when their absolute paths are gone."""
    path = Path(path)
    if path.name.endswith(RECOVERY_SUFFIX):
        item = read_recovery(path)
        if item.saved_path is not None:
            resolve_merged_paths(item.project, item.saved_path)
        return item.project
    project = ConversionProject.load(path)
    resolve_merged_paths(project, path)
    return project


def set_relative_paths(project: ConversionProject, path: Path) -> None:
    """The theme projects of a merged plan relative to the plan's file ``path`` (format 13), when
    on the same drive; the absolute path stays (ADR-0029, plan chapter 5.7)."""
    source = project.plan_source
    for merged in source.merged_from if source is not None else []:
        try:
            merged.relative = Path(
                os.path.relpath(Path(merged.file).resolve(), Path(path).resolve().parent)
            ).as_posix()
        except ValueError:  # another drive
            merged.relative = ""


def resolve_merged_paths(project: ConversionProject, path: Path) -> list[str]:
    """A merged plan opened from ``path``: a theme project missing at its absolute path but found at
    its relative path (the shared folder moved, another drive letter) gets the found path. Returns
    the file names so found."""
    found = []
    source = project.plan_source
    for merged in source.merged_from if source is not None else []:
        if not merged.relative or Path(merged.file).exists():
            continue
        candidate = (Path(path).parent / merged.relative).resolve()
        if candidate.exists():
            merged.file = str(candidate)
            found.append(candidate.name)
    return found


# -- the recovery file ----------------------------------------------------------------------------


def plan_name(project: ConversionProject) -> str:
    if project.plan is not None and project.plan.name:
        return project.plan.name
    source = project.plan_source
    return str((source.plan.get("nimi") if source is not None else None) or "")


def recovery_name(name: str | None) -> str:
    from kaavamaaraysavustaja.core.workflow import file_stem

    stem = file_stem(name or "") if (name or "").strip() else DEFAULT_NAME
    return f"{stem if stem != 'muunnos' else DEFAULT_NAME}{RECOVERY_SUFFIX}"


def recovery_path(folder: Path, name: str | None) -> Path:
    return Path(folder) / recovery_name(name)


@dataclass
class Recovery:
    path: Path
    written: datetime
    project: ConversionProject
    saved_path: Path | None
    qgis_project: str | None


def write_recovery(
    folder: Path,
    project: ConversionProject,
    *,
    saved_path: Path | None,
    qgis_project: str | None = None,
    now: datetime | None = None,
    name: str | None = None,
) -> Path:
    """The project to ``<folder>/<kaava>.palautus.json`` (the name from the plan's name)."""
    written = now or datetime.now()  # full precision: a save in the same second is told apart
    data: dict[str, Any] = {
        "palautus": RECOVERY_VERSION,
        "kirjoitettu": written.isoformat(),
        "tallennettu_projekti": str(saved_path) if saved_path else None,
        "qgis_projekti": qgis_project or None,
        "projekti": project.to_dict(),
    }
    path = recovery_path(folder, name if name is not None else plan_name(project))
    return write_atomic(path, json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def read_recovery(path: Path) -> Recovery:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RecoveryError(f"Palautustiedostoa ei voi lukea: {path.name}: {error}") from error
    if not isinstance(data, dict) or "palautus" not in data or "projekti" not in data:
        raise RecoveryError(f"{path.name} ei ole Kaavamääräysavustajan palautustiedosto.")
    if int(data["palautus"]) > RECOVERY_VERSION:
        raise RecoveryError(f"{path.name}: palautustiedoston muoto on uudempi kuin tämä versio tukee.")
    try:
        written = datetime.fromisoformat(str(data["kirjoitettu"]))
        project = ConversionProject.from_dict(data["projekti"])
    except (KeyError, TypeError, ValueError) as error:
        raise RecoveryError(f"Palautustiedosto {path.name} on vioittunut: {error}") from error
    saved = data.get("tallennettu_projekti")
    return Recovery(path, written, project, Path(saved) if saved else None, data.get("qgis_projekti"))


def is_newer(item: Recovery) -> bool:
    """The recovery is newer than the saved project: never saved, the saved file is gone, or it
    was written after the saved file (its time in the file, compared with the saved file's)."""
    saved = item.saved_path
    if saved is None or not saved.exists():
        return True
    return item.written.timestamp() > saved.stat().st_mtime


def recoveries(folder: Path) -> list[Recovery]:
    """The readable recovery files of the folder, newest first (broken ones are skipped)."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    found = []
    for path in folder.glob(f"*{RECOVERY_SUFFIX}"):
        try:
            found.append(read_recovery(path))
        except RecoveryError:
            continue
    return sorted(found, key=lambda r: r.written, reverse=True)


def latest_recovery(folder: Path) -> Recovery | None:
    """The newest recovery to offer when the dock opens (newer than its saved project)."""
    return next((r for r in recoveries(folder) if is_newer(r)), None)


def remove_recovery(path: Path | None) -> None:
    """After saving or *Aloita alusta*; a missing file is not an error."""
    if path is not None:
        with contextlib.suppress(FileNotFoundError):
            Path(path).unlink()


# -- the questions --------------------------------------------------------------------------------


def _count(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def project_summary(project: ConversionProject) -> str:
    """E.g. "12 ratkaisua, 5 kirjaintunnusta, 4 tasoa, kaavan tiedot" (only what is there)."""
    source = project.plan_source
    parts = []
    if project.decisions:
        parts.append(_count(len(project.decisions), "ratkaisu", "ratkaisua"))
    if source is not None and source.letter_codes:
        parts.append(_count(len(source.letter_codes), "kirjaintunnus", "kirjaintunnusta"))
    if source is not None and source.layers:
        parts.append(_count(len(source.layers), "taso", "tasoa"))
    # the defaults of an untouched form (level, scale, coordinate system) are not plan information
    if source is not None and any(
        v not in (None, "") for k, v in source.plan.items() if k not in ("kaavataso", "mittakaava", "srid")
    ):
        parts.append("kaavan tiedot")
    return ", ".join(parts) or "ei ratkaisuja"


def resume_question(item: Recovery) -> str:
    when = f"{item.written.day}.{item.written.month}. klo {item.written:%H.%M}"
    return f"Edellinen kaava jäi kesken ({when}, {project_summary(item.project)}). Jatketaanko?"


def save_question(project: ConversionProject, where: str = "Kaavan muunnoksessa") -> str:
    """``where``: the panel, e.g. *Teemaprojektissa* (ADR-0029)."""
    return f"{where} on tallentamattomia muutoksia ({project_summary(project)}). Tallennetaanko?"


def recovery_notice(path: Path, what: str = "Kaavan muunnoksen", where: str = "Tekstimuunnoksen") -> str:
    return (
        f"{what} tallentamattomat muutokset tallennettiin palautustiedostoon {Path(path).name} "
        f"(kansio {Path(path).parent}). Ne tarjotaan, kun avaat {where} seuraavan kerran."
    )


# -- next to a QGIS project -----------------------------------------------------------------------


def sidecar_path(qgis_file: str | Path | None, kind: str = "") -> Path | None:
    """``kaava.qgz`` → ``kaava.kma.json`` in the same folder (``kind`` :data:`ASSEMBLY_KIND`:
    ``kaava.kokoaminen.kma.json``)."""
    if not qgis_file or not str(qgis_file).strip():
        return None
    path = Path(qgis_file)
    return path.with_name(path.stem + (f".{kind}" if kind else "") + PROJECT_SUFFIX)


def qgis_entries(sidecar: Path, qgis_file: str | Path, key: str = QGIS_KEY) -> dict[str, str]:
    """What is written into the QGIS project (scope :data:`QGIS_SCOPE`): only the path of the
    conversion project, relative when it is in the QGIS project's folder."""
    sidecar, folder = Path(sidecar), Path(qgis_file).parent
    try:
        value = str(sidecar.relative_to(folder)) if sidecar.parent == folder else str(sidecar)
    except ValueError:
        value = str(sidecar)
    return {key: value}


def sidecar_from_entry(entry: str | None, qgis_file: str | Path) -> Path | None:
    if not entry or not str(entry).strip():
        return None
    path = Path(entry)
    return path if path.is_absolute() else Path(qgis_file).parent / path


def offered_sidecar(entry: str | None, qgis_file: str | Path, kind: str = "") -> Path | None:
    """The conversion project to offer when a QGIS project is opened: the one in its entry, or
    else the one next to it."""
    for candidate in (sidecar_from_entry(entry, qgis_file), sidecar_path(qgis_file, kind)):
        if candidate is not None and candidate.is_file():
            return candidate
    return None
