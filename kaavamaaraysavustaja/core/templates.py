"""Plan object templates (kaavakohdepohjat) in Arho's format (ADR-0026).

A template is a plan object without geometry: feature type (Arho's object layer), underground
status, name, description and one or more regulation groups, embedded whole. Templates are kept
in an Arho plan object library (YAML, ``format_version: 2``, ``library_type: plan_object``),
which is their only storage: the conversion project does not change.

- Reading (:func:`load_library`, :func:`load_groups`) goes through :mod:`core.arho_library`.
  Fields the assistant does not know are kept, and a template or group that is not changed is
  written back as it was read (K-4).
- Templates from a conversion (:func:`templates_from_project`): one per (feature type, group),
  named by letter code and title (K-7, K-8).
- Checks (:func:`check_library`): the group rules as in a conversion, and for each template the
  plan-level rules R-23, R-24, R-26 and R-29 as for one plan object with several groups, plus the
  template rules R-30 and R-31 (``rules_v1.yaml``, ``pohjien_saannot``). A code missing from the knowledge
  base blocks saving always, because Arho then refuses the whole library.
- Syke: :func:`synthetic_plan` makes a synthetic plan with one object per template.

The feature types and Arho's layer names are data (``rules_v1.yaml``, ``arho``).
"""

from __future__ import annotations

import copy
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kaavamaaraysavustaja import __version__
from kaavamaaraysavustaja.core import arho_library as reader
from kaavamaaraysavustaja.core.model import (
    FEATURE_TYPES,
    ConversionProject,
    GroupProposal,
    RuleResult,
    SourceUnit,
)
from kaavamaaraysavustaja.core.rules.checks import MAIN_USE, SUB_AREA, all_codes, info_values
from kaavamaaraysavustaja.exporters import arho_yaml
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

UNDERGROUND = "RY_MaanalaisuudenLaji"
TEMPLATE_MODE = "laadinta"  # the source-text rule R-19 needs the source unit; templates keep text as read
ERROR = "virhe"
INNER_POSITIONS = 12  # synthetic plan: offsets 0–55 m keep a 100 m square or a 120 m line inside 200 m


class TemplateError(ValueError):
    """A template or library cannot be made or saved as asked."""


# --------------------------------------------------------------------------------------
# Model


@dataclass
class TemplateGroup:
    """A regulation group inside a template. ``raw`` and ``snapshot`` are set when the group was
    read from a file: the group is unchanged while it writes to ``snapshot``."""

    proposal: GroupProposal
    source: str = ""  # "kirjasto" or the unit id of a conversion
    raw: dict[str, Any] | None = None
    snapshot: dict[str, Any] | None = None
    problems: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return group_label(self.proposal)

    @property
    def changed(self) -> bool:
        return self.raw is None or arho_yaml.template_group_dict(self.proposal) != self.snapshot


@dataclass
class PlanObjectTemplate:
    name: dict[str, str]
    feature_type: str  # aluevaraus | osa-alue | viiva | piste ("" = Arho's layer is unknown)
    layer_name: str  # Arho's object layer (Aluevaraus, Osa-alue, Viivat, Pisteet)
    underground: str  # code value of RY_MaanalaisuudenLaji
    description: dict[str, str] = field(default_factory=dict)
    groups: list[TemplateGroup] = field(default_factory=list)
    raw: dict[str, Any] | None = None
    snapshot: dict[str, Any] | None = None
    problems: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return self.name.get("fin") or next(iter(self.name.values()), "") or "(nimetön pohja)"

    def head(self) -> dict[str, Any]:
        return arho_yaml.template_head(self.underground, self.layer_name, self.name, self.description)

    @property
    def changed(self) -> bool:
        if self.raw is None or self.head() != self.snapshot:
            return True
        raw_groups = self.raw.get("regulation_groups") or []
        return len(raw_groups) != len(self.groups) or any(
            g.changed or g.raw is not raw for g, raw in zip(self.groups, raw_groups, strict=False)
        )


@dataclass
class TemplateLibrary:
    name: str
    version: int | None = None
    description: str = ""
    templates: list[PlanObjectTemplate] = field(default_factory=list)
    raw: dict[str, Any] | None = None
    path: str | None = None
    notes: list[str] = field(default_factory=list)  # what the reading or making tells the user


