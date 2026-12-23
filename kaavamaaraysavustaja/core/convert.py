"""Rule-based conversion of parsed units into proposals (plan 6.5 steps 4, 6 and 7).

No language model is used in phase 1. Each proposal carries rationales, interpretation
questions (K1–K15) and rule results; questions settled by a policy choice (L-01–L-07) are
stored as resolved with ``resolved_by = "linjaus L-0n"`` (ADR-0010).
"""

from __future__ import annotations

import copy
import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from kaavamaaraysavustaja import __version__ as ASSISTANT_VERSION
from kaavamaaraysavustaja.core import approved as approved_log
from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core import main_use, match, verbal_question
from kaavamaaraysavustaja.core import versions as versions_log
from kaavamaaraysavustaja.core.ingest import is_upper_heading
from kaavamaaraysavustaja.core.model import (
    AdditionalInfo,
    CodeRef,
    ConversionProject,
    Decision,
    GroupProposal,
    InterpretationQuestion,
    Meta,
    PolicyChoice,
    Provenance,
    QuestionOption,
    Rationale,
    Recommendation,
    Regulation,
    SourceDocument,
    SourceUnit,
    StructureEdit,
    UserVersion,
    Value,
    unit_name,
)
from kaavamaaraysavustaja.core.policy import IMPLEMENTED, PolicyLibrary, describe_choice
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase
from kaavamaaraysavustaja.knowledge.codelists import (
    ADDITIONAL_INFO_TYPE,
    REGULATION_TYPE,
    URI_PREFIX,
    VERBAL_REGULATION_TYPE,
    Code,
)
from kaavamaaraysavustaja.knowledge.files import read_yaml

KEY_NAMESPACE = uuid.UUID("7d0d6a2e-5a55-4a5e-9d6e-6b6d61000001")
VERBAL_TYPES = {"sanallinenMaarays", "suunnittelumaarays", "rakentamismaarays", "suojelumaarays"}
SMALL_WORDS = {
    "JA",
    "TAI",
    "ON",
    "SEN",
    "EI",
    "SAA",
    "YLI",
    "OLE",
    "NE",
    "SE",
    "KUN",
    "JOS",
    "VOI",
    "OSA",
    "UUSI",
}


@dataclass
class Context:
    kb: KnowledgeBase
    plan_level: str
    mode: str
    choices: dict[str, PolicyChoice]
    project_name: str
    keys: dict[str, int] = field(default_factory=dict)
    answers: dict[tuple[str, str], str] = field(default_factory=dict)  # (unit id, K-type) -> user option
    proposals: dict[str, GroupProposal] = field(default_factory=dict)  # unit id -> proposal (sub-areas)
    feature_types: dict[str, str] = field(default_factory=dict)  # unit id -> type of the layer (a plan)

    def answer(self, unit: SourceUnit, kind: str) -> str | None:
        return self.answers.get((unit.id, kind))

    def policy(self, policy_id: str) -> str:
        return self.choices[policy_id].option

    def describe(self, policy_id: str) -> str:
        return describe_choice(self.choices[policy_id])

    def ref(self, codelist: str, value: str) -> CodeRef:
        return CodeRef(self.kb.uri(codelist, value), self.kb.codelist_version(codelist))

    def key(self, *parts: str) -> str:
        return str(uuid.uuid5(KEY_NAMESPACE, "/".join((self.project_name, *parts))))


# --------------------------------------------------------------------------------------
# Helpers


def sentence_case(heading: str) -> str:
    """``TÄYDENTYVÄ KESKUSTA`` → ``Täydentyvä keskusta``; short acronyms stay (``VAK``)."""
    if not heading:
        return heading
    if not is_upper_heading(heading):
        return heading
    out = []
    for token in heading.split(" "):
        letters = re.sub(r"[^A-ZÄÖÅa-zäöå]", "", token)
        if 1 < len(letters) <= 3 and letters.isupper() and letters not in SMALL_WORDS:
            out.append(token)
        else:
            out.append(token.lower())
    text = " ".join(out)
    return text[:1].upper() + text[1:]


def code_from_annex(value: Any, default_codelist: str) -> tuple[str, str] | None:
    """Annex 4 code cell: ``"keskustatoimintojenAlue"`` or ``{koodisto, koodi}``."""
    if isinstance(value, str):
        return default_codelist, value
    if isinstance(value, dict) and "koodi" in value:
        return value.get("koodisto", default_codelist), str(value["koodi"])
    return None


def question(
    ctx: Context,
    unit: SourceUnit,
    kind: str,
    text: str,
    options: list[tuple[str, str, str]],
    recommendation: str | None,
    basis: str,
    resolved_by: str | None = None,
    answer: str | None = None,
) -> InterpretationQuestion:
    return InterpretationQuestion(
        id=f"{unit.id}-{kind}",
        kind=kind,
        question=text,
        options=[QuestionOption(i, d, c) for i, d, c in options],
        recommendation=recommendation,
        basis=basis,
        answer=answer,
        resolved_by=resolved_by,
    )


def policy_question(
    ctx: Context, unit: SourceUnit, kind: str, policy_id: str, text: str, basis: str
) -> InterpretationQuestion:
    choice = ctx.choices[policy_id]
    return InterpretationQuestion(
        id=f"{unit.id}-{kind}",
        kind=kind,
        question=text,
        options=[],
        recommendation=choice.option,
        basis=basis,
        answer=choice.option,
        resolved_by=f"linjaus {policy_id}",
    )


@lru_cache(maxsize=4)
def _policy_library(path: str) -> PolicyLibrary:
    return PolicyLibrary.load(Path(path))


def text_split_question(ctx: Context, unit: SourceUnit, count: int, hits: list) -> InterpretationQuestion:
    """K10 *Tekstin jako* (ADR-0031): a text of several paragraphs is one verbal regulation or one
    per paragraph. Settled by the default of L-03, but the card has the options, so the user can
    choose for this group (a decision); the text stays character for character either way."""
    choice = ctx.choices["L-03"]
    policy = _policy_library(str(ctx.kb.directory / ctx.kb.manifest["linjaukset"])).policies["L-03"]
    usable = IMPLEMENTED.get("L-03") or set(policy.options)
    options = [
        (
            value,
            policy.labels.get(value, value)[:1].upper() + policy.labels.get(value, value)[1:],
            policy.effects.get(value, ""),
        )
        for value in policy.options
        if value in usable
    ]
    topics = sorted({h.value for h in hits})
    basis = f"Tekstissä on {count} kappaletta" + (f"; aiheet {', '.join(topics)}" if len(topics) > 1 else "")
    return InterpretationQuestion(
        id=f"{unit.id}-K10",
        kind="K10",
        question=f"Tekstin jako: {count} kappaletta.",
        options=[QuestionOption(i, d, c) for i, d, c in options],
        recommendation=choice.option,
        basis=f"{basis}. Oletus: {ctx.describe('L-03')}.",
        answer=choice.option,
        resolved_by="linjaus L-03",
    )


# --------------------------------------------------------------------------------------
# Structure (non-verbal regulations)


@dataclass
class Structure:
    regulations: list[Regulation] = field(default_factory=list)
    rationale: list[Rationale] = field(default_factory=list)
    geometry: list[str] = field(default_factory=list)
    title: str | None = None
    letter_code: str | None = None  # the letter code of the annex 4 row (suggestion source), if any
    confidence: str = "matala"
    method: str = ""
    annex_row: dict[str, Any] | None = None
    exact_annex: bool = False
    approved: dict[str, Any] | None = None  # the approved conversion (hyvaksytyt.yaml), if used


def regulation_from_codes(
    ctx: Context,
    unit: SourceUnit,
    index: int,
    type_code: str,
    infos: list[tuple[str, str, tuple[str, str] | None]],
) -> Regulation:
    """``infos`` = (codelist, info code, optional (codelist, value code))."""
    additional = []
    for codelist, info, value in infos:
        info_value = None
        if value:
            value_codelist, value_code = value
            info_value = Value("Code", code=ctx.ref(value_codelist, value_code))
        additional.append(AdditionalInfo(ctx.ref(codelist, info), info_value))
    return Regulation(
        key=ctx.key(unit.id, f"r{index}"),
        type=ctx.ref(REGULATION_TYPE, type_code),
        additional_infos=additional,
    )


def structure_from_annex(ctx: Context, unit: SourceUnit, found: list[match.AnnexMatch]) -> Structure:
    chosen = match.choose_geometry_row(found, unit.geometry_hint)
    row = chosen.row
    infos: list[tuple[str, str, tuple[str, str] | None]] = []
    notes = []
    for item in row.get("lisatiedot", []):
        laji = code_from_annex(item.get("laji"), ADDITIONAL_INFO_TYPE)
        if not laji or laji[0] != ADDITIONAL_INFO_TYPE:
            notes.append(f"liitteen 4 lisätieto {item.get('laji')!r} ohitettu")
            continue
        value = code_from_annex(item["arvo"], REGULATION_TYPE) if "arvo" in item else None
        infos.append((ADDITIONAL_INFO_TYPE, laji[1], value))
    for modifier in chosen.modifiers:
        infos.append((ADDITIONAL_INFO_TYPE, modifier.info_code, None))
    regulations = []
    for n, type_value in enumerate(row.get("kaavamaarayslajit", [])):
        type_code = code_from_annex(type_value, REGULATION_TYPE)
        if not type_code or type_code[0] != REGULATION_TYPE:
            notes.append(f"liitteen 4 kaavamääräyslaji {type_value!r} ohitettu")
            continue
        if type_code[1] in VERBAL_TYPES:
            continue  # the verbal regulation comes from the source text
        regulations.append(regulation_from_codes(ctx, unit, n, type_code[1], infos))
    exact = chosen.how == "otsikko"
    how = {
        "otsikko": "Merkinnän nimi vastaa vakiomääräysluettelon (liite 4) määräystä",
        "otsikko_maareet": "Merkinnän nimi ilman määreitä vastaa liitteen 4 vakiomääräystä",
        "tunnus": "Kirjaintunnus vastaa liitteen 4 vakiomääräystä",
    }[chosen.how]
    codes = " + ".join([*(r.type.value for r in regulations), *(i[1] for i in infos)])
    confidence = "korkea" if exact else "keskitaso"
    rationale = [
        Rationale(
            f"{how} {row.get('kirjaintunnus') or ''} {row['otsikko']}; rakenne {codes}.".replace("  ", " "),
            "vakioluettelo",
            confidence,
            reference=chosen.reference,
        )
    ]
    if chosen.modifiers:
        rationale.append(
            Rationale(
                "Otsikon määreet lisätietoina: "
                + ", ".join(f"{m.word.upper()} → {m.info_code}" for m in chosen.modifiers),
                "sanasto",
                "keskitaso",
                quote=unit.heading,
                reference="Sanasto v1 / maareet",
            )
        )
    for correction_id in row.get("korjaukset", []):
        correction = ctx.kb.corrections.get(correction_id, {})
        rationale.append(
            Rationale(
                f"Rakenne on vakiomääräysluettelon rivin koodiston mukaiseksi korjattu versio ({correction_id})"
                + ("; korjaus on vahvistamaton." if correction.get("vahvistettava") else "."),
                "vakioluettelo",
                "keskitaso" if correction.get("vahvistettava") else confidence,
                reference="knowledge/katja/annex4_corrections.yaml",
            )
        )
        if correction.get("vahvistettava"):
            confidence = "keskitaso"
    # Open findings of the annex 4 table (laaturaportti) are not shown to the user (ADR-0024): a
    # code the knowledge base cannot check gets the R-01 note.
    for note in notes:
        rationale.append(Rationale(note, "vakioluettelo", "matala"))
    if len(found) > 1:
        alternatives = ", ".join(
            f"{m.row.get('geometria')} (rivi {m.row['rivi']})" for m in found if m is not chosen
        )
        rationale.append(
            Rationale(
                f"Valittu geometria {row.get('geometria')}; muut liitteen rivit: {alternatives}.",
                "vakioluettelo",
                "keskitaso",
            )
        )
    return Structure(
        regulations=regulations,
        rationale=rationale,
        geometry=[row["geometria"]] if row.get("geometria") else [],
        title=row["otsikko"] if exact else None,
        letter_code=row.get("kirjaintunnus"),
        confidence=confidence,
        method="vakioluettelo",
        annex_row=row,
        exact_annex=exact,
    )


