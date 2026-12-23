"""The question of a missing verbal regulation type and the links of the errors (ADR-0035 part B),
and what the card says of a group with only a verbal regulation (part C)."""

import pytest

from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core import editor, versions, workflow
from kaavamaaraysavustaja.core.convert import convert_units
from kaavamaaraysavustaja.core.ingest import single_unit
from kaavamaaraysavustaja.core.policy import PolicyLibrary
from kaavamaaraysavustaja.exporters.report import plain_structure

TEXT = "Zzz qqq."


def convert(kb, units, decisions=(), saved=(), overrides=None):
    choices = PolicyLibrary.load(kb.directory / kb.manifest["linjaukset"]).resolve(overrides or {})
    return convert_units(
        kb, units, choices, mode="vooka", name="testi", decisions=list(decisions), versions=list(saved)
    )


def marking(heading="Merkitty reitti", text=TEXT, n=1, geometry="viiva", **kwargs):
    return single_unit(heading, text, unit_id=f"u{n:03d}", geometry=geometry, **kwargs)


def asked(unit):
    return [q for q in unit.proposal.questions if decision_log.is_verbal_question(q.kind)]


def answer(unit, codes, kind="K18", scope="merkinta"):
    question = next(q for q in unit.proposal.questions if q.kind == kind)
    return workflow.choice_decision(unit, question, None, verbal_types=codes, scope=scope)


def types(unit):
    return [[v.value for v in r.verbal_types] for r in unit.proposal.regulations]


def test_missing_type_is_an_open_question_and_the_answer_removes_the_error(kb):
    project = convert(kb, [marking()])
    unit = project.units[0]
    (q,) = asked(unit)
    assert q.is_open and q.id == "u001-K18"
    assert "R-03" in [r.rule_id for r in unit.proposal.results("virhe")]
    view = workflow.question_view(kb, project, unit, q)
    assert view.verbal_choice and view.editable and TEXT in view.basis
    assert view.title.startswith("Valitse sanallisen määräyksen laji")

    decision = answer(unit, ["liikenne", "virkistys"])
    again = convert(kb, [marking()], [decision])
    unit = again.units[0]
    assert types(unit) == [["liikenne", "virkistys"]]
    assert not unit.proposal.results("virhe")
    (q,) = asked(unit)
    assert not q.is_open and q.resolved_by == "kayttaja"
    view = workflow.question_view(kb, again, unit, q, decisions=[decision])
    assert view.chosen_verbal == ("liikenne", "virkistys") and "Liikenne, Virkistys" in view.answer
    assert "Liikenne, Virkistys" in workflow.decision_text(kb, unit, q, decision)
    assert not again.provenance[0].details["ratkaisujen_varoitukset"]


def test_a_found_type_is_not_asked(kb):
    unit = convert(kb, [marking(text="Alueella sallitaan täydennysrakentaminen.")]).units[0]
    assert types(unit)[0] and asked(unit) == []


def test_choice_needs_a_type(kb):
    unit = convert(kb, [marking()]).units[0]
    with pytest.raises(workflow.InputError, match="vähintään yksi"):
        answer(unit, [])


def test_similar_groups_get_the_answer_only_when_they_lack_a_type(kb):
    def units():
        return [
            marking(),
            marking(text="Www yyy.", n=2, letter_code="x"),
            marking(text="Alueella sallitaan täydennysrakentaminen.", n=3, letter_code="z"),
        ]

    first = convert(kb, units())
    found = types(first.units[2])
    decision = answer(first.units[0], ["liikenne"], scope="projekti")
    q = asked(first.units[0])[0]
    assert [u.id for u in workflow.decision_units(kb, first, first.units[0], q, [])] == ["u001", "u002"]
    again = convert(kb, units(), [decision])
    assert types(again.units[0]) == types(again.units[1]) == [["liikenne"]]
    assert asked(again.units[1])[0].resolved_by == "kayttaja, projekti (u001)"
    assert types(again.units[2]) == found and asked(again.units[2]) == []


def test_each_regulation_has_its_own_question(kb):
    def units():
        return [marking(text="Zzz qqq.\n\nWww yyy.")]

    split = {"L-03": "kappaleittain"}
    unit = convert(kb, units(), overrides=split).units[0]
    assert [q.kind for q in asked(unit)] == ["K18", "K18.2"]
    again = convert(kb, units(), [answer(unit, ["melu"], kind="K18.2")], overrides=split).units[0]
    assert types(again) == [[], ["melu"]]
    assert [q.is_open for q in asked(again)] == [True, False]


def test_settings_file_keeps_the_answer(kb):
    unit = convert(kb, [marking()]).units[0]
    item = decision_log.decision_item(answer(unit, ["liikenne"]))
    (read,) = decision_log.parse_decisions([item])
    assert types(convert(kb, [marking()], [read]).units[0]) == [["liikenne"]]


def test_unknown_type_leaves_the_question_open(kb):
    unit = convert(kb, [marking()]).units[0]
    decision = answer(unit, ["liikenne"])
    decision.option = "lajit:poistettuLaji"
    again = convert(kb, [marking()], [decision]).units[0]
    assert types(again) == [[]] and asked(again)[0].is_open


