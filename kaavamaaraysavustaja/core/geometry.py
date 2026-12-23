"""The geometry of a plan from spatial data (ADR-0025 part 4C), without QGIS.

What is computed with geometry libraries (validity, gaps, overlaps, objects over the boundary,
fixes) is done in ``linking/geometry.py`` with QGIS (GEOS). Everything else is here so that it
is tested in CI (architecture rule 1, ADR-0017):

* the settings: the tolerance and the plan types on which Syke applies the geometry rules
  (``knowledge/ryhti/geometria.yaml``, T-26) and the rules R-32–R-35 (``rules_v1.yaml``,
  ``geometrian_saannot``);
* the exported objects (:func:`export_objects`): the geometries as they go to Ryhti (rounded to
  millimetres, approved fixes, a multi-part area reservation split into parts where Syke rejects
  it, GH-01) in an order in which every area reservation touches an earlier one (GH-02);
* the input of the QGIS computation (:func:`check_input`), its raw results turned into issues in
  plain language (:func:`issues_from_raw`) and the whole check (:func:`run_check`);
* Syke's findings mapped to the layer and feature (:func:`syke_issues`);
* fixes of invalid geometries the user approves (K-10): proposals, approval and expiry.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from typing import Any

from kaavamaaraysavustaja.core import html_text
from kaavamaaraysavustaja.core.model import ConversionProject, GeometryFix, PlanFeature
from kaavamaaraysavustaja.core.rules.checks import MAIN_USE, info_values
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase, rule_key

DECIMALS = 3  # millimetres in a metric system
CHECKS = ("kelvollisuus", "aukot", "paallekkaisyydet", "rajan_ylitykset")
COVER_RULE = "quality/req-geom-spatialplan-area-reservation-cover"
AREA_TYPES = ("aluevaraus", "osa-alue")
SOURCES = ("avustaja", "Syke")
# GEOS validity messages (QgsGeometry.validateGeometry, Syke's req-geom-is-valid-detail) in Finnish.
GEOS_MESSAGES = {
    "self-intersection": "alueen reuna leikkaa itseään",
    "ring self-intersection": "alueen reuna leikkaa itseään",
    "hole lies outside shell": "reikä on alueen ulkopuolella",
    "holes are nested": "reikä on toisen reiän sisällä",
    "nested holes": "reikä on toisen reiän sisällä",
    "nested shells": "alueen osa on toisen osan sisällä",
    "interior is disconnected": "alueen sisäosa ei ole yhtenäinen",
    "too few points in geometry component": "osassa on liian vähän pisteitä",
    "invalid coordinate": "koordinaatti ei ole kelvollinen",
    "ring is not closed": "reuna ei ole suljettu",
    "duplicate rings": "sama reuna kahdesti",
    "line self-intersection": "viiva leikkaa itseään",
}
MANUAL_FIX_HELP = (
    "Voit korjata geometrian myös itse QGISissa: Processing-työkalu Tarkista kelvollisuus "
    "(qgis:checkvalidity) näyttää virheet, Korjaa geometriat (native:fixgeometries) tekee korjatun "
    "tason, ja Geometrian tarkistin (Vektori → Geometrian tarkistin) korjaa lähdetason kohde "
    "kohteelta. Tarkista geometriat sen jälkeen uudelleen."
)


# --------------------------------------------------------------------------------------
# Settings


@dataclass(frozen=True)
class GeometrySettings:
    tolerance: float  # metres: a gap, overlap or overflow this wide is rejected by Syke
    factor: float  # the margin of the local check (leveyskerroin)
    not_applied: dict[str, frozenset[str]]  # Ryhti rule key → plan type values Syke skips
    rules: tuple[dict[str, Any], ...]  # rules_v1.yaml geometrian_saannot

    @property
    def inner_buffer(self) -> float:
        """A gap or overlap is an error if it does not vanish with this inward buffer."""
        return self.factor * self.tolerance / 2

    @property
    def outer_buffer(self) -> float:
        """An object over the boundary is an error if it is not within this buffer of it."""
        return self.factor * self.tolerance


def geometry_settings(kb: KnowledgeBase) -> GeometrySettings:
    data = kb.geometry or {}
    not_applied = {
        rule_key(rule): frozenset(str(v) for v in item.get("ei_sovelleta") or [])
        for rule, item in (data.get("saannot") or {}).items()
    }
    return GeometrySettings(
        tolerance=float(data.get("toleranssi_m") or 0.01),
        factor=float(data.get("leveyskerroin") or 0.9),
        not_applied=not_applied,
        rules=tuple((kb.rules or {}).get("geometrian_saannot") or []),
    )


def plan_type_value(project: ConversionProject) -> str:
    info = project.plan
    if info is None or info.plan_type is None:
        return ""
    return info.plan_type.uri.rstrip("/").rsplit("/", 1)[-1]


def plan_type_name(kb: KnowledgeBase, project: ConversionProject) -> str:
    info = project.plan
    code = kb.index.by_uri(info.plan_type.uri) if info and info.plan_type else None
    return (code.name.get("fi") or code.value).lower() if code else "tuntematon kaavalaji"


def rule_applies(settings: GeometrySettings, ryhti_rule: str, plan_type: str) -> bool:
    """Whether Syke applies ``ryhti_rule`` to the plan type (K-1: not where it skips it)."""
    return plan_type not in settings.not_applied.get(rule_key(ryhti_rule), frozenset())


def cover_applies(kb: KnowledgeBase, project: ConversionProject) -> bool:
    return rule_applies(geometry_settings(kb), COVER_RULE, plan_type_value(project))


def cover_note(kb: KnowledgeBase, project: ConversionProject) -> str | None:
    """Plain words when the cover rule is not checked for the plan type (K-1)."""
    if cover_applies(kb, project):
        return None
    return (
        f"Kaavalaji on {plan_type_name(kb, project)}: Syke ei tarkista sille aluevarausten peittävyyttä "
        "(Syken testiympäristö 14.12.2026), joten avustajakaan ei tarkista aukkoja aluevarausten välissä."
    )


def active_rules(kb: KnowledgeBase, project: ConversionProject) -> list[dict[str, Any]]:
    """The geometry rules of the plan level and plan type, in the order of the data."""
    settings = geometry_settings(kb)
    level, plan_type = project.meta.plan_level, plan_type_value(project)
    return [
        rule
        for rule in settings.rules
        if level in rule.get("kaavatasot", [level])
        and all(rule_applies(settings, r, plan_type) for r in rule.get("ryhti") or [])
    ]


def rule_of_check(kb: KnowledgeBase, check: str) -> dict[str, Any]:
    for rule in geometry_settings(kb).rules:
        if rule.get("tarkistus") == check:
            return rule
    raise KeyError(f"Geometrian sääntö tarkistukselle {check} puuttuu tietopohjasta.")


# --------------------------------------------------------------------------------------
# GeoJSON helpers (no geometry library)


def _round_sequence(points: list[list[float]], decimals: int, closed: bool) -> list[list[float]]:
    out: list[list[float]] = []
    for point in points:
        rounded = [round(float(c), decimals) for c in point[:2]]
        if not out or out[-1] != rounded:
            out.append(rounded)
    if closed and out and out[0] != out[-1]:
        out.append(list(out[0]))
    return out


def clean_geometry(geometry: dict[str, Any] | None, decimals: int = DECIMALS) -> dict[str, Any] | None:
    """Round to millimetres and drop points that repeat after rounding (Ryhti
    ``req-geom-secondary-coordinates-not-allowed``)."""
    if geometry is None:
        return None
    kind, coords = geometry["type"], geometry["coordinates"]
    if kind == "Point":
        cleaned: Any = [round(float(c), decimals) for c in coords[:2]]
    elif kind == "MultiPoint":
        cleaned = [[round(float(c), decimals) for c in p[:2]] for p in coords]
    elif kind == "LineString":
        cleaned = _round_sequence(coords, decimals, False)
    elif kind == "MultiLineString":
        cleaned = [_round_sequence(line, decimals, False) for line in coords]
    elif kind == "Polygon":
        cleaned = [_round_sequence(ring, decimals, True) for ring in coords]
    elif kind == "MultiPolygon":
        cleaned = [[_round_sequence(ring, decimals, True) for ring in polygon] for polygon in coords]
    else:
        raise ValueError(f"Geometriatyyppiä {kind} ei viedä Ryhti-JSONiin")
    return {"type": kind, "coordinates": cleaned}


def geometry_sha(geometry: dict[str, Any] | None) -> str:
    return hashlib.sha256(json.dumps(geometry, sort_keys=True).encode()).hexdigest()


def polygons(geometry: dict[str, Any] | None) -> list[list[list[list[float]]]]:
    if not geometry:
        return []
    if geometry["type"] == "Polygon":
        return [geometry["coordinates"]]
    if geometry["type"] == "MultiPolygon":
        return list(geometry["coordinates"])
    return []


def sequences(geometry: dict[str, Any] | None) -> list[list[list[float]]]:
    """The coordinate sequences (rings, lines, point lists) of a geometry."""
    if not geometry:
        return []
    kind, coords = geometry["type"], geometry["coordinates"]
    if kind == "Point":
        return [[coords]]
    if kind in ("LineString", "MultiPoint"):
        return [coords]
    if kind in ("Polygon", "MultiLineString"):
        return list(coords)
    if kind == "MultiPolygon":
        return [ring for polygon in coords for ring in polygon]
    return []


def _ring_area(ring: list[list[float]]) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:], strict=False))) / 2


def area(geometry: dict[str, Any] | None) -> float:
    """Shoelace area (outer rings minus holes); not meaningful for a self-intersecting ring."""
    return sum(
        max(0.0, _ring_area(polygon[0]) - sum(_ring_area(h) for h in polygon[1:]))
        for polygon in polygons(geometry)
    )


def perimeter(geometry: dict[str, Any] | None) -> float:
    return sum(
        math.dist(a[:2], b[:2]) for ring in sequences(geometry) for a, b in zip(ring, ring[1:], strict=False)
    )


def parts(geometry: dict[str, Any] | None) -> int:
    if not geometry:
        return 0
    return len(geometry["coordinates"]) if geometry["type"].startswith("Multi") else 1


def bbox(geometry: dict[str, Any] | None) -> tuple[float, float, float, float] | None:
    points = [p for seq in sequences(geometry) for p in seq]
    if not points:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def _wkt_seq(points: list[list[float]]) -> str:
    return "(" + ", ".join(f"{p[0]!r} {p[1]!r}" for p in points) + ")"


def to_wkt(geometry: dict[str, Any]) -> str:
    """GeoJSON → WKT (for ``QgsGeometry.fromWkt``; keeps full precision)."""
    kind, coords = geometry["type"], geometry["coordinates"]
    if kind == "Point":
        return f"POINT ({coords[0]!r} {coords[1]!r})"
    if kind == "MultiPoint":
        return "MULTIPOINT (" + ", ".join(f"({p[0]!r} {p[1]!r})" for p in coords) + ")"
    if kind == "LineString":
        return "LINESTRING " + _wkt_seq(coords)
    if kind == "MultiLineString":
        return "MULTILINESTRING (" + ", ".join(_wkt_seq(line) for line in coords) + ")"
    if kind == "Polygon":
        return "POLYGON (" + ", ".join(_wkt_seq(ring) for ring in coords) + ")"
    if kind == "MultiPolygon":
        return (
            "MULTIPOLYGON (" + ", ".join("(" + ", ".join(_wkt_seq(r) for r in p) + ")" for p in coords) + ")"
        )
    raise ValueError(f"Geometriatyyppiä {kind} ei tueta")


# --------------------------------------------------------------------------------------
# Exported objects: fixes, the split of multi-part area reservations (GH-01), the order (GH-02)


@dataclass
class ExportObject:
    """A plan object as it goes to Ryhti (``planObjects[]``)."""

    key: str
    feature: PlanFeature
    geometry: dict[str, Any] | None
    part: int = 0  # 0 = the whole feature; n = the n-th part of a split multi-part feature
    fixed: bool = False  # an approved fix (K-10) replaced the geometry


def part_key(key: str, part: int) -> str:
    """The key of the n-th part (n ≥ 2) of a split feature; the first part keeps the key."""
    return key if part <= 1 else str(uuid.uuid5(uuid.UUID(key), f"osa/{part}"))


def exported_units(project: ConversionProject) -> dict[str, Any]:
    from kaavamaaraysavustaja.core.rules.plan_checks import is_exported

    return {u.id: u for u in project.units if is_exported(u)}


def main_use_keys(project: ConversionProject) -> set[str]:
    """Area objects whose group has a main use: what Ryhti counts as area reservations."""
    units = exported_units(project)
    keys = set()
    for feature in project.features:
        if feature.feature_type not in AREA_TYPES:
            continue
        for unit_id in feature.unit_ids():  # copies with another group too (ADR-0028, K-4)
            unit = units.get(unit_id)
            if unit is not None and any(MAIN_USE in info_values(r) for r in unit.proposal.regulations):
                keys.add(feature.key)
    return keys


def unmarked_reservations(project: ConversionProject) -> set[str]:
    """Objects of an area reservation layer without a main use (R-26): Ryhti leaves them out."""
    main = main_use_keys(project)
    return {f.key for f in project.features if f.feature_type == "aluevaraus" and f.key not in main}


def fixes_by_key(project: ConversionProject) -> dict[str, GeometryFix]:
    source = project.plan_source
    return {f.key: f for f in (source.geometry_fixes if source else [])}


def export_objects(kb: KnowledgeBase, project: ConversionProject) -> tuple[list[ExportObject], list[str]]:
    """The plan objects as exported, and notes on what the assistant did (fixes, splits)."""
    notes: list[str] = []
    split = cover_applies(kb, project)
    main = main_use_keys(project)
    fixes = fixes_by_key(project)
    objects: list[ExportObject] = []
    for feature in project.features:
        cleaned = clean_geometry(feature.geometry)
        fixed = False
        fix = fixes.get(feature.key)
        if fix is not None:
            if fix.source_sha == geometry_sha(cleaned):
                cleaned, fixed = clean_geometry(fix.geometry), True
                notes.append(
                    f"Kohteen {feature.layer}/{feature.fid} geometria korjattiin viennissä (hyväksytty korjaus)."
                )
            else:
                notes.append(
                    f"Kohteen {feature.layer}/{feature.fid} hyväksytty korjaus on vanhentunut, koska geometria on "
                    "muuttunut: tarkista ja korjaa uudelleen."
                )
        pieces = polygons(cleaned) if cleaned and cleaned["type"] == "MultiPolygon" else []
        if split and feature.key in main and len(pieces) > 1:
            for n, polygon in enumerate(pieces, 1):
                geometry = {"type": "MultiPolygon", "coordinates": [polygon]}
                objects.append(ExportObject(part_key(feature.key, n), feature, geometry, n, fixed))
            notes.append(
                f"Aluevaraus {feature.layer}/{feature.fid} viedään {len(pieces)} kaavakohteena (yksi kustakin osasta), "
                "koska Syke hylkää moniosaisen aluevarauksen peittävyystarkistuksessa (GH-01). Lähdetasoa ei muutettu."
            )
        else:
            objects.append(ExportObject(feature.key, feature, cleaned, 0, fixed))
    if not split:  # the order and the split matter only where Syke checks the cover
        return objects, notes
    reservations = [o for o in objects if o.feature.key in main and o.geometry]
    others = [o for o in objects if not (o.feature.key in main and o.geometry)]
    if len(reservations) > 1:
        settings = geometry_settings(kb)
        order = connected_order(
            [o.key for o in reservations],
            neighbours([(o.key, o.geometry) for o in reservations], settings.tolerance),
            {o.key: area(o.geometry) for o in reservations},
        )
        position = {key: n for n, key in enumerate(order)}
        reservations.sort(key=lambda o: position[o.key])
    return reservations + others, notes


def _segment_distance(p: list[float], a: list[float], b: list[float]) -> float:
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / length))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def _touches(a: dict[str, Any], b: dict[str, Any], tolerance: float) -> bool:
    for one, other in ((a, b), (b, a)):
        segments = [(s[i], s[i + 1]) for s in sequences(other) for i in range(len(s) - 1)]
        for seq in sequences(one):
            for point in seq:
                if any(_segment_distance(point, s0, s1) <= tolerance for s0, s1 in segments):
                    return True
    return False


def neighbours(objects: list[tuple[str, dict[str, Any]]], tolerance: float) -> dict[str, set[str]]:
    """Which area objects touch: a shared vertex, or a vertex on the other's edge (within the
    tolerance). Pure Python; enough for the export order (GH-02)."""
    found: dict[str, set[str]] = {key: set() for key, _ in objects}
    at: dict[tuple[float, float], set[str]] = {}
    for key, geometry in objects:
        for seq in sequences(geometry):
            for point in seq:
                at.setdefault((round(point[0], DECIMALS), round(point[1], DECIMALS)), set()).add(key)
    for keys in at.values():
        for key in keys:
            found[key] |= keys - {key}
    boxes = {key: bbox(geometry) for key, geometry in objects}
    geometries = dict(objects)
    for n, (a, _) in enumerate(objects):
        for b, _ in objects[n + 1 :]:
            if b in found[a] or boxes[a] is None or boxes[b] is None:
                continue
            ax0, ay0, ax1, ay1 = boxes[a]
            bx0, by0, bx1, by1 = boxes[b]
            if (
                ax0 > bx1 + tolerance
                or bx0 > ax1 + tolerance
                or ay0 > by1 + tolerance
                or by0 > ay1 + tolerance
            ):
                continue
            if _touches(geometries[a], geometries[b], tolerance):
                found[a].add(b)
                found[b].add(a)
    return found


def connected_order(keys: list[str], touching: dict[str, set[str]], sizes: dict[str, float]) -> list[str]:
    """An order in which every object touches an earlier one where possible (GH-02): breadth
    first from the largest; the next unconnected part again from its largest."""
    order: list[str] = []
    seen: set[str] = set()
    by_size = sorted(keys, key=lambda k: (-sizes.get(k, 0.0), keys.index(k)))
    for start in by_size:
        if start in seen:
            continue
        queue = [start]
        seen.add(start)
        while queue:
            key = queue.pop(0)
            order.append(key)
            for other in sorted(touching.get(key, ()), key=lambda k: (-sizes.get(k, 0.0), keys.index(k))):
                if other not in seen:
                    seen.add(other)
                    queue.append(other)
    return order


# --------------------------------------------------------------------------------------
# The check: input for QGIS, raw results, issues


@dataclass(frozen=True)
class CheckObject:
    key: str
    layer: str
    fid: int | str
    feature_type: str
    geometry: dict[str, Any]


@dataclass(frozen=True)
class CheckInput:
    """What ``linking.geometry.run_checks`` computes on: the exported geometries."""

    boundary: dict[str, Any] | None
    objects: tuple[CheckObject, ...]
    main_use: frozenset[str]  # keys of area reservations (main use)
    unmarked: frozenset[str]  # keys of area reservation layer objects without a main use
    checks: tuple[str, ...]
    inner_buffer: float
    outer_buffer: float


@dataclass(frozen=True)
class RawIssue:
    """A result of the QGIS computation. ``keys``: the objects (one, or two for an overlap; none
    for a gap); ``measure``: m² for areas, m for lines, the number of points for points;
    ``location``: GeoJSON of the problem (the gap, overlap or overflowing part, the point of
    invalidity); ``detail``: the GEOS message of an invalid geometry or the kind of the part
    (alue, viiva, piste); ``related``: objects inside a gap (area reservations without main use)."""

    check: str
    keys: tuple[str, ...] = ()
    measure: float = 0.0
    location: dict[str, Any] | None = None
    detail: str = ""
    related: tuple[str, ...] = ()


@dataclass
class GeometryIssue:
    rule_id: str  # R-nn (local) or the Ryhti rule (Syke, no local rule)
    severity: str
    title: str  # what the rule checks
    layer: str | None
    fid: int | str | None
    key: str | None
    message: str
    measure: float = 0.0
    location: dict[str, Any] | None = None
    source: str = "avustaja"
    ryhti: list[str] = field(default_factory=list)
    fixable: bool = False  # an invalid geometry that the export may fix (K-10)
    # The objects of the issue (planObjectKey): both of an overlap, the reservations inside a gap
    # (ADR-0029 part R4: the theme projects of the feedback). Empty = ``layer`` and ``fid``.
    features: tuple[str, ...] = ()
    topic: str = ""  # of a Syke finding (``syke_topic``): "" = not known, shown to everyone

    @property
    def target(self) -> str:
        return f"{self.layer}/{self.fid}" if self.layer is not None else "kaava-alue"


def check_input(kb: KnowledgeBase, project: ConversionProject) -> CheckInput:
    if project.plan is None:
        raise ValueError("Muunnosprojektissa ei ole kaavaa.")
    settings = geometry_settings(kb)
    objects, _ = export_objects(kb, project)
    main = main_use_keys(project)
    main_parts = frozenset(o.key for o in objects if o.feature.key in main)
    unmarked = unmarked_reservations(project)
    checks = tuple(c for c in CHECKS if any(r.get("tarkistus") == c for r in active_rules(kb, project)))
    return CheckInput(
        boundary=clean_geometry(project.plan.boundary),
        objects=tuple(
            CheckObject(o.key, o.feature.layer, o.feature.fid, o.feature.feature_type, o.geometry)
            for o in objects
            if o.geometry
        ),
        main_use=main_parts,
        unmarked=frozenset(o.key for o in objects if o.feature.key in unmarked),
        checks=checks,
        inner_buffer=settings.inner_buffer,
        outer_buffer=settings.outer_buffer,
    )


def format_area(value: float) -> str:
    if value >= 10000:
        return f"{value / 10000:.1f} ha".replace(".", ",")
    if value >= 10:
        return f"{value:,.0f} m²".replace(",", " ")
    return f"{value:.2f} m²".replace(".", ",")


def format_length(value: float) -> str:
    return (f"{value:.1f} m" if value >= 1 else f"{value * 100:.1f} cm").replace(".", ",")


def geos_text(detail: str) -> str:
    text = detail.strip()
    base = re.split(r"[\[(:]", text, maxsplit=1)[0].strip().lower()
    return GEOS_MESSAGES.get(base, text)


def _title(feature: PlanFeature | None) -> str:
    return f" ({html_text.one_line(feature.title)})" if feature is not None and feature.title else ""


def issues_from_raw(
    kb: KnowledgeBase, project: ConversionProject, raw: Iterable[RawIssue]
) -> list[GeometryIssue]:
    objects, _ = export_objects(kb, project)
    by_key = {o.key: o for o in objects}
    position = {f.key: n for n, f in enumerate(project.features)}
    issues = []
    for item in raw:
        if len(item.keys) > 1:  # an overlap belongs to the first of the pair in the source order
            keys = sorted(
                item.keys,
                key=lambda k: (
                    (position.get(by_key[k].feature.key, 0), by_key[k].part) if k in by_key else (0, 0)
                ),
            )
            item = RawIssue(item.check, tuple(keys), item.measure, item.location, item.detail, item.related)
        rule = rule_of_check(kb, item.check)
        first = by_key.get(item.keys[0]) if item.keys else None
        feature = first.feature if first else None
        part = f", osa {first.part}" if first and first.part else ""
        if item.check == "aukot":
            message = (
                f"Aukko aluevarausten välissä: {format_area(item.measure)} kaava-alueesta ei kuulu mihinkään "
                "aluevaraukseen."
            )
            inside = [by_key[k].feature for k in item.related if k in by_key]
            if inside:
                names = ", ".join(f"{f.layer}/{f.fid}{_title(f)}" for f in inside)
                message += (
                    f" Alueella on aluevaraustason kohde {names}, jonka ryhmässä ei ole pääkäyttötarkoitusta: Ryhti "
                    "ei laske sitä aluevaraukseksi. Lisää ryhmään pääkäyttötarkoitus."
                )
            else:
                message += " Siirrä viereisen aluevarauksen reuna aluerajaukseen tai toiseen aluevaraukseen."
        elif item.check == "paallekkaisyydet":
            other = (
                by_key.get(item.keys[1]).feature if len(item.keys) > 1 and item.keys[1] in by_key else None
            )
            name = f"{other.layer}/{other.fid}{_title(other)}" if other else "toisen aluevarauksen"
            message = (
                f"Aluevaraus{_title(feature)} on päällekkäin kohteen {name} kanssa ({format_area(item.measure)}). "
                "Aluevaraukset eivät saa olla päällekkäin."
            )
        elif item.check == "rajan_ylitykset":
            if item.detail == "piste":
                message = "Piste on aluerajauksen ulkopuolella."
            elif item.detail == "viiva":
                message = f"Viiva ulottuu aluerajauksen ulkopuolelle ({format_length(item.measure)})."
            else:
                message = f"Alue ulottuu aluerajauksen ulkopuolelle ({format_area(item.measure)})."
        else:
            message = f"Geometria ei ole kelvollinen: {geos_text(item.detail)}."
        message = message[:-1] + f"{part}." if part else message
        issues.append(
            GeometryIssue(
                rule_id=rule["tunnus"],
                severity=rule["vakavuus"],
                title=str(rule.get("otsikko", "")),
                layer=feature.layer if feature else None,
                fid=feature.fid if feature else None,
                key=first.key if first else None,
                message=message,
                measure=item.measure,
                location=item.location,
                source="avustaja",
                ryhti=list(rule.get("ryhti") or []),
                fixable=item.check == "kelvollisuus"
                and feature is not None
                and feature.feature_type != "piste",
                features=tuple(
                    dict.fromkeys(by_key[k].feature.key for k in (*item.keys, *item.related) if k in by_key)
                ),
            )
        )
    return sort_issues(issues)


SEVERITY_ORDER = ("virhe", "varoitus", "huomio", "ristiriita", "arho")


def sort_issues(issues: list[GeometryIssue]) -> list[GeometryIssue]:
    order = {s: n for n, s in enumerate(SEVERITY_ORDER)}

    def key(issue: GeometryIssue) -> tuple:
        fid = issue.fid if isinstance(issue.fid, int) else 0
        return (
            order.get(issue.severity, len(order)),
            issue.layer is not None,
            issue.layer or "",
            fid,
            str(issue.fid),
            SOURCES.index(issue.source) if issue.source in SOURCES else 2,
            issue.rule_id,
        )

    return sorted(issues, key=key)


@dataclass
class GeometryCheck:
    """The result of a check: the local issues and, after a Syke validation, Syke's."""

    issues: list[GeometryIssue]
    digest: str
    srid: str
    plan_type: str
    cover_checked: bool
    notes: list[str] = field(default_factory=list)
    syke: list[GeometryIssue] = field(default_factory=list)
    checked: str = ""  # when, "15.12.2026 12.05"
    # The other themes' boundaries against the main theme's (ADR-0028, plan chapter 4.4): data
    # notes, not rule results (ADR-0024); shown in the list and on the map.
    boundaries: list[GeometryIssue] = field(default_factory=list)

    @property
    def all_issues(self) -> list[GeometryIssue]:
        return sort_issues([*self.issues, *self.syke, *self.boundaries])

    def count(self, severity: str = "virhe") -> int:
        return sum(1 for issue in self.all_issues if issue.severity == severity)


