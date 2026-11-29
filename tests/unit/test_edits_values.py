"""Additional information with a number, range or period, and regulations added by the user
(feedback round 3, ADR-0020): core and dock logic."""

import json

import pytest
import yaml

from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core import workflow
from kaavamaaraysavustaja.core.hybrid import needs_model
from kaavamaaraysavustaja.core.model import Value
from kaavamaaraysavustaja.exporters import arho_yaml
from kaavamaaraysavustaja.exporters.report import markdown, plain_structure
from tests.unit.test_edits import QUALITY, main_infos, with_code
from tests.unit.test_workflow_palaute import unexplained_ids

SHARE = "kayttotarkoituksenOsuusKerrosalastaPros"
PERIOD = "valiaikainenMaarays"


def add(kb, request, project, info, *, target=0, **kwargs):
    unit = project.units[0]
    view = workflow.edit_view(kb, project, unit, request.edits)
    request.edits = workflow.add_info(
        kb, "yleiskaava", request.edits, unit, info, target=view.targets[target], **kwargs
    )
    return workflow.rule_based(kb, request)


def info_json(project, info):
    group = json.loads(workflow.ryhti_view(project, project.units[0].id).text)
    for reg in group["planRegulations"]:
        for item in reg.get("additionalInformations", []):
            if item["type"].endswith(f"/code/{info}"):
                return item.get("value")
    raise AssertionError(info)


# -- a number ----------------------------------------------------------------------------------


def test_number_value(kb):
    request, project = with_code(kb)
    again = add(kb, request, project, SHARE, number=30, basis="Toimistoja enintään 30 %")
    p = again.units[0].proposal
    info = p.regulations[0].additional_infos[-1]
    assert (info.type.value, info.value.data_type, info.value.number, info.value.unit) == (
        SHARE,
        "PositiveNumeric",
        30,
        "%",
    )
    assert info_json(again, SHARE) == {"dataType": "PositiveNumeric", "number": 30, "unitOfMeasure": "%"}
    assert workflow.schema_problems(kb, again) == {} and not p.results("virhe")
    assert any("arvolla 30 %" in r.claim and "Perustelu: Toimistoja" in r.claim for r in p.rationale)
    view = workflow.edit_view(kb, again, again.units[0], request.edits)
    assert view.targets[0].items[-1].label == "Käyttötarkoituksen osuus kerrosalasta (%): 30 % (lisäsit)"
    assert "Käyttötarkoituksen osuus kerrosalasta (%): 30 %" in " ".join(plain_structure(kb, p))
    assert f"{SHARE}=30 %" in markdown(again, kb)
    assert unexplained_ids(workflow.detail_html(kb, again.units[0])) == []
    assert not needs_model(again.units[0])


@pytest.mark.parametrize("number", [0, -5, "abc", 2.5, None, ""])
def test_number_must_be_a_positive_integer(kb, number):
    request, project = with_code(kb)
    unit = project.units[0]
    target = workflow.edit_view(kb, project, unit).targets[0]
    with pytest.raises(workflow.InputError, match="arvo"):
        workflow.add_info(kb, "yleiskaava", [], unit, SHARE, number=number, target=target)


def test_changing_a_number_replaces_it(kb):
    request, project = with_code(kb)
    again = add(kb, request, project, SHARE, number=30)
    unit = again.units[0]
    with pytest.raises(workflow.InputError, match="on jo"):
        add(kb, request, again, SHARE, number=30)
    target = workflow.edit_view(kb, again, unit, request.edits).targets[0]
    request.edits = workflow.add_info(kb, "yleiskaava", request.edits, unit, SHARE, number=40, target=target)
    labels = [i.label for i in workflow.edit_view(kb, again, unit, request.edits).targets[0].items]
    assert labels[1:] == [
        "Käyttötarkoituksen osuus kerrosalasta (%): 30 % – ⏳ poistetaan, kun ajat uudelleen",
        "Käyttötarkoituksen osuus kerrosalasta (%): 40 % – ⏳ lisätään, kun ajat uudelleen",
    ]
    assert workflow.pending_edits(again, request.edits) == 1
    third = workflow.rule_based(kb, request)
    shares = [i for i in third.units[0].proposal.regulations[0].additional_infos if i.type.value == SHARE]
    assert [i.value.number for i in shares] == [40]
    assert workflow.edit_view(kb, third, third.units[0], request.edits).pending == ""


