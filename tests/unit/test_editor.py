"""The Muokkaa tab like Arho's regulation group form (ADR-0022): choices, values, verbal
regulation types, the live check and the difference to the assistant's proposal. Examples are
master plans (yleiskaava)."""

import pytest

from kaavamaaraysavustaja.core import editor, workflow
from kaavamaaraysavustaja.core import edits as edit_log
from tests.unit.test_versions import HEADING, PERIOD, SHARE, TEXT, card, convert
from tests.unit.test_workflow_palaute import unexplained_ids


def draft_of(kb, **kwargs):
    _, project = convert(kb, **kwargs)
    unit = project.units[0]
    return project, unit, editor.start(project, unit)


# -- choices --------------------------------------------------------------------------------------


def test_regulation_choices_are_grouped_like_arhos_search_tree(kb):
    choices = editor.regulation_choices(kb, "yleiskaava")
    by_value = {c.value: c for c in choices}
    assert by_value["asumisenAlue"].group == "Aluevaraukset" and by_value["asumisenAlue"].reservation
    assert (
        by_value["sallittuKerrosala"].kind == "suure"
        and by_value["sallittuKerrosala"].group == "Rakentamisen määrä"
    )
    assert by_value["maaraAikainenRakentamisrajoitus"].kind == "rajoitus"
    assert "sanallinenMaarays" not in by_value and "suunnittelumaarays" not in by_value  # chosen on the card
    assert not any(kb.index.get("RY_Kaavamaarayslaji", c.value).header_level for c in choices)
    assert choices[0].group == "Aluevaraukset"
    assert "asemakaava" not in {c.value for c in choices}  # plan level only
    assert all(
        kb.index.get("RY_Kaavamaarayslaji", c.value).in_extension("yleiskaava", kb.valid_on) for c in choices
    )


def test_info_choices(kb):
    choices = {c.value: c for c in editor.info_choices(kb, "yleiskaava")}
    assert choices[SHARE].value_input == "luku" and choices[SHARE].unit == "%"
    assert choices[PERIOD].value_optional and choices[PERIOD].label.endswith(
        "– arvona aikaväli (valinnainen)"
    )
    assert "tyyppi" not in choices  # header-level code
    project, unit, draft = draft_of(
        kb, heading="ALUE, JOTA KOSKEE MÄÄRÄAIKAINEN RAKENTAMISRAJOITUS", code="mrr"
    )
    assert editor.card_info_choices(kb, "yleiskaava", draft.proposal.regulations[0])[0].value == PERIOD


def test_quantity_takes_only_some_information(kb):
    """A quantity card offers the code list's Suure hierarchy of information types (data:
    rules_v1.yaml suureen_lisatiedot); a suggestion, not a rule (R-05 removed, ADR-0024)."""
    project, unit, draft = draft_of(kb)
    index = editor.add_regulation(kb, "yleiskaava", draft, "sallittuKerrosala")
    offered = {c.value for c in editor.card_info_choices(kb, "yleiskaava", draft.proposal.regulations[index])}
    assert "kayttotarkoituskohdistus" in offered
    assert offered <= editor.quantity_infos(kb)
    assert "uusi" not in offered and "paakayttotarkoitus" not in offered
    assert "ehdottomastiNoudatettava" in editor.quantity_infos(kb)  # its description: quantities only


# -- group information ------------------------------------------------------------------------


def test_title_letter_code_and_type(kb):
    project, unit, draft = draft_of(kb)
    view = editor.view(kb, project, unit, draft)
    assert view.group_type == "aluevaraus" and view.source == f"TP {HEADING}"
    editor.set_title(draft, "Työpaikkojen ja asumisen alue")
    editor.set_letter_code(draft, "TP-1")
    editor.set_group_type(kb, draft, "osa-alue")
    view = editor.view(kb, project, unit, draft)
    assert view.title == "Työpaikkojen ja asumisen alue" and view.letter_code == "TP-1"
    assert "Kirjaintunnus: TP → TP-1" in view.diff and "Tyyppi: Aluevaraus → Osa-alue" in view.diff
    # the type changes the additional information too (ADR-0032 V-1)
    assert [r.code for r in view.cards[0].infos] == ["osaAlue"]
    with pytest.raises(edit_log.EditError):
        editor.set_title(draft, "  ")
    with pytest.raises(edit_log.EditError):
        editor.set_group_type(kb, draft, "kortteli")
    editor.set_group_type(kb, draft, "viiva")
    assert draft.proposal.geometry_types == ["viiva"]
    editor.save(kb, project, unit, draft)
    assert project.versions[0].group_type == "viiva" and unit.proposal.geometry_types == ["viiva"]
    assert not any(r.rule_id == "R-08" for r in unit.proposal.rule_results)  # no main use on a line


# -- values -------------------------------------------------------------------------------------


