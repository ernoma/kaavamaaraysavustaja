"""The whole plan (Ryhti ``Plan``) from spatial data (ADR-0025, plan chapter 4.6).

The plan boundary, one plan object per source feature (a multi-part feature stays one object,
K-9, except a multi-part area reservation where Syke checks the cover: one object per part, GH-01),
the area reservations in an order in which each touches an earlier one (GH-02), approved fixes
of invalid geometries (K-10; ``core.geometry``), the regulation groups of the present conversion (:func:`ryhti_json.group_json`) and the
object–group relations, and the general regulation groups from the boundary layer (not linked to
objects; suunnitelma_yleismaaraykset_paikkatietoaineistosta.md). No planning themes yet (K-7). An object gets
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


def plan_json(kb: KnowledgeBase, project: ConversionProject) -> dict[str, Any]:
    """The Ryhti ``Plan`` of a project made from spatial data (``kma kaava`` or the dock)."""
    info = project.plan
    if info is None:
        raise ValueError("Muunnosprojektissa ei ole kaavaa (kaava paikkatietoaineistosta, kma kaava).")
    exported = {u.id: u for u in project.units if is_exported(u)}
    types: dict[str, str] = {}
    for feature in project.features:
        if feature.unit_id in exported:
            types.setdefault(feature.unit_id, feature.feature_type)
    # Groups without objects are left out; numbers run in the order of the feature types.
    ordered = sorted(
        (u for u in project.units if u.id in types),
        key=lambda u: FEATURE_TYPES.index(types[u.id]),
    )
    groups = [
        group_json(unit.proposal, group_number=n, lifecycle=info.lifecycle)
        for n, unit in enumerate(ordered, 1)
    ]
    for number, data in enumerate(groups, 1):  # also over a number saved in the proposal
        data["groupNumber"] = number
    # General regulations: not linked to objects; their numbers go on after the groups (K-9).
    general = [
        group_json(unit.proposal, lifecycle=info.lifecycle)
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
        if feature.unit_id in types:
            relations.append(
                {
                    "planObjectKey": export.key,
                    "planRegulationGroupKey": exported[feature.unit_id].proposal.key,
                }
            )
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
    units = [u for u in project.units if u.proposal is not None and u.proposal.kind == "yleismaarays"]
    source = project.plan_source.boundary if project.plan_source else None
    fields = [f for f in (source.general_title_field, source.general_text_field) if f] if source else []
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
        lines.append(
            f"- {unit.id} {title}: kaavamääräyksiä {len(proposal.regulations)}, kaavasuosituksia "
            f"{len(proposal.recommendations)}; {state}."
        )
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
        f"- Kaavakohteita {len(project.features)}, kaavamääräysryhmiä "
        f"{len({f.unit_id for f in project.features if f.unit_id})}, yleismääräysryhmiä "
        f"{sum(1 for u in project.units if is_exported_general(u))}",
        "",
        "## Kaavamääräysryhmät ja kohteet",
        "",
        "| Ryhmä | Otsikko | Kohdetyyppi | Kohteita |",
        "|---|---|---|---|",
    ]
    counts: dict[str, tuple[str, int]] = {}
    for feature in project.features:
        if feature.unit_id:
            kind, n = counts.get(feature.unit_id, (feature.feature_type, 0))
            counts[feature.unit_id] = (kind, n + 1)
    for unit in project.units:
        if unit.id in counts:
            title = (unit.proposal.title.get("fin") if unit.proposal else None) or unit.heading or ""
            note = f" (→ {unit.duplicates_of})" if unit.duplicates_of else ""
            lines.append(f"| {unit.id}{note} | {title} | {counts[unit.id][0]} | {counts[unit.id][1]} |")
    lines += general_lines(project)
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
            "ei tarkistettu tässä viennissä: tarkista se QGISissa (Kaava-telakka) tai Syken validoinnissa.",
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
