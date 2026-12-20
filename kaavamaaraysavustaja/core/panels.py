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

The feedback (``feedback``, part R4, plan chapter 5.4, K-5 a; ADR-0030 3.9) is what the assembler
sends to each theme project: the assembler's own text to the planner (*palaute*, ``message``) and
the tool's findings (*havainnot*) of the assembled plan by theme project: the rule results and the geometry of the objects and groups
on the project's themes (an object and its copies may be on the themes of two projects: both get
it), the missing letter codes and national planning themes, the cards where another project's
conversion was taken and the assembler's own fixes (K-4 b). The features are named as the planner
has them (theme, layer, fid), never by the keys of the assembled plan. The file
``<teemaprojekti>.kokoajalta.json`` next to the theme project (until 0.14.1 ``.palaute.json``, still
read) is a snapshot: the next one replaces it.
It is the only file the assembly writes beside a theme project; the project itself is never written.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from kaavamaaraysavustaja.core.model import (
    FEEDBACK_SUFFIX,
    OLD_FEEDBACK_SUFFIX,
    PROJECT_SUFFIX,
    ConversionProject,
    Feedback,
    FeedbackItem,
    FeedbackTarget,
    Handover,
    PlanSource,
    themes_of,
)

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
    feedback: Feedback | None = None,
) -> list[ReadinessItem]:
    """The checklist of a theme project (plan chapter 5.2, step 5). ``project`` is the converted
    project (None or without groups = not converted); ``lines`` are its rule results
    (``plan.check_lines``), ``geometry_check`` the latest geometry check and ``syke`` (ISO date,
    accepted) the latest validation in Syke's test environment, if any (``syke_stale``: the plan
    has changed since), ``feedback`` what the assembler sent (its errors of the current handover
    are an item, ADR-0030 3.9)."""
    items = [
        ReadinessItem(
            "tallennettu",
            OK if saved else WARN,
            "tallennettu" if saved else "tallentamaton",
            "Projekti on tallennettu."
            if saved
            else "Projektissa on tallentamattomia muutoksia (Tallenna ja luovuta… tallentaa ne).",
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
            "Tasoja tai teemoja on muutettu muunnoksen jälkeen: muunna uudelleen (2 Määräykset)."
            if layers_changed
            else "Muunnos on tehty nykyisistä tasoista.",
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
            _count(errors, "validointivirhe", "validointivirhettä") if errors else "validointi",
            f"{_count(errors, 'validointivirhe', 'validointivirhettä')} (avustajan tarkistus): Ryhti hylkää "
            "kaavan, kunnes ne on korjattu."
            if errors
            else "Validointivirheitä ei ole (avustajan tarkistus).",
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
            f"Ilman kansallista kaavoitusteemaa: {', '.join(without)}. Napsauta, niin voit valita teemat."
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
                "syke",
                NONE,
                "Syke",
                "Ryhdin validointia (Syke) ei ole tehty (valinnainen: Tarkista Sykellä).",
                STEP_CHECKS,
            )
        )
    elif syke_stale:
        items.append(
            ReadinessItem(
                "syke",
                WARN,
                "Syke vanhentunut",
                f"Ryhdin validointi (Syke, {fi_date(syke[0])}) on vanhentunut: kaava on muuttunut sen jälkeen.",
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
                f"Ryhdin validointi (Syke) {'hyväksyi' if accepted else 'ei hyväksynyt'} teeman {fi_date(day)}.",
                STEP_CHECKS,
            )
        )
    found = feedback_readiness(feedback, source.handover)
    if found is not None:
        items.append(found)
    return items


def feedback_readiness(item: Feedback | None, handover: Handover | None) -> ReadinessItem | None:
    """The item *palaute*: ⚠ when the assembler's findings of the current handover have errors
    (None = no feedback)."""
    if item is None:
        return None
    if not item.handover or handover is None or handover.time != item.handover:
        return ReadinessItem(
            "palaute",
            NONE,
            "palaute",
            "Kokoajan havainnot koskevat aiempaa versiota projektista (5 Luovutus).",
            STEP_HANDOVER,
        )
    errors = feedback_counts(item)["virhe"]
    return ReadinessItem(
        "palaute",
        WARN if errors else OK,
        _count(errors, "virhe kokoajalta", "virhettä kokoajalta") if errors else "palaute",
        f"Kokoajan havainnoissa on {_count(errors, 'virhe', 'virhettä')} nykyisestä luovutuksesta (5 Luovutus)."
        if errors
        else "Kokoajan havainnoissa ei ole virheitä nykyisestä luovutuksesta.",
        STEP_HANDOVER,
    )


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
    note: str = ""  # the planner's note to the assembler in full ("" = none)
    note_shown: str = NONE  # the column Muistiinpano (ADR-0030 3.9)


