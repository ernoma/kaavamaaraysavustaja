"""T-28 feedback H3: the missing letter code on the Ehdotus tab, its suggestion and one place to
save it (``letter_codes`` of the plan settings). The dock's logic without QGIS and without network.

Ryhti requires a letter code only for a group with a main use (R-11,
``req-planregulationgroup-letteridentifier-not-null``); annex 4 is only a source of suggestions
(ADR-0024)."""

import copy
import dataclasses

import pytest

from kaavamaaraysavustaja.core import editor, plan, workflow
from kaavamaaraysavustaja.core.model import ConversionProject

SETTINGS = "tests/data/kaava_asetukset.yaml"
MIXED = "ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE"
HOLIDAY = "LOMA-ASUNTOALUE"


@pytest.fixture(scope="module")
def yaml_settings(root):
    return plan.load_settings(root / SETTINGS)


@pytest.fixture(scope="module")
def data(yaml_settings):
    return plan.read_sources(yaml_settings)


def settings_of(kb, yaml_settings, letter_codes=None):
    values = {**plan.default_plan_settings(kb), "srid": "3878", "kaavalaji": "vaiheyleiskaava"}
    settings = plan.PlanSettings(copy.deepcopy(yaml_settings.source), values)
    plan.set_letter_codes(settings, dict(letter_codes or {}))
    return settings


def build(kb, yaml_settings, data, letter_codes=None):
    settings = settings_of(kb, yaml_settings, letter_codes)
    return settings, plan.build(kb, settings, data, decisions=list(yaml_settings.decisions)).project


def unit_of(project, heading):
    return next(u for u in project.units if u.heading == heading and not u.duplicates_of)


@pytest.fixture(scope="module")
def without(kb, yaml_settings, data):
    """The test plan without the letter codes of the settings file."""
    return build(kb, yaml_settings, data)


# -- missing: only where Ryhti requires it ----------------------------------------------------


def test_missing_letter_codes_are_those_ryhti_requires(without):
    _, project = without
    missing = [u.heading for u in project.units if plan.needs_letter_code(u)]
    assert sorted(missing) == sorted(
        [
            MIXED,
            "KESKUSTATOIMINTOJEN JA VIRKISTYKSEN SEKOITTUNUT ALUE",
            "KESKUSTATOIMINTOJEN JA VIRKISTYKSEN SEKOITTUNUT ALUE",
            "PALVELUJEN JA TYÖPAIKKOJEN SEKOITTUNUT ALUE TAI KOHDE",
        ]
    )
    assert plan.missing_letter_code_count(project) == 4
    assert plan.missing_letter_codes_text(project) == "Anna puuttuvat kirjaintunnukset (4)"
    # a line without a code is not missing: Ryhti requires it only with a main use
    line = unit_of(project, "VALTAKUNNALLINEN PÄÄVÄYLÄ")
    assert not line.proposal.letter_code and not plan.needs_letter_code(line)


def test_no_missing_with_the_codes_of_the_settings_file(kb, yaml_settings, data):
    _, project = build(kb, yaml_settings, data, yaml_settings.letter_codes)
    assert plan.missing_letter_code_count(project) == 0
    assert plan.missing_letter_codes_text(project) == ""


def test_rows_tell_which_are_required(without):
    settings, project = without
    rows = {r.heading: r for r in plan.letter_code_rows(project, settings)}
    assert rows[MIXED].required
    assert not rows["VALTAKUNNALLINEN PÄÄVÄYLÄ"].required


# -- the suggestion: a project, b imported (H4), c approved, d annex 4 ----------------------------


def test_annex_suggestion_by_regulation_type_and_level(kb, without):
    settings, project = without
    unit = unit_of(project, HOLIDAY)  # K5 answered: vapaaAjanAsumisenAlue
    unit = copy.deepcopy(unit)
    unit.proposal.letter_code = None
    project = copy.deepcopy(project)
    project.units = [unit if u.id == unit.id else u for u in project.units]
    suggestion = plan.suggest_letter_code(kb, project, unit, settings)
    assert suggestion == plan.LetterCodeSuggestion(
        "RA", "liite4", "liite 4, rivi 25 (Vapaa-ajan asumisen alue)"
    )


