"""Checks of rule engine v1. Each check yields :class:`Finding` objects; the severity and the
rule id come from the rule metadata (``knowledge/rules/rules_v1.yaml``).

Every check rests on Ryhti (validation rules and data definitions), the national code lists or
the national plan data model (ADR-0024); a case that Ryhti accepts although the code list rules
it out has the severity ``ristiriita`` in the metadata. Messages are in Finnish (shown to the
user); code is in English (CLAUDE.md).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from kaavamaaraysavustaja.core import match
from kaavamaaraysavustaja.core.edits import (
    carries_text,
    code_name,
    is_restriction_code,
    is_verbal_code,
    value_codelist,
    value_spec,
)
from kaavamaaraysavustaja.core.ingest import normalization_preserves_content
from kaavamaaraysavustaja.core.model import CodeRef, GroupProposal, Regulation, SourceUnit
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase
from kaavamaaraysavustaja.knowledge.codelists import ADDITIONAL_INFO_TYPE, REGULATION_TYPE

VERBAL_PARENT = "sanallinenMaarays"
MAIN_USE = "paakayttotarkoitus"
SUB_AREA = "osaAlue"
COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def temporary_codes(kb: KnowledgeBase) -> tuple[str, set[str]]:
    """(information type, regulation types): the temporary regulations of R-14 and R-22 (data:
    ``rules_v1.yaml``, ``maaraaikaiset``)."""
    data = (kb.rules or {}).get("maaraaikaiset") or {}
    return str(data.get("lisatieto") or ""), set(data.get("kaavamaarayslajit") or [])


@dataclass
class Finding:
    message: str
    target: str = ""
    case: str = ""


@dataclass
class CheckContext:
    kb: KnowledgeBase
    unit: SourceUnit
    proposal: GroupProposal
    plan_level: str
    mode: str

    def is_verbal_code(self, regulation: Regulation) -> bool:
        """Verbal in Ryhti's sense (``sanallinenMaarays`` or a sub-code, also a restriction)."""
        return is_verbal_code(self.kb, regulation.type)

    def is_verbal(self, regulation: Regulation) -> bool:
        """A plain verbal regulation. A restriction (rr, mrr, tr, mrk) is verbal in Ryhti but the
        structure of its marking: it takes a sub-area and counts as a regulation of its own."""
        return self.is_verbal_code(regulation) and not is_restriction_code(self.kb, regulation.type)

    def text_regulations(self) -> list[Regulation]:
        """Regulations whose content is the source text: plain verbal ones and restrictions with text."""
        return [
            r
            for r in self.proposal.regulations
            if self.is_verbal(r) or (self.is_verbal_code(r) and carries_text(r))
        ]

    def is_quantity(self, regulation: Regulation) -> bool:
        code = self.kb.index.by_uri(regulation.type.uri)
        return bool(code and code.in_extension(match.QUANTITY, self.kb.valid_on))

    def in_reservation(self, regulation: Regulation) -> bool:
        code = self.kb.index.by_uri(regulation.type.uri)
        return bool(code and code.in_extension(match.AREA_RESERVATION, self.kb.valid_on))

    def non_verbal(self) -> list[tuple[int, Regulation]]:
        return [(n, r) for n, r in enumerate(self.proposal.regulations) if not self.is_verbal(r)]

    def structural(self) -> list[tuple[int, Regulation]]:
        """Neither verbal nor quantity (a quantity is one code and one value)."""
        return [(n, r) for n, r in self.non_verbal() if not self.is_quantity(r)]


Check = Callable[[CheckContext], Iterator[Finding]]
CHECKS: dict[str, Check] = {}


def check(function: Check) -> Check:
    CHECKS[function.__name__] = function
    return function


def info_values(regulation: Regulation) -> list[str]:
    return [info.type.value for info in regulation.additional_infos]


def all_codes(proposal: GroupProposal) -> Iterator[tuple[str, CodeRef, str]]:
    """(target, code, role) for every code in the proposal."""
    for n, reg in enumerate(proposal.regulations):
        yield f"määräys {n + 1}", reg.type, "laji"
        for m, info in enumerate(reg.additional_infos):
            yield f"määräys {n + 1}, lisätieto {m + 1}", info.type, "lisatieto"
            if info.value and info.value.code:
                yield f"määräys {n + 1}, lisätieto {m + 1} (arvo)", info.value.code, "arvo"
        for m, verbal in enumerate(reg.verbal_types):
            yield f"määräys {n + 1}, sanallisen laji {m + 1}", verbal, "sanallinen"