NO_NOTE = "ei muistiinpanoa"
NOTE_LENGTH = 60  # the start of the note in the column


def note_column(handover: Handover | None) -> str:
    """The column *Muistiinpano*: the start of the planner's note, *ei muistiinpanoa* or *ei
    luovutettu*."""
    if handover is None:
        return NOT_HANDED
    text = " ".join(handover.note.split())
    if not text:
        return NO_NOTE
    return text if len(text) <= NOTE_LENGTH else text[: NOTE_LENGTH - 1].rstrip() + "…"


def note_text(row: AssemblyRow | None) -> str:
    """Below the list: the selected theme project's note in full."""
    if row is None:
        return ""
    if row.state in (MISSING, UNREADABLE):
        return f"{row.file}: {row.state}."
    if row.note_shown == NOT_HANDED:
        return f"{row.file}: ei luovutettu, joten muistiinpanoa ei ole."
    if not row.note:
        return f"{row.file}: kaavasuunnittelija ei kirjoittanut muistiinpanoa."
    return f"Muistiinpano kokoajalle ({row.file}):\n{row.note}"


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
        handover.note if handover is not None else "",
        note_column(handover),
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


# --------------------------------------------------------------------------------------
# Palaute teemaprojekteille (part R4, plan chapter 5.4, K-5 a)

KIND_LABELS = {
    "saanto": "Säännöt",
    "geometria": "Geometria",
    "kirjaintunnus": "Kirjaintunnus",
    "kansallinen": "Kansallinen kaavoitusteema",
    "kortti": "Kokoajan valinta",
    "korjaus": "Kokoajan korjaus",
}
FEEDBACK_SEVERITIES = ("virhe", "varoitus")  # of the rules and the geometry
SEVERITY_MARKS = {"virhe": FAIL, "varoitus": WARN, "huomio": "ⓘ"}
LETTER_CODE_RULE = "R-11"  # the missing letter codes are their own items (kirjaintunnus)
FEEDBACK_HELP = (
    "Havainnot ovat kokoajan työkalun tilannekuva kootusta kaavasta: seuraavat korvaavat ne. Korjaa asiat "
    "omiin tasoihisi ja teemaprojektiisi ja luovuta projekti uudelleen. Valitse rivi: sen kohteet valitaan "
    "lähdetasoilla."
)


def finding_projects(project: ConversionProject | None, sources: Any) -> list[str]:
    """The theme projects (file names) of a finding's sources (``plan.FindingSources``): the
    column *Teemaprojekti* of 4 Tarkistus. An object and its copies may be in two."""
    from kaavamaaraysavustaja.core.merge import theme_files

    files = theme_files(project.plan_source if project is not None else None)
    names = [files.get(theme) for theme, _, _ in sources.features] + [files.get(t) for t in sources.themes]
    return list(dict.fromkeys(name for name in names if name))


def line_projects(project: ConversionProject | None, line: Any) -> str:
    """A rule result's theme projects as text ("" = none, e.g. the plan information)."""
    from kaavamaaraysavustaja.core.plan import line_sources

    if project is None:
        return ""
    return ", ".join(finding_projects(project, line_sources(project, line)))


def issue_projects(project: ConversionProject | None, issue: Any) -> str:
    """A geometry issue's theme projects as text (both of an overlap)."""
    from kaavamaaraysavustaja.core.geometry import issue_sources

    if project is None:
        return ""
    return ", ".join(finding_projects(project, issue_sources(issue, project)))


def feedback_path(theme_project: Path | str) -> Path:
    """``<teemaprojekti>.palaute.json`` next to the theme project (``projekti_a.kma.json`` →
    ``projekti_a.palaute.json``; not a ``*.kma.json``, so *Lisää kansiosta…* skips it)."""
    path = Path(theme_project)
    stem = path.name.removesuffix(PROJECT_SUFFIX).removesuffix(".json")
    return path.with_name(stem + FEEDBACK_SUFFIX)


def old_feedback_path(theme_project: Path | str) -> Path:
    """The file of 0.13.2–0.14.1 (``<teemaprojekti>.palaute.json``): read, never written."""
    path = feedback_path(theme_project)
    return path.with_name(path.name.removesuffix(FEEDBACK_SUFFIX) + OLD_FEEDBACK_SUFFIX)


@dataclass
class _Owner:
    """A merged theme project: its file, the planner's names of its themes (an unnamed theme
    was named after the file in the plan), the handover merged and its letter codes."""

    path: Path
    file: str
    names: dict[str, str]
    handover: str = ""
    letter_codes: dict[str, str] | None = None  # None = the file could not be read


