"""Plan object templates (kaavakohdepohjat) in Arho's format (ADR-0026, plan chapter 8)."""

import copy
import uuid

import pytest
import yaml

from kaavamaaraysavustaja import cli
from kaavamaaraysavustaja.core import arho_library, plan, templates
from kaavamaaraysavustaja.core.convert import convert_units
from kaavamaaraysavustaja.core.ingest import parse
from kaavamaaraysavustaja.exporters import arho_yaml

LIBRARY = "tests/data/kaavakohdepohjat.yaml"
T35_TWO = "tests/data/pohjat_t35_kaksi_paakayttotarkoitusta.yaml"  # Syke-koe T-35
T35_COMPARISON = "tests/data/pohjat_t35_vertailu.yaml"
VERBAL = "Alueen   suunnittelussa  tulee\nottaa huomioon virkistysyhteydet – merkki merkiltä."


@pytest.fixture(scope="module")
def plan_project(kb, root):
    settings = plan.load_settings(root / "tests/data/kaava_asetukset.yaml")
    return plan.build(kb, settings, plan.read_sources(settings)).project


@pytest.fixture
def library(kb, root):
    return templates.load_library(kb, root / LIBRARY)


def write(path, data):
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


# --------------------------------------------------------------------------------------
# Reading


def test_library_is_read(library):
    assert library.name == "Testin kaavakohdepohjat"
    assert library.version == 4
    first, point = library.templates
    assert (first.feature_type, first.layer_name, first.underground) == ("aluevaraus", "Aluevaraus", "02")
    assert [g.label for g in first.groups] == ["TP Työpaikkojen alue", "Kehittämisperiaate"]
    assert (point.feature_type, point.name) == ("piste", {"fin": "Tuulivoimala"})  # plain string is Finnish
    assert point.groups[0].proposal.title == {"fin": "Tuulivoimala"}
    assert not first.problems and not point.problems
    assert not any(t.changed for t in library.templates)


def test_codes_become_uris_with_codelist_version(kb, library):
    group = library.templates[0].groups[0].proposal
    main, amount = group.regulations
    assert main.type.uri == "http://uri.suomi.fi/codelist/rytj/RY_Kaavamaarayslaji/code/tyopaikkojenAlue"
    assert main.type.codelist_version == kb.codelist_version("RY_Kaavamaarayslaji")
    assert main.additional_infos[0].type.value == "paakayttotarkoitus"
    assert (amount.value.data_type, amount.value.number, amount.value.unit) == (
        "PositiveNumeric",
        12000,
        "k-m2",
    )
    target = library.templates[1].groups[0].proposal.regulations[0].additional_infos[0]
    assert target.value.code.codelist == "RY_Kaavamaarayslaji"  # regulation type as value (Arho's form)
    verbal = library.templates[0].groups[1].proposal
    assert verbal.regulations[0].value.text["fin"] == VERBAL
    assert [v.value for v in verbal.regulations[0].verbal_types] == ["kehittamisperiaate", "virkistys"]
    assert verbal.recommendations[0].text == {
        "fin": "Kevyen liikenteen yhteyksiä suositellaan parannettavan."
    }


def test_format_1_is_upgraded(kb, tmp_path):
    path = write(
        tmp_path / "vanha.yaml",
        {"name": "Vanha", "library_type": "plan_feature", "plan_features": [{"layer_name": "Pisteet"}]},
    )
    library = templates.load_library(kb, path)
    assert library.templates[0].feature_type == "piste"
    assert templates.library_data(library)["library_type"] == "plan_object"


def test_newer_format_and_wrong_type_are_refused(kb, tmp_path):
    with pytest.raises(arho_library.LibraryError, match="uudempi"):
        templates.load_library(
            kb, write(tmp_path / "a.yaml", {"format_version": 3, "library_type": "plan_object"})
        )
    with pytest.raises(arho_library.LibraryError, match="tuntematon"):
        templates.load_library(kb, write(tmp_path / "b.yaml", {"format_version": 2, "name": "x"}))


