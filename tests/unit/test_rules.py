"""Rule engine v1: a passing and a failing case for every rule (plan 10.1).

ADR-0024: every rule rests on Ryhti, the national code lists or the plan data model; a case
that Ryhti accepts although the code list rules it out is a conflict (``ristiriita``).
"""

import pytest

from kaavamaaraysavustaja.core.model import (
    AdditionalInfo,
    CodeRef,
    GroupProposal,
    Recommendation,
    Regulation,
    SourceUnit,
    Value,
)
from kaavamaaraysavustaja.core.rules import RuleEngine
from kaavamaaraysavustaja.core.rules.checks import CHECKS

U = "http://uri.suomi.fi/codelist/rytj/"
TEXT = "Aluetta kehitetään."


def t(code):
    return CodeRef(U + "RY_Kaavamaarayslaji/code/" + code)


def i(code, value=None):
    return AdditionalInfo(
        CodeRef(U + "RY_Kaavamaarayksen_Lisatiedonlaji/code/" + code),
        Value("Code", code=t(value)) if value else None,
    )


def v(code):
    return CodeRef(U + "RY_Sanallisen_Kaavamaarayksen_Laji/code/" + code)


def verbal(text=TEXT, kinds=("kehittamisperiaate",), type_code="sanallinenMaarays"):
    return Regulation(
        "s",
        t(type_code),
        Value("LocalizedText", text={"fin": text}),
        [],
        [v(k) for k in kinds],
        (0, len(text)),
    )


def reg(code, *infos, value=None):
    return Regulation("r", t(code), value, list(infos))


def unit(
    *regulations,
    kind="kaavakohde",
    geometry=("alue",),
    letter="C",
    title="Keskustatoimintojen alue",
    text=TEXT,
    recommendations=(),
):
    proposal = GroupProposal(
        "g",
        kind,
        {"fin": title},
        letter,
        list(geometry),
        regulations=list(regulations),
        recommendations=list(recommendations),
    )
    return SourceUnit(
        "u1", "merkinta" if kind != "yleismaarays" else "yleismaarays", text, text, proposal=proposal
    )


@pytest.fixture(scope="module")
def engine(kb):
    return RuleEngine(kb)


def results(engine, u, rule_id, mode="vooka"):
    return [r for r in engine.check(u, plan_level="yleiskaava", mode=mode) if r.rule_id == rule_id]


def severities(engine, u, rule_id):
    return [r.severity for r in results(engine, u, rule_id)]


GOOD = unit(reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), verbal())


REMOVED = {"R-05", "R-13", "R-15", "R-18"}  # only the guide (ADR-0024); ids are not reused


def test_every_rule_has_a_check(kb):
    assert {r["tarkistus"] for r in kb.rules["saannot"]} <= set(CHECKS)
    expected = [f"R-{n:02d}" for n in range(1, 23) if f"R-{n:02d}" not in REMOVED]
    assert [r["tunnus"] for r in kb.rules["saannot"]] == expected
    assert not {"quantity_additional_infos", "connection_need_line", "annex_title", "number_in_text"} & set(
        CHECKS
    )


def test_rule_sources_are_ryhti_code_lists_or_the_data_model(kb):
    """ADR-0024: no rule rests on the Katja decree, the guide or the memo."""
    for rule in kb.rules["saannot"]:
        source = " ".join(str(rule.get("lahde", "")).split()).lower()
        assert not any(word in source for word in ("opas", "katja", "muistio")), rule["tunnus"]
        assert any(word in source for word in ("ryhti", "koodi", "kaavatietomalli", "periaate")), rule[
            "tunnus"
        ]


def test_good_group_has_no_findings(engine):
    found = engine.check(GOOD, plan_level="yleiskaava", mode="vooka")
    assert [(r.rule_id, r.severity) for r in found if r.severity != "huomio"] == []


