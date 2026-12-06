"""Plan from spatial data (ADR-0025): grouping, near-same texts, feature type requirements, keys."""

import pytest

from kaavamaaraysavustaja.core import plan
from kaavamaaraysavustaja.core.model import ConversionProject, Decision

SETTINGS = "tests/data/kaava_asetukset.yaml"
SQUARE = {"type": "MultiPolygon", "coordinates": [[[[0, 0], [1, 0], [1, 1], [0, 0]]]]}
POINT = {"type": "MultiPoint", "coordinates": [[0, 0]]}


def feature(fid, title, text=None, feature_type="aluevaraus", layer="taso", geometry=None):
    return plan.SourceFeature(
        layer=layer,
        fid=fid,
        feature_type=feature_type,
        geometry=geometry or (POINT if feature_type == "piste" else SQUARE),
        srid="3067",
        title=title,
        text=text,
    )


@pytest.fixture(scope="module")
def settings(root):
    return plan.load_settings(root / SETTINGS)


@pytest.fixture(scope="module")
def data(settings):
    return plan.read_sources(settings)


@pytest.fixture(scope="module")
def result(kb, settings, data):
    return plan.build(kb, settings, data)


# --------------------------------------------------------------------------------------
# Settings and reading


def test_settings_paths_are_relative_to_the_file(settings, root):
    assert settings.source.boundary.path == str((root / "tests/data/kaavarajaus.gpkg").resolve())
    assert [layer.feature_type for layer in settings.source.layers] == [
        "aluevaraus",
        "osa-alue",
        "viiva",
        "piste",
    ]


def test_settings_errors(tmp_path):
    path = tmp_path / "a.yaml"
    boundary = "aluerajaus: {tiedosto: r.gpkg}\n"
    path.write_text(boundary + "kohdetasot:\n  - tiedosto: x.gpkg\n    kohdetyyppi: alue\n", encoding="utf-8")
    with pytest.raises(plan.PlanError, match="kohdetyyppi"):
        plan.load_settings(path)
    path.write_text("kohdetasot: []\n", encoding="utf-8")
    with pytest.raises(plan.PlanError, match="aluerajaus"):
        plan.load_settings(path)
    path.write_text(boundary + "kohdetasot: [{tiedosto: x.gpkg}]\ntuntematon: 1\n", encoding="utf-8")
    with pytest.raises(plan.PlanError, match="tuntematon"):
        plan.load_settings(path)


def test_read_sources(data):
    assert data.boundary.name == "Eteläinen vaiheyleiskaava 2025-2029"
    assert data.boundary.number == "yk053"
    assert data.boundary.srid == "3878"
    assert len(data.features) == 15 + 9 + 6 + 8
    assert {f.srid for f in data.features} == {"3878"}


def test_guess_fields():
    fields = plan.guess_fields(["fid", "kaavamaarays_otsikko", "kaavamaarays_teksti", "muu"])
    assert fields == {"title": "kaavamaarays_otsikko", "text": "kaavamaarays_teksti"}
    assert plan.guess_fields(["otsikko", "maarays"])["text"] == "maarays"


# --------------------------------------------------------------------------------------
# Grouping


def test_same_title_and_text_is_one_group():
    grouping = plan.group_features(
        [feature(1, "ASUMISEN ALUE", "Teksti."), feature(2, "ASUMISEN ALUE", "Teksti.")]
    )
    assert len(grouping.units) == 1
    assert [f.unit_id for f in grouping.features] == ["u001", "u001"]


def test_line_breaks_in_title_and_text_do_not_split_a_group():
    grouping = plan.group_features(
        [
            feature(1, "ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT\nALUE", "Alue varataan\nasumiselle."),
            feature(2, "ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE", "Alue varataan asumiselle."),
        ]
    )
    assert len(grouping.units) == 1
    assert grouping.units[0].heading == "ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE"


def test_same_definition_on_different_feature_types_is_two_groups():
    grouping = plan.group_features(
        [
            feature(1, "LUONNONSUOJELUALUE TAI -KOHDE", "T."),
            feature(2, "LUONNONSUOJELUALUE TAI -KOHDE", "T.", "piste"),
        ]
    )
    assert len(grouping.units) == 2
    assert grouping.same_title_other_type == [("u001", "u002")]
    assert grouping.near == []