def test_group_library_is_recognised_and_its_groups_read(kb, tmp_path, library):
    groups = [arho_yaml.template_group_dict(g.proposal) for g in library.templates[0].groups]
    path = write(
        tmp_path / "ryhmat.yaml",
        {
            "format_version": 2,
            "name": "Ryhmät",
            "library_type": "regulation_group",
            "plan_regulation_groups": groups,
        },
    )
    with pytest.raises(arho_library.LibraryError, match="kaavamääräysryhmäkirjasto"):
        templates.load_library(kb, path)
    read = templates.load_groups(kb, path)
    assert [g.label for g in read] == ["TP Työpaikkojen alue", "Kehittämisperiaate"]


# --------------------------------------------------------------------------------------
# Writing and the round trip (K-4)


def test_round_trip_keeps_content_and_unknown_fields(kb, root, library, tmp_path):
    out = tmp_path / "pohjat.yaml"
    templates.save_library(kb, library, out)
    written = yaml.safe_load(out.read_text(encoding="utf-8"))
    original = yaml.safe_load((root / LIBRARY).read_text(encoding="utf-8"))
    assert written["plan_objects"] == original["plan_objects"]  # also regulation_number, subject_identifiers
    assert written["version"] == 4  # unchanged library: same version
    assert "file_path" not in written  # the library's own path is not written
    assert out.read_text(encoding="utf-8").splitlines()[0] == "format_version: 2"
    verbal = written["plan_objects"][0]["regulation_groups"][1]["plan_regulations"][0]
    assert verbal["text_value"]["fin"] == VERBAL  # character by character (rule 6)
    again = templates.load_library(kb, out)
    second = tmp_path / "toinen.yaml"
    templates.save_library(kb, again, second)
    assert second.read_bytes() == out.read_bytes()  # the assistant's own file byte by byte


def test_changed_library_gets_next_version_and_keeps_unknown_fields(kb, library, tmp_path):
    library.templates[0].name = {"fin": "Uusi nimi"}
    data = templates.library_data(library)
    assert data["version"] == 5
    first = data["plan_objects"][0]
    assert first["name"] == {"fin": "Uusi nimi"}
    assert first["regulation_groups"][0]["plan_regulations"][0]["subject_identifiers"] == ["testitunniste"]
    assert first["regulation_groups"][0]["plan_regulations"][0]["regulation_number"] == 1


def test_changed_group_keeps_unknown_regulation_fields(kb, library):
    group = library.templates[0].groups[0]
    group.proposal.letter_code = "TP-1"
    assert group.changed
    out = templates.template_out(library.templates[0])
    regulation = out["regulation_groups"][0]["plan_regulations"][0]
    assert out["regulation_groups"][0]["letter_code"] == "TP-1"
    assert regulation["subject_identifiers"] == ["testitunniste"]


def test_existing_file_is_not_replaced_without_asking(kb, library, tmp_path):
    out = tmp_path / "olemassa.yaml"
    out.write_text("jotain", encoding="utf-8")
    with pytest.raises(templates.TemplateError, match="olemassa"):
        templates.save_library(kb, library, out)
    templates.save_library(kb, library, out, overwrite=True)


# --------------------------------------------------------------------------------------
# Templates from a conversion (K-7, K-8)


def test_templates_from_plan_project(kb, plan_project, tmp_path):
    library = templates.library_from_project(kb, plan_project)
    assert len(library.templates) == 38  # one per (feature type, group) of the test plan
    by_type = {t.layer_name for t in library.templates}
    assert by_type == {"Aluevaraus", "Osa-alue", "Viivat", "Pisteet"}
    first = library.templates[0]
    assert first.label == "A Asumisen alue"  # letter code and title
    assert first.underground == "02"  # maanpäällinen (K-6)
    result = templates.save_library(kb, library, tmp_path / "kaava_pohjat.yaml")
    assert len(result.saved) == 38 and result.version == 1
    text = (tmp_path / "kaava_pohjat.yaml").read_text(encoding="utf-8")
    assert "description: {}" not in text