def group_label(proposal: GroupProposal) -> str:
    """``TP Työpaikkojen alue`` (K-8)."""
    title = proposal.title.get("fin") or next(iter(proposal.title.values()), "")
    return " ".join(x for x in (proposal.letter_code, title) if x) or proposal.key


def layer_names(kb: KnowledgeBase) -> dict[str, str]:
    """Feature type → Arho's object layer (``rules_v1.yaml``, ``arho.kohdetasot``)."""
    names = ((kb.rules or {}).get("arho") or {}).get("kohdetasot") or {}
    missing = [t for t in FEATURE_TYPES if t not in names]
    if missing:
        raise TemplateError(f"Tietopohjasta puuttuvat Arhon kohdetasot: {', '.join(missing)}.")
    return {str(k): str(v) for k, v in names.items()}


def default_underground(kb: KnowledgeBase) -> str:
    return str(((kb.rules or {}).get("arho") or {}).get("maanalaisuus_oletus") or "")


def set_feature_type(kb: KnowledgeBase, template: PlanObjectTemplate, feature_type: str) -> None:
    names = layer_names(kb)
    if feature_type not in names:
        raise TemplateError(f"Tuntematon kohdetyyppi {feature_type!r}; valitse {', '.join(names)}.")
    template.feature_type = feature_type
    template.layer_name = names[feature_type]


def new_template(
    kb: KnowledgeBase,
    name: str,
    feature_type: str,
    groups: list[GroupProposal],
    *,
    source: str = "",
    underground: str | None = None,
    description: str = "",
) -> PlanObjectTemplate:
    template = PlanObjectTemplate(
        name={"fin": name},
        feature_type="",
        layer_name="",
        underground=underground or default_underground(kb),
        description={"fin": description} if description else {},
        groups=[TemplateGroup(copy.deepcopy(g), source) for g in groups],
    )
    set_feature_type(kb, template, feature_type)
    return template


def new_library(name: str, description: str = "") -> TemplateLibrary:
    return TemplateLibrary(name=name, version=None, description=description)


# --------------------------------------------------------------------------------------
# Reading


def _group(kb: KnowledgeBase, data: Any, seed: str, where: str, source: str) -> TemplateGroup:
    read = reader.group_from(kb, data, seed, where)
    return TemplateGroup(
        read.proposal,
        source,
        read.raw if isinstance(data, dict) else None,
        arho_yaml.template_group_dict(read.proposal) if isinstance(data, dict) else None,
        read.problems,
    )


def head_problems(kb: KnowledgeBase, template: PlanObjectTemplate) -> list[str]:
    """An unknown object layer or underground status, from the template as it is now: fixing
    them in the dock removes the block (they are not stored when reading)."""
    where = template.label
    found = []
    if not template.feature_type:
        found.append(
            f"{where}: kohdetaso {template.layer_name or '(puuttuu)'} ei ole Arhon kaavakohdetaso "
            f"({', '.join(layer_names(kb).values())})."
        )
    if not template.underground:
        found.append(f"{where}: maanalaisuus (type_of_underground) puuttuu; Arho vaatii sen tallentaessaan.")
    elif kb.code(UNDERGROUND, template.underground) is None:
        found.append(
            f"{where}: maanalaisuuden koodia {template.underground} ei ole koodistossa {UNDERGROUND}."
        )
    return found


def template_from_dict(kb: KnowledgeBase, data: Any, seed: str) -> PlanObjectTemplate:
    raw = data if isinstance(data, dict) else {}
    by_layer = {v: k for k, v in layer_names(kb).items()}
    name = reader.localized(raw.get("name"))
    where = name.get("fin") or seed
    problems = [] if isinstance(data, dict) else [f"{where}: pohja ei ole avain–arvo-pareja."]
    layer = str(raw.get("layer_name") or "")
    feature_type = by_layer.get(layer, "")
    underground = str(raw.get("type_of_underground") or "")
    groups = [
        _group(kb, item, f"{seed}/g{n}", f"{where}, ryhmä {n}", "kirjasto")
        for n, item in enumerate(raw.get("regulation_groups") or [], 1)
    ]
    template = PlanObjectTemplate(
        name=name,
        feature_type=feature_type,
        layer_name=layer,
        underground=underground,
        description=reader.localized(raw.get("description")),
        groups=groups,
        raw=raw if isinstance(data, dict) else None,
        problems=problems,
    )
    if isinstance(data, dict):
        template.snapshot = template.head()
    return template


