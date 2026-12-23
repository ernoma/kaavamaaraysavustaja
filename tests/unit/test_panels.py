"""The roles of the panels, the readiness of a theme project and its handover (ADR-0029 part R2,
``core/panels.py``, format 12). Theme projects A and B of the synthetic multi-theme data
(``tests/data/teemat/projektit/``)."""

import copy
import json
from datetime import datetime

import pytest

from kaavamaaraysavustaja.core import merge, panels, plan
from kaavamaaraysavustaja.core.model import (
    FORMAT_VERSION,
    CodeRef,
    ConversionProject,
    Handover,
    PlanSource,
)

DATA = "tests/data/teemat"


def build(kb, root, name):
    settings = plan.load_settings(root / DATA / "projektit" / f"projekti_{name}_asetukset.yaml")
    return plan.build(kb, settings, plan.read_sources(settings)).project


@pytest.fixture(scope="module")
def project_a(kb, root):
    return build(kb, root, "a")


def items_of(kb, project, **extra):
    extra.setdefault("saved", True)
    extra.setdefault("lines", plan.check_lines(kb, project))
    extra.setdefault("missing_letter_codes", plan.missing_letter_code_count(project))
    return {item.key: item for item in panels.readiness(project, **extra)}


# --------------------------------------------------------------------------------------
# The role of a project


def test_role_of_a_project(kb, root, project_a, tmp_path):
    assert panels.project_role(None) == panels.TEXT_ROLE
    assert panels.project_role(ConversionProject()) == panels.TEXT_ROLE
    assert panels.project_role(project_a) == panels.THEME_ROLE
    unconverted = ConversionProject(plan_source=PlanSource())  # the layers only: still a theme project
    assert panels.project_role(unconverted) == panels.THEME_ROLE
    paths = []
    for name in ("a", "b"):
        path = tmp_path / f"projekti_{name}.kma.json"
        build(kb, root, name).save(path)
        paths.append(path)
    merged = merge.merge_projects(kb, merge.load_theme_projects(paths)).project
    assert panels.project_role(merged) == panels.ASSEMBLY_ROLE
    assert merged.plan_source.handover is None
    assert panels.wrong_panel_text(panels.THEME_ROLE, panels.THEME_ROLE) == ""
    assert "kaavan kokoaminen" in panels.wrong_panel_text(panels.ASSEMBLY_ROLE, panels.THEME_ROLE)
    hint = panels.not_opened_text(panels.THEME_ROLE, panels.ASSEMBLY_ROLE)
    assert "1 Teemaprojektit" in hint and "Lisää teemaprojekteja…" in hint
    other = panels.not_opened_text(panels.ASSEMBLY_ROLE, panels.THEME_ROLE)
    assert other == panels.wrong_panel_text(panels.ASSEMBLY_ROLE, panels.THEME_ROLE)


# --------------------------------------------------------------------------------------
# Readiness


def test_ready_theme_project(kb, project_a):
    items = items_of(kb, project_a, syke=("2026-12-17", True, 0))
    assert [i.key for i in items.values()] == [
        "tallennettu",
        "tasot",
        "kysymykset",
        "virheet",
        "kirjaintunnukset",
        "kansalliset",
        "syke",
    ]
    assert items["tallennettu"].mark == panels.OK
    assert items["tasot"].mark == panels.OK
    assert items["kansalliset"].mark == panels.OK
    assert items["syke"].mark == panels.OK and "17.12.2026" in items["syke"].text
    assert items["virheet"].step == panels.STEP_CHECKS
    assert items["kysymykset"].step == panels.STEP_CONVERSION


def test_not_converted(kb):
    items = panels.readiness(ConversionProject(plan_source=PlanSource()), saved=False)
    assert [(i.key, i.mark) for i in items] == [("tallennettu", panels.WARN), ("muunnettu", panels.FAIL)]
    assert items[1].step == panels.STEP_GROUPS


def test_open_question(kb, project_a):
    count = panels.open_question_count(project_a)
    item = items_of(kb, project_a)["kysymykset"]
    assert count and item.mark == panels.WARN and f"{count} tulkintakysymystä" in item.text
    project = copy.deepcopy(project_a)
    for unit in project.units:
        for question in unit.proposal.questions if unit.proposal else []:
            question.answer = question.recommendation or "vastattu"
    assert items_of(kb, project)["kysymykset"].mark == panels.OK


def test_rule_error(kb, project_a):
    from kaavamaaraysavustaja.core.plan import CheckLine

    lines = [
        CheckLine("virhe", "R-01", "otsikko", "ryhmä 1", "viesti"),
        CheckLine("varoitus", "R-02", "", "", ""),
    ]
    item = items_of(kb, project_a, lines=lines)["virheet"]
    assert item.mark == panels.FAIL and item.short == "1 validointivirhe"


def test_missing_letter_code(kb, project_a):
    item = items_of(kb, project_a, missing_letter_codes=2)["kirjaintunnukset"]
    assert item.mark == panels.WARN and item.short == "2 kirjaintunnusta"