def test_templates_from_text_conversion_use_the_group_type(kb, policies):
    text = (
        "@kartta Kartta 1\nKESKUSTATOIMINTOJEN ALUE\nAlue varataan julkisille ja yksityisille palveluille.\n"
    )
    project = convert_units(kb, parse(text).units, policies.resolve(), name="testi", map_title="Kartta 1")
    made, notes = templates.templates_from_project(kb, project)
    if project.units[0].proposal.results("virhe"):  # a group with rule errors is left out (K-5) ...
        assert made == [] and "sääntövirheitä" in notes[0]
        made, notes = templates.templates_from_project(kb, project, include_incomplete=True)
    # ... and taken along when asked; the type comes from the group (main use → aluevaraus)
    assert [(t.label, t.feature_type) for t in made] == [("C Keskustatoimintojen alue", "aluevaraus")]
    assert notes == []


# --------------------------------------------------------------------------------------
# Checks


def test_test_library_passes_the_checks(kb, library):
    checks = templates.check_library(kb, library)
    assert all(c.savable() for c in checks)
    assert not [r for c in checks for r in c.results if r.severity == "virhe"]


def test_template_rules(kb, library):
    point = library.templates[1]
    templates.set_feature_type(kb, point, "aluevaraus")  # verbal group only: no main use or sub-area
    empty = templates.new_template(kb, "Tyhjä", "piste", [])
    line = copy.deepcopy(library.templates[0])
    templates.set_feature_type(kb, line, "viiva")
    sub_area = copy.deepcopy(library.templates[0])
    templates.set_feature_type(kb, sub_area, "osa-alue")
    library.templates += [empty, line, sub_area]
    checks = templates.check_library(kb, library)
    rule_ids = [{(r.rule_id, r.severity) for r in c.results} for c in checks]
    assert {("R-24", "virhe"), ("R-26", "varoitus")} <= rule_ids[1]
    assert ("R-23", "virhe") in rule_ids[2]
    assert ("R-24", "virhe") in rule_ids[3]
    assert ("R-26", "varoitus") in rule_ids[4]
    assert not checks[2].savable() and checks[2].savable(include_incomplete=True)


def test_unknown_code_blocks_saving_always(kb, root, tmp_path):
    data = yaml.safe_load((root / LIBRARY).read_text(encoding="utf-8"))
    data["plan_objects"][1]["regulation_groups"][0]["plan_regulations"][0]["regulation_code"] = "eiOleKoodi"
    library = templates.load_library(kb, write(tmp_path / "virhe.yaml", data))
    checks = templates.check_library(kb, library)
    assert checks[1].blocking and "eiOleKoodi" in checks[1].blocking[0]
    assert not checks[1].savable(include_incomplete=True)
    result = templates.save_library(kb, library, tmp_path / "ulos.yaml", include_incomplete=True)
    assert [t.label for t in result.saved] == [library.templates[0].label]
    assert result.left_out[0][0] is library.templates[1]


def test_two_main_use_groups_in_one_template_is_an_error(kb, root):
    """T-35 (Syke 14.12.2026): Ryhti rejects a plan object with two main use groups (R-31)."""
    library = templates.load_library(kb, root / T35_TWO)
    (check,) = templates.check_library(kb, library)
    found = [r for r in check.results if r.rule_id == "R-31"]
    assert [(r.severity, r.ryhti_rules) for r in found] == [
        ("virhe", ["quality/req-planobject-multiple-principalintendeduse-not-allowed"])
    ]
    assert "C Keskustatoimintojen alue, TP Työpaikkojen alue" in found[0].message
    assert not check.savable() and check.savable(include_incomplete=True)
    assert kb.ryhti_message("quality/req-planobject-multiple-principalintendeduse-not-allowed")


def test_one_main_use_group_and_a_verbal_group_pass(kb, root):
    """T-35 comparison (Syke 14.12.2026: HTTP 200): no R-31, and no rule errors."""
    for path in (T35_COMPARISON, LIBRARY):
        checks = templates.check_library(kb, templates.load_library(kb, root / path))
        assert not [r for c in checks for r in c.results if r.rule_id == "R-31" or r.severity == "virhe"]


