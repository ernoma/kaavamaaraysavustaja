"""The roles of the panels (ADR-0029): which panel a project belongs to, the readiness of a theme
project and its handover to the assembler. No QGIS here (rule 1); the panels
(``plugin/theme_project_panel.py``) only show what these return.

Readiness (``readiness``) is the theme project's checklist before the handover (plan chapter
5.2, step 5 Luovutus). It is advisory (K-9): ✖ does not prevent the handover. Each item names
the step of the panel where it is fixed. The handover (``model.Handover``, format 12) keeps the
list as it was, so the assembler sees it without opening the project.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from kaavamaaraysavustaja.core.model import ConversionProject, Handover, PlanSource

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
