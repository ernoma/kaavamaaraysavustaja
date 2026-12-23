"""Editing a regulation group in the dock like Arho's regulation group form (ADR-0022).

The *Muokkaa* tab of the dock shows the group as Arho's form does, one part below the other
in the narrow dock: the group (title, letter code, type), the regulations as cards with their
additional information and values, the verbal regulations with their text locked and their
verbal regulation types, the recommendations (locked), the search to add a regulation, the
live check and the difference to the assistant's proposal.

The user edits a :class:`Draft` (a copy of the group). Every change runs the rule engine
(:func:`view`); *Tallenna muutokset* saves the draft as the user's version (:func:`save`) and
the result shows at once, without a re-run. *Peru* drops the draft, *Palauta ehdotus*
(:func:`restore`) removes the version. Language model suggestions (:mod:`suggestions`) are
taken into the draft one by one.

All logic is here and tested without QGIS; ``plugin/dock.py`` only builds the widgets.
"""

from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass, field, replace
from typing import Any

from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core import main_use, match
from kaavamaaraysavustaja.core import suggestions as suggestion_log
from kaavamaaraysavustaja.core import versions as versions_log
from kaavamaaraysavustaja.core.edits import EditError
from kaavamaaraysavustaja.core.model import (
    AdditionalInfo,
    CodeRef,
    ConversionProject,
    GroupProposal,
    InterpretationQuestion,
    Regulation,
    RuleResult,
    SourceUnit,
    Value,
    group_name,
)
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase
from kaavamaaraysavustaja.knowledge.codelists import (
    ADDITIONAL_INFO_TYPE,
    REGULATION_TYPE,
    VERBAL_REGULATION_TYPE,
    Code,
)

__all__ = ["EditError"]

VALUE_KIND = {"RY_Kaavamaarayslaji": "kaavamääräyslaji"}
INPUT_TEXT = {"luku": "luku", "desimaali": "desimaaliluku", "arvovali": "arvoväli", "aikavali": "aikaväli"}
# Ryhti dataType of a regulation value (a quantity) -> the input of its card
REGULATION_INPUTS = {
    "PositiveNumeric": "luku",
    "Numeric": "luku",
    "PositiveDecimal": "desimaali",
    "Decimal": "desimaali",
    "NumericRange": "arvovali",
    "PositiveNumericRange": "arvovali",
    "DecimalRange": "arvovali",
    "PositiveDecimalRange": "arvovali",
}
TYPE_LABELS = {"aluevaraus": "Aluevaraus", "osa-alue": "Osa-alue", "viiva": "Viiva", "piste": "Piste"}
KEY_NAMESPACE = uuid.UUID("7d0d6a2e-5a55-4a5e-9d6e-6b6d61000001")  # same as convert.KEY_NAMESPACE
EDIT_HELP = (
    "Muokkaa ryhmää kuten Arhon kaavamääräysryhmälomakkeella: otsikko, kirjaintunnus ja tyyppi, "
    "kaavamääräykset kortteina ja niiden lisätiedot kortin sisällä. Sanallinen teksti tulee lähteestä eikä "
    "muutu. Tarkistus tehdään jokaisen muutoksen jälkeen. Tallenna muutokset tallentaa käyttäjän version, "
    "ja tulos näkyy heti ehdotuksessa ja Ryhti-JSONissa."
)


# --------------------------------------------------------------------------------------
# Choices (also the K5 card of the dock)

MAIN_USE_LABEL = "voi olla pääkäyttötarkoitus"


@dataclass(frozen=True)
class CodeChoice:
    value: str
    name: str
    reservation: bool  # Aluevaraus hierarchy: the group gets pääkäyttötarkoitus
    description: str
    kind: str = ""  # aluevaraus | suure | rajoitus | sanallinen | muu
    group: str = ""  # the header-level code that groups it in the search (or the kind)

    @property
    def label(self) -> str:
        return f"{self.name} ({self.value})" + (f" – {MAIN_USE_LABEL}" if self.reservation else "")


def code_kind(kb: KnowledgeBase, code: Code) -> str:
    ref = CodeRef(code.uri)
    if edit_log.is_restriction_code(kb, ref):
        return "rajoitus"
    if edit_log.is_verbal_code(kb, ref):
        return "sanallinen"
    if code.in_extension(match.QUANTITY, kb.valid_on):
        return "suure"
    if code.in_extension(match.AREA_RESERVATION, kb.valid_on):
        return "aluevaraus"
    return "muu"


KIND_GROUPS = {
    "aluevaraus": "Aluevaraukset",
    "suure": "Suureet",
    "rajoitus": "Rajoitukset",
    "sanallinen": "Sanalliset määräykset",
    "muu": "Muut kaavamääräykset",
}


def _header_of(kb: KnowledgeBase, code: Code) -> Code | None:
    """The topmost header-level code above ``code`` (it groups codes in Arho's search tree)."""
    found, current, steps = None, code, 0
    while current.parent and steps < 12:
        parent = kb.index.get(code.codelist, current.parent)
        if parent is None:
            break
        if parent.header_level:
            found = parent
        current, steps = parent, steps + 1
    return found


def choice_of(kb: KnowledgeBase, code: Code, *, grouped: bool = False) -> CodeChoice:
    kind = code_kind(kb, code) if code.codelist == REGULATION_TYPE else ""
    header = _header_of(kb, code) if grouped else None
    return CodeChoice(
        code.value,
        code.name.get("fi") or code.value,
        code.codelist == REGULATION_TYPE and code.in_extension(match.AREA_RESERVATION, kb.valid_on),
        " ".join(code.description.get("fi", "").split()),
        kind,
        (header.name.get("fi") or header.value) if header else KIND_GROUPS.get(kind, ""),
    )


def code_choices(kb: KnowledgeBase, plan_level: str) -> list[CodeChoice]:
    """Regulation types the user may choose for K5 (no verbal ones, no quantities)."""
    from kaavamaaraysavustaja.core.convert import choosable_codes

    return sorted((choice_of(kb, code, grouped=True) for code in choosable_codes(kb, plan_level)), key=_rank)


def _rank(c: CodeChoice) -> tuple:
    """Browsing order: area reservations, the header-level groups, quantities, restrictions, others."""
    last = ("Suureet", "Rajoitukset", "Muut kaavamääräykset")
    place = 0 if c.group == "Aluevaraukset" else (2 + last.index(c.group) if c.group in last else 1)
    return (place, c.group.casefold(), c.name.casefold())


