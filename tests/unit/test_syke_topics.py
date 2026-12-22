"""ADR-0032 part E: Syke's findings by topic, the planner's answer and the assembler's Ryhti-JSON."""

import json

import pytest

from kaavamaaraysavustaja.core import geometry, plan
from kaavamaaraysavustaja.exporters import ryhti_plan
from tests.unit.test_geometry import recorded
from tools.record_syke_geometry import broken_project

MAIN_USE = "quality/req-geom-codelist-additionalinfotype-mainuseclass-section-area"
LETTER = "quality/req-planregulationgroup-letteridentifier-not-null"
COVER = "quality/req-geom-spatialplan-area-reservation-cover"
LIFECYCLE = "lifecycle/req-approval-date-mandatory"
UNKNOWN = "quality/req-uusi-saanto"


@pytest.mark.parametrize(
    ("rule", "topic"),
    [
        (MAIN_USE, "kaavamaaraykset"),  # by the contents, not by the name
        ("quality__req_planregulationgroup_letteridentifier_not_null", "kaavamaaraykset"),
        (COVER, "geometria"),
        ("quality/req-geom-is-valid-detail", "geometria"),
        (LIFECYCLE, "kaavan_tiedot"),
        ("quality/req-codevalue-is-not-valid", ""),  # any part of the data model
        (UNKNOWN, ""),
    ],
)
def test_topic(kb, rule, topic):
    assert geometry.syke_topic(kb, rule) == topic


def result(kb, *rules, status=422):
    issues = [
        geometry.GeometryIssue(
            r, "virhe", "", None, None, None, f"viesti {r}", ryhti=[r], topic=geometry.syke_topic(kb, r)
        )
        for r in rules
    ]
    return plan.SykePlanResult(status, issues, "21", "test")


def test_planner_sees_the_regulations_and_a_count(kb):
    text = plan.syke_planner_html(result(kb, LETTER, COVER, LIFECYCLE))
    assert "havaintoja kaavamääräyksistä 1" in text and LETTER in text and COVER not in text
    assert "Muita havaintoja 2 (geometria, kaavan tiedot): kokoaja käsittelee ne." in text


def test_others_only_is_not_an_acceptance(kb):
    found = result(kb, COVER)
    text = plan.syke_planner_html(found)
    assert found.regulations_ok and not found.accepted
    assert "Kaavamääräyksistä ei havaintoja" in text and "hyväksyi" not in text
    assert "Muita havaintoja 1 (geometria): kokoaja käsittelee ne." in text


def test_unknown_rule_is_always_shown(kb):
    found = result(kb, UNKNOWN)
    assert not found.regulations_ok and UNKNOWN in plan.syke_planner_html(found)
    assert "Muut havainnot (1)" in plan.syke_plan_html(found)


def test_accepted_and_refused_without_findings(kb):
    assert result(kb, status=200).regulations_ok
    assert "hyväksyi" in plan.syke_planner_html(result(kb, status=200))
    refused = result(kb, status=400)
    assert not refused.regulations_ok and "ei hyväksynyt" in plan.syke_planner_html(refused)


def test_assembler_sees_all_by_topic(kb):
    text = plan.syke_plan_html(result(kb, LETTER, LIFECYCLE))
    assert "Kaavamääräykset (1)" in text and "Kaavan tiedot (1)" in text
    assert plan.TOPOLOGY_LATER in text  # GH-04
    local = geometry.GeometryIssue("R-32", "virhe", "", None, None, None, "aukko", topic="geometria")
    assert plan.TOPOLOGY_LATER not in plan.syke_plan_html(plan.SykePlanResult(422, [local], "21", "test"))


def test_recorded_answers_are_geometry(kb):
    _, project = broken_project("21", fixed=True)
    _, findings = recorded("rikottu_korjattu_21")
    issues = geometry.syke_issues(kb, project, ryhti_plan.plan_json(kb, project), findings)
    assert issues and {i.topic for i in issues} == {"geometria"}


def test_json_view(kb):
    _, project = broken_project("21")
    text, note = plan.json_view(kb, project)
    assert json.loads(text) == json.loads(json.dumps(ryhti_plan.plan_json(kb, project)))
    assert "EPSG:3067" in note
    whole = json.loads(text)["planRegulationGroups"]
    shown = [json.loads(plan.json_view(kb, project, u.id)[0] or "null") for u in project.units]
    assert sorted(g["groupNumber"] for g in shown if g) == [g["groupNumber"] for g in whole]
    for unit, group in zip(project.units, shown, strict=True):
        assert group is None or group["titleOfPlanRegulation"] == dict(unit.proposal.title)