@pytest.mark.parametrize(
    "heading, code",
    [
        (MIXED, "A/V"),
        ("KESKUSTATOIMINTOJEN JA VIRKISTYKSEN SEKOITTUNUT ALUE", "C/V"),
        ("PALVELUJEN JA TYÖPAIKKOJEN SEKOITTUNUT ALUE TAI KOHDE", "P/TP"),
    ],
)
def test_mixed_use_suggestion_combines_the_main_uses(kb, without, heading, code):
    """A mixed-use area: the annex 4 codes of its main uses joined with a slash, in order."""
    settings, project = without
    suggestion = plan.suggest_letter_code(kb, project, unit_of(project, heading), settings)
    assert (suggestion.code, suggestion.source) == (code, "liite4")
    assert suggestion.basis.startswith("liite 4, rivit ")
    assert "yhdistetty kauttaviivalla" in suggestion.basis


def test_annex_row_of_the_same_geometry_is_preferred(kb):
    row = plan.annex_letter_code_row(kb, "yleiskaava", "vapaaAjanAsumisenAlue", ["piste"])
    assert (row["kirjaintunnus"], row["rivi"]) == ("RA", 102)
    assert plan.annex_letter_code_row(kb, "yleiskaava", "vapaaAjanAsumisenAlue", ["alue"])["rivi"] == 25
    assert plan.annex_letter_code_row(kb, "yleiskaava", "eiTallaistaKoodia", ["alue"]) is None


def test_suggestion_order(kb, without):
    settings, project = without
    project = copy.deepcopy(project)
    unit = unit_of(project, MIXED)
    annex = plan.suggest_letter_code(kb, project, unit, settings)
    assert annex is not None and annex.source == "liite4" and annex.code == "A/V"

    approved = [
        {
            "lahde": {"otsikko": MIXED.lower(), "kaavataso": "yleiskaava"},
            "hyvaksytty": {"paivamaara": "2027-01-15", "hyvaksyja": "yleiskaavoitus"},
            "ryhma": {"kirjaintunnus": "A/V-h"},
        }
    ]
    kb_approved = dataclasses.replace(kb, approved=approved)
    found = plan.suggest_letter_code(kb_approved, project, unit, settings)
    assert found == plan.LetterCodeSuggestion(
        "A/V-h", "hyvaksytty", "hyväksytty muunnos (2027-01-15, yleiskaavoitus)"
    )

    imported = {plan.fold_key(MIXED): "A/V-t"}  # H4 (not yet): a place only
    found = plan.suggest_letter_code(kb_approved, project, unit, settings, imported=imported)
    assert (found.code, found.source, found.basis) == ("A/V-t", "asetukset", "tuodut asetukset")

    given = copy.deepcopy(settings)
    plan.set_letter_codes(given, {MIXED: "A/V"})
    found = plan.suggest_letter_code(kb_approved, project, unit, given, imported=imported)
    assert (found.code, found.source) == ("A/V", "projekti")
    assert "aiemmin tässä projektissa" in found.basis

    # another group of the same title with a code in this project
    other = copy.deepcopy(unit)
    other.id, other.proposal.letter_code = "u999", "A/V-2"
    project.units.append(other)
    found = plan.suggest_letter_code(kb_approved, project, unit, settings, imported=imported)
    assert (found.code, found.source) == ("A/V-2", "projekti") and "u999" in found.basis


def test_approved_of_another_level_is_not_suggested(kb, without):
    settings, project = without
    unit = unit_of(project, MIXED)
    approved = [{"lahde": {"otsikko": MIXED, "kaavataso": "asemakaava"}, "ryhma": {"kirjaintunnus": "X"}}]
    found = plan.suggest_letter_code(dataclasses.replace(kb, approved=approved), project, unit, settings)
    assert found is None or found.source == "liite4"


def test_suggestion_is_not_saved(kb, without):
    settings, project = without
    before = dict(settings.letter_codes)
    view = plan.letter_code_view(kb, project, unit_of(project, MIXED), settings)
    assert settings.letter_codes == before
    assert view.missing and view.message == plan.LETTER_CODE_MISSING
    assert view.message == "Kirjaintunnus puuttuu (Ryhti vaatii sen). Anna se tähän."
    assert view.value == view.suggestion.code and view.code == ""
    assert view.suggestion.basis in view.basis and "Tallenna" in view.basis


def test_view_of_a_group_with_a_code(kb, without):
    settings, project = without
    view = plan.letter_code_view(kb, project, unit_of(project, "ASUMISEN ALUE"), settings)
    assert not view.missing and view.message == "" and view.code == view.value == "A"


