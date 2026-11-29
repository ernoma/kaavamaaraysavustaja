"""Ryhti–code list conflicts (ADR-0024): what the user is told, and Syke against the local check.

A conflict is a form that Ryhti's validation service accepts although the national code list
rules it out (or the other way round). The assistant follows Ryhti and tells the user clearly.
Known conflicts are data (``knowledge/ryhti/ristiriidat.yaml``); a rule case with the severity
``ristiriita`` names one of them (:class:`~kaavamaaraysavustaja.core.model.RuleResult`
``conflict``). A conflict is not an error, a warning or a note and does not block the export.

:func:`compare_with_syke` sets the answer of Syke's validation service against the local
rules: the same, a known conflict, or an unknown difference with a suggested addition to the
list. The dock, the report and ``kma validate`` only show what this module returns.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from kaavamaaraysavustaja.core.model import GroupProposal, RuleResult
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase, rule_key

CONFLICT_FILE = "knowledge/ryhti/ristiriidat.yaml"
TITLE = "Ryhdin ja koodiston ristiriita"
EXPLANATION = (
    "Ryhti hyväksyy muodon, jonka kansallinen koodisto rajaa pois. Avustaja noudattaa Ryhtiä: tämä ei ole "
    "virhe, varoitus eikä huomio, eikä se estä vientiä. Tarkista kohta ja korjaa se, jos koodiston mukainen "
    "muoto sopii."
)
RYHTI_RESULT = {"hyvaksyy": "hyväksyy", "hylkaa": "hylkää"}


def _plain(value: Any) -> str:
    return " ".join(str(value or "").split())


@dataclass(frozen=True)
class ConflictView:
    """One conflict of a group in plain language."""

    id: str  # RK-01 …
    title: str
    message: str  # what the rule found in this group
    explanation: str  # the plain-language message of the known conflict
    ryhti: str  # what Ryhti does, with the test dates
    codelist: str  # what the code list says
    uri: str
    assistant: str  # what the assistant does
    target: str = ""

    def line(self) -> str:
        """One line for the command line, the CSV and the report."""
        where = f" ({self.target})" if self.target else ""
        return f"{self.id} {self.title}{where}: {self.message} {self.explanation}".strip()


def ryhti_text(entry: dict[str, Any]) -> str:
    """``Ryhti hyväksyy (Syken testiympäristö 22.11.2026, 30.11.2026)``."""
    ryhti = entry.get("ryhti") or {}
    dates = sorted({str(t.get("paiva")) for t in ryhti.get("testit") or [] if t.get("paiva")})
    when = ", ".join(_fi_date(d) for d in dates)
    result = RYHTI_RESULT.get(str(ryhti.get("tulos")), str(ryhti.get("tulos") or ""))
    return f"Ryhti {result}" + (f" (Syken testiympäristö {when})" if when else "") + "."


def _fi_date(iso: str) -> str:
    try:
        day = date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{day.day}.{day.month}.{day.year}"


def view_of(kb: KnowledgeBase, result: RuleResult) -> ConflictView:
    entry = kb.conflicts.get(result.conflict) or kb.conflict_for(result.rule_id, result.case) or {}
    codelist = entry.get("koodisto") or {}
    return ConflictView(
        id=str(entry.get("tunnus") or result.conflict or result.rule_id),
        title=_plain(entry.get("otsikko")) or TITLE,
        message=_plain(result.message),
        explanation=_plain(entry.get("viesti")),
        ryhti=ryhti_text(entry) if entry else "",
        codelist=_plain(codelist.get("sanoo")),
        uri=str(codelist.get("uri") or ""),
        assistant=_plain(entry.get("avustaja")),
        target=result.target,
    )


def views(kb: KnowledgeBase, proposal: GroupProposal | None) -> list[ConflictView]:
    return [view_of(kb, r) for r in proposal.conflicts()] if proposal is not None else []


def known(kb: KnowledgeBase) -> list[dict[str, Any]]:
    """The known conflicts in the order of the list."""
    return list(kb.conflicts.values())


# --------------------------------------------------------------------------------------
# Syke's validation against the local check


SAME = "sama"
KNOWN = "tunnettu_ristiriita"
UNKNOWN = "tuntematon_ero"
CHANGED = "ristiriita_muuttunut"


@dataclass
class Difference:
    kind: str  # sama | tunnettu_ristiriita | tuntematon_ero | ristiriita_muuttunut
    text: str
    suggestion: str = ""  # a draft entry for the conflict list (unknown differences)


@dataclass
class SykeComparison:
    """Syke's answer for one group set against the local rules."""

    differences: list[Difference] = field(default_factory=list)

    @property
    def agrees(self) -> bool:
        return all(d.kind in (SAME, KNOWN) for d in self.differences)

    @property
    def unknown(self) -> list[Difference]:
        return [d for d in self.differences if d.kind in (UNKNOWN, CHANGED)]

    def lines(self) -> list[str]:
        return [d.text for d in self.differences]