def load_library(kb: KnowledgeBase, path: Path) -> TemplateLibrary:
    """A plan object library (formats 1 and 2). A regulation group library is refused with a
    message: its groups are read with :func:`load_groups`."""
    data = reader.read_file(path)
    kind = reader.library_type(data)
    if kind != reader.PLAN_OBJECT:
        raise reader.LibraryError(
            f"Tiedosto on {reader.LIBRARY_TYPES[kind]}, ei kaavakohdepohjakirjasto: sen ryhmiä voi "
            "lisätä pohjiin (load_groups)."
        )
    seed = f"{path.name}/{data.get('name', '')}"
    templates = [
        template_from_dict(kb, item, f"{seed}/{n}")
        for n, item in enumerate(data.get("plan_objects") or [], 1)
    ]
    version = data.get("version")
    return TemplateLibrary(
        name=str(data.get("name") or path.stem),
        version=version if isinstance(version, int) else None,
        description=str(data.get("description") or ""),
        templates=templates,
        raw=data,
        path=str(path),
    )


def load_groups(kb: KnowledgeBase, path: Path) -> list[TemplateGroup]:
    """The groups of either library type, to be added to templates."""
    data = reader.read_file(path)
    kind = reader.library_type(data)
    seed = f"{path.name}/{data.get('name', '')}"
    if kind == reader.REGULATION_GROUP:
        items = list(enumerate(data.get("plan_regulation_groups") or [], 1))
        return [_group(kb, item, f"{seed}/{n}", f"ryhmä {n}", "kirjasto") for n, item in items]
    return [
        group
        for n, item in enumerate(data.get("plan_objects") or [], 1)
        for group in template_from_dict(kb, item, f"{seed}/{n}").groups
    ]


# --------------------------------------------------------------------------------------
# Writing (unchanged templates and groups as read; unknown fields kept, K-4)


def _group_out(group: TemplateGroup) -> dict[str, Any]:
    fresh = arho_yaml.template_group_dict(group.proposal)
    if group.raw is None:
        return fresh
    if fresh == group.snapshot:
        return group.raw
    raw_regulations = group.raw.get("plan_regulations") or []
    for n, regulation in enumerate(fresh.get("plan_regulations") or []):
        if n < len(raw_regulations) and isinstance(raw_regulations[n], dict):
            if raw_regulations[n].get("regulation_code") == regulation.get("regulation_code"):
                regulation.update(reader.unknown_keys(raw_regulations[n], reader.REGULATION_KEYS))
    return {**fresh, **reader.unknown_keys(group.raw, reader.GROUP_KEYS)}


def template_out(template: PlanObjectTemplate) -> dict[str, Any]:
    if template.raw is not None and not template.changed:
        return template.raw
    extra = reader.unknown_keys(template.raw or {}, reader.TEMPLATE_KEYS)
    return arho_yaml.clean(
        {**template.head(), "regulation_groups": [_group_out(g) for g in template.groups], **extra}
    )


def library_changed(library: TemplateLibrary, templates: list[PlanObjectTemplate]) -> bool:
    raw = library.raw
    if raw is None:
        return True
    return (
        str(raw.get("name") or "") != library.name
        or str(raw.get("description") or "") != library.description
        or [template_out(t) for t in templates] != (raw.get("plan_objects") or [])
    )


def library_data(
    library: TemplateLibrary, templates: list[PlanObjectTemplate] | None = None
) -> dict[str, Any]:
    """The library dict to write; the version grows by one when a library read from a file
    changed (a new library is version 1)."""
    chosen = library.templates if templates is None else templates
    if library.raw is None:
        version: int | None = library.version or 1
    elif library_changed(library, chosen):
        version = (library.version or 0) + 1
    else:
        version = library.version
    extra = reader.unknown_keys(library.raw or {}, {*reader.LIBRARY_KEYS, "plan_objects"})
    return arho_yaml.plan_object_library(
        library.name, version, library.description, [template_out(t) for t in chosen], extra
    )


