"""Kaavan kokoaminen (ADR-0029 parts R3 and R4, ``core/panels.py`` and ``core/recovery.py``): the
list of theme projects and its states, *Lisää kansiosta…*, the relative paths of a merged plan
(format 13), *Päivitä yhdistelmä* with the assembly's list, the plan of one author assembled as one
project, and the feedback to the theme projects (R4): the findings by the planners' sources, the
cards, the assembler's fixes and the feedback file. Theme projects A and B of the synthetic
multi-theme data (``tests/data/teemat/projektit/``)."""

import json
import shutil
from datetime import datetime

import pytest

from kaavamaaraysavustaja.core import merge, panels, plan, recovery
from kaavamaaraysavustaja.core.model import ConversionProject
from kaavamaaraysavustaja.exporters import ryhti_plan

DATA = "tests/data/teemat"


def build(kb, root, name):
    settings = plan.load_settings(root / DATA / "projektit" / f"projekti_{name}_asetukset.yaml")
    return plan.build(kb, settings, plan.read_sources(settings)).project


def hand_over(project, note="", changed_after=False):
    handover = panels.make_handover(
        [panels.ReadinessItem("tallennettu", panels.OK, "tallennettu", "Projekti on tallennettu.", 4)],
        note,
        tool_version="0.13.1",
        knowledge_version="TP",
        now=datetime(2026, 12, 17, 9, 40),
    )
    handover.changed_after = changed_after
    project.plan_source.handover = handover


def canonical(data) -> str:
    return json.dumps(data, sort_keys=True, ensure_ascii=False)


@pytest.fixture(scope="module")
def built(kb, root):
    return {name: build(kb, root, name) for name in ("a", "b")}


@pytest.fixture
def shared(tmp_path, built):
    """A shared folder with the handed-over theme projects A and B."""
    folder = tmp_path / "jaettu"
    folder.mkdir()
    paths = {}
    for name, project in built.items():
        hand_over(project, note=f"projekti {name}")
        path = folder / f"projekti_{name}.kma.json"
        recovery.save_project(project, path)
        project.plan_source.handover = None
        paths[name] = path
    return folder, paths


def merged_plan(kb, paths):
    return merge.merge_projects(kb, merge.load_theme_projects(paths)).project


# --------------------------------------------------------------------------------------
# The list and its states


def test_states_of_the_list(kb, shared, tmp_path):
    folder, paths = shared
    rows = panels.assembly_rows([paths["a"], paths["b"]], None, "Kaupunkirakenne")
    assert [r.state for r in rows] == [panels.NEW, panels.NEW]
    assert rows[0].themes == "★ Kaupunkirakenne, Viherverkko"
    assert rows[0].handed == "17.12.2026 klo 09.40" and rows[0].readiness == "✔ 1"
    assert "Muistiinpano: projekti a" in rows[0].tip and "muoto 16" in rows[0].tip
    merged = merged_plan(kb, [paths["a"], paths["b"]])
    assert [r.state for r in panels.assembly_rows([paths["a"], paths["b"]], merged)] == [panels.CURRENT] * 2
    assert "ajan tasalla" in panels.assembly_state_text(
        panels.assembly_rows(list(paths.values()), merged), merged
    )

    # B handed over again (another note): changed since the merge
    project_b = ConversionProject.load(paths["b"])
    hand_over(project_b, note="korjattu")
    recovery.save_project(project_b, paths["b"])
    assert panels.assembly_row(paths["b"], merged).state == panels.CHANGED
    # saved after the handover without a new one: unfinished
    project_b.plan_source.handover.changed_after = True
    recovery.save_project(project_b, paths["b"])
    assert panels.assembly_row(paths["b"], merged).state == panels.UNFINISHED
    # never handed over
    project_b.plan_source.handover = None
    recovery.save_project(project_b, paths["b"])
    assert panels.assembly_row(paths["b"], merged).state == panels.NOT_HANDED
    # missing and unreadable: the reason is in the tip, the list does not break
    paths["b"].unlink()
    row = panels.assembly_row(paths["b"], merged)
    assert row.state == panels.MISSING and "ei löydy" in row.tip.lower()
    paths["b"].write_text("{ rikki", encoding="utf-8")
    row = panels.assembly_row(paths["b"], merged)
    assert row.state == panels.UNREADABLE and "projekti_b.kma.json" in row.tip
    notes = panels.export_notes(panels.assembly_rows(list(paths.values()), merged), merged)
    assert notes and "projekti_b.kma.json (ei luettavissa)" in notes[0]


