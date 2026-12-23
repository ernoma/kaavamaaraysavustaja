"""The conversion workflow behind the QGIS dock, without QGIS (ADR-0017).

The dock (``plugin/dock.py``) only collects the input, runs these functions in a ``QgsTask``
and shows the results; everything that can be tested without QGIS is here, in the same shape
as the command line (``kma convert``):

* :func:`rule_based` – input (one regulation or a pasted legend) → rule-based project;
  :func:`legend_maps` – the maps of a pasted legend for the map choice
* :func:`policy_options` / :func:`policy_overrides` / :func:`set_policy` – policy choices
* :func:`llm_plan` / :func:`request_preview` – cost estimate and the content to be sent
* :func:`run_llm` – hybrid step with budget, reuse of earlier answers and cancellation
* :func:`decision_for` / :func:`add_decision` / :func:`remove_decision` – the user's answer
  to a question (decision log)
* the *Muokkaa* tab (editing a group like Arho's form, the user's version, ADR-0022) is in
  :mod:`core.editor`; :func:`llm_plan` and :func:`run_llm` with ``only`` send one group
  (*Pyydä kielimallin ehdotus*)
* :func:`export` – project, report, Ryhti JSON and optionally the Arho library and the proposal
  for the approved conversions (ADR-0023); existing files are kept unless overwriting is chosen;
  :func:`suggested_stem` – the file name
* :func:`unit_status` / :func:`detail_html` / :func:`question_view` / :func:`ryhti_view` – what
  the dock shows, in plain language (:func:`plain_text`, feedback round 1, P1-01)
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core import html_text, main_use, verbal_question
from kaavamaaraysavustaja.core import versions as versions_log
from kaavamaaraysavustaja.core.convert import convert_units, lowercase_use
from kaavamaaraysavustaja.core.editor import (  # noqa: F401 – also the K5 card of the dock
    INPUT_TEXT,
    CodeChoice,
    InfoChoice,
    code_choices,
    info_choices,
    saved_type,
    value_choices,
)
from kaavamaaraysavustaja.core.ingest import parse, select_map, single_unit
from kaavamaaraysavustaja.core.llm.providers import DEFAULT_MODELS, SDK, sdk_available
from kaavamaaraysavustaja.core.model import (
    ConversionProject,
    Decision,
    GroupProposal,
    InterpretationQuestion,
    RuleResult,
    SourceDocument,
    SourceUnit,
    StructureEdit,
    UserVersion,
)
from kaavamaaraysavustaja.core.policy import IMPLEMENTED, PolicyLibrary
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

STATUS_ICONS = {
    "valmis": "✔",
    "kysymys": "?",
    "varoitus": "⚠",
    "virhe": "✖",
    "ei_maarays": "–",
    "kasittelyssa": "⏳",
}
STATUS_TEXT = {
    "valmis": "valmis (ei avoimia kysymyksiä, virheitä eikä varoituksia)",
    "kysymys": "avoin tulkintakysymys",
    "varoitus": "sääntövaroitus",
    "virhe": "sääntövirhe",
    "ei_maarays": "ei kaavamääräys (vahvistettava)",
    "kasittelyssa": "käsittelyssä",
}
# Export format -> file name ending; the order is the order of writing (project first).
EXPORT_SUFFIXES = {
    "projekti": ".kma.json",
    "markdown": "_raportti.md",
    "html": "_raportti.html",
    "ryhti": ".ryhti.json",
    "arho": ".arho.yaml",
    # the user's versions as a proposal for the approved conversions (vaihe C, ADR-0023)
    "hyvaksyttavat": "_hyvaksyttavat.yaml",
    # the plan object templates of an assembled plan (Arho, ADR-0026; ADR-0030 3.11)
    "pohjat": "_pohjat.yaml",
}
PLAN_ONLY_EXPORTS = ("pohjat",)  # written by ``plan.export_plan``, not by ``export``
EXPORTS = tuple(k for k in EXPORT_SUFFIXES if k not in PLAN_ONLY_EXPORTS)
USER = versions_log.USER  # the role stored as the author of a decision (ADR-0027)
# The conversion mode in the dock: *Määräyksen lähde* (ADR-0031 K-1); the values stay.
MODE_LABEL = "Määräyksen lähde"
MODE_TEXT = {"laadinta": "Uusi kaava", "vooka": "Voimassa oleva kaava"}
MODE_EFFECT = {
    "laadinta": (
        "Teksti säilyy kirjoittamasi mukaisena, mutta avustaja saa ehdottaa: yksi numeroarvo suureeksi, "
        "suositusmuotoiset kappaleet kaavasuosituksiksi (kysymys) ja vanhentuneen lakiviittauksen "
        "päivitys (kysymys)."
    ),
    "vooka": (
        "Teksti siirtyy merkki merkiltä lähteen mukaisena. Avustaja ei ehdota suureita eikä "
        "kaavasuosituksia, ja vanhentuneet lakiviittaukset jäävät tekstiin ennalleen kysymättä."
    ),
}
MODE_TIP = (
    "Voimassa oleva kaava: määräysteksti siirretään voimassa olevasta kaavasta sellaisenaan "
    "(voimassa olevan kaavan muunnos, VOOKA). Uusi kaava: laadit uutta määräystä, ja avustaja saa "
    "ehdottaa rakennetta. Kumpikaan ei muuta tekstiä itsestään."
)
# The type of the group in the dock (ADR-0031): value -> shown text.
GROUP_KIND_LABEL = "Määräystyyppi"
GROUP_KIND_TEXT = {"merkinta": "Kaavamääräys", "yleismaarays": "Yleismääräys"}
GROUP_KIND_TIP = (
    "Kaavamääräys: määräykset kootaan kaavamääräysryhmäksi, joka liitetään kaavakohteisiin. "
    "Yleismääräys: koskee koko kaava-aluetta eikä liity yksittäiseen kaavakohteeseen."
)
MONTHS = (
    "tammikuu",
    "helmikuu",
    "maaliskuu",
    "huhtikuu",
    "toukokuu",
    "kesäkuu",
    "heinäkuu",
    "elokuu",
    "syyskuu",
    "lokakuu",
    "marraskuu",
    "joulukuu",
)
# The pasted text format (P1-05): shown in the dock and tested to parse as one marking.
LEGEND_EXAMPLE = "c-1 TÄYDENTYVÄ KESKUSTA\nAluetta kehitetään täydennettävänä keskustatoimintojen alueena."
LEGEND_FORMAT = (
    "Kirjoita merkinnän otsikko omalle rivilleen ISOIN KIRJAIMIN ja kirjaintunnus otsikon alkuun "
    "(esim. ”c-1 TÄYDENTYVÄ KESKUSTA”) ja määräysteksti seuraaville riveille. Yhden määräyksen voi "
    "syöttää myös valinnalla ”Yksi määräys”, jolloin otsikko kirjoitetaan omaan kenttäänsä."
)


class InputError(ValueError):
    """The input text cannot be converted (empty, no units, unknown map …)."""


TEXT_FILE_HELP = (
    "Tekstitiedosto (.txt tai .md, merkistö UTF-8), jossa on yhden määräyksen teksti tai kooste. Koosteessa "
    "jokainen merkintä alkaa otsikolla ISOIN KIRJAIMIN omalla rivillään, ja tyhjä rivi erottaa kappaleet. "
    "Word- ja PDF-tiedostot eivät käy: kopioi niistä teksti. Esimerkki koosteesta:"
)


def read_text_file(path: Path | str) -> str:
    """The text of *Avaa tekstitiedosto…*; another file type or encoding is told plainly."""
    path = Path(path)
    try:
        data = path.read_bytes()
    except OSError as error:
        raise InputError(f"Tiedostoa {path.name} ei voi lukea: {error}") from error
    if path.suffix.lower() in (".doc", ".docx", ".odt", ".rtf", ".pdf") or data[:4] in (
        b"%PDF",
        b"PK\x03\x04",
    ):
        raise InputError(
            f"{path.name} ei ole tekstitiedosto. Kopioi teksti Word- tai PDF-tiedostosta ja liitä se kenttään."
        )
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:
        raise InputError(
            f"Tiedoston {path.name} merkistö ei ole UTF-8. Tallenna tiedosto UTF-8-muodossa (esim. Muistio: "
            "Tallenna nimellä → Koodaus UTF-8) tai liitä teksti kenttään."
        )
    return text.replace("\r\n", "\n")


# --------------------------------------------------------------------------------------
# Input and the rule-based conversion


@dataclass
class ConversionRequest:
    text: str
    heading: str | None = None
    letter_code: str | None = None
    kind: str = "merkinta"  # merkinta | yleismaarays (one regulation)
    legend: bool = False  # True = pasted text with one or more markings (ADR-0009 format)
    map: str | None = None  # legend: map title from legend_maps() (or its id / a part of it)
    mode: str = "vooka"
    plan_level: str = "yleiskaava"
    overrides: dict[str, str] = field(default_factory=dict)  # policy choices L-nn → option
    decisions: list[Decision] = field(default_factory=list)
    edits: list[StructureEdit] = field(default_factory=list)  # changes of a settings file (ADR-0019)
    versions: list[UserVersion] = field(default_factory=list)  # the user's versions (ADR-0022)
    name: str | None = None


def build_units(request: ConversionRequest) -> tuple[list[SourceUnit], list[str]]:
    """Units of the input and parser warnings."""
    if request.legend:
        result = parse(request.text)
        try:
            units = select_map(result, request.map or None)
        except ValueError as error:
            raise InputError(str(error)) from error
        if not units:
            skipped = f" Ohitetut rivit: {'; '.join(result.warnings[:3])}." if result.warnings else ""
            raise InputError(f"Tekstistä ei löytynyt merkintää eikä yleismääräystä. {LEGEND_FORMAT}{skipped}")
        return units, list(result.warnings)
    if not request.text.strip() and not (request.heading or "").strip():
        raise InputError("Kirjoita tai liitä määräyksen otsikko ja teksti.")
    unit = single_unit(request.heading, request.text, letter_code=request.letter_code, kind=request.kind)
    return [unit], []


def legend_maps(text: str) -> list[str]:
    """Map titles of a pasted text (``@kartta`` lines or ``KARTTA 1 - …`` headings), in order."""
    return list(parse(text).maps)


def map_hint(maps: list[str]) -> str:
    """Why the map choice is shown (P1-02): only when the pasted text has several maps."""
    if len(maps) < 2:
        return ""
    return (
        f"Tekstissä on {len(maps)} karttaa. Valitse muunnettava kartta tai muunna kaikki. Kartan nimi "
        "kirjataan muunnosraporttiin ja Arho-kirjaston kuvaukseen."
    )


def rule_based(kb: KnowledgeBase, request: ConversionRequest) -> ConversionProject:
    units, warnings = build_units(request)
    library = PolicyLibrary.load(kb.directory / kb.manifest["linjaukset"])
    choices = library.resolve(request.overrides)
    data = request.text.encode("utf-8")
    first = units[0]
    name = request.name or (
        request.heading.strip()
        if request.heading and request.heading.strip()
        else (first.map if request.legend and first.map else "Tekstimuunnos")
    )
    document = SourceDocument(
        id="s1",
        title="Tekstimuunnoksen syöte",
        sha256=hashlib.sha256(data).hexdigest(),
        date=datetime.now(UTC).date().isoformat(),
    )
    maps = list(dict.fromkeys(u.map for u in units if u.map))
    project = convert_units(
        kb,
        units,
        choices,
        plan_level=request.plan_level,
        mode=request.mode,
        name=name,
        source=document,
        map_title=maps[0] if request.legend and len(maps) == 1 else None,
        decisions=request.decisions,
        edits=request.edits,
        versions=request.versions,
    )
    if warnings:
        project.provenance[0].details["jasennyksen_varoitukset"] = warnings
    return project


def input_warnings(project: ConversionProject) -> list[str]:
    """Lines of the pasted text that the parser skipped (shown to the user, P1-05)."""
    if not project.provenance:
        return []
    return list(project.provenance[0].details.get("jasennyksen_varoitukset") or [])


def summary_text(project: ConversionProject) -> str:
    from kaavamaaraysavustaja.exporters.report import summary

    s = summary(project)
    units = s["yksikoita"]
    open_q = sum(s["avoimet"].values())
    edited = sum(1 for u in project.units if u.proposal is not None and u.proposal.status == "muokattu")
    conflicts = sum(s["ristiriidat"].values())
    return (
        f"{units} {'yksikkö' if units == 1 else 'yksikköä'}, hyväksyttävissä sellaisenaan "
        f"{s['automaatioehdokkaat']}, avoimia kysymyksiä {open_q}."
        + (f" Käyttäjän muokkaamia {edited}." if edited else "")
        + (f" Ryhdin ja koodiston ristiriitoja {conflicts} (eivät estä vientiä)." if conflicts else "")
    )


# --------------------------------------------------------------------------------------
# Policy choices (ADR-0008, P1-04)


@dataclass(frozen=True)
class PolicyOption:
    id: str
    title: str
    question: str
    options: dict[str, str]  # value -> description (only options the conversion implements)
    default: str
    locked: bool
    basis: str
    explanation: str = ""  # plain language: what the policy decides
    labels: dict[str, str] = field(default_factory=dict)  # value -> short plain name
    effects: dict[str, str] = field(default_factory=dict)  # value -> what choosing it does
    decision: dict[str, Any] | None = None  # locked: who decided and when
    visibility: str = "perus"  # the Asetukset window (ADR-0031): perus, lisa or piilo

    def label(self, value: str) -> str:
        return self.labels.get(value) or value.replace("_", " ")

    def effect(self, value: str) -> str:
        return self.effects.get(value) or self.options.get(value, "")

    @property
    def changeable(self) -> bool:
        return not self.locked and len(self.options) > 1

    @property
    def lock_reason(self) -> str:
        return lock_text(self.decision) if self.locked else ""


def policy_options(kb: KnowledgeBase) -> list[PolicyOption]:
    """Policy choices for the dock: defaults first, locked ones fixed (ADR-0008)."""
    library = PolicyLibrary.load(kb.directory / kb.manifest["linjaukset"])
    out = []
    for policy in library.policies.values():
        implemented = IMPLEMENTED.get(policy.id)
        options = {k: v for k, v in policy.options.items() if implemented is None or k in implemented}
        out.append(
            PolicyOption(
                policy.id,
                policy.title,
                policy.question,
                options,
                policy.default,
                policy.locked,
                policy.basis,
                explanation=policy.explanation,
                labels=dict(policy.labels),
                effects=dict(policy.effects),
                decision=policy.decision,
                visibility=policy.visibility,
            )
        )
    return out


def shown_policies(options: list[PolicyOption], level: str) -> list[PolicyOption]:
    """The policies of the Asetukset window at ``level`` (``perus`` or ``lisa``; ADR-0031).
    A hidden policy, or one with a single usable option that is not locked, is not shown."""
    return [o for o in options if o.visibility == level and (o.changeable or o.locked)]


def policy_defaults(options: list[PolicyOption], stored: dict[str, str] | None = None) -> dict[str, str]:
    """The default choice of each policy for new conversions in every panel (ADR-0031): the
    user's choice in the Asetukset window where it is still valid, otherwise the recommended
    one. A locked policy is always its decision."""
    stored = stored or {}
    out = {}
    for o in options:
        recommended = o.default if o.default in o.options else next(iter(o.options), o.default)
        wanted = stored.get(o.id)
        out[o.id] = wanted if o.changeable and wanted in o.options else recommended
    return out


def changed_policies(old: dict[str, str], new: dict[str, str]) -> list[str]:
    """The policies whose default changed in the Asetukset window."""
    return [k for k, v in new.items() if old.get(k) != v]


def differs_from(choices: dict[str, Any], defaults: dict[str, str], ids: list[str]) -> bool:
    """An open conversion whose choices differ from the new defaults of ``ids`` (K-3 b)."""
    return any(choices.get(k) != defaults.get(k) for k in ids)


def _date_text(value: Any) -> str:
    if isinstance(value, date):
        return f"{value.day}.{value.month}.{value.year}"
    try:
        return _date_text(date.fromisoformat(str(value)))
    except ValueError:
        return str(value or "")


def lock_text(decision: dict[str, Any] | None) -> str:
    """Why a locked policy cannot be changed, in plain language."""
    decision = decision or {}
    when, who = _date_text(decision.get("paivamaara")), decision.get("hyvaksyja")
    text = (
        "Tampere on päättänyt tästä linjauksesta"
        + (f" {when}" if when else "")
        + (f" ({who})" if who else "")
    )
    reason = " ".join(str(decision.get("perustelu") or "").split())
    return f"{text}." + (f" {reason}" if reason else "") + " Lukittua linjausta ei voi muuttaa muunnoksessa."


def policy_overrides(options: list[PolicyOption], selected: dict[str, str]) -> dict[str, str]:
    """Only real changes: a default stays a default ("suositeltu oletus") in the project."""
    out = {}
    for option in options:
        value = selected.get(option.id)
        if value is not None and not option.locked and value != option.default and value in option.options:
            out[option.id] = value
    return out


def set_policy(
    options: list[PolicyOption], overrides: dict[str, str], policy_id: str, value: str
) -> dict[str, str]:
    """A policy changed from a question card: a choice of this conversion (ADR-0008)."""
    option = next((o for o in options if o.id == policy_id), None)
    if option is None:
        raise InputError(f"Tuntematon linjaus {policy_id}.")
    if option.locked:
        raise InputError(f"Linjaus {option.title} on lukittu. {option.lock_reason}")
    if value not in option.options:
        raise InputError(
            f"Linjauksen {option.title} vaihtoehto {value!r} ei ole käytettävissä tässä versiossa."
        )
    result = {k: v for k, v in overrides.items() if k != policy_id}
    if value != option.default:
        result[policy_id] = value
    return result


def policy_summary(options: list[PolicyOption], overrides: dict[str, str]) -> str:
    changed = [o for o in options if overrides.get(o.id) not in (None, o.default)]
    if not changed:
        return "kaikki suositellussa oletuksessa"
    return f"muutettu {len(changed)}: " + ", ".join(
        f"{o.title} ({o.label(overrides[o.id])})" for o in changed
    )


# --------------------------------------------------------------------------------------
# Plain language (P1-01): identifiers only secondary and with a short explanation


@dataclass(frozen=True)
class Glossary:
    """Names behind the identifiers that the core writes into its texts."""

    policies: dict[str, str] = field(default_factory=dict)  # L-06 -> Kirjaintunnukset
    option_labels: dict[str, dict[str, str]] = field(default_factory=dict)  # L-06 -> value -> name
    questions: dict[str, str] = field(default_factory=dict)  # K14 -> Kirjaintunnus
    question_help: dict[str, str] = field(default_factory=dict)  # K14 -> when the question is asked
    rules: dict[str, str] = field(default_factory=dict)  # R-15 -> what the rule checks


# Questions only the user's card has: the language model's question types do not name them.
CARD_QUESTIONS = {
    main_use.QUESTION: "Valitse pääkäyttötarkoitus",
    decision_log.VERBAL_QUESTION: verbal_question.TITLE,
}


def glossary(kb: KnowledgeBase) -> Glossary:
    from kaavamaaraysavustaja.core.llm.prompts import PromptSet

    library = PolicyLibrary.load(kb.directory / kb.manifest["linjaukset"])
    try:
        types = PromptSet.load(kb).question_types
    except (KeyError, ValueError, OSError):
        types = []
    return Glossary(
        policies={p.id: p.title for p in library.policies.values()},
        option_labels={p.id: dict(p.labels) for p in library.policies.values()},
        questions={**{str(q["tyyppi"]): str(q.get("nimi", "")) for q in types}, **CARD_QUESTIONS},
        question_help={str(q["tyyppi"]): " ".join(str(q.get("kuvaus", "")).split()) for q in types},
        rules={str(r["tunnus"]): str(r.get("otsikko", "")) for r in (kb.rules or {}).get("saannot", [])},
    )


# References the core stores with its results (provenance), named for the user.
REFERENCES = {
    "Periaate P2": "lähdeuskollisuus",
    "knowledge/org/tampere/linjaukset.yaml": "linjauskirjasto",
    "knowledge/org/tampere/hyvaksytyt.yaml": "hyväksytyt muunnokset",
    "knowledge/katja/annex4_corrections.yaml": "liitteen 4 korjaukset",
    "docs/laaturaportti_liite3.md": "liitteen 3 laaturaportti",
    "docs/kayttoohje.md": "käyttöohje",
}
METHOD_TEXT = {
    "vakioluettelo": "vakiomääräysluettelo (liite 4, ehdotusten lähde)",
    "linjaus": "linjaus",
    "hyvaksytty": "hyväksytty muunnos",
    "sanasto": "sanasto",
    "koodisto": "koodisto",
    "saanto": "sääntö",
    "kielimalli": "kielimalli",
    "kayttaja": "käyttäjä",
}
_ADR = re.compile(r"(?:\s*[;,]\s*|\s+)?\bADR-\d{4}\b(?:\s*:)?")
# A reference to a decision of a plan document (``(K-4)``, ``; K-5 b``): dropped (ADR-0030, K-1).
_DECISION = re.compile(r"\s*\(K-\d{1,2}(?: [a-d])?\)|\s*[;,]\s*K-\d{1,2}(?: [a-d])?(?=\))")
_EMPTY_PARENS = re.compile(r"\s*\(\s*\)")
_PHASE = re.compile(r"\(vaihe \d+[a-z]?\)")
_POLICY = re.compile(r"(?P<word>\b[Ll]injaus\s+)?\b(?P<id>L-\d{2})\b(?P<option>:\s*(?P<value>[A-Za-z_]+)\b)?")
_QUESTION = re.compile(
    r"(?:\b[Ss]uunnitelma 6\.10 |(?P<word>\b[Tt]ulkintakysymys )|(?<![\w-]))(?P<id>K\d{1,2})\b(?P<colon>:)?"
)
# An identifier after a name explained by an earlier version (``Nimi (tulkintakysymys K5)``,
# ``Nimi (K1)``): the name stays.
_EXPLAINED_QUESTION = re.compile(r"\s*\((?:tulkintakysymys )?K\d{1,2}\)")
_RULE_PAREN = re.compile(r"\s*\((?:[Tt]arkistussääntö |[Ss]ääntö )?R-\d{2}\)")
_RULE = re.compile(r"(?P<word>\b(?:[Tt]arkistus)?[Ss]ääntö\s+)?\b(?P<id>R-\d{2})\b")
_QUESTION_LIST = re.compile(
    r"\b(?P<word>[Aa]voin tulkintakysymys): (?P<ids>K\d{1,2}(?:\.\d+)?(?:, K\d{1,2}(?:\.\d+)?)*)\b"
)


def _sentence_start(text: str, index: int) -> bool:
    before = text[:index].rstrip()
    return not before or before.endswith((".", "!", "?", "\n"))


def plain_text(text: str | None, g: Glossary) -> str:
    """Texts written by the core in the planner's language (P1-01, ADR-0030 K-1). Never for
    source text.

    ``L-06: alkuperaiset`` → ``linjaus Kirjaintunnukset (L-06): lähteen tunnus`` (a policy is
    referred to by its id in the organization); ``K14:`` → ``Kirjaintunnus (tulkintakysymys):``;
    ``Sääntö R-19`` → ``Tarkistussääntö ”otsikko”``; ``(R-04)``, references to the plan documents'
    decisions (``(K-4)``) and ADRs are removed and file references named.
    """
    if not text:
        return ""
    for reference, name in REFERENCES.items():
        text = text.replace(reference, name)
    text = _EMPTY_PARENS.sub("", _DECISION.sub("", _ADR.sub("", text)))
    text = _PHASE.sub("(myöhemmässä versiossa)", text)
    text = _EXPLAINED_QUESTION.sub("", text)
    text = _RULE_PAREN.sub("", text)

    def policy(m: re.Match) -> str:
        title = g.policies.get(m["id"])
        if not title or m.string[: m.start()].endswith(f"{title} ("):  # unknown or explained already
            return m.group()
        word = m["word"] or ""
        capital = word.startswith("L") or (not word and _sentence_start(m.string, m.start()))
        out = f"{'L' if capital else 'l'}injaus {title} ({m['id']})"
        if m["option"]:
            label = g.option_labels.get(m["id"], {}).get(m["value"])
            out += f": {label}" if label else m["option"]
        return out

    def question(m: re.Match) -> str:
        name = g.questions.get(m["id"])
        plan = m.group().lower().startswith("suunnitelma")  # internal plan reference: dropped
        prefixed = plan or m.group().startswith(("tulkintakysymys", "Tulkintakysymys"))
        if not name or not (m["colon"] or prefixed) or m.string[: m.start()].endswith(f"{name} ("):
            return m.group()  # e.g. a letter code K1: only known forms are explained, once
        if m["colon"]:
            lead = "" if plan else m.group()[: -len(m["id"]) - 1]
            return f"{lead}{name} (tulkintakysymys):"
        word = "Tulkintakysymys" if (m["word"] or "").startswith("T") else "tulkintakysymys"
        return f"{word} ”{name}”"

    def rule(m: re.Match) -> str:
        title = g.rules.get(m["id"])
        if not title:
            return m.group()
        word = m["word"] or ""
        capital = word[:1].isupper() or (not word and _sentence_start(m.string, m.start()))
        return f"{'T' if capital else 't'}arkistussääntö ”{title}”"

    def question_list(m: re.Match) -> str:  # "avoin tulkintakysymys: K1, K14" (confidence basis)
        ids = m["ids"].split(", ")
        names = ", ".join(dict.fromkeys(g.questions.get(i.split(".")[0]) or i for i in ids))
        word = m["word"] if len(ids) == 1 else f"{m['word'][0]}voimia tulkintakysymyksiä"
        return f"{word}: {names}"

    text = _POLICY.sub(policy, text)
    text = _QUESTION_LIST.sub(question_list, text)
    text = _QUESTION.sub(question, text)
    text = _RULE.sub(rule, text)
    values = {v: label for labels in g.option_labels.values() for v, label in labels.items() if "_" in v}
    if values:
        pattern = re.compile(
            r"\b(" + "|".join(re.escape(v) for v in sorted(values, key=len, reverse=True)) + r")\b"
        )
        text = pattern.sub(lambda m: f"”{values[m.group()]}”", text)
    return re.sub(r"\s{2,}", " ", text).strip(" ;,")


def knowledge_label(manifest: dict[str, Any]) -> tuple[str, str]:
    """``Koodistot ja säännöt: marraskuu 2026`` and the details (identifiers) for a tooltip."""
    valid = date.fromisoformat(str(manifest["voimassa_alkaen"]))
    prompts = str((manifest.get("kehotteet") or {}).get("hakemisto", ""))
    version = prompts.rsplit("/", 1)[-1].removeprefix("v") if prompts else ""
    text = f"Koodistot ja säännöt: {MONTHS[valid.month - 1]} {valid.year}"
    details = (
        f"Tietopohja {manifest['tietopohja']}, voimassa {_date_text(valid)} alkaen. Tietopohja on "
        "avustajan käyttämä kokonaisuus: kansalliset koodistot, Ryhdin säännöt ja tunnetut Ryhdin ja "
        "koodiston ristiriidat, tarkistussäännöt, vakiomääräysluettelo (liite 4) ehdotusten lähteenä, "
        "linjaukset ja kielimallin ohjeet"
        + (f" (kielimallin ohjeiden eli kehotteen versio {version})" if version else "")
        + ". Tunnus kirjataan muunnosprojektiin ja raporttiin, jotta tuloksen voi toistaa."
    )
    return text, details


def header(kb: KnowledgeBase, mode: str) -> tuple[str, str]:
    """The dock's header line and its tooltip."""
    text, details = knowledge_label(kb.manifest)
    return f"<b>{_e(MODE_TEXT.get(mode, mode))}</b> · {_e(text)} ✓", details


