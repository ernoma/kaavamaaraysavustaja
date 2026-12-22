"""Build the knowledge base (tietopohja) into ``knowledge/`` from ``lahtoaineistot/``.

Usage::

    python tools/build_knowledge.py           # (re)build knowledge/ and the quality report
    python tools/build_knowledge.py --check   # fail if committed files differ from a fresh build

Outputs (plan chapter 6.6):

* ``knowledge/codelists/<codelist>/<date>.json`` – koodistot.suomi.fi exports as such
* ``knowledge/codelists/index.json`` – code list index (codes, names, hierarchy, status,
  extension memberships, header-level codes)
* ``knowledge/katja/annex4_katja-ii_393-2025.yaml`` – standard regulation list (Katja annex 4)
  from the LIITE 3 workbook, with ``knowledge/katja/annex4_corrections.yaml`` applied
* ``docs/laaturaportti_liite3.md`` – quality report: LIITE 3 codes checked against code lists
* ``knowledge/ryhti/schema_<release>.json`` – JSON Schema for regulation-related Ryhti schemas
* ``knowledge/ryhti/validation_messages.csv`` – Ryhti validation rules and messages (via Arho)
* ``knowledge/rules/arvotyypit.yaml`` – value types and units of additional information and
  regulations: Arho's configuration (``lahtoaineistot/arho/*.yaml``) with the assistant's
  additions (``rules_v1.yaml``, ``lisatietojen_arvot``), ADR-0021
* ``knowledge/ryhti/ristiriidat.yaml`` (hand-maintained, checked) – known Ryhti–code list
  conflicts, each tied to a rule case with the severity ``ristiriita`` (ADR-0024)
* ``knowledge/ryhti/geometria.yaml`` (hand-maintained, checked) – geometry tolerances and the
  plan types on which Syke applies the geometry rules, with dated tests (T-26)
* ``knowledge/manifest.yaml`` – versions and sha256 checksums

The build is deterministic (no timestamps), so ``--check`` can run in CI. ``openpyxl`` is
needed only here; the runtime core never imports it.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]

KNOWLEDGE_VERSION = "TP-2026.12-25"  # -12-25: geometria koodiston kuvauksista (ADR-0033, osa S2)
VALID_FROM = "2026-11-22"
RYHTI_RELEASE = "2026-release-11"
ANNEX4_FILE = "katja/annex4_katja-ii_393-2025.yaml"
CORRECTIONS_FILE = "katja/annex4_corrections.yaml"
QUALITY_REPORT = "docs/laaturaportti_liite3.md"
SCHEMA_FILE = f"ryhti/schema_{RYHTI_RELEASE}.json"
MESSAGES_FILE = "ryhti/validation_messages.csv"
INDEX_FILE = "codelists/index.json"
RULES_FILE = "rules/rules_v1.yaml"
VOCABULARY_FILE = "rules/sanasto_v1.yaml"
POLICY_FILE = "org/tampere/linjaukset.yaml"
APPROVED_FILE = "org/tampere/hyvaksytyt.yaml"
CONFLICTS_FILE = "ryhti/ristiriidat.yaml"
# Geometry tolerances and how Syke applies the geometry rules (T-26, ADR-0024, ADR-0025).
GEOMETRY_FILE = "ryhti/geometria.yaml"
# Active prompt version; earlier versions stay in the knowledge base for traceability.
PROMPTS_DIR = "prompts/v6"
PROMPT_NAMES = ["kehote.yaml", "jarjestelmaohje.md", "konteksti.md", "kysymystyypit.yaml", "esimerkit.yaml"]
# v3 adds the drafting mode (ADR-0017): its own system instructions and context section.
# v4 adds the instructions for a group the user edited (ADR-0022).
# v5: requirements from Ryhti, the code lists and the plan data model (ADR-0024).
# v6: the primary end user is the plan designer, kaavasuunnittelija (ADR-0027).
PROMPT_V4 = [*PROMPT_NAMES, "jarjestelmaohje_laadinta.md", "laadintaohje.md", "kayttajan_versio.md"]
PROMPT_VERSIONS = {
    "prompts/v1": PROMPT_NAMES,
    "prompts/v2": PROMPT_NAMES,
    "prompts/v3": [*PROMPT_NAMES, "jarjestelmaohje_laadinta.md", "laadintaohje.md"],
    "prompts/v4": PROMPT_V4,
    "prompts/v5": PROMPT_V4,
    "prompts/v6": PROMPT_V4,
}
PROMPT_FILES = [f"{directory}/{name}" for directory, names in PROMPT_VERSIONS.items() for name in names]
PRICING_FILE = "llm/hinnasto.yaml"
# Hand-maintained knowledge files (CLAUDE.md rule 4): copied as such and checksummed.
HAND_MAINTAINED = [
    RULES_FILE,
    VOCABULARY_FILE,
    POLICY_FILE,
    APPROVED_FILE,
    CONFLICTS_FILE,
    GEOMETRY_FILE,
    *PROMPT_FILES,
    PRICING_FILE,
]
SEVERITIES = ("virhe", "varoitus", "huomio", "ristiriita")
ARHO_NOTE = "arho"  # Arho-huomio: only plan-level rules (kaavan_saannot, ADR-0025)
# The geometry checks computed in QGIS (linking/geometry.py, ADR-0025 part 4C).
GEOMETRY_CHECKS = ("aukot", "paallekkaisyydet", "rajan_ylitykset", "kelvollisuus")
CONFLICT = "ristiriita"
CONFLICT_KEYS = {"tunnus", "otsikko", "kuvaus", "saanto", "tapaus", "ryhti", "koodisto", "avustaja", "viesti"}
PROMPT_PLACEHOLDERS = [
    "{{KAAVATASO}}",
    "{{TILA}}",
    "{{KYSYMYSTYYPIT}}",
    "{{LINJAUKSET}}",
    "{{KAAVAMAARAYSLAJIT}}",
    "{{LISATIEDON_LAJIT}}",
    "{{SANALLISEN_LAJIT}}",
    "{{LIITE4}}",
]

CODELIST_SOURCES = "lahtoaineistot/koodistot/codelist_*.json"
ANNEX_SOURCE = "lahtoaineistot/katja/LIITE 3*.xlsx"
OPENAPI_SOURCE = "lahtoaineistot/ryhti-openapi/planService_openapi.json"
MESSAGES_SOURCE = "lahtoaineistot/arho/validointisaantojen_paluuarvot.csv"
MESSAGES_ORIGIN = {
    "sailo": "https://github.com/GispoCoding/arho-qgis-plugin",
    "polku": "arho_feature_template/resources/configs/validointisaantojen_paluuarvot.csv",
    "commit": "507633d005b4193ccd3a53a1a0f20dc70f41b2b9",
    "haettu": "2026-11-22",
    "lisenssi": "GPL-2.0",
    "komento": (
        "gh api -H 'Accept: application/vnd.github.raw' 'repos/GispoCoding/arho-qgis-plugin/contents/"
        "arho_feature_template/resources/configs/validointisaantojen_paluuarvot.csv"
        "?ref=507633d005b4193ccd3a53a1a0f20dc70f41b2b9'"
    ),
}
# Arho's value types and units (ADR-0021); copied byte by byte, see lahtoaineistot/arho/LAHDE.md
VALUE_TYPES_FILE = "rules/arvotyypit.yaml"
ARHO_INFO_SOURCE = "lahtoaineistot/arho/additional_information.yaml"
ARHO_REGULATION_SOURCE = "lahtoaineistot/arho/kaavamaaraykset.yaml"
ARHO_CONFIG_ORIGIN = {
    "sailo": "https://github.com/GispoCoding/arho-qgis-plugin",
    "commit": "fe456a8bac3e80df5b556ced9b667ba691ce7f72",
    "haettu": "2026-11-29",
    "lisenssi": "GPL-2.0",
    "polut": {
        ARHO_INFO_SOURCE: "arho_feature_template/resources/configs/additional_information.yaml",
        ARHO_REGULATION_SOURCE: "arho_feature_template/resources/configs/kaavamaaraykset.yaml",
    },
}
# Search terms of regulation types (T-28 H1): the own search vocabulary (sanasto_v1.yaml,
# hakusanat) and the user-checked links to terminologies. A link file is used only once its
# 'tarkistettu' has a date; the tools in tools/ write the proposals (fetch_terms.py).
SEARCH_TERMS_FILE = "rules/hakusanat.yaml"
TERM_LINK_SOURCES = {
    "rakymp": "lahtoaineistot/sanastot/koodit_rakymp.yaml",
    "yso": "lahtoaineistot/yso/koodit_yso.yaml",
}
OWN_TERMS = "oma"
# The assistant's additions to Arho's information types (rules_v1.yaml, lisatietojen_arvot)
VALUE_ADDITION_KEYS = {"kuvaus", "valinnainen", "peruste", "arvotyyppi", "mittayksikko", "koodisto"}
VALUE_TYPE_KEYS = ("arvotyyppi", "mittayksikko", "koodisto")

URI_PREFIX = "http://uri.suomi.fi/codelist/rytj/"
URI_RE = re.compile(r"^http://uri\.suomi\.fi/codelist/rytj/([^/]+)/code/([^/\s]+)$")
REGULATION_TYPE = "RY_Kaavamaarayslaji"
ADDITIONAL_INFO_TYPE = "RY_Kaavamaarayksen_Lisatiedonlaji"
VERBAL_REGULATION_TYPE = "RY_Sanallisen_Kaavamaarayksen_Laji"
HEADER_MARKER = "otsikkotason koodi"

SHEETS = {"Asemakaava": "asemakaava", "Yleiskaava": "yleiskaava", "Maakuntakaava": "maakuntakaava"}

SCHEMA_ROOTS = [
    "Plan",  # the whole plan from spatial data (ADR-0025)
    "PlanRegulationGroup",
    "PlanRegulation",
    "AdditionalInformation",
    "GeneralRegulationGroup",
    "PlanRecommendation",
    "CodeValue",
    "NumericValue",
    "NumericRange",
    "PositiveNumericValue",
    "PositiveNumericRange",
    "DecimalValue",
    "DecimalRange",
    "PositiveDecimalValue",
    "PositiveDecimalRange",
    "LocalizedTextValue",
    "TextValue",
    "IdentifierValue",
    "SpotElevation",
    "TimePeriodValue",
    "TimePeriodDateOnlyValue",
]
DROPPED_OPENAPI_KEYS = {"discriminator", "example", "examples", "xml", "externalDocs"}

# Finding categories. COUNTED categories are "ristiriitaiset koodiarvot" in the report.
PARSE = "jäsentymätön arvo"
UNKNOWN_CODELIST = "koodisto ei tietopohjassa"
UNKNOWN_CODE = "tuntematon koodi"
WRONG_COLUMN = "väärä sarake"
RETIRED = "poistunut koodi"
HEADER = "otsikkotason koodi"
COUNTED = [PARSE, UNKNOWN_CODELIST, UNKNOWN_CODE, WRONG_COLUMN, RETIRED, HEADER]
WHITESPACE = "ylimääräinen tyhjämerkki"
NOT_IN_EXTENSION = "ei kaavalajin määrityshierarkiassa"
STRUCTURE = "arvo ilman lisätiedon lajia"


# --------------------------------------------------------------------------------------
# Helpers


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


LF_SUFFIXES = (".yaml", ".yml", ".md")  # text eol=lf in .gitattributes


def source_bytes(path: Path) -> bytes:
    """A source file's bytes as the repository has them: YAML and Markdown with LF line ends,
    so that a CRLF working copy on Windows gives the same checksums as CI on Linux."""
    data = path.read_bytes()
    return data.replace(b"\r\n", b"\n") if path.suffix.lower() in LF_SUFFIXES else data


def json_bytes(data: Any) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def yaml_bytes(data: Any, header: str = "") -> bytes:
    text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=1000)
    return (header + text).encode("utf-8")


def single(root: Path, pattern: str) -> Path:
    matches = sorted(root.glob(pattern), key=lambda p: p.as_posix())
    if len(matches) != 1:
        raise SystemExit(f"Odotettiin yksi tiedosto kuviolle {pattern!r}, löytyi {len(matches)}")
    return matches[0]


def rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def lang(values: dict[str, str] | None, languages=("fi", "sv")) -> dict[str, str]:
    values = values or {}
    return {key: values[key] for key in languages if values.get(key)}


# --------------------------------------------------------------------------------------
# a) Code list index


def codelist_version(raw: dict[str, Any]) -> str:
    stamps = [raw.get("modified"), raw.get("contentModified")]
    return max(stamp for stamp in stamps if stamp)[:10]


GEOMETRIES = ("alue", "viiva", "piste")
PLAN_LEVEL_WORDS = {"asemakaava": "asema", "yleiskaava": "yleis", "maakuntakaava": "maakunta"}


def described_geometry(description: str) -> dict[str, dict[str, list[str]]]:
    """The geometry of the plan object by plan level, from the standard sentences of a regulation
    type's description (ADR-0033): *Koodi liittyy lähtökohtaisesti kaavakohteeseen, joka on
    geometrialtaan alue. Yleiskaavoissa koodi voi liittyä myös …, joiden geometria on piste.* →
    ``{"yleiskaava": {"main": ["alue"], "also": ["piste"]}, …}``. A conditional sentence (*Mikäli
    …*) tells no geometry; a level without a sentence is left out."""
    out: dict[str, dict[str, list[str]]] = {}
    for sentence in re.split(r"(?<=[.])\s+", " ".join(description.split())):
        text = sentence.casefold()
        found = re.match(
            r"(.*?(?:kohteeseen|kohteisiin|kohteina|kohteen)\b.*?)geometria(?:ltaan| on)(.*)", text
        )
        if not found or text.startswith("mikäli") or "mikäli" in text or "osa-alue" in text:
            continue
        named = [level for level, word in PLAN_LEVEL_WORDS.items() if re.search(rf"\b{word}(-|kaav)", text)]
        kinds = [g for g in GEOMETRIES if re.search(rf"\b{g}\b", found.group(2))]
        place = "also" if re.search(r"\bmyös\b|\bkuitenkin\b", found.group(1)) else "main"
        for level in named or PLAN_LEVEL_WORDS:
            entry = out.setdefault(level, {"main": [], "also": []})
            entry[place] += [g for g in kinds if g not in entry["main"] and g not in entry["also"]]
    return {level: entry for level, entry in out.items() if entry["main"] or entry["also"]}


def build_codelist(raw: dict[str, Any], source_relpath: str) -> dict[str, Any]:
    memberships: dict[str, dict[str, dict[str, str | None]]] = {}
    extensions = {}
    for extension in raw.get("extensions", []):
        name = extension["codeValue"]
        members = extension.get("members", [])
        for member in members:
            memberships.setdefault(member["code"]["codeValue"], {})[name] = {
                "start": member.get("startDate"),
                "end": member.get("endDate"),
            }
        extensions[name] = {
            "uri": extension["uri"],
            "name": lang(extension.get("prefLabel")),
            "status": extension.get("status"),
            "member_count": len(members),
            "ended_member_count": sum(1 for m in members if m.get("endDate")),
        }

    codes = {}
    for code in raw["codes"]:
        value = code["codeValue"]
        description = lang(code.get("description"))
        codes[value] = {
            "uri": code["uri"],
            "name": lang(code.get("prefLabel")),
            "description": description,
            "short_name": code.get("shortName"),
            "parent": (code.get("broaderCode") or {}).get("codeValue"),
            "level": code.get("hierarchyLevel"),
            "order": code.get("order"),
            "status": code["status"],
            "start_date": code.get("startDate"),
            "end_date": code.get("endDate"),
            "header_level": HEADER_MARKER in description.get("fi", "").lower(),
            "memberships": memberships.get(value, {}),
        }
        geometry = (
            described_geometry(description.get("fi", "")) if raw["uri"].endswith(REGULATION_TYPE) else {}
        )
        if geometry:
            codes[value]["geometry"] = geometry
    return {
        "uri": raw["uri"],
        "name": lang(raw.get("prefLabel")),
        "version": codelist_version(raw),
        "source": source_relpath,
        "status": raw.get("status"),
        "extensions": extensions,
        "codes": codes,
    }


# --------------------------------------------------------------------------------------
# b, c) Katja annex 4 (LIITE 3 workbook) and quality report


@dataclass
class Finding:
    sheet: str
    row: int
    column: str
    value: str
    category: str
    message: str
    correction_ids: list[str] = field(default_factory=list)
    resolved: bool = False


def column_kind(header: str) -> str | None:
    if header.startswith("kaavamaarayslaji_koodi"):
        return "type"
    if header.startswith("lisatiedonlajin") and header.endswith("koodiarvo"):
        return "value"
    if header.startswith("lisatiedonlaji_koodi"):
        return "info"
    return None


def additional_info_pairs(headers: list[str]) -> list[tuple[str, str | None]]:
    """Pair lisätiedon laji columns with their value columns (if any)."""
    pairs = []
    for header in headers:
        if column_kind(header) != "info":
            continue
        suffix = header.removeprefix("lisatiedonlaji_koodi")  # "" or "_2"
        number = suffix.lstrip("_")
        value_header = f"lisatiedonlajin_{number}_koodiarvo" if number else "lisatiedonlajin_koodiarvo"
        pairs.append((header, value_header if value_header in headers else None))
    return pairs


class CodeChecker:
    def __init__(self, index: dict[str, Any], openapi_uris: set[str]):
        self.index = index
        self.openapi_uris = openapi_uris

    def check(self, sheet: str, row: int, column: str, value: str) -> list[Finding]:
        kind = column_kind(column)
        extension = SHEETS[sheet]
        match = URI_RE.match(value)

        def finding(category: str, message: str) -> list[Finding]:
            return [Finding(sheet, row, column, value, category, message)]

        if not match:
            return finding(PARSE, "Arvo ei ole koodiston URI-tunnus.")
        codelist, code_value = match.groups()
        if codelist not in self.index:
            note = (
                " Koodi on Ryhdin OpenAPI:n enumeraatiossa."
                if value in self.openapi_uris
                else " Koodia ei löydy myöskään Ryhdin OpenAPI:sta."
            )
            return finding(UNKNOWN_CODELIST, f"Koodistoa {codelist} ei ole tietopohjassa.{note}")
        code = self.index[codelist]["codes"].get(code_value)
        if code is None:
            return finding(UNKNOWN_CODE, f"Koodia {code_value} ei ole koodistossa {codelist}.")
        expected = {"type": [REGULATION_TYPE], "info": [ADDITIONAL_INFO_TYPE]}.get(kind)
        if expected and codelist not in expected:
            return finding(
                WRONG_COLUMN, f"Sarakkeeseen kuuluu koodiston {expected[0]} koodi, nyt {codelist}."
            )
        if kind == "value" and codelist in (ADDITIONAL_INFO_TYPE, VERBAL_REGULATION_TYPE):
            return finding(WRONG_COLUMN, f"Arvosarakkeessa on lisätiedon lajin koodi ({codelist}).")
        if code["status"] != "VALID":
            return finding(RETIRED, f"Koodin tila {code['status']}, päättynyt {code.get('end_date')}.")
        if code["header_level"]:
            return finding(HEADER, "Otsikkotason koodia ei käytetä kaavamääräyksissä.")
        if kind in ("type", "info"):
            membership = code["memberships"].get(extension)
            if membership is None or (membership["end"] and membership["end"] < VALID_FROM):
                ended = f" (jäsenyys päättyi {membership['end']})" if membership else ""
                return finding(NOT_IN_EXTENSION, f"Koodi ei kuulu laajennukseen '{extension}'{ended}.")
        return []


def cell_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value) if not isinstance(value, float) or not value.is_integer() else str(int(value))
    return text if text.strip() else None


def code_ref(value: str, expected: str | None) -> Any:
    match = URI_RE.match(value)
    if not match:
        return {"raaka": value}
    codelist, code = match.groups()
    if codelist == expected:
        return code
    return {"koodisto": codelist, "koodi": code}


def read_annex(path: Path, checker: CodeChecker, corrections: list[dict[str, Any]]):
    import openpyxl  # development-only dependency

    by_cell = {(c["valilehti"], c["rivi"], c["sarake"]): c for c in corrections}
    used_corrections: set[str] = set()
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    annex: dict[str, list[dict[str, Any]]] = {}
    findings: list[Finding] = []
    row_counts: dict[str, int] = {}

    for sheet, plan_level in SHEETS.items():
        rows = list(workbook[sheet].iter_rows(values_only=True))
        headers = [str(h).strip() if h is not None else "" for h in rows[0]]
        code_columns = [h for h in headers if column_kind(h)]
        entries = []
        count = 0
        for row_number, raw_row in enumerate(rows[1:], start=2):
            cells = {h: cell_text(v) for h, v in zip(headers, raw_row, strict=False) if h}
            if not any(cells.get(h) for h in ["Kaavamääräyksen otsikko", *code_columns]):
                continue
            count += 1
            corrected = dict(cells)
            row_corrections = []
            open_notes = []
            for column in code_columns:
                original = cells.get(column)
                if original is not None and original != original.strip():
                    findings.append(
                        Finding(
                            sheet,
                            row_number,
                            column,
                            original,
                            WHITESPACE,
                            "Arvon alussa tai lopussa on tyhjämerkki; poistettu automaattisesti.",
                            resolved=True,
                        )
                    )
                    original = original.strip()
                    corrected[column] = original
                cell_findings = checker.check(sheet, row_number, column, original) if original else []
                correction = by_cell.get((sheet, row_number, column))
                if correction:
                    if correction["alkuperainen"] != original:
                        raise SystemExit(
                            f"Korjaus {correction['id']}: solun {sheet}!{column}{row_number} arvo on "
                            f"{original!r}, korjaustiedostossa {correction['alkuperainen']!r}"
                        )
                    value = correction["korjattu"]
                    corrected[column] = value
                    used_corrections.add(correction["id"])
                    row_corrections.append(correction["id"])
                    # A correction resolves a finding only if the corrected value passes the check.
                    remaining = checker.check(sheet, row_number, column, value) if value else []
                    remaining_categories = {r.category for r in remaining}
                    for item in cell_findings:
                        item.correction_ids.append(correction["id"])
                        item.resolved = item.category not in remaining_categories
                    for item in remaining:
                        if item.category not in {f.category for f in cell_findings}:
                            item.message += " (korjatussa arvossa)"
                            item.correction_ids.append(correction["id"])
                            cell_findings.append(item)
                    open_counted = [r for r in remaining if r.category in COUNTED]
                else:
                    open_counted = [f for f in cell_findings if f.category in COUNTED]
                findings.extend(cell_findings)
                open_notes += [f"{column}: {f.category} – {f.message}" for f in open_counted]
            for info_column, value_column in additional_info_pairs(headers):
                if value_column and corrected.get(value_column) and not corrected.get(info_column):
                    findings.append(
                        Finding(
                            sheet,
                            row_number,
                            value_column,
                            corrected[value_column],
                            STRUCTURE,
                            "Arvosarakkeessa on arvo, mutta lisätiedon laji puuttuu.",
                        )
                    )

            entry: dict[str, Any] = {
                "rivi": row_number,
                "luokka": cells.get("Luokka"),
                "geometria": (cells.get("Geometria") or "").strip().lower() or None,
                "kirjaintunnus": (cells.get("Esitystavan kirjoitusasu") or "").strip() or None,
                "otsikko": (cells.get("Kaavamääräyksen otsikko") or "").strip() or None,
                "kaavamaarayslajit": [
                    code_ref(corrected[h], REGULATION_TYPE)
                    for h in code_columns
                    if column_kind(h) == "type" and corrected.get(h)
                ],
                "lisatiedot": [],
            }
            for info_column, value_column in additional_info_pairs(headers):
                info = corrected.get(info_column)
                value = corrected.get(value_column) if value_column else None
                if not info and not value:
                    continue
                item: dict[str, Any] = {"laji": code_ref(info, ADDITIONAL_INFO_TYPE) if info else None}
                if value:
                    item["arvo"] = code_ref(value, None)
                entry["lisatiedot"].append(item)
            if cells.get("Kommentti"):
                entry["kommentti"] = cells["Kommentti"].strip()
            if row_corrections:
                entry["korjaukset"] = row_corrections
            if open_notes:
                entry["avoimet_havainnot"] = open_notes
            entries.append(entry)
        annex[plan_level] = entries
        row_counts[sheet] = count

    unused = sorted({c["id"] for c in corrections} - used_corrections)
    if unused:
        raise SystemExit(f"Korjauksia ei voitu kohdistaa mihinkään soluun: {', '.join(unused)}")
    return annex, findings, row_counts


def short(value: str) -> str:
    match = URI_RE.match(value)
    if match:
        codelist, code = match.groups()
        return f"`{code}` ({codelist})" if codelist != REGULATION_TYPE else f"`{code}`"
    return f"`{value}`"


def quality_report(findings: list[Finding], row_counts: dict[str, int], source: str, source_sha: str) -> str:
    lines = [
        "# Laaturaportti: Katja-asetuksen liitteen 4 taulukko (LIITE 3)",
        "",
        "*Generoitu tiedosto (`python tools/build_knowledge.py`), älä muokkaa käsin.*",
        "",
        f"- Lähde: `{source}`",
        f"- Lähteen sha256: `{source_sha}`",
        f"- Tietopohja: {KNOWLEDGE_VERSION} (koodistot ks. `knowledge/manifest.yaml`)",
        f"- Korjaukset: `knowledge/{CORRECTIONS_FILE}` (alkuperäistä taulukkoa ei muokata)",
        f"- Määrityshierarkioiden voimassaolo tarkistettu päivälle {VALID_FROM}",
        "",
        "Taulukon jokainen koodisarake (kaavamääräyslajit, lisätiedon lajit ja lisätietojen",
        "koodiarvot) on tarkistettu koodistoja vasten. **Ristiriitaisiksi koodiarvoiksi** lasketaan:",
        "",
        f"- *{PARSE}*: arvo ei ole koodin URI (esim. selainosoite tai värikoodi)",
        f"- *{UNKNOWN_CODELIST}*: URI viittaa koodistoon, jota tietopohjassa ei ole",
        f"- *{UNKNOWN_CODE}*: koodia ei ole koodistossa",
        f"- *{WRONG_COLUMN}*: koodi on väärän koodiston koodi sarakkeen tarkoitukseen nähden",
        f"- *{RETIRED}*: koodi on poistettu käytöstä",
        f"- *{HEADER}*: koodistoa jäsentävä otsikkotason koodi",
        "",
        f"Huomioina (ei ristiriitoja) raportoidaan *{WHITESPACE}* (korjataan automaattisesti),",
        f"*{NOT_IN_EXTENSION}* (koodi ei kuulu välilehden kaavalajin laajennukseen, vrt. Ryhdin",
        "suositus `rec-codelist-spatialplanregulationtype-plantype-conformity`) ja",
        f"*{STRUCTURE}*.",
        "",
        "## Yhteenveto",
        "",
        "| Välilehti | Rivejä | Ristiriitaiset koodiarvot | Korjattu | Avoinna | Huomioita |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for sheet in SHEETS:
        sheet_findings = [f for f in findings if f.sheet == sheet]
        counted = [f for f in sheet_findings if f.category in COUNTED]
        fixed = [f for f in counted if f.resolved]
        notes = [f for f in sheet_findings if f.category not in COUNTED]
        lines.append(
            f"| {sheet} | {row_counts[sheet]} | {len(counted)} | {len(fixed)} | "
            f"{len(counted) - len(fixed)} | {len(notes)} |"
        )
    for sheet in SHEETS:
        sheet_findings = [f for f in findings if f.sheet == sheet]
        counted = [f for f in sheet_findings if f.category in COUNTED]
        lines += ["", f"## {sheet}", ""]
        by_category = Counter(f.category for f in counted)
        if counted:
            summary = ", ".join(f"{category} {n}" for category, n in by_category.items())
            lines += [f"Ristiriitaiset koodiarvot: {len(counted)} ({summary}).", ""]
            lines += ["| Rivi | Sarake | Arvo | Luokka | Selitys | Korjaus |", "|---:|---|---|---|---|---|"]
            for f in counted:
                fix = ", ".join(f.correction_ids) if f.correction_ids else "–"
                state = "korjattu" if f.resolved else "**avoinna**"
                lines.append(
                    f"| {f.row} | {f.column} | {short(f.value)} | {f.category} | {f.message} | {fix} ({state}) |"
                )
        else:
            lines.append("Ei ristiriitaisia koodiarvoja.")
        notes = [f for f in sheet_findings if f.category not in COUNTED]
        if notes:
            lines += [
                "",
                f"### Huomiot ({sheet})",
                "",
                "| Rivi | Sarake | Arvo | Huomio | Selitys |",
                "|---:|---|---|---|---|",
            ]
            for f in notes:
                lines.append(
                    f"| {f.row} | {f.column} | {short(f.value.strip())} | {f.category} | {f.message} |"
                )
    lines += [
        "",
        "## Tarkistukset, joita rakentaja ei tee",
        "",
        "- **Semanttinen vastaavuus**: koodi voi olla voimassa ja oikeassa sarakkeessa, mutta",
        "  vastata otsikkoa huonosti (esim. suunnitelmassa mainittu *LV Venesatama → kanava*).",
        "  Nämä tarkistetaan käsin linjauspalavereissa ja kirjataan korjaustiedostoon.",
        "- **Esitystavan tyylitiedot** (värit, viivat, fontit) eivät kuulu vakiomääräysluetteloon.",
        "- Koodiston `oikeusvaik_YK` arvot (esim. 11 ja 12 lisätiedolla *rakennusluvanPeruste*)",
        "  löytyvät Ryhdin OpenAPI:n enumeraatiosta ja vastaavat oppaan alaviitettä 12; ne",
        "  merkitään avoimiksi, kunnes koodisto lisätään tietopohjaan (vaihe 1).",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------------------
# d) Ryhti OpenAPI -> JSON Schema


def schema_refs(node: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
            found.add(ref.rsplit("/", 1)[1])
        for value in node.values():
            found |= schema_refs(value)
    elif isinstance(node, list):
        for value in node:
            found |= schema_refs(value)
    return found


def convert_schema(node: Any) -> Any:
    """Convert an OpenAPI 3.0 schema object to JSON Schema 2020-12."""
    if isinstance(node, list):
        return [convert_schema(item) for item in node]
    if not isinstance(node, dict):
        return node
    node = {k: v for k, v in node.items() if k not in DROPPED_OPENAPI_KEYS}
    # Value classes inherit the abstract AttributeValue (additionalProperties: false) via
    # allOf; combined with their own properties that would reject every valid value.
    if "allOf" in node and "properties" in node:
        node["allOf"] = [
            part for part in node["allOf"] if part.get("$ref") != "#/components/schemas/AttributeValue"
        ]
        if not node["allOf"]:
            del node["allOf"]
    nullable = node.pop("nullable", False)
    result = {}
    for key, value in node.items():
        if key == "$ref":
            result[key] = value.replace("#/components/schemas/", "#/$defs/")
        elif key in ("properties", "patternProperties", "$defs"):
            result[key] = {name: convert_schema(sub) for name, sub in value.items()}
        else:
            result[key] = convert_schema(value)
    if nullable:
        if isinstance(result.get("type"), str):
            result["type"] = [result["type"], "null"]
            if "enum" in result:
                result["enum"] = [*result["enum"], None]
        else:
            annotations = {k: result.pop(k) for k in ("description", "readOnly") if k in result}
            result = {"anyOf": [result, {"type": "null"}], **annotations}
    return result


def build_schema(openapi: dict[str, Any], source: str, source_sha: str) -> dict[str, Any]:
    schemas = openapi["components"]["schemas"]
    wanted: set[str] = set()
    pending = list(SCHEMA_ROOTS)
    while pending:
        name = pending.pop()
        if name in wanted:
            continue
        wanted.add(name)
        pending.extend(schema_refs(schemas[name]) - wanted)
    defs = {name: convert_schema(copy.deepcopy(schemas[name])) for name in sorted(wanted)}
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"https://github.com/ernoma/kaavamaaraysavustaja/knowledge/{SCHEMA_FILE}",
        "title": "Ryhti planService: kaavamääräyksiin liittyvät skeemat",
        "$comment": (
            f"Generoitu tiedostosta {source} (sha256 {source_sha}, OpenAPI {openapi.get('openapi')}, "
            f"info.version {openapi['info'].get('version')}) työkalulla tools/build_knowledge.py. "
            "Juuriskeemat: " + ", ".join(SCHEMA_ROOTS) + ". Viittaa muotoon #/$defs/<Nimi>."
        ),
        "$defs": defs,
    }


def openapi_code_uris(node: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "enum" and isinstance(value, list):
                found |= {v for v in value if isinstance(v, str) and v.startswith(URI_PREFIX)}
            else:
                found |= openapi_code_uris(value)
    elif isinstance(node, list):
        for value in node:
            found |= openapi_code_uris(value)
    return found


def ryhti_data_types(openapi: dict[str, Any]) -> set[str]:
    """Ryhti's dataType enumeration (the same in every value class of the OpenAPI)."""
    found: set[str] = set()
    for schema in openapi["components"]["schemas"].values():
        found |= set(((schema.get("properties") or {}).get("dataType") or {}).get("enum") or [])
    return found


