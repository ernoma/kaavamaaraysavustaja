"""Additional information, values and regulations of a group (ADR-0019, ADR-0020, ADR-0021).

Helpers shared by the conversion, the rule engine and the *Muokkaa* tab (``core/editor.py``):
which information types the user may add and what value each takes (a code of a code list, a
number, a range or a period; data in ``rules/arvotyypit.yaml``, built from Arho's configuration
and the assistant's additions in ``rules_v1.yaml``), which regulations are verbal, restrictions,
quantities or area reservations, and the main regulation of a group.

Since version 0.4.0 the user's changes are saved as the user's version of the group
(``core/versions.py``, ADR-0022). The change list (:class:`StructureEdit`) remains for the
command line: ``muokkaukset`` of a settings file is applied with :func:`apply` and saved as a
user version; the change lists of 0.3.4–0.3.6 projects become versions when they are opened.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any

from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core import match
from kaavamaaraysavustaja.core.model import (
    AdditionalInfo,
    CodeRef,
    Rationale,
    Regulation,
    SourceUnit,
    StructureEdit,
    Value,
)
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase
from kaavamaaraysavustaja.knowledge.codelists import ADDITIONAL_INFO_TYPE, REGULATION_TYPE, Code

ADD = "lisaa_lisatieto"
REMOVE = "poista_lisatieto"
ADD_REGULATION = "lisaa_maarays"
REMOVE_REGULATION = "poista_maarays"
ACTIONS = (ADD, REMOVE, ADD_REGULATION, REMOVE_REGULATION)
VERBAL_PARENT = "sanallinenMaarays"
MAIN_USE, SUB_AREA = "paakayttotarkoitus", "osaAlue"
# Ryhti dataType of a value that is not a code -> the input the dock shows
INPUTS = {
    "PositiveNumeric": "luku",
    "NumericRange": "arvovali",
    "PositiveNumericRange": "arvovali",
    "TimePeriodDateOnly": "aikavali",
}
INT32 = 2_147_483_647

# Results of applying a change (Applied.result)
ADDED, PRESENT, REMOVED, ABSENT, NO_TARGET = "lisatty", "oli_jo", "poistettu", "ei_ollut", "ei_maaraysta"


class EditError(ValueError):
    pass


def is_regulation_edit(edit: StructureEdit) -> bool:
    return edit.action in (ADD_REGULATION, REMOVE_REGULATION)


# --------------------------------------------------------------------------------------
# Information types and their values (data)


def value_spec(kb: KnowledgeBase, info: str) -> dict[str, Any] | None:
    """``{"arvo": "koodi", "koodisto": …}`` or ``{"arvo": "muu", "arvotyyppi": …, "mittayksikko": …}``
    (``rules/arvotyypit.yaml``); None = the information type takes no value."""
    spec = ((kb.value_types or {}).get("lisatiedot") or {}).get(info)
    return spec if isinstance(spec, dict) else None


def value_optional(kb: KnowledgeBase, info: str) -> bool:
    """The value of ``info`` may be left out (e.g. the period of a temporary regulation, ADR-0021)."""
    return bool((value_spec(kb, info) or {}).get("valinnainen"))


def amount_given(*values: Any) -> bool:
    return any(v not in (None, "") for v in values)


def value_codelist(kb: KnowledgeBase, info: str) -> str | None:
    """The code list of the value of ``info`` (e.g. RY_Kaavamaarayslaji), if it takes a code."""
    spec = value_spec(kb, info)
    return str(spec["koodisto"]) if spec and spec.get("arvo") == "koodi" and spec.get("koodisto") else None


def value_input(kb: KnowledgeBase, info: str) -> str | None:
    """How the value of ``info`` is given: koodi | luku | arvovali | aikavali; None = no value."""
    spec = value_spec(kb, info)
    if spec is None:
        return None
    if spec.get("arvo") == "koodi":
        return "koodi"
    return INPUTS.get(str(spec.get("arvotyyppi")))


def choosable_infos(kb: KnowledgeBase, plan_level: str) -> list[Code]:
    """Information types the user may add: valid, not header-level, in the plan level's
    hierarchy, and with no value, a code value from a code list in the knowledge base or a
    number, range or period."""
    out = []
    known = set(kb.index.codelists())
    for code in kb.index.usable_codes(ADDITIONAL_INFO_TYPE, plan_level, kb.valid_on):
        spec = value_spec(kb, code.value)
        kind = value_input(kb, code.value)
        if spec is None or (kind == "koodi" and spec.get("koodisto") in known) or kind in INPUTS.values():
            out.append(code)
    return out


def choosable_values(kb: KnowledgeBase, plan_level: str, info: str) -> list[Code]:
    """Codes the user may give as the value of ``info`` ([] = no code value)."""
    from kaavamaaraysavustaja.core.convert import choosable_codes  # convert imports this module

    codelist = value_codelist(kb, info)
    if codelist is None or codelist not in kb.index.codelists():
        return []
    if codelist == REGULATION_TYPE:
        return choosable_codes(kb, plan_level)  # the same as for K5 (no verbal, no quantities)
    return kb.index.usable_codes(codelist)


def _date(text: Any, what: str) -> str:
    try:
        return date.fromisoformat(str(text)).isoformat()
    except ValueError as error:
        raise EditError(f"{what}: anna päivämäärä muodossa vvvv-kk-pp, saatiin {text!r}") from error


def _positive(number: Any, what: str, positive: bool = True) -> int:
    """An integer (int32 in Ryhti); ``positive`` for the Positive… data types."""
    try:
        value = int(number)
    except (TypeError, ValueError) as error:
        raise EditError(f"{what}: anna kokonaisluku, saatiin {number!r}") from error
    if value != number and str(value) != str(number).strip():
        raise EditError(f"{what}: anna kokonaisluku, saatiin {number!r}")
    if positive and not 0 < value <= INT32:
        raise EditError(f"{what}: luvun on oltava suurempi kuin 0")
    if not -INT32 <= value <= INT32:
        raise EditError(f"{what}: luku on liian suuri")
    return value


def make_amount(
    kb: KnowledgeBase,
    info: str,
    *,
    number: Any = None,
    number_max: Any = None,
    begin: Any = None,
    end: Any = None,
) -> Value:
    """The value of ``info`` that is a number, a range or a period (validated)."""
    spec = value_spec(kb, info) or {}
    kind = value_input(kb, info)
    unit = spec.get("mittayksikko") or None
    data_type = str(spec.get("arvotyyppi"))
    if kind == "luku":
        return Value(data_type, number=_positive(number, "Arvo"), unit=unit)
    if kind == "arvovali":
        positive = data_type.startswith("Positive")
        low = _positive(number, "Arvovälin alku", positive)
        high = _positive(number_max, "Arvovälin loppu", positive)
        if high < low:
            raise EditError("Arvovälin loppu on pienempi kuin alku.")
        return Value(data_type, number=low, number_max=high, unit=unit)
    if kind == "aikavali":
        start, finish = _date(begin, "Alkupäivä"), _date(end, "Loppupäivä")
        if finish < start:
            raise EditError("Loppupäivä on ennen alkupäivää.")
        return Value(data_type, begin=start, end=finish)
    raise EditError(f"Lisätiedolle {info} ei anneta lukua, arvoväliä eikä aikaväliä.")


def _fi_date(text: str | None) -> str:
    try:
        day = date.fromisoformat(str(text))
    except ValueError:
        return str(text or "")
    return f"{day.day}.{day.month}.{day.year}"


def amount_text(value: Value | None) -> str:
    """``30 %``, ``1–3``, ``1.1.2027–31.12.2030``."""
    if value is None:
        return ""
    unit = f" {value.unit}" if value.unit else ""
    if value.data_type.startswith("TimePeriod"):
        return f"{_fi_date(value.begin)}–{_fi_date(value.end)}"
    if value.data_type.endswith("Range"):
        return f"{value.number:g}–{value.number_max:g}{unit}".replace(".", ",")
    if value.number is not None:
        return f"{value.number:g}{unit}".replace(".", ",")
    return ""


def is_amount(value: Value | None) -> bool:
    return value is not None and value.data_type not in ("Code", "LocalizedText", "Text")


def same_amount(a: Value | None, b: Value | None) -> bool:
    def sig(v: Value | None) -> tuple:
        return (v.data_type, v.number, v.number_max, v.unit, v.begin, v.end) if is_amount(v) else ()

    return sig(a) == sig(b)


def code_name(kb: KnowledgeBase, ref: CodeRef | None) -> str:
    if ref is None:
        return ""
    code = kb.index.by_uri(ref.uri)
    return (code.name.get("fi") if code else None) or ref.value


def ref(kb: KnowledgeBase, codelist: str, value: str) -> CodeRef:
    return CodeRef(kb.uri(codelist, value), kb.codelist_version(codelist))


# --------------------------------------------------------------------------------------
# Regulations a change can target


def is_verbal_code(kb: KnowledgeBase, ref_: CodeRef) -> bool:
    """A verbal regulation type in Ryhti's sense: ``sanallinenMaarays`` or one of its sub-codes."""
    if ref_.value == VERBAL_PARENT:
        return True
    code = kb.index.by_uri(ref_.uri)
    return bool(code and code.parent == VERBAL_PARENT)


