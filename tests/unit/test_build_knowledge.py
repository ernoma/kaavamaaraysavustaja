import json

import pytest
import yaml

from tools import build_knowledge as bk


def sheet_findings(result, sheet, counted=True):
    return [f for f in result.findings if f.sheet == sheet and ((f.category in bk.COUNTED) == counted)]


def test_committed_knowledge_matches_fresh_build(build_result, root):
    stale = [path for path, content in build_result.files.items() if (root / path).read_bytes() != content]
    assert stale == [], "aja python tools/build_knowledge.py"


def test_row_counts(build_result):
    assert build_result.row_counts == {"Asemakaava": 256, "Yleiskaava": 360, "Maakuntakaava": 226}


def test_yleiskaava_has_9_conflicting_values(build_result):
    findings = sheet_findings(build_result, "Yleiskaava")
    assert len(findings) == 9
    values = {(f.row, f.category) for f in findings}
    assert (162, bk.RETIRED) in values  # muuArkeologinenKohde
    assert (46, bk.WRONG_COLUMN) in values  # tuulivoimalaAlue as lisätiedon laji
    assert (335, bk.PARSE) in values  # code;registryCode=...
    # oikeusvaik_YK 11 / 12 (rows 358-361) are known since TP-2026.12-2: nothing open
    assert all(f.category != bk.UNKNOWN_CODELIST for f in findings)
    assert all(f.resolved for f in findings)


def test_other_sheets(build_result):
    assert len(sheet_findings(build_result, "Asemakaava")) == 5
    assert len(sheet_findings(build_result, "Maakuntakaava")) == 6
    assert all(f.resolved for f in sheet_findings(build_result, "Asemakaava"))
    assert all(f.resolved for f in sheet_findings(build_result, "Maakuntakaava"))
    whitespace = [
        f for f in sheet_findings(build_result, "Asemakaava", counted=False) if f.category == bk.WHITESPACE
    ]
    assert len(whitespace) == 5


def annex(build_result):
    return yaml.safe_load(build_result.files["knowledge/" + bk.ANNEX4_FILE])["kaavalajit"]


def test_annex_standard_regulation(build_result):
    entries = [e for e in annex(build_result)["yleiskaava"] if e["kirjaintunnus"] == "C"]
    assert entries[0]["otsikko"] == "Keskustatoimintojen alue"
    assert entries[0]["kaavamaarayslajit"] == ["keskustatoimintojenAlue"]
    assert entries[0]["lisatiedot"] == [{"laji": "paakayttotarkoitus"}]


def test_annex_corrections_applied(build_result):
    rows = {e["rivi"]: e for e in annex(build_result)["yleiskaava"]}
    assert rows[46]["lisatiedot"] == [
        {"laji": "paakayttotarkoitus"},
        {
            "laji": "kayttotarkoituskohdistus",
            "arvo": {"koodisto": bk.REGULATION_TYPE, "koodi": "tuulivoimalaAlue"},
        },
    ]
    assert rows[46]["korjaukset"] == ["YK-046-a", "YK-046-b", "YK-046-c"]
    assert rows[162]["kaavamaarayslajit"] == ["arkeologinenKohde"]
    assert "avoimet_havainnot" not in rows[358]  # oikeusvaik_YK in the knowledge base


def test_annex_has_no_retired_or_unknown_types(build_result, index):
    for entries in annex(build_result).values():
        for entry in entries:
            for code in entry["kaavamaarayslajit"]:
                assert isinstance(code, str), entry
                assert index.get(bk.REGULATION_TYPE, code).is_valid, entry


def test_correction_with_wrong_original_fails(root, index):
    checker = bk.CodeChecker(index.data["codelists"], set())
    wrong = {
        "id": "X-1",
        "valilehti": "Yleiskaava",
        "rivi": 162,
        "sarake": "kaavamaarayslaji_koodi",
        "alkuperainen": "http://uri.suomi.fi/codelist/rytj/RY_Kaavamaarayslaji/code/jokuMuu",
        "korjattu": None,
    }
    with pytest.raises(SystemExit, match="X-1"):
        bk.read_annex(bk.single(root, bk.ANNEX_SOURCE), checker, [wrong])


def test_quality_report(build_result):
    report = build_result.files[bk.QUALITY_REPORT].decode("utf-8")
    assert "| Yleiskaava | 360 | 9 | 9 | 0 |" in report
    assert "muuArkeologinenKohde" in report


def test_schema_structure(build_result):
    schema = json.loads(build_result.files["knowledge/" + bk.SCHEMA_FILE])
    defs = schema["$defs"]
    assert set(bk.SCHEMA_ROOTS) <= set(defs)
    text = json.dumps(schema)
    assert "#/components/" not in text
    assert '"nullable"' not in text
    assert defs["PlanRegulationGroup"]["required"] == [
        "planRegulationGroupKey",
        "planRegulations",
        "titleOfPlanRegulation",
    ]