def test_unconverted_project_is_unreadable_with_its_reason(kb, tmp_path):
    from kaavamaaraysavustaja.core.model import PlanSource

    path = tmp_path / "kesken.kma.json"
    ConversionProject(plan_source=PlanSource()).save(path)
    row = panels.assembly_row(path, None)
    assert row.state == panels.UNREADABLE and "ei ole muunnettu" in row.tip


def test_add_from_folder_takes_the_theme_projects_only(kb, shared):
    folder, paths = shared
    merged = merged_plan(kb, list(paths.values()))
    recovery.save_project(merged, folder / "kaava.kokoaminen.kma.json")
    recovery.save_project(merged, folder / "yhdistetty.kma.json")
    ConversionProject().save(folder / "teksti.kma.json")
    (folder / "rikki.kma.json").write_text("ei json", encoding="utf-8")
    found, skipped = panels.theme_projects_in(folder)
    assert [p.name for p in found] == ["projekti_a.kma.json", "projekti_b.kma.json", "rikki.kma.json"]
    assert sorted(skipped) == [
        "kaava.kokoaminen.kma.json: koottu kaava",
        "teksti.kma.json: tekstimuunnos",
        "yhdistetty.kma.json: koottu kaava",
    ]
    listed, again = panels.added_paths([paths["a"]], found)
    assert len(listed) == 3 and again == ["projekti_a.kma.json"]


# --------------------------------------------------------------------------------------
# The merged plan's file: relative paths (format 13) and the QGIS project


def test_relative_paths_open_a_moved_shared_folder(kb, shared, tmp_path):
    folder, paths = shared
    merged = merged_plan(kb, list(paths.values()))
    plan_file = folder / "kokoaminen" / "kaava.kma.json"
    recovery.save_project(merged, plan_file)
    saved = json.loads(plan_file.read_text(encoding="utf-8"))
    assert [m["relative"] for m in saved["plan_source"]["merged_from"]] == [
        "../projekti_a.kma.json",
        "../projekti_b.kma.json",
    ]
    moved = tmp_path / "toinen_levy" / "jaettu"
    shutil.move(str(folder), str(moved))
    opened = recovery.load_project_file(moved / "kokoaminen" / "kaava.kma.json")
    files = [m.file for m in opened.plan_source.merged_from]
    assert files == [str((moved / n).resolve()) for n in ("projekti_a.kma.json", "projekti_b.kma.json")]
    assert merge.changed_projects(opened) == []


def test_assembly_has_its_own_file_next_to_the_qgis_project(tmp_path):
    qgs = tmp_path / "kaava.qgz"
    beside = recovery.sidecar_path(qgs, recovery.ASSEMBLY_KIND)
    assert beside.name == "kaava.kokoaminen.kma.json"
    assert recovery.sidecar_path(qgs).name == "kaava.kma.json"
    entries = recovery.qgis_entries(beside, qgs, recovery.QGIS_ASSEMBLY_KEY)
    assert entries == {recovery.QGIS_ASSEMBLY_KEY: "kaava.kokoaminen.kma.json"}
    beside.write_text("{}", encoding="utf-8")
    assert recovery.offered_sidecar("", qgs, recovery.ASSEMBLY_KIND) == beside
    assert recovery.offered_sidecar("", qgs) is None


# --------------------------------------------------------------------------------------
# Päivitä yhdistelmä with the assembly's list, and one author's plan


def test_update_merges_the_listed_projects(kb, shared):
    folder, paths = shared
    only_a = merged_plan(kb, [paths["a"]])
    both = merged_plan(kb, [paths["a"], paths["b"]])
    updated = merge.update_merge(kb, only_a, paths=[paths["a"], paths["b"]])
    assert updated.changed == ["projekti_b.kma.json"]
    assert canonical(ryhti_plan.plan_json(kb, updated.project)) == canonical(ryhti_plan.plan_json(kb, both))
    again = merge.update_merge(kb, updated.project, paths=[paths["a"]])
    assert [m.file for m in again.project.plan_source.merged_from] == [str(paths["a"])]
    with pytest.raises(merge.MergeError, match="poista ne luettelosta"):
        merge.update_merge(kb, both, paths=[folder / "puuttuu.kma.json"])


def test_one_author_plan_assembled_as_one_project(kb, root, tmp_path):
    """K-2 a: the whole plan made as one theme project and assembled alone is the same plan."""
    settings = plan.load_settings(root / "tests/data/kaava_asetukset.yaml")
    single = plan.build(kb, settings, plan.read_sources(settings)).project
    path = tmp_path / "koko_kaava.kma.json"
    recovery.save_project(single, path)
    assembled = merged_plan(kb, [path])
    assert panels.project_role(assembled) == panels.ASSEMBLY_ROLE
    assert canonical(ryhti_plan.plan_json(kb, assembled)) == canonical(ryhti_plan.plan_json(kb, single))