# -- a period and a range ------------------------------------------------------------------------


def test_period_value(kb):
    request, project = with_code(kb)
    unit = project.units[0]
    target = workflow.edit_view(kb, project, unit).targets[0]
    with pytest.raises(workflow.InputError, match="ennen alkupäivää"):
        workflow.add_info(
            kb, "yleiskaava", [], unit, PERIOD, begin="2030-12-31", end="2027-01-01", target=target
        )
    with pytest.raises(workflow.InputError, match="vvvv-kk-pp"):
        workflow.add_info(
            kb, "yleiskaava", [], unit, PERIOD, begin="1.1.2027", end="2030-12-31", target=target
        )
    again = add(kb, request, project, PERIOD, begin="2027-01-01", end="2030-12-31")
    assert info_json(again, PERIOD) == {
        "dataType": "TimePeriodDateOnly",
        "begin": "2027-01-01",
        "end": "2030-12-31",
    }
    assert workflow.schema_problems(kb, again) == {}
    label = workflow.edit_view(kb, again, again.units[0], request.edits).targets[0].items[-1].label
    assert label == "Väliaikainen määräys: 1.1.2027–31.12.2030 (lisäsit)"
    library = arho_yaml.library(again, include_incomplete=True)  # the period is left out of the library
    assert "2027" not in arho_yaml.dumps(library)


# -- a temporary regulation: the period is optional (ADR-0021, P3-04) ---------------------------

PERIOD_NOTE = (
    "Väliaikainen määräys: aikaväli 1.1.2027–31.12.2030 ei siirry Arho-kirjastoon, koska kirjastomuodossa "
    "ei ole aikavälikenttää; Ryhti-JSONissa se on mukana (ryhmä TP Työpaikkojen ja elinkeinojen alue, jolla "
    "ympäristö asettaa toiminnan laadulle erityisiä vaatimuksia)."
)


def test_period_is_left_out_of_the_arho_library_and_told(kb, tmp_path):
    request, project = with_code(kb)
    again = add(kb, request, project, PERIOD, begin="2027-01-01", end="2030-12-31")
    p = again.units[0].proposal
    assert [(r.rule_id, r.severity) for r in p.rule_results if r.rule_id in ("R-21", "R-22")] == [
        ("R-22", "huomio")  # on an area reservation: the reservation itself is temporary
    ]
    library = arho_yaml.library(again, include_incomplete=True, kb=kb)
    loaded = yaml.safe_load(arho_yaml.dumps(library))
    infos = loaded["plan_regulation_groups"][0]["plan_regulations"][0]["additional_information"]
    assert {"type": PERIOD} in infos  # the information is there, its period is not
    assert loaded["description"].endswith(
        "Aikaväli ei siirry Arho-kirjastoon (kirjastomuodossa ei ole aikavälikenttää); Ryhti-JSONissa se on "
        "mukana: Väliaikainen määräys (TP)"
    )
    assert arho_yaml.notes(again, include_incomplete=True, kb=kb) == [PERIOD_NOTE]
    result = workflow.export(kb, again, tmp_path, "v", ["projekti", "markdown", "ryhti", "arho"])
    assert result.notes == [PERIOD_NOTE]
    assert workflow.export(kb, again, tmp_path, "w", ["projekti", "ryhti"]).notes == []  # no library
    report_text = result.paths["markdown"].read_text(encoding="utf-8")
    assert f"## Arho-kirjasto\n\n- {PERIOD_NOTE}\n" in report_text
    ryhti = json.loads(result.paths["ryhti"].read_text(encoding="utf-8"))
    assert "2030-12-31" in json.dumps(ryhti)  # the Ryhti JSON has the period