# --------------------------------------------------------------------------------------
# R-01, R-02 code lists


@check
def codes_valid(ctx: CheckContext) -> Iterator[Finding]:
    known = set(ctx.kb.index.codelists())
    for target, ref, role in all_codes(ctx.proposal):
        if ref.codelist not in known:
            yield Finding(
                f"Koodiston {ref.codelist} koodia {ref.value} ei voi tarkistaa: koodisto ei ole tietopohjassa.",
                target,
                "koodisto_ei_tietopohjassa",
            )
            continue
        code = ctx.kb.index.by_uri(ref.uri)
        if code is None:
            yield Finding(f"Koodia {ref.value} ei ole koodistossa {ref.codelist}.", target, "tuntematon")
            continue
        if not code.is_valid:
            yield Finding(
                f"Koodi {ref.value} on poistunut koodistosta (päättynyt {code.end_date}), ja Ryhti hylkää sen. "
                "Valitse voimassa oleva koodi.",
                target,
                "poistunut",
            )
            continue
        if role in ("laji", "lisatieto") and ref.codelist in (REGULATION_TYPE, ADDITIONAL_INFO_TYPE):
            if not code.in_extension(ctx.plan_level, ctx.kb.valid_on):
                yield Finding(
                    f"Koodi {ref.value} ei kuulu koodiston määrityshierarkiaan {ctx.plan_level}.",
                    target,
                    "laajennuksen_ulkopuolella",
                )


@check
def no_header_codes(ctx: CheckContext) -> Iterator[Finding]:
    for target, ref, _role in all_codes(ctx.proposal):
        code = ctx.kb.index.by_uri(ref.uri)
        if code and code.header_level:
            yield Finding(f"{ref.value} on otsikkotason koodi, jota ei käytetä kaavamääräyksissä.", target)


# --------------------------------------------------------------------------------------
# R-03 – R-11


@check
def verbal_types(ctx: CheckContext) -> Iterator[Finding]:
    for n, reg in enumerate(ctx.proposal.regulations):
        if ctx.is_verbal_code(reg) and not reg.verbal_types and ctx.is_verbal(reg):
            yield Finding("Sanallisella määräyksellä ei ole sanallisen määräyksen lajia.", f"määräys {n + 1}")
        elif ctx.is_verbal_code(reg) and not reg.verbal_types:
            # A restriction (rr, mrr, tr, mrk): Ryhti treats it as verbal even without text.
            yield Finding(
                f"Kaavamääräykseltä ”{code_name(ctx.kb, reg.type)}” puuttuu sanallisen määräyksen laji. "
                "Ryhti käsittelee rajoitusta sanallisena määräyksenä ja vaatii sille lajin, vaikka "
                "tekstiä ei olisi. Valitse laji kortilta (esim. Rakentamismääräys).",
                f"määräys {n + 1}",
            )
        if not ctx.is_verbal_code(reg) and reg.verbal_types:
            yield Finding(
                f"Sanallisen määräyksen laji on sallittu vain sanallisella määräyksellä ({reg.type.value}).",
                f"määräys {n + 1}",
            )


@check
def quantity_values(ctx: CheckContext) -> Iterator[Finding]:
    quantities = [(n, r) for n, r in enumerate(ctx.proposal.regulations) if ctx.is_quantity(r)]
    for n, reg in quantities:
        value = reg.value
        if value is None or value.number is None:
            yield Finding(f"Suureella {reg.type.value} ei ole numeroarvoa.", f"määräys {n + 1}")
        elif value.number <= 0:
            yield Finding(f"Suureen {reg.type.value} arvon on oltava suurempi kuin 0.", f"määräys {n + 1}")
    if len(quantities) > 1:
        yield Finding("Ryhmässä on useampi kuin yksi suureellinen määräys.")