def test_r01_codes(engine):
    assert severities(engine, unit(reg("eiOlemassa"), verbal()), "R-01") == ["virhe"]
    # Ryhti rejects a retired code (Syke test environment 30.11.2026: req-codevalue-is-not-valid).
    retired = results(engine, unit(reg("muuArkeologinenKohde", i("osaAlue")), verbal()), "R-01")
    assert [(r.severity, r.case) for r in retired] == [("virhe", "poistunut")]
    assert "quality/req-codevalue-is-not-valid" in retired[0].ryhti_rules
    assert severities(engine, unit(reg("asuinpientaloalue", i("paakayttotarkoitus")), verbal()), "R-01") == []
    # Ryhti accepts a code outside the plan level's definition hierarchy: a known conflict (RK-01).
    town_plan_only = unit(reg("rautatienSuojaAlue", i("osaAlue")), verbal(), letter="x")
    found = results(engine, town_plan_only, "R-01")
    assert [(r.severity, r.conflict) for r in found] == [("ristiriita", "RK-01")]
    other = unit(
        reg(
            "rakennuspaikka",
            AdditionalInfo(
                CodeRef(U + "RY_Kaavamaarayksen_Lisatiedonlaji/code/rakennusluvanPeruste"),
                Value("Code", code=CodeRef(U + "oikeusvaik_YK/code/12")),
            ),
        )
    )
    assert severities(engine, other, "R-01") == []  # oikeusvaik_YK in the knowledge base (TP-2026.12-2)
    unknown = unit(
        reg(
            "rakennuspaikka",
            AdditionalInfo(
                CodeRef(U + "RY_Kaavamaarayksen_Lisatiedonlaji/code/rakennusluvanPeruste"),
                Value("Code", code=CodeRef(U + "eiTietopohjassa/code/12")),
            ),
        )
    )
    assert "huomio" in severities(engine, unknown, "R-01")  # a code list not in the knowledge base
    assert severities(engine, GOOD, "R-01") == []


def test_r02_header_level(engine):
    assert severities(engine, unit(reg("keskustatoimintojenAlue", i("tyyppi")), verbal()), "R-02") == [
        "virhe"
    ]
    assert severities(engine, GOOD, "R-02") == []


def test_r03_verbal_types(engine):
    assert severities(
        engine, unit(reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), verbal(kinds=())), "R-03"
    ) == ["virhe"]
    wrong = reg("keskustatoimintojenAlue", i("paakayttotarkoitus"))
    wrong.verbal_types = [v("liikenne")]
    assert severities(engine, unit(wrong, verbal()), "R-03") == ["virhe"]
    assert severities(engine, GOOD, "R-03") == []


def test_r03_restriction_without_text_names_the_restriction(engine):
    """mrr without text: Ryhti still wants a verbal type, but the message must not claim the group
    has a verbal regulation (user feedback 29.11.2026)."""
    restriction = reg("maaraAikainenRakentamisrajoitus", i("osaAlue"), i("valiaikainenMaarays"))
    found = results(engine, unit(restriction, letter="mrr", text=""), "R-03")
    assert [r.severity for r in found] == ["virhe"]
    assert "Sanallisella" not in found[0].message
    assert "rajoitus" in found[0].message and "lajin" in found[0].message
    restriction.verbal_types = [v("rakentamismaarays")]
    assert results(engine, unit(restriction, letter="mrr", text=""), "R-03") == []


def test_r04_quantity(engine):
    ok = unit(
        reg("keskustatoimintojenAlue", i("paakayttotarkoitus")),
        reg("sallittuKerrosala", value=Value("PositiveNumeric", number=70000, unit="k-m2")),
        verbal(),
    )
    assert severities(engine, ok, "R-04") == []
    missing = unit(
        reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), reg("sallittuKerrosala"), verbal()
    )
    assert severities(engine, missing, "R-04") == ["virhe"]
    # R-05 removed (ADR-0024): Ryhti accepts other information on a quantity (Syke 30.11.2026).
    extra = unit(
        reg("keskustatoimintojenAlue", i("paakayttotarkoitus")),
        reg("sallittuKerrosala", i("uusi"), value=Value("PositiveNumeric", number=1)),
        verbal(),
    )
    assert [
        r for r in engine.check(extra, plan_level="yleiskaava", mode="vooka") if r.severity != "huomio"
    ] == []


