"""The source data of a plan (ADR-0032, part B): HTML markup (V-4), the name and the background
description of the plan objects, and the national planning theme from the name of a theme."""

import copy
import json

import pytest

from kaavamaaraysavustaja.core import html_text, ingest, plan, themes, workflow
from kaavamaaraysavustaja.core.model import ConversionProject, ThemeSource
from kaavamaaraysavustaja.exporters import ryhti_plan

URI = themes.PLANNING_THEME_URI + "/code/"

# -- HTML ---------------------------------------------------------------------------------------

EXAMPLE = (
    "<p><b>Keskustan kehittäminen.</b></p>\n<p>Aluetta kehitetään tiiviinä&nbsp;ja <i>monipuolisena</i> "
    "keskustana.</p><ul><li>Etäisyys rantaan &lt; 50 m.</li><li>Kerrosala 100 m<sup>2</sup>.</li></ul>"
)


def test_the_markup_is_removed_and_paragraphs_stay():
    unit = ingest.single_unit("<b>KESKUSTA</b>", EXAMPLE)
    assert unit.heading == "KESKUSTA" and unit.heading_raw == "<b>KESKUSTA</b>"
    assert unit.normalized_text.split("\n\n") == [
        "Keskustan kehittäminen.",
        "Aluetta kehitetään tiiviinä ja monipuolisena keskustana.",
        "Etäisyys rantaan < 50 m.",
        "Kerrosala 100 m².",
    ]
    assert unit.raw_text == EXAMPLE  # the original stays in the project
    assert [(c.kind, c.part) for c in unit.normalization_diff] == [("html", "otsikko"), ("html", "teksti")]
    assert ingest.normalization_preserves_content(
        unit.raw_text, unit.normalized_text, unit.normalization_diff
    )


@pytest.mark.parametrize(
    "text",
    [
        "Etäisyys on < 50 m ja > 10 m.",
        "Kun a <b ja c> d, noudatetaan ohjetta.",
        "Merkintä <kohde> säilyy.",
        "R&D ja T&K; tontti 5 & 6",
        "Ensimmäinen kappale.\n\nToinen kappale.",
    ],
)
def test_a_text_without_html_stays(text):
    assert html_text.strip(text) == (text, [])
    assert ingest.single_unit("X", text).normalized_text == text


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ("Yksi.<br><br/>Kaksi.", "Yksi.\n\nKaksi."),
        ("melu-<br>ja tärinähaitat", "melu- ja tärinähaitat"),
        ("melu-\n<b>ja</b> tärinähaitat", "melu- ja tärinähaitat"),
        ('<p style="margin:0">Yksi.</p>\n   <p>&nbsp;</p>\n<P>Kaksi.</P>', "Yksi.\n\nKaksi."),
        ("<style>p { color: red }</style><p>Teksti.</p><!-- huomio -->", "Teksti."),
        ('<a href="https://esimerkki.invalid">Liite 1</a>', "Liite 1"),
        ("Sallittu 100 m&sup2;.", "Sallittu 100 m²."),
    ],
)
def test_html_forms(text, wanted):
    unit = ingest.single_unit("X", text)
    assert unit.normalized_text == wanted
    assert ingest.normalization_preserves_content(
        unit.raw_text, unit.normalized_text, unit.normalization_diff
    )


def test_a_changed_word_is_still_found():
    unit = ingest.single_unit("X", "<p>Rakennuksia saa rakentaa.</p>")
    assert not ingest.normalization_preserves_content(
        unit.raw_text, "Rakennuksia ei saa rakentaa.", unit.normalization_diff
    )


def test_a_compilation_with_html():
    result = ingest.parse("<p>KESKUSTATOIMINTOJEN ALUE</p><p>Alue varataan <b>keskustalle</b>.</p>")
    (unit,) = result.units
    assert unit.heading == "KESKUSTATOIMINTOJEN ALUE"
    assert unit.normalized_text == "Alue varataan keskustalle."
    assert unit.normalization_diff[0].kind == "html"


def test_the_source_text_is_shown_formatted_and_safe():
    shown = html_text.display(
        '<p onclick="x()">Yksi <b>lihava</p><script>paha()</script><img src="http://x.invalid/a.png">'
        '<a href="http://x.invalid">linkki</a> &lt;b&gt; 5 < 6'
    )
    assert "<b>lihava</p>" in shown and shown.endswith("</b>")
    assert "&lt;b&gt; 5 &lt; 6" in shown and "linkki" in shown
    for word in ("onclick", "paha", "img", "href", "invalid"):
        assert word not in shown


# -- the plan -------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def source(root):
    settings = plan.load_settings(root / "tests/data/kaava_asetukset.yaml")
    return settings, plan.read_sources(settings)


@pytest.fixture(scope="module")
def project(kb, source):
    """The test plan with HTML in a text, and names and background descriptions on objects."""
    settings, data = copy.deepcopy(source)
    same = [f for f in data.features if "VESIALUE" in (f.title or "")]
    for n, f in enumerate(same):
        f.text = "<p><b>Vesialue.</b></p><p>Alueen luonne säilytetään.</p>"
        f.name = f"Järvi {n + 1}"
        f.background = f"<p>Tausta <b>{'yksi' if n == 0 else 'kaksi'}</b>.</p>"
    return plan.build(kb, settings, data).project


def water(project):
    return next(u for u in project.units if u.heading == "VESIALUE")


def test_no_markup_in_the_ryhti_json(kb, project):
    text = json.dumps(ryhti_plan.plan_json(kb, project), ensure_ascii=False)
    assert "Alueen luonne säilytetään." in text
    for mark in ("<p>", "<b>", "</", "&nbsp;"):
        assert mark not in text


