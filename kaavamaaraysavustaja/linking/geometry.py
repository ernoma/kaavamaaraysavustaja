"""The geometry checks of a plan with QGIS (GEOS), ADR-0025 part 4C. QGIS-dependent.

:func:`run_checks` computes on the input of ``core.geometry.check_input`` (the exported
geometries: millimetre rounding, approved fixes, split parts) and returns raw results
(``core.geometry.RawIssue``) that the core turns into issues in plain words. It touches no
layer, so it can run in a ``QgsTask``. The width limit is the same for every check
(``knowledge/ryhti/geometria.yaml``): a gap, overlap or overflow is an error if it does not
vanish with an inward buffer of ``inner_buffer`` (about 9 mm wide or more, as in Syke, T-26).

:func:`fix_geometry` is the fix the export offers for an invalid geometry (K-10):
``QgsGeometry.makeValid`` with the *Structure* method, keeping only the parts of the original
dimension. The source layer is never changed.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsField,
    QgsGeometry,
    QgsProject,
    QgsRectangle,
    QgsSpatialIndex,
    QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QMetaType
from qgis.PyQt.QtGui import QColor

from kaavamaaraysavustaja.core.geometry import (
    AREA_TYPES,
    CHECK_LAYER_GROUP,
    MAP_FIELDS,
    MAP_LAYERS,
    CheckInput,
    RawIssue,
    to_wkt,
)

SEGMENTS = 8


def to_qgis(geometry: dict[str, Any]) -> QgsGeometry:
    return QgsGeometry.fromWkt(to_wkt(geometry))


def to_geojson(geometry: QgsGeometry) -> dict[str, Any] | None:
    if geometry is None or geometry.isNull() or geometry.isEmpty():
        return None
    return json.loads(geometry.asJson(6))


def _usable(geometry: QgsGeometry) -> QgsGeometry:
    """A valid copy for the topology operations (an invalid one is reported by R-35)."""
    if geometry.isGeosValid():
        return geometry
    fixed = geometry.makeValid()
    return fixed if not fixed.isNull() else geometry


def _remains(geometry: QgsGeometry, inner: float) -> bool:
    """Whether the area is wider than the tolerance (does not vanish with the inward buffer)."""
    if geometry is None or geometry.isNull() or geometry.isEmpty() or geometry.area() <= 0:
        return False
    shrunk = geometry.buffer(-inner, SEGMENTS)
    return not shrunk.isNull() and not shrunk.isEmpty() and shrunk.area() > 0


def _area_parts(geometry: QgsGeometry) -> list[QgsGeometry]:
    polygons = geometry.convertToType(QgsWkbTypes.GeometryType.PolygonGeometry, True)
    if polygons is None or polygons.isNull() or polygons.isEmpty():
        return []
    return [QgsGeometry(part.clone()) for part in polygons.constParts()]


def validity(objects, should_stop: Callable[[], bool] | None = None) -> list[RawIssue]:
    issues = []
    for item in objects:
        if should_stop and should_stop():
            break
        geometry = to_qgis(item.geometry)
        errors = geometry.validateGeometry(Qgis.GeometryValidationEngine.Geos)
        if item.feature_type == "viiva" and not errors and not geometry.isSimple():
            issues.append(RawIssue("kelvollisuus", (item.key,), 0.0, None, "Line self-intersection"))
            continue
        for error in errors[:1]:  # GEOS reports the first problem
            where = None
            if error.hasWhere():
                point = error.where()
                where = {"type": "Point", "coordinates": [point.x(), point.y()]}
            issues.append(RawIssue("kelvollisuus", (item.key,), 0.0, where, error.what()))
    return issues


def run_checks(data: CheckInput, should_stop: Callable[[], bool] | None = None) -> list[RawIssue]:
    """The checks named in ``data.checks`` (``aukot``, ``paallekkaisyydet``, ``rajan_ylitykset``,
    ``kelvollisuus``)."""
    issues: list[RawIssue] = []
    if "kelvollisuus" in data.checks:
        issues += validity(data.objects, should_stop)
    geometries = {item.key: _usable(to_qgis(item.geometry)) for item in data.objects}
    reservations = [item for item in data.objects if item.key in data.main_use]
    boundary = _usable(to_qgis(data.boundary)) if data.boundary else None

    if "paallekkaisyydet" in data.checks and len(reservations) > 1:
        index = QgsSpatialIndex()
        ids = {}
        for n, item in enumerate(reservations):
            ids[n] = item
            index.addFeature(n, geometries[item.key].boundingBox())
        for n, item in enumerate(reservations):
            if should_stop and should_stop():
                break
            one = geometries[item.key]
            for m in index.intersects(one.boundingBox()):
                if m <= n:
                    continue
                other = ids[m]
                common = one.intersection(geometries[other.key])
                for part in _area_parts(common):
                    if _remains(part, data.inner_buffer):
                        issues.append(
                            RawIssue("paallekkaisyydet", (item.key, other.key), part.area(), to_geojson(part))
                        )

    if "aukot" in data.checks and boundary is not None:
        union = (
            QgsGeometry.unaryUnion([geometries[item.key] for item in reservations]) if reservations else None
        )
        gaps = boundary.difference(union) if union is not None and not union.isNull() else boundary
        unmarked = [item for item in data.objects if item.key in data.unmarked]
        for part in _area_parts(gaps):
            if not _remains(part, data.inner_buffer):
                continue
            inside = tuple(
                item.key
                for item in unmarked
                if geometries[item.key].intersection(part).area() > part.area() * 0.01
            )
            issues.append(RawIssue("aukot", (), part.area(), to_geojson(part), related=inside))

    if "rajan_ylitykset" in data.checks and boundary is not None:
        allowed = boundary.buffer(data.outer_buffer, SEGMENTS)
        for item in data.objects:
            if should_stop and should_stop():
                break
            geometry = geometries[item.key]
            if allowed.contains(geometry):
                continue
            outside = geometry.difference(boundary)
            if item.feature_type in AREA_TYPES:
                parts = [p for p in _area_parts(outside) if _remains(p, data.inner_buffer)]
                if parts:
                    over = QgsGeometry.unaryUnion(parts)
                    issues.append(
                        RawIssue("rajan_ylitykset", (item.key,), over.area(), to_geojson(over), "alue")
                    )
            elif item.feature_type == "viiva":
                issues.append(
                    RawIssue("rajan_ylitykset", (item.key,), outside.length(), to_geojson(outside), "viiva")
                )
            else:
                count = sum(1 for _ in outside.constParts()) if not outside.isEmpty() else 0
                issues.append(
                    RawIssue("rajan_ylitykset", (item.key,), float(count), to_geojson(outside), "piste")
                )
    return issues


def boundary_differences(
    boundaries: dict[str, Any], main: str, layers: dict[str, str], inner: float
) -> tuple[list[Any], list[str]]:
    """The other themes' boundaries against the main theme's (ADR-0028, plan chapter 4.4): the
    symmetric difference, of which only the parts wider than the tolerance count (``inner``, as
    in the other checks). ``boundaries``: theme → ``core.plan.Boundary`` (export system);
    ``layers``: theme → its boundary layer. Returns (``core.plan.BoundaryDifference`` of the
    themes that differ, the themes compared)."""
    from kaavamaaraysavustaja.core.plan import BoundaryDifference

    base = boundaries.get(main)
    if base is None or not base.geometry:
        return [], []
    main_geometry = _usable(to_qgis(base.geometry))
    found, compared = [], []
    for name, other in boundaries.items():
        if name == main or other is None or not other.geometry:
            continue
        compared.append(name)
        difference = main_geometry.symDifference(_usable(to_qgis(other.geometry)))
        parts = [p for p in _area_parts(difference) if _remains(p, inner)]
        if not parts:
            continue
        union = QgsGeometry.unaryUnion(parts)
        found.append(BoundaryDifference(name, layers.get(name, name), union.area(), to_geojson(union)))
    return found, compared


def fix_geometry(geometry: dict[str, Any], feature_type: str) -> dict[str, Any] | None:
    """The fixed geometry (K-10) as GeoJSON, of the same dimension as the original, or None."""
    source = to_qgis(geometry)
    fixed = source.makeValid(Qgis.MakeValidMethod.Structure, False)
    if fixed is None or fixed.isNull() or fixed.isEmpty():
        return None
    kind = (
        QgsWkbTypes.GeometryType.PolygonGeometry
        if feature_type in AREA_TYPES
        else QgsWkbTypes.GeometryType.LineGeometry
        if feature_type == "viiva"
        else QgsWkbTypes.GeometryType.PointGeometry
    )
    if fixed.type() != kind or fixed.isMultipart() != source.isMultipart():
        converted = fixed.convertToType(kind, source.isMultipart() or fixed.isMultipart())
        if converted is None or converted.isNull() or converted.isEmpty():
            return None
        fixed = converted
    if not fixed.isGeosValid():
        return None
    return to_geojson(fixed)


# --------------------------------------------------------------------------------------
# Temporary map layers of the check (K-9) and zooming (main thread only)

RED = "#d7191c"
FIX = "#1a9641"
LAYER_TITLES = {
    "alueet": "alueet",
    "viivat": "viivat",
    "pisteet": "pisteet",
    "korjaukset": "korjausehdotukset",
}


def remove_issue_layers(project: QgsProject | None = None) -> None:
    """Remove the group *Ryhti-tarkistus* and its layers."""
    project = project or QgsProject.instance()
    root = project.layerTreeRoot()
    group = root.findGroup(CHECK_LAYER_GROUP)
    if group is None:
        return
    ids = [layer.layerId() for layer in group.findLayers()]
    root.removeChildNode(group)
    for layer_id in ids:
        if project.mapLayer(layer_id) is not None:
            project.removeMapLayer(layer_id)


def _memory_layer(name: str, kind: str, srid: str, rows: list[dict[str, Any]], color: str) -> QgsVectorLayer:
    layer = QgsVectorLayer(f"{kind}?crs=EPSG:{srid}", name, "memory")
    provider = layer.dataProvider()
    provider.addAttributes(
        [QgsField(f, QMetaType.Type.Double if f == "maara" else QMetaType.Type.QString) for f in MAP_FIELDS]
    )
    layer.updateFields()
    features = []
    for row in rows:
        feature = QgsFeature(layer.fields())
        feature.setGeometry(to_qgis(row["geometry"]))
        feature.setAttributes([row.get(f) for f in MAP_FIELDS])
        features.append(feature)
    provider.addFeatures(features)
    layer.updateExtents()
    symbol = layer.renderer().symbol()
    symbol.setColor(QColor(color))
    if kind == "Polygon":
        symbol.setOpacity(0.6)
        symbol.symbolLayer(0).setStrokeColor(QColor(color))
        symbol.symbolLayer(0).setStrokeWidth(0.6)
    elif kind == "LineString":
        symbol.setWidth(1.2)
    else:
        symbol.setSize(4)
    return layer


def issue_layers(
    rows: dict[str, list[dict[str, Any]]], srid: str, project: QgsProject | None = None
) -> list[QgsVectorLayer]:
    """The group *Ryhti-tarkistus* on top of the layer tree with the needed memory layers
    (``core.geometry.map_rows``; ``korjaukset``: approved or proposed fixes). A new check
    replaces them; they are not saved (QGIS's *Make permanent* keeps one)."""
    project = project or QgsProject.instance()
    remove_issue_layers(project)
    made = []
    for name, items in rows.items():
        if not items:
            continue
        kind = MAP_LAYERS.get(name, "Polygon")
        made.append(
            _memory_layer(
                LAYER_TITLES.get(name, name), kind, srid, items, FIX if name == "korjaukset" else RED
            )
        )
    if not made:
        return []
    group = project.layerTreeRoot().insertGroup(0, CHECK_LAYER_GROUP)
    for layer in made:
        project.addMapLayer(layer, False)
        group.addLayer(layer)
    return made


def zoom_to(canvas, box: tuple[float, float, float, float] | None, srid: str) -> bool:
    """Zoom the map canvas to a box in the export coordinate system."""
    if canvas is None or box is None:
        return False
    rectangle = QgsRectangle(*box)
    transform = QgsCoordinateTransform(
        QgsCoordinateReferenceSystem(f"EPSG:{srid}"),
        canvas.mapSettings().destinationCrs(),
        QgsProject.instance().transformContext(),
    )
    canvas.setExtent(transform.transformBoundingBox(rectangle))
    canvas.refresh()
    return True
