"""Arho regulation group library (``format_version: 2``, ``library_type: regulation_group``).

The format follows the Arho plugin source (GispoCoding/arho-qgis-plugin, commit
fe456a8bac3e80df5b556ced9b667ba691ce7f72, see lahtoaineistot/arho/LAHDE.md):
``core/template_manager.py`` (format version, upgrade, empty values dropped) and
``core/models.py`` (``RegulationGroup/Regulation/AdditionalInformation/AttributeValue.
from_template_dict``). Code-valued additional information is written like Arho's own
``katja_yleiskaava.yaml``: a regulation type code as its value, other code lists as a URI.

Values (``AttributeValue.from_template_dict``): a number as ``numeric_value``, a range as
``numeric_range_min`` and ``numeric_range_max``, both with ``value_data_type`` and ``unit``. The
format has no field for a period (e.g. of a temporary regulation), so a period is left out and
:func:`notes` tells it (ADR-0021); the Ryhti JSON has it.

General regulations are not part of the library format (Arho enters them on the plan).

Plan object templates (kaavakohdepohjat, ADR-0026) use the same group format inside each
template (``plan_objects[].regulation_groups``); the format was checked again in Arho commit
c7371a61b141848494f695c4b16ac83558a126de (8.12.2026). Reading, the templates themselves and
keeping unknown fields are in :mod:`kaavamaaraysavustaja.core.templates`.
"""

from __future__ import annotations

from typing import Any

import yaml

from kaavamaaraysavustaja.core.edits import amount_text
from kaavamaaraysavustaja.core.model import (
    AdditionalInfo,
    ConversionProject,
    GroupProposal,
    Regulation,
    Value,
)
from kaavamaaraysavustaja.exporters.ryhti_json import exported_units
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

FORMAT_VERSION = 2
LIBRARY_TYPE = "regulation_group"
PLAN_OBJECT_LIBRARY_TYPE = "plan_object"  # kaavakohdepohjat (ADR-0026, Arho commit c7371a6)
ARHO_SOURCE_COMMIT = "fe456a8bac3e80df5b556ced9b667ba691ce7f72"
GEOMETRY = {"alue": "Alue", "viiva": "Viiva", "piste": "Piste"}
REGULATION_TYPE = "RY_Kaavamaarayslaji"


def clean(data: Any) -> Any:
    """Drop None, empty strings and empty lists like Arho's ``TemplateManager._clean_data``."""
    if isinstance(data, dict):
        cleaned = {k: clean(v) for k, v in data.items()}
        return {k: v for k, v in cleaned.items() if v is not None and v != "" and v != []}
    if isinstance(data, list):
        return [clean(item) for item in data]
    return data


def value_fields(value: Value | None, *, code_only: bool = False) -> dict[str, Any]:
    if value is None:
        return {}
    if value.data_type == "Code" and value.code:
        code = value.code.value if value.code.codelist == REGULATION_TYPE else value.code.uri
        return {"code_value": code} if code_only else {"value_data_type": "Code", "code_value": code}
    if value.data_type in ("LocalizedText", "Text"):
        return {"value_data_type": value.data_type, "text_value": dict(value.text or {})}
    if is_period(value):
        return {}  # no field in the library format: left out, see notes()
    if value.data_type.endswith("Range"):
        return {
            "value_data_type": value.data_type,
            "numeric_range_min": value.number,
            "numeric_range_max": value.number_max,
            "unit": value.unit,
        }
    return {"value_data_type": value.data_type, "numeric_value": value.number, "unit": value.unit}


def is_period(value: Value | None) -> bool:
    return value is not None and value.data_type.startswith("TimePeriod")


def regulation_dict(regulation: Regulation) -> dict[str, Any]:
    return {
        "regulation_code": regulation.type.value,
        **value_fields(regulation.value),
        "additional_information": [
            {"type": info.type.value, **value_fields(info.value, code_only=True)}
            for info in regulation.additional_infos
        ],
        "verbal_regulation_types": [code.value for code in regulation.verbal_types],
    }


def group_dict(proposal: GroupProposal) -> dict[str, Any]:
    return {
        "heading": dict(proposal.title),
        "letter_code": proposal.letter_code,
        "color_code": proposal.color_code,
        "group_number": proposal.group_number,
        "category": proposal.category,
        "geometry": [GEOMETRY[g] for g in proposal.geometry_types if g in GEOMETRY],
        "plan_regulations": [regulation_dict(r) for r in proposal.regulations],
        "plan_propositions": [{"value": dict(rec.text)} for rec in proposal.recommendations],
    }


def template_group_dict(proposal: GroupProposal) -> dict[str, Any]:
    """A group inside a plan object template: as in the group library, without ``geometry``
    (Arho's ``RegulationGroup.into_template_dict`` does not write it)."""
    data = group_dict(proposal)
    data.pop("geometry", None)
    return clean(data)


