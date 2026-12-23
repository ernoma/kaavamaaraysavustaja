"""Intermediate model (välimalli) of a conversion project, plan chapter 6.4.

Standard library dataclasses only. A project is saved as JSON (``*.kma.json``); keys are
English like the code (ADR-0003: machine-written files). Codes are always stored as URIs
together with the code list version (CLAUDE.md rule 3).

Round trip: ``ConversionProject.from_dict(project.to_dict()) == project``.
"""

from __future__ import annotations

import dataclasses
import json
import re
import types
import typing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# 2 (version 0.3.4): the user's structure edits (``edits``, ADR-0019). 3 (0.3.5): values that
# are numbers, ranges or periods and regulations added by the user (ADR-0020). 4 (0.4.0): the
# user's version of a group (``versions``), the assistant's proposal kept for comparison and the
# language model's suggestions for an edited group (ADR-0022); the edits of format 2–3 become
# user versions when the file is opened. Older files load.
# 5 (0.5.0, ADR-0024): a rule result has its case (``case``) and, for a Ryhti–code list
# conflict (severity ``ristiriita``), the id of the known conflict (``conflict``).
# 6 (0.6.0, ADR-0025): a plan from spatial data: the layers (``plan_source``), the plan
# information (``plan``) and the plan objects (``features``). Older files load without them.
# 7 (0.7.0, ADR-0025 4B): the dock's plan settings are saved with the layers (``plan_source``:
# ``plan`` = the plan information form and the export coordinate system, ``letter_codes``).
# 8 (0.9.0, ADR-0025 4C): geometry fixes the user approved for the export (``plan_source.
# geometry_fixes``, K-10). Older files load without them.
# 9 (0.10.0): the general regulations of a plan from the boundary layer (``plan_source.boundary.
# general_title_field`` and ``general_text_field``). Older files load without them.
# 10 (0.11.0, ADR-0028): source themes (``plan_source.themes``: name, national planning themes,
# layers with roles), the main theme (``main_theme``, ``main_theme_used``), the general regulation
# group of each theme (``general_themes``), the copies of a plan object (``features[].copies``) and
# the theme projects of a merged plan (``merged_from``, part T3). Older files load as one theme:
# ``themes`` is empty and ``boundary`` and ``layers`` are that theme (:func:`themes_of`).
# 11 (0.12.0, ADR-0028 part T3): what merging theme projects needs without the source layers
# (K-18): the boundary of each theme as read (``plan_source.theme_boundaries``), the geometry, name
# and description of a copy (``features[].copies[]``; geometry only when not the object's), the
# unit of a feature's own text after a K16 merge (``source_unit_id``), the theme project mark
# (``theme_project``, K-19), the theme projects of a merged plan (``merged_from``) with the
# merger's questions (``merge_questions``) and what was copied from the projects
# (``merge_inputs``). Older files load: merging uses the object's geometry for its copies.
# 12 (0.13.0, ADR-0029 part R2): the handover of a theme project to the assembler
# (``plan_source.handover``: time, note, readiness, versions, changed after). Older files load
# without it: a theme project without a handover is *ei luovutettu*.
# 13 (0.13.1, ADR-0029 part R3): the path of a merged theme project relative to the plan's own file
# (``merged_from[].relative``), so a shared folder can be moved or opened under another drive letter.
# Older files load: the absolute path is used.
# 14 (0.14.0, ADR-0030 K-6 a): a user version's letter code of this group only
# (``versions[].letter_code_own``). Older files load: the letter code is the title's.
# 15 (0.14.3, ADR-0030 3.9): the assembler's draft of the feedback to each planner
# (``merged_from[].message``), saved with the assembled plan. Older files load: the field shows the
# text last sent (``<teemaprojekti>.kokoajalta.json``).
# 16 (0.17.0, ADR-0032 part B): the background description of a plan object, shown only in the
# panel (``features[].background``, ``features[].copies[].background``, ``layers[].
# background_field``), and where the national planning themes of a theme came from
# (``themes[].national_from``). Older files load without them.
# 17 (0.17.1, ADR-0032 part C): the planner's draft of the note to the assembler
# (``plan_source.handover_note``), written in the panel before the handover. Older files load: the
# field shows the note of the last handover.
FORMAT_VERSION = 17
PROJECT_SUFFIX = ".kma.json"