def test_temporary_regulation_without_a_period(kb):
    request, project = with_code(kb)
    unit = project.units[0]
    choice = next(c for c in workflow.info_choices(kb, "yleiskaava") if c.value == PERIOD)
    assert choice.value_optional and choice.label.endswith("– arvona aikaväli (valinnainen)")
    again = add(kb, request, project, PERIOD)  # no dates
    assert request.edits[-1].amount is None
    p = again.units[0].proposal
    info = next(i for i in p.regulations[0].additional_infos if i.type.value == PERIOD)
    assert info.value is None and info_json(again, PERIOD) is None
    found = {r.rule_id: r for r in p.rule_results if r.rule_id in ("R-21", "R-22")}
    assert {k: r.severity for k, r in found.items()} == {"R-21": "huomio", "R-22": "huomio"}
    assert "ei ole annettu arvoa: aikaväli" in found["R-21"].message
    assert "Ryhti hyväksyy lisätiedon ilman sitä" in found["R-21"].message
    assert not p.results("virhe") and workflow.schema_problems(kb, again) == {}
    view = workflow.edit_view(kb, again, again.units[0], request.edits)
    assert view.targets[0].items[-1].label == "Väliaikainen määräys (lisäsit)"
    with pytest.raises(workflow.InputError, match="on jo"):
        add(kb, request, again, PERIOD)
    assert arho_yaml.notes(again, include_incomplete=True, kb=kb) == []  # nothing left out
    # the settings file too: no value needed
    (edit,) = edit_log.parse_edits(kb, [{"otsikko": unit.heading, "lisaa": PERIOD}])
    assert edit.amount is None


def test_period_can_be_given_later_and_left_out_again(kb):
    request, project = with_code(kb)
    first = add(kb, request, project, PERIOD)
    unit = first.units[0]
    target = workflow.edit_view(kb, first, unit, request.edits).targets[0]
    request.edits = workflow.add_info(
        kb, "yleiskaava", request.edits, unit, PERIOD, begin="2027-01-01", end="2028-12-31", target=target
    )
    second = workflow.rule_based(kb, request)
    periods = [i for i in second.units[0].proposal.regulations[0].additional_infos if i.type.value == PERIOD]
    assert [(i.value.begin, i.value.end) for i in periods] == [("2027-01-01", "2028-12-31")]
    target = workflow.edit_view(kb, second, second.units[0], request.edits).targets[0]
    request.edits = workflow.add_info(kb, "yleiskaava", request.edits, second.units[0], PERIOD, target=target)
    assert workflow.pending_edits(second, request.edits) == 1
    third = workflow.rule_based(kb, request)
    periods = [i for i in third.units[0].proposal.regulations[0].additional_infos if i.type.value == PERIOD]
    assert [i.value for i in periods] == [None]  # an optional value left out replaces the period


def test_a_required_value_is_still_an_error(kb):
    request, project = with_code(kb)
    unit = project.units[0]
    missing = workflow.edit_for(
        unit, edit_log.ADD, edit_log.ref(kb, "RY_Kaavamaarayksen_Lisatiedonlaji", SHARE)
    )
    request.edits = [missing]
    p = workflow.rule_based(kb, request).units[0].proposal
    (finding,) = [r for r in p.results("virhe") if r.rule_id == "R-21"]
    assert "tarvitaan arvo: positiivinen kokonaisluku (%)" in finding.message


# -- units as in Arho (ADR-0021) and ranges in the Arho library --------------------------------


@pytest.mark.parametrize(
    ("info", "unit"),
    [
        ("kayttotarkoituksenOsuusKerrosalastaK-m2", "k-m2"),
        ("kayttotarkoituksenOsuusRakennustilavuudestaK-m3", "m3"),
        (SHARE, "%"),
    ],
)
def test_units_of_additional_information(kb, info, unit):
    request, project = with_code(kb)
    choice = next(c for c in workflow.info_choices(kb, "yleiskaava") if c.value == info)
    assert choice.unit == unit and choice.label.endswith(f"– arvona luku ({unit})")
    again = add(kb, request, project, info, number=2000)
    assert info_json(again, info) == {"dataType": "PositiveNumeric", "number": 2000, "unitOfMeasure": unit}
    library = yaml.safe_load(arho_yaml.dumps(arho_yaml.library(again, include_incomplete=True)))
    infos = library["plan_regulation_groups"][0]["plan_regulations"][0]["additional_information"]
    assert {"type": info, "value_data_type": "PositiveNumeric", "numeric_value": 2000, "unit": unit} in infos