def test_clearly_different_text_is_a_separate_group_without_question():
    grouping = plan.group_features(
        [
            feature(1, "SELVITYSALUE", "Alueen käyttö selvitetään erikseen."),
            feature(
                2, "SELVITYSALUE", "Täysin toinen määräys, jossa on paljon muuta sisältöä kuin ensimmäisessä."
            ),
        ]
    )
    assert len(grouping.units) == 2
    assert grouping.near == []


def test_texts_that_differ_by_a_full_stop_are_near_same():
    grouping = plan.group_features(
        [feature(1, "ALUE", "Aluetta kehitetään hyvin."), feature(2, "ALUE", "Aluetta kehitetään hyvin")]
    )
    assert len(grouping.units) == 2  # separate by default (K-4)
    assert grouping.near == [("u001", "u002")]


def test_empty_title_is_a_problem():
    grouping = plan.group_features([feature(1, "  ", "Teksti."), feature(2, "ALUE")])
    assert len(grouping.units) == 1
    assert grouping.features[0].unit_id is None
    assert "taso/1" in grouping.problems[0]


def test_order_follows_feature_types():
    grouping = plan.group_features([feature(1, "PISTE", feature_type="piste"), feature(2, "ALUE")])
    assert [u.heading for u in grouping.units] == ["ALUE", "PISTE"]
    assert grouping.units[0].geometry_hint == "alue" and grouping.units[1].geometry_hint == "piste"


# --------------------------------------------------------------------------------------
# The test data


def unit_of(result, layer, fid):
    feature = next(f for f in result.project.features if f.layer == layer and f.fid == fid)
    return result.project.unit(feature.unit_id)


def test_fid_3_and_15_are_separate_groups_with_a_question(result):
    a = unit_of(result, "kaava_aluevaraukset", 3)
    b = unit_of(result, "kaava_aluevaraukset", 15)
    assert a.id != b.id
    assert a.normalized_text.rstrip(".") == b.normalized_text.rstrip(".")
    (question,) = [q for q in b.proposal.questions if q.kind == plan.MERGE_QUESTION]
    assert question.is_open and question.recommendation == "erilliset"
    assert [o.id for o in question.options] == ["erilliset", "teksti_a", "teksti_b"]
    assert "." in question.basis  # the difference is shown


def test_every_feature_has_a_group(result):
    assert all(f.unit_id for f in result.project.features)
    assert len(result.project.units) == 14 + 1 + 9 + 6 + 8


def test_feature_type_sets_geometry(result):
    for f in result.project.features:
        assert result.project.unit(f.unit_id).proposal.geometry_types == [
            plan.GEOMETRY_OF_TYPE[f.feature_type]
        ]


def infos(unit):
    return {i.type.value for r in unit.proposal.regulations for i in r.additional_infos}


def test_sub_areas_get_osa_alue_and_are_told(result):
    for f in result.project.features:
        unit = result.project.unit(f.unit_id)
        if f.feature_type == "osa-alue" and unit.proposal.regulations:
            assert "osaAlue" in infos(unit) and "paakayttotarkoitus" not in infos(unit), unit.heading
    assert any("osa-alue" in note for note in result.notes)


def test_points_and_lines_have_no_main_use_or_sub_area(result):
    for f in result.project.features:
        if f.feature_type in ("viiva", "piste"):
            assert not {"osaAlue", "paakayttotarkoitus"} & infos(result.project.unit(f.unit_id))


def test_area_reservations_have_main_use(result):
    unit = unit_of(result, "kaava_aluevaraukset", 1)  # ASUMISEN ALUE
    assert "paakayttotarkoitus" in infos(unit)


def test_reservation_without_possible_main_use_gets_sub_area(result):
    unit = unit_of(result, "kaava_aluevaraukset", 14)  # SELVITYSALUE: not in the Aluevaraus hierarchy
    assert infos(unit) == {"osaAlue"}
    assert any(n.startswith(f"{unit.id} SELVITYSALUE") and "osa-alue" in n for n in result.notes)