# --------------------------------------------------------------------------------------
# Palaute teemaprojekteille (part R4): the findings by theme project, the file next to it


def by_project(pairs):
    return {path.name: fb for path, fb in pairs}


def test_copy_on_two_projects_themes_goes_to_both(kb, shared):
    """The group SELVITYSALUE is on Kaupunkirakenne (A) and its copy on Liikennejärjestelmä (B):
    the rule result goes to both, each with its own features."""
    folder, paths = shared
    merged = merged_plan(kb, [paths["a"], paths["b"]])
    found = by_project(panels.feedback(kb, merged, plan_file="koottu.kma.json"))
    assert set(found) == {"projekti_a.kma.json", "projekti_b.kma.json"}
    rule = {
        name: [i for i in fb.items if i.kind == "saanto" and i.rule_id == "R-26"]
        for name, fb in found.items()
    }
    (item_a,), (item_b,) = rule["projekti_a.kma.json"], rule["projekti_b.kma.json"]
    assert [(t.theme, t.layer, t.fid) for t in item_a.features] == [
        ("Kaupunkirakenne", "kaupunkirakenne_aluevaraukset", 14)
    ]
    assert [(t.theme, t.layer, t.fid) for t in item_b.features] == [
        ("Liikennejärjestelmä", "liikenne_aluevaraukset", 2)
    ]
    assert item_a.group == "SELVITYSALUE" and item_a.severity == "varoitus"
    # the column Teemaprojekti of 4 Tarkistus
    line = next(line for line in plan.check_lines(kb, merged) if line.rule_id == "R-26")
    assert panels.line_projects(merged, line) == "projekti_a.kma.json, projekti_b.kma.json"
    fb = found["projekti_a.kma.json"]
    assert fb.plan_file == "koottu.kma.json" and fb.handover == "2026-12-17T09:40:00"
    assert "author" not in fb.to_json() and "tekija" not in fb.to_json()


def test_overlap_of_two_projects_goes_to_both(kb, shared):
    from kaavamaaraysavustaja.core import geometry

    folder, paths = shared
    merged = merged_plan(kb, [paths["a"], paths["b"]])
    a = next(f for f in merged.features if f.theme == "Kaupunkirakenne" and not f.copies)
    b = next(f for f in merged.features if f.theme == "Liikennejärjestelmä" and not f.copies)
    keys = {o.feature.key: o.key for o in geometry.export_objects(kb, merged)[0]}

    def compute(data):
        return [geometry.RawIssue("paallekkaisyydet", (keys[a.key], keys[b.key]), 12.5)]

    check = geometry.run_check(kb, merged, compute)
    (issue,) = [i for i in check.all_issues if i.rule_id == "R-33"]
    assert issue.features == (a.key, b.key)
    assert panels.issue_projects(merged, issue) == "projekti_a.kma.json, projekti_b.kma.json"
    found = by_project(panels.feedback(kb, merged, geometry_check=check))
    for name, feature in (("projekti_a.kma.json", a), ("projekti_b.kma.json", b)):
        (item,) = [i for i in found[name].items if i.kind == "geometria"]
        assert item.severity == "virhe" and "päällekkäin" in item.text
        assert [(t.layer, t.fid) for t in item.features] == [(feature.layer, feature.fid)]
    # a stale check is left out
    merged.features.remove(a)
    assert not [
        i
        for _, fb in panels.feedback(kb, merged, geometry_check=check)
        for i in fb.items
        if i.kind == "geometria"
    ]


def edited_b(kb, root, folder, paths):
    """B with a user's version of a group A has too: the card *Kaksi muunnosta…*."""
    import copy as copy_module

    from kaavamaaraysavustaja.core import versions as versions_log

    a = ConversionProject.load(paths["a"])
    settings = plan.load_settings(root / DATA / "projektit" / "projekti_b_asetukset.yaml")
    first = plan.build(kb, settings, plan.read_sources(settings)).project
    keys_a = set(merge.unit_keys(a).values())
    keys_b = merge.unit_keys(first)
    unit = next(
        u
        for u in first.units
        if keys_b.get(u.id) in keys_a and keys_b[u.id][0] == "aluevaraus" and u.proposal
    )
    proposal = copy_module.deepcopy(unit.proposal)
    proposal.letter_code = "LX"
    version = versions_log.from_proposal(unit, proposal, assistant=unit.proposal, changes=["kirjaintunnus"])
    project = plan.build(kb, settings, plan.read_sources(settings), versions=[version]).project
    hand_over(project)
    recovery.save_project(project, paths["b"])
    return unit.heading