# Enumerations are plain strings (Finnish, as shown to the user) to keep the JSON readable.
PLAN_LEVELS = ("yleiskaava", "asemakaava", "maakuntakaava")
MODES = ("vooka", "laadinta")  # VOOKA = source-faithful conversion (ADR-0007), laadinta = drafting
UNIT_KINDS = ("merkinta", "yleismaarays")
GROUP_KINDS = ("kaavakohde", "yleismaarays", "ei_maarays")
GEOMETRIES = ("alue", "viiva", "piste")
CONFIDENCE = ("korkea", "keskitaso", "matala")
METHODS = (
    "vakioluettelo",
    "linjaus",
    "hyvaksytty",
    "sanasto",
    "koodisto",
    "saanto",
    "kielimalli",
    "kayttaja",
)
STATUSES = ("ehdotus", "muokattu", "hyvaksytty", "hylatty")  # muokattu = the user edited the structure
# ristiriita = Ryhti accepts what the national code list rules out (ADR-0024): not an error, a
# warning or a note, and it does not block the export.
# arho = Arho-huomio (ADR-0025): what Arho needs to import the plan (not Ryhti); not an error and
# does not block the export. Only plan-level rules use it.
SEVERITIES = ("virhe", "varoitus", "huomio", "ristiriita", "arho")
CONFLICT = "ristiriita"
ARHO_NOTE = "arho"
FEATURE_TYPES = ("aluevaraus", "osa-alue", "viiva", "piste")  # Arho: kaavakohteen tyyppi (ADR-0025)
EDIT_ACTIONS = ("lisaa_lisatieto", "poista_lisatieto", "lisaa_maarays", "poista_maarays")
GROUP_TYPES = ("aluevaraus", "osa-alue", "viiva", "piste")  # Arho: Kaavamääräysryhmän tyyppi
SUGGESTION_KINDS = ("lisatieto", "sanallisen_laji", "kaavamaarays", "kysymys", "huomautus")
SUGGESTION_STATES = ("avoin", "otettu", "hylatty")


@dataclass(frozen=True)
class CodeRef:
    """A code as URI plus the version of its code list (e.g. ``2025-10-07``)."""

    uri: str
    codelist_version: str | None = None

    @property
    def value(self) -> str:
        return self.uri.rstrip("/").rsplit("/", 1)[-1]

    @property
    def codelist(self) -> str:
        # http://uri.suomi.fi/codelist/rytj/<codelist>/code/<value>
        parts = self.uri.rstrip("/").split("/")
        return parts[-3] if len(parts) >= 3 and parts[-2] == "code" else ""

    @property
    def codelist_uri(self) -> str:
        return self.uri.rsplit("/code/", 1)[0]


@dataclass
class Value:
    """Typed value of a regulation or additional information (Ryhti ``AttributeValue``).

    ``data_type`` uses the Ryhti/Arho enumeration spelling (``LocalizedText``, ``Code``,
    ``PositiveNumeric``, ``PositiveDecimal`` …).
    """

    data_type: str
    text: dict[str, str] | None = None
    number: float | int | None = None  # also the minimum of a range (…Range)
    unit: str | None = None
    code: CodeRef | None = None
    code_title: dict[str, str] | None = None
    number_max: float | int | None = None  # the maximum of a range (…Range)
    begin: str | None = None  # TimePeriodDateOnly: ISO dates
    end: str | None = None


@dataclass
class Rationale:
    """Why a part of the proposal is what it is (plan 6.4/6.9)."""

    claim: str
    method: str
    confidence: str
    quote: str | None = None  # verified substring of the unit text
    reference: str | None = None  # e.g. "Katja liite 4 / yleiskaava / rivi 13"


@dataclass
class AdditionalInfo:
    type: CodeRef
    value: Value | None = None


@dataclass
class Regulation:
    key: str
    type: CodeRef
    value: Value | None = None
    additional_infos: list[AdditionalInfo] = field(default_factory=list)
    verbal_types: list[CodeRef] = field(default_factory=list)
    text_span: tuple[int, int] | None = None  # character span in the unit's normalized text
    rationale: list[Rationale] = field(default_factory=list)


@dataclass
class Recommendation:
    key: str
    text: dict[str, str]
    text_span: tuple[int, int] | None = None
    rationale: list[Rationale] = field(default_factory=list)


@dataclass
class QuestionOption:
    id: str
    description: str
    consequence: str = ""


