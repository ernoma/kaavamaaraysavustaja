"""Language model suggestions for a group the user edited (ADR-0022, prompt v4).

The model gets the user's version as a confirmed structure (:func:`user_version_view`). Its
answer does not replace the version: :func:`derive` compares the model's group with the user's
and makes each difference a suggestion (:class:`ModelSuggestion`) – a missing additional
information, a verbal regulation type, a regulation, an interpretation question, or a note
when the model left out something the user has. The user takes suggestions into use one by one
(:func:`accept`), which changes the group being edited; saving it saves the version.

The answer format is the same as for other groups (code values only), so numbers, ranges and
periods stay the user's.
"""

from __future__ import annotations

import copy
import hashlib
from typing import Any

from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core.model import (
    AdditionalInfo,
    CodeRef,
    GroupProposal,
    InterpretationQuestion,
    ModelSuggestion,
    Regulation,
    SourceUnit,
    UserVersion,
    Value,
)
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase
from kaavamaaraysavustaja.knowledge.codelists import (
    ADDITIONAL_INFO_TYPE,
    REGULATION_TYPE,
    VERBAL_REGULATION_TYPE,
)

TEXT_PREVIEW = 80


# --------------------------------------------------------------------------------------
# The user's version in the request


def _value_text(kb: KnowledgeBase, value: Value | None) -> str | None:
    if value is None:
        return None
    if value.code is not None:
        return value.code.value
    return edit_log.amount_text(value) or None


def user_version_view(
    kb: KnowledgeBase, unit: SourceUnit, proposal: GroupProposal, version: UserVersion | None
) -> dict[str, Any]:
    """The user's version for the task (Finnish keys like the rest of the task)."""
    regulations = []
    for reg in proposal.regulations:
        item: dict[str, Any] = {"laji": reg.type.value}
        if reg.value is not None and reg.value.data_type != "LocalizedText":
            item["arvo"] = _value_text(kb, reg.value)
        item["lisatiedot"] = [
            {"laji": i.type.value, **({"arvo": _value_text(kb, i.value)} if i.value else {})}
            for i in reg.additional_infos
        ]
        if reg.verbal_types or edit_log.is_verbal_code(kb, reg.type):
            item["sanallisen_lajit"] = [v.value for v in reg.verbal_types]
        if reg.text_span:
            start, end = reg.text_span
            text = unit.normalized_text[start:end]
            short = text if len(text) <= TEXT_PREVIEW else text[:TEXT_PREVIEW].rstrip() + " …"
            item["teksti"] = f"lähdetekstin merkit {start}–{end}: {short}"
        regulations.append(item)
    return {
        "otsikko": proposal.title.get("fin"),
        "kirjaintunnus": proposal.letter_code,
        "tyyppi": (version.group_type if version else "") or None,
        "geometria": list(proposal.geometry_types),
        "maaraykset": regulations,
        "suositukset": [
            f"lähdetekstin merkit {r.text_span[0]}–{r.text_span[1]}"
            for r in proposal.recommendations
            if r.text_span
        ],
    }


# --------------------------------------------------------------------------------------
# Deriving suggestions from the model's group


def _id(*parts: Any) -> str:
    return hashlib.sha256("/".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:12]


def _info_key(info: AdditionalInfo) -> tuple[str, str | None]:
    return info.type.uri, info.value.code.uri if info.value and info.value.code else None


def _structural(kb: KnowledgeBase, proposal: GroupProposal) -> list[Regulation]:
    """Regulations that are not plain verbal ones (also quantities and restrictions)."""
    return [r for r in proposal.regulations if not edit_log.is_verbal(kb, r)]


def _info_text(kb: KnowledgeBase, info: AdditionalInfo) -> str:
    text = f"”{edit_log.code_name(kb, info.type)}” ({info.type.value})"
    if info.value and info.value.code:
        text += f" arvolla ”{edit_log.code_name(kb, info.value.code)}” ({info.value.code.value})"
    return text


def _reg_text(kb: KnowledgeBase, ref: CodeRef) -> str:
    return f"”{edit_log.code_name(kb, ref)}” ({ref.value})"