def test_the_name_is_exported_and_the_background_is_not(kb, project):
    text = json.dumps(ryhti_plan.plan_json(kb, project), ensure_ascii=False)
    assert "Järvi 1" in text and "Tausta" not in text


def test_the_background_is_shown_with_the_group(kb, project):
    unit = water(project)
    found = plan.backgrounds(project, unit.id)
    assert found and all(b.objects for b in found)
    shown = workflow.detail_html(kb, unit, backgrounds=found)
    assert "Ei oikeudellisesti sitova, ei viedä Ryhtiin" in shown
    assert "Tausta <b>yksi</b>." in shown
    assert "<b>Vesialue.</b>" in shown  # the source text formatted
    others = [plan.Background("Yksi.", ("A",)), plan.Background("Kaksi.", tuple("BCDEFGH"))]
    listed = workflow.background_html(others)
    assert "<b>A</b>" in listed and "B, C, D, E, F ja 2 muuta" in listed
    assert "Kuvaus" not in workflow.detail_html(kb, unit)


def test_the_background_is_saved_with_the_project(project):
    again = ConversionProject.from_json(project.to_json())
    unit = water(again)
    assert plan.backgrounds(again, unit.id) == plan.backgrounds(project, unit.id) != []


def test_a_field_of_empty_html_has_no_general_regulations(kb):
    boundary = plan.Boundary("K", "1", None, "3067", general_title="<p></p>", general_text="<p>&nbsp;</p>")
    source = plan.BoundarySource("x.gpkg", general_text_field="yleismaarays")
    assert plan.general_unit(boundary, source, 1)[0] is None


# -- the fields -------------------------------------------------------------------------------------

COLUMNS = ["id", "paikan_nimi_julkinen", "kuvaus_teksti", "maarays_otsikko", "maarays_teksti"]


def info(name="kaava_aluevaraukset", fields=COLUMNS, geometry_kind="alue"):
    return plan.LayerInfo(name, name, f"C:/x/{name}.gpkg", name, geometry_kind, tuple(fields), 3)


def test_the_name_and_the_background_are_recognized():
    layer = plan.new_layer_source(info(), "aluevaraukset")
    assert (layer.name_field, layer.background_field) == ("paikan_nimi_julkinen", "kuvaus_teksti")
    assert layer.text_field == "maarays_teksti" and layer.description_field is None
    other = plan.new_layer_source(info(fields=["nimi", "kuvaus", "otsikko"]), "aluevaraukset")
    assert (other.name_field, other.background_field) == (None, None)  # only the whole names


def test_a_field_left_out_on_purpose_is_not_guessed_again():
    def prepared(**fields):
        layer = plan.LayerSource("x.gpkg", title_field="maarays_otsikko", **fields)
        plan.prepare_layer(layer, "kaava_aluevaraukset", "alue", COLUMNS, [])
        return layer.name_field, layer.background_field

    assert prepared() == ("paikan_nimi_julkinen", "kuvaus_teksti")
    assert prepared(name_field="", background_field="") == ("", "")


def test_the_choices_are_kept_in_the_settings_file(tmp_path):
    layer = plan.new_layer_source(info(), "aluevaraukset")
    layer.name_field = ""
    source = plan.PlanSource(themes=[ThemeSource("Vesi", layers=[layer])])
    path = tmp_path / "asetukset.yaml"
    plan.write_settings(path, plan.settings_to_yaml(plan.PlanSettings(source), [], {}, path))
    (theme,) = plan.settings_from_yaml(path).source.themes
    assert theme.layers[0].name_field == ""
    assert theme.layers[0].background_field == "kuvaus_teksti"


def test_a_common_name_field_can_be_turned_off(kb):
    theme = plan.make_theme(kb, [], "Kartta", [(info(), "aluevaraukset")])
    assert plan.common_fields([theme])["name_field"] == "paikan_nimi_julkinen"
    plan.set_common_field([theme], {}, "name_field", None)
    assert theme.layers[0].name_field == ""


# -- the national planning theme from the name --------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "codes"),
    [
        ("Yhdyskuntarakenne", ["01"]),
        ("Liikenne", ["12"]),
        ("Virkistys ja luonto", ["17", "18"]),
        ("Viherverkko", []),
        ("Muu käyttö ja ohjaus", []),
        ("", []),
    ],
)
def test_national_themes_by_name(kb, name, codes):
    assert themes.guess_national(kb, name) == [URI + c for c in codes]


def test_the_inferred_theme_never_replaces_the_users_choice(kb):
    def codes(theme):
        return [c.value for c in theme.national_themes]

    theme = plan.make_theme(kb, [], "Liikenne", [(info(), "aluevaraukset")])
    theme_list = [theme]
    assert codes(theme) == ["12"] and theme.national_from == "nimi"
    (row,) = plan.theme_rows(kb, theme_list, "")
    assert row.national == "1 teema, päätelty nimestä"

    plan.rename_theme(theme_list, "Liikenne", "Asuminen", "", kb)  # inferred: follows the name
    assert codes(theme) == ["03"]
    plan.set_national_themes(kb, theme_list, "Asuminen", [])  # emptied by the user
    plan.rename_theme(theme_list, "Asuminen", "Vesi", "", kb)
    assert codes(theme) == []
    again = plan.make_theme(kb, theme_list, "Liikenne", [(info(), "aluevaraukset")], editing="Vesi")
    assert codes(again) == [] and again.national_from == "kayttaja"
