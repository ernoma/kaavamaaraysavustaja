"""Search of regulation types (T-28 H1): core/search.py, the search terms of the knowledge base
(rules/hakusanat.yaml from tools/build_knowledge.py) and the link proposals (tools/link_terms.py)."""

import copy
import json
from dataclasses import replace

import pytest
import yaml

from kaavamaaraysavustaja.core import editor, search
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
    assert hits[0].value == "keskustatoimintojenAlue"  # an accepted search word (T-67)
    assert "moottoriTaiMoottoriliikenneTie" in values(hits[1:])
    assert all(h.score <= search.LOOSE for h in hits[1:])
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


# -- result rows of the question card and Muokkaa (ADR-0033) -------------------------------------


def codes_of(rows):
    return [r.value for r in rows if r.value]


def headers_of(rows):
    return [r.title for r in rows if r.header]


def test_result_rows_without_query_suggest_then_closed_groups(kb_terms):
    choices = editor.code_choices(kb_terms, YK)
    rows = search.result_rows(kb_terms, YK, "", choices, heading="LOMA-ASUNTOALUE")
    assert rows[0].header and rows[0].title == "Ehdotukset otsikon perusteella (LOMA-ASUNTOALUE)"
    assert rows[1].value == LEISURE and rows[1].title == "Vapaa-ajan asumisen alue   RA"
    assert rows[1].reason.startswith("synonyymi: loma-asunto (")
    assert rows[1].text.splitlines()[1].strip() == f"{rows[1].path} · {rows[1].reason}"
    groups = [r for r in rows if r.toggle]
    assert groups[0].toggle == "ryhma:Aluevaraukset" and not any(g.open for g in groups)
    assert len(codes_of(rows)) <= 5  # only the suggestions
    # a saved choice is seen at once although the groups are closed
    rows = search.result_rows(kb_terms, YK, "", choices, chosen="puisto")
    assert rows[0].title == "Valittu" and rows[1].value == "puisto"


@pytest.mark.parametrize("kind", ["code_choices", "regulation_choices"])
@pytest.mark.parametrize("group_type", ["aluevaraus", "osa-alue", "viiva", "piste", ""])
def test_every_code_can_be_browsed_for_every_feature_type(kb, kind, group_type):
    """No code disappears because of the geometry (ADR-0033, K-1)."""
    choices = getattr(editor, kind)(kb, YK)
    toggled: set[str] = set()
    for _ in range(4):  # open what the earlier round brought
        rows = search.result_rows(kb, YK, "", choices, group_type=group_type, toggled=toggled)
        toggled |= {r.toggle for r in rows if r.toggle and not r.open}
    assert sorted(codes_of(rows)) == sorted(c.value for c in choices)  # each once


def test_result_rows_with_query_and_no_hits(kb_terms):
    choices = editor.code_choices(kb_terms, YK)
    rows = search.result_rows(kb_terms, YK, "loma", choices)
    assert rows[0].title.startswith("Hakutulokset (")
    assert rows[1].value == LEISURE and rows[1].reason.startswith("synonyymi: ")
    rows = search.result_rows(kb_terms, YK, "xyzzy", choices)
    assert len(rows) == 1 and rows[0].header and rows[0].title.startswith("Ei osumia.")


def test_narrower_codes_open_under_the_hit(kb):
    """Palaute 13.12.2026 and K-3: keskuspuisto shows virkistysalue and one row that opens the
    codes under it (code list hierarchy)."""
    choices = editor.code_choices(kb, YK)
    rows = search.result_rows(kb, YK, "keskuspuisto", choices)
    assert codes_of(rows) == ["virkistysalue"]
    more = rows[2]
    assert more.toggle and not more.open and more.text.strip() == f"▸ {more.title}"
    rows = search.result_rows(kb, YK, "keskuspuisto", choices, toggled=[more.toggle])
    narrower = {r.value: r for r in rows[3:]}
    assert rows[2].open and more.title == f"Tarkempia koodeja ({len(narrower)})"
    assert {"lahivirkistysalue", "puisto", "uimaranta"} <= set(narrower)
    assert narrower["puisto"].depth == 1 and narrower["ulkoiluTaiVirkistysReitti"].depth == 2
    # a narrower code that is a hit itself has a row of its own, not one under the broader code
    rows = search.result_rows(kb, YK, "virkistys", choices)
    opened = search.result_rows(kb, YK, "virkistys", choices, toggled=[r.toggle for r in rows if r.toggle])
    assert codes_of(opened).count("lahivirkistysalue") == 1