def test_view_of_an_optional_group(kb, without):
    settings, project = without
    view = plan.letter_code_view(kb, project, unit_of(project, "VALTAKUNNALLINEN PÄÄVÄYLÄ"), settings)
    assert not view.missing and view.message == "" and "valinnainen" in view.basis


# -- one place to save: letter_codes ------------------------------------------------------------


def test_saved_code_applies_to_every_group_of_the_title(kb, yaml_settings, data, without):
    settings, _ = without
    settings = copy.deepcopy(settings)
    heading = "KESKUSTATOIMINTOJEN JA VIRKISTYKSEN SEKOITTUNUT ALUE"  # two groups
    assert plan.save_letter_code(settings, heading, " C/V ") == "C/V"
    assert settings.letter_codes == {plan.fold_key(heading): "C/V"}
    project = plan.build(kb, settings, data, decisions=list(yaml_settings.decisions)).project
    codes = [u.proposal.letter_code for u in project.units if u.heading == heading and not u.duplicates_of]
    assert codes == ["C/V", "C/V"]
    assert plan.missing_letter_code_count(project) == 2
    status = plan.letter_code_status(heading, "C/V", project=project, rerun=True)
    assert status == (
        f"Kirjaintunnus tallennettu: {heading} → C/V. Muunnos ajettu, kirjaintunnus puuttuu vielä 2 ryhmältä."
    )


def test_given_code_replaces_the_conversion_code(kb, yaml_settings, data):
    settings, project = build(kb, yaml_settings, data, {HOLIDAY: "RA-1"})
    assert unit_of(project, HOLIDAY).proposal.letter_code == "RA-1"


def test_status_texts(without):
    _, project = without
    done = copy.deepcopy(project)
    for unit in done.units:
        if plan.needs_letter_code(unit):
            unit.proposal.letter_code = "X"
    assert plan.letter_code_status("A", "B", project=done, rerun=True).endswith(
        "Muunnos ajettu, kaikilla ryhmillä, joilta Ryhti vaatii kirjaintunnuksen, on se."
    )
    assert plan.letter_code_status(MIXED, "", project=done, rerun=True).startswith(
        f"Kirjaintunnus poistettu: {MIXED}."
    )
    assert "Aja uudelleen ratkaisuin" in plan.letter_code_status(MIXED, "A/V", rerun=False)


def test_ehdotus_save_follows_the_h2_rule():
    assert workflow.rerun_after_decision(workflow.RunSettings(provider="claude", plan=True))


def test_muokkaa_code_goes_to_letter_codes(kb, yaml_settings, data, without):
    settings, project = without
    settings, project = copy.deepcopy(settings), copy.deepcopy(project)
    unit = unit_of(project, MIXED)
    before = unit.proposal.letter_code
    draft = editor.start(project, unit)
    editor.set_letter_code(draft, "A/V")
    editor.save(kb, project, unit, draft)
    assert plan.record_edited_letter_code(project, settings, unit, before)
    assert settings.letter_codes == {plan.fold_key(MIXED): "A/V"}
    # a save that does not change the code does not touch letter_codes
    assert not plan.record_edited_letter_code(project, settings, unit, "A/V")
    # converted again: the version and letter_codes agree, and the table shows the code
    versions = list(project.versions)
    again = plan.build(kb, settings, data, decisions=list(yaml_settings.decisions), versions=versions).project
    assert unit_of(again, MIXED).proposal.letter_code == "A/V"
    row = next(r for r in plan.letter_code_rows(again, settings) if r.heading == MIXED)
    assert row.code == "A/V"
    # later the table changes it: letter_codes decides, also over the version
    plan.set_letter_codes(settings, {MIXED: "A/V-1"})
    again = plan.build(kb, settings, data, decisions=list(yaml_settings.decisions), versions=versions).project
    assert unit_of(again, MIXED).proposal.letter_code == "A/V-1"


