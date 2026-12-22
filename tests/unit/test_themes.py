"""Source themes, layer roles and copies (ADR-0028, T1): ``core/themes.py`` and the plan of the
synthetic multi-theme test data (``tests/data/teemat/``, ``tools/make_theme_test_data.py``)."""

import json
import re
from types import SimpleNamespace

import pytest

from kaavamaaraysavustaja.core import plan, themes
from kaavamaaraysavustaja.core.model import (
    FORMAT_VERSION,
    CodeRef,
    ConversionProject,
    FeatureCopy,
    PlanSource,
    themes_of,
)
from kaavamaaraysavustaja.core.rules.plan_checks import PlanRuleEngine

SETTINGS = "tests/data/teemat/teemat_asetukset.yaml"
BROKEN = "tests/data/teemat/rikottu/teemat_rikottu_asetukset.yaml"
THEME_URI = themes.PLANNING_THEME_URI + "/code/"
SQUARE = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]]


def polygon(ring, dx=0.0):
    return {"type": "Polygon", "coordinates": [[[x + dx, y] for x, y in ring]]}


def source(layer, fid=1, theme="A", geometry=None, feature_type="aluevaraus"):
    return SimpleNamespace(
        layer=layer, fid=fid, theme=theme, feature_type=feature_type, geometry=geometry or polygon(SQUARE)
    )


@pytest.fixture(scope="module")
def settings(root):
    return plan.load_settings(root / SETTINGS)


@pytest.fixture(scope="module")
def result(kb, settings):
    return plan.build(kb, settings, plan.read_sources(settings))


@pytest.fixture(scope="module")
def broken(kb, root):
    settings = plan.load_settings(root / BROKEN)
    return plan.build(kb, settings, plan.read_sources(settings))


# --------------------------------------------------------------------------------------
# Layer roles (K-1, P-3)


def test_role_words_from_knowledge(kb):
    words = themes.role_words(kb)
    assert set(words) == set(themes.ROLES)
    assert all(words[role] for role in themes.ROLES)


@pytest.mark.parametrize(
    ("name", "geometry", "role"),
    [
        ("kaupunkirakenne_kaavarajaus", "alue", "kaavarajaus"),
        ("kaupunkirakenne_aluevaraukset", "alue", "aluevaraukset"),
        ("viherverkko_täydentävät_aluekohteet", "alue", "taydentavat"),
        ("Liikenne Osa-alueet", None, "taydentavat"),
        ("liikenne_viivakohteet", "viiva", "viivat"),
        ("liikenne_pistekohteet", "piste", "pisteet"),
        ("liikenne_pistekohteet", "alue", ""),  # the geometry does not fit
        ("aluevaraukset_rajaus", "alue", ""),  # ambiguous: the user chooses
        ("kohteet", None, ""),
    ],
)
def test_guess_role(kb, name, geometry, role):
    assert themes.guess_role(name, themes.role_words(kb), geometry) == role


# --------------------------------------------------------------------------------------
# Geometry comparison and copies (P-1, K-5)


def test_same_geometry_within_tolerance():
    a = polygon(SQUARE)
    assert themes.same_geometry(a, polygon(SQUARE, 0.003), 0.01)
    assert not themes.same_geometry(a, polygon(SQUARE, 0.02), 0.01)
    assert not themes.same_geometry(a, {"type": "LineString", "coordinates": SQUARE}, 0.01)