def regulation_choices(kb: KnowledgeBase, plan_level: str) -> list[CodeChoice]:
    """Regulation types to add to a group: the plan level's codes, also quantities and
    restrictions (not the plain verbal types: a verbal regulation comes from the text, and its
    type is chosen on its card). Grouped by header-level codes as in Arho's search tree."""
    from kaavamaaraysavustaja.core.convert import VERBAL_TYPES

    out = [
        choice_of(kb, code, grouped=True)
        for code in kb.index.usable_codes(REGULATION_TYPE, plan_level, kb.valid_on)
        if code.value not in VERBAL_TYPES
    ]
    return sorted(out, key=_rank)


def verbal_type_choices(kb: KnowledgeBase, plan_level: str) -> list[CodeChoice]:
    """Regulation types of a verbal regulation (sanallinen määräys, its sub-codes, restrictions)."""
    out = [
        choice_of(kb, code)
        for code in kb.index.usable_codes(REGULATION_TYPE, plan_level, kb.valid_on)
        if edit_log.is_verbal_code(kb, CodeRef(code.uri, None))
    ]
    return sorted(out, key=lambda c: (c.value != edit_log.VERBAL_PARENT, c.name.casefold()))


def verbal_class_choices(kb: KnowledgeBase) -> list[CodeChoice]:
    """Sanallisen määräyksen lajit (RY_Sanallisen_Kaavamaarayksen_Laji)."""
    out = [choice_of(kb, code) for code in kb.index.usable_codes(VERBAL_REGULATION_TYPE)]
    return sorted(out, key=lambda c: c.name.casefold())


@dataclass(frozen=True)
class InfoChoice:
    """An additional information type the user may add."""

    value: str
    name: str
    description: str
    value_codelist: str | None  # the information takes a code of this code list as its value
    value_input: str | None = None  # koodi | luku | arvovali | aikavali; None = no value
    unit: str | None = None  # of a number or a range (e.g. k-m2, %)
    value_hint: str = ""  # e.g. "positiivinen kokonaisluku (%)"
    value_optional: bool = False  # the value may be left out (the period of a temporary regulation)

    @property
    def value_kind(self) -> str:
        optional = " (valinnainen)" if self.value_optional else ""
        if self.value_input in INPUT_TEXT:
            return INPUT_TEXT[self.value_input] + (f" ({self.unit})" if self.unit else "") + optional
        return VALUE_KIND.get(self.value_codelist or "", self.value_codelist or "") + optional

    @property
    def label(self) -> str:
        return f"{self.name} ({self.value})" + (f" – arvona {self.value_kind}" if self.value_input else "")


def info_choices(kb: KnowledgeBase, plan_level: str) -> list[InfoChoice]:
    """Additional information types of the plan level (no header-level codes, ADR-0019, ADR-0020)."""
    out = []
    for code in edit_log.choosable_infos(kb, plan_level):
        spec = edit_log.value_spec(kb, code.value) or {}
        out.append(
            InfoChoice(
                code.value,
                code.name.get("fi") or code.value,
                " ".join(code.description.get("fi", "").split()),
                edit_log.value_codelist(kb, code.value),
                edit_log.value_input(kb, code.value),
                spec.get("mittayksikko") or None,
                str(spec.get("kuvaus") or ""),
                edit_log.value_optional(kb, code.value),
            )
        )
    return sorted(out, key=lambda c: c.name.casefold())


def value_choices(kb: KnowledgeBase, plan_level: str, info: str) -> list[CodeChoice]:
    """Codes for the value of ``info`` ([] = the information has no code value)."""
    out = [choice_of(kb, code) for code in edit_log.choosable_values(kb, plan_level, info)]
    return sorted(out, key=lambda c: c.name.casefold())


def _temporary(kb: KnowledgeBase) -> tuple[str, set[str]]:
    from kaavamaaraysavustaja.core.rules.checks import temporary_codes

    return temporary_codes(kb)


def quantity_infos(kb: KnowledgeBase) -> set[str]:
    """Information types offered on a quantity card (data: ``rules_v1.yaml``, ``suureen_lisatiedot``):
    the code list's Suure definition hierarchy of information types and the types whose
    description limits them to quantities. A suggestion, not a rule: Ryhti accepts others too."""
    data = (kb.rules or {}).get("suureen_lisatiedot") or {}
    hierarchy = data.get("maarityshierarkia")
    found = {
        code.value
        for code in kb.index.codes(ADDITIONAL_INFO_TYPE)
        if hierarchy and code.in_extension(str(hierarchy), kb.valid_on)
    }
    return found | set(data.get("lisaksi") or [])


def card_info_choices(kb: KnowledgeBase, plan_level: str, regulation: Regulation) -> list[InfoChoice]:
    """The information a card offers: a quantity the code list's quantity information
    (:func:`quantity_infos`); a temporary regulation gets *väliaikainen määräys* first (P3-04);
    a plain verbal regulation takes none."""
    if edit_log.is_verbal(kb, regulation):
        return []
    choices = info_choices(kb, plan_level)
    if edit_log.is_quantity(kb, regulation):
        wanted = quantity_infos(kb)
        return [c for c in choices if c.value in wanted]
    info, types = _temporary(kb)
    if regulation.type.value in types:
        choices = sorted(choices, key=lambda c: c.value != info)
    return choices


# --------------------------------------------------------------------------------------
# The draft


@dataclass
class Draft:
    """The group being edited (a copy; verbal texts from the source)."""

    unit_id: str
    proposal: GroupProposal
    group_type: str
    questions: list[InterpretationQuestion] = field(default_factory=list)  # taken from the model
    basis: str = ""
    taken: list[str] = field(default_factory=list)  # suggestions taken in this draft
    dismissed: list[str] = field(default_factory=list)
    project_name: str = ""


def assistant_of(unit: SourceUnit) -> GroupProposal | None:
    """The assistant's proposal: kept apart when the group has a user version."""
    return unit.assistant_proposal or unit.proposal


def layer_type(project: ConversionProject, unit: SourceUnit) -> str:
    """The feature type of the layer the group's objects are on ("" = not a plan from data)."""
    return next((f.feature_type for f in project.features if unit.id in f.unit_ids()), "")


def base_type(project: ConversionProject, unit: SourceUnit) -> str:
    """The type of the group without the user's version: the layer tells it in a plan, otherwise
    the user's answer (K8) or the geometry and the additional information of the proposal."""
    proposal = assistant_of(unit)
    if proposal is None:
        return layer_type(project, unit)
    answered = next((t for q in proposal.questions if (t := decision_log.answered_type(q))), "")
    return layer_type(project, unit) or answered or versions_log.group_type_of(proposal)


