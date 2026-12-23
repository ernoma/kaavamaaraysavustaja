"""The type of the plan object is asked, not assumed (ADR-0034, trial notes of 0.20.2)."""

import pytest

from kaavamaaraysavustaja.core import decisions as log
from kaavamaaraysavustaja.core import editor, workflow
from kaavamaaraysavustaja.core.convert import convert_units
from kaavamaaraysavustaja.core.evaluation import structure_of
from kaavamaaraysavustaja.core.ingest import parse, single_unit

HEADING = "KAUPUNKIRAKENTEEN KANNALTA MERKITTÄVÄ LIIKENTEEN KOKOOJAKATU JA JOUKKOLIIKENTEEN LAATUKÄYTÄVÄ"
TEXT = "Katua kehitetään joukkoliikenteen laatukäytävänä."
EXPECTED = {
    "aluevaraus": ("alue", "liikennealue(paakayttotarkoitus)"),
    "osa-alue": ("alue", "liikennealue(osaAlue)"),
    "viiva": ("viiva", "liikennealue()"),
    "piste": ("piste", "liikennealue()"),
}


def run(kb, decisions=(), heading=HEADING):
    request = workflow.ConversionRequest(text=TEXT, heading=heading, decisions=list(decisions))
    project = workflow.rule_based(kb, request)
    return project, project.units[0]


def question(unit, kind):
    return next((q for q in unit.proposal.questions if q.kind == kind), None)


def code(unit, value="liikennealue"):
    return workflow.choice_decision(
        unit, question(unit, "K5"), workflow.OWN_CODE, code=value, scope="projekti"
    )


def object_type(unit, value):
    return workflow.choice_decision(unit, question(unit, "K8"), value, scope="projekti")


def warnings(project):
    return project.provenance[0].details.get("ratkaisujen_varoitukset")


def test_chosen_code_does_not_make_an_area_reservation(kb):
    _project, unit = run(kb)
    project, unit = run(kb, [code(unit)])
    assert structure_of(unit.proposal)[0] == "liikennealue()"
    assert unit.proposal.geometry_types == []
    assert question(unit, "K8").is_open and not question(unit, "K5").is_open
    assert editor.start(project, unit).group_type == ""


@pytest.mark.parametrize("chosen", EXPECTED)
@pytest.mark.parametrize("type_first", [True, False])
def test_the_answer_gives_the_type_in_either_order(kb, chosen, type_first):
    _project, unit = run(kb)
    first = object_type(unit, chosen) if type_first else code(unit)
    _project, unit = run(kb, [first])
    second = workflow.choice_decision(
        unit,
        question(unit, "K5" if type_first else "K8"),
        workflow.OWN_CODE if type_first else chosen,
        code="liikennealue" if type_first else None,
        scope="projekti",
    )
    project, unit = run(kb, [first, second])
    geometry, structure = EXPECTED[chosen]
    assert unit.proposal.geometry_types == [geometry]
    assert structure_of(unit.proposal)[0] == structure
    assert editor.start(project, unit).group_type == chosen
    assert not [q for q in unit.proposal.questions if q.is_open]
    assert warnings(project) == []


def test_the_answer_stays_in_the_card_and_can_be_changed(kb):
    _project, unit = run(kb)
    decisions = [code(unit), object_type(unit, "viiva")]
    project, unit = run(kb, decisions)
    q = question(unit, "K8")
    assert q.answer == "viiva" and q.resolved_by == "kayttaja"
    view = workflow.question_view(kb, project, unit, q, decisions=decisions)
    assert view.title.startswith(workflow.TYPE_TITLE) and view.editable and view.answer == "Viiva"
    choices = workflow.card_choices(unit, q, view, decisions)
    assert [c.id for c in choices] == ["aluevaraus", "osa-alue", "viiva", "piste"]
    assert [c.id for c in choices if c.checked] == ["viiva"]


