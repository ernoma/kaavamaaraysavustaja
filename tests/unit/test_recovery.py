"""T-28 feedback H6: unfinished work is kept (``core/recovery.py``): the change tracker, the
recovery file (name, atomic write, "newer than the saved project", removal), the summaries of
the questions, the conversion project next to a QGIS project and the plan restored from a
recovery file. No QGIS, no network."""

import copy
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from kaavamaaraysavustaja.core import plan, recovery
from kaavamaaraysavustaja.core.model import ConversionProject, Decision
from kaavamaaraysavustaja.exporters import ryhti_plan

SETTINGS = "tests/data/kaava_asetukset.yaml"
NOW = datetime(2026, 12, 12, 14, 5, 30)


@pytest.fixture(scope="module")
def built(kb, root):
    settings = plan.load_settings(root / SETTINGS)
    data = plan.read_sources(copy.deepcopy(settings))
    result = plan.build(kb, copy.deepcopy(settings), data)
    return settings, result.project


@pytest.fixture
def saved_state(built):
    """The project as the plan view saves it (the settings and all decisions)."""
    settings, project = built
    return plan.project_for_saving(project, copy.deepcopy(settings), list(settings.decisions))


# -- the change tracker -----------------------------------------------------------------------


def test_tracker_change_save_open():
    tracker = recovery.ChangeTracker()
    assert not tracker.has_unsaved and tracker.saved_path is None and tracker.last_change is None
    tracker.mark_changed(NOW)
    assert tracker.has_unsaved and tracker.last_change == NOW
    tracker.mark_saved(Path("a.kma.json"))
    assert not tracker.has_unsaved and tracker.saved_path == Path("a.kma.json")
    tracker.mark_changed(NOW)
    assert tracker.has_unsaved and tracker.saved_path == Path("a.kma.json")  # Tallenna knows the name
    tracker.mark_opened(Path("b.kma.json"))
    assert not tracker.has_unsaved and tracker.saved_path == Path("b.kma.json")
    tracker.reset()
    assert not tracker.has_unsaved and tracker.saved_path is None and tracker.last_change is None


def test_tracker_quiet_ignores_changes():
    tracker = recovery.ChangeTracker()
    with tracker.quiet():
        tracker.mark_changed(NOW)
        with tracker.quiet():
            pass
        tracker.mark_changed(NOW)
    assert not tracker.has_unsaved
    tracker.mark_changed(NOW)
    assert tracker.has_unsaved


# -- the recovery file ------------------------------------------------------------------------------


def test_recovery_name_from_plan_name(tmp_path):
    assert recovery.recovery_name("Hervannan osayleiskaava") == "Hervannan_osayleiskaava.palautus.json"
    assert recovery.recovery_name("") == "kaava.palautus.json"
    assert recovery.recovery_name(None) == "kaava.palautus.json"
    assert recovery.recovery_name("a/b: c?") == "a_b_c.palautus.json"
    assert recovery.recovery_path(tmp_path, "Ö-kaava") == tmp_path / "Ö-kaava.palautus.json"