@dataclass
class InterpretationQuestion:
    """Tulkintakysymys (K1–K15). ``resolved_by`` tells how it was settled, if it was."""

    id: str
    kind: str  # K1 … K15
    question: str
    options: list[QuestionOption] = field(default_factory=list)
    recommendation: str | None = None  # option id
    basis: str = ""
    answer: str | None = None  # chosen option id
    resolved_by: str | None = None  # e.g. "linjaus L-03" or "kayttaja"

    @property
    def is_open(self) -> bool:
        return self.answer is None


@dataclass
class RuleResult:
    rule_id: str
    severity: str
    message: str
    target: str = ""  # e.g. "maaraykset[0].lisatiedot[1]"
    source: str = ""
    ryhti_rules: list[str] = field(default_factory=list)
    case: str = ""  # the case of the check (e.g. laajennuksen_ulkopuolella)
    conflict: str = ""  # severity ristiriita: the known conflict (knowledge/ryhti/ristiriidat.yaml)


def unit_name(unit: SourceUnit) -> str:
    """The letter code and the title of a group: the user never sees the internal id (ADR-0036)."""
    title = " ".join((unit.heading or "").split())
    title = title or ("Yleismääräys" if unit.kind == "yleismaarays" else "nimetön merkintä")
    code = (unit.proposal.letter_code if unit.proposal else None) or unit.letter_code
    return f"{code} {title}" if code else title


def group_name(project: ConversionProject, unit: SourceUnit) -> str:
    """:func:`unit_name`; groups of the same name are told apart by the type of their objects."""
    name = unit_name(unit)
    if sum(1 for u in project.units if unit_name(u) == name) < 2:
        return name
    types = sorted({f.feature_type for f in project.features if unit.id in f.unit_ids()})
    return f"{name} ({', '.join(types)})" if types else name


@dataclass
class GroupProposal:
    key: str
    kind: str
    title: dict[str, str] = field(default_factory=dict)
    letter_code: str | None = None
    geometry_types: list[str] = field(default_factory=list)
    category: str | None = None
    group_number: int | None = None
    color_code: str | None = None
    regulations: list[Regulation] = field(default_factory=list)
    recommendations: list[Recommendation] = field(default_factory=list)
    rationale: list[Rationale] = field(default_factory=list)
    questions: list[InterpretationQuestion] = field(default_factory=list)
    rule_results: list[RuleResult] = field(default_factory=list)
    confidence: str = "matala"
    confidence_basis: str = ""
    status: str = "ehdotus"
    # Language model checks (hybrid conversion): {"malli", "yhtapitava", "hylattyja_lainauksia",
    # "kokonaisvarmuus"}; None for rule-based proposals.
    model_check: dict[str, Any] | None = None

    def open_questions(self) -> list[InterpretationQuestion]:
        return [q for q in self.questions if q.is_open]

    def results(self, severity: str) -> list[RuleResult]:
        return [r for r in self.rule_results if r.severity == severity]

    def conflicts(self) -> list[RuleResult]:
        """Ryhti–code list conflicts (ADR-0024): shown apart from the rule results."""
        return self.results(CONFLICT)

    def checks(self) -> list[RuleResult]:
        """Rule results proper: errors, warnings and notes (no conflicts)."""
        return [r for r in self.rule_results if r.severity != CONFLICT]


@dataclass
class NormalizationChange:
    """One difference between the raw and the normalized text (plan 6.5 step 2)."""

    kind: str  # tavutus, pehmea_tavuviiva, nollaleveä, valilyonti, epailyttava, kaksoistunnus …
    raw: str
    normalized: str
    line: int | None = None  # 1-based line in the input file
    note: str = ""
    needs_confirmation: bool = False
    part: str = "teksti"  # teksti | otsikko | tunnus


@dataclass
class SourceDocument:
    id: str
    title: str
    file: str | None = None
    sha256: str | None = None
    date: str | None = None


@dataclass
class SourcePlan:
    """A plan combined in the source compilation (kooste), e.g. Kantakaupungin yleiskaava 2040."""

    name: str
    date: str | None = None


@dataclass
class ModelSuggestion:
    """A language model suggestion for a group the user edited (ADR-0022).

    The model's answer does not replace the user's version: each difference is shown as a
    suggestion that the user takes into use (``otettu``) or dismisses (``hylatty``) one by one.
    ``lisatieto``: the information ``info`` (with the code ``value``) to the regulation
    ``regulation``; ``sanallisen_laji``: the verbal regulation type ``verbal``; ``kaavamaarays``:
    the regulation ``regulation`` with its ``infos``; ``kysymys``: the interpretation question
    ``question``; ``huomautus``: a note on a conflict (only read).
    """

    id: str
    kind: str  # lisatieto | sanallisen_laji | kaavamaarays | kysymys | huomautus
    text: str  # in plain language
    regulation: CodeRef | None = None
    info: CodeRef | None = None
    value: CodeRef | None = None
    verbal: CodeRef | None = None
    infos: list[AdditionalInfo] = field(default_factory=list)
    question: InterpretationQuestion | None = None
    quote: str | None = None
    state: str = "avoin"
    model: str = ""


