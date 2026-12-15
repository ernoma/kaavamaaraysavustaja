"""The logic of the dock tab *Kaavakohdepohjat* (ADR-0026 part 5B, ADR-0017; plan 5.1–5.3)."""

import copy
import os
from datetime import datetime, timedelta

import pytest
import yaml

from kaavamaaraysavustaja.core import plan, recovery, template_dock, templates
from kaavamaaraysavustaja.core.convert import convert_units
from kaavamaaraysavustaja.core.ingest import parse

LIBRARY = "tests/data/kaavakohdepohjat.yaml"


@pytest.fixture(scope="module")
def plan_project(kb, root):
    settings = plan.load_settings(root / "tests/data/kaava_asetukset.yaml")
    return plan.build(kb, settings, plan.read_sources(settings)).project


@pytest.fixture(scope="module")
def incomplete_plan(kb, root):
    """The test plan without decisions and letter codes, as before the questions are answered:
    groups with a main use lack the letter code (R-11), and groups whose regulation type is still
    a question have no regulations yet (R-09)."""
    settings = plan.load_settings(root / "tests/data/kaava_asetukset.yaml")
    settings.decisions = []
    settings.letter_codes = {}
    return plan.build(kb, settings, plan.read_sources(settings)).project


@pytest.fixture
def library(kb, root):
    return templates.load_library(kb, root / LIBRARY)


@pytest.fixture
def text_project(kb, policies):
    text = (
        "@kartta Kartta 1\nTYÖPAIKKOJEN ALUE\nAlue varataan työpaikoille.\n"
        "VIRKISTYSALUE\nAlue varataan virkistykseen.\n"
    )
    return convert_units(kb, parse(text).units, policies.resolve(), name="testi", map_title="Kartta 1")


def write(path, data):
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def section_rows(kb, library):
    checks = templates.check_library(kb, library)
    return [
        (s.heading, [(r.label, r.mark) for r in s.rows])
        for s in template_dock.template_sections(kb, library, checks)
    ]


# --------------------------------------------------------------------------------------
# The list and the marks


def test_templates_are_grouped_by_arho_layer_with_marks(kb, library):
    assert section_rows(kb, library) == [
        ("Aluevaraus", [("TP Työpaikkojen alue ja kehittämisperiaate", "✔")]),
        ("Pisteet", [("Tuulivoimala", "✔")]),
    ]
    assert template_dock.library_heading(library).startswith(
        "Kirjasto: Testin kaavakohdepohjat (versio 4, 2 pohjaa)"
    )
    assert template_dock.library_heading(None).startswith("Ei avointa kirjastoa")


def test_state_text_counts_by_severity(kb, library):
    point = library.templates[1]
    templates.set_feature_type(kb, point, "aluevaraus")  # no main use: R-24 and R-26
    check = templates.check_library(kb, library)[1]
    state = template_dock.template_state(check)
    assert state.kind == "virhe" and state.mark == "✖"
    assert state.text.startswith("✖ ")
    html = template_dock.check_html(kb, check)
    assert "R-24" in html and "Tuulivoimala" in html
    ok = template_dock.template_state(templates.check_library(kb, library)[0])
    assert ok.text.startswith("✔ Ryhti-säännöt")


def test_unknown_code_is_the_worst_mark(kb, root, tmp_path):
    data = yaml.safe_load((root / LIBRARY).read_text(encoding="utf-8"))
    data["plan_objects"][1]["regulation_groups"][0]["plan_regulations"][0]["regulation_code"] = (
        "eiTallaistaKoodia"
    )
    library = templates.load_library(kb, write(tmp_path / "pohjat.yaml", data))
    rows = dict(section_rows(kb, library))
    assert rows["Pisteet"] == [("Tuulivoimala", "⛔")]
    check = templates.check_library(kb, library)[1]
    assert "eiTallaistaKoodia" in template_dock.check_html(kb, check)


def test_unknown_layer_is_its_own_section(kb, root, tmp_path):
    data = yaml.safe_load((root / LIBRARY).read_text(encoding="utf-8"))
    data["plan_objects"][1]["layer_name"] = "Tuntematon"
    library = templates.load_library(kb, write(tmp_path / "pohjat.yaml", data))
    assert [h for h, _ in section_rows(kb, library)] == ["Aluevaraus", template_dock.UNKNOWN_TYPE]