def _owners(project: ConversionProject) -> tuple[list[_Owner], dict[str, _Owner]]:
    """The theme projects of an assembled plan and the owner of each theme of the plan (a theme
    in two projects is the chosen one's). The files are only read."""
    from kaavamaaraysavustaja.core.merge import MergeError, file_sha256, load_theme_project, theme_files

    source = project.plan_source
    owners: list[_Owner] = []
    by_file: dict[str, _Owner] = {}
    for entry in source.merged_from if source is not None else []:
        path = Path(entry.file)
        originals: set[str] | None = None
        handover, codes = "", None
        try:
            item = load_theme_project(path)
            originals = {t.name for t in themes_of(item.project.plan_source)}
            codes = dict(item.project.plan_source.letter_codes)
            merged = item.project.plan_source.handover
            if merged is not None and file_sha256(path) == entry.sha256:
                handover = merged.time
        except (MergeError, OSError):
            pass
        names = {
            name: "" if originals is not None and name not in originals and "" in originals else name
            for name in entry.themes
        }
        owner = _Owner(path, path.name, names, handover, codes)
        owners.append(owner)
        by_file.setdefault(owner.file, owner)
    theme_owner = {theme: by_file[file] for theme, file in theme_files(source).items() if file in by_file}
    return owners, theme_owner


def _group_label(project: ConversionProject, unit_id: str) -> str:
    unit = next((u for u in project.units if u.id == unit_id), None)
    if unit is None:
        return ""
    code = (unit.proposal.letter_code if unit.proposal else None) or ""
    return f"{code} {unit.heading or ''}".strip()


def _units_by_heading(project: ConversionProject, heading: str | None) -> list[str]:
    from kaavamaaraysavustaja.core.plan import fold_key

    return [u.id for u in project.units if heading and fold_key(u.heading) == fold_key(heading)]


def _merged_sources(project: ConversionProject, unit_ids: list[str]):
    from kaavamaaraysavustaja.core.plan import FindingSources, unit_sources

    features: list = []
    themes: list[str] = []
    for unit_id in unit_ids:
        found = unit_sources(project, unit_id)
        features += found.features
        themes += found.themes
    return FindingSources(tuple(dict.fromkeys(features)), tuple(dict.fromkeys(themes)))


def _option_files(description: str) -> list[str]:
    """The files of a card's option (*Muunnos projektista a.kma.json, b.kma.json*)."""
    return [name.strip() for name in description.split("projektista ", 1)[-1].split(", ") if name.strip()]


