"""The user's version of a group (ADR-0022): saving, restoring, re-runs, staleness, migration
from the change lists of 0.3.4–0.3.6, settings files and exports. Examples are master plans
(yleiskaava): the plan of feedback P3-02–P3-04 – Työpaikkojen alue + Asumisen alue, the share
30 % for Asumisen alue, removal, a temporary regulation for a temporary building restriction."""

import json

import pytest
import yaml

from kaavamaaraysavustaja.core import editor, versions, workflow
from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core.model import ConversionProject
from kaavamaaraysavustaja.core.policy import PolicyError, load_settings

HEADING = "TYÖPAIKKOJEN ALUE"
TEXT = "Alue varataan toimisto- ja palvelutyöpaikoille. Alueelle voi sijoittaa myös asumista."
SHARE = "kayttotarkoituksenOsuusKerrosalastaPros"
PERIOD = "valiaikainenMaarays"
MRR_HEADING = "ALUE, JOTA KOSKEE MÄÄRÄAIKAINEN RAKENTAMISRAJOITUS"
MRR_TEXT = "Alueella on voimassa maankäyttö- ja rakennuslain 43 §:n mukainen rakentamisrajoitus."


def convert(kb, text=TEXT, heading=HEADING, code="TP", **kwargs):
    request = workflow.ConversionRequest(text=text, heading=heading, letter_code=code, **kwargs)
    return request, workflow.rule_based(kb, request)


def card(view, code):
    return next(c for c in view.cards if c.code == code)


def edited_p3(kb):
    """P3-02: Asumisen alue added, the share 30 % on Asumisen alue (not on Työpaikkojen alue)."""
    request, project = convert(kb)
    unit = project.units[0]
    draft = editor.start(project, unit)
    index = editor.add_regulation(kb, "yleiskaava", draft, "asumisenAlue")
    editor.add_info(kb, "yleiskaava", draft, index, SHARE, number=30)
    verbal = card(editor.view(kb, project, unit, draft), "sanallinenMaarays").index
    editor.add_verbal_class(kb, draft, verbal, "kehittamisperiaate")
    editor.save(kb, project, unit, draft)
    return request, project, unit


def infos(proposal, code):
    reg = next(r for r in proposal.regulations if r.type.value == code)
    return [(i.type.value, edit_log.amount_text(i.value) or None) for i in reg.additional_infos]


# -- saving and restoring --------------------------------------------------------------------


def test_save_makes_the_users_version_and_it_shows_at_once(kb):
    _, project, unit = edited_p3(kb)
    p = unit.proposal
    assert p.status == "muokattu" and unit.assistant_proposal is not None
    assert infos(p, "asumisenAlue") == [("paakayttotarkoitus", None), (SHARE, "30 %")]
    assert infos(p, "tyopaikkojenAlue") == [("paakayttotarkoitus", None)]  # P3-02: not on the main one
    assert [r.rule_id for r in p.rule_results if r.severity == "virhe"] == []
    assert p.confidence == "korkea" and "käyttäjän versio" in p.confidence_basis
    assert any("Asumisen alue" in r.claim for r in p.rationale)
    # Ryhti JSON at once, without a re-run
    group = json.loads(workflow.ryhti_view(project, unit.id).text)
    types = [r["type"].rsplit("/", 1)[-1] for r in group["planRegulations"]]
    assert types == ["tyopaikkojenAlue", "asumisenAlue", "sanallinenMaarays"]
    assert "Käyttäjän versio" in " ".join(workflow.ryhti_view(project, unit.id).notes)


def test_version_stores_only_spans_of_the_verbal_text(kb):
    _, project, unit = edited_p3(kb)
    (version,) = project.versions
    verbal = version.regulations[-1]
    assert verbal.value is None and verbal.text_span == (0, len(TEXT))  # R-19: the text is the source's
    assert TEXT not in json.dumps(json.loads(project.to_json())["versions"], ensure_ascii=False)
    assert version.heading == HEADING and version.letter_code == "TP"
    assert version.source_hash == versions.source_hash(unit)
    assert version.proposal_hash == versions.proposal_hash(unit.assistant_proposal)
    assert version.by == "kaavasuunnittelija" and version.at  # the primary end user (ADR-0027)
    assert any("Asumisen alue" in c for c in version.changes)
    # the text comes back from the source
    assert unit.proposal.regulations[-1].value.text == {"fin": TEXT}


