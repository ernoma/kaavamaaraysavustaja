"""Theme projects merged into one plan (ADR-0028 part T3, ``core/merge.py``, ``kma kaava yhdista``).

The theme projects are made of the synthetic multi-theme data (``tests/data/teemat/``): A has
Kaupunkirakenne and Viherverkko, B Liikennejärjestelmä (another plan number) and C Viherverkko and
Liikennejärjestelmä (the same theme as A)."""

import copy
import json
import os
import time

import pytest

from kaavamaaraysavustaja import cli
from kaavamaaraysavustaja.core import merge, plan
from kaavamaaraysavustaja.core import versions as versions_log
from kaavamaaraysavustaja.core.model import FORMAT_VERSION, ConversionProject, Decision
from kaavamaaraysavustaja.exporters import ryhti_plan

DATA = "tests/data/teemat"
SETTINGS = f"{DATA}/teemat_asetukset.yaml"


def settings_of(root, name):
    return plan.load_settings(root / DATA / "projektit" / f"projekti_{name}_asetukset.yaml")


def build(kb, root, name, versions=None):
    settings = settings_of(root, name)
    return plan.build(kb, settings, plan.read_sources(settings), versions=versions)


def canonical(data) -> str:
    return json.dumps(data, sort_keys=True, ensure_ascii=False)


@pytest.fixture(scope="module")
def single(kb, root):
    settings = plan.load_settings(root / SETTINGS)
    return plan.build(kb, settings, plan.read_sources(settings)).project


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("teemaprojektit")


@pytest.fixture(scope="module")
def paths(kb, root, folder):
    out = {}
    for name in ("a", "b", "c"):
        path = folder / f"projekti_{name}.kma.json"
        build(kb, root, name).project.save(path)
        out[name] = path
    # The same save time: the defaults of the cards (the latest saved) do not depend on whether
    # the saving crossed a second.
    stamp = out["a"].stat().st_mtime
    for path in out.values():
        os.utime(path, (stamp, stamp))
    return out


@pytest.fixture(scope="module")
def merger_settings(root):
    return plan.settings_from_yaml(root / SETTINGS)


def merged(kb, paths, settings=None, **extra):
    items = merge.load_theme_projects(paths)
    if settings is not None:
        extra.setdefault("plan_values_given", settings.plan)
        extra.setdefault("decisions", settings.decisions)
        extra.setdefault("letter_codes", settings.letter_codes)
        extra.setdefault("theme_order", [t.name for t in settings.source.themes])
    return merge.merge_projects(kb, items, **extra)


def shared_unit(project_b, project_a):
    """A group of B (an area reservation on Liikennejärjestelmä's layer) that A has too."""
    keys_a = set(merge.unit_keys(project_a).values())
    keys_b = merge.unit_keys(project_b)
    return next(
        u
        for u in project_b.units
        if keys_b.get(u.id) in keys_a and keys_b[u.id][0] == "aluevaraus" and u.proposal
    )


def edited_version(unit, letter_code="LX"):
    proposal = copy.deepcopy(unit.proposal)
    proposal.letter_code = letter_code
    return versions_log.from_proposal(unit, proposal, assistant=unit.proposal, changes=["kirjaintunnus"])


# --------------------------------------------------------------------------------------
# The theme projects as saved


def test_theme_projects_are_marked_and_keep_what_merging_needs(kb, root, paths):
    project = ConversionProject.load(paths["a"])
    source = project.plan_source
    assert project.format_version == FORMAT_VERSION == 13
    assert source.theme_project
    assert set(source.theme_boundaries) == {"Kaupunkirakenne", "Viherverkko"}
    assert source.theme_boundaries["Viherverkko"].general_text
    with_copies = [f for f in project.features if f.copies]
    assert with_copies and all(c.geometry is None for f in with_copies for c in f.copies)  # exact copies


def test_saved_objects_are_the_source_features(kb, root, paths):
    """The objects and copies of a project are the features read from its layers (K-18)."""
    settings = settings_of(root, "a")
    data = plan.read_sources(settings)
    project = ConversionProject.load(paths["a"])
    saved = merge.source_features(project)
    key = lambda f: (f.layer, str(f.fid))  # noqa: E731
    assert sorted(map(key, saved)) == sorted(map(key, data.features))
    read = {key(f): f for f in data.features}
    for feature in saved:
        source = read[key(feature)]
        assert (feature.theme, feature.feature_type, feature.geometry) == (
            source.theme,
            source.feature_type,
            source.geometry,
        )
        assert plan.fold_key(feature.title) == plan.fold_key(source.title)
        assert plan.fold_key(feature.text) == plan.fold_key(source.text)


# --------------------------------------------------------------------------------------
# Merging: the same keys and Ryhti JSON as one project (K-20), the order does not matter


