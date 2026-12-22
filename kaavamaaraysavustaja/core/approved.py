"""Approved conversions (hyväksytyt muunnokset): the format, the user's version as a proposal and
the checks (vaihe C of ``docs/suunnitelma_kaavamaaraysryhman_muokkaus.md``, luku 7; ADR-0023).

When the user corrects a group, the correction should not be needed again. The user's version
(ADR-0022) becomes a proposal for the approved conversions (:func:`proposal_document`). The
person responsible for the policies approves it (``tools/approve_conversions.py``), it is added
to ``knowledge/org/tampere/hyvaksytyt.yaml`` (:func:`merge_text`), and the knowledge base is
rebuilt. The rule-based conversion then uses the approved structure for a unit with the same
heading, letter code and plan level (``convert.structure_from_approved``): the group converts
as approved, with high confidence, and needs no editing.

Entry format (codes are code values; a code of another code list is ``{koodisto, koodi}``; a
number, range or period is ``{arvotyyppi, luku, luku_max, yksikko, alku, loppu}``)::

    - lahde: {otsikko: TYÖPAIKKOJEN ALUE, kirjaintunnus: TP, kaavataso: yleiskaava,
              tekstin_tiiviste: 3f2a…}
      hyvaksytty: {paivamaara: 2026-12-01, hyvaksyja: yleiskaavoitus, perustelu: …}
      ehdotus: {tekija: kaavasuunnittelija, paivamaara: 2026-11-30, muunnos: …, yksikko: u001,
                tila: vooka, tietopohja: TP-2026.11-5, avustaja: 0.4.1, muutokset: […]}
      ryhma:
        otsikko: Työpaikkojen alue
        kirjaintunnus: TP
        tyyppi: aluevaraus
        geometria: [alue]
        maaraykset:
          - laji: tyopaikkojenAlue
            lisatiedot: [{laji: paakayttotarkoitus}]
          - laji: asumisenAlue
            lisatiedot:
              - {laji: paakayttotarkoitus}
              - {laji: kayttotarkoituksenOsuusKerrosalastaPros,
                 arvo: {arvotyyppi: PositiveNumeric, luku: 30, yksikko: '%'}}
        sanalliset:  # the verbal regulations of the source text, in order (the text is not stored)
          - {laji: sanallinenMaarays, sanallisen_lajit: [kehittamisperiaate]}

The verbal text is never stored: it is read from the source (R-19). ``tekstin_tiiviste`` tells
whether the source text is the one approved; if not, the structure is still used, but the verbal
regulation types come from the vocabulary and the confidence is medium. Hand-written entries
may give ``sanallisen_lajit`` for the whole group instead of ``sanalliset``.
"""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

import yaml

from kaavamaaraysavustaja import __version__
from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core import match
from kaavamaaraysavustaja.core import versions as versions_log
from kaavamaaraysavustaja.core.model import CodeRef, ConversionProject, SourceUnit, UserVersion, Value
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase
from kaavamaaraysavustaja.knowledge.codelists import (
    ADDITIONAL_INFO_TYPE,
    REGULATION_TYPE,
    VERBAL_REGULATION_TYPE,
)

APPROVED_FILE = "knowledge/org/tampere/hyvaksytyt.yaml"
REFERENCE = "knowledge/org/tampere/hyvaksytyt.yaml"
FORMAT_VERSION = 1
GEOMETRIES = ("alue", "viiva", "piste")
GROUP_TYPES = ("aluevaraus", "osa-alue", "viiva", "piste")
NEXT_STEPS = (
    "Hyväksytyt muunnokset ovat myös kielimallin esimerkkejä, ja ne muuttavat muunnoksen tuloksen "
    "samoille otsikoille: aja python tools/build_knowledge.py, pytest ja tools/evaluate.py; "
    "tallennetut kielimallivastaukset (tests/recorded_llm/) voivat vaatia uusinnan."
)


def text_hash(text: str) -> str:
    """The hash of the source text (normalized) of an approved conversion."""
    return hashlib.sha256(("teksti\n" + (text or "")).encode("utf-8")).hexdigest()[:16]