# --------------------------------------------------------------------------------------
# Decisions (ADR-0014)


def decision_for(
    unit: SourceUnit,
    question: InterpretationQuestion,
    option: str,
    *,
    scope: str = "merkinta",
    basis: str = "",
) -> Decision:
    """The user's answer; the unit is identified by heading and letter code for re-runs."""
    if scope not in decision_log.SCOPES:
        raise ValueError(f"laajuus on merkinta tai projekti, saatiin {scope!r}")
    return Decision(
        question_id=question.id,
        unit_id=unit.id,
        option=option,
        scope=scope,
        by=USER,
        at=datetime.now(UTC).replace(microsecond=0).isoformat(),
        basis=basis,
        kind=question.kind,
        heading=unit.heading or "",
        letter_code=unit.letter_code,
    )


def add_decision(decisions: list[Decision], decision: Decision) -> list[Decision]:
    """A newer answer to the same question replaces the older one."""
    return decision_log.merge_decisions(decisions, [decision])


def find_decision(decisions: Iterable[Decision], unit: SourceUnit, kind: str) -> Decision | None:
    """The user's own answer made for this unit (not one made for a similar unit)."""
    return next((d for d in decisions if d.kind == kind and decision_log.targets(d, unit)), None)


def decision_units(
    kb: KnowledgeBase,
    project: ConversionProject,
    unit: SourceUnit,
    question: InterpretationQuestion,
    decisions: Iterable[Decision],
) -> list[SourceUnit]:
    """The groups an answer with the scope *Kaikki samankaltaiset* concerns: this group and the
    similar ones with the same question, unless they have an answer of their own."""
    answer = decision_for(unit, question, "", scope="projekti")
    others = decision_log.merge_decisions(list(decisions), [answer])
    reached = {a.unit.id for a in decision_log.applicable(kb, others, project.units) if a.decision is answer}
    return [
        u
        for u in project.units
        if u.id == unit.id
        or (
            u.id in reached
            and u.proposal is not None
            and any(q.kind == question.kind for q in u.proposal.questions)
        )
    ]


