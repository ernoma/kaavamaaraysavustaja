"""Source themes, layer roles and copies (ADR-0028, suunnitelma_teemoittainen_lahtoaineisto.md).

A plan's data may come from several theme maps (aineiston teemat). Each theme has a boundary
layer and layers of area reservations, sub-areas (täydentävät aluekohteet), lines and points. The
role of a layer is recognized from its name (P-3; the search words are data, ``rules_v1.yaml``
``kaava.tasoroolit``). The same feature may be on the layers of several themes: such copies
(same feature type, vertices pairwise within the tolerance of ``geometria.yaml``, P-1, K-5) are
one plan object, whose geometry and key come from the canonical source (the main theme first,
then the layer names in alphabetical order). The main theme is the one whose area reservation
layer has the area reservations of the other themes (K-2).

QGIS-free and duck-typed: the features are anything with ``feature_type``, ``layer``, ``fid``,
``geometry`` (GeoJSON) and ``theme`` (``core.plan.SourceFeature``).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from typing import Any

from kaavamaaraysavustaja.core import match
from kaavamaaraysavustaja.core.model import ConversionProject, themes_of

PLANNING_THEMES = "kaavoitusteema"  # koodisto http://uri.suomi.fi/codelist/rytj/kaavoitusteema
PLANNING_THEME_URI = "http://uri.suomi.fi/codelist/rytj/kaavoitusteema"
BOUNDARY_ROLE = "kaavarajaus"
ROLES = (BOUNDARY_ROLE, "aluevaraukset", "taydentavat", "viivat", "pisteet")
ROLE_FEATURE_TYPE = {
    "aluevaraukset": "aluevaraus",
    "taydentavat": "osa-alue",
    "viivat": "viiva",
    "pisteet": "piste",
}
FEATURE_TYPE_ROLE = {v: k for k, v in ROLE_FEATURE_TYPE.items()}
ROLE_GEOMETRY = {
    BOUNDARY_ROLE: "alue",
    "aluevaraukset": "alue",
    "taydentavat": "alue",
    "viivat": "viiva",
    "pisteet": "piste",
}
ROLE_LABELS = {
    BOUNDARY_ROLE: "kaavarajaus",
    "aluevaraukset": "aluevaraukset",
    "taydentavat": "täydentävät aluekohteet",
    "viivat": "viivakohteet",
    "pisteet": "pistekohteet",
}


def plain(text: str | None) -> str:
    """Folded and without ä, ö and å: *Täydentävät* → *taydentavat* (P-3)."""
    return match.fold(text or "").replace("ä", "a").replace("ö", "o").replace("å", "a")


# --------------------------------------------------------------------------------------
# Layer roles (K-1, P-3)


def role_words(kb: Any) -> dict[str, list[str]]:
    """The search words of the roles (``kaava.tasoroolit`` of ``rules_v1.yaml``)."""
    data = ((kb.rules or {}).get("kaava") or {}).get("tasoroolit") or {}
    return {role: [plain(w) for w in data.get(role) or []] for role in ROLES}


def guess_role(name: str, words: dict[str, list[str]], geometry: str | None = None) -> str:
    """The role of a layer from its name, checked against its geometry (``alue``, ``viiva``,
    ``piste``) when given; "" = not recognized (the user chooses)."""
    folded = plain(name)
    found = [role for role in ROLES if any(w and w in folded for w in words.get(role, []))]
    if geometry is not None:
        found = [role for role in found if ROLE_GEOMETRY[role] == geometry]
    if len(found) > 1 and BOUNDARY_ROLE in found:  # e.g. "aluevaraukset_rajaus" is ambiguous
        return ""
    return found[0] if len(found) == 1 else ""


# --------------------------------------------------------------------------------------
# National planning themes from the name of a theme (ADR-0032, part B)


def _name_words(text: str, skipped: set[str]) -> set[str]:
    return {w.strip("-,.()/") for w in plain(text).split()} - skipped - {""}


def guess_national(kb: Any, name: str) -> list[str]:
    """The URIs of the national planning themes that share a word with the name of a source theme:
    *Liikenne* → 12, *Yhdyskuntarakenne* → 01. Linking and general words are skipped (data,
    ``rules_v1.yaml`` ``kaava.teeman_ohitettavat_sanat``)."""
    data = (kb.rules or {}).get("kaava") or {}
    skipped = {plain(w) for w in data.get("teeman_ohitettavat_sanat") or []}
    wanted = _name_words(name, skipped)
    if not wanted:
        return []
    return [
        code.uri
        for code in kb.index.codes(PLANNING_THEMES)
        if wanted & _name_words(code.name.get("fi", ""), skipped)
    ]


# --------------------------------------------------------------------------------------
# Geometry comparison (P-1, K-5)


def _parts(geometry: dict[str, Any] | None) -> list[list[list[list[float]]]]:
    """The parts of a geometry as lists of sequences: a polygon is its rings, a line one
    sequence, a point a sequence of one point."""
    if not geometry:
        return []
    kind, coords = geometry.get("type"), geometry.get("coordinates")
    if kind == "Polygon":
        return [coords]
    if kind == "MultiPolygon":
        return list(coords)
    if kind == "LineString":
        return [[coords]]
    if kind == "MultiLineString":
        return [[line] for line in coords]
    if kind == "Point":
        return [[[coords]]]
    if kind == "MultiPoint":
        return [[[p]] for p in coords]
    return []


def _base(geometry: dict[str, Any] | None) -> str:
    return (geometry or {}).get("type", "").removeprefix("Multi")


def vertex_count(geometry: dict[str, Any] | None) -> int:
    return sum(len(seq) for part in _parts(geometry) for seq in part)


def _close(a: Sequence[float], b: Sequence[float], tolerance: float) -> bool:
    return math.hypot(a[0] - b[0], a[1] - b[1]) <= tolerance


def _same_parts(a: list, b: list, tolerance: float) -> bool:
    if len(a) != len(b):
        return False
    for part_a, part_b in zip(a, b, strict=True):
        if len(part_a) != len(part_b):
            return False
        for seq_a, seq_b in zip(part_a, part_b, strict=True):
            if len(seq_a) != len(seq_b):
                return False
            if not all(_close(p, q, tolerance) for p, q in zip(seq_a, seq_b, strict=True)):
                return False
    return True


def _key(point: Sequence[float]) -> tuple[float, float]:
    return (float(point[0]), float(point[1]))


def _ring_normalized(ring: list[list[float]]) -> list[list[float]]:
    """A ring from its smallest vertex, counter-clockwise, closed."""
    points = [list(p[:2]) for p in ring]
    if len(points) > 1 and points[0] == points[-1]:
        points = points[:-1]
    if not points:
        return points
    signed = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1], strict=True))
    if signed < 0:
        points.reverse()
    start = min(range(len(points)), key=lambda i: _key(points[i]))
    points = points[start:] + points[:start]
    return points + [points[0]]


def _normalized(geometry: dict[str, Any] | None) -> list[list[list[list[float]]]]:
    """Rings from their smallest vertex and counter-clockwise, holes and parts in order of their
    smallest vertex, lines from their smaller end, points in order."""
    base = _base(geometry)
    out = []
    for part in _parts(geometry):
        if base == "Polygon":
            rings = [_ring_normalized(r) for r in part]
            outer, holes = rings[:1], sorted(rings[1:], key=lambda r: _key(r[0]) if r else (0.0, 0.0))
            out.append(outer + holes)
        elif base == "LineString":
            line = [list(p[:2]) for p in part[0]]
            if line and _key(line[-1]) < _key(line[0]):
                line.reverse()
            out.append([line])
        else:
            out.append([[list(p[:2]) for p in part[0]]])

    def first(part: list) -> tuple[float, float]:
        return _key(part[0][0]) if part and part[0] else (0.0, 0.0)

    return sorted(out, key=first)


def same_geometry(a: dict[str, Any] | None, b: dict[str, Any] | None, tolerance: float) -> bool:
    """Whether the vertices of two geometries are pairwise within ``tolerance`` (metres): first as
    they are, then normalized (start vertex, direction and order of parts)."""
    if not a or not b or _base(a) != _base(b):
        return False
    parts_a, parts_b = _parts(a), _parts(b)
    if _same_parts(parts_a, parts_b, tolerance):
        return True
    return _same_parts(_normalized(a), _normalized(b), tolerance)


def _bbox(geometry: dict[str, Any] | None) -> tuple[float, float] | None:
    points = [p for part in _parts(geometry) for seq in part for p in seq]
    if not points:
        return None
    return min(float(p[0]) for p in points), min(float(p[1]) for p in points)


def candidate_key(feature_type: str, geometry: dict[str, Any] | None) -> tuple | None:
    """The candidates of copies: the feature type, the number of parts and vertices and the
    south-west corner of the bounding box in metres (the neighbouring cells are searched too)."""
    corner = _bbox(geometry)
    if corner is None:
        return None
    return (
        feature_type,
        len(_parts(geometry)),
        vertex_count(geometry),
        math.floor(corner[0]),
        math.floor(corner[1]),
    )


# --------------------------------------------------------------------------------------
# Copies (plan chapter 4.3)


def find_copies(features: Sequence[Any], tolerance: float) -> list[list[int]]:
    """Clusters of copies (indices into ``features``): the same feature type and the same
    geometry on different layers. Features without a copy are clusters of one. In input order."""
    parent = list(range(len(features)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    # The layers of each cluster: a cluster has at most one feature of a layer, so that two
    # features of the same layer are never merged through a copy on another layer.
    layers: dict[int, set[str]] = {i: {f.layer} for i, f in enumerate(features)}
    cells: dict[tuple, list[int]] = {}
    for i, feature in enumerate(features):
        key = candidate_key(feature.feature_type, feature.geometry)
        if key is None:
            continue
        kind, n_parts, n_vertices, x, y = key
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in cells.get((kind, n_parts, n_vertices, x + dx, y + dy), []):
                    a, b = root(i), root(j)
                    if a == b or layers[a] & layers[b]:
                        continue
                    if same_geometry(feature.geometry, features[j].geometry, tolerance):
                        parent[a] = b
                        layers[b] |= layers.pop(a)
        cells.setdefault(key, []).append(i)
    clusters: dict[int, list[int]] = {}
    for i in range(len(features)):
        clusters.setdefault(root(i), []).append(i)
    return sorted(clusters.values(), key=lambda c: c[0])


def _fid_key(fid: Any) -> tuple:
    return (0, int(fid), "") if isinstance(fid, int) or str(fid).isdigit() else (1, 0, str(fid))


def canonical_order(features: Iterable[Any], main_theme: str) -> list[Any]:
    """The sources of one object, canonical first: the main theme, then the layer names in
    alphabetical order (not the order of themes or projects, plan chapter 4.3)."""
    return sorted(features, key=lambda f: (f.theme != main_theme, f.layer.casefold(), _fid_key(f.fid)))


def infer_main_theme(features: Sequence[Any], clusters: list[list[int]], theme_names: list[str]) -> str:
    """The theme whose area reservation layer has the area reservations of the other themes
    (K-2): the most copies found on it, then the most area reservations, then the first."""
    reservations: dict[str, int] = {}
    for feature in features:
        if feature.feature_type == "aluevaraus":
            reservations[feature.theme] = reservations.get(feature.theme, 0) + 1
    if not reservations:
        return theme_names[0] if theme_names else ""
    found: dict[str, int] = dict.fromkeys(reservations, 0)
    for cluster in clusters:
        members = [features[i] for i in cluster if features[i].feature_type == "aluevaraus"]
        themes = {f.theme for f in members}
        for theme in themes:
            found[theme] += sum(1 for f in members if f.theme != theme)
    order = {name: n for n, name in enumerate(theme_names)}
    return max(found, key=lambda t: (found[t], reservations[t], -order.get(t, len(order))))


# --------------------------------------------------------------------------------------
# National planning themes of the groups (K-8)


def theme_codes(project: ConversionProject) -> dict[str, list[str]]:
    """Source theme name → the URIs of its national planning themes."""
    return {t.name: [c.uri for c in t.national_themes] for t in themes_of(project.plan_source)}


def group_themes(project: ConversionProject) -> dict[str, list[str]]:
    """Unit id → the URIs of the national planning themes of its group (K-8 a): the union of the
    codes of the themes on whose layers the group's objects or their copies are. A general
    regulation group gets the codes of its own theme. Sorted; a group without codes is left out."""
    codes = theme_codes(project)
    found: dict[str, set[str]] = {}
    for feature in project.features:
        pairs = [(feature.unit_id, feature.theme), *((c.unit_id, c.theme) for c in feature.copies)]
        for unit_id, theme in pairs:
            if unit_id:
                found.setdefault(unit_id, set()).update(codes.get(theme, []))
    source = project.plan_source
    for unit_id, theme in (source.general_themes if source else {}).items():
        found.setdefault(unit_id, set()).update(codes.get(theme, []))
    return {unit_id: sorted(uris) for unit_id, uris in found.items() if uris}


def copy_counts(project: ConversionProject) -> dict[str, int]:
    """Theme → the number of its sources that were merged into an object of another source."""
    counts: dict[str, int] = {}
    for feature in project.features:
        for copy in feature.copies:
            counts[copy.theme] = counts.get(copy.theme, 0) + 1
    return counts


def source_count(project: ConversionProject) -> int:
    """The number of source features (objects and their copies)."""
    return sum(1 + len(f.copies) for f in project.features)
