"""T-28 feedback H2: one *Tallenna ratkaisu* button, the own code as the card's last choice and the
re-run after saving (decision 12.12.2026). The dock's logic without QGIS and without network."""

import dataclasses

import pytest

from kaavamaaraysavustaja.core import plan, workflow
from kaavamaaraysavustaja.core.model import ConversionProject

NO_CODE = workflow.ConversionRequest(
    heading="TYÖPAIKKOJEN JA ELINKEINOJEN ALUE, JOLLA \nYMPÄRISTÖ ASETTAA TOIMINNAN LAADULLE \nERITYISIÄ VAATIMUKSIA",
    text="Alue varataan toimisto- ja työpaikkatiloille, ympäris-\ntöön soveltuville teollisuus- ja varastotiloille. "
    "Alueelle ei tule sijoittaa sellaisia toimintoja, jotka häiriintyvät raskaasta liikenteestä, melusta ja tärinästä.",
    mode="vooka",
)
HEADING = (
    "TYÖPAIKKOJEN JA ELINKEINOJEN ALUE, JOLLA YMPÄRISTÖ ASETTAA TOIMINNAN LAADULLE ERITYISIÄ VAATIMUKSIA"
)
DRAFT = workflow.ConversionRequest(
    text="Alueelle saa rakentaa enintään 6 000 k-m² pientaloja.\n\nPihoille suositellaan hulevesien viivyttämistä.",
    heading="Pientalovaltainen asuntoalue",
    mode="laadinta",
)


def question(unit, kind):
    return next(q for q in unit.proposal.questions if q.kind == kind)


@pytest.fixture
def no_code(kb):
    request = dataclasses.replace(NO_CODE)
    project = workflow.rule_based(kb, request)
    return request, project, project.units[0]


# -- the card: one list of choices, the own code last ------------------------------------------


def test_own_code_is_the_last_choice_of_k5(kb, no_code):
    _, project, unit = no_code
    k5 = question(unit, "K5")
    view = workflow.question_view(kb, project, unit, k5)
    choices = workflow.card_choices(unit, k5, view)
    assert [c.id for c in choices] == [o.id for o in k5.options] + [workflow.OWN_CODE]
    assert choices[-1].label == "Valitsen kaavamääräyslajin itse" and not choices[-1].checked
    assert [c.id for c in choices if c.checked] == [k5.recommendation]  # the recommendation is ready


def test_other_questions_have_no_own_code_choice(kb):
    project = workflow.rule_based(kb, dataclasses.replace(DRAFT))
    unit = project.units[0]
    k13 = question(unit, "K13")
    view = workflow.question_view(kb, project, unit, k13)
    choices = workflow.card_choices(unit, k13, view)
    assert workflow.OWN_CODE not in [c.id for c in choices]
    assert any("(suositus)" in c.label for c in choices)


def test_decision_from_an_option(kb, no_code):
    _, _, unit = no_code
    k5 = question(unit, "K5")
    decision = workflow.choice_decision(unit, k5, k5.options[0].id, scope="projekti", basis="perustelu")
    assert decision.option == k5.options[0].id and decision.kind == "K5"
    assert decision.scope == "projekti" and decision.basis == "perustelu" and decision.by == workflow.USER


def test_decision_from_an_own_code(kb, no_code):
    _, _, unit = no_code
    k5 = question(unit, "K5")
    decision = workflow.choice_decision(unit, k5, workflow.OWN_CODE, code="tyopaikkojenAlue")
    assert decision.option == "koodi:tyopaikkojenAlue"  # the decision log form is unchanged
    # The code is used only with the own code choice.
    assert (
        workflow.choice_decision(unit, k5, k5.options[0].id, code="tyopaikkojenAlue").option
        == k5.options[0].id
    )


