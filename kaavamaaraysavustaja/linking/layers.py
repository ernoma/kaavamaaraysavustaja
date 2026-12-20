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
    QgsDataSourceUri,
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


def _connection(text: str) -> dict[str, str] | None:
    """The parts of a database connection string (no credentials); None = no table in it."""
    uri = QgsDataSourceUri(text)
    if not uri.table():
        return None
    return {
        "service": uri.service(),
        "host": uri.host(),
        "port": uri.port(),
        "dbname": uri.database(),
        "schema": uri.schema(),
        "table": uri.table(),
        "geometrycolumn": uri.geometryColumn(),
        "sql": uri.sql(),
    }


def database_identity(provider: str, source: str) -> tuple[str, str] | None:
    """(source, *schema.table*) of a database layer (PostGIS etc.) without the user name, the
    password and the provider's options; None = a file layer (T-56, 0.15.2)."""
    parts = QgsProviderRegistry.instance().decodeUri(provider, source)
    if parts.get("path"):
        return None
    found = _connection(source)
    if found is None:
        return None
    return plan_log.database_path(provider, found), plan_log.database_table(found["schema"], found["table"])


def _database_key(path: str) -> tuple | None:
    """The same database table whatever the form of its source: ``postgres:…`` of 0.15.2, or
    the connection string of 0.15.0–0.15.1 (with the provider's options, maybe credentials)."""
    if not plan_log.is_database_source(path):
        return None
    text = path
    scheme = plan_log.DATABASE_SCHEME.match(path)
    if scheme:
        text = path[scheme.end() :]
    found = _connection(text)
    if found is None:
        return None
    return tuple(
        found[k] for k in ("service", "host", "port", "dbname", "schema", "table", "geometrycolumn", "sql")
    )


def layer_identity(layer: QgsVectorLayer) -> tuple[str, str | None]:
    """(file path or database source, layer name in the file or the database): a GeoPackage
    table keeps its name, a database table is *schema.table*."""
    database = database_identity(layer.providerType(), layer.source())
    if database is not None:
        return database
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
    """The layer of the project with the same file and table, or the same database table (when a
    saved project is opened)."""
    wanted = _database_key(source.path)
    for layer in vector_layers(project):
        path, name = layer_identity(layer)
        if wanted is not None or plan_log.is_database_source(path):
            if wanted is not None and wanted == _database_key(path):
                return layer
            continue
        if _same(path, source.path) and (source.layer in (None, name) or source.layer == layer.name()):
            return layer
    return None


def adopt_identity(source: BoundarySource | LayerSource, layer: QgsVectorLayer) -> bool:
    """A database source saved by 0.15.0–0.15.1 (the connection string as such, maybe with the
    password, and no table name) gets the layer's present identity. Returns True when changed."""
    if not plan_log.is_database_source(source.path):
        return False
    path, name = layer_identity(layer)
    if (source.path, source.layer) == (path, name):
        return False
    source.path, source.layer = path, name
    return True


def find_or_add_layer(
    source: BoundarySource | LayerSource, project: QgsProject | None = None, group: str = ""
) -> tuple[QgsVectorLayer | None, bool]:
    """(layer, added): a layer missing from the QGIS project is added from its file. ``group``
    (the theme's name, ADR-0030 3.2): the layer goes to the layer tree group of that name, made at
    the top of the tree when missing. A layer already in the project is not moved (K-2 a)."""
    project = project or QgsProject.instance()
    found = find_layer(source, project)
    if found is not None:
        return found, False
    if plan_log.is_database_source(source.path) or not Path(source.path).exists():
        return None, False
    uri = source.path + (f"|layername={source.layer}" if source.layer else "")
    layer = QgsVectorLayer(uri, source.layer or Path(source.path).stem, "ogr")
    if not layer.isValid():
        return None, False
    if not group:
        project.addMapLayer(layer)
        return layer, True
    root = project.layerTreeRoot()
    node = root.findGroup(group) or root.insertGroup(0, group)
    project.addMapLayer(layer, False)
    node.addLayer(layer)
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
class ThemeInput:
    """One source theme (ADR-0028): its boundary and its layers, copied for the worker."""

    name: str
    boundary: _Input | None = None
    boundary_source: BoundarySource | None = None
    layers: list[tuple[_Input, LayerSource]] = field(default_factory=list)