def test_share_on_the_added_regulation(kb):
    project, unit, draft = draft_of(kb)
    index = editor.add_regulation(kb, "yleiskaava", draft, "asumisenAlue")
    editor.add_info(kb, "yleiskaava", draft, index, SHARE, number=30)
    view = editor.view(kb, project, unit, draft)
    added = card(view, "asumisenAlue")
    assert [r.label for r in added.infos] == [
        "”Pääkäyttötarkoitus”",
        "”Käyttötarkoituksen osuus kerrosalasta (%)” 30 %",
    ]
    assert "+ kaavamääräys ”Asumisen alue”" in view.diff
    editor.add_info(kb, "yleiskaava", draft, index, SHARE, number=40)  # a new number replaces the old
    assert [r.label for r in card(editor.view(kb, project, unit, draft), "asumisenAlue").infos][-1].endswith(
        "40 %"
    )
    with pytest.raises(edit_log.EditError, match="jo kaavamääräyksessä"):
        editor.add_info(kb, "yleiskaava", draft, index, SHARE, number=40)
    editor.remove_info(draft, index, 1)
    assert len(card(editor.view(kb, project, unit, draft), "asumisenAlue").infos) == 1


@pytest.mark.parametrize("number", [0, -5, "abc", 2.5, None, ""])
def test_number_must_be_a_positive_integer(kb, number):
    project, unit, draft = draft_of(kb)
    with pytest.raises(edit_log.EditError):
        editor.add_info(kb, "yleiskaava", draft, 0, SHARE, number=number)


def test_period_is_optional(kb):
    project, unit, draft = draft_of(
        kb, heading="ALUE, JOTA KOSKEE MÄÄRÄAIKAINEN RAKENTAMISRAJOITUS", code="mrr"
    )
    editor.add_info(kb, "yleiskaava", draft, 0, PERIOD)
    reg = draft.proposal.regulations[0]
    assert reg.additional_infos[-1].value is None
    editor.add_info(kb, "yleiskaava", draft, 0, PERIOD, begin="2027-01-01", end="2030-12-31")
    assert edit_log.amount_text(reg.additional_infos[-1].value) == "1.1.2027–31.12.2030"
    assert len(reg.additional_infos) == 2  # replaced, not added
    with pytest.raises(edit_log.EditError, match="ennen alkupäivää"):
        editor.add_info(kb, "yleiskaava", draft, 0, PERIOD, begin="2030-01-01", end="2027-12-31")


def test_code_value(kb):
    project, unit, draft = draft_of(kb)
    with pytest.raises(edit_log.EditError, match="arvo"):
        editor.add_info(kb, "yleiskaava", draft, 0, "kayttotarkoituskohdistus")
    editor.add_info(kb, "yleiskaava", draft, 0, "kayttotarkoituskohdistus", value="asumisenAlue")
    labels = [r.label for r in card(editor.view(kb, project, unit, draft), "tyopaikkojenAlue").infos]
    assert labels[-1] == "”Käyttötarkoituskohdistus” → ”Asumisen alue”"
    with pytest.raises(edit_log.EditError, match="ei anneta arvoa"):
        editor.add_info(
            kb, "yleiskaava", draft, 0, "ymparistoAsettaaToiminnanLaadulleErityisiaVaatimuksia", number=3
        )


def test_quantity_value_from_arhos_value_types(kb):
    """A quantity added by hand: the value type and unit come from Arho (sallittu kerrosala k-m2)."""
    project, unit, draft = draft_of(kb)
    index = editor.add_regulation(kb, "yleiskaava", draft, "sallittuKerrosala")
    view = editor.view(kb, project, unit, draft)
    quantity = card(view, "sallittuKerrosala")
    assert quantity.role == "suure" and quantity.value_input == "luku" and quantity.value_unit == "k-m2"
    assert any("numeroarvoa" in m for m in quantity.messages)  # R-04 until the value is given
    editor.set_value(kb, draft, index, 6000)
    view = editor.view(kb, project, unit, draft)
    assert not card(view, "sallittuKerrosala").messages
    assert "+ kaavamääräys ”Sallittu kerrosala” 6000 k-m2" in view.diff
    with pytest.raises(edit_log.EditError):
        editor.set_value(kb, draft, index, 0)
    with pytest.raises(edit_log.EditError, match="ei anneta lukuarvoa"):
        editor.set_value(kb, draft, 0, 5)


def test_quantity_from_the_text_can_be_corrected(kb):
    text = "Alueen rakennusoikeus on 6 000 k-m²."
    project, unit, draft = draft_of(kb, text=text, mode="laadinta")
    quantity = next(c for c in editor.view(kb, project, unit, draft).cards if c.role == "suure")
    assert quantity.value.number == 6000
    editor.set_value(kb, draft, quantity.index, 6500)
    assert "arvo 6000 k-m2 → 6500 k-m2" in " ".join(editor.view(kb, project, unit, draft).diff)