def test_loose_hits_bring_no_narrower_codes(kb):
    rows = search.result_rows(kb, YK, "ekologinen yhteys", editor.code_choices(kb, YK))
    assert codes_of(rows) == ["viheryhteys"] and not any(r.toggle for r in rows)
    rows = search.result_rows(kb, YK, "A", editor.code_choices(kb, YK))
    assert len(codes_of(rows)) > 5 and not any(r.toggle for r in rows)  # A, AK, AP: each a hit itself


def test_codes_of_another_geometry_come_last_and_closed(kb):
    choices = editor.code_choices(kb, YK)
    rows = search.result_rows(kb, YK, "asema", choices, group_type="piste")
    own, others = headers_of(rows)[0], [r for r in rows if r.toggle.startswith("muut:")]
    assert own.startswith("Hakutulokset, sopii pisteelle (")
    assert rows[1].value == "raideliikenteenAsemaTaiSeisake"
    assert len(others) == 1 and not others[0].open and rows[-1] is others[0]
    opened = search.result_rows(kb, YK, "asema", choices, group_type="piste", toggled=[others[0].toggle])
    everything = search.result_rows(kb, YK, "asema", choices)
    assert set(codes_of(opened)) == set(codes_of(everything))
    assert not any(r.toggle.startswith("muut:") for r in everything)  # the type is not known


def test_exact_hit_of_another_geometry_is_seen(kb):
    """A sewage plant drawn as a point: the code list describes the code for an area."""
    choices = editor.code_choices(kb, YK)
    for query in ("jätevedenpuhdistamo", "ET", "Yhdyskuntateknisen huollon alue"):
        rows = search.result_rows(kb, YK, query, choices, group_type="piste")
        row = next(r for r in rows if r.value == "yhdyskuntateknisenHuollonAlue")
        assert row.reason.endswith("koodiston mukaan alue")
    rows = search.result_rows(kb, YK, "", choices, heading="UUSI JÄTEVEDENPUHDISTAMO", group_type="piste")
    assert rows[1].value == "yhdyskuntateknisenHuollonAlue"


def test_quantities_can_be_searched_on_muokkaa(kb):
    choices = editor.regulation_choices(kb, YK)
    headers = headers_of(search.result_rows(kb, YK, "", choices))
    assert headers[1].startswith("Aluevaraukset (") and any(
        h.startswith("Rakentamisen määrä (") for h in headers
    )
    quantity = next(c for c in choices if c.kind == "suure")
    assert quantity.value in codes_of(search.result_rows(kb, YK, quantity.name, choices))


# -- the description under the list ------------------------------------------------------------


def test_code_details(kb):
    choices = editor.code_choices(kb, YK)
    details = search.code_details(kb, YK, "virkistysalue", choices, "piste")
    assert (details.title, details.letter_code, details.geometry) == (
        "Virkistysalue",
        "V",
        "alue, myös piste",
    )
    assert details.note == "" and details.use.startswith("Voi olla alueen pääkäyttötarkoitus.")
    assert ("puisto", "Puisto") in details.narrower
    assert details.description == " ".join(
        kb.code("RY_Kaavamaarayslaji", "virkistysalue").description["fi"].split()
    )
    puisto = search.code_details(kb, YK, "puisto", choices)
    assert [(x.value, x.name, x.selectable) for x in puisto.path][-1] == (
        "virkistysalue",
        "Virkistysalue",
        True,
    )
    assert search.code_details(kb, YK, "eiOle", choices) is None