# --------------------------------------------------------------------------------------
# h) Value types and units (Arho's configuration + the assistant's additions, ADR-0021)


def codelist_name(uri: str) -> str:
    """``http://uri.suomi.fi/codelist/rytj/RY_Kaavamaarayslaji`` → ``RY_Kaavamaarayslaji``."""
    if not uri.startswith(URI_PREFIX):
        raise SystemExit(f"arvotyypit: koodiston URI {uri!r} ei ala {URI_PREFIX}")
    return uri.removeprefix(URI_PREFIX).strip("/")


def build_value_types(
    info_config: dict[str, Any],
    regulation_config: dict[str, Any],
    additions: dict[str, Any],
    vocabulary: dict[str, Any],
    codelists: dict[str, Any],
    data_types: set[str],
) -> dict[str, Any]:
    """``{lisatiedot: {code: spec}, kaavamaaraykset: {code: spec}}``.

    Information types come from Arho's ``additional_information.yaml``; the assistant adds
    descriptions, optional values and types Arho has no field for (``lisatietojen_arvot``). A
    value type or unit that differs from Arho's needs a reason (``peruste``). Regulation value
    types come from Arho's ``kaavamaaraykset.yaml`` (``category_only`` = header-level, left out);
    the vocabulary's quantities (``sanasto_v1.yaml``, ``suureet``) must agree with them.
    """

    def fail(message: str) -> None:
        raise SystemExit(f"arvotyypit: {message}")

    def known(codelist: str, value: str) -> bool:
        return value in codelists.get(codelist, {}).get("codes", {})

    def check_type(where: str, data_type: Any) -> str:
        if data_type not in data_types:
            fail(f"{where}: arvotyyppi {data_type!r} ei ole Ryhdin dataType-arvo")
        return str(data_type)

    arho_infos: dict[str, dict[str, Any]] = {}
    for item in info_config.get("additional_information") or []:
        code = str(item.get("code"))
        where = f"{ARHO_INFO_SOURCE}: {code}"
        if not known(ADDITIONAL_INFO_TYPE, code):
            fail(f"{where}: lisätiedon lajia ei ole koodistossa {ADDITIONAL_INFO_TYPE}")
        if code in arho_infos:
            fail(f"{where}: toistuu")
        spec = {"arvotyyppi": check_type(where, item.get("data_type")), "mittayksikko": item.get("unit")}
        if spec["arvotyyppi"] == "Code":
            if not item.get("code_list"):
                fail(f"{where}: koodiarvolle tarvitaan code_list")
            spec["koodisto"] = codelist_name(str(item["code_list"]))
        arho_infos[code] = spec

    infos: dict[str, dict[str, Any]] = {}
    for code in sorted(set(arho_infos) | set(additions)):
        where = f"{RULES_FILE}: lisatietojen_arvot.{code}"
        own = additions.get(code) or {}
        if not known(ADDITIONAL_INFO_TYPE, code):
            fail(f"{where}: lisätiedon lajia ei ole koodistossa {ADDITIONAL_INFO_TYPE}")
        if set(own) - VALUE_ADDITION_KEYS:
            fail(f"{where}: tuntemattomat kentät {', '.join(sorted(set(own) - VALUE_ADDITION_KEYS))}")
        arho = arho_infos.get(code)
        spec = dict(arho or {})
        overrides = {key: own[key] for key in VALUE_TYPE_KEYS if key in own}
        if arho is None:
            if "arvotyyppi" not in own:
                fail(f"{where}: Arhon asetuksissa ei ole lajia, joten arvotyyppi tarvitaan")
            spec, source = {"mittayksikko": None, **overrides}, "avustaja"
        else:
            same = [key for key, value in overrides.items() if arho.get(key) == value]
            if same:
                fail(f"{where}: {', '.join(same)} on sama kuin Arhon asetuksissa; poista täydennys")
            if overrides and not own.get("peruste"):
                fail(f"{where}: poikkeama Arhon asetuksista ({', '.join(overrides)}) tarvitsee perusteen")
            spec.update(overrides)
            source = "avustaja (poikkeaa Arhosta)" if overrides else "arho"
        data_type = check_type(where, spec.get("arvotyyppi"))
        entry: dict[str, Any] = {"arvo": "koodi" if data_type == "Code" else "muu", "arvotyyppi": data_type}
        if data_type == "Code":
            if not spec.get("koodisto"):
                fail(f"{where}: koodiarvolle tarvitaan koodisto")
            entry["koodisto"] = spec["koodisto"]
        else:
            entry["mittayksikko"] = spec.get("mittayksikko")
        if "valinnainen" in own:
            if not isinstance(own["valinnainen"], bool):
                fail(f"{where}: valinnainen on true tai false")
            if own["valinnainen"]:
                entry["valinnainen"] = True
        if own.get("kuvaus"):
            entry["kuvaus"] = str(own["kuvaus"])
        elif data_type != "Code":
            fail(f"{where}: arvon kuvaus (kuvaus) puuttuu")
        entry["lahde"] = source
        if own.get("peruste"):
            entry["peruste"] = " ".join(str(own["peruste"]).split())
        infos[code] = entry

    regulations: dict[str, dict[str, Any]] = {}
    for item in regulation_config.get("plan_regulations") or []:
        code = str(item.get("regulation_code"))
        where = f"{ARHO_REGULATION_SOURCE}: {code}"
        if not known(REGULATION_TYPE, code):
            fail(f"{where}: kaavamääräyslajia ei ole koodistossa {REGULATION_TYPE}")
        if item.get("category_only"):
            continue
        if code in regulations:
            fail(f"{where}: toistuu")
        regulations[code] = {
            "arvotyyppi": check_type(where, item.get("value_type")),
            "mittayksikko": item.get("unit"),
        }

    for entry in vocabulary.get("suureet") or []:
        code = entry.get("kaavamaarayslaji")
        where = f"{VOCABULARY_FILE}: suureet, yksikkö {entry.get('yksikko')!r} ({code})"
        arho = regulations.get(code)
        if arho is None:
            fail(f"{where}: kaavamääräyslajin arvotyyppiä ei ole Arhon asetuksissa")
        for key in ("arvotyyppi", "mittayksikko"):
            if entry.get(key) != arho[key]:
                fail(
                    f"{where}: {key} {entry.get(key)!r}, Arhon asetuksissa {arho[key]!r} "
                    f"({ARHO_REGULATION_SOURCE})"
                )
    return {"lisatiedot": infos, "kaavamaaraykset": dict(sorted(regulations.items()))}