@dataclass
class UserVersion:
    """The user's version of a group (ADR-0022): the whole edited group, as Arho saves a group.

    Verbal regulations and recommendations are stored only as spans of the source text
    (``text_span``): the text is always read from the source (R-19). The unit is identified
    by heading and letter code as in :class:`Decision`; ``source_hash`` tells whether the
    source text is still the same (if not, the version is not used automatically) and
    ``proposal_hash`` whether the assistant's proposal has changed since the version was made.
    """

    unit_id: str
    heading: str | None
    letter_code: str | None  # of the source unit (identification)
    source_hash: str
    title: dict[str, str] = field(default_factory=dict)
    group_letter_code: str | None = None  # the letter code of the group (Kirjaintunnus)
    # In a plan: the code is this group's only, not of every group of the title (ADR-0030 K-6 a;
    # format 14). False: the code is in the plan's letter codes of the title.
    letter_code_own: bool = False
    group_type: str = ""  # aluevaraus | osa-alue | viiva | piste ("" = from the geometry)
    geometry_types: list[str] = field(default_factory=list)
    regulations: list[Regulation] = field(default_factory=list)  # in order; verbal text not stored
    recommendation_spans: list[tuple[int, int]] = field(default_factory=list)
    questions: list[InterpretationQuestion] = field(default_factory=list)  # taken from the model
    proposal_hash: str = ""  # the assistant's proposal when the version was saved ("" = unknown)
    changes: list[str] = field(default_factory=list)  # what the user changed, in plain language
    by: str | None = None
    at: str | None = None
    basis: str = ""


@dataclass
class SourceUnit:
    """Määräysyksikkö: a marking with its text, or a general regulation block."""

    id: str
    kind: str
    raw_text: str
    normalized_text: str
    normalization_diff: list[NormalizationChange] = field(default_factory=list)
    heading_raw: str | None = None
    heading: str | None = None
    letter_code_raw: str | None = None
    letter_code: str | None = None
    section_path: list[str] = field(default_factory=list)
    map: str | None = None
    page: int | None = None
    line: int | None = None
    source_plans: list[SourcePlan] = field(default_factory=list)
    geometry_hint: str | None = None
    duplicates_of: str | None = None
    parent_id: str | None = None  # numbered sub-area (K9): the marking it belongs to
    sub_index: str | None = None  # its number in the source ("1", "2" …)
    proposal: GroupProposal | None = None
    # With a user version (ADR-0022): ``proposal`` is the user's, this the assistant's proposal.
    assistant_proposal: GroupProposal | None = None
    suggestions: list[ModelSuggestion] = field(default_factory=list)


@dataclass
class PolicyChoice:
    """Linjausvalinta (ADR-0008): which option of a policy decision this conversion uses."""

    id: str  # L-01 …
    option: str
    source: str  # oletus | kayttaja | lukittu
    policy_version: int
    title: str = ""
    decision: dict[str, Any] | None = None  # set when the policy is locked


@dataclass
class Decision:
    """The user's answer to an interpretation question (plan 6.10, ADR-0014).

    ``scope`` ``merkinta`` = this unit only, ``projekti`` = all similar units of the project.
    ``kind``, ``heading`` and ``letter_code`` identify the unit when the project is re-run
    and the unit ids change.
    """

    question_id: str
    unit_id: str
    option: str
    scope: str = "merkinta"  # merkinta | projekti
    by: str | None = None
    at: str | None = None
    basis: str = ""
    kind: str = ""  # K1 … K15
    heading: str | None = None
    letter_code: str | None = None