def test_details_tell_another_geometry_without_forbidding(kb):
    choices = editor.code_choices(kb, YK)
    details = search.code_details(kb, YK, "yhdyskuntateknisenHuollonAlue", choices, "piste")
    assert details.note == (
        "Koodiston kuvauksen mukaan koodi liittyy lähtökohtaisesti alueeseen, ei pisteeseen. "
        "Voit silti valita sen."
    )
    text = search.details_html(details)
    assert details.note in text and 'href="haara:erityisalue"' in text and "<b>Yhdyskuntateknisen" in text
    assert "Valitse kaavamääräyslaji" in search.details_html(None)
    zone = search.code_details(kb, YK, "kehittamisvyohyke", choices, "osa-alue")
    assert zone.use == "Ei voi olla alueen pääkäyttötarkoitus."


# -- the hierarchy of the code list (ADR-0037 part D) --------------------------------------------


def test_a_hit_tells_its_place_in_the_code_list(kb):
    choices = editor.code_choices(kb, YK)
    rows = search.result_rows(kb, YK, "puisto", choices)
    puisto = next(r for r in rows if r.value == "puisto")
    assert puisto.path.endswith("Virkistysalue") and puisto.reason == "nimi"
    assert puisto.text.splitlines()[1].strip() == f"{puisto.path} · nimi"
    top = next(c.value for c in choices if not kb.code("RY_Kaavamaarayslaji", c.value).parent)
    rows = search.result_rows(kb, YK, "", choices, chosen=top)
    assert rows[1].value == top and rows[1].path == "" and "\n" not in rows[1].text


@pytest.mark.parametrize("kind", ["code_choices", "regulation_choices"])
def test_every_level_opens_its_branch(kb, kind):
    """Each level of each code's path lists that code; levels that cannot be chosen have no value."""
    choices = getattr(editor, kind)(kb, YK)
    values = {c.value for c in choices}
    hidden = 0
    for choice in choices:
        for level in search.hierarchy(kb, choice.value, choices):
            rows = search.result_rows(kb, YK, "", choices, branch=level.value)
            assert rows[0].toggle == search.BACK and rows[0].text.startswith("← ")
            found = codes_of(rows)
            assert choice.value in found and len(found) == len(set(found)) and set(found) <= values
            assert level.selectable == (level.value in values)
            if not level.selectable:
                hidden += 1
                assert rows[2].value is None and search.NOT_SELECTABLE in rows[2].title
    assert hidden


def test_branch_is_indented_and_returns_to_the_search(kb):
    choices = editor.code_choices(kb, YK)
    rows = search.result_rows(kb, YK, "puisto", choices, branch="virkistysalue")
    assert rows[0].title == "Takaisin hakutuloksiin"
    assert rows[1].title == f"Koodiston haara: Virkistysalue ({len(codes_of(rows))})"
    assert rows[2].value == "virkistysalue" and rows[2].depth == 0
    assert next(r for r in rows if r.value == "puisto").depth == 1
    assert next(r for r in rows if r.value == "ulkoiluTaiVirkistysReitti").depth == 2


# -- the geometry in the code list's descriptions ------------------------------------------------


@pytest.mark.parametrize(
    ("text", "level", "expected"),
    [
        (
            "Koodi liittyy lähtökohtaisesti kaavakohteeseen, joka on geometrialtaan alue. Yleis- ja "
            "maakuntakaavoissa koodi voi liittyä myös kaavakohteisiin, joiden geometria on piste.",
            "yleiskaava",
            {"main": ["alue"], "also": ["piste"]},
        ),
        (
            "Koodi liittyy lähtökohtaisesti yleiskaavoissa kaavakohteeseen, joka on geometrialtaan viiva. "
            "Asemakaavoissa koodi liittyy kaavakohteeseen, joka on geometrialtaan alue.",
            "yleiskaava",
            {"main": ["viiva"], "also": []},
        ),
        (
            "Mikäli määräys liittyy kaavakohteeseen, joka on geometrialtaan piste, se on sijainti.",
            "yleiskaava",
            None,
        ),
        ("Ilmaisee, että kaavakohde kuvaa alueen.", "yleiskaava", None),
    ],
)
def test_described_geometry(text, level, expected):
    assert bk.described_geometry(text).get(level) == expected