def test_range_goes_to_the_arho_library(kb):
    """Arho's AttributeValue.from_template_dict reads numeric_range_min and numeric_range_max."""
    edits = edit_log.parse_edits(
        kb, [{"yksikko": "u001", "lisaa": "kerroksetJotaMaaraysKoskee", "arvo": [1, 2]}]
    )
    request, project = with_code(kb)
    request.edits = edits
    again = workflow.rule_based(kb, request)
    library = yaml.safe_load(arho_yaml.dumps(arho_yaml.library(again, include_incomplete=True)))
    infos = library["plan_regulation_groups"][0]["plan_regulations"][0]["additional_information"]
    assert {
        "type": "kerroksetJotaMaaraysKoskee",
        "value_data_type": "NumericRange",
        "numeric_range_min": 1,
        "numeric_range_max": 2,
    } in infos  # no unit: none in Arho's configuration (empty values are dropped)
    # a regulation value that is a range, with a unit
    value = Value("PositiveNumericRange", number=1, number_max=3, unit="kerrosta")
    assert arho_yaml.value_fields(value) == {
        "value_data_type": "PositiveNumericRange",
        "numeric_range_min": 1,
        "numeric_range_max": 3,
        "unit": "kerrosta",
    }
    assert arho_yaml.value_fields(Value("TimePeriodDateOnly", begin="2027-01-01", end="2027-12-31")) == {}
    assert "description" in library and "Aikaväli" not in library["description"]


def test_range_value(kb):
    edits = edit_log.parse_edits(
        kb, [{"yksikko": "u001", "lisaa": "kerroksetJotaMaaraysKoskee", "arvo": [1, 2]}]
    )
    assert (edits[0].amount.data_type, edits[0].amount.number, edits[0].amount.number_max) == (
        "NumericRange",
        1,
        2,
    )
    request, project = with_code(kb)
    request.edits = edits
    again = workflow.rule_based(kb, request)
    assert info_json(again, "kerroksetJotaMaaraysKoskee") == {
        "dataType": "NumericRange",  # the only type Syke allows (29.11.2026)
        "minimumValue": 1,
        "maximumValue": 2,
    }
    assert workflow.schema_problems(kb, again) == {}
    assert edit_log.amount_text(edits[0].amount) == "1–2"
    with pytest.raises(edit_log.EditError, match="pienempi"):
        edit_log.make_amount(kb, "kerroksetJotaMaaraysKoskee", number=3, number_max=1)


def test_r21_value_of_the_right_kind(kb):
    request, project = with_code(kb)
    unit = project.units[0]
    no_value = workflow.edit_for(
        unit, edit_log.ADD, edit_log.ref(kb, "RY_Kaavamaarayksen_Lisatiedonlaji", PERIOD)
    )
    request.edits = [no_value]
    p = workflow.rule_based(kb, request).units[0].proposal
    # the period is optional (ADR-0021): a note, not an error
    (finding,) = [r for r in p.rule_results if r.rule_id == "R-21"]
    assert finding.severity == "huomio" and "ei ole annettu arvoa: aikaväli" in finding.message
    wrong = workflow.edit_for(
        unit,
        edit_log.ADD,
        edit_log.ref(kb, "RY_Kaavamaarayksen_Lisatiedonlaji", SHARE),
        amount=edit_log.make_amount(kb, PERIOD, begin="2027-01-01", end="2027-12-31"),
    )
    request.edits = [wrong]
    p = workflow.rule_based(kb, request).units[0].proposal
    assert [r.rule_id for r in p.results("virhe")] == ["R-21"]


