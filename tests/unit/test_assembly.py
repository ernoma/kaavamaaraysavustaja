"""Kaavan kokoaminen (ADR-0029 part R3, ``core/panels.py`` and ``core/recovery.py``): the list of
theme projects and its states, *Lisää kansiosta…*, the relative paths of a merged plan (format 13),
*Päivitä yhdistelmä* with the assembly's list and the plan of one author assembled as one project.
Theme projects A and B of the synthetic multi-theme data (``tests/data/teemat/projektit/``)."""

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
    assert "Muistiinpano: projekti a" in rows[0].tip and "muoto 13" in rows[0].tip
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
