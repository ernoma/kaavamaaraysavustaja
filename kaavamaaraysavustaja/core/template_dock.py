"""Logic of the dock tab *Kaavakohdepohjat* (ADR-0026, part 5B; plan chapters 5.1–5.3).

All logic of the tab is here so that it is tested without QGIS (ADR-0017); the widgets and the
Syke task are in ``plugin/templates_page.py``. Reading, checking and writing the library are
in :mod:`core.templates` (part 5A); this module adds what the tab needs on top of them:

- the template list grouped by feature type like Arho's *Uusi kaavakohde* dock, with a mark
  for the check (error, warning, Ryhti–code list conflict, Arho note),
- the sources of *Lisää ryhmä…*: the text conversion, a theme project or an assembled plan (ADR-0029) and a
  loaded group or template library; a group is copied whole into the template (Arho embeds
  groups) and is not edited there (K-2, K-3); a group with the same letter code and title but
  other content elsewhere in the library can be replaced in every template (osa 5C),
- a new template, a copy and removing one; the template's properties,
- changing the feature type with a new check at once: the assistant never removes additional
  information itself but tells what has to change,
- what can be saved (an unknown code always blocks, rule errors unless chosen, K-5),
- the unfinished library in the same keeping as other unfinished work (T-28 H6): a recovery
  file in the profile folder, the question on closing and the offer when the dock opens.

Nothing here writes Arho's settings (K-9).
"""

from __future__ import annotations

import copy
import html
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from kaavamaaraysavustaja.core import arho_library, recovery, templates
from kaavamaaraysavustaja.core.model import FEATURE_TYPES, ConversionProject, GroupProposal, RuleResult
from kaavamaaraysavustaja.core.rules.checks import MAIN_USE, SUB_AREA, info_values
from kaavamaaraysavustaja.core.templates import (
    PlanObjectTemplate,
    TemplateCheck,
    TemplateGroup,
    TemplateLibrary,
)
from kaavamaaraysavustaja.exporters import arho_yaml
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

TYPE_LABELS = {"aluevaraus": "Aluevaraus", "osa-alue": "Osa-alue", "viiva": "Viiva", "piste": "Piste"}
UNKNOWN_TYPE = "Tuntematon kohdetaso"
NEW_TEMPLATE_NAME = "Uusi pohja"
NEW_LIBRARY_NAME = "Uusi kaavakohdepohjakirjasto"
MARKS = {
    "esto": "⛔",
    "virhe": "✖",
    "varoitus": "⚠",
    "ristiriita": "⇄",
    "arho": "Ⓐ",
    "valmis": "✔",
}
MARK_TEXT = {
    "esto": "estää tallennuksen: koodi tai kohdetaso puuttuu tietopohjasta, eikä Arho lataisi kirjastoa",
    "virhe": "Ryhdin sääntövirhe",
    "varoitus": "varoitus",
    "ristiriita": "Ryhdin ja koodiston ristiriita (ei estä tallennusta)",
    "arho": "Arho-huomio (ei Ryhdin virhe)",
    "valmis": "läpäisee tarkistukset",
}
SEVERITY_ORDER = ("virhe", "varoitus", "ristiriita", "arho", "huomio")
SEVERITY_HEADINGS = {
    "virhe": "Virheet: Ryhti hylkää kohteen, kunnes ne on korjattu",
    "varoitus": "Varoitukset: kannattaa tarkistaa",
    "ristiriita": "Ryhdin ja koodiston ristiriidat: Ryhti hyväksyy muodon, eivät estä tallennusta",
    "arho": "Arho-huomiot: Arhoon tuontia varten; eivät ole Ryhdin virheitä",
    "huomio": "Huomiot: tiedoksi",
}
INFO_NAMES = {MAIN_USE: "pääkäyttötarkoitus", SUB_AREA: "osa-alue"}
RECOVERY_FILE = "kaavakohdepohjat.pohjapalautus.json"  # not *.palautus.json: that is the plan's
RECOVERY_VERSION = 1


class DockError(ValueError):
    """An action of the tab cannot be done as asked; the text is shown to the user."""


# --------------------------------------------------------------------------------------
# Choices of the template form


def feature_type_choices(kb: KnowledgeBase) -> list[tuple[str, str]]:
    """(feature type, label with Arho's layer) in the order of the model."""
    names = templates.layer_names(kb)
    return [(t, f"{TYPE_LABELS.get(t, t)} (Arhon taso {names[t]})") for t in FEATURE_TYPES if t in names]