def structure_from_code(ctx: Context, unit: SourceUnit, found: match.CodeMatch) -> Structure:
    code = found.code
    _, modifiers = match.split_modifiers(ctx.kb, unit.heading or "")
    infos: list[tuple[str, str, tuple[str, str] | None]] = []
    geometry = [unit.geometry_hint] if unit.geometry_hint else []
    is_reservation = code.in_extension(match.AREA_RESERVATION, ctx.kb.valid_on)
    rows = [
        r
        for r in ctx.kb.annex.get(ctx.plan_level, [])
        if [
            code_from_annex(v, REGULATION_TYPE)
            for v in r.get("kaavamaarayslajit", [])
            if (code_from_annex(v, REGULATION_TYPE) or ("", ""))[1] not in VERBAL_TYPES
        ]
        == [(REGULATION_TYPE, code.value)]
    ]
    annex_note = None
    if rows and not is_reservation:
        # Structure of the same code in annex 4 (e.g. kehittamisalue + osaAlue, area).
        row = match.choose_geometry_row([match.AnnexMatch(r, "koodi") for r in rows], unit.geometry_hint).row
        for item in row.get("lisatiedot", []):
            laji = code_from_annex(item.get("laji"), ADDITIONAL_INFO_TYPE)
            if laji and laji[0] == ADDITIONAL_INFO_TYPE:
                value = code_from_annex(item["arvo"], REGULATION_TYPE) if "arvo" in item else None
                infos.append((ADDITIONAL_INFO_TYPE, laji[1], value))
        geometry = geometry or ([row["geometria"]] if row.get("geometria") else [])
        annex_note = f"Rakenne kuten liitteen 4 rivillä {row['rivi']} ({row.get('kirjaintunnus') or '–'} {row['otsikko']})."
    elif is_reservation and (not geometry or geometry == ["alue"]):
        infos.append((ADDITIONAL_INFO_TYPE, "paakayttotarkoitus", None))
        geometry = ["alue"]
    infos += [(ADDITIONAL_INFO_TYPE, m.info_code, None) for m in modifiers]
    regulation = regulation_from_codes(ctx, unit, 0, code.value, infos)
    rationale = [
        Rationale(
            f'Merkinnän nimi vastaa kaavamääräyslajin {code.value} nimeä "{code.name.get("fi")}"'
            + (" (osittain)" if found.how == "nimi_osittain" else "")
            + (
                ". Koodi kuuluu Aluevaraus-hierarkiaan, joten lisätieto on pääkäyttötarkoitus."
                if is_reservation
                else "."
            ),
            "koodisto",
            "keskitaso",
            quote=unit.heading,
            reference=f"Koodin kuvaus: {code.value}",
        )
    ]
    if annex_note:
        rationale.append(Rationale(annex_note, "vakioluettelo", "keskitaso"))
    if modifiers:
        rationale.append(
            Rationale(
                "Otsikon määreet lisätietoina: "
                + ", ".join(f"{m.word.upper()} → {m.info_code}" for m in modifiers),
                "sanasto",
                "keskitaso",
                quote=unit.heading,
            )
        )
    return Structure([regulation], rationale, geometry, None, None, "keskitaso", "koodisto")


def structure_from_mixed(ctx: Context, unit: SourceUnit, codes: list) -> Structure:
    """K2 recommendation: a combination of main uses, each regulation with paakayttotarkoitus
    (Ryhti: at most one main use per regulation; Syke accepted two in a group 30.11.2026)."""
    regulations = [
        regulation_from_codes(ctx, unit, n, code.value, [(ADDITIONAL_INFO_TYPE, "paakayttotarkoitus", None)])
        for n, code in enumerate(codes)
    ]
    rationale = [
        Rationale(
            "Sekoittunut käyttötarkoitus määräysyhdistelmänä: "
            + " + ".join(f'{c.value} ("{c.name.get("fi")}")' for c in codes)
            + ", kukin omana kaavamääräyksenään pääkäyttötarkoituksineen.",
            "saanto",
            "matala",
            quote=unit.heading,
            reference="Ryhti: enintään yksi pääkäyttötarkoitus kaavamääräystä kohden; suunnitelma 6.10 K2",
        )
    ]
    return Structure(regulations, rationale, ["alue"], None, None, "matala", "saanto")


def regulation_signature(kb: KnowledgeBase, regulations: list[Regulation]) -> set:
    """The code combination compared with annex 4 rows (verbal types and *väliaikainen määräys*
    left out: annex 4 does not list it for mrr and mrk, Ryhti requires it, R-14)."""
    from kaavamaaraysavustaja.core.rules.checks import temporary_codes

    temporary, _ = temporary_codes(kb)
    items = set()
    for reg in regulations:
        if reg.type.value in VERBAL_TYPES:
            continue
        items.add(("laji", reg.type.value))
        for info in reg.additional_infos:
            if info.type.value == temporary:
                continue
            items.add(
                (
                    "lisatieto",
                    info.type.value,
                    info.value.code.value if info.value and info.value.code else None,
                )
            )
    return items


def letter_code_by_signature(ctx: Context, regulations: list[Regulation]) -> dict[str, Any] | None:
    """Annex 4 row with the same code combination (for a letter code missing from the source)."""
    from kaavamaaraysavustaja.core.rules.checks import signature_of_row

    items = regulation_signature(ctx.kb, regulations)
    if not items:
        return None
    for row in ctx.kb.annex.get(ctx.plan_level, []):
        if row.get("kirjaintunnus") and signature_of_row(row) == frozenset(items):
            return row
    return None


def structure_from_keyword(ctx: Context, unit: SourceUnit, entry: dict[str, Any]) -> Structure:
    infos = [(ADDITIONAL_INFO_TYPE, code, None) for code in entry.get("lisatiedot", [])]
    regulation = regulation_from_codes(ctx, unit, 0, entry["kaavamaarayslaji"], infos)
    rationale = [
        Rationale(
            f'Liitteestä 4 tai koodien nimistä ei löytynyt vastinetta. Otsikon sana "{entry["alku"]}" '
            f"ohjaa lähimpään koodiin {entry['kaavamaarayslaji']}.",
            "sanasto",
            "matala",
            quote=unit.heading,
            reference="Sanasto v1 / otsikon_avainsanat",
        )
    ]
    geometry = (
        [unit.geometry_hint]
        if unit.geometry_hint
        else ([entry["geometria"]] if entry.get("geometria") else [])
    )
    return Structure([regulation], rationale, geometry, None, None, "matala", "sanasto")


def lowercase_use(kb: KnowledgeBase, plan_level: str, letter_code: str | None) -> tuple[dict, str] | None:
    """(annex 4 row, code) of the area reservation whose letter code ``c-1`` or ``km`` is in lower case."""
    base = match.base_letter_code(letter_code or "")
    if not base or not base.islower():
        return None
    rows = [r for r in kb.annex.get(plan_level, []) if r.get("kirjaintunnus") == base.upper()]
    rows = [r for r in rows if any(i.get("laji") == "paakayttotarkoitus" for i in r.get("lisatiedot", []))]
    target = code_from_annex(rows[0]["kaavamaarayslajit"][0], REGULATION_TYPE) if rows else None
    return (rows[0], target[1]) if target else None


def _targeting(targets: Iterable[str]) -> list[tuple[str, str, tuple[str, str] | None]]:
    return [(ADDITIONAL_INFO_TYPE, "kayttotarkoituskohdistus", (REGULATION_TYPE, t)) for t in targets]


def _names(codes: Iterable[Code]) -> str:
    return ", ".join(f"{c.name.get('fi', c.value)} ({c.value})" for c in codes)


def answer_targets(ctx: Context, option: str | None) -> list[Code]:
    """The uses the user targeted a sub-area at, those choosable on this plan level."""
    codes = {c.value: c for c in choosable_codes(ctx.kb, ctx.plan_level)}
    return [codes[t] for t in decision_log.targets_of(option) if t in codes]


def structure_of_sub_area(
    ctx: Context, unit: SourceUnit, code: Code, targets: list[Code], rationale: Rationale
) -> Structure:
    """A sub-area with the code and the uses it is targeted at (ADR-0036)."""
    _, modifiers = match.split_modifiers(ctx.kb, unit.heading or "")
    infos = [(ADDITIONAL_INFO_TYPE, "osaAlue", None), *_targeting(t.value for t in targets)]
    infos += [(ADDITIONAL_INFO_TYPE, m.info_code, None) for m in modifiers]
    regulation = regulation_from_codes(ctx, unit, 0, code.value, infos)
    confidence = "korkea" if rationale.method == "kayttaja" else "matala"
    return Structure([regulation], [rationale], ["alue"], None, None, confidence, rationale.method)


