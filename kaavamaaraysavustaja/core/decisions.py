"""Interpretation questions and the decision log (plan 6.10, ADR-0014).

The user's answers come from the settings file (``ratkaisut``) or from an earlier project
(``kma convert --projekti``). Each answer is stored in the project (``decisions``) with its
scope: ``merkinta`` (this unit) or ``projekti`` (all similar units in the project). The scope
*Tampereen linjaus* is a locked policy in the policy library (ADR-0008) and is not set here.

Some answers change the conversion input before the rule-based step (K6 kind, K8 geometry,
K1 reservation vs. sub-area); all of them settle the question (``resolved_by = "kayttaja"``)
and are passed to the language model as resolved items.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from kaavamaaraysavustaja.core import match
from kaavamaaraysavustaja.core.model import (
    ConversionProject,
    Decision,
    InterpretationQuestion,
    QuestionOption,
    SourceUnit,
)

SCOPES = ("merkinta", "projekti")
# K5 (no suitable Katja code) answered with a regulation type the user chose from the national
# code list RY_Kaavamaarayslaji, e.g. "koodi:tyopaikkojenAlue" (feedback P3-01).
CODE_OPTION = "koodi:"


# The uses a sub-area is targeted at, after its code: ``koodi:x|kohdistus:a,b`` (ADR-0036).
TARGETS_MARK = "|kohdistus:"


def chosen_code(option: str | None) -> str | None:
    """``koodi:tyopaikkojenAlue`` → ``tyopaikkojenAlue``; None for other answers."""
    if option and option.startswith(CODE_OPTION):
        return option[len(CODE_OPTION) :].partition(TARGETS_MARK)[0].strip() or None
    return None


ZONE_OPTION = "kehittamisvyohyke"  # a development zone, with ":a,b" the uses it is targeted at


def is_zone(option: str | None) -> bool:
    return bool(option) and (option == ZONE_OPTION or option.startswith(f"{ZONE_OPTION}:"))


def zone_option(targets: Iterable[str] = ()) -> str:
    codes = ",".join(targets)
    return f"{ZONE_OPTION}:{codes}" if codes else ZONE_OPTION


def targets_of(option: str | None) -> tuple[str, ...]:
    """The uses of ``kehittamisvyohyke:a,b`` or ``koodi:x|kohdistus:a,b``."""
    text = ""
    if is_zone(option):
        text = option[len(ZONE_OPTION) + 1 :]
    elif chosen_code(option):
        text = option.partition(TARGETS_MARK)[2]
    return tuple(dict.fromkeys(c.strip() for c in text.split(",") if c.strip()))


SUB_AREA_QUESTION = "K1"  # aluevaraus vai osa-alue; on a sub-area layer its regulation type
AS_SUB_AREA = "laji_osa_alueena"


def current_option(question: InterpretationQuestion, option: str | None) -> str | None:
    """An answer of an earlier version as the option it means now: *aluevaraus* on a sub-area
    layer gave the same code with the additional information *osa-alue*."""
    ids = {o.id for o in question.options}
    if option == "aluevaraus" and option not in ids and AS_SUB_AREA in ids:
        return AS_SUB_AREA
    return option


# K8: the type of the plan object, when the source does not tell it (ADR-0034). The question goes to
# the language model with the options of the model's schema (alue, viiva, piste); the user chooses
# one of these four, the same as the type on the Muokkaa tab. An older answer ``alue`` still works.
TYPE_QUESTION = "K8"
TYPE_OPTIONS = (
    QuestionOption("aluevaraus", "Aluevaraus", "Kaavamääräyslaji on alueen pääkäyttötarkoitus."),
    QuestionOption("osa-alue", "Osa-alue", "Alue aluevarauksen päällä, lisätietona osa-alue."),
    QuestionOption("viiva", "Viiva", "Ei pääkäyttötarkoitusta."),
    QuestionOption("piste", "Piste", "Ei pääkäyttötarkoitusta."),
)
GEOMETRY_OF_ANSWER = {
    "aluevaraus": "alue",
    "osa-alue": "alue",
    "alue": "alue",
    "viiva": "viiva",
    "piste": "piste",
}


def options_of(question: InterpretationQuestion) -> list[QuestionOption]:
    """The options the user chooses from."""
    return list(TYPE_OPTIONS) if question.kind == TYPE_QUESTION else question.options


def answered_type(question: InterpretationQuestion) -> str:
    """aluevaraus | osa-alue | viiva | piste of an answered K8, "" when it does not tell the type."""
    known = question.kind == TYPE_QUESTION and question.answer in {o.id for o in TYPE_OPTIONS}
    return question.answer or "" if known else ""


# K18: the verbal regulation type of a verbal regulation without one (ADR-0035). The first such
# regulation of a group is K18, the second K18.2 …; the answer is e.g. ``lajit:liikenne,melu``.
VERBAL_QUESTION = "K18"
VERBAL_OPTION = "lajit:"


def verbal_kind(number: int) -> str:
    return VERBAL_QUESTION if number == 1 else f"{VERBAL_QUESTION}.{number}"


def is_verbal_question(kind: str) -> bool:
    return kind.split(".")[0] == VERBAL_QUESTION


def verbal_option(codes: Iterable[str]) -> str:
    return VERBAL_OPTION + ",".join(codes)


def chosen_verbal_types(option: str | None) -> list[str]:
    if not option or not option.startswith(VERBAL_OPTION):
        return []
    codes = (c.strip() for c in option[len(VERBAL_OPTION) :].split(","))
    return list(dict.fromkeys(c for c in codes if c))


FIELDS = {
    "kysymys",
    "yksikko",
    "otsikko",
    "tunnus",
    "tyyppi",
    "valinta",
    "laajuus",
    "perustelu",
    "ratkaisija",
    "aika",
}


class DecisionError(ValueError):
    pass


def parse_decisions(items: list[dict[str, Any]] | None) -> list[Decision]:
    """``ratkaisut`` of the settings file → decisions (validated)."""
    decisions = []
    for n, item in enumerate(items or [], 1):
        if not isinstance(item, dict):
            raise DecisionError(f"ratkaisut[{n}] ei ole sanakirja")
        unknown = sorted(set(item) - FIELDS)
        if unknown:
            raise DecisionError(f"ratkaisut[{n}]: tuntemattomat kentät {', '.join(unknown)}")
        scope = str(item.get("laajuus", "merkinta"))
        if scope == "linjaus":
            raise DecisionError(
                f"ratkaisut[{n}]: laajuus 'linjaus' tarkoittaa Tampereen linjausta, joka lukitaan "
                "linjauskirjastossa (knowledge/org/tampere/linjaukset.yaml, ADR-0008). Käytä merkinta tai projekti."
            )
        if scope not in SCOPES:
            raise DecisionError(f"ratkaisut[{n}]: laajuus on merkinta tai projekti, saatiin {scope!r}")
        question = str(item.get("kysymys") or "")
        kind = str(item.get("tyyppi") or (question.rsplit("-", 1)[-1] if "-K" in question else ""))
        unit_id = str(item.get("yksikko") or (question.rsplit("-", 1)[0] if "-K" in question else ""))
        if not kind.startswith("K"):
            raise DecisionError(f"ratkaisut[{n}]: tyyppi (K1–K15) tai kysymys (esim. u004-K1) puuttuu")
        if not (unit_id or item.get("otsikko")):
            raise DecisionError(f"ratkaisut[{n}]: yksikkö, kysymys tai otsikko puuttuu")
        if "valinta" not in item:
            raise DecisionError(f"ratkaisut[{n}]: valinta puuttuu")
        decisions.append(
            Decision(
                question_id=question or f"{unit_id}-{kind}",
                unit_id=unit_id,
                option=str(item["valinta"]),
                scope=scope,
                by=item.get("ratkaisija"),
                at=str(item["aika"]) if item.get("aika") else None,
                basis=str(item.get("perustelu") or ""),
                kind=kind,
                heading=item.get("otsikko"),
                letter_code=item.get("tunnus"),
            )
        )
    return decisions


def decision_item(decision: Decision) -> dict[str, Any]:
    """A decision as an item of ``ratkaisut`` (:func:`parse_decisions` reads it back). A unit is
    identified by its title and letter code, as in a settings file written by hand, so that the
    decision applies to the same title in another plan; K16 (near-same texts) and a unit without
    a title by the unit id."""
    item: dict[str, Any] = {}
    if (decision.kind == "K16" or not decision.heading) and decision.unit_id:
        item["kysymys"] = f"{decision.unit_id}-{decision.kind}"
    item["tyyppi"] = decision.kind
    if decision.heading:
        item["otsikko"] = decision.heading
    if decision.letter_code:
        item["tunnus"] = decision.letter_code
    item["valinta"] = decision.option
    if decision.scope != "merkinta":
        item["laajuus"] = decision.scope
    if decision.basis:
        item["perustelu"] = decision.basis
    if decision.by:
        item["ratkaisija"] = decision.by
    if decision.at:
        item["aika"] = decision.at
    return item


def merge_decisions(older: list[Decision], newer: list[Decision]) -> list[Decision]:
    """Newer answers replace older ones for the same unit and question type."""

    def key(d: Decision) -> tuple:
        return (d.kind, d.heading or "", d.letter_code or "", d.unit_id if not d.heading else "")

    merged = {key(d): d for d in older}
    for d in newer:
        merged[key(d)] = d
    return list(merged.values())


def _fold(text: str | None) -> str:
    return match.fold(text or "")


def _heading_base(kb, heading: str | None) -> str:
    if not heading:
        return ""
    base, _ = match.split_modifiers(kb, heading)
    return _fold(base)


def targets(decision: Decision, unit: SourceUnit) -> bool:
    """Is ``unit`` the unit the decision was made for?"""
    if decision.heading is not None:
        return _fold(decision.heading) == _fold(unit.heading) and (decision.letter_code or None) == (
            unit.letter_code or None
        )
    return decision.unit_id == unit.id


def similar(kb, decision: Decision, origin: SourceUnit | None, unit: SourceUnit) -> bool:
    """Scope ``projekti``: same letter code base (c-1 … c-4), same heading without modifiers or same text."""
    if origin is None:
        return False
    if origin.letter_code and unit.letter_code:
        if match.base_letter_code(origin.letter_code) == match.base_letter_code(unit.letter_code):
            return True
    if origin.heading and _heading_base(kb, origin.heading) == _heading_base(kb, unit.heading):
        return True
    return bool(origin.normalized_text) and origin.normalized_text == unit.normalized_text


@dataclass
class Applicable:
    decision: Decision
    unit: SourceUnit
    via: str  # "merkinta" or "projekti (u004)"


def applicable(kb, decisions: list[Decision], units: list[SourceUnit]) -> list[Applicable]:
    """Decisions per unit; a unit-specific answer wins over a project-wide one."""
    result: dict[tuple[str, str], Applicable] = {}
    for decision in decisions:
        origin = next((u for u in units if targets(decision, u)), None)
        if origin is not None:
            result[(origin.id, decision.kind)] = Applicable(decision, origin, "merkinta")
    for decision in decisions:
        if decision.scope != "projekti":
            continue
        origin = next((u for u in units if targets(decision, u)), None)
        for unit in units:
            if (unit.id, decision.kind) in result or unit is origin:
                continue
            if similar(kb, decision, origin, unit):
                result[(unit.id, decision.kind)] = Applicable(decision, unit, f"projekti ({origin.id})")
    return list(result.values())


def unmatched(decisions: list[Decision], units: list[SourceUnit]) -> list[Decision]:
    return [d for d in decisions if not any(targets(d, u) for u in units)]


def of_similar_groups(kb, decisions: list[Decision], units: list[SourceUnit], kinds) -> list[Applicable]:
    """The answers of ``kinds`` that reach a group only because it is similar (scope ``projekti``)."""
    return [a for a in applicable(kb, decisions, units) if a.via != "merkinta" and a.decision.kind in kinds]


def apply_input_hints(kb, decisions: list[Decision], units: list[SourceUnit]) -> dict[tuple[str, str], str]:
    """Answers that change the input of the rule-based step. Returns ``{(unit id, kind): option}``."""
    answers = {}
    for item in applicable(kb, decisions, units):
        answers[(item.unit.id, item.decision.kind)] = item.decision.option
        geometry = GEOMETRY_OF_ANSWER.get(item.decision.option)
        # A geometry the source tells (a layer, ``@geometria``) is not changed by an answer.
        if item.decision.kind == TYPE_QUESTION and geometry and item.unit.geometry_hint is None:
            item.unit.geometry_hint = geometry
    return answers


def apply_answers(kb, project: ConversionProject, decisions: list[Decision]) -> list[str]:
    """Settle the questions answered by the user. Returns warnings (e.g. unknown option)."""
    warnings = []
    for item in applicable(kb, decisions, project.units):
        proposal = item.unit.proposal
        if proposal is None or is_verbal_question(item.decision.kind):  # verbal_question.settle
            continue
        question = next((q for q in proposal.questions if q.kind == item.decision.kind), None)
        if question is None:
            if item.via == "merkinta":
                warnings.append(
                    f"{item.unit.id} {item.unit.heading}: ratkaisulle {item.decision.kind} ei ole kysymystä"
                )
            continue
        ids = {o.id for o in question.options} | {o.id for o in options_of(question)}
        option = current_option(question, item.decision.option)
        if ids and option not in ids:
            if item.via == "merkinta":  # a similar group without the option stays open
                warnings.append(
                    f"{question.id}: valinta {item.decision.option!r} ei ole vaihtoehto ({', '.join(sorted(ids))})"
                )
            continue
        question.answer = option
        question.resolved_by = "kayttaja" if item.via == "merkinta" else f"kayttaja, {item.via}"
        if item.decision.basis:
            question.basis = (
                question.basis + " " if question.basis else ""
            ) + f"Käyttäjä: {item.decision.basis}"
    return warnings


def record(project: ConversionProject, decisions: list[Decision]) -> None:
    """Store the decision log in the project, with unit identification for re-runs."""
    stored = []
    for d in decisions:
        unit = next((u for u in project.units if targets(d, u)), None)
        stored.append(
            Decision(
                question_id=f"{unit.id}-{d.kind}" if unit else d.question_id,
                unit_id=unit.id if unit else d.unit_id,
                option=d.option,
                scope=d.scope,
                by=d.by,
                at=d.at or datetime.now(UTC).replace(microsecond=0).isoformat(),
                basis=d.basis,
                kind=d.kind,
                heading=d.heading if d.heading is not None else (unit.heading if unit else None),
                letter_code=d.letter_code if d.heading is not None else (unit.letter_code if unit else None),
            )
        )
    project.decisions = stored


def resolved_for_model(question: InterpretationQuestion) -> dict[str, str]:
    return {
        "tyyppi": question.kind,
        "kysymys": question.question,
        "ratkaisu": question.answer or "",
        "ratkaisija": question.resolved_by or "",
    }


def template(project: ConversionProject) -> str:
    """A settings-file template (``ratkaisut``) of the open questions, for the user to fill in."""
    lines = [
        "# Avoimet tulkintakysymykset: kopioi tarvittavat ratkaisut asetustiedostoon (kma convert --asetukset)",
        "# tai aja muunnos uudelleen: kma convert <syöte> --projekti <tämä projekti> --asetukset <tiedosto>.",
        "# laajuus: merkinta (vain tämä yksikkö) tai projekti (kaikki samankaltaiset tässä projektissa).",
        "ratkaisut:",
    ]
    count = 0
    for unit in project.units:
        if not unit.proposal:
            continue
        for q in unit.proposal.open_questions():
            count += 1
            options = ", ".join(f"{o.id} = {o.description}" for o in options_of(q)) or (
                f"{VERBAL_OPTION}<koodi>[,<koodi>]" if is_verbal_question(q.kind) else "vapaa valinta"
            )
            lines += [
                "",
                f"## {q.question}",
                f"##   vaihtoehdot: {options}",
                f"##   suositus: {q.recommendation or '–'}",
                f"# - kysymys: {q.id}",
                f"#   otsikko: {_yaml_str(unit.heading)}",
                f"#   tunnus: {_yaml_str(unit.letter_code)}",
                f"#   tyyppi: {q.kind}",
                f"#   valinta: {q.recommendation or ''}",
                "#   laajuus: merkinta",
                "#   perustelu: ''",
            ]
    if not count:
        lines.append("# (ei avoimia kysymyksiä)")
    return "\n".join(lines) + "\n"


def _yaml_str(value: str | None) -> str:
    if value is None:
        return "null"
    return '"' + value.replace('"', '\\"') + '"'
