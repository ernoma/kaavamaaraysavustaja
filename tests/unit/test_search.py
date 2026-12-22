"""Search of regulation types (T-28 H1): core/search.py, the search terms of the knowledge base
(rules/hakusanat.yaml from tools/build_knowledge.py) and the link proposals (tools/link_terms.py)."""

import copy
import json
from dataclasses import replace

import pytest
import yaml

from kaavamaaraysavustaja.core import search
from tools import build_knowledge as bk
from tools import link_terms

YK = "yleiskaava"
LEISURE = "vapaaAjanAsumisenAlue"


@pytest.fixture(scope="module")
def kb_terms(kb):
    """The knowledge base with the links the user would check: the Built Environment
    terminology (loma-asunto) and YSO (loma-asunnot, kesämökit)."""
    terms = copy.deepcopy(kb.search_terms)
    terms.setdefault("koodit", {}).setdefault(LEISURE, []).extend(
        [
            {
                "sana": "loma-asunto",
                "lahde": "rakymp",
                "kasite": "https://iri.suomi.fi/terminology/rakymp/c799",
            },
            {"sana": "loma-asunnot", "lahde": "yso", "kasite": "http://www.yso.fi/onto/yso/p21784"},
            {"sana": "kesämökit", "lahde": "yso", "kasite": "http://www.yso.fi/onto/yso/p21784"},
        ]
    )
    return replace(kb, search_terms=terms)


def values(hits):
    return [h.value for h in hits]


# -- text helpers ------------------------------------------------------------------------------


def test_term_key_and_near_terms():
    assert search.term_key("Vapaa-ajan asumisen alue") == "vapaa-ajan asumisen"
    assert search.term_key("LOMA-ASUNTOALUE") == "loma-asunto"
    assert search.near_terms("vapaa-ajan asumisen", "vapaa-ajan asunto")
    assert search.near_terms("energiahuollon", "energiahuolto")
    assert not search.near_terms("asumisen", "asumisoikeus")
    assert search.near_terms("vapaa-ajan asumisen", "vapaa-ajan asunnot")
    assert not search.near_terms("rakennuspaikka", "rakennusosa")


def test_parts_split_hyphenated_words():
    assert search.parts("Loma-asunto") == ["loma-asunto", "loma", "asunto"]


# -- search_codes ------------------------------------------------------------------------------


@pytest.mark.parametrize("query", ["loma", "loma-asunto", "kesämökki"])
def test_leisure_housing_in_the_first_three(kb_terms, query):
    """Acceptance (H1): loma, loma-asunto and kesämökki find vapaaAjanAsumisenAlue."""
    hits = search.search_codes(kb_terms, YK, query)
    assert LEISURE in values(hits[:3])
    assert next(h for h in hits if h.value == LEISURE).reason.startswith("synonyymi: ")


def test_reason_names_the_source(kb_terms):
    hit = search.search_codes(kb_terms, YK, "loma-asunto")[0]
    assert hit.value == LEISURE
    assert hit.reason == "synonyymi: loma-asunto (Rakennetun ympäristön pääsanasto)"
    hit = search.search_codes(kb_terms, YK, "kesämökki")[0]
    assert hit.reason == "synonyymi: kesämökit (YSO)"


def test_annex_4_letter_code(kb):
    """Acceptance (H1): RA finds the same code first, now by the code list's short name."""
    hit = search.search_codes(kb, YK, "RA")[0]
    assert (hit.value, hit.reason) == (LEISURE, "kirjaintunnus: RA")


@pytest.mark.parametrize("level", ["yleiskaava", "asemakaava", "maakuntakaava"])
def test_every_short_name_finds_its_code_first(kb, level):
    """S1 (ADR-0033): AO, AR, VP … find their code first; the second only when two codes share
    the letters in the code list or annex 4 gives them to another code."""
    second = []
    for code in search.allowed_codes(kb, level):
        if code.short_name:
            place = values(search.search_codes(kb, level, code.short_name)).index(code.value)
            assert place <= 1, code.short_name
            second += [code.value] * place
    assert len(second) <= 1, second