def test_round_trip_of_the_project(kb, tmp_path):
    _, project, unit = edited_p3(kb)
    path = tmp_path / "p.kma.json"
    project.save(path)
    again = ConversionProject.load(path)
    assert again == project and again.format_version == 11
    assert again.units[0].assistant_proposal == unit.assistant_proposal


def test_restore_the_assistants_proposal(kb):
    _, project, unit = edited_p3(kb)
    editor.restore(project, unit)
    assert project.versions == [] and unit.proposal.status == "ehdotus"
    assert [r.type.value for r in unit.proposal.regulations] == ["tyopaikkojenAlue", "sanallinenMaarays"]


def test_cancel_drops_the_draft(kb):
    _, project = convert(kb)
    unit = project.units[0]
    draft = editor.start(project, unit)
    editor.add_regulation(kb, "yleiskaava", draft, "asumisenAlue")
    assert editor.view(kb, project, unit, draft).dirty
    assert not editor.view(kb, project, unit, editor.start(project, unit)).dirty  # Peru = a new draft
    assert project.versions == [] and unit.proposal.status == "ehdotus"


# -- removing a regulation takes its additional information with it (P3-03) -----------------


def test_removing_a_regulation_removes_its_information(kb):
    _, project, unit = edited_p3(kb)
    draft = editor.start(project, unit)
    editor.remove_regulation(kb, draft, card(editor.view(kb, project, unit, draft), "asumisenAlue").index)
    view = editor.view(kb, project, unit, draft)
    assert [c.code for c in view.cards] == ["tyopaikkojenAlue", "sanallinenMaarays"]
    assert all(SHARE not in [r.code for r in c.infos] for c in view.cards)
    assert not any("Asumisen alue" in line for line in view.diff)  # only the verbal type differs
    editor.save(kb, project, unit, draft)
    assert SHARE not in json.dumps(json.loads(workflow.ryhti_view(project, unit.id).text))


def test_the_source_text_is_not_removed(kb):
    _, project = convert(kb)
    unit = project.units[0]
    draft = editor.start(project, unit)
    with pytest.raises(edit_log.EditError, match="lähdetekstiä"):
        editor.remove_regulation(kb, draft, 1)


# -- re-runs ----------------------------------------------------------------------------------


def test_rerun_uses_the_version_and_keeps_the_assistants_proposal(kb):
    request, project, unit = edited_p3(kb)
    request.versions = project.versions
    again = workflow.rule_based(kb, request)
    u = again.units[0]
    assert u.proposal.status == "muokattu" and infos(u.proposal, "asumisenAlue")[1] == (SHARE, "30 %")
    assert [r.type.value for r in u.assistant_proposal.regulations] == [
        "tyopaikkojenAlue",
        "sanallinenMaarays",
    ]
    assert versions.state(u, versions.find(again.versions, u)) == versions.IN_USE
    assert again.provenance[0].details["kayttajan_versioita"] == 1


def test_a_changed_assistant_proposal_is_told(kb):
    request, project, unit = edited_p3(kb)
    request.versions = project.versions
    request.overrides = {"L-06": "katja"}  # another policy: the assistant's letter code changes
    again = workflow.rule_based(kb, request)
    u = again.units[0]
    assert u.proposal.status == "muokattu"
    assert u.proposal.letter_code == "TP"  # the user's version
    state = versions.state(u, versions.find(again.versions, u))
    if u.assistant_proposal.letter_code != "TP":
        assert state == versions.PROPOSAL_CHANGED
        assert "muuttunut" in editor.view(kb, again, u, None).state
    else:  # the policy did not change this proposal: nothing to tell
        assert state == versions.IN_USE


