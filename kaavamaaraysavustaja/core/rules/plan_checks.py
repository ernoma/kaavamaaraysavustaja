"""Plan-level rules (ADR-0025, plan chapter 6): the whole plan from spatial data.

Metadata is data (``rules_v1.yaml``, ``kaavan_saannot``); the checks are small functions here.
The severity ``arho`` (Arho-huomio) rests on Arho's code, not on Ryhti: it is not an error, a
warning or a note and does not block the export (:func:`blocking`). Topology (area reservations
covering the plan and not cutting each other, objects inside the plan) is checked in QGIS.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

from kaavamaaraysavustaja.core.model import (
    ConversionProject,
    GroupProposal,
    PlanFeature,
    RuleResult,
    SourceUnit,
    group_name,
    themes_of,
    unit_name,
)
from kaavamaaraysavustaja.core.rules.checks import MAIN_USE, SUB_AREA, Finding, info_values
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

AREA_TYPES = {"Polygon", "MultiPolygon"}
GEOJSON_TYPES = {
    "aluevaraus": AREA_TYPES,
    "osa-alue": AREA_TYPES,
    "viiva": {"LineString", "MultiLineString"},
    "piste": {"Point", "MultiPoint"},
}
NOT_IMPORTED_TYPES = ("TimePeriodDateOnly", "Identifier")
PLANNING_THEMES = "kaavoitusteema"  # the code list of planThemes (ADR-0028)


def _goes_to_plan(unit: SourceUnit, kind: str) -> bool:
    proposal = unit.proposal
    return bool(
        proposal
        and proposal.kind == kind
        and (proposal.regulations or proposal.recommendations)
        and unit.duplicates_of is None
        and proposal.status != "hylatty"
    )


def is_exported(unit: SourceUnit) -> bool:
    """A group of plan objects that goes to the plan (``planRegulationGroups``)."""
    return _goes_to_plan(unit, "kaavakohde")


def is_exported_general(unit: SourceUnit) -> bool:
    """A general regulation group that goes to the plan (``generalRegulationGroups``): not
    linked to plan objects."""
    return _goes_to_plan(unit, "yleismaarays")


@dataclass
class PlanContext:
    kb: KnowledgeBase
    project: ConversionProject

    def exported(self) -> dict[str, SourceUnit]:
        """Units whose group goes to the plan (by id): as ``exporters.ryhti_plan`` chooses them."""
        return {u.id: u for u in self.project.units if is_exported(u)}

    def label(self, feature: PlanFeature) -> str:
        return f"kohde {feature.layer}/{feature.fid}"

    @property
    def data(self) -> dict[str, Any]:
        return (self.kb.rules or {}).get("kaava") or {}


PlanCheck = Callable[[PlanContext], Iterator[Finding]]
PLAN_CHECKS: dict[str, PlanCheck] = {}


def plan_check(function: PlanCheck) -> PlanCheck:
    PLAN_CHECKS[function.__name__] = function
    return function


def _infos(proposal: GroupProposal) -> set[str]:
    return {value for r in proposal.regulations for value in info_values(r)}


TYPE_COUNTS = {
    "aluevaraus": ("aluevaraus", "aluevarausta"),
    "osa-alue": ("osa-alue", "osa-aluetta"),
    "viiva": ("viiva", "viivaa"),
    "piste": ("piste", "pistettä"),
}


def object_counts(features: list[PlanFeature]) -> str:
    """``2 pistettä, 1 viiva``."""
    parts = []
    for kind, (one, many) in TYPE_COUNTS.items():
        count = sum(1 for f in features if f.feature_type == kind)
        if count:
            parts.append(f"{count} {one if count == 1 else many}")
    return ", ".join(parts)


def _why_left_out(unit: SourceUnit) -> tuple[str, str]:
    """Why the group of plan objects does not go to the plan, and what the user can do."""
    proposal = unit.proposal
    if proposal is not None and proposal.status == "hylatty":
        return "Ryhmä on hylätty", "Hyväksy ryhmä, jos kohteet kuuluvat kaavaan."
    if proposal is not None and proposal.kind == "ei_maarays":
        return (
            "Merkintä on tulkittu muuksi kuin kaavamääräykseksi",
            "Vaihda ratkaisu, jos kohteet kuuluvat kaavaan.",
        )
    if unit.normalized_text:
        return "Ryhmä on tyhjä", "Valitse kaavamääräyslaji."
    return "Ryhmä on tyhjä", "Valitse kaavamääräyslaji tai lisää lähdetasolle määräysteksti."


@plan_check
def objects_have_groups(ctx: PlanContext) -> Iterator[Finding]:
    """R-23: every object has a group and every group an object. The cause is the group, so a group
    that is left out is told once, not for each of its objects (ADR-0036)."""
    exported = ctx.exported()
    used = set()
    left_out: dict[str, list[PlanFeature]] = {}
    for feature in ctx.project.features:
        used.update(u for u in feature.unit_ids() if u in exported)
        if feature.unit_id in exported:
            continue
        if feature.unit_id is None:
            yield Finding(
                "Kaavakohteella ei ole kaavamääräysryhmää: kaavamääräyksen otsikko puuttuu.",
                ctx.label(feature),
                "kohde_ilman_ryhmaa",
            )
        else:
            left_out.setdefault(feature.unit_id, []).append(feature)
    for unit_id, features in left_out.items():
        why, what = _why_left_out(ctx.project.unit(unit_id))
        yield Finding(
            f"{why}, joten sen kohteita ei viedä ({object_counts(features)}). {what}",
            f"ryhmä {unit_id}",
            "kohde_ilman_ryhmaa",
        )
    for unit_id, unit in exported.items():
        if unit_id not in used:
            yield Finding(
                f"Kaavamääräysryhmällä {unit.heading} ei ole kaavakohdetta.",
                f"ryhmä {unit_id}",
                "ryhma_ilman_kohdetta",
            )


@plan_check
def object_main_use_or_sub_area(ctx: PlanContext) -> Iterator[Finding]:
    """R-24: an area object has main use or sub-area in its groups; a line or a point neither."""
    exported = ctx.exported()
    seen = set()  # a group is told once
    for feature in ctx.project.features:
        unit = exported.get(feature.unit_id or "")
        if unit is None or unit.id in seen:
            continue
        others = [exported[u] for u in feature.unit_ids() if u in exported]  # copies' groups (K-4)
        kinds = {MAIN_USE, SUB_AREA} & set().union(*(_infos(u.proposal) for u in others))
        if feature.feature_type in ("aluevaraus", "osa-alue") and not kinds:
            seen.add(unit.id)
            yield Finding(
                f"Aluemaisen kohteen ryhmässä ({unit.heading}) ei ole pääkäyttötarkoitusta eikä osa-aluetta.",
                f"ryhmä {unit.id}",
                "alue_ilman",
            )
        if feature.feature_type in ("viiva", "piste") and kinds:
            seen.add(unit.id)
            yield Finding(
                f"Kohdetyypin {feature.feature_type} ryhmässä ({unit.heading}) on pääkäyttötarkoitus tai osa-alue.",
                f"ryhmä {unit.id}",
                "viiva_tai_piste",
            )


def _positions(geometry: dict[str, Any]) -> Iterator[list[list[float]]]:
    """The coordinate sequences (rings, lines, point lists) of a geometry."""
    kind, coords = geometry.get("type"), geometry.get("coordinates")
    if kind == "Point":
        yield [coords]
    elif kind in ("LineString", "MultiPoint"):
        yield coords
    elif kind in ("Polygon", "MultiLineString"):
        yield from coords
    elif kind == "MultiPolygon":
        for polygon in coords:
            yield from polygon


def geometry_problems(geometry: dict[str, Any] | None, allowed: set[str]) -> list[str]:
    if not geometry or not geometry.get("coordinates"):
        return ["geometria puuttuu tai on tyhjä"]
    kind = geometry.get("type")
    if kind not in allowed:
        return [f"geometriatyyppi {kind} ei sovi kohdetyypille ({', '.join(sorted(allowed))})"]
    problems = []
    if kind in AREA_TYPES:
        for ring in _positions(geometry):
            if len(ring) < 4 or ring[0] != ring[-1]:
                problems.append("alueen reunaviiva ei ole suljettu (vähintään 4 pistettä, alku = loppu)")
                break
    elif kind in ("LineString", "MultiLineString"):
        if any(len(line) < 2 for line in _positions(geometry)):
            problems.append("viivassa on alle 2 pistettä")
    for sequence in _positions(geometry):
        if any(len(p) != 2 for p in sequence):
            problems.append("koordinaateissa on Z- tai M-arvoja")
            break
    return problems


@plan_check
def coordinate_systems_and_geometries(ctx: PlanContext) -> Iterator[Finding]:
    """R-25: an allowed and uniform SRID, geometries of the right kind (validity in QGIS)."""
    info = ctx.project.plan
    if info is None:
        return
    allowed = {str(s) for s in ctx.data.get("sallitut_srid") or []}
    if info.srid not in allowed:
        yield Finding(
            f"Koordinaattijärjestelmää {info.srid or '–'} Ryhti ei hyväksy (sallitut: {', '.join(sorted(allowed))}).",
            "kaava",
            "ei_sallittu",
        )
    others = sorted({f.srid for f in ctx.project.features if f.srid != info.srid})
    if info.boundary_srid and info.boundary_srid != info.srid:
        others = sorted({*others, info.boundary_srid})
    if others:
        yield Finding(
            f"Kaikkien geometrioiden on oltava samassa koordinaattijärjestelmässä ({info.srid}); nyt myös "
            f"{', '.join(others)}. Muunna ne QGISissa.",
            "kaava",
            "eri_srid",
        )
    for problem in geometry_problems(info.boundary, AREA_TYPES):
        yield Finding(f"Aluerajaus: {problem}.", "aluerajaus", "geometria")
    for feature in ctx.project.features:
        for problem in geometry_problems(feature.geometry, GEOJSON_TYPES[feature.feature_type]):
            yield Finding(f"{problem[:1].upper()}{problem[1:]}.", ctx.label(feature), "geometria")


@plan_check
def feature_type_consistent(ctx: PlanContext) -> Iterator[Finding]:
    """R-26: an area reservation's group has a main use, a sub-area's group has not."""
    seen = set()
    exported = ctx.exported()
    pairs = [(u, f.feature_type) for f in ctx.project.features for u in f.unit_ids()]
    for unit_id, feature_type in pairs:
        unit = exported.get(unit_id)
        if unit is None or (unit.id, feature_type) in seen:
            continue
        seen.add((unit.id, feature_type))
        infos = _infos(unit.proposal)
        if feature_type == "aluevaraus" and MAIN_USE not in infos:
            yield Finding(
                f"Ryhmä {unit.heading} on aluevaraustasolla, mutta siinä ei ole pääkäyttötarkoitusta: Arho tuo "
                "kohteen osa-alueeksi. Lisää pääkäyttötarkoitus tai vaihda tason kohdetyypiksi osa-alue.",
                f"ryhmä {unit.id}",
                "aluevaraus_ilman_paakayttotarkoitusta",
            )
        if feature_type == "osa-alue" and MAIN_USE in infos:
            yield Finding(
                f"Ryhmä {unit.heading} on osa-aluetasolla, mutta siinä on pääkäyttötarkoitus: kohde olisi "
                "aluevaraus, joka leikkaa muita aluevarauksia. Vaihda lisätiedoksi osa-alue.",
                f"ryhmä {unit.id}",
                "osa_alue_paakayttotarkoituksella",
            )


@plan_check
def group_single_feature_type(ctx: PlanContext) -> Iterator[Finding]:
    """R-27 (Arho): a group for one feature type only."""
    types: dict[str, set[str]] = {}
    for feature in ctx.project.features:
        for unit_id in feature.unit_ids():
            types.setdefault(unit_id, set()).add(feature.feature_type)
    for unit_id, found in types.items():
        if len(found) > 1:
            yield Finding(
                f"Ryhmä on usealle kohdetyypille ({', '.join(sorted(found))}); Arho päättelee ryhmän tyypin "
                "kohteiden enemmistöstä.",
                f"ryhmä {unit_id}",
            )


@plan_check
def arho_coordinate_system(ctx: PlanContext) -> Iterator[Finding]:
    """R-28 (Arho): the export is in Arho's coordinate system (assumed 3067, K-2)."""
    info = ctx.project.plan
    wanted = str(ctx.data.get("arho_srid") or "")
    if info is not None and wanted and info.srid != wanted:
        yield Finding(
            f"Vienti on koordinaattijärjestelmässä {info.srid}; Arho tuo vain järjestelmässä {wanted} "
            "(oletus). Valitse viennissä 3067 QGISissa, jos tiedosto tuodaan Arhoon.",
            "kaava",
        )