def lowercase_index_structure(
    ctx: Context, unit: SourceUnit
) -> tuple[Structure, InterpretationQuestion] | None:
    """K1: ``c-1`` next to an annex ``C`` → sub-area (development zone targeting C) or reservation.
    When the source tells that the object is a sub-area, its regulation type is asked."""
    found = lowercase_use(ctx.kb, ctx.plan_level, unit.letter_code)
    if found is None:
        return None
    row, target = found
    code = unit.letter_code or ""
    base = match.base_letter_code(code)
    known = ctx.feature_types.get(unit.id) == "osa-alue"
    use = ctx.kb.index.get(REGULATION_TYPE, target)
    use_name = use.name.get("fi", target) if use else target
    answer = ctx.answer(unit, "K1")
    if known:
        text = f"Valitse osa-alueen kaavamääräyslaji – {code} {unit.heading}"
        options = [
            (
                decision_log.AS_SUB_AREA,
                f"{use_name} osa-alueena",
                "Tunnusta vastaava kaavamääräyslaji ja lisätieto osa-alue.",
            ),
            (
                "osa_alue",
                f"Kehittämisvyöhyke, joka kohdistuu käyttötarkoitukseen {use_name}",
                "Sopii, jos määräys koskee alueen kehittämistä. Kohdistuksen voi vaihtaa.",
            ),
        ]
        recommendation = decision_log.AS_SUB_AREA
        basis = (
            f"Kohde on osa-alue, ja sen tunnus {code} on pienaakkosin. Tunnus {row['kirjaintunnus']} on "
            f"vakiomääräysluettelossa (liite 4) {use_name}."
        )
    else:
        text = f"Aluevaraus vai osa-alue? – {code} {unit.heading}"
        options = [
            (
                "osa_alue",
                f"Osa-alue: kehittämisvyöhyke, joka kohdistuu käyttötarkoitukseen {target}",
                "Kartalla osa-alueen rajaus aluevarauksen päällä.",
            ),
            (
                "aluevaraus",
                f"Aluevaraus: {target} + pääkäyttötarkoitus, tunnus {base.upper()}{code[len(base) :]}",
                "Kohde on kaavan pohja-aluevaraus; ei sovi, jos samalla alueella on erillinen aluevaraus.",
            ),
        ]
        recommendation = "osa_alue"
        basis = "Pienaakkosin kirjoitettu tunnus on liitteessä 4 osa-alueille tyypillinen. Varmistus vektoriaineistosta (vaihe 4)."

    def asked() -> InterpretationQuestion:
        return question(ctx, unit, "K1", text, options, recommendation, basis)

    reference = f"Katja liite 4 / rivi {row['rivi']}"
    own = user_code_choice(ctx, unit, "K1")
    targets = answer_targets(ctx, answer)
    if own is not None:
        options.append(
            (answer, own_code_option(own, targets)[1], "Ryhmän rakenne tehdään tästä kaavamääräyslajista.")
        )
        claim = f"Käyttäjä valitsi osa-alueen kaavamääräyslajiksi {_names([own])}"
        claim += f", kohdistus: {_names(targets)}." if targets else "."
        return structure_of_sub_area(ctx, unit, own, targets, Rationale(claim, "kayttaja", "korkea")), asked()
    if decision_log.is_zone(answer):
        options.append((answer, zone_text(targets), ""))
        return structure_from_zone(ctx, unit, targets), asked()
    if answer == "aluevaraus" and not known:
        regulation = regulation_from_codes(
            ctx, unit, 0, target, [(ADDITIONAL_INFO_TYPE, "paakayttotarkoitus", None)]
        )
        rationale = [
            Rationale(
                f"Käyttäjän ratkaisu K1: aluevaraus {target} + pääkäyttötarkoitus "
                f"(liitteen 4 rivi {row['rivi']} {row['kirjaintunnus']} {row['otsikko']}).",
                "kayttaja",
                "korkea",
                reference=reference,
            )
        ]
        return Structure([regulation], rationale, ["alue"], None, None, "keskitaso", "kayttaja"), asked()
    if known and answer != "osa_alue" and use is not None:
        settled = answer in (decision_log.AS_SUB_AREA, "aluevaraus")
        rationale = Rationale(
            f"Kohde on osa-alue, ja tunnus {code} vastaa vakiomääräysluettelon (liite 4) riviä "
            f"{row['kirjaintunnus']} {row['otsikko']}: kaavamääräyslaji {target} osa-alueena.",
            "kayttaja" if settled else "saanto",
            "korkea" if settled else "matala",
            quote=f"{code} {unit.heading}",
            reference=reference,
        )
        return structure_of_sub_area(ctx, unit, use, [], rationale), asked()
    regulation = regulation_from_codes(
        ctx, unit, 0, "kehittamisvyohyke", [(ADDITIONAL_INFO_TYPE, "osaAlue", None), *_targeting([target])]
    )
    rationale = [
        Rationale(
            f"Pienaakkosin kirjoitettu indeksoitu tunnus {code} on liitteessä 4 osa-alueille tyypillinen; "
            f"liitteen 4 aluevaraus {row['kirjaintunnus']} {row['otsikko']} on oma merkintänsä. Ehdotus: "
            f"kehittämisvyöhyke (osa-alue), joka kohdistuu käyttötarkoitukseen {target}.",
            "saanto",
            "matala",
            quote=f"{code} {unit.heading}",
            reference=f"Katja liite 4 / rivi {row['rivi']}; suunnitelma 6.10 K1",
        )
    ]
    return Structure([regulation], rationale, ["alue"], None, None, "matala", "saanto"), asked()


# --------------------------------------------------------------------------------------
# Verbal regulations


def verbal_regulations(
    ctx: Context, unit: SourceUnit, start_index: int, development_zone: bool = False
) -> tuple[list[Regulation], list[Rationale]]:
    text = unit.normalized_text
    if not text:
        return [], []
    own_split = ctx.answer(unit, "K10")  # the group's own choice (card Tekstin jako, ADR-0031)
    if (own_split or ctx.policy("L-03")) == "kappaleittain":
        paragraphs = text.split("\n\n")
    else:
        paragraphs = [text]
    regulations: list[Regulation] = []
    rationale: list[Rationale] = []
    offset = 0
    for n, paragraph in enumerate(paragraphs):
        start = text.index(paragraph, offset)
        offset = start + len(paragraph)
        type_code, keyword = match.verbal_regulation_type(ctx.kb, paragraph, ctx.policy("L-04"))
        if ctx.policy("L-04") == "kehittamisvyohyke_suunnittelumaarays" and development_zone:
            type_code, keyword = "suunnittelumaarays", None
        hits = match.find_verbal_types(ctx.kb, paragraph)
        reg = Regulation(
            key=ctx.key(unit.id, f"s{n}"),
            type=ctx.ref(REGULATION_TYPE, type_code),
            value=Value("LocalizedText", text={"fin": paragraph}),
            verbal_types=[ctx.ref(VERBAL_REGULATION_TYPE, h.code) for h in hits],
            text_span=(start, start + len(paragraph)),
        )
        reg.rationale.append(
            Rationale(
                "Sanallinen teksti siirtyy merkki merkiltä lähteen mukaisena (VOOKA-tila)."
                if ctx.mode == "vooka"
                else "Sanallinen teksti lähteen mukaisena.",
                "saanto",
                "korkea",
                reference="Periaate P2; ADR-0007",
            )
        )
        reg.rationale.append(
            Rationale(
                f"Kaavamääräyslaji {type_code}"
                + (f' (sana "{keyword}")' if keyword else "")
                + f": {ctx.describe('L-04')}.",
                "linjaus",
                "korkea",
                reference="knowledge/org/tampere/linjaukset.yaml",
            )
        )
        for hit in hits:
            reg.rationale.append(
                Rationale(
                    f'Sanallisen määräyksen laji {hit.code}: sana "{hit.keyword}" ({hit.count} osumaa).',
                    "sanasto",
                    "keskitaso",
                    quote=hit.quote,
                    reference="Sanasto v1 / sanallisen_lajit",
                )
            )
        regulations.append(reg)
    if len(paragraphs) > 1:
        rationale.append(
            Rationale(
                f"Teksti jaettu {len(paragraphs)} kappaleeseen: "
                + ("käyttäjän ratkaisu tälle ryhmälle." if own_split else f"{ctx.describe('L-03')}."),
                "kayttaja" if own_split else "linjaus",
                "korkea",
            )
        )
    return regulations, rationale


# --------------------------------------------------------------------------------------
# Units


def letter_code_for(
    ctx: Context,
    unit: SourceUnit,
    structure: Structure,
    questions: list[InterpretationQuestion],
    rationale: list[Rationale],
) -> str | None:
    source = unit.letter_code
    katja = structure.letter_code if structure.annex_row else None
    if not katja and not structure.annex_row and structure.method in ("koodisto", "saanto"):
        row = letter_code_by_signature(ctx, structure.regulations)
        if row:
            katja = row["kirjaintunnus"]
            rationale.append(
                Rationale(
                    f"Koodiyhdistelmä vastaa liitteen 4 riviä {row['rivi']} ({row['kirjaintunnus']} {row['otsikko']}).",
                    "vakioluettelo",
                    "keskitaso",
                    reference=f"Katja liite 4 / rivi {row['rivi']}",
                )
            )
            structure.annex_row = row
    if ctx.policy("L-06") == "katja" and katja:
        chosen = katja
    else:
        chosen = source or katja
    if katja and source != katja:
        questions.append(
            policy_question(
                ctx,
                unit,
                "K14",
                "L-06",
                f"Kirjaintunnus: lähteessä {source or 'ei tunnusta'}, liitteessä 4 {katja}.",
                f"Valittu {chosen}: {ctx.describe('L-06')}.",
            )
        )
        rationale.append(
            Rationale(
                f"Kirjaintunnus {chosen}"
                + (
                    " otettu liitteestä 4, koska lähteessä tunnus on vain symbolissa; vahvistetaan vektoriaineistosta."
                    if not source
                    else f" ({ctx.describe('L-06')})."
                ),
                "linjaus",
                "keskitaso" if not source else "korkea",
                reference=ctx.describe("L-06"),
            )
        )
    return chosen


