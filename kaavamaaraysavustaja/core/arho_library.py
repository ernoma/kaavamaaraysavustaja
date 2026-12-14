"""Reader of Arho libraries: regulation groups (``regulation_group``) and plan object templates
(``plan_object``, ADR-0026).

The format follows the Arho plugin source (GispoCoding/arho-qgis-plugin, commit
c7371a61b141848494f695c4b16ac83558a126de, 8.12.2026; ``core/template_manager.py`` and
``core/models.py``): a file without ``format_version`` is format 1, whose plan object library
was called ``plan_feature`` with the root ``plan_features``; a newer format than 2 is refused;
the ``library_type`` must be the expected one. This module only reads: what it returns is
written back by :mod:`kaavamaaraysavustaja.exporters.arho_yaml`.

Codes are code values in Arho (``regulation_code: tyopaikkojenAlue``); a code-valued additional
information names a regulation type by its value and other code lists by URI
(``katja_yleiskaava.yaml``). They become :class:`CodeRef` objects with URI and code list version
from the knowledge base (CLAUDE.md rule 3). An unknown code does not stop the reading: it is
reported as a problem (Arho itself refuses the whole library).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from kaavamaaraysavustaja.core.model import (
    AdditionalInfo,
    CodeRef,
    GroupProposal,
    Recommendation,
    Regulation,
    Value,
)
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase
from kaavamaaraysavustaja.knowledge.codelists import (
    ADDITIONAL_INFO_TYPE,
    REGULATION_TYPE,
    VERBAL_REGULATION_TYPE,
)

FORMAT_VERSION = 2
ARHO_SOURCE_COMMIT = "c7371a61b141848494f695c4b16ac83558a126de"
REGULATION_GROUP = "regulation_group"
PLAN_OBJECT = "plan_object"
LIBRARY_TYPES = {REGULATION_GROUP: "kaavamääräysryhmäkirjasto", PLAN_OBJECT: "kaavakohdepohjakirjasto"}
GEOMETRY_FROM_ARHO = {"Alue": "alue", "Viiva": "viiva", "Piste": "piste"}
URI_START = "http://"
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "kaavamaaraysavustaja/arho-kirjasto")

# Fields the assistant's model knows; any other field is kept as it was read (ADR-0026, K-4).
VALUE_KEYS = {
    "value_data_type",
    "numeric_value",
    "numeric_range_min",
    "numeric_range_max",
    "unit",
    "text_value",
    "code_list",
    "code_value",
    "code_title",
}
REGULATION_KEYS = {"regulation_code", "additional_information", "verbal_regulation_types", *VALUE_KEYS}
GROUP_KEYS = {
    "heading",
    "letter_code",
    "color_code",
    "group_number",
    "category",
    "geometry",
    "plan_regulations",
    "plan_propositions",
}
TEMPLATE_KEYS = {"type_of_underground", "layer_name", "name", "description", "regulation_groups"}
LIBRARY_KEYS = {"format_version", "name", "version", "description", "library_type", "file_path"}


class LibraryError(ValueError):
    """The file is not an Arho library this version can read."""


@dataclass
class ReadGroup:
    proposal: GroupProposal
    raw: dict[str, Any]
    problems: list[str] = field(default_factory=list)


def localized(value: Any) -> dict[str, str]:
    """Arho ``read_localized_field_backward_compatible``: a plain string is Finnish."""
    if value is None or value == "":
        return {}
    if isinstance(value, dict):
        return {str(k): str(v) for k, v in value.items() if v is not None}
    return {"fin": str(value)}


def read_file(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise LibraryError(f"Tiedostoa ei voi lukea: {path} ({error})") from error
    return read_text(text)


def read_text(text: str) -> dict[str, Any]:
    """The library data in format 2 (older files upgraded like Arho does)."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise LibraryError(f"Tiedosto ei ole kelvollista YAMLia: {error}") from error
    if not isinstance(data, dict):
        raise LibraryError("Tiedosto ei ole Arhon kirjasto (juuressa ei ole avain–arvo-pareja).")
    return upgrade(data)


def upgrade(data: dict[str, Any]) -> dict[str, Any]:
    version = data.get("format_version", 1)
    if not isinstance(version, int):
        raise LibraryError(f"Kirjaston muoto ({version!r}) ei ole kokonaisluku.")
    if version > FORMAT_VERSION:
        raise LibraryError(
            f"Kirjaston tiedostomuoto {version} on uudempi kuin avustaja tukee ({FORMAT_VERSION})."
        )
    data = dict(data)
    if version < 2:
        if data.get("library_type") == "plan_feature":
            data["library_type"] = PLAN_OBJECT
        if "plan_features" in data:
            data["plan_objects"] = data.pop("plan_features")
    data["format_version"] = FORMAT_VERSION
    return data


def library_type(data: dict[str, Any]) -> str:
    kind = data.get("library_type")
    if kind not in LIBRARY_TYPES:
        raise LibraryError(f"Kirjaston tyyppiä ei löytynyt tai se on tuntematon: {kind!r}.")
    return str(kind)