def derive(
    kb: KnowledgeBase,
    unit: SourceUnit,
    user: GroupProposal,
    proposed: GroupProposal,
    *,
    model: str = "",
    rejected: int = 0,
) -> list[ModelSuggestion]:
    """The differences between the model's group (``proposed``) and the user's version
    (``user``), as suggestions. Suggestions dismissed or taken earlier (same id) keep their state.
    """
    model_name = model
    earlier = {s.id: s.state for s in unit.suggestions}
    out: list[ModelSuggestion] = []

    def add(suggestion: ModelSuggestion) -> None:
        suggestion.state = earlier.get(suggestion.id, "avoin")
        suggestion.model = model_name
        out.append(suggestion)

    mine = {r.type.uri: r for r in _structural(kb, user)}
    theirs = _structural(kb, proposed)
    for reg in theirs:
        own = mine.get(reg.type.uri)
        if own is None:
            infos = ", ".join(_info_text(kb, i) for i in reg.additional_infos)
            add(
                ModelSuggestion(
                    _id("kaavamaarays", reg.type.uri),
                    "kaavamaarays",
                    f"Lisää kaavamääräys {_reg_text(kb, reg.type)}"
                    + (f" lisätiedoin {infos}" if infos else "")
                    + ".",
                    regulation=reg.type,
                    infos=copy.deepcopy(reg.additional_infos),
                )
            )
            continue
        have = {_info_key(i) for i in own.additional_infos}
        for info in reg.additional_infos:
            if _info_key(info) in have:
                continue
            add(
                ModelSuggestion(
                    _id("lisatieto", reg.type.uri, *_info_key(info)),
                    "lisatieto",
                    f"Lisää lisätieto {_info_text(kb, info)} kaavamääräykseen {_reg_text(kb, reg.type)}.",
                    regulation=reg.type,
                    info=info.type,
                    value=info.value.code if info.value and info.value.code else None,
                )
            )
    proposed_types = {r.type.uri for r in theirs}
    for reg in _structural(kb, user):
        if reg.type.uri not in proposed_types and not edit_log.is_quantity(kb, reg):
            add(
                ModelSuggestion(
                    _id("huomautus", reg.type.uri),
                    "huomautus",
                    f"Kielimalli ei ehdottanut kaavamääräystä {_reg_text(kb, reg.type)}, joka on versiossasi. "
                    "Tarkista se; perustelut ovat kielimallin perusteluissa.",
                    regulation=reg.type,
                )
            )
    user_texts = [r for r in user.regulations if r.text_span and edit_log.is_verbal_code(kb, r.type)]
    have_verbal = {v.uri for r in user_texts for v in r.verbal_types}
    model_verbal = [
        v for r in proposed.regulations if edit_log.is_verbal_code(kb, r.type) for v in r.verbal_types
    ]
    for verbal in dict.fromkeys(model_verbal):
        if user_texts and verbal.uri not in have_verbal:
            add(
                ModelSuggestion(
                    _id("sanallisen_laji", verbal.uri),
                    "sanallisen_laji",
                    f"Lisää sanallisen määräyksen laji {_reg_text(kb, verbal)}.",
                    verbal=verbal,
                )
            )
    kinds = {q.kind for q in user.questions}
    for q in proposed.questions:
        if q.kind in kinds or not q.is_open or decision_log.is_verbal_question(q.kind):
            continue
        add(
            ModelSuggestion(
                _id("kysymys", q.kind, q.question),
                "kysymys",
                f"Kielimalli nostaa tulkintakysymyksen: {q.question}",
                question=copy.deepcopy(q),
            )
        )
    if rejected:
        add(
            ModelSuggestion(
                _id("lainaukset", rejected),
                "huomautus",
                f"Kielimallin perusteluista {rejected} hylättiin, koska lainaus ei löydy lähdetekstistä.",
            )
        )
    return out


# --------------------------------------------------------------------------------------
# Taking a suggestion into use


class SuggestionError(ValueError):
    pass


def accept(
    kb: KnowledgeBase, proposal: GroupProposal, suggestion: ModelSuggestion, make_key
) -> list[InterpretationQuestion]:
    """Make the suggestion in ``proposal`` (mutated). Returns questions to add to the version."""
    if suggestion.kind == "huomautus":
        raise SuggestionError("Huomautus on tiedoksi; sitä ei oteta käyttöön.")
    if suggestion.kind == "kysymys":
        return [copy.deepcopy(suggestion.question)] if suggestion.question else []
    if suggestion.kind == "sanallisen_laji":
        targets = [r for r in proposal.regulations if r.text_span and edit_log.is_verbal_code(kb, r.type)]
        if not targets:
            raise SuggestionError("Ryhmässä ei ole sanallista määräystä, jolle lajin voisi antaa.")
        for reg in targets:
            if suggestion.verbal and suggestion.verbal.uri not in {v.uri for v in reg.verbal_types}:
                reg.verbal_types.append(
                    CodeRef(suggestion.verbal.uri, kb.codelist_version(VERBAL_REGULATION_TYPE))
                )
        return []
    if suggestion.kind == "kaavamaarays":
        if any(r.type.uri == suggestion.regulation.uri for r in proposal.regulations):
            raise SuggestionError("Kaavamääräys on jo ryhmässä.")
        last = max(
            (n for n, r in enumerate(proposal.regulations) if not edit_log.is_verbal(kb, r)), default=-1
        )
        proposal.regulations.insert(
            last + 1,
            Regulation(
                key=make_key(suggestion.regulation.value),
                type=CodeRef(suggestion.regulation.uri, kb.codelist_version(REGULATION_TYPE)),
                additional_infos=copy.deepcopy(suggestion.infos),
            ),
        )
        return []
    target = next(
        (r for r in proposal.regulations if r.type.uri == (suggestion.regulation or CodeRef("")).uri), None
    )
    if target is None or suggestion.info is None:
        raise SuggestionError("Kaavamääräystä, johon lisätieto kuuluu, ei ole ryhmässä.")
    value = None
    if suggestion.value is not None:
        value = Value(
            "Code", code=CodeRef(suggestion.value.uri, kb.codelist_version(suggestion.value.codelist))
        )
    info = AdditionalInfo(CodeRef(suggestion.info.uri, kb.codelist_version(ADDITIONAL_INFO_TYPE)), value)
    if _info_key(info) in {_info_key(i) for i in target.additional_infos}:
        raise SuggestionError("Lisätieto on jo kaavamääräyksessä.")
    target.additional_infos.append(info)
    return []


def applies(kb: KnowledgeBase, proposal: GroupProposal, suggestion: ModelSuggestion) -> bool:
    """Is the suggestion still a difference to ``proposal`` (not already made)?"""
    trial = copy.deepcopy(proposal)
    try:
        before = repr(trial.regulations)
        questions = accept(kb, trial, suggestion, lambda code: f"koe-{code}")
    except SuggestionError:
        return False
    if suggestion.kind == "kysymys":
        return bool(questions) and questions[0].kind not in {q.kind for q in proposal.questions}
    return repr(trial.regulations) != before