def test_older_answer_area_works_as_before(kb):
    _project, unit = run(kb)
    older = log.parse_decisions([{"kysymys": f"{unit.id}-K8", "valinta": "alue"}])
    decisions = [code(unit), *older]
    project, unit = run(kb, decisions)
    assert structure_of(unit.proposal)[0] == "liikennealue(paakayttotarkoitus)"
    q = question(unit, "K8")
    view = workflow.question_view(kb, project, unit, q, decisions=decisions)
    checked = [c.id for c in workflow.card_choices(unit, q, view, decisions) if c.checked]
    assert checked == ["aluevaraus"]


def test_area_reservation_with_another_code_asks_the_main_use(kb):
    _project, unit = run(kb)
    project, unit = run(kb, [code(unit, "kokoojakatu"), object_type(unit, "aluevaraus")])
    assert question(unit, "K17").is_open
    assert editor.start(project, unit).group_type == "aluevaraus"


def test_the_type_is_asked_first(kb):
    project, unit = run(kb)
    assert workflow.ordered_questions(unit.proposal.questions)[0].kind == "K8"
    # The question for the language model is as before: its options and its place.
    assert [o.id for o in question(unit, "K8").options] == ["alue", "viiva", "piste"]
    assert [q.kind for q in unit.proposal.questions][:2] == ["K5", "K8"]
    other = object_type(unit, "viiva")
    assert workflow.next_open_question(project, [other], other) == (unit.id, f"{unit.id}-K5")
    other = code(unit)
    assert workflow.next_open_question(project, [other], other) == (unit.id, f"{unit.id}-K8")


def test_heading_that_names_an_area_is_still_an_area_reservation(kb):
    _project, unit = run(kb, heading="LIIKENNEALUE")
    assert structure_of(unit.proposal)[0] == "liikennealue(paakayttotarkoitus)"
    assert question(unit, "K8") is None


def test_a_layer_tells_the_type(kb, policies):
    _project, asked = run(kb)
    unit = single_unit(HEADING, TEXT, geometry="viiva")
    decisions = [code(asked), object_type(asked, "aluevaraus")]
    project = convert_units(
        kb, [unit], policies.resolve(), decisions=decisions, feature_types={unit.id: "viiva"}
    )
    proposal = project.units[0].proposal
    assert proposal.geometry_types == ["viiva"]
    assert structure_of(proposal)[0] == "liikennealue()"


def test_answer_for_all_similar_groups_only_where_it_is_asked(kb, policies):
    """The same text in three groups: the geometry of LIIKENNEALUE is known from its name."""
    text = f"{HEADING}\n{TEXT}\n\nLIIKENTEEN KEHITETTÄVÄ LAATUKÄYTÄVÄ\n{TEXT}\n\nLIIKENNEALUE\n{TEXT}\n"
    units = parse(text).units
    assert len(units) == 3
    project = convert_units(kb, units, policies.resolve())
    first = project.units[0]
    decisions = [code(first), object_type(first, "viiva")]
    project = convert_units(kb, parse(text).units, policies.resolve(), decisions=decisions)
    assert [u.proposal.geometry_types for u in project.units] == [["viiva"], ["viiva"], ["alue"]]
    assert structure_of(project.units[2].proposal)[0] == "liikennealue(paakayttotarkoitus)"


def test_a_version_saved_without_a_type_keeps_the_question(kb):
    _project, unit = run(kb)
    decisions = [code(unit)]
    project, unit = run(kb, decisions)
    draft = editor.start(project, unit)
    editor.set_title(draft, "Kokoojakatu")
    editor.save(kb, project, unit, draft)
    assert question(unit, "K8").is_open and unit.proposal.geometry_types == []
    request = workflow.ConversionRequest(
        text=TEXT, heading=HEADING, decisions=[*decisions, object_type(unit, "viiva")]
    )
    request.versions = list(project.versions)
    again = workflow.rule_based(kb, request)
    unit = again.units[0]
    assert unit.proposal.title["fin"] == "Kokoojakatu" and unit.proposal.geometry_types == ["viiva"]
    assert editor.start(again, unit).group_type == "viiva"
    assert not question(unit, "K8").is_open
