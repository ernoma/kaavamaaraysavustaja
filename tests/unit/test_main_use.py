"""The main use of an area reservation, the development zone of K5 and the text field (ADR-0032,
part A): the errors V-1–V-3 found in the trial of 0.16.1, repeated with the test plan."""

import copy
import dataclasses

import pytest

from kaavamaaraysavustaja.core import editor, main_use, plan, workflow
from kaavamaaraysavustaja.core.model import PlanFeature

HEADING = "OMALEIMAINEN KOHDE"
STUDY = "SELVITYSALUE"


@pytest.fixture(scope="module")
def source(root):
    settings = plan.load_settings(root / "tests/data/kaava_asetukset.yaml")
    settings.decisions = []
    data = plan.read_sources(settings)
    feature = next(
        f for f in data.features if f.feature_type == "aluevaraus" and "ASUMISEN ALUE" in (f.title or "")
    )
    feature.title, feature.letter_code = HEADING, None  # no code has this name
    return settings, data


def build(kb, source, **kwargs):
    settings, data = copy.deepcopy(source)
    return plan.build(kb, settings, data, **kwargs).project


def types_of(project, unit):
    return {f.feature_type for f in project.features if unit.id in f.unit_ids()}


def find(project, heading, feature_type):
    return next(u for u in project.units if u.heading == heading and types_of(project, u) == {feature_type})


def infos(unit):
    return {i.type.value for r in unit.proposal.regulations for i in r.additional_infos}


def open_kinds(unit):
    return [q.kind for q in unit.proposal.open_questions()]


def status(kb, project, unit):
    return workflow.unit_status(unit, plan.group_severities(kb, project).get(unit.id, ""))


# -- V-1: the type Aluevaraus -----------------------------------------------------------------


def test_the_form_has_the_type_of_the_layer(kb, source):
    project = build(kb, source)
    unit = find(project, HEADING, "aluevaraus")
    draft = editor.start(project, unit)
    assert draft.group_type == "aluevaraus"
    assert not editor.dirty(project, unit, draft)
    assert editor.view(kb, project, unit, draft).needs_main_use


def test_saving_without_a_main_use_leaves_the_group_open(kb, source):
    project = build(kb, source)
    unit = find(project, HEADING, "aluevaraus")
    draft = editor.start(project, unit)
    editor.set_title(draft, "Täydentyvä keskusta-alue")
    editor.save(kb, project, unit, draft)
    assert main_use.SUB_AREA not in infos(unit)
    assert open_kinds(unit) == [main_use.QUESTION]
    assert status(kb, project, unit) != "valmis"
    again = build(kb, source, versions=list(project.versions))
    unit = find(again, HEADING, "aluevaraus")
    assert unit.proposal.status == "muokattu" and open_kinds(unit) == [main_use.QUESTION]


def test_choosing_the_main_use_in_the_form_settles_the_group(kb, source):
    project = build(kb, source)
    unit = find(project, HEADING, "aluevaraus")
    draft = editor.start(project, unit)
    editor.add_regulation(kb, "yleiskaava", draft, "keskustatoimintojenAlue")
    assert not editor.view(kb, project, unit, draft).needs_main_use
    editor.save(kb, project, unit, draft)
    assert infos(unit) == {main_use.MAIN_USE} and open_kinds(unit) == []


def test_the_question_is_answered_on_the_card_of_an_edited_group(kb, source):
    project = build(kb, source)
    unit = find(project, HEADING, "aluevaraus")
    draft = editor.start(project, unit)
    editor.set_title(draft, "Oma otsikko")
    editor.save(kb, project, unit, draft)
    q = unit.proposal.open_questions()[0]
    view = workflow.question_view(kb, project, unit, q)
    assert view.editable and view.main_use_only
    assert [c.id for c in workflow.card_choices(unit, q, view)] == [workflow.OWN_CODE]
    decision = workflow.choice_decision(unit, q, workflow.OWN_CODE, code="keskustatoimintojenAlue")
    again = build(kb, source, versions=list(project.versions), decisions=[decision])
    unit = find(again, HEADING, "aluevaraus")
    assert unit.proposal.title["fin"] == "Oma otsikko"  # the user's version is kept
    assert unit.proposal.regulations[0].type.value == "keskustatoimintojenAlue"
    assert infos(unit) == {main_use.MAIN_USE} and open_kinds(unit) == []


def test_an_unedited_group_on_the_reservation_layer_is_not_ready(kb, source):
    """Selvitysalue is not in the Aluevaraus hierarchy: the group showed as ready."""
    project = build(kb, source)
    unit = find(project, STUDY, "aluevaraus")
    assert main_use.MAIN_USE not in infos(unit)
    assert open_kinds(unit) == [main_use.QUESTION] and status(kb, project, unit) == "kysymys"