def test_letter_codes_from_settings(result):
    assert unit_of(result, "kaava_aluevaraukset", 2).proposal.letter_code == "A/V"
    assert unit_of(result, "kaava_aluevaraukset", 4).proposal.letter_code == "C"  # from the conversion


def test_project_round_trip_keeps_plan(result):
    again = ConversionProject.from_json(result.project.to_json())
    assert again == result.project
    assert again.plan.name == "Eteläinen vaiheyleiskaava 2025-2029"
    assert again.plan_source.layers[0].feature_type == "aluevaraus"


def test_old_project_without_plan_loads(result):
    data = result.project.to_dict()
    for key in ("plan", "plan_source", "features"):
        data.pop(key)
    data["format_version"] = 5
    old = ConversionProject.from_dict(data)
    assert old.plan is None and old.features == []


# --------------------------------------------------------------------------------------
# Keys and plan info


def test_keys_are_stable(kb, settings, data, result):
    again = plan.build(kb, settings, data)
    assert [f.key for f in again.project.features] == [f.key for f in result.project.features]
    assert [u.proposal.key for u in again.project.units] == [u.proposal.key for u in result.project.units]
    assert again.project.plan.key == result.project.plan.key
    assert len({f.key for f in result.project.features}) == len(result.project.features)


def test_feature_key_depends_on_layer_and_fid():
    namespace = plan.namespace("yk053")
    assert plan.feature_key(namespace, "a", 1) == plan.feature_key(namespace, "a", 1)
    assert plan.feature_key(namespace, "a", 1) != plan.feature_key(namespace, "a", 2)
    assert plan.feature_key(namespace, "a", 1) != plan.feature_key(plan.namespace("yk054"), "a", 1)


def test_plan_type_from_the_code_list(kb, result):
    code = kb.index.by_uri(result.project.plan.plan_type.uri)
    assert code.codelist == "RY_Kaavalaji" and code.name["fi"] == "Vaiheyleiskaava"
    assert result.project.plan.plan_type.codelist_version == kb.codelist_version("RY_Kaavalaji")


def test_plan_type_choices_and_suggestion(kb):
    names = [c.name["fi"] for c in plan.plan_types(kb, "yleiskaava")]
    assert "Vaiheyleiskaava" in names and "Osayleiskaava" in names and "Asemakaava" not in names
    assert plan.suggest_plan_type(kb, "Eteläinen osayleiskaava").name["fi"] == "Osayleiskaava"
    assert plan.resolve_plan_type(kb, "23", "yleiskaava").name["fi"] == "Osayleiskaava"
    with pytest.raises(plan.PlanError, match="Kaavalaji"):
        plan.resolve_plan_type(kb, "ranta-asemakaava", "yleiskaava")


def test_plan_info_defaults(result):
    info = result.project.plan
    assert info.scale == 8000
    assert info.lifecycle.endswith("kaavaelinkaari/code/03")
    assert info.srid == "3878"  # the CLI exports in the source system
    assert info.description == "Eteläinen vaiheyleiskaava 2025-2029 (yk053)"


# --------------------------------------------------------------------------------------
# Merging near-same texts (K16)


def test_merge_decision_uses_the_chosen_text(kb, settings, data, result):
    b = unit_of(result, "kaava_aluevaraukset", 15)
    a = unit_of(result, "kaava_aluevaraukset", 3)
    decision = Decision(question_id=f"{b.id}-K16", unit_id=b.id, option="teksti_a", kind="K16")
    merged = plan.build(kb, settings, data, decisions=[decision])
    f15 = next(f for f in merged.project.features if f.layer == "kaava_aluevaraukset" and f.fid == 15)
    assert f15.unit_id == a.id
    assert merged.project.unit(b.id).duplicates_of == a.id
    question = next(q for q in merged.project.unit(b.id).proposal.questions if q.kind == "K16")
    assert question.answer == "teksti_a" and question.resolved_by == "kayttaja"
