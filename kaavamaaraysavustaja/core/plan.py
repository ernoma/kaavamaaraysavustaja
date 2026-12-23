"""A plan from spatial data (ADR-0025, plan chapters 4.1–4.6).

The plan objects of the layers are grouped into regulation groups by the key *(feature type,
normalized title, normalized text)*; each group is one source unit that the present conversion
turns into a regulation group. Texts that differ only a little (e.g. a missing full stop) are
separate groups by default, and the user is always asked whether to merge them (question K16,
K-4). The feature type sets what Ryhti and Arho require of the group: a main use for an area
reservation, the information *osa-alue* for a sub-area (added and told, K-5), neither for a line
or a point. Keys are ``uuid5`` so that the same data gives the same keys (Arho's re-import
replaces the plan).

QGIS-free: the geometries come as GeoJSON dictionaries (from :mod:`gpkg` on the command line,
from the QGIS part in the dock). No coordinate transformation and no topology here.
"""

from __future__ import annotations

import copy
import dataclasses
import difflib
import hashlib
import os
import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import yaml

from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core import gpkg, html_text, main_use, match, themes
from kaavamaaraysavustaja.core.ingest import single_unit
from kaavamaaraysavustaja.core.model import (
    FEATURE_TYPES,
    AdditionalInfo,
    BoundarySource,
    CodeRef,
    ConversionProject,
    Decision,
    FeatureCopy,
    InterpretationQuestion,
    LayerSource,
    PlanFeature,
    PlanInfo,
    PlanSource,
    QuestionOption,
    Rationale,
    SourceDocument,
    SourceUnit,
    ThemeBoundary,
    ThemeSource,
    UserVersion,
    group_name,
    themes_of,
    unit_name,
)
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase
from kaavamaaraysavustaja.knowledge.codelists import ADDITIONAL_INFO_TYPE, Code, CodelistIndex

PLAN_TYPE = "RY_Kaavalaji"
MERGE_QUESTION = "K16"  # Yhdistetäänkö lähes samat? (K-4)
# The merger's questions when theme projects are merged (ADR-0028 part T3, core/merge.py): two
# conversions of the same regulation (K-16 b) and the same theme in two projects. Their answers are
# in the decision log but not answers to questions of the groups, so the conversion skips them.
MERGE_GROUP = "KY"
MERGE_THEME = "KT"
MERGE_KINDS = (MERGE_GROUP, MERGE_THEME)
MAIN_USE, SUB_AREA = edit_log.MAIN_USE, edit_log.SUB_AREA
GEOMETRY_OF_TYPE = {"aluevaraus": "alue", "osa-alue": "alue", "viiva": "viiva", "piste": "piste"}
GEOJSON_TYPES = {
    "alue": ("Polygon", "MultiPolygon"),
    "viiva": ("LineString", "MultiLineString"),
    "piste": ("Point", "MultiPoint"),
}
LAYER_GEOMETRY = {
    "POLYGON": "alue",
    "LINESTRING": "viiva",
    "POINT": "piste",
    "CURVE": "viiva",
    "SURFACE": "alue",
}
TYPE_TEXT = {"aluevaraus": "aluevaraus", "osa-alue": "osa-alue", "viiva": "viiva", "piste": "piste"}
KEY_ROOT = "kaavamaaraysavustaja/kaava/"
# Near-same texts: the same letters and digits, or a small edit (ratio and changed characters).
NEAR_RATIO = 0.95
NEAR_MAX_CHANGED = 20

BOUNDARY_FIELDS = {
    "tiedosto",
    "taso",
    "nimikentta",
    "numerokentta",
    "yleismaaraysotsikkokentta",
    "yleismaaraystekstikentta",
}
# The title of the general regulation group when the boundary gives none (K-3).
GENERAL_TITLE = "Yleismääräykset"
LAYER_FIELDS = {
    "tiedosto",
    "taso",
    "kohdetyyppi",
    "otsikkokentta",
    "tekstikentta",
    "kirjaintunnuskentta",
    "nimikentta",
    "kuvauskentta",
    "taustakuvauskentta",
}
PLAN_FIELDS = {
    "nimi",
    "numero",
    "kaavataso",
    "kaavalaji",
    "elinkaari",
    "mittakaava",
    "kuvaus",
    "kunta",
    "srid",
    "oikeusvaikutteisuus",
}
SETTINGS_FIELDS = {
    "versio",
    "aluerajaus",
    "kohdetasot",
    "teemat",
    "kentat",
    "paateema",
    "teemaprojekti",
    "kaava",
    "ratkaisut",
    "linjaukset",
    "kirjaintunnukset",
    "ulos",
}
# Settings version 2 (ADR-0028, K-11): themes with their layers and roles, common fields.
SETTINGS_VERSION = 2
THEME_FIELDS = {"nimi", "kansalliset_teemat", "tasot"}
THEME_LAYER_FIELDS = (BOUNDARY_FIELDS | LAYER_FIELDS | {"rooli"}) - {"kohdetyyppi"}
COMMON_FIELDS = (
    "otsikkokentta",
    "tekstikentta",
    "kirjaintunnuskentta",
    "nimikentta",
    "taustakuvauskentta",
)
# The title of a theme's general regulation group when its boundary gives none (K-7).
GENERAL_THEME_TITLE = "Yleismääräykset: {theme}"
# The parts of a settings file that can be imported one by one (T-28 H4), in the order shown.
SETTINGS_PARTS = ("tasot", "kaava", "linjaukset", "ratkaisut", "kirjaintunnukset")
SETTINGS_PART_LABELS = {
    "tasot": "Tasot ja kentät",
    "kaava": "Kaavan tiedot",
    "linjaukset": "Linjaukset",
    "ratkaisut": "Ratkaisut (myös lähes samojen tekstien yhdistäminen)",
    "kirjaintunnukset": "Kirjaintunnukset",
}


class PlanError(ValueError):
    """The settings or the data cannot make a plan (shown to the user)."""


# --------------------------------------------------------------------------------------
# Input


@dataclass
class SourceFeature:
    """A feature of a layer as the core gets it (GeoJSON in ``srid``)."""

    layer: str
    fid: int | str
    feature_type: str
    geometry: dict[str, Any]
    srid: str
    title: str | None
    text: str | None = None
    letter_code: str | None = None
    name: str | None = None
    description: str | None = None
    background: str | None = None  # shown only in the panel (ADR-0032, part B)
    had_z: bool = False
    theme: str = ""  # the source theme (ADR-0028); "" = one-theme data
    copies: list[SourceFeature] = field(default_factory=list)  # set by build (canonical source)
    # A letter code field that may have other texts too (ADR-0035 part D): the field and its value;
    # ``letter_codes_of_text`` sets ``letter_code`` from it.
    code_field: str = ""
    code_text: str | None = None


@dataclass
class Boundary:
    name: str | None
    number: str | None
    geometry: dict[str, Any] | None
    srid: str
    had_z: bool = False
    general_title: str | None = None  # the general regulations of the plan (K-1)
    general_text: str | None = None


@dataclass
class SourceData:
    boundary: Boundary | None
    features: list[SourceFeature]
    warnings: list[str] = field(default_factory=list)
    sha256: str | None = None  # of the layer files
    # The boundary of each named source theme (ADR-0028); empty = ``boundary`` is the only one.
    boundaries: dict[str, Boundary] = field(default_factory=dict)


@dataclass
class PlanSettings:
    """``kma kaava`` settings (YAML): the layers, the plan information, decisions and policies."""

    source: PlanSource
    plan: dict[str, Any] = field(default_factory=dict)
    decisions: list[Decision] = field(default_factory=list)
    overrides: dict[str, str] = field(default_factory=dict)
    out: str | None = None
    path: Path | None = None
    # Letter codes by title for groups that get none from the data (no letter code field).
    letter_codes: dict[str, str] = field(default_factory=dict)
    # The titles as written (folded → original), so that an exported file has the user's titles.
    headings: dict[str, str] = field(default_factory=dict)
    # The parts present in the file read (SETTINGS_PARTS); not saved.
    parts: tuple[str, ...] = ()
    # Letter codes of imported settings (folded title → code): suggestions (H3 source b, T-28 H4).
    imported_letter_codes: dict[str, str] = field(default_factory=dict)
    imported_from: str = ""  # the name of the file they came from


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text.strip() else None


def _chosen(data: dict[str, Any], key: str) -> str | None:
    """A field that may be left out on purpose: missing → ``None`` (guessed), empty → ``""``."""
    if key not in data:
        return None
    return _text(data[key]) or ""


def _unknown(section: str, data: dict[str, Any], known: set[str]) -> None:
    unknown = sorted(set(data) - known)
    if unknown:
        raise PlanError(f"{section}: tuntemattomat kentät {', '.join(unknown)}")


def load_settings(path: Path) -> PlanSettings:
    """Read the settings file of ``kma kaava``; file paths are relative to it. The boundary and
    the layers are required."""
    return _read_settings(path, partial=False)


def settings_from_yaml(path: Path) -> PlanSettings:
    """Read a settings file to import (*Tuo asetukset…*, T-28 H4): as :func:`load_settings`, but
    a part of the file is enough, e.g. only the letter codes or the decisions of another plan."""
    return _read_settings(path, partial=True)


def settings_from_file(path: Path | str) -> PlanSettings:
    """*Avaa… → vain kaavan asetukset* (ADR-0030 3.12): a settings file, or the settings of a saved
    project (``.kma.json`` or a recovery file) read as if they were exported to a file beside it,
    so that the same parts can be chosen."""
    path = Path(path)
    if path.suffix.lower() in SETTINGS_SUFFIXES:
        return settings_from_yaml(path)
    from kaavamaaraysavustaja.core import recovery

    try:
        project = recovery.load_project_file(path)
    except (OSError, ValueError, recovery.RecoveryError) as error:
        raise PlanError(f"Projektia ei voi lukea: {error}") from error
    settings = settings_from_project(project)
    text = settings_to_yaml(
        settings,
        list(project.decisions),
        settings.overrides,
        path,
        project=project if project.plan is not None else None,
    )
    return _read_settings(path, partial=True, text=text)


def _read_settings(path: Path, *, partial: bool, text: str | None = None) -> PlanSettings:
    """``text``: the settings as YAML, read as if from ``path`` (relative paths)."""
    path = Path(path)
    if text is None and not path.exists():
        raise PlanError(f"Asetustiedostoa ei löydy: {path}")
    try:
        data = yaml.safe_load(text if text is not None else path.read_text(encoding="utf-8-sig")) or {}
    except yaml.YAMLError as error:
        raise PlanError(f"Asetustiedosto ei ole kelvollista YAMLia: {error}") from error
    if not isinstance(data, dict):
        raise PlanError("Asetustiedoston on oltava YAML-sanakirja.")
    _unknown("asetukset", data, SETTINGS_FIELDS)
    base = path.resolve().parent

    def resolve(value: Any, where: str) -> str:
        if not value:
            raise PlanError(f"{where}: tiedosto puuttuu")
        if is_database_source(str(value)):  # a database layer: no file to resolve
            return str(value)
        candidate = Path(str(value))
        return str((candidate if candidate.is_absolute() else base / candidate).resolve())

    try:
        version = int(data.get("versio") or 1)
    except (TypeError, ValueError) as error:
        raise PlanError(f"versio: 1 tai {SETTINGS_VERSION}; saatiin {data.get('versio')!r}") from error
    if version not in (1, SETTINGS_VERSION):
        raise PlanError(f"Asetustiedoston versio {version} ei ole tuettu (1 tai {SETTINGS_VERSION}).")
    if version == SETTINGS_VERSION:
        for old in ("aluerajaus", "kohdetasot"):
            if old in data:
                raise PlanError(f"{old}: versiossa {SETTINGS_VERSION} tasot annetaan teemoittain (teemat).")
        source = _read_themes(data, resolve, partial)
    else:
        for new in ("teemat", "kentat", "paateema", "teemaprojekti"):
            if new in data:
                raise PlanError(f"{new}: vain asetustiedoston versiossa {SETTINGS_VERSION} (versio: 2).")
        source = _read_layers_v1(data, resolve, partial)
    # A theme project (ADR-0028 K-19): a part of the plan, its export is a theme extract.
    source.theme_project = bool(data.get("teemaprojekti"))
    return _read_rest(data, resolve, partial, source, path)


def _read_layers_v1(data: dict[str, Any], resolve, partial: bool) -> PlanSource:
    """Version 1: one boundary and the layers with their feature types (one theme, K-11)."""
    boundary_data = data.get("aluerajaus")
    boundary = None
    if boundary_data is not None or not partial:
        if not isinstance(boundary_data, dict):
            raise PlanError("aluerajaus puuttuu (tiedosto, nimikentta, numerokentta)")
        _unknown("aluerajaus", boundary_data, BOUNDARY_FIELDS)
        boundary = BoundarySource(
            path=resolve(boundary_data.get("tiedosto"), "aluerajaus"),
            layer=_text(boundary_data.get("taso")),
            name_field=_text(boundary_data.get("nimikentta")),
            number_field=_text(boundary_data.get("numerokentta")),
            general_title_field=_chosen(boundary_data, "yleismaaraysotsikkokentta"),
            general_text_field=_chosen(boundary_data, "yleismaaraystekstikentta"),
        )
    layers = []
    items = data.get("kohdetasot")
    if partial and items is None:
        items = []
    elif not isinstance(items, list) or not items:
        raise PlanError("kohdetasot puuttuvat (vähintään yksi taso)")
    for n, item in enumerate(items, 1):
        where = f"kohdetasot[{n}]"
        if not isinstance(item, dict):
            raise PlanError(f"{where} ei ole sanakirja")
        _unknown(where, item, LAYER_FIELDS)
        feature_type = str(item.get("kohdetyyppi") or "")
        if feature_type and feature_type not in FEATURE_TYPES:
            raise PlanError(f"{where}: kohdetyyppi on {', '.join(FEATURE_TYPES)}; saatiin {feature_type!r}")
        layers.append(
            LayerSource(
                path=resolve(item.get("tiedosto"), where),
                layer=_text(item.get("taso")),
                feature_type=feature_type,
                title_field=str(item.get("otsikkokentta") or ""),
                text_field=_text(item.get("tekstikentta")),
                letter_code_field=_text(item.get("kirjaintunnuskentta")),
                name_field=_chosen(item, "nimikentta"),
                description_field=_text(item.get("kuvauskentta")),
                background_field=_chosen(item, "taustakuvauskentta"),
            )
        )
    return PlanSource(boundary, layers)


def _role_words() -> dict[str, list[str]]:
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    global _ROLE_WORDS
    if _ROLE_WORDS is None:
        _ROLE_WORDS = themes.role_words(KnowledgeBase.load())
    return _ROLE_WORDS


def _field_names() -> dict[str, list[str]]:
    """The names of the fields recognized as a whole (``kaava.kenttien_nimet`` of the rules)."""
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    global _FIELD_NAMES
    if _FIELD_NAMES is None:
        data = ((KnowledgeBase.load().rules or {}).get("kaava") or {}).get("kenttien_nimet") or {}
        _FIELD_NAMES = {key: [match.fold(n) for n in names or []] for key, names in data.items()}
    return _FIELD_NAMES


_FIELD_NAMES: dict[str, list[str]] | None = None
_ROLE_WORDS: dict[str, list[str]] | None = None


def _national_code(value: Any, where: str) -> CodeRef:
    """``01``, a code URI or ``kaavoitusteema/01``; the code list version is set in :func:`build`."""
    text = str(value).strip()
    if not text:
        raise PlanError(f"{where}: tyhjä kansallinen kaavoitusteema")
    if text.startswith("http"):
        if not text.startswith(themes.PLANNING_THEME_URI + "/code/"):
            raise PlanError(f"{where}: {text} ei ole koodiston {themes.PLANNING_THEMES} koodi")
        return CodeRef(text)
    return CodeRef(f"{themes.PLANNING_THEME_URI}/code/{text.rsplit('/', 1)[-1]}")


def _read_themes(data: dict[str, Any], resolve, partial: bool) -> PlanSource:
    """Version 2 (ADR-0028): the themes with their layers. The role of a layer is given
    (``rooli``) or recognized from its name (``taso`` or the file name; ``kaava.tasoroolit``).
    The common fields (``kentat``) apply to every layer that does not give its own."""
    common = data.get("kentat") or {}
    if not isinstance(common, dict):
        raise PlanError(f"kentat: sanakirja ({', '.join(COMMON_FIELDS)})")
    _unknown("kentat", common, set(COMMON_FIELDS))
    items = data.get("teemat")
    if partial and items is None:
        return PlanSource()
    if not isinstance(items, list) or not items:
        raise PlanError("teemat puuttuvat (vähintään yksi teema tasoineen)")
    found: list[ThemeSource] = []
    layer_names: dict[str, str] = {}
    for n, item in enumerate(items, 1):
        where = f"teemat[{n}]"
        if not isinstance(item, dict):
            raise PlanError(f"{where} ei ole sanakirja")
        _unknown(where, item, THEME_FIELDS)
        name = " ".join(str(item.get("nimi") or "").split())
        if not name and len(items) > 1:
            raise PlanError(f"{where}: teeman nimi (nimi) puuttuu")
        if any(t.name.casefold() == name.casefold() for t in found):
            raise PlanError(f"{where}: teema {name} on jo annettu")
        codes = item.get("kansalliset_teemat") or []
        if not isinstance(codes, list):
            raise PlanError(f"{where}: kansalliset_teemat on luettelo koodeja (esim. 01 tai koodin URI)")
        theme = ThemeSource(name, [_national_code(c, f"{where}.kansalliset_teemat") for c in codes])
        layers = item.get("tasot")
        if not isinstance(layers, list) or not layers:
            raise PlanError(f"{where}: tasot puuttuvat (rajaus ja vähintään yksi kohdetaso)")
        for m, layer in enumerate(layers, 1):
            at = f"{where}.tasot[{m}]"
            if not isinstance(layer, dict):
                raise PlanError(f"{at} ei ole sanakirja")
            _unknown(at, layer, THEME_LAYER_FIELDS)
            file = resolve(layer.get("tiedosto"), at)
            layer_name = _text(layer.get("taso"))
            label = layer_name or Path(file).stem
            role = str(layer.get("rooli") or "")
            if role and role not in themes.ROLES:
                raise PlanError(f"{at}: rooli on {', '.join(themes.ROLES)}; saatiin {role!r}")
            role = role or themes.guess_role(label, _role_words())
            if not role:
                raise PlanError(
                    f"{at}: tason {label} roolia ei tunnistettu nimestä. Anna rooli ({', '.join(themes.ROLES)})."
                )
            key = label.casefold()
            if key in layer_names:
                raise PlanError(f"{at}: taso {label} on jo teemalla {layer_names[key] or 'ensimmäinen'}")
            layer_names[key] = name
            if role == themes.BOUNDARY_ROLE:
                extra = set(layer) - BOUNDARY_FIELDS - {"rooli"}
                if extra:
                    raise PlanError(f"{at}: rajaustasolla ei ole kenttiä {', '.join(sorted(extra))}")
                if theme.boundary is not None:
                    raise PlanError(f"{at}: teemalla {name or ''} on jo rajaustaso".replace("  ", " "))
                theme.boundary = BoundarySource(
                    path=file,
                    layer=layer_name,
                    name_field=_text(layer.get("nimikentta")),
                    number_field=_text(layer.get("numerokentta")),
                    general_title_field=_chosen(layer, "yleismaaraysotsikkokentta"),
                    general_text_field=_chosen(layer, "yleismaaraystekstikentta"),
                )
                continue
            for boundary_only in ("numerokentta", "yleismaaraysotsikkokentta", "yleismaaraystekstikentta"):
                if boundary_only in layer:
                    raise PlanError(f"{at}: {boundary_only} on vain rajaustasolla")

            def field_of(key: str, layer: dict[str, Any] = layer) -> str | None:
                return _text(layer.get(key)) if key in layer else _text(common.get(key))

            def chosen_field(key: str, layer: dict[str, Any] = layer) -> str | None:
                return _chosen(layer if key in layer else common, key)

            theme.layers.append(
                LayerSource(
                    path=file,
                    layer=layer_name,
                    feature_type=themes.ROLE_FEATURE_TYPE[role],
                    title_field=field_of("otsikkokentta") or "",
                    text_field=field_of("tekstikentta"),
                    letter_code_field=field_of("kirjaintunnuskentta"),
                    name_field=chosen_field("nimikentta"),
                    description_field=_text(layer.get("kuvauskentta")),
                    role=role,
                    background_field=chosen_field("taustakuvauskentta"),
                )
            )
        found.append(theme)
    main = " ".join(str(data.get("paateema") or "").split())
    if main and main not in {t.name for t in found}:
        raise PlanError(f"paateema: teemaa {main} ei ole (teemat: {', '.join(t.name for t in found)})")
    if len(found) == 1 and not found[0].name and not found[0].national_themes:
        # One unnamed theme is the one-theme data of version 1 (K-11): the same as reading it.
        for layer in found[0].layers:
            layer.role = ""
        return PlanSource(found[0].boundary, found[0].layers)
    return PlanSource(themes=found, main_theme=main)


def _read_rest(data: dict[str, Any], resolve, partial: bool, source: PlanSource, path: Path) -> PlanSettings:
    from kaavamaaraysavustaja.core import decisions as decision_log

    plan = data.get("kaava") or {}
    if not isinstance(plan, dict):
        raise PlanError("kaava: sanakirja (kaavalaji, mittakaava …)")
    _unknown("kaava", plan, PLAN_FIELDS)
    try:
        decisions = decision_log.parse_decisions(data.get("ratkaisut"))
    except decision_log.DecisionError as error:
        raise PlanError(str(error)) from error
    policies = data.get("linjaukset") or {}
    if not isinstance(policies, dict):
        raise PlanError("linjaukset: sanakirja linjaus → vaihtoehto (esim. L-03: kappaleittain)")
    overrides = {str(k): str(v) for k, v in policies.items()}
    out = resolve(data["ulos"], "ulos") if data.get("ulos") else None
    raw_codes = data.get("kirjaintunnukset") or {}
    if not isinstance(raw_codes, dict):
        raise PlanError("kirjaintunnukset: sanakirja otsikko → kirjaintunnus")
    raw_codes = {str(k): str(v).strip() for k, v in raw_codes.items() if v is not None and str(v).strip()}
    letter_codes = {fold_key(k): v for k, v in raw_codes.items()}
    headings = {fold_key(k): k for k in raw_codes}
    present = {
        "tasot": bool(themes_of(source)),
        "kaava": bool(plan),
        "linjaukset": bool(overrides),
        "ratkaisut": bool(decisions),
        "kirjaintunnukset": bool(letter_codes),
    }
    parts = tuple(p for p in SETTINGS_PARTS if present[p])
    if partial and not parts:
        raise PlanError(
            "Tiedostossa ei ole tuotavia asetuksia (tasot, kaava, linjaukset, ratkaisut tai kirjaintunnukset)."
        )
    return PlanSettings(
        source,
        plan,
        decisions,
        overrides,
        out,
        path,
        letter_codes,
        headings=headings,
        parts=parts,
    )


def is_description_field(column: str | None) -> bool:
    """A field of a description, which is not legally binding (``kuvaus_teksti``)."""
    return "kuvaus" in match.fold(column or "")


def description_as_text(theme_list: list[ThemeSource]) -> list[str]:
    """Notes on layers whose regulation text is taken from a description field (ADR-0032 V-3)."""
    return [
        f"Tason {layer.layer or Path(layer.path).stem} kaavamääräyksen teksti otetaan kentästä {layer.text_field}. "
        "Kuvaus ei ole oikeudellisesti sitova: tarkista kenttä (1 Teemat, Kentät…)."
        for theme in theme_list
        for layer in theme.layers
        if is_description_field(layer.text_field)
    ]


def guess_fields(columns: list[str]) -> dict[str, str]:
    """Default fields: the title has *otsikko* in its name, the text *teksti* or *maarays*, the
    letter code *kirjaintunnus* or a field whose texts have letter codes among others
    (``karttamerkinta_teksti``), which is never the text (ADR-0035). The name of the object and the background description are
    recognized only from the whole field name (``kaava.kenttien_nimet`` of the rules), and a
    description (``kuvaus_teksti``) is never the regulation text (ADR-0032)."""
    found: dict[str, str] = {}
    names = _field_names()
    mixed = names.get("kirjaintunnus", [])
    folded = [
        (c, match.fold(c)) for c in columns if not is_description_field(c) and match.fold(c) not in mixed
    ]
    title = next((c for c, f in folded if "otsikko" in f), None)
    if title:
        found["title"] = title
    text = next((c for c, f in folded if "teksti" in f and c != title), None)
    text = text or next((c for c, f in folded if "maarays" in f and c != title), None)
    if text:
        found["text"] = text
    code = next((c for c, f in folded if "kirjaintunnus" in f and c not in (title, text)), None)
    code = code or next((c for wanted in mixed for c in columns if match.fold(c) == wanted), None)
    if code:
        found["letter_code"] = code
    for key, wanted in (("name", "kohteen_nimi"), ("background", "taustakuvaus")):
        field_name = next((c for c in columns if match.fold(c) in names.get(wanted, [])), None)
        if field_name and field_name not in found.values():
            found[key] = field_name
    return found


# Layer names that suggest sub-areas (osa-alue) on an area layer; otherwise area reservation.
SUB_AREA_NAMES = ("osa-alue", "osa_alue", "osaalue", "taydentav", "osa-alueet")


def guess_feature_type(geometry: str | None, layer_name: str = "") -> str:
    """The default feature type of a layer: from its geometry; an area layer is an area
    reservation unless its name suggests sub-areas (*täydentävät aluekohteet*, *osa-alueet*)."""
    if geometry == "alue":
        folded = match.fold(layer_name)
        return "osa-alue" if any(name in folded for name in SUB_AREA_NAMES) else "aluevaraus"
    return {"viiva": "viiva", "piste": "piste"}.get(geometry or "", "")


