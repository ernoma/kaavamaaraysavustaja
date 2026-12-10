"""The dock view *Kaava aineistosta* (ADR-0025, 4B): the logic behind the widgets, without QGIS."""

import copy
import json

import pytest

from kaavamaaraysavustaja.core import plan
from kaavamaaraysavustaja.core.model import FORMAT_VERSION, ConversionProject
from kaavamaaraysavustaja.exporters import ryhti_plan

SETTINGS = "tests/data/kaava_asetukset.yaml"
MIXED = "KESKUSTATOIMINTOJEN JA VIRKISTYKSEN SEKOITTUNUT ALUE"


@pytest.fixture(scope="module")
def yaml_settings(root):
    return plan.load_settings(root / SETTINGS)


def dock_settings(yaml_settings, kb, letter_codes=True, **plan_values):
    """As the dock makes them: layers and fields chosen, the plan form and the letter codes
    given for groups without one (the test choices of the settings file)."""
    values = {**plan.default_plan_settings(kb), "srid": "3878", "kaavalaji": "vaiheyleiskaava", **plan_values}
    codes = dict(yaml_settings.letter_codes) if letter_codes else {}
    return plan.PlanSettings(copy.deepcopy(yaml_settings.source), values, letter_codes=codes)


@pytest.fixture(scope="module")
def data(yaml_settings):
    return plan.read_sources(yaml_settings)


@pytest.fixture(scope="module")
def decisions(yaml_settings):
    """The test choices of the settings file (K5) as if answered in the dock."""
    return list(yaml_settings.decisions)


def build(kb, yaml_settings, data, decisions=(), letter_codes=True, **plan_values):
    settings = dock_settings(yaml_settings, kb, letter_codes, **plan_values)
    return settings, plan.build(kb, settings, data, decisions=list(decisions))


# --------------------------------------------------------------------------------------
# 4.1 Layers and fields


def test_guess_fields_and_feature_type():
    assert plan.guess_fields(
        ["fid_x", "kaavamaarays_otsikko", "kaavamaarays_teksti", "kirjaintunnus", "nimi"]
    ) == {
        "title": "kaavamaarays_otsikko",
        "text": "kaavamaarays_teksti",
        "letter_code": "kirjaintunnus",
    }  # no name by default (K-6)
    assert plan.guess_feature_type("alue", "kaava_aluevaraukset") == "aluevaraus"
    assert plan.guess_feature_type("alue", "kaava_taydentavat_aluekohteet") == "osa-alue"
    assert plan.guess_feature_type("viiva", "x") == "viiva"
    assert plan.guess_feature_type("piste", "x") == "piste"
    assert plan.feature_types_for("alue") == ["aluevaraus", "osa-alue"]
    assert plan.layer_geometry("MULTIPOLYGON") == "alue"


def test_prepare_layer_checks_fields_and_type():
    from kaavamaaraysavustaja.core.model import LayerSource

    warnings: list[str] = []
    layer = LayerSource(path="x.gpkg")
    plan.prepare_layer(layer, "kaava_taydentavat_aluekohteet", "alue", ["kaavamaarays_otsikko"], warnings)
    assert (layer.feature_type, layer.title_field, layer.layer) == (
        "osa-alue",
        "kaavamaarays_otsikko",
        "kaava_taydentavat_aluekohteet",
    )
    with pytest.raises(plan.PlanError, match="geometria"):
        plan.prepare_layer(LayerSource(path="x", feature_type="piste"), "t", "alue", ["otsikko"], [])
    with pytest.raises(plan.PlanError, match="kenttää puuttuu"):
        plan.prepare_layer(LayerSource(path="x", name_field="puuttuu"), "t", "alue", ["otsikko"], [])
    with pytest.raises(plan.PlanError, match="yksi kohde"):
        from kaavamaaraysavustaja.core.model import BoundarySource

        plan.check_boundary(BoundarySource(path="x"), "rajaus", "alue", [], 2)


# --------------------------------------------------------------------------------------
# 4.2 Regulations gathered


def test_group_rows_counts_and_near_same(data):
    grouping = plan.group_features(data.features)
    rows = plan.group_rows(grouping.units, grouping.features)
    assert sum(r.count for r in rows) == sum(1 for f in grouping.features if f.unit_id)
    assert {r.feature_type for r in rows} == {"aluevaraus", "osa-alue", "viiva", "piste"}
    mixed = [r for r in rows if r.title == MIXED]
    assert len(mixed) == 2 and all("lähes sama" in r.status for r in mixed)
    assert all(r.count == 1 for r in mixed)
    assert any("ei määräystekstiä" in r.status for r in rows)  # e.g. VESIALUE