@check
def use_class_target_values(ctx: CheckContext) -> Iterator[Finding]:
    """Information types whose value is a regulation type (data: ``lisatietojen_arvot``)."""
    for n, reg in enumerate(ctx.proposal.regulations):
        for m, info in enumerate(reg.additional_infos):
            if value_codelist(ctx.kb, info.type.value) == REGULATION_TYPE:
                code = info.value.code if info.value else None
                if code is None or code.codelist != REGULATION_TYPE:
                    yield Finding(
                        f"Lisätiedon {info.type.value} arvoksi tarvitaan kaavamääräyslaji-koodi.",
                        f"määräys {n + 1}, lisätieto {m + 1}",
                    )


@check
def additional_info_values(ctx: CheckContext) -> Iterator[Finding]:
    """R-21: a value of the kind the information type takes (data: ``rules/arvotyypit.yaml``).
    Ryhti rejects a value of the wrong type. A missing value it accepts although the code list
    description asks for one (Syke test environment 29.–30.11.2026): the cases
    ``valinnainen_arvo_puuttuu`` (the period of a temporary regulation) and ``arvo_puuttuu``
    are Ryhti–code list conflicts (ADR-0024)."""
    for n, reg in enumerate(ctx.proposal.regulations):
        for m, info in enumerate(reg.additional_infos):
            spec = value_spec(ctx.kb, info.type.value)
            if spec is None or spec.get("koodisto") == REGULATION_TYPE:
                continue  # no value, or a regulation type (R-06)
            target = f"määräys {n + 1}, lisätieto {m + 1}"
            if spec.get("arvo") == "koodi":
                what = spec.get("kuvaus") or f"koodi koodistosta {spec.get('koodisto')}"
            else:
                what = spec.get("kuvaus") or spec.get("arvotyyppi")
            value = info.value
            if value is None:
                yield Finding(
                    f"Lisätiedolle {info.type.value} ei ole annettu arvoa ({what}).",
                    target,
                    "valinnainen_arvo_puuttuu" if spec.get("valinnainen") else "arvo_puuttuu",
                )
            elif spec.get("arvo") == "muu" and value.data_type != spec.get("arvotyyppi"):
                yield Finding(
                    f"Lisätiedon {info.type.value} arvon tyyppi on {value.data_type}; tarvitaan {what}.",
                    target,
                )
            elif spec.get("arvo") == "koodi" and (
                value.code is None or value.code.codelist != spec.get("koodisto")
            ):
                yield Finding(f"Lisätiedon {info.type.value} arvoksi tarvitaan {what}.", target)


@check
def main_use_area_reservation(ctx: CheckContext) -> Iterator[Finding]:
    for n, reg in enumerate(ctx.proposal.regulations):
        count = info_values(reg).count(MAIN_USE)
        if count and not ctx.in_reservation(reg):
            yield Finding(
                f"Pääkäyttötarkoituksen voi antaa vain Aluevaraus-hierarkian koodille; {reg.type.value} ei kuulu siihen.",
                f"määräys {n + 1}",
            )
        if count > 1:
            yield Finding("Määräyksellä on useampi pääkäyttötarkoitus-lisätieto.", f"määräys {n + 1}")


@check
def same_main_use_or_sub_area(ctx: CheckContext) -> Iterator[Finding]:
    """R-08 (Ryhti): an area object has a regulation with main use or sub-area; a point or a line
    has none. Ryhti does not require the same information on every regulation (30.11.2026)."""
    if ctx.proposal.kind != "kaavakohde" or not ctx.proposal.regulations:
        return
    geometry = set(ctx.proposal.geometry_types)
    with_kind = [
        n for n, r in enumerate(ctx.proposal.regulations) if {MAIN_USE, SUB_AREA} & set(info_values(r))
    ]
    if not geometry:
        if with_kind:
            yield Finding(
                "Geometriatyyppi puuttuu: pääkäyttötarkoitus ja osa-alue edellyttävät aluemaista kohdetta.",
                case="geometria_tuntematon",
            )
        else:
            yield Finding(
                "Geometriatyyppi puuttuu: jos kohde on aluemainen, ryhmään tarvitaan pääkäyttötarkoitus tai osa-alue.",
                case="geometria_tuntematon",
            )
        return
    if "alue" in geometry and not with_kind:
        yield Finding(
            "Aluemaisen kohteen ryhmässä on oltava kaavamääräys, jonka lisätieto on pääkäyttötarkoitus tai osa-alue."
        )
    if geometry & {"piste", "viiva"} and "alue" not in geometry and with_kind:
        yield Finding(
            "Piste- tai viivamaisella kohteella ei saa olla pääkäyttötarkoitusta eikä osa-aluetta.",
            f"määräys {with_kind[0] + 1}",
        )


