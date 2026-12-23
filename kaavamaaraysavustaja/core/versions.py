"""The user's version of a regulation group (ADR-0022, plan ``suunnitelma_kaavamaaraysryhman_muokkaus.md``).

Arho saves the whole regulation group the user sees in its form. The assistant does the same:
the user's version (:class:`UserVersion`) is the edited group – title, letter code, type and
geometry, the regulations in order with their values, additional information and verbal
regulation types. The verbal text is never stored in the version, only its span in the source
text, so the text always comes from the source (R-19).

On a re-run the assistant converts and asks as before; its proposal is kept for comparison
(``SourceUnit.assistant_proposal``) and the user's version is the result, checked by the rule
engine. If the source text has changed (``source_hash``), the version is not used
automatically: the user decides. If the assistant's proposal has changed since the version was
saved (``proposal_hash``, e.g. a new policy or knowledge base), the dock tells it.

The change lists of versions 0.3.4–0.3.6 (``ConversionProject.edits``) become versions when a
project is opened (:func:`migrate_edits`): the stored proposal already has them applied.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core.model import (
    ConversionProject,
    GroupProposal,
    InterpretationQuestion,
    Rationale,
    Recommendation,
    Regulation,
    SourceUnit,
    UserVersion,
    Value,
)

# The role stored as the author of the dock's decisions and user versions: the primary end user
# (ADR-0027; before 15.12.2026 "paikkatietoasiantuntija", which old projects keep).
USER = "kaavasuunnittelija"
# Questions about the structure of the group: the user's version settles them (the structure is
# the user's). Other questions (numbers in the text, sub-areas, verbal types, recommendations,
# source plans) stay as they are.
STRUCTURE_QUESTIONS = ("K1", "K2", "K5", "K7", "K8")
GEOMETRY_OF_TYPE = {"aluevaraus": ["alue"], "osa-alue": ["alue"], "viiva": ["viiva"], "piste": ["piste"]}
MAIN_USE, SUB_AREA = "paakayttotarkoitus", "osaAlue"
TYPE_TEXT = {"aluevaraus": "aluevaraus", "osa-alue": "osa-alue", "viiva": "viiva", "piste": "piste", "": "–"}

# States of a version for a unit (version_state)
IN_USE, STALE, PROPOSAL_CHANGED = "kaytossa", "vanhentunut", "ehdotus_muuttunut"


def now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _hash(data: Any) -> str:
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def source_hash(unit: SourceUnit) -> str:
    """The source text of the unit (heading, letter code, text): a change makes a version stale."""
    return _hash([unit.kind, unit.heading, unit.letter_code, unit.normalized_text])


def _value_sig(value: Value | None) -> Any:
    if value is None:
        return None
    return [
        value.data_type,
        value.number,
        value.number_max,
        value.unit,
        value.code.uri if value.code else None,
        value.begin,
        value.end,
    ]


def regulation_sig(reg: Regulation) -> list[Any]:
    """What a regulation is (not its key or rationale; verbal text by its span)."""
    text = reg.value is not None and reg.value.data_type == "LocalizedText"
    return [
        reg.type.uri,
        None if text else _value_sig(reg.value),
        [[i.type.uri, _value_sig(i.value)] for i in reg.additional_infos],
        [v.uri for v in reg.verbal_types],
        list(reg.text_span) if reg.text_span else None,
    ]


def structure_sig(proposal: GroupProposal) -> list[Any]:
    return [
        proposal.title,
        proposal.letter_code,
        list(proposal.geometry_types),
        [regulation_sig(r) for r in proposal.regulations],
        [list(r.text_span) if r.text_span else r.text for r in proposal.recommendations],
    ]


def proposal_hash(proposal: GroupProposal | None) -> str:
    return _hash(structure_sig(proposal)) if proposal is not None else ""


def version_sig(version: UserVersion) -> str:
    """The content of a version (for the language model request key and comparisons)."""
    return _hash(
        [
            version.title,
            version.group_letter_code,
            version.group_type,
            version.geometry_types,
            [regulation_sig(r) for r in version.regulations],
            [list(s) for s in version.recommendation_spans],
        ]
    )


# --------------------------------------------------------------------------------------
# Group type (Arho: aluevaraus, osa-alue, viiva, piste)


def group_type_of(proposal: GroupProposal) -> str:
    """The type from the geometry and the main use or sub-area (the user may change it)."""
    geometry = proposal.geometry_types
    if "alue" in geometry:
        infos = {i.type.value for r in proposal.regulations for i in r.additional_infos}
        if MAIN_USE in infos:
            return "aluevaraus"
        return "osa-alue"
    if "viiva" in geometry:
        return "viiva"
    if "piste" in geometry:
        return "piste"
    return ""


def geometry_of(version: UserVersion) -> list[str]:
    return list(GEOMETRY_OF_TYPE.get(version.group_type) or version.geometry_types)


# --------------------------------------------------------------------------------------
# Proposal <-> version


def _strip(reg: Regulation) -> Regulation:
    kept = copy.deepcopy(reg)
    kept.rationale = []
    if kept.value is not None and kept.value.data_type == "LocalizedText" and kept.text_span is not None:
        kept.value = None  # the text is read from the source (R-19)
    return kept


def from_proposal(
    unit: SourceUnit,
    proposal: GroupProposal,
    *,
    assistant: GroupProposal | None = None,
    group_type: str | None = None,
    changes: list[str] | None = None,
    questions: list[InterpretationQuestion] | None = None,
    by: str | None = USER,
    at: str | None = None,
    basis: str = "",
) -> UserVersion:
    """The user's version of what the user sees (``proposal``)."""
    return UserVersion(
        unit_id=unit.id,
        heading=unit.heading or "",
        letter_code=unit.letter_code,
        source_hash=source_hash(unit),
        title=dict(proposal.title),
        group_letter_code=proposal.letter_code,
        group_type=group_type if group_type is not None else group_type_of(proposal),
        geometry_types=list(proposal.geometry_types),
        regulations=[_strip(r) for r in proposal.regulations],
        recommendation_spans=[r.text_span for r in proposal.recommendations if r.text_span],
        questions=copy.deepcopy(questions or []),
        proposal_hash=proposal_hash(assistant),
        changes=list(changes or []),
        by=by,
        at=at or now(),
        basis=basis,
    )