def is_verbal(kb: KnowledgeBase, regulation: Regulation) -> bool:
    """A verbal regulation without being a restriction: its text and verbal types are its content."""
    return is_verbal_code(kb, regulation.type) and not is_restriction(kb, regulation)


def is_restriction_code(kb: KnowledgeBase, ref_: CodeRef) -> bool:
    """A restriction (rakentamisrajoitus, toimenpiderajoitus, määräaikainen rakentamisrajoitus …).

    In the code list it is a sub-code of ``sanallinenMaarays`` that is not one of the plain
    verbal types; annex 4 uses it as the structure of a marking (rr, mrr, tr, mrk). Ryhti treats
    it as verbal: it needs a verbal regulation type, may carry the text, and takes additional
    information (osa-alue, väliaikainen määräys); Syke test environment 29.11.2026 (ADR-0022).
    """
    from kaavamaaraysavustaja.core.convert import VERBAL_TYPES  # convert imports this module

    return ref_.value not in VERBAL_TYPES and is_verbal_code(kb, ref_)


def is_restriction(kb: KnowledgeBase, regulation: Regulation) -> bool:
    return is_restriction_code(kb, regulation.type)


def carries_text(regulation: Regulation) -> bool:
    return bool(regulation.value and regulation.value.data_type == "LocalizedText")


