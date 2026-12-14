"""The geometry of a plan without QGIS (ADR-0025 part 4C-1): settings, export order and split,
issues from raw results, Syke's findings mapped to the features (recorded answers), fixes."""

import json
from pathlib import Path

import pytest
import yaml

from kaavamaaraysavustaja.core import geometry
from kaavamaaraysavustaja.core.model import ConversionProject, GeometryFix
from kaavamaaraysavustaja.exporters import ryhti_plan
from kaavamaaraysavustaja.validation.syke_public_api import SykeFinding, decode_body, parse_findings
from tools.make_broken_plan import X0, Y0
from tools.record_syke_geometry import BOW_TIE_FIX, broken_project

DATA = Path(__file__).resolve().parents[1] / "data"
RECORDED = DATA / "syke_geometria"


@pytest.fixture(scope="module")
def broken21():
    return broken_project("21")


@pytest.fixture(scope="module")
def fixed21():
    return broken_project("21", fixed=True)


def recorded(name: str):
    data = json.loads((RECORDED / f"{name}.json").read_text(encoding="utf-8"))
    return data["http"], parse_findings(data["vastaus"])


def targets(issues) -> list[tuple]:
    return sorted((i.rule_id, i.layer or "", str(i.fid or "")) for i in issues)


def square(x0, y0, x1, y1):
    return {"type": "MultiPolygon", "coordinates": [[[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]]}


# --------------------------------------------------------------------------------------
# Settings


def test_settings_come_from_the_knowledge_base(kb):
    settings = geometry.geometry_settings(kb)
    assert settings.tolerance == 0.01 and settings.factor == 0.9
    assert settings.inner_buffer == pytest.approx(0.0045) and settings.outer_buffer == pytest.approx(0.009)
    assert [r["tunnus"] for r in settings.rules] == ["R-32", "R-33", "R-34", "R-35"]
    assert all(r["vakavuus"] == "virhe" and r["ryhti"] for r in settings.rules)
    assert kb.geometry["saannot"][geometry.COVER_RULE]["ei_sovelleta"] == ["22"]


def test_cover_is_checked_except_in_phase_plans(kb, broken21):
    _, project = broken21
    assert geometry.plan_type_value(project) == "21"
    assert geometry.cover_applies(kb, project) and geometry.cover_note(kb, project) is None
    assert [r["tunnus"] for r in geometry.active_rules(kb, project)] == ["R-32", "R-33", "R-34", "R-35"]
    _, phase = broken_project("22")
    assert not geometry.cover_applies(kb, phase)
    assert [r["tunnus"] for r in geometry.active_rules(kb, phase)] == ["R-33", "R-34", "R-35"]
    assert "vaiheyleiskaava" in geometry.cover_note(kb, phase)
    assert geometry.check_input(kb, phase).checks == ("kelvollisuus", "paallekkaisyydet", "rajan_ylitykset")


# --------------------------------------------------------------------------------------
# GeoJSON helpers


def test_clean_area_parts_and_wkt():
    shape = {"type": "Polygon", "coordinates": [[[0, 0], [10.0004, 0], [10, 0], [10, 10], [0, 10]]]}
    cleaned = geometry.clean_geometry(shape)
    assert cleaned["coordinates"] == [[[0, 0], [10.0, 0], [10, 10], [0, 10], [0, 0]]]
    assert geometry.area(cleaned) == 100 and geometry.perimeter(cleaned) == 40
    holed = {
        "type": "Polygon",
        "coordinates": [cleaned["coordinates"][0], [[2, 2], [4, 2], [4, 4], [2, 4], [2, 2]]],
    }
    assert geometry.area(holed) == 96
    assert geometry.parts(square(0, 0, 1, 1)) == 1 and geometry.bbox(square(0, 0, 1, 2)) == (0, 0, 1, 2)
    assert geometry.to_wkt(square(0, 0, 1, 1)).startswith("MULTIPOLYGON (((0 0, 1 0, ")
    assert geometry.to_wkt({"type": "MultiPoint", "coordinates": [[1.5, 2]]}) == "MULTIPOINT ((1.5 2))"
    assert geometry.to_wkt({"type": "LineString", "coordinates": [[0, 0], [1, 1]]}) == "LINESTRING (0 0, 1 1)"


def test_neighbours_and_connected_order_gh02():
    """GH-02: four strips a(0–200), a(300–500), b(200–300), b(500–1000): every strip after the
    first touches an earlier one."""
    strips = {
        "a1": square(0, 0, 200, 10),
        "a2": square(300, 0, 500, 10),
        "b1": square(200, 0, 300, 10),
        "b2": square(500, 0, 1000, 10),
    }
    touching = geometry.neighbours(list(strips.items()), 0.01)
    assert touching == {"a1": {"b1"}, "a2": {"b1", "b2"}, "b1": {"a1", "a2"}, "b2": {"a2"}}
    order = geometry.connected_order(list(strips), touching, {k: geometry.area(v) for k, v in strips.items()})
    assert order[0] == "b2"
    for n, key in enumerate(order[1:], 1):
        assert touching[key] & set(order[:n]), order


def test_neighbours_find_a_vertex_on_the_others_edge():
    long = square(0, 0, 100, 10)
    short = square(40, 10, 60, 20)  # its corners lie on the long one's edge, no shared vertex
    assert geometry.neighbours([("pitka", long), ("lyhyt", short)], 0.01)["lyhyt"] == {"pitka"}
    apart = square(40, 10.5, 60, 20)
    assert geometry.neighbours([("pitka", long), ("erillinen", apart)], 0.01)["erillinen"] == set()


# --------------------------------------------------------------------------------------
# Export: split (GH-01) and order (GH-02)


def test_multi_part_area_reservation_is_split_in_cover_plans(kb, broken21):
    _, project = broken21
    objects, notes = geometry.export_objects(kb, project)
    assert len(objects) == len(project.features) + 1
    multi = next(f for f in project.features if f.layer == "rikottu_aluevaraukset" and f.fid == 5)
    parts = [o for o in objects if o.feature is multi]
    assert [o.part for o in parts] == [1, 2] and parts[0].key == multi.key
    assert parts[1].key == geometry.part_key(multi.key, 2) != multi.key
    assert all(len(o.geometry["coordinates"]) == 1 for o in parts)
    assert any("viedään 2 kaavakohteena" in n and "GH-01" in n for n in notes)
    plan = ryhti_plan.plan_json(kb, project)
    keys = [o["planObjectKey"] for o in plan["planObjects"]]
    assert len(keys) == len(set(keys)) and parts[1].key in keys
    related = [r["planObjectKey"] for r in plan["planRegulationGroupRelations"]]
    assert parts[1].key in related and multi.key in related


def test_area_reservations_are_exported_connected_first(kb, broken21):
    _, project = broken21
    objects, _ = geometry.export_objects(kb, project)
    main = geometry.main_use_keys(project)
    reservations = [o for o in objects if o.feature.key in main]
    assert objects[: len(reservations)] == reservations  # area reservations first
    touching = geometry.neighbours([(o.key, o.geometry) for o in reservations], 0.01)
    for n, item in enumerate(reservations[1:], 1):
        assert touching[item.key] & {o.key for o in reservations[:n]}, item.key


def test_phase_plan_keeps_features_whole_and_in_order(kb):
    _, project = broken_project("22")
    objects, notes = geometry.export_objects(kb, project)
    assert [o.key for o in objects] == [f.key for f in project.features] and not notes


# --------------------------------------------------------------------------------------
# Issues from the raw results of the QGIS computation


def raw_results(project) -> list[geometry.RawIssue]:
    """What linking.geometry.run_checks returns for the broken plan (tests/qgis checks the real one)."""

    def key(layer, fid):
        return next(f.key for f in project.features if f.layer == layer and f.fid == fid)

    return [
        geometry.RawIssue("aukot", (), 400.0, square(X0 + 700, Y0, X0 + 702, Y0 + 200)),
        geometry.RawIssue("aukot", (), 30000.0, None, related=(key("rikottu_aluevaraukset", 6),)),
        geometry.RawIssue(
            "paallekkaisyydet", (key("rikottu_aluevaraukset", 3), key("rikottu_aluevaraukset", 2)), 150.0
        ),
        geometry.RawIssue("rajan_ylitykset", (key("rikottu_aluevaraukset", 1),), 500.0, detail="alue"),
        geometry.RawIssue("rajan_ylitykset", (key("rikottu_viivat", 1),), 5.0, detail="viiva"),
        geometry.RawIssue("rajan_ylitykset", (key("rikottu_pisteet", 1),), 1.0, detail="piste"),
        geometry.RawIssue(
            "kelvollisuus", (key("rikottu_osa_alueet", 1),), detail="Self-intersection[327150 6822150]"
        ),
    ]


def expected_errors() -> list[tuple]:
    data = yaml.safe_load((DATA / "rikottu" / "odotetut.yaml").read_text(encoding="utf-8"))
    return sorted((e["saanto"], e.get("taso", ""), str(e.get("fid", ""))) for e in data["virheet"])


def test_run_check_turns_raw_results_into_plain_issues(kb, broken21):
    _, project = broken21
    result = geometry.run_check(kb, project, lambda data: raw_results(project))
    assert targets(result.issues) == expected_errors()
    assert result.cover_checked and result.srid == "3067" and result.count() == 7
    by_rule = {}
    for issue in result.issues:
        by_rule.setdefault(issue.rule_id, []).append(issue)
    assert "400 m²" in by_rule["R-32"][0].message or "400 m²" in by_rule["R-32"][1].message
    assert any("SELVITYSALUE" in i.message and "pääkäyttötarkoitus" in i.message for i in by_rule["R-32"])
    overlap = by_rule["R-33"][0]
    assert overlap.target == "rikottu_aluevaraukset/2" and "rikottu_aluevaraukset/3" in overlap.message
    assert "150 m²" in overlap.message
    messages = {i.target: i.message for i in by_rule["R-34"]}
    assert "500 m²" in messages["rikottu_aluevaraukset/1"] and "5,0 m" in messages["rikottu_viivat/1"]
    assert messages["rikottu_pisteet/1"] == "Piste on aluerajauksen ulkopuolella."
    invalid = by_rule["R-35"][0]
    assert invalid.message == "Geometria ei ole kelvollinen: alueen reuna leikkaa itseään."
    assert invalid.fixable and geometry.is_self_intersection(invalid)
    assert result.issues[0].layer is None  # the gaps of the whole plan first
    assert "7 virhettä" in geometry.summary_text(result)
    html = geometry.issues_html(result)
    assert "rikottu_osa_alueet/1" in html and "R-35" in html
    report = "\n".join(geometry.report_lines(result))
    assert report.startswith("## Geometria ja topologia") and "virhe R-33 (rikottu_aluevaraukset/2)" in report


def test_check_input_and_stale_result(kb, broken21):
    _, project = broken21
    data = geometry.check_input(kb, project)
    assert data.checks == geometry.CHECKS
    assert len(data.objects) == len(project.features) + 1
    selvitys = next(f.key for f in project.features if f.layer == "rikottu_aluevaraukset" and f.fid == 6)
    assert data.unmarked == {selvitys} and selvitys not in data.main_use
    result = geometry.run_check(kb, project, lambda data: [])
    assert not geometry.is_stale(kb, project, result) and geometry.summary_text(result).startswith(
        "Geometriassa ei"
    )
    copy = ConversionProject.from_json(project.to_json())
    copy.features[0].geometry = square(X0, Y0, X0 + 10, Y0 + 10)
    assert geometry.is_stale(kb, copy, result)


def test_report_has_the_geometry_section(kb, broken21):
    _, project = broken21
    report = ryhti_plan.report_markdown(kb, project, [], [])
    assert "## Geometria ja topologia" in report and "ei tarkistettu tässä viennissä" in report
    assert "## Avustajan muutokset ja huomautukset" in report and "GH-01" in report
    result = geometry.run_check(kb, project, lambda data: raw_results(project))
    checked = ryhti_plan.report_markdown(kb, project, [], [], result)
    assert "Geometriassa on 7 virhettä" in checked and "ei tarkistettu tässä" not in checked


# --------------------------------------------------------------------------------------
# Syke's findings mapped to the features (recorded 14.12.2026, tools/record_syke_geometry.py)


def test_syke_finding_knows_its_object():
    finding = SykeFinding(
        "x", "quality/x", "m", {"instance": "planObjects[11].geometryData", "classKey": "abc"}
    )
    assert finding.object_index == 11 and finding.class_key == "abc"
    plain = SykeFinding("x", "quality/x", "m", {"instance": "plan.planObjects[7].geometry.geometry"})
    assert plain.object_index == 7 and plain.class_key is None
    assert SykeFinding("x", "quality/x", "m").object_index is None


def test_response_decoding_falls_back_to_latin1():
    text = '{"fi": "Kaavakohteet eivät saa"}'
    assert decode_body(text.encode("utf-8"), None) == text
    assert decode_body(text.encode("utf-8"), "utf-8") == text
    assert decode_body(text.encode("latin-1"), None) == text
    assert decode_body(text.encode("utf-8"), "no-such-charset") == text


def test_syke_invalid_geometry_is_mapped_by_index(kb, broken21):
    _, project = broken21
    status, findings = recorded("rikottu_21")
    assert status == 422 and len(findings) == 1
    plan = ryhti_plan.plan_json(kb, project)
    issues = geometry.syke_issues(kb, project, plan, findings)
    assert targets(issues) == [("R-35", "rikottu_osa_alueet", "1")]
    assert (
        issues[0].source == "Syke" and "leikkaa itseään" in issues[0].message and "GH-03" in issues[0].message
    )


def test_syke_topology_findings_match_the_expected_errors(kb, fixed21):
    _, project = fixed21
    status, findings = recorded("rikottu_korjattu_21")
    assert status == 422
    plan = ryhti_plan.plan_json(kb, project)
    issues = geometry.syke_issues(kb, project, plan, findings)
    found = targets(issues)
    assert found == [
        ("R-32", "", ""),
        ("R-33", "rikottu_aluevaraukset", "2"),
        ("R-33", "rikottu_aluevaraukset", "3"),
        ("R-34", "rikottu_aluevaraukset", "1"),
        ("R-34", "rikottu_pisteet", "1"),
        ("R-34", "rikottu_viivat", "1"),
    ]
    # every expected error except the fixed one is among Syke's, and Syke reports no control
    expected = {e for e in expected_errors() if e[0] != "R-35"}
    assert {(r, layer, fid) for r, layer, fid in found if r != "R-32"} >= {
        e for e in expected if e[0] != "R-32"
    }
    cover = next(i for i in issues if i.rule_id == "R-32")
    assert cover.layer is None and "GH-01" in cover.message
    overflow = next(i for i in issues if i.target == "rikottu_aluevaraukset/1")
    assert overflow.message == kb.ryhti_message(
        "quality/req-geom-spatialplan-spatialplanobject-prohibited-cutting"
    )


def test_syke_phase_plan_has_no_cover_finding(kb):
    _, project = broken_project("22", fixed=True)
    _, findings = recorded("rikottu_korjattu_22")
    plan = ryhti_plan.plan_json(kb, project)
    issues = geometry.syke_issues(kb, project, plan, findings)
    assert [t for t in targets(issues) if t[0] == "R-32"] == []
    assert ("R-34", "rikottu_viivat", "1") in targets(issues)


# --------------------------------------------------------------------------------------
# Fixes (K-10)


def test_fix_is_approved_used_in_export_and_expires(kb):
    _, project = broken_project("21")
    feature = next(f for f in project.features if f.layer == "rikottu_osa_alueet" and f.fid == 1)
    source = json.loads(json.dumps(feature.geometry))
    proposal = geometry.fix_proposal(kb, project, feature.key, BOW_TIE_FIX, self_intersecting=True)
    assert proposal.recommended and proposal.parts_after == 2 and proposal.area_after == 5000
    assert "alkuperäistä ei voi laskea" in proposal.text
    notes = geometry.approve_fixes(project, [proposal])
    assert notes and project.plan_source.geometry_fixes[0].key == feature.key
    assert feature.geometry == source  # the source is not changed
    item = next(
        o for o in ryhti_plan.plan_json(kb, project)["planObjects"] if o["planObjectKey"] == feature.key
    )
    assert item["geometry"]["geometry"] == geometry.clean_geometry(BOW_TIE_FIX)
    assert not geometry.expired_fixes(project)
    _, export_notes = geometry.export_objects(kb, project)
    assert any("korjattiin viennissä" in n for n in export_notes)

    again = ConversionProject.from_json(project.to_json())  # format 8 keeps the fix
    assert again.plan_source.geometry_fixes == project.plan_source.geometry_fixes
    assert isinstance(again.plan_source.geometry_fixes[0], GeometryFix)

    feature.geometry = square(X0 + 100, Y0 + 100, X0 + 200, Y0 + 200)  # the source changed
    assert [f.key for f in geometry.expired_fixes(project)] == [feature.key]
    item = next(
        o for o in ryhti_plan.plan_json(kb, project)["planObjects"] if o["planObjectKey"] == feature.key
    )
    assert item["geometry"]["geometry"] == geometry.clean_geometry(feature.geometry)
    assert any("vanhentunut" in n for n in geometry.export_objects(kb, project)[1])
    assert geometry.remove_fix(project, feature.key) and not project.plan_source.geometry_fixes


def test_fix_that_loses_parts_or_changes_kind_is_not_recommended(kb):
    _, project = broken_project("21")
    feature = next(f for f in project.features if f.layer == "rikottu_aluevaraukset" and f.fid == 5)
    one_part = {"type": "MultiPolygon", "coordinates": [feature.geometry["coordinates"][0]]}
    lost = geometry.fix_proposal(kb, project, feature.key, one_part)
    assert not lost.recommended and "osia katoaa" in lost.text and lost.area_changed
    line = {"type": "MultiLineString", "coordinates": [[[X0, Y0], [X0 + 1, Y0]]]}
    kind = geometry.fix_proposal(kb, project, feature.key, line)
    assert kind.kind_changed and not kind.recommended
    none = geometry.fix_proposal(kb, project, feature.key, None)
    assert not none.recommended and "QGISissa" in none.text
    assert geometry.approve_fixes(project, [none]) == []


def test_older_project_without_fixes_loads(kb, broken21):
    _, project = broken21
    data = json.loads(project.to_json())
    data["format_version"] = 7
    del data["plan_source"]["geometry_fixes"]
    again = ConversionProject.from_json(json.dumps(data))
    assert again.plan_source.geometry_fixes == []


# --------------------------------------------------------------------------------------
# Test data


def test_broken_plan_tool_is_deterministic(tmp_path):
    from kaavamaaraysavustaja.core import gpkg
    from tools.make_broken_plan import main

    assert main(["--ulos", str(tmp_path)]) == 0
    for path in sorted((DATA / "rikottu").glob("*.gpkg")):
        layer, features = gpkg.read_features(path)
        again_layer, again = gpkg.read_features(tmp_path / path.name)
        assert (
            (layer.srid, layer.geometry_type)
            == (again_layer.srid, again_layer.geometry_type)
            == (3067, layer.geometry_type)
        )
        assert [(f.attributes, f.geometry) for f in features] == [(f.attributes, f.geometry) for f in again]


def test_recorded_answers_hold_no_key():
    for path in RECORDED.glob("*.json"):
        text = path.read_text(encoding="utf-8")
        assert "Ocp-Apim" not in text and "kaava" not in json.loads(text)