def scope_text(units: list[SourceUnit], scope: str) -> str:
    """Beside the scope of the card: how many groups the answer concerns."""
    if scope != "projekti":
        return "Koskee vain tätä ryhmää."
    count = len(units)
    return "Koskee vain tätä ryhmää: samankaltaisia ei ole." if count < 2 else f"Koskee {count} ryhmää."


def remove_decision(decisions: list[Decision], unit: SourceUnit, kind: str) -> list[Decision]:
    """Remove the user's answer: the question is open again after a re-run (P1-06)."""
    return [d for d in decisions if not (d.kind == kind and decision_log.targets(d, unit))]


def _decision_key(d: Decision) -> tuple:
    return (d.kind, d.heading or "", d.letter_code or "", d.unit_id if not d.heading else "")


def pending_decisions(project: ConversionProject, decisions: Iterable[Decision]) -> int:
    """Saved or removed answers that the project does not show yet (needs a re-run)."""
    applied = {_decision_key(d): (d.option, d.scope) for d in project.decisions}
    wanted = {_decision_key(d): (d.option, d.scope) for d in decisions}
    changed = sum(1 for key, value in wanted.items() if applied.get(key) != value)
    return changed + sum(1 for key in applied if key not in wanted)


# --------------------------------------------------------------------------------------
# Language model (ADR-0013): estimate, preview, run


NO_LLM = "ei"  # always at start; the choice is not stored
LLM_CHOICES = ((NO_LLM, "Ei kielimallia (sääntöpohjainen)"), ("claude", "Claude"), ("mistral", "Mistral"))


def llm_note(provider: str, budget: float) -> str:
    """Above *Muunna*: the chosen paid model and its limit; "" without a model (ADR-0034)."""
    if provider == NO_LLM:
        return ""
    amount = f"{budget:.2f}".replace(".", ",")
    return f"Kielimalli: {dict(LLM_CHOICES).get(provider, provider)}, budjettiraja {amount} $"


def llm_unavailable_reason(provider: str, key: str | None) -> str | None:
    """Why the model cannot be used (None = it can). Without it the conversion is rule-based."""
    if provider not in SDK:
        return f"Tuntematon kielimalli {provider!r}."
    if not sdk_available(provider):
        return (
            f"Kielimallin {provider} SDK ({SDK[provider]}) puuttuu: asenna se kma_deps-kansioon "
            "(käyttöohje, luku 1). Muunnos tehdään sääntöpohjaisesti."
        )
    if not key:
        return (
            f"API-avain puuttuu ({provider}): tallenna se kohdassa API-avaimet… "
            "(QGISin tunnistetietovarasto). Muunnos tehdään sääntöpohjaisesti."
        )
    return None


@dataclass
class LLMPlan:
    provider: str
    model: str
    estimate: Any  # core.llm.budget.Estimate
    reuse: dict[str, dict[str, Any]]
    prompt_label: str
    only: list[str] | None = None  # one group (Pyydä kielimallin ehdotus)


def llm_plan(
    kb: KnowledgeBase,
    project: ConversionProject,
    provider: str,
    *,
    model: str | None = None,
    previous: ConversionProject | None = None,
    only: list[str] | None = None,
) -> LLMPlan:
    """Cost estimate before sending (only units the rule-based step did not settle, or ``only``)."""
    from kaavamaaraysavustaja.core.hybrid import estimate_run, reuse_from_project
    from kaavamaaraysavustaja.core.llm.prompts import PromptSet

    model = model or DEFAULT_MODELS[provider]
    label = PromptSet.load(kb).label
    reuse = reuse_from_project(previous, label) if previous else {}
    reuse.update(reuse_from_project(project, label))  # e.g. an earlier suggestion of this group
    estimate = estimate_run(kb, project, model, cached=provider == "claude", reuse=reuse, only=only)
    return LLMPlan(provider, model, estimate, reuse, label, only)


def request_preview(
    kb: KnowledgeBase, project: ConversionProject, *, reuse: dict | None = None, only: list[str] | None = None
) -> str:
    """Everything that would be sent to the model (plan 6.13: shown on request before sending)."""
    from kaavamaaraysavustaja.core.hybrid import RequestBuilder, plan_units, request_key
    from kaavamaaraysavustaja.core.llm.prompts import PromptSet

    builder = RequestBuilder(kb, project, PromptSet.load(kb))
    send = [u for u in plan_units(project, only)[0] if request_key(project, u) not in (reuse or {})]
    parts = [
        f"# Kielimallille lähetettävä sisältö ({len(send)} kutsua; kielimallin ohjeet eli kehote "
        f"{builder.prompts.label})",
        "",
        "Vain määräysteksti ja tietopohjasta koottu konteksti; ei PDF:iä, kuvia eikä avaimia.",
        "",
        "## Järjestelmäohje (sama jokaisessa kutsussa)",
        "",
        builder.system,
        "",
        "## Staattinen konteksti (sama jokaisessa kutsussa, välimuistitetaan)",
        "",
        builder.static_context,
    ]
    for unit in send:
        parts += ["", f"## Tehtävä: {unit.id} {unit.heading or ''}".rstrip(), "", builder.task(unit)]
    if not send:
        parts += ["", "(Ei lähetettävää: kaikki yksiköt on ratkaistu tai vastaukset käytetään uudelleen.)"]
    return "\n".join(parts) + "\n"