def test_the_type_changes_the_additional_information(kb, source):
    project = build(kb, source)
    unit = next(
        u for u in project.units if types_of(project, u) == {"aluevaraus"} and main_use.MAIN_USE in infos(u)
    )
    draft = editor.start(project, unit)

    def found():
        return {i.type.value for r in draft.proposal.regulations for i in r.additional_infos}

    editor.set_group_type(kb, draft, "osa-alue")
    assert main_use.SUB_AREA in found() and main_use.MAIN_USE not in found()
    editor.set_group_type(kb, draft, "aluevaraus")
    assert main_use.MAIN_USE in found() and main_use.SUB_AREA not in found()
    editor.set_group_type(kb, draft, "viiva")
    assert not {main_use.MAIN_USE, main_use.SUB_AREA} & found()


def test_a_plan_level_finding_shows_in_the_status(kb, source):
    """A main use on the sub-area layer (R-26) is found only in the check of the whole plan."""
    project = build(kb, source)
    unit, _ = k5_units(project, "osa-alue")[0]
    main = next(u for u in project.units if u.heading == "VESIALUE")
    unit.proposal = copy.deepcopy(main.proposal)
    assert workflow.unit_status(unit) == "valmis"  # the group's own check finds nothing
    assert plan.group_severities(kb, project)[unit.id] == "varoitus"
    assert status(kb, project, unit) == "varoitus"


# -- V-2: the options of K5 ---------------------------------------------------------------------


def k5_units(project, feature_type):
    return [
        (u, q)
        for u in project.units
        if types_of(project, u) == {feature_type}
        for q in u.proposal.questions
        if q.kind == "K5"
    ]


def test_the_development_zone_is_offered_to_sub_areas_only(kb, source):
    project = build(kb, source)
    for feature_type in ("aluevaraus", "viiva", "piste"):
        for _unit, q in k5_units(project, feature_type):
            assert "kehittamisvyohyke" not in {o.id for o in q.options}
    found = k5_units(project, "osa-alue")
    assert found and all("kehittamisvyohyke" in {o.id for o in q.options} for _, q in found)


@pytest.mark.parametrize("target", [None, "asumisenAlue"])
def test_the_development_zone_makes_the_structure(kb, source, target):
    project = build(kb, source)
    unit, q = k5_units(project, "osa-alue")[0]
    decision = workflow.choice_decision(unit, q, "kehittamisvyohyke", code=target)
    again = build(kb, source, decisions=[decision])
    unit = again.unit(unit.id)
    regulation = unit.proposal.regulations[0]
    assert regulation.type.value == "kehittamisvyohyke"
    found = {i.type.value: i.value for i in regulation.additional_infos}
    assert set(found) == {main_use.SUB_AREA} | ({"kayttotarkoituskohdistus"} if target else set())
    if target:
        assert found["kayttotarkoituskohdistus"].code.value == target
    k5 = next(q for q in unit.proposal.questions if q.kind == "K5")
    assert not k5.is_open and not unit.proposal.results("virhe")
    view = workflow.question_view(kb, again, unit, k5, decisions=[decision])
    checked = [c.id for c in workflow.card_choices(unit, k5, view, [decision]) if c.checked]
    assert checked == ["kehittamisvyohyke"] and view.chosen_targets == ((target,) if target else ())


def test_the_first_option_tells_what_results(kb, source):
    project = build(kb, source)
    for unit, q in k5_units(project, "osa-alue") + k5_units(project, "piste"):
        label = next(o.description for o in q.options if o.id == "lahin_koodi")
        codes = [r for r in unit.proposal.regulations if r.text_span is None]
        assert label == "Vain sanallinen määräys" if not codes else label.endswith(": lähin koodi")


# -- V-3: the text field -------------------------------------------------------------------------


def test_a_description_is_never_the_text_field():
    columns = ["id", "paikan_nimi_julkinen", "kuvaus_teksti", "maarays_otsikko", "maarays_teksti"]
    found = plan.guess_fields(columns)
    assert (found["title"], found["text"]) == ("maarays_otsikko", "maarays_teksti")
    assert "text" not in plan.guess_fields(["otsikko", "kuvaus_teksti"])


def test_a_project_with_a_description_as_its_text_is_told(source):
    settings, _ = copy.deepcopy(source)
    themes = plan.themes_of(settings.source)
    assert plan.description_as_text(themes) == []
    themes[0].layers[0] = dataclasses.replace(themes[0].layers[0], text_field="kuvaus_teksti")
    (note,) = plan.description_as_text(themes)
    assert "kuvaus_teksti" in note and "ei ole oikeudellisesti sitova" in note


def test_layer_type_needs_objects(kb, source):
    project = build(kb, source)
    assert all(isinstance(f, PlanFeature) for f in project.features)
    general = next(u for u in project.units if u.kind == "yleismaarays")
    assert editor.layer_type(project, general) == ""