@check
def not_only_quantity(ctx: CheckContext) -> Iterator[Finding]:
    """R-09 (Ryhti): at least one regulation type that is not a quantity (a verbal one will do)."""
    if ctx.proposal.kind != "kaavakohde":
        return
    if not ctx.proposal.regulations:
        yield Finding(
            "Kaavakohteen ryhmässä ei ole kaavamääräyksiä: tarvitaan vähintään yksi kaavamääräys, joka ei ole suure."
        )
    elif not any(not ctx.is_quantity(r) for r in ctx.proposal.regulations):
        yield Finding("Kaavakohteen ryhmässä on oltava muukin kuin suureellinen kaavamääräys.")


@check
def general_group(ctx: CheckContext) -> Iterator[Finding]:
    if ctx.proposal.kind != "yleismaarays":
        return
    if not ctx.proposal.regulations and not ctx.proposal.recommendations:
        yield Finding("Yleismääräysryhmä on tyhjä.")
    for n, reg in enumerate(ctx.proposal.regulations):
        if {MAIN_USE, SUB_AREA} & set(info_values(reg)):
            yield Finding(
                "Yleismääräyksellä ei saa olla pääkäyttötarkoitusta eikä osa-aluetta.", f"määräys {n + 1}"
            )


@check
def letter_code_with_main_use(ctx: CheckContext) -> Iterator[Finding]:
    if any(MAIN_USE in info_values(r) for r in ctx.proposal.regulations) and not ctx.proposal.letter_code:
        yield Finding("Kirjaintunnus puuttuu ryhmästä, jossa on pääkäyttötarkoitus.")


# --------------------------------------------------------------------------------------
# R-12 – R-14


@check
def development_zone(ctx: CheckContext) -> Iterator[Finding]:
    """R-12: the code list description of *kehittämisvyöhyke* (an area, with a verbal regulation).
    Ryhti accepts both deviations (Syke test environment 30.11.2026): conflicts RK-04 and RK-05.
    With a sub-area a line or a point is rejected by Ryhti, which R-08 tells."""
    zones = [n for n, r in enumerate(ctx.proposal.regulations) if r.type.value == "kehittamisvyohyke"]
    if not zones:
        return
    geometry = ctx.proposal.geometry_types
    zone = ctx.proposal.regulations[zones[0]]
    if geometry and "alue" not in geometry and not {MAIN_USE, SUB_AREA} & set(info_values(zone)):
        yield Finding(
            f"Kehittämisvyöhykkeen geometria on {', '.join(geometry)}; koodiston kuvauksen mukaan se on alue.",
            f"määräys {zones[0] + 1}",
            "ei_aluemainen",
        )
    if not any(ctx.is_verbal_code(r) for r in ctx.proposal.regulations):
        yield Finding(
            "Kehittämisvyöhykkeeseen ei liity sanallista määräystä, joka kertoo, miten aluetta kehitetään.",
            f"määräys {zones[0] + 1}",
            "ei_sanallista",
        )


@check
def temporary_restriction(ctx: CheckContext) -> Iterator[Finding]:
    """R-14: a temporary regulation has the information "väliaikainen määräys"."""
    info, types = temporary_codes(ctx.kb)
    for n, reg in enumerate(ctx.proposal.regulations):
        if reg.type.value in types and info not in info_values(reg):
            yield Finding(f"{reg.type.value} edellyttää lisätietoa väliaikainen määräys.", f"määräys {n + 1}")


@check
def temporary_info_elsewhere(ctx: CheckContext) -> Iterator[Finding]:
    """R-22: "väliaikainen määräys" on a regulation that is not one of the temporary types: the
    code list description says the regulation itself is then temporary (Ryhti allows it, P3-04)."""
    info, types = temporary_codes(ctx.kb)
    for n, reg in enumerate(ctx.proposal.regulations):
        if info in info_values(reg) and reg.type.value not in types:
            yield Finding(
                f"Lisätieto väliaikainen määräys on kaavamääräyksessä {reg.type.value}. Koodiston mukaan se "
                "ilmaisee, että kaavamääräys on väliaikainen: tarkista, että tämä kaavamääräys on voimassa vain "
                f"määräajan. Ryhti vaatii lisätiedon määräaikaisille kaavamääräyksille ({', '.join(sorted(types))}).",
                f"määräys {n + 1}",
            )