def feedback(
    kb: Any,
    project: ConversionProject | None,
    *,
    lines: list[Any] | None = None,
    geometry_check: Any = None,
    plan_file: str = "",
    tool_version: str = "",
    knowledge_version: str = "",
    now: datetime | None = None,
    messages: dict[str, str] | None = None,
) -> list[tuple[Path, Feedback]]:
    """*Lähetä havainnot ja palaute…*: the assembled plan's findings by theme project (the path of
    the theme project and its feedback; an empty one too, so that it replaces an older one).
    ``messages``: the assembler's text to each planner (theme project path → text, ``message_key``).
    ``lines`` are the rule results (``plan.check_lines``; None = computed), ``geometry_check`` the
    latest geometry check (a stale one is left out)."""
    from kaavamaaraysavustaja.core import decisions as decision_log
    from kaavamaaraysavustaja.core import geometry as geo
    from kaavamaaraysavustaja.core import merge, plan
    from kaavamaaraysavustaja.core import versions as versions_log

    source = project.plan_source if project is not None else None
    if project is None or source is None or not source.merged_from:
        return []
    owners, theme_owner = _owners(project)
    found: dict[str, list[FeedbackItem]] = {o.file: [] for o in owners}

    def add(kind, severity, text, sources, *, rule_id="", group="", only: set[str] | None = None) -> None:
        targets: dict[str, list[FeedbackTarget]] = {}
        themes: dict[str, list[str]] = {}
        for theme, layer, fid in sources.features:
            owner = theme_owner.get(theme)
            if owner is None or (only is not None and owner.file not in only):
                continue
            name = owner.names.get(theme, theme)
            target = FeedbackTarget(name, layer, fid)
            if target not in targets.setdefault(owner.file, []):
                targets[owner.file].append(target)
            if name not in themes.setdefault(owner.file, []):
                themes[owner.file].append(name)
        for theme in sources.themes:
            owner = theme_owner.get(theme)
            if owner is None or (only is not None and owner.file not in only):
                continue
            targets.setdefault(owner.file, [])
            name = owner.names.get(theme, theme)
            if name not in themes.setdefault(owner.file, []):
                themes[owner.file].append(name)
        for file, items in targets.items():
            labels = ", ".join(plan.theme_label(t) for t in themes.get(file, []))
            found[file].append(FeedbackItem(kind, severity, text, rule_id, group, labels, items))

    # The rule results of the groups and objects on the project's themes
    for line in plan.check_lines(kb, project) if lines is None else lines:
        if line.severity not in FEEDBACK_SEVERITIES or line.rule_id == LETTER_CODE_RULE:
            continue
        unit_id = line.unit_id or (line.target.split()[1] if line.target.startswith("ryhmä ") else "")
        add(
            "saanto",
            line.severity,
            line.message,
            plan.line_sources(project, line),
            rule_id=line.rule_id,
            group=_group_label(project, unit_id) if unit_id else "",
        )
    # The geometry: both projects of an overlap, a theme's boundary (K-6)
    check = geometry_check
    if check is not None and not geo.is_stale(kb, project, check):
        for issue in check.all_issues:
            if issue.severity not in FEEDBACK_SEVERITIES and issue.rule_id != geo.BOUNDARY_NOTE:
                continue
            text = issue.message + (" (Syke)" if issue.source == "Syke" else "")
            add("geometria", issue.severity, text, geo.issue_sources(issue, project), rule_id=issue.rule_id)
    # The letter codes Ryhti requires and the national planning themes
    for unit in project.units:
        if plan.needs_letter_code(unit):
            add(
                "kirjaintunnus",
                "virhe",
                f"Kirjaintunnus puuttuu ryhmältä {unit.heading or unit.id}: Ryhti vaatii sen ryhmältä, jossa on "
                "pääkäyttötarkoitus (R-11). Anna se teemaprojektissa (3 Muunnos, Kirjaintunnukset) tai "
                "lähdetason kirjaintunnuskentässä.",
                plan.unit_sources(project, unit.id),
                rule_id=LETTER_CODE_RULE,
                group=_group_label(project, unit.id),
            )
    for theme in themes_of(source):
        if theme.name and not theme.national_themes:
            add(
                "kansallinen",
                "varoitus",
                f"Teemalla {theme.name} ei ole kansallista kaavoitusteemaa: valitse se vaiheessa 1 Teemat "
                "(sarake Kansalliset).",
                plan.FindingSources(themes=(theme.name,)),
            )
    # The cards: another project's conversion or theme taken
    by_file = {o.file: o for o in owners}
    for question in source.merge_questions:
        chosen = question.answer or question.recommendation or ""
        decided = (
            "Kokoaja valitsi"
            if question.answer is not None
            else "Kokoaja ei ole vielä valinnut; kaavassa käytetään oletusta:"
        )
        losers = {
            name
            for option in question.options
            if option.id != chosen
            for name in _option_files(option.description)
            if name in by_file
        } - set(_option_files(next((o.description for o in question.options if o.id == chosen), "")))
        if not losers:
            continue
        if question.kind == merge.MERGE_THEME:
            name = question.id.split("-", 1)[1]
            for file in sorted(losers):
                found[file].append(
                    FeedbackItem(
                        "kortti",
                        "huomio",
                        f"{decided} teeman {plan.theme_label(name)} projektista {chosen}, joten tämän projektin "
                        f"teema {plan.theme_label(name)} ei ole kootussa kaavassa. Sovi kokoajan kanssa, kumman "
                        f"projektin teema on oikea (kortti {merge.THEME_QUESTION}).",
                        theme=plan.theme_label(by_file[file].names.get(name, name)),
                    )
                )
            continue
        text = question.question.split(" – ", 1)[1] if " – " in question.question else ""
        heading = text.rsplit(" (", 1)[0] if " (" in text else text
        units = _units_by_heading(project, None if heading == "(ei otsikkoa)" else heading)
        add(
            "kortti",
            "huomio",
            f"{decided} ryhmälle {heading} projektin {chosen} muunnoksen, ja tämän projektin muunnos on erilainen. "
            f"Tarkista, muutetaanko omasi samaksi (kortti {merge.GROUP_QUESTION}).",
            _merged_sources(project, units),
            group=heading,
            only=losers,
        )
    # The assembler's own fixes (Korjaa kokoajana, K-4 b) and letter codes
    own_decisions, own_versions = merge.merger_own(project)
    for decision in own_decisions:
        if decision.kind in merge.MERGE_KINDS:
            continue
        units = [u.id for u in project.units if decision_log.targets(decision, u)]
        question = next(
            (
                q.question
                for u in project.units
                if u.id in units and u.proposal is not None
                for q in u.proposal.questions
                if q.id == decision.question_id
            ),
            "",
        )
        what = f" ({question})" if question else ""
        add(
            "korjaus",
            "huomio",
            f"Kokoaja ratkaisi ryhmän {decision.heading or decision.unit_id} tulkintakysymyksen {decision.kind}"
            f"{what}: {decision.option}. Tee sama ratkaisu teemaprojektissa (3 Muunnos, Kysymykset ja "
            "muokkaus).",
            _merged_sources(project, units),
            group=decision.heading or "",
        )
    for version in own_versions:
        units = [u.id for u in project.units if versions_log.matches(version, u)]
        changes = "; ".join(version.changes) or "ryhmän rakennetta muutettiin"
        add(
            "korjaus",
            "huomio",
            f"Kokoaja muokkasi ryhmää {version.heading or version.unit_id} (Korjaa kokoajana): {changes}. Tee sama "
            "muutos teemaprojektissa (3 Muunnos, Kysymykset ja muokkaus).",
            _merged_sources(project, units),
            group=version.heading or "",
        )
    theirs: dict[str, set[str]] = {}
    for owner in owners:
        for heading, code in (owner.letter_codes or {}).items():
            theirs.setdefault(plan.fold_key(heading), set()).add(code)
    if all(o.letter_codes is not None for o in owners):
        for heading, code in sorted(source.letter_codes.items()):
            if code in theirs.get(plan.fold_key(heading), set()):
                continue
            add(
                "korjaus",
                "huomio",
                f"Kokoaja antoi ryhmälle {heading} kirjaintunnuksen {code}. Anna sama tunnus teemaprojektissa "
                "(3 Muunnos, Kirjaintunnukset), jos ryhmä on sinun.",
                _merged_sources(project, _units_by_heading(project, heading)),
                group=f"{code} {heading}",
            )
    created = (now or datetime.now()).replace(microsecond=0).isoformat()
    return [
        (
            owner.path,
            Feedback(
                owner.file,
                created,
                plan_file,
                owner.handover,
                tool_version,
                knowledge_version,
                found[owner.file],
                (messages or {}).get(message_key(owner.path), "").strip(),
            ),
        )
        for owner in owners
    ]