def test_card_of_another_projects_conversion_goes_to_the_other(kb, root, shared):
    folder, paths = shared
    heading = edited_b(kb, root, folder, paths)
    result = merge.merge_projects(kb, merge.load_theme_projects([paths["a"], paths["b"]]))
    question = next(q for q in result.questions if q.kind == merge.MERGE_GROUP and heading in q.question)
    assert question.recommendation == "projekti_a.kma.json"
    found = by_project(panels.feedback(kb, result.project))
    (card,) = [i for i in found["projekti_b.kma.json"].items if i.kind == "kortti"]
    assert "ei ole vielä valinnut" in card.text and "projekti_a.kma.json" in card.text
    assert card.features and all(t.theme == "Liikennejärjestelmä" for t in card.features)
    assert not [i for i in found["projekti_a.kma.json"].items if i.kind == "kortti"]
    # the assembler chooses B: A is told to check its conversion
    choice = merge.answer_decision(question, "projekti_b.kma.json")
    chosen = merge.merge_projects(kb, merge.load_theme_projects([paths["a"], paths["b"]]), decisions=[choice])
    found = by_project(panels.feedback(kb, chosen.project))
    (card,) = [i for i in found["projekti_a.kma.json"].items if i.kind == "kortti"]
    assert card.text.startswith("Kokoaja valitsi") and "projekti_b.kma.json" in card.text
    assert card.features and all(t.theme in ("Kaupunkirakenne", "Viherverkko") for t in card.features)
    assert not [i for i in found["projekti_b.kma.json"].items if i.kind == "kortti"]


def test_assemblers_fixes_go_to_the_projects_of_the_group(kb, shared):
    """K-4 b: *Korjaa kokoajana* (a user's version in the assembled plan) and a letter code the
    assembler gave go to the projects whose objects the group has."""
    import copy as copy_module

    from kaavamaaraysavustaja.core import versions as versions_log

    folder, paths = shared
    items = merge.load_theme_projects([paths["a"], paths["b"]])
    first = merge.merge_projects(kb, items).project
    feature = next(f for f in first.features if f.theme == "Viherverkko" and not f.copies)
    unit = first.unit(feature.unit_id)
    proposal = copy_module.deepcopy(unit.proposal)
    proposal.letter_code = "KX"
    version = versions_log.from_proposal(
        unit, proposal, assistant=unit.proposal, changes=["kirjaintunnus KX"]
    )
    fixed = merge.merge_projects(kb, items, versions=[version], letter_codes={"SELVITYSALUE": "SE"}).project
    found = by_project(panels.feedback(kb, fixed))
    (edit,) = [i for i in found["projekti_a.kma.json"].items if i.kind == "korjaus" and "muokkasi" in i.text]
    assert "kirjaintunnus KX" in edit.text and (feature.layer, feature.fid) in {
        (t.layer, t.fid) for t in edit.features
    }
    assert not [i for i in found["projekti_b.kma.json"].items if "muokkasi" in i.text]
    codes = {
        name: [i for i in fb.items if i.kind == "korjaus" and "SE" in i.text] for name, fb in found.items()
    }
    assert codes["projekti_a.kma.json"] and codes["projekti_b.kma.json"]  # SELVITYSALUE is on both


def test_projects_own_decisions_without_time_are_not_the_assemblers(kb, shared):
    """A theme project's decision log may hold its settings' decisions without a time or a unit
    (as the panel Teemaprojekti stores them); the merged plan's log fills them, and they are
    still the project's, not the assembler's corrections."""
    from kaavamaaraysavustaja.core.model import Decision

    folder, paths = shared
    project_a = ConversionProject.load(paths["a"])
    project_a.decisions = [
        Decision(
            question_id=f"-{d.kind}",
            unit_id="",
            option=d.option,
            scope=d.scope,
            at=None,
            kind=d.kind,
            heading=d.heading,
        )
        for d in project_a.decisions
    ]
    assert project_a.decisions
    recovery.save_project(project_a, paths["a"])
    project = merged_plan(kb, [paths["a"], paths["b"]])
    assert all(d.at for d in project.decisions)
    assert merge.merger_own(project) == ([], [])
    found = by_project(panels.feedback(kb, project))
    assert not [i for fb in found.values() for i in fb.items if i.kind == "korjaus"]