def run_llm(
    kb: KnowledgeBase,
    project: ConversionProject,
    provider: Any,
    model: str,
    *,
    budget: float | None,
    quality: str = "medium",
    reuse: dict[str, dict[str, Any]] | None = None,
    decisions: list[Decision] | None = None,
    should_stop: Callable[[], bool] | None = None,
    progress: Callable[[str], None] | None = None,
    only: list[str] | None = None,
):
    """Hybrid step; mutates ``project`` and returns the ``HybridReport``. ``only``: one group
    (for an edited group the answer becomes suggestions on the Muokkaa tab, ADR-0022)."""
    from kaavamaaraysavustaja.core.hybrid import HybridSettings, run_hybrid
    from kaavamaaraysavustaja.core.llm.budget import Budget

    settings = HybridSettings(
        provider,
        model,
        Budget(budget),
        quality=quality,
        reuse=dict(reuse or {}),
        progress=progress,
        should_stop=should_stop,
    )
    return run_hybrid(kb, project, settings, decisions or None, only)


# --------------------------------------------------------------------------------------
# Export and checks


def schema_problems(kb: KnowledgeBase, project: ConversionProject) -> dict[str, list[str]]:
    from kaavamaaraysavustaja.exporters import ryhti_json
    from kaavamaaraysavustaja.validation.schema import SchemaValidatorUnavailable, validate_fragments

    try:
        return validate_fragments(ryhti_json.project_fragments(project), kb.load_schema())
    except SchemaValidatorUnavailable as error:
        return {"skeema": [f"skeemavalidointi ohitettu ({error})"]}


def ryhti_text(project: ConversionProject) -> str:
    """The Ryhti JSON of the whole conversion exactly as the export writes it."""
    from kaavamaaraysavustaja.exporters import ryhti_json

    return json.dumps(ryhti_json.project_fragments(project), ensure_ascii=False, indent=1) + "\n"


def file_stem(text: str) -> str:
    """A safe start of a file name (letters, digits, - and _)."""
    text = re.sub(r"[^0-9A-Za-zÅÄÖåäö_-]+", "_", text.strip()).strip("_")
    return text[:60] or "muunnos"


_DATE_PREFIX = re.compile(r"^\d{8}_")


def dated_stem(stem: str, today: date | None = None) -> str:
    """``20261220_<stem>`` (ADR-0030 K-8 a): the suggested names of exports and *Tallenna
    nimellä…*. A date already at the start is replaced by today's, not doubled."""
    return f"{(today or date.today()).strftime('%Y%m%d')}_{_DATE_PREFIX.sub('', stem)}"


def suggested_save_name(saved: Path | str, today: date | None = None) -> str:
    """*Tallenna nimellä…* of a file saved before: its name with today's date, not with the date
    of the earlier save. Plain *Tallenna* and a new handover keep the name (ADR-0030 K-8 a)."""
    return dated_stem(Path(saved).name, today)


def suggested_stem(project: ConversionProject) -> str:
    """File name from the first group's title, or its letter code (P1-08)."""
    from kaavamaaraysavustaja.exporters import ryhti_json

    units = ryhti_json.exported_units(project) or [u for u in project.units if u.proposal]
    for unit in units:
        proposal = unit.proposal
        title = (proposal.title or {}).get("fin")
        if title or proposal.letter_code:
            return file_stem(title or proposal.letter_code)
    return "muunnos"


def stem_after_conversion(
    current: str, previous_suggestion: str | None, project: ConversionProject
) -> tuple[str, str]:
    """(file name for the field, the new suggestion): a name typed by the user is kept."""
    suggestion = dated_stem(suggested_stem(project))
    edited = bool(current.strip()) and current.strip() != (previous_suggestion or "")
    return (current if edited else suggestion), suggestion


def export_paths(directory: Path, stem: str, formats: Iterable[str]) -> dict[str, Path]:
    wanted = set(formats)
    return {key: directory / f"{stem}{suffix}" for key, suffix in EXPORT_SUFFIXES.items() if key in wanted}


def existing_exports(directory: Path, stem: str, formats: Iterable[str]) -> list[Path]:
    return [path for path in export_paths(directory, stem, formats).values() if path.exists()]


def free_stem(directory: Path, stem: str, formats: Iterable[str]) -> str:
    """``stem``, or ``stem_2``, ``stem_3`` …: the first with none of the files existing."""
    formats = list(formats)
    if not existing_exports(directory, stem, formats):
        return stem
    number = 2
    while existing_exports(directory, f"{stem}_{number}", formats):
        number += 1
    return f"{stem}_{number}"


@dataclass
class ExportResult:
    paths: dict[str, Path]  # label -> written file
    stem: str  # the start of the file names used
    requested_stem: str
    replaced: list[Path] = field(default_factory=list)  # files overwritten (overwrite=True)
    # e.g. what does not carry over to the Arho library (a period, ADR-0021); shown to the user
    notes: list[str] = field(default_factory=list)

    @property
    def renamed(self) -> bool:
        return self.stem != self.requested_stem


def export(
    kb: KnowledgeBase,
    project: ConversionProject,
    directory: Path,
    stem: str,
    formats: list[str] | tuple[str, ...] = ("projekti", "markdown", "ryhti"),
    *,
    include_incomplete: bool = False,
    overwrite: bool = False,
) -> ExportResult:
    """Write the chosen outputs; the project first.

    Existing files are never replaced unless ``overwrite`` is set: by default a running
    number is added to the file names (``uusi_2.kma.json``, P1-09). ``notes`` tell what an
    output could not carry (a period is not in the Arho library format, ADR-0021).
    """
    from kaavamaaraysavustaja.exporters import arho_yaml, report

    unknown = sorted(set(formats) - set(EXPORTS))
    if unknown:
        raise ValueError(f"Tuntemattomat vientimuodot: {', '.join(unknown)}")
    if not formats:
        raise InputError("Valitse vähintään yksi vietävä tiedosto.")
    requested = file_stem(stem)
    directory.mkdir(parents=True, exist_ok=True)
    used = requested if overwrite else free_stem(directory, requested, formats)
    paths = export_paths(directory, used, formats)
    replaced = [path for path in paths.values() if path.exists()]
    if "projekti" in paths:
        project.save(paths["projekti"])
    if "markdown" in paths:
        paths["markdown"].write_text(report.markdown(project, kb), encoding="utf-8")
    if "html" in paths:
        paths["html"].write_text(report.html_text(project, kb), encoding="utf-8")
    if "ryhti" in paths:
        paths["ryhti"].write_text(ryhti_text(project), encoding="utf-8")
    notes: list[str] = []
    if "arho" in paths:
        library = arho_yaml.library(project, include_incomplete=include_incomplete, kb=kb)
        paths["arho"].write_text(arho_yaml.dumps(library), encoding="utf-8")
        notes += arho_yaml.notes(project, include_incomplete=include_incomplete, kb=kb)
    if "hyvaksyttavat" in paths:
        from kaavamaaraysavustaja.core import approved

        text, found = approved.proposal_document(kb, project)
        if found.count:
            paths["hyvaksyttavat"].write_text(text, encoding="utf-8")
            notes.append(
                f"Ehdotuksessa hyväksytyiksi muunnoksiksi on {found.count} ryhmää. Linjauksista vastaava "
                "tarkistaa ja hyväksyy ne; sen jälkeen samat otsikot muuntuvat suoraan hyväksytyn mukaisesti."
            )
        else:
            del paths["hyvaksyttavat"]
            notes.append(
                "Ehdotusta hyväksytyiksi muunnoksiksi ei tehty: yhtään ryhmää ei ole tallennettu käyttäjän "
                "versioksi Muokkaa-välilehdellä."
            )
        notes += [f"Ei ehdoteta hyväksytyksi muunnokseksi: {line}" for line in found.left_out]
    return ExportResult(paths, used, requested, replaced, notes)


@dataclass
class SykeLine:
    unit_id: str
    title: str
    status: str
    findings: list[str]
    # Syke against the local check (ADR-0024): same, known conflict or unknown difference
    comparison: list[str] = field(default_factory=list)
    agrees: bool = True
    suggestions: list[str] = field(default_factory=list)  # draft entries for ristiriidat.yaml


def syke_validate(
    kb: KnowledgeBase,
    project: ConversionProject,
    key: str,
    *,
    unit_ids: list[str] | None = None,
    limit: int = 5,
    env: str = "test",
    should_stop: Callable[[], bool] | None = None,
) -> list[SykeLine]:
    """Syke public validation API (``env``: test or prod): one synthetic plan per group (ADR-0011),
    each answer compared with the local rules (ADR-0024, :func:`core.conflicts.compare_with_syke`)."""
    from kaavamaaraysavustaja.core.conflicts import compare_with_syke
    from kaavamaaraysavustaja.exporters import ryhti_json
    from kaavamaaraysavustaja.validation.syke_public_api import validate_plan

    units = ryhti_json.exported_units(project)
    if unit_ids:
        units = [u for u in units if u.id in unit_ids]
    lines = []
    for unit in units[:limit]:
        if should_stop and should_stop():
            break
        plan = ryhti_json.synthetic_plan([unit.proposal], name=f"{project.meta.title}/{unit.id}")
        result = validate_plan(plan, key=key, env=env)
        relevant = result.regulation_findings()
        title = unit.proposal.title.get("fin", "")
        comparison = compare_with_syke(kb, unit.proposal, relevant, result.status, title=title)
        lines.append(
            SykeLine(
                unit.id,
                title,
                "OK" if result.status == 200 else f"HTTP {result.status}",
                [f"{kb.ryhti_message(f.rule) or f.message} (Ryhdin sääntö {f.rule})" for f in relevant],
                comparison.lines(),
                comparison.agrees,
                [d.suggestion for d in comparison.unknown if d.suggestion],
            )
        )
    return lines


def syke_html(lines: list[SykeLine], env: str = "test") -> str:
    """Syke's answers with the comparison to the local check (ADR-0024), for the dock."""
    from kaavamaaraysavustaja.validation.syke_public_api import environment_name

    out = [f"<b>Syke ({environment_name(env)}):</b><ul>"]
    for line in lines:
        if line.status == "OK" and not line.findings:
            head = f"✔ {_e(line.title or line.unit_id)}: Ryhti hyväksyi ryhmän, ei havaintoja."
        else:
            head = f"{_e(line.title or line.unit_id)}: {_e(line.status)}, määräystason havaintoja {len(line.findings)}"
        items = [f"<li>{_e(f)}</li>" for f in line.findings]
        compared = "".join(f"<li>{_e(c)}</li>" for c in line.comparison)
        if compared:
            label = "Syke ja paikallinen tarkistus" + ("" if line.agrees else " ovat eri mieltä")
            items.append(f"<li><i>{_e(label)}:</i><ul>{compared}</ul></li>")
        for draft in line.suggestions:
            items.append(
                "<li><i>Ehdotus ristiriitaluetteloon (kehittäjälle, täydennä ja tarkista):</i>"
                f"<pre>{_e(draft)}</pre></li>"
            )
        out.append(f"<li>{head}" + (f"<ul>{''.join(items)}</ul>" if items else "") + "</li>")
    out.append(
        "</ul><p><small>Kaavatason havainnot (synteettinen testikaava) on suodatettu pois. Tunnettu Ryhdin ja "
        "koodiston ristiriita ei ole virhe eikä estä vientiä.</small></p>"
    )
    return "".join(out)