def start(project: ConversionProject, unit: SourceUnit) -> Draft:
    """A draft of what the user now sees (the user's version, or the assistant's proposal)."""
    if unit.proposal is None:
        raise EditError("Muunna ensin määräys.")
    version = versions_log.find(project.versions, unit)
    in_use = unit.proposal.status == "muokattu"
    return Draft(
        unit.id,
        copy.deepcopy(unit.proposal),
        (version.group_type if version and in_use else "") or base_type(project, unit),
        copy.deepcopy(version.questions) if version and in_use else [],
        project_name=project.meta.title,
    )


def start_from_stale(kb: KnowledgeBase, project: ConversionProject, unit: SourceUnit) -> Draft:
    """*Käytä silti*: a version whose source text changed, on the new assistant's proposal.

    The structure (title, letter code, type, non-verbal regulations) comes from the version;
    the verbal regulations come from the new source text with the version's verbal types."""
    version = versions_log.find(project.versions, unit)
    assistant = assistant_of(unit)
    if version is None or assistant is None:
        raise EditError("Ryhmällä ei ole käyttäjän versiota.")
    draft = start(project, unit)
    structural = [copy.deepcopy(r) for r in version.regulations if r.text_span is None]
    texts = [copy.deepcopy(r) for r in assistant.regulations if r.text_span is not None]
    types = [v for r in version.regulations if r.text_span is not None for v in r.verbal_types]
    for reg in texts:
        if types:
            reg.verbal_types = list({v.uri: v for v in types}.values())
    draft.proposal.regulations = structural + texts
    draft.proposal.title = dict(version.title)
    draft.proposal.letter_code = version.group_letter_code
    draft.group_type = version.group_type or draft.group_type
    draft.proposal.geometry_types = versions_log.geometry_of(version) or draft.proposal.geometry_types
    edit_log.attach_restriction_text(kb, draft.proposal.regulations)
    return draft


def _key(draft: Draft, code: str) -> str:
    return str(uuid.uuid5(KEY_NAMESPACE, "/".join((draft.project_name, draft.unit_id, f"muokkaus-{code}"))))


def _reg(draft: Draft, index: int) -> Regulation:
    if not 0 <= index < len(draft.proposal.regulations):
        raise EditError("Kaavamääräystä ei löydy.")
    return draft.proposal.regulations[index]


def set_title(draft: Draft, text: str) -> None:
    text = " ".join(text.split())
    if not text:
        raise EditError("Anna ryhmälle otsikko.")
    draft.proposal.title = {**draft.proposal.title, "fin": text}


def set_letter_code(draft: Draft, text: str) -> None:
    draft.proposal.letter_code = text.strip() or None


def set_group_type(kb: KnowledgeBase, draft: Draft, group_type: str) -> None:
    """The type with its geometry and additional information (main use or sub-area, ADR-0032)."""
    if group_type not in TYPE_LABELS:
        raise EditError("Valitse tyyppi: aluevaraus, osa-alue, viiva tai piste.")
    draft.group_type = group_type
    draft.proposal.geometry_types = list(versions_log.GEOMETRY_OF_TYPE[group_type])
    main_use.fit(kb, draft.proposal.regulations, group_type)


def add_regulation(kb: KnowledgeBase, plan_level: str, draft: Draft, code: str) -> int:
    """Add a regulation type (also a quantity or a restriction); returns its index.

    An area reservation gets the main regulation's main use or sub-area (R-08, ADR-0020); a
    restriction takes the source text of the plain verbal regulation (it is a verbal one)."""
    choice = next((c for c in regulation_choices(kb, plan_level) if c.value == code), None)
    if choice is None:
        raise EditError("Valitse kaavamääräyslaji listasta.")
    regulations = draft.proposal.regulations
    if any(r.type.value == code for r in regulations):
        raise EditError(f"Kaavamääräys ”{choice.name}” on jo ryhmässä.")
    ref = edit_log.ref(kb, REGULATION_TYPE, code)
    infos: list[AdditionalInfo] = []
    if choice.kind in ("aluevaraus", "muu", "rajoitus"):
        main = edit_log.main_regulation(kb, regulations)
        kinds = (
            [
                i.type.value
                for i in main.additional_infos
                if i.type.value in (edit_log.MAIN_USE, edit_log.SUB_AREA)
            ]
            if main
            else []
        )
        if main is None and choice.kind == "aluevaraus":
            sub_area = draft.group_type == "osa-alue" and main_use.has(regulations, edit_log.SUB_AREA)
            kinds = [edit_log.SUB_AREA if sub_area else edit_log.MAIN_USE]
        if main is None and choice.kind == "rajoitus":
            kinds = [edit_log.SUB_AREA]
        if main_use.is_missing(regulations, draft.group_type):
            kinds = [edit_log.MAIN_USE]
        kinds = [k for k in dict.fromkeys(kinds) if k != edit_log.MAIN_USE or choice.reservation]
        infos = [AdditionalInfo(edit_log.ref(kb, ADDITIONAL_INFO_TYPE, k)) for k in kinds]
        if not draft.proposal.geometry_types and kinds:
            draft.proposal.geometry_types = ["alue"]
            draft.group_type = "aluevaraus" if edit_log.MAIN_USE in kinds else "osa-alue"
    regulation = Regulation(key=_key(draft, code), type=ref, additional_infos=infos)
    if choice.kind == "suure":
        spec = regulation_value_spec(kb, code)
        regulation.value = (
            None if spec is None else Value(str(spec.get("arvotyyppi")), unit=spec.get("mittayksikko"))
        )
    last = max((n for n, r in enumerate(regulations) if not edit_log.is_verbal(kb, r)), default=-1)
    regulations.insert(last + 1, regulation)
    if choice.kind == "rajoitus":
        edit_log.attach_restriction_text(kb, regulations)
    if draft.group_type == main_use.RESERVATION and choice.reservation:
        main_use.fit(kb, regulations, draft.group_type)  # the sub-area of an earlier proposal goes
    if draft.group_type == "" or (draft.group_type == "osa-alue" and choice.reservation):
        draft.group_type = versions_log.group_type_of(draft.proposal) or draft.group_type
    return regulations.index(regulation)


def remove_regulation(kb: KnowledgeBase, draft: Draft, index: int) -> None:
    """Remove a regulation with its additional information (P3-03). A restriction's source text
    stays as a verbal regulation; a plain verbal regulation (the source text) is not removed."""
    reg = _reg(draft, index)
    if edit_log.is_verbal(kb, reg):
        raise EditError("Sanallinen määräys on lähdetekstiä, eikä sitä poisteta. Voit vaihtaa sen lajia.")
    regulations = draft.proposal.regulations
    if edit_log.carries_text(reg):
        text = Regulation(
            key=_key(draft, f"teksti-{reg.text_span}"),
            type=edit_log.ref(kb, REGULATION_TYPE, edit_log.VERBAL_PARENT),
            value=reg.value,
            verbal_types=list(reg.verbal_types),
            text_span=reg.text_span,
        )
        regulations[index] = text
    else:
        regulations.pop(index)