def choosable_codes(kb: KnowledgeBase, plan_level: str) -> list[Code]:
    """Regulation types the user may choose for a group (K5): valid codes of the plan level,
    not header-level, not verbal and not quantities (those are added by the text)."""
    return [
        code
        for code in kb.index.usable_codes(REGULATION_TYPE, plan_level, kb.valid_on)
        if code.value not in VERBAL_TYPES
        and code.parent not in VERBAL_TYPES
        and not code.in_extension(match.QUANTITY, kb.valid_on)
    ]


def user_code_choice(ctx: Context, unit: SourceUnit, kind: str = "K5") -> Code | None:
    """The code of an answer ``koodi:…``, if it is choosable on this plan level."""
    value = decision_log.chosen_code(ctx.answer(unit, kind))
    if not value:
        return None
    return next((c for c in choosable_codes(ctx.kb, ctx.plan_level) if c.value == value), None)


def main_use_choice(ctx: Context, unit: SourceUnit) -> Code | None:
    """The answer to *Valitse pääkäyttötarkoitus* (K17), if the code can be a main use."""
    code = user_code_choice(ctx, unit, main_use.QUESTION)
    return code if code and code.in_extension(match.AREA_RESERVATION, ctx.kb.valid_on) else None


def own_code_option(code: Code, targets: Iterable[Code] = ()) -> tuple[str, str]:
    option, text = f"{decision_log.CODE_OPTION}{code.value}", f"Oma valinta koodistosta: {_names([code])}"
    targets = list(targets)
    if targets:
        option += decision_log.TARGETS_MARK + ",".join(t.value for t in targets)
        text += f", kohdistus: {_names(targets)}"
    return option, text


def zone_text(targets: list[Code]) -> str:
    return "Kehittämisvyöhyke" + (
        f", joka kohdistuu käyttötarkoitukseen {_names(targets)}" if targets else ""
    )


def zone_possible(ctx: Context, unit: SourceUnit) -> bool:
    """May the group be a development zone? The code list describes it as an area, and on an area
    reservation it cannot be the main use: a sub-area only (ADR-0032 K-4)."""
    feature_type = ctx.feature_types.get(unit.id)
    if feature_type:
        return feature_type == "osa-alue"
    return unit.geometry_hint in (None, "alue")


def structure_from_zone(ctx: Context, unit: SourceUnit, targets: list[Code]) -> Structure:
    """Answered *kehittämisvyöhyke*: a sub-area, with the uses it is targeted at if chosen."""
    infos = [(ADDITIONAL_INFO_TYPE, "osaAlue", None), *_targeting(t.value for t in targets)]
    claim = "Käyttäjän ratkaisu: kehittämisvyöhyke (osa-alue)"
    if targets:
        claim += f", joka kohdistuu käyttötarkoitukseen {_names(targets)}"
    regulation = regulation_from_codes(ctx, unit, 0, decision_log.ZONE_OPTION, infos)
    rationale = [Rationale(f"{claim}.", "kayttaja", "korkea")]
    return Structure([regulation], rationale, ["alue"], None, None, "korkea", "kayttaja")


def zone_choice(ctx: Context, unit: SourceUnit) -> list[Code] | None:
    """The target uses of the K5 answer *kehittämisvyöhyke*; None when it was not chosen."""
    answer = ctx.answer(unit, "K5")
    if not decision_log.is_zone(answer) or not zone_possible(ctx, unit):
        return None
    targets = answer_targets(ctx, answer)
    return None if decision_log.targets_of(answer) and not targets else targets


def structure_from_user_code(
    ctx: Context, unit: SourceUnit, code: Code, *, as_main_use: bool = False
) -> Structure:
    """The structure of a code chosen by the user, built as for a code found by its name.

    When the type of the plan object is not known, nothing is assumed: the group gets only the
    code, and the type is asked (K8, ADR-0034). ``as_main_use``: the answer to *Valitse
    pääkäyttötarkoitus* (K17), always an area reservation."""
    structure = structure_from_code(ctx, unit, match.CodeMatch(code, 1.0, "kayttaja"))
    if unit.geometry_hint is None and not as_main_use:
        _, modifiers = match.split_modifiers(ctx.kb, unit.heading or "")
        infos = [(ADDITIONAL_INFO_TYPE, m.info_code, None) for m in modifiers]
        structure.regulations = [regulation_from_codes(ctx, unit, 0, code.value, infos)]
        structure.geometry = []
    reservation = main_use.has(structure.regulations, main_use.MAIN_USE)
    structure.rationale[0] = Rationale(
        f'Käyttäjä valitsi kaavamääräyslajin {code.value} ("{code.name.get("fi")}") koodistosta '
        "(tulkintakysymys K5)"
        + (
            ". Koodi kuuluu Aluevaraus-hierarkiaan, joten lisätieto on pääkäyttötarkoitus."
            if reservation
            else "."
        ),
        "kayttaja",
        "korkea",
        reference=f"Koodin kuvaus: {code.value}",
    )
    structure.confidence = "korkea"
    return structure


def k5_question(
    ctx: Context,
    unit: SourceUnit,
    heading: str,
    chosen: Code | None = None,
    structure: Structure | None = None,
    targets: Iterable[Code] = (),
) -> InterpretationQuestion:
    """No suitable code: the options tell what each gives. ``structure`` is the assistant's
    proposal (None: the user has already chosen something else)."""
    if structure is None:
        nearest = "Avustajan ehdotus: lähin koodi tai vain sanallinen määräys"
    else:
        names = [edit_log.code_name(ctx.kb, r.type) for r in structure.regulations]
        nearest = f"{' ja '.join(names)}: lähin koodi" if names else "Vain sanallinen määräys"
    targets = list(targets)
    options = [("lahin_koodi", nearest, "Tapaus kirjataan koodiston puutteeksi.")]
    if zone_possible(ctx, unit):
        options.append(
            (
                decision_log.ZONE_OPTION,
                "Kehittämisvyöhyke",
                "Osa-alue aluevarauksen päällä. Voit rajata sen tiettyyn käyttötarkoitukseen.",
            )
        )
        if chosen is None and targets:
            option = decision_log.zone_option(t.value for t in targets)
            options.append((option, zone_text(targets), ""))
    if chosen is not None:
        options.append(
            (*own_code_option(chosen, targets), "Ryhmän rakenne tehdään tästä kaavamääräyslajista.")
        )
    return question(
        ctx,
        unit,
        "K5",
        f"Koodistosta puuttuu sopiva koodi – {heading}",
        options,
        "lahin_koodi",
        "Suunnitelma 6.10 K5: lähin perusteltu koodi; tapaus kirjataan koodiston puutteeksi.",
    )


# --------------------------------------------------------------------------------------
# The user's version (ADR-0022) and the change list of the settings file (ADR-0019, ADR-0020)


def edit_key(ctx: Context, unit: SourceUnit):
    """Keys of regulations added by the user: stable over re-runs."""
    return lambda code: ctx.key(unit.id, f"muokkaus-{code}")


def apply_edit_list(
    ctx: Context, unit: SourceUnit, proposal: GroupProposal, user_edits: list[StructureEdit]
) -> tuple[GroupProposal, list[str], list[edit_log.Applied]]:
    """The changes of a settings file (``muokkaukset``) on a copy of ``proposal``.

    Returns the changed group, what changed (in plain language) and the results. If the changed
    combination of codes is an annex 4 row, its letter code is used.
    """
    changed = copy.deepcopy(proposal)
    applied = edit_log.apply(ctx.kb, changed.regulations, user_edits, edit_key(ctx, unit))
    notes = [r.claim for r in edit_log.rationale(ctx.kb, applied)]
    if not edit_log.changed(applied):
        return changed, notes, applied
    if not changed.geometry_types and any(edit_log.MAIN_USE in a.auto for a in applied):
        changed.geometry_types = ["alue"]  # an area reservation added by the user
    row = letter_code_by_signature(ctx, changed.regulations)
    if row is not None and row.get("kirjaintunnus") and row["kirjaintunnus"] != changed.letter_code:
        changed.letter_code = row["kirjaintunnus"]
        notes.append(
            f"Muokattu koodiyhdistelmä vastaa liitteen 4 riviä {row['rivi']} ({row['kirjaintunnus']} "
            f"{row['otsikko']}), joten kirjaintunnus on {row['kirjaintunnus']}."
        )
    return changed, notes, applied


def apply_versions(
    ctx: Context,
    project: ConversionProject,
    versions: list[UserVersion],
    user_edits: list[StructureEdit],
    engine: Any,
) -> list[str]:
    """The user's versions are the result (ADR-0022); the assistant's proposal is kept.

    A version whose source text has changed is kept but not used: the user decides. Changes
    of a settings file are made on the version (or on the assistant's proposal) and saved as
    the version. Returns warnings.
    """
    warnings: list[str] = []
    stored: list[UserVersion] = []
    by_unit = edit_log.by_unit(user_edits, project.units)
    for unit in project.units:
        assistant = unit.proposal
        if assistant is None:
            continue
        version = versions_log.find(versions, unit)
        edits_here = by_unit.get(unit.id, [])
        usable = version is not None and version.source_hash == versions_log.source_hash(unit)
        if version is not None and not usable:
            stored.append(version)
            warnings.append(
                f"{unit_name(unit)}: lähdeteksti on muuttunut käyttäjän version jälkeen, joten "
                "versiota ei käytetty (valitse Muokkaa-välilehdellä)."
            )
            unit.assistant_proposal = copy.deepcopy(assistant)
            continue
        if version is None and not edits_here:
            continue
        current = versions_log.to_proposal(unit, version, assistant) if version else assistant
        group_type = version.group_type if version else ""
        chosen = main_use_choice(ctx, unit)
        # A version saved before the type was chosen gets the answered type (ADR-0034).
        typed = "" if group_type or current.geometry_types else answered_types(ctx).get(unit.id, "")
        if version and typed:
            group_type = typed
            current.geometry_types = list(versions_log.GEOMETRY_OF_TYPE[typed])
            main_use.fit(ctx.kb, current.regulations, typed)
        filled = [f"Tyypiksi valittiin {typed}."] if version and typed else []
        filled += main_use.complete(
            ctx.kb, current.regulations, group_type, chosen.value if chosen else None, edit_key(ctx, unit)
        )
        if filled:  # a version of the type aluevaraus without its main use (ADR-0032)
            earlier = version
            version = versions_log.from_proposal(
                unit,
                current,
                assistant=assistant,
                group_type=group_type,
                changes=[*earlier.changes, *filled],
                questions=earlier.questions,
                by=earlier.by,
                at=earlier.at,
                basis=earlier.basis,
            )
        if edits_here:
            current, notes, applied = apply_edit_list(ctx, unit, current, edits_here)
            warnings += [
                f"{unit_name(unit)}: muokkausta {(a.edit.info or a.edit.regulation).value} ei voitu käsitellä "
                "(ei kohdemääräystä)"
                for a in applied
                if a.result == edit_log.NO_TARGET
            ]
            version = versions_log.from_proposal(
                unit,
                current,
                assistant=assistant,
                group_type=version.group_type if version and version.group_type else None,
                changes=[*(version.changes if version else []), *notes],
                questions=version.questions if version else None,
                by=next((e.by for e in reversed(edits_here) if e.by), None),
                at=next((e.at for e in reversed(edits_here) if e.at), None),
                basis="; ".join(e.basis for e in edits_here if e.basis.strip())
                or (version.basis if version else ""),
            )
        if not version.proposal_hash:
            version.proposal_hash = versions_log.proposal_hash(assistant)  # e.g. from a 0.3.x change list
        stored.append(version)
        unit.assistant_proposal = assistant
        unit.proposal = versions_log.to_proposal(unit, version, assistant)
        main_use.settle(unit, version.group_type)
        engine.apply(unit, plan_level=ctx.plan_level, mode=ctx.mode)
        unit.proposal.confidence, unit.proposal.confidence_basis = versions_log.confidence(unit.proposal)
    project.versions = stored + versions_log.unmatched(versions, project.units)
    warnings += [
        f"käyttäjän versiolle {v.heading or v.unit_id} ei löytynyt yksikköä"
        for v in versions_log.unmatched(versions, project.units)
    ]
    return warnings