def test_fixing_an_unknown_layer_or_underground_code_removes_the_block(kb, root, tmp_path):
    data = yaml.safe_load((root / LIBRARY).read_text(encoding="utf-8"))
    data["plan_objects"][0]["type_of_underground"] = "99"
    data["plan_objects"][1]["layer_name"] = "Tuntematon"
    library = templates.load_library(kb, write(tmp_path / "pohjat.yaml", data))
    assert all(c.blocking for c in templates.check_library(kb, library))
    area, point = library.templates

    # The form shows nothing for an unknown value: editing the name keeps the layer and the code
    form = template_dock.template_form(point)
    assert form.feature_type == ""
    form.name = "Tuulivoimala uusi"
    template_dock.set_properties(kb, point, form)
    assert (point.layer_name, point.feature_type) == ("Tuntematon", "")
    form = template_dock.template_form(area)
    form.name = "TP uusi nimi"
    assert template_dock.set_properties(kb, area, form)  # not refused because of the code
    assert area.underground == "99"

    # Choosing a type and a code removes the block (it is not stored when reading)
    form = template_dock.template_form(point)
    form.feature_type = "piste"
    template_dock.set_properties(kb, point, form)
    form = template_dock.template_form(area)
    form.underground = "02"
    template_dock.set_properties(kb, area, form)
    assert not any(c.blocking for c in templates.check_library(kb, library))

    # A refused form changes nothing
    before = copy.deepcopy(area.head())
    with pytest.raises(template_dock.DockError):
        template_dock.set_properties(kb, area, template_dock.TemplateForm("Toinen", "x", "piste", "98"))
    assert area.head() == before and area.feature_type == "aluevaraus"


# --------------------------------------------------------------------------------------
# New, copy, remove and properties


def test_new_copy_and_remove(kb, library):
    first = template_dock.add_template(kb, library)
    second = template_dock.add_template(kb, library, "piste")
    assert [library.templates[i].label for i in (first, second)] == ["Uusi pohja", "Uusi pohja 2"]
    new = library.templates[first]
    assert (new.feature_type, new.layer_name, new.underground) == ("aluevaraus", "Aluevaraus", "02")
    results = templates.check_library(kb, library)[first].results
    assert [r.rule_id for r in results if r.severity == "virhe"] == ["R-23"]  # a template needs a group

    copied = template_dock.copy_template(library, 0)
    assert copied == 1 and library.templates[1].label.endswith("(kopio)")
    assert library.templates[1].changed and not library.templates[0].changed
    assert library.templates[1].groups[0].raw == library.templates[0].groups[0].raw  # fields kept (K-4)
    removed = template_dock.remove_template(library, copied)
    assert removed.label.endswith("(kopio)") and len(library.templates) == 4


def test_properties(kb, library):
    point = library.templates[1]
    form = template_dock.template_form(point)
    assert (form.name, form.feature_type, form.underground) == ("Tuulivoimala", "piste", "02")
    assert not template_dock.set_properties(kb, point, form)
    form.description = "Ohjeellinen sijainti"
    form.underground = "01"
    assert template_dock.set_properties(kb, point, form)
    assert (
        point.description == {"fin": "Ohjeellinen sijainti"} and point.underground == "01" and point.changed
    )
    with pytest.raises(template_dock.DockError):
        template_dock.set_properties(kb, point, template_dock.TemplateForm("", "", "piste", "02"))
    with pytest.raises(template_dock.DockError):
        template_dock.set_properties(kb, point, template_dock.TemplateForm("x", "", "piste", "99"))
    assert [v for v, _ in template_dock.underground_choices(kb)][0] == "02"  # the default first
    assert [t for t, _ in template_dock.feature_type_choices(kb)] == [
        "aluevaraus",
        "osa-alue",
        "viiva",
        "piste",
    ]


def test_type_change_tells_what_to_change_and_removes_nothing(kb, library):
    area = library.templates[0]
    before = copy.deepcopy([g.proposal for g in area.groups])
    form = template_dock.template_form(area)
    form.feature_type = "piste"
    template_dock.set_properties(kb, area, form)
    advice = template_dock.type_advice(area)
    assert any("R-24" in a for a in advice)
    assert any("Ryhmässä TP Työpaikkojen alue on lisätieto pääkäyttötarkoitus" in a for a in advice)
    assert [g.proposal for g in area.groups] == before  # the assistant does not remove information
    errors = [r.rule_id for r in templates.check_library(kb, library)[0].errors]
    assert "R-24" in errors
    form.feature_type = "aluevaraus"
    template_dock.set_properties(kb, area, form)
    assert template_dock.type_advice(area) == []


def _changed_tp(library):
    """The group TP of the test library with other content (one regulation less)."""
    group = copy.deepcopy(library.templates[0].groups[0])
    group.raw = group.snapshot = None
    group.proposal.regulations = group.proposal.regulations[:1]
    return template_dock.GroupChoice(group.label, "Tekstimuunnos: testi", group)


