"""The language model and a group the user edited (ADR-0022, prompt v4): the request has the
user's version as a confirmed structure, the answer becomes suggestions taken one by one, and
the requests of unedited groups do not change (VOOKA character by character as in v3)."""

import json
from pathlib import Path

from kaavamaaraysavustaja.core import editor, workflow
from kaavamaaraysavustaja.core.convert import convert_units
from kaavamaaraysavustaja.core.hybrid import (
    HybridSettings,
    RequestBuilder,
    plan_units,
    request_key,
    run_hybrid,
    unit_key,
)
from kaavamaaraysavustaja.core.ingest import parse
from kaavamaaraysavustaja.core.llm.budget import Budget
from kaavamaaraysavustaja.core.llm.fake import FakeProvider
from kaavamaaraysavustaja.core.llm.prompts import PromptSet
from tests.unit.test_hybrid import echo
from tests.unit.test_versions import SHARE, card, edited_p3

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def model_answer(request):
    """A model that keeps the user's version and suggests more: a use class target on
    Työpaikkojen alue, a second verbal type and a question; it leaves out Asumisen alue."""
    task = json.loads(request.task_input)
    version = task["kayttajan_versio"]
    data = echo(request, verbal=("kehittamisperiaate", "ymparistohairiot"))
    data["ryhmat"][0]["maaraykset"] = [
        {
            "laji": "tyopaikkojenAlue",
            "arvo": None,
            "lisatiedot": [
                {"laji": "paakayttotarkoitus", "arvo": None},
                {"laji": "kayttotarkoituskohdistus", "arvo": "asumisenAlue"},
            ],
            "sanallisen_lajit": [],
            "tekstiviitteet": [],
        },
        {
            "laji": "sanallinenMaarays",
            "arvo": task["yksikko"]["teksti"],
            "lisatiedot": [],
            "sanallisen_lajit": ["kehittamisperiaate", "ymparistohairiot"],
            "tekstiviitteet": [],
        },
    ]
    data["tulkintakysymykset"] = [
        {
            "tyyppi": "K2",
            "kysymys": "Onko asuminen oma pääkäyttötarkoitus vai kohdistus?",
            "vaihtoehdot": [{"kuvaus": "Kaksi pääkäyttötarkoitusta", "seuraus": ""}],
            "suositus": "Kaksi pääkäyttötarkoitusta",
            "peruste": "",
        }
    ]
    assert version["maaraykset"][1]["laji"] == "asumisenAlue"
    return data


def ask(kb, project, unit, responder=model_answer):
    provider = FakeProvider(responder)
    settings = HybridSettings(provider, "claude-opus-5-5", Budget(None))
    report = run_hybrid(kb, project, settings, only=[unit.id])
    return provider, report


def test_edited_group_is_sent_with_the_users_version(kb):
    _, project, unit = edited_p3(kb)
    provider, report = ask(kb, project, unit)
    (request,) = provider.requests
    task = json.loads(request.task_input)
    version = task["kayttajan_versio"]
    assert "vahvistama rakenne" in version["ohje"]  # prompt v4–v5: kayttajan_versio.md
    assert [r["laji"] for r in version["maaraykset"]] == [
        "tyopaikkojenAlue",
        "asumisenAlue",
        "sanallinenMaarays",
    ]
    assert {"laji": SHARE, "arvo": "30 %"} in version["maaraykset"][1]["lisatiedot"]
    assert version["maaraykset"][2]["sanallisen_lajit"] == ["kehittamisperiaate"]
    assert version["maaraykset"][2]["teksti"].startswith("lähdetekstin merkit 0–")
    assert version["tyyppi"] == "aluevaraus"
    # the rule-based result in the task is the assistant's proposal
    assert task["vaihe1"]["rakenne"] == ["tyopaikkojenAlue(paakayttotarkoitus)"]
    assert request.metadata["avain"] == request_key(project, unit) != unit_key(unit)
    assert request.metadata["kehote"] == "prompts/v5 v5"
    assert report.totals()["kutsuja"] == 1


def test_answer_becomes_suggestions_and_the_version_stays(kb):
    _, project, unit = edited_p3(kb)
    before = json.loads(project.to_json())["versions"]
    ask(kb, project, unit)
    assert json.loads(project.to_json())["versions"] == before  # the user's version is not replaced
    assert unit.proposal.status == "muokattu"
    kinds = sorted(s.kind for s in unit.suggestions)
    assert kinds == ["huomautus", "kysymys", "lisatieto", "sanallisen_laji"]
    texts = {s.kind: s.text for s in unit.suggestions}
    assert "Käyttötarkoituskohdistus" in texts["lisatieto"] and "Työpaikkojen alue" in texts["lisatieto"]
    assert "Ympäristöhäiriöt" in texts["sanallisen_laji"]
    assert "Asumisen alue" in texts["huomautus"]  # the model left out what the user added
    assert all(s.state == "avoin" for s in unit.suggestions)