def _int(number: Any, what: str, positive: bool) -> int:
    try:
        value = int(str(number).strip())
    except (TypeError, ValueError) as error:
        raise EditError(f"{what}: anna kokonaisluku, saatiin {number!r}") from error
    if positive and value <= 0:
        raise EditError(f"{what}: luvun on oltava suurempi kuin 0")
    if abs(value) > edit_log.INT32:
        raise EditError(f"{what}: luku on liian suuri")
    return value


def _decimal(number: Any, what: str, positive: bool) -> float:
    try:
        value = float(str(number).replace(",", ".").strip())
    except (TypeError, ValueError) as error:
        raise EditError(f"{what}: anna luku, saatiin {number!r}") from error
    if positive and value <= 0:
        raise EditError(f"{what}: luvun on oltava suurempi kuin 0")
    return value


def regulation_value_spec(kb: KnowledgeBase, code: str) -> dict[str, Any] | None:
    """``{"arvotyyppi", "mittayksikko"}`` of a regulation type (Arho, ``rules/arvotyypit.yaml``)."""
    spec = ((kb.value_types or {}).get("kaavamaaraykset") or {}).get(code)
    return spec if isinstance(spec, dict) else None


def regulation_input(kb: KnowledgeBase, regulation: Regulation) -> str | None:
    """luku | desimaali | arvovali for a quantity; None = the card has no value field."""
    if not edit_log.is_quantity(kb, regulation):
        return None
    spec = regulation_value_spec(kb, regulation.type.value)
    data_type = str(
        (spec or {}).get("arvotyyppi") or (regulation.value.data_type if regulation.value else "")
    )
    return REGULATION_INPUTS.get(data_type)


def set_value(kb: KnowledgeBase, draft: Draft, index: int, number: Any, number_max: Any = None) -> None:
    """The value of a quantity (e.g. sallittu kerrosala 6 000 k-m2), checked as Arho's type."""
    reg = _reg(draft, index)
    kind = regulation_input(kb, reg)
    if kind is None:
        raise EditError("Tälle kaavamääräykselle ei anneta lukuarvoa.")
    spec = regulation_value_spec(kb, reg.type.value) or {}
    data_type = str(spec.get("arvotyyppi") or (reg.value.data_type if reg.value else "PositiveNumeric"))
    unit = spec.get("mittayksikko") or (reg.value.unit if reg.value else None)
    positive = data_type.startswith("Positive")
    convert = _decimal if "Decimal" in data_type else _int
    if kind == "arvovali":
        low, high = (
            convert(number, "Arvovälin alku", positive),
            convert(number_max, "Arvovälin loppu", positive),
        )
        if high < low:
            raise EditError("Arvovälin loppu on pienempi kuin alku.")
        reg.value = Value(data_type, number=low, number_max=high, unit=unit)
    else:
        reg.value = Value(data_type, number=convert(number, "Arvo", positive), unit=unit)


def add_info(
    kb: KnowledgeBase,
    plan_level: str,
    draft: Draft,
    index: int,
    info: str,
    *,
    value: str | None = None,
    number: Any = None,
    number_max: Any = None,
    begin: Any = None,
    end: Any = None,
) -> None:
    """Add the information ``info`` to the regulation (card) ``index``: with a code ``value``, a
    number, a range or a period. An optional value may be left out (ADR-0021)."""
    reg = _reg(draft, index)
    choice = next((c for c in card_info_choices(kb, plan_level, reg) if c.value == info), None)
    if choice is None:
        raise EditError("Valitse lisätiedon laji listasta.")
    given = edit_log.amount_given(number, number_max, begin, end)
    info_value: Value | None = None
    if choice.value_input == "koodi":
        if not value:
            raise EditError(f"Valitse lisätiedolle ”{choice.name}” arvo ({choice.value_kind}) listasta.")
        if value not in {c.value for c in value_choices(kb, plan_level, info)}:
            raise EditError(f"Valitse arvo ({choice.value_kind}) listasta.")
        code = edit_log.ref(kb, choice.value_codelist, value)
        info_value = Value("Code", code=code)
    elif choice.value_input and choice.value_optional and not given:
        info_value = None  # R-21 tells it as a note
    elif choice.value_input:
        try:
            info_value = edit_log.make_amount(
                kb, info, number=number, number_max=number_max, begin=begin, end=end
            )
        except EditError as error:
            raise EditError(f"Lisätiedon ”{choice.name}” arvo: {error}") from error
    elif value or given:
        raise EditError(f"Lisätiedolle ”{choice.name}” ei anneta arvoa.")
    new = AdditionalInfo(edit_log.ref(kb, ADDITIONAL_INFO_TYPE, info), info_value)
    code_of = new.value.code.uri if new.value and new.value.code else None
    same = [
        i
        for i in reg.additional_infos
        if i.type.uri == new.type.uri and (i.value.code.uri if i.value and i.value.code else None) == code_of
    ]
    if same and edit_log.same_amount(same[0].value, new.value):
        raise EditError(f"Lisätieto ”{choice.name}” on jo kaavamääräyksessä.")
    if same:  # a new number, range or period replaces the old one
        reg.additional_infos[reg.additional_infos.index(same[0])] = new
    else:
        reg.additional_infos.append(new)


def remove_info(draft: Draft, index: int, info_index: int) -> None:
    reg = _reg(draft, index)
    if not 0 <= info_index < len(reg.additional_infos):
        raise EditError("Lisätietoa ei löydy.")
    reg.additional_infos.pop(info_index)


def add_verbal_class(kb: KnowledgeBase, draft: Draft, index: int, code: str) -> None:
    """Add a verbal regulation type (*Laji*, R-03) to a verbal regulation or a restriction."""
    reg = _reg(draft, index)
    if not edit_log.is_verbal_code(kb, reg.type):
        raise EditError("Sanallisen määräyksen laji annetaan vain sanalliselle määräykselle.")
    if kb.index.get(VERBAL_REGULATION_TYPE, code) is None or code not in {
        c.value for c in verbal_class_choices(kb)
    }:
        raise EditError("Valitse sanallisen määräyksen laji listasta.")
    if code in {v.value for v in reg.verbal_types}:
        raise EditError("Laji on jo määräyksellä.")
    reg.verbal_types.append(edit_log.ref(kb, VERBAL_REGULATION_TYPE, code))