CODE_QUESTIONS = ("K5", main_use.QUESTION)  # their answer is the group's regulation type


def drop_unasked_answers(
    ctx: Context, similar: list[decision_log.Applicable], hints: dict[str, str | None]
) -> None:
    """A regulation type or an object type chosen for *all similar groups* is used only in the
    groups that ask the same question: a group whose code was found (e.g. R-2 beside R-1) keeps
    it (ADR-0032). ``hints``: the geometry of the source, before the answers."""
    # The object type last: whether it is asked depends on the regulation type.
    for item in sorted(similar, key=lambda a: a.decision.kind == decision_log.TYPE_QUESTION):
        kind = item.decision.kind
        answers = {k: v for k, v in ctx.answers.items() if k != (item.unit.id, kind)}
        trial = replace(ctx, keys={}, proposals={}, answers=answers)
        unit = copy.deepcopy(item.unit)
        if kind == decision_log.TYPE_QUESTION:
            unit.geometry_hint = hints[unit.id]
        if not any(q.kind == kind for q in propose(trial, unit).questions):
            ctx.answers.pop((item.unit.id, kind), None)
            if kind == decision_log.TYPE_QUESTION:
                item.unit.geometry_hint = hints[item.unit.id]


def answered_types(ctx: Context) -> dict[str, str]:
    """unit id → the object type the user chose (K8); not for the older answer ``alue``."""
    types = {o.id for o in decision_log.TYPE_OPTIONS}
    return {
        unit_id: option
        for (unit_id, kind), option in ctx.answers.items()
        if kind == decision_log.TYPE_QUESTION and option in types
    }


def propose_marking(ctx: Context, unit: SourceUnit) -> GroupProposal:
    heading = unit.heading or ""
    questions: list[InterpretationQuestion] = []
    rationale: list[Rationale] = []
    proposal = GroupProposal(key=ctx.key(unit.id, "group"), kind="kaavakohde")
    category = " / ".join(x for x in [unit.map, *(s.capitalize() for s in unit.section_path)] if x) or None
    proposal.category = category

    if (
        match.is_informative(ctx.kb, heading)
        and not unit.normalized_text
        and ctx.answer(unit, "K6") != "maarays"
    ):
        proposal.kind = "ei_maarays"
        proposal.title = {"fin": sentence_case(heading)}
        questions.append(
            question(
                ctx,
                unit,
                "K6",
                f"Informatiivinen merkintä vai määräys? – {heading}",
                [
                    ("ei_maarays", "Ei kaavamääräys (kaavan rajaus tai lähtötieto)", "Ei viedä kirjastoon."),
                    ("maarays", "Kaavamääräys", "Määräysryhmä rakennetaan käsin."),
                ],
                "ei_maarays",
                "Otsikko kuvaa rajausta, eikä merkinnällä ole määräystekstiä (L-08: vahvistetaan merkinnöittäin).",
            )
        )
        proposal.questions = questions
        return proposal

    structure: Structure | None = None
    user_code = user_code_choice(ctx, unit)
    chosen_main_use = main_use_choice(ctx, unit)
    zone_targets = zone_choice(ctx, unit)
    if user_code is not None:  # K5 answered with a code from the code list: the user's structure
        structure = structure_from_user_code(ctx, unit, user_code)
        targets = answer_targets(ctx, ctx.answer(unit, "K5"))
        if targets and ctx.feature_types.get(unit.id) == "osa-alue":
            main = structure.regulations[0]
            infos = [i for i in main.additional_infos if i.type.value != "kayttotarkoituskohdistus"]
            extra = regulation_from_codes(ctx, unit, 0, user_code.value, _targeting(t.value for t in targets))
            main.additional_infos = [*infos, *extra.additional_infos]
        questions.append(k5_question(ctx, unit, heading, user_code, targets=targets))
    elif zone_targets is not None:
        structure = structure_from_zone(ctx, unit, zone_targets)
        questions.append(k5_question(ctx, unit, heading, targets=zone_targets))
    if chosen_main_use is not None:  # asked when the earlier choice gave no main use
        structure = structure_from_user_code(ctx, unit, chosen_main_use, as_main_use=True)
        questions.append(main_use.question(unit, own_code_option(chosen_main_use)))
    approved = (
        None if structure else approved_log.find(ctx.kb.approved, heading, unit.letter_code, ctx.plan_level)
    )
    if approved:
        structure = structure_from_approved(ctx, unit, approved)
    if structure is None:
        found = match.find_annex(ctx.kb, ctx.plan_level, heading, unit.letter_code)
        if found:
            structure = structure_from_annex(ctx, unit, found)
    if structure is None:
        k1 = lowercase_index_structure(ctx, unit)
        if k1:
            structure, q = k1
            questions.append(q)
    if structure is None and "sekoittunut" in fold(heading):
        mixed = match.find_mixed_use(ctx.kb, ctx.plan_level, heading)
        if mixed:
            structure = structure_from_mixed(ctx, unit, mixed)
    nearest = False
    if structure is None:
        codes = match.find_codes_by_name(ctx.kb, ctx.plan_level, heading)
        if codes:
            structure = structure_from_code(ctx, unit, codes[0])
            nearest = codes[0].how == "nimi_sisaltyy"
    if unit.parent_id and (structure is None or nearest):
        inherited = structure_from_parent(ctx, unit)
        if inherited:
            structure, nearest = inherited, False
    if structure is None or nearest:
        entry = None if nearest else match.find_keyword(ctx.kb, heading)
        if nearest:
            structure.confidence = "matala"
        elif entry:
            structure = structure_from_keyword(ctx, unit, entry)
        else:
            structure = Structure(
                rationale=[
                    Rationale(
                        "Liitteestä 4, koodien nimistä tai sanastosta ei löytynyt vastinetta.",
                        "saanto",
                        "matala",
                    )
                ]
            )
        questions.append(k5_question(ctx, unit, heading, structure=structure))

    proposal.regulations = list(structure.regulations)
    rationale += structure.rationale
    proposal.geometry_types = structure.geometry or ([unit.geometry_hint] if unit.geometry_hint else [])
    proposal.title = {"fin": structure.title or sentence_case(heading)}
    if structure.approved is not None:
        # The approved conversion settles the title, the letter code and the structure (no K2, K7, K14).
        proposal.letter_code = approved_letter_code(unit, structure)
    else:
        if structure.title and fold(structure.title) != fold(heading):
            rationale.append(
                Rationale(f'Otsikoksi liitteen 4 otsikko "{structure.title}".', "vakioluettelo", "korkea")
            )
        proposal.letter_code = letter_code_for(ctx, unit, structure, questions, rationale)
        apply_title_policy(ctx, unit, proposal, rationale)

    _, modifiers = match.split_modifiers(ctx.kb, heading)
    if structure.approved is not None:
        modifiers = []
    if len(modifiers) > 1 or any(m.needs_confirmation for m in modifiers):
        questions.append(
            question(
                ctx,
                unit,
                "K7",
                f"Otsikon määreet lisätiedoiksi – {heading}",
                [
                    ("sanasto", ", ".join(m.info_code for m in modifiers), "Lisätiedot kuten ehdotettu."),
                    ("osittain", "Vain osa määreistä lisätiedoiksi", "Muokataan käsin."),
                ],
                "sanasto",
                "Yhdistelmät ja vahvistettavat määreet kysytään (suunnitelma 6.10 K7).",
            )
        )
    if "sekoittunut" in fold(heading) and structure.approved is None:
        questions.append(
            question(
                ctx,
                unit,
                "K2",
                f"Sekoittunut käyttötarkoitus – {heading}",
                [
                    (
                        "yhdistelma",
                        "Määräysyhdistelmä: useita pääkäyttötarkoituksia",
                        "Kukin käyttötarkoitus omana kaavamääräyksenään pääkäyttötarkoituksineen.",
                    ),
                    (
                        "yksi_ja_kohdistus",
                        "Yksi pääkäyttötarkoitus ja käyttötarkoituskohdistus",
                        "Yksi aluevaraus.",
                    ),
                ],
                "yhdistelma",
                "Otsikko osoittaa useita käyttötarkoituksia yhtä aikaa (suunnitelma 6.10 K2).",
            )
        )
    if not proposal.geometry_types or ctx.answer(unit, decision_log.TYPE_QUESTION):
        questions.append(
            question(
                ctx,
                unit,
                decision_log.TYPE_QUESTION,
                f"Geometriatyyppi – {heading}",
                [("alue", "Alue", ""), ("viiva", "Viiva", ""), ("piste", "Piste", "")],
                None,
                "Liitteestä 4 ei saatu geometriaa; ratkaistaan vektoriaineistosta tai käyttäjältä (@geometria).",
            )
        )

    finish(
        ctx, unit, proposal, structure.confidence, questions, rationale, start_index=len(proposal.regulations)
    )
    if structure.approved is not None:
        apply_approved_verbal(ctx, unit, proposal, structure.approved)
    return proposal