# --------------------------------------------------------------------------------------
# What the dock shows


def unit_status(unit: SourceUnit, plan_severity: str = "") -> str:
    """The status of a group; ``plan_severity`` is the worst finding of the whole plan's check
    that concerns it (``plan.group_severities``)."""
    p = unit.proposal
    if p is None:
        return "kasittelyssa"
    if p.kind == "ei_maarays":
        return "ei_maarays"
    if p.results("virhe") or plan_severity == "virhe":
        return "virhe"
    if p.open_questions():
        return "kysymys"
    if p.results("varoitus") or plan_severity == "varoitus":
        return "varoitus"
    return "valmis"


def unit_label(unit: SourceUnit, plan_severity: str = "") -> str:
    title = unit.heading or ("Yleismääräys" if unit.kind == "yleismaarays" else unit.id)
    code = f"{unit.letter_code} " if unit.letter_code else ""
    return f"{STATUS_ICONS[unit_status(unit, plan_severity)]} {code}{title}"


def _e(text: Any) -> str:
    return html.escape(str(text if text is not None else ""))


CONFLICT_ICON = "⇄"


def conflicts_html(kb: KnowledgeBase, proposal: GroupProposal, g: Glossary | None = None) -> list[str]:
    """The Ryhti–code list conflicts of a group as their own section (ADR-0024), after the rule
    results: what Ryhti accepts, what the code list says and what the assistant did."""
    from kaavamaaraysavustaja.core import conflicts

    found = conflicts.views(kb, proposal)
    if not found:
        return []
    g = g or glossary(kb)
    out = [
        f"<h4>{CONFLICT_ICON} Ryhdin ja koodiston ristiriidat ({len(found)})</h4>"
        f"<p><small>{_e(conflicts.EXPLANATION)}</small></p><ul>"
    ]
    for c in found:
        where = f" ({_e(c.target)})" if c.target else ""
        out.append(
            f"<li><b>{_e(c.title)}</b> ({_e(c.id)}){where}: {_e(plain_text(c.message, g))}<br>{_e(c.explanation)}"
            f"<br><small>{_e(c.ryhti)} Koodisto: {_e(c.codelist)} <i>{_e(c.uri)}</i>. Avustaja: {_e(c.assistant)}"
            "</small></li>"
        )
    out.append("</ul>")
    return out


def background_html(backgrounds: list) -> str:
    """The descriptions of the group's objects (``plan.Background``) under the source text."""
    if not backgrounds:
        return ""
    out = [
        "<h4>Kuvaus</h4><p><small>Ei oikeudellisesti sitova, ei viedä Ryhtiin. Tausta-aineistoa "
        "muunnosta varten.</small></p>"
    ]
    for item in backgrounds:
        if len(backgrounds) > 1:
            shown = ", ".join(item.objects[:5])
            if len(item.objects) > 5:
                shown += f" ja {len(item.objects) - 5} muuta"
            out.append(f"<p><b>{_e(shown)}</b></p>")
        out.append(html_text.display(item.text))
    return "".join(out)


SEVERITIES = ("virhe", "varoitus", "huomio")  # the order of the rule results


FIX_LINK = "kma:korjaa/"
VERBAL_TYPE_RULE, AREA_RULE, LETTER_CODE_RULE = "R-03", "R-08", "R-11"


@dataclass(frozen=True)
class FixTarget:
    """Where *Korjaa →* of an error leads (ADR-0035): ``kysymys`` a question of the tab Ehdotus;
    on the tab Muokkaa ``tyyppi`` the type of the group, ``tunnus`` its letter code, ``maarays``
    the card of a regulation and ``ryhma`` the tab itself."""

    kind: str
    question: str = ""  # the question type, e.g. K18
    index: int = 0  # the regulation

    def link(self) -> str:
        detail = self.question or (str(self.index) if self.kind == "maarays" else "")
        return f"{FIX_LINK}{self.kind}" + (f"/{detail}" if detail else "")

    @classmethod
    def parse(cls, link: str) -> FixTarget | None:
        if not link.startswith(FIX_LINK):
            return None
        kind, _, detail = link[len(FIX_LINK) :].partition("/")
        if kind == "kysymys":
            return cls(kind, question=detail)
        return cls(kind, index=int(detail) if detail.isdigit() else 0)


GROUP_LINK = "kma:korjaa-ryhma/"


@dataclass(frozen=True)
class GroupLink:
    """*Korjaa →* in the results of the whole plan (ADR-0036): the group and the place in it."""

    unit_id: str
    target: FixTarget

    def link(self) -> str:
        return f"{GROUP_LINK}{self.unit_id}/{self.target.link().removeprefix(FIX_LINK)}"

    @classmethod
    def parse(cls, link: str) -> GroupLink | None:
        if not link.startswith(GROUP_LINK):
            return None
        unit_id, _, rest = link.removeprefix(GROUP_LINK).partition("/")
        target = FixTarget.parse(FIX_LINK + rest)
        return cls(unit_id, target) if unit_id and target is not None else None


def group_link(
    kb: KnowledgeBase, unit: SourceUnit, rule_id: str, message: str = "", g: Glossary | None = None
) -> GroupLink:
    """Where an error of the results is corrected: as in the group's own view, and an empty group
    at the question of its regulation type."""
    p = unit.proposal
    g = g or glossary(kb)
    own = next((r for r in p.checks() if r.rule_id == rule_id and plain_text(r.message, g) == message), None)
    target = fix_target(kb, unit, own) if own is not None else None
    if target is None:
        asked = next((q.kind for q in p.questions if q.kind in main_use.CODE_QUESTIONS), "")
        asked = asked or next((q.kind for q in p.questions if q.is_open), "")
        target = FixTarget("kysymys", question=asked) if asked else FixTarget("ryhma")
    return GroupLink(unit.id, target)


def _regulation_index(proposal: GroupProposal, target: str) -> int | None:
    """``määräys 2, lisätieto 1`` → 1; ``sanallinen määräys 1`` → the first one with a text."""
    m = re.match(r"(sanallinen )?määräys (\d+)", target)
    if m is None:
        return None
    number = int(m[2]) - 1
    texts = [n for n, r in enumerate(proposal.regulations) if r.text_span is not None]
    if m[1]:
        return texts[number] if number < len(texts) else None
    return number if number < len(proposal.regulations) else None


def fix_target(kb: KnowledgeBase, unit: SourceUnit, result: RuleResult) -> FixTarget | None:
    """The place where an error can be corrected; None when the plugin has none."""
    p = unit.proposal
    index = _regulation_index(p, result.target)
    open_kinds = {q.kind: q for q in p.questions if q.is_open}
    if result.rule_id == VERBAL_TYPE_RULE and index is not None:
        kind = next((k for k, n, _r in verbal_question.numbered(kb, p) if n == index), "")
        if kind in open_kinds:
            return FixTarget("kysymys", question=kind)
    if result.rule_id == AREA_RULE:
        kind = next((k for k, q in open_kinds.items() if main_use.takes_only_reservations(q)), "")
        if kind:
            return FixTarget("kysymys", question=kind)
    if p.kind != "kaavakohde":
        return None  # the Muokkaa tab does not edit general groups
    if result.rule_id == AREA_RULE:
        return FixTarget("tyyppi")
    if result.rule_id == LETTER_CODE_RULE:
        return FixTarget("tunnus")
    return FixTarget("ryhma") if index is None else FixTarget("maarays", index=index)


def checks_html(kb: KnowledgeBase, unit: SourceUnit, g: Glossary) -> list[str]:
    """The rule results of a group, the errors first (ADR-0035)."""
    out = [
        "<h4>Sääntötarkistus</h4><p><small>Virhe estää Ryhdin hyväksynnän, varoitus kannattaa "
        "tarkistaa, huomio on tiedoksi.</small></p><ul>"
    ]
    checks = sorted(
        unit.proposal.checks(),
        key=lambda r: SEVERITIES.index(r.severity) if r.severity in SEVERITIES else len(SEVERITIES),
    )
    for r in checks:
        title = g.rules.get(r.rule_id, "") or "tarkistussääntö"
        target = fix_target(kb, unit, r) if r.severity == "virhe" else None
        link = f' <a href="{target.link()}">Korjaa →</a>' if target else ""
        out.append(  # the rule's id in the tooltip only (ADR-0030 K-1)
            f'<li title="tarkistussääntö {_e(r.rule_id)}"><b>{_e(r.severity)}</b> – {_e(title)}: '
            f"{_e(plain_text(r.message, g))}{link}</li>"
        )
    out.append("</ul>" if checks else "<li>ei havaintoja</li></ul>")
    return out


def technical_html(p: GroupProposal) -> list[str]:
    """The codes and their URIs, last in the group's view (ADR-0035)."""
    out: list[str] = []
    out.append(
        "<h4>Tekninen näkymä</h4><p><small>Koodit ja niiden URIt Ryhdin koodistoissa, samat kuin "
        "Ryhti-JSONissa.</small></p><ul>"
    )
    for reg in p.regulations:
        value = ""
        if reg.value and reg.value.number is not None:
            value = f" = {reg.value.number}{' ' + reg.value.unit if reg.value.unit else ''} ({reg.value.data_type})"
        elif reg.value and reg.value.data_type:
            value = f" ({reg.value.data_type})"
        out.append(f"<li><code>{_e(reg.type.value)}</code>{_e(value)}<br><small>{_e(reg.type.uri)}</small>")
        items = [
            f"lisätieto <code>{_e(i.type.value)}</code>"
            + (f" = <code>{_e(i.value.code.value)}</code>" if i.value and i.value.code else "")
            + (
                f" = {_e(edit_log.amount_text(i.value))} ({_e(i.value.data_type)})"
                if i.value and not i.value.code
                else ""
            )
            + f" <small>{_e(i.type.uri)}</small>"
            for i in reg.additional_infos
        ] + [f"laji <code>{_e(v.value)}</code> <small>{_e(v.uri)}</small>" for v in reg.verbal_types]
        if items:
            out.append("<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>")
        out.append("</li>")
    out.append("</ul>")
    return out


def selected_heading(unit: SourceUnit | None) -> str:
    """The heading above the group's view on the tab Ehdotus (ADR-0035 K-5)."""
    kind = unit.proposal.kind if unit is not None and unit.proposal is not None else ""
    return {
        "yleismaarays": "Valittu yleismääräysryhmä",
        "ei_maarays": "Valittu kohta (ei kaavamääräys)",
    }.get(kind, "Valittu kaavamääräysryhmä")


def fitted_heading(unit: SourceUnit | None, fits=None) -> str:
    """The title of the group's box (ADR-0037): the kind and the name, which is cut from its end
    until ``fits(text)``."""
    kind = selected_heading(unit)
    name = _one_line(unit.heading) if unit is not None and unit.heading else ""
    if not name:
        return kind
    if fits is None or fits(f"{kind}: {name}"):
        return f"{kind}: {name}"
    for keep in range(len(name) - 1, 5, -1):
        if fits(f"{kind}: {name[:keep].rstrip()}…"):
            return f"{kind}: {name[:keep].rstrip()}…"
    return kind


def list_heading(shown: int, total: int) -> str:
    """The title of the list of the groups; a filter shows a part of them."""
    if not total:
        return "Kaavamääräysryhmät"
    return f"Kaavamääräysryhmät ({shown if shown == total else f'{shown} / {total}'})"


def edit_tab_text(dirty: bool) -> str:
    """The title of the tab Muokkaa: a star while the group has unsaved changes."""
    return "Muokkaa *" if dirty else "Muokkaa"