@plan_check
def arho_not_imported_values(ctx: PlanContext) -> Iterator[Finding]:
    """R-29 (Arho): colour numbers, periods and identifiers are not imported."""
    for unit in ctx.exported().values():
        proposal = unit.proposal
        if proposal.color_code:
            yield Finding(
                f"Ryhmän {unit.heading} värikoodi ({proposal.color_code}) ei siirry Arhoon.",
                f"ryhmä {unit.id}",
            )
        values = [r.value for r in proposal.regulations] + [
            i.value for r in proposal.regulations for i in r.additional_infos
        ]
        skipped = sorted({v.data_type for v in values if v is not None and v.data_type in NOT_IMPORTED_TYPES})
        if skipped:
            yield Finding(
                f"Ryhmän {unit.heading} arvot ({', '.join(skipped)}) eivät siirry Arhoon tuonnissa.",
                f"ryhmä {unit.id}",
            )


@plan_check
def single_main_use_group_of_object(ctx: PlanContext) -> Iterator[Finding]:
    """R-37: an object has at most one group with a main use. With themes an object gets the
    groups of all its copies, and copies with another title or text add a group (K-4)."""
    exported = ctx.exported()
    for feature in ctx.project.features:
        groups = [exported[u] for u in feature.unit_ids() if u in exported]
        main = [u for u in groups if MAIN_USE in _infos(u.proposal)]
        if len(main) > 1:
            names = ", ".join(group_name(ctx.project, u) for u in main)
            sources = ", ".join(f"{layer}/{fid}" for layer, fid in feature.sources())
            yield Finding(
                f"Kaavakohteella on {len(main)} pääkäyttötarkoituksen ryhmää ({names}), koska sen kopioiden "
                f"otsikko tai teksti eroaa ({sources}). Ryhti sallii vain yhden: korjaa kopioiden määräykset "
                "samoiksi lähdetasoilla.",
                ctx.label(feature),
            )