def compare_with_syke(
    kb: KnowledgeBase,
    proposal: GroupProposal,
    findings: Iterable[Any],
    status: int,
    *,
    title: str = "",
    on: date | None = None,
) -> SykeComparison:
    """``findings``: Syke's regulation-level findings (``rule`` and ``message``, see
    :class:`~kaavamaaraysavustaja.validation.syke_public_api.SykeFinding`).

    Only local errors that rest on a Ryhti rule are compared (R-19, the source text, is the
    assistant's own principle). A Syke finding that no local error explains, or a local error
    that Syke does not return, is an unknown difference: the comparison suggests an addition to
    the conflict list (or a rule). A known conflict that Syke now rejects has changed.
    """
    on = on or date.today()
    found = list(findings)
    syke = {rule_key(f.rule): f for f in found}
    out = SykeComparison()
    explained: set[str] = set()
    for error in proposal.results("virhe"):
        if not error.ryhti_rules:
            continue
        keys = {rule_key(r) for r in error.ryhti_rules}
        hits = keys & set(syke)
        if hits:
            explained |= hits
            out.differences.append(
                Difference(
                    SAME, f"Sama tulos: {error.rule_id} virhe, ja Syke hylkää ({', '.join(sorted(hits))})."
                )
            )
        elif status in (200, 422):
            out.differences.append(
                Difference(
                    UNKNOWN,
                    f"Tuntematon ero: paikallinen tarkistus antaa virheen {error.rule_id} ({_plain(error.message)}), "
                    "mutta Syke ei palauttanut vastaavaa sääntöä. Jos Ryhti hyväksyy muodon, jonka koodisto rajaa "
                    f"pois, lisää tapaus ristiriitaluetteloon ({CONFLICT_FILE}).",
                    _draft(
                        error.rule_id, error.case, "hyvaksyy", sorted(error.ryhti_rules), title, status, on
                    ),
                )
            )
    for conflict in proposal.conflicts():
        entry = kb.conflicts.get(conflict.conflict) or {}
        keys = {rule_key(r) for r in (entry.get("ryhti") or {}).get("saannot") or []}
        rejected = keys & set(syke)
        if rejected:
            explained |= rejected
            out.differences.append(
                Difference(
                    CHANGED,
                    f"Ristiriita {conflict.conflict} on muuttunut: luettelon mukaan Ryhti hyväksyy, mutta Syke hylkää "
                    f"({', '.join(sorted(rejected))}). Päivitä ristiriitaluettelo ({CONFLICT_FILE}) ja tee "
                    "tapauksesta virhe.",
                    _draft(conflict.rule_id, conflict.case, "hylkaa", sorted(rejected), title, status, on),
                )
            )
        else:
            out.differences.append(
                Difference(
                    KNOWN,
                    f"Tunnettu ristiriita {conflict.conflict}: Syke hyväksyy, kuten luettelossa, vaikka koodisto "
                    "rajaa muodon pois.",
                )
            )
    for key, finding in syke.items():
        if key in explained:
            continue
        message = kb.ryhti_message(finding.rule) or _plain(finding.message)
        out.differences.append(
            Difference(
                UNKNOWN,
                f"Tuntematon ero: Syke hylkää ({finding.rule}: {message}), mutta paikallinen tarkistus ei "
                "huomannut. Lisää tarkistussääntö tai, jos koodisto sallii muodon, tapaus ristiriitaluetteloon "
                f"({CONFLICT_FILE}).",
                _draft("", "", "hylkaa", [finding.rule], title, status, on),
            )
        )
    if not out.differences:
        out.differences.append(Difference(SAME, "Syke ja paikallinen tarkistus ovat samaa mieltä."))
    return out


def _draft(
    rule_id: str, case: str, result: str, ryhti_rules: list[str], title: str, status: int, on: date
) -> str:
    """A draft entry for ``ristiriidat.yaml`` (the developer completes and checks it)."""
    lines = [
        "- tunnus: RK-??",
        "  otsikko: ''  # täydennä",
        f"  saanto: {rule_id or 'R-??  # uusi tai muutettava sääntö'}",
        f"  tapaus: {case or '??'}",
        "  ryhti:",
        f"    tulos: {result}",
        f"    saannot: [{', '.join(ryhti_rules)}]",
        "    testit:",
        f"      - paiva: {on.isoformat()}",
        f"        tapaus: {title or 'ryhmä'}",
        f"        tulos: HTTP {status}",
        "  koodisto: { uri: '', sanoo: '' }  # koodin URI ja kuvauksen kohta",
        "  avustaja: ''",
        "  viesti: ''",
    ]
    return "\n".join(lines)