@dataclass
class StructureEdit:
    """The user's change to the structure of a group (ADR-0019, feedback P3-01).

    ``lisaa_lisatieto`` adds the additional information ``info`` to the regulation
    ``regulation`` of the group (None = the group's main regulation): with the code ``value``
    when the information type takes a code (e.g. kayttotarkoituskohdistus → a regulation type)
    or with ``amount`` when it takes a number, a range or a period (ADR-0020);
    ``poista_lisatieto`` removes it. ``lisaa_maarays`` / ``poista_maarays`` add or remove the
    regulation ``regulation`` itself (``info`` is None). Codes are URIs with the code list
    version. ``heading`` and ``letter_code`` identify the unit on re-runs, as in :class:`Decision`.
    """

    action: str  # lisaa_lisatieto | poista_lisatieto | lisaa_maarays | poista_maarays
    info: CodeRef | None
    unit_id: str
    value: CodeRef | None = None
    regulation: CodeRef | None = None  # None = the main regulation of the group
    amount: Value | None = None  # a number, range or period (not a code)
    heading: str | None = None
    letter_code: str | None = None
    by: str | None = None
    at: str | None = None
    basis: str = ""


@dataclass
class Provenance:
    step: str  # e.g. saantopohjainen, kielimalli
    tool_version: str
    at: str
    knowledge_version: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class Meta:
    plan_level: str = "yleiskaava"
    mode: str = "vooka"
    language: str = "fin"
    title: str = ""
    map: str | None = None
    source_plans: list[SourcePlan] = field(default_factory=list)
    knowledge_version: str = ""
    codelist_versions: dict[str, str] = field(default_factory=dict)
    rules_version: str | None = None
    policy_version: str | None = None
    assistant_version: str = ""


# --------------------------------------------------------------------------------------
# A plan from spatial data (ADR-0025)


_CONNECTION = re.compile(r"(^|[\s:])(dbname|service|table)=")
_CREDENTIALS = re.compile(r"\s*\b(user|username|password)=('(?:[^'\\]|\\.)*'|\S+)")


def without_credentials(path: str) -> str:
    """A database connection string without the user name and the password (CLAUDE.md rule 7):
    0.15.0–0.15.1 saved a PostGIS layer's source as QGIS gave it (T-56). A file path as such."""
    if not path or not _CONNECTION.search(path):
        return path
    return _CREDENTIALS.sub("", path).strip()


@dataclass
class BoundarySource:
    """The layer of the plan boundary (aluerajaus) and its fields.

    The general regulations of the plan come from its title and text fields (one general
    regulation group). ``None`` = guess the field from its name, ``""`` = none chosen."""

    path: str
    layer: str | None = None
    name_field: str | None = None
    number_field: str | None = None
    general_title_field: str | None = None
    general_text_field: str | None = None

    def __post_init__(self) -> None:
        self.path = without_credentials(self.path)


@dataclass
class LayerSource:
    """A layer of plan objects: its feature type (aluevaraus, osa-alue, viiva, piste) and fields.

    Only the title field is required. ``name_field`` and ``background_field`` (the description
    shown only in the panel, not exported; ADR-0032): ``None`` = guess the field from its name,
    ``""`` = none chosen. ``description_field`` is the description of the object in Ryhti.
    ``role`` (ADR-0028) is the role of the layer in its theme (aluevaraukset, taydentavat, viivat,
    pisteet); it sets the feature type. "" = the feature type as given (one-theme data)."""

    path: str
    layer: str | None = None
    feature_type: str = ""
    title_field: str = ""
    text_field: str | None = None
    letter_code_field: str | None = None
    name_field: str | None = None
    description_field: str | None = None
    role: str = ""
    background_field: str | None = None

    def __post_init__(self) -> None:
        self.path = without_credentials(self.path)


@dataclass
class ThemeSource:
    """A source theme (aineiston teema, ADR-0028): a theme map of the data with its boundary and
    layers, and the national planning themes (koodisto kaavoitusteema) it stands for (zero or
    more; K-1, K-9). Not the same as a national planning theme. ``national_from``: ``nimi`` = the
    national themes were inferred from the name, ``kayttaja`` = the user's choice (also an empty
    one, which is not inferred again), "" = not known (older projects, settings files)."""

    name: str
    national_themes: list[CodeRef] = field(default_factory=list)
    boundary: BoundarySource | None = None
    layers: list[LayerSource] = field(default_factory=list)
    national_from: str = ""


@dataclass
class MergedProject:
    """A theme project merged into this plan (ADR-0028, part T3): the file, its checksum, its
    themes and when it was saved, and the versions it was made with. ``relative`` (format 13):
    the path relative to the merged plan's file when on the same drive (ADR-0029, R3).
    ``message`` (format 15): the assembler's feedback to the planner of this theme project, kept
    with the plan until it is sent and after (ADR-0030 3.9)."""

    file: str
    sha256: str
    themes: list[str] = field(default_factory=list)
    saved: str | None = None
    tool_version: str = ""
    knowledge_version: str = ""
    format_version: int = 0
    relative: str = ""
    message: str = ""