def test_same_geometry_normalized():
    """Another start vertex, the other direction and the parts in another order are the same."""
    ring = SQUARE[:-1]
    shifted = ring[2:] + ring[:2]
    reversed_ring = list(reversed(ring))
    a = polygon(SQUARE)
    assert themes.same_geometry(a, polygon(shifted + shifted[:1]), 0.01)
    assert themes.same_geometry(a, polygon(reversed_ring + reversed_ring[:1]), 0.01)
    line = {"type": "LineString", "coordinates": [[0, 0], [5, 5], [9, 1]]}
    backwards = {"type": "LineString", "coordinates": [[9, 1], [5, 5], [0, 0]]}
    assert themes.same_geometry(line, backwards, 0.01)
    other = [[x + 100, y] for x, y in SQUARE]
    multi_a = {"type": "MultiPolygon", "coordinates": [[SQUARE], [other]]}
    multi_b = {"type": "MultiPolygon", "coordinates": [[other], [SQUARE]]}
    assert themes.same_geometry(multi_a, multi_b, 0.01)


def test_find_copies_only_across_layers():
    features = [
        source("a_aluevaraukset", 1, "A"),
        source("a_aluevaraukset", 2, "A"),  # the same layer: not a copy
        source("b_aluevaraukset", 1, "B", polygon(SQUARE, 0.003)),
        source("c_aluevaraukset", 1, "C", polygon(SQUARE, 0.02)),  # 2 cm: not a copy
        source("b_osa_alueet", 1, "B", feature_type="osa-alue"),  # another feature type
    ]
    clusters = themes.find_copies(features, 0.01)
    assert [0, 2] in clusters and [1] in clusters
    assert [3] in clusters and [4] in clusters
    assert sum(len(c) for c in clusters) == len(features)


def test_canonical_order_and_main_theme():
    features = [
        source("viherverkko_aluevaraukset", 3, "Viherverkko"),
        source("kaupunkirakenne_aluevaraukset", 7, "Kaupunkirakenne"),
        source("Alku_aluevaraukset", 1, "Liikenne"),
    ]
    order = themes.canonical_order(features, "Kaupunkirakenne")
    assert [f.layer for f in order] == [
        "kaupunkirakenne_aluevaraukset",
        "Alku_aluevaraukset",
        "viherverkko_aluevaraukset",
    ]
    clusters = themes.find_copies(features, 0.01)
    # A tie in copies found: the most area reservations, then the order of the themes.
    assert (
        themes.infer_main_theme(features, clusters, ["Liikenne", "Viherverkko", "Kaupunkirakenne"])
        == "Liikenne"
    )
    features.append(source("kaupunkirakenne_aluevaraukset", 8, "Kaupunkirakenne", polygon(SQUARE, 50)))
    clusters = themes.find_copies(features, 0.01)
    assert themes.infer_main_theme(features, clusters, ["Liikenne", "Viherverkko", "Kaupunkirakenne"]) == (
        "Kaupunkirakenne"
    )


# --------------------------------------------------------------------------------------
# Settings version 2


def test_settings_v2(settings):
    source = settings.source
    assert [t.name for t in source.themes] == ["Kaupunkirakenne", "Viherverkko", "Liikennejärjestelmä"]
    first = source.themes[0]
    assert [c.uri for c in first.national_themes] == [THEME_URI + "01", THEME_URI + "02"]
    assert first.boundary is not None and first.boundary.name_field == "kaavan_nimi"
    assert [layer.role for layer in first.layers] == ["aluevaraukset", "taydentavat", "viivat"]
    assert source.themes[1].layers[1].role == "taydentavat"  # "täydentävät" in the layer name
    assert source.themes[2].layers[-1].feature_type == "piste"