def detail_html(
    kb: KnowledgeBase,
    unit: SourceUnit,
    g: Glossary | None = None,
    plan_severity: str = "",
    backgrounds: list | None = None,
) -> str:
    """The group in the planner's language: structure, rule results, conflicts, rationale, source
    text and last the technical view (plan 7.1, order ADR-0035).

    Texts written by the core are shown with :func:`plain_text`; the source text as it is, or
    formatted when it has HTML markup.
    """
    from kaavamaaraysavustaja.exporters.report import KIND, plain_structure

    g = g or glossary(kb)
    p = unit.proposal
    out = [f"<h3>{_e(unit_label(unit, plan_severity))}</h3>"]
    if p is None:
        return "".join(out)
    out.append(
        f"<p><b>{_e(KIND.get(p.kind, p.kind))}</b> · otsikko <b>{_e(p.title.get('fin', '–'))}</b> · "
        f"kirjaintunnus <b>{_e(p.letter_code or '–')}</b> · geometria {_e(', '.join(p.geometry_types) or '–')}<br>"
        f"Varmuus: <b>{_e(p.confidence)}</b> ({_e(plain_text(p.confidence_basis, g))}) · "
        f"tila: {_e(STATUS_TEXT[unit_status(unit, plan_severity)])}</p>"
    )
    out.append("<h4>Rakenne</h4><ul>")
    out += [f"<li>{_e(line)}</li>" for line in plain_structure(kb, p)] or ["<li>–</li>"]
    out.append("</ul>")
    if p.status == "muokattu":
        out.append(
            "<p><small>Ryhmä on käyttäjän versio: muutokset näkyvät perusteluissa, ja Muokkaa-välilehti "
            "näyttää eron avustajan ehdotukseen. Kielimallin vastaus näytetään ehdotuksina, jotka voit ottaa "
            "käyttöön Muokkaa-välilehdellä.</small></p>"
        )
    elif unit.assistant_proposal is not None and p.kind == "kaavakohde":
        out.append(
            "<p><small>Lähdeteksti on muuttunut käyttäjän version jälkeen, joten versiota ei käytetty: "
            "valitse Muokkaa-välilehdellä.</small></p>"
        )
    elif p.kind == "kaavakohde":
        out.append(
            "<p><small>Ryhmää voit muokata välilehdellä Muokkaa kuten Arhon kaavamääräysryhmälomakkeella.</small></p>"
        )
    out += checks_html(kb, unit, g)
    out += conflicts_html(kb, p, g)
    rationale = [*p.rationale, *(r for reg in p.regulations for r in reg.rationale)]
    rationale += [r for rec in p.recommendations for r in rec.rationale]
    out.append("<h4>Perustelut</h4><ul>")
    for r in rationale:
        quote = f'<br><i>"{_e(r.quote)}"</i>' if r.quote else ""
        ref = plain_text(r.reference, g)
        source = ", ".join(
            x for x in (METHOD_TEXT.get(r.method, r.method), f"varmuus {r.confidence}", ref) if x
        )
        out.append(f"<li>{_e(plain_text(r.claim, g))} <small>({_e(source)})</small>{quote}</li>")
    out.append("</ul>" if rationale else "<li>–</li></ul>")
    if p.model_check:
        c = p.model_check
        out.append(
            f"<p><small>Kielimalli {_e(c.get('malli'))}: yhtäpitävä sääntöpohjaisen kanssa "
            f"{'kyllä' if c.get('yhtapitava') else 'ei'}, hylättyjä lainauksia {_e(c.get('hylattyja_lainauksia'))}."
            "</small></p>"
        )
    out.append("<h4>Lähdeteksti</h4>")
    if html_text.is_html(unit.raw_text):
        out.append(html_text.display(unit.raw_text))
    else:
        out.append("<p>" + _e(unit.normalized_text or "(ei tekstiä)").replace("\n\n", "</p><p>") + "</p>")
    out.append(background_html(backgrounds or []))
    pending = [c for c in unit.normalization_diff if c.needs_confirmation]
    if pending:
        out.append(
            "<p><small>Vahvistettavat normalisoinnit: "
            + "; ".join(f"{_e(c.raw)} → {_e(c.normalized)}" for c in pending)
            + "</small></p>"
        )
    out += technical_html(p)
    return "".join(out)


# -- question card (P1-06) -------------------------------------------------------------------


RESOLVER_TEXT = {
    "avoin": "Avoin kysymys",
    "kayttaja": "Ratkaisija: sinä",
    "kielimalli": "Ratkaisija: kielimalli",
    "linjaus": "Ratkaisija: linjaus",
    "lukittu": "Ratkaisija: lukittu linjaus 🔒",
    "tila": "Ratkaisija: muunnostila",
    "muu": "Ratkaistu",
}


@dataclass(frozen=True)
class QuestionView:
    """A question card: what is asked, who resolved it and how the answer can be changed."""

    id: str
    kind: str
    title: str  # the question, plain language (the list line)
    tooltip: str  # the question type with its identifier (secondary)
    basis: str
    resolver: str  # avoin | kayttaja | kielimalli | linjaus | lukittu | tila | muu
    status: str  # short state for the list line
    answer: str  # the answer in plain language ("" when open)
    explanation: str  # who resolved the question and with what
    how_to_change: str
    editable: bool  # the user can save an own answer in the card
    policy_id: str | None = None
    policy_switchable: bool = False
    policy_choices: tuple[tuple[str, str], ...] = ()  # (value, plain name) for the in-card switch
    policy_value: str | None = None
    own_decision: bool = False  # the user's answer for this unit exists (can be removed)
    pending: str = ""  # a saved answer that a re-run has not applied yet
    code_choice: bool = False  # the answer can be a regulation type from the code list (K5)
    chosen_code: str | None = None  # the code chosen by the user, if any
    target_choices: tuple[str, ...] = ()  # the choices that can be targeted at uses (ADR-0036)
    chosen_targets: tuple[str, ...] = ()
    default_targets: tuple[str, ...] = ()  # of the K1 option osa_alue: the corresponding use
    main_use_only: bool = False  # the code search shows only the codes that can be a main use
    verbal_choice: bool = False  # the answer is one or more verbal regulation types (K18)
    chosen_verbal: tuple[str, ...] = ()


# -- regulation type from the code list (K5, feedback P3-01) ------------------------------


def code_option(value: str, targets: Iterable[str] = ()) -> str:
    """The answer for a chosen code, e.g. ``koodi:tyopaikkojenAlue``, with the uses a sub-area is
    targeted at ``koodi:tyopaikkojenAlue|kohdistus:asumisenAlue``."""
    uses = ",".join(targets)
    return f"{decision_log.CODE_OPTION}{value}" + (f"{decision_log.TARGETS_MARK}{uses}" if uses else "")


def _code_name(kb: KnowledgeBase, value: str) -> str:
    code = kb.index.get("RY_Kaavamaarayslaji", value)
    return code.name.get("fi", value) if code else value


def _option_text(kb: KnowledgeBase, described: dict[str, str], option: str | None) -> str:
    if not option:
        return ""
    verbal = decision_log.chosen_verbal_types(option)
    if verbal:
        codes = [(c, kb.index.get(verbal_question.CODELIST, c)) for c in verbal]
        return ", ".join(code.name.get("fi", value) if code else value for value, code in codes)
    value = decision_log.chosen_code(option)
    targets = ", ".join(f"{_code_name(kb, t)} ({t})" for t in decision_log.targets_of(option))
    if decision_log.is_zone(option) and option not in described:
        return "Kehittämisvyöhyke" + (f", joka kohdistuu käyttötarkoitukseen {targets}" if targets else "")
    if value and option not in described:
        text = f"Oma valinta koodistosta: {_code_name(kb, value)} ({value})"
        return text + (f", kohdistus: {targets}" if targets else "")
    return described.get(option, option)


def question_view(
    kb: KnowledgeBase,
    project: ConversionProject,
    unit: SourceUnit,
    q: InterpretationQuestion,
    *,
    decisions: Iterable[Decision] = (),
    options: list[PolicyOption] | None = None,
    g: Glossary | None = None,
) -> QuestionView:
    decisions = list(decisions)
    view = _question_view(kb, project, unit, q, decisions=decisions, options=options, g=g)
    if q.kind in main_use.CODE_QUESTIONS and view.editable:
        own = find_decision(decisions, unit, q.kind)
        option = own.option if own else q.answer
        only = main_use.takes_only_reservations(q)
        sub_area = q.kind == decision_log.SUB_AREA_QUESTION
        use = lowercase_use(kb, project.meta.plan_level, unit.letter_code) if sub_area else None
        default = (use[1],) if use else ()
        targets = decision_log.targets_of(option)
        if sub_area and not decision_log.is_zone(option) and not decision_log.chosen_code(option):
            targets = default  # shown when the option osa_alue is chosen
        takes = [z for z in ZONE_CHOICES if any(o.id == z for o in q.options)]
        if sub_area or saved_type(project, unit) == "osa-alue":
            takes.append(OWN_CODE)
        view = replace(
            view,
            code_choice=True,
            chosen_code=decision_log.chosen_code(option),
            main_use_only=only,
            target_choices=tuple(takes),
            chosen_targets=targets,
            default_targets=default,
        )
        if only and q.is_open:
            view = replace(view, basis=f"{view.basis} {main_use_reason(unit)}")
    if decision_log.is_verbal_question(q.kind):
        own = find_decision(decisions, unit, q.kind)
        chosen = decision_log.chosen_verbal_types(own.option if own else q.answer)
        view = replace(
            view,
            verbal_choice=True,
            chosen_verbal=tuple(chosen),
            basis=f"{_regulation_text(kb, unit, q.kind)} {q.basis}".strip(),
        )
    if q.kind == decision_log.TYPE_QUESTION:
        title = html_text.one_line(unit.heading_raw) or _one_line(unit.heading)
        view = replace(view, title=f"{TYPE_TITLE} – {title}", basis=TYPE_BASIS)
    return view


def _regulation_text(kb: KnowledgeBase, unit: SourceUnit, kind: str) -> str:
    """The regulation the question of the verbal type is about: its text, or its name."""
    regulation = verbal_question.regulation_of(kb, unit.proposal, kind)
    if regulation is None:
        return ""
    text = regulation.value.text.get("fin", "") if regulation.value and regulation.value.text else ""
    if not text:
        return f"Määräys: {edit_log.code_name(kb, regulation.type)}."
    text = html_text.one_line(text)
    return f"Määräys: ”{text if len(text) <= 120 else text[:117] + '…'}”"


def main_use_reason(unit: SourceUnit) -> str:
    """Why an area reservation has no choice *Vain sanallinen määräys* (Ryhti, tested 23.12.2026)."""
    text = (
        "Ryhti vaatii alueelta pääkäyttötarkoituksen tai osa-alueen, eikä sanallinen määräys voi olla "
        "pääkäyttötarkoitus."
    )
    if unit.proposal is not None and main_use.has(unit.proposal.regulations, main_use.SUB_AREA):
        text += " Jos et valitse lajia, kohde viedään osa-alueena."
    return text


ONLY_VERBAL = "Vain sanallinen määräys"  # the option text of K5 (convert.k5_question)
ONLY_VERBAL_HELP = "Valitse tämä, jos koodiston haku ei löydä sopivaa kaavamääräyslajia."


def only_verbal_text(unit: SourceUnit) -> str:
    """Does Ryhti accept a group with only a verbal regulation: by the type of the object
    (ADR-0035 part C, tested in Syke's test environment 23.12.2026)."""
    proposal = unit.proposal
    if proposal is not None and proposal.geometry_types and "alue" not in proposal.geometry_types:
        return "Ryhti hyväksyy: viivalla ja pisteellä ei tarvita pääkäyttötarkoitusta."
    if proposal is not None and main_use.has(proposal.regulations, main_use.SUB_AREA):
        return "Ryhti hyväksyy: määräyksellä on lisätieto osa-alue."
    text = "Viivalle ja pisteelle riittää. Alueelle tarvitaan pääkäyttötarkoitus tai osa-alue"
    asks_type = proposal is not None and any(
        q.kind == decision_log.TYPE_QUESTION and q.is_open for q in proposal.questions
    )
    return text + (": vastaa ensin kysymykseen kohteen tyypistä." if asks_type else ".")