@dataclass
class Handover:
    """The planner's record that a theme project is ready to merge (ADR-0029, K-9): when, a note
    to the assembler, the readiness list as it was (lines with ✔, ⚠, ✖ or –) and the versions.
    ``changed_after``: the project was saved again after the handover without a new one (the
    assembler sees it as unfinished). No name of the author (privacy, plan chapter 3)."""

    time: str
    note: str = ""
    readiness: list[str] = field(default_factory=list)
    tool_version: str = ""
    knowledge_version: str = ""
    changed_after: bool = False


# --------------------------------------------------------------------------------------
# Feedback to a theme project (ADR-0029 part R4, ADR-0030 K-7 a): its own file next to the theme
# project (``<teemaprojekti>.kokoajalta.json``; until 0.14.1 ``.palaute.json``, still read), not
# part of the conversion project (its format is not FORMAT_VERSION). Version 1 (0.13.2): the tool's
# findings; 2 (0.14.2): also the assembler's own text to the planner (``message``).
FEEDBACK_SUFFIX = ".kokoajalta.json"
OLD_FEEDBACK_SUFFIX = ".palaute.json"
FEEDBACK_FORMAT_VERSION = 2
FEEDBACK_KINDS = ("saanto", "geometria", "kirjaintunnus", "kansallinen", "kortti", "korjaus")


@dataclass
class FeedbackTarget:
    """A source feature as the planner has it: the theme (its name in the theme project, "" =
    unnamed), the layer (the table, else the file name) and the fid. Not the keys of the
    assembled plan, which the planner never sees."""

    theme: str
    layer: str
    fid: int | str


@dataclass
class FeedbackItem:
    """One finding of the assembler for one theme project: ``kind`` one of FEEDBACK_KINDS,
    ``severity`` virhe, varoitus or huomio, the text in plain language, the rule, the group
    (title and letter code) and theme it concerns, and the project's features it concerns."""

    kind: str
    severity: str
    text: str
    rule_id: str = ""
    group: str = ""
    theme: str = ""
    features: list[FeedbackTarget] = field(default_factory=list)


@dataclass
class Feedback:
    """What the assembler sends to one theme project (K-5 a): a snapshot, the next replaces it.
    ``message`` is the assembler's own text to the planner (*Palaute kaavasuunnittelijalle*,
    format 2), ``items`` the tool's findings (*havainnot*). ``handover`` is the time of the theme
    project's handover the assembled plan was made of ("" = none), ``plan_file`` the assembled
    plan's file ("" = not saved). No name of the author (privacy, plan chapter 3)."""

    project: str
    created: str
    plan_file: str = ""
    handover: str = ""
    tool_version: str = ""
    knowledge_version: str = ""
    items: list[FeedbackItem] = field(default_factory=list)
    message: str = ""
    format_version: int = FEEDBACK_FORMAT_VERSION

    def to_json(self) -> str:
        return json.dumps(_to_plain(self), ensure_ascii=False, indent=1) + "\n"

    @classmethod
    def from_json(cls, text: str) -> Feedback:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("Palautetiedosto ei ole JSON-olio.")
        version = data.get("format_version", FEEDBACK_FORMAT_VERSION)
        if not isinstance(version, int) or version > FEEDBACK_FORMAT_VERSION:
            raise ValueError(
                f"Palautetiedoston muoto {version} on uudempi kuin tämä versio tukee ({FEEDBACK_FORMAT_VERSION})"
            )
        item = _from_plain(cls, data)
        item.format_version = FEEDBACK_FORMAT_VERSION  # version 1 is version 2 without a message
        return item


@dataclass
class ThemeBoundary:
    """The boundary of a source theme as read (ADR-0028, part T3): the plan name and number, the
    geometry (GeoJSON in ``srid``) and the general regulations of its fields, so that theme
    projects merge without their layers (K-18)."""

    name: str | None = None
    number: str | None = None
    geometry: dict[str, Any] | None = None
    srid: str = ""
    general_title: str | None = None
    general_text: str | None = None


