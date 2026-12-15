"""The dock's tab 5 Geometria without QGIS (ADR-0025 part 4C-2): rows, status, the Vienti line,
Syke's geometry findings in the list, the map layer rows, zooming and selecting, fixes."""

import pytest

from kaavamaaraysavustaja.core import geometry
from kaavamaaraysavustaja.exporters import ryhti_plan
from tests.unit.test_geometry import raw_results, recorded, square
from tools.make_broken_plan import X0, Y0
from tools.record_syke_geometry import broken_project


@pytest.fixture(scope="module")
def broken21():
    return broken_project("21")


def invalid_key(project):
    return next(f.key for f in project.features if f.layer == "rikottu_osa_alueet" and f.fid == 1)


def test_rows_status_and_export_line(kb, broken21):
    _, project = broken21
    check = geometry.run_check(kb, project, lambda data: raw_results(project))
    rows = geometry.issue_rows(check)
    assert [r.target for r in rows][:2] == ["(aluerajaus)", "(aluerajaus)"]
    assert {r.target for r in rows[2:]} == {
        "rikottu_aluevaraukset/1",
        "rikottu_aluevaraukset/2",
        "rikottu_osa_alueet/1",
        "rikottu_pisteet/1",
        "rikottu_viivat/1",
    }
    invalid = next(r for r in rows if r.fixable)
    assert invalid.target == "rikottu_osa_alueet/1" and "Korjaa viennissä" in invalid.tooltip
    assert all(
        r.severity == "virhe" and r.source == "avustaja" and "Ryhdin sääntö" in r.tooltip for r in rows
    )
    status = geometry.status_text(check)
    assert "Virheitä 7, varoituksia 0. Ryhti hylkää kaavan" in status and "EPSG:3067" in status
    assert "GH-01" in status  # the note of the split
    assert "uudelleen" in geometry.status_text(check, stale=True)
    assert geometry.status_text(None).startswith("Geometriaa ei ole vielä tarkistettu")
    assert geometry.export_line(check) == "Geometria: virheitä 7 (ks. 5 Geometria)."
    assert "vanhentunut" in geometry.export_line(check, stale=True)
    assert "ei tarkistettu" in geometry.export_line(None)
    assert [i.key for i in geometry.fixable_issues(check)] == [invalid_key(project)]


def test_phase_plan_status_names_the_cover(kb):
    _, project = broken_project("22")
    check = geometry.run_check(kb, project, lambda data: [])
    assert geometry.status_text(check).startswith("Kaavalaji on vaiheyleiskaava")


def test_syke_geometry_findings_join_the_list(kb):
    _, project = broken_project("21", fixed=True)
    _, findings = recorded("rikottu_korjattu_21")
    plan = ryhti_plan.plan_json(kb, project)
    syke = geometry.syke_issues(kb, project, plan, findings)
    other = geometry.GeometryIssue(
        "R-03", "virhe", "", None, None, None, "ryhmä", source="Syke", ryhti=["quality/req-codelist-x"]
    )
    check = geometry.with_syke(geometry.run_check(kb, project, lambda data: []), [*syke, other])
    assert len(check.syke) == len(syke) == 6 and other not in check.syke
    assert {r.source for r in geometry.issue_rows(check)} == {"Syke"} and check.count() == 6


def test_map_rows_by_kind(kb, broken21):
    _, project = broken21
    raw = raw_results(project)
    line = {
        "type": "GeometryCollection",
        "geometries": [{"type": "LineString", "coordinates": [[0, 0], [5, 0]]}],
    }
    raw.append(geometry.RawIssue("rajan_ylitykset", raw[4].keys, 5.0, line, "viiva"))
    point = {"type": "Point", "coordinates": [1, 2]}
    raw.append(geometry.RawIssue("kelvollisuus", raw[6].keys, 0.0, point, "Self-intersection"))
    rows = geometry.map_rows(geometry.run_check(kb, project, lambda data: raw))
    assert set(rows) == {"alueet", "viivat", "pisteet"}
    assert (
        len(rows["alueet"]) == 1
        and rows["alueet"][0]["saanto"] == "R-32"
        and rows["alueet"][0]["maara"] == 400.0
    )
    assert rows["viivat"][0]["taso"] == "rikottu_viivat" and rows["pisteet"][0]["fid"] == "1"
    assert set(rows["alueet"][0]) == {"geometry", *geometry.MAP_FIELDS}


def test_location_and_selection_of_a_row(kb, broken21):
    _, project = broken21
    check = geometry.run_check(kb, project, lambda data: raw_results(project))
    gap = next(i for i in check.issues if i.rule_id == "R-32" and i.location)
    assert geometry.location_box(gap, project) == (X0 + 680, Y0 - 20, X0 + 722, Y0 + 220)
    assert geometry.selection(gap, project) == {}
    overlap = next(i for i in check.issues if i.rule_id == "R-33")
    assert geometry.selection(overlap, project) == {"rikottu_aluevaraukset": [2, 3]}
    point = next(i for i in check.issues if i.layer == "rikottu_pisteet")
    assert geometry.location_box(point, project) == (X0 + 480, Y0 + 490, X0 + 520, Y0 + 530)
    assert geometry.selection(point, project) == {"rikottu_pisteet": [1]}


def test_fixes_summary():
    good = geometry.FixProposal("a", "t", 1, "s", square(0, 0, 1, 1), 1, 1, 1, 1)
    lost = geometry.FixProposal("b", "t", 2, "s", square(0, 0, 1, 1), 2, 1, 2, 1)
    assert good.recommended and not lost.recommended
    text = geometry.fixes_summary([good, lost])
    assert (
        text.startswith("Korjausehdotuksia 2, joista 1 kannattaa tarkistaa")
        and "lähdetasoa ei muuteta" in text
    )