def underground_choices(kb: KnowledgeBase) -> list[tuple[str, str]]:
    """(code value, label) of RY_MaanalaisuudenLaji; the default (``02``) first."""
    default = templates.default_underground(kb)
    codes = sorted(kb.index.codes(templates.UNDERGROUND), key=lambda c: (c.value != default, c.value))
    return [(c.value, f"{c.value} {c.name.get('fi') or ''}".strip()) for c in codes]


# --------------------------------------------------------------------------------------
# The state of a template


@dataclass
class TemplateState:
    blocking: int = 0
    errors: int = 0
    warnings: int = 0
    conflicts: int = 0
    arho: int = 0
    notes: int = 0

    @property
    def kind(self) -> str:
        """The worst finding: esto, virhe, varoitus, ristiriita, arho or valmis."""
        for kind, count in (
            ("esto", self.blocking),
            ("virhe", self.errors),
            ("varoitus", self.warnings),
            ("ristiriita", self.conflicts),
            ("arho", self.arho),
        ):
            if count:
                return kind
        return "valmis"

    @property
    def mark(self) -> str:
        return MARKS[self.kind]

    @property
    def text(self) -> str:
        """``✔ Ryhti-säännöt · ⚠ 1 Arho-huomio`` (the check row of the tab)."""
        parts = []
        if self.blocking:
            parts.append(
                f"{MARKS['esto']} {_count(self.blocking, 'estää tallennuksen', 'estää tallennuksen')}"
            )
        parts.append(
            f"{MARKS['virhe']} {_count(self.errors, 'virhe', 'virhettä')}"
            if self.errors
            else f"{MARKS['valmis']} Ryhti-säännöt"
        )
        if self.warnings:
            parts.append(f"{MARKS['varoitus']} {_count(self.warnings, 'varoitus', 'varoitusta')}")
        if self.conflicts:
            parts.append(f"{MARKS['ristiriita']} {_count(self.conflicts, 'ristiriita', 'ristiriitaa')}")
        if self.arho:
            parts.append(f"{MARKS['arho']} {_count(self.arho, 'Arho-huomio', 'Arho-huomiota')}")
        if self.notes:
            parts.append(_count(self.notes, "huomio", "huomiota"))
        return " · ".join(parts)