def _text(unit: SourceUnit, span: tuple[int, int] | None) -> str:
    return unit.normalized_text[span[0] : span[1]] if span else ""


def fi_date(at: str | None) -> str:
    try:
        day = datetime.fromisoformat(str(at))
    except ValueError:
        return str(at or "")
    return f"{day.day}.{day.month}.{day.year}"


def to_proposal(unit: SourceUnit, version: UserVersion, assistant: GroupProposal | None) -> GroupProposal:
    """The group of the user's version, with the verbal texts from the source.

    Questions about the structure (K1, K2, K5, K7, K8) are settled by the version; the others
    are the assistant's, and questions the user took from the language model are added.
    """
    base = assistant or GroupProposal(key=f"{unit.id}-ryhma", kind="kaavakohde")
    old = {r.key: r for r in base.regulations}
    regulations = []
    for stored in version.regulations:
        reg = copy.deepcopy(stored)
        if reg.value is None and reg.text_span is not None:
            reg.value = Value("LocalizedText", text={"fin": _text(unit, reg.text_span)})
        same = old.get(reg.key)
        if same is not None and same.type.uri == reg.type.uri:
            reg.rationale = copy.deepcopy(same.rationale)
        regulations.append(reg)
    recommendations = []
    by_span = {r.text_span: r for r in base.recommendations}
    for n, span in enumerate(version.recommendation_spans):
        span = tuple(span)
        rec = copy.deepcopy(by_span.get(span)) or Recommendation(key=f"{unit.id}-suositus-{n}", text={})
        rec.text, rec.text_span = {"fin": _text(unit, span)}, span
        recommendations.append(rec)
    geometry = geometry_of(version)
    questions = []
    for q in copy.deepcopy(base.questions):
        if q.is_open and decision_log.is_verbal_question(q.kind):
            continue  # the types of a user's version are chosen on the Muokkaa tab (ADR-0035)
        # A version saved without a type does not tell it either: the question stays open (ADR-0034).
        if q.is_open and q.kind in STRUCTURE_QUESTIONS and (geometry or q.kind != "K8"):
            ids = [o.id for o in q.options]
            answer = geometry[0] if q.kind == "K8" and geometry and geometry[0] in ids else None
            q.answer = answer or q.recommendation or (ids[0] if ids else "kayttajan_versio")
            q.resolved_by = "kayttaja"
            q.basis = (
                q.basis + " " if q.basis else ""
            ) + "Ratkaistu käyttäjän versiolla: rakenne on käyttäjän."
        questions.append(q)
    kinds = {q.kind for q in questions}
    questions += [copy.deepcopy(q) for q in version.questions if q.kind not in kinds]
    who = f", {version.by}" if version.by else ""
    rationale = [
        Rationale(
            f"Ryhmä on käyttäjän versio (tallennettu {fi_date(version.at)}{who}). Avustajan ehdotus säilyy "
            "vertailuna; Muokkaa-välilehti näyttää eron.",
            "kayttaja",
            "korkea",
        )
    ]
    rationale += [Rationale(change, "kayttaja", "korkea") for change in version.changes]
    if version.basis.strip():
        rationale.append(Rationale(f"Perustelu: {version.basis.strip()}", "kayttaja", "korkea"))
    return GroupProposal(
        key=base.key,
        kind=base.kind,
        title=dict(version.title),
        letter_code=version.group_letter_code,
        geometry_types=geometry,
        category=base.category,
        group_number=base.group_number,
        color_code=base.color_code,
        regulations=regulations,
        recommendations=recommendations,
        rationale=rationale,
        questions=questions,
        confidence="korkea",
        status="muokattu",
    )