def remove_verbal_class(draft: Draft, index: int, number: int) -> None:
    reg = _reg(draft, index)
    if not 0 <= number < len(reg.verbal_types):
        raise EditError("Lajia ei löydy.")
    reg.verbal_types.pop(number)


def set_verbal_type(kb: KnowledgeBase, plan_level: str, draft: Draft, index: int, code: str) -> None:
    """The regulation type of a verbal regulation (e.g. suunnittelumääräys), among the verbal ones."""
    reg = _reg(draft, index)
    if not edit_log.is_verbal_code(kb, reg.type):
        raise EditError("Kaavamääräyslajin voi vaihtaa tässä vain sanalliselle määräykselle.")
    if code not in {c.value for c in verbal_type_choices(kb, plan_level)}:
        raise EditError("Valitse sanallinen kaavamääräyslaji listasta.")
    reg.type = edit_log.ref(kb, REGULATION_TYPE, code)


def take_suggestion(kb: KnowledgeBase, unit: SourceUnit, draft: Draft, suggestion_id: str) -> None:
    """Take a language model suggestion into the draft (saved with the version)."""
    suggestion = next((s for s in unit.suggestions if s.id == suggestion_id), None)
    if suggestion is None:
        raise EditError("Ehdotusta ei löydy.")
    try:
        questions = suggestion_log.accept(kb, draft.proposal, suggestion, lambda code: _key(draft, code))
    except suggestion_log.SuggestionError as error:
        raise EditError(str(error)) from error
    kinds = {q.kind for q in draft.proposal.questions} | {q.kind for q in draft.questions}
    draft.questions += [q for q in questions if q.kind not in kinds]
    draft.taken.append(suggestion.id)


def dismiss_suggestion(unit: SourceUnit, draft: Draft, suggestion_id: str) -> None:
    if not any(s.id == suggestion_id for s in unit.suggestions):
        raise EditError("Ehdotusta ei löydy.")
    draft.dismissed.append(suggestion_id)


# --------------------------------------------------------------------------------------
# Live check and the difference to the assistant's proposal

_ENGINES: dict[int, Any] = {}


def check(kb: KnowledgeBase, project: ConversionProject, unit: SourceUnit, draft: Draft) -> list[RuleResult]:
    """The rule engine on the draft (the same rules as the conversion)."""
    from kaavamaaraysavustaja.core.rules import RuleEngine

    engine = _ENGINES.setdefault(id(kb), RuleEngine(kb))
    trial = copy.copy(unit)
    trial.proposal = draft.proposal
    return engine.check(trial, plan_level=project.meta.plan_level, mode=project.meta.mode)


def _name(kb: KnowledgeBase, ref: CodeRef | None) -> str:
    return f"”{edit_log.code_name(kb, ref)}”" if ref else ""


def _info_label(kb: KnowledgeBase, info: AdditionalInfo) -> str:
    text = _name(kb, info.type)
    if info.value and info.value.code:
        text += f" → {_name(kb, info.value.code)}"
    elif info.value is not None and edit_log.is_amount(info.value):
        text += f" {edit_log.amount_text(info.value)}"
    return text


def _info_sig(info: AdditionalInfo) -> tuple:
    value = info.value
    return (
        info.type.uri,
        value.code.uri if value and value.code else None,
        tuple(versions_log._value_sig(value) or ()),
    )


# Kinds of a change (Change.kind) and how the metric of the report names them (vaihe C)
CHANGE_LABELS = {
    "otsikko": "otsikko muutettu",
    "kirjaintunnus": "kirjaintunnus muutettu",
    "tyyppi": "tyyppi vaihdettu",
    "kaavamaarays_lisatty": "kaavamääräys lisätty",
    "kaavamaarays_poistettu": "kaavamääräys poistettu",
    "kaavamaarayslaji": "kaavamääräyslaji vaihdettu",
    "arvo": "arvo muutettu",
    "lisatieto_lisatty": "lisätieto lisätty",
    "lisatieto_poistettu": "lisätieto poistettu",
    "laji_lisatty": "sanallisen määräyksen laji lisätty",
    "laji_poistettu": "sanallisen määräyksen laji poistettu",
}


@dataclass(frozen=True)
class Change:
    """One difference from the assistant's proposal (*Ero ehdotukseen*; the metric and the
    vocabulary suggestions of the report, ``core/learning.py``).

    ``regulation`` is the code value of the regulation the change concerns (the new one when
    the regulation type changed) and ``code`` the code changed: the information type, the
    verbal regulation type or the earlier regulation type. ``regulation_text`` is the span of
    a verbal regulation in the source text.
    """

    kind: str
    text: str
    regulation: str = ""
    code: str = ""
    value: str = ""  # the code value or the amount of an information
    regulation_text: tuple[int, int] | None = None


def diff(
    kb: KnowledgeBase,
    base: GroupProposal | None,
    current: GroupProposal,
    base_type: str = "",
    current_type: str = "",
) -> list[str]:
    """What differs from the assistant's proposal, in plain language."""
    return [c.text for c in changes(kb, base, current, base_type, current_type)]


def _info_value(info: AdditionalInfo) -> str:
    if info.value and info.value.code:
        return info.value.code.value
    return edit_log.amount_text(info.value) if info.value is not None else ""