def attach_restriction_text(kb: KnowledgeBase, regulations: list[Regulation]) -> bool:
    """A restriction carries the source text (Arho and Ryhti: it is a verbal regulation).

    The first plain verbal regulation (with its span and verbal types) moves into the first
    restriction without text; the order of the texts stays the order of the source. Repeating
    changes nothing. Returns True if the text moved.
    """
    restriction = next((r for r in regulations if is_restriction(kb, r) and not carries_text(r)), None)
    verbal = next((r for r in regulations if is_verbal(kb, r) and carries_text(r)), None)
    if restriction is None or verbal is None:
        return False
    restriction.value, restriction.text_span = verbal.value, verbal.text_span
    restriction.verbal_types = restriction.verbal_types or list(verbal.verbal_types)
    restriction.rationale += [r for r in verbal.rationale if r.method != "linjaus"]
    regulations.remove(verbal)
    return True


def is_quantity(kb: KnowledgeBase, regulation: Regulation) -> bool:
    code = kb.index.by_uri(regulation.type.uri)
    return bool(code and code.in_extension(match.QUANTITY, kb.valid_on))


def is_reservation(kb: KnowledgeBase, ref_: CodeRef) -> bool:
    code = kb.index.by_uri(ref_.uri)
    return bool(code and code.in_extension(match.AREA_RESERVATION, kb.valid_on))


