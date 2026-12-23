"""The regulation type of a sub-area is the user's choice, and it can be targeted at several uses
(ADR-0036 part C)."""

import copy

import pytest

from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core import hybrid, plan, workflow

HEADING = "ALUE, JOLLE SAA SIJOITTAA SEUDULLISTA PALJON TILAA VAATIVAA KAUPPAA"
TRADE = "vahittaiskaupanSuuryksikko"
TARGETS = ("asumisenAlue", "keskustatoimintojenAlue")
TARGETING = "kayttotarkoituskohdistus"


@pytest.fixture(scope="module")
def settings(root):
    return plan.load_settings(root / "tests/data/kaava_asetukset.yaml")


@pytest.fixture(scope="module")
def data(settings):
    return plan.read_sources(settings)


@pytest.fixture
def build(kb, settings, data):
    def make(letter_code="km", decisions=(), feature_type="osa-alue"):
        changed = copy.deepcopy(data)
        feature = next(f for f in changed.features if f.feature_type == feature_type)
        feature.title, feature.text, feature.letter_code = (
            HEADING,
            "Alueelle saa sijoittaa kauppaa.",
            letter_code,
        )
        project = plan.build(kb, copy.deepcopy(settings), changed, decisions=list(decisions)).project
        return project, next(u for u in project.units if u.heading == HEADING)

    return make


def card(kb, project, unit, kind, decisions=()):
    q = next(q for q in unit.proposal.questions if q.kind == kind)
    view = workflow.question_view(kb, project, unit, q, decisions=decisions)
    return q, view, workflow.card_choices(unit, q, view, decisions)


def structure(unit):
    regulation = unit.proposal.regulations[0]
    infos = [i.type.value for i in regulation.additional_infos]
    targets = [i.value.code.value for i in regulation.additional_infos if i.type.value == TARGETING]
    return regulation.type.value, infos.count("osaAlue"), targets


def test_the_corresponding_code_as_a_sub_area_is_recommended(kb, build):
    project, unit = build()
    q, view, choices = card(kb, project, unit, "K1")
    assert q.is_open and q.question.startswith("Valitse osa-alueen kaavamääräyslaji")
    assert [c.id for c in choices] == ["laji_osa_alueena", "osa_alue", workflow.OWN_CODE]
    assert choices[0].checked and "(suositus)" in choices[0].label and "Vähittäiskaupan" in choices[0].label
    assert structure(unit) == (TRADE, 1, [])
    assert view.code_choice


def test_the_question_stays_where_the_type_is_not_a_sub_area(kb, build):
    _project, unit = build(feature_type="aluevaraus")
    q = next(q for q in unit.proposal.questions if q.kind == "K1")
    assert [o.id for o in q.options] == ["osa_alue", "aluevaraus"]


@pytest.mark.parametrize("targets", [(), TARGETS[:1], TARGETS])
@pytest.mark.parametrize(("letter_code", "kind"), [("km", "K1"), (None, "K5")])
def test_own_code_with_targets(kb, build, letter_code, kind, targets):
    project, unit = build(letter_code)
    q, view, _ = card(kb, project, unit, kind)
    assert workflow.OWN_CODE in view.target_choices
    decision = workflow.choice_decision(unit, q, workflow.OWN_CODE, code="tyopaikkojenAlue", targets=targets)
    again, unit = build(letter_code, [decision])
    assert structure(unit) == ("tyopaikkojenAlue", 1, list(targets))
    q, view, choices = card(kb, again, unit, kind, [decision])
    assert not q.is_open and not unit.proposal.results("virhe")
    assert [c.id for c in choices if c.checked] == [workflow.OWN_CODE]
    assert view.chosen_code == "tyopaikkojenAlue" and view.chosen_targets == targets


@pytest.mark.parametrize("targets", [(), TARGETS])
def test_a_zone_with_other_targets(kb, build, targets):
    _project, unit = build()
    q = next(q for q in unit.proposal.questions if q.kind == "K1")
    decision = workflow.choice_decision(unit, q, "osa_alue", targets=targets, default_targets=(TRADE,))
    again, unit = build("km", [decision])
    assert structure(unit) == ("kehittamisvyohyke", 1, list(targets))
    q, view, choices = card(kb, again, unit, "K1", [decision])
    assert not q.is_open and [c.id for c in choices if c.checked] == ["osa_alue"]
    assert view.chosen_targets == targets