def test_theme_without_national_theme(kb, project_a):
    project = copy.deepcopy(project_a)
    project.plan_source.themes[1].national_themes = []
    item = items_of(kb, project)["kansalliset"]
    assert item.mark == panels.WARN and project.plan_source.themes[1].name in item.text
    project.plan_source.themes = []  # one-map data: not applicable
    assert items_of(kb, project)["kansalliset"].mark == panels.NONE


def test_unsaved_and_layers_changed(kb, project_a):
    items = items_of(kb, project_a, saved=False, layers_changed=True)
    assert items["tallennettu"].mark == panels.WARN
    assert items["tasot"].mark == panels.WARN and items["tasot"].step == panels.STEP_THEMES


def test_geometry_is_one_line(kb, project_a):
    """The geometry is the assembler's (ADR-0032 P-a): a count, not an item of the readiness."""
    from kaavamaaraysavustaja.core import geometry

    def issue(rule, source="avustaja"):
        return geometry.GeometryIssue(rule, "virhe", "", "taso", 1, None, "viesti", source=source)

    assert "geometria" not in items_of(kb, project_a)
    coverage = geometry.GeometryCheck([issue("R-32")], "", "3067", "", True)
    assert panels.geometry_line(coverage) == "" == panels.geometry_line(None)
    found = geometry.GeometryCheck([issue("R-32"), issue("R-33")], "", "3067", "", True)
    found.syke = [issue("R-33", "Syke")]  # counted in the line of Syke's findings
    assert panels.geometry_line(found) == "Geometriahavaintoja 1: kokoaja käsittelee ne."


def test_syke_of_the_theme(kb, project_a):
    assert items_of(kb, project_a)["syke"].mark == panels.NONE  # optional
    assert items_of(kb, project_a, syke=("2026-12-17", False, 0))["syke"].mark == panels.FAIL
    others = items_of(kb, project_a, syke=("2026-12-17", True, 2))["syke"]
    assert others.mark == panels.OK and "hyväksyi" not in others.short + others.text
    assert "muita havaintoja 2" in others.text
    stale = items_of(kb, project_a, syke=("2026-12-17", True, 0), syke_stale=True)["syke"]
    assert stale.mark == panels.WARN and "vanhentunut" in stale.text


def test_summary(kb, project_a):
    items = list(items_of(kb, project_a, saved=False).values())
    assert panels.readiness_summary(items) == "✔ 4 · ⚠ 2"  # unsaved, 16 questions


# --------------------------------------------------------------------------------------
# The handover and format 12


def test_handover_is_saved_and_read(kb, project_a, tmp_path):
    items = panels.readiness(project_a, saved=True)
    handover = panels.make_handover(
        items,
        "  Viherverkon aluevaraustaso on mukana.  ",
        tool_version="0.13.0",
        knowledge_version="TP-x",
        now=datetime(2026, 12, 17, 14, 2, 31, 500),
    )
    assert handover.time == "2026-12-17T14:02:31" and handover.note == "Viherverkon aluevaraustaso on mukana."
    assert handover.readiness[0] == "✔ Projekti on tallennettu."
    project = copy.deepcopy(project_a)
    project.plan_source.handover = handover
    path = tmp_path / "a.kma.json"
    project.save(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["format_version"] == FORMAT_VERSION == 17
    assert data["plan_source"]["handover"]["note"] == "Viherverkon aluevaraustaso on mukana."
    again = ConversionProject.load(path)
    assert again.plan_source.handover == handover
    assert panels.handover_state(again.plan_source) == "luovutettu 17.12.2026 klo 14.02"
    text = panels.handover_text(again.plan_source)
    assert "Muistiinpano: Viherverkon" in text and "Valmius luovutettaessa: ✔" in text
    panels.saved_after_handover(again.plan_source, changed=False)
    assert not again.plan_source.handover.changed_after
    panels.saved_after_handover(again.plan_source, changed=True)
    assert "muutettu luovutuksen jälkeen" in panels.handover_state(again.plan_source)


def test_old_project_has_no_handover(kb, project_a, tmp_path):
    data = json.loads(project_a.to_json())
    data["format_version"] = 11
    del data["plan_source"]["handover"]
    path = tmp_path / "vanha.kma.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    project = ConversionProject.load(path)
    assert project.plan_source.handover is None
    assert panels.handover_state(project.plan_source) == "ei luovutettu"
    assert panels.handover_text(project.plan_source) == ""


def test_handover_stays_over_a_new_conversion(kb, project_a):
    source = copy.deepcopy(project_a.plan_source)
    source.handover = Handover("2026-12-17T14:02:31", "muistiinpano")
    again = plan.source_of_themes(source.themes, source.main_theme, source)
    assert again.handover == source.handover and again.handover is not source.handover
    assert again.themes[0].national_themes and isinstance(again.themes[0].national_themes[0], CodeRef)