def test_a_changed_source_text_makes_the_version_stale(kb):
    request, project, unit = edited_p3(kb)
    changed = workflow.ConversionRequest(
        text=TEXT + " Alueelle saa sijoittaa myös palveluja.",
        heading=HEADING,
        letter_code="TP",
        versions=project.versions,
    )
    again = workflow.rule_based(kb, changed)
    u = again.units[0]
    assert u.proposal.status == "ehdotus"  # not used automatically
    assert len(again.versions) == 1  # kept: the user decides
    view = editor.view(kb, again, u, None)
    assert view.stale and "Lähdeteksti on muuttunut" in view.state
    assert "lähdeteksti on muuttunut" in again.provenance[0].details["muokkausten_varoitukset"][0]
    # Käytä silti: the structure of the version on the new text
    draft = editor.start_from_stale(kb, again, u)
    assert [r.type.value for r in draft.proposal.regulations] == [
        "tyopaikkojenAlue",
        "asumisenAlue",
        "sanallinenMaarays",
    ]
    assert draft.proposal.regulations[-1].value.text["fin"] == u.normalized_text
    editor.save(kb, again, u, draft)
    assert versions.state(u, versions.find(again.versions, u)) == versions.IN_USE


def test_vooka_text_stays_intact_in_a_version(kb):
    _, project, unit = edited_p3(kb)
    assert project.meta.mode == "vooka"
    assert not [r for r in unit.proposal.rule_results if r.rule_id == "R-19"]
    text = "".join(r.value.text["fin"] for r in unit.proposal.regulations if edit_log.carries_text(r))
    assert text == unit.normalized_text


# -- the temporary building restriction (P3-04, plan chapter 6) ----------------------------------


def test_restriction_carries_the_text_and_takes_a_temporary_regulation(kb):
    _, project = convert(kb, MRR_TEXT, MRR_HEADING, "mrr")
    unit = project.units[0]
    (reg,) = unit.proposal.regulations
    assert reg.type.value == "maaraAikainenRakentamisrajoitus" and reg.value.text["fin"] == MRR_TEXT
    assert [r.rule_id for r in unit.proposal.rule_results if r.severity == "virhe"] == ["R-03", "R-14"]
    draft = editor.start(project, unit)
    choices = editor.card_info_choices(kb, "yleiskaava", draft.proposal.regulations[0])
    assert choices[0].value == PERIOD  # offered first for a temporary regulation
    editor.add_info(kb, "yleiskaava", draft, 0, PERIOD, begin="2027-01-01", end="2028-12-31")
    editor.add_verbal_class(kb, draft, 0, "rakentamismaarays")
    view = editor.view(kb, project, unit, draft)
    assert view.errors == 0 and not view.group_messages
    editor.save(kb, project, unit, draft)
    results = {(r.rule_id, r.severity) for r in unit.proposal.rule_results}
    assert not {r for r in results if r[1] == "virhe"} and ("R-22", "huomio") not in results
    group = json.loads(workflow.ryhti_view(project, unit.id).text)
    (regulation,) = group["planRegulations"]
    assert regulation["value"]["text"] == {"fin": MRR_TEXT}
    assert {i["type"].rsplit("/", 1)[-1] for i in regulation["additionalInformations"]} == {"osaAlue", PERIOD}
    assert regulation["verbalRegulations"][0].endswith("/rakentamismaarays")


def test_restriction_without_text_needs_only_its_type(kb):
    _, project = convert(kb, "", "ALUE, JOTA KOSKEE RAKENTAMISRAJOITUS", "rr")
    unit = project.units[0]
    assert [r.rule_id for r in unit.proposal.rule_results if r.severity == "virhe"] == ["R-03"]


# -- migration of the change lists of 0.3.4–0.3.6 -------------------------------------------------