def structure_from_parent(ctx: Context, unit: SourceUnit) -> Structure | None:
    """K9: a numbered sub-area (``1. SÄRKÄNNIEMEN … ALUE``) has the structure of its parent marking."""
    parent = ctx.proposals.get(unit.parent_id or "")
    if parent is None:
        return None
    regulations = []
    for n, reg in enumerate(r for r in parent.regulations if r.type.value not in VERBAL_TYPES):
        infos = [
            (
                ADDITIONAL_INFO_TYPE,
                info.type.value,
                (REGULATION_TYPE, info.value.code.value) if info.value and info.value.code else None,
            )
            for info in reg.additional_infos
        ]
        regulations.append(regulation_from_codes(ctx, unit, n, reg.type.value, infos))
    if not regulations:
        return None
    rationale = [
        Rationale(
            f"Alakohta {unit.sub_index} merkinnästä {parent.title.get('fin')}: rakenne kuten yläkohdalla "
            "(suunnitelma 6.10 K9: ryhmä alakohtaa kohden).",
            "saanto",
            "keskitaso",
            reference=f"yksikkö {unit.parent_id}",
        )
    ]
    return Structure(regulations, rationale, list(parent.geometry_types), None, None, "keskitaso", "saanto")


def add_sub_area_questions(ctx: Context, units: list[SourceUnit]) -> None:
    """K9 on the parent of numbered sub-areas: one group per sub-area or one group."""
    children: dict[str, list[SourceUnit]] = {}
    for unit in units:
        if unit.parent_id:
            children.setdefault(unit.parent_id, []).append(unit)
    for parent_id, subs in children.items():
        parent = next((u for u in units if u.id == parent_id), None)
        if (
            parent is None
            or parent.proposal is None
            or any(q.kind == "K9" for q in parent.proposal.questions)
        ):
            continue
        parent.proposal.questions.append(
            question(
                ctx,
                parent,
                "K9",
                f"Alakohtaiset määräykset ({len(subs)} numeroitua osa-aluetta) – {parent.heading}",
                [
                    (
                        "ryhma_alakohtaa_kohden",
                        "Ryhmä alakohtaa kohden (nykyinen jako)",
                        "Kohdistuvat eri alueisiin; yläkohdan teksti koskee kaikkia.",
                    ),
                    ("yksi_ryhma", "Yksi ryhmä", "Alakohtien tekstit yhdistetään yläkohdan ryhmään."),
                ],
                "ryhma_alakohtaa_kohden",
                "Alakohdat: " + "; ".join(f"{u.sub_index}. {u.heading}" for u in subs),
            )
        )


def apply_title_policy(
    ctx: Context, unit: SourceUnit, proposal: GroupProposal, rationale: list[Rationale]
) -> None:
    """L-15 for every group (ADR-0024): the source heading or the title of the annex 4 row with the
    same code combination. Ryhti, the code lists and the plan data model do not prescribe the
    title; annex 4 is a suggestion source."""
    if "L-15" not in ctx.choices or not unit.heading:
        return
    rows = annex_rows_by_signature(ctx, proposal.regulations)
    if not rows or fold(proposal.title.get("fin", "")) in {fold(r["otsikko"]) for r in rows}:
        return
    row = next((r for r in rows if r.get("geometria") in proposal.geometry_types), rows[0])
    if ctx.policy("L-15") == "katja":
        proposal.title = {"fin": row["otsikko"]}
        rationale.append(
            Rationale(
                f'Otsikoksi vakiomääräysluettelon (liite 4) otsikko "{row["otsikko"]}" (rivi {row["rivi"]}), koska '
                f"koodiyhdistelmä vastaa luettelon riviä; lähteen otsikko {unit.heading}. {ctx.describe('L-15')}.",
                "linjaus",
                "korkea",
                reference=f"Katja liite 4 / rivi {row['rivi']}",
            )
        )
    else:
        rationale.append(
            Rationale(
                f'Koodiyhdistelmä vastaa vakiomääräysluettelon (liite 4) otsikkoa "{row["otsikko"]}" (rivi '
                f"{row['rivi']}); lähteen otsikko säilyy. {ctx.describe('L-15')}.",
                "linjaus",
                "korkea",
                reference=f"Katja liite 4 / rivi {row['rivi']}",
            )
        )


def annex_row_by_signature(ctx: Context, regulations: list[Regulation]) -> dict[str, Any] | None:
    from kaavamaaraysavustaja.core.rules.checks import signature_of_row

    items = regulation_signature(ctx.kb, regulations)
    if not items:
        return None
    for row in ctx.kb.annex.get(ctx.plan_level, []):
        if row.get("otsikko") and signature_of_row(row) == frozenset(items):
            return row
    return None


def annex_rows_by_signature(ctx: Context, regulations: list[Regulation]) -> list[dict[str, Any]]:
    """All annex 4 rows with the same code combination (e.g. the area and the point row)."""
    from kaavamaaraysavustaja.core.rules.checks import signature_of_row

    first = annex_row_by_signature(ctx, regulations)
    if first is None:
        return []
    signature = signature_of_row(first)
    return [
        r
        for r in ctx.kb.annex.get(ctx.plan_level, [])
        if r.get("otsikko") and signature_of_row(r) == signature
    ]


def structure_from_approved(ctx: Context, unit: SourceUnit, entry: dict[str, Any]) -> Structure:
    """The structure of an approved conversion (``hyvaksytyt.yaml``, ADR-0023): the regulations with
    their values and additional information and the verbal regulation types of a restriction. The
    verbal regulations come from the source text (:func:`apply_approved_verbal`)."""
    group = entry["ryhma"]
    regulations = []
    for n, item in enumerate(group.get("maaraykset") or []):
        infos = [
            AdditionalInfo(
                ctx.ref(ADDITIONAL_INFO_TYPE, info["laji"]), approved_log.value_of(ctx.kb, info.get("arvo"))
            )
            for info in item.get("lisatiedot") or []
        ]
        regulations.append(
            Regulation(
                key=ctx.key(unit.id, f"r{n}"),
                type=ctx.ref(REGULATION_TYPE, item["laji"]),
                value=approved_log.value_of(ctx.kb, item.get("arvo")),
                additional_infos=infos,
                verbal_types=[ctx.ref(VERBAL_REGULATION_TYPE, v) for v in item.get("sanallisen_lajit") or []],
            )
        )
    accepted = entry.get("hyvaksytty") or {}
    who = " ".join(
        x
        for x in (str(accepted.get("hyvaksyja") or ""), versions_log.fi_date(accepted.get("paivamaara")))
        if x and x != "None"
    )
    claim = f"Tampereen hyväksymä muunnos{f' ({who})' if who else ''}: otsikko, kirjaintunnus ja rakenne hyväksytyn mukaan."
    if accepted.get("perustelu"):
        claim += f" Peruste: {accepted['perustelu']}"
    rationale = [Rationale(claim, "hyvaksytty", "korkea", reference=approved_log.REFERENCE)]
    geometry = list(
        group.get("geometria") or versions_log.GEOMETRY_OF_TYPE.get(group.get("tyyppi") or "", [])
    )
    return Structure(
        regulations,
        rationale,
        geometry,
        group.get("otsikko"),
        group.get("kirjaintunnus"),
        "korkea",
        "hyvaksytty",
        approved=entry,
    )


def approved_letter_code(unit: SourceUnit, structure: Structure) -> str | None:
    """The letter code of the approved group (``null`` = none); the source's if not given."""
    group = (structure.approved or {}).get("ryhma") or {}
    if "kirjaintunnus" in group:
        return group["kirjaintunnus"] or None
    return unit.letter_code


def apply_approved_verbal(
    ctx: Context, unit: SourceUnit, proposal: GroupProposal, entry: dict[str, Any]
) -> None:
    """The regulation type and the verbal regulation types of the verbal regulations as approved.

    Only when the source text is the approved one (``tekstin_tiiviste``) and has as many verbal
    regulations; otherwise the types come from the vocabulary and the confidence is medium.
    """
    group = entry["ryhma"]
    source = entry.get("lahde") or {}
    verbal = [r for r in proposal.regulations if edit_log.is_verbal(ctx.kb, r) and r.text_span is not None]
    stored = group.get("sanalliset")
    expected = source.get("tekstin_tiiviste")
    if expected and expected != approved_log.text_hash(unit.normalized_text):
        proposal.confidence = "keskitaso"
        proposal.rationale.append(
            Rationale(
                "Lähdeteksti poikkeaa hyväksytyn muunnoksen tekstistä: rakenne on hyväksytyn mukainen, mutta "
                "sanallisen määräyksen lajit tulevat sanastosta. Tarkista arvot ja lajit.",
                "hyvaksytty",
                "keskitaso",
                reference=approved_log.REFERENCE,
            )
        )
        return
    if stored is not None and len(stored) != len(verbal):
        proposal.confidence = "keskitaso"
        proposal.rationale.append(
            Rationale(
                f"Hyväksytyssä muunnoksessa on {len(stored)} sanallista määräystä, tekstissä {len(verbal)} "
                "(esim. eri kappalejako, linjaus L-03): lajit tulevat sanastosta.",
                "hyvaksytty",
                "keskitaso",
                reference=approved_log.REFERENCE,
            )
        )
        return
    if stored is None:  # a hand-written entry: the same verbal regulation types for every text
        if not group.get("sanallisen_lajit"):
            return
        stored = [{"sanallisen_lajit": group["sanallisen_lajit"]}] * len(verbal)
    for reg, item in zip(verbal, stored, strict=True):
        if item.get("laji"):
            reg.type = ctx.ref(REGULATION_TYPE, item["laji"])
        reg.verbal_types = [ctx.ref(VERBAL_REGULATION_TYPE, v) for v in item.get("sanallisen_lajit") or []]
        reg.rationale = [r for r in reg.rationale if r.method not in ("linjaus", "sanasto")]
        reg.rationale.append(
            Rationale(
                "Kaavamääräyslaji ja sanallisen määräyksen lajit hyväksytyn muunnoksen mukaan.",
                "hyvaksytty",
                "korkea",
                reference=approved_log.REFERENCE,
            )
        )