# -- regulations added and removed by the user -------------------------------------------------


def test_add_a_second_main_use(kb):
    request, project = with_code(kb)
    unit = project.units[0]
    view = workflow.edit_view(kb, project, unit)
    assert [(r.label, r.button) for r in view.regulations] == [
        ("Työpaikkojen alue (tyopaikkojenAlue) – päämääräys (avustajan ehdotus)", "Poista kaavamääräys")
    ]
    with pytest.raises(workflow.InputError, match="on jo"):
        workflow.add_regulation(kb, "yleiskaava", [], unit, "tyopaikkojenAlue", view=view)
    with pytest.raises(workflow.InputError, match="listasta"):
        workflow.add_regulation(kb, "yleiskaava", [], unit, "sallittuKerrosala", view=view)  # a quantity
    request.edits = workflow.add_regulation(
        kb, "yleiskaava", [], unit, "asumisenAlue", view=view, basis="Sekoittunut"
    )
    pending = workflow.edit_view(kb, project, unit, request.edits)
    assert pending.regulations[-1].label == "Asumisen alue (asumisenAlue) – ⏳ lisätään, kun ajat uudelleen"
    again = workflow.rule_based(kb, request)
    unit = again.units[0]
    p = unit.proposal
    structural = [r for r in p.regulations if not (r.value and r.value.data_type == "LocalizedText")]
    assert [(r.type.value, [i.type.value for i in r.additional_infos]) for r in structural] == [
        ("tyopaikkojenAlue", ["paakayttotarkoitus"]),
        ("asumisenAlue", ["paakayttotarkoitus"]),
    ]
    assert not p.results("virhe") and p.status == "muokattu"
    assert workflow.schema_problems(kb, again) == {}
    assert any(
        r.claim.startswith(
            "Käyttäjä lisäsi kaavamääräyksen ”Asumisen alue” (asumisenAlue) lisätiedolla ”Pääkäyttötarkoitus”"
        )
        and r.claim.endswith("Perustelu: Sekoittunut.")
        for r in p.rationale
    )
    view = workflow.edit_view(kb, again, unit, request.edits)
    assert [t.label for t in view.targets] == [
        "Päämääräys: Työpaikkojen alue (tyopaikkojenAlue)",
        "Määräys: Asumisen alue (asumisenAlue)",
    ]
    assert view.regulations[-1].label == "Asumisen alue (asumisenAlue) (lisäsit)"
    # Additional information for the added regulation
    request.edits = workflow.add_info(kb, "yleiskaava", request.edits, unit, QUALITY, target=view.targets[1])
    third = workflow.rule_based(kb, request)
    added = next(r for r in third.units[0].proposal.regulations if r.type.value == "asumisenAlue")
    assert [i.type.value for i in added.additional_infos] == ["paakayttotarkoitus", QUALITY]
    assert [r.key for r in third.units[0].proposal.regulations] == [
        r.key for r in workflow.rule_based(kb, request).units[0].proposal.regulations
    ]  # stable keys


def test_added_regulation_matches_an_annex_row(kb):
    request, project = with_code(kb, "teollisuusalue")
    unit = project.units[0]
    request.edits = workflow.add_regulation(kb, "yleiskaava", [], unit, "varastoalue")
    p = workflow.rule_based(kb, request).units[0].proposal
    assert p.letter_code == "T"  # Katja annex 4: Teollisuus- ja varastoalue
    assert any("vastaa liitteen 4 riviä 14" in r.claim for r in p.rationale)


def test_regulation_of_another_kind_is_checked(kb):
    request, project = with_code(kb)
    unit = project.units[0]
    request.edits = workflow.add_regulation(kb, "yleiskaava", [], unit, "kehittamisvyohyke")
    p = workflow.rule_based(kb, request).units[0].proposal
    added = next(r for r in p.regulations if r.type.value == "kehittamisvyohyke")
    assert added.additional_infos == []  # not an area reservation: no main use given
    assert "R-08" in [r.rule_id for r in p.results("virhe")]