def _count(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def template_state(check: TemplateCheck) -> TemplateState:
    by = {s: 0 for s in SEVERITY_ORDER}
    for result in check.results:
        by[result.severity] = by.get(result.severity, 0) + 1
    return TemplateState(
        blocking=len(check.blocking),
        errors=by["virhe"],
        warnings=by["varoitus"],
        conflicts=by["ristiriita"],
        arho=by["arho"],
        notes=by["huomio"],
    )


def check_html(kb: KnowledgeBase, check: TemplateCheck) -> str:
    """*Näytä*: what blocks saving and the rule results by severity, in plain language."""
    from kaavamaaraysavustaja.core import workflow

    g = workflow.glossary(kb)
    titles = dict(g.rules)
    for part in ("kaavan_saannot", "pohjien_saannot"):
        titles.update({str(r["tunnus"]): str(r.get("otsikko", "")) for r in (kb.rules or {}).get(part, [])})
    template = check.template
    out = [
        f"<p><b>{_e(template.label)}</b> ({_e(template.layer_name or '?')}): {_e(template_state(check).text)}</p>"
    ]
    if check.blocking:
        out.append(
            f"<h4>{MARKS['esto']} Estää tallennuksen ({len(check.blocking)})</h4><p><small>Arho ei lataa "
            "kirjastoa lainkaan, jos yksikin koodi puuttuu sen koodistosta.</small></p><ul>"
        )
        out += [f"<li>{_e(p)}</li>" for p in check.blocking]
        out.append("</ul>")
    for severity in SEVERITY_ORDER:
        found: list[RuleResult] = [r for r in check.results if r.severity == severity]
        if not found:
            continue
        out.append(f"<h4>{_e(SEVERITY_HEADINGS[severity])} ({len(found)})</h4><ul>")
        for r in found:
            title = titles.get(r.rule_id, "")
            rule = f"{title} (tarkistussääntö {r.rule_id})" if title else f"tarkistussääntö {r.rule_id}"
            out.append(
                f"<li><b>{_e(r.target)}</b>: {_e(workflow.plain_text(r.message, g))}<br><small>{_e(rule)}</small></li>"
            )
        out.append("</ul>")
    if not check.blocking and not check.results:
        out.append("<p>Pohja läpäisee Ryhdin säännöt ja koodistotarkistuksen.</p>")
    return "".join(out)


def _e(text: Any) -> str:
    return html.escape(str(text if text is not None else ""))


# --------------------------------------------------------------------------------------
# The template list, grouped by feature type


@dataclass
class TemplateRow:
    index: int  # in library.templates
    label: str
    mark: str
    tooltip: str


@dataclass
class TypeSection:
    feature_type: str  # "" for an unknown layer
    heading: str  # Arho's layer name
    rows: list[TemplateRow] = field(default_factory=list)


def template_sections(
    kb: KnowledgeBase, library: TemplateLibrary, checks: list[TemplateCheck]
) -> list[TypeSection]:
    """The templates by Arho's layer (Aluevaraus, Osa-alue, Viivat, Pisteet, then unknown), each
    in library order, with the mark of its check."""
    names = templates.layer_names(kb)
    sections = {t: TypeSection(t, names[t]) for t in FEATURE_TYPES if t in names}
    unknown = TypeSection("", UNKNOWN_TYPE)
    by_template = {id(c.template): c for c in checks}
    for index, template in enumerate(library.templates):
        check = by_template.get(id(template))
        state = template_state(check) if check is not None else TemplateState()
        groups = ", ".join(g.label for g in template.groups) or "ei ryhmiä"
        row = TemplateRow(index, template.label, state.mark, f"{MARK_TEXT[state.kind]}\nRyhmät: {groups}")
        sections.get(template.feature_type, unknown).rows.append(row)
    found = [s for s in sections.values() if s.rows]
    return found + ([unknown] if unknown.rows else [])


def library_heading(library: TemplateLibrary | None, unsaved: bool = False) -> str:
    """``Kirjasto: Tampereen pohjat (versio 3) · tiedosto pohjat.yaml``."""
    if library is None:
        return "Ei avointa kirjastoa. Avaa kirjasto tai aloita uusi."
    version = f"versio {library.version}" if library.version else "ei vielä tallennettu"
    where = f" · tiedosto {Path(library.path).name}" if library.path else ""
    count = _count(len(library.templates), "pohja", "pohjaa")
    return f"Kirjasto: {library.name} ({version}, {count}){where}" + (
        f" {recovery.UNSAVED}" if unsaved else ""
    )


# --------------------------------------------------------------------------------------
# Templates: new, copy, remove, properties


def _free_name(library: TemplateLibrary, name: str) -> str:
    taken = {t.label for t in library.templates}
    if name not in taken:
        return name
    n = 2
    while f"{name} {n}" in taken:
        n += 1
    return f"{name} {n}"


def add_template(kb: KnowledgeBase, library: TemplateLibrary, feature_type: str = "aluevaraus") -> int:
    """*Uusi pohja*: an empty template (no groups yet: R-23 tells to add one). Returns its index."""
    template = templates.new_template(kb, _free_name(library, NEW_TEMPLATE_NAME), feature_type, [])
    library.templates.append(template)
    return len(library.templates) - 1


def copy_template(library: TemplateLibrary, index: int) -> int:
    """*Kopioi*: a new template after the original with the same groups; an unchanged group keeps
    the fields it was read with (K-4). Returns the copy's index."""
    original = library.templates[index]
    copied = copy.deepcopy(original)
    copied.raw = copied.snapshot = None  # a new template in the file
    copied.problems = list(original.problems)
    copied.name = {**copied.name, "fin": _free_name(library, f"{original.label} (kopio)")}
    library.templates.insert(index + 1, copied)
    return index + 1


def remove_template(library: TemplateLibrary, index: int) -> PlanObjectTemplate:
    return library.templates.pop(index)


@dataclass
class TemplateForm:
    name: str
    description: str
    feature_type: str
    underground: str


def template_form(template: PlanObjectTemplate) -> TemplateForm:
    return TemplateForm(
        template.name.get("fin", ""),
        template.description.get("fin", ""),
        template.feature_type,
        template.underground,
    )


def set_properties(kb: KnowledgeBase, template: PlanObjectTemplate, form: TemplateForm) -> bool:
    """Name, description, feature type and underground status from the form. Other languages of
    a read name or description are kept. An empty feature type or underground status in the form
    keeps the template's own (an unknown layer or code read from a file stays until the user
    chooses another). Nothing changes when the form is refused. Returns whether anything changed."""
    before = (template.head(), template.feature_type)
    name = form.name.strip()
    if not name:
        raise DockError("Anna pohjalle nimi: Arho näyttää pohjat nimen mukaan.")
    feature_type = form.feature_type or template.feature_type
    if feature_type != template.feature_type and feature_type not in templates.layer_names(kb):
        raise DockError(f"Tuntematon kohdetyyppi {feature_type}.")
    underground = form.underground or template.underground
    if underground != template.underground and kb.code(templates.UNDERGROUND, underground) is None:
        raise DockError(f"Maanalaisuuden koodia {underground} ei ole koodistossa {templates.UNDERGROUND}.")
    template.name = {**template.name, "fin": name}
    description = form.description.strip()
    if description:
        template.description = {**template.description, "fin": description}
    else:
        template.description = {k: v for k, v in template.description.items() if k != "fin"}
    if feature_type != template.feature_type:
        templates.set_feature_type(kb, template, feature_type)
    template.underground = underground
    return (template.head(), template.feature_type) != before


def _group_infos(group: TemplateGroup) -> set[str]:
    return {i for r in group.proposal.regulations for i in info_values(r)} & {MAIN_USE, SUB_AREA}


def type_advice(template: PlanObjectTemplate) -> list[str]:
    """What has to change for the template's feature type (R-23, R-24, R-26) and its main use
    groups (R-31), group by group. The assistant does not remove additional information or groups
    itself: a group is changed in its source and added again, or replaced by another group (K-2)."""
    kind = template.feature_type
    advice = []
    for rule_id, message, _case in templates._plan_rule_findings(template):
        if rule_id in ("R-23", "R-24", "R-26", "R-31"):
            advice.append(f"{message} ({rule_id})")
    fix = (
        "Ryhmää ei muokata pohjassa: muuta ryhmää lähteessään (esim. Muokkaa-välilehdellä) ja lisää se "
        "uudelleen, tai poista ryhmä ja lisää toinen."
    )
    for group in template.groups:
        infos = _group_infos(group)
        if kind in ("viiva", "piste") and infos:
            names = " ja ".join(INFO_NAMES[i] for i in sorted(infos))
            advice.append(
                f"Ryhmässä {group.label} on lisätieto {names}, jota kohdetyypillä {kind} ei saa olla. {fix}"
            )
        elif kind == "osa-alue" and MAIN_USE in infos:
            advice.append(
                f"Ryhmässä {group.label} on lisätieto pääkäyttötarkoitus; osa-alueella sitä ei ole. {fix}"
            )
    return advice


# --------------------------------------------------------------------------------------
# Groups of a template and the sources of *Lisää ryhmä…*


@dataclass
class GroupChoice:
    label: str  # TP Työpaikkojen alue
    source: str  # Tekstimuunnos: …, Kaava: …, Kirjasto: …
    group: TemplateGroup
    note: str = ""  # e.g. rule errors in the conversion

    @property
    def text(self) -> str:
        return f"{self.label} — {self.source}" + (f" ({self.note})" if self.note else "")


def project_source(project: ConversionProject) -> str:
    """``Kaava: <kaava>`` or ``Tekstimuunnos: <otsikko>``."""
    if project.plan is not None:
        name = project.plan.name or project.meta.title
        return f"Kaava: {name}"
    return f"Tekstimuunnos: {project.meta.title}"


EMPTY_GROUP = "ei vielä kaavamääräyksiä"


def group_note(proposal: GroupProposal) -> str:
    """Why a group of a conversion is incomplete: no regulations yet (e.g. the regulation type
    is still a question) or the number of rule errors; empty when it is complete."""
    if templates.is_empty(proposal):
        return EMPTY_GROUP
    errors = len(proposal.results("virhe"))
    return _count(errors, "sääntövirhe", "sääntövirhettä") if errors else ""


def choices_from_project(project: ConversionProject | None) -> list[GroupChoice]:
    """The plan object groups of a conversion; incomplete ones too (rule errors, no regulations
    yet), marked."""
    if project is None:
        return []
    source = project_source(project)
    return [
        GroupChoice(
            templates.group_label(unit.proposal),
            source,
            TemplateGroup(copy.deepcopy(unit.proposal), unit.id),
            group_note(unit.proposal),
        )
        for unit in templates.template_units(project)
    ]


def choices_from_groups(groups: list[TemplateGroup], source: str) -> list[GroupChoice]:
    return [
        GroupChoice(
            g.label,
            source,
            g,
            _count(len(g.problems), "tuntematon koodi", "tuntematonta koodia") if g.problems else "",
        )
        for g in groups
    ]


def choices_from_library(library: TemplateLibrary | None) -> list[GroupChoice]:
    """The groups of the open template library (to put one group into another template)."""
    if library is None:
        return []
    return choices_from_groups(
        [g for t in library.templates for g in t.groups], f"Avoin kirjasto: {library.name}"
    )


@dataclass
class LoadedSource:
    path: str
    kind: str  # regulation_group | plan_object
    choices: list[GroupChoice]
    message: str


def load_group_source(kb: KnowledgeBase, path: Path) -> LoadedSource:
    """A group or template library read only for its groups (*Lisää ryhmä…*)."""
    data = arho_library.read_file(path)
    kind = arho_library.library_type(data)
    groups = templates.load_groups(kb, path)
    source = f"{'Ryhmäkirjasto' if kind == arho_library.REGULATION_GROUP else 'Pohjakirjasto'}: {path.name}"
    choices = choices_from_groups(groups, source)
    message = (
        f"{path.name} on {arho_library.LIBRARY_TYPES[kind]}: sen {_count(len(choices), 'ryhmä', 'ryhmää')} "
        "on nyt Lisää ryhmä… -luettelossa."
    )
    return LoadedSource(str(path), kind, choices, message)


def unique_choices(choices: list[GroupChoice]) -> list[GroupChoice]:
    """The same group (the same content as Arho writes it) once, from its first source."""
    seen, found = set(), []
    for choice in choices:
        key = repr(arho_yaml.template_group_dict(choice.group.proposal))
        if key not in seen:
            seen.add(key)
            found.append(choice)
    return found


def add_group(template: PlanObjectTemplate, choice: GroupChoice) -> TemplateGroup:
    """The group copied whole into the template (Arho embeds groups); a group read from a file
    keeps its fields and is written as it was read (K-4)."""
    content = arho_yaml.template_group_dict(choice.group.proposal)
    if any(arho_yaml.template_group_dict(g.proposal) == content for g in template.groups):
        raise DockError(f"Ryhmä {choice.label} on jo pohjassa {template.label}.")
    group = copy.deepcopy(choice.group)
    template.groups.append(group)
    return group


@dataclass
class OtherVersions:
    """Groups of the library with the same letter code and title as a group being added, but
    other content: Arho embeds groups, so a change to one template does not reach the others
    (plan chapter 10). *Lisää ryhmä…* asks whether to replace them all (osa 5C, 14.12.2026)."""

    label: str
    places: list[tuple[int, int]]  # (template index, group index) in library.templates
    template_labels: list[str]

    @property
    def question(self) -> str:
        names = ", ".join(self.template_labels)
        count = _count(len(self.template_labels), "pohjassa", "pohjassa")
        return (
            f"Ryhmä {self.label} on kirjastossa jo {count} eri sisältöisenä: {names}.\n\n"
            "Korvataanko se lisättävällä ryhmällä kaikissa näissä pohjissa?\n"
            "Kyllä: korvaa kaikissa ja lisää tähän pohjaan. Ei: lisää vain tähän pohjaan. "
            "Peruuta: älä lisää."
        )


def _same_group(a: GroupProposal, b: GroupProposal) -> bool:
    """The same group by its identity (letter code and Finnish title), whatever its content."""
    return (a.letter_code or "", a.title.get("fin", "")) == (b.letter_code or "", b.title.get("fin", ""))


def other_versions(library: TemplateLibrary, choice: GroupChoice) -> OtherVersions | None:
    """The groups of the library like ``choice`` by letter code and title but with other content
    (as Arho writes it); None when there are none."""
    proposal = choice.group.proposal
    content = arho_yaml.template_group_dict(proposal)
    places = [
        (t_index, g_index)
        for t_index, template in enumerate(library.templates)
        for g_index, group in enumerate(template.groups)
        if _same_group(group.proposal, proposal) and arho_yaml.template_group_dict(group.proposal) != content
    ]
    if not places:
        return None
    labels = list(dict.fromkeys(library.templates[t].label for t, _ in places))
    return OtherVersions(choice.label, places, labels)


def replace_group_everywhere(
    library: TemplateLibrary, template: PlanObjectTemplate, choice: GroupChoice, other: OtherVersions
) -> int:
    """*Kyllä*: every other version is replaced by a copy of the chosen group in its place, and
    the group is added to ``template`` unless it replaced one there. Returns the replaced count."""
    for t_index, g_index in other.places:
        library.templates[t_index].groups[g_index] = copy.deepcopy(choice.group)
    content = arho_yaml.template_group_dict(choice.group.proposal)
    if not any(arho_yaml.template_group_dict(g.proposal) == content for g in template.groups):
        add_group(template, choice)
    return len(other.places)


def remove_group(template: PlanObjectTemplate, number: int) -> TemplateGroup:
    return template.groups.pop(number)


def move_group(template: PlanObjectTemplate, number: int, step: int) -> int:
    """↑ (-1) or ↓ (+1); returns the new position."""
    target = max(0, min(len(template.groups) - 1, number + step))
    if target != number:
        template.groups.insert(target, template.groups.pop(number))
    return target


# --------------------------------------------------------------------------------------
# Templates from a conversion (*Tee pohjat muunnoksesta…*, plan 5.2)


@dataclass
class Candidate:
    template: PlanObjectTemplate
    checked: bool  # preselected: complete and not yet in the library
    note: str = ""  # why it is not preselected


def _candidate_problems(check: TemplateCheck) -> list[str]:
    """What keeps a template from a conversion from being preselected: the group has no
    regulations yet, rule errors (the conversion's, as on the tab *2 Ehdotus*, and the template's
    own, as the list of this tab marks them ✖) or an unknown code (⛔)."""
    proposals = [g.proposal for g in check.template.groups]
    found = []
    if any(templates.is_empty(p) for p in proposals):
        found.append(EMPTY_GROUP)
    else:
        own = {r.rule_id for r in check.errors}
        errors = len(check.errors) + sum(
            1 for p in proposals for r in p.results("virhe") if r.rule_id not in own
        )
        if errors:
            found.append(_count(errors, "sääntövirhe", "sääntövirhettä"))
    if check.blocking:
        found.append("tuntematon koodi estää tallennuksen")
    return found


def candidates(
    kb: KnowledgeBase,
    project: ConversionProject,
    library: TemplateLibrary | None = None,
    *,
    plan_level: str = "yleiskaava",
) -> tuple[list[Candidate], list[str]]:
    """One template per (feature type, group), K-7. Every group of the conversion is offered,
    also an incomplete one (rule errors, no regulations yet because the regulation type is still
    a question); those and templates already in the open library are not preselected. Notes tell
    what got no template (no feature type)."""
    made, notes = templates.templates_from_project(kb, project, include_incomplete=True)
    checks = templates.check_library(kb, TemplateLibrary("ehdokkaat", templates=made), plan_level=plan_level)
    present = {templates.content_key(t) for t in (library.templates if library is not None else [])}
    found = []
    for check in checks:
        problems = _candidate_problems(check)
        if templates.content_key(check.template) in present:
            problems.append("sama pohja on jo kirjastossa")
        found.append(Candidate(check.template, not problems, "; ".join(problems)))
    return found, notes


def add_candidates(library: TemplateLibrary, chosen: list[Candidate]) -> list[int]:
    """The chosen templates at the end of the library; their indexes."""
    start = len(library.templates)
    library.templates += [c.template for c in chosen]
    return list(range(start, len(library.templates)))


# --------------------------------------------------------------------------------------
# Saving


@dataclass
class SaveCheck:
    blocked: list[tuple[str, list[str]]]  # never saved (Arho would refuse the whole library)
    incomplete: list[tuple[str, list[str]]]  # rule errors: saved only when chosen (K-5)
    total: int

    def saved_count(self, include_incomplete: bool) -> int:
        return self.total - len(self.blocked) - (0 if include_incomplete else len(self.incomplete))

    def summary(self, include_incomplete: bool) -> str:
        parts = [f"Tallennetaan {self.saved_count(include_incomplete)}/{self.total} pohjaa."]
        if self.blocked:
            parts.append(
                f"{_count(len(self.blocked), 'pohja jää', 'pohjaa jää')} aina pois, koska koodi tai kohdetaso "
                "puuttuu tietopohjasta (Arho ei lataisi kirjastoa): "
                + ", ".join(n for n, _ in self.blocked)
                + "."
            )
        if self.incomplete and not include_incomplete:
            parts.append(
                f"{_count(len(self.incomplete), 'keskeneräinen pohja jää', 'keskeneräistä pohjaa jää')} pois "
                "(sääntövirheitä); valitse Tallenna myös keskeneräiset, jos haluat ne mukaan: "
                + ", ".join(n for n, _ in self.incomplete)
                + "."
            )
        return " ".join(parts)


def save_check(checks: list[TemplateCheck]) -> SaveCheck:
    return SaveCheck(
        [(c.template.label, c.blocking) for c in checks if c.blocking],
        [
            (c.template.label, [f"{r.rule_id} {r.message}" for r in c.errors])
            for c in checks
            if not c.blocking and c.errors
        ],
        len(checks),
    )


def save(
    kb: KnowledgeBase,
    library: TemplateLibrary,
    path: Path,
    *,
    include_incomplete: bool = False,
    overwrite: bool = False,
    plan_level: str = "yleiskaava",
) -> templates.SaveResult:
    """*Tallenna* / *Tallenna nimellä…*: :func:`templates.save_library`, after which the saved
    templates count as read from the file (unchanged until edited again). An existing file is not
    replaced without ``overwrite`` (asked by the tab); the library's own file counts as asked."""
    if path.suffix.lower() not in (".yaml", ".yml"):
        path = path.with_name(path.name + ".yaml")
    result = templates.save_library(
        kb, library, path, include_incomplete=include_incomplete, overwrite=overwrite, plan_level=plan_level
    )
    data = arho_library.read_text(path.read_text(encoding="utf-8"))
    for template, written in zip(result.saved, data.get("plan_objects") or [], strict=False):
        template.raw, template.snapshot = written, template.head()
        for group, group_written in zip(
            template.groups, written.get("regulation_groups") or [], strict=False
        ):
            group.raw, group.snapshot = group_written, arho_yaml.template_group_dict(group.proposal)
    library.raw, library.path = data, str(path)
    return result


def save_message(result: templates.SaveResult) -> str:
    text = (
        f"Kirjasto tallennettu: {result.path} (versio {result.version or '–'}, "
        f"{_count(len(result.saved), 'pohja', 'pohjaa')}). Lisää se Arhossa: Hallitse kirjastoja → Kaavakohdepohjat."
    )
    if result.left_out:
        text += " Pois jätetyt pohjat ovat yhä välilehdellä Arhon kaavakohdepohjat: " + "; ".join(
            f"{t.label} ({reasons[0] if reasons else ''})" for t, reasons in result.left_out
        )
    return text


def suggested_file_name(library: TemplateLibrary) -> str:
    from kaavamaaraysavustaja.core.workflow import file_stem

    if library.path:
        return Path(library.path).name
    return f"{file_stem(library.name)}.yaml"


# --------------------------------------------------------------------------------------
# Syke (*Tarkista Sykellä*): the templates as a synthetic plan, one object per template


@dataclass
class SykeTemplates:
    env: str
    sent: list[str]  # the templates sent
    skipped: list[str]  # blocked: Syke would only repeat the unknown code
    status: int = 0
    findings: list[tuple[str, str]] = field(default_factory=list)  # (rule, plain message)
    plan_level: int = 0  # findings about the synthetic plan itself, left out


def syke_plan(kb: KnowledgeBase, library: TemplateLibrary) -> tuple[dict[str, Any], SykeTemplates]:
    """The synthetic plan of the templates that can be saved (without blocked ones)."""
    checks = templates.check_library(kb, library)
    sent = [c.template for c in checks if not c.blocking]
    if not sent:
        raise DockError("Sykelle ei ole lähetettävää: jokaisessa pohjassa on tuntematon koodi tai kohdetaso.")
    summary = SykeTemplates("test", [t.label for t in sent], [c.template.label for c in checks if c.blocking])
    return templates.synthetic_plan(kb, sent, name=library.name), summary


def syke_validate(
    kb: KnowledgeBase, library: TemplateLibrary, key: str, *, env: str = "test", plan_type: str = "21"
) -> SykeTemplates:
    """Syke's public validation API (no QGIS: run in a task by the tab)."""
    from kaavamaaraysavustaja.validation.syke_public_api import validate_plan

    plan, summary = syke_plan(kb, library)
    result = validate_plan(plan, key=key, plan_type=plan_type, env=env)
    summary.env, summary.status = env, result.status
    relevant = result.regulation_findings()
    summary.plan_level = len(result.findings) - len(relevant)
    summary.findings = [(f.rule, kb.ryhti_message(f.rule) or f.message) for f in relevant]
    return summary


def _env_name(env: str) -> str:
    from kaavamaaraysavustaja.validation.syke_public_api import environment_name

    return environment_name(env)


def syke_html(result: SykeTemplates) -> str:
    sent = _count(len(result.sent), "pohja", "pohjaa")
    if result.status == 200 and not result.findings:
        head = (
            f"✔ Syke ({_env_name(result.env)}) hyväksyi pohjat ({sent}) synteettisenä kaavana: ei havaintoja."
        )
    else:
        head = f"Syke ({_env_name(result.env)}): HTTP {result.status}, {sent}, havaintoja {len(result.findings)}."
    out = [f"<p><b>{_e(head)}</b></p>"]
    if result.findings:
        out.append(
            "<ul>"
            + "".join(f"<li>{_e(m)}<br><small>{_e(r)}</small></li>" for r, m in result.findings)
            + "</ul>"
        )
    if result.skipped:
        out.append(f"<p>Ei lähetetty (estää tallennuksen): {_e(', '.join(result.skipped))}.</p>")
    out.append(
        "<p><small>Pohjat lähetettiin yhtenä synteettisenä kaavana, jossa on yksi kohde pohjaa kohden. Kaavatason "
        f"havainnot ({result.plan_level}) on suodatettu pois.</small></p>"
    )
    return "".join(out)


# --------------------------------------------------------------------------------------
# Unfinished work (T-28 H6): the recovery file, the questions


@dataclass
class TemplateRecovery:
    path: Path
    written: datetime
    library: TemplateLibrary


def recovery_data(library: TemplateLibrary, now: datetime | None = None) -> dict[str, Any]:
    """Every template (also the incomplete and blocked ones), the library as read (for the
    version and unchanged templates) and its path."""
    return {
        "pohjapalautus": RECOVERY_VERSION,
        "kirjoitettu": (now or datetime.now()).isoformat(),
        "tiedosto": library.path,
        "versio": library.version,
        "luettu": library.raw,
        "kirjasto": templates.library_data(library),
    }


def write_recovery(folder: Path, library: TemplateLibrary, now: datetime | None = None) -> Path:
    text = json.dumps(recovery_data(library, now), ensure_ascii=False, indent=1) + "\n"
    return recovery.write_atomic(Path(folder) / RECOVERY_FILE, text)


def read_recovery(kb: KnowledgeBase, path: Path) -> TemplateRecovery:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or int(data.get("pohjapalautus", 0)) != RECOVERY_VERSION:
            raise ValueError("ei pohjien palautustiedosto")
        written = datetime.fromisoformat(str(data["kirjoitettu"]))
        current = arho_library.upgrade(dict(data["kirjasto"]))
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise recovery.RecoveryError(
            f"Pohjien palautustiedostoa {path.name} ei voi lukea: {error}"
        ) from error
    seed = f"{RECOVERY_FILE}/{current.get('name', '')}"
    library = TemplateLibrary(
        name=str(current.get("name") or NEW_LIBRARY_NAME),
        version=data.get("versio") if isinstance(data.get("versio"), int) else None,
        description=str(current.get("description") or ""),
        templates=[
            templates.template_from_dict(kb, item, f"{seed}/{n}")
            for n, item in enumerate(current.get("plan_objects") or [], 1)
        ],
        raw=data.get("luettu") if isinstance(data.get("luettu"), dict) else None,
        path=data.get("tiedosto") or None,
    )
    return TemplateRecovery(path, written, library)


def pending_recovery(kb: KnowledgeBase, folder: Path) -> TemplateRecovery | None:
    """The recovery to offer when the dock opens: readable and newer than its saved file."""
    path = Path(folder) / RECOVERY_FILE
    if not path.is_file():
        return None
    try:
        item = read_recovery(kb, path)
    except recovery.RecoveryError:
        return None
    saved = Path(item.library.path) if item.library.path else None
    if saved is not None and saved.exists() and item.written.timestamp() <= saved.stat().st_mtime:
        return None
    return item


def resume_question(item: TemplateRecovery) -> str:
    when = f"{item.written.day}.{item.written.month}. klo {item.written:%H.%M}"
    count = _count(len(item.library.templates), "pohja", "pohjaa")
    return f"Kaavakohdepohjakirjasto {item.library.name} jäi kesken ({when}, {count}). Jatketaanko?"


def save_question(library: TemplateLibrary) -> str:
    count = _count(len(library.templates), "pohja", "pohjaa")
    return (
        f"Kaavakohdepohjakirjastossa {library.name} on tallentamattomia muutoksia ({count}). Tallennetaanko?"
    )


def recovery_notice(path: Path) -> str:
    return (
        f"Kaavakohdepohjien tallentamattomat muutokset tallennettiin palautustiedostoon {Path(path).name} "
        f"(kansio {Path(path).parent}). Ne tarjotaan, kun avaat Tekstimuunnoksen seuraavan kerran."
    )