def test_language_model_request_does_not_change(kb):
    """The question is the card's only: the request is the same as without it."""
    from kaavamaaraysavustaja.core.hybrid import RequestBuilder, needs_model
    from kaavamaaraysavustaja.core.llm.prompts import PromptSet

    project = convert(kb, [marking()])
    unit = project.units[0]
    builder = RequestBuilder(kb, project, PromptSet.load(kb))
    with_question, sent = builder.task(unit), needs_model(unit)
    assert "K18" not in with_question and "sanallisen määräyksen laji –" not in with_question
    unit.proposal.questions = [q for q in unit.proposal.questions if q.kind != "K18"]
    assert builder.task(unit) == with_question and needs_model(unit) == sent


def test_users_version_is_corrected_on_muokkaa(kb):
    project = convert(kb, [marking()])
    unit = project.units[0]
    draft = editor.start(project, unit)
    editor.set_title(draft, "Oma otsikko")
    editor.save(kb, project, unit, draft)
    assert asked(unit) == [] and unit.proposal.results("virhe")
    result = next(r for r in unit.proposal.results("virhe") if r.rule_id == "R-03")
    assert workflow.fix_target(kb, unit, result) == workflow.FixTarget("maarays", index=0)
    again = convert(kb, [marking()], saved=project.versions).units[0]
    assert again.proposal.status == "muokattu" and asked(again) == []
    assert versions.group_type_of(again.proposal) == "viiva"


def test_error_links_open_the_right_place(kb):
    project = convert(kb, [marking()])
    unit = project.units[0]
    error = next(r for r in unit.proposal.results("virhe") if r.rule_id == "R-03")
    target = workflow.fix_target(kb, unit, error)
    assert target == workflow.FixTarget("kysymys", question="K18")
    html = workflow.detail_html(kb, unit)
    assert f'<a href="{target.link()}">Korjaa →</a>' in html
    assert workflow.FixTarget.parse(target.link()) == target
    assert workflow.FixTarget.parse("kma:korjaa/maarays/2") == workflow.FixTarget("maarays", index=2)
    assert workflow.FixTarget.parse("https://example.invalid/") is None

    def of(rule_id, target=""):
        return workflow.fix_target(kb, unit, workflow.RuleResult(rule_id, "virhe", "x", target))

    assert of("R-11") == workflow.FixTarget("tunnus")
    assert of("R-08") == workflow.FixTarget("tyyppi")
    assert of("R-04", "määräys 1") == workflow.FixTarget("maarays", index=0)
    assert of("R-19", "sanallinen määräys 1") == workflow.FixTarget("maarays", index=0)
    assert of("R-09") == workflow.FixTarget("ryhma")


def test_general_group_has_only_the_question_link(kb):
    unit = convert(kb, [marking(None, kind="yleismaarays", geometry=None)]).units[0]
    assert unit.proposal.kind == "yleismaarays"
    error = next(r for r in unit.proposal.results("virhe") if r.rule_id == "R-03")
    assert workflow.fix_target(kb, unit, error).kind == "kysymys"
    other = workflow.RuleResult("R-10", "virhe", "x", "määräys 1")
    assert workflow.fix_target(kb, unit, other) is None  # Muokkaa does not edit general groups


# -- part C --------------------------------------------------------------------------------


def verbal_only_label(kb, geometry, decisions=()):
    project = convert(kb, [marking("Merkittävä kokonaisuus", geometry=geometry)], decisions)
    unit = project.units[0]
    q = next(q for q in unit.proposal.questions if q.kind == "K5")
    view = workflow.question_view(kb, project, unit, q)
    return next(c.label for c in workflow.card_choices(unit, q, view) if c.id == "lahin_koodi")


@pytest.mark.parametrize(
    ("geometry", "text"),
    [
        ("viiva", "Ryhti hyväksyy: viivalla ja pisteellä ei tarvita pääkäyttötarkoitusta."),
        ("piste", "Ryhti hyväksyy: viivalla ja pisteellä ei tarvita pääkäyttötarkoitusta."),
        (None, "Viivalle ja pisteelle riittää. Alueelle tarvitaan"),
    ],
)
def test_card_tells_what_ryhti_accepts(kb, geometry, text):
    label = verbal_only_label(kb, geometry)
    assert text in label and "jos koodiston haku ei löydä sopivaa" in label


def typed(kb, answered):
    """The object type answered in a text conversion (K8)."""
    unit = convert(kb, [marking("Merkittävä kokonaisuus", geometry=None)]).units[0]
    q = next(q for q in unit.proposal.questions if q.kind == "K8")
    return workflow.choice_decision(unit, q, answered)


def test_card_of_a_sub_area(kb):
    label = verbal_only_label(kb, None, [typed(kb, "osa-alue")])
    assert "Ryhti hyväksyy: määräyksellä on lisätieto osa-alue." in label


def test_card_of_an_area_reservation_tells_why_a_code_is_needed(kb):
    decision = typed(kb, "aluevaraus")
    project = convert(kb, [marking("Merkittävä kokonaisuus", geometry=None)], [decision])
    unit = project.units[0]
    q = next(q for q in unit.proposal.questions if q.kind == "K5" and q.is_open)
    view = workflow.question_view(kb, project, unit, q)
    assert "sanallinen määräys voi olla pääkäyttötarkoitus" in view.basis
    assert "viedään osa-alueena" not in view.basis  # this group has no sub-area information


def test_structure_shows_the_information_of_a_verbal_regulation(kb):
    project = convert(kb, [marking("Merkittävä kokonaisuus", geometry=None)], [typed(kb, "osa-alue")])
    (line,) = plain_structure(kb, project.units[0].proposal)
    assert line.startswith("Sanallinen määräys (Osa-alue): ")