TYPE_TITLE = "Millaisella kohteella merkintä esitetään?"
TYPE_BASIS = (
    "Teksti ei kerro, onko merkintä kartalla alue, viiva vai piste. Tyyppi ratkaisee, tuleeko ryhmään "
    "pääkäyttötarkoitus, ja kaavamääräyslajin haku näyttää sille sopivat lajit ensin."
)


def ordered_questions(questions: Iterable[InterpretationQuestion]) -> list[InterpretationQuestion]:
    """The order of the cards: the open ones first, and of them the object type first (ADR-0034)."""
    return sorted(
        questions, key=lambda q: (not q.is_open, q.is_open and q.kind != decision_log.TYPE_QUESTION)
    )


# -- the card's choices and *Tallenna ratkaisu* (H2, T-28 feedback) ---------------------------

OWN_CODE = "oma_koodi"  # the card's last choice: the user chooses the regulation type (K5)
OWN_CODE_TEXT = "Valitsen kaavamääräyslajin itse"
# The choices of a card that are a development zone: K5's and K1's.
ZONE_CHOICES = ("osa_alue", decision_log.ZONE_OPTION)


def first_targets(view: QuestionView, choice: str | None) -> tuple[str, ...]:
    """The uses ticked when ``choice`` is chosen: those of the saved answer, for K1's zone the
    corresponding use, and nothing for an own code that has not been saved."""
    if choice == OWN_CODE:
        return view.chosen_targets if view.chosen_code else ()
    return view.default_targets if view.chosen_code else view.chosen_targets


PAID_RERUN_TEXT = "Paina Aja uudelleen ratkaisuin, kun olet valmis (kielimalli on maksullinen)."


@dataclass(frozen=True)
class CardChoice:
    """One radio button of the question card."""

    id: str  # the option id, or OWN_CODE
    label: str
    checked: bool


def card_choices(
    unit: SourceUnit, q: InterpretationQuestion, view: QuestionView, decisions: Iterable[Decision] = ()
) -> list[CardChoice]:
    """The options of the question and, when a code may be chosen (K5), *Valitsen
    kaavamääräyslajin itse* as the last one. Checked: the user's saved answer, else the
    answer, else the recommendation."""
    own = find_decision(decisions, unit, q.kind)
    chosen = own.option if own else (q.answer or q.recommendation)
    if decision_log.chosen_code(chosen):
        chosen = OWN_CODE if view.code_choice else None
    elif decision_log.is_zone(chosen):  # its uses are in the list of the targets
        zones = {o.id for o in q.options}
        chosen = next((z for z in ZONE_CHOICES if z in zones), decision_log.ZONE_OPTION)
    chosen = decision_log.current_option(q, chosen)
    if not q.options and view.code_choice:
        chosen = OWN_CODE  # the only choice
    if q.kind == decision_log.TYPE_QUESTION and chosen == "alue" and unit.proposal is not None:
        chosen = versions_log.group_type_of(unit.proposal)  # an older answer or the user's version
    options = [
        o
        for o in decision_log.options_of(q)
        # Without a text the group would stay empty, and Ryhti rejects it (ADR-0036).
        if o.description != ONLY_VERBAL or not view.code_choice or unit.normalized_text
    ]
    if view.code_choice and chosen not in {o.id for o in options} and chosen != decision_log.ZONE_OPTION:
        chosen = OWN_CODE
    zone = next((z for z in ZONE_CHOICES if any(o.id == z for o in options)), None)
    choices = []
    for option in options:
        answered = decision_log.is_zone(option.id) and option.id != zone
        if answered or (view.code_choice and decision_log.chosen_code(option.id)):
            continue  # the user's answer: shown by the choice it was made with
        label = option.description + (" (suositus)" if option.id == q.recommendation else "")
        if option.description == ONLY_VERBAL:
            label += f" – {only_verbal_text(unit)} {ONLY_VERBAL_HELP}"
        elif option.consequence:
            label += f" – {option.consequence}"
        choices.append(CardChoice(option.id, label, option.id == chosen))
    if view.code_choice:
        choices.append(CardChoice(OWN_CODE, OWN_CODE_TEXT, chosen == OWN_CODE))
    return choices


def choice_decision(
    unit: SourceUnit,
    q: InterpretationQuestion | None,
    choice: str | None,
    *,
    code: str | None = None,
    targets: Iterable[str] | None = None,
    default_targets: Iterable[str] = (),
    verbal_types: Iterable[str] = (),
    scope: str = "merkinta",
    basis: str = "",
) -> Decision:
    """The decision of *Tallenna ratkaisu*: the chosen option, or with OWN_CODE the code chosen
    from the list (``koodi:…``, the same decision log form as before), or the verbal regulation
    types (``lajit:…``). ``targets``: the uses a sub-area is targeted at (None: not asked)."""
    if q is not None and decision_log.is_verbal_question(q.kind):
        codes = list(verbal_types)
        if not codes:
            raise InputError("Valitse vähintään yksi sanallisen määräyksen laji.")
        return decision_for(unit, q, decision_log.verbal_option(codes), scope=scope, basis=basis)
    if q is None or not choice:
        raise InputError("Valitse vaihtoehto.")
    if choice == OWN_CODE:
        if not code:
            raise InputError("Valitse kaavamääräyslaji listasta.")
        option = code_option(code, targets or ())
    elif choice in ZONE_CHOICES and targets is not None and tuple(targets) != tuple(default_targets):
        option = decision_log.zone_option(targets)
    elif choice == decision_log.ZONE_OPTION and (targets or code):
        option = decision_log.zone_option(targets or [code])
    elif choice in {o.id for o in decision_log.options_of(q)}:
        option = choice
    else:
        raise InputError(f"Tuntematon vaihtoehto {choice!r}.")
    return decision_for(unit, q, option, scope=scope, basis=basis)


@dataclass(frozen=True)
class RunSettings:
    """What the re-run after a saved answer depends on."""

    provider: str = "ei"  # the language model of the Syöte tab: ei | claude | mistral
    plan: bool = False  # the plan view (Kaava aineistosta) is always rule-based


def paid_llm(provider: str | None) -> bool:
    """Is the language model a paid API? Both supported providers are (ADR-0013)."""
    return bool(provider) and provider in SDK


def rerun_after_decision(settings: RunSettings) -> bool:
    """Does *Tallenna ratkaisu* run the conversion again at once (decision 12.12.2026)? Yes in a
    rule-based conversion and in the plan view; not with a paid language model, where the user
    presses *Aja uudelleen ratkaisuin* when ready."""
    return settings.plan or not paid_llm(settings.provider)


def _one_line(text: str | None) -> str:
    return " ".join((text or "").split())


def unit_title(unit: SourceUnit) -> str:
    """The letter code and the title of a marking, as in the source."""
    title = html_text.one_line(unit.heading_raw) or _one_line(unit.heading)
    title = title or ("Yleismääräys" if unit.kind == "yleismaarays" else unit.id)
    return f"{unit.letter_code} {title}" if unit.letter_code else title


def decision_text(kb: KnowledgeBase, unit: SourceUnit, q: InterpretationQuestion, decision: Decision) -> str:
    """``LOMA-ASUNTOALUE → Vapaa-ajan asumisen alue``: the marking and the answer, plainly."""
    marking = unit_title(unit)
    value = decision_log.chosen_code(decision.option)
    names = ", ".join(_code_name(kb, t) for t in decision_log.targets_of(decision.option))
    if value:
        answer = _code_name(kb, value) + (f" (kohdistus: {names})" if names else "")
    elif decision_log.is_zone(decision.option):
        answer = "Kehittämisvyöhyke" + (f" (kohdistus: {names})" if names else "")
    elif decision_log.chosen_verbal_types(decision.option):
        answer = _option_text(kb, {}, decision.option)
    else:
        answer = next(
            (o.description for o in decision_log.options_of(q) if o.id == decision.option), decision.option
        )
    return f"{marking} → {answer}"


def open_question_count(project: ConversionProject) -> int:
    return sum(1 for u in project.units if u.proposal is not None for q in u.proposal.questions if q.is_open)


def saved_status(
    kb: KnowledgeBase,
    unit: SourceUnit,
    q: InterpretationQuestion,
    decision: Decision,
    *,
    rerun: bool,
    project: ConversionProject | None = None,
    seconds: float | None = None,
) -> str:
    """The status line after *Tallenna ratkaisu*; with ``rerun`` ``project`` is the re-run one and
    ``seconds`` how long the saving took."""
    took = f" ({max(seconds, 0.1):.1f} s)".replace(".", ",") if seconds is not None else ""
    head = f"Ratkaisu tallennettu{took}: {decision_text(kb, unit, q, decision)}."
    if not rerun or project is None:
        return f"{head} {PAID_RERUN_TEXT}"
    count = open_question_count(project)
    text = f"{head} Muunnos ajettu, " + (
        f"avoimia kysymyksiä {count}." if count else "avoimia kysymyksiä ei enää ole."
    )
    target = next((u for u in project.units if decision_log.targets(decision, u)), None)
    if target is not None and target.proposal is not None:
        if any(x.kind == decision.kind and x.is_open for x in target.proposal.questions):
            text += " Ratkaisu ei ratkaissut kysymystä: katso Ehdotus-välilehden huomiot."
    return text


def next_open_question(
    project: ConversionProject, decisions: Iterable[Decision], after: Decision
) -> tuple[str, str] | None:
    """(unit id, question id) of the next open question without a saved answer: first in the
    unit of ``after``, then in the following units and from the beginning. None: none left."""
    decisions = list(decisions)
    units = list(project.units)
    start = next((i for i, u in enumerate(units) if decision_log.targets(after, u)), 0)
    for unit in units[start:] + units[:start]:
        if unit.proposal is None:
            continue
        for q in ordered_questions(unit.proposal.questions):
            answerable = q.options or _own_choice(q.kind)
            if q.is_open and answerable and find_decision(decisions, unit, q.kind) is None:
                return unit.id, q.id
    return None


def _own_choice(kind: str) -> bool:
    """A question answered from a code list: it has no ready options."""
    return kind in main_use.CODE_QUESTIONS or decision_log.is_verbal_question(kind)