def test_remove_and_restore_a_regulation(kb):
    request, project = with_code(kb)
    unit = project.units[0]
    request.edits = workflow.add_regulation(kb, "yleiskaava", [], unit, "asumisenAlue")
    again = workflow.rule_based(kb, request)
    unit = again.units[0]
    main = workflow.edit_view(kb, again, unit, request.edits).regulations[0]
    request.edits = workflow.change_regulation(request.edits, unit, main)
    assert workflow.edit_view(kb, again, unit, request.edits).regulations[0].button == "Peru poisto"
    third = workflow.rule_based(kb, request)
    unit = third.units[0]
    assert main_infos(third.units[0].proposal) == [("paakayttotarkoitus", None)]
    assert third.units[0].proposal.regulations[0].type.value == "asumisenAlue"  # now the main regulation
    assert any(
        r.claim.startswith("Käyttäjä poisti kaavamääräyksen ”Työpaikkojen alue”")
        for r in third.units[0].proposal.rationale
    )
    removed = next(
        r for r in workflow.edit_view(kb, third, unit, request.edits).regulations if r.state == "poistettu"
    )
    assert (removed.label, removed.button) == (
        "Työpaikkojen alue (tyopaikkojenAlue) – poistit (ei ryhmässä)",
        "Palauta kaavamääräys",
    )
    request.edits = workflow.change_regulation(request.edits, unit, removed)
    assert [e.action for e in request.edits] == ["lisaa_maarays"]
    restored = workflow.rule_based(kb, request).units[0].proposal
    assert [r.type.value for r in restored.regulations][:2] == ["tyopaikkojenAlue", "asumisenAlue"]


def test_settings_file_regulations_and_values(kb):
    items = [
        {"otsikko": "X", "lisaa_maarays": "asumisenAlue", "perustelu": "sekoittunut"},
        {"otsikko": "X", "poista_maarays": "tyopaikkojenAlue"},
        {"otsikko": "X", "lisaa": SHARE, "arvo": 30},
        {"otsikko": "X", "lisaa": PERIOD, "arvo": {"alku": "2027-01-01", "loppu": "2030-12-31"}},
    ]
    edits = edit_log.parse_edits(kb, items)
    assert [e.action for e in edits] == [
        "lisaa_maarays",
        "poista_maarays",
        "lisaa_lisatieto",
        "lisaa_lisatieto",
    ]
    assert edits[0].info is None and edits[0].regulation.value == "asumisenAlue"
    assert edits[2].amount.number == 30 and edits[3].amount.end == "2030-12-31"
    for bad, message in (
        ({"otsikko": "X", "lisaa": SHARE}, "tarvitaan arvo"),
        ({"otsikko": "X", "lisaa": SHARE, "arvo": 0}, "suurempi kuin 0"),
        ({"otsikko": "X", "lisaa": PERIOD, "arvo": "2027"}, "alku: vvvv-kk-pp"),
        ({"otsikko": "X", "lisaa_maarays": "eiOle"}, "ei ole koodistossa"),
        ({"otsikko": "X", "lisaa": QUALITY, "lisaa_maarays": "asumisenAlue"}, "anna yksi"),
    ):
        with pytest.raises(edit_log.EditError, match=message):
            edit_log.parse_edits(kb, [bad])


def test_project_round_trip_with_values_and_regulations(kb, tmp_path):
    from kaavamaaraysavustaja.core.model import ConversionProject

    request, project = with_code(kb)
    unit = project.units[0]
    request.edits = workflow.add_regulation(kb, "yleiskaava", [], unit, "asumisenAlue")
    again = add(kb, request, workflow.rule_based(kb, request), SHARE, number=30)
    path = workflow.export(kb, again, tmp_path, "p", ["projekti"]).paths["projekti"]
    loaded = ConversionProject.load(path)
    assert loaded == again and workflow.pending_edits(loaded, loaded.edits) == 0
    assert {e.action for e in loaded.edits} == {"lisaa_maarays", "lisaa_lisatieto"}
