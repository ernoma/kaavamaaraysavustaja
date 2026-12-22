"""Theme projects merged into one plan (ADR-0028 part T3; plan chapters 4.7 and 4.11, K-14–K-20).

A theme project is an ordinary plan project (``*.kma.json``) with some of the source themes,
usually made by one planner. Merging reads the objects saved in the projects, not their source
layers (K-18): every source feature (the objects and their copies) with its theme, layer, fid,
geometry and the title, text and letter code of its own unit, and the boundaries of the themes.
The features are put in the order one project would read them (the themes, their layers, the
fids) and converted with :func:`plan.build`. The merged plan therefore gets the same objects,
copies, groups, keys and Ryhti JSON as the whole plan made in one project (K-20), and the order in
which the projects are given does not matter.

What the projects decided goes with their groups: the decisions and the user's versions identify
a unit by its title and letter code (``Decision``, ``UserVersion``), so renumbering the units does
not break them. A group (feature type, title, text and letter code, K-20) converted differently in
two projects is always asked (K-16 b): *Kaksi muunnosta samasta kaavamääräyksestä* (question
``KY``), and only the chosen project's decisions and versions of that group are used. The same
theme in two projects is asked as well (``KT``). The answers are in the decision log; an answer
stays when the projects are merged again (*Päivitä yhdistelmä*) as long as the conversions it
chose between are the same.

QGIS-free (architecture rule 1): the dock passes a coordinate transformation when the projects are
in different systems; on the command line that is an error.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core import plan, themes
from kaavamaaraysavustaja.core import versions as versions_log
from kaavamaaraysavustaja.core.model import (
    PROJECT_SUFFIX,
    ConversionProject,
    Decision,
    GeometryFix,
    InterpretationQuestion,
    MergedProject,
    PlanSource,
    QuestionOption,
    SourceUnit,
    ThemeSource,
    UserVersion,
    themes_of,
)
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

MERGE_GROUP, MERGE_THEME, MERGE_KINDS = plan.MERGE_GROUP, plan.MERGE_THEME, plan.MERGE_KINDS
GROUP_QUESTION = "Kaksi muunnosta samasta kaavamääräyksestä"
THEME_QUESTION = "Sama teema kahdessa teemaprojektissa"
MERGER = "yhdistaja"
# The plan information compared between the projects (shown to the merger, K-15 b).
PLAN_LABELS = {
    "name": "kaavan nimi",
    "number": "kaavanumero",
    "plan_type": "kaavalaji",
    "lifecycle": "elinkaaren tila",
    "legal_effect": "oikeusvaikutteisuus",
    "scale": "mittakaava",
    "municipality": "kunta",
    "srid": "koordinaattijärjestelmä",
}

Transform = Callable[[dict[str, Any], str, str], dict[str, Any]]


class MergeError(plan.PlanError):
    """Theme projects that cannot be merged (shown to the user)."""


# --------------------------------------------------------------------------------------
# Theme projects


@dataclass
class ThemeProject:
    """A theme project file as read: the project, its checksum and when it was saved."""

    path: Path
    project: ConversionProject
    sha256: str
    saved: str = ""

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def stem(self) -> str:
        return self.path.name.removesuffix(PROJECT_SUFFIX).removesuffix(".json")


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def saved_time(path: Path) -> str:
    """When the file was saved (its modification time, local time to the second)."""
    return datetime.fromtimestamp(Path(path).stat().st_mtime).replace(microsecond=0).isoformat()


def load_theme_project(path: Path | str) -> ThemeProject:
    path = Path(path)
    if not path.exists():
        raise MergeError(f"Teemaprojektia ei löydy: {path}")
    try:
        project = ConversionProject.load(path)
    except (OSError, ValueError) as error:
        raise MergeError(f"Teemaprojektia {path.name} ei voi lukea: {error}") from error
    if project.plan_source is None:
        raise MergeError(f"{path.name} ei ole teemaprojekti: siinä ei ole teemoja eikä tasoja.")
    if project.plan is None or not project.features:
        raise MergeError(
            f"Teemaprojektia {path.name} ei ole muunnettu: muunna ja tallenna se ensin (vaihe 2 Määräykset → "
            "Muunna ja tarkista)."
        )
    return ThemeProject(path, project, file_sha256(path), saved_time(path))


def load_theme_projects(paths: list[Path | str]) -> list[ThemeProject]:
    items = [load_theme_project(p) for p in paths]
    seen: dict[str, Path] = {}
    for item in items:
        key = str(item.path.resolve()).casefold()
        if key in seen:
            raise MergeError(f"Teemaprojekti {item.name} on valittu kahdesti.")
        seen[key] = item.path
    names = [i.name.casefold() for i in items]
    if len(set(names)) != len(names):
        raise MergeError(
            "Kahdella teemaprojektilla on sama tiedostonimi eri kansioissa: nimeä toinen uudelleen, jotta "
            "valinnat voidaan kirjata tiedostonimellä."
        )
    return items


def _by_name(items: list[ThemeProject]) -> list[ThemeProject]:
    return sorted(items, key=lambda i: (i.name.casefold(), i.name))


def _theme_names(item: ThemeProject, rename: bool) -> dict[str, str]:
    """The project's theme names in the merged plan: an unnamed theme (one-map data) is named after
    the project file when there are several projects."""
    out = {}
    for theme in themes_of(item.project.plan_source):
        out[theme.name] = theme.name or (item.stem if rename else "")
    return out


def themes_text(names: list[str]) -> str:
    return ", ".join(plan.theme_label(n) for n in names) or "–"


# --------------------------------------------------------------------------------------
# The saved objects back into source features (K-18)


def _unit_map(project: ConversionProject) -> dict[str, SourceUnit]:
    return {u.id: u for u in project.units}


def _feature_inputs(unit: SourceUnit | None, title: str | None) -> tuple[str | None, str | None, str | None]:
    """(title, text, letter code) of a source feature from its own unit."""
    if unit is None:
        return title, None, None
    return (title if title is not None else unit.heading_raw), unit.raw_text, unit.letter_code_raw


def source_features(
    project: ConversionProject, rename: dict[str, str] | None = None
) -> list[plan.SourceFeature]:
    """Every source feature of a converted plan project: the objects and their copies with the
    title, text and letter code of their own unit (K-18). A copy without its own geometry (format
    10, or exactly the object's) gets the object's."""
    rename = rename or {}
    units = _unit_map(project)
    old = project.format_version < 11
    out = []
    for feature in project.features:
        unit = units.get(feature.source_unit_id or feature.unit_id or "")
        title, text, code = _feature_inputs(unit, feature.title)
        theme = rename.get(feature.theme, feature.theme)
        out.append(
            plan.SourceFeature(
                layer=feature.layer,
                fid=feature.fid,
                feature_type=feature.feature_type,
                geometry=feature.geometry,
                srid=feature.srid,
                title=title,
                text=text,
                letter_code=code,
                name=feature.name,
                description=feature.description,
                background=feature.background,
                theme=theme,
            )
        )
        for item in feature.copies:
            unit = units.get(item.source_unit_id or item.unit_id or "")
            title, text, code = _feature_inputs(unit, None)
            out.append(
                plan.SourceFeature(
                    layer=item.layer,
                    fid=item.fid,
                    feature_type=feature.feature_type,
                    geometry=item.geometry if item.geometry is not None else feature.geometry,
                    srid=feature.srid,
                    title=title,
                    text=text,
                    letter_code=code,
                    name=feature.name if old else item.name,
                    description=feature.description if old else item.description,
                    background=item.background,
                    theme=rename.get(item.theme, item.theme),
                )
            )
    return out


def source_boundaries(
    project: ConversionProject, rename: dict[str, str] | None = None
) -> dict[str, plan.Boundary]:
    """The boundaries of the project's themes as read. A project of format 10 has only the plan's
    boundary (its main theme's); the general regulations of the other themes come from their groups."""
    rename = rename or {}
    source = project.plan_source
    found: dict[str, plan.Boundary] = {}
    if source is None:
        return found
    if source.theme_boundaries:
        for name, b in source.theme_boundaries.items():
            found[rename.get(name, name)] = plan.Boundary(
                b.name,
                b.number,
                b.geometry,
                b.srid,
                general_title=b.general_title,
                general_text=b.general_text,
            )
        return found
    theme_list = themes_of(source)
    main = source.main_theme_used or (theme_list[0].name if theme_list else "")
    info = project.plan
    generals = {u.id: u for u in plan.general_units(project)}
    by_theme: dict[str, SourceUnit] = {}
    for unit_id, theme in source.general_themes.items():
        if unit_id in generals:
            by_theme[theme] = generals[unit_id]
    if len(theme_list) == 1 and generals and not by_theme:
        by_theme[theme_list[0].name] = next(iter(generals.values()))
    for theme in theme_list:
        unit = by_theme.get(theme.name)
        title = unit.heading_raw if unit is not None else None
        default = plan.GENERAL_THEME_TITLE.format(theme=theme.name) if theme.name else plan.GENERAL_TITLE
        if title in (default, plan.GENERAL_TITLE):  # the default title, not one from a field
            title = None
        boundary = plan.Boundary(
            name=None,
            number=None,
            geometry=None,
            srid=info.boundary_srid if info else "",
            general_title=title,
            general_text=unit.raw_text if unit is not None else None,
        )
        if theme.name == main and info is not None:
            boundary.name, boundary.number = given_name(project) or None, info.number
            boundary.geometry, boundary.srid = info.boundary, info.boundary_srid
        if boundary.geometry is not None or boundary.general_text:
            found[rename.get(theme.name, theme.name)] = boundary
    return found


def _fid(value: Any) -> tuple:
    return themes._fid_key(value)


def ordered_features(
    features: list[plan.SourceFeature], theme_list: list[ThemeSource]
) -> list[plan.SourceFeature]:
    """The features in the order one project reads them: the themes, their layers, the fids."""
    theme_index = {t.name: n for n, t in enumerate(theme_list)}
    layer_index: dict[tuple[str, str], int] = {}
    for theme in theme_list:
        for n, layer in enumerate(theme.layers):
            layer_index.setdefault((theme.name, plan.layer_key(layer)), n)
    big = len(theme_list) + 1000
    return sorted(
        features,
        key=lambda f: (
            theme_index.get(f.theme, big),
            layer_index.get((f.theme, f.layer), big),
            f.layer.casefold(),
            _fid(f.fid),
        ),
    )


def source_data(
    features: list[plan.SourceFeature],
    boundaries: dict[str, plan.Boundary],
    theme_list: list[ThemeSource],
    sha: str,
) -> plan.SourceData:
    named = {t.name: boundaries[t.name] for t in theme_list if t.name in boundaries}
    first = next(iter(named.values()), None)
    if first is None and "" in boundaries:
        first = boundaries[""]
    multi = any(t.name for t in theme_list)
    return plan.SourceData(first, ordered_features(features, theme_list), [], sha, named if multi else {})


# --------------------------------------------------------------------------------------
# Content keys and conversions (K-20, K-16)


def content_key(unit: SourceUnit, feature_type: str) -> tuple[str, str, str, str]:
    """The group of a source unit as :func:`plan.group_features` gathers it."""
    return (
        feature_type,
        plan.fold_key(unit.heading),
        plan.fold_key(unit.normalized_text),
        unit.letter_code or "",
    )


def _short(data: Any) -> str:
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def unit_types(project: ConversionProject) -> dict[str, str]:
    types, _, _ = plan._types_and_counts(project.units, project.features)
    return types


def unit_keys(project: ConversionProject) -> dict[str, tuple]:
    """Unit id → content key (the units with objects)."""
    types = unit_types(project)
    return {u.id: content_key(u, types[u.id]) for u in project.units if u.id in types}


def conversion_sig(project: ConversionProject, unit: SourceUnit, keys: dict[str, tuple]) -> str:
    """The conversion of a group: its structure (``versions.proposal_hash``) and the group it was
    merged into by K16."""
    merged = keys.get(unit.duplicates_of or "") if unit.duplicates_of else None
    return _short([versions_log.proposal_hash(unit.proposal), list(merged) if merged else None])


def proposal_summary(kb: KnowledgeBase, unit: SourceUnit) -> str:
    """The conversion in short for the card: letter code, regulations and additional information."""
    proposal = unit.proposal
    if proposal is None:
        return "ei muunnosta"
    parts = []
    if proposal.letter_code:
        parts.append(f"kirjaintunnus {proposal.letter_code}")
    regs = []
    for reg in proposal.regulations:
        infos = ", ".join(
            i.type.value + (f" {i.value.code.value}" if i.value and i.value.code else "")
            for i in reg.additional_infos
        )
        regs.append(reg.type.value + (f" ({infos})" if infos else ""))
    parts.append("kaavamääräykset " + ("; ".join(regs) if regs else "–"))
    if proposal.recommendations:
        parts.append(f"kaavasuosituksia {len(proposal.recommendations)}")
    if proposal.status == "muokattu":
        parts.append("käyttäjän versio")
    return ", ".join(parts)


# --------------------------------------------------------------------------------------
# Checks before merging (K-15 b: shown, do not prevent)


@dataclass(frozen=True)
class ProjectRow:
    """A line of the list of *Yhdistä teemaprojektit…*."""

    file: str
    themes: str
    groups: int
    features: int
    saved: str
    versions: str
    notes: tuple[str, ...] = ()


@dataclass
class MergeCheck:
    rows: list[ProjectRow]
    notes: list[str] = field(default_factory=list)  # differences shown to the merger
    errors: list[str] = field(default_factory=list)  # prevent merging

    @property
    def ok(self) -> bool:
        return not self.errors


def fi_time(at: str | None) -> str:
    if not at:
        return "–"
    try:
        moment = datetime.fromisoformat(at)
    except ValueError:
        return at
    return f"{moment.day}.{moment.month}.{moment.year} {moment:%H.%M}"


def given_name(project: ConversionProject) -> str:
    """The plan name of a project unless it is the default from its themes (``plan.default_plan_name``):
    that name is not the plan's, so it is neither merged nor compared."""
    info = project.plan
    if info is None or not info.name:
        return ""
    if not (project.plan_source and project.plan_source.plan.get("nimi")):
        if info.name == plan.default_plan_name(project.plan_source):
            return ""
    return info.name


def plan_values(project: ConversionProject) -> dict[str, str]:
    info = project.plan
    if info is None:
        return {}
    return {
        "name": given_name(project),
        "number": info.number or "",
        "plan_type": info.plan_type.value if info.plan_type else "",
        "lifecycle": info.lifecycle.rsplit("/", 1)[-1] if info.lifecycle else "",
        "legal_effect": (info.legal_effect or "").rsplit("/", 1)[-1],
        "scale": str(info.scale or ""),
        "municipality": info.municipality or "",
        "srid": info.srid or "",
    }


def _srids(project: ConversionProject) -> set[str]:
    return {f.srid for f in project.features if f.srid}


def check_projects(
    kb: KnowledgeBase, items: list[ThemeProject], *, transform: Transform | None = None
) -> MergeCheck:
    """The projects to merge and what differs between them: the format and knowledge base
    versions, the themes (the same theme in two projects is asked), the plan information and the
    coordinate systems (an error on the command line)."""
    rows, notes, errors = [], [], []
    rename = len(items) > 1
    owners: dict[str, list[str]] = {}
    for item in _by_name(items):
        project = item.project
        names = list(_theme_names(item, rename).values())
        for name in names:
            owners.setdefault(name, []).append(item.name)
        row_notes = []
        if project.format_version < 11:  # before the copies' own geometry and the theme boundaries
            row_notes.append(
                f"Tallennettu vanhemmalla versiolla (muoto {project.format_version}): kopioiden geometria tulee "
                "kohteesta ja muiden kuin pääteeman rajaukset puuttuvat."
            )
        if project.meta.knowledge_version and project.meta.knowledge_version != kb.version:
            row_notes.append(
                f"Tietopohja {project.meta.knowledge_version} (nyt {kb.version}): muunnetaan nykyisellä."
            )
        source = project.plan_source
        if source is not None and not source.theme_project and len(items) > 1:
            row_notes.append("Ei merkitty teemaprojektiksi: yhdistetään silti.")
        if any(not t for t in _theme_names(item, False)):
            row_notes.append(f"Teemalla ei ole nimeä: se nimetään tiedoston mukaan ({item.stem}).")
        units = {u for f in project.features for u in f.unit_ids()}
        rows.append(
            ProjectRow(
                item.name,
                themes_text(names),
                len(units),
                themes.source_count(project),
                fi_time(item.saved),
                f"{project.meta.assistant_version or '–'}, tietopohja {project.meta.knowledge_version or '–'}",
                tuple(row_notes),
            )
        )
        notes += [f"{item.name}: {n}" for n in row_notes]
    for name, files in owners.items():
        if len(files) > 1:
            notes.append(
                f"Teema {plan.theme_label(name)} on projekteissa {', '.join(files)}: valitse, kumman teema otetaan "
                f"(kortti {THEME_QUESTION})."
            )
    values = {item.name: plan_values(item.project) for item in items}
    for key, label in PLAN_LABELS.items():
        found = {name: v.get(key, "") for name, v in values.items()}
        if len(set(found.values())) > 1:
            shown = ", ".join(f"{v or '–'} ({n})" for n, v in sorted(found.items()))
            if key == "srid":
                srids = sorted({s for item in items for s in _srids(item.project)})
                if transform is None and len(srids) > 1:
                    errors.append(
                        f"Projektit ovat eri koordinaattijärjestelmissä ({shown}). Komentorivi ei muunna "
                        "koordinaatteja: vie projektit samassa järjestelmässä tai yhdistä QGISissa."
                    )
                    continue
            notes.append(
                f"Kaavan tiedot eroavat: {label} {shown}. Kootun kaavan tiedot annetaan vaiheessa 3 Kaava."
            )
    policies: dict[str, dict[str, str]] = {}
    for item in items:
        for choice in item.project.policy_choices:
            if choice.source == "kayttaja":
                policies.setdefault(choice.id, {})[item.name] = choice.option
    for policy, by_file in sorted(policies.items()):
        if len(set(by_file.values())) > 1 or len(by_file) < len(items):
            shown = ", ".join(f"{o} ({n})" for n, o in sorted(by_file.items()))
            notes.append(
                f"Linjaus {policy} on valittu eri tavoin: {shown}. Yhdistetty kaava käyttää pääteeman projektin valintaa."
            )
    return MergeCheck(rows, notes, errors)


# --------------------------------------------------------------------------------------
# The merger's questions


def _matches_option(option: str, item: ThemeProject) -> bool:
    wanted = option.strip().casefold()
    return wanted in (item.name.casefold(), item.stem.casefold(), str(item.path).casefold())


def _answer(
    decisions: list[Decision],
    question: InterpretationQuestion,
    heading: str | None,
    letter_code: str | None,
    by_option: dict[str, list[ThemeProject]],
) -> tuple[str | None, Decision | None]:
    """The merger's answer to a question: the decision of the same question (the same
    conversions), or one by title (e.g. from a settings file) naming a project file."""
    for decision in reversed(decisions):
        if decision.kind != question.kind:
            continue
        exact = decision.question_id == question.id
        by_title = (
            not decision.question_id.startswith(f"{question.kind}-")
            and heading is not None
            and (
                plan.fold_key(decision.heading) == plan.fold_key(heading)
                and (decision.letter_code or None) == (letter_code or None)
            )
        )
        if not (exact or by_title):
            continue
        for option_id, members in by_option.items():
            if decision.option == option_id or any(_matches_option(decision.option, m) for m in members):
                return option_id, decision
    return None, None


def _recommended(by_option: dict[str, list[ThemeProject]], main_projects: set[str]) -> str:
    def rank(option_id: str) -> tuple:
        members = by_option[option_id]
        has_main = any(m.name in main_projects for m in members)
        latest = max(m.saved for m in members)
        return (not has_main, _neg(latest), option_id.casefold())

    return min(by_option, key=rank)


def _neg(text: str) -> tuple:
    return tuple(-ord(c) for c in text)


@dataclass
class MergeResult:
    project: ConversionProject
    check: MergeCheck
    questions: list[InterpretationQuestion]
    notes: list[str]  # what merging did or noticed (into the report)
    result: plan.PlanResult
    changed: list[str] = field(default_factory=list)  # *Päivitä yhdistelmä*: the projects that changed
    stale: list[str] = field(default_factory=list)  # earlier answers that no longer apply

    @property
    def open_questions(self) -> list[InterpretationQuestion]:
        return [q for q in self.questions if q.answer is None]


def decision_sig(decision: Decision) -> str:
    return _short(
        [
            "d",
            decision.kind,
            decision.heading,
            decision.letter_code,
            decision.option,
            decision.scope,
            decision.basis,
            decision.by,
            decision.at,
        ]
    )


def version_sig(version: UserVersion) -> str:
    return _short(
        [
            "v",
            version.heading,
            version.letter_code,
            version.source_hash,
            versions_log.version_sig(version),
            version.at,
        ]
    )


def merger_own(project: ConversionProject | None) -> tuple[list[Decision], list[UserVersion]]:
    """The merger's own decisions and versions in a merged plan: the answers to the merger's
    questions and what was not copied from the theme projects (kept on an update)."""
    if project is None:
        return [], []
    inputs = set(project.plan_source.merge_inputs if project.plan_source else [])
    decisions = [d for d in project.decisions if d.kind in MERGE_KINDS or decision_sig(d) not in inputs]
    versions = [v for v in project.versions if version_sig(v) not in inputs]
    return decisions, versions


def _transform_project(project: ConversionProject, srid: str, transform: Transform) -> None:
    for feature in project.features:
        if feature.srid and feature.srid != srid:
            source = feature.srid
            feature.geometry = transform(feature.geometry, source, srid)
            for item in feature.copies:
                if item.geometry is not None:
                    item.geometry = transform(item.geometry, source, srid)
            feature.srid = srid
    plan_source = project.plan_source
    if plan_source is not None:
        for boundary in plan_source.theme_boundaries.values():
            if boundary.geometry is not None and boundary.srid and boundary.srid != srid:
                boundary.geometry = transform(boundary.geometry, boundary.srid, srid)
                boundary.srid = srid
    info = project.plan
    if info is not None and info.boundary is not None and info.boundary_srid and info.boundary_srid != srid:
        info.boundary = transform(info.boundary, info.boundary_srid, srid)
        info.boundary_srid = srid


def merge_projects(
    kb: KnowledgeBase,
    items: list[ThemeProject],
    *,
    plan_values_given: dict[str, Any] | None = None,
    main_theme: str = "",
    decisions: list[Decision] | None = None,
    versions: list[UserVersion] | None = None,
    overrides: dict[str, str] | None = None,
    letter_codes: dict[str, str] | None = None,
    theme_order: list[str] | None = None,
    transform: Transform | None = None,
    srid: str | None = None,
    fixes: list[GeometryFix] | None = None,
) -> MergeResult:
    """Merge theme projects into one plan project.

    ``plan_values_given`` is the merger's plan information (``kaava`` of the settings, or the
    form *4 Kaava*); None = the main theme's project's. ``decisions`` and ``versions`` are the
    merger's own: the answers to the merger's questions and anything decided in the merged plan
    (they win over the projects'). ``theme_order`` orders the themes (e.g. the settings file's);
    by default the main theme's project first and then the files by name."""
    if not items:
        raise MergeError("Valitse yhdistettävät teemaprojektit.")
    check = check_projects(kb, items, transform=transform)
    if check.errors:
        raise MergeError(" ".join(check.errors))
    items = [dataclasses.replace(i, project=copy.deepcopy(i.project)) for i in _by_name(items)]
    merger_decisions = list(decisions or [])
    notes: list[str] = []
    stale: list[str] = []
    # Coordinate systems: the merger's, else the first project's (by name); QGIS transforms.
    target = (
        srid
        or str((plan_values_given or {}).get("srid") or "")
        or next(iter(sorted(_srids(items[0].project))), "")
    )
    if transform is not None and target:
        for item in items:
            _transform_project(item.project, target, transform)
    rename = len(items) > 1
    renames = {i.name: _theme_names(i, rename) for i in items}
    # -- themes: the same theme in two projects is asked (KT) -------------------------------
    owners: dict[str, list[ThemeProject]] = {}
    for item in items:
        for name in renames[item.name].values():
            owners.setdefault(name, []).append(item)
    questions: list[InterpretationQuestion] = []
    theme_owner: dict[str, ThemeProject] = {}
    for name, members in owners.items():
        if len(members) == 1:
            theme_owner[name] = members[0]
            continue
        by_option = {m.name: [m] for m in members}
        question = InterpretationQuestion(
            id=f"{MERGE_THEME}-{name}",
            kind=MERGE_THEME,
            question=f"{THEME_QUESTION} – {plan.theme_label(name)}",
            options=[
                QuestionOption(
                    m.name,
                    f"Teema projektista {m.name}",
                    f"Tallennettu {fi_time(m.saved)}; teeman kohteita "
                    f"{sum(1 for f in source_features(m.project, renames[m.name]) if f.theme == name)}.",
                )
                for m in members
            ],
            basis=(
                f"Teema {plan.theme_label(name)} on projekteissa {', '.join(m.name for m in members)}. Yhdistettyyn "
                "kaavaan otetaan yhden projektin teema: sen tasot, kohteet ja kansalliset kaavoitusteemat. "
                "Oletus on viimeksi tallennettu projekti."
            ),
        )
        question.recommendation = _recommended(by_option, set())
        answer, _ = _answer(merger_decisions, question, name, None, by_option)
        if answer is not None:
            question.answer, question.resolved_by = answer, "kayttaja"
        theme_owner[name] = by_option[answer or question.recommendation][0]
        questions.append(question)
    # -- the themes and features of the merged plan ----------------------------------------
    merged_themes: dict[str, ThemeSource] = {}
    features: list[plan.SourceFeature] = []
    boundaries: dict[str, plan.Boundary] = {}
    for item in items:
        names = renames[item.name]
        kept = {new for new in names.values() if theme_owner.get(new) is item}
        for theme in themes_of(item.project.plan_source):
            new = names[theme.name]
            if new in kept:
                copied = copy.deepcopy(theme)
                copied.name = new
                merged_themes[new] = copied
        features += [f for f in source_features(item.project, names) if f.theme in kept]
        for name, boundary in source_boundaries(item.project, names).items():
            if name in kept:
                boundaries[name] = boundary
    order = [n for n in (theme_order or []) if n in merged_themes]
    by_project = sorted(items, key=lambda i: i.name.casefold())
    sha = _short(sorted(i.sha256 for i in items))
    provisional = [
        merged_themes[n]
        for n in [*order, *(n for i in by_project for n in renames[i.name].values())]
        if n in merged_themes
    ]
    provisional = list({t.name: t for t in provisional}.values())
    main = main_theme if main_theme in merged_themes else ""
    pre_source = PlanSource(themes=provisional, main_theme=main)
    pre_settings = plan.PlanSettings(pre_source, dict(plan_values_given or {}))
    pre = plan.gather(kb, pre_settings, source_data(features, boundaries, provisional, sha))
    main_used = pre.main
    main_owner = theme_owner.get(main_used)
    if not order:
        first = [main_owner] if main_owner is not None else []
        ranked = first + [i for i in by_project if i is not main_owner]
        order = list(
            dict.fromkeys(n for i in ranked for n in renames[i.name].values() if theme_owner.get(n) is i)
        )
    theme_list = [merged_themes[n] for n in order] + [t for n, t in merged_themes.items() if n not in order]
    data = source_data(features, boundaries, theme_list, sha)
    source = PlanSource(themes=theme_list, main_theme=main)
    one = len(theme_list) == 1 and not theme_list[0].name and not theme_list[0].national_themes
    if one:
        source = PlanSource(theme_list[0].boundary, theme_list[0].layers)
    base = (main_owner or items[0]).project
    values = dict(plan_values_given) if plan_values_given is not None else dict(base.plan_source.plan)
    values.setdefault("kaavataso", base.meta.plan_level)
    if target and transform is not None:
        values["srid"] = target
    settings = plan.PlanSettings(source, values)
    pre = plan.gather(kb, plan.PlanSettings(copy.deepcopy(source), dict(values)), data)
    merged_keys = {
        content_key(u, pre.grouping.types[u.id]): u.id
        for u in pre.grouping.units
        if u.id in pre.grouping.types
    }
    main_projects = {main_owner.name} if main_owner is not None else set()
    # -- groups: the same group converted differently is asked (KY, K-16 b) -----------------
    keys_of = {i.name: unit_keys(i.project) for i in items}
    entries: dict[tuple, list[tuple[ThemeProject, SourceUnit, str]]] = {}
    for item in items:
        keys = keys_of[item.name]
        for unit in item.project.units:
            key = keys.get(unit.id)
            if key is None or key not in merged_keys or unit.proposal is None:
                continue
            entries.setdefault(key, []).append((item, unit, conversion_sig(item.project, unit, keys)))
    excluded: dict[str, set[tuple]] = {i.name: set() for i in items}
    chosen_for: dict[tuple, list[ThemeProject]] = {}
    answers: list[Decision] = []
    for key, found in sorted(entries.items(), key=lambda kv: merged_keys[kv[0]]):
        sigs: dict[str, list[ThemeProject]] = {}
        units: dict[str, SourceUnit] = {}
        for item, unit, sig in found:
            sigs.setdefault(sig, []).append(item)
            units.setdefault(sig, unit)
        if len(sigs) < 2:
            continue
        by_option = {members[0].name: members for members in sigs.values()}
        unit_of = {members[0].name: units[sig] for sig, members in sigs.items()}
        heading = next(iter(units.values())).heading
        letter = next(iter(units.values())).letter_code
        type_label = plan.TYPE_LABELS.get(key[0], key[0])
        question = InterpretationQuestion(
            id=f"{MERGE_GROUP}-{_short(list(key))}-{_short(sorted(sigs))}",
            kind=MERGE_GROUP,
            question=f"{GROUP_QUESTION} – {heading or '(ei otsikkoa)'} ({type_label.lower()})",
            options=[
                QuestionOption(
                    option_id,
                    f"Muunnos projektista {', '.join(m.name for m in members)}",
                    proposal_summary(kb, unit_of[option_id]),
                )
                for option_id, members in by_option.items()
            ],
            basis=(
                f"Ryhmä {merged_keys[key]} ({type_label.lower()}, sama otsikko ja teksti) on muunnettu teemaprojekteissa "
                "eri tavoin. Yhdistettyyn kaavaan otetaan valitun projektin muunnos: sen ratkaisut ja käyttäjän versio. "
                "Valinta kirjataan päätöslokiin."
            ),
        )
        question.recommendation = _recommended(by_option, main_projects)
        answer, decision = _answer(merger_decisions, question, heading, letter, by_option)
        if answer is not None:
            question.answer, question.resolved_by = answer, "kayttaja"
            answers.append(
                Decision(
                    question_id=question.id,
                    unit_id=merged_keys[key],
                    option=answer,
                    by=decision.by if decision and decision.by else MERGER,
                    at=decision.at if decision and decision.at else versions_log.now(),
                    basis=decision.basis if decision else "",
                    kind=MERGE_GROUP,
                    heading=heading,
                    letter_code=letter,
                )
            )
        chosen = by_option[answer or question.recommendation]
        chosen_for[key] = chosen
        for item in items:
            if item not in chosen:
                excluded[item.name].add(key)
        questions.append(question)
    for question in questions:
        if question.kind == MERGE_THEME and question.answer is not None:
            old = next(
                (
                    d
                    for d in reversed(merger_decisions)
                    if d.kind == MERGE_THEME and d.question_id == question.id
                ),
                None,
            )
            answers.append(
                Decision(
                    question_id=question.id,
                    unit_id="",
                    option=question.answer,
                    by=old.by if old and old.by else MERGER,
                    at=old.at if old and old.at else versions_log.now(),
                    basis=old.basis if old else "",
                    kind=MERGE_THEME,
                    heading=question.id.split("-", 1)[1],
                )
            )
    asked = {q.id for q in questions}
    for decision in merger_decisions:
        if decision.kind in MERGE_KINDS and decision.question_id.startswith(f"{decision.kind}-"):
            if decision.question_id not in asked and not any(
                a.question_id == decision.question_id for a in answers
            ):
                stale.append(
                    f"Aiempi valinta ({decision.heading or decision.question_id}: {decision.option}) ei enää koske "
                    "yhdistelmää: muunnokset ovat muuttuneet tai ero on poistunut. Tarkista kortit."
                )
    # -- decisions, versions, letter codes and policies of the projects -------------------
    copied_decisions: list[Decision] = []
    copied_versions: list[UserVersion] = []
    for item in items:
        project, keys = item.project, keys_of[item.name]
        units = project.units
        for decision in project.decisions:
            if decision.kind in MERGE_KINDS:
                continue
            targeted = [u for u in units if decision_log.targets(decision, u)]
            if decision.kind == plan.MERGE_QUESTION:
                targeted = [u for u in units if u.id == decision.unit_id] or targeted
            if any(keys.get(u.id) in excluded[item.name] for u in targeted):
                continue
            moved = copy.deepcopy(decision)
            if decision.kind == plan.MERGE_QUESTION or decision.heading is None:
                key = next((keys.get(u.id) for u in targeted if keys.get(u.id)), None)
                new = merged_keys.get(key) if key else None
                if new is None:
                    continue
                moved.unit_id = new
                moved.question_id = f"{new}-{decision.kind}"
            copied_decisions.append(moved)
        for version in project.versions:
            targeted = [
                u
                for u in units
                if versions_log.matches(version, u) and version.source_hash == versions_log.source_hash(u)
            ]
            if any(keys.get(u.id) in excluded[item.name] for u in targeted):
                continue
            copied_versions.append(copy.deepcopy(version))
    own_decisions = [d for d in merger_decisions if d.kind not in MERGE_KINDS]
    all_decisions = decision_log.merge_decisions(copied_decisions, own_decisions)
    own_versions = list(versions or [])
    seen_versions: set[str] = set()
    all_versions = []
    for version in [*own_versions, *copied_versions]:
        sig = version_sig(version)
        if sig not in seen_versions:
            seen_versions.add(sig)
            all_versions.append(version)
    ranked_items = [main_owner, *(i for i in items if i is not main_owner)] if main_owner else list(items)
    codes: dict[str, str] = {}
    for item in ranked_items:
        for heading, code in item.project.plan_source.letter_codes.items():
            if heading in codes and codes[heading] != code:
                notes.append(
                    f"Otsikon {heading} kirjaintunnus on eri projekteissa ({codes[heading]} ja {code} projektissa "
                    f"{item.name}): käytetään tunnusta {codes[heading]}."
                )
                continue
            codes.setdefault(heading, code)
    for key, chosen in chosen_for.items():
        heading = key[1]
        chosen_code = next(
            (
                c.project.plan_source.letter_codes.get(heading)
                for c in chosen
                if heading in c.project.plan_source.letter_codes
            ),
            None,
        )
        if chosen_code:
            codes[heading] = chosen_code
        else:
            codes.pop(heading, None)
    codes.update(letter_codes or {})
    settings.letter_codes = codes
    policy_values: dict[str, str] = {}
    for item in reversed(ranked_items):
        for choice in item.project.policy_choices:
            if choice.source == "kayttaja":
                policy_values[choice.id] = choice.option
    policy_values.update(overrides or {})
    settings.overrides = policy_values
    # -- convert ---------------------------------------------------------------------------
    result = plan.build(kb, settings, data, decisions=[*all_decisions, *answers], versions=all_versions)
    project = result.project
    merged = project.plan_source
    merged.theme_project = False
    merged.handover = None  # a handover belongs to its theme project (ADR-0029)
    merged.handover_note = None
    merged.merged_from = [
        MergedProject(
            str(i.path),
            i.sha256,
            list(renames[i.name].values()),
            i.saved,
            i.project.meta.assistant_version,
            i.project.meta.knowledge_version,
            i.project.format_version,
        )
        for i in items
    ]
    merged.merge_questions = questions
    merged.merge_inputs = sorted(
        {
            decision_sig(d)
            for d in project.decisions
            if d.kind not in MERGE_KINDS and _copied(d, copied_decisions, own_decisions)
        }
        | {
            version_sig(v)
            for v in project.versions
            if version_sig(v) in {version_sig(c) for c in copied_versions}
            and version_sig(v) not in {version_sig(o) for o in own_versions}
        }
    )
    # Approved geometry fixes (4C, K-10) follow their objects to the new keys.
    new_keys = {(layer, str(fid)): f.key for f in project.features for layer, fid in f.sources()}
    found_fixes: dict[str, GeometryFix] = {}
    for item in items:
        old_keys = {f.key: (f.layer, str(f.fid)) for f in item.project.features}
        for fix in item.project.plan_source.geometry_fixes:
            where = old_keys.get(fix.key)
            new = new_keys.get(where) if where else None
            if new is not None:
                found_fixes.setdefault(new, dataclasses.replace(fix, key=new))
    for fix in fixes or []:  # the merger's own (keys of the merged plan)
        found_fixes[fix.key] = fix
    merged.geometry_fixes = list(found_fixes.values())
    notes += [n for n in check.notes]
    for question in questions:
        state = (
            f"valittu {question.answer}"
            if question.answer is not None
            else f"ei vielä valittu, käytetään oletusta {question.recommendation}"
        )
        notes.append(f"{question.question}: {state}.")
    notes += stale
    details = project.provenance[0].details
    details["yhdistaminen"] = notes
    return MergeResult(project, check, questions, notes, result, stale=stale)


def _recorded_as(given: Decision, stored: Decision) -> bool:
    """``stored`` is ``given`` as the conversion's decision log recorded it: the log fills a
    missing time and a missing title and letter code from the unit (``decisions.record``)."""
    filled = dataclasses.replace(
        given,
        at=given.at or stored.at,
        heading=given.heading if given.heading is not None else stored.heading,
        letter_code=given.letter_code if given.heading is not None else stored.letter_code,
    )
    return decision_sig(filled) == decision_sig(stored)


def _copied(decision: Decision, copied: list[Decision], own: list[Decision]) -> bool:
    return any(_recorded_as(c, decision) for c in copied) and not any(_recorded_as(o, decision) for o in own)


# --------------------------------------------------------------------------------------
# *Päivitä yhdistelmä* and converting a plan from its saved objects


def merged_files(project: ConversionProject | None) -> list[MergedProject]:
    source = project.plan_source if project is not None else None
    return list(source.merged_from) if source is not None else []


def changed_projects(project: ConversionProject) -> list[str]:
    """The theme projects that have changed (checksum) or are missing since the merge."""
    out = []
    for merged in merged_files(project):
        path = Path(merged.file)
        if not path.exists():
            out.append(f"{path.name} (ei löydy)")
        elif file_sha256(path) != merged.sha256:
            out.append(path.name)
    return out


def _merger_letter_codes(project: ConversionProject, items: list[ThemeProject]) -> dict[str, str]:
    """Letter codes the merger gave in the merged plan (not those of the projects)."""
    theirs: dict[str, set[str]] = {}
    for item in items:
        for heading, code in item.project.plan_source.letter_codes.items():
            theirs.setdefault(heading, set()).add(code)
    source = project.plan_source
    return {h: c for h, c in (source.letter_codes if source else {}).items() if c not in theirs.get(h, set())}


def update_merge(
    kb: KnowledgeBase,
    project: ConversionProject,
    *,
    plan_values_given: dict[str, Any] | None = None,
    main_theme: str | None = None,
    decisions: list[Decision] | None = None,
    versions: list[UserVersion] | None = None,
    overrides: dict[str, str] | None = None,
    transform: Transform | None = None,
    srid: str | None = None,
    paths: list[Path | str] | None = None,
) -> MergeResult:
    """*Päivitä yhdistelmä*: the theme projects of a merged plan merged again. The merger's
    answers stay while the conversions they chose between are the same; the merger's own
    decisions, versions, letter codes, plan information and approved fixes stay.
    ``decisions`` and ``versions`` default to the merger's own in ``project``. ``paths``: the
    theme projects to merge now (the assembly's list: projects added or removed since), by
    default those merged before."""
    files = merged_files(project)
    if not files:
        raise MergeError(
            "Kaavaa ei ole yhdistetty teemaprojekteista: Päivitä yhdistelmä ei ole käytettävissä."
        )
    wanted = [str(p) for p in paths] if paths is not None else [m.file for m in files]
    missing = [p for p in wanted if not Path(p).exists()]
    if missing:
        raise MergeError(
            "Teemaprojekteja ei löydy: "
            + ", ".join(missing)
            + ". Siirrä ne takaisin tai poista ne luettelosta (1 Teemaprojektit)."
        )
    before = {Path(m.file).name: m.sha256 for m in files}
    items = load_theme_projects(wanted)
    own_decisions, own_versions = merger_own(project)
    source = project.plan_source
    result = merge_projects(
        kb,
        items,
        plan_values_given=plan_values_given if plan_values_given is not None else dict(source.plan),
        main_theme=source.main_theme if main_theme is None else main_theme,
        decisions=own_decisions if decisions is None else decisions,
        versions=own_versions if versions is None else versions,
        overrides=overrides,
        letter_codes=_merger_letter_codes(project, items),
        theme_order=[t.name for t in themes_of(source)],
        transform=transform,
        srid=srid or (project.plan.srid if project.plan else None),
        fixes=list(source.geometry_fixes),
    )
    result.changed = [i.name for i in items if before.get(i.name) != i.sha256]
    return result


def rebuild(
    kb: KnowledgeBase,
    project: ConversionProject,
    settings: plan.PlanSettings,
    *,
    decisions: list[Decision] | None = None,
    versions: list[UserVersion] | None = None,
) -> plan.PlanResult:
    """Convert a plan again from the objects saved in it, without its source layers (K-18): a
    merged plan whose layers are on the planners' computers. The themes are those of
    ``settings`` (e.g. another main theme); a theme removed from them leaves out its objects."""
    data = stored_data(project, settings)
    return plan.build(kb, settings, data, decisions=decisions, versions=versions)


def stored_data(project: ConversionProject, settings: plan.PlanSettings) -> plan.SourceData:
    """The source features and boundaries saved in a plan project, for the themes of
    ``settings`` (K-18): what the layers would give, without the layers."""
    theme_list = themes_of(settings.source)
    names = {t.name for t in theme_list}
    features = [f for f in source_features(project) if f.theme in names]
    if not features:
        raise MergeError("Kaavassa ei ole tallennettuja kohteita näille teemoille: kokoa kaava tasoilta.")
    boundaries = {n: b for n, b in source_boundaries(project).items() if n in names}
    sha = (project.sources[0].sha256 if project.sources else None) or ""
    return source_data(features, boundaries, theme_list, sha)


def is_merged(project: ConversionProject | None) -> bool:
    return bool(merged_files(project))


def transform_project(project: ConversionProject, srid: str, transform: Transform) -> None:
    """A merged plan's saved geometries into another coordinate system (export without the
    source layers); the plan's coordinate system changes with them."""
    _transform_project(project, srid, transform)
    if project.plan is not None:
        project.plan.srid = srid
    if project.plan_source is not None:
        project.plan_source.plan["srid"] = srid


# --------------------------------------------------------------------------------------
# The dock: the merger's cards, the theme table and the plan step


def answer_decision(question: InterpretationQuestion, option: str, basis: str = "") -> Decision:
    """The merger's choice on a card (``KY`` or ``KT``) as a decision of the decision log."""
    if option not in {o.id for o in question.options}:
        raise MergeError(f"Valinta {option} ei ole kortin {question.question} vaihtoehto.")
    heading: str | None
    letter: str | None = None
    if question.kind == MERGE_THEME:
        heading = question.id.split("-", 1)[1]
    else:
        text = question.question.split(" – ", 1)[1] if " – " in question.question else ""
        heading = text.rsplit(" (", 1)[0] if " (" in text else text or None
        if heading == "(ei otsikkoa)":
            heading = None
    return Decision(
        question_id=question.id,
        unit_id="",
        option=option,
        by=MERGER,
        at=versions_log.now(),
        basis=basis,
        kind=question.kind,
        heading=heading,
        letter_code=letter,
    )


def with_answer(decisions: list[Decision], decision: Decision) -> list[Decision]:
    """The decisions with the merger's new answer (the earlier answer to the same card goes)."""
    return [d for d in decisions if d.question_id != decision.question_id] + [decision]


def theme_files(source: PlanSource | None) -> dict[str, str]:
    """Theme → the theme project (file name) it was taken from (*Projekti* of the theme table)."""
    if source is None:
        return {}
    out: dict[str, str] = {}
    for merged in source.merged_from:
        for name in merged.themes:
            out.setdefault(name, Path(merged.file).name)
    for question in source.merge_questions:
        if question.kind == MERGE_THEME:
            out[question.id.split("-", 1)[1]] = question.answer or question.recommendation or ""
    return out


def merged_text(project: ConversionProject | None) -> str:
    """The theme projects of a merged plan for the plan step (*4 Kaava*), one line each."""
    files = merged_files(project)
    if not files:
        return ""
    lines = []
    for merged in files:
        lines.append(
            f"{Path(merged.file).name}: {themes_text(merged.themes)}; tallennettu {fi_time(merged.saved)}"
        )
    source = project.plan_source
    asked = len(source.merge_questions)
    open_count = sum(1 for q in source.merge_questions if q.answer is None)
    tail = f"Yhdistämisen kortteja {asked}" + (f", valitsematta {open_count}" if open_count else "") + "."
    return "\n".join([*lines, tail]) if asked else "\n".join(lines)


def update_text(project: ConversionProject | None) -> str:
    """The state of the theme projects for *Päivitä yhdistelmä*."""
    if not is_merged(project):
        return ""
    changed = changed_projects(project)
    if not changed:
        return "Teemaprojektit ovat ennallaan yhdistämisen jälkeen."
    return (
        f"Muuttuneet teemaprojektit: {', '.join(changed)}. Päivitä yhdistelmä yhdistää ne uudelleen; "
        "valintasi säilyvät, kun muunnokset ovat ennallaan."
    )