def is_proper_noun(word: str) -> bool:
    """A capitalized YSO term names one place (*Riihimäen rautatienpuisto*): as a search term it
    would only bring wrong codes (ADR-0033). An abbreviation (*BMX-pyöräily*) is not one."""
    return word[:1].isupper() and not word[1:2].isupper()


def build_search_terms(
    vocabulary: dict[str, Any], links: dict[str, dict[str, Any] | None], codelists: dict[str, Any]
) -> dict[str, Any]:
    """``rules/hakusanat.yaml`` (T-28 H1): code value → search terms with their source.

    Sources in this order: the own search vocabulary (``hakusanat`` in sanasto_v1.yaml), then
    the link files of the terminologies (``TERM_LINK_SOURCES``). A link file counts only when
    the user has checked it (``tarkistettu`` is a date); an unchecked one is listed with
    ``kaytossa: false``. Proper nouns of YSO are left out (``is_proper_noun``). A term equal to the code's own name and a repeated term are left out.
    Annex 4 titles and letter codes are not copied: the search reads annex 4 as such.
    """
    codes = codelists[REGULATION_TYPE]["codes"]

    def fail(message: str) -> None:
        raise SystemExit(f"hakusanat: {message}")

    terms: dict[str, list[dict[str, Any]]] = {}
    seen: dict[str, set[str]] = {}

    def add(value: str, word: Any, source: str, concept: str | None = None) -> None:
        if value not in codes:
            fail(f"{source}: kaavamääräyslaji {value!r} ei ole koodistossa {REGULATION_TYPE}")
        if not isinstance(word, str) or not word.strip():
            fail(f"{source}: {value}: tyhjä hakusana")
        key = " ".join(word.casefold().split())
        name = " ".join((codes[value]["name"].get("fi") or "").casefold().split())
        if key == name or key in seen.setdefault(value, set()):
            return
        seen[value].add(key)
        entry: dict[str, Any] = {"sana": " ".join(word.split()), "lahde": source}
        if concept:
            entry["kasite"] = concept
        terms.setdefault(value, []).append(entry)

    own = vocabulary.get("hakusanat") or {}
    if not isinstance(own, dict):
        fail("sanasto_v1.yaml: hakusanat on sanakirja sana → [kaavamääräyslajit]")
    for word, values in own.items():
        if not isinstance(values, list) or not values:
            fail(f"sanasto_v1.yaml: hakusanan {word!r} arvo on lista kaavamääräyslajeja")
        for value in values:
            add(value, str(word), OWN_TERMS)

    sources: dict[str, Any] = {
        OWN_TERMS: {"nimi": "hakusanasto", "tiedosto": f"knowledge/{VOCABULARY_FILE} (hakusanat)"}
    }
    for source, data in links.items():
        path = TERM_LINK_SOURCES[source]
        if data is None:
            continue
        info = data.get("sanasto") or {}
        if not info.get("nimi"):
            fail(f"{path}: sanasto.nimi puuttuu")
        checked = data.get("tarkistettu")
        sources[source] = {
            **{k: info[k] for k in ("nimi", "uri", "muokattu", "haettu", "lisenssi") if info.get(k)},
            "tiedosto": path,
            "tarkistettu": str(checked) if checked else None,
            "kaytossa": bool(checked),
        }
        if not checked:
            continue
        for value, link in (data.get("koodit") or {}).items():
            for concept in (link or {}).get("kasitteet") or []:
                if not concept.get("kasite"):
                    fail(f"{path}: {value}: käsitteen URI puuttuu")
                words = [concept.get("termi"), *(concept.get("synonyymit") or [])]
                for word in [*words, *(concept.get("alakasitteet") or [])]:  # YSO: narrower terms
                    if word and not (source == "yso" and is_proper_noun(word)):
                        add(value, word, source, concept["kasite"])
    return {"lahteet": sources, "koodit": dict(sorted(terms.items()))}