def propose_general(ctx: Context, unit: SourceUnit) -> GroupProposal:
    proposal = GroupProposal(key=ctx.key(unit.id, "group"), kind="yleismaarays")
    proposal.title = {"fin": unit.heading or "Yleismääräys"}
    proposal.category = unit.map
    questions: list[InterpretationQuestion] = []
    rationale = [
        Rationale(
            "YLEISMÄÄRÄYS-lohko: yleismääräysryhmä, joka koskee koko kaava-aluetta.",
            "saanto",
            "korkea",
            reference="Kaavatietomalli: yleismääräysryhmä (koko kaava-alue)",
        )
    ]
    for hint in match.find_general_targets(unit.normalized_text):
        questions.append(
            policy_question(
                ctx,
                unit,
                "K3",
                "L-05",
                f"Yleismääräys koskee vain osaa alueista ({', '.join(hint.letter_codes)}).",
                f'"{hint.sentence}" – {ctx.describe("L-05")}.',
            )
        )
    finish(ctx, unit, proposal, "korkea", questions, rationale, start_index=0)
    return proposal


def finish(
    ctx: Context,
    unit: SourceUnit,
    proposal: GroupProposal,
    confidence: str,
    questions: list[InterpretationQuestion],
    rationale: list[Rationale],
    start_index: int,
) -> None:
    zone = any(r.type.value == "kehittamisvyohyke" for r in proposal.regulations)
    verbal, verbal_rationale = verbal_regulations(ctx, unit, start_index, development_zone=zone)
    proposal.regulations += verbal
    rationale += verbal_rationale
    if edit_log.attach_restriction_text(ctx.kb, proposal.regulations):
        rationale.append(
            Rationale(
                "Rajoitus on sanallinen kaavamääräys: lähdeteksti on rajoituksen tekstinä, kuten Ryhdissä ja "
                "Arhossa.",
                "saanto",
                "korkea",
                reference="Koodisto RY_Kaavamaarayslaji; Syken testiympäristö 30.11.2026",
            )
        )
    text = unit.normalized_text
    hits = [h for reg in verbal for h in reg.verbal_types]
    paragraphs = [p for p in text.split("\n\n") if p.strip()] if verbal else []
    if len(paragraphs) > 1:
        questions.append(text_split_question(ctx, unit, len(paragraphs), hits))
    elif len({h.uri for h in hits}) > 1:  # one paragraph: only the policy (no split by paragraph)
        questions.append(
            policy_question(
                ctx,
                unit,
                "K10",
                "L-03",
                "Useita aiheita yhdessä tekstissä.",
                f"Lajit {', '.join(h.value for h in hits)}; {ctx.describe('L-03')}.",
            )
        )
    if verbal:
        questions.append(
            policy_question(
                ctx,
                unit,
                "K11",
                "L-04",
                "Sanallisen määräyksen tyyppi.",
                f"{verbal[0].type.value}: {ctx.describe('L-04')}.",
            )
        )
    if ctx.mode == "laadinta":
        drafting_additions(ctx, unit, proposal, questions, rationale, start_index)
    for number in match.find_numbers(ctx.kb, text):
        if number.place:
            questions.append(
                policy_question(
                    ctx,
                    unit,
                    "K4",
                    "L-07",
                    f"Paikkasidonnainen numeroarvo: {number.place} {text[number.span[0] : number.span[1]]}.",
                    f'"{number.sentence}" – {ctx.describe("L-07")}.',
                )
            )
            break
    for law in match.find_law_references(ctx.kb, text):
        questions.append(
            question(
                ctx,
                unit,
                "K12",
                f"Vanhentunut lakiviittaus: {law.abbreviation}",
                [
                    ("ennallaan", "Teksti säilyy ennallaan", law.note),
                    ("korvaava", "Viittaus päivitetään", "Vain laadintatilassa."),
                ],
                "ennallaan",
                law.note,
                resolved_by="tila vooka" if ctx.mode == "vooka" else None,
                answer="ennallaan" if ctx.mode == "vooka" else None,
            )
        )
        rationale.append(Rationale(law.note, "sanasto", "korkea", quote=law.sentence))
    sub_areas = match.find_sub_areas(text)
    if len(sub_areas) > 1:
        questions.append(
            question(
                ctx,
                unit,
                "K9",
                f"Alakohtaiset määräykset ({len(sub_areas)} alakohtaa)",
                [
                    ("yksi_ryhma", "Yksi ryhmä", "Alakohdat yhden määräyksen tekstinä."),
                    (
                        "ryhma_alakohtaa_kohden",
                        "Ryhmä alakohtaa kohden (indeksoitu tunnus)",
                        "Kohdistuvat eri alueisiin.",
                    ),
                ],
                "ryhma_alakohtaa_kohden",
                "Alakohdat: " + "; ".join(sub_areas[:5]),
            )
        )
    if ctx.policy("L-01") == "lahdekaava" and len(unit.source_plans) > 1:
        questions.append(
            question(
                ctx,
                unit,
                "K15",
                "Mihin lähdekaavaan merkintä kuuluu?",
                [(f"kaava{n}", plan.name, plan.date or "") for n, plan in enumerate(unit.source_plans, 1)],
                None,
                f"{ctx.describe('L-01')}: merkintä on kohdistettava lähdekaavaansa.",
            )
        )
    for q in questions:
        if q.resolved_by and q.resolved_by.startswith("linjaus"):
            rationale.append(Rationale(f"{q.kind}: {q.basis}", "linjaus", "korkea", reference=q.resolved_by))
    proposal.questions = questions
    proposal.rationale = rationale
    proposal.confidence = confidence
    proposal.status = "ehdotus"


def fold(text: str) -> str:
    return match.fold(text or "")


# --------------------------------------------------------------------------------------
# Drafting mode (laadintatila, UC2, ADR-0017)


def paragraphs_of(text: str, base: int = 0) -> list[tuple[int, int, str]]:
    """Paragraphs (empty line = break) with their spans in the text, offset by ``base``."""
    found, offset = [], 0
    for paragraph in text.split("\n\n"):
        start = text.index(paragraph, offset)
        offset = start + len(paragraph)
        if paragraph.strip():
            found.append((base + start, base + offset, paragraph))
    return found


def recommendation_paragraphs(ctx: Context, text: str) -> list[tuple[int, int, str]]:
    return [p for p in paragraphs_of(text) if match.recommendation_words(ctx.kb, p[2])]


def drafting_additions(
    ctx: Context,
    unit: SourceUnit,
    proposal: GroupProposal,
    questions: list[InterpretationQuestion],
    rationale: list[Rationale],
    start_index: int,
) -> None:
    """A new regulation: one numeric value as a quantity (Ryhti: at most one per group, R-04) and
    K13 for recommendations.

    The text is not changed: the number stays in the verbal text and a recommendation paragraph
    is moved only when K13 is answered ``suositus``.
    """
    text = unit.normalized_text
    numbers = [n for n in match.find_numbers(ctx.kb, text) if not n.place]
    has_quantity = any(edit_log.is_quantity(ctx.kb, r) for r in proposal.regulations)
    if proposal.kind == "kaavakohde" and numbers and not has_quantity:  # R-04: one quantity per group
        distinct = {(n.quantity_code, n.value) for n in numbers}
        if len(distinct) == 1:
            hit = numbers[0]
            number: float | int = int(hit.value) if hit.data_type.endswith("Numeric") else hit.value
            quantity = Regulation(
                key=ctx.key(unit.id, "q0"),
                type=ctx.ref(REGULATION_TYPE, hit.quantity_code),
                value=Value(hit.data_type, number=number, unit=hit.measure),
                text_span=hit.span,
            )
            quantity.rationale.append(
                Rationale(
                    f"Numeroarvo {text[hit.span[0] : hit.span[1]]} suureena {hit.quantity_code} "
                    "(laadintatila: suureellinen määräys, yksi koodi ja yksi arvo). Teksti säilyy ennallaan.",
                    "sanasto",
                    "keskitaso",
                    quote=text[hit.span[0] : hit.span[1]],
                    reference="Koodisto: Suure-määrityshierarkia; sanasto / suureet",
                )
            )
            proposal.regulations.insert(start_index, quantity)
        else:
            rationale.append(
                Rationale(
                    f"Tekstissä on useita numeroarvoja ({', '.join(text[n.span[0] : n.span[1]] for n in numbers)}); "
                    "ryhmässä voi olla vain yksi suure (R-04), joten ne jäävät sanalliseen tekstiin. "
                    "Jaa tarvittaessa omiksi ryhmikseen.",
                    "saanto",
                    "keskitaso",
                    reference="Ryhti: enintään yksi suure kaavamääräysryhmää kohden",
                )
            )
    candidates = recommendation_paragraphs(ctx, text)
    if not candidates:
        return
    binding = [p for p in candidates if match.binding_words(ctx.kb, p[2])]
    found = sorted({w for p in candidates for w in match.recommendation_words(ctx.kb, p[2])})
    several = len(paragraphs_of(text)) > 1
    basis = f"Ei-velvoittavat ilmaukset: {', '.join(found)}."
    if binding:
        basis += (
            " Samassa kappaleessa on myös velvoittava ilmaus, joten suositus on kaavamääräys; "
            "erota suositus omaksi kappaleekseen (tyhjä rivi), jos se on tarkoitettu kaavasuositukseksi."
        )
    questions.append(
        question(
            ctx,
            unit,
            "K13",
            f"Määräys vai suositus? – {unit.heading or 'yleismääräys'}",
            [
                ("maarays", "Kaavamääräys", "Teksti pysyy sanallisena määräyksenä."),
                (
                    "suositus",
                    "Kaavasuositus" + (" (suosittelevat kappaleet)" if several else ""),
                    "Kappale siirtyy kaavasuositukseksi (Ryhti PlanRecommendation, Arho plan_propositions).",
                ),
            ],
            "maarays" if binding else "suositus",
            basis,
        )
    )