@pytest.mark.parametrize("query", ["A", "V", "S", "M", "AP", "ET", "tv"])
def test_short_query_finds_only_letter_codes(kb, query):
    hits = search.search_codes(kb, YK, query)
    assert hits
    for hit in hits:
        assert hit.reason.split(": ")[1].casefold().startswith(query.casefold())
    assert hits[0].reason.split(": ")[1] == query


def test_part_inside_a_word_is_last(kb):
    hits = search.search_codes(kb, YK, "tori")
    assert "moottoriTaiMoottoriliikenneTie" in values(hits)
    assert all(h.score <= search.LOOSE for h in hits)
    reasons = [h.reason for h in search.search_codes(kb, YK, "satama")]
    assert reasons[-1] == search.INSIDE_WORD  # venesatama
    assert search.INSIDE_WORD not in [h.reason for h in search.search_codes(kb, YK, "tie")]


def test_two_uses_are_searched_one_by_one(kb):
    groups = search.search_groups(kb, YK, "asuminen ja virkistys")
    assert [g[0] for g in groups] == ["asuminen", "virkistys", "asuminen ja virkistys"]
    assert groups[0][1][0].value == "asumisenAlue" and groups[1][1][0].value == "virkistysalue"
    # a whole name with "ja" stays one search
    assert len(search.search_groups(kb, YK, "maa- ja metsätalous")) == 1
    assert search.search_groups(kb, YK, "xyzzy") == []


def test_first_hits_that_must_stay(kb):
    """The good results of the search before ADR-0033."""
    first = {
        "loma-asunto": LEISURE,
        "työpaikka": "tyopaikkojenAlue",
        "RA": LEISURE,
        "keskuspuisto": "virkistysalue",
        "kerrostalo": "asuinkerrostaloalue",
        "pohjavesi": "pohjavesialue",
        "melu": "melualue",
    }
    assert {q: search.search_codes(kb, YK, q)[0].value for q in first} == first


def test_no_proper_nouns_of_yso(kb):
    assert "puisto" not in values(search.search_codes(kb, YK, "rautatie"))
    assert bk.is_proper_noun("Riihimäen rautatienpuisto")
    assert not bk.is_proper_noun("BMX-pyöräily") and not bk.is_proper_noun("rautatiet")


def test_name_word_inflection_swedish_and_description(kb):
    kb = replace(kb, search_terms={})  # without synonyms (YSO has työpaikka as such)
    reasons = {h.value: h.reason for h in search.search_codes(kb, YK, "asumisen")}
    assert reasons["asumisenAlue"] == "nimen sana"
    assert search.search_codes(kb, YK, "työpaikka")[0].value == "tyopaikkojenAlue"
    assert search.search_codes(kb, YK, "työpaikka")[0].reason == "taivutusmuoto"
    swedish = {h.value: h.reason for h in search.search_codes(kb, YK, "rekreationsområde")}
    assert swedish["virkistysalue"] == "ruotsiksi: Rekreationsområde"
    assert any(h.reason == "kuvaus" for h in search.search_codes(kb, YK, "loma"))


def test_own_search_vocabulary(kb):
    hit = search.search_codes(kb, YK, "keskuspuisto")[0]
    assert (hit.value, hit.reason) == ("virkistysalue", "synonyymi: keskuspuisto (hakusanasto)")
    assert "yhdyskuntateknisenHuollonAlue" in values(search.search_codes(kb, YK, "puhdistamo"))


def test_plan_level_limits_the_codes(kb):
    """Only the plan level's choosable codes (no header-level, verbal or quantity codes)."""
    from kaavamaaraysavustaja.core.convert import choosable_codes

    allowed = {c.value for c in choosable_codes(kb, YK)}
    for query in ("alue", "a", "rakennus", "loma"):
        assert set(values(search.search_codes(kb, YK, query))) <= allowed


