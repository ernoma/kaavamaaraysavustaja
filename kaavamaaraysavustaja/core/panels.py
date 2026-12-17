"""The roles of the panels (ADR-0029): which panel a project belongs to, the readiness of a theme
project and its handover to the assembler, and the list of theme projects in the assembly. No QGIS
here (rule 1); the panels (``plugin/theme_project_panel.py``, ``plugin/assembly_panel.py``) only
show what these return.

Readiness (``readiness``) is the theme project's checklist before the handover (plan chapter
5.2, step 5 Luovutus). It is advisory (K-9): ✖ does not prevent the handover. Each item names
the step of the panel where it is fixed. The handover (``model.Handover``, format 12) keeps the
list as it was, so the assembler sees it without opening the project.

The assembly's list (``assembly_rows``, plan chapter 5.3, step 1 Teemaprojektit) gives each theme
project its state: missing, unreadable, not handed over, changed after the handover (unfinished),
not yet merged (new), saved again since the merge (changed) or current.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from kaavamaaraysavustaja.core.model import PROJECT_SUFFIX, ConversionProject, Handover, PlanSource

# The roles (plan chapter 5.1): the text conversion stays in the dock.
TEXT_ROLE = "tekstimuunnos"
THEME_ROLE = "teemaprojekti"
ASSEMBLY_ROLE = "kokoaminen"
ROLE_PANELS = {
    TEXT_ROLE: "Kaavamääräysavustaja (tekstimuunnos)",
    THEME_ROLE: "Kaavamääräysavustaja: teemaprojekti",
    ASSEMBLY_ROLE: "Kaavamääräysavustaja: kaavan kokoaminen",
}

# The steps of the panel Teemaprojekti (indexes of its tabs).
THEME_STEPS = ("1 Teemat", "2 Määräykset", "3 Muunnos", "4 Tarkistus", "5 Luovutus")
STEP_THEMES, STEP_GROUPS, STEP_CONVERSION, STEP_CHECKS, STEP_HANDOVER = range(5)

OK, WARN, FAIL, NONE = "✔", "⚠", "✖", "–"
COVERAGE_RULE = "R-32"  # checked from the assembled plan (ADR-0028 chapter 4.8)
COVERAGE_NOTE = (
    "Aluevarausten peittävyys (R-32) tarkistetaan kootusta kaavasta, koska teemaprojektissa ei ole kaikkia "
    "aluevarauksia. Muut geometrian virheet kannattaa korjata ennen luovutusta."
)


def project_role(project: ConversionProject | None) -> str:
    """The panel of a project: a merged plan belongs to the assembly, other plans from spatial
    data to the theme project and everything else to the text conversion of the dock."""
    if project is None or project.plan_source is None:
        return TEXT_ROLE
    if project.plan_source.merged_from:
        return ASSEMBLY_ROLE
    return THEME_ROLE


def wrong_panel_text(role: str, panel: str) -> str:
    """The notice when a project is opened in another panel than its own ("" = the right one)."""
    if role == panel:
        return ""
    what = {
        TEXT_ROLE: "tekstimuunnos",
        THEME_ROLE: "teemaprojekti",
        ASSEMBLY_ROLE: "koottu kaava (yhdistetty teemaprojekteista)",
    }[role]
    return f"Projekti on {what}: avaa se paneelissa {ROLE_PANELS[role]}."


# --------------------------------------------------------------------------------------
# Readiness


@dataclass(frozen=True)
class ReadinessItem:
    """An item of the list: ``mark`` ✔, ⚠, ✖ or – (not applicable or not done, optional),
    ``short`` for the always-visible row, ``text`` for the list and the handover, ``step`` the
    index of the panel's step where it is fixed."""

    key: str
    mark: str
    short: str
    text: str
    step: int

    @property
    def line(self) -> str:
        return f"{self.mark} {self.text}"