def test_missing_letter_codes_and_national_themes(kb, shared):
    folder, paths = shared
    project_b = ConversionProject.load(paths["b"])
    project_b.plan_source.themes[0].national_themes = []
    recovery.save_project(project_b, paths["b"])
    merged = merged_plan(kb, [paths["a"], paths["b"]])
    feature = next(f for f in merged.features if f.theme == "Liikennejärjestelmä" and not f.copies)
    unit = next(
        u
        for u in merged.units
        if u.proposal
        and u.proposal.letter_code
        and plan._has(u.proposal, plan.MAIN_USE)
        and all(f.theme == "Kaupunkirakenne" for f in merged.features if u.id in f.unit_ids())
        and any(u.id in f.unit_ids() for f in merged.features)
    )
    unit.proposal.letter_code = None  # as if the conversion gave none
    assert plan.needs_letter_code(unit) and feature.theme == "Liikennejärjestelmä"
    found = by_project(panels.feedback(kb, merged))
    (code,) = [i for i in found["projekti_a.kma.json"].items if i.kind == "kirjaintunnus"]
    assert code.severity == "virhe" and code.features and unit.heading in code.text
    assert not [i for i in found["projekti_b.kma.json"].items if i.kind == "kirjaintunnus"]
    (national,) = [i for i in found["projekti_b.kma.json"].items if i.kind == "kansallinen"]
    assert "Liikennejärjestelmä" in national.text and not national.features
    assert not [i for i in found["projekti_a.kma.json"].items if i.kind == "kansallinen"]


def test_feedback_file_is_written_next_to_the_project_and_read(kb, shared):
    folder, paths = shared
    merged = merged_plan(kb, [paths["a"], paths["b"]])
    before = paths["a"].read_bytes()
    pairs = panels.feedback(
        kb, merged, tool_version="0.13.2", knowledge_version="TP", now=datetime(2026, 12, 18, 10, 0)
    )
    assert panels.existing_feedback(pairs) == []
    written = panels.write_feedback(pairs)
    assert [p.name for p in written] == ["projekti_a.kokoajalta.json", "projekti_b.kokoajalta.json"]
    assert paths["a"].read_bytes() == before  # the theme project is never written
    assert panels.existing_feedback(pairs) == written
    found, skipped = panels.theme_projects_in(folder)
    assert [p.name for p in found] == ["projekti_a.kma.json", "projekti_b.kma.json"]  # not the feedback
    item, why = panels.read_feedback(paths["a"])
    assert why == "" and item == pairs[0][1]
    assert item.created == "2026-12-18T10:00:00" and item.tool_version == "0.13.2"
    handover = ConversionProject.load(paths["a"]).plan_source.handover
    text = panels.feedback_text(item, handover)
    assert "nykyistä luovutustasi (17.12.2026 klo 09.40)" in text and "24 tuntia luovutuksen jälkeen" in text
    later = panels.make_handover(
        [], "", tool_version="", knowledge_version="", now=datetime(2026, 12, 19, 8, 0)
    )
    assert "aiempaa luovutusta" in panels.feedback_text(item, later)
    # a snapshot: the next replaces it; a broken file is told, not raised
    empty = [(path, dataclasses_replace(fb, items=[])) for path, fb in pairs]
    panels.write_feedback(empty)
    assert panels.read_feedback(paths["a"])[0].items == []
    panels.feedback_path(paths["b"]).write_text("{ rikki", encoding="utf-8")
    item, why = panels.read_feedback(paths["b"])
    assert item is None and "projekti_b.kokoajalta.json" in why
    assert panels.read_feedback(folder / "ei_ole.kma.json") == (None, "")
    report = plan.plan_report(kb, merged)
    assert "## Havainnot ja palaute teemaprojekteille" in report
    assert "- projekti_a.kma.json: havainnot 1 varoitus" in report