@dataclass
class Prepared:
    """What the worker thread needs: copies of the layers, not the layers themselves."""

    srid: str
    themes: list[ThemeInput] = field(default_factory=list)

    @property
    def boundary_layers(self) -> dict[str, str]:
        """Theme → the key name of its boundary layer."""
        return {t.name: t.boundary.name for t in self.themes if t.boundary is not None}


def layer_info(layer: QgsVectorLayer) -> plan_log.LayerInfo:
    """A QGIS layer as the core's ``LayerInfo`` (identity, geometry, fields, count)."""
    path, table = layer_identity(layer)
    if Path(path).is_file():  # a file: absolute, so that the settings file gets a relative path
        path = str(Path(path).resolve())
    count = layer.featureCount()
    return plan_log.LayerInfo(
        id=layer.id(),
        name=layer.name(),
        path=path,
        table=table,
        geometry=geometry_kind(layer),
        fields=tuple(field_names(layer)),
        count=max(count, 0),
    )


def _transform(layer: QgsVectorLayer, srid: str, project: QgsProject) -> QgsCoordinateTransform:
    target = QgsCoordinateReferenceSystem(f"EPSG:{srid}")
    if not target.isValid():
        raise plan_log.PlanError(f"Koordinaattijärjestelmää EPSG:{srid} ei tunneta.")
    if not layer.crs().isValid():
        raise plan_log.PlanError(
            f"Tasolla {layer.name()} ei ole koordinaattijärjestelmää: aseta se QGISissa."
        )
    return QgsCoordinateTransform(layer.crs(), target, project.transformContext())


ThemeLayers = tuple[
    str, tuple[QgsVectorLayer, BoundarySource] | None, list[tuple[QgsVectorLayer, LayerSource]]
]