def test_r06_use_class_target(engine):
    bad = unit(reg("kehittamisvyohyke", i("osaAlue"), i("kayttotarkoituskohdistus")), verbal(), letter="c-1")
    assert severities(engine, bad, "R-06") == ["virhe"]
    good = unit(
        reg("kehittamisvyohyke", i("osaAlue"), i("kayttotarkoituskohdistus", "keskustatoimintojenAlue")),
        verbal(),
        letter="c-1",
    )
    assert severities(engine, good, "R-06") == []


def test_r07_main_use(engine):
    assert severities(
        engine, unit(reg("raitiotie", i("paakayttotarkoitus")), geometry=("alue",)), "R-07"
    ) == ["virhe"]
    assert severities(engine, GOOD, "R-07") == []


def test_r08_main_use_or_sub_area_by_geometry(engine):
    # Ryhti accepts a main use and a sub-area in the same group and a second regulation without
    # either (Syke test environment 30.11.2026): only the guide asked for the same information.
    mixed = unit(
        reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), reg("virkistysalue", i("osaAlue")), verbal()
    )
    assert severities(engine, mixed, "R-08") == []
    second = unit(reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), reg("tyopaikkojenAlue"), verbal())
    assert severities(engine, second, "R-08") == []
    # An area object needs one (Ryhti req-geom-areaobject-…-mandatory), also when only verbal.
    assert severities(engine, unit(reg("tyopaikkojenAlue"), verbal()), "R-08") == ["virhe"]
    assert severities(engine, unit(verbal(), letter=None), "R-08") == ["virhe"]
    point = unit(reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), geometry=("piste",))
    assert severities(engine, point, "R-08") == ["virhe"]
    unknown = unit(reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), geometry=())
    assert severities(engine, unknown, "R-08") == ["huomio"]
    assert severities(engine, GOOD, "R-08") == []


def test_r09_not_only_quantity(engine):
    only_quantity = unit(reg("sallittuKerrosala", value=Value("PositiveNumeric", number=1)), letter=None)
    assert severities(engine, only_quantity, "R-09") == ["virhe"]
    # Ryhti accepted a point object with only a verbal regulation (Syke 30.11.2026).
    point = unit(verbal(), geometry=("piste",), letter=None)
    assert severities(engine, point, "R-09") == []
    assert [
        r.rule_id for r in engine.check(point, plan_level="yleiskaava", mode="vooka") if r.severity == "virhe"
    ] == []
    assert severities(engine, GOOD, "R-09") == []


def test_r10_general_group(engine):
    bad = unit(reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), kind="yleismaarays", letter=None)
    assert severities(engine, bad, "R-10") == ["virhe"]
    assert severities(engine, unit(kind="yleismaarays", letter=None), "R-10") == ["virhe"]  # empty
    assert severities(engine, unit(verbal(), kind="yleismaarays", letter=None), "R-10") == []


def test_r11_letter_code(engine):
    assert severities(
        engine, unit(reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), verbal(), letter=None), "R-11"
    ) == ["virhe"]
    assert severities(engine, GOOD, "R-11") == []


def test_r12_development_zone(engine):
    """The code list description of kehittamisvyohyke; Ryhti accepts both deviations (RK-04, RK-05)."""
    no_text = unit(reg("kehittamisvyohyke", i("osaAlue")), letter="k", text="")
    found = results(engine, no_text, "R-12")
    assert [(r.severity, r.conflict) for r in found] == [("ristiriita", "RK-04")]
    line = unit(reg("kehittamisvyohyke"), verbal(type_code="suunnittelumaarays"), geometry=("viiva",))
    assert [(r.severity, r.conflict) for r in results(engine, line, "R-12")] == [("ristiriita", "RK-05")]
    # With a sub-area Ryhti rejects a line: R-08 tells it, R-12 does not repeat it.
    with_sub_area = unit(reg("kehittamisvyohyke", i("osaAlue")), verbal(), geometry=("viiva",))
    assert severities(engine, with_sub_area, "R-12") == []
    assert severities(engine, with_sub_area, "R-08") == ["virhe"]
    # The description asks for a verbal regulation, not for suunnittelumääräys: no note any more.
    upper_code = unit(reg("kehittamisvyohyke", i("osaAlue")), verbal())
    assert severities(engine, upper_code, "R-12") == []
    ok = unit(reg("kehittamisvyohyke", i("osaAlue")), verbal(type_code="suunnittelumaarays"))
    assert severities(engine, ok, "R-12") == []


