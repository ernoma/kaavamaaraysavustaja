"""From editing back to conversion (vaihe C, ADR-0023): the user's version as a proposal for the
approved conversions, the approval and the conversion that uses it, the metric of the report and
the vocabulary suggestions. Examples are master plans (yleiskaava), as in test_versions.py."""

import csv
import dataclasses
import io
import json
from datetime import date

import pytest
import yaml

from kaavamaaraysavustaja import cli
from kaavamaaraysavustaja.core import approved, editor, learning, versions, workflow
from kaavamaaraysavustaja.core.llm.prompts import PromptSet
from kaavamaaraysavustaja.exporters import report
from tools import approve_conversions
from tools import build_knowledge as bk

HEADING = "TYÖPAIKKOJEN ALUE"
TEXT = "Alue varataan toimisto- ja palvelutyöpaikoille. Alueelle voi sijoittaa myös asumista."
SHARE = "kayttotarkoituksenOsuusKerrosalastaPros"
PERIOD = "valiaikainenMaarays"
MRR_HEADING = "ALUE, JOTA KOSKEE MÄÄRÄAIKAINEN RAKENTAMISRAJOITUS"
MRR_TEXT = "Alueella on voimassa maankäyttö- ja rakennuslain 43 §:n mukainen rakentamisrajoitus."
DAY = date(2026, 12, 1)


def convert(kb, text=TEXT, heading=HEADING, code="TP", **kwargs):
    request = workflow.ConversionRequest(text=text, heading=heading, letter_code=code, **kwargs)
    return request, workflow.rule_based(kb, request)


def card(view, code):
    return next(c for c in view.cards if c.code == code)


def edited_p3(kb, **kwargs):
    """P3-02: Asumisen alue + the share 30 % on it, a verbal regulation type and a new title."""
    request, project = convert(kb, **kwargs)
    unit = project.units[0]
    draft = editor.start(project, unit)
    index = editor.add_regulation(kb, "yleiskaava", draft, "asumisenAlue")
    editor.add_info(kb, "yleiskaava", draft, index, SHARE, number=30)
    verbal = card(editor.view(kb, project, unit, draft), "sanallinenMaarays").index
    editor.add_verbal_class(kb, draft, verbal, "kehittamisperiaate")
    editor.set_title(draft, "Työpaikka- ja asumisen alue")
    draft.basis = "sekoittunut alue"
    editor.save(kb, project, unit, draft)
    return request, project, unit


def approved_kb(kb, *projects):
    """The knowledge base with the proposals of ``projects`` approved (as the tool does)."""
    text, _ = approved.proposal_document(kb, list(projects))
    entries = [approved.approve(e, "yleiskaavoitus", DAY) for e in yaml.safe_load(text)["ryhmat"]]
    existing = (kb.directory / "org/tampere/hyvaksytyt.yaml").read_text(encoding="utf-8")
    merged = approved.merge_text(existing, entries, DAY)
    return dataclasses.replace(kb, approved=yaml.safe_load(merged.text)["ryhmat"])


def structure(proposal):
    return [
        (
            r.type.value,
            [
                (
                    i.type.value,
                    i.value.code.value if i.value and i.value.code else versions._value_sig(i.value),
                )
                for i in r.additional_infos
            ],
            [v.value for v in r.verbal_types],
        )
        for r in proposal.regulations
    ]


# -- the proposal -------------------------------------------------------------------------------