def test_given_values_limit_the_search(kb):
    hits = search.search_codes(kb, YK, "alue", values=["virkistysalue", "asumisenAlue"])
    assert set(values(hits)) == {"virkistysalue", "asumisenAlue"}


def test_empty_query(kb):
    assert search.search_codes(kb, YK, "  ") == []
    assert search.suggest_codes(kb, YK, "") == []


# -- suggest_codes -----------------------------------------------------------------------------


def test_heading_suggestion_with_a_synonym(kb_terms):
    hits = search.suggest_codes(kb_terms, YK, "LOMA-ASUNTOALUE")
    assert hits[0].value == LEISURE
    assert hits[0].reason == "synonyymi: loma-asunto (Rakennetun ympäristön pääsanasto)"
    assert search.suggest_codes(kb_terms, YK, "YHTEISÖJEN LOMA-ASUNTOALUE")[0].value == LEISURE


def test_heading_suggestion_from_annex_4_and_name(kb):
    hit = search.suggest_codes(kb, YK, "Vapaa-ajan asumisen alue")[0]
    assert hit.value == LEISURE
    assert hit.reason.startswith("liite 4: ")
    assert "varikko" in values(search.suggest_codes(kb, YK, "RAITIOTIEVARIKKO"))


def test_at_most_five_suggestions(kb):
    assert len(search.suggest_codes(kb, YK, "ALUE")) <= 5


def test_metric_test_plan_headings(kb_terms, root):
    """Metric, not a quality gate (H1): the right code among the first five suggestions for the
    test plan's K5 headings at least 7 times out of 10."""
    settings = yaml.safe_load((root / "tests" / "data" / "kaava_asetukset.yaml").read_text(encoding="utf-8"))
    cases = [
        (r["otsikko"], r["valinta"].split(":", 1)[1]) for r in settings["ratkaisut"] if r["tyyppi"] == "K5"
    ]
    assert len(cases) == 10
    found = sum(code in values(search.suggest_codes(kb_terms, YK, heading)) for heading, code in cases)
    assert found >= 7, found


# -- result rows of the dock -------------------------------------------------------------------


def test_result_rows_without_query_suggest_then_browse(kb_terms):
    from kaavamaaraysavustaja.core import editor

    choices = editor.code_choices(kb_terms, YK)
    rows = search.result_rows(kb_terms, YK, "", choices, heading="LOMA-ASUNTOALUE")
    assert rows[0].header and rows[0].title == "Ehdotukset otsikon perusteella (LOMA-ASUNTOALUE)"
    first = rows[1]
    assert first.value == LEISURE
    assert first.title == "Vapaa-ajan asumisen alue (vapaaAjanAsumisenAlue) – voi olla pääkäyttötarkoitus"
    assert first.text.splitlines()[1].strip().startswith("synonyymi: loma-asunto (")
    assert not first.summary.startswith("Ilmaisee")
    assert rows[first_header := next(i for i in range(2, len(rows)) if rows[i].header)].title == (
        "— Kaikki kaavatason koodit —"
    )
    assert len([r for r in rows[first_header:] if not r.header]) == len(choices)


def test_result_rows_with_query_and_no_hits(kb_terms):
    from kaavamaaraysavustaja.core import editor

    choices = editor.code_choices(kb_terms, YK)
    rows = search.result_rows(kb_terms, YK, "loma", choices)
    assert rows[0].title.startswith("Hakutulokset (")
    assert rows[1].value == LEISURE and rows[1].reason.startswith("synonyymi: ")
    rows = search.result_rows(kb_terms, YK, "xyzzy", choices)
    assert len(rows) == 1 and rows[0].header and rows[0].title.startswith("Ei osumia.")