def test_merged_plan_is_the_plan_made_in_one_project(kb, paths, single, merger_settings):
    result = merged(kb, [paths["a"], paths["b"]], merger_settings)
    project = result.project
    assert canonical(ryhti_plan.plan_json(kb, project)) == canonical(ryhti_plan.plan_json(kb, single))
    assert project.plan.key == single.plan.key
    assert [f.key for f in project.features] == [f.key for f in single.features]
    assert not result.questions
    assert [m.themes for m in project.plan_source.merged_from] == [
        ["Kaupunkirakenne", "Viherverkko"],
        ["Liikennejärjestelmä"],
    ]
    assert all(len(m.sha256) == 64 and m.saved for m in project.plan_source.merged_from)
    assert not project.plan_source.theme_project


def test_order_of_projects_does_not_matter(kb, paths, single):
    one = merged(kb, [paths["a"], paths["b"]]).project
    other = merged(kb, [paths["b"], paths["a"]]).project
    assert canonical(ryhti_plan.plan_json(kb, one)) == canonical(ryhti_plan.plan_json(kb, other))
    # Without the merger's settings: the main theme's project gives the plan information.
    assert one.plan.number == single.plan.number
    assert canonical(ryhti_plan.plan_json(kb, one)) == canonical(ryhti_plan.plan_json(kb, single))


def test_differences_are_shown_not_prevented(kb, paths):
    """K-15 b: another plan number is told to the merger."""
    result = merged(kb, [paths["a"], paths["b"]])
    assert any("kaavanumero" in n and "999" in n for n in result.check.notes)
    assert any(
        r.file == "projekti_b.kma.json" and r.themes == "Liikennejärjestelmä" for r in result.check.rows
    )
    report = plan.plan_report(kb, result.project)
    assert "## Teemaprojektit ja yhdistäminen" in report and "projekti_b.kma.json" in report


def test_same_theme_in_two_projects_is_asked(kb, paths, single, merger_settings):
    result = merged(kb, [paths["a"], paths["c"]])
    (question,) = [q for q in result.questions if q.kind == merge.MERGE_THEME]
    assert question.id == "KT-Viherverkko" and question.answer is None
    assert {o.id for o in question.options} == {"projekti_a.kma.json", "projekti_c.kma.json"}
    # The answer by title (as in a settings file): A's Viherverkko → the plan of one project.
    choice = Decision("", "", "projekti_a.kma.json", kind="KT", heading="Viherverkko")
    settings = copy.deepcopy(merger_settings)
    settings.decisions = [*settings.decisions, choice]
    chosen = merged(kb, [paths["c"], paths["a"]], settings)
    (answered,) = [q for q in chosen.questions if q.kind == merge.MERGE_THEME]
    assert answered.answer == "projekti_a.kma.json"
    assert canonical(ryhti_plan.plan_json(kb, chosen.project)) == canonical(ryhti_plan.plan_json(kb, single))
    assert any(d.kind == "KT" and d.option == "projekti_a.kma.json" for d in chosen.project.decisions)


# --------------------------------------------------------------------------------------
# Two conversions of the same regulation (K-16 b), and the update


@pytest.fixture(scope="module")
def edited_b(kb, root, folder, paths):
    a = ConversionProject.load(paths["a"])
    first = build(kb, root, "b").project
    unit = shared_unit(first, a)
    path = folder / "projekti_b_muokattu.kma.json"
    build(kb, root, "b", versions=[edited_version(unit)]).project.save(path)
    return path, unit.heading


def test_different_conversions_are_asked(kb, paths, edited_b):
    path, heading = edited_b
    result = merged(kb, [paths["a"], path])
    groups = [q for q in result.questions if q.kind == merge.MERGE_GROUP]
    (question,) = [q for q in groups if heading in q.question]
    assert question.question.startswith("Kaksi muunnosta samasta kaavamääräyksestä")
    assert question.recommendation == "projekti_a.kma.json"  # the main theme's project
    assert any("LX" in o.consequence and "käyttäjän versio" in o.consequence for o in question.options)
    unit = next(u for u in result.project.units if u.heading == heading and u.proposal)
    assert unit.proposal.letter_code != "LX"  # the default until the merger chooses


def answer(question, option):
    return Decision(question.id, "", option, by="yhdistaja", at="2026-12-16T10:00:00", kind=question.kind)