@pytest.mark.parametrize(
    ("choice", "code", "message"),
    [
        (None, None, "Valitse vaihtoehto."),
        (workflow.OWN_CODE, None, "Valitse kaavamääräyslaji listasta."),
        ("eiOle", None, "Tuntematon vaihtoehto"),
    ],
)
def test_decision_needs_a_choice(kb, no_code, choice, code, message):
    _, _, unit = no_code
    with pytest.raises(workflow.InputError, match=message):
        workflow.choice_decision(unit, question(unit, "K5"), choice, code=code)


def test_saved_own_code_checks_the_own_code_choice(kb, no_code):
    request, project, unit = no_code
    k5 = question(unit, "K5")
    decisions = [workflow.choice_decision(unit, k5, workflow.OWN_CODE, code="tyopaikkojenAlue")]
    view = workflow.question_view(kb, project, unit, k5, decisions=decisions)
    checked = [c.id for c in workflow.card_choices(unit, k5, view, decisions) if c.checked]
    assert checked == [workflow.OWN_CODE] and view.chosen_code == "tyopaikkojenAlue"


# -- the re-run depends on the language model ---------------------------------------------------


@pytest.mark.parametrize(
    ("settings", "rerun"),
    [
        (workflow.RunSettings(), True),
        (workflow.RunSettings(provider="ei"), True),
        (workflow.RunSettings(provider="claude"), False),
        (workflow.RunSettings(provider="mistral"), False),
        (workflow.RunSettings(provider="claude", plan=True), True),  # the plan view is rule-based
        (workflow.RunSettings(plan=True), True),
    ],
)
def test_rerun_after_decision(settings, rerun):
    assert workflow.rerun_after_decision(settings) is rerun


def test_rule_based_status_after_the_rerun(kb, no_code):
    request, project, unit = no_code
    k5 = question(unit, "K5")
    decision = workflow.choice_decision(unit, k5, workflow.OWN_CODE, code="tyopaikkojenAlue")
    request.decisions = workflow.add_decision([], decision)
    again = workflow.rule_based(kb, request)
    status = workflow.saved_status(kb, unit, k5, decision, rerun=True, project=again)
    assert status == (
        f"Ratkaisu tallennettu: {HEADING} → Työpaikkojen alue. Muunnos ajettu, "
        f"avoimia kysymyksiä {workflow.open_question_count(again)}."
        if workflow.open_question_count(again)
        else f"Ratkaisu tallennettu: {HEADING} → Työpaikkojen alue. Muunnos ajettu, avoimia kysymyksiä ei enää ole."
    )
    assert not question(again.units[0], "K5").is_open


def test_paid_model_status_asks_for_the_rerun(kb, no_code):
    _, _, unit = no_code
    k5 = question(unit, "K5")
    decision = workflow.choice_decision(unit, k5, k5.options[0].id)
    status = workflow.saved_status(kb, unit, k5, decision, rerun=False)
    assert status == (
        f"Ratkaisu tallennettu: {HEADING} → {k5.options[0].description}. "
        "Paina Aja uudelleen ratkaisuin, kun olet valmis (kielimalli on maksullinen)."
    )


def test_status_tells_when_the_answer_did_not_resolve(kb, no_code):
    request, _, unit = no_code
    k5 = question(unit, "K5")
    decision = workflow.choice_decision(unit, k5, workflow.OWN_CODE, code="eiOleKoodi")
    request.decisions = [decision]
    again = workflow.rule_based(kb, request)
    status = workflow.saved_status(kb, unit, k5, decision, rerun=True, project=again)
    assert "eiOleKoodi" in status and "Ratkaisu ei ratkaissut kysymystä" in status


# -- the next open question -------------------------------------------------------------------


def test_next_open_question_after_a_rule_based_rerun(kb):
    request = dataclasses.replace(DRAFT)
    project = workflow.rule_based(kb, request)
    unit = project.units[0]
    open_qs = [q for q in unit.proposal.questions if q.is_open and q.options]
    assert open_qs
    first = open_qs[0]
    decision = workflow.choice_decision(unit, first, first.recommendation or first.options[0].id)
    request.decisions = [decision]
    again = workflow.rule_based(kb, request)
    target = workflow.next_open_question(again, request.decisions, decision)
    expected = [q for q in again.units[0].proposal.questions if q.is_open and q.options]
    assert target == ((again.units[0].id, expected[0].id) if expected else None)
    assert target is None or target[1] != first.id


