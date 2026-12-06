"""The whole plan (Ryhti ``Plan``) from spatial data (ADR-0025, plan chapter 4.6).

The plan boundary, one plan object per source feature (a multi-part feature stays one object,
K-9), the regulation groups of the present conversion (:func:`ryhti_json.group_json`) and the
object–group relations. No general regulations and no planning themes yet (K-7). An object gets
a name only from a name field (K-6). Coordinates are rounded to millimetres and points repeated
after rounding are removed (Ryhti ``req-geom-secondary-coordinates-not-allowed``). The geometries
are in the export coordinate system already: the QGIS part transforms them, the command line
exports in the source system.
"""

from __future__ import annotations

from typing import Any

from kaavamaaraysavustaja.core.model import FEATURE_TYPES, ConversionProject, RuleResult
from kaavamaaraysavustaja.core.rules.plan_checks import is_exported
from kaavamaaraysavustaja.exporters.ryhti_json import group_json
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

DECIMALS = 3  # millimetres in a metric system


def _clean_sequence(points: list[list[float]], decimals: int, closed: bool) -> list[list[float]]:
    out: list[list[float]] = []
    for point in points:
        rounded = [round(float(c), decimals) for c in point[:2]]
        if not out or out[-1] != rounded:
            out.append(rounded)
    if closed and out and out[0] != out[-1]:
        out.append(list(out[0]))
    return out


def clean_geometry(geometry: dict[str, Any] | None, decimals: int = DECIMALS) -> dict[str, Any] | None:
    """Round to millimetres and drop points that repeat after rounding."""
    if geometry is None:
        return None
    kind, coords = geometry["type"], geometry["coordinates"]
    if kind == "Point":
        cleaned: Any = [round(float(c), decimals) for c in coords[:2]]
    elif kind == "MultiPoint":
        cleaned = [[round(float(c), decimals) for c in p[:2]] for p in coords]
    elif kind == "LineString":
        cleaned = _clean_sequence(coords, decimals, False)
    elif kind == "MultiLineString":
        cleaned = [_clean_sequence(line, decimals, False) for line in coords]
    elif kind == "Polygon":
        cleaned = [_clean_sequence(ring, decimals, True) for ring in coords]
    elif kind == "MultiPolygon":
        cleaned = [[_clean_sequence(ring, decimals, True) for ring in polygon] for polygon in coords]
    else:
        raise ValueError(f"Geometriatyyppiä {kind} ei viedä Ryhti-JSONiin")
    return {"type": kind, "coordinates": cleaned}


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
    objects, relations = [], []
    for feature in project.features:
        item: dict[str, Any] = {
            "planObjectKey": feature.key,
            "lifeCycleStatus": info.lifecycle,
            "undergroundStatus": info.underground,
            "geometry": {"srid": feature.srid, "geometry": clean_geometry(feature.geometry)},
        }
        if feature.name:
            item["name"] = {"fin": feature.name}
        if feature.description:
            item["description"] = {"fin": feature.description}
        objects.append(item)
        if feature.unit_id in types:
            relations.append(
                {
                    "planObjectKey": feature.key,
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


def report_markdown(
    kb: KnowledgeBase, project: ConversionProject, results: list[RuleResult], notes: list[str]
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
        f"{len({f.unit_id for f in project.features if f.unit_id})}",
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
    lines += ["", "## Kaavan tarkistukset", ""]
    if results:
        lines += [
            f"- {SEVERITY_TEXT.get(r.severity, r.severity)} {r.rule_id} ({r.target}): {r.message}"
            for r in results
        ]
    else:
        lines.append("- Ei havaintoja.")
    lines.append(
        "- Topologiaa (aluevarausten peittävyys ja leikkaaminen, kohteet kaava-alueen sisällä) ei tarkistettu: "
        "se tehdään QGISissa tai Syken validoinnissa."
    )
    if notes:
        lines += ["", "## Avustajan muutokset ja huomautukset", ""]
        lines += [f"- {note}" for note in notes]
    return "\n".join(lines) + "\n\n"