def changes(
    kb: KnowledgeBase,
    base: GroupProposal | None,
    current: GroupProposal,
    base_type: str = "",
    current_type: str = "",
) -> list[Change]:
    """What differs from the assistant's proposal, one :class:`Change` per difference."""
    if base is None:
        return []
    out: list[Change] = []
    if base.title.get("fin") != current.title.get("fin"):
        out.append(
            Change(
                "otsikko", f"Otsikko: ”{base.title.get('fin') or '–'}” → ”{current.title.get('fin') or '–'}”"
            )
        )
    if (base.letter_code or "") != (current.letter_code or ""):
        out.append(
            Change(
                "kirjaintunnus", f"Kirjaintunnus: {base.letter_code or '–'} → {current.letter_code or '–'}"
            )
        )
    if (base_type or versions_log.group_type_of(base)) != (
        current_type or versions_log.group_type_of(current)
    ):
        before = TYPE_LABELS.get(base_type or versions_log.group_type_of(base), "–")
        after = TYPE_LABELS.get(current_type or versions_log.group_type_of(current), "–")
        out.append(Change("tyyppi", f"Tyyppi: {before} → {after}"))
    unmatched = list(base.regulations)

    def partner(reg: Regulation) -> Regulation | None:
        found = next((r for r in unmatched if r.key == reg.key), None) or next(
            (r for r in unmatched if r.type.uri == reg.type.uri), None
        )
        if found is None and reg.text_span is not None:
            found = next((r for r in unmatched if r.text_span == reg.text_span), None)
        if found is not None:
            unmatched.remove(found)
        return found

    for reg in current.regulations:
        old = partner(reg)
        name = _name(kb, reg.type)
        code = reg.type.value
        span = tuple(reg.text_span) if reg.text_span else None
        if old is None:
            amount = edit_log.amount_text(reg.value) if edit_log.is_amount(reg.value) else ""
            out.append(
                Change(
                    "kaavamaarays_lisatty",
                    f"+ kaavamääräys {name}" + (f" {amount}" if amount else ""),
                    code,
                    code,
                    amount,
                    span,
                )
            )
            continue
        if old.type.uri != reg.type.uri:
            out.append(
                Change(
                    "kaavamaarayslaji",
                    f"{_name(kb, old.type)} → kaavamääräyslaji {name}",
                    code,
                    old.type.value,
                    regulation_text=span,
                )
            )
        if edit_log.is_amount(reg.value) or edit_log.is_amount(old.value):
            if versions_log._value_sig(old.value) != versions_log._value_sig(reg.value):
                out.append(
                    Change(
                        "arvo",
                        f"{name}: arvo {edit_log.amount_text(old.value) or '–'} → "
                        f"{edit_log.amount_text(reg.value) or '–'}",
                        code,
                        code,
                        edit_log.amount_text(reg.value),
                        span,
                    )
                )
        old_infos = {_info_sig(i): i for i in old.additional_infos}
        new_infos = {_info_sig(i): i for i in reg.additional_infos}
        out += [
            Change(
                "lisatieto_lisatty",
                f"{name}: + lisätieto {_info_label(kb, i)}",
                code,
                i.type.value,
                _info_value(i),
                span,
            )
            for k, i in new_infos.items()
            if k not in old_infos
        ]
        out += [
            Change(
                "lisatieto_poistettu",
                f"{name}: − lisätieto {_info_label(kb, i)}",
                code,
                i.type.value,
                _info_value(i),
                span,
            )
            for k, i in old_infos.items()
            if k not in new_infos
        ]
        old_verbal = {v.uri for v in old.verbal_types}
        new_verbal = {v.uri for v in reg.verbal_types}
        out += [
            Change("laji_lisatty", f"{name}: + laji {_name(kb, v)}", code, v.value, regulation_text=span)
            for v in reg.verbal_types
            if v.uri not in old_verbal
        ]
        out += [
            Change("laji_poistettu", f"{name}: − laji {_name(kb, v)}", code, v.value, regulation_text=span)
            for v in old.verbal_types
            if v.uri not in new_verbal
        ]
    for reg in unmatched:
        if reg.text_span is not None and any(r.text_span == reg.text_span for r in current.regulations):
            continue  # the text moved into a restriction
        out.append(
            Change(
                "kaavamaarays_poistettu",
                f"− kaavamääräys {_name(kb, reg.type)} lisätietoineen",
                reg.type.value,
                reg.type.value,
            )
        )
    return out


def change_sentences(lines: list[str]) -> list[str]:
    """The difference as rationale sentences of the version."""
    return [f"Käyttäjän muutos: {line}." for line in lines]


# --------------------------------------------------------------------------------------
# What the dock shows


@dataclass(frozen=True)
class InfoRow:
    index: int
    label: str
    description: str
    code: str


@dataclass(frozen=True)
class Card:
    index: int
    name: str
    code: str
    role: str  # päämääräys | suure | sanallinen määräys | rajoitus | ""
    description: str
    removable: bool
    value_input: str | None  # luku | desimaali | arvovali | None
    value_unit: str
    value: Value | None
    infos: tuple[InfoRow, ...]
    can_add_info: bool
    text: str  # the locked source text ("" = none)
    verbal: bool  # has verbal regulation types (Laji)
    verbal_classes: tuple[tuple[str, str], ...]  # (code, name)
    type_changeable: bool  # a verbal regulation: its regulation type can be chosen
    messages: tuple[str, ...]

    @property
    def title(self) -> str:
        role = f" ({self.role})" if self.role and self.role.casefold() != self.name.casefold() else ""
        return f"{self.name}{role}"


@dataclass(frozen=True)
class SuggestionRow:
    id: str
    kind: str
    text: str
    state: str  # avoin | otettu | hylatty | tehty (already in the group)
    actionable: bool


@dataclass(frozen=True)
class FormView:
    available: bool
    message: str
    title: str = ""
    letter_code: str = ""
    group_type: str = ""
    source: str = ""  # the source heading and letter code (for comparison)
    cards: tuple[Card, ...] = ()
    recommendations: tuple[str, ...] = ()
    group_messages: tuple[str, ...] = ()
    summary: str = ""
    diff: tuple[str, ...] = ()
    state: str = ""  # the version state in plain language
    stale: bool = False
    has_version: bool = False
    dirty: bool = False
    suggestions: tuple[SuggestionRow, ...] = ()
    errors: int = 0
    needs_main_use: bool = False  # an area reservation without its main use: the search shows only those


def _card_index(target: str) -> tuple[str, int | None]:
    parts = target.split(",")[0].split()
    if len(parts) == 2 and parts[1].isdigit():
        return parts[0], int(parts[1]) - 1
    if len(parts) == 3 and parts[2].isdigit():
        return f"{parts[0]} {parts[1]}", int(parts[2]) - 1
    return "", None


def _severity(result: RuleResult) -> str:
    return {
        "virhe": "✖ virhe",
        "varoitus": "⚠ varoitus",
        "huomio": "ℹ huomio",
        "ristiriita": "⇄ Ryhdin ja koodiston ristiriita",  # ADR-0024: not an error, does not block
    }.get(result.severity, result.severity)


def _line(kb: KnowledgeBase, result: RuleResult) -> str:
    """A rule result for a card; a conflict also tells what Ryhti and the code list say."""
    text = f"{_severity(result)}: {_plain(kb, result.message)}"
    if result.severity == "ristiriita":
        from kaavamaaraysavustaja.core import conflicts

        view = conflicts.view_of(kb, result)
        text = f"{_severity(result)} ({view.id}): {_plain(kb, result.message)} {view.explanation}".rstrip()
    return text


def _plain(kb: KnowledgeBase, text: str) -> str:
    from kaavamaaraysavustaja.core.workflow import glossary, plain_text

    return plain_text(text, glossary(kb))


