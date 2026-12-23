"""Trial notes of 0.23.0, parts A–C (ADR-0037): hints, open questions among the results, the titles of
the collapsible parts and unsaved changes that stay over a new conversion."""

from __future__ import annotations

import copy
import re

import pytest

from kaavamaaraysavustaja.core import editor, plan, workflow
from tests.unit.test_check_texts import build, data, empty, settings  # noqa: F401


@pytest.fixture
def project(kb, settings, data):  # noqa: F811
    return build(kb, settings, data)


def test_the_second_row_is_a_hint(kb, empty):  # noqa: F811
    lines = plan.check_lines(kb, empty)
    html = plan.checks_html(lines, project=empty, kb=kb)
    assert html.count("<small>Vinkki: ") == len(lines)


def test_a_title_that_only_states_the_fact_has_its_own_hint(kb):  # noqa: F811
    line = plan.CheckLine("huomio", "R-14", "Toteamus", "ryhmä u001", "Viesti", hint="Tee näin")
    assert "Vinkki: Tee näin" in plan.checks_html([line])
    assert "Vinkki: Toteamus" in plan.checks_html([plan.CheckLine("huomio", "R-14", "Toteamus", "x", "V")])


def test_open_questions_are_told_after_the_errors(kb, empty):  # noqa: F811
    count = workflow.open_question_count(empty)
    assert count
    part = plan.open_questions_html(kb, empty)
    assert f"Avoimet tulkintakysymykset ({count})" in part
    asking = [u for u in empty.units if u.proposal.open_questions()]
    links = re.findall(r'href="([^"]+)">Ratkaise →', part)
    assert [workflow.GroupLink.parse(x).unit_id for x in links] == [u.id for u in asking]
    html = plan.checks_html(plan.check_lines(kb, empty), project=empty, kb=kb, questions=part)
    assert html.index("Korjaa →") < html.index("Avoimet tulkintakysymykset")
    assert plan.review_button_text(empty).startswith(f"Ratkaise {count} ")


def test_open_questions_are_told_without_errors_too(kb):  # noqa: F811
    assert "<h4>Avoimet" in plan.checks_html([], questions="<h4>Avoimet</h4>")


def test_nothing_is_told_when_all_is_answered(kb, project):
    for unit in project.units:
        unit.proposal.questions = []
    assert plan.open_questions_html(kb, project) == ""
    assert plan.review_button_text(project) == "Siirry kysymyksiin ja muokkaukseen →"


def test_titles_of_the_parts(project):
    assert workflow.list_heading(41, 41) == "Kaavamääräysryhmät (41)"
    assert workflow.list_heading(3, 41) == "Kaavamääräysryhmät (3 / 41)"
    unit = copy.deepcopy(project.units[0])
    unit.heading, unit.proposal.kind = "PITKÄNIMINEN ASUMISEN ALUE", "kaavakohde"
    assert workflow.fitted_heading(unit).endswith(": PITKÄNIMINEN ASUMISEN ALUE")
    short = workflow.fitted_heading(unit, lambda t: len(t) <= 40)
    assert len(short) <= 40 and short.startswith("Valittu kaavamääräysryhmä: PITKÄ") and short.endswith("…")
    assert workflow.fitted_heading(None) == "Valittu kaavamääräysryhmä"


# -- unsaved changes over a new conversion ----------------------------------------------------


def edited(project):
    unit = next(u for u in project.units if u.proposal.kind == "kaavakohde")
    draft = editor.start(project, unit)
    editor.set_letter_code(draft, "ZZ")
    clean = next(u for u in project.units if u is not unit and u.proposal.kind == "kaavakohde")
    return unit, {unit.id: draft, clean.id: editor.start(project, clean)}


def test_unsaved_changes_stay_in_the_same_group(project):
    unit, drafts = edited(project)
    new = copy.deepcopy(project)
    new.unit(unit.id).id = "u999"
    carried = editor.carry_drafts(project, new, drafts)
    assert list(carried.drafts) == ["u999"], "an unchanged draft shows the new conversion instead"
    assert carried.drafts["u999"].unit_id == "u999"
    assert carried.drafts["u999"].proposal.letter_code == "ZZ"
    assert carried.notice == ""


def test_a_changed_group_is_told(project):
    unit, drafts = edited(project)
    new = copy.deepcopy(project)
    new.unit(unit.id).proposal.regulations = []
    carried = editor.carry_drafts(project, new, drafts)
    assert unit.id in carried.drafts and unit.heading in carried.notice and "tallella" in carried.notice


def test_changes_of_another_source_are_not_moved(project):
    unit, drafts = edited(project)
    new = copy.deepcopy(project)
    new.units = [u for u in new.units if u.id != unit.id]
    carried = editor.carry_drafts(project, new, drafts)
    assert not carried.drafts and "hylättiin" in carried.notice and unit.heading in carried.notice


def test_the_question_names_the_groups(project):
    unit, drafts = edited(project)
    found = editor.unsaved(project, drafts)
    assert found == [unit]
    assert unit.heading in editor.unsaved_question(project, found)
    assert editor.unsaved(None, drafts) == []