def check_rule_codes(rules: dict[str, Any], codelists: dict[str, Any]) -> None:
    """Codes named in the rule data (``maaraaikaiset``, R-14 and R-22) exist in the code lists."""
    temporary = rules.get("maaraaikaiset") or {}
    info = temporary.get("lisatieto")
    if info not in codelists[ADDITIONAL_INFO_TYPE]["codes"]:
        raise SystemExit(f"knowledge/{RULES_FILE}: maaraaikaiset.lisatieto {info!r} ei ole koodistossa")
    for code in temporary.get("kaavamaarayslajit") or []:
        if code not in codelists[REGULATION_TYPE]["codes"]:
            raise SystemExit(
                f"knowledge/{RULES_FILE}: maaraaikaiset.kaavamaarayslajit {code!r} ei ole koodistossa"
            )
    for code in (rules.get("suureen_lisatiedot") or {}).get("lisaksi") or []:
        if code not in codelists[ADDITIONAL_INFO_TYPE]["codes"]:
            raise SystemExit(
                f"knowledge/{RULES_FILE}: suureen_lisatiedot.lisaksi {code!r} ei ole koodistossa"
            )
    underground = (rules.get("arho") or {}).get("maanalaisuus_oletus")
    if underground is not None and underground not in (codelists.get("RY_MaanalaisuudenLaji") or {}).get(
        "codes", {}
    ):
        raise SystemExit(
            f"knowledge/{RULES_FILE}: arho.maanalaisuus_oletus {underground!r} ei ole koodistossa "
            "RY_MaanalaisuudenLaji"
        )