@plan_check
def planning_theme_codes(ctx: PlanContext) -> Iterator[Finding]:
    """R-38: the national planning themes of the source themes are valid codes of the code list
    kaavoitusteema (Syke rejects other codes in ``planThemes``, 15.12.2026)."""
    for theme in themes_of(ctx.project.plan_source):
        for code in theme.national_themes:
            found = ctx.kb.index.by_uri(code.uri)
            if found is None or found.codelist != PLANNING_THEMES:
                why = "ei ole koodiston kaavoitusteema koodi"
            elif not found.is_valid:
                why = "ei ole voimassa koodistossa kaavoitusteema"
            else:
                continue
            yield Finding(
                f"Teeman {theme.name or '(nimetön)'} kansallinen kaavoitusteema {code.uri} {why}: Ryhti hylkää "
                "kaavamääräykset, joilla se on (planThemes).",
                f"teema {theme.name}",
            )


@plan_check
def general_groups_exported(ctx: PlanContext) -> Iterator[Finding]:
    """R-36: a general regulation group goes to the plan only with a regulation or a
    recommendation; an empty or rejected one is left out and the user is told."""
    for unit in ctx.project.units:
        proposal = unit.proposal
        if proposal is None or proposal.kind != "yleismaarays" or is_exported_general(unit):
            continue
        why = (
            "se on hylätty"
            if proposal.status == "hylatty"
            else "siinä ei ole kaavamääräyksiä eikä suosituksia"
        )
        if unit.duplicates_of is not None:
            why = f"se on yhdistetty ryhmään {unit_name(ctx.project.unit(unit.duplicates_of))}"
        yield Finding(
            f"Yleismääräysryhmää {unit.heading or ''} ei viedä kaavaan: {why}.".replace("  ", " "),
            f"ryhmä {unit.id}",
        )