def test_choice_is_used_logged_and_kept_on_update(kb, paths, edited_b, folder):
    path, heading = edited_b
    first = merged(kb, [paths["a"], path])
    question = next(q for q in first.questions if heading in q.question)
    result = merged(kb, [paths["a"], path], decisions=[answer(question, path.name)])
    unit = next(u for u in result.project.units if u.heading == heading and u.proposal)
    assert unit.proposal.letter_code == "LX"
    assert unit.proposal.status == "muokattu"
    logged = [d for d in result.project.decisions if d.kind == "KY"]
    assert [d.option for d in logged] == [path.name]
    saved = folder / "yhdistetty.kma.json"
    result.project.save(saved)
    reopened = ConversionProject.load(saved)
    assert [q.answer for q in reopened.plan_source.merge_questions if q.kind == "KY"] == [path.name]
    # *Päivitä yhdistelmä*: B saved again (unchanged conversions) → the choice stays.
    time.sleep(0.01)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["provenance"][0]["at"] = "2026-12-16T11:00:00+00:00"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    assert merge.changed_projects(reopened) == [path.name]
    updated = merge.update_merge(kb, reopened)
    assert updated.changed == [path.name] and not updated.stale
    unit = next(u for u in updated.project.units if u.heading == heading and u.proposal)
    assert unit.proposal.letter_code == "LX"
    assert [q.answer for q in updated.questions if q.kind == "KY"] == [path.name]


def test_changed_conversion_is_asked_again(kb, root, paths, folder):
    a = ConversionProject.load(paths["a"])
    first = build(kb, root, "b").project
    unit = shared_unit(first, a)
    path = folder / "projekti_b_vaihtuva.kma.json"
    build(kb, root, "b", versions=[edited_version(unit, "LY")]).project.save(path)
    result = merged(kb, [paths["a"], path])
    question = next(q for q in result.questions if unit.heading in q.question)
    chosen = merged(kb, [paths["a"], path], decisions=[answer(question, path.name)])
    saved = folder / "yhdistetty_vaihtuva.kma.json"
    chosen.project.save(saved)
    build(kb, root, "b", versions=[edited_version(unit, "LZ")]).project.save(path)  # another conversion
    updated = merge.update_merge(kb, ConversionProject.load(saved))
    again = next(q for q in updated.questions if unit.heading in q.question)
    assert again.answer is None and again.id != question.id
    assert updated.stale


def test_merger_own_decisions_stay_on_update(kb, paths, folder):
    result = merged(kb, [paths["a"], paths["b"]])
    project = result.project
    own = Decision("", "", "koodi:virkistysalue", kind="K5", heading="OMA OTSIKKO", at="2026-12-16T12:00:00")
    project.decisions.append(own)
    decisions, _ = merge.merger_own(project)
    assert own in decisions
    assert all(d.kind in merge.MERGE_KINDS or d is own for d in decisions)


# --------------------------------------------------------------------------------------
# Older projects, the plan without layers, the theme extract and the command line


def test_old_project_opens_and_merges(kb, paths, folder, single, merger_settings):
    """A theme project of format 10 (0.11.x): no theme boundaries or copy geometries."""
    data = json.loads(paths["b"].read_text(encoding="utf-8"))
    data["format_version"] = 10
    for key in ("theme_boundaries", "theme_project", "merge_questions", "merge_inputs"):
        data["plan_source"].pop(key)
    for feature in data["features"]:
        feature.pop("source_unit_id")
        for item in feature["copies"]:
            for key in ("geometry", "name", "description", "source_unit_id"):
                item.pop(key)
    path = folder / "projekti_b_vanha.kma.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    old = ConversionProject.load(path)
    assert old.format_version == 10 and old.plan_source.theme_boundaries == {}
    result = merged(kb, [paths["a"], path], merger_settings)
    assert any("vanhemmalla versiolla" in n for n in result.check.notes)
    assert canonical(ryhti_plan.plan_json(kb, result.project)) == canonical(ryhti_plan.plan_json(kb, single))


def test_rebuild_without_layers(kb, paths, merger_settings):
    """A merged plan converts again from its saved objects (K-18)."""
    project = merged(kb, [paths["a"], paths["b"]], merger_settings).project
    settings = plan.settings_from_project(project)
    again = merge.rebuild(
        kb, project, settings, decisions=list(project.decisions), versions=list(project.versions)
    )
    assert canonical(ryhti_plan.plan_json(kb, again.project)) == canonical(ryhti_plan.plan_json(kb, project))
    assert again.project.plan_source.merged_from == project.plan_source.merged_from


def test_theme_project_export_is_a_theme_extract(kb, root, tmp_path):
    project = build(kb, root, "b").project
    assert plan.suggested_plan_stem(project).endswith("_teema")
    written = plan.export_plan(kb, project, tmp_path, "liikenne")
    assert written.paths["ryhti"].name == "liikenne_teema.ryhti.json"
    assert "**Teeman Ryhti-JSON**" in written.paths["markdown"].read_text(encoding="utf-8")
    assert "Ryhti-JSON tarkistukseen" in plan.theme_extract_text(project)
    assert plan.theme_extract_text(None) == ""


def test_settings_file_keeps_the_theme_project_mark(root, tmp_path):
    settings = settings_of(root, "b")
    text = plan.settings_to_yaml(settings, [], {}, tmp_path / "b.yaml")
    assert "teemaprojekti: true" in text


