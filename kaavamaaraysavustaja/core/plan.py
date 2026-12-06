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

import difflib
import hashlib
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core import gpkg, match
from kaavamaaraysavustaja.core.ingest import single_unit
from kaavamaaraysavustaja.core.model import (
    FEATURE_TYPES,
    AdditionalInfo,
    BoundarySource,
    CodeRef,
    ConversionProject,
    Decision,
    InterpretationQuestion,
    LayerSource,
    PlanFeature,
    PlanInfo,
    PlanSource,
    QuestionOption,
    Rationale,
    SourceDocument,
    SourceUnit,
)
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase
from kaavamaaraysavustaja.knowledge.codelists import ADDITIONAL_INFO_TYPE, Code

PLAN_TYPE = "RY_Kaavalaji"
MERGE_QUESTION = "K16"  # Yhdistetäänkö lähes samat? (K-4)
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

BOUNDARY_FIELDS = {"tiedosto", "taso", "nimikentta", "numerokentta"}
LAYER_FIELDS = {
    "tiedosto",
    "taso",
    "kohdetyyppi",
    "otsikkokentta",
    "tekstikentta",
    "kirjaintunnuskentta",
    "nimikentta",
    "kuvauskentta",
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
}
SETTINGS_FIELDS = {
    "versio",
    "aluerajaus",
    "kohdetasot",
    "kaava",
    "ratkaisut",
    "linjaukset",
    "kirjaintunnukset",
    "ulos",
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
    had_z: bool = False


@dataclass
class Boundary:
    name: str | None
    number: str | None
    geometry: dict[str, Any] | None
    srid: str
    had_z: bool = False


@dataclass
class SourceData:
    boundary: Boundary | None
    features: list[SourceFeature]
    warnings: list[str] = field(default_factory=list)
    sha256: str | None = None  # of the layer files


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


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text.strip() else None


def _unknown(section: str, data: dict[str, Any], known: set[str]) -> None:
    unknown = sorted(set(data) - known)
    if unknown:
        raise PlanError(f"{section}: tuntemattomat kentät {', '.join(unknown)}")


def load_settings(path: Path) -> PlanSettings:
    """Read the settings file; file paths are relative to it."""
    from kaavamaaraysavustaja.core import decisions as decision_log

    path = Path(path)
    if not path.exists():
        raise PlanError(f"Asetustiedostoa ei löydy: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise PlanError("Asetustiedoston on oltava YAML-sanakirja.")
    _unknown("asetukset", data, SETTINGS_FIELDS)
    base = path.resolve().parent

    def resolve(value: Any, where: str) -> str:
        if not value:
            raise PlanError(f"{where}: tiedosto puuttuu")
        candidate = Path(str(value))
        return str((candidate if candidate.is_absolute() else base / candidate).resolve())

    boundary_data = data.get("aluerajaus")
    if not isinstance(boundary_data, dict):
        raise PlanError("aluerajaus puuttuu (tiedosto, nimikentta, numerokentta)")
    _unknown("aluerajaus", boundary_data, BOUNDARY_FIELDS)
    boundary = BoundarySource(
        path=resolve(boundary_data.get("tiedosto"), "aluerajaus"),
        layer=_text(boundary_data.get("taso")),
        name_field=_text(boundary_data.get("nimikentta")),
        number_field=_text(boundary_data.get("numerokentta")),
    )
    layers = []
    items = data.get("kohdetasot")
    if not isinstance(items, list) or not items:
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
                name_field=_text(item.get("nimikentta")),
                description_field=_text(item.get("kuvauskentta")),
            )
        )
    plan = data.get("kaava") or {}
    if not isinstance(plan, dict):
        raise PlanError("kaava: sanakirja (kaavalaji, mittakaava …)")
    _unknown("kaava", plan, PLAN_FIELDS)
    try:
        decisions = decision_log.parse_decisions(data.get("ratkaisut"))
    except decision_log.DecisionError as error:
        raise PlanError(str(error)) from error
    overrides = {str(k): str(v) for k, v in (data.get("linjaukset") or {}).items()}
    out = resolve(data["ulos"], "ulos") if data.get("ulos") else None
    letter_codes = data.get("kirjaintunnukset") or {}
    if not isinstance(letter_codes, dict):
        raise PlanError("kirjaintunnukset: sanakirja otsikko → kirjaintunnus")
    letter_codes = {fold_key(str(k)): str(v).strip() for k, v in letter_codes.items() if str(v).strip()}
    return PlanSettings(PlanSource(boundary, layers), plan, decisions, overrides, out, path, letter_codes)