def test_users_version_becomes_a_proposal_without_the_text(kb):
    _, project, unit = edited_p3(kb)
    text, found = approved.proposal_document(kb, project)
    assert found.count == 1 and not found.left_out
    data = yaml.safe_load(text)
    (entry,) = data["ryhmat"]
    assert entry["lahde"] == {
        "otsikko": HEADING,
        "kirjaintunnus": "TP",
        "kaavataso": "yleiskaava",
        "tekstin_tiiviste": approved.text_hash(TEXT),
    }
    assert "hyvaksytty" not in entry  # not approved yet
    assert entry["ehdotus"]["yksikko"] == unit.id and entry["ehdotus"]["perustelu"] == "sekoittunut alue"
    assert entry["ehdotus"]["tekija"] == "kaavasuunnittelija"  # the primary end user (ADR-0027)
    group = entry["ryhma"]
    assert group["otsikko"] == "Työpaikka- ja asumisen alue" and group["tyyppi"] == "aluevaraus"
    assert group["geometria"] == ["alue"]
    assert group["maaraykset"] == [
        {"laji": "tyopaikkojenAlue", "lisatiedot": [{"laji": "paakayttotarkoitus"}]},
        {
            "laji": "asumisenAlue",
            "lisatiedot": [
                {"laji": "paakayttotarkoitus"},
                {"laji": SHARE, "arvo": {"arvotyyppi": "PositiveNumeric", "luku": 30, "yksikko": "%"}},
            ],
        },
    ]
    assert group["sanalliset"] == [{"laji": "sanallinenMaarays", "sanallisen_lajit": ["kehittamisperiaate"]}]
    # the source text only as a comment for the reviewer (R-19: the knowledge base gets no texts)
    assert TEXT not in json.dumps(data, ensure_ascii=False, default=str)
    assert f"#      {TEXT}" in text and "+ kaavamääräys ”Asumisen alue”" in text
    assert approved.problems(entry, approved.kb_has_code(kb)) == []
    assert approved.problems(entry, approved.kb_has_code(kb), approved=True)  # no approver yet


def test_groups_with_errors_and_unedited_groups_are_not_proposed(kb):
    _, project = convert(kb, MRR_TEXT, MRR_HEADING, "mrr")
    unit = project.units[0]
    draft = editor.start(project, unit)
    editor.add_info(kb, "yleiskaava", draft, 0, PERIOD)
    editor.save(kb, project, unit, draft)  # R-03: the restriction has no verbal regulation type
    text, found = approved.proposal_document(kb, project)
    assert found.count == 0 and "R-03" in found.left_out[0]
    assert "ryhmat: []" in text
    _, plain = convert(kb)
    assert approved.proposals(kb, plain).count == 0


def test_same_heading_twice_is_proposed_once(kb):
    _, first, _ = edited_p3(kb)
    _, second = convert(kb)
    unit = second.units[0]
    draft = editor.start(second, unit)
    editor.add_regulation(kb, "yleiskaava", draft, "asumisenAlue")  # without the share
    verbal = card(editor.view(kb, second, unit, draft), "sanallinenMaarays").index
    editor.add_verbal_class(kb, draft, verbal, "kehittamisperiaate")
    editor.save(kb, second, unit, draft)
    found = approved.proposals(kb, [first, second])
    assert found.count == 1 and "eri rakenne" in found.left_out[0]


# -- approval and the conversion that uses it ----------------------------------------------------


def test_approved_conversion_converts_as_the_users_version(kb):
    request, project, unit = edited_p3(kb)
    kb2 = approved_kb(kb, project)
    again = workflow.rule_based(kb2, workflow.ConversionRequest(text=TEXT, heading=HEADING, letter_code="TP"))
    p = again.units[0].proposal
    assert p.title == {"fin": "Työpaikka- ja asumisen alue"} and p.letter_code == "TP"
    assert p.geometry_types == ["alue"]
    assert structure(p) == structure(unit.proposal)
    assert p.confidence == "korkea" and not p.open_questions() and not p.results("virhe")
    assert p.rationale[0].method == "hyvaksytty" and "yleiskaavoitus 1.12.2026" in p.rationale[0].claim
    assert p.regulations[-1].value.text == {"fin": TEXT}  # the text from the source
    assert editor.diff(kb2, p, unit.proposal) == []
    assert learning.structure_source(p) == "hyvaksytty"
    assert report.is_automatable(p)


def test_version_that_equals_the_approved_conversion_can_be_restored(kb):
    request, project, unit = edited_p3(kb)
    kb2 = approved_kb(kb, project)
    again = workflow.rule_based(kb2, dataclasses.replace(request, versions=list(project.versions)))
    unit2 = again.units[0]
    assert unit2.proposal.status == "muokattu"
    assert versions.state(unit2, again.versions[0]) == versions.PROPOSAL_CHANGED
    view = editor.view(kb2, again, unit2, None)
    assert "vastaa nyt" in view.state and view.diff == ()
    m = learning.metrics(kb2, again)
    assert m.same_as_assistant == [f"{unit2.id} TP {HEADING}"]
    assert approved.proposals(kb2, again).left_out == [
        f"{unit2.id} TP {HEADING}: avustajan ehdotus on jo hyväksytty muunnos."
    ]


