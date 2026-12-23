"""The question *Valitse sanallisen määräyksen laji* (ADR-0035, part B).

Ryhti requires a verbal regulation type of every verbal regulation (R-03). When the vocabulary
finds none, the user is asked, one question for each regulation without a type. The questions
follow from the regulations (:func:`settle`), so a type from any source closes them. They are the
card's only: the language model's request does not have them. A group the user has edited is the
user's structure: its types are chosen on the Muokkaa tab.
"""

from __future__ import annotations

from collections.abc import Iterable

from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core.model import (
    Decision,
    GroupProposal,
    InterpretationQuestion,
    Regulation,
    SourceUnit,
)
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

CODELIST = "RY_Sanallisen_Kaavamaarayksen_Laji"
TITLE = "Valitse sanallisen määräyksen laji"
BASIS = (
    "Ryhti vaatii sanalliselta määräykseltä lajin. Laji on luokittelua, eikä määräyksen teksti muutu. Voit "
    "valita useita."
)

Answers = dict[tuple[str, str], decision_log.Applicable]


def numbered(kb: KnowledgeBase, proposal: GroupProposal) -> list[tuple[str, int, Regulation]]:
    """(question type, index, regulation) of the regulations that need a verbal type."""
    verbal = [(n, r) for n, r in enumerate(proposal.regulations) if edit_log.is_verbal_code(kb, r.type)]
    return [(decision_log.verbal_kind(i), n, r) for i, (n, r) in enumerate(verbal, 1)]


def regulation_of(kb: KnowledgeBase, proposal: GroupProposal, kind: str) -> Regulation | None:
    return next((r for k, _n, r in numbered(kb, proposal) if k == kind), None)


def answers_of(kb: KnowledgeBase, decisions: Iterable[Decision], units: list[SourceUnit]) -> Answers:
    chosen = [d for d in decisions if decision_log.is_verbal_question(d.kind)]
    return {(a.unit.id, a.decision.kind): a for a in decision_log.applicable(kb, chosen, units)}


def _usable(kb: KnowledgeBase, option: str | None) -> list[str]:
    usable = {code.value for code in kb.index.usable_codes(CODELIST)}
    return [c for c in decision_log.chosen_verbal_types(option) if c in usable]


def settle(kb: KnowledgeBase, unit: SourceUnit, answers: Answers | None = None) -> None:
    """The answers to the regulations without a type, and a question for each one still without."""
    proposal = unit.proposal
    if proposal is None:
        return
    asked = {q.kind: q for q in proposal.questions if decision_log.is_verbal_question(q.kind)}
    questions = [q for q in proposal.questions if q.kind not in asked]
    if proposal.kind == "ei_maarays" or proposal.status == "muokattu":
        proposal.questions = [*questions, *(q for q in asked.values() if not q.is_open)]
        return
    for kind, _n, regulation in numbered(kb, proposal):
        earlier = asked.get(kind)
        if regulation.verbal_types:
            if earlier is not None and not earlier.is_open:
                questions.append(earlier)
            continue
        question = InterpretationQuestion(
            id=f"{unit.id}-{kind}",
            kind=kind,
            question=f"{TITLE} – {' '.join((unit.heading or unit.id).split())}",
            basis=BASIS,
        )
        item = (answers or {}).get((unit.id, kind))
        option = item.decision.option if item else earlier.answer if earlier else None
        codes = _usable(kb, option)
        if codes:
            regulation.verbal_types = [edit_log.ref(kb, CODELIST, code) for code in codes]
            question.answer = decision_log.verbal_option(codes)
            if item is None:
                question.resolved_by = earlier.resolved_by
            else:
                question.resolved_by = "kayttaja" if item.via == "merkinta" else f"kayttaja, {item.via}"
                if item.decision.basis:
                    question.basis += f" Käyttäjä: {item.decision.basis}"
        questions.append(question)
    proposal.questions = questions