def source_key(source: dict[str, Any]) -> tuple[str, str | None, str | None]:
    """An approved conversion is identified by the heading, the letter code and the plan level."""
    return (
        match.fold(str(source.get("otsikko") or "")),
        source.get("kirjaintunnus") or None,
        source.get("kaavataso") or None,
    )


def find(
    approved: list[dict[str, Any]], heading: str | None, letter_code: str | None, plan_level: str | None
) -> dict[str, Any] | None:
    """The approved conversion of a unit: same heading (case-insensitive) and letter code, and the
    same plan level if the entry names one."""
    if not heading:
        return None
    for entry in approved:
        source = entry.get("lahde") or {}
        key = source_key(source)
        if key[0] == match.fold(heading) and key[1] == (letter_code or None):
            if key[2] is None or plan_level is None or key[2] == plan_level:
                return entry
    return None


# --------------------------------------------------------------------------------------
# Values


def code_data(ref: CodeRef) -> str | dict[str, str]:
    """A regulation type as its value (as in annex 4), another code as ``{koodisto, koodi}``."""
    if ref.codelist == REGULATION_TYPE or not ref.codelist:
        return ref.value
    return {"koodisto": ref.codelist, "koodi": ref.value}


def amount_data(value: Value) -> dict[str, Any]:
    data: dict[str, Any] = {"arvotyyppi": value.data_type}
    if value.number is not None:
        data["luku"] = value.number
    if value.number_max is not None:
        data["luku_max"] = value.number_max
    if value.unit:
        data["yksikko"] = value.unit
    if value.begin:
        data["alku"] = str(value.begin)
    if value.end:
        data["loppu"] = str(value.end)
    return data


def value_of(kb: KnowledgeBase, data: Any) -> Value | None:
    """The :class:`Value` of an ``arvo`` of an entry (a code, a number, a range or a period)."""
    if data is None:
        return None
    if isinstance(data, str):
        return Value("Code", code=edit_log.ref(kb, REGULATION_TYPE, data))
    if isinstance(data, dict) and "koodi" in data:
        return Value(
            "Code", code=edit_log.ref(kb, str(data.get("koodisto") or REGULATION_TYPE), str(data["koodi"]))
        )
    if isinstance(data, dict) and data.get("arvotyyppi"):
        return Value(
            str(data["arvotyyppi"]),
            number=data.get("luku"),
            number_max=data.get("luku_max"),
            unit=data.get("yksikko"),
            begin=str(data["alku"]) if data.get("alku") else None,
            end=str(data["loppu"]) if data.get("loppu") else None,
        )
    return None


# --------------------------------------------------------------------------------------
# The user's version -> an entry


def group_of(kb: KnowledgeBase, version: UserVersion) -> dict[str, Any]:
    """The ``ryhma`` of an entry: the structure of the version without the verbal text."""
    regulations, verbal = [], []
    for reg in version.regulations:
        if edit_log.is_verbal(kb, reg):
            verbal.append({"laji": reg.type.value, "sanallisen_lajit": [v.value for v in reg.verbal_types]})
            continue
        item: dict[str, Any] = {"laji": reg.type.value}
        if edit_log.is_amount(reg.value):
            item["arvo"] = amount_data(reg.value)
        infos = []
        for info in reg.additional_infos:
            data: dict[str, Any] = {"laji": info.type.value}
            if info.value is not None and info.value.code is not None:
                data["arvo"] = code_data(info.value.code)
            elif edit_log.is_amount(info.value):
                data["arvo"] = amount_data(info.value)
            infos.append(data)
        item["lisatiedot"] = infos
        if reg.verbal_types:  # a restriction: it carries the text and has verbal regulation types
            item["sanallisen_lajit"] = [v.value for v in reg.verbal_types]
        regulations.append(item)
    group: dict[str, Any] = {
        "otsikko": version.title.get("fin", ""),
        "kirjaintunnus": version.group_letter_code,
        "tyyppi": version.group_type or None,
        "geometria": versions_log.geometry_of(version),
        "maaraykset": regulations,
    }
    if verbal:
        group["sanalliset"] = verbal
    return group


def _day(at: str | None) -> date | None:
    try:
        return datetime.fromisoformat(str(at)).date()
    except ValueError:
        return None