# --------------------------------------------------------------------------------------
# Templates from a conversion (K-7, K-8)


def template_units(project: ConversionProject) -> list[SourceUnit]:
    """The plan object groups of a conversion that can become templates. As the exported groups
    (no duplicates, no rejected groups), but also a group without any regulation yet (e.g. its
    regulation type is still a question): it is offered as incomplete, not left out unseen."""
    return [
        u
        for u in project.units
        if u.proposal is not None
        and u.proposal.kind == "kaavakohde"
        and u.duplicates_of is None
        and u.proposal.status != "hylatty"
    ]


def is_empty(proposal: GroupProposal) -> bool:
    """No regulation and no recommendation (Ryhti rejects such a group, R-09)."""
    return not (proposal.regulations or proposal.recommendations)


def _types_of(project: ConversionProject, unit: SourceUnit) -> list[str]:
    if project.features:
        found = {f.feature_type for f in project.features if f.unit_id == unit.id}
        return [t for t in FEATURE_TYPES if t in found]
    from kaavamaaraysavustaja.core.editor import saved_type

    kind = saved_type(project, unit)
    if not kind and unit.proposal is not None:
        infos = {i for r in unit.proposal.regulations for i in info_values(r)}
        kind = "aluevaraus" if MAIN_USE in infos else "osa-alue" if SUB_AREA in infos else ""
    return [kind] if kind else []


def templates_from_project(
    kb: KnowledgeBase, project: ConversionProject, *, include_incomplete: bool = False
) -> tuple[list[PlanObjectTemplate], list[str]]:
    """(templates, notes): one template per (feature type, group) of a conversion. Groups with
    rule errors or without regulations only with ``include_incomplete`` (K-5)."""
    templates, notes = [], []
    for unit in template_units(project):
        proposal = unit.proposal
        label = group_label(proposal)
        if not include_incomplete and (proposal.results(ERROR) or is_empty(proposal)):
            why = (
                "ryhmässä ei ole vielä kaavamääräyksiä"
                if is_empty(proposal)
                else "ryhmässä on sääntövirheitä"
            )
            notes.append(f"{label}: ei pohjaa, koska {why} ({unit.id}).")
            continue
        kinds = _types_of(project, unit)
        if not kinds:
            notes.append(
                f"{label}: ei pohjaa, koska kohdetyyppiä ei voi päätellä"
                + (" (ryhmällä ei ole kaavakohdetta)." if project.features else " (geometria puuttuu).")
            )
            continue
        for kind in kinds:
            templates.append(new_template(kb, label, kind, [proposal], source=unit.id))
    general = [u for u in project.units if u.proposal is not None and u.proposal.kind == "yleismaarays"]
    if general:
        notes.append(
            f"Yleismääräysryhmät ({len(general)}) eivät tule pohjiin: Arhon kirjastoissa ei ole yleismääräyksiä, "
            "vaan ne annetaan kaavalle."
        )
    return templates, notes


def library_description(kb: KnowledgeBase, what: str) -> str:
    return f"Kaavamääräysavustaja {__version__} · tietopohja {kb.version} · {what}"


def library_from_project(
    kb: KnowledgeBase,
    project: ConversionProject,
    *,
    name: str | None = None,
    include_incomplete: bool = False,
) -> TemplateLibrary:
    templates, notes = templates_from_project(kb, project, include_incomplete=include_incomplete)
    title = project.plan.name if project.plan and project.plan.name else project.meta.title
    library = new_library(
        name or f"{title} (kaavakohdepohjat)",
        library_description(kb, f"pohjat muunnoksesta {title}, tarkistamaton"),
    )
    library.templates = templates
    library.notes = notes
    return library


# --------------------------------------------------------------------------------------
# Checks


@dataclass
class TemplateCheck:
    template: PlanObjectTemplate
    results: list[RuleResult] = field(default_factory=list)
    blocking: list[str] = field(default_factory=list)  # never saved: Arho would refuse the library

    @property
    def errors(self) -> list[RuleResult]:
        return [r for r in self.results if r.severity == ERROR]

    def savable(self, include_incomplete: bool = False) -> bool:
        return not self.blocking and (include_incomplete or not self.errors)