def test_range_value(kb):
    project, unit, draft = draft_of(kb)
    level = "asemakaava"  # the information that takes a range is not in the master plan hierarchy
    editor.add_info(kb, level, draft, 0, "kerroksetJotaMaaraysKoskee", number=1, number_max=2)
    assert draft.proposal.regulations[0].additional_infos[-1].value.number_max == 2
    with pytest.raises(edit_log.EditError, match="pienempi"):
        editor.add_info(kb, level, draft, 0, "kerroksetJotaMaaraysKoskee", number=3, number_max=2)


# -- verbal regulations ------------------------------------------------------------------------


def test_verbal_type_fixes_r03(kb):
    project, unit, draft = draft_of(kb)
    view = editor.view(kb, project, unit, draft)
    verbal = card(view, "sanallinenMaarays")
    assert verbal.text == TEXT and not verbal.removable and verbal.type_changeable
    assert any("lajia" in m for m in verbal.messages)  # R-03 on the card
    editor.add_verbal_class(kb, draft, verbal.index, "kehittamisperiaate")
    view = editor.view(kb, project, unit, draft)
    assert card(view, "sanallinenMaarays").verbal_classes == (("kehittamisperiaate", "Kehittämisperiaate"),)
    assert view.errors == 0
    with pytest.raises(edit_log.EditError, match="jo"):
        editor.add_verbal_class(kb, draft, verbal.index, "kehittamisperiaate")
    with pytest.raises(edit_log.EditError):
        editor.add_verbal_class(kb, draft, 0, "kehittamisperiaate")  # not a verbal regulation
    editor.remove_verbal_class(draft, verbal.index, 0)
    assert editor.view(kb, project, unit, draft).errors == 1


def test_regulation_type_of_a_verbal_regulation(kb):
    project, unit, draft = draft_of(kb)
    choices = {c.value for c in editor.verbal_type_choices(kb, "yleiskaava")}
    assert {"sanallinenMaarays", "suunnittelumaarays", "maaraAikainenRakentamisrajoitus"} <= choices
    assert "tyopaikkojenAlue" not in choices
    index = card(editor.view(kb, project, unit, draft), "sanallinenMaarays").index
    editor.set_verbal_type(kb, "yleiskaava", draft, index, "suunnittelumaarays")
    assert (
        "”Sanallinen määräys” → kaavamääräyslaji ”Suunnittelumääräys”"
        in editor.view(kb, project, unit, draft).diff
    )
    with pytest.raises(edit_log.EditError):
        editor.set_verbal_type(kb, "yleiskaava", draft, index, "tyopaikkojenAlue")


def test_removing_a_restriction_keeps_its_text(kb):
    project, unit, draft = draft_of(
        kb, heading="ALUE, JOTA KOSKEE MÄÄRÄAIKAINEN RAKENTAMISRAJOITUS", code="mrr", text="Teksti."
    )
    editor.remove_regulation(kb, draft, 0)
    (reg,) = draft.proposal.regulations
    assert reg.type.value == "sanallinenMaarays" and reg.value.text == {"fin": "Teksti."}


def test_adding_a_restriction_takes_the_text(kb):
    project, unit, draft = draft_of(kb)
    editor.add_regulation(kb, "yleiskaava", draft, "rakentamisrajoitusYleiskaava")
    codes = [r.type.value for r in draft.proposal.regulations]
    assert codes == ["tyopaikkojenAlue", "rakentamisrajoitusYleiskaava"]
    assert draft.proposal.regulations[1].value.text == {"fin": TEXT}


def test_recommendations_are_locked(kb):
    text = "Alue varataan työpaikoille.\n\nAlueelle suositellaan viherkattoja."
    request, project = convert(kb, text=text, mode="laadinta")
    unit = project.units[0]
    k13 = next(q for q in unit.proposal.questions if q.kind == "K13")
    request.decisions = [workflow.decision_for(unit, k13, "suositus")]
    project = workflow.rule_based(kb, request)
    unit = project.units[0]
    view = editor.view(kb, project, unit, None)
    assert view.recommendations == ("Alueelle suositellaan viherkattoja.",)
    editor.save(kb, project, unit, editor.start(project, unit))
    assert project.versions[0].recommendation_spans == [unit.proposal.recommendations[0].text_span]


# -- the view --------------------------------------------------------------------------------


def test_view_has_no_unexplained_identifiers(kb):
    project, unit, draft = draft_of(kb)
    editor.add_regulation(kb, "yleiskaava", draft, "asumisenAlue")
    editor.set_group_type(kb, draft, "osa-alue")
    view = editor.view(kb, project, unit, draft)
    texts = [view.message, view.summary, view.state, *view.group_messages, *view.diff]
    for c in view.cards:
        texts += [c.title, *c.messages, *(r.label for r in c.infos)]
    for text in texts:
        assert not unexplained_ids(text), text


def test_not_available_for_general_regulations_and_informative_markings(kb):
    _, project = convert(
        kb, text="Hulevedet on käsiteltävä.", heading="Yleismääräys", code=None, kind="yleismaarays"
    )
    view = editor.view(kb, project, project.units[0], None)
    assert not view.available and "Yleismääräys" in view.message
    assert not editor.view(kb, project, None, None).available