def main_regulation(kb: KnowledgeBase, regulations: list[Regulation]) -> Regulation | None:
    """The first regulation that is neither verbal nor a quantity."""
    return next((r for r in regulations if not is_verbal(kb, r) and not is_quantity(kb, r)), None)


def targets_of(kb: KnowledgeBase, regulations: list[Regulation]) -> list[tuple[str | None, Regulation]]:
    """(key, regulation): the main regulation (key None) and the other non-verbal regulations
    by their regulation type (e.g. a quantity or a second main use)."""
    main = main_regulation(kb, regulations)
    out: list[tuple[str | None, Regulation]] = [(None, main)] if main is not None else []
    seen = {main.type.uri} if main is not None else set()
    for reg in regulations:
        if reg is main or is_verbal(kb, reg) or reg.type.uri in seen:
            continue
        seen.add(reg.type.uri)
        out.append((reg.type.value, reg))
    return out


def target_regulation(
    kb: KnowledgeBase, regulations: list[Regulation], edit: StructureEdit
) -> Regulation | None:
    """The regulation of an edit: the main one, or a non-verbal (also a restriction) by its type."""
    if edit.regulation is None:
        return main_regulation(kb, regulations)
    return next((r for r in regulations if not is_verbal(kb, r) and r.type.uri == edit.regulation.uri), None)


def same_info(info: AdditionalInfo, edit: StructureEdit) -> bool:
    """The same information type and code value (a number, range or period is its value, not its identity)."""
    if edit.info is None:
        return False
    value = info.value.code.uri if info.value and info.value.code else None
    return info.type.uri == edit.info.uri and value == (edit.value.uri if edit.value else None)


# --------------------------------------------------------------------------------------
# The change list of a settings file: identification


def for_unit(edits: Iterable[StructureEdit], unit: SourceUnit) -> list[StructureEdit]:
    return [e for e in edits if decision_log.targets(e, unit)]  # same identification as decisions


def by_unit(edits: Iterable[StructureEdit], units: list[SourceUnit]) -> dict[str, list[StructureEdit]]:
    edits = list(edits)
    return {u.id: found for u in units if (found := for_unit(edits, u))}


def unmatched(edits: Iterable[StructureEdit], units: list[SourceUnit]) -> list[StructureEdit]:
    return [e for e in edits if not any(decision_log.targets(e, u) for u in units)]


def now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


# --------------------------------------------------------------------------------------
# Applying


@dataclass
class Applied:
    edit: StructureEdit
    result: str  # lisatty | oli_jo | poistettu | ei_ollut | ei_maaraysta
    regulation: Regulation | None
    auto: list[str] = field(default_factory=list)  # infos given to an added regulation


def _default_key(code: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"kaavamaaraysavustaja/muokkaus/{code}"))


def _apply_regulation(
    kb: KnowledgeBase, regulations: list[Regulation], edit: StructureEdit, make_key: Callable[[str], str]
) -> Applied:
    code = edit.regulation
    if code is None:
        return Applied(edit, NO_TARGET, None)
    found = [r for r in regulations if not is_verbal(kb, r) and r.type.uri == code.uri]
    if edit.action == REMOVE_REGULATION:
        if not found:
            return Applied(edit, ABSENT, None)
        for reg in found:
            regulations.remove(reg)
        return Applied(edit, REMOVED, found[0])
    if found:
        return Applied(edit, PRESENT, found[0])
    main = main_regulation(kb, regulations)
    kinds = (
        [i.type.value for i in main.additional_infos if i.type.value in (MAIN_USE, SUB_AREA)] if main else []
    )
    reservation = is_reservation(kb, code)
    if main is None and reservation:
        kinds = [MAIN_USE]
    auto = [k for k in dict.fromkeys(kinds) if k != MAIN_USE or reservation]
    regulation = Regulation(
        key=make_key(code.value),
        type=CodeRef(code.uri, kb.codelist_version(REGULATION_TYPE)),
        additional_infos=[AdditionalInfo(ref(kb, ADDITIONAL_INFO_TYPE, k)) for k in auto],
    )
    last = max((n for n, r in enumerate(regulations) if not is_verbal(kb, r)), default=-1)
    regulations.insert(last + 1, regulation)
    return Applied(edit, ADDED, regulation, auto)