# --------------------------------------------------------------------------------------
# Versions of a project


def matches(version: UserVersion, unit: SourceUnit) -> bool:
    return decision_log.targets(version, unit)  # same identification as decisions


def find(versions: Iterable[UserVersion], unit: SourceUnit) -> UserVersion | None:
    return next((v for v in versions if matches(v, unit)), None)


def put(versions: Iterable[UserVersion], version: UserVersion, unit: SourceUnit) -> list[UserVersion]:
    """One version per unit: ``version`` replaces the earlier one of the unit."""
    return [v for v in versions if not matches(v, unit)] + [version]


def without(versions: Iterable[UserVersion], unit: SourceUnit) -> list[UserVersion]:
    return [v for v in versions if not matches(v, unit)]


def unmatched(versions: Iterable[UserVersion], units: list[SourceUnit]) -> list[UserVersion]:
    return [v for v in versions if not any(matches(v, u) for u in units)]


def state(unit: SourceUnit, version: UserVersion | None) -> str | None:
    """kaytossa | vanhentunut (the source text changed) | ehdotus_muuttunut; None = no version."""
    if version is None:
        return None
    if version.source_hash != source_hash(unit):
        return STALE
    if version.proposal_hash and unit.assistant_proposal is not None:
        if proposal_hash(unit.assistant_proposal) != version.proposal_hash:
            return PROPOSAL_CHANGED
    return IN_USE


def confidence(proposal: GroupProposal) -> tuple[str, str]:
    """A user version: high when the rules find no errors or warnings and no question is open."""
    reasons = []
    if proposal.results("virhe"):
        reasons.append(f"{len(proposal.results('virhe'))} virhettä")
    if proposal.results("varoitus"):
        reasons.append(f"{len(proposal.results('varoitus'))} varoitusta")
    if proposal.open_questions():
        reasons.append("avoin tulkintakysymys: " + ", ".join(q.kind for q in proposal.open_questions()))
    if reasons:
        return "matala", "käyttäjän versio; " + "; ".join(reasons)
    return "korkea", "käyttäjän versio; ei virheitä, varoituksia eikä avoimia kysymyksiä"


def migrate_edits(project: ConversionProject) -> None:
    """Format 2–3: the change list becomes user versions (the stored proposal has them applied)."""
    if not project.edits:
        return
    for unit in project.units:
        p = unit.proposal
        if p is None or p.status != "muokattu" or find(project.versions, unit) is not None:
            continue
        if not any(decision_log.targets(e, unit) for e in project.edits):
            continue
        changes = [r.claim for r in p.rationale if r.method == "kayttaja"]
        changes += [r.claim for reg in p.regulations for r in reg.rationale if r.method == "kayttaja"]
        edits_here = [e for e in project.edits if decision_log.targets(e, unit)]
        times = sorted(e.at for e in edits_here if e.at)
        version = from_proposal(
            unit,
            p,
            changes=list(dict.fromkeys(changes)),
            # the author the change list recorded (ADR-0027: old projects keep it)
            by=next((e.by for e in reversed(edits_here) if e.by), USER),
            at=times[-1] if times else None,
            basis="Muunnettu muutosluettelosta (versiot 0.3.4–0.3.6).",
        )
        project.versions.append(version)
    project.edits = []