def test_muokkaa_code_for_every_group_or_this_group_only(kb, yaml_settings, data, without):
    """ADR-0030 K-6 a: *kaikille ryhmille, joilla on sama otsikko* or *vain tälle ryhmälle*."""
    settings, project = without
    settings, project = copy.deepcopy(settings), copy.deepcopy(project)
    plan.set_letter_codes(settings, {MIXED: "A/V"})
    unit = unit_of(project, MIXED)
    draft = editor.start(project, unit)
    editor.set_letter_code(draft, "A/V-2")
    editor.save(kb, project, unit, draft)
    # this group only: the title's code stays, the version is the group's own
    assert not plan.record_group_letter_code(project, settings, unit, only_this_group=True)
    assert settings.letter_codes == {plan.fold_key(MIXED): "A/V"}
    assert plan.own_letter_code(project, unit)
    versions = list(project.versions)
    again = plan.build(kb, settings, data, decisions=list(yaml_settings.decisions), versions=versions).project
    assert unit_of(again, MIXED).proposal.letter_code == "A/V-2"  # its own code over the title's
    # saved and opened: the choice is in the user's version (format 14)
    reopened = ConversionProject.from_json(again.to_json())
    assert plan.own_letter_code(reopened, unit_of(reopened, MIXED))
    # every group of the title: into letter_codes, no longer its own
    assert plan.record_group_letter_code(again, settings, unit_of(again, MIXED), only_this_group=False)
    assert settings.letter_codes == {plan.fold_key(MIXED): "A/V-2"}
    assert not plan.own_letter_code(again, unit_of(again, MIXED))


def test_use_suggestions_fills_only_empty(kb, without):
    settings, project = without
    suggestions = plan.letter_code_suggestions(kb, project, settings)
    assert suggestions[MIXED].source == "liite4"
    table = {MIXED: "", "PALVELUJEN JA TYÖPAIKKOJEN SEKOITTUNUT ALUE TAI KOHDE": "P/TP", "EI EHDOTUSTA": ""}
    filled = plan.fill_empty_letter_codes(table, suggestions)
    assert filled[MIXED] == suggestions[MIXED].code
    assert filled["PALVELUJEN JA TYÖPAIKKOJEN SEKOITTUNUT ALUE TAI KOHDE"] == "P/TP"
    assert filled["EI EHDOTUSTA"] == ""
    assert settings.letter_codes == {}  # not saved


def test_use_all_suggestions_shows_them_first(kb, without):
    """*Käytä kaikkia ehdotuksia…*: only the titles without a code that have a suggestion, shown
    with their basis before they are saved for every group of the title."""
    settings, project = without
    suggestions = plan.letter_code_suggestions(kb, project, settings)
    services = "PALVELUJEN JA TYÖPAIKKOJEN SEKOITTUNUT ALUE TAI KOHDE"
    table = {MIXED: "", services: "P/TP", "EI EHDOTUSTA": ""}
    chosen = plan.suggestions_to_save(table, suggestions)
    assert list(chosen) == [MIXED]
    question = plan.suggestions_question(chosen)
    assert f"• {MIXED} → {suggestions[MIXED].code} ({suggestions[MIXED].basis})" in question
    assert "kaikkia saman otsikon ryhmiä" in question
    assert plan.suggestions_to_save({services: "P/TP"}, suggestions) == {}


# -- the text conversion is as before -------------------------------------------------------------


def test_text_conversion_has_no_letter_code_row(kb):
    request = workflow.ConversionRequest(heading="LOMA-ASUNTOALUE", text="Alue on lomarakentamista varten.")
    project = workflow.rule_based(kb, request)
    unit = project.units[0]
    assert plan.letter_code_view(kb, project, unit, plan.PlanSettings(None)) is None
    settings = plan.PlanSettings(None)
    assert not plan.record_edited_letter_code(project, settings, unit, None)
    assert settings.letter_codes == {}
    assert plan.missing_letter_code_count(project) == 0


# -- an older plan project opens with its codes -----------------------------------------------------


def test_old_plan_project_keeps_its_codes(kb, yaml_settings, data, tmp_path):
    settings, project = build(kb, yaml_settings, data, yaml_settings.letter_codes)
    saved = plan.project_for_saving(project, settings, list(yaml_settings.decisions))
    raw = saved.to_dict()
    raw["format_version"] = 7  # 0.7.3 wrote the same format
    opened = ConversionProject.from_dict(copy.deepcopy(raw))
    again = plan.settings_from_project(opened)
    assert again.letter_codes == {plan.fold_key(k): v for k, v in yaml_settings.letter_codes.items()}
    assert plan.missing_letter_code_count(opened) == 0
    rebuilt = plan.build(kb, again, data, decisions=list(yaml_settings.decisions)).project
    assert unit_of(rebuilt, MIXED).proposal.letter_code == "A/V"