def check_conflicts(data: dict[str, Any], rules: dict[str, Any], codelists: dict[str, Any]) -> None:
    """Known Ryhti–code list conflicts (ADR-0024): every rule case with the severity 'ristiriita'
    has exactly one entry and every entry names such a case; Ryhti's result, test dates and the
    code list URI are given, and the URI is in the knowledge base."""
    where = f"knowledge/{CONFLICTS_FILE}"
    entries = data.get("ristiriidat") or []
    cases = {
        (rule["tunnus"], case)
        for rule in rules.get("saannot", [])
        for case, severity in (rule.get("tapaukset") or {}).items()
        if severity == CONFLICT
    }
    seen: dict[tuple[str, str], str] = {}
    ids = set()
    problems = []
    for entry in entries:
        tunnus = entry.get("tunnus")
        missing = sorted(CONFLICT_KEYS - set(entry))
        if missing:
            problems.append(f"{tunnus}: kentät puuttuvat: {', '.join(missing)}")
            continue
        if tunnus in ids:
            problems.append(f"{tunnus}: tunnus toistuu")
        ids.add(tunnus)
        key = (entry["saanto"], entry["tapaus"])
        if key not in cases:
            problems.append(f"{tunnus}: säännön {key[0]} alatapauksen {key[1]} vakavuus ei ole '{CONFLICT}'")
        if key in seen:
            problems.append(f"{tunnus}: sama alatapaus kuin {seen[key]}")
        seen[key] = tunnus
        ryhti = entry["ryhti"] or {}
        if ryhti.get("tulos") not in ("hyvaksyy", "hylkaa"):
            problems.append(f"{tunnus}: ryhti.tulos on hyvaksyy tai hylkaa")
        tests = ryhti.get("testit") or []
        if not tests or not all(t.get("paiva") and t.get("tulos") for t in tests):
            problems.append(f"{tunnus}: ryhti.testit (paiva, tapaus, tulos) puuttuvat")
        uri = str((entry["koodisto"] or {}).get("uri") or "")
        match = URI_RE.match(uri)
        if match:
            codelist, code = match.groups()
            if codelist not in codelists or code not in codelists[codelist]["codes"]:
                problems.append(f"{tunnus}: koodia {uri} ei ole tietopohjassa")
        elif uri.removeprefix(URI_PREFIX) not in codelists:
            problems.append(f"{tunnus}: koodiston URI {uri!r} ei ole tietopohjassa")
        if not str(entry.get("viesti") or "").strip():
            problems.append(f"{tunnus}: viesti puuttuu")
    for key in sorted(cases - set(seen)):
        problems.append(f"säännön {key[0]} alatapaukselle {key[1]} ('{CONFLICT}') ei ole merkintää")
    if problems:
        raise SystemExit(f"{where}:\n  " + "\n  ".join(problems))