def _rules(kb: KnowledgeBase) -> dict[str, dict[str, Any]]:
    rules = (kb.rules or {}).get("kaavan_saannot") or []
    rules = [*rules, *((kb.rules or {}).get("pohjien_saannot") or [])]
    return {r["tunnus"]: r for r in rules}


def _result(rule: dict[str, Any], message: str, target: str, case: str = "") -> RuleResult:
    return RuleResult(
        rule_id=rule["tunnus"],
        severity=(rule.get("tapaukset") or {}).get(case, rule["vakavuus"]),
        message=message,
        target=target,
        source=rule.get("lahde", ""),
        ryhti_rules=list(rule.get("ryhti") or []),
        case=case,
    )


def _unit_for(group: TemplateGroup) -> SourceUnit:
    """A source unit around a group, for the group rules (the text is the group's verbal text)."""
    proposal = group.proposal
    text = "\n\n".join(
        (r.value.text or {}).get("fin", "")
        for r in proposal.regulations
        if r.value is not None and r.value.data_type == "LocalizedText"
    )
    return SourceUnit(
        id=proposal.key,
        kind="kaavakohde",
        raw_text=text,
        normalized_text=text,
        heading=proposal.title.get("fin"),
        letter_code=proposal.letter_code,
        proposal=proposal,
    )


def unknown_codes(kb: KnowledgeBase, template: PlanObjectTemplate) -> list[str]:
    """What keeps Arho from loading the library: an unknown layer or underground status, problems
    found when reading (the reader checks every code) and, for groups from a conversion, codes
    missing from the knowledge base."""
    found = list(template.problems) + head_problems(kb, template)
    for group in template.groups:
        found += group.problems
        if group.raw is None:
            found += [
                f"{group.label}, {where}: koodia {code.value} ei ole tietopohjan koodistossa."
                for where, code, _role in all_codes(group.proposal)
                if kb.index.by_uri(code.uri) is None
            ]
    return found


def _infos(template: PlanObjectTemplate) -> set[str]:
    return {i for g in template.groups for r in g.proposal.regulations for i in info_values(r)}


def main_use_group_labels(template: PlanObjectTemplate) -> list[str]:
    """The groups of a template with the additional information main use (R-31: Ryhti allows
    one per plan object, Syke 14.12.2026)."""
    return [
        g.label for g in template.groups if any(MAIN_USE in info_values(r) for r in g.proposal.regulations)
    ]


def _plan_rule_findings(template: PlanObjectTemplate) -> Iterator[tuple[str, str, str]]:
    """(rule id, message, case) of the plan-level rules for one template."""
    kinds = {MAIN_USE, SUB_AREA} & _infos(template)
    kind = template.feature_type
    if not template.groups:
        yield (
            "R-23",
            "Pohjassa ei ole kaavamääräysryhmää: kaavakohteella on oltava ryhmä.",
            "kohde_ilman_ryhmaa",
        )
    elif kind in ("aluevaraus", "osa-alue") and not kinds:
        yield (
            "R-24",
            "Aluemaisen pohjan ryhmissä ei ole pääkäyttötarkoitusta eikä osa-aluetta.",
            "alue_ilman",
        )
    elif kind in ("viiva", "piste") and kinds:
        yield (
            "R-24",
            f"Kohdetyypin {kind} pohjan ryhmissä on pääkäyttötarkoitus tai osa-alue: poista ne tai vaihda "
            "kohdetyyppi.",
            "viiva_tai_piste",
        )
    if kind == "aluevaraus" and template.groups and MAIN_USE not in _infos(template):
        yield (
            "R-26",
            "Pohja on aluevaraus, mutta sen ryhmissä ei ole pääkäyttötarkoitusta: Arho tuo kohteen "
            "osa-alueeksi. Lisää pääkäyttötarkoitus tai vaihda kohdetyypiksi osa-alue.",
            "aluevaraus_ilman_paakayttotarkoitusta",
        )
    if kind == "osa-alue" and MAIN_USE in _infos(template):
        yield (
            "R-26",
            "Pohja on osa-alue, mutta sen ryhmässä on pääkäyttötarkoitus: kohde olisi aluevaraus, joka leikkaa "
            "muita aluevarauksia. Vaihda lisätiedoksi osa-alue tai kohdetyypiksi aluevaraus.",
            "osa_alue_paakayttotarkoituksella",
        )
    main_use_groups = main_use_group_labels(template)
    if len(main_use_groups) > 1:
        yield (
            "R-31",
            f"Pohjassa on {len(main_use_groups)} ryhmää, joilla on pääkäyttötarkoitus "
            f"({', '.join(main_use_groups)}): kaavakohteella voi olla vain yksi. Jätä pohjaan yksi niistä "
            "tai tee kustakin oma pohja.",
            "",
        )
    for group in template.groups:
        proposal = group.proposal
        if proposal.color_code:
            yield "R-29", f"Ryhmän {group.label} värikoodi ({proposal.color_code}) ei siirry Arhoon.", ""
        values = [r.value for r in proposal.regulations] + [
            i.value for r in proposal.regulations for i in r.additional_infos
        ]
        skipped = sorted(
            {v.data_type for v in values if v is not None and v.data_type.startswith("TimePeriod")}
        )
        if skipped:
            yield (
                "R-29",
                f"Ryhmän {group.label} aikaväli ei siirry Arhon kirjastoon (kirjastomuodossa ei ole "
                "aikavälikenttää); Ryhti-JSONissa se on mukana.",
                "",
            )


