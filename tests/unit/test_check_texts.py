"""The rule results of a plan as the planner reads them (ADR-0036 part B): one row for a group, no
internal ids (``u007``), and a card that never offers a choice that leaves the group empty."""

import copy
import re

import pytest

from kaavamaaraysavustaja.core import panels, plan, workflow

INTERNAL = re.compile(r"\bu\d{3}\b")
TITLE = "JÄTEASEMA"


@pytest.fixture(scope="module")
def settings(root):
    return plan.load_settings(root / "tests/data/kaava_asetukset.yaml")


@pytest.fixture(scope="module")
def data(settings):
    return plan.read_sources(settings)


def build(kb, settings, data, change=None, decisions=()):
    data = copy.deepcopy(data)
    if change is not None:
        change([f for f in data.features if f.feature_type == "piste"])
    return plan.build(kb, copy.deepcopy(settings), data, decisions=list(decisions)).project


def two_empty(points):
    for point in points[:2]:
        point.title, point.text, point.letter_code = TITLE, "", None


@pytest.fixture(scope="module")
def empty(kb, settings, data):
    return build(kb, settings, data, two_empty)


def unit_of(project, title=TITLE):
    return next(u for u in project.units if u.heading == title)


def errors(kb, project, rule="R-23"):
    return [x for x in plan.check_lines(kb, project) if x.rule_id == rule]


def test_an_empty_group_is_told_once(kb, empty):
    lines = errors(kb, empty)
    assert len(lines) == 1
    line = lines[0]
    assert line.label == TITLE and "2 pistettä" in line.message
    assert "tyhjä" in line.message and "hylätty" not in line.message
    assert plan.check_counts(plan.check_lines(kb, empty))["virhe"] == 1
    assert len(plan.line_sources(empty, line).features) == 2  # the assembler's feedback finds both
    assert "kaava_pistekohteet/1" in plan.line_tip(empty, line)


def test_a_rejected_group_tells_its_own_reason(kb, settings, data):
    project = build(kb, settings, data)
    unit = next(u for u in project.units if any(f.unit_id == u.id for f in project.features))
    unit.proposal.status = "hylatty"
    line = errors(kb, project)[0]
    assert "hylätty" in line.message and "tyhjä" not in line.message


def test_objects_without_a_title_are_one_row(kb, settings, data):
    project = build(kb, settings, data)
    for feature in project.features[:3]:
        feature.unit_id = None
    lines = [x for x in errors(kb, project) if "otsikko" in x.message]
    assert len(lines) == 1 and "3 kohdetta" in lines[0].label
    assert len(plan.line_sources(project, lines[0]).features) == 3


def test_geometry_errors_stay_by_object(kb, settings, data):
    project = build(kb, settings, data)
    for feature in project.features[:2]:
        feature.geometry = None
    assert len(errors(kb, project, "R-25")) == 2


def test_no_internal_ids_for_the_user(kb, settings, data, empty):
    assert not INTERNAL.search(re.sub(r"<[^>]*>", "", plan.checks_html(plan.check_lines(kb, empty))))
    open_project = build(kb, settings, data)
    for project in (empty, open_project):
        for line in plan.check_lines(kb, project):
            assert not INTERNAL.search(line.label + line.message), line
        for note in project.provenance[0].details.get("kaavan_huomautukset", []):
            assert not INTERNAL.search(note), note
        for unit in project.units:
            for q in unit.proposal.questions:
                assert not INTERNAL.search(q.question + "".join(o.description for o in q.options)), q


def test_groups_of_the_same_title_are_told_apart(kb, settings, data):
    def change(points):
        two_empty(points)

    data = copy.deepcopy(data)
    line = next(f for f in data.features if f.feature_type == "viiva")
    line.title, line.text, line.letter_code = TITLE, "", None
    project = build(kb, settings, data, change)
    assert {x.label for x in errors(kb, project)} == {f"{TITLE} (piste)", f"{TITLE} (viiva)"}


def test_the_link_opens_the_group(kb, empty):
    unit = unit_of(empty)
    line = errors(kb, empty)[0]
    assert plan.line_unit_id(line) == unit.id
    html = plan.checks_html([line], project=empty, kb=kb)
    link = re.search(r'href="([^"]+)"', html)[1]
    assert workflow.GroupLink.parse(link) == workflow.GroupLink(unit.id, workflow.FixTarget("kysymys", "K5"))
    assert "Korjaa →" in html
    assert workflow.GroupLink.parse("kma:geometria") is None


def test_the_feedback_of_the_assembler_has_the_title(kb, empty):
    unit = unit_of(empty)
    assert panels._group_label(empty, unit.id) and not INTERNAL.search(panels._group_label(empty, unit.id))


# -- the card of a group without a text ------------------------------------------------------


def k5(kb, project, decisions=()):
    unit = unit_of(project)
    q = next(q for q in unit.proposal.questions if q.kind == "K5")
    view = workflow.question_view(kb, project, unit, q, decisions=decisions)
    return unit, q, workflow.card_choices(unit, q, view, decisions)


def test_only_verbal_is_not_offered_without_a_text(kb, empty):
    _unit, _q, choices = k5(kb, empty)
    assert [(c.id, c.checked) for c in choices] == [(workflow.OWN_CODE, True)]


def test_an_older_answer_does_not_leave_the_card_without_a_choice(kb, settings, data, empty):
    unit, q, _ = k5(kb, empty)
    answer = workflow.decision_for(unit, q, "lahin_koodi")
    again = build(kb, settings, data, two_empty, [answer])
    _, _, choices = k5(kb, again, [answer])
    assert [(c.id, c.checked) for c in choices] == [(workflow.OWN_CODE, True)]


def test_only_verbal_is_offered_with_a_text(kb, settings, data):
    def change(points):
        points[0].title, points[0].text, points[0].letter_code = TITLE, "Alueella on jäteasema.", None

    _unit, _q, choices = k5(kb, build(kb, settings, data, change))
    assert [c.id for c in choices] == ["lahin_koodi", workflow.OWN_CODE] and choices[0].checked


def test_a_code_repairs_the_empty_group(kb, settings, data, empty):
    unit, q, _ = k5(kb, empty)
    answer = workflow.choice_decision(unit, q, workflow.OWN_CODE, code="yhdyskuntateknisenHuollonAlue")
    assert errors(kb, build(kb, settings, data, two_empty, [answer])) == []