def test_old_change_list_becomes_a_version(kb):
    """A 0.3.6 project: the proposal has the changes applied and the change list is stored."""
    _, project = convert(kb)
    data = json.loads(project.to_json())
    data["format_version"] = 3
    del data["versions"]
    unit = data["units"][0]
    del unit["assistant_proposal"], unit["suggestions"]
    p = unit["proposal"]
    p["status"] = "muokattu"
    p["regulations"][0]["additional_infos"].append(
        {
            "type": {"uri": kb.uri("RY_Kaavamaarayksen_Lisatiedonlaji", SHARE), "codelist_version": None},
            "value": {
                "data_type": "PositiveNumeric",
                "number": 30,
                "unit": "%",
                "text": None,
                "code": None,
                "code_title": None,
                "number_max": None,
                "begin": None,
                "end": None,
            },
        }
    )
    p["rationale"].append(
        {
            "claim": "Käyttäjä lisäsi lisätiedon ...",
            "method": "kayttaja",
            "confidence": "korkea",
            "quote": None,
            "reference": None,
        }
    )
    data["edits"] = [
        {
            "action": "lisaa_lisatieto",
            "info": {"uri": kb.uri("RY_Kaavamaarayksen_Lisatiedonlaji", SHARE), "codelist_version": None},
            "unit_id": "u001",
            "value": None,
            "regulation": None,
            "amount": {
                "data_type": "PositiveNumeric",
                "number": 30,
                "unit": "%",
                "text": None,
                "code": None,
                "code_title": None,
                "number_max": None,
                "begin": None,
                "end": None,
            },
            "heading": HEADING,
            "letter_code": "TP",
            "by": "paikkatietoasiantuntija",
            "at": "2026-11-29T10:00:00+00:00",
            "basis": "",
        }
    ]
    old = ConversionProject.from_dict(data)
    assert old.edits == [] and len(old.versions) == 1
    (version,) = old.versions
    assert version.heading == HEADING and version.proposal_hash == ""
    assert "0.3.4–0.3.6" in version.basis and version.at.startswith("2026-11-29")
    assert version.by == "paikkatietoasiantuntija"  # an old project keeps its author (ADR-0027)
    # a re-run: the version is the result and the assistant's proposal is known now
    request = workflow.ConversionRequest(text=TEXT, heading=HEADING, letter_code="TP", versions=old.versions)
    again = workflow.rule_based(kb, request)
    u = again.units[0]
    assert u.proposal.status == "muokattu" and (SHARE, "30 %") in infos(u.proposal, "tyopaikkojenAlue")
    assert again.versions[0].proposal_hash == versions.proposal_hash(u.assistant_proposal)


# -- settings file and the command line --------------------------------------------------------


def test_settings_file_edits_become_a_version(kb):
    items = [
        {"otsikko": HEADING, "tunnus": "TP", "lisaa_maarays": "asumisenAlue", "perustelu": "sekoittunut"},
        {"otsikko": HEADING, "tunnus": "TP", "lisaa": SHARE, "arvo": 30, "maarays": "asumisenAlue"},
    ]
    request, project = convert(kb, edits=edit_log.parse_edits(kb, items))
    unit = project.units[0]
    assert unit.proposal.status == "muokattu" and len(project.versions) == 1
    assert infos(unit.proposal, "asumisenAlue") == [("paakayttotarkoitus", None), (SHARE, "30 %")]
    assert project.versions[0].basis == "sekoittunut"
    assert project.edits == []


def test_settings_file_validation(kb, tmp_path):
    for bad, message in (
        ({"otsikko": HEADING}, "lisaa tai poista"),
        ({"otsikko": HEADING, "lisaa": "eiOle"}, "ei ole voimassa"),
        ({"otsikko": HEADING, "lisaa": "kayttotarkoituskohdistus"}, "tarvitaan arvo"),
        ({"otsikko": "X", "lisaa": SHARE, "arvo": 0}, "suurempi kuin 0"),
        ({"otsikko": "X", "lisaa": PERIOD, "arvo": "2027"}, "alku: vvvv-kk-pp"),
        ({"otsikko": "X", "lisaa_maarays": "eiOle"}, "ei ole koodistossa"),
        ({"lisaa": SHARE}, "otsikko puuttuu"),
    ):
        with pytest.raises(edit_log.EditError, match=message):
            edit_log.parse_edits(kb, [bad])
    path = tmp_path / "asetukset.yaml"
    path.write_text("muokkaukset: x\n", encoding="utf-8")
    with pytest.raises(PolicyError):
        load_settings(path)