def test_conflicts_do_not_block_and_are_not_checks(kb, engine):
    """ADR-0024: a conflict is its own kind of result, not an error, a warning or a note."""
    from kaavamaaraysavustaja.core.convert import overall_confidence
    from kaavamaaraysavustaja.exporters.report import is_automatable

    group = unit(reg("kehittamisvyohyke", i("osaAlue")), letter="k", text="")
    group.proposal.rule_results = engine.check(group, plan_level="yleiskaava", mode="vooka")
    p = group.proposal
    assert [r.conflict for r in p.conflicts()] == ["RK-04"]
    assert all(r.severity != "ristiriita" for r in p.checks())
    assert not p.results("virhe") and not p.results("varoitus") and not p.results("huomio")
    p.confidence = "korkea"
    assert overall_confidence(p)[0] == "keskitaso"
    p.confidence = overall_confidence(p)[0]
    assert is_automatable(p)  # does not block the export or the acceptance as such
    entry = kb.conflicts["RK-04"]
    assert entry["ryhti"]["tulos"] == "hyvaksyy" and entry["koodisto"]["uri"].endswith("/kehittamisvyohyke")


def test_r14_temporary(engine):
    bad = unit(reg("maaraAikainenRakentamisrajoitus", i("osaAlue")), verbal())
    assert severities(engine, bad, "R-14") == ["virhe"]
    good = unit(reg("maaraAikainenRakentamisrajoitus", i("osaAlue"), i("valiaikainenMaarays")), verbal())
    assert severities(engine, good, "R-14") == []
    assert severities(engine, good, "R-22") == []  # where it belongs: no note
    ban = unit(reg("maaraAikainenKieltoRakennuksenRakentamiseksi", i("osaAlue")), verbal())
    assert severities(engine, ban, "R-14") == ["virhe"]


def test_temporary_regulations_are_data(kb):
    """R-14 and R-22 read the temporary regulation types from the rules (CLAUDE.md rule 3)."""
    from kaavamaaraysavustaja.core.rules import checks

    assert not hasattr(checks, "TEMPORARY_TYPES")
    assert checks.temporary_codes(kb) == (
        "valiaikainenMaarays",
        {"maaraAikainenRakentamisrajoitus", "maaraAikainenKieltoRakennuksenRakentamiseksi"},
    )


def test_r22_temporary_information_on_another_regulation(engine):
    """P3-04: on an area reservation the information makes the reservation itself temporary.
    Ryhti allows it (Syke test environment 29.11.2026), so it is a note."""
    group = unit(reg("tyopaikkojenAlue", i("paakayttotarkoitus"), i("valiaikainenMaarays")), verbal())
    found = [r for r in engine.check(group, plan_level="yleiskaava", mode="vooka") if r.rule_id == "R-22"]
    assert [(r.severity, r.target) for r in found] == [("huomio", "määräys 1")]
    assert "tyopaikkojenAlue" in found[0].message and "maaraAikainenRakentamisrajoitus" in found[0].message
    assert not [r for r in engine.check(GOOD, plan_level="yleiskaava", mode="vooka") if r.rule_id == "R-22"]


def test_r21_missing_value_is_a_conflict_wrong_type_an_error(engine):
    """Syke test environment 29.–30.11.2026: Ryhti accepts a missing value (RK-02, RK-03) but
    rejects a value of the wrong type (allowed-datatypes)."""
    share = "kayttotarkoituksenOsuusKerrosalastaPros"
    missing = unit(reg("asumisenAlue", i("paakayttotarkoitus"), i(share)), verbal(), letter="A")
    assert [(r.severity, r.case, r.conflict) for r in results(engine, missing, "R-21")] == [
        ("ristiriita", "arvo_puuttuu", "RK-03")
    ]
    wrong = AdditionalInfo(
        CodeRef(U + "RY_Kaavamaarayksen_Lisatiedonlaji/code/" + share),
        Value("LocalizedText", text={"fin": "30"}),
    )
    wrong_type = unit(reg("asumisenAlue", i("paakayttotarkoitus"), wrong), verbal(), letter="A")
    assert severities(engine, wrong_type, "R-21") == ["virhe"]
    period = unit(reg("tyopaikkojenAlue", i("paakayttotarkoitus"), i("valiaikainenMaarays")), verbal())
    assert [(r.severity, r.conflict) for r in results(engine, period, "R-21")] == [("ristiriita", "RK-02")]