def message_key(path: Path | str) -> str:
    """The key of a theme project in ``messages`` (the same file however written)."""
    return str(Path(path).resolve()).casefold()


def store_messages(source: PlanSource | None, messages: dict[str, str]) -> None:
    """The assembler's feedback drafts into the merged theme projects of the plan (format 15),
    so that they are saved with the assembled plan (no file of their own)."""
    for merged in source.merged_from if source is not None else []:
        text = messages.get(message_key(merged.file), "")
        merged.message = text if text.strip() else ""


def saved_messages(project: ConversionProject | None) -> dict[str, str]:
    """The drafts of an opened assembled plan. A plan saved before format 15 has none: its
    fields show the texts last sent (``sent_messages``)."""
    from kaavamaaraysavustaja.core.merge import merged_files

    files = merged_files(project)
    if project is not None and project.format_version < 15:
        return sent_messages([m.file for m in files])
    return {message_key(m.file): m.message for m in files if m.message}


def sent_messages(paths: list[Path | str]) -> dict[str, str]:
    """The texts last sent to the theme projects (read from their files next to them)."""
    found = {}
    for path in paths:
        item, _ = read_feedback(path)
        if item is not None and item.message:
            found[message_key(path)] = item.message
    return found


def feedback_question(pairs: list[tuple[Path, Feedback]]) -> str:
    """Asked before *Lähetä havainnot ja palaute…* writes (K-7 a): by theme project the number of
    findings, the assembler's text and whether an earlier one is replaced."""
    lines = []
    for path, item in pairs:
        replaced = feedback_path(path).exists() or old_feedback_path(path).exists()
        message = " ".join(item.message.split())
        if len(message) > 80:
            message = message[:79].rstrip() + "…"
        lines.append(
            f"• {item.project}: havainnot {feedback_count_text(item)}; "
            + (f"palaute: {message}" if message else "ei palautetta")
            + (" (korvaa aiemman)" if replaced else "")
        )
    return (
        f"Lähetetään havainnot ja palaute {len(pairs)} teemaprojektille? Ne kirjoitetaan kunkin teemaprojektin "
        f"viereen tiedostoon <teemaprojekti>{FEEDBACK_SUFFIX}, ja ne korvaavat aiemmat (tilannekuva).\n\n"
        + "\n".join(lines)
    )


def feedback_counts(item: Feedback) -> dict[str, int]:
    return {s: sum(1 for i in item.items if i.severity == s) for s in ("virhe", "varoitus", "huomio")}


def feedback_count_text(item: Feedback) -> str:
    """E.g. "2 virhettä, 1 varoitus, 3 huomiota" ("ei havaintoja")."""
    words = {
        "virhe": ("virhe", "virhettä"),
        "varoitus": ("varoitus", "varoitusta"),
        "huomio": ("huomio", "huomiota"),
    }
    parts = [_count(n, *words[s]) for s, n in feedback_counts(item).items() if n]
    return ", ".join(parts) or "ei havaintoja"