def prepare(themes: list[ThemeLayers], srid: str, project: QgsProject | None = None) -> Prepared:
    """Main thread: check the layers of the themes ((name, (boundary layer, source) or None,
    [(layer, source)])) and their fields and copy them for :func:`read`.

    A boundary may have several features when exactly one is selected (plan 4.1). The role of a
    layer must fit its geometry (ADR-0028: areas, lines, points)."""
    from kaavamaaraysavustaja.core import themes as theme_roles

    project = project or QgsProject.instance()
    prepared = Prepared(str(srid))
    warnings: list[str] = []
    for name, boundary, layers in themes:
        where = f"Teema {name}: " if name else ""
        item = ThemeInput(name)
        try:
            if boundary is not None:
                layer, source = boundary
                selected = list(layer.selectedFeatureIds())
                count = layer.featureCount()
                chosen = selected if count != 1 and len(selected) == 1 else None
                plan_log.check_boundary(
                    source, layer.name(), geometry_kind(layer), field_names(layer), 1 if chosen else count
                )
                item.boundary = _Input(
                    QgsVectorLayerFeatureSource(layer),
                    key_name(layer),
                    field_names(layer),
                    geometry_kind(layer),
                    _transform(layer, srid, project),
                    chosen,
                )
                item.boundary_source = source
            for layer, source in layers:
                key = key_name(layer)
                kind = geometry_kind(layer)
                if source.role and theme_roles.ROLE_GEOMETRY.get(source.role) != kind:
                    raise plan_log.PlanError(
                        f"Tason {layer.name()} rooli on {theme_roles.ROLE_LABELS.get(source.role, source.role)}, mutta "
                        f"sen geometria on {kind or 'tuntematon'}. Vaihda rooli (rivin valikko Tasot…)."
                    )
                plan_log.prepare_layer(source, key, kind, field_names(layer), warnings)
                item.layers.append(
                    (
                        _Input(
                            QgsVectorLayerFeatureSource(layer),
                            key,
                            field_names(layer),
                            kind,
                            _transform(layer, srid, project),
                        ),
                        source,
                    )
                )
        except plan_log.PlanError as error:
            raise plan_log.PlanError(f"{where}{error}") from error
        prepared.themes.append(item)
    if not any(t.layers for t in prepared.themes):
        raise plan_log.PlanError(
            "Valitse vähintään yksi kohdetaso (aluevaraukset, täydentävät, viivat tai pisteet)."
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


def transform_geojson(geometry: dict[str, Any] | None, from_srid: str, to_srid: str) -> dict[str, Any] | None:
    """A saved GeoJSON geometry into another coordinate system (merging theme projects saved in
    different systems and exporting a merged plan without its source layers, ADR-0028 T3)."""
    if geometry is None or str(from_srid) == str(to_srid):
        return geometry
    from osgeo import ogr

    source = QgsCoordinateReferenceSystem(f"EPSG:{from_srid}")
    target = QgsCoordinateReferenceSystem(f"EPSG:{to_srid}")
    if not source.isValid() or not target.isValid():
        raise plan_log.PlanError(f"Koordinaattijärjestelmää EPSG:{from_srid} tai EPSG:{to_srid} ei tunneta.")
    parsed = ogr.CreateGeometryFromJson(json.dumps(geometry))
    if parsed is None:
        raise plan_log.PlanError("Tallennettua geometriaa ei voi lukea koordinaattimuunnosta varten.")
    shape = QgsGeometry.fromWkt(parsed.ExportToWkt())
    transform = QgsCoordinateTransform(source, target, QgsProject.instance().transformContext())
    return to_geojson(shape, transform)[0]


def _attributes(feature, fields: list[str]) -> dict[str, Any]:
    out = {}
    for name in fields:
        value = feature[name]
        out[name] = None if value is None or (hasattr(value, "isNull") and value.isNull()) else value
    return out


def read(prepared: Prepared, should_stop=None) -> plan_log.SourceData:
    """Worker thread: the boundaries and the features of the themes as ``SourceData`` (export
    system), as ``core.plan.read_sources`` makes them from GeoPackages."""
    warnings: list[str] = []
    digest = hashlib.sha256()
    boundaries: dict[str, plan_log.Boundary] = {}
    features = []
    for theme in prepared.themes:
        if theme.boundary is not None:
            item = theme.boundary
            request = QgsFeatureRequest()
            if item.selected:
                request.setFilterFids(item.selected)
            rows = [f for f in item.source.getFeatures(request) if f.hasGeometry()]
            if len(rows) != 1:
                where = f"Teema {theme.name}: " if theme.name else ""
                raise plan_log.PlanError(
                    f"{where}Aluerajaustasolla {item.name} on oltava yksi kohde; nyt {len(rows)}."
                )
            geometry, had_z = to_geojson(rows[0].geometry(), item.transform)
            boundaries[theme.name] = plan_log.boundary_of(
                theme.boundary_source, _attributes(rows[0], item.fields), geometry, prepared.srid, had_z
            )
            digest.update(json.dumps(geometry, sort_keys=True).encode())
        for item, source in theme.layers:
            z_count = 0
            for feature in item.source.getFeatures(QgsFeatureRequest()):
                if should_stop and should_stop():
                    raise plan_log.PlanError("Keskeytetty.")
                geometry, had_z = to_geojson(feature.geometry(), item.transform)
                if geometry is None:
                    warnings.append(
                        f"Kohteella {item.name}/{feature.id()} ei ole geometriaa: se jätetään pois."
                    )
                    continue
                z_count += had_z
                attributes = _attributes(feature, item.fields)
                found = plan_log.source_feature(
                    source, item.name, int(feature.id()), attributes, geometry, prepared.srid, had_z
                )
                found.theme = theme.name
                features.append(found)
                digest.update(
                    json.dumps(
                        [item.name, feature.id(), attributes, geometry], sort_keys=True, default=str
                    ).encode()
                )
            if z_count:
                warnings.append(
                    f"Tason {item.name} {z_count} kohteelta pudotettiin Z-arvot (Ryhti: vain 2D)."
                )
    boundary = next(iter(boundaries.values()), None)
    named = boundaries if any(boundaries) else {}
    return plan_log.SourceData(boundary, features, warnings, digest.hexdigest(), named)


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
