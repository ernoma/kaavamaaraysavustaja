"""ADR-0032 part F: the fields Arho's styles read, the rows of the layers and the style files."""

import re

import pytest

from kaavamaaraysavustaja.core import geometry, national_map, plan
from kaavamaaraysavustaja.core.model import (
    AdditionalInfo,
    CodeRef,
    GroupProposal,
    Regulation,
    SourceUnit,
    Value,
)

BASE = "http://uri.suomi.fi/codelist/rytj/"


def kind(code):
    return CodeRef(f"{BASE}RY_Kaavamaarayslaji/code/{code}")


def info(code, value=None):
    return AdditionalInfo(CodeRef(f"{BASE}RY_Kaavamaarayksen_Lisatiedonlaji/code/{code}"), value)


def unit(*regulations, letter_code=None):
    proposal = GroupProposal("k", "kaavakohde", letter_code=letter_code, regulations=list(regulations))
    return SourceUnit("R-1", "kaavakohde", "", "", heading="OTSIKKO", proposal=proposal)


def test_main_use_and_verbal_value():
    text = Value("LocalizedText", text={"fin": "Teksti."})
    fields = national_map.style_fields(
        [
            unit(
                Regulation(
                    "a",
                    kind("asumisenAlue"),
                    additional_infos=[info("paakayttotarkoitus"), info("olemassaOleva")],
                ),
                Regulation("b", kind("sanallinenMaarays"), value=text),
                letter_code="A",
            )
        ]
    )
    assert fields["primary_use"] == {"asumisenAlue": {"olemassaOleva": [{}]}}  # the role itself is left out
    assert fields["sub_area"] is None
    assert set(fields["type_regulations"]["asumisenAlue"]) == {"paakayttotarkoitus", "olemassaOleva"}
    assert fields["regulation_values"] == {"sanallinenMaarays": {"text_value": {"fin": "Teksti."}}}
    assert fields["short_names"] == ["A"]


def test_sub_area_with_targets_and_two_groups():
    def target(code):
        return info("kayttotarkoituskohdistus", Value("Code", code=kind(code)))

    zone = Regulation(
        "a",
        kind("kehittamisvyohyke"),
        additional_infos=[info("osaAlue"), target("virkistysalue"), target("matkailupalvelujenAlue")],
    )
    fields = national_map.style_fields(
        [unit(zone, letter_code="kk"), unit(Regulation("b", kind("melualue")))]
    )
    targets = fields["sub_area"]["kehittamisvyohyke"]["kayttotarkoituskohdistus"]
    assert [t["code_value"] for t in targets] == ["virkistysalue", "matkailupalvelujenAlue"]
    assert set(fields["type_regulations"]) == {"kehittamisvyohyke", "melualue"}
    assert fields["short_names"] == ["kk"] and fields["primary_use"] is None


def test_values():
    assert national_map.value_fields(None) == {}
    assert national_map.value_fields(Value("PositiveNumeric", number=0, unit="k-m2")) == {
        "numeric_value": 0,
        "unit": "k-m2",
    }
    ranged = Value("PositiveNumericRange", number=1, number_max=3)
    assert national_map.value_fields(ranged) == {"numeric_range_min": 1, "numeric_range_max": 3}


def test_rows_are_the_exported_objects(kb, root):
    settings = plan.load_settings(root / "tests/data/kaava_asetukset.yaml")
    project = plan.build(kb, settings, plan.read_sources(settings)).project
    rows = national_map.map_rows(kb, project)
    objects, _ = geometry.export_objects(kb, project)
    assert list(rows) == ["piste", "viiva", "osa-alue", "aluevaraus"]
    assert sum(len(r) for r in rows.values()) == len(objects)
    main = geometry.main_use_keys(project)  # an open question K5 or K17: no main use yet
    assert sum(1 for r in rows["aluevaraus"] if r["primary_use"]) == sum(
        1 for o in objects if o.feature.key in main
    )
    assert not any(r["primary_use"] for name in ("piste", "viiva", "osa-alue") for r in rows[name])
    assert all(r["otsikko"] and "/" in r["lahde"] for group in rows.values() for r in group)


@pytest.mark.parametrize("level", ["yleiskaava", "maakuntakaava", "asemakaava"])
def test_style_files(level):
    for feature_type in national_map.LAYER_NAMES:
        path = national_map.style_file(level, feature_type)
        text = path.read_text(encoding="utf-8")
        assert 'type="RuleRenderer"' in text and 'filter="ELSE"' in text
        for name in set(re.findall(r"map_\w+\(\s*&quot;(\w+)&quot;", text)):
            assert name in {*national_map.MAP_FIELDS, "regulations_values"}, name  # a typo in Arho
    assert national_map.style_file("poikkeamispaatos", "piste") is None


def test_source_and_licence_are_told():
    source = (national_map.STYLE_DIR / "LAHDE.md").read_text(encoding="utf-8")
    assert "072fb473371c58e17ee9514c22f11d418d209662" in source and "versio 2" in source
    assert "Version 2, June 1991" in (national_map.STYLE_DIR / "LICENSE").read_text(encoding="utf-8")


def test_summary_tells_why_an_object_is_grey():
    text, tooltip = national_map.summary(10, [])
    assert "10 kaavakohdetta" in text and "Kaikille löytyi" in text and tooltip == ""

    def row(title, **fields):
        return {**dict.fromkeys(national_map.MAP_FIELDS), "otsikko": title, **fields}

    verbal = row(
        "ALUEKESKUS", regulation_values={"sanallinenMaarays": {}}, sub_area={"sanallinenMaarays": {}}
    )
    coded = row("LIITTYMÄ", type_regulations={"liittyma": {}}, regulation_values={"sanallinenMaarays": {}})
    text, tooltip = national_map.summary(10, [verbal, coded, coded])
    assert "Harmaalla 3 (1: vain sanallinen määräys" in text and "2: Arhossa ei ole tyyliä" in text
    assert "ALUEKESKUS (1)" in tooltip and "LIITTYMÄ (2)" in tooltip
