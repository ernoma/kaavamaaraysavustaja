"""Ryhti–code list conflicts (ADR-0024): the list is data, the notice is its own kind of result
and is shown clearly in the dock, the report, the CSV and ``kma validate``; Syke's answer is
compared with the local check."""

from dataclasses import dataclass
from datetime import date

import pytest

from kaavamaaraysavustaja.core import conflicts, editor, workflow
from kaavamaaraysavustaja.core.model import (
    AdditionalInfo,
    CodeRef,
    ConversionProject,
    GroupProposal,
    Meta,
    Regulation,
    SourceUnit,
    Value,
)
from kaavamaaraysavustaja.core.rules import RuleEngine
from kaavamaaraysavustaja.exporters import report

U = "http://uri.suomi.fi/codelist/rytj/"
TEXT = "Aluetta kehitetään."


@dataclass
class Finding:  # the shape of validation.syke_public_api.SykeFinding
    rule: str
    message: str = ""


def t(code):
    return CodeRef(U + "RY_Kaavamaarayslaji/code/" + code)


def i(code):
    return AdditionalInfo(CodeRef(U + "RY_Kaavamaarayksen_Lisatiedonlaji/code/" + code))


def verbal():
    return Regulation(
        "s",
        t("sanallinenMaarays"),
        Value("LocalizedText", text={"fin": TEXT}),
        [],
        [CodeRef(U + "RY_Sanallisen_Kaavamaarayksen_Laji/code/kehittamisperiaate")],
        (0, len(TEXT)),
    )


def group(*regulations, letter="C", text=TEXT, kind="kaavakohde", title="Testi"):
    proposal = GroupProposal("g", kind, {"fin": title}, letter, ["alue"], regulations=list(regulations))
    return SourceUnit("u001", "merkinta", text, text, heading=title.upper(), proposal=proposal)


@pytest.fixture(scope="module")
def engine(kb):
    return RuleEngine(kb)


def checked(engine, unit):
    engine.apply(unit, plan_level="yleiskaava", mode="vooka")
    return unit


def test_known_conflicts_are_data(kb):
    assert list(kb.conflicts) == ["RK-01", "RK-02", "RK-03", "RK-04", "RK-05"]
    cases = {
        (r["tunnus"], case)
        for r in kb.rules["saannot"]
        for case, severity in (r.get("tapaukset") or {}).items()
        if severity == "ristiriita"
    }
    assert {(c["saanto"], c["tapaus"]) for c in kb.conflicts.values()} == cases
    for entry in kb.conflicts.values():
        assert entry["ryhti"]["tulos"] == "hyvaksyy" and entry["ryhti"]["testit"], entry["tunnus"]
        assert entry["koodisto"]["uri"].startswith(U) and entry["viesti"].strip()
        for rule_id in entry["ryhti"]["saannot"]:
            assert kb.ryhti_message(rule_id), (entry["tunnus"], rule_id)


def test_manifest_lists_the_conflicts(kb):
    assert kb.manifest["ristiriidat"] == "ryhti/ristiriidat.yaml"
    assert "ryhti/ristiriidat.yaml" in kb.manifest["tiedostot"]
    assert "opas" not in kb.manifest  # the guide is not a source of requirements


def test_view_tells_what_ryhti_and_the_code_list_say(kb, engine):
    unit = checked(
        engine, group(Regulation("r", t("kehittamisvyohyke"), None, [i("osaAlue")]), letter="k", text="")
    )
    (view,) = conflicts.views(kb, unit.proposal)
    assert view.id == "RK-04" and "Ryhti hyväksyy" in view.ryhti and "30.11.2026" in view.ryhti
    assert "sanallinen määräys" in view.codelist and view.uri.endswith("/kehittamisvyohyke")
    assert "Ryhti hyväksyy kehittämisvyöhykkeen" in view.explanation
    assert view.line().startswith("RK-04 Kehittämisvyöhyke ilman sanallista määräystä")


def test_dock_detail_shows_conflicts_apart_from_the_rule_results(kb, engine):
    unit = checked(
        engine, group(Regulation("r", t("rautatienSuojaAlue"), None, [i("osaAlue")]), verbal(), letter="x")
    )
    html = workflow.detail_html(kb, unit)
    head = html.index("Ryhdin ja koodiston ristiriidat (1)")
    rules = html.index("<h4>Sääntötarkistus</h4>")
    after = html.index("<h4>Perustelut</h4>")
    assert rules < head < after and "RK-01" in html[head:after] and "estä vientiä" in html[head:after]
    assert "RK-01" not in html[rules:head]  # not listed as a rule result
    assert workflow.unit_status(unit) == "valmis"


def test_muokkaa_tab_marks_conflicts(kb, engine):
    unit = checked(
        engine, group(Regulation("r", t("kehittamisvyohyke"), None, [i("osaAlue")]), letter="k", text="")
    )
    project = ConversionProject(meta=Meta(plan_level="yleiskaava"), units=[unit])
    view = editor.view(kb, project, unit, None)
    assert "Ryhdin ja koodiston ristiriitoja 1 (eivät estä vientiä)" in view.summary
    assert view.errors == 0
    lines = [m for card in view.cards for m in card.messages] + list(view.group_messages)
    assert any(m.startswith("⇄ Ryhdin ja koodiston ristiriita (RK-04)") for m in lines), lines