def test_other_versions_of_a_group_are_found(kb, library):
    """Plan chapter 10: the same group (letter code, title) embedded with other content."""
    copied = template_dock.copy_template(library, 0)
    choice = _changed_tp(library)
    other = template_dock.other_versions(library, choice)
    assert other.places == [(0, 0), (copied, 0)]
    assert other.template_labels == [library.templates[0].label, library.templates[copied].label]
    assert "eri sisältöisenä" in other.question and "Kyllä: korvaa kaikissa" in other.question
    same = template_dock.GroupChoice("TP", "Avoin kirjasto", library.templates[0].groups[0])
    assert template_dock.other_versions(library, same) is None  # the same content is no question


def test_replace_group_everywhere(kb, library):
    copied = template_dock.copy_template(library, 0)
    point = library.templates[2]
    choice = _changed_tp(library)
    other = template_dock.other_versions(library, choice)
    assert template_dock.replace_group_everywhere(library, point, choice, other) == 2
    for index in (0, copied):
        groups = library.templates[index].groups
        assert len(groups) == 2 and len(groups[0].proposal.regulations) == 1  # in its place
        assert groups[0] is not choice.group
    assert [g.label for g in point.groups] == ["tv Tuulivoimala", "TP Työpaikkojen alue"]  # added here
    assert library.templates[0].changed
    # Replacing in the template itself does not add the group twice
    again = _changed_tp(library)
    again.group.proposal.regulations = []
    other = template_dock.other_versions(library, again)
    template_dock.replace_group_everywhere(library, library.templates[0], again, other)
    assert len(library.templates[0].groups) == 2


def test_second_main_use_group_is_advised_against(kb, root):
    """R-31 (T-35): adding a second main use group tells what to do; nothing is removed."""
    library = templates.load_library(kb, root / "tests/data/pohjat_t35_kaksi_paakayttotarkoitusta.yaml")
    (two,) = library.templates
    advice = template_dock.type_advice(two)
    assert len(advice) == 1 and "(R-31)" in advice[0] and "vain yksi" in advice[0]
    assert len(two.groups) == 2
    template_dock.remove_group(two, 1)
    assert template_dock.type_advice(two) == []


# --------------------------------------------------------------------------------------
# Groups and their sources


def test_group_choices_from_a_text_conversion(kb, library, text_project):
    choices = template_dock.choices_from_project(text_project)
    assert choices and all(c.source == "Tekstimuunnos: testi" for c in choices)
    point = library.templates[1]
    group = template_dock.add_group(point, choices[0])
    assert group.raw is None and group.proposal is not choices[0].group.proposal  # a copy
    with pytest.raises(template_dock.DockError):
        template_dock.add_group(point, choices[0])  # the same group twice
    assert point.changed


def test_group_choices_from_the_plan_and_the_open_library(kb, library, plan_project):
    choices = template_dock.choices_from_project(plan_project)
    assert choices[0].source.startswith("Kaava aineistosta: ")
    own = template_dock.choices_from_library(library)
    assert [c.label for c in own] == ["TP Työpaikkojen alue", "Kehittämisperiaate", "tv Tuulivoimala"]
    assert len(template_dock.unique_choices(own + own)) == 3


def test_group_library_is_a_source_of_groups(kb, root, library, tmp_path):
    data = yaml.safe_load((root / LIBRARY).read_text(encoding="utf-8"))
    groups = {
        "format_version": 2,
        "name": "Ryhmät",
        "library_type": "regulation_group",
        "plan_regulation_groups": data["plan_objects"][0]["regulation_groups"],
    }
    source = template_dock.load_group_source(kb, write(tmp_path / "ryhmat.yaml", groups))
    assert source.kind == "regulation_group" and "kaavamääräysryhmäkirjasto" in source.message
    assert [c.source for c in source.choices] == ["Ryhmäkirjasto: ryhmat.yaml"] * 2
    with pytest.raises(Exception, match="kaavamääräysryhmäkirjasto"):
        templates.load_library(kb, tmp_path / "ryhmat.yaml")  # not opened as a template library

    # a read group added to another template is written with the fields it was read with
    point = library.templates[1]
    template_dock.add_group(point, source.choices[0])
    out = templates.template_out(point)
    assert out["regulation_groups"][1]["plan_regulations"][0]["subject_identifiers"] == ["testitunniste"]