def feedback_summary(pairs: list[tuple[Path, Feedback]]) -> str:
    """The status line after *Lähetä havainnot ja palaute…*."""
    return "; ".join(f"{fb.project}: {feedback_count_text(fb)}" for _, fb in pairs)


def existing_feedback(pairs: list[tuple[Path, Feedback]]) -> list[Path]:
    """The feedback files that would be replaced (asked first)."""
    return [feedback_path(path) for path, _ in pairs if feedback_path(path).exists()]


def write_feedback(pairs: list[tuple[Path, Feedback]]) -> list[Path]:
    """The feedback files next to the theme projects (atomically; the theme projects are not
    touched). A theme project that is gone gets none."""
    from kaavamaaraysavustaja.core.recovery import write_atomic

    written = []
    for path, item in pairs:
        if not Path(path).parent.exists():
            continue
        written.append(write_atomic(feedback_path(path), item.to_json()))
    return written


def read_feedback(theme_project: Path | str | None) -> tuple[Feedback | None, str]:
    """The feedback next to a theme project: (feedback, "") or (None, why not; "" = none)."""
    if theme_project is None:
        return None, ""
    path = feedback_path(theme_project)
    if not path.exists():
        path = old_feedback_path(theme_project)
    if not path.exists():
        return None, ""
    try:
        return Feedback.from_json(path.read_text(encoding="utf-8")), ""
    except (OSError, ValueError, TypeError) as error:
        return None, f"Palautetiedostoa {path.name} ei voi lukea: {error}"


def feedback_report_lines(pairs: list[tuple[Path, Feedback]]) -> list[str]:
    """The report's summary of the feedback (Markdown lines; nothing for a plan of one author
    without findings)."""
    if not pairs:
        return []
    lines = ["## Havainnot ja palaute teemaprojekteille", ""]
    lines.append(
        "Kokoajan työkalun havainnot ja kokoajan palaute teemaprojekteittain (paneeli Kaavan kokoaminen, "
        "4 Tarkistus → Lähetä havainnot ja palaute… kirjoittaa ne teemaprojektin viereen tiedostoon "
        f"<teemaprojekti>{FEEDBACK_SUFFIX})."
    )
    lines.append("")
    for _, item in pairs:
        kinds: dict[str, int] = {}
        for entry in item.items:
            kinds[entry.kind] = kinds.get(entry.kind, 0) + 1
        shown = ", ".join(f"{KIND_LABELS[k].lower()} {n}" for k, n in kinds.items())
        lines.append(
            f"- {item.project}: havainnot {feedback_count_text(item)}" + (f" ({shown})." if shown else ".")
        )
        if item.message:
            lines.append(f"  Palaute: {' '.join(item.message.split())}")
    return [*lines, ""]


# -- the planner's side: the panel Teemaprojekti, step 5 Luovutus ------------------------------


@dataclass(frozen=True)
class FeedbackRow:
    """A row of *Palaute kokoajalta*: the text, the tip, the features to select (layer → fids)
    and those not found on the planner's layers (``taso/fid``: the layer or the fid changed)."""

    text: str
    tip: str
    selection: dict[str, list]
    missing: tuple[str, ...]
    severity: str
    index: int


def feedback_rows(item: Feedback | None, available: dict[str, set] | None = None) -> list[FeedbackRow]:
    """The rows of the feedback. ``available``: the planner's layers (key name → fids on the
    map); None = not known, nothing is marked missing."""
    if item is None:
        return []
    rows = []
    for n, entry in enumerate(item.items):
        selection: dict[str, list] = {}
        missing: list[str] = []
        for target in entry.features:
            fids = available.get(target.layer) if available is not None else None
            if available is not None and (fids is None or not _has_fid(fids, target.fid)):
                missing.append(f"{target.layer}/{target.fid}")
                continue
            selection.setdefault(target.layer, [])
            if target.fid not in selection[target.layer]:
                selection[target.layer].append(target.fid)
        label = KIND_LABELS.get(entry.kind, entry.kind)
        where = entry.group or entry.theme
        text = (
            f"{SEVERITY_MARKS.get(entry.severity, '')} {label}{f' · {where}' if where else ''}: {entry.text}"
        )
        if entry.features:
            text += f" (kohteita {len(entry.features)})"
        if missing:
            text += (
                f" ⚠ Ei löydy tasoilta: {', '.join(missing[:5])}{' …' if len(missing) > 5 else ''} (taso tai fid on "
                "muuttunut)."
            )
        tip = [entry.text]
        if entry.rule_id:
            tip.append(f"Sääntö {entry.rule_id}.")
        if entry.theme:
            tip.append(f"Teema: {entry.theme}.")
        if entry.features:
            tip.append("Kohteet: " + ", ".join(f"{t.layer}/{t.fid}" for t in entry.features[:12]))
        rows.append(FeedbackRow(text.strip(), "\n".join(tip), selection, tuple(missing), entry.severity, n))
    return rows