def test_search_shows_narrower_codes_under_the_hit(kb):
    """Palaute 13.12.2026: keskuspuisto shows virkistysalue and the codes under it, indented;
    työpaikka shows palvelujenAlue under työpaikkojen alue (code list hierarchy)."""
    from kaavamaaraysavustaja.core import editor

    choices = editor.code_choices(kb, YK)
    rows = search.result_rows(kb, YK, "keskuspuisto", choices)
    assert rows[1].value == "virkistysalue" and rows[1].depth == 0
    narrower = {r.value: r for r in rows[2:]}
    assert {"lahivirkistysalue", "puisto", "uimaranta"} <= set(narrower)
    assert narrower["puisto"].reason == "alakoodi: Virkistysalue" and narrower["puisto"].depth == 1
    assert narrower["puisto"].text.startswith("    ↳ Puisto")
    assert narrower["ulkoiluTaiVirkistysReitti"].depth == 2
    assert rows[0].title == f"Hakutulokset ({len(rows) - 1})"
    values_ = [r.value for r in search.result_rows(kb, YK, "työpaikka", choices)]
    assert values_.index("tyopaikkojenAlue") < values_.index("palvelujenAlue")
    assert len(values_) == len(set(values_))  # each code once


def test_suggestions_without_narrower_codes(kb):
    from kaavamaaraysavustaja.core import editor

    choices = editor.code_choices(kb, YK)
    rows = search.result_rows(kb, YK, "", choices, heading="KESKUSPUISTOVERKOSTO")
    first_browse = next(i for i in range(1, len(rows)) if rows[i].header)
    assert all(r.depth == 0 for r in rows[:first_browse])


def test_description_hit_brings_no_narrower_codes(kb):
    hits = [h for h in search.search_codes(kb, YK, "virkistys") if h.value == "virkistysalue"]
    loose = [search.Hit(hits[0].code, 30, "kuvaus")]
    assert search.with_narrower(kb, loose, {c.value: c for c in search.allowed_codes(kb, YK)}) == [
        ("virkistysalue", "kuvaus", 0)
    ]


def test_result_rows_keep_muokkaa_groups(kb):
    from kaavamaaraysavustaja.core import editor

    choices = editor.regulation_choices(kb, YK)
    rows = search.result_rows(kb, YK, "", choices, grouped=True)
    headers = [r.title for r in rows if r.header]
    assert headers[0] == "— Aluevaraukset —" and "— Rakentamisen määrä —" in headers
    # quantities can be searched on Muokkaa (not on the K5 card)
    quantity = next(c.value for c in choices if c.kind == "suure")
    name = next(c.name for c in choices if c.value == quantity)
    assert quantity in [r.value for r in search.result_rows(kb, YK, name, choices)]


def test_summary_drops_the_common_opening():
    assert search.summary("Ilmaisee, että kaavakohde kuvaa virkistysalueen.") == "virkistysalueen."
    assert search.summary("x " * 100).endswith(" …")


# -- knowledge base: rules/hakusanat.yaml --------------------------------------------------------


def test_knowledge_base_has_own_search_terms(kb):
    assert kb.manifest["hakusanat"] == "rules/hakusanat.yaml"
    assert {"sana": "keskuspuisto", "lahde": "oma"} in kb.search_terms["koodit"]["virkistysalue"]
    assert kb.search_terms["lahteet"]["oma"]["nimi"] == "hakusanasto"


def link_file(checked):
    return {
        "sanasto": {
            "nimi": "Rakennetun ympäristön pääsanasto",
            "uri": "https://iri.suomi.fi/terminology/rakymp/",
        },
        "tarkistettu": checked,
        "tarkistaja": "paikkatieto" if checked else None,
        "koodit": {
            LEISURE: {
                "nimi": "Vapaa-ajan asumisen alue",
                "kasitteet": [
                    {
                        "kasite": "https://iri.suomi.fi/terminology/rakymp/c799",
                        "termi": "vapaa-ajan asunto",
                        "osuma": "vapaa-ajan asunto",
                        "synonyymit": ["loma-asunto", "Loma-asunto"],
                    }
                ],
            }
        },
    }