def apply(
    kb: KnowledgeBase,
    regulations: list[Regulation],
    edits: Iterable[StructureEdit],
    make_key: Callable[[str], str] | None = None,
) -> list[Applied]:
    """Apply the changes to ``regulations`` (mutated): regulations first, then additional
    information (which may target an added regulation). Repeating changes nothing."""
    edits = list(edits)
    applied = [
        _apply_regulation(kb, regulations, e, make_key or _default_key)
        for e in edits
        if is_regulation_edit(e)
    ]
    for edit in (e for e in edits if not is_regulation_edit(e)):
        target = target_regulation(kb, regulations, edit)
        if target is None or edit.info is None:
            applied.append(Applied(edit, NO_TARGET, None))
            continue
        present = [i for i in target.additional_infos if same_info(i, edit)]
        if edit.action == ADD:
            # The same code value (or none) and the same number, range or period: nothing to do.
            # An optional value left out replaces a given one (e.g. a period, ADR-0021).
            if any(same_amount(i.value, edit.amount) for i in present):
                applied.append(Applied(edit, PRESENT, target))
                continue
            if edit.value is not None:
                value = Value("Code", code=CodeRef(edit.value.uri, kb.codelist_version(edit.value.codelist)))
            else:
                value = edit.amount
            kept = [
                i for i in target.additional_infos if not same_info(i, edit)
            ]  # a new number replaces the old
            target.additional_infos = kept + [
                AdditionalInfo(CodeRef(edit.info.uri, kb.codelist_version(ADDITIONAL_INFO_TYPE)), value)
            ]
            applied.append(Applied(edit, ADDED, target))
        else:
            if not present:
                applied.append(Applied(edit, ABSENT, target))
                continue
            target.additional_infos = [i for i in target.additional_infos if not same_info(i, edit)]
            applied.append(Applied(edit, REMOVED, target))
    return applied


def changed(applied: Iterable[Applied]) -> bool:
    return any(a.result in (ADDED, REMOVED) for a in applied)


def info_text(kb: KnowledgeBase, edit: StructureEdit) -> str:
    """``”Käyttötarkoituskohdistus” (kayttotarkoituskohdistus) arvolla ”Asuinalue” (asuinalue)``;
    for a regulation ``kaavamääräyksen ”Työpaikkojen alue” (tyopaikkojenAlue)``."""
    if is_regulation_edit(edit) or edit.info is None:
        return f"”{code_name(kb, edit.regulation)}” ({edit.regulation.value if edit.regulation else ''})"
    text = f"”{code_name(kb, edit.info)}” ({edit.info.value})"
    if edit.value is not None:
        text += f" arvolla ”{code_name(kb, edit.value)}” ({edit.value.value})"
    elif edit.amount is not None:
        text += f" arvolla {amount_text(edit.amount)}"
    return text


def _rationale_regulation(kb: KnowledgeBase, a: Applied, basis: str) -> Rationale:
    what = info_text(kb, a.edit)
    reference = f"Koodin kuvaus: {a.edit.regulation.value if a.edit.regulation else ''}"
    if a.result == ADDED:
        auto = ""
        if a.auto:
            names = ", ".join(f"”{code_name(kb, ref(kb, ADDITIONAL_INFO_TYPE, k))}”" for k in a.auto)
            auto = (
                f" lisätiedolla {names}, jotta ryhmän muilla kuin sanallisilla määräyksillä on sama lisätieto"
            )
        claim = f"Käyttäjä lisäsi kaavamääräyksen {what}{auto}.{basis}"
        return Rationale(claim, "kayttaja", "korkea", reference=reference)
    if a.result == PRESENT:
        claim = (
            f"Käyttäjän lisäämä kaavamääräys {what} on jo ryhmässä, joten sitä ei lisätty toiseen kertaan."
        )
        return Rationale(claim, "kayttaja", "korkea", reference=reference)
    if a.result == REMOVED:
        return Rationale(
            f"Käyttäjä poisti kaavamääräyksen {what}.{basis}", "kayttaja", "korkea", reference=reference
        )
    return Rationale(
        f"Käyttäjä on poistanut kaavamääräyksen {what}, eikä sitä ole ryhmässä.",
        "kayttaja",
        "korkea",
        reference=reference,
    )


