"""Whole plan to Ryhti JSON (ADR-0025): exporter, schema and plan-level rules."""

import copy

import pytest

from kaavamaaraysavustaja.core import plan
from kaavamaaraysavustaja.core.model import RuleResult
from kaavamaaraysavustaja.core.rules.plan_checks import PlanRuleEngine, blocking
from kaavamaaraysavustaja.exporters import ryhti_plan

SETTINGS = "tests/data/kaava_asetukset.yaml"


@pytest.fixture(scope="module")
def settings(root):
    return plan.load_settings(root / SETTINGS)


@pytest.fixture(scope="module")
def data(settings):
    return plan.read_sources(settings)


@pytest.fixture(scope="module")
def project(kb, settings, data):
    return plan.build(kb, settings, data).project


@pytest.fixture(scope="module")
def plan_json(kb, project):
    return ryhti_plan.plan_json(kb, project)


def fresh(kb, settings, data):
    return plan.build(kb, settings, data).project


# --------------------------------------------------------------------------------------
# Exporter


def test_plan_passes_the_schema(kb, plan_json):
    pytest.importorskip("jsonschema")
    from kaavamaaraysavustaja.validation.schema import validate_plan

    assert validate_plan(plan_json, kb.load_schema()) == []


def test_plan_structure(plan_json, project):
    assert plan_json["planKey"] == project.plan.key
    assert plan_json["scale"] == 8000
    assert plan_json["geographicalArea"]["srid"] == "3878"
    assert plan_json["geographicalArea"]["geometry"]["type"] == "MultiPolygon"
    assert len(plan_json["planObjects"]) == 38
    assert "planThemes" not in str(plan_json.keys())
    assert plan_json["legalEffectOfLocalMasterPlans"]


def test_general_regulation_group(kb, settings, data, plan_json, project):
    (group,) = plan_json["generalRegulationGroups"]
    (unit,) = plan.general_units(project)
    assert group["generalRegulationGroupKey"] == unit.proposal.key
    assert group["titleOfPlanRegulation"] == {"fin": "YLEISMÄÄRÄYKSET"}
    assert group["groupNumber"] == len(plan_json["planRegulationGroups"]) + 1  # K-9
    (regulation,) = group["planRegulations"]  # L-03 default: not split
    assert regulation["value"]["text"]["fin"] == unit.raw_text  # VOOKA: the text untouched
    keys = {r["planRegulationGroupKey"] for r in plan_json["planRegulationGroupRelations"]}
    assert unit.proposal.key not in keys  # not linked to plan objects
    again = plan.general_units(fresh(kb, settings, data))[0]
    assert again.proposal.key == unit.proposal.key  # the same key on a new export


def test_general_regulations_split_by_policy(kb, settings, data):
    split = copy.deepcopy(settings)
    split.overrides = {"L-03": "kappaleittain"}
    project = plan.build(kb, split, data).project
    (group,) = ryhti_plan.plan_json(kb, project)["generalRegulationGroups"]
    assert len(group["planRegulations"]) == 3  # K-2: as in the text conversion


def test_no_general_regulations_without_the_field(kb, settings, data):
    none = copy.deepcopy(settings)
    none.source.boundary.general_text_field = ""
    project = plan.build(kb, none, data).project
    assert "generalRegulationGroups" not in ryhti_plan.plan_json(kb, project)
    report = plan.plan_report(kb, project)
    assert "Ei yleismääräyksiä" in report


def test_empty_general_group_is_left_out_and_told(kb, settings, data):
    project = fresh(kb, settings, data)
    (unit,) = plan.general_units(project)
    unit.proposal.status = "hylatty"
    assert "generalRegulationGroups" not in ryhti_plan.plan_json(kb, project)
    found = [r for r in PlanRuleEngine(kb).check(project) if r.rule_id == "R-36"]
    assert len(found) == 1 and found[0].severity == "varoitus" and "hylätty" in found[0].message
    assert not blocking(found)


def test_report_has_the_general_regulations(kb, project):
    report = plan.plan_report(kb, project)
    assert "## Yleismääräykset" in report and "yleismaaraykset_teksti" in report
    assert "yleismääräysryhmiä 1" in report


def test_one_object_per_source_feature_multipart_kept(plan_json):
    types = {o["geometry"]["geometry"]["type"] for o in plan_json["planObjects"]}
    assert types == {"MultiPolygon", "MultiLineString", "MultiPoint"}  # K-9
    assert {o["geometry"]["srid"] for o in plan_json["planObjects"]} == {"3878"}


def test_no_name_without_name_field(plan_json):
    assert all("name" not in o for o in plan_json["planObjects"])  # K-6


def test_name_and_description_from_fields(kb, settings, data):
    data2 = copy.deepcopy(data)
    for f in data2.features:
        f.name, f.description = f"Kohde {f.fid}", "Kuvaus"
    project = plan.build(kb, settings, data2).project
    objects = ryhti_plan.plan_json(kb, project)["planObjects"]
    assert objects[0]["name"] == {"fin": "Kohde 1"} and objects[0]["description"] == {"fin": "Kuvaus"}


