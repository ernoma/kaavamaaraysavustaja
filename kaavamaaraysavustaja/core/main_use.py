"""The main use of an area reservation (ADR-0032, part A).

A group of the type *aluevaraus* needs a regulation with the additional information
``paakayttotarkoitus``, whose code belongs to the Aluevaraus hierarchy. This module keeps the
additional information in step with the group type (:func:`fit`) and keeps a question open until
the main use has been chosen (:func:`settle`): saving the group does not close it.
"""

from __future__ import annotations

from collections.abc import Callable

from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core.model import (
    AdditionalInfo,
    InterpretationQuestion,
    QuestionOption,
    Regulation,
    SourceUnit,
)
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

QUESTION = "K17"  # Valitse pääkäyttötarkoitus
NO_CODE = "K5"  # Koodistosta puuttuu sopiva koodi
CODE_QUESTIONS = (NO_CODE, QUESTION, "K1")  # may be answered with a code from the code list
MAIN_USE, SUB_AREA = "paakayttotarkoitus", "osaAlue"
REGULATION_TYPE, INFO_TYPE = "RY_Kaavamaarayslaji", "RY_Kaavamaarayksen_Lisatiedonlaji"
RESERVATION = "aluevaraus"
BASIS = (
    "Aluevarauksella on oltava pääkäyttötarkoitus: kaavamääräyslaji, joka voi olla alueen "
    "pääkäyttötarkoitus. Jos kohde ei ole aluevaraus, vaihda tyyppi Muokkaa-välilehdellä."
)


def has(regulations: list[Regulation], info: str) -> bool:
    return any(i.type.value == info for r in regulations for i in r.additional_infos)


def is_missing(regulations: list[Regulation], group_type: str) -> bool:
    return group_type == RESERVATION and not has(regulations, MAIN_USE)


def _without(regulation: Regulation, *infos: str) -> None:
    regulation.additional_infos = [i for i in regulation.additional_infos if i.type.value not in infos]


def fit(kb: KnowledgeBase, regulations: list[Regulation], group_type: str) -> None:
    """The additional information of the group type: *aluevaraus* has a main use and no
    sub-area, *osa-alue* the reverse, and a line or a point neither (Ryhti, R-08)."""

    def info(value: str) -> AdditionalInfo:
        return AdditionalInfo(edit_log.ref(kb, INFO_TYPE, value))

    if group_type in ("viiva", "piste"):
        for regulation in regulations:
            _without(regulation, MAIN_USE, SUB_AREA)
    elif group_type == "osa-alue":
        for regulation in regulations:
            if has([regulation], MAIN_USE):
                _without(regulation, MAIN_USE, SUB_AREA)
                regulation.additional_infos.insert(0, info(SUB_AREA))
        if regulations and not has(regulations, SUB_AREA):
            target = edit_log.main_regulation(kb, regulations) or regulations[0]
            target.additional_infos.insert(0, info(SUB_AREA))
    elif group_type == RESERVATION:
        found = has(regulations, MAIN_USE)
        for regulation in regulations:
            _without(regulation, SUB_AREA)
            if not found and edit_log.is_reservation(kb, regulation.type):
                regulation.additional_infos.insert(0, info(MAIN_USE))


def complete(
    kb: KnowledgeBase,
    regulations: list[Regulation],
    group_type: str,
    code: str | None,
    key: Callable[[str], str],
) -> list[str]:
    """Fill a missing main use of a user's version: from the codes it has, or with ``code``, the
    answer to the question. Returns what was changed, in plain language."""
    if not is_missing(regulations, group_type):
        return []
    had_sub_area = has(regulations, SUB_AREA)
    fit(kb, regulations, group_type)
    notes = ["Tyyppi on aluevaraus: lisätieto osa-alue poistettiin."] if had_sub_area else []
    if code and is_missing(regulations, group_type):
        ref = edit_log.ref(kb, REGULATION_TYPE, code)
        regulations.insert(0, Regulation(key=key(code), type=ref))
        fit(kb, regulations, group_type)
        notes.append(f"Pääkäyttötarkoitukseksi valittiin {edit_log.code_name(kb, ref)} ({code}).")
    return notes


def question(unit: SourceUnit, option: tuple[str, str] | None = None) -> InterpretationQuestion:
    """*Valitse pääkäyttötarkoitus*; ``option`` is the user's answer (id, text), if any."""
    return InterpretationQuestion(
        id=f"{unit.id}-{QUESTION}",
        kind=QUESTION,
        question=_title(unit),
        options=[QuestionOption(option[0], option[1], "")] if option else [],
        recommendation=None,
        basis=BASIS,
    )


def _title(unit: SourceUnit) -> str:
    return f"Valitse pääkäyttötarkoitus – {' '.join((unit.heading or unit.id).split())}"


def settle(unit: SourceUnit, group_type: str) -> None:
    """Keep the question open while an area reservation has no main use, and only then.

    An open K5 becomes the same question: neither of its options would give a main use."""
    proposal = unit.proposal
    if proposal is None or proposal.kind != "kaavakohde":
        return
    if not is_missing(proposal.regulations, group_type):
        proposal.questions = [q for q in proposal.questions if q.kind != QUESTION or not q.is_open]
        return
    # A K5 that asked for the main use and that a user's version closed is asked again as K17.
    others = [
        q
        for q in proposal.questions
        if q.kind != QUESTION and not (q.kind == NO_CODE and not q.is_open and not q.options)
    ]
    asked = next((q for q in others if q.kind == NO_CODE and q.is_open), None)
    if asked is not None:
        asked.question, asked.options, asked.recommendation = _title(unit), [], None
        asked.basis = BASIS
        proposal.questions = others
        return
    proposal.questions = [question(unit), *others]


def takes_only_reservations(q: InterpretationQuestion) -> bool:
    """The code search of the question is limited to the codes that can be a main use."""
    return q.kind == QUESTION or (q.kind == NO_CODE and not q.options)