def check_approved(data: dict[str, Any], codelists: dict[str, Any]) -> None:
    """Approved conversions (ADR-0023): approver and date, codes in the code lists, no duplicates."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from kaavamaaraysavustaja.core import approved

    def has_code(codelist: str, value: str) -> bool | None:
        return None if codelist not in codelists else value in codelists[codelist]["codes"]

    entries = data.get("ryhmat") or []
    problems = approved.duplicates(entries)
    for entry in entries:
        problems += approved.problems(entry, has_code, approved=True)
    if problems:
        raise SystemExit(f"knowledge/{APPROVED_FILE}:\n  " + "\n  ".join(problems))


# --------------------------------------------------------------------------------------
# g) Hand-maintained files


def check_hand_maintained(relative: str, data: Any) -> None:
    """Stop the build if a hand-maintained file is malformed (contents are tested in tests/)."""

    def fail(message: str) -> None:
        raise SystemExit(f"knowledge/{relative}: {message}")

    if relative.endswith(".md"):
        if not isinstance(data, str) or not data.strip():
            fail("tyhjä kehotetiedosto")
        if relative.endswith("konteksti.md"):
            missing = [p for p in PROMPT_PLACEHOLDERS if p not in data]
            if missing:
                fail(f"paikkamerkit puuttuvat: {', '.join(missing)}")
        return
    if not isinstance(data, dict) or "versio" not in data:
        fail("YAML-sanakirja, jossa on 'versio'")
    if relative == RULES_FILE:
        ids = [rule.get("tunnus") for rule in data.get("saannot", [])]
        if len(ids) != len(set(ids)) or not ids:
            fail("sääntöjen tunnisteet puuttuvat tai toistuvat")
        for rule in data["saannot"]:
            if rule.get("vakavuus") not in SEVERITIES or not rule.get("tarkistus"):
                fail(f"{rule.get('tunnus')}: vakavuus tai tarkistus puuttuu")
            for case, severity in (rule.get("tapaukset") or {}).items():
                if severity not in SEVERITIES:
                    fail(f"{rule.get('tunnus')}: alatapauksen {case} vakavuus {severity!r}")
        plan_ids = [rule.get("tunnus") for rule in data.get("kaavan_saannot") or []]
        if len(plan_ids) != len(set(plan_ids)) or set(plan_ids) & set(ids) or None in plan_ids:
            fail("kaavan_saannot: tunnisteet puuttuvat tai toistuvat")
        template_ids = [rule.get("tunnus") for rule in data.get("pohjien_saannot") or []]
        if (
            len(template_ids) != len(set(template_ids))
            or set(template_ids) & (set(ids) | set(plan_ids))
            or None in template_ids
        ):
            fail("pohjien_saannot: tunnisteet puuttuvat tai toistuvat")
        for rule in [*(data.get("kaavan_saannot") or []), *(data.get("pohjien_saannot") or [])]:
            if rule.get("vakavuus") not in (*SEVERITIES, ARHO_NOTE) or not rule.get("tarkistus"):
                fail(f"{rule.get('tunnus')}: vakavuus tai tarkistus puuttuu")
        geometry_ids = [rule.get("tunnus") for rule in data.get("geometrian_saannot") or []]
        if (
            len(geometry_ids) != len(set(geometry_ids))
            or set(geometry_ids) & (set(ids) | set(plan_ids) | set(template_ids))
            or None in geometry_ids
        ):
            fail("geometrian_saannot: tunnisteet puuttuvat tai toistuvat")
        for rule in data.get("geometrian_saannot") or []:
            if rule.get("vakavuus") not in SEVERITIES or rule.get("tarkistus") not in GEOMETRY_CHECKS:
                fail(f"{rule.get('tunnus')}: vakavuus tai tarkistus ({', '.join(GEOMETRY_CHECKS)}) puuttuu")
            if not rule.get("ryhti"):
                fail(f"{rule.get('tunnus')}: Ryhdin säännöt (ryhti) ovat pakollisia (ADR-0024)")
        plan = data.get("kaava")
        if plan is not None and (
            not isinstance(plan, dict)
            or not isinstance(plan.get("sallitut_srid"), list)
            or not isinstance(plan.get("oletukset"), dict)
            or plan.get("viennin_oletus_srid") not in plan.get("viennin_srid", [])
        ):
            fail("kaava: sallitut_srid, viennin_srid, viennin_oletus_srid (listassa) ja oletukset")
        roles = (plan or {}).get("tasoroolit")
        if roles is not None and (
            not isinstance(roles, dict)
            or set(roles) != {"kaavarajaus", "aluevaraukset", "taydentavat", "viivat", "pisteet"}
            or not all(
                isinstance(v, list) and v and all(isinstance(w, str) and w for w in v) for v in roles.values()
            )
        ):
            fail(
                "kaava.tasoroolit: kaavarajaus, aluevaraukset, taydentavat, viivat ja pisteet (hakusanojen listat)"
            )
        arho = data.get("arho")
        if arho is not None and (
            not isinstance(arho, dict)
            or set(arho.get("kohdetasot") or {}) != {"aluevaraus", "osa-alue", "viiva", "piste"}
            or not isinstance(arho.get("maanalaisuus_oletus"), str)
        ):
            fail("arho: kohdetasot (aluevaraus, osa-alue, viiva, piste) ja maanalaisuus_oletus (koodiarvo)")
        for extra in data.get("ryhti_lisasaannot") or []:
            if not extra.get("tunnus") or not extra.get("viesti") or not extra.get("lahde"):
                fail("ryhti_lisasaannot: tunnus, viesti ja lahde ovat pakollisia")
        quantity = data.get("suureen_lisatiedot")
        if quantity is not None and (not isinstance(quantity, dict) or not quantity.get("maarityshierarkia")):
            fail("suureen_lisatiedot: maarityshierarkia (ja valinnainen lista lisaksi)")
        for info, value in (data.get("lisatietojen_arvot") or {}).items():
            if not isinstance(value, dict):  # contents are checked against Arho in build_value_types
                fail(f"lisatietojen_arvot.{info}: sanakirja (kuvaus, valinnainen, peruste …)")
        temporary = data.get("maaraaikaiset")
        if (
            not isinstance(temporary, dict)
            or not temporary.get("lisatieto")
            or not isinstance(temporary.get("kaavamaarayslajit"), list)
            or not temporary["kaavamaarayslajit"]
        ):
            fail("maaraaikaiset: lisatieto ja kaavamaarayslajit (lista) ovat pakollisia")
    elif relative == POLICY_FILE:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from kaavamaaraysavustaja.core.policy import PolicyLibrary

        PolicyLibrary.from_dict(data)
    elif relative == APPROVED_FILE and not isinstance(data.get("ryhmat"), list):
        fail("'ryhmat' on lista")
    elif relative == CONFLICTS_FILE and not isinstance(data.get("ristiriidat"), list):
        fail("'ristiriidat' on lista")
    elif relative == GEOMETRY_FILE:
        tolerance = data.get("toleranssi_m")
        if not isinstance(tolerance, (int, float)) or tolerance <= 0:
            fail("toleranssi_m on positiivinen luku (metreinä)")
        factor = data.get("leveyskerroin")
        if not isinstance(factor, (int, float)) or not 0 < factor <= 1:
            fail("leveyskerroin on luku väliltä (0, 1]")
        if not isinstance(data.get("saannot"), dict) or not data["saannot"]:
            fail("'saannot' on sanakirja Ryhdin sääntö → tiedot")
        for rule, item in data["saannot"].items():
            if not rule.startswith("quality/") or not isinstance(item, dict) or not item.get("tarkistaa"):
                fail(f"{rule}: Ryhdin sääntötunniste (quality/…) ja 'tarkistaa' ovat pakollisia")
            if item.get("kohdistus") not in ("kohde", "ei"):
                fail(f"{rule}: kohdistus on kohde tai ei")
            for key in ("kaavalajit", "ei_sovelleta", "ei_testattu"):
                if not all(isinstance(v, str) for v in item.get(key) or []):
                    fail(f"{rule}: {key} on lista koodiarvoja merkkijonoina")
        tests = data.get("testit")
        if not isinstance(tests, list) or not tests:
            fail("'testit' (paiva, kaavalaji, tapaus, tulos) puuttuvat")
        for test in tests:
            if not {"paiva", "kaavalaji", "tapaus", "tulos"} <= set(test):
                fail(f"testi {test}: paiva, kaavalaji, tapaus ja tulos ovat pakollisia")
    elif relative.endswith("kysymystyypit.yaml"):
        types = [k.get("tyyppi") for k in data.get("kysymystyypit", [])]
        if types != [f"K{n}" for n in range(1, 16)]:
            fail("kysymystyypit K1–K15 järjestyksessä")
        for item in data["kysymystyypit"]:
            if not item.get("kuvaus") or not isinstance(item.get("mallin_ratkaistavissa"), bool):
                fail(f"{item['tyyppi']}: kuvaus tai mallin_ratkaistavissa puuttuu")
    elif relative.endswith("esimerkit.yaml"):
        for item in data.get("esimerkit", []):
            if not {"tunnus", "yksikko", "tulos"} <= set(item):
                fail(f"{item.get('tunnus')}: tunnus, yksikko ja tulos ovat pakollisia")
    elif relative == PRICING_FILE:
        for model, price in (data.get("mallit") or {}).items():
            if not all(isinstance(price.get(k), (int, float)) for k in ("syote", "tuloste")):
                fail(f"{model}: syote- ja tulostehinta puuttuu")


def check_geometry_rules(rules: dict[str, Any], geometry: dict[str, Any], messages: bytes) -> None:
    """The Ryhti rules of the geometry rules and of ryhti/geometria.yaml are known rule ids."""
    import csv
    import io

    def key(rule_id: str) -> str:
        return "".join(rule_id.split()).lower()

    known = {key(row["Sääntö_ID_en"]) for row in csv.DictReader(io.StringIO(messages.decode("utf-8")))}
    known |= {key(extra["tunnus"]) for extra in rules.get("ryhti_lisasaannot") or []}
    used = [r for rule in rules.get("geometrian_saannot") or [] for r in rule.get("ryhti") or []]
    used += list(geometry.get("saannot") or {})
    topics = rules.get("syken_havaintojen_aiheet") or {}
    if set(topics) != {"kaavamaaraykset", "geometria", "kaavan_tiedot"}:
        raise SystemExit("syken_havaintojen_aiheet: kaavamaaraykset, geometria ja kaavan_tiedot")
    topical = [key(r) for ids in topics.values() for r in ids]
    if len(set(topical)) != len(topical):
        raise SystemExit("syken_havaintojen_aiheet: sama sääntö kahdesti")
    used += [r for ids in topics.values() for r in ids]
    unknown = sorted({r for r in used if key(r) not in known})
    if unknown:
        raise SystemExit(f"Tuntemattomat Ryhdin säännöt (geometria, aiheet): {', '.join(unknown)}")


# --------------------------------------------------------------------------------------
# Build


@dataclass
class BuildResult:
    files: dict[str, bytes]  # path relative to the repository root -> content
    findings: list[Finding]
    row_counts: dict[str, int]


def build(root: Path = ROOT) -> BuildResult:
    files: dict[str, bytes] = {}
    sources: dict[str, str] = {}
    knowledge = "knowledge/"

    # a) code lists
    index: dict[str, Any] = {"format_version": 1, "tietopohja": KNOWLEDGE_VERSION, "codelists": {}}
    codelist_manifest = {}
    # by the name as a string: Path sorts case-insensitively on Windows, so the order (and the
    # index checksum) would differ from CI on Linux
    for path in sorted(root.glob(CODELIST_SOURCES), key=lambda p: p.name):
        data = source_bytes(path)
        sources[rel(root, path)] = sha256_bytes(data)
        raw = json.loads(data)
        name = raw["codeValue"]
        target = f"codelists/{name}/{codelist_version(raw)}.json"
        files[knowledge + target] = data
        index["codelists"][name] = build_codelist(raw, target)
        codelist_manifest[name] = {"versio": codelist_version(raw), "tiedosto": target, "uri": raw["uri"]}
    files[knowledge + INDEX_FILE] = json_bytes(index)

    # d) OpenAPI -> JSON Schema (also used to recognise code lists not in the knowledge base)
    openapi_path = root / OPENAPI_SOURCE
    openapi_data = source_bytes(openapi_path)
    sources[OPENAPI_SOURCE] = sha256_bytes(openapi_data)
    openapi = json.loads(openapi_data)
    files[knowledge + SCHEMA_FILE] = json_bytes(
        build_schema(openapi, OPENAPI_SOURCE, sources[OPENAPI_SOURCE])
    )

    # b, c) annex 4 + quality report
    corrections_path = root / knowledge / CORRECTIONS_FILE
    corrections_data = source_bytes(corrections_path)
    corrections = yaml.safe_load(corrections_data)["korjaukset"]
    files[knowledge + CORRECTIONS_FILE] = corrections_data
    annex_path = single(root, ANNEX_SOURCE)
    annex_source = rel(root, annex_path)
    sources[annex_source] = sha256_bytes(source_bytes(annex_path))
    checker = CodeChecker(index["codelists"], openapi_code_uris(openapi))
    annex, findings, row_counts = read_annex(annex_path, checker, corrections)
    annex_doc = {
        "tietopohja": KNOWLEDGE_VERSION,
        "katja": {"asetus": "311/2024", "muutokset": ["393/2025"], "liite": 4},
        "lahde": {"tiedosto": annex_source, "sha256": sources[annex_source]},
        "korjaukset": CORRECTIONS_FILE,
        "laaturaportti": QUALITY_REPORT,
        "kaavalajit": annex,
    }
    header = (
        "# Katja-asetuksen liitteen 4 vakiomääräysluettelo (generoitu, älä muokkaa käsin).\n"
        "# Rakentaja: tools/build_knowledge.py; korjaukset: knowledge/katja/annex4_corrections.yaml\n"
        "# Koodit ovat koodiarvoja (codeValue); muun koodiston arvo on muodossa {koodisto, koodi}.\n"
    )
    files[knowledge + ANNEX4_FILE] = yaml_bytes(annex_doc, header)
    files[QUALITY_REPORT] = quality_report(findings, row_counts, annex_source, sources[annex_source]).encode(
        "utf-8"
    )

    # g) hand-maintained rules, vocabulary, policies and approved conversions
    hand: dict[str, Any] = {}
    for relative in HAND_MAINTAINED:
        data = source_bytes(root / knowledge / relative)
        parsed = data.decode("utf-8") if relative.endswith(".md") else yaml.safe_load(data)
        check_hand_maintained(relative, parsed)
        hand[relative] = parsed
        files[knowledge + relative] = data
    check_rule_codes(hand[RULES_FILE], index["codelists"])
    check_approved(hand[APPROVED_FILE], index["codelists"])
    check_conflicts(hand[CONFLICTS_FILE], hand[RULES_FILE], index["codelists"])

    # e) validation messages (copied as such from Arho)
    messages = source_bytes(root / MESSAGES_SOURCE)
    sources[MESSAGES_SOURCE] = sha256_bytes(messages)
    check_geometry_rules(hand[RULES_FILE], hand[GEOMETRY_FILE], messages)
    files[knowledge + MESSAGES_FILE] = messages

    # h) value types and units: Arho's configuration + the assistant's additions (ADR-0021)
    configs = {}
    for source in (ARHO_INFO_SOURCE, ARHO_REGULATION_SOURCE):
        data = source_bytes(root / source)
        sources[source] = sha256_bytes(data)
        configs[source] = yaml.safe_load(data)
    value_types = build_value_types(
        configs[ARHO_INFO_SOURCE],
        configs[ARHO_REGULATION_SOURCE],
        hand[RULES_FILE].get("lisatietojen_arvot") or {},
        hand[VOCABULARY_FILE],
        index["codelists"],
        ryhti_data_types(openapi),
    )
    value_doc = {
        "tietopohja": KNOWLEDGE_VERSION,
        "lahteet": {
            "arho": {
                **{k: v for k, v in ARHO_CONFIG_ORIGIN.items() if k != "polut"},
                "tiedostot": {
                    source: {"polku": path, "sha256": sources[source]}
                    for source, path in ARHO_CONFIG_ORIGIN["polut"].items()
                },
            },
            "taydennykset": f"{RULES_FILE} (lisatietojen_arvot)",
        },
        **value_types,
    }
    value_header = (
        "# Lisätietojen ja kaavamääräysten arvotyypit ja yksiköt (generoitu, älä muokkaa käsin).\n"
        "# Rakentaja: tools/build_knowledge.py (ADR-0021). Lähteet: Arhon asetukset\n"
        "# lahtoaineistot/arho/additional_information.yaml ja kaavamaaraykset.yaml sekä avustajan\n"
        "# täydennykset knowledge/rules/rules_v1.yaml (lisatietojen_arvot).\n"
        "# lisatiedot: arvo koodi | muu; arvotyyppi = Ryhdin dataType; mittayksikko = unitOfMeasure;\n"
        "#   valinnainen = arvo saa puuttua (R-21 huomio); lahde = arho | avustaja.\n"
        "# kaavamaaraykset: kaavamääräyslajin arvotyyppi ja yksikkö (otsikkotason koodit pois).\n"
    )
    files[knowledge + VALUE_TYPES_FILE] = yaml_bytes(value_doc, value_header)

    # i) search terms of regulation types (T-28 H1)
    links: dict[str, dict[str, Any] | None] = {}
    for source, path in TERM_LINK_SOURCES.items():
        link_path = root / path
        if link_path.exists():
            data = source_bytes(link_path)
            sources[path] = sha256_bytes(data)
            links[source] = yaml.safe_load(data)
        else:
            links[source] = None
    search_doc = {
        "tietopohja": KNOWLEDGE_VERSION,
        **build_search_terms(hand[VOCABULARY_FILE], links, index["codelists"]),
    }
    search_header = (
        "# Kaavamääräyslajien hakusanat (generoitu, älä muokkaa käsin; T-28 H1).\n"
        "# Rakentaja: tools/build_knowledge.py. Lähteet: oma hakusanasto (rules/sanasto_v1.yaml,\n"
        "# hakusanat) ja käyttäjän tarkistamat kytkennät sanastoihin (lahtoaineistot/sanastot/,\n"
        "# lahtoaineistot/yso/). Liitteen 4 otsikot ja kirjaintunnukset haku lukee liitteestä.\n"
        "# koodit: kaavamääräyslaji → [{sana, lahde, kasite}]; lahde = lahteet-avain.\n"
    )
    files[knowledge + SEARCH_TERMS_FILE] = yaml_bytes(search_doc, search_header)

    # f) manifest
    manifest = {
        "tietopohja": KNOWLEDGE_VERSION,
        "voimassa_alkaen": VALID_FROM,
        "rakentaja": "tools/build_knowledge.py",
        "katja": {
            "asetus": "311/2024",
            "muutokset": ["393/2025"],
            "liite4": ANNEX4_FILE,
            "korjaukset": CORRECTIONS_FILE,
            "laaturaportti": QUALITY_REPORT,
        },
        "koodistot": codelist_manifest,
        "koodistoindeksi": INDEX_FILE,
        "ryhti": {
            "julkaisu": RYHTI_RELEASE,
            "skeema": SCHEMA_FILE,
            "validointiviestit": MESSAGES_FILE,
            "validointiviestien_lahde": MESSAGES_ORIGIN,
        },
        "saannot": RULES_FILE,
        "arvotyypit": VALUE_TYPES_FILE,
        "sanasto": VOCABULARY_FILE,
        "hakusanat": SEARCH_TERMS_FILE,
        "kehotteet": {"hakemisto": PROMPTS_DIR, "kehote": f"{PROMPTS_DIR}/kehote.yaml"},
        "hinnasto": PRICING_FILE,
        "linjaukset": POLICY_FILE,
        "hyvaksytyt": APPROVED_FILE,
        "ristiriidat": CONFLICTS_FILE,
        "geometria": GEOMETRY_FILE,
        "lahteet": dict(sorted(sources.items())),
        "tiedostot": {
            path.removeprefix(knowledge): sha256_bytes(content)
            for path, content in sorted(files.items())
            if path.startswith(knowledge)
        },
    }
    manifest_header = (
        "# Tietopohjan manifesti (generoitu: python tools/build_knowledge.py).\n"
        "# 'tiedostot' = knowledge/-kansion tiedostot tarkistussummineen (eheystarkistus),\n"
        "# 'lahteet' = lähdeaineistot, joista tietopohja on rakennettu.\n"
        "# saannot, sanasto, linjaukset, hyvaksytyt, ristiriidat, geometria, kehotteet ja hinnasto\n"
        "# ovat käsin ylläpidettäviä. Vaatimukset: Ryhti, koodistot ja kaavatietomalli (ADR-0024); 'katja' =\n"
        "# vakiomääräysluettelo (liite 4) ehdotusten lähteenä.\n"
    )
    files[knowledge + "manifest.yaml"] = yaml_bytes(manifest, manifest_header)
    return BuildResult(files, findings, row_counts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="vertaa säilön tiedostoja uuteen rakennukseen")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    result = build(args.root)
    if args.check:
        stale = [
            p
            for p, c in result.files.items()
            if not (args.root / p).exists() or (args.root / p).read_bytes() != c
        ]
        if stale:
            print("Tietopohja ei ole ajan tasalla, aja python tools/build_knowledge.py:", *stale, sep="\n  ")
            return 1
        print(f"Tietopohja {KNOWLEDGE_VERSION} on ajan tasalla ({len(result.files)} tiedostoa).")
        return 0
    for path, content in result.files.items():
        target = args.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_bytes() != content:
            target.write_bytes(content)
            print("kirjoitettu", path)
    counted = Counter(f.sheet for f in result.findings if f.category in COUNTED)
    print(f"Tietopohja {KNOWLEDGE_VERSION}: ristiriitaiset koodiarvot {dict(counted)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