def test_kma_kaava_yhdista(root, paths, tmp_path, capsys, single, kb):
    code = cli.main(
        [
            "kaava",
            "yhdista",
            str(paths["b"]),
            str(paths["a"]),
            "--ulos",
            str(tmp_path),
            "--asetukset",
            str(root / SETTINGS),
        ]
    )
    out = capsys.readouterr().out
    assert code == cli.EXIT_OK, out
    assert "Teemaprojekteja 2" in out and "kaavanumero" in out
    (written,) = list(tmp_path.glob("*.ryhti.json"))
    assert plan.THEME_EXTRACT_SUFFIX not in written.name
    assert canonical(json.loads(written.read_text(encoding="utf-8"))) == canonical(
        ryhti_plan.plan_json(kb, single)
    )


def test_kma_kaava_yhdista_errors(paths, tmp_path, capsys):
    assert cli.main(["kaava", "yhdista", str(tmp_path / "puuttuu.kma.json")]) == cli.EXIT_USAGE
    assert "ei löydy" in capsys.readouterr().out
    assert cli.main(["kaava", "yhdista", str(paths["a"]), str(paths["a"])]) == cli.EXIT_USAGE
    assert "kahdesti" in capsys.readouterr().out


def test_different_coordinate_systems_need_qgis(kb, paths, folder):
    data = json.loads(paths["b"].read_text(encoding="utf-8"))
    for feature in data["features"]:
        feature["srid"] = "3067"
    data["plan"]["srid"] = "3067"
    path = folder / "projekti_b_3067.kma.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(merge.MergeError, match="koordinaattijärjestelmissä"):
        merged(kb, [paths["a"], path])
    moved = merged(kb, [paths["a"], path], transform=lambda geometry, a, b: geometry, srid="3878")
    assert {f.srid for f in moved.project.features} == {"3878"}


def test_unconverted_project_is_refused(kb, root, tmp_path):
    settings = settings_of(root, "b")
    project = plan.unconverted_project(kb, settings, [], {})
    path = tmp_path / "keskenerainen.kma.json"
    project.save(path)
    with pytest.raises(merge.MergeError, match="ei ole muunnettu"):
        merge.load_theme_project(path)


def test_saved_time_is_the_file_time(paths):
    item = merge.load_theme_project(paths["a"])
    assert item.saved.startswith(time.strftime("%Y-", time.localtime(os.path.getmtime(paths["a"]))))


# --------------------------------------------------------------------------------------
# The dock's helpers (plugin/plan_page.py)


def test_card_answer_is_a_decision_the_merge_uses(kb, paths, edited_b):
    path, heading = edited_b
    first = merged(kb, [paths["a"], path])
    question = next(q for q in first.questions if heading in q.question)
    decision = merge.answer_decision(question, path.name)
    assert (decision.kind, decision.heading, decision.option) == ("KY", heading, path.name)
    with pytest.raises(merge.MergeError):
        merge.answer_decision(question, "muu.kma.json")
    decisions = merge.with_answer([merge.answer_decision(question, "projekti_a.kma.json")], decision)
    assert [d.option for d in decisions] == [path.name]
    result = merged(kb, [paths["a"], path], decisions=decisions)
    assert [q.answer for q in result.questions if q.id == question.id] == [path.name]
    theme = merged(kb, [paths["a"], paths["c"]]).questions[0]
    assert merge.answer_decision(theme, "projekti_c.kma.json").heading == "Viherverkko"


def test_theme_table_and_plan_step_texts(kb, paths):
    project = merged(kb, [paths["a"], paths["c"]]).project
    files = merge.theme_files(project.plan_source)
    assert files["Kaupunkirakenne"] == "projekti_a.kma.json"
    assert files["Liikennejärjestelmä"] == "projekti_c.kma.json"
    assert files["Viherverkko"] == "projekti_a.kma.json"  # the default of the card KT
    text = merge.merged_text(project)
    assert "projekti_a.kma.json: Kaupunkirakenne, Viherverkko" in text
    assert "valitsematta 1" in text
    assert merge.update_text(project).startswith("Teemaprojektit ovat ennallaan")
    assert merge.merged_text(None) == "" and merge.theme_files(None) == {}


def test_stored_data_and_transform_without_layers(kb, paths):
    project = merged(kb, [paths["a"], paths["b"]]).project
    settings = plan.settings_from_project(project)
    data = merge.stored_data(project, settings)
    assert len(data.features) == sum(1 + len(f.copies) for f in project.features)
    moved = copy.deepcopy(project)
    merge.transform_project(moved, "3878", lambda g, a, b: g)
    assert moved.plan.srid == "3878" and moved.plan_source.plan["srid"] == "3878"
    assert {f.srid for f in moved.features} == {"3878"}