def _count(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def open_question_count(project: ConversionProject) -> int:
    """The open interpretation questions (as the status line counts them)."""
    from kaavamaaraysavustaja.core.workflow import open_question_count as count

    return count(project)


def rule_error_count(lines: list[Any]) -> int:
    """The errors of ``plan.check_lines`` (warnings, notes, conflicts and Arho notes are not)."""
    return sum(1 for line in lines if line.severity == "virhe")


def geometry_errors(check: Any) -> int:
    """The geometry errors that count before the handover: the coverage of the area
    reservations is checked from the assembled plan."""
    return sum(1 for i in check.all_issues if i.severity == "virhe" and i.rule_id != COVERAGE_RULE)


def fi_date(value: date | datetime | str) -> str:
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return f"{value.day}.{value.month}.{value.year}"


def fi_time(value: datetime | str) -> str:
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return f"{fi_date(value)} klo {value:%H.%M}"


def readiness(
    project: ConversionProject | None,
    *,
    saved: bool,
    layers_changed: bool = False,
    lines: list[Any] | None = None,
    missing_letter_codes: int = 0,
    geometry_check: Any = None,
    geometry_stale: bool = False,
    syke: tuple[str, bool] | None = None,
    syke_stale: bool = False,
) -> list[ReadinessItem]:
    """The checklist of a theme project (plan chapter 5.2, step 5). ``project`` is the converted
    project (None or without groups = not converted); ``lines`` are its rule results
    (``plan.check_lines``), ``geometry_check`` the latest geometry check and ``syke`` (ISO date,
    accepted) the latest validation in Syke's test environment, if any (``syke_stale``: the plan
    has changed since)."""
    items = [
        ReadinessItem(
            "tallennettu",
            OK if saved else WARN,
            "tallennettu" if saved else "tallentamaton",
            "Projekti on tallennettu."
            if saved
            else "Projektissa on tallentamattomia muutoksia (Luovuta kokoajalle tallentaa ne).",
            STEP_HANDOVER,
        )
    ]
    converted = project is not None and project.plan is not None and bool(project.units)
    if not converted:
        items.append(
            ReadinessItem(
                "muunnettu",
                FAIL,
                "ei muunnettu",
                "Kaavaa ei ole muunnettu: kokoa kaavamääräykset ja muunna (2 Määräykset → Muunna ja tarkista).",
                STEP_GROUPS,
            )
        )
        return items
    source: PlanSource = project.plan_source or PlanSource()
    items.append(
        ReadinessItem(
            "tasot",
            WARN if layers_changed else OK,
            "tasot muuttuneet" if layers_changed else "tasot",
            "Teemat tai tasot ovat muuttuneet muunnoksen jälkeen: kokoa ja muunna uudelleen."
            if layers_changed
            else "Teemat ja tasot ovat samat kuin muunnoksessa.",
            STEP_THEMES,
        )
    )
    questions = open_question_count(project)
    items.append(
        ReadinessItem(
            "kysymykset",
            WARN if questions else OK,
            _count(questions, "avoin kysymys", "avointa kysymystä") if questions else "kysymykset",
            f"Ratkaisematta {_count(questions, 'tulkintakysymys', 'tulkintakysymystä')} (3 Muunnos)."
            if questions
            else "Tulkintakysymykset on ratkaistu.",
            STEP_CONVERSION,
        )
    )
    errors = rule_error_count(lines or [])
    items.append(
        ReadinessItem(
            "virheet",
            FAIL if errors else OK,
            _count(errors, "virhe", "virhettä") if errors else "säännöt",
            f"Sääntöjen virheitä {errors}: Ryhti hylkää kaavan, kunnes ne on korjattu."
            if errors
            else "Sääntöjen virheitä ei ole.",
            STEP_CHECKS,
        )
    )
    items.append(
        ReadinessItem(
            "kirjaintunnukset",
            WARN if missing_letter_codes else OK,
            _count(missing_letter_codes, "kirjaintunnus", "kirjaintunnusta")
            if missing_letter_codes
            else "kirjaintunnukset",
            f"Kirjaintunnus puuttuu {_count(missing_letter_codes, 'ryhmältä', 'ryhmältä')}, jolla on "
            "pääkäyttötarkoitus (Ryhti vaatii sen)."
            if missing_letter_codes
            else "Jokaisella pääkäyttötarkoituksen ryhmällä on kirjaintunnus.",
            STEP_CONVERSION,
        )
    )
    named = [t for t in source.themes if t.name]
    without = [t.name for t in named if not t.national_themes]
    if not named:
        national = ReadinessItem(
            "kansalliset",
            NONE,
            "kansalliset teemat",
            "Aineistossa ei ole nimettyjä teemoja, joten kansallisia kaavoitusteemoja ei ole valittu.",
            STEP_THEMES,
        )
    else:
        national = ReadinessItem(
            "kansalliset",
            WARN if without else OK,
            f"{len(without)} ilman kansallista teemaa" if without else "kansalliset teemat",
            f"Ilman kansallista kaavoitusteemaa: {', '.join(without)} (1 Teemat, sarake Kansalliset)."
            if without
            else "Jokaisella teemalla on kansallinen kaavoitusteema.",
            STEP_THEMES,
        )
    items.append(national)
    if geometry_check is None:
        items.append(
            ReadinessItem(
                "geometria", WARN, "geometria ei tarkistettu", "Geometriaa ei ole tarkistettu.", STEP_CHECKS
            )
        )
    elif geometry_stale:
        items.append(
            ReadinessItem(
                "geometria",
                WARN,
                "geometria vanhentunut",
                "Geometrian tarkistus on vanhentunut: kohteet tai ryhmät ovat muuttuneet sen jälkeen.",
                STEP_CHECKS,
            )
        )
    else:
        bad = geometry_errors(geometry_check)
        items.append(
            ReadinessItem(
                "geometria",
                FAIL if bad else OK,
                _count(bad, "geometrian virhe", "geometrian virhettä") if bad else "geometria",
                f"Geometriassa on {_count(bad, 'virhe', 'virhettä')} (peittävyys tarkistetaan kootusta kaavasta)."
                if bad
                else "Geometria on tarkistettu ilman virheitä (peittävyys tarkistetaan kootusta kaavasta).",
                STEP_CHECKS,
            )
        )
    if syke is None:
        items.append(
            ReadinessItem(
                "syke", NONE, "Syke", "Syken testiympäristössä ei ole tarkistettu (valinnainen).", STEP_CHECKS
            )
        )
    elif syke_stale:
        items.append(
            ReadinessItem(
                "syke",
                WARN,
                "Syke vanhentunut",
                f"Syken tarkistus ({fi_date(syke[0])}) on vanhentunut: kaava on muuttunut sen jälkeen.",
                STEP_CHECKS,
            )
        )
    else:
        day, accepted = syke
        items.append(
            ReadinessItem(
                "syke",
                OK if accepted else FAIL,
                "Syke hyväksyi" if accepted else "Syke ei hyväksynyt",
                f"Syken testiympäristö {'hyväksyi' if accepted else 'ei hyväksynyt'} teemaotteen {fi_date(day)}.",
                STEP_CHECKS,
            )
        )
    return items


def readiness_counts(items: list[ReadinessItem]) -> dict[str, int]:
    return {mark: sum(1 for i in items if i.mark == mark) for mark in (OK, WARN, FAIL)}


def readiness_summary(items: list[ReadinessItem]) -> str:
    """E.g. "✔ 6 · ⚠ 2 · ✖ 1"."""
    counts = readiness_counts(items)
    return " · ".join(f"{mark} {count}" for mark, count in counts.items() if count)


# --------------------------------------------------------------------------------------
# Handover


def make_handover(
    items: list[ReadinessItem],
    note: str,
    *,
    tool_version: str,
    knowledge_version: str,
    now: datetime | None = None,
) -> Handover:
    """*Luovuta kokoajalle…*: the record saved with the theme project (format 12)."""
    time = (now or datetime.now()).replace(microsecond=0)
    return Handover(
        time.isoformat(),
        note.strip(),
        [item.line for item in items],
        tool_version,
        knowledge_version,
    )


def saved_after_handover(source: PlanSource | None, changed: bool) -> None:
    """A plain save after a handover with changes since it: the assembler sees the project as
    unfinished until it is handed over again."""
    if source is not None and source.handover is not None and changed:
        source.handover.changed_after = True


def handover_state(source: PlanSource | None) -> str:
    """The theme project's handover as text: *ei luovutettu*, *luovutettu …* or *muutettu
    luovutuksen jälkeen*."""
    handover = source.handover if source is not None else None
    if handover is None:
        return "ei luovutettu"
    text = f"luovutettu {fi_time(handover.time)}"
    if handover.changed_after:
        text += ", muutettu luovutuksen jälkeen (luovuta uudelleen)"
    return text


def handover_text(source: PlanSource | None) -> str:
    """Step 5: the latest handover with its note and readiness ("" = none)."""
    handover = source.handover if source is not None else None
    if handover is None:
        return ""
    lines = [f"Luovutettu kokoajalle {fi_time(handover.time)}."]
    if handover.changed_after:
        lines.append("Projektia on muutettu luovutuksen jälkeen: luovuta uudelleen, kun se on valmis.")
    if handover.note:
        lines.append(f"Muistiinpano: {handover.note}")
    summary = " · ".join(
        f"{mark} {sum(1 for line in handover.readiness if line.startswith(mark))}"
        for mark in (OK, WARN, FAIL)
        if any(line.startswith(mark) for line in handover.readiness)
    )
    if summary:
        lines.append(f"Valmius luovutettaessa: {summary}.")
    return "\n".join(lines)


def handover_summary(lines: list[str]) -> str:
    """The readiness lines of a handover as counts, e.g. "✔ 6 · ⚠ 2" ("" = none)."""
    return " · ".join(
        f"{mark} {sum(1 for line in lines if line.startswith(mark))}"
        for mark in (OK, WARN, FAIL)
        if any(line.startswith(mark) for line in lines)
    )


# --------------------------------------------------------------------------------------
# Kaavan kokoaminen: the list of theme projects (plan chapter 5.3, step 1)

ASSEMBLY_STEPS = ("1 Teemaprojektit", "2 Erot", "3 Kaava", "4 Tarkistus", "5 Vienti")
STEP_PROJECTS, STEP_DIFFERENCES, STEP_PLAN, STEP_ASSEMBLY_CHECKS, STEP_EXPORT = range(5)

NEW = "uusi"  # not merged yet
CURRENT = "ajan tasalla"
CHANGED = "muuttunut"  # handed over (saved) again after the merge
UNFINISHED = "keskeneräinen"  # saved after the handover without a new one
NOT_HANDED = "ei luovutettu"
MISSING = "puuttuu"
UNREADABLE = "ei luettavissa"
# The states that need the assembler's attention before the export.
ATTENTION = (CHANGED, UNFINISHED, NOT_HANDED, MISSING, UNREADABLE, NEW)


@dataclass(frozen=True)
class AssemblyRow:
    """A line of the list of theme projects: the file, its themes (★ the main theme), the
    readiness of its handover, when it was handed over, its state and the tip (the reason of
    *ei luettavissa*, the versions and the planner's note)."""

    path: str
    file: str
    themes: str
    readiness: str
    handed: str
    state: str
    tip: str
    theme_names: tuple[str, ...] = ()


def _merged_entry(merged: ConversionProject | None, path: Path):
    from kaavamaaraysavustaja.core.merge import merged_files

    key = str(path.resolve()).casefold()
    for entry in merged_files(merged):
        if str(Path(entry.file).resolve()).casefold() == key:
            return entry
    return None


def assembly_row(path: Path | str, merged: ConversionProject | None, main_theme: str = "") -> AssemblyRow:
    """One theme project of the assembly as it is now on the disk (never written)."""
    from kaavamaaraysavustaja.core.merge import MergeError, load_theme_project

    path = Path(path)
    entry = _merged_entry(merged, path)
    merged_note = "Yhdistetty kaavaan." if entry is not None else "Ei vielä yhdistetty."
    if not path.exists():
        return AssemblyRow(
            str(path), path.name, "–", NONE, NONE, MISSING, f"Tiedostoa ei löydy: {path}. {merged_note}"
        )
    try:
        item = load_theme_project(path)
    except MergeError as error:
        return AssemblyRow(str(path), path.name, "–", NONE, NONE, UNREADABLE, f"{error} {merged_note}")
    project = item.project
    source = project.plan_source
    names = tuple(t.name or item.stem for t in (source.themes if source is not None else []))
    themes = ", ".join(("★ " if name == main_theme and main_theme else "") + name for name in names)
    handover = source.handover if source is not None else None
    if handover is None:
        state = NOT_HANDED
    elif handover.changed_after:
        state = UNFINISHED
    elif entry is None:
        state = NEW
    elif entry.sha256 != item.sha256:
        state = CHANGED
    else:
        state = CURRENT
    tip = [
        f"{path}",
        f"Tila: {state}. {merged_note}",
        f"Lisäosa {project.meta.assistant_version or '–'}, tietopohja {project.meta.knowledge_version or '–'}, "
        f"muoto {project.format_version}.",
    ]
    if handover is not None:
        tip.append(f"Luovutettu {fi_time(handover.time)}.")
        if handover.changed_after:
            tip.append("Tallennettu luovutuksen jälkeen ilman uutta luovutusta.")
        if handover.note:
            tip.append(f"Muistiinpano: {handover.note}")
        tip += handover.readiness
    return AssemblyRow(
        str(path),
        path.name,
        themes or "–",
        (handover_summary(handover.readiness) or NONE) if handover is not None else NONE,
        fi_time(handover.time) if handover is not None else NONE,
        state,
        "\n".join(tip),
        names,
    )


def assembly_rows(
    paths: list[Path | str], merged: ConversionProject | None, main_theme: str = ""
) -> list[AssemblyRow]:
    return [assembly_row(p, merged, main_theme) for p in paths]


def assembly_state_text(rows: list[AssemblyRow], merged: ConversionProject | None) -> str:
    """The line below the list: what to do next ("" = nothing listed)."""
    if not rows:
        return "Lisää teemaprojektit: Lisää teemaprojekteja… tai Lisää kansiosta…."
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.state] = counts.get(row.state, 0) + 1
    shown = ", ".join(f"{state} {count}" for state, count in counts.items())
    from kaavamaaraysavustaja.core.merge import merged_files

    listed = {str(Path(r.path).resolve()).casefold() for r in rows}
    merged_now = {str(Path(m.file).resolve()).casefold() for m in merged_files(merged)}
    if merged is None:
        advice = "Paina Yhdistä."
    elif listed != merged_now or counts.get(CHANGED) or counts.get(NEW):
        advice = "Päivitä yhdistelmä yhdistää luettelon projektit uudelleen; valintasi säilyvät."
    else:
        advice = "Kaava on ajan tasalla teemaprojektien kanssa."
    return f"Teemaprojekteja {len(rows)} ({shown}). {advice}"