# --------------------------------------------------------------------------------------
# Codes and values


def code_ref(kb: KnowledgeBase, value: str, codelist: str, problems: list[str], where: str) -> CodeRef:
    """A code value (of ``codelist``) or a URI as :class:`CodeRef`; unknown codes are reported."""
    text = str(value).strip()
    uri = text if text.startswith(URI_START) else kb.uri(codelist, text)
    ref = CodeRef(uri, None)
    ref = CodeRef(uri, kb.codelist_version(ref.codelist) if ref.codelist else None)
    if kb.index.by_uri(uri) is None:
        problems.append(f"{where}: koodia {text} ei ole tietopohjan koodistossa {ref.codelist or codelist}.")
    return ref


def value_from(kb: KnowledgeBase, data: dict[str, Any], problems: list[str], where: str) -> Value | None:
    """``AttributeValue.from_template_dict`` as :class:`Value`."""
    data_type = data.get("value_data_type")
    code = data.get("code_value")
    if code not in (None, "") and data_type in (None, "Code"):
        return Value(
            "Code",
            code=code_ref(kb, str(code), REGULATION_TYPE, problems, where),
            code_title=localized(data.get("code_title")) or None,
        )
    if not data_type:
        return None
    if data_type in ("LocalizedText", "Text"):
        return Value(data_type, text=localized(data.get("text_value")))
    if str(data_type).endswith("Range"):
        return Value(
            data_type,
            number=data.get("numeric_range_min"),
            number_max=data.get("numeric_range_max"),
            unit=data.get("unit"),
        )
    return Value(data_type, number=data.get("numeric_value"), unit=data.get("unit"))


def regulation_from(
    kb: KnowledgeBase, data: dict[str, Any], key: str, problems: list[str], where: str
) -> Regulation:
    code = data.get("regulation_code")
    if not code:
        problems.append(f"{where}: kaavamääräyslaji (regulation_code) puuttuu.")
        code = ""
    infos = []
    for n, item in enumerate(data.get("additional_information") or [], 1):
        info_where = f"{where}, lisätieto {n}"
        item = item if isinstance(item, dict) else {}
        if not item.get("type"):
            problems.append(f"{info_where}: lisätiedon laji (type) puuttuu.")
            continue
        infos.append(
            AdditionalInfo(
                code_ref(kb, str(item["type"]), ADDITIONAL_INFO_TYPE, problems, info_where),
                value_from(kb, item, problems, info_where),
            )
        )
    return Regulation(
        key=key,
        type=code_ref(kb, str(code), REGULATION_TYPE, problems, where),
        value=value_from(kb, data, problems, where),
        additional_infos=infos,
        verbal_types=[
            code_ref(kb, str(v), VERBAL_REGULATION_TYPE, problems, f"{where}, sanallisen määräyksen laji")
            for v in data.get("verbal_regulation_types") or []
        ],
    )


def _sub_key(seed: str, part: str) -> str:
    """A regulation or recommendation key: a UUID like the group key, because Ryhti reads the
    keys as GUIDs (Syke refused ``<group key>/r1`` on 14.12.2026, T-35)."""
    return str(uuid.uuid5(NAMESPACE, f"{seed}/{part}"))


def group_from(kb: KnowledgeBase, data: Any, seed: str, where: str) -> ReadGroup:
    """``RegulationGroup.from_template_dict`` as :class:`GroupProposal` (kind ``kaavakohde``)."""
    problems: list[str] = []
    raw = data if isinstance(data, dict) else {}
    if not isinstance(data, dict):
        problems.append(f"{where}: ryhmä ei ole avain–arvo-pareja.")
    key = str(uuid.uuid5(NAMESPACE, seed))
    title = localized(raw.get("heading"))
    label = " ".join(x for x in (raw.get("letter_code"), title.get("fin")) if x) or where
    regulations = [
        regulation_from(
            kb,
            item if isinstance(item, dict) else {},
            _sub_key(seed, f"r{n}"),
            problems,
            f"{label}, määräys {n}",
        )
        for n, item in enumerate(raw.get("plan_regulations") or [], 1)
    ]
    recommendations = [
        Recommendation(
            _sub_key(seed, f"s{n}"), localized((item or {}).get("value") if isinstance(item, dict) else item)
        )
        for n, item in enumerate(raw.get("plan_propositions") or [], 1)
    ]
    proposal = GroupProposal(
        key=key,
        kind="kaavakohde",
        title=title,
        letter_code=raw.get("letter_code") or None,
        geometry_types=[GEOMETRY_FROM_ARHO[g] for g in raw.get("geometry") or [] if g in GEOMETRY_FROM_ARHO],
        category=raw.get("category") or None,
        group_number=raw.get("group_number"),
        color_code=raw.get("color_code") or None,
        regulations=regulations,
        recommendations=recommendations,
        confidence_basis="Luettu Arhon kirjastosta; ei muunnettu (ADR-0026).",
    )
    return ReadGroup(proposal, raw, problems)


def unknown_keys(data: dict[str, Any], known: set[str]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if k not in known}