def test_feedback_message_format_2_and_the_old_file(kb, shared):
    """ADR-0030 3.9: the assembler's text to the planner with the findings in
    ``<teemaprojekti>.kokoajalta.json`` (format 2); the file of 0.13.2–0.14.1 is still read."""
    folder, paths = shared
    merged = merged_plan(kb, [paths["a"], paths["b"]])
    text = "Tarkista Viherverkon rajaus.\nKiitos!"
    pairs = panels.feedback(
        kb,
        merged,
        now=datetime(2026, 12, 18, 10, 0),
        messages={panels.message_key(paths["a"]): text, panels.message_key(paths["b"]): "  "},
    )
    assert [fb.message for _, fb in pairs] == [text, ""]
    question = panels.feedback_question(pairs)
    assert (
        "• projekti_a.kma.json: havainnot 1 varoitus; palaute: Tarkista Viherverkon rajaus. Kiitos!"
        in question
    )
    assert "• projekti_b.kma.json: havainnot" in question and "ei palautetta" in question
    assert "korvaa aiemman" not in question
    panels.write_feedback(pairs)
    assert "(korvaa aiemman)" in panels.feedback_question(pairs)
    data = json.loads(panels.feedback_path(paths["a"]).read_text(encoding="utf-8"))
    assert data["format_version"] == 2 and data["message"] == text
    assert panels.sent_messages([paths["a"], paths["b"]]) == {panels.message_key(paths["a"]): text}
    # the planner's side
    item, _ = panels.read_feedback(paths["a"])
    assert panels.message_text(item) == f"18.12.2026 klo 10.00:\n{text}"
    handover = ConversionProject.load(paths["a"]).plan_source.handover
    assert panels.feedback_notice(item, handover) == "Kokoajalta on palaute ja havainnot: 1 varoitus."
    later = panels.make_handover(
        [], "", tool_version="", knowledge_version="", now=datetime(2026, 12, 19, 8, 0)
    )
    assert panels.feedback_notice(item, later) == ""  # handed over after it
    assert panels.feedback_notice(item, None) != ""
    # the readiness item palaute: of the current handover
    found = panels.feedback_readiness(item, handover)
    assert found.mark == panels.OK and "ei ole virheitä" in found.text
    errors = dataclasses_replace(item, items=[dataclasses_replace(item.items[0], severity="virhe")])
    found = panels.feedback_readiness(errors, handover)
    assert found.mark == panels.WARN and "1 virhe nykyisestä luovutuksesta" in found.text
    assert panels.feedback_readiness(errors, later).mark == panels.NONE
    assert panels.feedback_readiness(None, handover) is None
    # the old file (format 1, no message) is read when there is no new one
    old = panels.old_feedback_path(paths["b"])
    assert old.name == "projekti_b.palaute.json"
    old_data = json.loads(panels.feedback_path(paths["b"]).read_text(encoding="utf-8"))
    old_data.pop("message")
    old_data["format_version"] = 1
    old.write_text(json.dumps(old_data), encoding="utf-8")
    panels.feedback_path(paths["b"]).unlink()
    item, why = panels.read_feedback(paths["b"])
    assert why == "" and item.message == "" and item.format_version == 2
    assert panels.message_text(item).startswith("Kokoaja ei kirjoittanut palautetta")
    assert (
        panels.feedback_notice(item, None) == f"Kokoajalta on havainnot: {panels.feedback_count_text(item)}."
    )


def test_feedback_drafts_are_saved_with_the_assembled_plan(kb, shared, tmp_path):
    """Format 15: the assembler's drafts in ``merged_from[].message`` (no file of their own); a
    plan saved before shows the texts last sent."""
    folder, paths = shared
    merged = merged_plan(kb, [paths["a"], paths["b"]])
    text = "Luonnos: tarkista rajaus."
    panels.store_messages(merged.plan_source, {panels.message_key(paths["a"]): text})
    assert [m.message for m in merged.plan_source.merged_from] == [text, ""]
    saved = tmp_path / "koottu.kma.json"
    saved.write_text(merged.to_json(), encoding="utf-8")
    again = ConversionProject.load(saved)
    assert again.format_version == 16
    assert panels.saved_messages(again) == {panels.message_key(paths["a"]): text}
    panels.store_messages(again.plan_source, {panels.message_key(paths["a"]): "  "})
    assert panels.saved_messages(again) == {}
    # before format 15: what was sent
    pairs = panels.feedback(kb, merged, messages={panels.message_key(paths["b"]): "Lähetetty."})
    panels.write_feedback(pairs)
    again.format_version = 14
    assert panels.saved_messages(again) == {panels.message_key(paths["b"]): "Lähetetty."}