def check_digest(kb: KnowledgeBase, project: ConversionProject) -> str:
    """Changes when the exported geometries, the area reservations, the plan type or the
    tolerance change: an older result is then stale."""
    objects, _ = export_objects(kb, project)
    settings = geometry_settings(kb)
    data = {
        "objects": [[o.key, o.geometry] for o in objects],
        "boundary": clean_geometry(project.plan.boundary) if project.plan else None,
        "main": sorted(main_use_keys(project)),
        "plan_type": plan_type_value(project),
        "tolerance": [settings.tolerance, settings.factor],
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def run_check(
    kb: KnowledgeBase,
    project: ConversionProject,
    compute: Callable[[CheckInput], list[RawIssue]],
    previous: GeometryCheck | None = None,
) -> GeometryCheck:
    """The whole check: ``compute`` is ``linking.geometry.run_checks`` (QGIS) or a test double.
    ``previous``: an earlier result, used when nothing in it changed; without Syke's findings."""
    digest = check_digest(kb, project)
    if previous is not None and previous.digest == digest:
        return replace(previous, syke=[], boundaries=[])
    data = check_input(kb, project)
    _, notes = export_objects(kb, project)
    note = cover_note(kb, project)
    return GeometryCheck(
        issues=issues_from_raw(kb, project, compute(data)),
        digest=digest,
        srid=project.plan.srid if project.plan else "",
        plan_type=plan_type_value(project),
        cover_checked="aukot" in data.checks,
        notes=[*([note] if note else []), *notes],
        checked=_now(),
    )


def _now() -> str:
    from datetime import datetime

    return datetime.now().strftime("%d.%m.%Y %H.%M")


def is_stale(kb: KnowledgeBase, project: ConversionProject, check: GeometryCheck) -> bool:
    return check.digest != check_digest(kb, project)


def summary_text(check: GeometryCheck) -> str:
    errors = check.count("virhe")
    sources = {i.source for i in check.all_issues}
    origin = " (avustaja ja Syke)" if sources == {"avustaja", "Syke"} else ""
    if not errors:
        return "Geometriassa ei ole virheitä" + origin + "."
    return (
        f"Geometriassa on {errors} virhettä{origin}. Ryhti hylkää kaavan, kunnes ne on korjattu. Vienti on silti "
        "mahdollinen."
    )


def issues_html(check: GeometryCheck) -> str:
    import html

    def e(text: Any) -> str:
        return html.escape(str(text if text is not None else ""))

    out = [f"<p><b>{e(summary_text(check))}</b></p>"]
    out += [f"<p><small>{e(note)}</small></p>" for note in check.notes]
    if check.all_issues:
        out.append("<ul>")
        for issue in check.all_issues:
            rule = issue.title or issue.rule_id  # the id in the tooltip (ADR-0030 K-1)
            source = " · Syke" if issue.source == "Syke" else ""
            out.append(
                f'<li title="{e(issue.rule_id)}"><b>{e(issue.target)}</b>: {e(issue.message)}'
                f"<br><small>{e(rule)}{e(source)}</small></li>"
            )
        out.append("</ul>")
    return "".join(out)


def report_lines(check: GeometryCheck) -> list[str]:
    """The geometry section of the plan report (Markdown lines)."""
    lines = ["## Geometria ja topologia", "", f"- {summary_text(check)}"]
    lines += [f"- {note}" for note in check.notes]
    for issue in check.all_issues:
        source = ", Syke" if issue.source == "Syke" else ""
        lines.append(f"- {issue.severity} {issue.rule_id} ({issue.target}{source}): {issue.message}")
    return [*lines, ""]


# --------------------------------------------------------------------------------------
# Syke's findings mapped to the objects (plan 4C chapter 4)


def _local_rule(kb: KnowledgeBase, ryhti_rule: str) -> dict[str, Any] | None:
    wanted = rule_key(ryhti_rule)
    rules = [*geometry_settings(kb).rules, *((kb.rules or {}).get("kaavan_saannot") or [])]
    return next((r for r in rules if wanted in {rule_key(x) for x in r.get("ryhti") or []}), None)


REGULATIONS, GEOMETRY, PLAN_INFO = "kaavamaaraykset", "geometria", "kaavan_tiedot"


def syke_topic(kb: KnowledgeBase, ryhti_rule: str) -> str:
    """What a Syke finding is about (``syken_havaintojen_aiheet``, ADR-0032 part E); "" = the rule is
    not in the list."""
    wanted = rule_key(ryhti_rule)
    topics = (kb.rules or {}).get("syken_havaintojen_aiheet") or {}
    return next((topic for topic, ids in topics.items() if wanted in {rule_key(x) for x in ids}), "")


def syke_issues(
    kb: KnowledgeBase, project: ConversionProject, plan: dict[str, Any], findings: Iterable[Any]
) -> list[GeometryIssue]:
    """Syke's findings (``SykeFinding``) as issues of the layer and feature: by ``classKey`` (the
    ``planObjectKey``) or by the index in ``instance`` into the plan that was sent. A finding
    without an object (e.g. the cover rule) concerns the whole plan."""
    objects, _ = export_objects(kb, project)
    by_key = {o.key: o for o in objects}
    sent = [o.get("planObjectKey") for o in plan.get("planObjects") or []]
    issues = []
    for finding in findings:
        key = finding.class_key
        if key not in by_key:
            index = finding.object_index
            key = sent[index] if index is not None and index < len(sent) else None
        target = by_key.get(key) if key else None
        local = _local_rule(kb, finding.rule)
        message = kb.ryhti_message(finding.rule) or finding.message
        if rule_key(finding.rule) == rule_key("quality/req-geom-is-valid-detail"):
            if ":" in finding.message:
                message = f"Geometria ei ole kelvollinen: {geos_text(finding.message.split(':', 1)[1])}."
            message += (
                " Syke tarkistaa peittävyyden ja päällekkäisyydet vasta, kun geometria on korjattu (GH-03)."
            )
        if target is None and rule_key(finding.rule) == rule_key(COVER_RULE):
            message += (
                " Syke ei kerro aukon paikkaa: katso avustajan tarkistuksen aukot. Jos avustaja ei löydä aukkoa, "
                "syy voi olla moniosainen aluevaraus tai kohteiden järjestys (GH-01, GH-02)."
            )
        feature = target.feature if target else None
        part = f" (osa {target.part})" if target and target.part else ""
        issues.append(
            GeometryIssue(
                rule_id=local["tunnus"] if local else finding.rule,
                severity="virhe",
                title=str(local.get("otsikko", "")) if local else "",
                layer=feature.layer if feature else None,
                fid=feature.fid if feature else None,
                key=key if target else None,
                message=message + part,
                source="Syke",
                ryhti=[finding.rule],
                topic=syke_topic(kb, finding.rule),
            )
        )
    return sort_issues(issues)


# --------------------------------------------------------------------------------------
# Fixes of invalid geometries (K-10): the export fixes with the user's approval


@dataclass
class FixProposal:
    key: str
    layer: str
    fid: int | str
    source_sha: str  # of the cleaned source geometry
    geometry: dict[str, Any] | None  # the fixed geometry (None = no fix found)
    area_before: float
    area_after: float
    parts_before: int
    parts_after: int
    kind_changed: bool = False
    area_changed: bool = False
    area_comparable: bool = True  # False: the source ring crosses itself, its area means nothing

    @property
    def recommended(self) -> bool:
        """Offered approved by default: same kind, no parts lost, area kept within the tolerance."""
        return (
            self.geometry is not None
            and not self.kind_changed
            and not self.area_changed
            and self.parts_after >= self.parts_before
        )

    @property
    def text(self) -> str:
        if self.geometry is None:
            return "Korjausta ei löytynyt: korjaa geometria QGISissa."
        changes = []
        if not self.area_comparable:
            changes.append(
                f"pinta-ala korjattuna {format_area(self.area_after)} (alkuperäistä ei voi laskea, koska reuna leikkaa itseään)"
            )
        elif self.area_before or self.area_after:
            changes.append(f"pinta-ala {format_area(self.area_before)} → {format_area(self.area_after)}")
        if self.parts_after != self.parts_before:
            changes.append(f"osia {self.parts_before} → {self.parts_after}")
        warn = []
        if self.kind_changed:
            warn.append("geometrian tyyppi muuttuu")
        if self.parts_after < self.parts_before:
            warn.append("osia katoaa")
        if self.area_changed:
            warn.append("pinta-ala muuttuu enemmän kuin toleranssi")
        text = ", ".join(changes) or "ei muutosta pinta-alaan"
        return text + (f". Tarkista: {', '.join(warn)}." if warn else ".")


def _kind(geometry: dict[str, Any] | None) -> str:
    return (geometry or {}).get("type", "").removeprefix("Multi")


def fix_proposal(
    kb: KnowledgeBase,
    project: ConversionProject,
    key: str,
    fixed: dict[str, Any] | None,
    *,
    self_intersecting: bool = False,
) -> FixProposal:
    """Compare the fixed geometry (``linking.geometry.fix_geometry``) with the source. When the
    source crosses itself (``self_intersecting``, from the check) its area is not compared."""
    feature = next(f for f in project.features if f.key == key)
    before = clean_geometry(feature.geometry)
    after = clean_geometry(fixed) if fixed else None
    tolerance = geometry_settings(kb).tolerance
    area_before, area_after = area(before), area(after)
    return FixProposal(
        key=key,
        layer=feature.layer,
        fid=feature.fid,
        source_sha=geometry_sha(before),
        geometry=after,
        area_before=area_before,
        area_after=area_after,
        parts_before=parts(before),
        parts_after=parts(after),
        kind_changed=after is not None and _kind(after) != _kind(before),
        area_changed=after is not None
        and not self_intersecting
        and abs(area_after - area_before) > tolerance * perimeter(before),
        area_comparable=not self_intersecting,
    )


def is_self_intersection(issue: GeometryIssue) -> bool:
    return issue.rule_id == "R-35" and "leikkaa itseään" in issue.message


def approve_fixes(project: ConversionProject, proposals: Iterable[FixProposal]) -> list[str]:
    """Save the approved fixes in the project (``PlanSource.geometry_fixes``); replaces an
    earlier fix of the same object. Returns notes in plain words."""
    source = project.plan_source
    if source is None:
        raise ValueError("Muunnosprojektissa ei ole kaavan tasoja.")
    notes = []
    for proposal in proposals:
        if proposal.geometry is None:
            continue
        source.geometry_fixes = [f for f in source.geometry_fixes if f.key != proposal.key]
        source.geometry_fixes.append(
            GeometryFix(
                key=proposal.key,
                source_sha=proposal.source_sha,
                geometry=proposal.geometry,
                area_before=round(proposal.area_before, 3),
                area_after=round(proposal.area_after, 3),
                parts_before=proposal.parts_before,
                parts_after=proposal.parts_after,
            )
        )
        notes.append(f"Kohteen {proposal.layer}/{proposal.fid} korjaus hyväksytty: {proposal.text}")
    return notes


def remove_fix(project: ConversionProject, key: str) -> bool:
    source = project.plan_source
    if source is None:
        return False
    before = len(source.geometry_fixes)
    source.geometry_fixes = [f for f in source.geometry_fixes if f.key != key]
    return len(source.geometry_fixes) != before


def expired_fixes(project: ConversionProject) -> list[GeometryFix]:
    """Approved fixes whose source geometry has changed (or whose feature is gone)."""
    current = {f.key: geometry_sha(clean_geometry(f.geometry)) for f in project.features}
    return [f for f in fixes_by_key(project).values() if current.get(f.key) != f.source_sha]


# --------------------------------------------------------------------------------------
# The dock's tab 5 Geometria (plan 4C chapter 5): rows, status, map layers, Syke rows

PLAN_AREA = "(aluerajaus)"
CHECK_LAYER_GROUP = "Ryhti-tarkistus"
MAP_LAYERS = {"alueet": "Polygon", "viivat": "LineString", "pisteet": "Point"}
MAP_FIELDS = ("saanto", "vakavuus", "taso", "fid", "kuvaus", "maara")


@dataclass(frozen=True)
class IssueRow:
    """A row of the list: severity · layer · feature · description · source."""

    severity: str
    layer: str
    feature: str
    text: str
    source: str
    tooltip: str
    index: int  # into ``GeometryCheck.all_issues``
    fixable: bool

    @property
    def target(self) -> str:
        """One column for a narrow dock: ``taso/fid``, ``(aluerajaus)`` or a boundary layer."""
        return self.layer if self.feature == "–" else f"{self.layer}/{self.feature.removeprefix('fid ')}"


def issue_rows(check: GeometryCheck) -> list[IssueRow]:
    rows = []
    for n, issue in enumerate(check.all_issues):
        rule = f"{issue.title} ({issue.rule_id})" if issue.title else issue.rule_id
        tooltip = f"{rule}. Ryhdin sääntö: {', '.join(issue.ryhti)}" if issue.ryhti else rule
        if issue.fixable:
            tooltip += ". Korjaa viennissä… korjaa geometrian vientiin; lähdetasoa ei muuteta."
        rows.append(
            IssueRow(
                severity=issue.severity,
                layer=issue.layer or PLAN_AREA,
                feature=f"fid {issue.fid}" if issue.fid is not None else "–",
                text=issue.message,
                source=issue.source,
                tooltip=tooltip,
                index=n,
                fixable=issue.fixable,
            )
        )
    return rows


def status_text(check: GeometryCheck | None, stale: bool = False) -> str:
    """The text above the list (plain text, lines)."""
    if check is None:
        return (
            "Geometriaa ei ole vielä tarkistettu. Tarkistus tehdään muunnoksen jälkeen ja ennen vientiä, tai "
            "paina Tarkista geometriat."
        )
    lines = [*[n for n in check.notes if n.startswith("Kaavalaji")]]
    errors, warnings = check.count("virhe"), check.count("varoitus")
    text = f"Virheitä {errors}, varoituksia {warnings}."
    if errors:
        text += " Ryhti hylkää kaavan, kunnes virheet on korjattu."
    lines.append(text)
    lines.append(f"Tarkistettu {check.checked}, koordinaatisto EPSG:{check.srid}." if check.checked else "")
    if stale:
        lines.append(
            "Kohteet tai ryhmät ovat muuttuneet tarkistuksen jälkeen: tarkista geometriat uudelleen."
        )
    lines += [n for n in check.notes if not n.startswith("Kaavalaji")]
    return "\n".join(line for line in lines if line)


def export_line(check: GeometryCheck | None, stale: bool = False) -> str:
    """The line of the Vienti summary."""
    if check is None:
        return "Geometria: ei tarkistettu (ks. Geometria)."
    if stale:
        return "Geometria: tarkistus vanhentunut (ks. Geometria)."
    return f"Geometria: virheitä {check.count('virhe')} (ks. Geometria)."


def is_geometry_issue(issue: GeometryIssue) -> bool:
    """A Syke finding that belongs to the geometry list (the rules req-geom-…)."""
    return any("req-geom" in rule_key(r) for r in issue.ryhti) or issue.rule_id in {
        "R-32",
        "R-33",
        "R-34",
        "R-35",
    }


def with_syke(check: GeometryCheck, syke: Iterable[GeometryIssue]) -> GeometryCheck:
    """Syke's geometry findings into the list (they replace those of an earlier validation)."""
    check.syke = [i for i in syke if is_geometry_issue(i)]
    return check


BOUNDARY_NOTE = "K-6"  # the rule id of the boundary comparison rows (a decision, not a rule)
BOUNDARY_NOTE_TITLE = "Teeman rajaus eroaa pääteeman rajauksesta (aineiston huomio)"


def boundary_issues(differences: Iterable[Any], main: str) -> list[GeometryIssue]:
    """The boundary comparison of the themes (``core.plan.BoundaryDifference``) as rows of the
    list: a note (huomio) on the theme's boundary layer, the difference on the map."""
    from kaavamaaraysavustaja.core.plan import boundary_note

    return [
        GeometryIssue(
            rule_id=BOUNDARY_NOTE,
            severity="huomio",
            title=BOUNDARY_NOTE_TITLE,
            layer=d.layer,
            fid=None,
            key=None,
            message=boundary_note(d, main),
            measure=d.area,
            location=d.geometry,
        )
        for d in differences
    ]


def with_boundaries(check: GeometryCheck | None, issues: list[GeometryIssue]) -> GeometryCheck | None:
    """The boundary comparison into the list (replaces an earlier one)."""
    if check is not None:
        check.boundaries = list(issues)
    return check


def fixable_issues(check: GeometryCheck) -> list[GeometryIssue]:
    """The local R-35 issues the export can fix, one per object."""
    seen, out = set(), []
    for issue in check.issues:
        if issue.fixable and issue.key and issue.key not in seen:
            seen.add(issue.key)
            out.append(issue)
    return out


def map_layer_kind(geometry: dict[str, Any] | None) -> str | None:
    kind = (geometry or {}).get("type", "").removeprefix("Multi")
    return next((name for name, base in MAP_LAYERS.items() if base == kind), None)


def map_rows(check: GeometryCheck) -> dict[str, list[dict[str, Any]]]:
    """The temporary map layers (K-9): layer name → features {geometry, fields}; only the
    issues with a location (a gap, overlap or overflowing part, the point of invalidity)."""
    out: dict[str, list[dict[str, Any]]] = {}
    for issue in check.all_issues:
        geometries = _split_collection(issue.location)
        for geometry in geometries:
            kind = map_layer_kind(geometry)
            if kind is None:
                continue
            out.setdefault(kind, []).append(
                {
                    "geometry": geometry,
                    "saanto": issue.rule_id,
                    "vakavuus": issue.severity,
                    "taso": issue.layer or PLAN_AREA,
                    "fid": "" if issue.fid is None else str(issue.fid),
                    "kuvaus": issue.message,
                    "maara": round(issue.measure, 3),
                }
            )
    return out


def _split_collection(geometry: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not geometry:
        return []
    if geometry.get("type") == "GeometryCollection":
        return [g for part in geometry.get("geometries") or [] for g in _split_collection(part)]
    return [geometry]


def location_box(issue: GeometryIssue, project: ConversionProject, margin: float = 20.0):
    """Where to zoom for a row: the issue's location, else its feature, with a margin (metres)."""
    box = bbox(issue.location) if issue.location else None
    if box is None and issue.layer is not None:
        feature = next((f for f in project.features if f.layer == issue.layer and f.fid == issue.fid), None)
        box = bbox(feature.geometry) if feature else None
    if box is None:
        return None
    x0, y0, x1, y1 = box
    return x0 - margin, y0 - margin, x1 + margin, y1 + margin


def selection(issue: GeometryIssue, project: ConversionProject) -> dict[str, list]:
    """The source features to select on the map for a row: layer → fids, with the copies of the
    object on the layers of other themes (ADR-0028)."""
    if issue.layer is None or issue.fid is None:
        return {}
    out: dict[str, list] = {}
    for feature in project.features:
        this = feature.layer == issue.layer and feature.fid == issue.fid
        other = (
            issue.rule_id == "R-33" and f"{feature.layer}/{feature.fid} " in issue.message
        )  # an overlap: both
        if this or other:
            for layer, fid in feature.sources():
                out.setdefault(layer, [])
                if fid not in out[layer]:
                    out[layer].append(fid)
    return out


def issue_sources(issue: GeometryIssue, project: ConversionProject):
    """What an issue concerns in the planners' data (``plan.FindingSources``): its objects with
    their copies (both of an overlap), else the object at its layer and fid (Syke's findings);
    a boundary comparison row (K-6) or a finding of the plan area concerns a theme."""
    from kaavamaaraysavustaja.core import plan
    from kaavamaaraysavustaja.core.model import themes_of

    by_key = {f.key: f for f in project.features}
    features = [by_key[k] for k in issue.features if k in by_key]
    if not features and issue.layer is not None and issue.fid is not None:
        features = [
            f
            for f in project.features
            if any(layer == issue.layer and str(fid) == str(issue.fid) for layer, fid in f.sources())
        ][:1]
    if features:
        found = [s for f in features for s in plan.feature_sources(f)]
        return plan.FindingSources(tuple(dict.fromkeys(found)))
    theme_list = themes_of(project.plan_source)
    if issue.layer is not None:  # a theme's boundary layer
        names = [
            t.name for t in theme_list if t.boundary is not None and plan.layer_key(t.boundary) == issue.layer
        ]
        return plan.FindingSources(themes=tuple(names))
    source = project.plan_source
    main = (source.main_theme_used if source is not None else "") or next((t.name for t in theme_list), "")
    return plan.FindingSources(themes=(main,)) if theme_list else plan.FindingSources()


def fixes_summary(proposals: list[FixProposal]) -> str:
    recommended = sum(1 for p in proposals if p.recommended)
    text = f"Korjausehdotuksia {len(proposals)}"
    if recommended < len(proposals):
        text += f", joista {len(proposals) - recommended} kannattaa tarkistaa kartalla ennen hyväksyntää"
    return text + ". Korjaus tehdään vain vietävään geometriaan: lähdetasoa ei muuteta."