def test_changed_source_text_uses_the_structure_with_medium_confidence(kb):
    _, project, _ = edited_p3(kb)
    kb2 = approved_kb(kb, project)
    other = TEXT + "\n\nAlueen kehittämisessä otetaan huomioon liikenne."
    _, again = convert(kb2, other)
    p = again.units[0].proposal
    assert [r.type.value for r in p.regulations][:2] == ["tyopaikkojenAlue", "asumisenAlue"]
    assert p.confidence != "korkea"
    assert any("Lähdeteksti poikkeaa" in r.claim for r in p.rationale)
    verbal = p.regulations[-1]
    assert "kehittamisperiaate" in [v.value for v in verbal.verbal_types]  # from the vocabulary


def test_other_plan_level_and_paragraph_count(kb):
    _, project, _ = edited_p3(kb)
    kb2 = approved_kb(kb, project)
    _, local = convert(kb2, plan_level="asemakaava")
    assert local.units[0].proposal.rationale[0].method != "hyvaksytty"
    # approved with two paragraphs (L-03 kappaleittain), converted as one verbal regulation
    two = TEXT.replace(". ", ".\n\n", 1)
    _, split = convert(kb, two, overrides={"L-03": "kappaleittain"})
    unit = split.units[0]
    draft = editor.start(split, unit)
    for c in editor.view(kb, split, unit, draft).cards:
        if c.code == "sanallinenMaarays":
            editor.add_verbal_class(kb, draft, c.index, "kehittamisperiaate")
    editor.save(kb, split, unit, draft)
    kb3 = approved_kb(kb, split)
    assert len(kb3.approved[0]["ryhma"]["sanalliset"]) == 2
    _, again = convert(kb3, two)
    p = again.units[0].proposal
    assert p.rationale[0].method == "hyvaksytty" and p.confidence != "korkea"
    assert any("2 sanallista määräystä, tekstissä 1" in r.claim for r in p.rationale)
    _, again = convert(kb3, two, overrides={"L-03": "kappaleittain"})
    p = again.units[0].proposal
    assert not any("sanallista määräystä" in r.claim for r in p.rationale)
    assert [[v.value for v in r.verbal_types] for r in p.regulations[1:]] == [["kehittamisperiaate"]] * 2


def test_restriction_and_quantity_round_trip(kb):
    _, project = convert(kb, MRR_TEXT, MRR_HEADING, "mrr")
    unit = project.units[0]
    draft = editor.start(project, unit)
    editor.add_info(kb, "yleiskaava", draft, 0, PERIOD, begin="2027-01-01", end="2028-12-31")
    editor.add_verbal_class(kb, draft, 0, "rakentamismaarays")
    editor.save(kb, project, unit, draft)
    _, quantity = convert(kb)
    q_unit = quantity.units[0]
    draft = editor.start(quantity, q_unit)
    index = editor.add_regulation(kb, "yleiskaava", draft, "sallittuKerrosala")
    editor.set_value(kb, draft, index, 6000)
    verbal = card(editor.view(kb, quantity, q_unit, draft), "sanallinenMaarays").index
    editor.add_verbal_class(kb, draft, verbal, "rakennusoikeus")
    editor.save(kb, quantity, q_unit, draft)
    kb2 = approved_kb(kb, project, quantity)
    assert len(kb2.approved) == 2
    entries = {e["lahde"]["otsikko"]: e for e in kb2.approved}
    restriction = entries[MRR_HEADING]["ryhma"]["maaraykset"][0]
    assert restriction["sanallisen_lajit"] == ["rakentamismaarays"]
    assert restriction["lisatiedot"][-1] == {
        "laji": PERIOD,
        "arvo": {"arvotyyppi": "TimePeriodDateOnly", "alku": "2027-01-01", "loppu": "2028-12-31"},
    }
    assert "sanalliset" not in entries[MRR_HEADING]["ryhma"]  # the restriction carries the text
    _, again = convert(kb2, MRR_TEXT, MRR_HEADING, "mrr")
    p = again.units[0].proposal
    assert structure(p) == structure(unit.proposal) and not p.results("virhe")
    assert p.regulations[0].value.text == {"fin": MRR_TEXT}
    _, again = convert(kb2)
    p = again.units[0].proposal
    kerrosala = next(r for r in p.regulations if r.type.value == "sallittuKerrosala")
    assert (kerrosala.value.number, kerrosala.value.unit) == (6000, "k-m2")