def feature_types_for(geometry: str | None) -> list[str]:
    """The feature types a layer of this geometry can have (aluevaraus and osa-alue for areas)."""
    return [t for t in FEATURE_TYPES if GEOMETRY_OF_TYPE[t] == geometry]


def layer_geometry(kind: str) -> str | None:
    """``MULTIPOLYGON`` → ``alue`` (the geometry kinds of GeoPackage and QGIS)."""
    kind = kind.upper().removeprefix("MULTI")
    return LAYER_GEOMETRY.get(kind)


_layer_geometry = layer_geometry


GENERAL_FIELD_STEM = "yleismaaray"  # yleismääräys, yleismääräykset


def guess_general_fields(columns: list[str]) -> dict[str, str]:
    """The general regulation fields of the boundary from their names (K-4): *yleismääräys* and
    *otsikko* → the title; *yleismääräys* and *teksti* (or another *yleismääräys* field) → the
    text."""
    found: dict[str, str] = {}

    def plain(name: str) -> str:
        return match.fold(name).replace("ä", "a").replace("ö", "o")

    folded = [(c, plain(c)) for c in columns if GENERAL_FIELD_STEM in plain(c)]
    title = next((c for c, f in folded if "otsikko" in f), None)
    if title:
        found["title"] = title
    text = next((c for c, f in folded if "teksti" in f and c != title), None)
    text = text or next((c for c, f in folded if c != title), None)
    if text:
        found["text"] = text
    return found


def check_boundary(
    source: BoundarySource, name: str, geometry: str | None, columns: list[str], count: int
) -> list[str]:
    """The boundary layer: an area with one feature (or one chosen) and its fields. The general
    regulation fields not chosen (``None``) are guessed from their names; returns what was
    guessed (K-4)."""
    if count != 1:
        raise PlanError(
            f"Aluerajaustasolla {name} on oltava yksi kohde; nyt {count}. Valitse kartalta yksi kohde, jos "
            "tasolla on useita."
        )
    notes = []
    guessed = guess_general_fields(columns)
    if source.general_text_field is None and "text" in guessed:
        source.general_text_field = guessed["text"]
        notes.append(
            f"Aluerajaustason {name} yleismääräysten tekstikenttä: {source.general_text_field} (päätelty nimestä)."
        )
    if source.general_title_field is None and source.general_text_field and "title" in guessed:
        source.general_title_field = guessed["title"]
        notes.append(
            f"Aluerajaustason {name} yleismääräysten otsikkokenttä: {source.general_title_field} "
            "(päätelty nimestä)."
        )
    for wanted in (
        source.name_field,
        source.number_field,
        source.general_title_field,
        source.general_text_field,
    ):
        if wanted and wanted not in columns:
            raise PlanError(f"Aluerajaustasolla {name} ei ole kenttää {wanted}.")
    if geometry != "alue":
        raise PlanError(f"Aluerajaustason {name} geometrian on oltava alue; nyt {geometry or 'tuntematon'}.")
    return notes


def boundary_of(
    source: BoundarySource,
    attributes: dict[str, Any],
    geometry: dict[str, Any] | None,
    srid: str,
    had_z: bool,
) -> Boundary:
    def value(field_name: str | None) -> str | None:
        return _text(attributes.get(field_name)) if field_name else None

    return Boundary(
        name=value(source.name_field),
        number=value(source.number_field),
        geometry=geometry,
        srid=srid,
        had_z=had_z,
        general_title=value(source.general_title_field),
        general_text=value(source.general_text_field),
    )


def prepare_layer(
    layer_source: LayerSource, name: str, geometry: str | None, columns: list[str], warnings: list[str]
) -> None:
    """Check a layer of plan objects and fill its defaults (feature type, title and text field)."""
    if not layer_source.feature_type:
        layer_source.feature_type = guess_feature_type(geometry, name)
        if geometry == "alue":
            warnings.append(
                f"Tasolle {name} ei annettu kohdetyyppiä: oletuksena {layer_source.feature_type} (aluevaraus "
                "tai osa-alue; osa-alue, jos kohteet ovat aluevarausten päällä)."
            )
    if geometry != GEOMETRY_OF_TYPE.get(layer_source.feature_type):
        raise PlanError(
            f"Tason {name} geometria on {geometry or 'tuntematon'}, mutta kohdetyyppi on "
            f"{layer_source.feature_type or '–'}."
        )
    guessed = guess_fields(columns)
    layer_source.title_field = layer_source.title_field or guessed.get("title", "")
    if not layer_source.title_field:
        raise PlanError(f"Tasolta {name} puuttuu kaavamääräyksen otsikon kenttä (otsikkokentta).")
    if layer_source.text_field is None and "text" in guessed:
        layer_source.text_field = guessed["text"]
        warnings.append(f"Tason {name} tekstikenttä: {guessed['text']} (päätelty nimestä).")
    if layer_source.name_field is None and "name" in guessed:
        layer_source.name_field = guessed["name"]
        warnings.append(f"Tason {name} kohteiden nimet: {guessed['name']} (päätelty nimestä).")
    if layer_source.background_field is None and "background" in guessed:
        layer_source.background_field = guessed["background"]
    for wanted in (
        layer_source.title_field,
        layer_source.text_field,
        layer_source.letter_code_field,
        layer_source.name_field,
        layer_source.description_field,
        layer_source.background_field,
    ):
        if wanted and wanted not in columns:
            raise PlanError(f"Tasolla {name} ei ole kenttää {wanted}.")
    layer_source.layer = layer_source.layer or name


def source_feature(
    layer_source: LayerSource,
    name: str,
    fid: int | str,
    attributes: dict[str, Any],
    geometry: dict[str, Any],
    srid: str,
    had_z: bool,
) -> SourceFeature:
    def value(field_name: str | None) -> str | None:
        return _text(attributes.get(field_name)) if field_name else None

    code_field, letter_code = layer_source.letter_code_field, value(layer_source.letter_code_field)
    mixed = bool(code_field) and not is_letter_code_field(code_field)
    return SourceFeature(
        layer=name,
        fid=fid,
        feature_type=layer_source.feature_type,
        geometry=geometry,
        srid=srid,
        title=value(layer_source.title_field),
        text=value(layer_source.text_field),
        letter_code=None if mixed else letter_code,
        code_field=code_field if mixed else "",
        code_text=letter_code if mixed else None,
        name=value(layer_source.name_field),
        description=value(layer_source.description_field),
        background=value(layer_source.background_field),
        had_z=had_z,
    )


def is_letter_code_field(name: str) -> bool:
    """A field of letter codes only (*kirjaintunnus*): its values are used as they are."""
    return "tunnus" in match.fold(name)


_LETTERS = "A-Za-zÅÄÖåäö"
_CODE_SHAPE = re.compile(
    rf"/?[{_LETTERS}]+\d{{0,3}}(?:[/+-](?:[{_LETTERS}]+\d{{0,3}}|\d{{1,3}}))*(?:\([{_LETTERS}\d]{{1,6}}\))?"
)


def known_letter_codes(kb: KnowledgeBase) -> set[str]:
    """The letter codes of the code list and of the standard regulation list (annex 4)."""
    known = {c.short_name for c in kb.index.usable_codes("RY_Kaavamaarayslaji") if c.short_name}
    known |= {row["kirjaintunnus"] for rows in kb.annex.values() for row in rows if row.get("kirjaintunnus")}
    return known


def letter_code_from_text(kb: KnowledgeBase, value: str | None, known: set[str] | None = None) -> str | None:
    """The value of a text field when it is a letter code (``AP``, ``A/V``, ``c-1``), else None: a
    word (*Länsi*) and a name (*VOIMALINJAN YHTEYSTARVE*) are not (ADR-0035 K-1). Letters are
    those of a known code, or at most two, or three capitals."""
    text = " ".join((value or "").split())
    known = known_letter_codes(kb) if known is None else known
    if text in known:
        return text
    if not text or not _CODE_SHAPE.fullmatch(text):
        return None
    parts = re.findall(rf"[{_LETTERS}]+", text.split("(")[0])
    fits = all(p in known or len(p) <= 2 or (len(p) == 3 and p.isupper()) for p in parts)
    return text if fits else None


def letter_codes_of_text(kb: KnowledgeBase, features: list[SourceFeature]) -> list[str]:
    """Set the letter codes from the fields that may have other texts too; returns the data notes.

    Most values are empty: an object without a code gets the one of the same regulation (type,
    title and text), so that the regulation stays one group. Two codes are not guessed between."""
    mixed = [f for f in features if f.code_field]
    if not mixed:
        return []
    known = known_letter_codes(kb)

    def same(f: SourceFeature) -> tuple[str, str, str]:
        return (f.feature_type, fold_key(f.title), fold_key(f.text))

    codes: dict[tuple[str, str, str], list[str]] = {}
    read: dict[tuple[str, str], int] = {}
    others: dict[tuple[str, str], list[str]] = {}
    for f in mixed:
        f.letter_code = letter_code_from_text(kb, f.code_text, known)
        where = (f.layer, f.code_field)
        if f.letter_code:
            read[where] = read.get(where, 0) + 1
        elif f.code_text:
            others.setdefault(where, []).append(" ".join(f.code_text.split()))
    for f in features:
        if f.letter_code and f.letter_code not in codes.setdefault(same(f), []):
            codes[same(f)].append(f.letter_code)
    for f in mixed:
        found = codes.get(same(f), [])
        if f.letter_code is None and len(found) == 1:
            f.letter_code = found[0]
    notes = []
    for layer, name in dict.fromkeys([*read, *others]):
        note = f"Tason {layer} kentästä {name} luettiin kirjaintunnus {read.get((layer, name), 0)} kohteelle."
        texts = others.get((layer, name), [])
        if texts:
            example = texts[0] if len(texts[0]) <= 60 else texts[0][:59] + "…"
            what = "1 arvo ei ole tunnus" if len(texts) == 1 else f"{len(texts)} arvoa ei ole tunnuksia"
            note += f" {what} (esim. ”{example}”), eikä {'sitä' if len(texts) == 1 else 'niitä'} käytetä."
        notes.append(note)
    titles = {same(f): " ".join((f.title or "").split()) for f in reversed(mixed)}
    for key, title in reversed(titles.items()):
        if len(codes.get(key, [])) > 1:
            notes.append(
                f"{title}: saman määräyksen kohteilla on eri kirjaintunnuksia ({', '.join(codes[key])}), joten "
                "kullekin tunnukselle tulee oma kaavamääräysryhmä."
            )
    return notes


def read_sources(settings: PlanSettings) -> SourceData:
    """Read the boundaries and the layers of the themes from GeoPackages (command line, no QGIS).
    The dock reads QGIS layers into the same structures (``linking.layers``). ``boundary`` is the
    boundary of the first theme that has one; :func:`build` takes the main theme's (K-6)."""
    warnings: list[str] = []
    digest = hashlib.sha256()
    features: list[SourceFeature] = []
    boundaries: dict[str, Boundary] = {}
    for theme in themes_of(settings.source):
        where = f"Teema {theme.name}: " if theme.name else ""
        if theme.boundary is not None:
            try:
                layer, rows = gpkg.read_features(
                    _file_source(theme.boundary.path, where), theme.boundary.layer
                )
            except gpkg.GpkgError as error:
                raise PlanError(f"{where}Aluerajaus: {error}") from error
            digest.update(Path(theme.boundary.path).read_bytes())
            rows = [row for row in rows if row.geometry]
            try:
                warnings += check_boundary(
                    theme.boundary, layer.name, layer_geometry(layer.geometry_type), layer.columns, len(rows)
                )
            except PlanError as error:
                raise PlanError(f"{where}{error}") from error
            row = rows[0]
            boundaries[theme.name] = boundary_of(
                theme.boundary, row.attributes, row.geometry, str(layer.srid), row.had_z
            )
        for layer_source in theme.layers:
            try:
                layer, rows = gpkg.read_features(_file_source(layer_source.path, where), layer_source.layer)
            except gpkg.GpkgError as error:
                raise PlanError(f"{where}{error}") from error
            digest.update(Path(layer_source.path).read_bytes())
            layer_source.layer = layer.name
            kind = layer_geometry(layer.geometry_type)
            if layer_source.role and themes.ROLE_GEOMETRY[layer_source.role] != kind:
                raise PlanError(
                    f"{where}Tason {layer.name} rooli on {themes.ROLE_LABELS[layer_source.role]}, mutta sen "
                    f"geometria on {kind or 'tuntematon'}. Anna tasolle oikea rooli (rooli)."
                )
            prepare_layer(layer_source, layer.name, kind, layer.columns, warnings)
            z_count = 0
            for row in rows:
                if row.geometry is None:
                    warnings.append(f"Kohteella {layer.name}/{row.fid} ei ole geometriaa: se jätetään pois.")
                    continue
                z_count += row.had_z
                feature = source_feature(
                    layer_source,
                    layer.name,
                    row.fid,
                    row.attributes,
                    row.geometry,
                    str(layer.srid),
                    row.had_z,
                )
                feature.theme = theme.name
                features.append(feature)
            if z_count:
                warnings.append(
                    f"Tason {layer.name} {z_count} kohteelta pudotettiin Z-arvot (Ryhti: vain 2D)."
                )
    boundary = next(iter(boundaries.values()), None)
    named = boundaries if any(boundaries) else {}
    return SourceData(boundary, features, warnings, digest.hexdigest(), named)


# --------------------------------------------------------------------------------------
# Grouping (plan 4.2)


def fold_key(text: str | None) -> str:
    return " ".join((text or "").split()).casefold()


def _letters(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.casefold())


def near_same(a: str, b: str) -> bool:
    """Texts that differ only a little: punctuation and spaces, or a few characters."""
    if a == b or not a or not b:
        return False
    if _letters(a) == _letters(b):
        return True
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    changed = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in matcher.get_opcodes() if op != "equal")
    return matcher.ratio() >= NEAR_RATIO and changed <= NEAR_MAX_CHANGED


def difference_text(a: str, b: str, limit: int = 3) -> str:
    """The differences of two texts in short: ``…hyvin[.] / …hyvin[]``."""
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    parts = []
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            continue
        context = a[max(0, i1 - 25) : i1].replace("\n", " ")
        parts.append(f"«…{context}[{a[i1:i2]}]» / «…{context}[{b[j1:j2]}]»")
        if len(parts) == limit:
            break
    return "; ".join(parts)


@dataclass
class Grouping:
    units: list[SourceUnit]
    features: list[PlanFeature]
    types: dict[str, str] = field(default_factory=dict)  # unit id -> feature type
    problems: list[str] = field(default_factory=list)
    near: list[tuple[str, str]] = field(default_factory=list)  # (A, B): ask whether to merge
    same_title_other_type: list[tuple[str, str]] = field(default_factory=list)


def group_features(features: list[SourceFeature]) -> Grouping:
    """Group the features by (feature type, normalized title, normalized text, letter code).

    A feature with copies (``copies``, ADR-0028) is one plan object; a copy with another title
    or text gets its own group, and the object is linked to both (K-4)."""
    grouping = Grouping([], [])
    by_key: dict[tuple[str, str, str, str], SourceUnit] = {}

    def unit_of(f: SourceFeature) -> str | None:
        if not html_text.one_line(f.title):
            grouping.problems.append(
                f"Kohteelta {f.layer}/{f.fid} puuttuu kaavamääräyksen otsikko: sille ei tule kaavamääräysryhmää."
            )
            return None
        unit = single_unit(
            f.title, f.text or "", letter_code=f.letter_code, geometry=GEOMETRY_OF_TYPE[f.feature_type]
        )
        key = (f.feature_type, fold_key(unit.heading), fold_key(unit.normalized_text), unit.letter_code or "")
        existing = by_key.get(key)
        if existing is None:
            unit.id = f"u{len(grouping.units) + 1:03d}"
            grouping.units.append(unit)
            grouping.types[unit.id] = f.feature_type
            by_key[key] = existing = unit
        return existing.id

    order = sorted(range(len(features)), key=lambda i: (FEATURE_TYPES.index(features[i].feature_type), i))
    for i in order:
        f = features[i]
        item = PlanFeature(
            layer=f.layer,
            fid=f.fid,
            feature_type=f.feature_type,
            geometry=f.geometry,
            srid=f.srid,
            title=f.title,
            name=f.name,
            description=f.description,
            theme=f.theme,
            background=f.background,
        )
        grouping.features.append(item)
        item.unit_id = unit_of(f)
        for copy_feature in f.copies:
            item.copies.append(
                FeatureCopy(
                    copy_feature.theme,
                    copy_feature.layer,
                    copy_feature.fid,
                    unit_of(copy_feature),
                    geometry=None if copy_feature.geometry == f.geometry else copy_feature.geometry,
                    name=copy_feature.name,
                    description=copy_feature.description,
                    background=copy_feature.background,
                )
            )
    grouping.near, grouping.same_title_other_type = similar_pairs(grouping.units, grouping.types)
    return grouping