def test_cli_keeps_the_versions_of_the_earlier_project(kb, tmp_path):
    from kaavamaaraysavustaja import cli

    source = tmp_path / "syote.txt"
    source.write_text(f"{HEADING}\n{TEXT}\n", encoding="utf-8")
    settings = tmp_path / "asetukset.yaml"
    settings.write_text(
        f"muokkaukset:\n  - otsikko: {HEADING}\n    lisaa_maarays: asumisenAlue\n", encoding="utf-8"
    )
    out = tmp_path / "ulos"
    assert cli.main(["convert", str(source), "--asetukset", str(settings), "--ulos", str(out)]) == 0
    first = ConversionProject.load(out / "syote.kma.json")
    assert len(first.versions) == 1 and first.units[0].proposal.status == "muokattu"
    again = tmp_path / "uudelleen"
    assert (
        cli.main(["convert", str(source), "--projekti", str(out / "syote.kma.json"), "--ulos", str(again)])
        == 0
    )
    second = ConversionProject.load(again / "syote.kma.json")
    assert [r.type.value for r in second.units[0].proposal.regulations][:2] == [
        "tyopaikkojenAlue",
        "asumisenAlue",
    ]


# -- exports of an edited group -------------------------------------------------------------------


def test_arho_library_and_ryhti_json_of_an_edited_group(kb, tmp_path):
    _, project, unit = edited_p3(kb)
    draft = editor.start(project, unit)
    editor.add_info(kb, "yleiskaava", draft, 0, PERIOD, begin="2027-01-01", end="2030-12-31")
    editor.save(kb, project, unit, draft)
    result = workflow.export(kb, project, tmp_path, "p3", ["projekti", "ryhti", "arho"])
    library = yaml.safe_load(result.paths["arho"].read_text(encoding="utf-8"))
    (group,) = library["plan_regulation_groups"]
    regs = {r["regulation_code"]: r for r in group["plan_regulations"]}
    assert set(regs) == {"tyopaikkojenAlue", "asumisenAlue", "sanallinenMaarays"}
    assert {"type": SHARE, "value_data_type": "PositiveNumeric", "numeric_value": 30, "unit": "%"} in regs[
        "asumisenAlue"
    ]["additional_information"]
    assert {"type": PERIOD} in regs["tyopaikkojenAlue"]["additional_information"]  # the period is left out
    assert regs["sanallinenMaarays"]["text_value"] == {"fin": TEXT}
    assert regs["sanallinenMaarays"]["verbal_regulation_types"] == ["kehittamisperiaate"]
    assert result.notes and "1.1.2027–31.12.2030" in result.notes[0]
    ryhti = json.loads(result.paths["ryhti"].read_text(encoding="utf-8"))
    assert "2030-12-31" in json.dumps(ryhti)
    saved = ConversionProject.load(result.paths["projekti"])
    assert saved.versions == project.versions


@pytest.mark.parametrize(
    ("info", "unit"),
    [
        ("kayttotarkoituksenOsuusKerrosalastaK-m2", "k-m2"),
        ("kayttotarkoituksenOsuusRakennustilavuudestaK-m3", "m3"),
    ],
)
def test_units_of_shares(kb, info, unit):
    _, project = convert(kb)
    u = project.units[0]
    draft = editor.start(project, u)
    editor.add_info(kb, "yleiskaava", draft, 0, info, number=2000)
    editor.save(kb, project, u, draft)
    group = json.loads(workflow.ryhti_view(project, u.id).text)
    values = [i.get("value") for r in group["planRegulations"] for i in r.get("additionalInformations", [])]
    assert {"dataType": "PositiveNumeric", "number": 2000, "unitOfMeasure": unit} in values


def test_value_types_are_data(kb):
    """Value types come from rules/arvotyypit.yaml (Arho's configuration, ADR-0021), not from code."""
    infos_ = kb.value_types["lisatiedot"]
    assert {k for k, v in infos_.items() if v.get("koodisto") == "RY_Kaavamaarayslaji"} == {
        "kayttotarkoituskohdistus",
        "poisluettavaKayttotarkoitus",
    }
    assert edit_log.value_optional(kb, PERIOD) and not edit_log.value_optional(kb, SHARE)
    assert editor.regulation_value_spec(kb, "sallittuKerrosala") == {
        "arvotyyppi": "PositiveNumeric",
        "mittayksikko": "k-m2",
    }