def _has_fid(fids: set, fid: int | str) -> bool:
    return fid in fids or str(fid) in {str(f) for f in fids}


def _age(start: datetime, end: datetime) -> str:
    seconds = (end - start).total_seconds()
    if seconds < 0:
        return ""
    if seconds < 2 * 3600:
        return _count(max(1, round(seconds / 60)), "minuutti", "minuuttia")
    if seconds < 2 * 86400:
        return _count(round(seconds / 3600), "tunti", "tuntia")
    return _count(round(seconds / 86400), "päivä", "päivää")


def feedback_text(item: Feedback | None, handover: Handover | None, why_not: str = "") -> str:
    """The lines above the rows: when the feedback was given, from which plan, and its age
    relative to the planner's handover ("" = no feedback)."""
    if item is None:
        return why_not
    lines = [
        f"Havainnot {fi_time(item.created)}: {feedback_count_text(item)}."
        + (f" Koottu kaava: {Path(item.plan_file).name}." if item.plan_file else "")
    ]
    created = datetime.fromisoformat(item.created)
    if not item.handover:
        lines.append(
            "Kokoaja yhdisti projektin, jota ei ollut luovutettu tai joka oli tallennettu luovutuksen jälkeen."
        )
    elif handover is not None and handover.time == item.handover:
        age = _age(datetime.fromisoformat(item.handover), created)
        lines.append(
            f"Havainnot koskevat nykyistä luovutustasi ({fi_time(item.handover)})"
            + (f"; ne annettiin {age} luovutuksen jälkeen." if age else ".")
        )
        if handover.changed_after:
            lines.append(
                "Olet muuttanut projektia luovutuksen jälkeen: osa havainnoista voi olla jo korjattu."
            )
    elif handover is not None and datetime.fromisoformat(handover.time) > datetime.fromisoformat(
        item.handover
    ):
        lines.append(
            f"Havainnot koskevat aiempaa luovutusta ({fi_time(item.handover)}). Olet luovuttanut projektin sen "
            f"jälkeen ({fi_time(handover.time)}): osa havainnoista voi olla jo korjattu."
        )
    else:
        lines.append(f"Havainnot koskevat luovutusta {fi_time(item.handover)}.")
    return "\n".join(lines)


def message_text(item: Feedback | None) -> str:
    """*Palaute kokoajalta*: the assembler's own text ("" = none)."""
    if item is None:
        return ""
    if not item.message:
        return f"Kokoaja ei kirjoittanut palautetta ({fi_time(item.created)}); havainnot ovat alla."
    return f"{fi_time(item.created)}:\n{item.message}"


def feedback_notice(item: Feedback | None, handover: Handover | None) -> str:
    """The message bar when a theme project is opened: the assembler has sent something newer
    than the planner's handover ("" = nothing new)."""
    if item is None:
        return ""
    if handover is not None and datetime.fromisoformat(item.created) <= datetime.fromisoformat(handover.time):
        return ""
    counts = feedback_count_text(item)
    return "Kokoajalta on " + ("palaute ja havainnot" if item.message else "havainnot") + f": {counts}."


# --------------------------------------------------------------------------------------
# Uusi, Avaa… and Tallenna (ADR-0030 3.12, part S6): what is saved or opened, and the preview

SAVE_PROJECT = "projekti"
SAVE_SETTINGS = "asetukset"  # Tallenna vain asetukset / Avaa vain asetukset
SETTINGS_FILE_SUFFIXES = (".yaml", ".yml")


@dataclass
class SaveChoice:
    """The answer of the save dialog: the file, what is saved and, in a theme project, the
    handover (*Valmis kokoajalle* and the note to the assembler, K-10 a)."""

    path: Path
    what: str = SAVE_PROJECT
    ready: bool = False
    note: str = ""


@dataclass
class OpenChoice:
    """The answer of the open dialog: the file and what is taken from it."""

    path: Path
    what: str = SAVE_PROJECT


def is_settings_file(path: Path | str) -> bool:
    return Path(path).suffix.lower() in SETTINGS_FILE_SUFFIXES


def open_what(path: Path | str, chosen: str) -> str:
    """A settings file opens only as settings; a project as chosen."""
    return SAVE_SETTINGS if is_settings_file(path) else chosen


