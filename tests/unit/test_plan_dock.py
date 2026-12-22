"""The dock view *Kaava aineistosta* (ADR-0025, 4B): the logic behind the widgets, without QGIS."""

import copy
import json

import pytest

from kaavamaaraysavustaja.core import merge, plan, workflow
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
    assert dict(form.legal_effects)[form.legal_effect] == "1 Oikeusvaikutteinen yleiskaava"
    assert form.scale == 8000 and form.municipality == "837"
    assert form.srid == "3067" and ("3878", "EPSG:3878 ETRS-GK24") in form.srids
    assert form.description_default == "Eteläinen vaiheyleiskaava 2025-2029 (yk053)"
    asema = plan.plan_form(kb, plan.PlanSettings(settings.source, {"kaavataso": "asemakaava"}), data.boundary)
    assert asema.legal_effects == [] and asema.plan_types  # legal effect only for a master plan


def test_plan_name_from_the_themes_when_the_data_has_none(kb, root, yaml_settings, data):
    """T-56 (0.15.1): themes made by hand on real data had no boundary name field, and the theme
    project hides the name field (K-8): the conversion stopped at *Kaavan nimi puuttuu*. The name now
    comes from the themes, and the form shows it as the placeholder until the user writes one."""
    unnamed = copy.deepcopy(data)
    unnamed.boundary.name = None
    _, result = build(kb, yaml_settings, unnamed)
    assert result.project.plan.name == plan.UNNAMED_PLAN  # one-map data: an unnamed theme
    form = plan.plan_form(kb, dock_settings(yaml_settings, kb), unnamed.boundary)
    assert form.name == "" and form.name_default == plan.UNNAMED_PLAN
    assert plan.UNNAMED_PLAN in plan.default_name_hint(form.name_default)
    _, named = build(kb, yaml_settings, unnamed, nimi="Oma nimi")
    assert named.project.plan.name == "Oma nimi"  # the form wins
    # the default name is not the plan's: neither merged into the assembled plan nor compared
    assert merge.given_name(result.project) == "" and merge.plan_values(result.project)["name"] == ""
    assert merge.given_name(named.project) == "Oma nimi"
    theme_settings = plan.load_settings(root / "tests/data/teemat/teemat_asetukset.yaml")
    names = [t.name for t in plan.themes_of(theme_settings.source)]
    assert plan.default_plan_name(theme_settings.source) == ", ".join(names) and len(names) > 1
    assert plan.default_plan_name(None) == plan.UNNAMED_PLAN


def _schema_codes(kb, name):
    node = kb.load_schema()["$defs"]["Plan"]["properties"][name]
    return node.get("enum") or node["items"]["enum"]


@pytest.mark.parametrize(
    ("prop", "codelist"),
    [("lifeCycleStatus", "kaavaelinkaari"), ("legalEffectOfLocalMasterPlans", "oikeusvaik_YK")],
)
def test_every_schema_code_has_a_name_from_the_code_list(kb, yaml_settings, data, prop, codelist):
    """H5 (T-28): names and descriptions from the code list, not only for the confirmed codes."""
    settings = plan.PlanSettings(copy.deepcopy(yaml_settings.source), plan.default_plan_settings(kb))
    form = plan.plan_form(kb, settings, data.boundary)
    choices = form.lifecycles if codelist == "kaavaelinkaari" else form.legal_effects
    assert [uri for uri, _ in choices] == _schema_codes(kb, prop)  # Ryhti's schema decides what is allowed
    for uri, label in choices:
        code = kb.index.by_uri(uri)
        assert code is not None and code.codelist == codelist
        assert label == f"{code.value} {code.name['fi']}" and not label.startswith("koodi")
        assert form.hints[uri] == code.description["fi"]
    assert dict(form.lifecycles)[plan_uri("kaavaelinkaari", "04")] == "04 Kaavaehdotus"
    assert kb.codelist_version(codelist)  # the names come with the URI and the code list version
    assert codelist in form.code_sources and kb.codelist_version(codelist) in form.code_sources[codelist]
    assert form.code_conflicts == []  # draft oikeusvaik_YK/14 is not in the schema either: no conflict


def plan_uri(codelist, value):
    return f"http://uri.suomi.fi/codelist/rytj/{codelist}/code/{value}"


def test_schema_and_code_list_differences_are_conflicts():
    """A code the schema allows but the code list lacks or has retired, or a valid code the
    schema lacks, is a Ryhti–code list conflict (ADR-0024); a draft code outside the schema is not."""
    from kaavamaaraysavustaja.knowledge.codelists import CodelistIndex

    def code(value, status="VALID"):
        return {"uri": plan_uri("x", value), "name": {"fi": f"N{value}"}, "status": status}

    index = CodelistIndex(
        {
            "codelists": {
                "x": {
                    "version": "2024-01-01",
                    "codes": {
                        "1": code("1"),
                        "2": code("2", "RETIRED"),
                        "3": code("3"),
                        "4": code("4", "DRAFT"),
                    },
                }
            }
        }
    )
    schema = [plan_uri("x", v) for v in ("1", "2", "5")]
    choices, hints, conflicts = plan.schema_code_choices(index, "x", schema, {plan_uri("x", "5"): "Varalla"})
    assert choices == [(schema[0], "1 N1"), (schema[1], "2 N2"), (schema[2], "5 Varalla")]
    text = " ".join(conflicts)
    assert all(c.startswith("Ryhdin ja koodiston ristiriita") for c in conflicts) and len(conflicts) == 3
    assert "x/code/2" in text and "RETIRED" in text  # allowed by Ryhti, retired in the code list
    assert "x/code/5" in text  # allowed by Ryhti, missing from the code list
    assert "x/code/3" in text  # valid in the code list, not accepted by Ryhti
    assert "x/code/4" not in text  # a draft: neither accepts it yet
    # no code list in the knowledge base (an old one): the fallback names, no conflicts
    choices, _, conflicts = plan.schema_code_choices(index, "y", [plan_uri("y", "1")], {})
    assert choices == [(plan_uri("y", "1"), "koodi 1")] and conflicts == []


def test_old_project_opens_with_names(kb, yaml_settings, data, decisions, tmp_path):
    """A project saved before the code lists (codes only) opens and shows the names."""
    settings, result = build(kb, yaml_settings, data, decisions, elinkaari=plan_uri("kaavaelinkaari", "04"))
    raw = plan.project_for_saving(result.project, settings, list(decisions)).to_dict()
    path = tmp_path / "vanha.kma.json"
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    again = plan.settings_from_project(ConversionProject.load(path))
    form = plan.plan_form(kb, again, data.boundary)
    assert form.lifecycle == plan_uri("kaavaelinkaari", "04")
    assert dict(form.lifecycles)[form.lifecycle] == "04 Kaavaehdotus"
    assert dict(form.legal_effects)[form.legal_effect] == "1 Oikeusvaikutteinen yleiskaava"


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
    stem = plan.suggested_export_stem(project)
    assert stem == workflow.dated_stem(plan.suggested_plan_stem(project))  # the date first (ADR-0030)
    first = plan.export_plan(kb, project, tmp_path, stem)
    assert sorted(p.name for p in first.paths.values()) == sorted(
        [f"{stem}.ryhti.json", f"{stem}_raportti.md"]
    )
    assert not (tmp_path / f"{stem}.kma.json").exists()  # Tallenna saves the project (ADR-0030 3.11)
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
    assert json.loads(path.read_text(encoding="utf-8"))["format_version"] == FORMAT_VERSION == 16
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