def test_merge_question_shows_difference_and_defaults_to_separate(kb, yaml_settings, data):
    grouping = plan.group_features(data.features)
    views = plan.merge_views(grouping.units, grouping.features, [])
    view = next(v for v in views if v.heading == MIXED)
    assert view.chosen is None and view.question.recommendation == "erilliset"
    assert "[.]" in view.difference and "[]" in view.difference  # a missing full stop
    _, result = build(kb, yaml_settings, data)
    ids = {f.unit_id for f in result.project.features if plan.fold_key(f.title) == plan.fold_key(MIXED)}
    assert ids == {view.a.id, view.b.id}


def test_merge_decision_moves_features(kb, yaml_settings, data):
    grouping = plan.group_features(data.features)
    view = next(v for v in plan.merge_views(grouping.units, grouping.features, []) if v.heading == MIXED)
    decision = plan.merge_decision(view, "teksti_a")
    decisions = plan.add_merge_decision([], decision)
    decisions = plan.add_merge_decision(decisions, plan.merge_decision(view, "teksti_a"))
    assert len(decisions) == 1
    _, result = build(kb, yaml_settings, data, decisions)
    project = result.project
    mixed = [f for f in project.features if plan.fold_key(f.title) == plan.fold_key(MIXED)]
    assert len(mixed) == 2 and {f.unit_id for f in mixed} == {view.a.id}
    rows = {r.unit_id: r for r in plan.group_rows(project.units, project.features)}
    assert rows[view.b.id].count == 0 and "yhdistetty" in rows[view.b.id].status
    again = plan.merge_views(project.units, project.features, project.decisions)
    assert next(v for v in again if v.heading == MIXED).chosen == "teksti_a"
    assert plan.features_of(project.features, view.a.id)["kaava_aluevaraukset"] == sorted(
        f.fid for f in mixed
    )
    with pytest.raises(plan.PlanError):
        plan.merge_decision(view, "molemmat")


# --------------------------------------------------------------------------------------
# 4.3 Conversion and checks


def test_check_lines_by_severity_and_arho_apart(kb, yaml_settings, data, decisions):
    _, result = build(kb, yaml_settings, data, decisions)
    lines = plan.check_lines(kb, result.project)
    order = [plan.SEVERITY_ORDER.index(line.severity) for line in lines]
    assert order == sorted(order)
    arho = [line for line in lines if line.severity == "arho"]
    assert any(line.rule_id == "R-28" for line in arho)  # export in 3878, Arho assumes 3067
    assert plan.check_counts(lines)["virhe"] == 0
    html = plan.checks_html(lines)
    assert "Arho-huomiot" in html and "eivätkä estä vientiä" in html
    assert "Mikään ei estä vientiä" in plan.check_summary(lines)


def test_letter_codes_given_for_groups_without(kb, yaml_settings, data, decisions):
    settings, result = build(kb, yaml_settings, data, decisions, letter_codes=False)
    rows = plan.letter_code_rows(result.project, settings)
    titles = {r.heading for r in rows}
    assert "ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE" in titles
    plan.set_letter_codes(settings, {"ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE": "A/V"})
    again = plan.build(kb, settings, data, decisions=list(decisions))
    unit = next(u for u in again.project.units if u.heading == "ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE")
    assert unit.proposal.letter_code == "A/V"
    row = next(r for r in plan.letter_code_rows(again.project, settings) if r.heading == unit.heading)
    assert row.code == "A/V"  # still editable
    plan.set_letter_codes(settings, {unit.heading: ""})
    assert plan.fold_key(unit.heading) not in settings.letter_codes


# --------------------------------------------------------------------------------------
# 4.4 Plan information


def test_plan_form_from_data_and_defaults(kb, yaml_settings, data):
    settings = plan.PlanSettings(copy.deepcopy(yaml_settings.source), plan.default_plan_settings(kb))
    form = plan.plan_form(kb, settings, data.boundary)
    assert form.name == "Eteläinen vaiheyleiskaava 2025-2029" and form.number == "yk053"
    names = dict(form.plan_types)
    assert names[form.suggested] == "Vaiheyleiskaava" and form.plan_type == form.suggested
    assert "Osayleiskaava" in names.values()
    assert ("yleiskaava", "Yleiskaava") in form.levels
    assert dict(form.lifecycles)[form.lifecycle] == "03 Valmistelu"
    assert dict(form.legal_effects)[form.legal_effect] == "1 Oikeusvaikutteinen"
    assert form.scale == 8000 and form.municipality == "837"
    assert form.srid == "3067" and ("3878", "EPSG:3878 ETRS-GK24") in form.srids
    assert form.description_default == "Eteläinen vaiheyleiskaava 2025-2029 (yk053)"
    asema = plan.plan_form(kb, plan.PlanSettings(settings.source, {"kaavataso": "asemakaava"}), data.boundary)
    assert asema.legal_effects == [] and asema.plan_types  # legal effect only for a master plan