def test_removed_guide_rules_give_nothing(engine):
    """R-05, R-13, R-15 and R-18 rested only on the guide (ADR-0024)."""
    no_text = unit(reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), title="Keskusta", text="")
    area_need = unit(reg("liikennealue", i("yhteystarve"), i("osaAlue")), geometry=("alue",), letter=None)
    text = "Vähittäiskaupan kerrosalan enimmäismitoitus Kalevassa on 70 000 k-m²."
    number = unit(reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), verbal(text), text=text)
    for u in (no_text, area_need, number):
        found = engine.check(u, plan_level="yleiskaava", mode="vooka")
        assert not {r.rule_id for r in found} & REMOVED, found


def test_r16_general_targets(engine):
    text = "Yleiskaavan RA ja R -alueilla yleiskaavaa voidaan käyttää rakentamisen ohjaamiseen."
    general = unit(verbal(text), kind="yleismaarays", letter=None, text=text)
    assert severities(engine, general, "R-16") == ["huomio"]
    assert severities(engine, unit(verbal(), kind="yleismaarays", letter=None), "R-16") == []


def test_r17_recommendation(engine):
    bad = unit(
        *GOOD.proposal.regulations, recommendations=[Recommendation("k", {"fin": "Puusto tulee säilyttää."})]
    )
    assert severities(engine, bad, "R-17") == ["varoitus"]
    good = unit(
        *GOOD.proposal.regulations,
        recommendations=[Recommendation("k", {"fin": "Puusto suositellaan säilytettäväksi."})],
    )
    assert severities(engine, good, "R-17") == []


def test_r19_source_text(engine):
    changed = unit(reg("keskustatoimintojenAlue", i("paakayttotarkoitus")), verbal("Aluetta kehitetään!"))
    assert "virhe" in severities(engine, changed, "R-19")
    assert severities(engine, GOOD, "R-19") == []
    assert results(engine, changed, "R-19", mode="laadinta") == []  # VOOKA only


def test_r20_color(engine):
    bad = unit(*GOOD.proposal.regulations)
    bad.proposal.color_code = "punainen"
    assert severities(engine, bad, "R-20") == ["virhe"]
    good = unit(*GOOD.proposal.regulations)
    good.proposal.color_code = "#A0B1C2"
    assert severities(engine, good, "R-20") == []


def test_ryhti_rule_ids_have_messages(kb):
    for rule in kb.rules["saannot"]:
        for rule_id in rule.get("ryhti") or []:
            assert kb.ryhti_message(rule_id), f"{rule['tunnus']}: {rule_id}"


def test_ryhti_rule_id_normalization(kb):
    from kaavamaaraysavustaja.knowledge.base import normalize_ryhti_rule_id

    assert normalize_ryhti_rule_id("quality__req_planregulationgroup_letteridentifier_not_null") == (
        "quality/req-planregulationgroup-letteridentifier-not-null"
    )
    assert kb.ryhti_message("quality__req_geom_areaobject_additionalinfo_mainuseclass_section_area_mandatory")


def test_vocabulary_codes_exist(kb):
    index = kb.index
    voc = kb.vocabulary
    for entry in voc["maareet"]:
        assert index.get("RY_Kaavamaarayksen_Lisatiedonlaji", entry["lisatieto"]), entry
    for code in voc["sanallisen_lajit"]:
        assert index.get("RY_Sanallisen_Kaavamaarayksen_Laji", code), code
    for code in voc["sanallisen_maarayksen_tyypit"]:
        assert index.get("RY_Kaavamaarayslaji", code), code
    for entry in voc["otsikon_avainsanat"]:
        assert index.get("RY_Kaavamaarayslaji", entry["kaavamaarayslaji"]), entry
    for entry in voc["suureet"]:
        assert index.get("RY_Kaavamaarayslaji", entry["kaavamaarayslaji"]).in_extension("suure"), entry