def _question_view(
    kb: KnowledgeBase,
    project: ConversionProject,
    unit: SourceUnit,
    q: InterpretationQuestion,
    *,
    decisions: list[Decision],
    options: list[PolicyOption] | None,
    g: Glossary | None,
) -> QuestionView:
    g = g or glossary(kb)
    name = g.questions.get(q.kind, "")
    tooltip = f"Tulkintakysymys {q.kind}" + (f" – {name}" if name else "")
    if g.question_help.get(q.kind):
        tooltip += f": {plain_text(g.question_help[q.kind], g)}"
    described = {o.id: o.description for o in [*q.options, *decision_log.options_of(q)]}
    answer = _option_text(kb, described, q.answer)
    own = find_decision(decisions, unit, q.kind)
    pending = ""
    if own is not None and own.option != q.answer:
        pending = f"Tallennettu ratkaisu {_option_text(kb, described, own.option)} näkyy, kun ajat muunnoksen uudelleen."
    base = dict(
        id=q.id,
        kind=q.kind,
        title=plain_text(q.question, g),
        tooltip=tooltip,
        basis=plain_text(q.basis, g),
        own_decision=own is not None,
        pending=pending,
    )
    resolved_by = q.resolved_by or ""
    has_options = bool(q.options) or _own_choice(q.kind)
    rerun = (
        "Tallenna ratkaisu ajaa muunnoksen heti uudelleen (maksullisen kielimallin kanssa vasta, kun "
        "painat Aja uudelleen ratkaisuin)."
    )
    if q.is_open:
        how = (
            f"Valitse {'laji' if decision_log.is_verbal_question(q.kind) else 'vaihtoehto'} ja laajuus ja paina "
            f"Tallenna ratkaisu. {rerun}"
            if has_options
            else "Tähän kysymykseen ei ole valmiita vaihtoehtoja: tarkista syöte ja aja muunnos uudelleen."
        )
        return QuestionView(
            **base,
            resolver="avoin",
            status="avoin",
            answer="",
            explanation="Avustaja ei voinut ratkaista tätä varmasti. "
            + (
                "Sen suositus on valmiiksi valittuna."
                if q.recommendation
                else "Valitse laji listasta."
                if decision_log.is_verbal_question(q.kind)
                else "Valitse kaavamääräyslaji listasta."
                if has_options and not q.options
                else "Valitse sopiva vaihtoehto."
            ),
            how_to_change=how,
            editable=has_options,
        )
    if resolved_by.startswith("kayttaja"):
        origin_id = re.search(r"\((u\d+)\)", resolved_by)
        if origin_id:
            origin = next((u for u in project.units if u.id == origin_id.group(1)), None)
            origin_name = (
                " ".join(x for x in (origin.letter_code, origin.heading) if x)
                if origin
                else origin_id.group(1)
            )
            explanation = (
                f"Ratkaisit tämän samankaltaiselle merkinnälle {origin_name} laajuudella ”kaikki "
                f"samankaltaiset”: {answer}."
            )
            how = (
                "Voit tallentaa tälle merkinnälle oman ratkaisun, joka ohittaa samankaltaisen merkinnän "
                f"ratkaisun, tai muuttaa ratkaisua merkinnän {origin_name} kortissa. {rerun}"
            )
        else:
            explanation = f"Ratkaisit tämän itse: {answer}."
            how = f"Omat ratkaisusi ovat aina muutettavissa: valitse toinen vaihtoehto ja tallenna, tai poista ratkaisu. {rerun}"
        return QuestionView(
            **base,
            resolver="kayttaja",
            status="ratkaisit itse",
            answer=answer,
            explanation=explanation,
            how_to_change=how,
            editable=has_options,
        )
    if resolved_by == "kielimalli":
        return QuestionView(
            **base,
            resolver="kielimalli",
            status="kielimalli ratkaisi",
            answer=answer,
            explanation=f"Kielimalli ratkaisi tämän: {answer}.",
            how_to_change=f"Voit korvata ratkaisun omallasi: valitse vaihtoehto ja tallenna. {rerun}",
            editable=has_options,
        )
    if resolved_by.startswith("linjaus"):
        policy_id = resolved_by.split()[-1]
        options = options if options is not None else policy_options(kb)
        option = next((o for o in options if o.id == policy_id), None)
        choice = next((c for c in project.policy_choices if c.id == policy_id), None)
        value = choice.option if choice else q.answer or ""
        title = option.title if option else g.policies.get(policy_id, policy_id)
        label = option.label(value) if option else g.option_labels.get(policy_id, {}).get(value, value)
        what = f"Ratkaistu linjauksella {title}: {label}"
        locked = (choice is not None and choice.source == "lukittu") or (option is not None and option.locked)
        if locked:
            reason = lock_text(
                choice.decision if choice and choice.decision else option.decision if option else None
            )
            return QuestionView(
                **{**base, "answer": label},
                resolver="lukittu",
                status="ratkaistu lukitulla linjauksella",
                explanation=f"{what} (lukittu linjaus).",
                how_to_change=f"{reason} Jos ratkaisu ei sovi, ota yhteys linjauksista vastaavaan.",
                editable=False,
                policy_id=policy_id,
                policy_value=value,
            )
        source = (
            " (valitsit tämän tälle muunnokselle)"
            if choice and choice.source == "kayttaja"
            else " (suositeltu oletus)"
        )
        explanation = f"{what}{source}." + (f" {option.explanation}" if option and option.explanation else "")
        if has_options:  # the group's own choice, the policy is the default (K10 Tekstin jako, ADR-0031)
            return QuestionView(
                **{**base, "answer": label},
                resolver="linjaus",
                status="ratkaistu linjauksella",
                explanation=f"{what}{source}: oletus kaikille ryhmille.",
                how_to_change=(
                    "Voit valita tälle ryhmälle toisen vaihtoehdon: valitse se ja paina Tallenna ratkaisu. Teksti "
                    "säilyy merkki merkiltä kummassakin. Kaikkien ryhmien oletus valitaan ikkunassa Asetukset…. "
                    f"{rerun}"
                ),
                editable=True,
                policy_id=policy_id,
                policy_value=value,
            )
        switchable = option is not None and option.changeable
        how = (
            "Linjaus koskee koko muunnosta, ei vain tätä merkintää. Voit vaihtaa sen tästä: valinta tallentuu tämän "
            "muunnoksen linjausvalinnaksi, ja muunnos ajetaan uudelleen. Kaikkien paneelien oletukset valitaan "
            "ikkunassa Asetukset…."
            if switchable
            else "Linjaus koskee koko muunnosta. Siitä on tässä versiossa käytettävissä vain yksi vaihtoehto."
        )
        return QuestionView(
            **{**base, "answer": label},
            resolver="linjaus",
            status="ratkaistu linjauksella",
            explanation=explanation,
            how_to_change=how,
            editable=False,
            policy_id=policy_id,
            policy_switchable=switchable,
            policy_choices=tuple((v, option.label(v)) for v in option.options) if switchable else (),
            policy_value=value,
        )
    if resolved_by.startswith("tila"):
        return QuestionView(
            **base,
            resolver="tila",
            status="ratkaistu tilan mukaan",
            answer=answer,
            explanation=(
                f"Ratkaistu muunnostilan mukaan: voimassa olevan määräyksen teksti säilyy merkki merkiltä, joten {answer.lower()}."
            ),
            how_to_change=(
                "Voimassa olevan määräyksen tekstiä ei muuteta, joten tätä ratkaisua ei voi vaihtaa tässä tilassa. "
                "Jos laadit tekstin uudelleen, valitse Syöte-välilehdellä määräyksen lähteeksi Uusi kaava."
            ),
            editable=False,
        )
    return QuestionView(
        **base,
        resolver="muu",
        status="ratkaistu",
        answer=answer,
        explanation=f"Ratkaistu: {answer}.",
        how_to_change="",
        editable=has_options,
    )


# -- Ryhti JSON view (P1-07) ---------------------------------------------------------------


@dataclass(frozen=True)
class RyhtiView:
    text: str  # JSON as in the exported file ("" when the unit is not exported)
    notes: tuple[str, ...]  # open questions, rule errors, answers waiting for a re-run
    open_questions: int
    included: bool


def _not_exported(unit: SourceUnit) -> str:
    p = unit.proposal
    if p is None:
        return "Yksikköä ei ole vielä muunnettu."
    if p.kind == "ei_maarays":
        return (
            "Avustajan mukaan tämä ei ole kaavamääräys, joten sitä ei viedä Ryhti-JSONiin. Jos se on "
            "määräys, ratkaise tulkintakysymys ja aja muunnos uudelleen."
        )
    if unit.duplicates_of:
        return "Sama merkintä on jo toisella kartalla, joten se viedään vain kerran."
    if p.status == "hylatty":
        return "Ehdotus on hylätty, joten sitä ei viedä."
    return "Ryhmässä ei ole määräyksiä eikä suosituksia, joten sitä ei viedä."


def ryhti_view(
    project: ConversionProject,
    unit_id: str | None = None,
    *,
    decisions: Iterable[Decision] | None = None,
) -> RyhtiView:
    """The Ryhti JSON of one unit or of the whole conversion, made by the exporter (P1-07)."""
    units = project.units if unit_id is None else [project.unit(unit_id)]
    open_here = sum(len(u.proposal.open_questions()) for u in units if u.proposal)
    open_all = sum(len(u.proposal.open_questions()) for u in project.units if u.proposal)
    errors = sum(len(u.proposal.results("virhe")) for u in units if u.proposal)
    notes = []
    if open_all:
        where = f" (tässä yksikössä {open_here})" if unit_id is not None else ""
        notes.append(
            f"Avoimia tulkintakysymyksiä {open_all}{where}: JSON perustuu avustajan suosituksiin, kunnes "
            "ratkaiset kysymykset ja ajat muunnoksen uudelleen."
        )
    else:
        notes.append("Ei avoimia tulkintakysymyksiä.")
    if errors:
        notes.append(
            f"Sääntövirheitä {errors}: Ryhti hylkää ryhmän todennäköisesti, kunnes virhe on korjattu."
        )
    else:  # P2-02: say plainly that nothing blocks Ryhti, and what notes and warnings mean
        warnings = sum(len(u.proposal.results("varoitus")) for u in units if u.proposal)
        remarks = sum(len(u.proposal.results("huomio")) for u in units if u.proposal)
        extra = [f"varoituksia {warnings} (kannattaa tarkistaa)"] if warnings else []
        extra += [f"huomioita {remarks} (tiedoksi, ei korjattavaa)"] if remarks else []
        notes.append(
            "Avustajan tarkistussäännöt: ei virheitä" + (", " + ", ".join(extra) if extra else "") + ". "
            "Ryhdin oman tarkistuksen voit tehdä kohdassa 3 Vienti → Validoi Sykellä."
        )
    conflicts = sum(len(u.proposal.conflicts()) for u in units if u.proposal)
    if conflicts:
        notes.append(
            f"Ryhdin ja koodiston ristiriitoja {conflicts}: Ryhti hyväksyy muodon, jonka koodisto rajaa pois. "
            "JSON on Ryhdin mukainen, eikä ristiriita estä vientiä; katso ehdotuksen kohta Ryhdin ja koodiston "
            "ristiriidat."
        )
    if decisions is not None:
        waiting = pending_decisions(project, decisions)
        if waiting:
            notes.append(
                f"Tallennettuja ratkaisuja, jotka eivät vielä näy JSONissa: {waiting}. Paina Aja uudelleen ratkaisuin."
            )
    edited = [u for u in units if u.proposal and u.proposal.status == "muokattu"]
    if edited:
        notes.append(
            "Käyttäjän versio: JSON on tallentamasi ryhmä."
            if unit_id is not None
            else f"Käyttäjän versioita {len(edited)}: niiden JSON on tallentamasi ryhmä."
        )
    text = ryhti_text(project)
    if unit_id is None:
        notes.append(
            "Sama JSON kuin viedyssä tiedostossa (.ryhti.json): kaavamääräysryhmät ilman kaavan tietoja."
        )
        return RyhtiView(text, tuple(notes), open_here, True)
    whole = json.loads(text)
    unit = units[0]
    key = unit.proposal.key if unit.proposal else None
    groups = whole["planRegulationGroups"] + whole["generalRegulationGroups"]
    group = next(
        (
            x
            for x in groups
            if key and key in (x.get("planRegulationGroupKey"), x.get("generalRegulationGroupKey"))
        ),
        None,
    )
    if group is None:
        return RyhtiView("", (*notes, _not_exported(unit)), open_here, False)
    notes.append("Sama ryhmä kuin viedyssä Ryhti-JSONissa.")
    return RyhtiView(json.dumps(group, ensure_ascii=False, indent=1) + "\n", tuple(notes), open_here, True)