def test_schema_validates_example_group(build_result):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(build_result.files["knowledge/" + bk.SCHEMA_FILE])
    uri = "http://uri.suomi.fi/codelist/rytj/"
    group = {
        "planRegulationGroupKey": "6f1d2c9e-0000-4000-8000-000000000001",
        "titleOfPlanRegulation": {"fin": "Täydentyvä keskusta"},
        "letterIdentifier": "c-1",
        "groupNumber": None,
        "planRegulations": [
            {
                "planRegulationKey": "0b7e0000-0000-4000-8000-000000000002",
                "lifeCycleStatus": uri + "kaavaelinkaari/code/13",
                "type": uri + "RY_Kaavamaarayslaji/code/kehittamisvyohyke",
                "additionalInformations": [
                    {"type": uri + "RY_Kaavamaarayksen_Lisatiedonlaji/code/osaAlue"},
                    {
                        "type": uri + "RY_Kaavamaarayksen_Lisatiedonlaji/code/kayttotarkoituskohdistus",
                        "value": {
                            "dataType": "Code",
                            "code": uri + "RY_Kaavamaarayslaji/code/keskustatoimintojenAlue",
                            "codeList": uri + "RY_Kaavamaarayslaji",
                        },
                    },
                ],
            }
        ],
    }
    validator_schema = {"$ref": "#/$defs/PlanRegulationGroup", "$defs": schema["$defs"]}
    jsonschema.validate(group, validator_schema)
    group["planRegulations"][0]["type"] = uri + "RY_Kaavamaarayslaji/code/eiOle"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(group, validator_schema)


def test_validation_messages(build_result):
    text = build_result.files["knowledge/" + bk.MESSAGES_FILE].decode("utf-8-sig")
    lines = [line for line in text.splitlines() if line[:1].isdigit()]
    assert text.startswith("Nro,Sääntö_ID_en")
    assert "req-codelist-codevalue-headerlevel" in text
    assert len(lines) >= 240


# -- value types and units from Arho's configuration (ADR-0021) ---------------------------------


def value_types(build_result):
    return yaml.safe_load(build_result.files["knowledge/" + bk.VALUE_TYPES_FILE])


def test_value_types_from_arho_configuration(build_result, root):
    data = value_types(build_result)
    infos, regulations = data["lisatiedot"], data["kaavamaaraykset"]
    # from lahtoaineistot/arho/additional_information.yaml (Arho's spelling of the units)
    assert infos["kerroksetJotaMaaraysKoskee"] == {
        "arvo": "muu",
        "arvotyyppi": "NumericRange",  # the only type Syke allows for floors (29.11.2026)
        "mittayksikko": None,
        "kuvaus": "arvoväli (kerrokset, esim. 1–1)",
        "lahde": "arho",
    }
    units = {code: spec.get("mittayksikko") for code, spec in infos.items() if spec["arvo"] == "muu"}
    assert units["kayttotarkoituksenOsuusKerrosalastaK-m2"] == "k-m2"
    assert units["kayttotarkoituksenOsuusRakennustilavuudestaK-m3"] == "m3"
    assert units["kayttotarkoituksenOsuusKerrosalastaPros"] == "%"
    assert infos["autopaikkojenSijoittuminenSallittu"]["arvotyyppi"] == "PositiveNumeric"
    assert infos["rakennusluvanPeruste"] == {
        "arvo": "koodi",
        "arvotyyppi": "Code",
        "koodisto": "oikeusvaik_YK",
        "lahde": "arho",
    }
    # the assistant's own addition: Arho has no value field for a temporary regulation
    temporary = infos["valiaikainenMaarays"]
    assert (temporary["arvotyyppi"], temporary["valinnainen"], temporary["lahde"]) == (
        "TimePeriodDateOnly",
        True,
        "avustaja",
    )
    assert "Syken testiympäristö" in temporary["peruste"]
    # regulations (kaavamaaraykset.yaml); header-level codes (category_only) are left out
    assert regulations["sallittuKerrosala"] == {"arvotyyppi": "PositiveNumeric", "mittayksikko": "k-m2"}
    assert regulations["tehokkuusluku"] == {"arvotyyppi": "PositiveDecimal", "mittayksikko": "k-m2/m2"}
    assert regulations["maaraAikainenRakentamisrajoitus"]["arvotyyppi"] == "LocalizedText"
    assert "rakentamisenMaara" not in regulations and "viheralue" not in regulations
    # the sources are pinned and checksummed (copied byte by byte, LAHDE.md)
    manifest = yaml.safe_load(build_result.files["knowledge/manifest.yaml"])
    assert manifest["arvotyypit"] == bk.VALUE_TYPES_FILE
    for source in (bk.ARHO_INFO_SOURCE, bk.ARHO_REGULATION_SOURCE):
        sha = bk.sha256_bytes((root / source).read_bytes())
        assert manifest["lahteet"][source] == sha
        assert data["lahteet"]["arho"]["tiedostot"][source]["sha256"] == sha
    assert data["lahteet"]["arho"]["commit"] == "fe456a8bac3e80df5b556ced9b667ba691ce7f72"
    assert (root / bk.ARHO_INFO_SOURCE).read_bytes().startswith(b"version: 1\nadditional_information:\n")