def test_hand_written_entry_with_group_level_verbal_types(kb):
    entry = {
        "lahde": {"otsikko": "KESKUSTATOIMINTOJEN ALUE", "kirjaintunnus": None},
        "hyvaksytty": {"paivamaara": DAY, "hyvaksyja": "yleiskaavoitus"},
        "ryhma": {
            "otsikko": "Keskustatoimintojen alue",
            "kirjaintunnus": "C",
            "geometria": ["alue"],
            "maaraykset": [
                {"laji": "keskustatoimintojenAlue", "lisatiedot": [{"laji": "paakayttotarkoitus"}]}
            ],
            "sanallisen_lajit": ["yhdyskuntarakenteenOhjaus", "kaupanOhjaus"],
        },
    }
    assert approved.problems(entry, approved.kb_has_code(kb), approved=True) == []
    kb2 = dataclasses.replace(kb, approved=[entry])
    _, project = convert(kb2, "Alue varataan palveluille.", "KESKUSTATOIMINTOJEN ALUE", None)
    p = project.units[0].proposal
    assert p.letter_code == "C" and p.rationale[0].method == "hyvaksytty"
    assert [v.value for v in p.regulations[-1].verbal_types] == ["yhdyskuntarakenteenOhjaus", "kaupanOhjaus"]
    # the language model example is in the format of esimerkit.yaml
    example = PromptSet.load(kb2).all_examples(kb2)[0]
    assert example["tulos"]["sanallisen_lajit"] == ["yhdyskuntarakenteenOhjaus", "kaupanOhjaus"]
    assert example["tulos"]["maaraykset"] == [
        {"laji": "keskustatoimintojenAlue", "lisatiedot": [{"laji": "paakayttotarkoitus"}]}
    ]


def test_problems_and_merge(kb):
    has = approved.kb_has_code(kb)
    bad = {
        "lahde": {"otsikko": "X"},
        "ryhma": {
            "geometria": ["monikulmio"],
            "maaraykset": [
                {
                    "laji": "eiOle",
                    "lisatiedot": [{"laji": "paakayttotarkoitus", "arvo": {"arvotyyppi": "PositiveNumeric"}}],
                }
            ],
        },
    }
    found = " ".join(approved.problems(bad, has, approved=True))
    assert "hyvaksyja" in found and "eiOle" in found and "monikulmio" in found and "luku" in found
    _, project, _ = edited_p3(kb)
    text, _ = approved.proposal_document(kb, project)
    (entry,) = yaml.safe_load(text)["ryhmat"]
    first = approved.approve(entry, "yleiskaavoitus", DAY, "testi")
    assert first["hyvaksytty"] == {"paivamaara": DAY, "hyvaksyja": "yleiskaavoitus", "perustelu": "testi"}
    existing = (kb.directory / "org/tampere/hyvaksytyt.yaml").read_text(encoding="utf-8")
    merged = approved.merge_text(existing, [first], DAY)
    assert merged.added == [HEADING] and merged.text.startswith("# Tampereen hyväksytyt muunnokset")
    again = approved.merge_text(
        merged.text, [approved.approve(entry, "yleiskaavoitus", date(2027, 1, 2))], DAY
    )
    data = yaml.safe_load(again.text)
    assert again.replaced == [HEADING] and len(data["ryhmat"]) == 1
    assert data["ryhmat"][0]["hyvaksytty"]["paivamaara"] == date(2027, 1, 2) and data["paivitetty"] == DAY
    assert approved.duplicates(data["ryhmat"] * 2)


def test_knowledge_builder_checks_the_approved_conversions(index):
    good = {"ryhmat": []}
    bk.check_approved(good, index.data["codelists"])
    unapproved = {
        "ryhmat": [{"lahde": {"otsikko": "X"}, "ryhma": {"maaraykset": [{"laji": "tyopaikkojenAlue"}]}}]
    }
    with pytest.raises(SystemExit, match="hyvaksyja"):
        bk.check_approved(unapproved, index.data["codelists"])