def saved_type(project: ConversionProject, unit: SourceUnit) -> str:
    version = versions_log.find(project.versions, unit)
    if version is not None and unit.proposal is not None and unit.proposal.status == "muokattu":
        return version.group_type or base_type(project, unit)
    return base_type(project, unit)


def unsaved(project: ConversionProject | None, drafts: dict[str, Draft]) -> list[SourceUnit]:
    """The groups whose changes on the tab Muokkaa are not saved."""
    if project is None:
        return []
    return [u for u in project.units if dirty(project, u, drafts.get(u.id))]


def unsaved_question(project: ConversionProject, units: list[SourceUnit]) -> str:
    """Asked before the changes would be left out (4 Tarkistus, the handover; ADR-0037)."""
    names = "\n".join(f"• {group_name(project, u)}" for u in units)
    return (
        f"Muokkaa-välilehdellä on tallentamattomia muutoksia:\n{names}\n\n"
        "Ne eivät ole mukana tarkistuksessa eivätkä luovutuksessa, ellet tallenna niitä."
    )


@dataclass
class Carried:
    """The unsaved changes after a new conversion."""

    drafts: dict[str, Draft]
    changed: list[str]  # the conversion's own result changed: the user should look at them
    lost: list[str]  # the source of the group is not the same any more

    @property
    def notice(self) -> str:
        out = []
        if self.changed:
            out.append(
                "Muunnos muutti ryhmiä, joilla on tallentamattomia muokkauksia: "
                f"{', '.join(self.changed)}. Muokkauksesi ovat tallella Muokkaa-välilehdellä: tarkista ne."
            )
        if self.lost:
            out.append(
                "Tallentamattomat muokkaukset hylättiin, koska ryhmän lähdeteksti muuttui tai ryhmää ei "
                f"enää ole: {', '.join(self.lost)}."
            )
        return " ".join(out)


def carry_drafts(old: ConversionProject | None, new: ConversionProject, drafts: dict[str, Draft]) -> Carried:
    """The unsaved changes to the groups of a new conversion with the same source text; the ids of
    the groups may have changed (ADR-0037)."""
    carried = Carried({}, [], [])
    same: dict[str, list[SourceUnit]] = {}
    for unit in new.units:
        if unit.proposal is not None:
            same.setdefault(versions_log.source_hash(unit), []).append(unit)
    for unit in unsaved(old, drafts):
        found = same.get(versions_log.source_hash(unit), [])
        target = next((u for u in found if u.id == unit.id), found[0] if len(found) == 1 else None)
        if target is None:
            carried.lost.append(group_name(old, unit))
            continue
        carried.drafts[target.id] = replace(drafts[unit.id], unit_id=target.id)
        if versions_log.structure_sig(unit.proposal) != versions_log.structure_sig(target.proposal):
            carried.changed.append(group_name(new, target))
    return carried


def dirty(project: ConversionProject, unit: SourceUnit, draft: Draft | None) -> bool:
    """Unsaved changes: the draft differs from what the group now is."""
    if draft is None or unit.proposal is None or draft.unit_id != unit.id:
        return False
    if versions_log.structure_sig(unit.proposal) != versions_log.structure_sig(draft.proposal):
        return True
    if draft.group_type != saved_type(project, unit):
        return True
    version = versions_log.find(project.versions, unit)
    saved_questions = (
        {q.kind for q in version.questions} if version and unit.proposal.status == "muokattu" else set()
    )
    return bool(draft.taken or draft.dismissed or {q.kind for q in draft.questions} - saved_questions)