def entry_of(
    kb: KnowledgeBase, project: ConversionProject, unit: SourceUnit, version: UserVersion
) -> dict[str, Any]:
    """A proposal for an approved conversion from the user's version of ``unit`` (not approved:
    ``hyvaksytty`` is added when the person responsible for the policies approves it)."""
    meta = project.meta
    proposal = {
        "tekija": version.by,
        "paivamaara": _day(version.at),
        "muunnos": meta.title or None,
        "kartta": meta.map,
        "yksikko": unit.id,
        "tila": meta.mode,
        "tietopohja": meta.knowledge_version or kb.version,
        "avustaja": __version__,
        "perustelu": version.basis.strip() or None,
        "muutokset": list(version.changes),
    }
    return {
        "lahde": {
            "otsikko": unit.heading,
            "kirjaintunnus": unit.letter_code,
            "kaavataso": meta.plan_level,
            "tekstin_tiiviste": text_hash(unit.normalized_text),
        },
        "ehdotus": {k: v for k, v in proposal.items() if v not in (None, "", [])},
        "ryhma": group_of(kb, version),
    }


@dataclass
class Proposals:
    """The proposals of a project: the entries with a note for the reviewer, and what was left out."""

    entries: list[tuple[dict[str, Any], list[str]]] = field(default_factory=list)  # (entry, comment lines)
    left_out: list[str] = field(default_factory=list)  # in plain language

    @property
    def count(self) -> int:
        return len(self.entries)


def _comment(kb: KnowledgeBase, unit: SourceUnit, version: UserVersion) -> list[str]:
    from kaavamaaraysavustaja.exporters.report import plain_structure

    lines = [" ".join(x for x in (unit.id, unit.letter_code, unit.heading) if x)]
    if unit.normalized_text:
        lines.append("Lähdeteksti (tarkistusta varten; ei kuulu muunnokseen):")
        lines += [f"  {line}" for line in unit.normalized_text.splitlines()]
    lines.append("Rakenne:")
    lines += [f"  {line}" for line in plain_structure(kb, unit.proposal)]
    if version.changes:
        lines.append("Käyttäjän muutokset avustajan ehdotukseen:")
        lines += [f"  {c.removeprefix('Käyttäjän muutos: ')}" for c in version.changes]
    if version.recommendation_spans:
        lines.append("Kaavasuositukset eivät kuulu muunnokseen: ne ratkaistaan edelleen kysymyksellä K13.")
    notes = unit.proposal.results("huomio") + unit.proposal.results("varoitus")
    if notes:
        lines.append("Tarkistus: " + "; ".join(f"{r.rule_id} {r.severity}: {r.message}" for r in notes))
    return lines


def _projects(projects: ConversionProject | list[ConversionProject]) -> list[ConversionProject]:
    return [projects] if isinstance(projects, ConversionProject) else list(projects)


def proposals(kb: KnowledgeBase, projects: ConversionProject | list[ConversionProject]) -> Proposals:
    """The user's versions in use, one entry per heading, letter code and plan level (the first
    one if the same heading has different structures)."""
    out = Proposals()
    seen: dict[tuple, tuple[str, Any]] = {}
    for project in _projects(projects):
        _proposals_of(kb, project, out, seen)
    return out