def test_checked_links_become_search_terms(build_result):
    codelists = json.loads(build_result.files["knowledge/codelists/index.json"])["codelists"]
    vocabulary = {"hakusanat": {"keskuspuisto": ["virkistysalue"], "vapaa-ajan asumisen alue": [LEISURE]}}
    built = bk.build_search_terms(vocabulary, {"rakymp": link_file("2026-12-14"), "yso": None}, codelists)
    terms = built["koodit"][LEISURE]
    # the code's own name and a repeated term (case) are left out
    assert [t["sana"] for t in terms] == ["vapaa-ajan asunto", "loma-asunto"]
    assert terms[1] == {
        "sana": "loma-asunto",
        "lahde": "rakymp",
        "kasite": "https://iri.suomi.fi/terminology/rakymp/c799",
    }
    assert built["lahteet"]["rakymp"]["kaytossa"] is True
    assert "yso" not in built["lahteet"]


def test_unchecked_links_are_not_used(build_result):
    codelists = json.loads(build_result.files["knowledge/codelists/index.json"])["codelists"]
    built = bk.build_search_terms({}, {"rakymp": link_file(None)}, codelists)
    assert built["koodit"] == {}
    assert built["lahteet"]["rakymp"]["kaytossa"] is False


def test_unknown_code_stops_the_build(build_result):
    codelists = json.loads(build_result.files["knowledge/codelists/index.json"])["codelists"]
    with pytest.raises(SystemExit, match="eiOle"):
        bk.build_search_terms({"hakusanat": {"x": ["eiOle"]}}, {}, codelists)


# -- tools/link_terms.py -----------------------------------------------------------------------


def label(uid, lang, text):
    return {"@id": uid, "@type": "skos-xl:Label", "skos-xl:literalForm": {"@language": lang, "@value": text}}


def test_rakymp_export_and_proposal(kb, tmp_path):
    export = {
        "@context": {"rakymp": "https://iri.suomi.fi/terminology/rakymp/"},
        "@graph": [
            {
                "@id": "https://iri.suomi.fi/terminology/rakymp/",
                "@type": "skos:ConceptScheme",
                "dcterms:modified": {"@value": "2025-12-15T12:27:41.237Z"},
            },
            {
                "@id": "rakymp:c799",
                "@type": "skos:Concept",
                "skos:prefLabel": [{"@id": "u1"}, {"@id": "u2"}],
                "term:notRecommendedSynonym": {"@id": "u3"},
                "skos:definition": {"@language": "fi", "@value": "ei tallenneta"},
            },
            {"@id": "rakymp:c1", "@type": "skos:Concept", "skos:prefLabel": {"@id": "u4"}},
            label("u1", "fi", "vapaa-ajan asunto"),
            label("u2", "sv", "fritidsbostad"),
            label("u3", "fi", "loma-asunto"),
            label("u4", "fi", "lomautus"),
        ],
    }
    path = tmp_path / "vienti.jsonld"
    path.write_text(json.dumps(export), encoding="utf-8")
    concepts, meta = link_terms.read_rakymp(path)
    assert meta == {"muokattu": "2025-12-15"}
    concepts = {c.uri: c for c in concepts}
    leisure = concepts["https://iri.suomi.fi/terminology/rakymp/c799"]
    assert (leisure.term, leisure.synonyms) == ("vapaa-ajan asunto", ["loma-asunto"])
    proposal = link_terms.propose(link_terms.codes_to_link(kb), concepts.values())
    assert proposal[LEISURE]["kasitteet"] == [
        {
            "kasite": "https://iri.suomi.fi/terminology/rakymp/c799",
            "termi": "vapaa-ajan asunto",
            "osuma": "vapaa-ajan asunto",
            "synonyymit": ["loma-asunto"],
        }
    ]
    assert all("lomautus" not in str(v) for v in proposal.values())