@dataclass
class PlanSource:
    """The layers of a plan, saved in the project (not in the QGIS project) so that the command
    line can run the same.

    ``themes`` (ADR-0028): the source themes. Empty = one theme, whose boundary and layers are
    ``boundary`` and ``layers`` (projects before format 10 and the dock before part T2); use
    :func:`themes_of`."""

    boundary: BoundarySource | None = None
    layers: list[LayerSource] = field(default_factory=list)
    # The plan information as given (``kaava`` of the settings: name, plan type, scale, export
    # coordinate system …) and the letter codes by folded title for groups without one (4B).
    plan: dict[str, Any] = field(default_factory=dict)
    letter_codes: dict[str, str] = field(default_factory=dict)
    # Fixes of invalid geometries the user approved for the export (4C, K-10); the source layer
    # is not changed.
    geometry_fixes: list[GeometryFix] = field(default_factory=list)
    themes: list[ThemeSource] = field(default_factory=list)
    main_theme: str = ""  # the user's choice (K-2); "" = inferred from the data
    main_theme_used: str = ""  # the main theme of the last build (chosen or inferred)
    general_themes: dict[str, str] = field(default_factory=dict)  # general unit id → theme name
    # Part T3: the boundaries of the themes as read (theme name → boundary; "" = one-theme data),
    # the theme project mark (its export is a theme extract, K-19), the theme projects of a merged
    # plan, the merger's questions (the answers are in the decision log) and the hashes of the
    # decisions and versions copied from the projects (the merger's own are kept on an update).
    theme_boundaries: dict[str, ThemeBoundary] = field(default_factory=dict)
    theme_project: bool = False
    merged_from: list[MergedProject] = field(default_factory=list)
    merge_questions: list[InterpretationQuestion] = field(default_factory=list)
    merge_inputs: list[str] = field(default_factory=list)
    handover: Handover | None = None  # format 12 (ADR-0029): a theme project handed over
    handover_note: str | None = None  # format 17: the draft note; None = that of the handover


def themes_of(source: PlanSource | None) -> list[ThemeSource]:
    """The source themes: ``source.themes`` or, when empty, one unnamed theme of ``boundary`` and
    ``layers`` (one-theme data, older projects)."""
    if source is None:
        return []
    if source.themes:
        return source.themes
    if source.boundary is None and not source.layers:
        return []
    return [ThemeSource("", [], source.boundary, source.layers)]


@dataclass
class GeometryFix:
    """An approved fix of an invalid geometry (``QgsGeometry.makeValid`` in QGIS, K-10).

    Applies to the export only while the source geometry is the same (``source_sha``: sha256 of
    the cleaned source geometry, ``core.geometry.geometry_sha``); otherwise it has expired and is
    asked again. ``geometry`` is GeoJSON in the export coordinate system."""

    key: str  # planObjectKey
    source_sha: str
    geometry: dict[str, Any]
    area_before: float | None = None
    area_after: float | None = None
    parts_before: int = 1
    parts_after: int = 1


@dataclass
class PlanInfo:
    """The plan information (Ryhti ``Plan``). Codes are URIs; the plan type is a code of
    RY_Kaavalaji with its code list version. ``srid`` is the coordinate system of the export."""

    name: str = ""
    number: str | None = None
    key: str = ""
    plan_type: CodeRef | None = None
    lifecycle: str = ""
    legal_effect: str | None = None
    scale: int | None = None
    description: str = ""
    underground: str = ""
    municipality: str = ""
    srid: str = ""
    boundary: dict[str, Any] | None = None  # GeoJSON in ``srid``
    boundary_srid: str = ""


@dataclass
class FeatureCopy:
    """Another source feature of the same plan object (ADR-0028): the same feature type and the
    same geometry on the layer of another theme. ``unit_id`` is the unit of its own title and
    text (the same as the object's unless they differ, K-4)."""

    theme: str
    layer: str
    fid: int | str
    unit_id: str | None = None
    # Format 11 (merging without layers, K-18): the copy's own geometry when it is not exactly the
    # object's (None = the same), its name and description, and the unit of its own text when a
    # K16 merge gave it another (None = ``unit_id``).
    geometry: dict[str, Any] | None = None
    name: str | None = None
    description: str | None = None
    source_unit_id: str | None = None
    background: str | None = None  # format 16: only shown in the panel


