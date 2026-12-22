"""The converted plan on the map with Arho's styles (ADR-0032 part F), without QGIS.

The styles (``plugin/arho_tyylit/``, from Arho's QGIS plugin) choose the symbol by the codes of an
object, read from the fields computed here in the shape Arho's database has: a map from a
regulation type to its additional information types and their values. The layers are made in
``linking/national_map.py``."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from kaavamaaraysavustaja.core.geometry import export_objects
from kaavamaaraysavustaja.core.model import ConversionProject, SourceUnit, Value
from kaavamaaraysavustaja.core.rules.plan_checks import is_exported
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

GROUP_NAME = "Kansallinen kaava"
STYLE_DIR = Path(__file__).resolve().parents[1] / "plugin" / "arho_tyylit"
STYLE_FILES = {
    "aluevaraus": "land_use_area.qml",
    "osa-alue": "other_area.qml",
    "viiva": "line.qml",
    "piste": "point.qml",
}
LAYER_NAMES = {  # from the top of the map to the bottom
    "piste": "Pisteet",
    "viiva": "Viivat",
    "osa-alue": "Osa-alueet",
    "aluevaraus": "Aluevaraukset",
}
MAP_FIELDS = ("primary_use", "sub_area", "type_regulations", "regulation_values")
TEXT_FIELDS = ("nimi", "otsikko", "lahde")
MAIN_USE, SUB_AREA = "paakayttotarkoitus", "osaAlue"
VERBAL = "sanallinenMaarays"


def value_fields(value: Value | None) -> dict[str, Any]:
    """A value as Arho's columns, the empty ones left out."""
    if value is None:
        return {}
    ranged = value.data_type.endswith("Range")
    fields = {
        "numeric_value": None if ranged else value.number,
        "numeric_range_min": value.number if ranged else None,
        "numeric_range_max": value.number_max,
        "unit": value.unit,
        "text_value": dict(value.text) if value.text else None,
        "code_value": value.code.value if value.code else None,
        "code_list": value.code.codelist_uri if value.code else None,
        "code_title": dict(value.code_title) if value.code_title else None,
    }
    return {name: v for name, v in fields.items() if v is not None}


def style_fields(units: list[SourceUnit]) -> dict[str, Any]:
    """The fields the styles read, of an object with these groups. A map without rows is None, as in
    Arho: ``primary_use`` has the regulations with the main use, ``sub_area`` those with the
    sub-area, ``type_regulations`` those without a value and ``regulation_values`` those with one."""
    maps: dict[str, dict[str, Any]] = {name: {} for name in MAP_FIELDS}
    letter_codes = []
    for unit in units:
        if unit.proposal.letter_code:
            letter_codes.append(unit.proposal.letter_code)
        for regulation in unit.proposal.regulations:
            code = regulation.type.value
            infos: dict[str, list[dict[str, Any]]] = {}
            for info in regulation.additional_infos:
                infos.setdefault(info.type.value, []).append(value_fields(info.value))
            for name, role in (("primary_use", MAIN_USE), ("sub_area", SUB_AREA)):
                if role in infos:
                    maps[name][code] = {k: v for k, v in infos.items() if k != role}
            if regulation.value is None:
                maps["type_regulations"][code] = infos
            else:
                maps["regulation_values"][code] = value_fields(regulation.value)
    return {**{name: value or None for name, value in maps.items()}, "short_names": letter_codes}


def map_rows(kb: KnowledgeBase, project: ConversionProject) -> dict[str, list[dict[str, Any]]]:
    """Feature type → the rows of its layer: the plan objects as exported (approved fixes, split
    area reservations). ``ryhmat``: the ids of the groups; objects with the same get one style."""
    units = {u.id: u for u in project.units if is_exported(u)}
    fields: dict[tuple[str, ...], dict[str, Any]] = {}
    rows: dict[str, list[dict[str, Any]]] = {name: [] for name in LAYER_NAMES}
    objects, _ = export_objects(kb, project)
    for item in objects:
        feature = item.feature
        if not item.geometry:
            continue
        ids = tuple(i for i in feature.unit_ids() if i in units)
        if ids not in fields:
            fields[ids] = style_fields([units[i] for i in ids])
        titles = [units[i].heading or i for i in ids]
        rows[feature.feature_type].append(
            {
                "geometry": item.geometry,
                "ryhmat": ids,
                "nimi": feature.name,
                "otsikko": " / ".join(dict.fromkeys(titles)) or feature.title,
                "lahde": f"{feature.layer}/{feature.fid}",
                **fields[ids],
            }
        )
    return rows


def style_file(plan_level: str, feature_type: str) -> Path | None:
    path = STYLE_DIR / plan_level / STYLE_FILES[feature_type]
    return path if path.is_file() else None


def has_code(row: dict[str, Any]) -> bool:
    """Whether the object has a regulation type a style could be of: not only verbal regulations."""
    return any(code != VERBAL for name in MAP_FIELDS for code in row[name] or {})


def _titles(rows: list[dict[str, Any]]) -> list[str]:
    counts: dict[str, int] = {}
    for row in rows:
        title = row["otsikko"] or "(ei otsikkoa)"
        counts[title] = counts.get(title, 0) + 1
    return [f"{title} ({n})" for title, n in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]


def summary(total: int, missing: list[dict[str, Any]]) -> tuple[str, str]:
    """(the line of the panel, its tooltip): how many objects are grey and why (``missing``: their
    rows). One without a regulation type waits for the user, the others have no style in Arho."""
    text = f"Kartalla {total} kaavakohdetta (tasoryhmä {GROUP_NAME})."
    if not missing:
        return f"{text} Kaikille löytyi Arhon tyyli.", ""
    parts, tooltip = [], []
    for reason, rows in (
        ("vain sanallinen määräys tai kysymys avoinna", [r for r in missing if not has_code(r)]),
        ("Arhossa ei ole tyyliä koodiyhdistelmälle", [r for r in missing if has_code(r)]),
    ):
        if rows:
            parts.append(f"{len(rows)}: {reason}")
            tooltip.append("\n".join([f"{reason[0].upper()}{reason[1:]}:", *_titles(rows)]))
    return (
        f"{text} Harmaalla {len(missing)} ({'; '.join(parts)}). Ryhmät näkyvät vihjeessä.",
        "\n\n".join(tooltip),
    )