def guess_fields(columns: list[str]) -> dict[str, str]:
    """Default fields: the title has *otsikko* in its name, the text *teksti* or *maarays*."""
    found: dict[str, str] = {}
    folded = [(c, match.fold(c)) for c in columns]
    title = next((c for c, f in folded if "otsikko" in f), None)
    if title:
        found["title"] = title
    text = next((c for c, f in folded if "teksti" in f and c != title), None)
    text = text or next((c for c, f in folded if "maarays" in f and c != title), None)
    if text:
        found["text"] = text
    return found


def _layer_geometry(kind: str) -> str | None:
    kind = kind.upper().removeprefix("MULTI")
    return LAYER_GEOMETRY.get(kind)


def read_sources(settings: PlanSettings) -> SourceData:
    """Read the boundary and the layers from GeoPackages (command line, no QGIS)."""
    warnings: list[str] = []
    digest = hashlib.sha256()
    source = settings.source
    boundary = None
    if source.boundary is not None:
        try:
            layer, rows = gpkg.read_features(Path(source.boundary.path), source.boundary.layer)
        except gpkg.GpkgError as error:
            raise PlanError(f"Aluerajaus: {error}") from error
        digest.update(Path(source.boundary.path).read_bytes())
        rows = [row for row in rows if row.geometry]
        if len(rows) != 1:
            raise PlanError(f"Aluerajaustasolla {layer.name} on oltava yksi kohde; nyt {len(rows)}.")
        row = rows[0]
        for wanted in (source.boundary.name_field, source.boundary.number_field):
            if wanted and wanted not in layer.columns:
                raise PlanError(f"Aluerajaustasolla {layer.name} ei ole kenttää {wanted}.")
        boundary = Boundary(
            name=_text(row.attributes.get(source.boundary.name_field))
            if source.boundary.name_field
            else None,
            number=_text(row.attributes.get(source.boundary.number_field))
            if source.boundary.number_field
            else None,
            geometry=row.geometry,
            srid=str(layer.srid),
            had_z=row.had_z,
        )
        if _layer_geometry(layer.geometry_type) != "alue":
            raise PlanError(
                f"Aluerajaustason {layer.name} geometrian on oltava alue; nyt {layer.geometry_type}."
            )
    features: list[SourceFeature] = []
    for layer_source in source.layers:
        try:
            layer, rows = gpkg.read_features(Path(layer_source.path), layer_source.layer)
        except gpkg.GpkgError as error:
            raise PlanError(str(error)) from error
        digest.update(Path(layer_source.path).read_bytes())
        geometry = _layer_geometry(layer.geometry_type)
        if not layer_source.feature_type:
            layer_source.feature_type = {"alue": "aluevaraus", "viiva": "viiva", "piste": "piste"}.get(
                geometry or "", ""
            )
            if geometry == "alue":
                warnings.append(
                    f"Tasolle {layer.name} ei annettu kohdetyyppiä: oletuksena aluevaraus (valitse osa-alue, jos "
                    "kohteet ovat aluevarausten päällä)."
                )
        if geometry != GEOMETRY_OF_TYPE.get(layer_source.feature_type):
            raise PlanError(
                f"Tason {layer.name} geometria on {layer.geometry_type}, mutta kohdetyyppi on "
                f"{layer_source.feature_type or '–'}."
            )
        guessed = guess_fields(layer.columns)
        layer_source.title_field = layer_source.title_field or guessed.get("title", "")
        if not layer_source.title_field:
            raise PlanError(f"Tasolta {layer.name} puuttuu kaavamääräyksen otsikon kenttä (otsikkokentta).")
        if layer_source.text_field is None and "text" in guessed:
            layer_source.text_field = guessed["text"]
            warnings.append(f"Tason {layer.name} tekstikenttä: {guessed['text']} (päätelty nimestä).")
        for wanted in (
            layer_source.title_field,
            layer_source.text_field,
            layer_source.letter_code_field,
            layer_source.name_field,
            layer_source.description_field,
        ):
            if wanted and wanted not in layer.columns:
                raise PlanError(f"Tasolla {layer.name} ei ole kenttää {wanted}.")
        layer_source.layer = layer.name
        z_count = 0
        for row in rows:
            if row.geometry is None:
                warnings.append(f"Kohteella {layer.name}/{row.fid} ei ole geometriaa: se jätetään pois.")
                continue
            z_count += row.had_z

            def value(name: str | None, row=row) -> str | None:
                return _text(row.attributes.get(name)) if name else None

            features.append(
                SourceFeature(
                    layer=layer.name,
                    fid=row.fid,
                    feature_type=layer_source.feature_type,
                    geometry=row.geometry,
                    srid=str(layer.srid),
                    title=value(layer_source.title_field),
                    text=value(layer_source.text_field),
                    letter_code=value(layer_source.letter_code_field),
                    name=value(layer_source.name_field),
                    description=value(layer_source.description_field),
                    had_z=row.had_z,
                )
            )
        if z_count:
            warnings.append(f"Tason {layer.name} {z_count} kohteelta pudotettiin Z-arvot (Ryhti: vain 2D).")
    return SourceData(boundary, features, warnings, digest.hexdigest())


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
    """Group the features by (feature type, normalized title, normalized text, letter code)."""
    grouping = Grouping([], [])
    by_key: dict[tuple[str, str, str, str], SourceUnit] = {}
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
        )
        grouping.features.append(item)
        if not (f.title or "").strip():
            grouping.problems.append(
                f"Kohteelta {f.layer}/{f.fid} puuttuu kaavamääräyksen otsikko: sille ei tule kaavamääräysryhmää."
            )
            continue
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
        item.unit_id = existing.id
    for n, a in enumerate(grouping.units):
        for b in grouping.units[n + 1 :]:
            if fold_key(a.heading) != fold_key(b.heading):
                continue
            if grouping.types[a.id] != grouping.types[b.id]:
                if fold_key(a.normalized_text) == fold_key(b.normalized_text):
                    grouping.same_title_other_type.append((a.id, b.id))
                continue
            if near_same(a.normalized_text, b.normalized_text):
                grouping.near.append((a.id, b.id))
    return grouping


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
                "(Ryhti: aluemaisella kohteella pääkäyttötarkoitus tai osa-alue; K-5)."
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
    return [f"{unit.id} {unit.heading}: {claim}" for claim in claims]