def test_approval_tool(kb, tmp_path):
    _, project, _ = edited_p3(kb)
    text, _ = approved.proposal_document(kb, project)
    proposal = tmp_path / "ehdotus_hyvaksyttavat.yaml"
    proposal.write_text(text, encoding="utf-8")
    target = tmp_path / "hyvaksytyt.yaml"
    target.write_text(
        (kb.directory / "org/tampere/hyvaksytyt.yaml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    before = target.read_text(encoding="utf-8")
    args = [
        str(proposal),
        "--hyvaksyja",
        "yleiskaavoitus",
        "--paivamaara",
        "2026-12-01",
        "--kohde",
        str(target),
    ]
    assert approve_conversions.main([*args, "--kuiva"]) == 0
    assert target.read_text(encoding="utf-8") == before
    assert approve_conversions.main(args) == 0
    data = yaml.safe_load(target.read_text(encoding="utf-8"))
    assert data["ryhmat"][0]["hyvaksytty"]["hyvaksyja"] == "yleiskaavoitus"
    with pytest.raises(SystemExit):
        approve_conversions.main([*args, "--valitse", "2"])


# -- the metric -----------------------------------------------------------------------------------

LEGEND = """\
PARANNETTAVA TYÖPAIKKOJEN ALUE
Alueen äänitasoja seurataan. Alue varataan työpaikoille.

PARANNETTAVA PALVELUJEN ALUE
Alueen äänitasoja seurataan. Rakentamisessa huomioidaan maisemallisesti arvokkaat näkymät.

PALVELUJEN VYÖHYKE
Alue on kaupallisten palvelujen vyöhyke. Rakentamisessa huomioidaan maisemallisesti arvokkaat näkymät.

MATKAILUPALVELUJEN VYÖHYKE
Alueelle sijoitetaan matkailupalveluja.
"""


def edited_legend(kb):
    """Recurring corrections: the heading word PARANNETTAVA → kehitettävä twice, the type melu added
    twice (the word äänitasoja) and the type maisema removed twice (the stem maisema)."""
    project = workflow.rule_based(kb, workflow.ConversionRequest(text=LEGEND, legend=True))
    units = project.units
    for unit in units[:2]:
        draft = editor.start(project, unit)
        view = editor.view(kb, project, unit, draft)
        main = next(c for c in view.cards if c.role == "päämääräys")
        editor.add_info(kb, "yleiskaava", draft, main.index, "kehitettava")
        editor.add_verbal_class(kb, draft, card(view, "sanallinenMaarays").index, "melu")
        editor.save(kb, project, unit, draft)
    for unit in units[1:3]:
        draft = editor.start(project, unit)
        verbal = card(editor.view(kb, project, unit, draft), "sanallinenMaarays")
        editor.remove_verbal_class(
            draft, verbal.index, [c for c, _ in verbal.verbal_classes].index("maisema")
        )
        editor.save(kb, project, unit, draft)
    return project


def test_metric_counts_groups_as_such_and_edited(kb):
    project = edited_legend(kb)
    m = learning.metrics(kb, project)
    assert (m.groups, m.as_such, m.edited) == (4, 1, 3)
    assert m.by_source == {"koodisto": [4, 3]}
    assert m.changes == {"lisatieto_lisatty": 2, "laji_lisatty": 2, "laji_poistettu": 2}
    assert m.details["lisatieto_lisatty"] == {"Kehitettävä": 2}
    lines = "\n".join(learning.metrics_lines(m))
    assert "sellaisenaan 1, käyttäjän muokkaamia 3 (75 %)" in lines
    assert "| koodien nimet | 4 | 3 |" in lines and "| lisätieto lisätty | 2 | Kehitettävä 2 |" in lines
    md = report.markdown(project, kb)
    assert "## Muokkaukset ja oppiminen" in md and "### Ehdotukset sanastoon" in md
    assert "### Ehdotukset hyväksytyiksi muunnoksiksi" in md and "R-03" in md  # u003 left out
    rows = list(csv.DictReader(io.StringIO(report.csv_text(project, kb))))
    assert [r["muokattu"] for r in rows] == ["kyllä", "kyllä", "kyllä", "ei"]
    assert rows[0]["rakenteen_lahde"] == "koodisto" and "Kehitettävä" in rows[0]["muutokset"]
    assert workflow.summary_text(project).endswith("Käyttäjän muokkaamia 3.")


def test_metric_without_edits(kb):
    _, project = convert(kb)
    m = learning.metrics(kb, project)
    assert (m.groups, m.as_such, m.edited, m.by_source) == (1, 1, 0, {"vakioluettelo": [1, 0]})
    assert "Ei ehdotettavia käyttäjän versioita." in report.markdown(project, kb)


# -- vocabulary suggestions -------------------------------------------------------------------------


def test_vocabulary_suggestions_from_recurring_corrections(kb):
    project = edited_legend(kb)
    found = {(s.section, s.add): s for s in learning.vocabulary_suggestions(kb, [project])}
    modifier = found[("maareet", True)]
    assert modifier.entry == {"sana": "parannettava", "lisatieto": "kehitettava"}
    assert modifier.units == ("u001", "u002")
    added = found[("sanallisen_lajit", True)]
    assert added.entry == {"melu": ["äänitasoja", "seurataan"]} and added.count == 2
    removed = found[("sanallisen_lajit", False)]
    assert removed.entry == {"maisema": ["maisema"]} and "maisemallisesti" in removed.text
    assert learning.vocabulary_suggestions(kb, [project], minimum=3) == []
    text = learning.suggestions_yaml(list(found.values()))
    assert yaml.safe_load(text)["maareet"][0]["lisaa"] == {"sana": "parannettava", "lisatieto": "kehitettava"}


def test_heading_keywords_from_k5_answers(kb):
    legend = (
        "VIHERYHTEYSALUE\nAlue on viheryhteys.\n\nLÄHIVIRKISTYS VIHERYHTEYSALUE\nAlue on lähivirkistykseen.\n"
    )
    request = workflow.ConversionRequest(text=legend, legend=True)
    project = workflow.rule_based(kb, request)
    decisions = []
    for unit in project.units:
        k5 = next(q for q in unit.proposal.questions if q.kind == "K5")
        decisions.append(workflow.decision_for(unit, k5, "koodi:virkistysalue"))
    project = workflow.rule_based(kb, dataclasses.replace(request, decisions=decisions))
    (keyword,) = [
        s for s in learning.vocabulary_suggestions(kb, [project]) if s.section == "otsikon_avainsanat"
    ]
    assert keyword.entry == {"alku": "viheryhteysalue", "kaavamaarayslaji": "virkistysalue"}


def test_quantity_unit_from_user_values(kb):
    projects = []
    for heading in ("TYÖPAIKKOJEN ALUE", "PALVELUJEN ALUE"):
        _, project = convert(kb, "Rakennusoikeus on 6 000 kem2.", heading, None)
        unit = project.units[0]
        draft = editor.start(project, unit)
        index = editor.add_regulation(kb, "yleiskaava", draft, "sallittuKerrosala")
        editor.set_value(kb, draft, index, 6000)
        editor.save(kb, project, unit, draft)
        projects.append(project)
    (quantity,) = [s for s in learning.vocabulary_suggestions(kb, projects) if s.section == "suureet"]
    assert quantity.entry == {
        "yksikko": "kem2",
        "kaavamaarayslaji": "sallittuKerrosala",
        "arvotyyppi": "PositiveNumeric",
        "mittayksikko": "k-m2",
    }
    assert quantity.units == ("1/u001", "2/u001")  # unit ids of different projects


# -- the dock export and the command line ------------------------------------------------------------


def test_export_writes_the_proposal_only_with_versions(kb, tmp_path):
    _, plain = convert(kb)
    result = workflow.export(kb, plain, tmp_path, "tavallinen", ["projekti", "hyvaksyttavat"])
    assert "hyvaksyttavat" not in result.paths and "ei tehty" in result.notes[0]
    _, project, _ = edited_p3(kb)
    result = workflow.export(kb, project, tmp_path, "muokattu", ["projekti", "hyvaksyttavat"])
    assert result.paths["hyvaksyttavat"].name == "muokattu_hyvaksyttavat.yaml"
    assert yaml.safe_load(result.paths["hyvaksyttavat"].read_text(encoding="utf-8"))["ryhmat"]
    assert "1 ryhmää" in result.notes[0]


def test_kma_learn(kb, tmp_path, capsys):
    project = edited_legend(kb)
    path = tmp_path / "kartta.kma.json"
    project.save(path)
    vocabulary = tmp_path / "sanasto.yaml"
    assert cli.main(["learn", str(path), "--sanasto", str(vocabulary)]) == 0
    out = capsys.readouterr().out
    assert "käyttäjän muokkaamia 3" in out and "parannettava" in out
    assert (tmp_path / "kartta_hyvaksyttavat.yaml").exists() and vocabulary.exists()
    assert cli.main(["learn", str(tmp_path / "puuttuu.kma.json")]) == cli.EXIT_USAGE