def test_write_and_read_recovery(tmp_path, saved_state):
    saved = tmp_path / "kaava.kma.json"
    path = recovery.write_recovery(
        tmp_path / "palautus", saved_state, saved_path=saved, qgis_project="C:/p/kaava.qgz", now=NOW
    )
    assert path.parent == tmp_path / "palautus" and path.name.endswith(".palautus.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["palautus"] == recovery.RECOVERY_VERSION
    assert data["kirjoitettu"] == "2026-12-12T14:05:30"
    item = recovery.read_recovery(path)
    assert item.written == NOW and item.saved_path == saved and item.qgis_project == "C:/p/kaava.qgz"
    assert item.project.to_dict() == saved_state.to_dict()
    assert not list((tmp_path / "palautus").glob("*.tmp"))


def test_atomic_write_keeps_old_file_on_failure(tmp_path, monkeypatch):
    path = tmp_path / "a.palautus.json"
    recovery.write_atomic(path, "vanha")

    def broken(src, dst):
        raise OSError("levy täynnä")

    monkeypatch.setattr(recovery.os, "replace", broken)
    with pytest.raises(OSError):
        recovery.write_atomic(path, "uusi")
    assert path.read_text(encoding="utf-8") == "vanha"
    assert [p.name for p in tmp_path.iterdir()] == ["a.palautus.json"]


def test_broken_recovery_file_is_an_error(tmp_path):
    path = tmp_path / "x.palautus.json"
    path.write_text("{ rikki", encoding="utf-8")
    with pytest.raises(recovery.RecoveryError):
        recovery.read_recovery(path)
    path.write_text(json.dumps({"muuta": 1}), encoding="utf-8")
    with pytest.raises(recovery.RecoveryError):
        recovery.read_recovery(path)
    assert recovery.latest_recovery(tmp_path) is None  # broken files are skipped


def test_newer_than_saved(tmp_path, saved_state):
    folder = tmp_path / "palautus"
    # never saved: the recovery is always newer
    path = recovery.write_recovery(folder, saved_state, saved_path=None, now=NOW)
    assert recovery.is_newer(recovery.read_recovery(path))
    # saved later than the recovery was written: not newer
    saved = tmp_path / "kaava.kma.json"
    saved_state.save(saved)
    later = (NOW + timedelta(minutes=5)).timestamp()
    os.utime(saved, (later, later))
    path = recovery.write_recovery(folder, saved_state, saved_path=saved, now=NOW)
    item = recovery.read_recovery(path)
    assert not recovery.is_newer(item)
    # saved before: newer
    earlier = (NOW - timedelta(minutes=5)).timestamp()
    os.utime(saved, (earlier, earlier))
    assert recovery.is_newer(item)
    # within the same second: the fraction decides
    just_before = (NOW + timedelta(microseconds=200_000)).timestamp()
    os.utime(saved, (just_before, just_before))
    path = recovery.write_recovery(
        folder, saved_state, saved_path=saved, now=NOW + timedelta(microseconds=900_000)
    )
    assert recovery.is_newer(recovery.read_recovery(path))
    # the saved file was removed: newer
    saved.unlink()
    assert recovery.is_newer(item)


def test_latest_recovery_and_removal(tmp_path, saved_state):
    folder = tmp_path / "palautus"
    assert recovery.latest_recovery(folder) is None  # no folder yet
    first = recovery.write_recovery(folder, saved_state, saved_path=None, now=NOW, name="Eka")
    second = recovery.write_recovery(
        folder, saved_state, saved_path=None, now=NOW + timedelta(hours=1), name="Toka"
    )
    assert recovery.latest_recovery(folder).path == second
    recovery.remove_recovery(second)
    assert not second.exists()
    assert recovery.latest_recovery(folder).path == first
    recovery.remove_recovery(first)
    recovery.remove_recovery(first)  # removing twice is not an error
    assert recovery.latest_recovery(folder) is None


def test_latest_skips_recovery_older_than_saved(tmp_path, saved_state):
    saved = tmp_path / "kaava.kma.json"
    saved_state.save(saved)
    later = (NOW + timedelta(minutes=1)).timestamp()
    os.utime(saved, (later, later))
    recovery.write_recovery(tmp_path / "p", saved_state, saved_path=saved, now=NOW)
    assert recovery.latest_recovery(tmp_path / "p") is None


def test_recovery_name_follows_plan_name(tmp_path, saved_state):
    path = recovery.write_recovery(tmp_path, saved_state, saved_path=None, now=NOW)
    assert path.name == recovery.recovery_name(recovery.plan_name(saved_state))


# -- the summaries of the questions --------------------------------------------------------------------


def _decision(n: int) -> Decision:
    return Decision(question_id="q", unit_id=f"u{n}", option="a", kind="K5", heading=f"OTSIKKO {n}")


def _small_project(decisions: int, codes: int, layers: int, plan_info: bool) -> ConversionProject:
    source = plan.PlanSource(
        plan.BoundarySource("rajaus.gpkg"),
        [plan.LayerSource(f"t{n}.gpkg", None, "aluevaraus", "otsikko") for n in range(layers)],
        {"nimi": "Kaava"} if plan_info else {},
        {f"otsikko {n}": "A" for n in range(codes)},
    )
    return ConversionProject(plan_source=source, decisions=[_decision(n) for n in range(decisions)])


def test_summary_counts_and_forms():
    assert (
        recovery.project_summary(_small_project(12, 5, 4, True))
        == "12 ratkaisua, 5 kirjaintunnusta, 4 tasoa, kaavan tiedot"
    )
    assert recovery.project_summary(_small_project(1, 1, 1, False)) == "1 ratkaisu, 1 kirjaintunnus, 1 taso"
    assert recovery.project_summary(_small_project(2, 0, 0, False)) == "2 ratkaisua"
    assert recovery.project_summary(ConversionProject()) == "ei ratkaisuja"


def test_questions():
    item = recovery.Recovery(Path("x.palautus.json"), NOW, _small_project(12, 0, 0, False), None, None)
    assert (
        recovery.resume_question(item)
        == "Edellinen kaava jäi kesken (12.12. klo 14.05, 12 ratkaisua). Jatketaanko?"
    )
    assert (
        recovery.save_question(_small_project(12, 5, 0, False))
        == "Kaavan muunnoksessa on tallentamattomia muutoksia (12 ratkaisua, 5 kirjaintunnusta). Tallennetaanko?"
    )
    assert "palautustiedostoon" in recovery.recovery_notice(Path("C:/p/Kaava.palautus.json"))
    assert "Kaava.palautus.json" in recovery.recovery_notice(Path("C:/p/Kaava.palautus.json"))


# -- next to a QGIS project ---------------------------------------------------------------------------


def test_sidecar_path():
    assert recovery.sidecar_path("C:/kaavat/hervanta.qgz") == Path("C:/kaavat/hervanta.kma.json")
    assert recovery.sidecar_path(Path("/x/a.b.qgs")) == Path("/x/a.b.kma.json")
    assert recovery.sidecar_path("") is None


def test_qgis_entry_holds_only_the_path(tmp_path):
    qgis_file = tmp_path / "hervanta.qgz"
    sidecar = recovery.sidecar_path(qgis_file)
    entries = recovery.qgis_entries(sidecar, qgis_file)
    assert list(entries) == [recovery.QGIS_KEY]  # nothing else: no keys, no settings (rule 7)
    assert entries[recovery.QGIS_KEY] == "hervanta.kma.json"  # relative: the folder may move
    assert recovery.sidecar_from_entry(entries[recovery.QGIS_KEY], qgis_file) == sidecar
    elsewhere = tmp_path.parent / "muu" / "kaava.kma.json"
    entry = recovery.qgis_entries(elsewhere, qgis_file)[recovery.QGIS_KEY]
    assert Path(entry) == elsewhere
    assert recovery.sidecar_from_entry(entry, qgis_file) == elsewhere
    assert recovery.sidecar_from_entry("", qgis_file) is None


def test_offered_sidecar(tmp_path, saved_state):
    qgis_file = tmp_path / "hervanta.qgz"
    assert recovery.offered_sidecar("", qgis_file) is None
    sidecar = recovery.sidecar_path(qgis_file)
    saved_state.save(sidecar)
    assert recovery.offered_sidecar("", qgis_file) == sidecar  # also without the entry
    assert recovery.offered_sidecar("hervanta.kma.json", qgis_file) == sidecar
    assert recovery.offered_sidecar("puuttuu.kma.json", qgis_file) == sidecar


# -- restoring and old projects -------------------------------------------------------------------------


def test_restored_plan_gives_the_same_ryhti_json(kb, tmp_path, saved_state):
    saved = tmp_path / "kaava.kma.json"
    recovery.save_project(saved_state, saved)
    path = recovery.write_recovery(tmp_path / "palautus", saved_state, saved_path=saved, now=NOW)
    from_file = ConversionProject.load(saved)
    restored = recovery.read_recovery(path).project
    assert ryhti_plan.plan_json(kb, restored) == ryhti_plan.plan_json(kb, from_file)
    # the restored settings are those of the saved project
    a, b = plan.settings_from_project(restored), plan.settings_from_project(from_file)
    assert (a.source, a.plan, a.letter_codes, a.overrides) == (b.source, b.plan, b.letter_codes, b.overrides)
    assert restored.decisions == from_file.decisions


def test_load_project_file_accepts_project_and_recovery(tmp_path, saved_state):
    saved = tmp_path / "kaava.kma.json"
    saved_state.save(saved)  # an earlier version's save (ConversionProject.save)
    old = ConversionProject.load(saved)
    assert recovery.load_project_file(saved).to_dict() == old.to_dict()
    path = recovery.write_recovery(tmp_path, saved_state, saved_path=saved, now=NOW)
    assert recovery.load_project_file(path).to_dict() == old.to_dict()


def test_save_project_is_atomic_and_format_unchanged(tmp_path, saved_state):
    path = tmp_path / "kaava.kma.json"
    recovery.save_project(saved_state, path)
    assert path.read_text(encoding="utf-8") == saved_state.to_json()
    assert json.loads(path.read_text(encoding="utf-8"))["format_version"] == saved_state.format_version


def test_unconverted_project_round_trip(kb, root, tmp_path):
    """Before the conversion: the layers, the plan form, the decisions, letter codes and policies."""
    settings = plan.load_settings(root / SETTINGS)
    settings.letter_codes = {plan.fold_key("ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE"): "A/V"}
    project = plan.unconverted_project(kb, settings, list(settings.decisions), {"L-03": "kappaleittain"})
    assert project.plan is None and not project.units
    path = recovery.write_recovery(tmp_path, project, saved_path=None, now=NOW)
    restored = recovery.read_recovery(path).project
    back = plan.settings_from_project(restored)
    assert back.source.layers == settings.source.layers and back.source.boundary == settings.source.boundary
    assert back.letter_codes == settings.letter_codes
    assert back.plan == settings.plan
    assert back.overrides == {"L-03": "kappaleittain"}
    assert restored.decisions == settings.decisions
    assert recovery.project_summary(restored).startswith(
        f"{len(settings.decisions)} ratkaisua, 1 kirjaintunnus"
    )