def test_suggestions_are_taken_one_by_one(kb):
    _, project, unit = edited_p3(kb)
    ask(kb, project, unit)
    draft = editor.start(project, unit)
    view = editor.view(kb, project, unit, draft)
    rows = {r.kind: r for r in view.suggestions}
    assert rows["huomautus"].actionable is False and rows["lisatieto"].actionable
    editor.take_suggestion(kb, unit, draft, rows["lisatieto"].id)
    view = editor.view(kb, project, unit, draft)
    labels = [r.label for r in card(view, "tyopaikkojenAlue").infos]
    assert "”Käyttötarkoituskohdistus” → ”Asumisen alue”" in labels
    assert {r.kind: r.state for r in view.suggestions}["lisatieto"] == "otettu" and view.dirty
    editor.dismiss_suggestion(unit, draft, rows["sanallisen_laji"].id)
    editor.take_suggestion(kb, unit, draft, rows["kysymys"].id)
    editor.save(kb, project, unit, draft)
    states = {s.kind: s.state for s in unit.suggestions}
    assert states == {
        "lisatieto": "otettu",
        "sanallisen_laji": "hylatty",
        "kysymys": "otettu",
        "huomautus": "avoin",
    }
    version = project.versions[0]
    assert [q.kind for q in version.questions] == ["K2"]
    assert any(q.kind == "K2" and q.is_open for q in unit.proposal.questions)
    reg = next(r for r in version.regulations if r.type.value == "tyopaikkojenAlue")
    assert "kayttotarkoituskohdistus" in [i.type.value for i in reg.additional_infos]
    # a taken suggestion is no longer a difference
    view = editor.view(kb, project, unit, editor.start(project, unit))
    assert {r.kind: r.state for r in view.suggestions}["lisatieto"] == "otettu"


def test_the_estimate_and_the_preview_of_one_group(kb):
    _, project, unit = edited_p3(kb)
    plan = workflow.llm_plan(kb, project, "claude", only=[unit.id])
    assert plan.estimate.units == 1 and plan.only == [unit.id]
    preview = workflow.request_preview(kb, project, only=[unit.id])
    assert "kayttajan_versio" in preview and "1 kutsua" in preview


def test_an_earlier_answer_of_the_same_version_is_reused(kb):
    _, project, unit = edited_p3(kb)
    ask(kb, project, unit)
    plan = workflow.llm_plan(kb, project, "claude", only=[unit.id])
    assert request_key(project, unit) in plan.reuse and plan.estimate.units == 0


def test_edited_group_goes_with_the_others_when_not_certain(kb):
    """Muunna with a model: an edited group is sent like the others if it is not certain."""
    _, project, unit = edited_p3(kb)
    assert unit.proposal.confidence == "korkea" and plan_units(project)[0] == []
    draft = editor.start(project, unit)
    editor.remove_verbal_class(
        draft, card(editor.view(kb, project, unit, draft), "sanallinenMaarays").index, 0
    )
    editor.save(kb, project, unit, draft)  # R-03: no verbal type
    assert unit.proposal.confidence == "matala" and plan_units(project)[0] == [unit]


def test_requests_of_unedited_groups_are_as_in_v3(kb, policies):
    """VOOKA and drafting: system, static context and the tasks of unedited groups are the same
    in v4 as in v3 (history: v4 kept the v3 recordings). v5 changed them (ADR-0024), and the
    responses in tests/recorded_llm were recorded again with v5."""
    v3, v4 = PromptSet.load(kb, "prompts/v3"), PromptSet.load(kb, "prompts/v4")
    assert v4.label == "prompts/v4 v4" and v4.user_version_text and not v3.user_version_text
    choices = policies.resolve()
    compared = 0
    for mode in ("vooka", "laadinta"):
        assert v4.system_for(mode) == v3.system_for(mode)
        assert v4.static_context(kb, "yleiskaava", mode, choices) == v3.static_context(
            kb, "yleiskaava", mode, choices
        )
        for name in ("kartta1", "keskusta", "kartat2_4"):
            units = parse((GOLDEN / f"{name}_otos.txt").read_text(encoding="utf-8")).units
            project = convert_units(kb, units, choices, name=f"testiaineisto {name}", mode=mode)
            old, new = RequestBuilder(kb, project, v3), RequestBuilder(kb, project, v4)
            for unit in plan_units(project)[0]:
                assert new.task(unit) == old.task(unit), unit.id
                assert "kayttajan_versio" not in new.task(unit)
                compared += 1
    assert compared > 100