# --------------------------------------------------------------------------------------
# R-16 – R-20


def signature_of_row(row: dict) -> frozenset:
    """The code combination of an annex 4 row (the suggestion source, ADR-0024)."""
    from kaavamaaraysavustaja.core.convert import VERBAL_TYPES, code_from_annex

    items = set()
    for value in row.get("kaavamaarayslajit", []):
        code = code_from_annex(value, REGULATION_TYPE)
        if code and code[1] not in VERBAL_TYPES:
            items.add(("laji", code[1]))
    for info in row.get("lisatiedot", []):
        laji = code_from_annex(info.get("laji"), ADDITIONAL_INFO_TYPE)
        if not laji:
            continue
        value = code_from_annex(info["arvo"], REGULATION_TYPE) if "arvo" in info else None
        items.add(("lisatieto", laji[1], value[1] if value else None))
    return frozenset(items)


@check
def general_targets_markings(ctx: CheckContext) -> Iterator[Finding]:
    """R-16 (plan data model): a general regulation group gathers regulations of the whole plan area."""
    if ctx.proposal.kind != "yleismaarays":
        return
    for hint in match.find_general_targets(ctx.unit.normalized_text):
        yield Finding(
            f'Yleismääräys koskee vain merkintöjä {", ".join(hint.letter_codes)}: "{hint.sentence}". '
            "Kaavatietomallin mukaan yleismääräysryhmä kokoaa koko kaava-aluetta koskevat määräykset "
            "(linjaus L-05)."
        )


@check
def recommendation_obligation(ctx: CheckContext) -> Iterator[Finding]:
    """R-17 (plan data model): a plan recommendation is a non-binding guideline."""
    for n, rec in enumerate(ctx.proposal.recommendations):
        found = match.obligation_words(ctx.kb, rec.text.get("fin", ""))
        if found:
            yield Finding(
                f"Kaavasuosituksessa on velvoittavia ilmauksia: {', '.join(found)}. Kaavatietomallin mukaan "
                "kaavasuositus on ei-velvoittava ohje.",
                f"suositus {n + 1}",
            )


@check
def source_text_intact(ctx: CheckContext) -> Iterator[Finding]:
    unit = ctx.unit
    verbal = ctx.text_regulations()
    if not unit.normalized_text:
        if verbal:
            yield Finding("Sanallinen määräys ilman lähdetekstiä.")
        return
    if ctx.proposal.kind == "ei_maarays":
        return
    texts = []
    for n, reg in enumerate(verbal):
        text = (reg.value.text or {}).get("fin", "") if reg.value else ""
        span = reg.text_span
        if span is None or unit.normalized_text[span[0] : span[1]] != text:
            yield Finding(
                "Sanallinen teksti ei ole merkki merkiltä lähdetekstin mukainen.",
                f"sanallinen määräys {n + 1}",
            )
        texts.append(text)
    if texts and "\n\n".join(texts) != unit.normalized_text:
        yield Finding("Sanalliset määräykset eivät kata lähdetekstiä kokonaan ja samassa järjestyksessä.")
    if not normalization_preserves_content(unit.raw_text, unit.normalized_text, unit.normalization_diff):
        yield Finding(
            "Normalisoitu teksti poikkeaa lähteestä muutenkin kuin asettelultaan ja erolistan korjauksilta."
        )
    pending = [c for c in unit.normalization_diff if c.needs_confirmation and c.part == "teksti"]
    if pending:
        yield Finding(
            f"Normalisoinnin erolistassa on {len(pending)} vahvistettavaa kohtaa: "
            + "; ".join(f"{c.raw} → {c.normalized}" for c in pending[:3]),
            case="vahvistettavat_muutokset",
        )


@check
def color_code_form(ctx: CheckContext) -> Iterator[Finding]:
    color = ctx.proposal.color_code
    if color is not None and not COLOR.match(color):
        yield Finding(f"Värikoodin on oltava muotoa #123456, nyt {color!r}.")