@dataclass
class PlanFeature:
    """A plan object (kaavakohde): one source feature, possibly of many parts (K-9).

    ``geometry`` is GeoJSON in ``srid``; ``unit_id`` is the unit whose group the object gets
    (None = no group, an error). ``key`` is the persistent ``planObjectKey``. With themes
    (ADR-0028) ``layer`` and ``fid`` are the canonical source, ``theme`` its theme and ``copies``
    the other sources of the same object."""

    layer: str
    fid: int | str
    feature_type: str
    geometry: dict[str, Any]
    srid: str
    key: str = ""
    unit_id: str | None = None
    title: str | None = None
    name: str | None = None
    description: str | None = None
    theme: str = ""
    copies: list[FeatureCopy] = field(default_factory=list)
    source_unit_id: str | None = None  # the unit of its own text after a K16 merge (format 11)
    background: str | None = None  # format 16: a description that is not binding nor exported

    def unit_ids(self) -> list[str]:
        """The units (groups) of the object: its own and those of copies with another title or
        text (K-4), in order, without repeats."""
        found = [self.unit_id] if self.unit_id else []
        for copy in self.copies:
            if copy.unit_id and copy.unit_id not in found:
                found.append(copy.unit_id)
        return found

    def sources(self) -> list[tuple[str, int | str]]:
        """(layer, fid) of every source of the object: the canonical one and the copies."""
        return [(self.layer, self.fid), *((c.layer, c.fid) for c in self.copies)]


@dataclass
class ConversionProject:
    meta: Meta = field(default_factory=Meta)
    sources: list[SourceDocument] = field(default_factory=list)
    units: list[SourceUnit] = field(default_factory=list)
    policy_choices: list[PolicyChoice] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)
    edits: list[StructureEdit] = field(default_factory=list)  # format 2–3 only (become versions)
    versions: list[UserVersion] = field(default_factory=list)  # the user's versions (ADR-0022)
    provenance: list[Provenance] = field(default_factory=list)
    plan_source: PlanSource | None = None  # a plan from spatial data (ADR-0025)
    plan: PlanInfo | None = None
    features: list[PlanFeature] = field(default_factory=list)
    format_version: int = FORMAT_VERSION

    # -- convenience ------------------------------------------------------------------

    def policy(self, policy_id: str) -> str | None:
        for choice in self.policy_choices:
            if choice.id == policy_id:
                return choice.option
        return None

    def unit(self, unit_id: str) -> SourceUnit:
        for unit in self.units:
            if unit.id == unit_id:
                return unit
        raise KeyError(unit_id)

    # -- serialization ----------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return _to_plain(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ConversionProject:
        version = data.get("format_version", FORMAT_VERSION)
        if version > FORMAT_VERSION:
            raise ValueError(
                f"Muunnosprojektin muoto {version} on uudempi kuin tämä versio tukee ({FORMAT_VERSION})"
            )
        project = _from_plain(cls, data)
        if version < 4:
            from kaavamaaraysavustaja.core.versions import migrate_edits

            migrate_edits(project)
        return project

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=1) + "\n"

    @classmethod
    def from_json(cls, text: str) -> ConversionProject:
        return cls.from_dict(json.loads(text))

    def save(self, path: Path) -> None:
        path.write_text(self.to_json(), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> ConversionProject:
        return cls.from_json(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------------------
# Generic (de)serialization for the dataclasses above


def _to_plain(obj: Any) -> Any:
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: _to_plain(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if isinstance(obj, (list, tuple)):
        return [_to_plain(item) for item in obj]
    if isinstance(obj, dict):
        return {key: _to_plain(value) for key, value in obj.items()}
    return obj


_HINTS: dict[type, dict[str, Any]] = {}


def _hints(cls: type) -> dict[str, Any]:
    if cls not in _HINTS:
        _HINTS[cls] = typing.get_type_hints(cls)
    return _HINTS[cls]


def _from_plain(tp: Any, data: Any) -> Any:
    if data is None:
        return None
    origin = typing.get_origin(tp)
    if origin in (typing.Union, types.UnionType):
        options = [arg for arg in typing.get_args(tp) if arg is not type(None)]
        return _from_plain(options[0], data) if len(options) == 1 else data
    if origin is list:
        (item,) = typing.get_args(tp)
        return [_from_plain(item, value) for value in data]
    if origin is tuple:
        return tuple(data)
    if origin is dict:
        _, item = typing.get_args(tp)
        return {key: _from_plain(item, value) for key, value in data.items()}
    if dataclasses.is_dataclass(tp):
        hints = _hints(tp)
        known = {f.name for f in dataclasses.fields(tp)}
        unknown = set(data) - known
        if unknown:
            raise ValueError(f"{tp.__name__}: tuntemattomat kentät {sorted(unknown)}")
        return tp(**{name: _from_plain(hints[name], value) for name, value in data.items()})
    return data