def template_head(
    underground: str, layer_name: str, name: dict[str, str], description: dict[str, str]
) -> dict[str, Any]:
    """The fields of a plan object template before its groups, in Arho's order
    (``PlanObject.into_template_dict``, commit c7371a6)."""
    return clean(
        {
            "type_of_underground": underground,
            "layer_name": layer_name,
            "name": dict(name) or None,  # an empty text is left out like Arho's None
            "description": dict(description) or None,
        }
    )


def plan_object_library(
    name: str,
    version: int | None,
    description: str,
    plan_objects: list[dict[str, Any]],
    extra: dict[str, Any],
) -> dict[str, Any]:
    """A plan object library (``library_type: plan_object``); ``extra`` are fields kept from a
    file that was read (ADR-0026). The library's own path (``file_path``) is not written."""
    return clean(
        {
            "format_version": FORMAT_VERSION,
            "name": name,
            "version": version,
            "description": description,
            "library_type": PLAN_OBJECT_LIBRARY_TYPE,
            "plan_objects": plan_objects,
            **extra,
        }
    )


def library_groups(project: ConversionProject, *, include_incomplete: bool = False) -> list[GroupProposal]:
    """The groups of the library: regulation groups of plan objects; groups with rule errors
    only with ``include_incomplete``."""
    return [
        unit.proposal
        for unit in exported_units(project)
        if unit.proposal.kind == "kaavakohde" and (include_incomplete or not unit.proposal.results("virhe"))
    ]


def _name(kb: KnowledgeBase | None, uri: str, fallback: str) -> str:
    code = kb.index.by_uri(uri) if kb else None
    return (code.name.get("fi") if code else None) or fallback


def _group_label(proposal: GroupProposal, *, short: bool = False) -> str:
    """``TP Työpaikkojen alue``; ``short``: the letter code, or the title if there is none."""
    title = proposal.title.get("fin") or ""
    if short:
        return proposal.letter_code or title or proposal.key
    return " ".join(x for x in (proposal.letter_code, title) if x) or proposal.key


def left_out(
    project: ConversionProject, *, include_incomplete: bool = False, kb: KnowledgeBase | None = None
) -> list[tuple[GroupProposal, str, str]]:
    """(group, information or regulation, period): periods the library cannot carry."""
    found = []
    for proposal in library_groups(project, include_incomplete=include_incomplete):
        for reg in proposal.regulations:
            items: list[tuple[Regulation | AdditionalInfo, Value | None]] = [(reg, reg.value)]
            items += [(info, info.value) for info in reg.additional_infos]
            for item, value in items:
                if is_period(value):
                    found.append((proposal, _name(kb, item.type.uri, item.type.value), amount_text(value)))
    return found


def notes(
    project: ConversionProject, *, include_incomplete: bool = False, kb: KnowledgeBase | None = None
) -> list[str]:
    """What does not carry over to the library, in plain language (export result, report)."""
    return [
        f"{what}: aikaväli {period} ei siirry Arho-kirjastoon, koska kirjastomuodossa ei ole "
        f"aikavälikenttää; Ryhti-JSONissa se on mukana (ryhmä {_group_label(group)})."
        for group, what, period in left_out(project, include_incomplete=include_incomplete, kb=kb)
    ]


def library(
    project: ConversionProject,
    *,
    name: str | None = None,
    include_incomplete: bool = False,
    kb: KnowledgeBase | None = None,
) -> dict[str, Any]:
    """Library dict. Groups with rule errors are left out unless ``include_incomplete``."""
    groups = [group_dict(p) for p in library_groups(project, include_incomplete=include_incomplete)]
    meta = project.meta
    description = (
        f"Kaavamääräysavustaja {meta.assistant_version} · tietopohja {meta.knowledge_version} · "
        f"{meta.map or 'kaikki kartat'} · sääntöpohjainen muunnos, tarkistamaton"
    )
    periods = left_out(project, include_incomplete=include_incomplete, kb=kb)
    if periods:
        description += (
            " · Aikaväli ei siirry Arho-kirjastoon (kirjastomuodossa ei ole aikavälikenttää); "
            "Ryhti-JSONissa se on mukana: "
            + ", ".join(f"{what} ({_group_label(group, short=True)})" for group, what, _ in periods)
        )
    return clean(
        {
            "format_version": FORMAT_VERSION,
            "name": name or f"{meta.title} (muunnettu)",
            "version": 1,
            "description": description,
            "library_type": LIBRARY_TYPE,
            "plan_regulation_groups": groups,
        }
    )


def dumps(data: dict[str, Any]) -> str:
    # No line folding: the verbal text must stay character by character as in the source.
    return yaml.safe_dump(
        data, sort_keys=False, allow_unicode=True, default_flow_style=False, width=2**31 - 1
    )