def _proposals_of(
    kb: KnowledgeBase, project: ConversionProject, out: Proposals, seen: dict[tuple, tuple[str, Any]]
) -> None:
    from kaavamaaraysavustaja.core import editor

    for unit in project.units:
        p = unit.proposal
        if p is None or p.status != "muokattu" or p.kind != "kaavakohde":
            continue
        version = versions_log.find(project.versions, unit)
        if version is None:
            continue
        label = " ".join(x for x in (unit.id, unit.letter_code, unit.heading) if x)
        if not unit.heading:
            out.left_out.append(f"{label}: ei otsikkoa, joten muunnosta ei voi tunnistaa.")
            continue
        errors = p.results("virhe")
        if errors:
            out.left_out.append(
                f"{label}: ryhmässä on sääntövirheitä ({', '.join(sorted({r.rule_id for r in errors}))}); "
                "korjaa ne Muokkaa-välilehdellä ennen ehdotusta."
            )
            continue
        assistant = unit.assistant_proposal
        if (
            assistant is not None
            and any(r.method == "hyvaksytty" for r in assistant.rationale)
            and not editor.changes(kb, assistant, p, editor.base_type(project, unit), version.group_type)
        ):
            out.left_out.append(f"{label}: avustajan ehdotus on jo hyväksytty muunnos.")
            continue
        entry = entry_of(kb, project, unit, version)
        key = source_key(entry["lahde"])
        if key in seen:
            first, group = seen[key]
            if group != entry["ryhma"]:
                out.left_out.append(
                    f"{label}: sama otsikko ja kirjaintunnus kuin yksiköllä {first}, mutta eri rakenne; "
                    f"ehdotetaan vain {first}."
                )
            continue
        seen[key] = (unit.id, entry["ryhma"])
        out.entries.append((entry, _comment(kb, unit, version)))


class _Dumper(yaml.SafeDumper):
    """Short lists and mappings of scalars on one line (``geometria: [alue]``), the rest as blocks."""


def _short(data: Any) -> bool:
    items = data.values() if isinstance(data, dict) else data
    scalars = all(not isinstance(x, (dict, list)) for x in items)
    return scalars and len(str(data)) <= 90


def _represent_list(dumper: yaml.SafeDumper, data: list) -> yaml.Node:
    return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=_short(data))


def _represent_dict(dumper: yaml.SafeDumper, data: dict) -> yaml.Node:
    return dumper.represent_mapping("tag:yaml.org,2002:map", data.items(), flow_style=_short(data))


_Dumper.add_representer(list, _represent_list)
_Dumper.add_representer(dict, _represent_dict)


def _dump(data: Any) -> str:
    return yaml.dump(data, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=110)


def proposal_document(
    kb: KnowledgeBase, projects: ConversionProject | list[ConversionProject]
) -> tuple[str, Proposals]:
    """The proposal file (YAML) for the person responsible for the policies, and its contents.

    The source texts and the structure in plain language are comments (for the review only):
    the approval tool reads the entries, and the knowledge base gets no texts.
    """
    projects = _projects(projects)
    found = proposals(kb, projects)
    head = [f"# Ehdotus hyväksytyiksi muunnoksiksi (kaavamääräysavustaja {__version__}, ADR-0023)."]
    for project in projects:
        meta = project.meta
        where = ", ".join(x for x in (meta.title, meta.map) if x) or "–"
        head.append(
            f"# Muunnos: {where}; kaavataso {meta.plan_level}, tila {meta.mode}, tietopohja {meta.knowledge_version}."
        )
    head += [
        "#",
        "# Ryhmät ovat käyttäjän versioita (Muokkaa-välilehti). Linjauksista vastaava tarkistaa ne ja",
        "# hyväksyy valitut:",
        "#   python tools/approve_conversions.py <tämä tiedosto> --hyvaksyja <yksikkö tai rooli>",
        "# Hyväksytyt siirtyvät tiedostoon knowledge/org/tampere/hyvaksytyt.yaml, ja tietopohja",
        "# rakennetaan uudelleen. Sen jälkeen sama otsikko muuntuu suoraan hyväksytyn mukaisesti.",
        "# Sanallinen teksti ei kuulu muunnokseen, vaan se luetaan aina lähteestä; teksti on alla",
        "# kommenttina vain tarkistusta varten.",
    ]
    if found.left_out:
        head += ["#", "# Ei ehdoteta:"] + [f"#   {line}" for line in found.left_out]
    head.append("")
    body = _dump(
        {
            "versio": FORMAT_VERSION,
            "ehdotus": {
                "tehty": date.today(),
                "muunnokset": [p.meta.title or "–" for p in projects],
                "tietopohja": kb.version,
            },
        }
    )
    parts = ["\n".join(head), body, "ryhmat:" + (" []\n" if not found.entries else "\n")]
    for n, (entry, comment) in enumerate(found.entries, 1):
        parts.append(
            "\n".join(["#", f"# {n}. {comment[0]}", *(f"#    {line}" for line in comment[1:])]) + "\n"
        )
        parts.append(_dump([entry]))
    return "".join(parts), found