def export_notes(rows: list[AssemblyRow], project: ConversionProject | None) -> list[str]:
    """Step 5 Vienti: what the assembler should know before the export (advisory)."""
    notes = []
    waiting = [r for r in rows if r.state in ATTENTION]
    if waiting:
        notes.append(
            "Teemaprojekteja, jotka eivät ole ajan tasalla: "
            + ", ".join(f"{r.file} ({r.state})" for r in waiting)
            + " (1 Teemaprojektit)."
        )
    source = project.plan_source if project is not None else None
    open_cards = [q for q in (source.merge_questions if source is not None else []) if q.answer is None]
    if open_cards:
        notes.append(
            f"Valitsematta {_count(len(open_cards), 'kortti', 'korttia')}: käytetään oletusta (2 Erot)."
        )
    return notes


def theme_projects_in(folder: Path | str) -> tuple[list[Path], list[str]]:
    """*Lisää kansiosta…* (K-6 a): the theme projects of a folder (not its subfolders), by name.
    Merged plans, text conversions, the assembly's own file and recovery files are skipped;
    unreadable files are listed (shown as *ei luettavissa*). Returns (paths, skipped notes)."""
    from kaavamaaraysavustaja.core.recovery import ASSEMBLY_KIND

    found, skipped = [], []
    for path in sorted(Path(folder).glob(f"*{PROJECT_SUFFIX}"), key=lambda p: p.name.casefold()):
        if path.name.endswith(f".{ASSEMBLY_KIND}{PROJECT_SUFFIX}"):
            skipped.append(f"{path.name}: koottu kaava")
            continue
        try:
            role = project_role(ConversionProject.load(path))
        except (OSError, ValueError):
            found.append(path)  # shown as ei luettavissa with the reason
            continue
        if role == THEME_ROLE:
            found.append(path)
        else:
            skipped.append(f"{path.name}: {'koottu kaava' if role == ASSEMBLY_ROLE else 'tekstimuunnos'}")
    return found, skipped


def added_paths(current: list[Path | str], new: list[Path | str]) -> tuple[list[str], list[str]]:
    """The list after adding ``new``: (paths, the names already listed). Same file twice is one."""
    out = [str(p) for p in current]
    keys = {str(Path(p).resolve()).casefold() for p in out}
    again = []
    for path in new:
        key = str(Path(path).resolve()).casefold()
        if key in keys:
            again.append(Path(path).name)
            continue
        keys.add(key)
        out.append(str(path))
    return out, again