def content_key(template: PlanObjectTemplate) -> str:
    """The content as Arho compares it (data_hash), not the spelling of the file (R-30)."""
    return repr(
        {
            **template.head(),
            "groups": [arho_yaml.template_group_dict(g.proposal) for g in template.groups],
        }
    )


def check_library(
    kb: KnowledgeBase, library: TemplateLibrary, *, plan_level: str = "yleiskaava"
) -> list[TemplateCheck]:
    """The checks of every template, in the order of the library."""
    from kaavamaaraysavustaja.core.rules import RuleEngine

    engine = RuleEngine(kb)
    rules = _rules(kb)
    checks = []
    seen: dict[str, str] = {}
    for template in library.templates:
        check = TemplateCheck(template, blocking=unknown_codes(kb, template))
        for group in template.groups:
            for result in engine.check(_unit_for(group), plan_level=plan_level, mode=TEMPLATE_MODE):
                result.target = f"ryhmä {group.label}" + (f": {result.target}" if result.target else "")
                check.results.append(result)
        for rule_id, message, case in _plan_rule_findings(template):
            rule = rules.get(rule_id)
            if rule is not None and plan_level in rule.get("kaavatasot", [plan_level]):
                check.results.append(_result(rule, message, f"pohja {template.label}", case))
        same = content_key(template)
        rule = rules.get("R-30")
        if same in seen and rule is not None:
            check.results.append(
                _result(
                    rule,
                    f"Pohja on sama kuin pohja {seen[same]}: Arho ohittaa saman sisältöisen kohteen.",
                    f"pohja {template.label}",
                )
            )
        seen.setdefault(same, template.label)
        checks.append(check)
    return checks


def check_lines(checks: list[TemplateCheck]) -> list[str]:
    """Plain-language lines for the command line and the report."""
    lines = []
    for n, check in enumerate(checks, 1):
        template = check.template
        groups = ", ".join(g.label for g in template.groups) or "ei ryhmiä"
        state = "✖" if check.blocking or check.errors else "✔"
        lines.append(f"{state} {n}. {template.label} [{template.layer_name or '?'}] — {groups}")
        lines += [f"    estää tallennuksen: {p}" for p in check.blocking]
        lines += [
            f"    {r.severity} {r.rule_id} {r.target}: {r.message}".rstrip()
            for r in check.results
            if r.severity != "huomio"
        ]
    return lines


# --------------------------------------------------------------------------------------
# Saving


@dataclass
class SaveResult:
    path: Path
    version: int | None
    saved: list[PlanObjectTemplate]
    left_out: list[tuple[PlanObjectTemplate, list[str]]]