def test_duplicate_template_is_an_arho_note(kb, library):
    library.templates.append(copy.deepcopy(library.templates[1]))
    library.templates[-1].raw = None
    checks = templates.check_library(kb, library)
    assert [(r.rule_id, r.severity) for r in checks[-1].results if r.rule_id == "R-30"] == [("R-30", "arho")]
    assert checks[-1].savable()


# --------------------------------------------------------------------------------------
# Synthetic plan and the command line


def test_synthetic_plan_passes_the_schema(kb, library):
    pytest.importorskip("jsonschema")
    from kaavamaaraysavustaja.validation.schema import validate_plan

    data = templates.synthetic_plan(kb, library.templates)
    assert validate_plan(data, kb.load_schema()) == []
    assert len(data["planObjects"]) == 2 and len(data["planRegulationGroups"]) == 3
    assert {o["undergroundStatus"].rsplit("/", 1)[-1] for o in data["planObjects"]} == {"02"}
    first = data["planObjects"][0]["planObjectKey"]
    assert sum(r["planObjectKey"] == first for r in data["planRegulationGroupRelations"]) == 2


def test_synthetic_plan_objects_stay_inside_the_plan(kb, library):
    """Syke 14.12.2026: with 38 templates, objects after about 35 crossed the plan boundary."""
    point = library.templates[1]
    data = templates.synthetic_plan(kb, [library.templates[0]] + [point] * 40)
    (ring,) = data["geographicalArea"]["geometry"]["coordinates"]
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    for item in data["planObjects"]:
        geometry = item["geometry"]["geometry"]
        coords = geometry["coordinates"]
        points = coords[0] if geometry["type"] == "Polygon" else [coords]
        assert all(min(xs) <= x <= max(xs) and min(ys) <= y <= max(ys) for x, y in points)


def test_synthetic_plan_keys_are_uuids(kb, library):
    """Ryhti reads every key as a GUID: Syke refused ``<group key>/r1`` (14.12.2026, T-35)."""
    data = templates.synthetic_plan(kb, library.templates)
    keys = [
        item[name]
        for group in data["planRegulationGroups"]
        for name, items in (
            ("planRegulationKey", group.get("planRegulations") or []),
            ("planRecommendationKey", group.get("planRecommendations") or []),
        )
        for item in items
    ] + [g["planRegulationGroupKey"] for g in data["planRegulationGroups"]]
    assert len(keys) == 8  # 4 regulations, 1 recommendation, 3 groups
    for key in keys:
        uuid.UUID(key)


def test_cli_tee_and_tarkista(kb, root, tmp_path, capsys):
    cli.main(["kaava", str(root / "tests/data/kaava_asetukset.yaml"), "--ulos", str(tmp_path)])
    project = next(tmp_path.glob("*.kma.json"))
    out = tmp_path / "pohjat.yaml"
    capsys.readouterr()
    assert cli.main(["pohjat", "tee", str(project), "--ulos", str(out)]) == cli.EXIT_OK
    assert "Kaavakohdepohjia 38" in capsys.readouterr().out
    assert cli.main(["pohjat", "tee", str(project), "--ulos", str(out)]) == cli.EXIT_USAGE  # exists
    assert cli.main(["pohjat", "tarkista", str(out)]) == cli.EXIT_OK
    assert "Yhteenveto" in capsys.readouterr().out
    assert cli.main(["pohjat", "tarkista", str(root / "tests/data/kaava_asetukset.yaml")]) == cli.EXIT_USAGE


def test_knowledge_has_arho_layers_and_underground_codes(kb):
    assert templates.layer_names(kb) == {
        "aluevaraus": "Aluevaraus",
        "osa-alue": "Osa-alue",
        "viiva": "Viivat",
        "piste": "Pisteet",
    }
    assert kb.code("RY_MaanalaisuudenLaji", "02").name["fi"] == "Maanpäällinen"
    assert kb.code("RY_MaanalaisuudenLaji", "01").name["fi"] == "Maanalainen"
    assert kb.rules["kaava"]["oletukset"]["maanalaisuus"].endswith("/02")