# --------------------------------------------------------------------------------------
# Checks (the approval tool and the knowledge base builder)


def problems(entry: Any, has_code: Callable[[str, str], bool | None], *, approved: bool = False) -> list[str]:
    """What is wrong in an entry. ``has_code(codelist, value)`` is True/False, or None when the
    code list is not in the knowledge base (the code is not checked). ``approved``: the entry
    must have an approver and a date (``hyvaksytty``)."""
    out: list[str] = []
    if not isinstance(entry, dict):
        return ["merkintä ei ole sanakirja"]
    source = entry.get("lahde") or {}
    name = str(source.get("otsikko") or "?")

    def bad(text: str) -> None:
        out.append(f"{name}: {text}")

    def code(codelist: str, value: Any, what: str) -> None:
        if not isinstance(value, str) or not value:
            bad(f"{what}: koodi puuttuu")
        elif has_code(codelist, value) is False:
            bad(f"{what}: {value!r} ei ole koodistossa {codelist}")

    def value(data: Any, what: str, codelist: str = REGULATION_TYPE) -> None:
        if data is None:
            return
        if isinstance(data, str):
            code(codelist, data, what)
        elif isinstance(data, dict) and "koodi" in data:
            code(str(data.get("koodisto") or REGULATION_TYPE), str(data["koodi"]), what)
        elif isinstance(data, dict) and data.get("arvotyyppi"):
            if data.get("luku") is None and not (data.get("alku") and data.get("loppu")):
                bad(f"{what}: arvolta puuttuu luku tai aikaväli")
        else:
            bad(f"{what}: tuntematon arvo {data!r}")

    if not str(source.get("otsikko") or "").strip():
        bad("lahde.otsikko puuttuu")
    if approved:
        accepted = entry.get("hyvaksytty") or {}
        if not accepted.get("hyvaksyja") or not accepted.get("paivamaara"):
            bad("hyvaksytty.hyvaksyja ja hyvaksytty.paivamaara ovat pakollisia")
    group = entry.get("ryhma")
    if not isinstance(group, dict):
        bad("ryhma puuttuu")
        return out
    regulations = group.get("maaraykset") or []
    verbal = group.get("sanalliset") or []
    if not regulations and not verbal:
        bad("ryhmässä ei ole kaavamääräyksiä")
    if any(g not in GEOMETRIES for g in group.get("geometria") or []):
        bad(f"geometria {group.get('geometria')!r}: sallitut {', '.join(GEOMETRIES)}")
    if group.get("tyyppi") not in (None, *GROUP_TYPES):
        bad(f"tyyppi {group.get('tyyppi')!r}: sallitut {', '.join(GROUP_TYPES)}")
    for n, item in enumerate(regulations, 1):
        code(REGULATION_TYPE, (item or {}).get("laji"), f"maaraykset[{n}].laji")
        value((item or {}).get("arvo"), f"maaraykset[{n}].arvo")
        for m, info in enumerate((item or {}).get("lisatiedot") or [], 1):
            code(ADDITIONAL_INFO_TYPE, (info or {}).get("laji"), f"maaraykset[{n}].lisatiedot[{m}].laji")
            value((info or {}).get("arvo"), f"maaraykset[{n}].lisatiedot[{m}].arvo")
        for kind in (item or {}).get("sanallisen_lajit") or []:
            code(VERBAL_REGULATION_TYPE, kind, f"maaraykset[{n}].sanallisen_lajit")
    for n, item in enumerate(verbal, 1):
        code(REGULATION_TYPE, (item or {}).get("laji"), f"sanalliset[{n}].laji")
        for kind in (item or {}).get("sanallisen_lajit") or []:
            code(VERBAL_REGULATION_TYPE, kind, f"sanalliset[{n}].sanallisen_lajit")
    for kind in group.get("sanallisen_lajit") or []:
        code(VERBAL_REGULATION_TYPE, kind, "sanallisen_lajit")
    return out