def test_relations_and_group_numbers(plan_json):
    objects = {o["planObjectKey"] for o in plan_json["planObjects"]}
    groups = {g["planRegulationGroupKey"] for g in plan_json["planRegulationGroups"]}
    relations = plan_json["planRegulationGroupRelations"]
    assert {r["planObjectKey"] for r in relations} == objects
    assert {r["planRegulationGroupKey"] for r in relations} == groups
    assert [g["groupNumber"] for g in plan_json["planRegulationGroups"]] == list(
        range(1, len(plan_json["planRegulationGroups"]) + 1)
    )


def test_lifecycle_of_objects_and_regulations_is_the_plans(plan_json):
    lifecycle = plan_json["lifeCycleStatus"]
    assert {o["lifeCycleStatus"] for o in plan_json["planObjects"]} == {lifecycle}
    assert {
        r["lifeCycleStatus"] for g in plan_json["planRegulationGroups"] for r in g["planRegulations"]
    } == {lifecycle}


def test_coordinates_rounded_and_repeats_removed():
    geometry = {"type": "LineString", "coordinates": [[1.00001, 2.00004], [1.0004, 2.0], [3.12345, 4.0]]}
    assert ryhti_plan.clean_geometry(geometry) == {
        "type": "LineString",
        "coordinates": [[1.0, 2.0], [3.123, 4.0]],
    }
    ring = [[0, 0], [10, 0], [10, 0.0001], [10, 10], [0, 0]]
    cleaned = ryhti_plan.clean_geometry({"type": "Polygon", "coordinates": [ring]})
    assert cleaned["coordinates"][0] == [[0, 0], [10, 0], [10, 10], [0, 0]]


def test_merged_group_is_exported_once(kb, settings, data, project):
    from kaavamaaraysavustaja.core.model import Decision

    f15 = next(f for f in project.features if f.layer == "kaava_aluevaraukset" and f.fid == 15)
    decision = Decision(question_id=f"{f15.unit_id}-K16", unit_id=f15.unit_id, option="teksti_a", kind="K16")
    merged = plan.build(kb, settings, data, decisions=[decision]).project
    exported = ryhti_plan.plan_json(kb, merged)
    assert len(exported["planObjects"]) == 38
    assert f15.unit_id not in {
        u.id
        for u in merged.units
        if u.proposal.key in {g["planRegulationGroupKey"] for g in exported["planRegulationGroups"]}
    }


# --------------------------------------------------------------------------------------
# Plan-level rules (plan chapter 6)


def rules(kb, project):
    return PlanRuleEngine(kb).check(project)


def ids(results: list[RuleResult], severity=None):
    return sorted({r.rule_id for r in results if severity is None or r.severity == severity})


def test_test_data_passes_local_plan_rules(kb, project):
    results = rules(kb, project)
    assert blocking(results) == []
    assert ids(results, "arho") == ["R-28"]  # 3878 instead of Arho's 3067


def test_arho_notes_do_not_block(kb, project):
    results = rules(kb, project)
    assert all(r.severity == "arho" for r in results if r.rule_id == "R-28")
    assert not any(r.rule_id == "R-28" for r in blocking(results))


def test_feature_without_group(kb, settings, data):
    project = fresh(kb, settings, data)
    project.features[0].unit_id = None
    assert "R-23" in ids(blocking(rules(kb, project)))


def test_srid_not_allowed_and_mixed(kb, settings, data):
    project = fresh(kb, settings, data)
    project.plan.srid = "2393"
    assert "R-25" in ids(blocking(rules(kb, project)))
    project = fresh(kb, settings, data)
    project.features[0].srid = "3067"
    found = [r for r in rules(kb, project) if r.rule_id == "R-25"]
    assert found and found[0].severity == "virhe"


def test_geometry_type_must_match_feature_type(kb, settings, data):
    project = fresh(kb, settings, data)
    project.features[0].geometry = {"type": "MultiPoint", "coordinates": [[0, 0]]}
    assert "R-25" in ids(blocking(rules(kb, project)))


def test_sub_area_with_main_use_is_a_warning(kb, settings, data):
    from kaavamaaraysavustaja.core.edits import ref
    from kaavamaaraysavustaja.core.model import AdditionalInfo
    from kaavamaaraysavustaja.knowledge.codelists import ADDITIONAL_INFO_TYPE

    project = fresh(kb, settings, data)
    feature = next(f for f in project.features if f.feature_type == "osa-alue")
    regulation = project.unit(feature.unit_id).proposal.regulations[0]
    regulation.additional_infos = [AdditionalInfo(ref(kb, ADDITIONAL_INFO_TYPE, "paakayttotarkoitus"))]
    found = [r for r in rules(kb, project) if r.rule_id == "R-26"]
    assert found and found[0].severity == "varoitus"


def test_area_without_main_use_or_sub_area(kb, settings, data):
    project = fresh(kb, settings, data)
    feature = next(f for f in project.features if f.feature_type == "osa-alue")
    for regulation in project.unit(feature.unit_id).proposal.regulations:
        regulation.additional_infos = []
    assert "R-24" in ids(blocking(rules(kb, project)))


def test_color_number_is_an_arho_note(kb, settings, data):
    project = fresh(kb, settings, data)
    project.units[0].proposal.color_code = "#ff0000"
    found = [r for r in rules(kb, project) if r.rule_id == "R-29"]
    assert found and found[0].severity == "arho"


def test_arho_srid_note_disappears_with_3067(kb, settings, data):
    project = fresh(kb, settings, data)
    project.plan.srid = "3067"
    for f in project.features:
        f.srid = "3067"
    assert "R-28" not in ids(rules(kb, project))