def rationale(kb: KnowledgeBase, applied: Iterable[Applied]) -> list[Rationale]:
    """Why the structure is what the user made it (shown in the rationale and the report)."""
    out = []
    for a in applied:
        edit = a.edit
        basis = f" Perustelu: {edit.basis.strip().rstrip('.')}." if edit.basis.strip() else ""
        if is_regulation_edit(edit):
            out.append(_rationale_regulation(kb, a, basis))
            continue
        info = info_text(kb, edit)
        where = f"”{code_name(kb, a.regulation.type)}”" if a.regulation is not None else ""
        reference = f"Koodin kuvaus: {edit.info.value if edit.info else ''}"
        if a.result == ADDED:
            claim = f"Käyttäjä lisäsi lisätiedon {info} määräykseen {where}.{basis}"
            out.append(Rationale(claim, "kayttaja", "korkea", reference=reference))
        elif a.result == PRESENT:
            claim = f"Käyttäjän lisäämä lisätieto {info} on jo määräyksessä {where}, joten sitä ei lisätty toiseen kertaan."
            out.append(Rationale(claim, "kayttaja", "korkea", reference=reference))
        elif a.result == REMOVED:
            claim = f"Käyttäjä poisti lisätiedon {info} määräyksestä {where}.{basis}"
            out.append(Rationale(claim, "kayttaja", "korkea", reference=reference))
        elif a.result == ABSENT:
            claim = f"Käyttäjä on poistanut lisätiedon {info}, eikä sitä ole määräyksessä {where}."
            out.append(Rationale(claim, "kayttaja", "korkea", reference=reference))
        else:
            target = (
                f"määräystä ”{code_name(kb, edit.regulation)}” ({edit.regulation.value})"
                if edit.regulation is not None
                else "kaavamääräystä (muuta kuin sanallista tai suureellista määräystä)"
            )
            verb = "lisäämää" if edit.action == ADD else "poistamaa"
            out.append(
                Rationale(
                    f"Käyttäjän {verb} lisätietoa {info} ei voitu käsitellä, koska ryhmässä ei ole {target}. "
                    "Valitse ensin kaavamääräyslaji tai poista muutos.",
                    "kayttaja",
                    "matala",
                    reference=reference,
                )
            )
    return out


# --------------------------------------------------------------------------------------
# Settings file (``muokkaukset``)

FIELDS = {
    "otsikko",
    "tunnus",
    "yksikko",
    "lisaa",
    "poista",
    "lisaa_maarays",
    "poista_maarays",
    "arvo",
    "maarays",
    "perustelu",
    "tekija",
    "aika",
}
VERBS = ("lisaa", "poista", "lisaa_maarays", "poista_maarays")


def _regulation_ref(kb: KnowledgeBase, value: Any, n: int) -> CodeRef:
    if kb.index.get(REGULATION_TYPE, str(value)) is None:
        raise EditError(f"muokkaukset[{n}]: kaavamääräyslajia {value!r} ei ole koodistossa")
    return ref(kb, REGULATION_TYPE, str(value))


def _amount_from_settings(kb: KnowledgeBase, info: str, raw: Any, n: int) -> Value:
    """``arvo: 30``, ``arvo: [1, 3]`` or ``arvo: {alku: 2027-01-01, loppu: 2030-12-31}``."""
    kind = value_input(kb, info)
    try:
        if kind == "arvovali" and isinstance(raw, list) and len(raw) == 2:
            return make_amount(kb, info, number=raw[0], number_max=raw[1])
        if kind == "aikavali" and isinstance(raw, dict):
            return make_amount(kb, info, begin=raw.get("alku"), end=raw.get("loppu"))
        if kind == "luku":
            return make_amount(kb, info, number=raw)
    except EditError as error:
        raise EditError(f"muokkaukset[{n}]: {error}") from error
    shapes = {"arvovali": "[alku, loppu]", "aikavali": "{alku: vvvv-kk-pp, loppu: vvvv-kk-pp}"}
    raise EditError(f"muokkaukset[{n}]: lisätiedon {info} arvo on muotoa {shapes.get(kind or '', 'luku')}")