def save_target(path: Path | str, what: str) -> Path:
    """The file written: ``.kma.json`` for a project, ``.yaml`` for settings (added unless the
    name has it; a project's suffix becomes the other's)."""
    from kaavamaaraysavustaja.core.recovery import PROJECT_SUFFIX

    path = Path(path)
    name = path.name
    suffix = path.suffix.lower()
    if what == SAVE_SETTINGS:
        if suffix in SETTINGS_FILE_SUFFIXES:  # Qt's dialog may give x.kma.yaml when switched
            stem = name[: -len(suffix)]
            return path.with_name(stem.removesuffix(".kma") + name[-len(suffix) :])
        return path.with_name(name.removesuffix(PROJECT_SUFFIX).removesuffix(".json") + ".yaml")
    if name.endswith(PROJECT_SUFFIX):
        return path
    if suffix in SETTINGS_FILE_SUFFIXES:
        name = name[: -len(suffix)]
    return path.with_name(name.removesuffix(".json").removesuffix(".kma") + PROJECT_SUFFIX)


def _file_time(path: Path) -> str:
    try:
        return fi_time(datetime.fromtimestamp(path.stat().st_mtime).replace(microsecond=0))
    except OSError:
        return NONE


def _project_preview(project: ConversionProject, path: Path) -> list[str]:
    role = project_role(project)
    meta = project.meta
    versions = f"Lisäosa {meta.assistant_version or NONE}, tietopohja {meta.knowledge_version or NONE}."
    source = project.plan_source
    if role == TEXT_ROLE:
        groups = sum(1 for u in project.units if u.proposal is not None)
        return [
            "Tekstimuunnos",
            f"Otsikko: {meta.title or NONE}",
            f"Kaavamääräysryhmiä: {groups}",
            versions,
        ]
    name = project.plan.name if project.plan is not None and project.plan.name else ""
    name = name or str((source.plan.get("nimi") if source is not None else "") or "")
    if role == ASSEMBLY_ROLE:
        merged = source.merged_from if source is not None else []
        lines = ["Koottu kaava", f"Kaava: {name or NONE}", f"Teemaprojekteja: {len(merged)}"]
        lines += [f"  {Path(m.file).name}: {', '.join(m.themes) or NONE}" for m in merged]
        return lines + [versions]
    themes = [t.name for t in (source.themes if source is not None else []) if t.name]
    lines = [
        "Teemaprojekti",
        f"Teemat: {', '.join(themes) or NONE}",
        "Muunnettu." if project.plan is not None else "Ei vielä muunnettu.",
    ]
    handover = source.handover if source is not None else None
    lines.append(f"Luovutus: {handover_state(source)}")
    if handover is not None:
        lines.append(f"Muistiinpano kokoajalle: {handover.note or NO_NOTE}")
        summary = handover_summary(handover.readiness)
        if summary:
            lines.append(f"Valmius luovutettaessa: {summary}")
    if path.name.endswith(".kma.json"):
        item, _ = read_feedback(path)
        if item is not None:
            message = " ".join(item.message.split())
            if message:
                short = message if len(message) <= NOTE_LENGTH else message[: NOTE_LENGTH - 1].rstrip() + "…"
                lines.append(f"Palaute kokoajalta: {short}")
            lines.append(f"Havainnot kokoajan työkalusta: {feedback_count_text(item)}")
    return lines + [versions]


def preview_lines(path: Path | str | None) -> list[str]:
    """The preview of the open dialog: what the file is (theme project, assembled plan, text
    conversion, recovery file or settings), its themes, when saved and handed over, the planner's
    note, the readiness and the assembler's feedback and findings. Never raises."""
    from kaavamaaraysavustaja.core import plan, recovery

    if path is None or not Path(path).is_file():
        return []
    path = Path(path)
    try:
        if is_settings_file(path):
            settings = plan.settings_from_yaml(path)
            return [
                "Kaavan asetukset",
                f"Sisältö: {plan.settings_parts_text(settings) or 'ei tunnettuja osia'}",
                f"Tallennettu: {_file_time(path)}",
            ]
        if path.name.endswith(recovery.RECOVERY_SUFFIX):
            item = recovery.read_recovery(path)
            saved = item.saved_path.name if item.saved_path is not None else "ei tallennettu"
            return [
                f"Palautustiedosto: tallentamattomat muutokset ({saved})",
                f"Kirjoitettu: {fi_time(item.written.replace(microsecond=0))}",
            ] + _project_preview(item.project, path)
        if not path.name.endswith(".json"):
            return ["Ei projekti- eikä asetustiedosto."]
        project = ConversionProject.load(path)
    except Exception as error:  # noqa: BLE001 - the preview tells, never fails
        return [f"Ei luettavissa: {error}"]
    kind, *rest = _project_preview(project, path)
    return [kind, f"Tallennettu: {_file_time(path)}", *rest]