def test_move_and_remove_group(library):
    area = library.templates[0]
    labels = [g.label for g in area.groups]
    assert template_dock.move_group(area, 0, 1) == 1
    assert [g.label for g in area.groups] == labels[::-1]
    assert template_dock.move_group(area, 1, 1) == 1  # stays at the end
    template_dock.remove_group(area, 0)
    assert [g.label for g in area.groups] == [labels[0]] and area.changed


# --------------------------------------------------------------------------------------
# Templates from a conversion


def test_candidates_from_a_conversion(kb, plan_project):
    found, notes = template_dock.candidates(kb, plan_project)
    assert len(found) == 38 and all(c.checked for c in found)
    library = templates.new_library("Uusi")
    added = template_dock.add_candidates(library, [c for c in found if c.template.feature_type == "piste"])
    assert added and all(library.templates[i].layer_name == "Pisteet" for i in added)


def test_candidates_with_rule_errors_are_unchecked(kb, text_project):
    found, _ = template_dock.candidates(kb, text_project)
    for candidate in found:
        errors = any(g.proposal.results("virhe") for g in candidate.template.groups)
        assert candidate.checked == (not errors)
        assert ("sääntövirh" in candidate.note) == errors


def test_incomplete_groups_are_offered_unchecked(kb, incomplete_plan):
    """Groups with rule errors and groups without regulations yet (the regulation type is still a
    question) are in the list, not preselected; the note tells why."""
    units = templates.template_units(incomplete_plan)
    empty = {u.id for u in units if templates.is_empty(u.proposal)}
    errors = {u.id for u in units if u.proposal.results("virhe") and u.id not in empty}
    assert empty and errors  # the test plan has both kinds

    found, notes = template_dock.candidates(kb, incomplete_plan)
    assert len(found) == len(units) == 38  # one template per group, none left out
    assert [n for n in notes if "Yleismääräysryhmät (1) eivät tule pohjiin" not in n] == []  # K-7
    for candidate in found:
        unit_id = candidate.template.groups[0].source
        if unit_id in empty:
            assert candidate.note == template_dock.EMPTY_GROUP
        elif unit_id in errors:
            assert "sääntövirhe" in candidate.note
        assert candidate.checked == (not candidate.note)
    assert sum(c.checked for c in found) == len(found) - len(empty) - len(errors)

    # Lisää ryhmä… offers them too, marked
    choices = template_dock.choices_from_project(incomplete_plan)
    assert len(choices) == len(units)
    assert {c.group.source for c in choices if c.note == template_dock.EMPTY_GROUP} == empty

    # Without include_incomplete (kma pohjat tee) a note tells why each got no template
    made, notes = templates.templates_from_project(kb, incomplete_plan)
    assert len(made) == len(found) - len(empty) - len(errors)
    assert sum("ei ole vielä kaavamääräyksiä" in n for n in notes) == len(empty)
    assert sum("sääntövirheitä" in n for n in notes) == len(errors)


def test_templates_already_in_the_library_are_not_preselected(kb, plan_project):
    found, _ = template_dock.candidates(kb, plan_project)
    library = templates.new_library("Uusi")
    template_dock.add_candidates(library, [c for c in found if c.template.feature_type == "piste"])
    again, _ = template_dock.candidates(kb, plan_project, library)
    assert len(again) == len(found)
    for candidate in again:
        present = candidate.template.feature_type == "piste"
        assert candidate.checked == (not present)
        assert ("jo kirjastossa" in candidate.note) == present


# --------------------------------------------------------------------------------------
# Saving


def test_save_check_and_saving(kb, library, tmp_path):
    template_dock.add_template(kb, library)  # no group: a rule error (incomplete)
    check = template_dock.save_check(templates.check_library(kb, library))
    assert check.saved_count(False) == 2 and check.saved_count(True) == 3
    assert "Uusi pohja" in check.summary(False) and "keskeneräi" in check.summary(False)
    target = tmp_path / "pohjat"
    result = template_dock.save(kb, library, target)
    assert result.path.name == "pohjat.yaml" and library.path == str(result.path)
    assert [t.label for t, _ in result.left_out] == ["Uusi pohja"]
    assert result.version == 4  # the saved content is the content read: the version stays
    assert not library.templates[0].changed and library.templates[2].changed
    assert "Pois jätetyt pohjat" in template_dock.save_message(result)
    # Tallenna again to the own file: no question, and the incomplete template only when chosen
    result = template_dock.save(kb, library, result.path, include_incomplete=True)
    assert len(result.saved) == 3 and result.version == 5  # changed: 4 + 1
    assert not any(t.changed for t in library.templates)
    again = template_dock.save(kb, library, result.path, include_incomplete=True)
    assert again.version == 5  # nothing changed: the version stays