def parse_edits(kb: KnowledgeBase, items: list[dict[str, Any]] | None) -> list[StructureEdit]:
    """``muokkaukset`` of the settings file → changes (validated against the knowledge base).

    ``{otsikko, tunnus, lisaa | poista, arvo?, maarays?, perustelu?}``: ``maarays`` is the
    regulation type of the target (default: the main regulation). ``lisaa_maarays`` /
    ``poista_maarays`` add or remove a regulation type.
    """
    out = []
    infos = {c.value for c in kb.index.usable_codes(ADDITIONAL_INFO_TYPE)}
    for n, item in enumerate(items or [], 1):
        if not isinstance(item, dict):
            raise EditError(f"muokkaukset[{n}] ei ole sanakirja")
        unknown = sorted(set(item) - FIELDS)
        if unknown:
            raise EditError(f"muokkaukset[{n}]: tuntemattomat kentät {', '.join(unknown)}")
        verbs = [v for v in VERBS if v in item]
        if len(verbs) != 1:
            raise EditError(
                f"muokkaukset[{n}]: anna yksi kentistä lisaa tai poista (lisätiedon laji) tai "
                "lisaa_maarays tai poista_maarays (kaavamääräyslaji)"
            )
        if not (item.get("yksikko") or item.get("otsikko")):
            raise EditError(f"muokkaukset[{n}]: yksikkö tai otsikko puuttuu")
        common = dict(
            unit_id=str(item.get("yksikko") or ""),
            heading=item.get("otsikko"),
            letter_code=item.get("tunnus"),
            by=item.get("tekija"),
            at=str(item["aika"]) if item.get("aika") else None,
            basis=str(item.get("perustelu") or ""),
        )
        verb = verbs[0]
        if verb in ("lisaa_maarays", "poista_maarays"):
            action = ADD_REGULATION if verb == "lisaa_maarays" else REMOVE_REGULATION
            regulation = _regulation_ref(kb, item[verb], n)
            out.append(StructureEdit(action=action, info=None, regulation=regulation, **common))
            continue
        action = ADD if verb == "lisaa" else REMOVE
        info = str(item[verb] or "")
        if info not in infos:
            raise EditError(f"muokkaukset[{n}]: {info!r} ei ole voimassa oleva lisätiedon laji")
        value = amount = None
        kind = value_input(kb, info)
        codelist = value_codelist(kb, info)
        if item.get("arvo") is not None:
            if kind is None:
                raise EditError(f"muokkaukset[{n}]: lisätiedolle {info} ei anneta arvoa")
            if kind == "koodi":
                if kb.index.get(codelist, str(item["arvo"])) is None:
                    raise EditError(f"muokkaukset[{n}]: arvoa {item['arvo']!r} ei ole koodistossa {codelist}")
                value = ref(kb, codelist, str(item["arvo"]))
            else:
                amount = _amount_from_settings(kb, info, item["arvo"], n)
        elif action == ADD and kind is not None and not value_optional(kb, info):
            what = (
                f"koodistosta {codelist}"
                if kind == "koodi"
                else (value_spec(kb, info) or {}).get("kuvaus", kind)
            )
            raise EditError(f"muokkaukset[{n}]: lisätiedolle {info} tarvitaan arvo ({what})")
        regulation = _regulation_ref(kb, item["maarays"], n) if item.get("maarays") else None
        out.append(
            StructureEdit(
                action=action,
                info=ref(kb, ADDITIONAL_INFO_TYPE, info),
                value=value,
                regulation=regulation,
                amount=amount,
                **common,
            )
        )
    return out