def test_settings_v2_round_trip(settings, tmp_path):
    text = plan.settings_to_yaml(settings, [], {}, tmp_path / "a.yaml")
    path = tmp_path / "a.yaml"
    path.write_text(text, encoding="utf-8")
    again = plan.load_settings(path)
    assert [t.name for t in again.source.themes] == [t.name for t in settings.source.themes]
    assert [[c.uri for c in t.national_themes] for t in again.source.themes] == [
        [c.uri for c in t.national_themes] for t in settings.source.themes
    ]
    assert [[layer.role for layer in t.layers] for t in again.source.themes] == [
        [layer.role for layer in t.layers] for t in settings.source.themes
    ]


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("teemat: []\n", "teema"),
        ("teemat:\n  - {nimi: A, tasot: [{tiedosto: a.gpkg, rooli: tuntematon}]}\n", "rooli"),
        (
            "teemat:\n  - {nimi: A, kansalliset_teemat: ['01'], tasot: [{tiedosto: a.gpkg, rooli: kaavarajaus}]}\n"
            "  - {nimi: A, tasot: [{tiedosto: b.gpkg, rooli: aluevaraukset}]}\n",
            "A",
        ),
        (
            "paateema: B\nteemat:\n  - {nimi: A, tasot: [{tiedosto: a.gpkg, rooli: kaavarajaus}]}\n",
            "B",
        ),
    ],
)
def test_settings_v2_errors(tmp_path, body, message):
    path = tmp_path / "a.yaml"
    path.write_text("versio: 2\n" + body, encoding="utf-8")
    with pytest.raises(plan.PlanError, match=message):
        plan.load_settings(path)


def test_old_project_is_one_theme(root):
    """A project of format 9 or a v1 settings file is one theme without a name (themes_of)."""
    old = plan.load_settings(root / "tests/data/kaava_asetukset.yaml")
    assert old.source.themes == []
    (theme,) = themes_of(old.source)
    assert theme.name == "" and theme.boundary is old.source.boundary
    assert theme.layers == old.source.layers
    assert themes_of(None) == []
    assert FORMAT_VERSION == 16  # 11: merging (ADR-0028 T3), 12: handover, 13: relative paths (ADR-0029),
    # 14: a group's own letter code, 15: the assembler's feedback drafts (ADR-0030)


def test_settings_from_project_keep_themes(result):
    """T2: the dock gets the themes of a saved project (no longer one flat list of layers)."""
    again = plan.settings_from_project(result.project)
    assert [t.name for t in again.source.themes] == [t.name for t in result.project.plan_source.themes]
    assert again.source.themes is not result.project.plan_source.themes


# --------------------------------------------------------------------------------------
# The plan of the test data


def test_copies_are_one_object(result):
    project = result.project
    assert len(project.features) == 38
    assert themes.source_count(project) == 45
    assert sum(len(f.copies) for f in project.features) == 7
    # The canonical source is the main theme's: its keys do not depend on the other themes.
    assert project.plan_source.main_theme_used == "Kaupunkirakenne"
    reservations = [f for f in project.features if f.feature_type == "aluevaraus"]
    assert {f.theme for f in reservations} == {"Kaupunkirakenne"}
    assert all(copy.unit_id == f.unit_id for f in project.features for copy in f.copies)
    assert not result.data_notes


def test_general_groups_per_theme(result):
    generals = plan.general_units(result.project)
    assert [u.heading for u in generals] == [
        "Yleismääräykset: Kaupunkirakenne",
        "Yleismääräykset: Viherverkko",
        "Yleismääräykset: Liikennejärjestelmä",
    ]
    ns = plan.namespace(result.project.plan.number or result.project.plan.name)
    import uuid

    assert generals[1].proposal.key == str(uuid.uuid5(ns, "yleismaarays/Viherverkko"))


def test_group_themes_union(result):
    project = result.project
    codes = themes.group_themes(project)
    heading = {u.id: u.heading for u in project.units}
    by_heading = {heading[u]: [c.rsplit("/", 1)[-1] for c in uris] for u, uris in codes.items()}
    assert by_heading["KESKUSPUISTOVERKOSTO"] == ["01", "02", "17", "18"]
    assert by_heading["Yleismääräykset: Liikennejärjestelmä"] == ["12"]