def test_the_zone_is_targeted_at_the_corresponding_use_by_default(kb, build):
    project, unit = build()
    q, view, _ = card(kb, project, unit, "K1")
    assert view.default_targets == (TRADE,)
    decision = workflow.choice_decision(unit, q, "osa_alue", targets=(TRADE,), default_targets=(TRADE,))
    assert decision.option == "osa_alue"  # the same answer as before, also for similar groups
    _, unit = build("km", [decision])
    assert structure(unit) == ("kehittamisvyohyke", 1, [TRADE])


def test_an_older_answer_still_works(kb, build):
    """*Aluevaraus* on a sub-area layer became the same code with the sub-area information."""
    _project, unit = build()
    q = next(q for q in unit.proposal.questions if q.kind == "K1")
    decision = decision_log.Decision(
        q.id, unit.id, "aluevaraus", kind="K1", heading=HEADING, letter_code="km"
    )
    again, unit = build("km", [decision])
    assert structure(unit) == (TRADE, 1, [])
    q, _view, choices = card(kb, again, unit, "K1", [decision])
    assert not q.is_open and [c.id for c in choices if c.checked] == ["laji_osa_alueena"]


def test_targets_are_offered_only_to_sub_areas(kb, build):
    project, unit = build(None, feature_type="piste")
    _q, view, _ = card(kb, project, unit, "K5")
    assert workflow.OWN_CODE not in view.target_choices


def test_a_text_conversion_keeps_its_structure_and_gets_the_own_code(kb):
    """The language model gets the structure and the options, so they do not change (rajaus)."""
    text = "c-1 TÄYDENTYVÄ KESKUSTA\nAluetta kehitetään.\n"
    request = workflow.ConversionRequest(text=text, legend=True)
    project = workflow.rule_based(kb, request)
    unit = project.units[0]
    q, _view, choices = card(kb, project, unit, "K1")
    assert [(o.id) for o in q.options] == ["osa_alue", "aluevaraus"]
    assert structure(unit) == ("kehittamisvyohyke", 1, ["keskustatoimintojenAlue"])
    assert [c.id for c in choices] == ["osa_alue", "aluevaraus", workflow.OWN_CODE]
    decision = workflow.choice_decision(unit, q, workflow.OWN_CODE, code="palvelujenAlue", targets=TARGETS)
    request.decisions = [decision]
    unit = workflow.rule_based(kb, request).units[0]
    assert structure(unit) == ("palvelujenAlue", 1, list(TARGETS))
    assert not next(q for q in unit.proposal.questions if q.kind == "K1").is_open
    assert hybrid.user_code(unit)  # the user's choice is not sent to the model


def test_the_answer_forms():
    option = workflow.code_option("tyopaikkojenAlue", TARGETS)
    assert option == "koodi:tyopaikkojenAlue|kohdistus:asumisenAlue,keskustatoimintojenAlue"
    assert decision_log.chosen_code(option) == "tyopaikkojenAlue"
    assert decision_log.targets_of(option) == TARGETS
    assert decision_log.targets_of("kehittamisvyohyke:asumisenAlue") == ("asumisenAlue",)
    assert decision_log.targets_of("kehittamisvyohyke") == decision_log.targets_of("koodi:x") == ()
    assert decision_log.is_zone("kehittamisvyohyke:a,b") and not decision_log.is_zone("lahin_koodi")


def test_the_saved_answer_tells_the_targets(kb, build):
    project, unit = build()
    q = next(q for q in unit.proposal.questions if q.kind == "K1")
    decision = workflow.choice_decision(unit, q, workflow.OWN_CODE, code="tyopaikkojenAlue", targets=TARGETS)
    text = workflow.decision_text(kb, unit, q, decision)
    assert "Työpaikkojen alue" in text and "Asumisen alue" in text and "Keskustatoimintojen alue" in text
    assert "|" not in text and "koodi:" not in text


def test_the_ticked_uses_follow_the_choice(kb, build):
    """The use of the corresponding zone is no suggestion for an own code."""
    project, unit = build()
    q, view, _ = card(kb, project, unit, "K1")
    assert workflow.first_targets(view, "osa_alue") == (TRADE,)
    assert workflow.first_targets(view, workflow.OWN_CODE) == ()
    decision = workflow.choice_decision(unit, q, workflow.OWN_CODE, code="tyopaikkojenAlue", targets=TARGETS)
    again, unit = build("km", [decision])
    _q, view, _ = card(kb, again, unit, "K1", [decision])
    assert workflow.first_targets(view, workflow.OWN_CODE) == TARGETS
    assert workflow.first_targets(view, "osa_alue") == (TRADE,)