def similar_pairs(
    units: list[SourceUnit], types: dict[str, str]
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """(near-same pairs of one feature type, the same regulation on two feature types)."""
    near, other_type = [], []
    for n, a in enumerate(units):
        for b in units[n + 1 :]:
            if a.id not in types or b.id not in types or fold_key(a.heading) != fold_key(b.heading):
                continue
            if types[a.id] != types[b.id]:
                if fold_key(a.normalized_text) == fold_key(b.normalized_text):
                    other_type.append((a.id, b.id))
                continue
            if near_same(a.normalized_text, b.normalized_text):
                near.append((a.id, b.id))
    return near, other_type


# --------------------------------------------------------------------------------------
# Feature type requirements (plan 4.3, K-5)


def _has(proposal, value: str) -> bool:
    return any(i.type.value == value for r in proposal.regulations for i in r.additional_infos)


def apply_feature_type(kb: KnowledgeBase, unit: SourceUnit, feature_type: str) -> list[str]:
    """Make the group fit its feature type; returns what was changed (also as rationale)."""
    proposal = unit.proposal
    if proposal is None or proposal.kind != "kaavakohde" or not proposal.regulations:
        return []

    def info(value: str) -> AdditionalInfo:
        return AdditionalInfo(edit_log.ref(kb, ADDITIONAL_INFO_TYPE, value))

    claims = []
    if feature_type in ("viiva", "piste"):
        removed = False
        for regulation in proposal.regulations:
            kept = [i for i in regulation.additional_infos if i.type.value not in (MAIN_USE, SUB_AREA)]
            removed |= len(kept) != len(regulation.additional_infos)
            regulation.additional_infos = kept
        if removed:
            claims.append(
                f"Kohdetyyppi on {feature_type}: pääkäyttötarkoitus ja osa-alue poistettiin (Ryhti: vain "
                "aluemaiselle kohteelle)."
            )
    elif feature_type == "osa-alue":
        replaced = False
        for regulation in proposal.regulations:
            if not any(i.type.value == MAIN_USE for i in regulation.additional_infos):
                continue
            has_sub = any(i.type.value == SUB_AREA for i in regulation.additional_infos)
            infos = []
            for item in regulation.additional_infos:
                if item.type.value != MAIN_USE:
                    infos.append(item)
                elif not has_sub:
                    infos.append(info(SUB_AREA))
                    has_sub = True
            regulation.additional_infos = infos
            replaced = True
        if replaced:
            claims.append(
                "Kohdetyyppi on osa-alue: pääkäyttötarkoitus vaihdettiin lisätiedoksi osa-alue (Ryhti: "
                "aluevaraukset eivät saa leikata toisiaan; Arho tuo kohteen osa-alueeksi)."
            )
        elif not _has(proposal, SUB_AREA):
            target = edit_log.main_regulation(kb, proposal.regulations) or proposal.regulations[0]
            target.additional_infos.append(info(SUB_AREA))
            claims.append(
                f"Kohdetyyppi on osa-alue: kaavamääräykseen {target.type.value} lisättiin lisätieto osa-alue "
                "(Ryhti: aluemaisella kohteella pääkäyttötarkoitus tai osa-alue)."
            )
    elif feature_type == "aluevaraus" and not _has(proposal, MAIN_USE):
        main = edit_log.main_regulation(kb, proposal.regulations)
        code = kb.index.by_uri(main.type.uri) if main else None
        if main is not None and code and code.in_extension(match.AREA_RESERVATION, kb.valid_on):
            main.additional_infos = [i for i in main.additional_infos if i.type.value != SUB_AREA]
            main.additional_infos.insert(0, info(MAIN_USE))
            claims.append(
                f"Kohdetyyppi on aluevaraus: kaavamääräykselle {main.type.value} lisättiin pääkäyttötarkoitus."
            )
        elif not _has(proposal, SUB_AREA):
            # Main use only for codes of the Aluevaraus hierarchy: osa-alue is the form Ryhti accepts.
            target = main or proposal.regulations[0]
            target.additional_infos.append(info(SUB_AREA))
            claims.append(
                f"Kohdetyyppi on aluevaraus, mutta kaavamääräys {target.type.value} ei kuulu Aluevaraus-"
                "määrityshierarkiaan, joten pääkäyttötarkoitusta ei voi antaa: lisättiin lisätieto osa-alue "
                "(Ryhti: aluemaisella kohteella pääkäyttötarkoitus tai osa-alue). Arho tuo kohteen osa-alueeksi; "
                "valitse tarvittaessa toinen kaavamääräyslaji."
            )
    for claim in claims:
        proposal.rationale.append(Rationale(claim, "saanto", "korkea"))
    return [f"{unit_name(unit)}: {claim}" for claim in claims]


# --------------------------------------------------------------------------------------
# Near-same texts: the question K16 and its answer


def merge_question(a: SourceUnit, b: SourceUnit, count_a: int, count_b: int) -> InterpretationQuestion:
    difference = difference_text(a.normalized_text, b.normalized_text)
    return InterpretationQuestion(
        id=f"{b.id}-{MERGE_QUESTION}",
        kind=MERGE_QUESTION,
        question=f"Yhdistetäänkö lähes samat määräykset? – {b.heading}",
        options=[
            QuestionOption("erilliset", "Erilliset ryhmät", "Kumpikin teksti säilyy omassa ryhmässään."),
            QuestionOption(
                "teksti_a",
                f"Yksi ryhmä tekstillä A ({count_a} kohdetta)",
                f"Myös tekstin B kohteet ({count_b}) saavat tekstin A.",
            ),
            QuestionOption(
                "teksti_b",
                f"Yksi ryhmä tekstillä B ({count_b} kohdetta)",
                f"Myös tekstin A kohteet ({count_a}) saavat tekstin B.",
            ),
        ],
        recommendation="erilliset",
        basis=(
            f"Sama otsikko ja kohdetyyppi, tekstit eroavat vähän: {difference}. Teksti on koskematon, joten "
            "yhdistäminen tarkoittaa toisen tekstin valitsemista; valinta kirjataan päätöslokiin."
        ),
    )


def apply_merges(project: ConversionProject, grouping: Grouping, decisions: list[Decision]) -> list[str]:
    warnings = []
    pairs = {b: a for a, b in grouping.near}
    for decision in decisions:
        b_id = decision.unit_id or decision.question_id.rsplit("-", 1)[0]
        a_id = pairs.get(b_id)
        if a_id is None:
            warnings.append(f"ratkaisulle {decision.question_id} ei löytynyt lähes samojen paria")
            continue
        b = project.unit(b_id)
        question = next(q for q in b.proposal.questions if q.kind == MERGE_QUESTION)
        if decision.option not in {o.id for o in question.options}:
            warnings.append(f"ratkaisun {decision.question_id} valinta {decision.option!r} ei ole vaihtoehto")
            continue
        question.answer, question.resolved_by = decision.option, "kayttaja"
        if decision.option == "erilliset":
            continue
        keep, drop = (a_id, b_id) if decision.option == "teksti_a" else (b_id, a_id)
        project.unit(drop).duplicates_of = keep
        for feature in project.features:
            if feature.unit_id == drop:
                feature.unit_id, feature.source_unit_id = keep, drop
            for copy_item in feature.copies:
                if copy_item.unit_id == drop:
                    copy_item.unit_id, copy_item.source_unit_id = keep, drop
    return warnings


# --------------------------------------------------------------------------------------
# Plan information and keys


def plan_data(kb: KnowledgeBase) -> dict[str, Any]:
    """``kaava`` of ``rules_v1.yaml``: allowed coordinate systems and defaults (data, not code)."""
    return (kb.rules or {}).get("kaava") or {}


def plan_types(kb: KnowledgeBase, plan_level: str = "yleiskaava") -> list[Code]:
    """The plan types of a plan level from RY_Kaavalaji (e.g. Vaiheyleiskaava, Osayleiskaava)."""
    codes = kb.index.codes(PLAN_TYPE)
    top = next(
        (c for c in codes if not c.parent and fold_key(c.name.get("fi")) == fold_key(plan_level)), None
    )
    if top is None:
        return []
    return [c for c in codes if c.parent == top.value and c.is_valid]


def resolve_plan_type(kb: KnowledgeBase, value: Any, plan_level: str = "yleiskaava") -> Code:
    choices = plan_types(kb, plan_level)
    wanted = fold_key(str(value))
    for code in choices:
        if wanted in (code.value, fold_key(code.name.get("fi"))) or str(value) == code.uri:
            return code
    names = ", ".join(f"{c.value} {c.name.get('fi')}" for c in choices)
    raise PlanError(f"Kaavalaji {value!r} ei ole koodiston {PLAN_TYPE} {plan_level}-laji ({names}).")


def suggest_plan_type(kb: KnowledgeBase, name: str, plan_level: str = "yleiskaava") -> Code | None:
    """From the plan name: the longest plan type name in it (*Eteläinen vaiheyleiskaava* → 22)."""
    folded = fold_key(name)
    found = [c for c in plan_types(kb, plan_level) if fold_key(c.name.get("fi")) in folded]
    return max(found, key=lambda c: len(c.name.get("fi", "")), default=None)


def namespace(identity: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, KEY_ROOT + identity)


def feature_key(ns: uuid.UUID, layer: str, fid: int | str) -> str:
    return str(uuid.uuid5(ns, f"kohde/{layer}/{fid}"))


def _code_uri(value: Any, default: str) -> str:
    """``03`` → the URI of the default's code list with that value; a URI as such."""
    text = str(value)
    if "/" in text:
        return text
    return default.rsplit("/", 1)[0] + "/" + text


def default_description(name: str, number: str | None) -> str:
    """*Nimi (numero)*; *Nimi, numero* when the name has parentheses already: Syke's test
    environment answered HTTP 403 to a text with two parenthesized parts (15.12.2026)."""
    if not number:
        return name
    return f"{name}, {number}" if "(" in name else f"{name} ({number})"


UNNAMED_PLAN = "Nimetön kaava"


def default_plan_name(source: PlanSource | None) -> str:
    """The plan name when neither the plan form (``kaava.nimi``) nor the boundary's name field
    gives one: the names of the themes (*Kaupunkirakenne, Viherverkko*), else *Nimetön kaava*.
    A theme project's name is a placeholder anyway: the assembler names the plan (K-8)."""
    names = [t.name for t in themes_of(source) if t.name]
    return ", ".join(names) if names else UNNAMED_PLAN


def given_plan_name(settings: PlanSettings, boundary: Boundary | None) -> str:
    """The plan name from the plan form or the boundary's name field ("" = neither)."""
    return _text(settings.plan.get("nimi")) or (boundary.name if boundary else None) or ""


def default_name_hint(name_default: str) -> str:
    """The hint of an empty name field on the plan form."""
    return (
        f"Aineistossa ei ole kaavan nimeä (rajaustason nimikenttää ei ole valittu tai se on tyhjä): kaavan "
        f"nimenä on {name_default}, kunnes kirjoitat nimen."
    )


def plan_info(kb: KnowledgeBase, settings: PlanSettings, boundary: Boundary | None) -> PlanInfo:
    data = plan_data(kb)
    defaults = data.get("oletukset") or {}
    section = settings.plan
    level = str(section.get("kaavataso") or "yleiskaava")
    name = given_plan_name(settings, boundary) or default_plan_name(settings.source)
    number = _text(section.get("numero")) or (boundary.number if boundary else None)
    chosen = section.get("kaavalaji")
    code = resolve_plan_type(kb, chosen, level) if chosen else suggest_plan_type(kb, name, level)
    if code is None:
        choices = ", ".join(c.name.get("fi", c.value) for c in plan_types(kb, level))
        raise PlanError(f"Kaavalaji puuttuu: anna kaava.kaavalaji ({choices}).")
    srid = str(section.get("srid") or (boundary.srid if boundary else ""))
    return PlanInfo(
        name=name,
        number=number,
        plan_type=CodeRef(code.uri, kb.codelist_version(PLAN_TYPE)),
        lifecycle=_code_uri(section.get("elinkaari") or defaults["elinkaari"], defaults["elinkaari"]),
        legal_effect=(
            _code_uri(
                section.get("oikeusvaikutteisuus") or defaults["oikeusvaikutteisuus"],
                defaults["oikeusvaikutteisuus"],
            )
            if level == "yleiskaava"
            else None
        ),
        scale=int(section.get("mittakaava") or defaults.get("mittakaava") or 0) or None,
        description=_text(section.get("kuvaus")) or default_description(name, number),
        underground=defaults.get("maanalaisuus", ""),
        municipality=str(section.get("kunta") or defaults.get("kunta") or ""),
        srid=srid,
        boundary=boundary.geometry if boundary else None,
        boundary_srid=boundary.srid if boundary else "",
    )


# --------------------------------------------------------------------------------------
# The general regulations of the plan (suunnitelma_yleismaaraykset_paikkatietoaineistosta.md)


def general_fields_text(source: BoundarySource) -> str:
    fields = [f for f in (source.general_title_field, source.general_text_field) if f]
    return ", ".join(fields) or "–"


def general_unit(
    boundary: Boundary | None, source: BoundarySource | None, number: int, theme: str = ""
) -> tuple[SourceUnit | None, list[str]]:
    """One general regulation group from the title and text of the boundary (K-1): converted as
    the general regulations of a text (L-03 splits it, L-05 asks about a part of the areas). No
    text → no group; no title → :data:`GENERAL_TITLE` (K-3), with themes (``theme``, ADR-0028
    K-7) *Yleismääräykset: <teema>*."""
    if boundary is None or source is None or not source.general_text_field:
        return None, []
    where_theme = f"Teeman {theme} aluerajauksella" if theme else "Aluerajauksella"
    text, title = boundary.general_text, boundary.general_title
    if not html_text.plain(text).strip():
        if title:
            return None, [
                f"{where_theme} on yleismääräysten otsikko ({title}) mutta ei tekstiä kentässä "
                f"{source.general_text_field}: yleismääräyksiä ei viedä."
            ]
        return None, []
    notes = []
    if not html_text.one_line(title):
        title = GENERAL_THEME_TITLE.format(theme=theme) if theme else GENERAL_TITLE
        where = f"kentässä {source.general_title_field}" if source.general_title_field else "valittuna"
        prefix = f"Teeman {theme} y" if theme else "Y"
        notes.append(f"{prefix}leismääräysten otsikkoa ei ole {where}: otsikoksi tulee {title}.")
    unit = single_unit(title, text or "", kind="yleismaarays", unit_id=f"u{number:03d}")
    return unit, notes


@dataclass(frozen=True)
class Background:
    """A description of plan objects that is not binding (``kuvaus_teksti``): only for the panel."""

    text: str  # as in the field, HTML included
    objects: tuple[str, ...]  # the names of the objects, else layer/fid


def backgrounds(project: ConversionProject, unit_id: str) -> list[Background]:
    """The background descriptions of the objects of a group (ADR-0032, P-b): each different text
    once, with its objects. They are not part of the unit, so they are not exported nor sent to a
    language model."""
    found: dict[str, tuple[str, list[str]]] = {}
    for feature in project.features:
        for source in (feature, *feature.copies):
            text = html_text.plain(source.background).strip()
            if source.unit_id != unit_id or not text:
                continue
            names = found.setdefault(fold_key(text), (source.background or "", []))[1]
            label = source.name or f"{source.layer}/{source.fid}"
            if label not in names:
                names.append(label)
    return [Background(text, tuple(names)) for text, names in found.values()]


def group_content_key(ns: uuid.UUID, unit: SourceUnit, feature_type: str) -> str:
    """The key of a regulation group from its content (ADR-0028, K-20): feature type, title,
    text and letter code of the source. The same in a theme project and in the merged plan."""
    text = hashlib.sha256(fold_key(unit.normalized_text).encode("utf-8")).hexdigest()[:16]
    return str(
        uuid.uuid5(ns, f"ryhma/{feature_type}/{fold_key(unit.heading)}/{text}/{unit.letter_code or ''}")
    )


def general_units(project: ConversionProject) -> list[SourceUnit]:
    """The general regulation units of a plan project."""
    return [u for u in project.units if u.kind == "yleismaarays"]


# --------------------------------------------------------------------------------------
# The whole: group, convert, fit to the feature types, ask, check


@dataclass
class PlanResult:
    project: ConversionProject
    notes: list[str] = field(default_factory=list)  # what the assistant changed or noticed
    grouping: Grouping | None = None
    # Aineiston huomiot (ADR-0028, K-3, K-4, K-6): the consistency of the themes' data; not rule
    # results (ADR-0024).
    data_notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------------------
# Themes: national planning themes, copies and the main theme (ADR-0028)


def resolve_national_themes(kb: KnowledgeBase, source: PlanSource) -> list[str]:
    """Check the national planning themes of the source themes against the code list and set
    its version. A theme without one is allowed and told (K-9)."""
    version = kb.codelist_version(themes.PLANNING_THEMES)
    notes = []
    for theme in source.themes:
        for n, code in enumerate(theme.national_themes):
            found = kb.index.by_uri(code.uri)
            if found is None:
                raise PlanError(
                    f"Teeman {theme.name or '(nimetön)'} kansallista kaavoitusteemaa {code.value} ei ole koodistossa "
                    f"{themes.PLANNING_THEMES} (tietopohja {kb.version})."
                )
            theme.national_themes[n] = CodeRef(found.uri, version)
        if not theme.national_themes:
            notes.append(
                f"Teemalla {theme.name or '(nimetön)'} ei ole kansallista kaavoitusteemaa: sen kaavamääräykset "
                "viedään ilman sen teemaa."
            )
    return notes


def _content(f: SourceFeature) -> tuple[str, str, str]:
    """The regulation of a feature for comparing copies: HTML markup makes no difference."""
    return fold_key(html_text.plain(f.title)), fold_key(html_text.plain(f.text)), f.letter_code or ""


def combine_copies(
    kb: KnowledgeBase, source: PlanSource, data: SourceData
) -> tuple[list[SourceFeature], str, Boundary | None, list[str], list[str]]:
    """The copies of the features as one object each (plan chapter 4.3): the canonical sources
    with their ``copies``, the main theme, the plan boundary (the main theme's, K-6), the data
    notes (K-3, K-4, K-6) and notes on the main theme."""
    from kaavamaaraysavustaja.core.geometry import geometry_settings

    theme_list = themes_of(source)
    names = [t.name for t in theme_list]
    multi = len(theme_list) > 1
    tolerance = geometry_settings(kb).tolerance
    features = data.features
    for feature in features:
        feature.copies = []
    clusters = themes.find_copies(features, tolerance)
    notes: list[str] = []
    data_notes: list[str] = letter_codes_of_text(kb, features)
    main = source.main_theme
    if main and main not in names:
        raise PlanError(f"Pääteemaa {main} ei ole (teemat: {', '.join(names)}).")
    if not main:
        main = themes.infer_main_theme(features, clusters, names) if multi else (names[0] if names else "")
        if multi:
            notes.append(
                f"Pääteema {main}: päätelty aineistosta (sen aluevaraustasolla ovat muiden teemojen aluevaraukset). "
                "Vaihda tarvittaessa asetuksella paateema."
            )
    canonical: list[SourceFeature] = []
    for cluster in clusters:
        members = themes.canonical_order([features[i] for i in cluster], main)
        head = members[0]
        head.copies = members[1:]
        canonical.append(head)
        for other in head.copies:
            same = _content(other) == _content(head)
            if not same:
                data_notes.append(
                    f"Kohteella {head.layer}/{head.fid} ja sen kopiolla {other.layer}/{other.fid} (teema "
                    f"{other.theme}) on eri otsikko tai teksti: kaavakohteeseen kytketään kummankin ryhmä. "
                    "Korjaa kopiot samoiksi lähdetasoilla, jos ne on tarkoitettu samaksi määräykseksi."
                )
    main_has_reservations = any(
        layer.feature_type == "aluevaraus" for t in theme_list if t.name == main for layer in t.layers
    )
    if multi and main_has_reservations:
        for head in canonical:
            if head.feature_type == "aluevaraus" and head.theme != main:
                data_notes.append(
                    f"Teeman {head.theme} aluevaraukselle {head.layer}/{head.fid} ({html_text.one_line(head.title)}) "
                    f"ei löytynyt paria pääteeman {main} aluevaraustasolta: se viedään omana aluevarauksenaan. "
                    "Tarkista geometria, jos kohde on kopio."
                )
    boundary = data.boundaries.get(main) if data.boundaries else data.boundary
    if multi:
        if boundary is None:
            first = next(((n, b) for n, b in data.boundaries.items() if b is not None), None)
            if first is not None:
                notes.append(
                    f"Pääteemalla {main} ei ole rajausta: kaavan aluerajaus tulee teemasta {first[0]}."
                )
                boundary = first[1]
        for name in names:
            other = data.boundaries.get(name)
            if name == main or boundary is None:
                continue
            if other is None:
                data_notes.append(
                    f"Teemalla {name} ei ole rajaustasoa: sen rajausta ei verrattu kaavan rajaukseen."
                )
            elif not themes.same_geometry(boundary.geometry, other.geometry, tolerance):
                data_notes.append(
                    f"Teeman {name} rajaus eroaa pääteeman {main} rajauksesta (kärkipisteet eivät ole "
                    f"{tolerance * 100:g} cm:n päässä toisistaan). Kaavan aluerajaus tulee pääteemasta: "
                    "tarkista, ettei teeman kohteita jää rajauksen ulkopuolelle."
                )
    return canonical, main, boundary, data_notes, notes


def theme_boundaries_of(theme_list: list[ThemeSource], data: SourceData) -> dict[str, ThemeBoundary]:
    """The boundaries of the themes as read, to save with the project (part T3, K-18): theme
    projects then merge without their layers."""
    if data.boundaries:
        found = dict(data.boundaries)
    elif data.boundary is not None:
        found = {theme_list[0].name if theme_list else "": data.boundary}
    else:
        found = {}
    return {
        name: ThemeBoundary(b.name, b.number, b.geometry, b.srid, b.general_title, b.general_text)
        for name, b in found.items()
        if b is not None
    }


def follow_letter_codes(
    units: list[SourceUnit], decisions: list[Decision], versions: list[UserVersion]
) -> None:
    """The answers and the user's versions follow their group when the source data begins to give
    its letter code, or no longer does (ADR-0035 part D): the title is the same, and one of the
    two codes is empty. Changed in place, so that the panel has them as the project does."""
    from kaavamaaraysavustaja.core.versions import source_hash

    def moved(saved: Decision | UserVersion) -> list[SourceUnit]:
        if saved.heading is None:
            return []
        same = [u for u in units if match.fold(u.heading or "") == match.fold(saved.heading)]
        codes = {u.letter_code or None for u in same}
        if (saved.letter_code or None) in codes or len(codes) != 1:
            return []  # as before, or several codes: not guessed
        return same if not saved.letter_code or codes == {None} else []

    for decision in decisions:
        for unit in moved(decision)[:1]:
            decision.letter_code = unit.letter_code
    for version in versions:
        for unit in moved(version):
            before = dataclasses.replace(unit, letter_code=version.letter_code)
            if version.source_hash == source_hash(before):  # the text is the same
                version.letter_code, version.source_hash = unit.letter_code, source_hash(unit)
                break


def build(
    kb: KnowledgeBase,
    settings: PlanSettings,
    data: SourceData,
    *,
    decisions: list[Decision] | None = None,
    versions: list[UserVersion] | None = None,
) -> PlanResult:
    """The conversion project of a plan: the groups converted and checked, objects linked.

    ``versions`` are the user's versions of groups (Muokkaa tab, ADR-0022); the settings (the
    plan form and the letter codes) are saved with the layers so that the project reopens in
    the same state (4B)."""
    from kaavamaaraysavustaja.core.convert import convert_units, overall_confidence
    from kaavamaaraysavustaja.core.policy import PolicyLibrary
    from kaavamaaraysavustaja.core.rules import RuleEngine

    theme_list = themes_of(settings.source)
    multi = len(theme_list) > 1
    national_notes = resolve_national_themes(kb, settings.source)
    features, main, boundary, data_notes, theme_notes = combine_copies(kb, settings.source, data)
    data_notes += description_as_text(theme_list)
    info = plan_info(kb, settings, boundary)
    all_decisions = [*settings.decisions, *(decisions or [])]
    merges = [d for d in all_decisions if d.kind == MERGE_QUESTION]
    merger = [d for d in all_decisions if d.kind in MERGE_KINDS]
    others = [d for d in all_decisions if d.kind != MERGE_QUESTION and d.kind not in MERGE_KINDS]
    grouping = group_features(features)
    if not grouping.units:
        raise PlanError("Kohteista ei koottu yhtään kaavamääräysryhmää (otsikot puuttuvat).")
    follow_letter_codes(grouping.units, all_decisions, versions or [])
    generals: list[tuple[SourceUnit, ThemeSource]] = []
    general_notes: list[str] = []
    for theme in theme_list:
        theme_boundary = (
            (data.boundaries.get(theme.name) if data.boundaries else data.boundary) if multi else boundary
        )
        unit, found = general_unit(
            theme_boundary,
            theme.boundary,
            len(grouping.units) + len(generals) + 1,
            theme.name if multi else "",
        )
        general_notes += found
        if unit is not None:
            generals.append((unit, theme))
    texts: dict[str, str] = {}
    for unit, theme in generals:
        same = texts.get(fold_key(unit.normalized_text))
        if same is not None:
            data_notes.append(
                f"Teemojen {same} ja {theme.name} yleismääräysteksti on sama. Kummastakin tulee oma "
                "yleismääräysryhmä: tarkista, onko teksti tarkoitus antaa kahdesti."
            )
        texts.setdefault(fold_key(unit.normalized_text), theme.name)
    choices = PolicyLibrary.load(kb.directory / kb.manifest["linjaukset"]).resolve(settings.overrides)
    plan_level = str(settings.plan.get("kaavataso") or "yleiskaava")
    document = SourceDocument(
        id="s1",
        title="Paikkatietoaineisto",
        file=settings.path.name if settings.path else None,
        sha256=data.sha256,
    )
    project = convert_units(
        kb,
        [*grouping.units, *(unit for unit, _ in generals)],
        choices,
        plan_level=plan_level,
        mode="vooka",
        name=info.name,
        source=document,
        decisions=others,
        versions=versions,
        feature_types=dict(grouping.types),
    )
    settings.source.plan = dict(settings.plan)
    settings.source.letter_codes = dict(settings.letter_codes)
    settings.source.main_theme_used = main
    settings.source.general_themes = {unit.id: theme.name for unit, theme in generals if theme.name}
    settings.source.theme_boundaries = theme_boundaries_of(theme_list, data)
    project.plan_source, project.plan, project.features = settings.source, info, grouping.features
    notes = list(data.warnings) + theme_notes + national_notes + list(grouping.problems) + general_notes
    general_sources = {unit.id: theme for unit, theme in generals}
    for unit in project.units:
        feature_type = grouping.types.get(unit.id)
        if feature_type is None:  # the general regulations: no objects, no feature type
            theme = general_sources.get(unit.id)
            if unit.proposal is not None and theme is not None and theme.boundary is not None:
                where = f"teeman {theme.name} aluerajaustasolta" if multi else "aluerajaustasolta"
                unit.proposal.rationale.append(
                    Rationale(
                        f"Yleismääräykset {where} (kentät {general_fields_text(theme.boundary)}).",
                        "saanto",
                        "korkea",
                    )
                )
            continue
        unit.proposal.geometry_types = [GEOMETRY_OF_TYPE[feature_type]]
        if unit.proposal.status != "muokattu":
            notes += apply_feature_type(kb, unit, feature_type)
            main_use.settle(unit, feature_type)
        # The user's letter codes (Muokkaa, H3) decide over the conversion; a group's own code
        # (ADR-0030 K-6 a) over the code of its title.
        code = settings.letter_codes.get(fold_key(unit.heading))
        if code and own_letter_code(project, unit):
            code = None
        if code and unit.proposal.letter_code != code:
            unit.proposal.letter_code = code
            unit.proposal.rationale.append(
                Rationale(f"Kirjaintunnus {code} asetuksista.", "kayttaja", "korkea")
            )
    counts: dict[str, int] = {}
    for feature in grouping.features:
        for unit_id in feature.unit_ids():
            counts[unit_id] = counts.get(unit_id, 0) + 1
    for a_id, b_id in grouping.near:
        a, b = project.unit(a_id), project.unit(b_id)
        b.proposal.questions.append(merge_question(a, b, counts[a_id], counts[b_id]))
    for a_id, b_id in grouping.same_title_other_type:
        a, b = project.unit(a_id), project.unit(b_id)
        notes.append(
            f"{a.heading}: sama määräys kohdetyypeillä {grouping.types[a_id]} ja "
            f"{grouping.types[b_id]}; ryhmät ovat erilliset, koska Arho päättelee ryhmän tyypin "
            "sen kohteista."
        )
    engine = RuleEngine(kb)
    for unit in project.units:
        engine.apply(unit, plan_level=plan_level, mode="vooka")
        unit.proposal.confidence, unit.proposal.confidence_basis = overall_confidence(unit.proposal)
    notes += apply_merges(project, grouping, merges)
    if merges or merger:
        project.decisions = [*project.decisions, *merges, *merger]
    ns = namespace(info.number or info.name)
    info.key = str(uuid.uuid5(ns, "plan"))
    for feature in project.features:
        feature.key = feature_key(ns, feature.layer, feature.fid)
    for n, unit in enumerate(general_units(project), 1):  # the same key on a new export
        if unit.proposal is not None:
            # K-7: with themes by the theme, so that adding or reordering themes keeps the key.
            theme = general_sources.get(unit.id)
            name = f"yleismaarays/{theme.name}" if multi and theme is not None else f"yleismaarays/{n}"
            unit.proposal.key = str(uuid.uuid5(ns, name))
    if notes:
        project.provenance[0].details["kaavan_huomautukset"] = notes
    if data_notes:
        project.provenance[0].details["aineiston_huomiot"] = data_notes
    return PlanResult(project, notes, grouping, data_notes)


# --------------------------------------------------------------------------------------
# The dock view *Kaava aineistosta* (4B, plan chapters 4.1–4.4, 4.6–4.7 and 8)
#
# All logic of the view is here so that it is tested without QGIS (ADR-0017); the widgets are
# in ``plugin/plan_page.py`` and the QGIS layers are read in ``linking/layers.py`` into the
# same ``SourceData`` as :func:`read_sources`.

GENERAL_TYPE = "yleismaarays"  # the general regulations in the table of step 2 (no feature type)
WHOLE_PLAN = "koko kaava-alue"
TYPE_LABELS = {
    "aluevaraus": "Aluevaraus",
    "osa-alue": "Osa-alue",
    "viiva": "Viiva",
    "piste": "Piste",
    GENERAL_TYPE: "Yleismääräys",
}
SEVERITY_ORDER = ("virhe", "varoitus", "huomio", "ristiriita", "arho")
SEVERITY_HEADINGS = {
    "virhe": "Virheet: Ryhti hylkää kaavan, kunnes ne on korjattu",
    "varoitus": "Varoitukset: kannattaa tarkistaa",
    "huomio": "Huomiot: tiedoksi, ei korjattavaa",
    "ristiriita": "Ryhdin ja koodiston ristiriidat: Ryhti hyväksyy muodon, eivät estä vientiä",
    "arho": "Arho-huomiot: Arhoon tuontia varten; eivät ole Ryhdin virheitä eivätkä estä vientiä",
}
# What a plan's export can write (ADR-0030 3.11): the Ryhti JSON always, the report (Markdown and
# HTML), the Arho library and the plan object templates. The conversion project is not exported:
# it is saved with Tallenna (until 0.14.3 the export wrote it too).
PLAN_EXPORTS = ("ryhti", "markdown", "html", "arho", "pohjat")
PLAN_EXPORT_DEFAULT = ("ryhti", "markdown")
REPORT_EXPORTS = ("markdown", "html")
MERGE_OPTIONS = ("erilliset", "teksti_a", "teksti_b")


def export_srids(kb: KnowledgeBase) -> tuple[list[tuple[str, str]], str]:
    """The coordinate systems of the export as (EPSG code, label) and the default (K-2)."""
    data = plan_data(kb)
    names = {str(k): str(v) for k, v in (data.get("srid_nimet") or {}).items()}
    choices = [(str(s), f"EPSG:{s} {names.get(str(s), '')}".strip()) for s in data.get("viennin_srid") or []]
    return choices, str(data.get("viennin_oletus_srid") or (choices[0][0] if choices else ""))


def default_plan_settings(kb: KnowledgeBase) -> dict[str, Any]:
    """The plan form before the user changes it: level, scale and export system from the data."""
    defaults = plan_data(kb).get("oletukset") or {}
    return {
        "kaavataso": "yleiskaava",
        "mittakaava": int(defaults.get("mittakaava") or 0) or None,
        "srid": export_srids(kb)[1],
    }


# -- step 1: the theme table (ADR-0028 part T2, plan chapters 4.2, 4.4 and 5) ---------------------
#
# The dock keeps the themes as ``ThemeSource`` objects with the role of every layer
# (:func:`dock_themes`) and gives them back to the settings with :func:`source_of_themes`: one
# unnamed theme without national themes is the one-map data of earlier versions (``boundary``
# and ``layers``, K-10), so old projects and settings stay as they were. The QGIS layers come in
# as :class:`LayerInfo` (``linking.layers.layer_info``), so all of this is tested without QGIS.

UNNAMED_THEME = "(ei nimeä)"
NO_LAYER = "(ei tasoa)"
CHOOSE_ROLE = "valitse"
ROLE_HEADINGS = {
    themes.BOUNDARY_ROLE: "Rajaus",
    "aluevaraukset": "Aluevar.",
    "taydentavat": "Täydentävät",
    "viivat": "Viivat",
    "pisteet": "Pisteet",
}
FIELD_LABELS = {
    "title_field": "otsikko",
    "text_field": "teksti",
    "letter_code_field": "kirjaintunnus",
    "name_field": "kohteen nimi",
    "background_field": "kuvaus (ei viedä)",
    "description_field": "kohteen kuvaus (viedään)",
}
COMMON_ATTRIBUTES = ("title_field", "text_field", "letter_code_field", "name_field", "background_field")
GUESS_KEYS = {
    "title_field": "title",
    "text_field": "text",
    "letter_code_field": "letter_code",
    "name_field": "name",
    "background_field": "background",
}
# The fields that may be left out on purpose: "" is not guessed again from the field names.
OPTIONAL_ATTRIBUTES = ("name_field", "background_field")


def field_choice(attribute: str, value: str | None) -> str | None:
    """A field chosen in the panel as it is saved: *(ei valittu)* is ``""`` where ``None`` would
    be guessed again (and for the title, which is required)."""
    return (value or "") if attribute in ("title_field", *OPTIONAL_ATTRIBUTES) else value


def field_label(attribute: str) -> str:
    """``otsikkokenttä``, ``kohteen nimen kenttä`` in the notes."""
    return {
        "name_field": "kohteen nimen kenttä",
        "background_field": "kuvauksen kenttä (ei viedä)",
        "description_field": "kohteen kuvauksen kenttä",
    }.get(attribute, f"{FIELD_LABELS[attribute]}kenttä")


@dataclass(frozen=True)
class LayerInfo:
    """A vector layer of the QGIS project as the core sees it: an identity (``id``, the QGIS layer
    id), the name shown, the file and the table in it, the geometry (alue, viiva, piste), the
    fields and the number of features."""

    id: str
    name: str
    path: str
    table: str | None = None
    geometry: str | None = None
    fields: tuple[str, ...] = ()
    count: int = 0

    @property
    def key(self) -> str:
        """The layer name in the object keys (as ``linking.layers.key_name``)."""
        return self.table or self.name


def layer_key(source: BoundarySource | LayerSource) -> str:
    """The layer name of a source as the features have it (the table, else the file name)."""
    if source.layer:
        return source.layer
    if is_database_source(source.path):
        found = re.search(r'table=(?:"([^"]*)"\.)?"([^"]*)"', source.path)
        if found:
            return database_table(found.group(1) or "", found.group(2))
    return Path(source.path).stem


# -- database layers (PostGIS etc.): no file, the identity is the connection and the table ---------
# A database layer's source is ``<provider>:<connection> table="<schema>"."<table>" (<geometry>)``
# without the user name, the password and the provider's own options (key, srid, type …): so the
# settings and the projects carry no credentials (CLAUDE.md rule 7) and the same table is the same
# source on another workstation. ``linking.layers`` makes it from the QGIS layer (T-56, 0.15.2).

DATABASE_SCHEME = re.compile(r"^[A-Za-z][\w-]+:(?![\\/])")
DATABASE_CONNECTION_KEYS = ("service", "host", "port", "dbname")


def is_database_source(path_text: str | None) -> bool:
    """A layer source that is no file: ``postgres:…`` (from 0.15.2), or a connection string as
    QGIS gives it (``dbname='…' … table=…``, saved by 0.15.0–0.15.1)."""
    text = str(path_text or "")
    return bool(DATABASE_SCHEME.match(text)) or bool(re.search(r"(^|\s)table=", text))


def database_table(schema: str, table: str) -> str:
    """The layer name of a database table in the keys and the views: *schema.table*."""
    return f"{schema}.{table}" if schema else table


def database_path(provider: str, parts: dict[str, str]) -> str:
    """The source of a database layer from the parts of its connection (no credentials)."""

    def quoted(value: str) -> str:
        return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"

    bits = [f"{key}={quoted(str(parts[key]))}" for key in DATABASE_CONNECTION_KEYS if parts.get(key)]
    schema, table = str(parts.get("schema") or ""), str(parts.get("table") or "")
    name = f'"{schema}"."{table}"' if schema else f'"{table}"'
    geometry = str(parts.get("geometrycolumn") or "")
    bits.append(f"table={name}" + (f" ({geometry})" if geometry else ""))
    if parts.get("sql"):
        bits.append(f"sql={parts['sql']}")
    return f"{provider}:{' '.join(bits)}"


def _file_source(path_text: str, where: str) -> Path:
    """A layer read from its file (the command line); a database layer only in QGIS."""
    if is_database_source(path_text):
        raise PlanError(
            f"{where}Tietokantataso ({path_text}) luetaan vain QGISissa: komentorivi lukee GeoPackage-tiedostoja."
        )
    return Path(path_text)


def theme_label(name: str) -> str:
    return name or UNNAMED_THEME


def dock_themes(source: PlanSource | None, words: dict[str, list[str]] | None = None) -> list[ThemeSource]:
    """The themes of the settings for the dock (copies): every layer has its role, from the
    feature type of one-map data (v1) or else from its name."""
    out = copy.deepcopy(themes_of(source))
    for theme in out:
        for layer in theme.layers:
            if not layer.role:
                layer.role = themes.FEATURE_TYPE_ROLE.get(layer.feature_type, "")
            if not layer.role and words is not None:
                layer.role = themes.guess_role(layer_key(layer), words)
            if layer.role in themes.ROLE_FEATURE_TYPE:
                layer.feature_type = themes.ROLE_FEATURE_TYPE[layer.role]
    return out


def source_of_themes(theme_list: list[ThemeSource], main: str, base: PlanSource | None = None) -> PlanSource:
    """The themes of the dock back into the settings (copies): one unnamed theme without
    national themes is the one-map data of earlier versions (K-10); the plan form, letter codes
    and the approved fixes of ``base`` are kept."""
    base = base or PlanSource()
    chosen = copy.deepcopy(theme_list)
    for theme in chosen:
        for layer in theme.layers:
            layer.feature_type = themes.ROLE_FEATURE_TYPE.get(layer.role, layer.feature_type)
    if len(chosen) == 1 and not chosen[0].name and not chosen[0].national_themes:
        boundary, layers = chosen[0].boundary, chosen[0].layers
        for layer in layers:
            layer.role = ""
        source = PlanSource(boundary, layers)
    else:
        source = PlanSource(themes=chosen, main_theme=main if any(t.name == main for t in chosen) else "")
    source.plan = dict(base.plan)
    source.letter_codes = dict(base.letter_codes)
    source.geometry_fixes = list(base.geometry_fixes)
    # Part T3: the theme project mark and what a merged plan knows of its theme projects.
    source.theme_project = base.theme_project
    source.merged_from = list(base.merged_from)
    source.merge_questions = list(base.merge_questions)
    source.merge_inputs = list(base.merge_inputs)
    source.handover = copy.deepcopy(base.handover)  # format 12 (ADR-0029)
    source.handover_note = base.handover_note  # format 17 (ADR-0032)
    return source


def _guess_number_field(fields: list[str] | tuple[str, ...]) -> str | None:
    return next((f for f in fields if "nro" in f.lower() or "numero" in f.lower()), None)


def new_boundary_source(info: LayerInfo) -> BoundarySource:
    """A boundary layer with its fields guessed from their names: the name (*nimi*), the number
    (*nro*, *numero*) and the general regulations (*yleismääräys*, K-4); "" = none found."""
    fields = list(info.fields)
    general = guess_general_fields(fields)
    return BoundarySource(
        path=info.path,
        layer=info.table,
        name_field=next((f for f in fields if "nimi" in f.lower()), None),
        number_field=_guess_number_field(fields),
        general_title_field=general.get("title", ""),
        general_text_field=general.get("text", ""),
    )


def new_layer_source(info: LayerInfo, role: str, common: dict[str, str | None] | None = None) -> LayerSource:
    """A layer of plan objects: the common fields when the layer has them, otherwise guessed
    from its own field names (*otsikko*, *teksti*, *kirjaintunnus*, and the name and the
    background description by their whole names, ADR-0032)."""
    common = common or {}
    guessed = guess_fields(list(info.fields))
    values = {}
    for attribute in COMMON_ATTRIBUTES:
        wanted = common.get(attribute)
        values[attribute] = wanted if wanted and wanted in info.fields else guessed.get(GUESS_KEYS[attribute])
    return LayerSource(
        path=info.path,
        layer=info.table,
        feature_type=themes.ROLE_FEATURE_TYPE.get(role, ""),
        title_field=values["title_field"] or "",
        text_field=values["text_field"],
        letter_code_field=values["letter_code_field"],
        name_field=values["name_field"],
        background_field=values["background_field"],
        role=role,
    )


def guess_roles(kb: KnowledgeBase, infos: list[LayerInfo]) -> dict[str, str]:
    """Layer id → the role recognized from its name and checked against its geometry; "" =
    not recognized (the user chooses, *valitse*)."""
    words = themes.role_words(kb)
    return {info.id: themes.guess_role(info.name, words, info.geometry) for info in infos}


def roles_for(geometry: str | None) -> list[str]:
    """The roles a layer of this geometry can have (a boundary and two kinds of area layer)."""
    return [role for role in themes.ROLES if themes.ROLE_GEOMETRY[role] == geometry]


def _same_layer(source: BoundarySource | LayerSource, info: LayerInfo) -> bool:
    if is_database_source(source.path) or is_database_source(info.path):
        return source.path == info.path and source.layer in (None, info.table)
    try:
        same_path = Path(source.path).resolve() == Path(info.path).resolve()
    except OSError:
        same_path = source.path == info.path
    return same_path and (source.layer in (None, info.table) or source.layer == info.name)


def theme_sources(theme: ThemeSource) -> list[tuple[str, BoundarySource | LayerSource]]:
    """(role, source) of the layers of a theme, the boundary first."""
    found: list[tuple[str, BoundarySource | LayerSource]] = []
    if theme.boundary is not None:
        found.append((themes.BOUNDARY_ROLE, theme.boundary))
    found += [(layer.role, layer) for layer in theme.layers]
    return found


def theme_of_layer(theme_list: list[ThemeSource], info: LayerInfo) -> str | None:
    """The theme that has the layer already (None = none)."""
    for theme in theme_list:
        if any(_same_layer(source, info) for _, source in theme_sources(theme)):
            return theme.name
    return None


@dataclass(frozen=True)
class LayerChoice:
    """A row of the dialog *+ Uusi teema…* and *Tasot…*: a layer of the project, ticked or not,
    with its role (recognized from the name or chosen) and the theme that has it already."""

    info: LayerInfo
    checked: bool
    role: str  # "" = valitse
    guessed: bool  # the role was recognized from the name
    other_theme: str | None  # another theme has the layer (it cannot be on two)

    @property
    def roles(self) -> list[str]:
        return roles_for(self.info.geometry)


def layer_choices(
    kb: KnowledgeBase, infos: list[LayerInfo], theme_list: list[ThemeSource], editing: str | None = None
) -> list[LayerChoice]:
    """The layers for the dialog: those of the theme being edited are ticked with their roles;
    the roles of the others are recognized from their names."""
    guessed = guess_roles(kb, infos)
    current = next((t for t in theme_list if t.name == editing), None) if editing is not None else None
    others = [t for t in theme_list if current is None or t is not current]
    out = []
    for info in infos:
        role = guessed[info.id]
        checked = False
        if current is not None:
            mine = next(((r, s) for r, s in theme_sources(current) if _same_layer(s, info)), None)
            if mine is not None:
                checked, role = True, mine[0]
        out.append(LayerChoice(info, checked, role, bool(guessed[info.id]), theme_of_layer(others, info)))
    return out


def clean_theme_name(name: str) -> str:
    return " ".join((name or "").split())


def _theme_index(theme_list: list[ThemeSource], name: str) -> int:
    for n, theme in enumerate(theme_list):
        if theme.name == name:
            return n
    raise PlanError(f"Teemaa {theme_label(name)} ei ole.")


def _default_theme_name(theme: ThemeSource) -> str:
    """A name for an unnamed theme when another is added: the common start of its layer names
    without the role words (*kaava_aluevaraukset* → *kaava*), else *Teema 1*."""
    names = [layer_key(s) for _, s in theme_sources(theme)]
    if names:
        prefix = os.path.commonprefix(names).strip(" _-")
        if len(names) > 1 and len(prefix) >= 2:
            return prefix
    return "Teema 1"


def make_theme(
    kb: KnowledgeBase,
    theme_list: list[ThemeSource],
    name: str,
    chosen: list[tuple[LayerInfo, str]],
    *,
    editing: str | None = None,
) -> ThemeSource:
    """A theme of the chosen layers and roles (*+ Uusi teema…*, or *Tasot…* with ``editing``):
    the name is given and unique, every layer has a role that fits its geometry, at most one
    boundary, a layer on one theme only. The fields of layers the theme had are kept; a new
    layer gets the common fields (or its own, guessed). The national themes are kept."""
    name = clean_theme_name(name)
    current = None
    if editing is not None:
        current = theme_list[_theme_index(theme_list, editing)]
    others = [t for t in theme_list if t is not current]
    if not name and (others or editing is None):
        raise PlanError("Anna teemalle nimi (esim. Viherverkko).")
    if any(t.name.casefold() == name.casefold() for t in others):
        raise PlanError(f"Teema {name} on jo olemassa: anna toinen nimi.")
    if not chosen:
        raise PlanError("Valitse teemalle vähintään yksi taso.")
    common = common_fields(theme_list)
    theme = ThemeSource(name, list(current.national_themes) if current else [])
    theme.national_from = current.national_from if current else ""
    if current is None or current.name != name:
        infer_national(kb, theme)
    old = theme_sources(current) if current is not None else []
    for info, role in chosen:
        if not role:
            raise PlanError(
                f"Valitse tason {info.name} rooli (rajaus, aluevaraukset, täydentävät, viivat tai pisteet)."
            )
        if role not in roles_for(info.geometry):
            raise PlanError(
                f"Tason {info.name} geometria ({info.geometry or 'tuntematon'}) ei sovi rooliin "
                f"{themes.ROLE_LABELS.get(role, role)}."
            )
        other = theme_of_layer(others, info)
        if other is not None:
            raise PlanError(
                f"Taso {info.name} on jo teemalla {theme_label(other)}: taso voi olla vain yhdellä teemalla."
            )
        kept = next((s for r, s in old if r == role and _same_layer(s, info)), None)
        if role == themes.BOUNDARY_ROLE:
            if theme.boundary is not None:
                raise PlanError("Teemalla voi olla vain yksi rajaustaso.")
            theme.boundary = copy.deepcopy(kept) if kept is not None else new_boundary_source(info)
        else:
            layer = copy.deepcopy(kept) if kept is not None else new_layer_source(info, role, common)
            theme.layers.append(layer)
    theme.layers.sort(key=lambda layer: themes.ROLES.index(layer.role))  # in the order of the table
    return theme


def add_theme(theme_list: list[ThemeSource], theme: ThemeSource) -> list[str]:
    """Add a theme; an unnamed theme (one-map data) gets a name first, since several themes
    are told apart by their names. Returns what was done."""
    notes = []
    for other in theme_list:
        if not other.name:
            name = _default_theme_name(other)
            while any(t.name.casefold() == name.casefold() for t in [*theme_list, theme]):
                name += " 2"
            other.name = name
            notes.append(
                f"Nimettömälle teemalle annettiin nimi {name}; voit muuttaa sen rivin valikosta Nimeä…."
            )
    theme_list.append(theme)
    return notes


def replace_theme(theme_list: list[ThemeSource], name: str, theme: ThemeSource) -> None:
    theme_list[_theme_index(theme_list, name)] = theme


def remove_theme(theme_list: list[ThemeSource], name: str, main: str) -> str:
    """Remove a theme; returns the main theme choice (cleared if it was the removed one)."""
    del theme_list[_theme_index(theme_list, name)]
    return "" if main == name else main


def infer_national(kb: KnowledgeBase, theme: ThemeSource) -> None:
    """The national planning themes from the name of a new or renamed theme (ADR-0032). The user's
    own choice, also an empty one, is never replaced, nor themes whose origin is not known."""
    if theme.national_from == "kayttaja" or (theme.national_themes and theme.national_from != "nimi"):
        return
    version = kb.codelist_version(themes.PLANNING_THEMES)
    theme.national_themes = [CodeRef(uri, version) for uri in themes.guess_national(kb, theme.name)]
    theme.national_from = "nimi" if theme.national_themes else ""


def rename_theme(
    theme_list: list[ThemeSource], name: str, new: str, main: str, kb: KnowledgeBase | None = None
) -> str:
    """Rename a theme; returns the main theme choice (follows the rename)."""
    new = clean_theme_name(new)
    theme = theme_list[_theme_index(theme_list, name)]
    if not new and len(theme_list) > 1:
        raise PlanError("Anna teemalle nimi: usean teeman aineistossa teemat erotetaan nimistä.")
    if any(t is not theme and t.name.casefold() == new.casefold() for t in theme_list):
        raise PlanError(f"Teema {new} on jo olemassa: anna toinen nimi.")
    theme.name = new
    if kb is not None and new != name:
        infer_national(kb, theme)
    return new if main == name else main


def cell_candidates(infos: list[LayerInfo], role: str) -> list[LayerInfo]:
    """The layers whose geometry fits the role (for the list of a cell)."""
    return [info for info in infos if themes.ROLE_GEOMETRY[role] == info.geometry]


def set_cell_layer(theme_list: list[ThemeSource], name: str, role: str, info: LayerInfo | None) -> list[str]:
    """The layer of a cell: another layer, or none (``info`` None, *(ei tasoa)*). The layers of
    the role are replaced by the one chosen; a layer already on another theme is refused."""
    theme = theme_list[_theme_index(theme_list, name)]
    if info is not None:
        if role not in roles_for(info.geometry):
            raise PlanError(f"Tason {info.name} geometria ei sovi rooliin {themes.ROLE_LABELS[role]}.")
        other = theme_of_layer([t for t in theme_list if t is not theme], info)
        if other is not None:
            raise PlanError(
                f"Taso {info.name} on jo teemalla {theme_label(other)}: taso voi olla vain yhdellä teemalla."
            )
    if role == themes.BOUNDARY_ROLE:
        if info is None:
            theme.boundary = None
            return [f"Teemalta {theme_label(name)} poistettiin rajaustaso."]
        if theme.boundary is None or not _same_layer(theme.boundary, info):
            theme.boundary = new_boundary_source(info)
        return [f"Teeman {theme_label(name)} rajaustaso: {info.name}."]
    common = common_fields(theme_list)
    kept = [layer for layer in theme.layers if layer.role != role]
    if info is None:
        theme.layers = kept
        if not theme.layers and theme.boundary is None:
            raise PlanError("Teemalla on oltava vähintään yksi taso: poista teema rivin valikosta.")
        return [f"Teemalta {theme_label(name)} poistettiin {themes.ROLE_LABELS[role]}."]
    same = next((layer for layer in theme.layers if layer.role == role and _same_layer(layer, info)), None)
    theme.layers = [*kept, same or new_layer_source(info, role, common)]
    return [f"Teeman {theme_label(name)} {themes.ROLE_LABELS[role]}: {info.name}."]


def common_fields(theme_list: list[ThemeSource]) -> dict[str, str | None]:
    """The fields of the title, text and letter code shared by the layers: the most common
    choice of each (the first in a tie); None = no layer has one."""
    layers = [layer for theme in theme_list for layer in theme.layers]
    out: dict[str, str | None] = {}
    for attribute in COMMON_ATTRIBUTES:
        counts: dict[str, int] = {}
        for layer in layers:
            value = getattr(layer, attribute)
            if value:
                counts[value] = counts.get(value, 0) + 1
        out[attribute] = max(counts, key=lambda v: counts[v]) if counts else None
    return out


def field_union(infos: list[LayerInfo]) -> list[str]:
    """The fields of the layers in the order found (for the common field lists)."""
    return list(dict.fromkeys(f for info in infos for f in info.fields))


def set_common_field(
    theme_list: list[ThemeSource], fields_of: dict[str, tuple[str, ...]], attribute: str, value: str | None
) -> list[str]:
    """A common field changed: every layer that had the common choice gets the new one, if the
    layer has the field (``fields_of``: layer key → its fields). A layer's own choice is kept.
    Returns the layers that keep their own field."""
    if attribute not in COMMON_ATTRIBUTES:
        raise PlanError(f"Tuntematon kenttä {attribute}.")
    old = common_fields(theme_list)[attribute]
    notes = []
    for theme in theme_list:
        for layer in theme.layers:
            current = getattr(layer, attribute)
            if current not in (old, None, ""):
                continue
            fields = fields_of.get(layer_key(layer))
            if value and fields is not None and value not in fields:
                notes.append(
                    f"Tasolla {layer_key(layer)} ei ole kenttää {value}: sen {field_label(attribute)} on "
                    f"{current or 'valitsematta'}."
                )
                continue
            setattr(layer, attribute, field_choice(attribute, value))
    return notes


def layer_overrides(layer: LayerSource, common: dict[str, str | None]) -> dict[str, str | None]:
    """The fields of a layer that differ from the common ones (and the exported description of
    its objects, which is never common)."""
    out = {a: getattr(layer, a) for a in COMMON_ATTRIBUTES if (getattr(layer, a) or None) != common.get(a)}
    if layer.description_field:
        out["description_field"] = layer.description_field
    return out


def national_theme_choices(kb: KnowledgeBase) -> list[tuple[str, str, str]]:
    """(URI, "01 Alue- ja yhdyskuntarakenne", description) of the valid codes of the code list
    kaavoitusteema (from the knowledge base, not hard-coded)."""
    return [
        (c.uri, f"{c.value} {c.name.get('fi', '')}".strip(), c.description.get("fi", ""))
        for c in kb.index.codes(themes.PLANNING_THEMES)
    ]


def national_theme_names(kb: KnowledgeBase, codes: list[CodeRef]) -> list[str]:
    names = {uri: label for uri, label, _ in national_theme_choices(kb)}
    return [names.get(c.uri, c.uri.rsplit("/", 1)[-1]) for c in codes]


def set_national_themes(kb: KnowledgeBase, theme_list: list[ThemeSource], name: str, uris: list[str]) -> None:
    """The national planning themes of a theme (zero or more, K-9) in the order of the code list."""
    theme = theme_list[_theme_index(theme_list, name)]
    order = [uri for uri, _, _ in national_theme_choices(kb)]
    unknown = [u for u in uris if u not in order]
    if unknown:
        raise PlanError(f"Koodia {unknown[0]} ei ole koodistossa {themes.PLANNING_THEMES}.")
    version = kb.codelist_version(themes.PLANNING_THEMES)
    theme.national_themes = [CodeRef(uri, version) for uri in order if uri in set(uris)]
    theme.national_from = "kayttaja"


@dataclass(frozen=True)
class ThemeCell:
    """A cell of the theme table: the count (or *✓* for the boundary) and the full text."""

    text: str
    tooltip: str
    layers: tuple[str, ...] = ()  # the layer keys
    count: int = 0
    copies: int = 0


@dataclass(frozen=True)
class ThemeRow:
    name: str
    label: str  # with ★ for the main theme
    main: bool
    cells: dict[str, ThemeCell]  # role → cell (the boundary too)
    national: str  # "2 teemaa"
    national_tip: str
    tooltip: str


def _count_word(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def layer_counts(
    features: list[PlanFeature] | None = None, data: SourceData | None = None
) -> tuple[dict[str, int], dict[str, int]]:
    """(layer → features read, layer → features that are copies of another source's object)."""
    counts: dict[str, int] = {}
    copies: dict[str, int] = {}
    if data is not None:
        for feature in data.features:
            counts[feature.layer] = counts.get(feature.layer, 0) + 1
    for feature in features or []:
        if data is None:
            for layer, _ in feature.sources():
                counts[layer] = counts.get(layer, 0) + 1
        for copy_ in feature.copies:
            copies[copy_.layer] = copies.get(copy_.layer, 0) + 1
    return counts, copies


def _boundary_cell(theme: ThemeSource, data: SourceData | None) -> ThemeCell:
    source = theme.boundary
    if source is None:
        return ThemeCell(
            "–", f"Teemalla {theme_label(theme.name)} ei ole rajaustasoa. Valitse se, jos teemalla on rajaus."
        )
    key = layer_key(source)
    boundary = None
    if data is not None:
        boundary = data.boundaries.get(theme.name) if data.boundaries else data.boundary
    fields = [
        f"nimi {source.name_field or '–'}",
        f"numero {source.number_field or '–'}",
        f"yleismääräysten otsikko {source.general_title_field or '–'}",
        f"teksti {source.general_text_field or '–'}",
    ]
    tip = [f"Rajaustaso {key}. Kentät: {', '.join(fields)}."]
    text = "✓"
    if source.general_text_field:
        if boundary is not None and not (boundary.general_text or "").strip():
            tip.append(f"Kenttä {source.general_text_field} on tyhjä: teemalla ei ole yleismääräyksiä.")
        else:
            text = "✓ yleism."
            tip.append("Teeman yleismääräyksistä tulee oma yleismääräysryhmä.")
            if boundary is not None:
                tip.append(f"Alku: {_start(boundary.general_text or '', 160)}")
    else:
        tip.append("Yleismääräysten tekstikenttää ei ole valittu: teemalla ei ole yleismääräyksiä.")
    return ThemeCell(text, "\n".join(tip), (key,), 1)


def _role_cell(
    theme: ThemeSource,
    role: str,
    counts: dict[str, int],
    copies: dict[str, int],
    common: dict[str, str | None],
    read: bool,
) -> ThemeCell:
    layers = [layer for layer in theme.layers if layer.role == role]
    if not layers:
        return ThemeCell("–", f"Teemalla {theme_label(theme.name)} ei ole tasoa: {themes.ROLE_LABELS[role]}.")
    keys = tuple(layer_key(layer) for layer in layers)
    missing = [k for k in keys if k not in counts]
    count = sum(counts.get(k, 0) for k in keys)
    copied = sum(copies.get(k, 0) for k in keys)
    tips = []
    for layer in layers:
        own = layer_overrides(layer, common)
        fields = ", ".join(f"oma {field_label(a)} {v or '–'}" for a, v in own.items())
        tips.append(
            f"Taso {layer_key(layer)}: {counts.get(layer_key(layer), 0)} kohdetta"
            + (f" ({fields})" if fields else "")
            + "."
        )
    if missing and not read:
        return ThemeCell(
            "puuttuu", "\n".join([*tips, f"Tasoa ei löydy projektista: {', '.join(missing)}."]), keys
        )
    text = str(count)
    if copied:
        text = f"{copied} kopiota" if copied == count else f"{count} ({copied} kopiota)"
        tips.append(
            f"{_count_word(copied, 'kohde on kopio', 'kohdetta on kopioita')} muiden teemojen kohteista: kopio "
            "yhdistetään samaksi kaavakohteeksi."
        )
    if len(layers) > 1:
        text = f"{text} ({len(layers)} tasoa)"
    return ThemeCell(text, "\n".join(tips), keys, count, copied)


def theme_rows(
    kb: KnowledgeBase,
    theme_list: list[ThemeSource],
    main: str,
    *,
    counts: dict[str, int] | None = None,
    features: list[PlanFeature] | None = None,
    data: SourceData | None = None,
) -> list[ThemeRow]:
    """The rows of the theme table: the boundary (and whether the theme has general
    regulations), the features by role (and the copies once gathered), the national themes and
    the main theme ★. ``counts`` (layer → features) are the layers' counts before reading."""
    read_counts, copies = layer_counts(features, data)
    known = read_counts if (data is not None or features) else dict(counts or {})
    read = data is not None or bool(features)
    common = common_fields(theme_list)
    rows = []
    for theme in theme_list:
        cells = {themes.BOUNDARY_ROLE: _boundary_cell(theme, data)}
        for role in themes.ROLES[1:]:
            cells[role] = _role_cell(theme, role, known, copies, common, read)
        names = national_theme_names(kb, theme.national_themes)
        count = len(names)
        national = _count_word(count, "teema", "teemaa") if count else "–"
        national_tip = (
            "Kansalliset kaavoitusteemat:\n" + "\n".join(names)
            if names
            else "Ei kansallista kaavoitusteemaa: teeman kaavamääräykset viedään ilman sen teemaa. Valitse "
            "teemat, jos ne tiedetään."
        )
        if names and theme.national_from == "nimi":
            national += ", päätelty nimestä"
            national_tip += "\nPäätelty teeman nimestä: tarkista ja vaihda tarvittaessa."
        is_main = bool(main) and theme.name == main and len(theme_list) > 1
        label = ("★ " if is_main else "") + theme_label(theme.name)
        tooltip = theme_label(theme.name)
        if is_main:
            tooltip += "\n★ Pääteema: sen aluevaraustasolla ovat kaikki aluevaraukset, ja kaavan aluerajaus, nimi ja numero tulevat sen rajaustasolta."
        if not theme.name:
            tooltip += "\nYhden kartan aineisto on yksi teema. Anna teemalle nimi, jos lisäät muita teemoja."
        rows.append(ThemeRow(theme.name, label, is_main, cells, national, national_tip, tooltip))
    return rows


def theme_table_hint(theme_list: list[ThemeSource]) -> str:
    """The line under the table: what to do next, in plain words."""
    if not theme_list:
        return (
            "Aloita painamalla + Uusi teema… ja valitse teeman tasot. Yhden kartan aineisto on yksi teema; "
            "usean teemakartan aineistossa jokainen kartta on oma teemansa."
        )
    missing = [theme_label(t.name) for t in theme_list if any(not layer.role for layer in t.layers)]
    if missing:
        return f"Valitse tasojen roolit teemalle {', '.join(missing)} (rivin valikko Tasot…)."
    if not any(t.boundary is not None for t in theme_list):
        return "Valitse kaavan rajaustaso (sarake Rajaus): siitä tulevat kaavan aluerajaus, nimi ja numero."
    return "Solun painikkeesta voit vaihtaa tason tai antaa tasolle omat kentät (Kentät…)."


def main_theme_text(theme_list: list[ThemeSource], chosen: str, used: str) -> str:
    """The line of the main theme under the table."""
    if len(theme_list) < 2:
        return ""
    head = "★ Pääteema: sen aluevaraustasolla ovat kaikki aluevaraukset, ja kaavan aluerajaus, nimi ja numero tulevat sen rajaustasolta."
    if chosen:
        return f"{head} Valittu: {chosen}."
    if used:
        return f"{head} Päätelty aineistosta: {used}. Voit valita toisen."
    return f"{head} Se päätellään aineistosta, kun kokoat kaavamääräykset, tai voit valita sen."


def main_theme_change_text(project: ConversionProject | None, new: str) -> str:
    """Asked before the main theme is changed in a converted plan (plan chapter 4.7): the keys of
    the area reservations come from the main theme. "" = nothing to ask."""
    if project is None or project.plan_source is None:
        return ""
    old = project.plan_source.main_theme_used
    if not old or not new or new == old:
        return ""
    return (
        f"Pääteema vaihtuu: {old} → {new}. Aluevarausten tunnisteet (planObjectKey) tulevat pääteeman tasolta, "
        "joten ne muuttuvat, kun kaava muunnetaan uudelleen. Jos kaava on jo tuotu Arhoon, uudelleentuonti tekee "
        "aluevarauksista uudet kohteet. Vaihdetaanko pääteema?"
    )


@dataclass
class GatherResult:
    """Step 1 → 2 (*Kokoa kaavamääräykset*): the copies combined and the groups gathered."""

    grouping: Grouping
    main: str
    boundary: Boundary | None
    data_notes: list[str]
    notes: list[str]


def gather(kb: KnowledgeBase, settings: PlanSettings, data: SourceData) -> GatherResult:
    """The copies as one object (as :func:`build` does) and the groups, without converting."""
    features, main, boundary, data_notes, notes = combine_copies(kb, settings.source, data)
    grouping = group_features(features)
    return GatherResult(grouping, main, boundary, data_notes, [*data.warnings, *notes, *grouping.problems])


def copies_text(features: list[PlanFeature]) -> str:
    """The summary line of the copies in step 2 ("" = no copies)."""
    with_copies = [f for f in features if f.copies]
    if not with_copies:
        return ""
    reservations = sum(1 for f in with_copies if f.feature_type == "aluevaraus")
    others = len(with_copies) - reservations
    parts = []
    if reservations:
        parts.append(_count_word(reservations, "aluevaraus", "aluevarausta"))
    if others:
        parts.append(_count_word(others, "muu kohde", "muuta kohdetta"))
    sources = sum(1 + len(f.copies) for f in features)
    return (
        f"Kopiot: {' ja '.join(parts)} on useammalla teemalla, ja ne yhdistettiin. Kaavakohteita {len(features)} "
        f"(lähdekohteita {sources})."
    )


@dataclass(frozen=True)
class DataNoteRow:
    """A line of *Aineiston huomiot* with what its selection shows on the map."""

    text: str
    selection: dict[str, list]  # layer → fids: the objects named and all their copies
    boundaries: tuple[str, ...] = ()  # the themes whose boundary the note is about


def data_note_rows(
    notes: list[str], features: list[PlanFeature], theme_list: list[ThemeSource]
) -> list[DataNoteRow]:
    """The data notes (K-3, K-4, K-6) with the features they name (``taso/fid``) and their
    copies, and for a note on boundaries the boundaries of the themes it names."""
    rows = []
    for note in notes:
        selection: dict[str, list] = {}
        for feature in features:
            named = any(
                re.search(rf"(?<![\w/]){re.escape(str(layer))}/{re.escape(str(fid))}(?![\w])", note)
                for layer, fid in feature.sources()
            )
            if named:
                for layer, fid in feature.sources():
                    selection.setdefault(layer, [])
                    if fid not in selection[layer]:
                        selection[layer].append(fid)
        boundaries: tuple[str, ...] = ()
        if "rajau" in note:
            boundaries = tuple(
                t.name
                for t in theme_list
                if t.name and t.boundary is not None and re.search(rf"\b{re.escape(t.name)}\b", note)
            )
        rows.append(DataNoteRow(note, selection, boundaries))
    return rows


def data_notes_of(project: ConversionProject | None) -> list[str]:
    if project is None or not project.provenance:
        return []
    return list(project.provenance[0].details.get("aineiston_huomiot") or [])


@dataclass(frozen=True)
class BoundaryDifference:
    """A theme's boundary compared with the main theme's in QGIS (symmetric difference, plan
    chapter 4.4): the area that remains wider than the tolerance and its geometry (GeoJSON in
    the export system)."""

    theme: str
    layer: str
    area: float
    geometry: dict[str, Any] | None = None


def boundary_note(difference: BoundaryDifference, main: str) -> str:
    from kaavamaaraysavustaja.core.geometry import format_area

    return (
        f"Teeman {difference.theme} rajaus eroaa pääteeman {main} rajauksesta: ero {format_area(difference.area)} "
        "(symmetrinen erotus QGISissa). Kaavan aluerajaus tulee pääteemasta: tarkista, ettei teeman kohteita jää "
        "rajauksen ulkopuolelle."
    )


def with_boundary_differences(
    notes: list[str], differences: list[BoundaryDifference], compared: list[str], main: str
) -> list[str]:
    """The data notes with the QGIS comparison of the boundaries (``compared``: the themes whose
    boundary QGIS compared): it replaces the vertex comparison of those themes, also when QGIS
    finds no difference wider than the tolerance."""
    out = []
    for note in notes:
        about = next((t for t in compared if note.startswith(f"Teeman {t} rajaus eroaa")), None)
        if about is None:
            out.append(note)
    out += [boundary_note(d, main) for d in differences]
    return out


def apply_boundary_differences(
    project: ConversionProject | None,
    notes: list[str],
    differences: list[BoundaryDifference],
    compared: list[str],
    main: str,
) -> list[str]:
    """:func:`with_boundary_differences`, also into the project's data notes (and report)."""
    found = with_boundary_differences(notes, differences, compared, main)
    if project is not None and project.provenance:
        details = project.provenance[0].details
        if found:
            details["aineiston_huomiot"] = found
        else:
            details.pop("aineiston_huomiot", None)
    return found


def theme_general_rows(
    units: list[SourceUnit],
    theme_list: list[ThemeSource],
    data: SourceData | None,
    general_themes: dict[str, str] | None = None,
) -> list[GroupRow]:
    """The general regulations in the table of step 2: one row per theme with themes (K-7)."""
    if len(theme_list) <= 1:
        theme = theme_list[0] if theme_list else None
        boundary = data.boundary if data is not None else None
        rows = general_rows(units, boundary, theme.boundary if theme else None)
        label = (theme.name,) if theme is not None and theme.name else ()
        return [dataclasses.replace(r, themes=label) for r in rows]
    from kaavamaaraysavustaja.core import workflow

    general_themes = general_themes or {}
    found = [u for u in units if u.kind == "yleismaarays"]
    rows = []
    if found:
        for unit in found:
            theme = general_themes.get(unit.id, "")
            status = workflow.STATUS_TEXT[workflow.unit_status(unit)] if unit.proposal is not None else ""
            rows.append(
                GroupRow(
                    unit.id,
                    unit.heading or GENERAL_TITLE,
                    GENERAL_TYPE,
                    0,
                    _start(unit.normalized_text),
                    status or "uusi ryhmä",
                    themes=(theme,) if theme else (),
                )
            )
        return rows
    number = len(units)
    for theme in theme_list:
        boundary = (data.boundaries.get(theme.name) if data.boundaries else data.boundary) if data else None
        unit, _ = general_unit(boundary, theme.boundary, number + 1, theme.name)
        if unit is None:
            continue
        number += 1
        rows.append(
            GroupRow(
                unit.id,
                unit.heading or "",
                GENERAL_TYPE,
                0,
                _start(unit.normalized_text),
                "uusi ryhmä",
                themes=(theme.name,),
            )
        )
    return rows


def theme_general_text(
    units: list[SourceUnit],
    theme_list: list[ThemeSource],
    data: SourceData | None,
    general_themes: dict[str, str] | None = None,
) -> str:
    """What the plan gets as general regulations (steps 2 and 4), by theme when there are many."""
    if len(theme_list) <= 1:
        theme = theme_list[0] if theme_list else None
        return general_text(units, data.boundary if data else None, theme.boundary if theme else None)
    rows = theme_general_rows(units, theme_list, data, general_themes)
    with_text = [t for t in theme_list if t.boundary is not None and t.boundary.general_text_field]
    if not with_text:
        return (
            "Ei yleismääräyksiä: valitse teeman rajaustason yleismääräysten tekstikenttä (solun painike Kentät…), jos "
            "teemalla on yleismääräyksiä."
        )
    if not rows:
        if data is None:
            names = ", ".join(t.name for t in with_text)
            return f"Yleismääräykset luetaan teemojen {names} rajaustasoilta, kun kokoat kaavamääräykset."
        return "Ei yleismääräyksiä: teemojen rajaustasojen yleismääräyskentät ovat tyhjiä."
    by_theme = ", ".join(f"{r.themes[0]}" for r in rows if r.themes)
    return (
        f"{_count_word(len(rows), 'yleismääräysryhmä', 'yleismääräysryhmää')} teemoittain ({by_theme}): koskevat koko "
        "kaava-aluetta, eivät liity kaavakohteisiin."
    )


def plan_themes_text(source: PlanSource | None, project: ConversionProject | None = None) -> str:
    """Step 4: the main theme and the general regulation groups by theme ("" = one theme)."""
    theme_list = themes_of(source)
    if len(theme_list) < 2 or source is None:
        return ""
    main = source.main_theme or source.main_theme_used
    how = "valittu" if source.main_theme else "päätelty aineistosta"
    lines = []
    if main:
        lines.append(f"Pääteema {main} ({how}): kaavan aluerajaus, nimi ja numero tulevat sen rajaustasolta.")
    else:
        lines.append(
            "Pääteema päätellään, kun kaava muunnetaan: siitä tulevat kaavan aluerajaus, nimi ja numero."
        )
    if project is not None and project.plan_source is not None:
        general = project.plan_source.general_themes
        counts = {t.name: sum(1 for name in general.values() if name == t.name) for t in theme_list}
        parts = [f"{name} {count}" for name, count in counts.items()]
        lines.append(f"Yleismääräysryhmät teemoittain: {', '.join(parts)}.")
    return " ".join(lines)


def national_missing_text(source: PlanSource | None) -> str:
    """Step 6 (K-9): the themes without a national planning theme ("" = none, or one-map data)."""
    missing = [theme_label(t.name) for t in (source.themes if source else []) if not t.national_themes]
    if not missing:
        return ""
    if len(missing) == 1:
        return (
            f"Teemalla {missing[0]} ei ole kansallista kaavoitusteemaa: sen kaavamääräykset viedään ilman sen teemaa. "
            "Valitse teemat vaiheessa 1 Tasot (sarake Kansalliset), jos ne tiedetään. Tämä ei estä vientiä."
        )
    return (
        f"Teemoilla {', '.join(missing)} ei ole kansallista kaavoitusteemaa: niiden kaavamääräykset viedään ilman "
        "niiden teemaa. Valitse teemat vaiheessa 1 Tasot (sarake Kansalliset), jos ne tiedetään. Tämä ei estä vientiä."
    )


def settings_from_project(project: ConversionProject) -> PlanSettings:
    """The settings of a saved plan project (layers and themes, plan form, letter codes, policy
    choices)."""
    import copy

    if project.plan_source is None:
        raise PlanError("Muunnosprojektissa ei ole kaavaa aineistosta (tasoja ja kaavan tietoja).")
    source = copy.deepcopy(project.plan_source)
    overrides = {c.id: c.option for c in project.policy_choices if c.source == "kayttaja"}
    plan = dict(source.plan)
    if project.plan is not None:
        plan.setdefault("srid", project.plan.srid)
        plan.setdefault("kaavataso", project.meta.plan_level)
    return PlanSettings(source, plan, [], overrides, None, None, dict(source.letter_codes))


def project_for_saving(
    project: ConversionProject, settings: PlanSettings, decisions: list[Decision]
) -> ConversionProject:
    """A copy to save: the present settings and all the user's answers (also those not applied
    yet), so that the project reopens in the same state."""
    import copy

    saved = copy.deepcopy(project)
    if saved.plan_source is not None:
        saved.plan_source.plan = dict(settings.plan)
        saved.plan_source.letter_codes = dict(settings.letter_codes)
    saved.decisions = list(decisions)
    return saved


def unconverted_project(
    kb: KnowledgeBase, settings: PlanSettings, decisions: list[Decision], overrides: dict[str, str]
) -> ConversionProject:
    """The state before the conversion as a project (T-28 H6): the layers, the plan form, the
    letter codes, the decisions and the policy choices; no groups and no plan information
    (``project.plan`` is None). The same format as a converted plan, so the recovery file and
    *Tallenna* need no other format; :func:`settings_from_project` reads it back."""
    from kaavamaaraysavustaja.core.model import Meta
    from kaavamaaraysavustaja.core.policy import PolicyError, PolicyLibrary

    source = copy.deepcopy(settings.source)
    source.plan = dict(settings.plan)
    source.letter_codes = dict(settings.letter_codes)
    try:
        choices = PolicyLibrary.load(kb.directory / kb.manifest["linjaukset"]).resolve(overrides)
    except PolicyError:
        choices = []
    return ConversionProject(
        meta=Meta(plan_level=str(settings.plan.get("kaavataso") or "yleiskaava"), mode="vooka"),
        policy_choices=choices,
        decisions=list(decisions),
        plan_source=source,
    )


# -- the settings file: export and import (T-28 H4) ------------------------------------------------
#
# *Vie asetukset…* writes the present choices into the YAML that ``kma kaava`` reads
# (:func:`load_settings`); *Tuo asetukset…* reads such a file, also a part of it
# (:func:`settings_from_yaml`), shows a summary (:func:`import_summary`) and takes the parts the
# user ticks (:func:`merge_settings`). Importing never replaces the user's own letter codes or
# decisions: a conflict keeps the user's choice and is listed. The coordinate system of the export
# (``srid``) and the output folder (``ulos``) are not written: ``kma kaava`` uses the system of the
# layers and QGIS the choice of step 6 Vienti.

SETTINGS_SUFFIXES = (".yaml", ".yml")
PLAN_FIELD_ORDER = (
    "nimi",
    "numero",
    "kaavataso",
    "kaavalaji",
    "elinkaari",
    "oikeusvaikutteisuus",
    "mittakaava",
    "kuvaus",
    "kunta",
)
SETTINGS_TEXT_ORDER = ("kirjaintunnukset", "ratkaisut", "linjaukset", "kaava", "tasot")
_COUNT_WORDS = {
    "kirjaintunnukset": ("kirjaintunnus", "kirjaintunnusta"),
    "ratkaisut": ("ratkaisu", "ratkaisua"),
    "linjaukset": ("linjaus", "linjausta"),
    "tasot": ("taso", "tasoa"),
}


def settings_file_path(path: Path | str) -> Path:
    """The file of *Vie asetukset…*: ``.yaml`` is added unless the name has it (or ``.yml``)."""
    path = Path(path)
    return path if path.suffix.lower() in SETTINGS_SUFFIXES else path.with_name(path.name + ".yaml")


def existing_settings_file(path: Path | str) -> Path | None:
    """The file exists already: ask before replacing it (the view's question)."""
    path = settings_file_path(path)
    return path if path.exists() else None


def write_settings(path: Path | str, text: str, *, overwrite: bool = False) -> Path:
    """Write the settings file; an existing file is never replaced without ``overwrite``."""
    path = settings_file_path(path)
    if path.exists() and not overwrite:
        raise PlanError(f"Tiedosto {path} on jo olemassa: sitä ei korvata kysymättä.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _relative(path_text: str, base: Path) -> str:
    """A file path relative to the settings file (as ``kma kaava`` reads it); a source that is no
    file path (e.g. a database) as such."""
    path = Path(path_text)
    if is_database_source(path_text) or not path.is_absolute():
        return path_text
    try:
        return Path(os.path.relpath(path.resolve(), base)).as_posix()
    except ValueError:  # another drive (Windows)
        return path.as_posix()


def _boundary_item(source: BoundarySource, base: Path) -> dict[str, Any]:
    item: dict[str, Any] = {"tiedosto": _relative(source.path, base)}
    for key, value in (
        ("taso", source.layer),
        ("nimikentta", source.name_field),
        ("numerokentta", source.number_field),
    ):
        if value:
            item[key] = value
    # The general regulation fields also when none was chosen on purpose ("" is not guessed).
    for key, value in (
        ("yleismaaraysotsikkokentta", source.general_title_field),
        ("yleismaaraystekstikentta", source.general_text_field),
    ):
        if value is not None:
            item[key] = value
    return item


def _layer_item(source: LayerSource, base: Path, common: dict[str, str] | None = None) -> dict[str, Any]:
    """A layer of a theme (settings version 2): its role and the fields it does not share."""
    common = common or {}
    role = source.role or themes.FEATURE_TYPE_ROLE.get(source.feature_type, "")
    item: dict[str, Any] = {"tiedosto": _relative(source.path, base)}
    for key, value in (
        ("taso", source.layer),
        ("rooli", role),
        ("otsikkokentta", source.title_field),
        ("tekstikentta", source.text_field),
        ("kirjaintunnuskentta", source.letter_code_field),
        ("nimikentta", source.name_field),
        ("kuvauskentta", source.description_field),
        ("taustakuvauskentta", source.background_field),
    ):
        if value and common.get(key) != value:
            item[key] = value
    for key, value in (("nimikentta", source.name_field), ("taustakuvauskentta", source.background_field)):
        if value == "":  # none chosen on purpose: not guessed when read
            item[key] = ""
    return item


def _theme_sections(source: PlanSource, base: Path) -> list[dict[str, Any]]:
    """``kentat`` (the fields every layer shares), ``paateema`` and ``teemat`` (K-11)."""
    theme_list = themes_of(source)
    layers = [layer for t in theme_list for layer in t.layers]
    if not theme_list:
        return []
    common: dict[str, str] = {}
    for key, attribute in zip(COMMON_FIELDS, COMMON_ATTRIBUTES, strict=True):
        values = {getattr(layer, attribute) or "" for layer in layers}
        if len(values) == 1 and next(iter(values)):
            common[key] = next(iter(values))
    sections: list[dict[str, Any]] = []
    if common:
        sections.append({"kentat": common})
    if source.main_theme:
        sections.append({"paateema": source.main_theme})
    if source.theme_project:
        sections.append({"teemaprojekti": True})
    items = []
    for theme in theme_list:
        item: dict[str, Any] = {}
        if theme.name:
            item["nimi"] = theme.name
        if theme.national_themes:
            item["kansalliset_teemat"] = [c.uri for c in theme.national_themes]
        tasot = []
        if theme.boundary is not None:
            tasot.append({**_boundary_item(theme.boundary, base), "rooli": themes.BOUNDARY_ROLE})
        tasot += [_layer_item(layer, base, common) for layer in theme.layers]
        item["tasot"] = tasot
        items.append(item)
    sections.append({"teemat": items})
    return sections


def settings_to_yaml(
    settings: PlanSettings,
    decisions: list[Decision],
    overrides: dict[str, str],
    path: Path | str,
    *,
    project: ConversionProject | None = None,
) -> str:
    """The present choices in the YAML of ``kma kaava``: the layers and fields, ``kaava``,
    ``ratkaisut`` (also K16), ``linjaukset`` and ``kirjaintunnukset`` with the titles as written
    (from the settings or, for an opened project, from its groups). Paths are relative to
    ``path``. No keys or anything secret: the settings hold none."""
    from datetime import date

    from kaavamaaraysavustaja import __version__
    from kaavamaaraysavustaja.core import decisions as decision_log

    base = settings_file_path(path).resolve().parent
    sections: list[dict[str, Any]] = [{"versio": SETTINGS_VERSION}]
    sections += _theme_sections(settings.source, base)
    plan_values = {
        k: settings.plan[k]
        for k in PLAN_FIELD_ORDER
        if k in settings.plan and settings.plan[k] not in (None, "")
    }
    if plan_values:
        sections.append({"kaava": plan_values})
    if overrides:
        sections.append({"linjaukset": dict(overrides)})
    if decisions:
        sections.append({"ratkaisut": [decision_log.decision_item(d) for d in decisions]})
    if settings.letter_codes:
        names = {fold_key(u.heading): u.heading for u in (project.units if project else []) if u.heading}
        names.update(settings.headings)
        sections.append(
            {"kirjaintunnukset": {names.get(k) or k: v for k, v in settings.letter_codes.items()}}
        )
    header = [
        "# Kaavamääräysavustajan kaavan asetukset: kma kaava -komennon asetustiedosto (ADR-0025).",
        f"# Tallennettu paneelista (Tallenna nimellä… → vain kaavan asetukset) Kaavamääräysavustajan versiolla {__version__}, "
        f"{date.today():%d.%m.%Y}.",
        "# Polut ovat suhteessa tähän tiedostoon. Tiedostossa ei ole API-avaimia eikä muuta salaista.",
        "# Viennin koordinaattijärjestelmää (srid) ja tuloskansiota (ulos) ei viedä: kma kaava käyttää",
        "# lähdetasojen järjestelmää ja QGIS vaiheen 6 Vienti valintaa.",
        "# Käyttö: kma kaava <tämä tiedosto> --ulos <kansio> tai paneelissa Avaa… → vain kaavan asetukset",
    ]
    body = [
        yaml.safe_dump(
            section, allow_unicode=True, sort_keys=False, width=1_000_000, default_flow_style=False
        )
        for section in sections
    ]
    return "\n".join(header) + "\n\n" + "\n".join(body)


@dataclass(frozen=True)
class ImportPart:
    """A check box of *Tuo asetukset…*: a part of the file."""

    key: str  # one of SETTINGS_PARTS
    label: str
    count: int  # items in the file (kaava: fields)
    text: str  # e.g. "7 kirjaintunnusta", "4 tasoa ja aluerajaus"
    available: bool  # in the file


@dataclass
class ImportNotice:
    """What the import took and what it did not (conflicts keep the user's choice)."""

    taken: dict[str, int] = field(default_factory=dict)  # part → items taken
    boundary: bool = False  # the boundary layer was taken
    conflicts: list[str] = field(default_factory=list)
    unknown_headings: list[str] = field(default_factory=list)
    missing_layers: list[str] = field(default_factory=list)
    same: int = 0  # already the same in the present choices
    source: str = ""  # the file name
    themes: int = 0  # themes added (settings version 2)
    national_themes: int = 0  # themes that got the file's national planning themes

    @property
    def text(self) -> str:
        taken = dict(self.taken)
        extra = []
        if self.themes:
            extra.append(_count_word(self.themes, "uusi teema", "uutta teemaa"))
        if self.national_themes:
            extra.append(f"kansalliset kaavoitusteemat {self.national_themes} teemalle")
        if taken.get("tasot") == 0 and not self.boundary and extra:
            del taken["tasot"]
        return ", ".join(x for x in [_parts_text(taken, self.boundary), *extra] if x)

    @property
    def details(self) -> list[str]:
        """The conflicts, unknown titles and missing layers, one line each (for the log)."""
        lines = list(self.conflicts)
        if self.unknown_headings:
            lines.append(
                "Kirjaintunnukset otsikoille, joita kaavassa ei ole (vain ehdotuksiksi): "
                + ", ".join(self.unknown_headings)
                + "."
            )
        if self.missing_layers:
            lines.append("Tasoja ei löytynyt, joten niitä ei otettu: " + "; ".join(self.missing_layers) + ".")
        return lines


@dataclass
class ImportSummary:
    """The summary before importing: the parts, conflicts, unknown titles and missing layers."""

    source: str
    parts: list[ImportPart]
    text: str  # e.g. "7 kirjaintunnusta, 10 ratkaisua, kaavan tiedot, 4 tasoa"
    conflicts: list[str]
    unknown_headings: list[str]
    missing_layers: list[str]
    notes: list[str]


def _count_text(part: str, count: int, boundary: bool = False) -> str:
    if part == "kaava":
        return "kaavan tiedot"
    if part == "tasot" and not count:
        return "aluerajaus" if boundary else "0 tasoa"
    one, many = _COUNT_WORDS[part]
    return f"{count} {one if count == 1 else many}"


def _parts_text(counts: dict[str, int], boundary: bool = False) -> str:
    return ", ".join(_count_text(p, counts[p], boundary) for p in SETTINGS_TEXT_ORDER if p in counts)


def settings_parts_text(settings: PlanSettings) -> str:
    """What a settings file holds, e.g. "7 kirjaintunnusta, 10 ratkaisua, kaavan tiedot, 4 tasoa"."""
    return _parts_text(_file_counts(settings), _has_boundary(settings))


def _has_boundary(settings: PlanSettings) -> bool:
    return any(t.boundary is not None for t in themes_of(settings.source))


def _file_counts(settings: PlanSettings) -> dict[str, int]:
    counts = {
        "tasot": sum(len(t.layers) for t in themes_of(settings.source)),
        "kaava": len(settings.plan),
        "linjaukset": len(settings.overrides),
        "ratkaisut": len(settings.decisions),
        "kirjaintunnukset": len(settings.letter_codes),
    }
    return {p: counts[p] for p in settings.parts}


def _decision_key(decision: Decision) -> tuple:
    """The question a decision answers: K16 by its group, others by title and letter code."""
    if decision.kind == MERGE_QUESTION:
        return (decision.kind, decision.unit_id or decision.question_id.rsplit("-", 1)[0])
    if decision.heading:
        return (decision.kind, fold_key(decision.heading), decision.letter_code or "")
    return (decision.kind, "", "", decision.unit_id or decision.question_id)


def _decision_label(decision: Decision) -> str:
    return f"{' '.join((decision.heading or decision.question_id).split())} ({decision.kind})"


def _imported_basis(settings: PlanSettings) -> str:
    return "tuodut asetukset" + (f" ({settings.imported_from})" if settings.imported_from else "")


def merge_settings(
    current: PlanSettings,
    imported: PlanSettings,
    chosen: set[str] | list[str] | tuple[str, ...],
    *,
    headings: list[str] | None = None,
    available: Any = None,
) -> tuple[PlanSettings, ImportNotice]:
    """The present settings with the chosen parts of an imported file (a copy; ``current`` is not
    changed). The user's own letter codes and decisions win a conflict, which is listed. Letter
    codes of titles not in the plan (``headings``; None = not known yet) are listed and kept only as
    suggestions. Layers are taken only when found (``available(source)``, by default the file
    exists). All imported letter codes become suggestions (H3 source b)."""
    new = copy.deepcopy(current)
    notice = ImportNotice(source=imported.path.name if imported.path else "")
    chosen = set(chosen) & set(imported.parts)
    exists = available or (lambda source: not is_database_source(source.path) and Path(source.path).exists())

    if "tasot" in chosen and imported.source.themes:
        _merge_themes(new, imported, notice, exists)
    elif "tasot" in chosen:
        imported_source = copy.deepcopy(imported.source)  # one-map data (v1): replaces the layers
        boundary = imported_source.boundary
        if boundary is not None and not exists(boundary):
            notice.missing_layers.append(boundary.path)
            boundary = None
        layers = []
        for source in imported_source.layers:
            if exists(source):
                layers.append(copy.deepcopy(source))
            else:
                notice.missing_layers.append(source.path)
        if boundary is not None or layers:
            current_theme = themes_of(new.source)[0] if len(themes_of(new.source)) == 1 else None
            new.source = PlanSource(
                copy.deepcopy(boundary)
                if boundary is not None
                else (current_theme.boundary if current_theme is not None else None),
                layers or (current_theme.layers if current_theme is not None else []),
                new.source.plan,
                new.source.letter_codes,
                list(new.source.geometry_fixes),
            )
            notice.taken["tasot"], notice.boundary = len(layers), boundary is not None

    if "kaava" in chosen:
        new.plan.update(imported.plan)
        notice.taken["kaava"] = len(imported.plan)

    if "linjaukset" in chosen:
        new.overrides.update(imported.overrides)
        notice.taken["linjaukset"] = len(imported.overrides)

    if "kirjaintunnukset" in chosen:
        known = {fold_key(h) for h in headings} if headings is not None else None
        new.imported_letter_codes = dict(imported.letter_codes)
        new.imported_from = notice.source
        taken = 0
        for key, code in imported.letter_codes.items():
            title = imported.headings.get(key, key)
            own = new.letter_codes.get(key)
            if own == code:
                notice.same += 1
            elif own:
                notice.conflicts.append(
                    f"Kirjaintunnus {title}: sinun valintasi {own}, tiedostossa {code} (sinun valintasi jää)."
                )
            elif known is not None and key not in known:
                notice.unknown_headings.append(title)
            else:
                new.letter_codes[key] = code
                new.headings[key] = title
                taken += 1
        if taken:
            notice.taken["kirjaintunnukset"] = taken

    if "ratkaisut" in chosen:
        existing = {_decision_key(d): d for d in new.decisions}
        taken = 0
        for decision in imported.decisions:
            key = _decision_key(decision)
            own = existing.get(key)
            if own is None:
                new.decisions.append(copy.deepcopy(decision))
                existing[key] = decision
                taken += 1
            elif own.option == decision.option:
                notice.same += 1
            else:
                notice.conflicts.append(
                    f"Ratkaisu {_decision_label(decision)}: sinun valintasi {own.option}, tiedostossa "
                    f"{decision.option} (sinun valintasi jää)."
                )
        if taken:
            notice.taken["ratkaisut"] = taken
    return new, notice


def _codes_text(codes: list[CodeRef]) -> str:
    return ", ".join(c.value for c in codes) or "ei teemoja"


def _merge_themes(new: PlanSettings, imported: PlanSettings, notice: ImportNotice, exists) -> None:
    """*Tuo asetukset…* of a file with themes (version 2), by theme name: a theme of the same
    name keeps the user's layers and gets the file's national themes if it has none (else a
    conflict is listed and the user's choice stays); a new theme is added with the layers found.
    The main theme is taken when none is chosen. Nothing else of the user's is replaced."""
    current = copy.deepcopy(themes_of(new.source))
    main = new.source.main_theme
    layers_taken, national = 0, 0
    for theme in imported.source.themes:
        same = next((t for t in current if t.name.casefold() == theme.name.casefold()), None)
        if same is not None:
            mine, theirs = [c.uri for c in same.national_themes], [c.uri for c in theme.national_themes]
            if not theirs or mine == theirs:
                notice.same += bool(theirs)
            elif not mine or same.national_from == "nimi":  # inferred: the file's choice is better
                same.national_themes = copy.deepcopy(theme.national_themes)
                same.national_from = "kayttaja"
                national += 1
            else:
                notice.conflicts.append(
                    f"Teeman {theme.name} kansalliset kaavoitusteemat: sinun valintasi {_codes_text(same.national_themes)}, "
                    f"tiedostossa {_codes_text(theme.national_themes)} (sinun valintasi jää)."
                )
            continue
        added = ThemeSource(theme.name, copy.deepcopy(theme.national_themes))
        if theme.boundary is not None:
            if exists(theme.boundary):
                added.boundary = copy.deepcopy(theme.boundary)
            else:
                notice.missing_layers.append(f"{theme.boundary.path} ({theme.boundary.layer or ''})")
        for layer in theme.layers:
            if exists(layer):
                added.layers.append(copy.deepcopy(layer))
            else:
                notice.missing_layers.append(f"{layer.path} ({layer.layer or ''})")
        if added.boundary is None and not added.layers:
            continue
        add_theme(current, added)
        layers_taken += len(added.layers)  # the plan object layers, as the summary counts them
        national += bool(added.national_themes)
        notice.themes += 1
    wanted = imported.source.main_theme
    if wanted and not main and any(t.name == wanted for t in current):
        main = wanted
    if layers_taken or national or main != new.source.main_theme:
        new.source = source_of_themes(current, main, new.source)
        notice.taken["tasot"], notice.national_themes = layers_taken, national


def import_summary(
    current: PlanSettings,
    imported: PlanSettings,
    *,
    headings: list[str] | None = None,
    available: Any = None,
) -> ImportSummary:
    """The summary of *Tuo asetukset…* before anything is taken: a check box for each part of the
    file, and the conflicts, unknown titles and missing layers if every part were taken."""
    _, notice = merge_settings(current, imported, set(SETTINGS_PARTS), headings=headings, available=available)
    counts = _file_counts(imported)
    boundary = _has_boundary(imported)
    parts = []
    for key in SETTINGS_PARTS:
        count = counts.get(key, 0)
        text = _count_text(key, count, boundary) if key in counts else "ei tiedostossa"
        if key == "tasot" and key in counts and imported.source.themes:
            n = len(imported.source.themes)
            rajaukset = sum(1 for t in imported.source.themes if t.boundary is not None)
            text = f"{_count_word(n, 'teema', 'teemaa')}: {count} tasoa ja {rajaukset} rajausta"
        elif key == "tasot" and count and boundary:
            text += " ja aluerajaus"
        parts.append(ImportPart(key, SETTINGS_PART_LABELS[key], count, text, key in counts))
    notes = []
    if headings is None and "kirjaintunnukset" in counts:
        notes.append(
            "Kaavan otsikoita ei voi vielä verrata tiedoston otsikoihin: kokoa määräykset ensin, niin "
            "tuntemattomat otsikot luetellaan."
        )
    if any(d.kind == MERGE_QUESTION for d in imported.decisions):
        notes.append(
            "Lähes samojen valinnat koskevat ryhmien tunnisteita (esim. u012), joten ne sopivat vain "
            "samaan aineistoon."
        )
    return ImportSummary(
        source=imported.path.name if imported.path else "",
        parts=parts,
        text=_parts_text(counts, boundary),
        conflicts=notice.conflicts,
        unknown_headings=notice.unknown_headings,
        missing_layers=notice.missing_layers,
        notes=notes,
    )


def import_status(notice: ImportNotice, project: ConversionProject | None = None) -> str:
    """The status line after importing: with ``project`` the plan converted with the imported
    choices, without it the choices wait for the conversion."""
    if not notice.taken:
        return "Asetuksia ei tuotu: mitään ei valittu tai kaikki olivat jo käytössä."
    text = f"Asetukset tuotu: {notice.text}."
    if notice.conflicts:
        text += f" Ristiriitoja {len(notice.conflicts)}: omat valintasi jäivät voimaan."
    if project is None:
        return (
            f"{text} Valinnat odottavat muunnosta: ne otetaan käyttöön, kun muunnat kaavan (2 Määräykset → "
            "Muunna ja tarkista)."
        )
    return (
        f"{text} Muunnos ajettu, kirjaintunnus puuttuu vielä {missing_letter_code_count(project)} ryhmältä."
    )


def _types_and_counts(
    units: list[SourceUnit], features: list[PlanFeature]
) -> tuple[dict[str, str], dict[str, int], dict[str, dict[str, list]]]:
    types: dict[str, str] = {}
    counts: dict[str, int] = {}
    where: dict[str, dict[str, list]] = {}
    for feature in features:
        for unit_id in feature.unit_ids():
            types.setdefault(unit_id, feature.feature_type)
            counts[unit_id] = counts.get(unit_id, 0) + 1
            for layer, fid in feature.sources():  # the copies too (ADR-0028)
                where.setdefault(unit_id, {}).setdefault(layer, []).append(fid)
    for unit in units:  # a group merged into another has the other's feature type (same type only)
        if unit.id not in types and unit.duplicates_of in types:
            types[unit.id] = types[unit.duplicates_of]
    return types, counts, where


def features_of(features: list[PlanFeature], unit_id: str) -> dict[str, list]:
    """The features of a group by layer (for selecting them on the map)."""
    return _types_and_counts([], features)[2].get(unit_id, {})


@dataclass(frozen=True)
class GroupRow:
    """A line of the table *Kaavamääräykset koottuna* (plan 4.2)."""

    unit_id: str
    title: str
    feature_type: str  # or GENERAL_TYPE for the general regulations
    count: int
    text: str  # the beginning of the regulation text
    status: str
    letter_code: str = ""
    themes: tuple[str, ...] = ()  # the source themes of its objects and copies (ADR-0028)

    @property
    def themes_text(self) -> str:
        return ", ".join(self.themes)

    @property
    def count_text(self) -> str:
        return WHOLE_PLAN if self.feature_type == GENERAL_TYPE else str(self.count)


def _start(text: str, limit: int = 90) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"


def group_rows(
    units: list[SourceUnit], features: list[PlanFeature], severities: dict[str, str] | None = None
) -> list[GroupRow]:
    """The groups with their feature counts by feature type and what the user should know.
    ``severities``: the plan-level findings of the groups (:func:`group_severities`)."""
    from kaavamaaraysavustaja.core import workflow

    types, counts, _ = _types_and_counts(units, features)
    near, other_type = similar_pairs([u for u in units if u.id in types], types)
    theme_names: dict[str, list[str]] = {}
    for feature in features:
        for unit_id, theme in [
            (feature.unit_id, feature.theme),
            *((c.unit_id, c.theme) for c in feature.copies),
        ]:
            if unit_id and theme and theme not in theme_names.setdefault(unit_id, []):
                theme_names[unit_id].append(theme)
    notes: dict[str, list[str]] = {u.id: [] for u in units}
    for a, b in near:
        notes[a].append(f"lähes sama teksti kuin ryhmällä {b}: päätä yhdistämisestä")
        notes[b].append("lähes sama teksti kuin toisella samannimisellä ryhmällä: päätä yhdistämisestä")
    for a, b in other_type:
        notes[a].append(f"sama määräys myös kohdetyypillä {types[b]}")
        notes[b].append(f"sama määräys myös kohdetyypillä {types[a]}")
    titles: dict[tuple[str, str], list[str]] = {}
    for unit in units:
        if unit.id in types and not unit.duplicates_of:
            titles.setdefault((types[unit.id], fold_key(unit.heading)), []).append(unit.id)
    rows = []
    for unit in units:
        if unit.id not in types:
            continue
        parts = list(notes[unit.id])
        same = titles.get((types[unit.id], fold_key(unit.heading)), [])
        if len(same) > 1 and not any("lähes sama" in p for p in parts):
            parts.append(f"samalla otsikolla {len(same)} ryhmää, tekstit eroavat")
        if unit.duplicates_of:
            parts = ["yhdistetty toisen samannimisen ryhmän tekstiin (valintasi)"]
        if not unit.normalized_text.strip():
            parts.append("ei määräystekstiä: muunnetaan otsikon perusteella")
        if unit.proposal is not None and not unit.duplicates_of:
            severity = (severities or {}).get(unit.id, "")
            parts.insert(0, workflow.STATUS_TEXT[workflow.unit_status(unit, severity)])
        code = (unit.proposal.letter_code if unit.proposal else None) or unit.letter_code or ""
        rows.append(
            GroupRow(
                unit.id,
                unit.heading or "",
                types[unit.id],
                counts.get(unit.id, 0),
                _start(unit.normalized_text),
                "; ".join(parts) or "uusi ryhmä",
                code,
                tuple(theme_names.get(unit.id, [])),
            )
        )
    return rows


def general_rows(
    units: list[SourceUnit], boundary: Boundary | None, source: BoundarySource | None
) -> list[GroupRow]:
    """The general regulations in the table of step 2: the converted group or, before the
    conversion, the group that the boundary's fields will give."""
    from kaavamaaraysavustaja.core import workflow

    found = [u for u in units if u.kind == "yleismaarays"]
    if not found:
        unit, _ = general_unit(boundary, source, len(units) + 1)
        found = [unit] if unit is not None else []
    rows = []
    for unit in found:
        parts = []
        if unit.proposal is not None:
            parts.append(workflow.STATUS_TEXT[workflow.unit_status(unit)])
        no_title = source is not None and (
            not source.general_title_field or (boundary is not None and not boundary.general_title)
        )
        if unit.heading == GENERAL_TITLE and no_title:
            parts.append(f"ei otsikkoa: otsikoksi {GENERAL_TITLE}")
        rows.append(
            GroupRow(
                unit.id,
                unit.heading or GENERAL_TITLE,
                GENERAL_TYPE,
                0,
                _start(unit.normalized_text),
                "; ".join(parts) or "uusi ryhmä",
            )
        )
    return rows


def general_text(units: list[SourceUnit], boundary: Boundary | None, source: BoundarySource | None) -> str:
    """What the plan gets as general regulations (steps 2 and 4), in plain language."""
    if source is None or not source.general_text_field:
        return (
            "Ei yleismääräyksiä: valitse vaiheessa 1 Tasot aluerajauksen yleismääräysten tekstikenttä, jos "
            "kaavalla on yleismääräyksiä."
        )
    rows = general_rows(units, boundary, source)
    fields = general_fields_text(source)
    if not rows:
        if boundary is None:
            return f"Yleismääräykset luetaan aluerajauksen kentistä {fields}, kun kokoat kaavamääräykset."
        return f"Ei yleismääräyksiä: aluerajauksen kenttä {source.general_text_field} on tyhjä."
    return (
        f"Yleismääräysryhmä {rows[0].title} aluerajauksen kentistä {fields}: koskee koko kaava-aluetta, ei "
        "liity kaavakohteisiin."
    )


def missing_titles(features: list[PlanFeature]) -> list[str]:
    """Features without a regulation title: they would get no group (shown as errors)."""
    return [f"{f.layer}/{f.fid}" for f in features if not html_text.one_line(f.title)]


@dataclass
class MergeView:
    """The question K16 of a near-same pair with the difference shown (plan 4.2, K-4)."""

    question: InterpretationQuestion
    a: SourceUnit
    b: SourceUnit
    feature_type: str
    count_a: int
    count_b: int
    difference: str
    chosen: str | None  # the user's answer (None = not answered: separate groups by default)

    @property
    def heading(self) -> str:
        return self.b.heading or ""


def merge_views(
    units: list[SourceUnit], features: list[PlanFeature], decisions: list[Decision]
) -> list[MergeView]:
    types, counts, _ = _types_and_counts(units, features)
    near, _ = similar_pairs([u for u in units if u.id in types], types)
    by_id = {u.id: u for u in units}
    views = []
    for a_id, b_id in near:
        a, b = by_id[a_id], by_id[b_id]
        question = merge_question(a, b, counts.get(a_id, 0), counts.get(b_id, 0))
        chosen = next(
            (
                d.option
                for d in reversed(decisions)
                if d.kind == MERGE_QUESTION and (d.unit_id == b_id or d.question_id == question.id)
            ),
            None,
        )
        views.append(
            MergeView(
                question,
                a,
                b,
                types[a_id],
                counts.get(a_id, 0),
                counts.get(b_id, 0),
                difference_text(a.normalized_text, b.normalized_text),
                chosen,
            )
        )
    return views


def merge_decision(view: MergeView, option: str, basis: str = "") -> Decision:
    """The user's answer to K16 (decision log); takes effect when the plan is converted."""
    from kaavamaaraysavustaja.core import workflow

    if option not in MERGE_OPTIONS:
        raise PlanError(f"Tuntematon vaihtoehto {option!r}.")
    return workflow.decision_for(view.b, view.question, option, basis=basis)


def add_merge_decision(decisions: list[Decision], decision: Decision) -> list[Decision]:
    """A new answer to the same pair replaces the older one."""
    kept = [
        d
        for d in decisions
        if not (
            d.kind == MERGE_QUESTION
            and (d.unit_id == decision.unit_id or d.question_id == decision.question_id)
        )
    ]
    return [*kept, decision]


# -- rule results by severity (plan 4.3, chapter 6) ------------------------------------------


@dataclass(frozen=True)
class CheckLine:
    severity: str
    rule_id: str
    title: str  # what the rule checks
    target: str
    message: str
    unit_id: str = ""  # the group of a group's own rule result ("" = a plan-level rule, see target)
    label: str = ""  # what the user reads as the target: the name of the group, never its id
    more: tuple[str, ...] = ()  # the other objects of the same finding (their targets)
    hint: str = ""  # the rule's advice (``vinkki``) when its title only states the fact


def line_unit_id(line: CheckLine) -> str:
    """The group a rule result concerns ("" = an object, a theme or the plan)."""
    if line.unit_id:
        return line.unit_id
    return line.target.split()[1] if line.target.startswith("ryhmä ") else ""


def line_tip(project: ConversionProject, line: CheckLine) -> str:
    """The objects of a finding by layer and fid (the tooltip)."""
    places = [f"{layer}/{fid}" for _theme, layer, fid in line_sources(project, line).features]
    return ", ".join(places[:MAX_TIP_OBJECTS]) + (" …" if len(places) > MAX_TIP_OBJECTS else "")


MAX_TIP_OBJECTS = 20


def _object_lines(lines: list[CheckLine]) -> list[CheckLine]:
    """The same finding of several objects as one row (ADR-0036)."""
    first = lines[0]
    if len(lines) == 1:
        return lines
    targets = tuple(line.target for line in lines[1:])
    return [replace(first, label=f"{len(lines)} kohdetta", more=targets)]


def check_lines(kb: KnowledgeBase, project: ConversionProject) -> list[CheckLine]:
    """The rule results of the groups and of the whole plan, in plain language, by severity.

    Arho notes (severity ``arho``) are their own class: they rest on Arho's code, not on Ryhti,
    and do not block the export (ADR-0025)."""
    from kaavamaaraysavustaja.core import workflow
    from kaavamaaraysavustaja.core.rules.plan_checks import PlanRuleEngine, is_exported, is_exported_general

    g = workflow.glossary(kb)
    titles = dict(g.rules)
    titles.update(
        {str(r["tunnus"]): str(r.get("otsikko", "")) for r in (kb.rules or {}).get("kaavan_saannot", [])}
    )
    hints = {
        str(r["tunnus"]): str(r["vinkki"])
        for part in ("saannot", "kaavan_saannot")
        for r in (kb.rules or {}).get(part, [])
        if r.get("vinkki")
    }
    lines = []
    for unit in project.units:
        if not (is_exported(unit) or is_exported_general(unit)):
            continue
        for result in unit.proposal.rule_results:
            lines.append(
                CheckLine(
                    result.severity,
                    result.rule_id,
                    titles.get(result.rule_id, ""),
                    f"ryhmä {unit.id} {unit.heading or ''}".strip(),
                    workflow.plain_text(result.message, g),
                    unit.id,
                    group_name(project, unit),
                    hint=hints.get(result.rule_id, ""),
                )
            )
    by_id = {unit.id: unit for unit in project.units}
    same: dict[tuple[str, str], list[CheckLine]] = {}  # the same finding of several objects
    for result in PlanRuleEngine(kb).check(project):
        target = result.target
        unit = by_id.get(target.split()[1]) if target.startswith("ryhmä ") else None
        line = CheckLine(
            result.severity,
            result.rule_id,
            titles.get(result.rule_id, ""),
            target,
            workflow.plain_text(result.message, g),
            label=group_name(project, unit) if unit is not None else target,
            hint=hints.get(result.rule_id, ""),
        )
        if target.startswith("kohde ") and result.case != "geometria":
            same.setdefault((result.rule_id, line.message), []).append(line)
        else:
            lines.append(line)
    for found in same.values():
        lines += _object_lines(found)
    order = {s: n for n, s in enumerate(SEVERITY_ORDER)}
    return sorted(lines, key=lambda line: order.get(line.severity, len(order)))


def group_severities(kb: KnowledgeBase, project: ConversionProject) -> dict[str, str]:
    """The worst severity (virhe or varoitus) of the plan-level rules by group: a group is not
    ready if the check of the whole plan concerns it (ADR-0032 V-1)."""
    from kaavamaaraysavustaja.core.rules.plan_checks import PlanRuleEngine

    if project.plan is None:
        return {}
    found: dict[str, str] = {}
    for result in PlanRuleEngine(kb).check(project):
        if result.severity in ("virhe", "varoitus") and result.target.startswith("ryhmä "):
            unit_id = result.target.split()[1]
            if found.get(unit_id) != "virhe":
                found[unit_id] = result.severity
    return found


# -- the sources of a finding: themes, layers and fids (ADR-0029 part R4, feedback) ------------


@dataclass(frozen=True)
class FindingSources:
    """What a finding concerns in the planners' data: the source features (theme, layer, fid;
    an object with its copies on the layers of other themes) and themes without features (a
    theme's national planning themes, a general regulation group, the plan boundary)."""

    features: tuple[tuple[str, str, int | str], ...] = ()
    themes: tuple[str, ...] = ()


def feature_sources(feature: PlanFeature) -> list[tuple[str, str, int | str]]:
    """(theme, layer, fid) of the object and of its copies."""
    return [(feature.theme, feature.layer, feature.fid), *((c.theme, c.layer, c.fid) for c in feature.copies)]


def unit_sources(project: ConversionProject, unit_id: str) -> FindingSources:
    """The sources of a group: the objects and copies whose own group it is (a copy with another
    title or text has its own, K-4); a general regulation group is its theme's."""
    found: list[tuple[str, str, int | str]] = []
    for feature in project.features:
        if feature.unit_id == unit_id:
            found.append((feature.theme, feature.layer, feature.fid))
        for item in feature.copies:
            if (item.unit_id or feature.unit_id) == unit_id:
                found.append((item.theme, item.layer, item.fid))
    themes: tuple[str, ...] = ()
    source = project.plan_source
    if not found and source is not None and unit_id in source.general_themes:
        themes = (source.general_themes[unit_id],)
    elif not found and source is not None and any(u.id == unit_id for u in general_units(project)):
        theme_list = themes_of(source)
        if len(theme_list) == 1:
            themes = (theme_list[0].name,)
    return FindingSources(tuple(dict.fromkeys(found)), themes)


def _feature_at(project: ConversionProject, layer: str, fid: str) -> PlanFeature | None:
    for feature in project.features:
        if feature.layer == layer and str(feature.fid) == fid:
            return feature
    for feature in project.features:  # a copy's layer and fid
        if any(c.layer == layer and str(c.fid) == fid for c in feature.copies):
            return feature
    return None


def line_sources(project: ConversionProject, line: CheckLine) -> FindingSources:
    """The sources of a rule result: a group's (its own results and ``ryhmä …`` targets), an
    object's with its copies (``kohde taso/fid``), a theme (``teema …``) or the plan boundary
    (``aluerajaus``: the main theme's). The plan itself (``kaava``) has none."""
    target = line.target
    if line.more:
        parts = [line_sources(project, replace(line, target=t, more=())) for t in (target, *line.more)]
        return FindingSources(tuple(dict.fromkeys(f for p in parts for f in p.features)))
    if line.unit_id:
        return unit_sources(project, line.unit_id)
    if target.startswith("ryhmä "):
        return unit_sources(project, target.split()[1])
    if target.startswith("kohde ") and "/" in target:
        layer, fid = target.removeprefix("kohde ").rsplit("/", 1)
        feature = _feature_at(project, layer, fid)
        return FindingSources(tuple(feature_sources(feature))) if feature is not None else FindingSources()
    if target.startswith("teema "):
        return FindingSources(themes=(target.removeprefix("teema "),))
    if target == "aluerajaus" and project.plan_source is not None:
        source = project.plan_source
        main = source.main_theme_used or next((t.name for t in themes_of(source)), "")
        return FindingSources(themes=(main,))
    return FindingSources()


def check_counts(lines: list[CheckLine]) -> dict[str, int]:
    counts = {s: 0 for s in SEVERITY_ORDER}
    for line in lines:
        counts[line.severity] = counts.get(line.severity, 0) + 1
    return counts


def check_summary(lines: list[CheckLine]) -> str:
    c = check_counts(lines)
    text = (
        f"Virheitä {c['virhe']}, varoituksia {c['varoitus']}, huomioita {c['huomio']}, Ryhdin ja koodiston "
        f"ristiriitoja {c['ristiriita']}, Arho-huomioita {c['arho']}."
    )
    if c["virhe"]:
        return text + " Vienti on mahdollinen, mutta Ryhti hylkää kaavan, kunnes virheet on korjattu."
    return text + " Mikään ei estä vientiä."


def open_questions_html(
    kb: KnowledgeBase, project: ConversionProject, decisions: Iterable[Decision] = ()
) -> str:
    """*Avoimet tulkintakysymykset* of the results (ADR-0037): a row for each group with the link
    *Ratkaise →* to its first open question. They are no errors and do not prevent the export."""
    import html

    from kaavamaaraysavustaja.core import workflow

    count = workflow.open_question_count(project)
    if not count:
        return ""
    g = workflow.glossary(kb)
    out = [
        f"<h4>Avoimet tulkintakysymykset ({count})</h4><p><small>Eivät estä vientiä, mutta avustajan "
        "ehdotus voi olla väärä, kunnes vastaat.</small></p><ul>"
    ]
    for unit in project.units:
        if unit.proposal is None or not unit.proposal.open_questions():
            continue
        asked = [q for q in workflow.ordered_questions(unit.proposal.questions) if q.is_open]
        view = workflow.question_view(kb, project, unit, asked[0], decisions=decisions, g=g)
        link = workflow.GroupLink(unit.id, workflow.FixTarget("kysymys", question=asked[0].kind)).link()
        more = f" ({len(asked)} kysymystä)" if len(asked) > 1 else ""
        out.append(
            f"<li><b>{html.escape(group_name(project, unit))}</b>{more}: {html.escape(view.title.partition(' – ')[0])} "
            f'<a href="{html.escape(link)}">Ratkaise →</a></li>'
        )
    return "".join(out) + "</ul>"


def review_button_text(project: ConversionProject | None) -> str:
    """The button of the results to the questions and the editing."""
    from kaavamaaraysavustaja.core import workflow

    count = workflow.open_question_count(project) if project is not None else 0
    if not count:
        return "Siirry kysymyksiin ja muokkaukseen →"
    return f"Ratkaise {count} {'avoin kysymys' if count == 1 else 'avointa kysymystä'} →"


def checks_html(
    lines: list[CheckLine],
    owners: list[str] | None = None,
    *,
    project: ConversionProject | None = None,
    kb: KnowledgeBase | None = None,
    questions: str = "",
) -> str:
    """The rule results by severity. ``owners`` (the assembly, ADR-0029 part R4): for each line,
    the theme projects whose objects or groups it concerns ("" = none). With ``project`` and
    ``kb`` an error of a group has the link *Korjaa →* and the tooltip tells the objects.
    ``questions`` (:func:`open_questions_html`) comes after the errors."""
    import html

    from kaavamaaraysavustaja.core import workflow

    def e(text: Any) -> str:
        return html.escape(str(text if text is not None else ""))

    owner_of = {id(line): owner for line, owner in zip(lines, owners or [], strict=False)}
    g = workflow.glossary(kb) if kb is not None else None
    out = [f"<p><b>{e(check_summary(lines))}</b></p>"]
    for severity in SEVERITY_ORDER:
        found = [line for line in lines if line.severity == severity]
        after = questions if severity == "virhe" else ""
        if not found:
            out.append(after)
            continue
        out.append(f"<h4>{e(SEVERITY_HEADINGS[severity])} ({len(found)})</h4><ul>")
        for line in found:
            rule = line.hint or line.title  # the id in the tooltip only (ADR-0030 K-1)
            rule = f"Vinkki: {rule}" if rule else "tarkistussääntö"
            owner = owner_of.get(id(line), "") if owners is not None else ""
            source = (
                f" · Teemaprojekti: {owner}"
                if owner
                else (" · Teemaprojekti: –" if owners is not None else "")
            )
            objects = line_tip(project, line) if project is not None else ""
            tip = f"tarkistussääntö {line.rule_id}" + (f"; kohteet {objects}" if objects else "")
            link = ""
            unit_id = line_unit_id(line)
            if project is not None and kb is not None and severity == "virhe" and unit_id:
                target = workflow.group_link(kb, project.unit(unit_id), line.rule_id, line.message, g)
                link = f' <a href="{e(target.link())}">Korjaa →</a>'
            out.append(
                f'<li title="{e(tip)}"><b>{e(line.label or line.target)}</b>: {e(line.message)}{link}'
                f"<br><small>{e(rule)}{e(source)}</small></li>"
            )
        out.append("</ul>" + after)
    out.append(
        "<p><small>Aluevarausten peittävyys ja päällekkäisyys, kohteiden sijainti aluerajauksen sisällä ja "
        "geometrioiden kelvollisuus eivät kuulu näihin sääntöihin: ne tarkistaa geometriatarkistus ja Syken validointi viennin yhteydessä.</small></p>"
    )
    return "".join(out)


# -- letter codes (plan 4.3, T-28 H3) ------------------------------------------------------------
#
# One place to save: ``PlanSettings.letter_codes`` (title → code; saved as
# ``PlanSource.letter_codes``), whether the code is given in the table of *3 Muunnos*, on the
# Ehdotus tab or on the Muokkaa tab. The same code applies to every group of the title and
# decides over the conversion's code (:func:`build`).
#
# Ryhti requires a letter code only for a group with a main use (rule R-11, Ryhti
# ``req-planregulationgroup-letteridentifier-not-null``); for other groups it is optional. Annex
# 4 is only a source of suggestions (ADR-0024): a missing code is missing because of Ryhti.

LETTER_CODE_MISSING = "Kirjaintunnus puuttuu (Ryhti vaatii sen). Anna se tähän."
LETTER_CODE_SOURCES = ("projekti", "asetukset", "hyvaksytty", "liite4")  # the order of suggestions


@dataclass(frozen=True)
class LetterCodeSuggestion:
    code: str
    source: str  # one of LETTER_CODE_SOURCES
    basis: str  # e.g. "liite 4, rivi 25 (Vapaa-ajan asumisen alue)"


@dataclass(frozen=True)
class LetterCodeRow:
    heading: str
    unit_ids: tuple[str, ...]
    feature_types: tuple[str, ...]
    code: str  # given in the settings ("" = none yet)
    required: bool = False  # Ryhti requires a code for a group of the row (a main use)


def needs_letter_code(unit: SourceUnit) -> bool:
    """The group goes to the plan, has a main use and no letter code: Ryhti rejects it (R-11)."""
    from kaavamaaraysavustaja.core.rules.plan_checks import is_exported

    return (
        is_exported(unit) and not (unit.proposal.letter_code or "").strip() and _has(unit.proposal, MAIN_USE)
    )


def missing_letter_code_count(project: ConversionProject) -> int:
    """How many groups lack the letter code Ryhti requires."""
    return sum(1 for unit in project.units if needs_letter_code(unit))


def missing_letter_codes_text(project: ConversionProject) -> str:
    """The link of the summary of *3 Muunnos* ("" = nothing missing)."""
    count = missing_letter_code_count(project)
    return f"Anna puuttuvat kirjaintunnukset ({count})" if count else ""


def letter_code_rows(project: ConversionProject, settings: PlanSettings) -> list[LetterCodeRow]:
    """Groups without a letter code from the conversion, and those given here, by title."""
    from kaavamaaraysavustaja.core.rules.plan_checks import is_exported

    types, _, _ = _types_and_counts(project.units, project.features)
    rows: dict[str, dict[str, Any]] = {}
    for unit in project.units:
        if not is_exported(unit) or unit.id not in types:
            continue
        key = fold_key(unit.heading)
        given = settings.letter_codes.get(key, "")
        if unit.proposal.letter_code and not given:
            continue
        row = rows.setdefault(
            key, {"heading": unit.heading or "", "ids": [], "types": [], "code": given, "required": False}
        )
        row["ids"].append(unit.id)
        row["required"] |= _has(unit.proposal, MAIN_USE)
        if types[unit.id] not in row["types"]:
            row["types"].append(types[unit.id])
    return [
        LetterCodeRow(r["heading"], tuple(r["ids"]), tuple(r["types"]), r["code"], r["required"])
        for r in rows.values()
    ]


GENERAL_LETTER_CODE = "–"  # no letter code: Ryhti's general regulation group has none


def general_code_rows(project: ConversionProject) -> list[str]:
    """The titles of the general regulation groups, last in the table *Kirjaintunnukset*."""
    return [
        u.heading or "Yleismääräykset"
        for u in project.units
        if u.kind == "yleismaarays" and u.proposal is not None and not u.duplicates_of
    ]


def set_letter_codes(settings: PlanSettings, codes: dict[str, str]) -> None:
    """Title → letter code; an empty code removes it. Takes effect when converted again."""
    for heading, code in codes.items():
        key = fold_key(heading)
        if code.strip():
            settings.letter_codes[key] = code.strip()
            if heading and heading.strip():
                settings.headings[key] = " ".join(heading.split())
        else:
            settings.letter_codes.pop(key, None)


def save_letter_code(settings: PlanSettings, heading: str | None, code: str) -> str:
    """*Tallenna* of the Ehdotus tab: the code of the title (all its groups); returns it."""
    set_letter_codes(settings, {heading or "": code})
    return code.strip()


def own_letter_code(project: ConversionProject, unit: SourceUnit) -> bool:
    """Whether the group's letter code is its own (*vain tälle ryhmälle*, ADR-0030 K-6 a): the
    user's version in use says so."""
    from kaavamaaraysavustaja.core import versions as versions_log

    version = versions_log.find(project.versions, unit)
    return bool(
        version is not None
        and version.letter_code_own
        and unit.proposal is not None
        and unit.proposal.status == "muokattu"
    )


def record_group_letter_code(
    project: ConversionProject, settings: PlanSettings, unit: SourceUnit, only_this_group: bool
) -> bool:
    """After *Tallenna muutokset* of the Muokkaa tab in a plan (ADR-0030 K-6 a): the code for
    every group of the title (``letter_codes``) or for this group only (its user's version). True
    when ``letter_codes`` changed, so the conversion runs again."""
    from kaavamaaraysavustaja.core import versions as versions_log

    if project.plan is None or unit.proposal is None:
        return False
    after = (unit.proposal.letter_code or "").strip()
    version = versions_log.find(project.versions, unit)
    if version is not None:
        version.letter_code_own = bool(only_this_group and after)
    if only_this_group:
        return False
    key = fold_key(unit.heading or "")
    if after == settings.letter_codes.get(key, ""):
        return False
    set_letter_codes(settings, {unit.heading or "": after})
    return True


def record_edited_letter_code(
    project: ConversionProject, settings: PlanSettings, unit: SourceUnit, before: str | None
) -> bool:
    """After *Tallenna muutokset* of the Muokkaa tab: in a plan a changed letter code goes to
    ``letter_codes`` (all groups of the title). True when it changed; a text conversion keeps
    the code in the user's version only, as before."""
    if project.plan is None or unit.proposal is None:
        return False
    after = (unit.proposal.letter_code or "").strip()
    if after == (before or "").strip():
        return False
    set_letter_codes(settings, {unit.heading or "": after})
    return True


def annex_letter_code_row(
    kb: KnowledgeBase, plan_level: str, regulation_type: str, geometry: list[str]
) -> dict[str, Any] | None:
    """The annex 4 row of the plan level with the regulation type and a letter code: a row of
    that type alone first, then one of the same geometry, then the first in the annex."""
    rows = [
        r
        for r in kb.annex.get(plan_level, [])
        if r.get("kirjaintunnus") and regulation_type in (r.get("kaavamaarayslajit") or [])
    ]
    if not rows:
        return None
    return min(
        rows,
        key=lambda r: (
            r.get("geometria") not in geometry if geometry else False,
            len(r.get("kaavamaarayslajit") or []) != 1,
            rows.index(r),
        ),
    )


def _approved_letter_code(kb: KnowledgeBase, heading: str, plan_level: str) -> LetterCodeSuggestion | None:
    for entry in kb.approved or []:
        source = entry.get("lahde") or {}
        group = entry.get("ryhma") or {}
        if match.fold(str(source.get("otsikko") or "")) != match.fold(heading):
            continue
        if source.get("kaavataso") not in (None, plan_level) or not group.get("kirjaintunnus"):
            continue
        approved = entry.get("hyvaksytty") or {}
        when = ", ".join(str(x) for x in (approved.get("paivamaara"), approved.get("hyvaksyja")) if x)
        return LetterCodeSuggestion(
            str(group["kirjaintunnus"]), "hyvaksytty", "hyväksytty muunnos" + (f" ({when})" if when else "")
        )
    return None


def _mixed_use_letter_code(
    kb: KnowledgeBase, plan_level: str, unit: SourceUnit
) -> LetterCodeSuggestion | None:
    """A mixed-use area (several regulations with a main use, e.g. asumisenAlue + virkistysalue):
    the annex 4 codes of the main uses in order, joined with a slash (A/V). None unless every main
    use has an annex 4 row."""
    mains = [
        r for r in unit.proposal.regulations if any(i.type.value == MAIN_USE for i in r.additional_infos)
    ]
    if len(mains) < 2:
        return None
    geometry = list(unit.proposal.geometry_types)
    rows = [annex_letter_code_row(kb, plan_level, r.type.value, geometry) for r in mains]
    if any(row is None for row in rows):
        return None
    codes = list(dict.fromkeys(str(row["kirjaintunnus"]) for row in rows))
    if len(codes) < 2:
        return None
    numbers = [f"{row['rivi']} ({row.get('otsikko', '')})" for row in rows]
    return LetterCodeSuggestion(
        "/".join(codes),
        "liite4",
        f"liite 4, rivit {', '.join(numbers[:-1])} ja {numbers[-1]}: sekoittuneen alueen pääkäyttötarkoitusten "
        "tunnukset yhdistetty kauttaviivalla",
    )


def suggest_letter_code(
    kb: KnowledgeBase,
    project: ConversionProject,
    unit: SourceUnit,
    settings: PlanSettings,
    imported: dict[str, str] | None = None,
) -> LetterCodeSuggestion | None:
    """A suggestion for the letter code of a group, never saved without the user:

    a. the code given earlier in this project to the same title (or another group of the title);
    b. ``imported``: title (folded) → code from imported settings (T-28 H4); by default those of
       *Tuo asetukset…* (``settings.imported_letter_codes``), also when the user's own code won
       the conflict and is removed later;
    c. an approved conversion of the same title and plan level;
    d. the annex 4 row with the same regulation type and plan level (e.g.
       ``vapaaAjanAsumisenAlue`` → RA).
    """
    if imported is None:
        imported = settings.imported_letter_codes
    key = fold_key(unit.heading)
    if not key or unit.proposal is None:
        return None
    if settings.letter_codes.get(key):
        return LetterCodeSuggestion(
            settings.letter_codes[key],
            "projekti",
            f"annettu aiemmin tässä projektissa otsikolle {unit.heading}",
        )
    for other in project.units:
        code = other.proposal.letter_code if other.proposal is not None else None
        if other is not unit and code and fold_key(other.heading) == key:
            return LetterCodeSuggestion(
                code, "projekti", f"saman otsikon ryhmällä {other.id} tässä projektissa"
            )
    if imported and imported.get(key):
        return LetterCodeSuggestion(imported[key], "asetukset", _imported_basis(settings))
    plan_level = project.meta.plan_level or "yleiskaava"
    approved = _approved_letter_code(kb, unit.heading or "", plan_level)
    if approved is not None:
        return approved
    mixed = _mixed_use_letter_code(kb, plan_level, unit)
    if mixed is not None:
        return mixed
    main = edit_log.main_regulation(kb, unit.proposal.regulations) or next(
        iter(unit.proposal.regulations), None
    )
    if main is None:
        return None
    row = annex_letter_code_row(kb, plan_level, main.type.value, list(unit.proposal.geometry_types))
    if row is None:
        return None
    return LetterCodeSuggestion(
        str(row["kirjaintunnus"]), "liite4", f"liite 4, rivi {row['rivi']} ({row.get('otsikko', '')})"
    )


def letter_code_suggestions(
    kb: KnowledgeBase,
    project: ConversionProject,
    settings: PlanSettings,
    imported: dict[str, str] | None = None,
) -> dict[str, LetterCodeSuggestion]:
    """The suggestion of each row of the table (by its title)."""
    out = {}
    for row in letter_code_rows(project, settings):
        unit = project.unit(row.unit_ids[0])
        found = suggest_letter_code(kb, project, unit, settings, imported)
        if found is not None:
            out[row.heading] = found
    return out


def fill_empty_letter_codes(
    table: dict[str, str], suggestions: dict[str, LetterCodeSuggestion]
) -> dict[str, str]:
    """*Käytä ehdotuksia*: the empty fields of the table get the suggestions (nothing is saved)."""
    return {
        heading: code if code.strip() or heading not in suggestions else suggestions[heading].code
        for heading, code in table.items()
    }


def suggestions_to_save(
    table: dict[str, str], suggestions: dict[str, LetterCodeSuggestion]
) -> dict[str, LetterCodeSuggestion]:
    """*Käytä kaikkia ehdotuksia…* (ADR-0030, kertatäyttö): the titles without a code that have a
    suggestion, in the order of the table."""
    return {h: suggestions[h] for h, code in table.items() if not code.strip() and h in suggestions}


def suggestions_question(chosen: dict[str, LetterCodeSuggestion]) -> str:
    """The question before the suggestions are saved for every group of their titles."""
    lines = "\n".join(f"• {heading} → {s.code} ({s.basis})" for heading, s in chosen.items())
    return (
        f"Tallennetaanko nämä {len(chosen)} kirjaintunnusta? Kukin koskee kaikkia saman otsikon ryhmiä, kuten "
        f"Muokkaa-välilehden oletus, ja muunnos ajetaan sen jälkeen uudelleen.\n\n{lines}\n\n"
        "Tunnusta voi muuttaa myöhemmin Muokkaa-välilehdellä."
    )


@dataclass(frozen=True)
class LetterCodeView:
    """The row *Kirjaintunnus* of the Ehdotus tab of a plan."""

    heading: str
    code: str  # the group's code now ("" = none)
    value: str  # in the field: the code, or else the suggestion
    missing: bool  # Ryhti requires a code: the row is highlighted
    message: str  # LETTER_CODE_MISSING or ""
    basis: str  # the suggestion and its basis, or what the code applies to
    suggestion: LetterCodeSuggestion | None
    groups: int  # groups of the title


def letter_code_view(
    kb: KnowledgeBase,
    project: ConversionProject,
    unit: SourceUnit,
    settings: PlanSettings,
    imported: dict[str, str] | None = None,
) -> LetterCodeView | None:
    """None outside a plan (the text conversion is as before) and for groups not exported."""
    from kaavamaaraysavustaja.core.rules.plan_checks import is_exported

    if project.plan is None or not is_exported(unit):
        return None
    code = (unit.proposal.letter_code or "").strip()
    missing = needs_letter_code(unit)
    suggestion = None if code else suggest_letter_code(kb, project, unit, settings, imported)
    key = fold_key(unit.heading)
    groups = sum(1 for u in project.units if fold_key(u.heading) == key and is_exported(u))
    same = f"Sama tunnus koskee kaikkia otsikon ryhmiä ({groups})." if groups > 1 else ""
    if suggestion is not None:
        basis = (
            f"Ehdotus {suggestion.code}: {suggestion.basis}. Ehdotusta ei ole tallennettu: paina Muokkaa →, "
            "tarkista se ja tallenna."
        )
        if suggestion.source == "liite4":
            basis += " Liite 4 on vain ehdotusten lähde."
    elif code:
        own = code == (unit.letter_code or "").strip()
        basis = ("Tunnus on lähtöaineistosta. " if own else "") + "Voit muuttaa tunnusta: paina Muokkaa →."
        other = (imported if imported is not None else settings.imported_letter_codes).get(key)
        if other and other != code:
            where = f" ({settings.imported_from})" if settings.imported_from else ""
            basis += f" Tuoduissa asetuksissa{where} tunnus on {other}."
    else:
        basis = "Ehdotusta ei löytynyt: paina Muokkaa →, kirjoita tunnus (esim. A/V) ja tallenna."
    if not missing and not code:
        basis = (
            "Kirjaintunnus on tälle ryhmälle valinnainen (Ryhti vaatii sen vain pääkäyttötarkoituksen kanssa). "
            + basis
        )
    return LetterCodeView(
        heading=unit.heading or "",
        code=code,
        value=code or (suggestion.code if suggestion else ""),
        missing=missing,
        message=LETTER_CODE_MISSING if missing else "",
        basis=" ".join(x for x in (basis, same) if x),
        suggestion=suggestion,
        groups=groups,
    )


def letter_code_status(
    heading: str | None, code: str, *, project: ConversionProject | None = None, rerun: bool = True
) -> str:
    """The status line after saving a letter code; with ``rerun`` ``project`` is the re-run one."""
    title = " ".join((heading or "").split())
    code = code.strip()
    head = f"Kirjaintunnus tallennettu: {title} → {code}." if code else f"Kirjaintunnus poistettu: {title}."
    if not rerun or project is None:
        return f"{head} Paina Aja uudelleen ratkaisuin, jotta tunnus vaikuttaa ryhmiin."
    count = missing_letter_code_count(project)
    if count:
        return f"{head} Muunnos ajettu, kirjaintunnus puuttuu vielä {count} ryhmältä."
    return f"{head} Muunnos ajettu, kaikilla ryhmillä, joilta Ryhti vaatii kirjaintunnuksen, on se."


# -- the plan information (plan 4.4) ---------------------------------------------------------------


@dataclass
class PlanForm:
    name: str
    number: str
    level: str
    levels: list[tuple[str, str]]
    plan_types: list[tuple[str, str]]  # (code value, name) of RY_Kaavalaji under the level
    plan_type: str  # chosen or suggested ("" = none)
    suggested: str  # suggested from the name ("" = none)
    lifecycles: list[tuple[str, str]]  # (URI, label) allowed by Ryhti's schema
    lifecycle: str
    legal_effects: list[tuple[str, str]]
    legal_effect: str
    scale: int
    description: str
    description_default: str
    municipality: str
    srids: list[tuple[str, str]]
    srid: str
    hints: dict[str, str] = field(default_factory=dict)  # URI → description from the code list
    code_sources: dict[str, str] = field(default_factory=dict)  # code list → "kaavaelinkaari, versio …"
    code_conflicts: list[str] = field(default_factory=list)  # Ryhti's schema against the code lists
    name_default: str = ""  # the name used when the field is empty (default_plan_name)


LIFECYCLE_CODES = "kaavaelinkaari"
LEGAL_EFFECT_CODES = "oikeusvaik_YK"


def _schema_enum(kb: KnowledgeBase, name: str) -> list[str]:
    try:
        node = kb.load_schema()["$defs"]["Plan"]["properties"][name]
    except (KeyError, OSError, ValueError):
        return []
    return list(node.get("enum") or (node.get("items") or {}).get("enum") or [])


def _code_label(names: dict[str, str], uri: str) -> str:
    value = uri.rsplit("/", 1)[-1]
    return f"{value} {names[uri]}" if uri in names else f"koodi {value}"


def schema_code_choices(
    index: CodelistIndex, codelist: str, allowed: list[str], fallback: dict[str, str]
) -> tuple[list[tuple[str, str]], dict[str, str], list[str]]:
    """The choices Ryhti's schema allows, named from the code list: (URI, "04 Kaavaehdotus"),
    URI → description, and the Ryhti–code list conflicts (ADR-0024) in plain language.

    The schema decides what is allowed. A schema code that the code list lacks or does not
    have as valid, or a valid code that the schema lacks, is a conflict: told to the user apart
    from the rule results; it does not block the export. A draft code outside the schema is not
    one. Without the code list (an older knowledge base) ``fallback`` names are used.
    """
    codes = {c.uri: c for c in index.codes(codelist)}
    if not codes:
        return [(u, _code_label(fallback, u)) for u in allowed], {}, []
    choices: list[tuple[str, str]] = []
    hints: dict[str, str] = {}
    conflicts: list[str] = []
    title = "Ryhdin ja koodiston ristiriita"
    for uri in allowed:
        code = codes.get(uri)
        if code is None:
            choices.append((uri, _code_label(fallback, uri)))
            conflicts.append(f"{title}: Ryhti sallii koodin {uri}, mutta koodistossa {codelist} sitä ei ole.")
            continue
        choices.append((uri, f"{code.value} {code.name.get('fi') or fallback.get(uri, '')}".strip()))
        if code.description.get("fi"):
            hints[uri] = code.description["fi"]
        if not code.is_valid:
            conflicts.append(
                f"{title}: Ryhti sallii koodin {uri}, mutta koodistossa {codelist} sen tila on {code.status}."
            )
    for uri, code in codes.items():
        if code.is_valid and not code.header_level and uri not in allowed:
            conflicts.append(
                f"{title}: koodiston {codelist} voimassa oleva koodi {uri} ({code.name.get('fi', '')}) "
                "puuttuu Ryhdin sallimista arvoista."
            )
    return choices, hints, conflicts


def plan_levels(kb: KnowledgeBase) -> list[tuple[str, str]]:
    """The plan levels the conversion supports that RY_Kaavalaji has as top codes."""
    supported = ("yleiskaava", "asemakaava", "maakuntakaava")
    tops = {
        fold_key(c.name.get("fi")): c.name.get("fi", "") for c in kb.index.codes(PLAN_TYPE) if not c.parent
    }
    return [(level, tops[level]) for level in supported if level in tops]


def plan_form(kb: KnowledgeBase, settings: PlanSettings, boundary: Boundary | None) -> PlanForm:
    """The form *Kaavan tiedot*: the data, the user's choices and the defaults of ``kaava``."""
    data = plan_data(kb)
    defaults = data.get("oletukset") or {}
    names = {str(k): str(v) for k, v in (data.get("koodien_nimet") or {}).items()}
    section = settings.plan
    level = str(section.get("kaavataso") or "yleiskaava")
    name = given_plan_name(settings, boundary)
    name_default = default_plan_name(settings.source)
    number = _text(section.get("numero")) or (boundary.number if boundary else None) or ""
    types = plan_types(kb, level)
    suggested = suggest_plan_type(kb, name or name_default, level)
    chosen = ""
    if section.get("kaavalaji"):
        try:
            chosen = resolve_plan_type(kb, section["kaavalaji"], level).value
        except PlanError:
            chosen = ""
    lifecycles, hints, conflicts = schema_code_choices(
        kb.index, LIFECYCLE_CODES, _schema_enum(kb, "lifeCycleStatus"), names
    )
    legal, legal_hints, legal_conflicts = schema_code_choices(
        kb.index, LEGAL_EFFECT_CODES, _schema_enum(kb, "legalEffectOfLocalMasterPlans"), names
    )
    hints.update(legal_hints)
    sources = {
        c: f"{c}, versio {kb.codelist_version(c)}"
        for c in (LIFECYCLE_CODES, LEGAL_EFFECT_CODES)
        if kb.codelist_version(c)
    }
    lifecycle = _code_uri(
        section.get("elinkaari") or defaults.get("elinkaari", ""), defaults.get("elinkaari", "")
    )
    legal_effect = _code_uri(
        section.get("oikeusvaikutteisuus") or defaults.get("oikeusvaikutteisuus", ""),
        defaults.get("oikeusvaikutteisuus", ""),
    )
    srids, default_srid = export_srids(kb)
    return PlanForm(
        name=name,
        number=number,
        level=level,
        levels=plan_levels(kb),
        plan_types=[(c.value, c.name.get("fi", c.value)) for c in types],
        plan_type=chosen or (suggested.value if suggested else ""),
        suggested=suggested.value if suggested else "",
        lifecycles=lifecycles,
        lifecycle=lifecycle,
        legal_effects=legal if level == "yleiskaava" else [],
        legal_effect=legal_effect if level == "yleiskaava" else "",
        scale=int(section.get("mittakaava") or defaults.get("mittakaava") or 0),
        description=_text(section.get("kuvaus")) or "",
        description_default=default_description(name or name_default, number),
        municipality=str(section.get("kunta") or defaults.get("kunta") or ""),
        srids=srids,
        srid=str(section.get("srid") or default_srid),
        hints=hints,
        code_sources=sources,
        code_conflicts=conflicts + (legal_conflicts if level == "yleiskaava" else []),
        name_default=name_default,
    )


def update_plan_info(kb: KnowledgeBase, project: ConversionProject, settings: PlanSettings) -> bool:
    """The plan information changed on the form: updated without converting again. Returns
    True when the plan level changed, so that the groups must be converted again."""
    old = project.plan
    if old is None:
        raise PlanError("Muunna ensin kaava (Kaavamääräykset koottuna → Muunna).")
    boundary = Boundary(None, None, old.boundary, old.boundary_srid)
    info = plan_info(kb, settings, boundary)
    info.srid, info.boundary_srid = old.srid, old.boundary_srid  # the geometries are not read again
    ns = namespace(info.number or info.name)
    info.key = str(uuid.uuid5(ns, "plan"))
    for feature in project.features:
        feature.key = feature_key(ns, feature.layer, feature.fid)
    project.plan = info
    project.meta.title = info.name
    if project.plan_source is not None:
        project.plan_source.plan = dict(settings.plan)
    return str(settings.plan.get("kaavataso") or "yleiskaava") != project.meta.plan_level


# -- coordinate system of the export (plan 4.6, K-2) ---------------------------------------------


def replace_geometries(project: ConversionProject, data: SourceData, srid: str) -> None:
    """The same features read again in another coordinate system (QGIS transforms them)."""
    info = project.plan
    if info is None:
        raise PlanError("Muunna ensin kaava.")
    read = {(f.layer, str(f.fid)): f for f in data.features}
    ours = {(layer, str(fid)) for f in project.features for layer, fid in f.sources()}
    if set(read) != ours:
        raise PlanError(
            "Tasojen kohteet ovat muuttuneet muunnoksen jälkeen (kohteita lisätty tai poistettu). Aja muunnos "
            "uudelleen ennen vientiä."
        )
    for feature in project.features:
        source = read[(feature.layer, str(feature.fid))]
        feature.geometry, feature.srid = source.geometry, source.srid
        for copy_item in feature.copies:
            other = read[(copy_item.layer, str(copy_item.fid))].geometry
            copy_item.geometry = None if other == feature.geometry else other
    main = project.plan_source.main_theme_used if project.plan_source is not None else ""
    boundary = data.boundaries.get(main, data.boundary) if data.boundaries else data.boundary
    if boundary is not None:
        info.boundary, info.boundary_srid = boundary.geometry, boundary.srid
    info.srid = srid
    if project.plan_source is not None:
        project.plan_source.plan["srid"] = srid


# -- export and validation (plan 4.6–4.7) ----------------------------------------------------------


def plan_notes(project: ConversionProject) -> list[str]:
    if not project.provenance:
        return []
    return list(project.provenance[0].details.get("kaavan_huomautukset") or [])


def plan_report(kb: KnowledgeBase, project: ConversionProject, geometry=None, syke=None) -> str:
    """The report; ``geometry`` (``core.geometry.GeometryCheck``) adds the geometry check when it
    is up to date, ``syke`` (``SykePlanResult``) Ryhti's validation in Syke made with the export.
    An assembled plan has its theme projects with their versions and handovers."""
    from kaavamaaraysavustaja.core import geometry as geo
    from kaavamaaraysavustaja.core.rules.plan_checks import PlanRuleEngine
    from kaavamaaraysavustaja.exporters import report, ryhti_plan

    if geometry is not None and geo.is_stale(kb, project, geometry):
        geometry = None
    results = PlanRuleEngine(kb).check(project)
    text = ryhti_plan.report_markdown(kb, project, results, plan_notes(project), geometry)
    if syke is not None:
        text += "\n".join(syke_report_lines(syke)) + "\n\n"
    if project.plan_source is not None and project.plan_source.merged_from:  # ADR-0029 part R4
        from kaavamaaraysavustaja.core import panels

        text += "\n".join(merged_report_lines(project)) + "\n\n"
        lines = panels.feedback_report_lines(panels.feedback(kb, project, geometry_check=geometry))
        text += "\n".join(lines) + "\n\n" if lines else ""
    return text + report.markdown(project, kb)


def syke_report_lines(syke) -> list[str]:
    """The report's chapter of Ryhti's validation in Syke (made with the export)."""
    where = "testiympäristö" if syke.env == "test" else "tuotantoympäristö"
    head = (
        f"Syke ({where}) hyväksyi kaavan: ei havaintoja (HTTP 200)."
        if syke.accepted
        else f"Syke ({where}) ei hyväksynyt kaavaa (HTTP {syke.status}, havaintoja {len(syke.issues)})."
    )
    lines = ["## Ryhdin validointi (Syke)", "", head]
    lines += [f"- {finding}" for finding in syke.findings]
    if syke.cover_note:
        lines += ["", syke.cover_note]
    return lines


def merged_report_lines(project: ConversionProject) -> list[str]:
    """The report's chapter of an assembled plan's theme projects: themes, when saved, the
    versions and the handover (ADR-0030 3.11)."""
    from kaavamaaraysavustaja.core import panels

    lines = ["## Teemaprojektit", ""]
    for merged in project.plan_source.merged_from:
        versions = ", ".join(
            part
            for part in (
                f"lisäosa {merged.tool_version}" if merged.tool_version else "",
                f"tietopohja {merged.knowledge_version}" if merged.knowledge_version else "",
                f"muoto {merged.format_version}" if merged.format_version else "",
            )
            if part
        )
        lines.append(
            f"- {Path(merged.file).name}: teemat {', '.join(merged.themes) or '–'}; tallennettu "
            f"{panels.fi_time(merged.saved) if merged.saved else '–'}"
            + (f" ({versions})." if versions else ".")
        )
    return lines


def suggested_plan_stem(project: ConversionProject) -> str:
    from kaavamaaraysavustaja.core.workflow import file_stem

    info = project.plan
    return theme_extract_stem(project, file_stem(info.name if info else "kaava"))


def suggested_export_stem(project: ConversionProject, today: Any = None) -> str:
    """The suggested start of the export's file names: dated (ADR-0030 K-8 a; ``today`` a date)."""
    from kaavamaaraysavustaja.core.workflow import dated_stem

    return dated_stem(suggested_plan_stem(project), today)


THEME_EXTRACT_SUFFIX = "_teema"  # "_teemaote" until 0.13.2 (ADR-0030 K-5)


def is_theme_extract(project: ConversionProject | None) -> bool:
    """A theme project's export is a theme extract (ADR-0028 K-19): for checking, not delivery."""
    return bool(project is not None and project.plan_source is not None and project.plan_source.theme_project)


def theme_extract_stem(project: ConversionProject, stem: str) -> str:
    """``<stem>_teema`` for a theme project (K-19), else ``stem``."""
    if is_theme_extract(project) and not stem.endswith(THEME_EXTRACT_SUFFIX):
        return stem + THEME_EXTRACT_SUFFIX
    return stem


def theme_extract_text(project: ConversionProject | None) -> str:
    """Step 6: the export of a theme project is a theme extract ("" = not a theme project)."""
    if not is_theme_extract(project):
        return ""
    names = ", ".join(theme_label(t.name) for t in themes_of(project.plan_source))
    return (
        f"Tämä on teemaprojekti (teemat {names}), joten vienti on teeman Ryhti-JSON tarkistukseen: "
        f"tiedostonimen loppu on {THEME_EXTRACT_SUFFIX}, ja raportti kertoo sen. Sen voi tarkistaa säännöillä ja "
        "Sykellä, mutta sitä ei toimiteta: kokoaja yhdistää teemaprojektit kaavaksi (paneeli Kaavan kokoaminen)."
    )


def plan_export_formats(formats=None) -> tuple[str, ...]:
    """The chosen formats in the order of writing; the Ryhti JSON is always written."""
    wanted = set(formats or PLAN_EXPORT_DEFAULT) | {"ryhti"}
    unknown = sorted(wanted - set(PLAN_EXPORTS))
    if unknown:
        raise PlanError(f"Tuntemattomat vientimuodot: {', '.join(unknown)}")
    return tuple(f for f in PLAN_EXPORTS if f in wanted)


def existing_plan_exports(directory: Path, stem: str, formats=None) -> list[Path]:
    from kaavamaaraysavustaja.core.workflow import existing_exports, file_stem

    return existing_exports(Path(directory), file_stem(stem), plan_export_formats(formats))


def export_plan(
    kb: KnowledgeBase,
    project: ConversionProject,
    directory: Path,
    stem: str,
    *,
    overwrite: bool = False,
    geometry=None,
    formats=None,
    syke=None,
):
    """The chosen files (ADR-0030 3.11): ``<kaava>.ryhti.json`` always, ``<kaava>_raportti.md``
    and ``.html``, the Arho library ``<kaava>.arho.yaml`` and the plan object templates
    ``<kaava>_pohjat.yaml``; by default the Ryhti JSON and the Markdown report. The conversion
    project is not written (Tallenna saves it). Existing files are kept unless ``overwrite``: a
    running number is added (``_2``). Returns a ``workflow.ExportResult`` whose ``notes`` tell what
    the Arho files leave out."""
    import json

    from kaavamaaraysavustaja.core import templates, workflow
    from kaavamaaraysavustaja.exporters import arho_yaml, report, ryhti_plan

    formats = plan_export_formats(formats)
    requested = workflow.file_stem(theme_extract_stem(project, workflow.file_stem(stem)))
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    used = requested if overwrite else workflow.free_stem(directory, requested, formats)
    paths = workflow.export_paths(directory, used, formats)
    replaced = [p for p in paths.values() if p.exists()]
    plan = ryhti_plan.plan_json(kb, project)
    paths["ryhti"].write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    notes: list[str] = []
    if "markdown" in paths or "html" in paths:
        text = plan_report(kb, project, geometry, syke)
        if "markdown" in paths:
            paths["markdown"].write_text(text, encoding="utf-8")
        if "html" in paths:
            title = f"Kaavan raportti: {project.plan.name if project.plan and project.plan.name else used}"
            paths["html"].write_text(report.markdown_html(text, title), encoding="utf-8")
    if "arho" in paths:
        library = arho_yaml.library(project, kb=kb)
        paths["arho"].write_text(arho_yaml.dumps(library), encoding="utf-8")
        left = len(arho_yaml.library_groups(project, include_incomplete=True)) - len(
            arho_yaml.library_groups(project)
        )
        if left > 0:
            notes.append(
                f"Arho-kirjasto: {left} kaavamääräysryhmää jätettiin pois, koska niissä on sääntövirheitä."
            )
        notes += arho_yaml.notes(project, kb=kb)
    if "pohjat" in paths:
        found = templates.library_from_project(kb, project)
        saved = templates.save_library(
            kb, found, paths["pohjat"], overwrite=True, plan_level=project.meta.plan_level
        )
        notes.append(
            f"Kaavakohdepohjat: {len(saved.saved)} pohjaa (Arhossa Hallitse kirjastoja → Kaavakohdepohjat)."
        )
        notes += [f"Kaavakohdepohjat: {note}" for note in found.notes]
        notes += [
            f"Kaavakohdepohjat: jätetty pois {template.label}: {'; '.join(reasons)}"
            for template, reasons in saved.left_out
        ]
    return workflow.ExportResult(paths, used, requested, replaced, notes)


@dataclass
class PlanValidation:
    schema_errors: list[str]
    schema_skipped: str  # why the schema was not checked ("" = it was)
    lines: list[CheckLine]
    text_changes: int

    @property
    def errors(self) -> int:
        return len(self.schema_errors) + check_counts(self.lines)["virhe"] + self.text_changes

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_local(kb: KnowledgeBase, project: ConversionProject) -> PlanValidation:
    """The Plan schema of Ryhti and the local rules (groups and the whole plan)."""
    from kaavamaaraysavustaja.exporters import report, ryhti_plan
    from kaavamaaraysavustaja.validation.schema import SchemaValidatorUnavailable, validate_plan

    plan = ryhti_plan.plan_json(kb, project)
    try:
        errors, skipped = validate_plan(plan, kb.load_schema()), ""
    except SchemaValidatorUnavailable as error:
        errors, skipped = [], str(error)
    return PlanValidation(
        errors, skipped, check_lines(kb, project), report.summary(project)["tekstimuutokset"]
    )


def local_checks_html(lines: list[CheckLine], geometry_html: str) -> str:
    """``geometry_html``: the line about the geometry of the panel ("" = none). Step 4 without a button (ADR-0030 3.3): the assistant's check, up to date after every
    conversion, and the geometry; Syke's validation is the only check to run."""
    import html

    counts = check_counts(lines)
    out = [
        f"<p><b>{'✖' if counts['virhe'] else '✔'} Avustajan tarkistus: {html.escape(check_summary(lines))}</b></p>"
    ]
    out.append(geometry_html)
    out.append(
        "<p><small>Tarkistus päivittyy jokaisen muunnoksen ja ratkaisun jälkeen. Ryhdin validointi tehdään Sykellä: Tarkista Sykellä (ympäristö valitaan kohdassa API-avaimet…).</small></p>"
    )
    return "".join(out)


def validation_html(validation: PlanValidation) -> str:
    import html

    def e(text: Any) -> str:
        return html.escape(str(text if text is not None else ""))

    out = []
    if validation.schema_skipped:  # QGIS has no jsonschema: nothing to tell the planner (ADR-0030 3.3)
        pass
    elif validation.schema_errors:
        out.append(f"<p>✖ Ryhdin skeema (Plan): {len(validation.schema_errors)} virhettä.</p><ul>")
        out += [f"<li>{e(x)}</li>" for x in validation.schema_errors[:10]]
        out.append("</ul>")
    else:
        out.append("<p>✔ Ryhdin skeema (Plan): kaava on skeeman mukainen.</p>")
    if validation.text_changes:
        out.append(
            f"<p>✖ Määräystekstissä on {validation.text_changes} poikkeamaa lähteestä: voimassa olevan määräyksen "
            "teksti siirtyy merkki merkiltä.</p>"
        )
    counts = check_counts(validation.lines)
    out.append(
        ("<p>✔ " if not counts["virhe"] else "<p>✖ ")
        + f"Avustajan tarkistussäännöt: {e(check_summary(validation.lines))}</p>"
    )
    return "".join(out)


@dataclass
class SykePlanResult:
    """Syke's validation of the whole plan; ``issues`` are the findings mapped to the layer and
    feature (``core.geometry.GeometryIssue``, plan 4C chapter 4)."""

    status: int
    issues: list
    plan_type: str
    env: str
    cover_note: str | None = None  # Syke does not check the cover for the plan type (K-1)

    @property
    def other_issues(self) -> list:
        """The findings the assembler handles: the geometry and the plan information."""
        return [i for i in self.issues if i.topic in ("geometria", "kaavan_tiedot")]

    @property
    def own_issues(self) -> list:
        """The findings of the planner: the regulations, and every rule whose topic is not known."""
        return [i for i in self.issues if i.topic not in ("geometria", "kaavan_tiedot")]

    @property
    def regulations_ok(self) -> bool:
        return self.accepted or (bool(self.issues) and not self.own_issues)

    @property
    def topology_left_out(self) -> bool:
        """Syke checks the cover and the overlaps only when nothing else is found (GH-04)."""
        return bool(self.issues) and not any(
            i.rule_id in ("R-32", "R-33", "R-34", "R-35") for i in self.issues
        )

    @property
    def findings(self) -> list[str]:
        """The findings as lines of text."""
        return self.lines(self.issues)

    @staticmethod
    def lines(issues: list) -> list[str]:
        return [
            f"{issue.target}: {issue.message} (Ryhdin sääntö {', '.join(issue.ryhti)})"
            if issue.layer is not None
            else f"{issue.message} (Ryhdin sääntö {', '.join(issue.ryhti)})"
            for issue in issues
        ]

    @property
    def accepted(self) -> bool:
        return self.status == 200 and not self.issues


def syke_plan(
    kb: KnowledgeBase, project: ConversionProject, key: str, *, env: str = "test"
) -> SykePlanResult:
    """The whole plan with its real geometries to Syke's public validation (no filtering)."""
    from kaavamaaraysavustaja.exporters import ryhti_plan
    from kaavamaaraysavustaja.validation.syke_public_api import validate_plan

    info = project.plan
    if info is None or info.plan_type is None:
        raise PlanError("Muunna ensin kaava.")
    from kaavamaaraysavustaja.core import geometry

    plan = ryhti_plan.plan_json(kb, project)
    plan_type = info.plan_type.uri.rsplit("/", 1)[-1]
    result = validate_plan(plan, key=key, plan_type=plan_type, area=info.municipality or "837", env=env)
    issues = geometry.syke_issues(kb, project, plan, result.findings)
    return SykePlanResult(result.status, issues, plan_type, env, geometry.cover_note(kb, project))


SYKE_TOPICS = (
    ("kaavamaaraykset", "Kaavamääräykset"),
    ("geometria", "Geometria"),
    ("kaavan_tiedot", "Kaavan tiedot"),
    ("", "Muut havainnot"),
)
TOPOLOGY_LATER = "Syke tarkistaa peittävyyden ja päällekkäisyydet vasta, kun muut havainnot on korjattu."


def syke_other_text(result: SykePlanResult) -> str:
    """The planner's one line about the findings that are the assembler's ("" = none)."""
    others = result.other_issues
    if not others:
        return ""
    names = [name.lower() for topic, name in SYKE_TOPICS if topic and any(i.topic == topic for i in others)]
    return f"Muita havaintoja {len(others)} ({', '.join(names)}): kokoaja käsittelee ne."


def syke_planner_html(result: SykePlanResult) -> str:
    """Syke's answer in Teemaprojekti (ADR-0032 part E): the findings of the regulations. Syke is
    never said to have accepted the plan when others remain."""
    import html

    if result.accepted or not result.issues:
        return syke_plan_html(result)
    where = "testiympäristö" if result.env == "test" else "tuotantoympäristö"
    own = result.own_issues
    if own:
        items = "".join(f"<li>{html.escape(f)}</li>" for f in result.lines(own))
        out = f"<p>✖ <b>Syke ({where}): havaintoja kaavamääräyksistä {len(own)}</b></p><ul>{items}</ul>"
    else:
        out = f"<p>✔ <b>Kaavamääräyksistä ei havaintoja</b> (Syke, {where}).</p>"
    other = syke_other_text(result)
    return out + (f"<p>{html.escape(other)}</p>" if other else "")


def syke_plan_html(result: SykePlanResult) -> str:
    """All the findings by topic (Kaavan kokoaminen)."""
    import html

    where = "testiympäristö" if result.env == "test" else "tuotantoympäristö"
    note = f"<p><small>{html.escape(result.cover_note)}</small></p>" if result.cover_note else ""
    if result.accepted:
        return f"<p>✔ <b>Syke ({where}) hyväksyi kaavan:</b> ei havaintoja (HTTP 200).</p>" + note
    head = (
        f"<p>✖ <b>Syke ({where}) ei hyväksynyt kaavaa</b> (HTTP {result.status}, havaintoja "
        f"{len(result.issues)}).</p>"
    )
    out = []
    for topic, name in SYKE_TOPICS:
        found = result.lines([i for i in result.issues if i.topic == topic])
        if found:
            out.append(f"<p><b>{name} ({len(found)})</b></p>")
            out.append("<ul>" + "".join(f"<li>{html.escape(f)}</li>" for f in found) + "</ul>")
    if result.topology_left_out:
        out.append(f"<p><small>{html.escape(TOPOLOGY_LATER)}</small></p>")
    return head + "".join(out) + note


def json_view(kb: KnowledgeBase, project: ConversionProject, unit_id: str = "") -> tuple[str, str]:
    """(JSON, note) of *Ryhti-JSON* in Kaavan kokoaminen: the whole plan, or one group of it."""
    import json

    from kaavamaaraysavustaja.core.workflow import _not_exported
    from kaavamaaraysavustaja.exporters import ryhti_plan

    data: Any = ryhti_plan.plan_json(kb, project)
    note = f"Koko kaava (EPSG:{project.plan.srid}): sama kuin viety Ryhti-JSON."
    if unit_id:
        unit = project.unit(unit_id)
        key = ryhti_plan.group_key(project, unit)
        groups = [*(data.get("planRegulationGroups") or []), *(data.get("generalRegulationGroups") or [])]
        data = next(
            (
                g
                for g in groups
                if key and key in (g.get("planRegulationGroupKey"), g.get("generalRegulationGroupKey"))
            ),
            None,
        )
        if data is None:
            return "", _not_exported(unit)
        note = "Sama ryhmä kuin viedyssä Ryhti-JSONissa."
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n", note
