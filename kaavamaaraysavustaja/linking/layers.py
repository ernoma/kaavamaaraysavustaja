"""QGIS layers into the core's structures (ADR-0025, 4B). QGIS-dependent.

The dock *Kaava aineistosta* reads the boundary and the plan object layers from the QGIS
project, not only from GeoPackages: :func:`prepare` runs in the main thread (layers, selected
features, the coordinate transformation) and :func:`read` in a ``QgsTask`` (feature sources are
thread-safe copies). The result is the same ``SourceData`` and ``SourceFeature`` that
``core.plan.read_sources`` makes from GeoPackages, with the geometries transformed into the
export coordinate system (``QgsCoordinateTransform``) and Z and M values dropped.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeatureRequest,
    QgsGeometry,
    QgsProject,
    QgsProviderRegistry,
    QgsRectangle,
    QgsVectorLayer,
    QgsVectorLayerFeatureSource,
    QgsWkbTypes,
)

from kaavamaaraysavustaja.core import gpkg
from kaavamaaraysavustaja.core import plan as plan_log
from kaavamaaraysavustaja.core.model import BoundarySource, LayerSource

GEOMETRY = {
    QgsWkbTypes.GeometryType.PolygonGeometry: "alue",
    QgsWkbTypes.GeometryType.LineGeometry: "viiva",
    QgsWkbTypes.GeometryType.PointGeometry: "piste",
}


def layer_identity(layer: QgsVectorLayer) -> tuple[str, str | None]:
    """(file path or source, layer name in the file): a GeoPackage table keeps its name."""
    parts = QgsProviderRegistry.instance().decodeUri(layer.providerType(), layer.source())
    path = str(parts.get("path") or layer.source())
    name = parts.get("layerName") or None
    if name is None and path.lower().endswith(".gpkg") and Path(path).exists():
        try:
            found = gpkg.layers(Path(path))
        except gpkg.GpkgError:
            found = []
        if len(found) == 1:
            name = found[0].name
    return path, name


def key_name(layer: QgsVectorLayer) -> str:
    """The layer name in the object keys: as the command line names it (the table)."""
    return layer_identity(layer)[1] or layer.name()


def geometry_kind(layer: QgsVectorLayer) -> str | None:
    return GEOMETRY.get(layer.geometryType())


def field_names(layer: QgsVectorLayer) -> list[str]:
    return [f.name() for f in layer.fields()]


def vector_layers(project: QgsProject | None = None) -> list[QgsVectorLayer]:
    """The vector layers of the project in the order of the layers panel (top first)."""
    project = project or QgsProject.instance()
    ordered = [node.layer() for node in project.layerTreeRoot().findLayers()]
    ordered += [layer for layer in project.mapLayers().values() if layer not in ordered]
    return [
        layer
        for layer in ordered
        if isinstance(layer, QgsVectorLayer) and layer.isValid() and geometry_kind(layer)
    ]


def _same(path: str, other: str) -> bool:
    try:
        return Path(path).resolve() == Path(other).resolve()
    except OSError:
        return path == other


def find_layer(
    source: BoundarySource | LayerSource, project: QgsProject | None = None
) -> QgsVectorLayer | None:
    """The layer of the project with the same file and table (when a saved project is opened)."""
    for layer in vector_layers(project):
        path, name = layer_identity(layer)
        if _same(path, source.path) and (source.layer in (None, name) or source.layer == layer.name()):
            return layer
    return None


def find_or_add_layer(
    source: BoundarySource | LayerSource, project: QgsProject | None = None
) -> tuple[QgsVectorLayer | None, bool]:
    """(layer, added): a layer missing from the QGIS project is added from its file."""
    project = project or QgsProject.instance()
    found = find_layer(source, project)
    if found is not None:
        return found, False
    if not Path(source.path).exists():
        return None, False
    uri = source.path + (f"|layername={source.layer}" if source.layer else "")
    layer = QgsVectorLayer(uri, source.layer or Path(source.path).stem, "ogr")
    if not layer.isValid():
        return None, False
    project.addMapLayer(layer)
    return layer, True


# --------------------------------------------------------------------------------------
# Reading


@dataclass
class _Input:
    source: Any  # QgsVectorLayerFeatureSource
    name: str
    fields: list[str]
    geometry: str | None
    transform: QgsCoordinateTransform
    selected: list[int] | None = None


@dataclass
class Prepared:
    """What the worker thread needs: copies of the layers, not the layers themselves."""

    srid: str
    boundary: _Input | None
    boundary_source: BoundarySource | None
    layers: list[tuple[_Input, LayerSource]] = field(default_factory=list)


def _transform(layer: QgsVectorLayer, srid: str, project: QgsProject) -> QgsCoordinateTransform:
    target = QgsCoordinateReferenceSystem(f"EPSG:{srid}")
    if not target.isValid():
        raise plan_log.PlanError(f"Koordinaattijärjestelmää EPSG:{srid} ei tunneta.")
    if not layer.crs().isValid():
        raise plan_log.PlanError(
            f"Tasolla {layer.name()} ei ole koordinaattijärjestelmää: aseta se QGISissa."
        )
    return QgsCoordinateTransform(layer.crs(), target, project.transformContext())


def prepare(
    boundary: tuple[QgsVectorLayer, BoundarySource] | None,
    layers: list[tuple[QgsVectorLayer, LayerSource]],
    srid: str,
    project: QgsProject | None = None,
) -> Prepared:
    """Main thread: check the layers and their fields and copy them for :func:`read`.

    The boundary may have several features when exactly one is selected (plan 4.1)."""
    project = project or QgsProject.instance()
    prepared = Prepared(str(srid), None, None)
    if boundary is not None:
        layer, source = boundary
        selected = list(layer.selectedFeatureIds())
        count = layer.featureCount()
        chosen = selected if count != 1 and len(selected) == 1 else None
        plan_log.check_boundary(
            source, layer.name(), geometry_kind(layer), field_names(layer), 1 if chosen else count
        )
        prepared.boundary = _Input(
            QgsVectorLayerFeatureSource(layer),
            key_name(layer),
            field_names(layer),
            geometry_kind(layer),
            _transform(layer, srid, project),
            chosen,
        )
        prepared.boundary_source = source
    if not layers:
        raise plan_log.PlanError("Valitse vähintään yksi kohdetaso.")
    warnings: list[str] = []
    for layer, source in layers:
        name = key_name(layer)
        plan_log.prepare_layer(source, name, geometry_kind(layer), field_names(layer), warnings)
        prepared.layers.append(
            (
                _Input(
                    QgsVectorLayerFeatureSource(layer),
                    name,
                    field_names(layer),
                    geometry_kind(layer),
                    _transform(layer, srid, project),
                ),
                source,
            )
        )
    return prepared


def to_geojson(
    geometry: QgsGeometry, transform: QgsCoordinateTransform
) -> tuple[dict[str, Any] | None, bool]:
    """A QGIS geometry → (GeoJSON in the target system, 2D; Z or M values were dropped)."""
    if geometry is None or geometry.isNull() or geometry.isEmpty():
        return None, False
    geometry = QgsGeometry(geometry)
    if QgsWkbTypes.isCurvedType(geometry.wkbType()):
        geometry = QgsGeometry(geometry.constGet().segmentize())
    had_z = QgsWkbTypes.hasZ(geometry.wkbType()) or QgsWkbTypes.hasM(geometry.wkbType())
    if had_z:
        geometry.get().dropZValue()
        geometry.get().dropMValue()
    if not transform.isShortCircuited():
        geometry.transform(transform)
    return json.loads(geometry.asJson(9)), had_z


def _attributes(feature, fields: list[str]) -> dict[str, Any]:
    out = {}
    for name in fields:
        value = feature[name]
        out[name] = None if value is None or (hasattr(value, "isNull") and value.isNull()) else value
    return out


def read(prepared: Prepared, should_stop=None) -> plan_log.SourceData:
    """Worker thread: the boundary and the features as ``SourceData`` (export system)."""
    warnings: list[str] = []
    digest = hashlib.sha256()
    boundary = None
    if prepared.boundary is not None:
        item = prepared.boundary
        request = QgsFeatureRequest()
        if item.selected:
            request.setFilterFids(item.selected)
        rows = [f for f in item.source.getFeatures(request) if f.hasGeometry()]
        if len(rows) != 1:
            raise plan_log.PlanError(f"Aluerajaustasolla {item.name} on oltava yksi kohde; nyt {len(rows)}.")
        geometry, had_z = to_geojson(rows[0].geometry(), item.transform)
        boundary = plan_log.boundary_of(
            prepared.boundary_source, _attributes(rows[0], item.fields), geometry, prepared.srid, had_z
        )
        digest.update(json.dumps(geometry, sort_keys=True).encode())
    features = []
    for item, source in prepared.layers:
        z_count = 0
        for feature in item.source.getFeatures(QgsFeatureRequest()):
            if should_stop and should_stop():
                raise plan_log.PlanError("Keskeytetty.")
            geometry, had_z = to_geojson(feature.geometry(), item.transform)
            if geometry is None:
                warnings.append(f"Kohteella {item.name}/{feature.id()} ei ole geometriaa: se jätetään pois.")
                continue
            z_count += had_z
            attributes = _attributes(feature, item.fields)
            features.append(
                plan_log.source_feature(
                    source, item.name, int(feature.id()), attributes, geometry, prepared.srid, had_z
                )
            )
            digest.update(
                json.dumps(
                    [item.name, feature.id(), attributes, geometry], sort_keys=True, default=str
                ).encode()
            )
        if z_count:
            warnings.append(f"Tason {item.name} {z_count} kohteelta pudotettiin Z-arvot (Ryhti: vain 2D).")
    return plan_log.SourceData(boundary, features, warnings, digest.hexdigest())


# --------------------------------------------------------------------------------------
# The map: select a group's features and zoom to them (plan 4.2)


def select_features(by_layer: dict[str, list], layers: dict[str, QgsVectorLayer], canvas=None) -> int:
    """Select the features (layer key name → fids) on their layers, clear the others' selection
    and, with a map canvas, zoom to them. Returns the number selected."""
    extent = QgsRectangle()
    extent.setMinimal()
    total = 0
    for name, layer in layers.items():
        fids = [int(f) for f in by_layer.get(name, [])]
        layer.selectByIds(fids)
        total += len(fids)
        if fids and canvas is not None:
            box = layer.boundingBoxOfSelected()
            transform = QgsCoordinateTransform(
                layer.crs(), canvas.mapSettings().destinationCrs(), QgsProject.instance().transformContext()
            )
            extent.combineExtentWith(transform.transformBoundingBox(box))
    if total and canvas is not None and extent.xMinimum() <= extent.xMaximum():
        if extent.width() <= 0 or extent.height() <= 0:  # one point
            extent.grow(0.002 if canvas.mapSettings().destinationCrs().isGeographic() else 200)
        extent.scale(1.2)
        canvas.setExtent(extent)
        canvas.refresh()
    return total