def save_library(
    kb: KnowledgeBase,
    library: TemplateLibrary,
    path: Path,
    *,
    include_incomplete: bool = False,
    overwrite: bool = False,
    plan_level: str = "yleiskaava",
) -> SaveResult:
    """Write the library. Templates with an unknown code are always left out; templates with rule
    errors unless ``include_incomplete`` (K-5). An existing file is not replaced unless
    ``overwrite`` (the library's own file counts as asked)."""
    same_file = library.path is not None and Path(library.path).resolve() == path.resolve()
    if path.exists() and not overwrite and not same_file:
        raise TemplateError(f"Tiedosto on jo olemassa: {path}. Valitse toinen nimi tai salli korvaaminen.")
    checks = check_library(kb, library, plan_level=plan_level)
    saved = [c.template for c in checks if c.savable(include_incomplete)]
    left_out = [
        (c.template, c.blocking or [f"{r.rule_id} {r.message}" for r in c.errors])
        for c in checks
        if not c.savable(include_incomplete)
    ]
    data = library_data(library, saved)
    path.write_text(arho_yaml.dumps(data), encoding="utf-8")
    library.version = data.get("version")
    return SaveResult(path, library.version, saved, left_out)


# --------------------------------------------------------------------------------------
# Synthetic plan for Syke (one object per template)


def synthetic_plan(
    kb: KnowledgeBase, templates: list[PlanObjectTemplate], *, name: str = "pohjat"
) -> dict[str, Any]:
    """A synthetic yleiskaava with one plan object per template and its groups (ADR-0026).
    Area reservations are adjacent squares covering the plan; other objects lie in the first."""
    from kaavamaaraysavustaja.exporters import ryhti_json as rj

    namespace = uuid.uuid5(uuid.NAMESPACE_URL, "kaavamaaraysavustaja/pohjat/" + name)
    lifecycle = rj.DEFAULT_LIFECYCLE
    groups: dict[str, GroupProposal] = {}
    objects, relations = [], []
    reservations = inner = 0
    for index, template in enumerate(templates):
        if template.feature_type == "aluevaraus":
            geometry = rj._square(rj.ORIGIN[0] + rj.SIZE * reservations, rj.ORIGIN[1], rj.SIZE)
            reservations += 1
        else:
            # Inside the first square: the offset cycles, or objects after about 35 templates
            # would cross the plan boundary (Syke 14.12.2026, ...spatialplanobject-prohibited-cutting).
            geometry = rj._inner_geometry(
                {"osa-alue": "alue"}.get(template.feature_type, template.feature_type),
                inner % INNER_POSITIONS,
            )
            inner += 1
        key = str(uuid.uuid5(namespace, f"pohja/{index}"))
        underground = template.underground or default_underground(kb)
        objects.append(
            {
                "planObjectKey": key,
                "lifeCycleStatus": lifecycle,
                "undergroundStatus": kb.uri(UNDERGROUND, underground),
                "geometry": {"srid": "3067", "geometry": geometry},
                "name": {"fin": template.label},
            }
        )
        for group in template.groups:
            groups.setdefault(group.proposal.key, group.proposal)
            relations.append({"planObjectKey": key, "planRegulationGroupKey": group.proposal.key})
    plan_groups = [
        rj.group_json(p, group_number=n, lifecycle=lifecycle) for n, p in enumerate(groups.values(), 1)
    ]
    if reservations == 0:
        carrier = rj.carrier_group(lifecycle, namespace)
        plan_groups.insert(0, carrier)
        key = str(uuid.uuid5(namespace, "carrier/object"))
        objects.insert(
            0,
            {
                "planObjectKey": key,
                "lifeCycleStatus": lifecycle,
                "undergroundStatus": kb.uri(UNDERGROUND, default_underground(kb)),
                "geometry": {"srid": "3067", "geometry": rj._square(rj.ORIGIN[0], rj.ORIGIN[1], rj.SIZE)},
                "name": {"fin": rj.CARRIER_TITLE},
            },
        )
        relations.insert(
            0, {"planObjectKey": key, "planRegulationGroupKey": carrier["planRegulationGroupKey"]}
        )
        reservations = 1
    plan = rj.plan_frame(namespace, lifecycle, reservations)
    plan["planObjects"] = objects
    plan["planRegulationGroups"] = plan_groups
    plan["planRegulationGroupRelations"] = relations
    return plan