def test_next_open_question_without_rerun_skips_saved_answers(kb):
    """Paid model: the project is not re-run, the saved question is skipped."""
    project = workflow.rule_based(kb, dataclasses.replace(DRAFT))
    unit = project.units[0]
    open_qs = [q for q in unit.proposal.questions if q.is_open and q.options]
    decisions = []
    for q in open_qs:
        decision = workflow.choice_decision(unit, q, q.options[0].id)
        decisions = workflow.add_decision(decisions, decision)
        following = workflow.next_open_question(project, decisions, decision)
        rest = [x for x in open_qs if workflow.find_decision(decisions, unit, x.kind) is None]
        assert following == ((unit.id, rest[0].id) if rest else None)


def test_next_open_question_moves_to_the_following_units(kb, root):
    """The plan view: K5 of the next group after the one answered, then from the beginning."""
    settings_file = plan.load_settings(root / "tests/data/kaava_asetukset.yaml")
    values = {**plan.default_plan_settings(kb), "srid": "3878", "kaavalaji": "vaiheyleiskaava"}
    settings = plan.PlanSettings(settings_file.source, values, letter_codes=dict(settings_file.letter_codes))
    data = plan.read_sources(settings_file)
    project = plan.build(kb, settings, data, decisions=[]).project
    asked = [
        u for u in project.units if u.proposal and any(q.is_open and q.options for q in u.proposal.questions)
    ]
    assert len(asked) >= 2
    unit = asked[0]
    q = next(q for q in unit.proposal.questions if q.is_open and q.options)
    decision = (
        workflow.choice_decision(unit, q, workflow.OWN_CODE, code="tyopaikkojenAlue")
        if q.kind == "K5"
        else (workflow.choice_decision(unit, q, q.options[0].id))
    )
    assert workflow.rerun_after_decision(workflow.RunSettings(provider="claude", plan=True))
    again = plan.build(kb, settings, data, decisions=[decision]).project
    target = workflow.next_open_question(again, [decision], decision)
    assert target is not None
    unit_id, qid = target
    chosen = again.unit(unit_id)
    assert next(x for x in chosen.proposal.questions if x.id == qid).is_open
    status = workflow.saved_status(kb, unit, q, decision, rerun=True, project=again)
    assert status.startswith("Ratkaisu tallennettu: ") and "Muunnos ajettu" in status


# -- an old project with "koodi:…" decisions ----------------------------------------------------


def test_old_project_with_code_decisions_loads(kb, no_code, tmp_path):
    request, project, unit = no_code
    k5 = question(unit, "K5")
    # As saved by 0.7.1 and earlier with *Tallenna koodi ratkaisuksi*.
    request.decisions = [workflow.decision_for(unit, k5, workflow.code_option("tyopaikkojenAlue"))]
    path = tmp_path / "vanha.kma.json"
    workflow.rule_based(kb, request).save(path)
    loaded = ConversionProject.load(path)
    assert [d.option for d in loaded.decisions] == ["koodi:tyopaikkojenAlue"]
    unit = loaded.units[0]
    k5 = question(unit, "K5")
    view = workflow.question_view(kb, loaded, unit, k5, decisions=loaded.decisions)
    checked = [c.id for c in workflow.card_choices(unit, k5, view, loaded.decisions) if c.checked]
    assert checked == [workflow.OWN_CODE] and view.chosen_code == "tyopaikkojenAlue"
    # Re-running with the loaded decisions gives the same structure.
    request.decisions = list(loaded.decisions)
    again = workflow.rule_based(kb, request)
    assert again.units[0].proposal.regulations[0].type.value == "tyopaikkojenAlue"