def test_report_chapter_csv_and_summary(kb, engine):
    unit = checked(
        engine, group(Regulation("r", t("kehittamisvyohyke"), None, [i("osaAlue")]), letter="k", text="")
    )
    project = ConversionProject(meta=Meta(plan_level="yleiskaava", title="testi"), units=[unit])
    text = report.markdown(project, kb)
    assert "## Ryhdin ja koodiston ristiriidat" in text
    assert "### RK-04 Kehittämisvyöhyke ilman sanallista määräystä (1 kpl)" in text
    assert "- Yksiköt: u001" in text and "Ryhdin ja koodiston ristiriidat (eivät estä vientiä):" in text
    assert "| R-12 |" not in text  # not in the rule table
    row = report.csv_text(project, kb).splitlines()
    assert "ristiriidat" in row[0].split(",") and "RK-04" in row[1]
    assert "ristiriitoja 1" in workflow.summary_text(project)
    assert any("ristiriitoja 1" in note for note in workflow.ryhti_view(project).notes)


def test_report_without_conflicts_says_so(kb, engine):
    unit = checked(
        engine,
        group(Regulation("r", t("keskustatoimintojenAlue"), None, [i("paakayttotarkoitus")]), verbal()),
    )
    project = ConversionProject(meta=Meta(plan_level="yleiskaava", title="testi"), units=[unit])
    assert "Ei ristiriitoja tässä muunnoksessa." in report.markdown(project, kb)


# -- Syke against the local check ---------------------------------------------------------


def test_syke_and_local_agree_on_an_error(kb, engine):
    unit = checked(
        engine,
        group(
            Regulation("r", t("keskustatoimintojenAlue"), None, [i("paakayttotarkoitus")]),
            verbal(),
            letter=None,
        ),
    )
    found = [Finding("quality/req-planregulationgroup-letteridentifier-not-null")]
    result = conflicts.compare_with_syke(kb, unit.proposal, found, 422)
    assert result.agrees and [d.kind for d in result.differences] == ["sama"]


def test_known_conflict_is_explained(kb, engine):
    unit = checked(
        engine, group(Regulation("r", t("rautatienSuojaAlue"), None, [i("osaAlue")]), verbal(), letter="x")
    )
    result = conflicts.compare_with_syke(kb, unit.proposal, [], 200)
    assert result.agrees and result.differences[0].kind == "tunnettu_ristiriita"
    assert "RK-01" in result.lines()[0]


def test_unknown_difference_suggests_an_addition(kb, engine):
    unit = checked(
        engine,
        group(Regulation("r", t("keskustatoimintojenAlue"), None, [i("paakayttotarkoitus")]), verbal()),
    )
    found = [Finding("quality/req-geom-block-not-allowed", "Korttelialue")]
    result = conflicts.compare_with_syke(kb, unit.proposal, found, 422, title="Testi", on=date(2026, 11, 30))
    assert not result.agrees
    (difference,) = result.unknown
    assert "Tuntematon ero" in difference.text and "ristiriidat.yaml" in difference.text
    assert "paiva: 2026-11-30" in difference.suggestion and "tulos: hylkaa" in difference.suggestion
    # A local error that Syke does not return is also an unknown difference.
    missing = checked(
        engine,
        group(
            Regulation("r", t("keskustatoimintojenAlue"), None, [i("paakayttotarkoitus")]),
            verbal(),
            letter=None,
        ),
    )
    other = conflicts.compare_with_syke(kb, missing.proposal, [], 200)
    assert [d.kind for d in other.differences] == ["tuntematon_ero"] and "R-11" in other.lines()[0]
    assert "saanto: R-11" in other.unknown[0].suggestion


def test_changed_conflict(kb, engine):
    unit = checked(
        engine, group(Regulation("r", t("rautatienSuojaAlue"), None, [i("osaAlue")]), verbal(), letter="x")
    )
    found = [Finding("quality/rec-codelist-spatialplanregulationtype-plantype-conformity")]
    result = conflicts.compare_with_syke(kb, unit.proposal, found, 422)
    assert [d.kind for d in result.differences] == ["ristiriita_muuttunut"]
    assert "Päivitä ristiriitaluettelo" in result.lines()[0]


def test_syke_html_shows_the_comparison():
    line = workflow.SykeLine(
        "u001", "Testi", "OK", [], ["Tunnettu ristiriita RK-01: Syke hyväksyy."], True, []
    )
    html = workflow.syke_html([line])
    assert "Ryhti hyväksyi ryhmän" in html and "Tunnettu ristiriita RK-01" in html
    other = workflow.SykeLine(
        "u002", "Toinen", "HTTP 422", ["x"], ["Tuntematon ero: …"], False, ["- tunnus: RK-??"]
    )
    html = workflow.syke_html([other])
    assert "ovat eri mieltä" in html and "<pre>- tunnus: RK-??</pre>" in html