def test_update_plan_info_keeps_keys_unless_number_changes(kb, yaml_settings, data, decisions):
    settings, result = build(kb, yaml_settings, data, decisions)
    project = result.project
    keys = [f.key for f in project.features]
    settings.plan.update(mittakaava=10000, nimi="Eteläinen vaiheyleiskaava 2025-2029", numero="yk053")
    assert plan.update_plan_info(kb, project, settings) is False
    assert project.plan.scale == 10000 and [f.key for f in project.features] == keys
    settings.plan["numero"] = "yk054"
    plan.update_plan_info(kb, project, settings)
    assert [f.key for f in project.features] != keys
    settings.plan["kaavataso"] = "asemakaava"
    settings.plan["kaavalaji"] = None
    with pytest.raises(plan.PlanError):  # no asemakaava type in a name *vaiheyleiskaava*
        plan.update_plan_info(kb, project, settings)


# --------------------------------------------------------------------------------------
# 4.6–4.7 Export, keys, coordinate system, validation; saving and opening


def test_same_data_gives_same_plan(kb, yaml_settings, data, decisions):
    _, first = build(kb, yaml_settings, data, decisions)
    _, second = build(kb, yaml_settings, data, decisions)
    assert ryhti_plan.plan_json(kb, first.project) == ryhti_plan.plan_json(kb, second.project)


def test_export_keeps_existing_files(kb, yaml_settings, data, decisions, tmp_path):
    _, result = build(kb, yaml_settings, data, decisions)
    project = result.project
    stem = plan.suggested_plan_stem(project)
    first = plan.export_plan(kb, project, tmp_path, stem)
    assert sorted(p.name for p in first.paths.values()) == sorted(
        [f"{stem}.kma.json", f"{stem}.ryhti.json", f"{stem}_raportti.md"]
    )
    assert plan.existing_plan_exports(tmp_path, stem)
    second = plan.export_plan(kb, project, tmp_path, stem)
    assert second.renamed and second.stem == f"{stem}_2"
    third = plan.export_plan(kb, project, tmp_path, stem, overwrite=True)
    assert third.stem == stem and third.replaced
    written = json.loads(first.paths["ryhti"].read_text(encoding="utf-8"))
    again = json.loads(second.paths["ryhti"].read_text(encoding="utf-8"))
    assert written["planKey"] == again["planKey"]
    report = first.paths["markdown"].read_text(encoding="utf-8")
    assert report.startswith("# Kaava: Eteläinen vaiheyleiskaava 2025-2029")


def test_replace_geometries(kb, yaml_settings, data, decisions):
    _, result = build(kb, yaml_settings, data, decisions)
    project = result.project
    moved = copy.deepcopy(data)
    for f in moved.features:
        f.srid = "3067"
    moved.boundary.srid = "3067"
    plan.replace_geometries(project, moved, "3067")
    assert project.plan.srid == "3067" and {f.srid for f in project.features} == {"3067"}
    assert project.plan_source.plan["srid"] == "3067"
    moved.features.pop()
    with pytest.raises(plan.PlanError, match="Aja muunnos uudelleen"):
        plan.replace_geometries(project, moved, "3067")


def test_validate_local(kb, yaml_settings, data, decisions):
    _, result = build(kb, yaml_settings, data, decisions)
    validation = plan.validate_local(kb, result.project)
    assert validation.ok, (validation.schema_errors, [x for x in validation.lines if x.severity == "virhe"])
    html = plan.validation_html(validation)
    assert "Plan" in html and "✖" not in html


def test_saved_project_reopens_in_the_same_state(kb, yaml_settings, data, decisions, tmp_path):
    settings, result = build(kb, yaml_settings, data, decisions)
    plan.set_letter_codes(settings, {MIXED: "C/V-1"})
    pending = list(decisions)
    saved = plan.project_for_saving(result.project, settings, pending)
    path = tmp_path / "kaava.kma.json"
    saved.save(path)
    assert json.loads(path.read_text(encoding="utf-8"))["format_version"] == FORMAT_VERSION == 7
    opened = ConversionProject.load(path)
    again = plan.settings_from_project(opened)
    assert again.letter_codes == settings.letter_codes and again.letter_codes[plan.fold_key(MIXED)] == "C/V-1"
    assert again.plan["srid"] == "3878" and again.plan["kaavalaji"] == "vaiheyleiskaava"
    assert [layer.feature_type for layer in again.source.layers] == [
        "aluevaraus",
        "osa-alue",
        "viiva",
        "piste",
    ]
    assert opened.decisions == pending
    assert opened.features == result.project.features
    with pytest.raises(plan.PlanError):
        plan.settings_from_project(ConversionProject())


def test_old_format_6_loads(kb, yaml_settings, data, decisions):
    _, result = build(kb, yaml_settings, data, decisions)
    raw = result.project.to_dict()
    raw["format_version"] = 6
    del raw["plan_source"]["plan"], raw["plan_source"]["letter_codes"]
    opened = ConversionProject.from_dict(raw)
    assert opened.plan_source.plan == {} and plan.settings_from_project(opened).plan["srid"] == "3878"