def kb_has_code(kb: KnowledgeBase) -> Callable[[str, str], bool | None]:
    known = set(kb.index.codelists())

    def has(codelist: str, value: str) -> bool | None:
        return None if codelist not in known else kb.code(codelist, value) is not None

    return has


def duplicates(entries: list[dict[str, Any]]) -> list[str]:
    seen, out = set(), []
    for entry in entries:
        key = source_key(entry.get("lahde") or {})
        if key in seen:
            out.append(
                f"{(entry.get('lahde') or {}).get('otsikko')}: sama otsikko, kirjaintunnus ja kaavataso kahdesti"
            )
        seen.add(key)
    return out


# --------------------------------------------------------------------------------------
# Approval: merge into knowledge/org/tampere/hyvaksytyt.yaml


@dataclass
class Merged:
    text: str
    added: list[str] = field(default_factory=list)
    replaced: list[str] = field(default_factory=list)


def approve(entry: dict[str, Any], approver: str, day: date, basis: str = "") -> dict[str, Any]:
    out = copy.deepcopy(entry)
    proposal = out.get("ehdotus") or {}
    out["hyvaksytty"] = {"paivamaara": day, "hyvaksyja": approver}
    if basis or proposal.get("perustelu"):
        out["hyvaksytty"]["perustelu"] = basis or proposal["perustelu"]
    ordered = {k: out[k] for k in ("lahde", "hyvaksytty", "ehdotus", "ryhma") if k in out}
    ordered.update({k: v for k, v in out.items() if k not in ordered})
    return ordered


def merge_text(existing: str, entries: list[dict[str, Any]], day: date) -> Merged:
    """The approved conversions file with ``entries`` (already approved) added. An entry with the
    same heading, letter code and plan level replaces the earlier one. The comment header of the
    hand-maintained file is kept."""
    lines = existing.splitlines(keepends=True)
    header = []
    for line in lines:
        if line.startswith("#") or not line.strip():
            header.append(line)
        else:
            break
    data = yaml.safe_load(existing) or {}
    current = list(data.get("ryhmat") or [])
    merged = Merged("")
    for entry in entries:
        key = source_key(entry.get("lahde") or {})
        name = str((entry.get("lahde") or {}).get("otsikko"))
        index = next((n for n, e in enumerate(current) if source_key(e.get("lahde") or {}) == key), None)
        if index is None:
            current.append(entry)
            merged.added.append(name)
        else:
            current[index] = entry
            merged.replaced.append(name)
    document = {"versio": data.get("versio", FORMAT_VERSION), "paivitetty": day}
    document.update({k: v for k, v in data.items() if k not in ("versio", "paivitetty", "ryhmat")})
    document["ryhmat"] = current
    merged.text = "".join(header) + _dump(document)
    return merged


# --------------------------------------------------------------------------------------
# Language model examples (plan 6.8 kohta 3: approved conversions are examples)


def example_result(entry: dict[str, Any]) -> dict[str, Any]:
    """The ``tulos`` of a prompt example in the format of ``prompts/*/esimerkit.yaml``: codes only
    (a number, range or period is left out), the verbal regulation types of the group in order."""
    group = entry.get("ryhma") or {}
    regulations = []
    for item in group.get("maaraykset") or []:
        infos = []
        for info in item.get("lisatiedot") or []:
            data = {"laji": info.get("laji")}
            value = info.get("arvo")
            if isinstance(value, str):
                data["arvo"] = value
            elif isinstance(value, dict) and "koodi" in value:
                data["arvo"] = value["koodi"]
            infos.append(data)
        regulations.append({"laji": item.get("laji"), "lisatiedot": infos})
    kinds: list[str] = []
    for item in [*(group.get("maaraykset") or []), *(group.get("sanalliset") or [])]:
        kinds += [k for k in item.get("sanallisen_lajit") or [] if k not in kinds]
    kinds += [k for k in group.get("sanallisen_lajit") or [] if k not in kinds]
    return {
        "otsikko": group.get("otsikko"),
        "kirjaintunnus": group.get("kirjaintunnus"),
        "geometria": list(group.get("geometria") or []),
        "maaraykset": regulations,
        "sanallisen_lajit": kinds,
        "tulkintakysymykset": [],
    }
