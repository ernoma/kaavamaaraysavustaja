"""The temporary map layers *Kansallinen kaava* with Arho's styles (ADR-0032 part F). Main thread
only. The rows and the style files are chosen in ``core/national_map.py``."""

from __future__ import annotations

from typing import Any

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsExpression,
    QgsExpressionContext,
    QgsExpressionContextUtils,
    QgsFeature,
    QgsField,
    QgsFillSymbol,
    QgsLayerTreeGroup,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsProject,
    QgsRuleBasedRenderer,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QMetaType

from kaavamaaraysavustaja.core.national_map import (
    GROUP_NAME,
    LAYER_NAMES,
    MAP_FIELDS,
    TEXT_FIELDS,
    style_file,
)
from kaavamaaraysavustaja.linking.geometry import to_qgis

OWNER, KIND, STYLE = "kma/paneeli", "kma/kohdetyyppi", "kma/tyyli"
GEOMETRY = {
    "aluevaraus": "MultiPolygon",
    "osa-alue": "MultiPolygon",
    "viiva": "MultiLineString",
    "piste": "MultiPoint",
}
NO_STYLE = "Ei Arhon tyyliä"


def _group(owner: str = "", project: QgsProject | None = None) -> QgsLayerTreeGroup | None:
    """The layer group (of the panel ``owner``); the user may have moved or removed it."""
    root = (project or QgsProject.instance()).layerTreeRoot()
    for group in root.findGroups(True):
        if group.customProperty(OWNER) and (not owner or group.customProperty(OWNER) == owner):
            return group
    return None


def is_shown(owner: str) -> bool:
    return _group(owner) is not None


def _layers(group: QgsLayerTreeGroup) -> dict[str, QgsVectorLayer]:
    """Feature type → the assistant's own layer; one the user made permanent is the user's."""
    found = {}
    for node in group.findLayers():
        layer = node.layer()
        if layer is not None and layer.customProperty(KIND) and layer.providerType() == "memory":
            found[layer.customProperty(KIND)] = layer
    return found


def remove_layers(owner: str) -> None:
    group = _group(owner)
    if group is None:
        return
    project = QgsProject.instance()
    for layer in _layers(group).values():
        project.removeMapLayer(layer.id())
    if not group.children():
        group.parent().removeChildNode(group)
    else:  # something of the user's is in it
        group.removeCustomProperty(OWNER)


def _new_layer(kind: str, srid: str) -> QgsVectorLayer:
    layer = QgsVectorLayer(f"{GEOMETRY[kind]}?crs=EPSG:{srid}", LAYER_NAMES[kind], "memory")
    types = QMetaType.Type
    layer.dataProvider().addAttributes(
        [
            *(QgsField(name, types.QString) for name in TEXT_FIELDS),
            *(QgsField(name, types.QVariantMap) for name in MAP_FIELDS),
            QgsField("short_names", types.QStringList, "", 0, 0, "", types.QString),
        ]
    )
    layer.updateFields()
    layer.setCustomProperty(KIND, kind)
    layer.setCustomProperty("skipMemoryLayersCheck", 1)  # QGIS does not ask to save it on closing
    return layer


def _grey_symbol(kind: str):
    if kind == "viiva":
        return QgsLineSymbol.createSimple({"color": "130,130,130", "width": "0.6"})
    if kind == "piste":
        return QgsMarkerSymbol.createSimple(
            {"name": "circle", "color": "190,190,190", "outline_color": "110,110,110", "size": "3"}
        )
    return QgsFillSymbol.createSimple(
        {
            "color": "190,190,190,110" if kind == "osa-alue" else "205,205,205",
            "outline_color": "130,130,130",
            "outline_width": "0.3",
        }
    )


def _apply_style(layer: QgsVectorLayer, kind: str, plan_level: str) -> None:
    """Arho's style; its last rule (ELSE, an alarming red) becomes grey."""
    if layer.customProperty(STYLE) == plan_level:
        return
    path = style_file(plan_level, kind)
    if path is not None:
        layer.loadNamedStyle(str(path))
    renderer = layer.renderer()
    rules = renderer.rootRule().children() if isinstance(renderer, QgsRuleBasedRenderer) else []
    for rule in rules:
        if rule.isElse():
            rule.setSymbol(_grey_symbol(kind))
            rule.setLabel(NO_STYLE)
    layer.setName(LAYER_NAMES[kind])
    layer.setCustomProperty(KIND, kind)
    layer.setCustomProperty("skipMemoryLayersCheck", 1)
    layer.setCustomProperty(STYLE, plan_level)


def _features(layer: QgsVectorLayer, rows: list[dict[str, Any]]) -> list[QgsFeature]:
    names = [f.name() for f in layer.fields()]
    features = []
    for row in rows:
        feature = QgsFeature(layer.fields())
        feature.setGeometry(to_qgis(row["geometry"]))
        feature.setAttributes([row.get(name) for name in names])
        features.append(feature)
    return features


def _missing(
    layer: QgsVectorLayer, rows: list[dict[str, Any]], features: list[QgsFeature]
) -> list[dict[str, Any]]:
    """The rows of the objects no rule of the style but ELSE matches."""
    renderer = layer.renderer()
    context = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(layer))
    filters = []
    if isinstance(renderer, QgsRuleBasedRenderer):
        for rule in renderer.rootRule().children():
            if not rule.isElse():
                expression = QgsExpression(rule.filterExpression() or "true")
                expression.prepare(context)
                filters.append(expression)
    styled: dict[tuple[str, ...], bool] = {}
    missing = []
    for row, feature in zip(rows, features, strict=True):
        ids = row["ryhmat"]
        if ids not in styled:
            context.setFeature(feature)
            styled[ids] = any(bool(expression.evaluate(context)) for expression in filters)
        if not styled[ids]:
            missing.append(row)
    return missing


def show_layers(
    rows: dict[str, list[dict[str, Any]]], srid: str, plan_level: str, owner: str
) -> tuple[int, list[dict[str, Any]]]:
    """The four layers of the plan in the group *Kansallinen kaava*: made on top of the layer tree,
    or their contents replaced (the place and visibility the user gave stay). Returns (the number of
    objects, the rows of the objects without a style)."""
    project = QgsProject.instance()
    group = _group()  # one group: the panel used last owns it
    if group is None:
        group = project.layerTreeRoot().insertGroup(0, GROUP_NAME)
    group.setCustomProperty(OWNER, owner)
    layers = _layers(group)
    crs = QgsCoordinateReferenceSystem(f"EPSG:{srid}")
    total, missing = 0, []
    for kind in LAYER_NAMES:
        layer = layers.get(kind)
        new = layer is None
        if new:
            layer = _new_layer(kind, srid)
        else:
            layer.dataProvider().truncate()
            layer.setCrs(crs)
        _apply_style(layer, kind, plan_level)
        features = _features(layer, rows.get(kind, []))
        layer.dataProvider().addFeatures(features)
        layer.updateExtents()
        missing += _missing(layer, rows.get(kind, []), features)
        total += len(features)
        if new:
            project.addMapLayer(layer, False)
            group.addLayer(layer).setExpanded(False)  # a style has up to 131 rules in the legend
        else:
            layer.triggerRepaint()
    return total, missing