def test_export_plan_themes(kb, result, tmp_path):
    pytest.importorskip("jsonschema")
    paths = plan.export_plan(kb, result.project, tmp_path, "teemat").paths
    data = json.loads(paths["ryhti"].read_text(encoding="utf-8"))
    assert len(data["planObjects"]) == 38
    regulations = [
        r
        for g in data["planRegulationGroups"] + data["generalRegulationGroups"]
        for r in g["planRegulations"]
    ]
    assert all(r.get("planThemes") for r in regulations)
    assert all(t.startswith(THEME_URI) for r in regulations for t in r["planThemes"])
    report = paths["markdown"].read_text(encoding="utf-8")
    assert "## Teemat ja kopiot" in report


def test_content_keys_are_stable(kb, settings, result):
    """The keys of the groups come from their content (K-20): a new build gives the same keys."""
    again = plan.build(kb, settings, plan.read_sources(settings))
    ns = plan.namespace(result.project.plan.number or result.project.plan.name)
    types = result.grouping.types

    def keys(project, grouping_types):
        return sorted(
            plan.group_content_key(ns, u, grouping_types[u.id])
            for u in project.units
            if u.id in grouping_types
        )

    assert keys(result.project, types) == keys(again.project, again.grouping.types)
    assert [f.key for f in result.project.features] == [f.key for f in again.project.features]


def test_plan_rules_accept_the_test_data(kb, result):
    results = PlanRuleEngine(kb).check(result.project)
    assert not [r for r in results if r.severity == "virhe"], results


def test_default_description():
    assert plan.default_description("Kaava (ab)", "X-1") == "Kaava (ab), X-1"
    assert plan.default_description("Kaava", "X-1") == "Kaava (X-1)"


# --------------------------------------------------------------------------------------
# Broken data (plan chapter 9): data notes and rules


def test_broken_data_notes(broken):
    notes = "\n".join(broken.data_notes)
    assert not re.search(r"\b(?:K-?\d{1,2}|R-\d{2}|ADR-\d{4})\b", notes)  # no internal ids (ADR-0030 K-1)
    assert "on eri otsikko tai teksti" in notes  # another text on a copy
    assert "se viedään omana aluevarauksenaan" in notes  # 2 cm: not a copy
    assert "rajaus eroaa" in notes  # K-6
    # 3 mm is within the tolerance: still a copy.
    assert sum(len(f.copies) for f in broken.project.features) == 6
    assert broken.project.provenance[0].details["aineiston_huomiot"] == broken.data_notes


def test_rule_single_main_use_group(kb, result):
    """R-37: an object whose copies have groups with a main use of their own is an error."""
    project = ConversionProject.from_dict(result.project.to_dict())
    feature = next(f for f in project.features if f.copies and f.feature_type == "aluevaraus")
    other = next(
        f.unit_id
        for f in project.features
        if f.feature_type == "aluevaraus" and f.unit_id and f.unit_id != feature.unit_id
    )
    copy = feature.copies[0]
    feature.copies[0] = FeatureCopy(copy.theme, copy.layer, copy.fid, other)
    found = [r for r in PlanRuleEngine(kb).check(project) if r.rule_id == "R-37"]
    assert len(found) == 1 and found[0].severity == "virhe"


def test_rule_planning_theme_codes(kb, result):
    """R-38: a national planning theme must be a valid code of kaavoitusteema."""
    project = ConversionProject.from_dict(result.project.to_dict())
    theme = project.plan_source.themes[0]
    theme.national_themes[0] = CodeRef("http://uri.suomi.fi/codelist/rytj/kaavaelinkaari/code/03")
    found = [r for r in PlanRuleEngine(kb).check(project) if r.rule_id == "R-38"]
    assert len(found) == 1 and found[0].severity == "virhe"


def test_unknown_national_theme(kb, root):
    settings = plan.load_settings(root / SETTINGS)
    settings.source.themes[2].national_themes = [CodeRef(THEME_URI + "77", "")]
    with pytest.raises(plan.PlanError, match="77"):
        plan.build(kb, settings, plan.read_sources(settings))


def test_plan_source_without_themes_is_unchanged():
    assert PlanSource().themes == [] and PlanSource().main_theme == ""