def view(
    kb: KnowledgeBase, project: ConversionProject, unit: SourceUnit | None, draft: Draft | None
) -> FormView:
    if unit is None or unit.proposal is None:
        return FormView(False, "Muunna ensin määräys ja valitse yksikkö listalta.")
    p = unit.proposal
    if p.kind == "ei_maarays":
        return FormView(
            False,
            "Avustajan mukaan tämä ei ole kaavamääräys. Jos se on määräys, ratkaise tulkintakysymys ja aja "
            "muunnos uudelleen; sen jälkeen voit muokata ryhmää.",
        )
    if p.kind != "kaavakohde":
        return FormView(
            False, "Yleismääräysryhmän määräykset ovat sanallisia, eikä niitä muokata tässä versiossa."
        )
    draft = draft if draft is not None and draft.unit_id == unit.id else start(project, unit)
    plan_level = project.meta.plan_level
    current = draft.proposal
    results = check(kb, project, unit, draft)
    by_card: dict[int, list[str]] = {}
    group: list[str] = []
    texts = [n for n, r in enumerate(current.regulations) if r.text_span is not None]
    for r in results:
        kind, index = _card_index(r.target)
        line = _line(kb, r)
        if kind == "määräys" and index is not None:
            by_card.setdefault(index, []).append(line)
        elif kind == "sanallinen määräys" and index is not None and index < len(texts):
            by_card.setdefault(texts[index], []).append(line)
        else:
            group.append(line)
    missing = main_use.is_missing(current.regulations, draft.group_type)
    if missing:
        group.insert(
            0,
            "Aluevaraukselta puuttuu pääkäyttötarkoitus: valitse se kohdassa Lisää kaavamääräys. Voit "
            "tallentaa ryhmän ilman sitä, mutta ryhmä jää avoimeksi.",
        )
    main = edit_log.main_regulation(kb, current.regulations)
    cards = []
    for n, reg in enumerate(current.regulations):
        verbal_code = edit_log.is_verbal_code(kb, reg.type)
        plain_verbal = edit_log.is_verbal(kb, reg)
        if reg is main:
            role = "päämääräys"
        elif edit_log.is_quantity(kb, reg):
            role = "suure"
        elif plain_verbal:
            role = "sanallinen määräys"
        elif verbal_code:
            role = "rajoitus"
        else:
            role = ""
        code = kb.index.by_uri(reg.type.uri)
        spec = regulation_value_spec(kb, reg.type.value) or {}
        cards.append(
            Card(
                n,
                edit_log.code_name(kb, reg.type),
                reg.type.value,
                role,
                " ".join(code.description.get("fi", "").split()) if code else "",
                not plain_verbal,
                regulation_input(kb, reg),
                str(
                    spec.get("mittayksikko") or (reg.value.unit if reg.value and reg.value.unit else "") or ""
                ),
                reg.value if edit_log.is_amount(reg.value) else None,
                tuple(
                    InfoRow(m, _info_label(kb, info), _description(kb, info.type), info.type.value)
                    for m, info in enumerate(reg.additional_infos)
                ),
                bool(card_info_choices(kb, plan_level, reg)),
                (reg.value.text or {}).get("fin", "") if edit_log.carries_text(reg) else "",
                verbal_code,
                tuple((v.value, edit_log.code_name(kb, v)) for v in reg.verbal_types),
                plain_verbal or (verbal_code and edit_log.carries_text(reg)),
                tuple(by_card.get(n, [])),
            )
        )
    version = versions_log.find(project.versions, unit)
    state = versions_log.state(unit, version)
    state_text = {
        versions_log.IN_USE: "Ryhmä on käyttäjän versio"
        + (f" (tallennettu {versions_log.fi_date(version.at)})." if version else ".")
        + " Sen voi ehdottaa hyväksytyksi muunnokseksi (Vienti).",
        versions_log.PROPOSAL_CHANGED: "Ryhmä on käyttäjän versio. Avustajan ehdotus on muuttunut sen jälkeen, kun "
        "tallensit version (esim. uusi linjaus tai tietopohja): katso Ero ehdotukseen.",
        versions_log.STALE: "Lähdeteksti on muuttunut sen jälkeen, kun tallensit käyttäjän version, joten versiota ei "
        "käytetty. Voit ottaa version käyttöön silti (Käytä silti) tai jatkaa avustajan ehdotuksesta.",
        None: "Ryhmä on avustajan ehdotus.",
    }[state]
    if state == versions_log.PROPOSAL_CHANGED and not changes(
        kb, unit.assistant_proposal, p, "", saved_type(project, unit)
    ):
        state_text = (
            "Ryhmä on käyttäjän versio, ja avustajan ehdotus vastaa nyt sitä (esim. hyväksytty muunnos). "
            "Voit palauttaa ehdotuksen (Palauta ehdotus)."
        )
    errors = sum(r.severity == "virhe" for r in results)
    warnings = sum(r.severity == "varoitus" for r in results)
    notes = sum(r.severity == "huomio" for r in results)
    conflicts = sum(r.severity == "ristiriita" for r in results)
    summary = f"Tarkistus: ✖ virheitä {errors}" if errors else "Tarkistus: ✔ ei virheitä"
    summary += (f" · varoituksia {warnings}" if warnings else "") + (f" · huomioita {notes}" if notes else "")
    summary += f" · ⇄ Ryhdin ja koodiston ristiriitoja {conflicts} (eivät estä vientiä)" if conflicts else ""
    if draft.group_type == "aluevaraus" and not any(
        i.type.value == edit_log.MAIN_USE for r in current.regulations for i in r.additional_infos
    ):
        group.append("ℹ huomio: Tyyppi on aluevaraus, mutta ryhmässä ei ole lisätietoa pääkäyttötarkoitus.")
    if draft.group_type == "osa-alue" and any(
        i.type.value == edit_log.MAIN_USE for r in current.regulations for i in r.additional_infos
    ):
        group.append("ℹ huomio: Tyyppi on osa-alue, mutta ryhmässä on pääkäyttötarkoitus (aluevaraus).")
    rows = []
    for s in unit.suggestions:
        if s.id in draft.taken:
            state_ = "otettu"
        elif s.id in draft.dismissed:
            state_ = "hylatty"
        elif s.state != "avoin":
            state_ = s.state
        elif s.kind != "huomautus" and not suggestion_log.applies(kb, current, s):
            state_ = "tehty"
        else:
            state_ = "avoin"
        rows.append(SuggestionRow(s.id, s.kind, s.text, state_, state_ == "avoin" and s.kind != "huomautus"))
    source = " ".join(x for x in (unit.letter_code, unit.heading) if x) or "–"
    return FormView(
        True,
        EDIT_HELP,
        current.title.get("fin", ""),
        current.letter_code or "",
        draft.group_type,
        source,
        tuple(cards),
        tuple((r.text or {}).get("fin", "") for r in current.recommendations),
        tuple(group),
        summary,
        tuple(
            diff(
                kb,
                assistant_of(unit) if p.status == "muokattu" else p,
                current,
                base_type(project, unit),
                draft.group_type,
            )
        ),
        state_text,
        state == versions_log.STALE,
        version is not None,
        dirty(project, unit, draft),
        tuple(rows),
        errors,
        missing,
    )


def _description(kb: KnowledgeBase, ref: CodeRef | None) -> str:
    code = kb.index.by_uri(ref.uri) if ref else None
    return " ".join(code.description.get("fi", "").split()) if code else ""


# --------------------------------------------------------------------------------------
# Saving and restoring


def save(
    kb: KnowledgeBase,
    project: ConversionProject,
    unit: SourceUnit,
    draft: Draft,
    *,
    by: str | None = versions_log.USER,
) -> None:
    """*Tallenna muutokset*: the draft becomes the user's version; it shows at once."""
    from kaavamaaraysavustaja.core.rules import RuleEngine

    if draft.unit_id != unit.id:
        raise EditError("Luonnos kuuluu toiselle yksikölle.")
    assistant = assistant_of(unit)
    if main_use.is_missing(draft.proposal.regulations, draft.group_type):
        main_use.fit(kb, draft.proposal.regulations, draft.group_type)
    lines = diff(kb, assistant, draft.proposal, base_type(project, unit), draft.group_type)
    earlier = versions_log.find(project.versions, unit)
    questions = [
        *(earlier.questions if earlier and unit.proposal.status == "muokattu" else []),
        *draft.questions,
    ]
    version = versions_log.from_proposal(
        unit,
        draft.proposal,
        assistant=assistant,
        group_type=draft.group_type,
        changes=change_sentences(lines),
        questions=list({q.kind: q for q in questions}.values()),
        by=by,
        basis=draft.basis.strip() or (earlier.basis if earlier else ""),
    )
    for s in unit.suggestions:
        if s.id in draft.taken:
            s.state = "otettu"
        elif s.id in draft.dismissed:
            s.state = "hylatty"
    project.versions = versions_log.put(project.versions, version, unit)
    unit.assistant_proposal = assistant
    unit.proposal = versions_log.to_proposal(unit, version, assistant)
    main_use.settle(unit, version.group_type)
    engine = _ENGINES.setdefault(id(kb), RuleEngine(kb))
    engine.apply(unit, plan_level=project.meta.plan_level, mode=project.meta.mode)
    unit.proposal.confidence, unit.proposal.confidence_basis = versions_log.confidence(unit.proposal)


def restore(project: ConversionProject, unit: SourceUnit) -> None:
    """*Palauta ehdotus*: the user's version is removed, the assistant's proposal is the result."""
    project.versions = versions_log.without(project.versions, unit)
    if unit.assistant_proposal is not None:
        unit.proposal = unit.assistant_proposal
    unit.assistant_proposal = None
    unit.suggestions = []