def test_existing_file_is_not_replaced_without_asking(kb, library, tmp_path):
    other = tmp_path / "toinen.yaml"
    other.write_text("vanha", encoding="utf-8")
    with pytest.raises(templates.TemplateError):
        template_dock.save(kb, library, other)
    assert other.read_text(encoding="utf-8") == "vanha"
    template_dock.save(kb, library, other, overwrite=True)
    assert "plan_objects" in other.read_text(encoding="utf-8")
    assert template_dock.suggested_file_name(library) == "toinen.yaml"
    assert (
        template_dock.suggested_file_name(templates.new_library("Tampereen pohjat"))
        == "Tampereen_pohjat.yaml"
    )


# --------------------------------------------------------------------------------------
# Syke (no network: the plan and the answer's text)


def test_syke_plan_leaves_out_blocked_templates(kb, root, tmp_path, monkeypatch):
    data = yaml.safe_load((root / LIBRARY).read_text(encoding="utf-8"))
    data["plan_objects"][1]["regulation_groups"][0]["plan_regulations"][0]["regulation_code"] = "eiOle"
    library = templates.load_library(kb, write(tmp_path / "pohjat.yaml", data))
    plan_json, summary = template_dock.syke_plan(kb, library)
    assert summary.sent == ["TP Työpaikkojen alue ja kehittämisperiaate"] and summary.skipped == [
        "Tuulivoimala"
    ]
    assert len(plan_json["planObjects"]) == 1

    from kaavamaaraysavustaja.validation import syke_public_api as api

    finding = api.SykeFinding("x", "quality/req-x", "viesti")
    plan_finding = api.SykeFinding("y", "lifecycle/x", "kaava")
    monkeypatch.setattr(
        api, "validate_plan", lambda *a, **k: api.SykeResult(200, [finding, plan_finding], {})
    )
    result = template_dock.syke_validate(kb, library, "avain")
    assert result.findings and result.plan_level == 1
    html = template_dock.syke_html(result)
    assert "havaintoja 1" in html and "Tuulivoimala" in html
    library.templates = library.templates[1:]
    with pytest.raises(template_dock.DockError):
        template_dock.syke_plan(kb, library)


# --------------------------------------------------------------------------------------
# Unfinished work (H6)


def test_recovery_keeps_every_template_and_the_version(kb, root, tmp_path):
    source = tmp_path / "pohjat.yaml"
    source.write_text((root / LIBRARY).read_text(encoding="utf-8"), encoding="utf-8")
    library = templates.load_library(kb, source)
    template_dock.add_template(kb, library)  # incomplete: kept in the recovery, not in the file
    library.templates[1].description = {"fin": "Muutettu"}
    folder = tmp_path / "palautus"
    when = datetime.now() + timedelta(seconds=5)
    path = template_dock.write_recovery(folder, library, now=when)
    assert path.name == template_dock.RECOVERY_FILE
    assert not path.name.endswith(recovery.RECOVERY_SUFFIX)  # not offered as a plan
    assert recovery.recoveries(folder) == []

    item = template_dock.pending_recovery(kb, folder)
    assert item is not None and item.library.path == str(source)
    restored = item.library
    assert [t.label for t in restored.templates] == [t.label for t in library.templates]
    assert restored.version == 4 and restored.templates[1].description == {"fin": "Muutettu"}
    assert not restored.templates[0].changed  # as read from the recovery: written as it is
    assert "jäi kesken" in template_dock.resume_question(item)
    result = template_dock.save(kb, restored, source, include_incomplete=True)
    assert result.version == 5
    saved = templates.load_library(kb, source)
    assert saved.templates[0].groups[0].raw["plan_regulations"][0]["subject_identifiers"] == ["testitunniste"]


def test_recovery_older_than_the_saved_file_is_not_offered(kb, library, tmp_path):
    saved = tmp_path / "pohjat.yaml"
    template_dock.save(kb, library, saved)
    folder = tmp_path / "palautus"
    template_dock.write_recovery(folder, library, now=datetime.now() - timedelta(hours=1))
    assert template_dock.pending_recovery(kb, folder) is None
    os.utime(saved, (0, 0))
    assert template_dock.pending_recovery(kb, folder) is not None
    (folder / template_dock.RECOVERY_FILE).write_text("{rikki", encoding="utf-8")
    assert template_dock.pending_recovery(kb, folder) is None


def test_questions(library):
    assert "tallentamattomia muutoksia (2 pohjaa)" in template_dock.save_question(library)
    assert "pohjapalautus" in template_dock.recovery_notice(template_dock.RECOVERY_FILE)