def test_checked_proposal_is_not_overwritten(tmp_path):
    target = tmp_path / "koodit.yaml"
    target.write_text(yaml.safe_dump({"tarkistettu": "2026-12-14"}), encoding="utf-8")
    with pytest.raises(SystemExit, match="--korvaa"):
        link_terms.write_proposal(target, "rakymp", {"nimi": "x"}, {}, replace=False)


def test_yso_from_finto_responses(kb):
    """Finto is not called in tests: the answers are canned in Skosmos' JSON shape."""
    uri = "http://www.yso.fi/onto/yso/p21784"
    answers = {
        "search": {
            "results": [
                {"uri": uri, "prefLabel": "vapaa-ajan asunnot", "lang": "fi"},
                {"uri": "http://www.yso.fi/onto/yso/p1", "prefLabel": "vapaa-ajan vietto", "lang": "fi"},
            ]
        },
        "data": {
            "graph": [
                {
                    "uri": uri,
                    "prefLabel": [
                        {"lang": "fi", "value": "vapaa-ajan asunnot"},
                        {"lang": "sv", "value": "fritidsbostäder"},
                    ],
                    "altLabel": [
                        {"lang": "fi", "value": "loma-asunnot"},
                        {"lang": "fi", "value": "kesäasunnot"},
                    ],
                    "hiddenLabel": {"lang": "fi", "value": "loma-asunto"},
                    "narrower": [{"uri": "http://www.yso.fi/onto/yso/p2"}],
                },
                {"uri": "http://www.yso.fi/onto/yso/p2", "prefLabel": {"lang": "fi", "value": "kesämökit"}},
            ]
        },
    }
    calls = []

    def fetch(url):
        calls.append(url)
        return answers["search" if "/search?" in url else "data"]

    codes = {LEISURE: kb.code("RY_Kaavamaarayslaji", LEISURE)}
    concepts = link_terms.read_yso(codes, fetch)
    assert [(c.term, c.synonyms, c.narrower) for c in concepts] == [
        ("vapaa-ajan asunnot", ["loma-asunnot", "kesäasunnot", "loma-asunto"], ["kesämökit"])
    ]
    assert "query=vapaa-ajan+as" in calls[0]
    proposal = link_terms.propose(codes, concepts, slack=link_terms.SLACK["yso"])
    assert proposal[LEISURE]["kasitteet"][0]["kasite"] == uri
    assert proposal[LEISURE]["kasitteet"][0]["alakasitteet"] == ["kesämökit"]


def test_narrower_term_does_not_link_the_broader_concept(kb):
    """Hautausmaa is not linked to *erityisalueet* through its narrower term *hautausmaat*
    (with siblings such as kaatopaikat); the concept *hautausmaat* itself is linked."""
    broader = link_terms.Concept(
        "http://www.yso.fi/onto/yso/p13700", "erityisalueet", ["erityisalue"], ["hautausmaat", "kaatopaikat"]
    )
    own = link_terms.Concept("http://www.yso.fi/onto/yso/p3", "hautausmaat", ["kalmistot"])
    codes = {v: kb.code("RY_Kaavamaarayslaji", v) for v in ("hautausmaa", "erityisalue")}
    proposal = link_terms.propose(codes, [broader, own], slack=link_terms.SLACK["yso"])
    assert [c["termi"] for c in proposal["hautausmaa"]["kasitteet"]] == ["hautausmaat"]
    assert proposal["erityisalue"]["kasitteet"][0]["alakasitteet"] == ["hautausmaat", "kaatopaikat"]


def test_narrower_terms_become_search_terms(build_result):
    codelists = json.loads(build_result.files["knowledge/codelists/index.json"])["codelists"]
    links = link_file("2026-12-14")
    links["koodit"][LEISURE]["kasitteet"][0]["alakasitteet"] = ["kesämökit"]
    built = bk.build_search_terms({}, {"yso": links}, codelists)
    assert "kesämökit" in [t["sana"] for t in built["koodit"][LEISURE]]