# --------------------------------------------------------------------------------------
# Near-same texts: the question K16 and its answer


def merge_question(a: SourceUnit, b: SourceUnit, count_a: int, count_b: int) -> InterpretationQuestion:
    difference = difference_text(a.normalized_text, b.normalized_text)
    return InterpretationQuestion(
        id=f"{b.id}-{MERGE_QUESTION}",
        kind=MERGE_QUESTION,
        question=f"Yhdistetäänkö lähes samat määräykset? – {b.heading} ({a.id} ja {b.id})",
        options=[
            QuestionOption("erilliset", "Erilliset ryhmät", "Kumpikin teksti säilyy omassa ryhmässään."),
            QuestionOption(
                "teksti_a",
                f"Yksi ryhmä tekstillä A ({a.id}, {count_a} kohdetta)",
                f"Ryhmän {b.id} kohteet ({count_b}) saavat ryhmän {a.id}.",
            ),
            QuestionOption(
                "teksti_b",
                f"Yksi ryhmä tekstillä B ({b.id}, {count_b} kohdetta)",
                f"Ryhmän {a.id} kohteet ({count_a}) saavat ryhmän {b.id}.",
            ),
        ],
        recommendation="erilliset",
        basis=(
            f"Sama otsikko ja kohdetyyppi, tekstit eroavat vähän: {difference}. Teksti on koskematon, joten "
            "yhdistäminen tarkoittaa toisen tekstin valitsemista; valinta kirjataan päätöslokiin (K-4)."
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
                feature.unit_id = keep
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


def plan_info(kb: KnowledgeBase, settings: PlanSettings, boundary: Boundary | None) -> PlanInfo:
    data = plan_data(kb)
    defaults = data.get("oletukset") or {}
    section = settings.plan
    level = str(section.get("kaavataso") or "yleiskaava")
    name = _text(section.get("nimi")) or (boundary.name if boundary else None)
    if not name:
        raise PlanError("Kaavan nimi puuttuu: anna aluerajauksen nimikenttä tai kaava.nimi.")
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
        legal_effect=defaults.get("oikeusvaikutteisuus") if level == "yleiskaava" else None,
        scale=int(section.get("mittakaava") or defaults.get("mittakaava") or 0) or None,
        description=_text(section.get("kuvaus")) or (f"{name} ({number})" if number else name),
        underground=defaults.get("maanalaisuus", ""),
        municipality=str(section.get("kunta") or defaults.get("kunta") or ""),
        srid=srid,
        boundary=boundary.geometry if boundary else None,
        boundary_srid=boundary.srid if boundary else "",
    )


# --------------------------------------------------------------------------------------
# The whole: group, convert, fit to the feature types, ask, check


@dataclass
class PlanResult:
    project: ConversionProject
    notes: list[str] = field(default_factory=list)  # what the assistant changed or noticed
    grouping: Grouping | None = None


def build(
    kb: KnowledgeBase,
    settings: PlanSettings,
    data: SourceData,
    *,
    decisions: list[Decision] | None = None,
) -> PlanResult:
    """The conversion project of a plan: the groups converted and checked, objects linked."""
    from kaavamaaraysavustaja.core.convert import convert_units, overall_confidence
    from kaavamaaraysavustaja.core.policy import PolicyLibrary
    from kaavamaaraysavustaja.core.rules import RuleEngine

    info = plan_info(kb, settings, data.boundary)
    all_decisions = [*settings.decisions, *(decisions or [])]
    merges = [d for d in all_decisions if d.kind == MERGE_QUESTION]
    others = [d for d in all_decisions if d.kind != MERGE_QUESTION]
    grouping = group_features(data.features)
    if not grouping.units:
        raise PlanError("Kohteista ei koottu yhtään kaavamääräysryhmää (otsikot puuttuvat).")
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
        grouping.units,
        choices,
        plan_level=plan_level,
        mode="vooka",
        name=info.name,
        source=document,
        decisions=others,
    )
    project.plan_source, project.plan, project.features = settings.source, info, grouping.features
    notes = list(data.warnings) + list(grouping.problems)
    for unit in project.units:
        feature_type = grouping.types[unit.id]
        unit.proposal.geometry_types = [GEOMETRY_OF_TYPE[feature_type]]
        if unit.proposal.status != "muokattu":
            notes += apply_feature_type(kb, unit, feature_type)
        code = settings.letter_codes.get(fold_key(unit.heading))
        if code and not unit.proposal.letter_code:
            unit.proposal.letter_code = code
            unit.proposal.rationale.append(
                Rationale(f"Kirjaintunnus {code} asetuksista.", "kayttaja", "korkea")
            )
    counts: dict[str, int] = {}
    for feature in grouping.features:
        if feature.unit_id:
            counts[feature.unit_id] = counts.get(feature.unit_id, 0) + 1
    for a_id, b_id in grouping.near:
        a, b = project.unit(a_id), project.unit(b_id)
        b.proposal.questions.append(merge_question(a, b, counts[a_id], counts[b_id]))
    for a_id, b_id in grouping.same_title_other_type:
        a, b = project.unit(a_id), project.unit(b_id)
        notes.append(
            f"{a.heading}: sama määräys kohdetyypeillä {grouping.types[a_id]} ({a_id}) ja "
            f"{grouping.types[b_id]} ({b_id}); ryhmät ovat erilliset, koska Arho päättelee ryhmän tyypin "
            "sen kohteista."
        )
    engine = RuleEngine(kb)
    for unit in project.units:
        engine.apply(unit, plan_level=plan_level, mode="vooka")
        unit.proposal.confidence, unit.proposal.confidence_basis = overall_confidence(unit.proposal)
    notes += apply_merges(project, grouping, merges)
    if merges:
        project.decisions = [*project.decisions, *merges]
    ns = namespace(info.number or info.name)
    info.key = str(uuid.uuid5(ns, "plan"))
    for feature in project.features:
        feature.key = feature_key(ns, feature.layer, feature.fid)
    if notes:
        project.provenance[0].details["kaavan_huomautukset"] = notes
    return PlanResult(project, notes, grouping)