def test_codes_without_a_geometry_in_the_description(kb):
    """A new code list version may word the sentences in another way: this list then grows. Check
    ``described_geometry`` before changing it."""
    open_ = {
        c.value
        for c in editor.regulation_choices(kb, YK)
        if YK not in kb.code("RY_Kaavamaarayslaji", c.value).geometry
    }
    assert open_ == {
        "JohtoPutkiTaiLinja",
        "arvokasGeologinenMuodostuma",
        "aurinkovoimalaAlue",
        "maaAinestenOttoalue",
        "tuulivoimalaAlue",
    }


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


# -- the 42 search words accepted by the user (ADR-0033, K-4, T-67) ------------------------------

ACCEPTED_WORDS = {
    "vaihtoterminaali": "henkiloliikenteenTerminaalialue",
    "matkakeskus": "henkiloliikenteenTerminaalialue",
    "vaihtopysäkki": "pysakki",
    "ratapiha": "raideliikenteenAlue",
    "lähijuna": "raideliikenteenAsemaTaiSeisake kaupunkirata",
    "aluekeskus": "keskustatoimintojenAlakeskus",
    "paikalliskeskus": "keskustatoimintojenAlakeskus",
    "lähikeskus": "keskustatoimintojenAlakeskus",
    "kävelykeskusta": "keskustatoimintojenAlue jalankulkualue",
    "pyöräliikenne": "pyorailyalue",
    "pyöräreitti": "pyorailyalue",
    "baana": "pyorailyalue",
    "kevyen liikenteen reitti": "jalankulkualue pyorailyalue",
    "latu": "ulkoiluTaiVirkistysReitti",
    "kiertoliittymä": "liittyma",
    "kehätie": "valtatie kantatie seututie",
    "satamaraide": "raideliikenteenAlue",
    "lentoasema": "lentoliikenteenAlue",
    "liityntäpysäköinti": "pysakoinninAlue",
    "meluntorjunta": "melueste",
    "meluvalli": "melueste",
    "voimalinja": "sahkolinja",
    "muuntoasema": "energiahuollonAlue",
    "lämpölaitos": "energiahuollonAlue",
    "kaukolämpö": "energiahuollonAlue JohtoPutkiTaiLinja",
    "maalämpö": "energiahuollonAlue",
    "geoterminen": "energiahuollonAlue",
    "vesitorni": "yhdyskuntateknisenHuollonAlue",
    "räjähdysvaara": "vaaraAlue konsultointivyohyke",
    "golf": "urheiluJaVirkistyspalvelujenAlue",
    "venelaituri": "venevalkama",
    "hotelli": "matkailupalvelujenAlue",
    "messukeskus": "palvelujenAlue",
    "kampus": "opetusrakennustenAlue",
    "tori": "keskustatoimintojenAlue",
    "viherkäytävä": "viheryhteys",
    "niitty": "maisemanhoitoalue virkistysalue",
    "perinnemaisema": "maisemallisestiArvokasAlue maisemanhoitoalue",
    "luontotyyppi": "luonnonMonimuotoisuudenKannaltaErityisenTarkeaAlue",
    "biotooppi": "luonnonMonimuotoisuudenKannaltaErityisenTarkeaAlue",
    "liito-orava": "luonnonMonimuotoisuudenKannaltaErityisenTarkeaAlue",
    "laajentumisalue": "yhdyskuntarakenteenLaajenemissuunta",
}


@pytest.mark.parametrize("word", ACCEPTED_WORDS)
def test_accepted_search_words_find_their_codes_first(kb, word):
    codes = ACCEPTED_WORDS[word].split()
    assert set(values(search.search_codes(kb, YK, word))[: len(codes)]) == set(codes)