class PlanRuleEngine:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
        self.rules: list[dict[str, Any]] = (kb.rules or {}).get("kaavan_saannot") or []
        missing = [r["tunnus"] for r in self.rules if r["tarkistus"] not in PLAN_CHECKS]
        if missing:
            raise RuntimeError(f"Kaavan sääntöjen tarkistusfunktiot puuttuvat: {', '.join(missing)}")

    def check(self, project: ConversionProject) -> list[RuleResult]:
        if project.plan is None:
            return []
        level = project.meta.plan_level
        ctx = PlanContext(self.kb, project)
        results = []
        for rule in self.rules:
            if level not in rule.get("kaavatasot", [level]):
                continue
            for finding in PLAN_CHECKS[rule["tarkistus"]](ctx):
                results.append(
                    RuleResult(
                        rule_id=rule["tunnus"],
                        severity=(rule.get("tapaukset") or {}).get(finding.case, rule["vakavuus"]),
                        message=finding.message,
                        target=finding.target,
                        source=rule.get("lahde", ""),
                        ryhti_rules=list(rule.get("ryhti") or []),
                        case=finding.case,
                    )
                )
        return results


def blocking(results: list[RuleResult]) -> list[RuleResult]:
    """The errors: what Ryhti rejects. Arho notes, warnings and conflicts do not block."""
    return [r for r in results if r.severity == "virhe"]