def test_assembly_export_formats(kb, shared, tmp_path):
    """ADR-0030 3.11: the Ryhti JSON always, the report (Markdown and HTML), the Arho library and
    the plan object templates by choice; no conversion project. The library's groups are the
    Ryhti JSON's plan regulation groups."""
    import types

    from kaavamaaraysavustaja.exporters import ryhti_plan

    folder, paths = shared
    merged = merged_plan(kb, [paths["a"], paths["b"]])
    assert plan.plan_export_formats(["arho"]) == ("ryhti", "arho")
    assert plan.plan_export_formats(None) == plan.PLAN_EXPORT_DEFAULT
    with pytest.raises(plan.PlanError):
        plan.plan_export_formats(["projekti"])
    syke = types.SimpleNamespace(
        env="test", accepted=True, status=200, issues=[], findings=[], cover_note=None
    )
    written = plan.export_plan(kb, merged, tmp_path, "koottu", formats=plan.PLAN_EXPORTS, syke=syke)
    assert sorted(p.name for p in written.paths.values()) == [
        "koottu.arho.yaml",
        "koottu.ryhti.json",
        "koottu_pohjat.yaml",
        "koottu_raportti.html",
        "koottu_raportti.md",
    ]
    assert not list(tmp_path.glob("*.kma.json"))
    report = written.paths["markdown"].read_text(encoding="utf-8")
    assert "## Teemaprojektit" in report and "- projekti_a.kma.json: teemat" in report
    assert "## Ryhdin validointi (Syke)" in report and "Syke (testiympäristö) hyväksyi kaavan" in report
    html = written.paths["html"].read_text(encoding="utf-8")
    assert html.startswith("<!doctype html>") and "<h2>Teemaprojektit</h2>" in html
    assert any(n.startswith("Kaavakohdepohjat: ") for n in written.notes)
    import yaml

    library = yaml.safe_load(written.paths["arho"].read_text(encoding="utf-8"))
    ryhti = ryhti_plan.plan_json(kb, merged)
    in_library = {(g["heading"]["fin"], g.get("letter_code")) for g in library["plan_regulation_groups"]}
    in_ryhti = {
        (g["titleOfPlanRegulation"]["fin"], g.get("letterIdentifier")) for g in ryhti["planRegulationGroups"]
    }
    assert in_library and in_library <= in_ryhti
    left_out = len(in_ryhti) - len(in_library)
    assert left_out == 0 or any("jätettiin pois" in n for n in written.notes)
    templates = yaml.safe_load(written.paths["pohjat"].read_text(encoding="utf-8"))
    assert templates["library_type"] == "plan_object" and templates["plan_objects"]
    # a second export of the same files gets a number; the chosen ones only are compared
    again = plan.export_plan(kb, merged, tmp_path, "koottu", formats=["arho"])
    assert again.stem == "koottu_2" and set(again.paths) == {"ryhti", "arho"}


def test_save_and_open_choices(tmp_path):
    """ADR-0030 3.12: the file written for a project or only the settings, and a settings file
    opens only as settings."""
    assert panels.save_target(tmp_path / "kaava", panels.SAVE_PROJECT).name == "kaava.kma.json"
    assert panels.save_target(tmp_path / "kaava.kma.json", panels.SAVE_SETTINGS).name == "kaava.yaml"
    assert panels.save_target(tmp_path / "kaava.yaml", panels.SAVE_PROJECT).name == "kaava.kma.json"
    assert panels.save_target(tmp_path / "kaava.yml", panels.SAVE_SETTINGS).name == "kaava.yml"
    assert panels.save_target(tmp_path / "kaava", panels.SAVE_SETTINGS).name == "kaava.yaml"
    assert panels.save_target(tmp_path / "kaava.kma.yaml", panels.SAVE_SETTINGS).name == "kaava.yaml"  # Qt
    assert panels.save_target(tmp_path / "kaava.kma.yaml", panels.SAVE_PROJECT).name == "kaava.kma.json"
    assert panels.save_target(tmp_path / "kaava.kma", panels.SAVE_PROJECT).name == "kaava.kma.json"
    assert panels.open_what(tmp_path / "a.yaml", panels.SAVE_PROJECT) == panels.SAVE_SETTINGS
    assert panels.open_what(tmp_path / "a.kma.json", panels.SAVE_SETTINGS) == panels.SAVE_SETTINGS
    assert panels.open_what(tmp_path / "a.kma.json", panels.SAVE_PROJECT) == panels.SAVE_PROJECT