def apply_recommendations(ctx: Context, unit: SourceUnit) -> None:
    """K13 answered ``suositus``: recommendation paragraphs become plan recommendations.

    The remaining text stays as verbal regulations (one per contiguous run of paragraphs), so
    every text keeps its span in the source and nothing is reworded.
    """
    proposal = unit.proposal
    if ctx.mode != "laadinta" or proposal is None:
        return
    k13 = next((q for q in proposal.questions if q.kind == "K13"), None)
    if k13 is None or k13.answer != "suositus" or proposal.recommendations:
        return  # not answered, or already applied (idempotent: hybrid and re-runs call this again)
    method = "kielimalli" if k13.resolved_by == "kielimalli" else "kayttaja"
    regulations: list[Regulation] = []
    for reg in proposal.regulations:
        if reg.type.value not in VERBAL_TYPES or not reg.value or not reg.text_span:
            regulations.append(reg)
            continue
        parts = paragraphs_of(reg.value.text.get("fin", ""), reg.text_span[0])
        moving = [p for p in parts if match.recommendation_words(ctx.kb, p[2])] or (
            parts if len(parts) == 1 else []
        )
        if not moving:
            regulations.append(reg)
            continue
        run: list[tuple[int, int, str]] = []
        for part in parts:
            if part in moving:
                _keep_run(ctx, unit, reg, run, regulations)
                proposal.recommendations.append(
                    Recommendation(
                        key=ctx.key(unit.id, f"p{part[0]}"),
                        text={"fin": part[2]},
                        text_span=(part[0], part[1]),
                        rationale=[
                            Rationale(
                                "Kappale on kaavasuositus (K13); teksti lähteen mukaisena.",
                                method,
                                "keskitaso",
                                quote=part[2][:120],
                                reference="Kaavatietomalli: kaavasuositus (ei-velvoittava ohje)",
                            )
                        ],
                    )
                )
            else:
                run.append(part)
        _keep_run(ctx, unit, reg, run, regulations)
    proposal.regulations = regulations


def _keep_run(
    ctx: Context,
    unit: SourceUnit,
    reg: Regulation,
    run: list[tuple[int, int, str]],
    regulations: list[Regulation],
) -> None:
    """Contiguous paragraphs that stay a verbal regulation (text = the source span)."""
    if not run:
        return
    start, end = run[0][0], run[-1][1]
    kept = copy.deepcopy(reg)
    kept.key = ctx.key(unit.id, f"s{start}")
    kept.value = Value("LocalizedText", text={"fin": unit.normalized_text[start:end]})
    kept.text_span = (start, end)
    regulations.append(kept)
    run.clear()


def propose(ctx: Context, unit: SourceUnit) -> GroupProposal:
    proposal = propose_general(ctx, unit) if unit.kind == "yleismaarays" else propose_marking(ctx, unit)
    ctx.proposals[unit.id] = proposal
    return proposal


# --------------------------------------------------------------------------------------
# Policy L-05: structured additions to targeted markings


def apply_targeted_additions(ctx: Context, units: list[SourceUnit]) -> None:
    if ctx.policy("L-05") != "sailytys_ja_rakenteinen_lisays":
        return
    additions = ctx.kb.vocabulary.get("kohdistuslisaykset", [])
    groups = [u for u in units if u.proposal and u.proposal.kind == "kaavakohde"]
    for unit in units:
        if unit.kind != "yleismaarays":
            continue
        for hint in match.find_general_targets(unit.normalized_text):
            for addition in additions:
                if addition["ehto"] not in hint.sentence:
                    continue
                for target in groups:
                    code = target.proposal.letter_code
                    if not code or match.base_letter_code(code) not in hint.letter_codes:
                        continue
                    main = next(
                        (r for r in target.proposal.regulations if r.type.value not in VERBAL_TYPES), None
                    )
                    if main is None:
                        continue
                    value = addition["arvo"]
                    uri = f"{URI_PREFIX}{value['koodisto']}/code/{value['koodi']}"
                    info = AdditionalInfo(
                        ctx.ref(ADDITIONAL_INFO_TYPE, addition["lisatieto"]),
                        Value("Code", code=CodeRef(uri, ctx.kb.codelist_version(value["koodisto"]))),
                    )
                    main.additional_infos.append(info)
                    main.rationale.append(
                        Rationale(
                            f"Yleismääräyksen kohdistus: {addition['lisatieto']} = {value['koodisto']} {value['koodi']} "
                            f"({addition['peruste']}); {ctx.describe('L-05')}.",
                            "linjaus",
                            "keskitaso",
                            quote=hint.sentence,
                            reference=f"yksikkö {unit.id}",
                        )
                    )


# --------------------------------------------------------------------------------------
# Project


def convert_units(
    kb: KnowledgeBase,
    units: list[SourceUnit],
    choices: list[PolicyChoice],
    *,
    plan_level: str = "yleiskaava",
    mode: str = "vooka",
    name: str = "muunnos",
    source: SourceDocument | None = None,
    map_title: str | None = None,
    decisions: list[Decision] | None = None,
    edits: list[StructureEdit] | None = None,
    versions: list[UserVersion] | None = None,
    feature_types: dict[str, str] | None = None,
) -> ConversionProject:
    """Rule-based conversion. ``versions`` are the user's versions of groups (ADR-0022) and
    ``edits`` changes of a settings file (``muokkaukset``), saved as user versions.
    ``feature_types``: the feature type of each group's layer in a plan (unit id → type)."""
    from kaavamaaraysavustaja.core import decisions as decision_log
    from kaavamaaraysavustaja.core.rules import RuleEngine

    decisions = list(decisions or [])
    edits = list(edits or [])
    ctx = Context(kb, plan_level, mode, {c.id: c for c in choices}, name)
    ctx.feature_types = dict(feature_types or {})
    hints = {unit.id: unit.geometry_hint for unit in units}
    ctx.answers = decision_log.apply_input_hints(kb, decisions, units)
    # The source tells the type of these objects (a layer, ``@geometria``): an answer is not used.
    for unit_id in [u for u, hint in hints.items() if hint is not None]:
        ctx.answers.pop((unit_id, decision_log.TYPE_QUESTION), None)
    asked = (*CODE_QUESTIONS, decision_log.TYPE_QUESTION)
    drop_unasked_answers(ctx, decision_log.of_similar_groups(kb, decisions, units, asked), hints)
    chosen_types = answered_types(ctx)
    ctx.feature_types.update(chosen_types)
    engine = RuleEngine(kb)
    for unit in units:
        unit.proposal = propose(ctx, unit)
    add_sub_area_questions(ctx, units)
    apply_targeted_additions(ctx, units)
    source_plans = []
    for unit in units:
        for plan in unit.source_plans:
            if plan not in source_plans:
                source_plans.append(plan)
    meta = Meta(
        plan_level=plan_level,
        mode=mode,
        title=name,
        map=map_title,
        source_plans=source_plans,
        knowledge_version=kb.version,
        codelist_versions={cl: kb.index.version(cl) for cl in kb.index.codelists()},
        rules_version=f"{kb.manifest['saannot']} v{kb.rules['versio']}",
        policy_version=f"{kb.manifest['linjaukset']} v{_policy_file_version(kb)}",
        assistant_version=ASSISTANT_VERSION,
    )
    provenance = Provenance(
        step="saantopohjainen",
        tool_version=ASSISTANT_VERSION,
        at=datetime.now(UTC).replace(microsecond=0).isoformat(),
        knowledge_version=kb.version,
        details={"yksikoita": len(units), "kielimalli": None},
    )
    project = ConversionProject(
        meta=meta,
        sources=[source] if source else [],
        units=units,
        policy_choices=choices,
        provenance=[provenance],
    )
    warnings = decision_log.apply_answers(kb, project, decisions)
    decision_log.record(project, decisions)
    verbal_answers = verbal_question.answers_of(kb, decisions, units)
    for unit in units:
        apply_recommendations(ctx, unit)
        if unit.id in chosen_types and unit.proposal.kind == "kaavakohde":
            main_use.fit(kb, unit.proposal.regulations, chosen_types[unit.id])
            main_use.settle(unit, chosen_types[unit.id])
        verbal_question.settle(kb, unit, verbal_answers)
        engine.apply(unit, plan_level=plan_level, mode=mode)
        unit.proposal.confidence, unit.proposal.confidence_basis = overall_confidence(unit.proposal)
    version_warnings = apply_versions(ctx, project, list(versions or []), edits, engine)
    if project.versions and decisions:  # questions the user took from the model into a version
        decision_log.apply_answers(kb, project, decisions)
        for unit in units:
            if unit.proposal and unit.proposal.status == "muokattu":
                unit.proposal.confidence, unit.proposal.confidence_basis = versions_log.confidence(
                    unit.proposal
                )
    if decisions:
        provenance.details["ratkaisuja"] = len(decisions)
        provenance.details["ratkaisujen_varoitukset"] = warnings + [
            f"ratkaisulle {d.question_id} ({d.heading or d.unit_id}) ei löytynyt yksikköä"
            for d in decision_log.unmatched(decisions, units)
        ]
    if project.versions or edits:
        provenance.details["kayttajan_versioita"] = len(project.versions)
    if edits:
        provenance.details["muokkauksia"] = len(edits)
    if version_warnings or edits:
        provenance.details["muokkausten_varoitukset"] = version_warnings + [
            f"muokkaukselle {(e.info or e.regulation).value} ({e.heading or e.unit_id}) ei löytynyt yksikköä"
            for e in edit_log.unmatched(edits, units)
        ]
    return project


def _policy_file_version(kb: KnowledgeBase) -> Any:
    return read_yaml(kb.directory / kb.manifest["linjaukset"]).get("versio")


RANK = {"korkea": 2, "keskitaso": 1, "matala": 0}


def overall_confidence(proposal: GroupProposal) -> tuple[str, str]:
    """Plan 6.9: high only with rule-based confirmation, no rule errors and no open questions."""
    if proposal.kind == "ei_maarays":
        return "matala", "informatiivinen merkintä: vahvistettava"
    open_q = proposal.open_questions()
    errors = proposal.results("virhe")
    warnings = proposal.results("varoitus")
    if errors or warnings or open_q:
        reasons = []
        if errors:
            reasons.append(f"{len(errors)} virhettä")
        if warnings:
            reasons.append(f"{len(warnings)} varoitusta")
        if open_q:
            reasons.append("avoin tulkintakysymys: " + ", ".join(q.kind for q in open_q))
        return "matala", "; ".join(reasons)
    parts = [proposal.confidence, *(r.confidence for r in proposal.rationale)]
    parts += [r.confidence for reg in proposal.regulations for r in reg.rationale]
    lowest = min(parts, key=lambda c: RANK.get(c, 0))
    if lowest == "matala":
        return "keskitaso", "osassa perusteluista matala varmuus, ei virheitä eikä avoimia kysymyksiä"
    if proposal.conflicts():  # Ryhti accepts, the code list says otherwise (ADR-0024): a person checks
        return "keskitaso", "sääntöpohjainen tulos; Ryhdin ja koodiston ristiriita (ei estä vientiä)"
    if lowest == "keskitaso" or proposal.results("huomio"):
        return "keskitaso", "sääntöpohjainen tulos; osa perusteluista keskitasoa tai huomioita"
    return (
        "korkea",
        "sääntöpohjainen tulos (vakioluettelo tai hyväksytty muunnos), ei virheitä eikä avoimia kysymyksiä",
    )
