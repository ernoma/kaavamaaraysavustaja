"""The whole plan (Ryhti ``Plan``) from spatial data (ADR-0025, plan chapter 4.6).

The plan boundary, one plan object per source feature (a multi-part feature stays one object,
K-9, except a multi-part area reservation where Syke checks the cover: one object per part, GH-01),
the area reservations in an order in which each touches an earlier one (GH-02), approved fixes
of invalid geometries (K-10; ``core.geometry``), the regulation groups of the present conversion (:func:`ryhti_json.group_json`) and the
object–group relations, and the general regulation groups from the boundary layer (not linked to
objects; suunnitelma_yleismaaraykset_paikkatietoaineistosta.md). With source themes (ADR-0028) the
copies of a feature are one object (linked to the groups of all its copies), the regulations and
recommendations get the national planning themes of their group (``planThemes``, K-8) and the keys
of the groups and their regulations come from their content (K-20). An object gets
a name only from a name field (K-6). Coordinates are rounded to millimetres and points repeated
after rounding are removed (Ryhti ``req-geom-secondary-coordinates-not-allowed``). The geometries
are in the export coordinate system already: the QGIS part transforms them, the command line
exports in the source system.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from kaavamaaraysavustaja.core.geometry import (
    DECIMALS,
    clean_geometry,
    cover_note,
    export_objects,
    report_lines,
)
from kaavamaaraysavustaja.core.model import FEATURE_TYPES, ConversionProject, RuleResult
from kaavamaaraysavustaja.core.rules.plan_checks import is_exported, is_exported_general
from kaavamaaraysavustaja.exporters.ryhti_json import group_json
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

if TYPE_CHECKING:
    from kaavamaaraysavustaja.core.geometry import GeometryCheck

__all__ = ["DECIMALS", "clean_geometry", "plan_json", "report_markdown"]


def _ordered_groups(project: ConversionProject) -> tuple[list[Any], dict[str, str]]:
    """(the units of ``planRegulationGroups`` in their order, unit id → the group's key)."""
    from kaavamaaraysavustaja.core.plan import group_content_key, namespace

    info = project.plan
    exported = {u.id: u for u in project.units if is_exported(u)}
    types: dict[str, str] = {}
    for feature in project.features:
        for unit_id in feature.unit_ids():
            if unit_id in exported:
                types.setdefault(unit_id, feature.feature_type)
    # Groups without objects are left out; numbers run in the order of the feature types.
    ordered = sorted(
        (u for u in project.units if u.id in types),
        key=lambda u: FEATURE_TYPES.index(types[u.id]),
    )
    # Keys from the content (ADR-0028, K-20) and the national planning themes (K-8).
    ns = namespace(info.number or info.name)
    keys = {unit.id: group_content_key(ns, unit, types[unit.id]) for unit in ordered}
    return ordered, keys


def group_key(project: ConversionProject, unit: Any) -> str | None:
    """The key of a unit's group in :func:`plan_json` (None = the group is not exported)."""
    if unit.kind == "yleismaarays":
        return unit.proposal.key if unit.proposal else None
    return _ordered_groups(project)[1].get(unit.id)


def plan_json(kb: KnowledgeBase, project: ConversionProject) -> dict[str, Any]:
    """The Ryhti ``Plan`` of a project made from spatial data (``kma kaava`` or the dock)."""
    from kaavamaaraysavustaja.core.themes import group_themes

    info = project.plan
    if info is None:
        raise ValueError("Muunnosprojektissa ei ole kaavaa (kaava paikkatietoaineistosta, kma kaava).")
    ordered, keys = _ordered_groups(project)
    codes = group_themes(project)
    groups = [
        group_json(
            unit.proposal,
            group_number=n,
            lifecycle=info.lifecycle,
            key=keys[unit.id],
            themes=codes.get(unit.id),
        )
        for n, unit in enumerate(ordered, 1)
    ]
    for number, data in enumerate(groups, 1):  # also over a number saved in the proposal
        data["groupNumber"] = number
    # General regulations: not linked to objects; their numbers go on after the groups (K-9).
    general = [
        group_json(
            unit.proposal,
            lifecycle=info.lifecycle,
            key=unit.proposal.key or None,
            themes=codes.get(unit.id),
        )
        for unit in project.units
        if is_exported_general(unit)
    ]
    for number, data in enumerate(general, len(groups) + 1):
        data["groupNumber"] = number
    objects, relations = [], []
    exported_objects, _ = export_objects(kb, project)
    for export in exported_objects:
        feature = export.feature
        item: dict[str, Any] = {
            "planObjectKey": export.key,
            "lifeCycleStatus": info.lifecycle,
            "undergroundStatus": info.underground,
            "geometry": {"srid": feature.srid, "geometry": export.geometry},
        }
        if feature.name:
            item["name"] = {"fin": feature.name}
        if feature.description:
            item["description"] = {"fin": feature.description}
        objects.append(item)
        for unit_id in feature.unit_ids():  # copies with another title or text add a group (K-4)
            if unit_id in keys:
                relations.append({"planObjectKey": export.key, "planRegulationGroupKey": keys[unit_id]})
    plan: dict[str, Any] = {"planKey": info.key, "lifeCycleStatus": info.lifecycle}
    if info.legal_effect:
        plan["legalEffectOfLocalMasterPlans"] = [info.legal_effect]
    if info.scale:
        plan["scale"] = info.scale
    plan["geographicalArea"] = {
        "srid": info.boundary_srid or info.srid,
        "geometry": clean_geometry(info.boundary),
    }
    plan["planDescription"] = info.description
    plan["planObjects"] = objects
    plan["planRegulationGroups"] = groups
    if general:
        plan["generalRegulationGroups"] = general
    plan["planRegulationGroupRelations"] = relations
    return plan


# --------------------------------------------------------------------------------------
# Report section (plan 4.6: the plan, groups with object counts, checks, Arho notes)

SEVERITY_TEXT = {
    "virhe": "Virhe",
    "varoitus": "Varoitus",
    "huomio": "Huomio",
    "ristiriita": "Ryhdin ja koodiston ristiriita",
    "arho": "Arho-huomio",
}


def general_lines(project: ConversionProject) -> list[str]:
    """The report section on the general regulations from the boundary layer."""
    from kaavamaaraysavustaja.core.model import themes_of

    units = [u for u in project.units if u.proposal is not None and u.proposal.kind == "yleismaarays"]
    fields = []
    for theme in themes_of(project.plan_source):
        source = theme.boundary
        for name in (source.general_title_field, source.general_text_field) if source else ():
            if name and name not in fields:
                fields.append(name)
    by_theme = project.plan_source.general_themes if project.plan_source else {}
    lines = ["", "## Yleismääräykset", ""]
    if not units:
        lines.append(
            "- Ei yleismääräyksiä: aluerajaustasolta ei ole valittu yleismääräysten tekstikenttää tai kenttä on "
            "tyhjä."
        )
        return lines
    lines.append(f"- Lähde: aluerajaustason kentät {', '.join(fields) or '–'}.")
    for unit in units:
        proposal = unit.proposal
        title = proposal.title.get("fin") or unit.heading or ""
        state = "viedään" if is_exported_general(unit) else "ei viedä (tyhjä tai hylätty)"
        theme = f" (teema {by_theme[unit.id]})" if unit.id in by_theme else ""
        lines.append(
            f"- {unit.id} {title}{theme}: kaavamääräyksiä {len(proposal.regulations)}, kaavasuosituksia "
            f"{len(proposal.recommendations)}; {state}."
        )
    return lines


def _sources_text(project: ConversionProject) -> str:
    from kaavamaaraysavustaja.core.themes import source_count

    sources = source_count(project)
    return f" (lähdekohteita {sources}; kopiot yhdistetty)" if sources != len(project.features) else ""


def theme_lines(kb: KnowledgeBase, project: ConversionProject) -> list[str]:
    """The report section *Teemat ja kopiot* (ADR-0028): the themes with their layers and national
    planning themes, the main theme, the copies merged by theme and the data notes. Only for data
    with named themes."""
    from kaavamaaraysavustaja.core.themes import ROLE_LABELS, copy_counts, group_themes

    source = project.plan_source
    if source is None or not source.themes:
        return []
    copies = copy_counts(project)
    lines = ["", "## Teemat ja kopiot", ""]
    if len(source.themes) > 1:
        chosen = "valittu" if source.main_theme else "päätelty aineistosta"
        lines.append(
            f"- Pääteema: {source.main_theme_used} ({chosen}); kaavan aluerajaus, nimi ja numero tulevat siitä."
        )
    for theme in source.themes:
        names = []
        for code in theme.national_themes:
            found = kb.index.by_uri(code.uri)
            names.append(f"{code.value} {found.name.get('fi', '') if found else ''}".strip())
        national = ", ".join(names) or "ei kansallista kaavoitusteemaa: määräykset viedään ilman teemaa (K-9)"
        layers = []
        if theme.boundary is not None:
            layers.append(f"{theme.boundary.layer or theme.boundary.path} (kaavarajaus)")
        layers += [
            f"{layer.layer} ({ROLE_LABELS.get(layer.role, layer.feature_type)})" for layer in theme.layers
        ]
        lines.append(f"- Teema **{theme.name or '(nimetön)'}**: kansalliset kaavoitusteemat {national}.")
        lines.append(f"  - Tasot: {', '.join(layers) or '–'}.")
        if copies.get(theme.name):
            lines.append(f"  - Kopioita yhdistetty toisen teeman kohteisiin: {copies[theme.name]}.")
    with_themes = sum(1 for u in project.units if u.id in group_themes(project) and is_exported(u))
    lines.append(
        f"- Kaavamääräysryhmiä, joiden määräyksillä on kansallisia kaavoitusteemoja (planThemes): {with_themes}. "
        "Ryhmän teemat ovat niiden teemojen koodien yhdiste, joiden tasoilla sen kohteet tai kopiot ovat (K-8)."
    )
    lines.append(
        "- Arho tuo planThemes-tiedon kaavamääräyksille ja -suosituksille (GispoCoding/arho-qgis-plugin "
        "cd05b8c, deserializer.py)."
    )
    notes = list((project.provenance[0].details.get("aineiston_huomiot") or []) if project.provenance else [])
    lines += ["", "### Aineiston huomiot", ""]
    lines += [f"- {note}" for note in notes] or [
        "- Ei huomioita: kopiot, aluevaraukset ja rajaukset täsmäävät."
    ]
    return lines


def merge_lines(project: ConversionProject) -> list[str]:
    """The report section *Teemaprojektit ja yhdistäminen* of a merged plan (ADR-0028 part T3):
    the theme projects (file, themes, saved, versions), the merger's questions and their answers
    and what merging noticed. Nothing for a plan made in one project."""
    source = project.plan_source
    if source is None or not source.merged_from:
        return []
    from pathlib import Path

    from kaavamaaraysavustaja.core.merge import fi_time

    lines = ["", "## Teemaprojektit ja yhdistäminen", ""]
    lines.append(
        "Kaava on yhdistetty teemaprojekteista niihin tallennetuista kohteista (lähdetasoja ei tarvittu). Kaavan, "
        "kohteiden ja ryhmien tunnisteet on laskettu uudelleen yhdistetylle kaavalle (K-20)."
    )
    lines.append("")
    for merged in source.merged_from:
        versions = f"lisäosa {merged.tool_version or '–'}, tietopohja {merged.knowledge_version or '–'}"
        lines.append(
            f"- {Path(merged.file).name}: teemat {', '.join(t or '(nimetön)' for t in merged.themes) or '–'}; "
            f"tallennettu {fi_time(merged.saved)}; {versions}; tarkistussumma {merged.sha256[:12]}."
        )
    if source.merge_questions:
        lines += ["", "### Yhdistämisen ratkaisut", ""]
        for question in source.merge_questions:
            if question.answer is not None:
                state = f"valittu {question.answer} (yhdistäjä)"
            else:
                state = f"ei valittu: käytetty oletusta {question.recommendation}"
            lines.append(f"- {question.question}: {state}.")
    notes = list((project.provenance[0].details.get("yhdistaminen") or []) if project.provenance else [])
    shown = [n for n in notes if not any(n.startswith(q.question) for q in source.merge_questions)]
    if shown:
        lines += ["", "### Yhdistämisen huomiot", ""]
        lines += [f"- {note}" for note in shown]
    return lines


def report_markdown(
    kb: KnowledgeBase,
    project: ConversionProject,
    results: list[RuleResult],
    notes: list[str],
    geometry: GeometryCheck | None = None,
) -> str:
    info = project.plan
    if info is None:
        return ""
    code = kb.index.by_uri(info.plan_type.uri) if info.plan_type else None
    lines = [
        f"# Kaava: {info.name}",
        "",
        f"- Kunnan kaavanumero: {info.number or '–'}",
        f"- Kaavalaji: {code.name.get('fi') if code else '–'} ({code.value if code else '–'}, RY_Kaavalaji "
        f"{info.plan_type.codelist_version if info.plan_type else ''})",
        f"- Mittakaava: 1:{info.scale or '–'}",
        f"- Koordinaattijärjestelmä: EPSG:{info.srid}",
        f"- Kaavakohteita {len(project.features)}{_sources_text(project)}, kaavamääräysryhmiä "
        f"{len({u for f in project.features for u in f.unit_ids()})}, yleismääräysryhmiä "
        f"{sum(1 for u in project.units if is_exported_general(u))}",
    ]
    if project.plan_source is not None and project.plan_source.theme_project:
        names = ", ".join(t.name or "(nimetön)" for t in (project.plan_source.themes or []))
        lines.append(
            f"- **Teeman Ryhti-JSON** (teemaprojekti{f': {names}' if names else ''}): tarkistusta varten, ei "
            "toimitettavaksi. Koko kaava tehdään yhdistämällä teemaprojektit."
        )
    lines += [
        "",
        "## Kaavamääräysryhmät ja kohteet",
        "",
        "| Ryhmä | Otsikko | Kohdetyyppi | Kohteita |",
        "|---|---|---|---|",
    ]
    counts: dict[str, tuple[str, int]] = {}
    for feature in project.features:
        for unit_id in feature.unit_ids():
            kind, n = counts.get(unit_id, (feature.feature_type, 0))
            counts[unit_id] = (kind, n + 1)
    for unit in project.units:
        if unit.id in counts:
            title = (unit.proposal.title.get("fin") if unit.proposal else None) or unit.heading or ""
            note = f" (→ {unit.duplicates_of})" if unit.duplicates_of else ""
            lines.append(f"| {unit.id}{note} | {title} | {counts[unit.id][0]} | {counts[unit.id][1]} |")
    lines += general_lines(project)
    lines += theme_lines(kb, project)
    lines += merge_lines(project)
    lines += ["", "## Kaavan tarkistukset", ""]
    if results:
        lines += [
            f"- {SEVERITY_TEXT.get(r.severity, r.severity)} {r.rule_id} ({r.target}): {r.message}"
            for r in results
        ]
    else:
        lines.append("- Ei havaintoja.")
    lines.append("")
    if geometry is not None:
        lines += report_lines(geometry)
    else:
        lines += [
            "## Geometria ja topologia",
            "",
            "- Geometriaa (aluevarausten peittävyys ja päällekkäisyys, kohteet aluerajauksen sisällä, kelvollisuus) "
            "ei tarkistettu tässä viennissä: tarkista se QGISissa (paneeli Teemaprojekti tai Kaavan kokoaminen) tai Syken validoinnissa.",
        ]
        note = cover_note(kb, project)
        lines += [f"- {note}", ""] if note else [""]
    _, export_notes = export_objects(kb, project)
    notes = [*notes, *export_notes]
    lines.pop()
    if notes:
        lines += ["", "## Avustajan muutokset ja huomautukset", ""]
        lines += [f"- {note}" for note in notes]
    return "\n".join(lines) + "\n\n"