@pytest.fixture(scope="module")
def value_sources(root, index):
    def load(relative):
        return yaml.safe_load((root / relative).read_text(encoding="utf-8"))

    rules = load("knowledge/" + bk.RULES_FILE)
    openapi = json.loads((root / bk.OPENAPI_SOURCE).read_text(encoding="utf-8"))
    return {
        "info_config": load(bk.ARHO_INFO_SOURCE),
        "regulation_config": load(bk.ARHO_REGULATION_SOURCE),
        "additions": rules["lisatietojen_arvot"],
        "vocabulary": load("knowledge/" + bk.VOCABULARY_FILE),
        "codelists": index.data["codelists"],
        "data_types": bk.ryhti_data_types(openapi),
    }


def test_vocabulary_units_are_checked_against_arho(value_sources):
    """The quantities of the vocabulary must have Arho's value type and unit (sanasto_v1.yaml)."""
    old = {"yksikko": "k-m²", "kaavamaarayslaji": "sallittuKerrosala", "arvotyyppi": "PositiveNumeric"}
    with pytest.raises(SystemExit, match="mittayksikko 'k-m²', Arhon asetuksissa 'k-m2'"):
        bk.build_value_types(
            **{**value_sources, "vocabulary": {"suureet": [{**old, "mittayksikko": "k-m²"}]}}
        )
    unknown = {"suureet": [{"yksikko": "x", "kaavamaarayslaji": "vihertehokkuusX"}]}
    with pytest.raises(SystemExit, match="ei ole Arhon asetuksissa"):
        bk.build_value_types(**{**value_sources, "vocabulary": unknown})
    # both spellings are recognised in the text; the unit written is Arho's
    entries = [
        e for e in value_sources["vocabulary"]["suureet"] if e["kaavamaarayslaji"] == "sallittuKerrosala"
    ]
    assert {e["yksikko"] for e in entries} == {"k-m²", "k-m2"}
    assert {e["mittayksikko"] for e in entries} == {"k-m2"}


@pytest.mark.parametrize(
    ("addition", "message"),
    [
        ({"kerroksetJotaMaaraysKoskee": {"arvotyyppi": "NumericRange", "kuvaus": "x"}}, "sama kuin Arhon"),
        ({"kerroksetJotaMaaraysKoskee": {"mittayksikko": "kpl", "kuvaus": "x"}}, "tarvitsee perusteen"),
        ({"kerroksetJotaMaaraysKoskee": {"kuvaus": "x", "vari": "x"}}, "tuntemattomat kentät vari"),
        ({"eiOleKoodistossa": {"arvotyyppi": "PositiveNumeric", "kuvaus": "x"}}, "ei ole koodistossa"),
        ({"valiaikainenMaarays": {"kuvaus": "x"}}, "arvotyyppi tarvitaan"),
        ({"valiaikainenMaarays": {"arvotyyppi": "Period", "kuvaus": "x"}}, "ei ole Ryhdin dataType"),
        ({"valiaikainenMaarays": {"arvotyyppi": "TimePeriodDateOnly"}}, "kuvaus"),
        (
            {
                "valiaikainenMaarays": {
                    "arvotyyppi": "TimePeriodDateOnly",
                    "kuvaus": "x",
                    "valinnainen": "kyllä",
                }
            },
            "true tai false",
        ),
    ],
)
def test_wrong_value_additions_fail(value_sources, addition, message):
    additions = {k: v for k, v in value_sources["additions"].items() if k not in addition} | addition
    with pytest.raises(SystemExit, match=message):
        bk.build_value_types(**{**value_sources, "additions": additions})


def test_deviation_from_arho_needs_a_reason(value_sources):
    additions = dict(value_sources["additions"])
    additions["kayttotarkoituksenOsuusKerrosalastaK-m2"] = {
        "mittayksikko": "k-m²",
        "kuvaus": "positiivinen kokonaisluku (k-m²)",
        "peruste": "esimerkki: jos Ryhti ei hyväksyisi Arhon yksikköä",
    }
    infos = bk.build_value_types(**{**value_sources, "additions": additions})["lisatiedot"]
    entry = infos["kayttotarkoituksenOsuusKerrosalastaK-m2"]
    assert (entry["mittayksikko"], entry["lahde"]) == ("k-m²", "avustaja (poikkeaa Arhosta)")


def test_temporary_regulations_in_the_rules_exist(index):
    rules = {"maaraaikaiset": {"lisatieto": "valiaikainenMaarays", "kaavamaarayslajit": ["eiOle"]}}
    with pytest.raises(SystemExit, match="eiOle"):
        bk.check_rule_codes(rules, index.data["codelists"])
    no_list = {"versio": 4, "saannot": [{"tunnus": "R-01", "vakavuus": "virhe", "tarkistus": "x"}]}
    with pytest.raises(SystemExit, match="maaraaikaiset"):
        bk.check_hand_maintained(bk.RULES_FILE, no_list)