def test_preview_of_the_open_dialog(kb, root, shared, tmp_path):
    """The preview (ADR-0030 3.12): what the file is, its themes, the handover with the note and
    the readiness, the assembler's feedback and findings; never raises."""
    folder, paths = shared
    assert panels.preview_lines(None) == [] and panels.preview_lines(tmp_path / "ei_ole.kma.json") == []
    lines = panels.preview_lines(paths["a"])
    assert lines[0] == "Teemaprojekti" and lines[1].startswith("Tallennettu: ")
    assert "Teemat: Kaupunkirakenne, Viherverkko" in lines and "Muunnettu." in lines
    assert "Luovutus: luovutettu 17.12.2026 klo 09.40" in lines
    assert "Muistiinpano kokoajalle: projekti a" in lines and "Valmius luovutettaessa: ✔ 1" in lines
    assert not any(line.startswith("Havainnot") for line in lines)  # nothing sent yet
    merged = merged_plan(kb, [paths["a"], paths["b"]])
    pairs = panels.feedback(kb, merged, messages={panels.message_key(paths["a"]): "Korjaa rajaus, kiitos."})
    panels.write_feedback(pairs)
    lines = panels.preview_lines(paths["a"])
    assert "Palaute kokoajalta: Korjaa rajaus, kiitos." in lines
    assert any(line.startswith("Havainnot kokoajan työkalusta: ") for line in lines)
    plan_file = folder / "koottu.kma.json"
    recovery.save_project(merged, plan_file)
    lines = panels.preview_lines(plan_file)
    assert lines[0] == "Koottu kaava" and "Teemaprojekteja: 2" in lines
    assert any(line.strip().startswith("projekti_a.kma.json: ") for line in lines)
    settings_file = root / DATA / "projektit" / "projekti_a_asetukset.yaml"
    lines = panels.preview_lines(settings_file)
    assert lines[0] == "Kaavan asetukset" and lines[1].startswith("Sisältö: ")
    broken = tmp_path / "rikki.kma.json"
    broken.write_text("{", encoding="utf-8")
    assert panels.preview_lines(broken)[0].startswith("Ei luettavissa: ")
    other = tmp_path / "muu.txt"
    other.write_text("x", encoding="utf-8")
    assert panels.preview_lines(other) == ["Ei projekti- eikä asetustiedosto."]
    written = recovery.write_recovery(tmp_path, merged, saved_path=plan_file, name="koottu")
    lines = panels.preview_lines(written)
    assert (
        lines[0] == "Palautustiedosto: tallentamattomat muutokset (koottu.kma.json)"
        and "Koottu kaava" in lines
    )


def test_settings_of_a_project(kb, root, shared):
    """*Avaa… → vain asetukset* from a saved project: the same parts as its exported settings."""
    _, paths = shared
    project = ConversionProject.load(paths["a"])
    from_project = plan.settings_from_file(paths["a"])
    exported = plan.settings_from_project(project)
    assert set(from_project.parts) >= {"tasot", "kaava"}
    assert from_project.letter_codes == exported.letter_codes
    assert len(from_project.decisions) == len(project.decisions)
    assert [t.name for t in from_project.source.themes] == [t.name for t in project.plan_source.themes]
    yaml_file = root / DATA / "projektit" / "projekti_a_asetukset.yaml"
    assert plan.settings_from_file(yaml_file).parts == plan.settings_from_yaml(yaml_file).parts
    with pytest.raises(plan.PlanError):
        plan.settings_from_file(paths["a"].with_name("ei_ole.kma.json"))


def test_note_column(shared):
    """The column Muistiinpano and the note in full below the list (ADR-0030 3.9)."""
    folder, paths = shared
    rows = panels.assembly_rows([paths["a"], folder / "ei_ole.kma.json"], None)
    handover = ConversionProject.load(paths["a"]).plan_source.handover
    assert rows[0].note == handover.note
    assert rows[0].note_shown == (panels.note_column(handover))
    assert panels.note_text(rows[0]).startswith("Muistiinpano kokoajalle (projekti_a.kma.json):")
    assert panels.note_text(rows[1]) == "ei_ole.kma.json: puuttuu." and panels.note_text(None) == ""
    assert panels.note_column(None) == "ei luovutettu"
    blank = panels.make_handover([], "  ", tool_version="", knowledge_version="")
    assert panels.note_column(blank) == "ei muistiinpanoa"
    long = panels.make_handover([], "sana " * 30, tool_version="", knowledge_version="")
    assert len(panels.note_column(long)) == panels.NOTE_LENGTH and panels.note_column(long).endswith("…")


def dataclasses_replace(item, **changes):
    import dataclasses

    return dataclasses.replace(item, **changes)


def test_missing_feature_is_told_on_its_row(kb, shared):
    folder, paths = shared
    merged = merged_plan(kb, [paths["a"], paths["b"]])
    found = by_project(panels.feedback(kb, merged))
    fb = found["projekti_a.kma.json"]
    rows = panels.feedback_rows(fb, {"kaupunkirakenne_aluevaraukset": {1, 2, 14}})
    (row,) = [r for r in rows if "SELVITYSALUE" in r.text]
    assert row.selection == {"kaupunkirakenne_aluevaraukset": [14]} and not row.missing
    rows = panels.feedback_rows(fb, {"kaupunkirakenne_aluevaraukset": {1, 2}})
    (row,) = [r for r in rows if "SELVITYSALUE" in r.text]
    assert row.selection == {} and row.missing == ("kaupunkirakenne_aluevaraukset/14",)
    assert "Ei löydy tasoilta: kaupunkirakenne_aluevaraukset/14" in row.text
    rows = panels.feedback_rows(fb, {})  # the layer is gone
    assert rows[0].missing and panels.feedback_rows(fb, None)[0].selection  # unknown: nothing missing
