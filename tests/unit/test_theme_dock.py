"""The theme table of the dock (ADR-0028 part T2): the logic of step 1 and the theme additions of
steps 2, 4 and 6 without QGIS, on the synthetic multi-theme data (``tests/data/teemat/``) and the
broken data. The QGIS layers come in as ``plan.LayerInfo`` (``linking.layers.layer_info``); here
they are read from the GeoPackages."""

import copy
import json
from pathlib import Path

import pytest

from kaavamaaraysavustaja.core import geometry, gpkg, plan, themes
from kaavamaaraysavustaja.core.model import CodeRef, PlanSource
from kaavamaaraysavustaja.exporters import ryhti_plan

SETTINGS = "tests/data/teemat/teemat_asetukset.yaml"
BROKEN = "tests/data/teemat/rikottu/teemat_rikottu_asetukset.yaml"
V1 = "tests/data/kaava_asetukset.yaml"
THEME_URI = themes.PLANNING_THEME_URI + "/code/"


def layer_infos(folder: Path) -> list[plan.LayerInfo]:
    """The layers of the GeoPackages of a folder as the dock gets them from QGIS."""
    infos = []
    for path in sorted(folder.glob("*.gpkg")):
        for layer in gpkg.layers(path):
            _, rows = gpkg.read_features(path, layer.name)
            infos.append(
                plan.LayerInfo(
                    id=f"{path.name}:{layer.name}",
                    name=layer.name,
                    path=str(path.resolve()),
                    table=layer.name,
                    geometry=plan.layer_geometry(layer.geometry_type),
                    fields=tuple(layer.columns),
                    count=len(rows),
                )
            )
    return infos


@pytest.fixture(scope="module")
def yaml_settings(root):
    return plan.load_settings(root / SETTINGS)


@pytest.fixture(scope="module")
def infos(root):
    return layer_infos(root / "tests/data/teemat")


def by_name(infos, name):
    return next(i for i in infos if i.name == name)


def dock_themes_like_user(kb, yaml_settings, infos) -> list:
    """As the user makes them in the dock: + Uusi teema… for each theme with the layers of the
    settings file (roles recognized from the names) and the national themes chosen."""
    roles = plan.guess_roles(kb, infos)
    theme_list = []
    for theme in yaml_settings.source.themes:
        names = [plan.layer_key(s) for _, s in plan.theme_sources(theme)]
        chosen = [(by_name(infos, n), roles[by_name(infos, n).id]) for n in names]
        made = plan.make_theme(kb, theme_list, theme.name, chosen)
        assert not plan.add_theme(theme_list, made)
        plan.set_national_themes(kb, theme_list, theme.name, [c.uri for c in theme.national_themes])
    return theme_list


@pytest.fixture(scope="module")
def theme_list(kb, yaml_settings, infos):
    return dock_themes_like_user(kb, yaml_settings, infos)


def dock_settings(yaml_settings, theme_list, main=""):
    source = plan.source_of_themes(theme_list, main, PlanSource())
    return plan.PlanSettings(
        source,
        dict(yaml_settings.plan),
        list(yaml_settings.decisions),
        letter_codes=dict(yaml_settings.letter_codes),
    )


@pytest.fixture(scope="module")
def dock_result(kb, yaml_settings, theme_list):
    settings = dock_settings(yaml_settings, theme_list)
    return plan.build(kb, settings, plan.read_sources(settings))


# --------------------------------------------------------------------------------------
# Themes from layers (+ Uusi teema…, Tasot…), roles and fields


def test_roles_recognized_from_names(kb, infos):
    roles = plan.guess_roles(kb, infos)
    assert roles[by_name(infos, "viherverkko_täydentävät_aluekohteet").id] == "taydentavat"
    assert roles[by_name(infos, "liikenne_pistekohteet").id] == "pisteet"
    assert roles[by_name(infos, "kaupunkirakenne_kaavarajaus").id] == "kaavarajaus"
    unknown = plan.LayerInfo("x", "kohteet", "x.gpkg", "kohteet", "alue", ("kaavamaarays_otsikko",))
    assert plan.guess_roles(kb, [unknown]) == {"x": ""}  # valitse
    assert plan.roles_for("alue") == ["kaavarajaus", "aluevaraukset", "taydentavat"]
    assert plan.roles_for("piste") == ["pisteet"]


def test_themes_of_the_dock_equal_the_settings_file(yaml_settings, theme_list):
    """The themes made in the dock are those of the settings file: layers, roles and fields."""
    made = plan.source_of_themes(theme_list, "", PlanSource())
    for mine, theirs in zip(made.themes, yaml_settings.source.themes, strict=True):
        assert mine.name == theirs.name
        assert [c.uri for c in mine.national_themes] == [c.uri for c in theirs.national_themes]
        assert mine.boundary.name_field == "kaavan_nimi" and mine.boundary.number_field == "kunnan_kaava_nro"
        assert mine.boundary.general_text_field == "yleismaaraykset"
        assert [(plan.layer_key(a), a.role, a.title_field, a.text_field) for a in mine.layers] == [
            (plan.layer_key(b), b.role, b.title_field, b.text_field) for b in theirs.layers
        ]


def test_dock_export_equals_the_command_line(kb, yaml_settings, dock_result):
    """Acceptance (T-51): the plan of the dock is the plan of ``kma kaava`` (the same Ryhti-JSON):
    38 objects, three general regulation groups and the national planning themes."""
    cli = plan.build(kb, yaml_settings, plan.read_sources(yaml_settings))
    dock_json = ryhti_plan.plan_json(kb, dock_result.project)
    cli_json = ryhti_plan.plan_json(kb, cli.project)
    assert json.dumps(dock_json, sort_keys=True) == json.dumps(cli_json, sort_keys=True)
    assert len(dock_json["planObjects"]) == 38
    assert len(dock_json["generalRegulationGroups"]) == 3
    assert all(r.get("planThemes") for g in dock_json["planRegulationGroups"] for r in g["planRegulations"])


@pytest.mark.parametrize(
    ("name", "chosen", "message"),
    [
        ("", [("kaupunkirakenne_aluevaraukset", "aluevaraukset")], "nimi"),
        ("Uusi", [], "vähintään yksi taso"),
        ("Uusi", [("kaupunkirakenne_aluevaraukset", "")], "rooli"),
        ("Uusi", [("liikenne_pistekohteet", "aluevaraukset")], "geometria"),
        (
            "Uusi",
            [("kaupunkirakenne_kaavarajaus", "kaavarajaus"), ("liikenne_kaavarajaus", "kaavarajaus")],
            "yksi rajaustaso",
        ),
    ],
)
def test_make_theme_errors(kb, infos, name, chosen, message):
    pairs = [(by_name(infos, n), r) for n, r in chosen]
    with pytest.raises(plan.PlanError, match=message):
        plan.make_theme(kb, [], name, pairs)


def test_a_layer_on_one_theme_only(kb, infos, theme_list):
    themes_now = copy.deepcopy(theme_list)
    with pytest.raises(plan.PlanError, match="jo teemalla Kaupunkirakenne"):
        plan.make_theme(kb, themes_now, "Uusi", [(by_name(infos, "kaupunkirakenne_viivakohteet"), "viivat")])
    with pytest.raises(plan.PlanError, match="on jo olemassa"):
        plan.make_theme(kb, themes_now, "viherverkko", [(by_name(infos, "liikenne_pistekohteet"), "pisteet")])


def test_layer_choices_of_a_theme(kb, infos, theme_list):
    choices = {c.info.name: c for c in plan.layer_choices(kb, infos, theme_list, editing="Viherverkko")}
    assert (
        choices["viherverkko_aluevaraukset"].checked
        and choices["viherverkko_aluevaraukset"].role == "aluevaraukset"
    )
    assert not choices["liikenne_pistekohteet"].checked
    assert choices["liikenne_pistekohteet"].other_theme == "Liikennejärjestelmä"
    assert choices["viherverkko_viivakohteet"].other_theme is None


def test_edit_theme_keeps_fields_and_codes(kb, infos, theme_list):
    themes_now = copy.deepcopy(theme_list)
    themes_now[1].layers[0].name_field = "testiaineiston_lahde"
    chosen = [
        (by_name(infos, "viherverkko_kaavarajaus"), "kaavarajaus"),
        (by_name(infos, "viherverkko_aluevaraukset"), "aluevaraukset"),
    ]
    edited = plan.make_theme(kb, themes_now, "Viherverkko", chosen, editing="Viherverkko")
    assert [layer.role for layer in edited.layers] == ["aluevaraukset"]
    assert edited.layers[0].name_field == "testiaineiston_lahde"  # the user's field is kept
    assert [c.value for c in edited.national_themes] == ["17", "18"]
    plan.replace_theme(themes_now, "Viherverkko", edited)
    assert len(themes_now[1].layers) == 1


def test_unnamed_theme_gets_a_name(kb, root):
    """One-map data is one theme without a name (K-10); adding a theme names it."""
    old = plan.load_settings(root / V1)
    words = themes.role_words(kb)
    theme_list = plan.dock_themes(old.source, words)
    assert len(theme_list) == 1 and theme_list[0].name == ""
    assert [layer.role for layer in theme_list[0].layers] == [
        "aluevaraukset",
        "taydentavat",
        "viivat",
        "pisteet",
    ]
    back = plan.source_of_themes(theme_list, "", old.source)
    assert back.themes == [] and back.boundary == old.source.boundary
    assert [layer.role for layer in back.layers] == ["", "", "", ""]
    assert [layer.feature_type for layer in back.layers] == [
        layer.feature_type for layer in old.source.layers
    ]
    notes = plan.add_theme(theme_list, plan.ThemeSource("Toinen"))
    assert theme_list[0].name == "kaava" and "nimi kaava" in notes[0]


def test_cells_main_theme_rename_and_remove(kb, infos, theme_list):
    themes_now = copy.deepcopy(theme_list)
    plan.set_cell_layer(themes_now, "Liikennejärjestelmä", "pisteet", None)
    assert all(layer.role != "pisteet" for layer in themes_now[2].layers)
    plan.set_cell_layer(themes_now, "Liikennejärjestelmä", "pisteet", by_name(infos, "liikenne_pistekohteet"))
    assert themes_now[2].layers[-1].role == "pisteet"
    with pytest.raises(plan.PlanError, match="jo teemalla"):
        plan.set_cell_layer(
            themes_now, "Viherverkko", "aluevaraukset", by_name(infos, "kaupunkirakenne_aluevaraukset")
        )
    plan.set_cell_layer(themes_now, "Viherverkko", "kaavarajaus", None)
    assert themes_now[1].boundary is None
    assert [i.name for i in plan.cell_candidates(infos, "pisteet")] == ["liikenne_pistekohteet"]
    main = plan.rename_theme(themes_now, "Kaupunkirakenne", "Yhdyskuntarakenne", "Kaupunkirakenne")
    assert main == "Yhdyskuntarakenne"
    with pytest.raises(plan.PlanError, match="jo olemassa"):
        plan.rename_theme(themes_now, "Viherverkko", "yhdyskuntarakenne", main)
    assert plan.remove_theme(themes_now, "Yhdyskuntarakenne", main) == ""
    assert [t.name for t in themes_now] == ["Viherverkko", "Liikennejärjestelmä"]


def test_common_fields_and_layer_exception(theme_list, infos):
    themes_now = copy.deepcopy(theme_list)
    assert plan.common_fields(themes_now) == {
        "title_field": "kaavamaarays_otsikko",
        "text_field": "kaavamaarays_teksti",
        "letter_code_field": None,
        "name_field": None,
        "background_field": None,
    }
    fields_of = {i.key: i.fields for i in infos}
    fields_of["liikenne_viivakohteet"] = ("kaavamaarays_otsikko", "kaavamaarays_teksti")  # no such field
    notes = plan.set_common_field(themes_now, fields_of, "text_field", "testiaineiston_lahde")
    assert len(notes) == 1 and "liikenne_viivakohteet" in notes[0]
    texts = {plan.layer_key(layer): layer.text_field for t in themes_now for layer in t.layers}
    assert texts["liikenne_viivakohteet"] == "kaavamaarays_teksti"
    assert texts["kaupunkirakenne_aluevaraukset"] == "testiaineiston_lahde"
    common = plan.common_fields(themes_now)
    line = next(layer for layer in themes_now[2].layers if plan.layer_key(layer) == "liikenne_viivakohteet")
    assert plan.layer_overrides(line, common) == {"text_field": "kaavamaarays_teksti"}
    assert "testiaineiston_lahde" in plan.field_union(infos)


def test_national_theme_choices_from_the_code_list(kb, theme_list):
    choices = plan.national_theme_choices(kb)
    assert len(choices) == 26 and choices[0][1] == "01 Alue- ja yhdyskuntarakenne"
    themes_now = copy.deepcopy(theme_list)
    plan.set_national_themes(kb, themes_now, "Liikennejärjestelmä", [THEME_URI + "13", THEME_URI + "12"])
    assert [c.value for c in themes_now[2].national_themes] == ["12", "13"]
    assert themes_now[2].national_themes[0].codelist_version
    with pytest.raises(plan.PlanError, match="77"):
        plan.set_national_themes(kb, themes_now, "Liikennejärjestelmä", [THEME_URI + "77"])


# --------------------------------------------------------------------------------------
# The table, the main theme and the steps 2, 4 and 6


def test_theme_rows_before_and_after(kb, infos, theme_list, dock_result):
    counts = {i.key: i.count for i in infos}
    rows = plan.theme_rows(kb, theme_list, "", counts=counts)
    assert [r.label for r in rows] == ["Kaupunkirakenne", "Viherverkko", "Liikennejärjestelmä"]
    first = rows[0]
    assert first.cells["kaavarajaus"].text == "✓ yleism."
    assert first.cells["aluevaraukset"].text == "15" and first.cells["pisteet"].text == "–"
    assert first.national == "2 teemaa" and "01 Alue- ja yhdyskuntarakenne" in first.national_tip
    project = dock_result.project
    rows = plan.theme_rows(kb, theme_list, project.plan_source.main_theme_used, features=project.features)
    assert rows[0].label == "★ Kaupunkirakenne" and rows[0].main
    green = rows[1].cells["aluevaraukset"]
    assert green.copies == 3 and green.text == "3 kopiota"
    assert "kopioita muiden teemojen" in green.tooltip
    assert plan.theme_table_hint([]).startswith("Aloita painamalla + Uusi teema")


def test_main_theme_texts(theme_list, dock_result):
    assert plan.main_theme_text(theme_list, "", "").endswith("tai voit valita sen.")
    assert "Päätelty aineistosta: Kaupunkirakenne" in plan.main_theme_text(theme_list, "", "Kaupunkirakenne")
    assert plan.main_theme_text(theme_list[:1], "", "") == ""
    project = dock_result.project
    assert plan.main_theme_change_text(project, "Kaupunkirakenne") == ""
    assert "Kaupunkirakenne → Viherverkko" in plan.main_theme_change_text(project, "Viherverkko")


def test_chosen_main_theme_goes_to_the_build(kb, yaml_settings, theme_list):
    settings = dock_settings(yaml_settings, theme_list, main="Viherverkko")
    assert settings.source.main_theme == "Viherverkko"
    result = plan.build(kb, settings, plan.read_sources(settings))
    assert result.project.plan_source.main_theme_used == "Viherverkko"
    assert any(
        "se viedään omana aluevarauksenaan" in note for note in result.data_notes
    )  # Viherverkko lacks most reservations


def test_gather_combines_copies(kb, yaml_settings, theme_list):
    settings = dock_settings(yaml_settings, theme_list)
    found = plan.gather(kb, settings, plan.read_sources(settings))
    assert len(found.grouping.features) == 38 and found.main == "Kaupunkirakenne"
    assert plan.copies_text(found.grouping.features) == (
        "Kopiot: 5 aluevarausta ja 2 muuta kohdetta on useammalla teemalla, ja ne yhdistettiin. "
        "Kaavakohteita 38 (lähdekohteita 45)."
    )
    assert plan.copies_text([]) == ""


def test_step2_themes_and_general_rows(kb, yaml_settings, theme_list, dock_result):
    project = dock_result.project
    rows = plan.group_rows(project.units, project.features)
    park = next(r for r in rows if r.title == "KESKUSPUISTOVERKOSTO")
    assert park.themes == ("Kaupunkirakenne", "Viherverkko")
    general = plan.theme_general_rows(project.units, theme_list, None, project.plan_source.general_themes)
    assert [r.themes for r in general] == [("Kaupunkirakenne",), ("Viherverkko",), ("Liikennejärjestelmä",)]
    assert all(r.count_text == plan.WHOLE_PLAN for r in general)
    data = plan.read_sources(dock_settings(yaml_settings, theme_list))
    before = plan.theme_general_rows([], theme_list, data)
    assert [r.title for r in before] == [
        "Yleismääräykset: Kaupunkirakenne",
        "Yleismääräykset: Viherverkko",
        "Yleismääräykset: Liikennejärjestelmä",
    ]
    text = plan.theme_general_text(project.units, theme_list, data, project.plan_source.general_themes)
    assert text.startswith(
        "3 yleismääräysryhmää teemoittain (Kaupunkirakenne, Viherverkko, Liikennejärjestelmä)"
    )


def test_step4_and_step6_texts(kb, yaml_settings, theme_list, dock_result):
    project = dock_result.project
    text = plan.plan_themes_text(project.plan_source, project)
    assert text.startswith("Pääteema Kaupunkirakenne (päätelty aineistosta)")
    assert "Yleismääräysryhmät teemoittain: Kaupunkirakenne 1, Viherverkko 1, Liikennejärjestelmä 1." in text
    assert plan.national_missing_text(project.plan_source) == ""
    themes_now = copy.deepcopy(theme_list)
    themes_now[2].national_themes = []
    missing = plan.national_missing_text(plan.source_of_themes(themes_now, "", PlanSource()))
    assert missing.startswith("Teemalla Liikennejärjestelmä ei ole kansallista kaavoitusteemaa")
    assert plan.national_missing_text(PlanSource()) == ""


def test_data_notes_select_features_and_copies(kb, root):
    settings = plan.load_settings(root / BROKEN)
    result = plan.build(kb, settings, plan.read_sources(settings))
    rows = plan.data_note_rows(result.data_notes, result.project.features, settings.source.themes)
    copy_note = next(r for r in rows if "on eri otsikko tai teksti" in r.text)
    assert sum(len(fids) for fids in copy_note.selection.values()) >= 2  # the object and its copy
    boundary_note = next(r for r in rows if "rajaus eroaa" in r.text)
    assert boundary_note.boundaries and set(boundary_note.boundaries) <= {
        t.name for t in settings.source.themes
    }
    assert plan.data_notes_of(result.project) == result.data_notes


def test_boundary_comparison_replaces_the_vertex_note(kb, root):
    settings = plan.load_settings(root / BROKEN)
    result = plan.build(kb, settings, plan.read_sources(settings))
    note = next(n for n in result.data_notes if "rajaus eroaa" in n)
    theme = note.split()[1]
    main = result.project.plan_source.main_theme_used
    difference = plan.BoundaryDifference(theme, f"{theme.lower()}_kaavarajaus", 2.5, None)
    found = plan.apply_boundary_differences(result.project, result.data_notes, [difference], [theme], main)
    assert note not in found and any("ero 2,50 m²" in n for n in found)
    assert plan.data_notes_of(result.project) == found
    # QGIS finds no difference wider than the tolerance: the note goes away.
    assert not any(
        "rajaus eroaa" in n for n in plan.with_boundary_differences(result.data_notes, [], [theme], main)
    )
    issues = geometry.boundary_issues([difference], main)
    assert (
        issues[0].severity == "huomio" and issues[0].layer == difference.layer and issues[0].rule_id == "K-6"
    )


# --------------------------------------------------------------------------------------
# Saving, opening and Tuo asetukset… with themes


def test_saved_project_reopens_with_themes(kb, theme_list, dock_result, tmp_path):
    path = tmp_path / "teemat.kma.json"
    dock_result.project.save(path)
    from kaavamaaraysavustaja.core.model import ConversionProject

    settings = plan.settings_from_project(ConversionProject.load(path))
    again = plan.dock_themes(settings.source)
    assert [t.name for t in again] == [t.name for t in theme_list]
    assert [[layer.role for layer in t.layers] for t in again] == [
        [layer.role for layer in t.layers] for t in theme_list
    ]


def test_import_v2_national_themes_and_new_theme(kb, yaml_settings, theme_list):
    """*Tuo asetukset…* of a v2 file: the national themes of another project for a theme without
    them, a conflict keeps the user's codes, and a theme not in the view is added."""
    themes_now = copy.deepcopy(theme_list[:2])
    themes_now[0].national_themes = []
    themes_now[1].national_themes = [CodeRef(THEME_URI + "19", "")]
    current = plan.PlanSettings(plan.source_of_themes(themes_now, "", PlanSource()), {})
    summary = plan.import_summary(current, yaml_settings)
    assert next(p for p in summary.parts if p.key == "tasot").text == "3 teemaa: 10 tasoa ja 3 rajausta"
    new, notice = plan.merge_settings(current, yaml_settings, {"tasot"})
    names = [t.name for t in new.source.themes]
    assert names == ["Kaupunkirakenne", "Viherverkko", "Liikennejärjestelmä"]
    assert [c.value for c in new.source.themes[0].national_themes] == ["01", "02"]
    assert [c.value for c in new.source.themes[1].national_themes] == ["19"]
    assert notice.conflicts and "Viherverkko" in notice.conflicts[0]
    assert notice.text == "4 tasoa, 1 uusi teema, kansalliset kaavoitusteemat 2 teemalle"
    assert [plan.layer_key(layer) for layer in new.source.themes[0].layers] == [
        plan.layer_key(layer) for layer in themes_now[0].layers
    ]  # the user's layers are kept


# --------------------------------------------------------------------------------------
# Database layers (PostGIS): T-56 on real data, 0.15.2


def pg_info(table, geometry, fields, *, schema="yleiskaava", count=3):
    """A PostGIS layer as ``linking.layers.layer_info`` gives it: the source without credentials."""
    parts = {"host": "db.example", "port": "5432", "dbname": "kaava", "schema": schema, "table": table}
    parts["geometrycolumn"] = "geom"
    return plan.LayerInfo(
        id=f"pg:{schema}.{table}",
        name=table,
        path=plan.database_path("postgres", parts),
        table=plan.database_table(schema, table),
        geometry=geometry,
        fields=tuple(fields),
        count=count,
    )


BOUNDARY_FIELDS = (
    "id",
    "yleiskaavan_nimi",
    "kartta",
    "yleismaarays_otsikko",
    "yleismaaraykset",
    "yleiskaava_alueen_raja",
)
OBJECT_FIELDS = ("id", "kaavamaarays_otsikko", "kaavamaarays_teksti", "kirjaintunnus")


def test_database_source_identity():
    info = pg_info("aluevaraukset", "alue", OBJECT_FIELDS)
    assert info.path == (
        "postgres:host='db.example' port='5432' dbname='kaava' table=\"yleiskaava\".\"aluevaraukset\" (geom)"
    )
    assert info.key == "yleiskaava.aluevaraukset"
    assert plan.is_database_source(info.path)
    assert plan.is_database_source(
        'dbname=\'kaava\' host=db port=5432 table="yk"."a" (geom)'
    )  # 0.15.0–0.15.1
    for path in ("C:/data/a.gpkg", "C:\\data\\a.gpkg", "data/a.gpkg", "/home/x/a.gpkg", ""):
        assert not plan.is_database_source(path), path
    source = plan.new_layer_source(info, "aluevaraukset")
    assert plan.layer_key(source) == "yleiskaava.aluevaraukset"
    source.layer = None  # a source saved without the table name: from the connection
    assert plan.layer_key(source) == "yleiskaava.aluevaraukset"


def test_database_layers_in_the_theme_table(kb):
    """T-56: the cells of PostGIS layers read *puuttuu* and their fields were not offered (the key
    came from the connection string), and a layer could not be chosen for a cell."""
    boundary = pg_info("kaavarajaus", "alue", BOUNDARY_FIELDS, count=1)
    areas = pg_info("aluevaraukset", "alue", OBJECT_FIELDS)
    lines = pg_info("viivakohteet", "viiva", OBJECT_FIELDS, count=5)
    other = pg_info("aluevaraukset", "alue", OBJECT_FIELDS, schema="viherverkko")  # same table name
    theme_list: list = []
    made = plan.make_theme(
        kb, theme_list, "Kaupunkirakenne", [(boundary, "kaavarajaus"), (areas, "aluevaraukset")]
    )
    plan.add_theme(theme_list, made)
    theme = theme_list[0]
    assert (
        theme.boundary.name_field,
        theme.boundary.general_title_field,
        theme.boundary.general_text_field,
    ) == (
        "yleiskaavan_nimi",
        "yleismaarays_otsikko",
        "yleismaaraykset",
    )
    for info in (lines, other):  # other tables of the same database are other layers
        assert plan.theme_of_layer(theme_list, info) is None
    assert plan.theme_of_layer(theme_list, areas) == "Kaupunkirakenne"
    plan.set_cell_layer(theme_list, "Kaupunkirakenne", "viivat", lines)
    counts = {i.key: i.count for i in (boundary, areas, lines, other)}
    row = plan.theme_rows(kb, theme_list, "", counts=counts)[0]
    assert row.cells["aluevaraukset"].text == "3" and row.cells["viivat"].text == "5"
    assert row.cells[themes.BOUNDARY_ROLE].layers == ("yleiskaava.kaavarajaus",)
    fields_of = {i.key: list(i.fields) for i in (boundary, areas, lines)}  # as Kentät… finds them
    assert fields_of[plan.layer_key(theme.boundary)] == list(BOUNDARY_FIELDS)
    choices = plan.layer_choices(kb, [boundary, areas, lines, other], theme_list, "Kaupunkirakenne")
    assert [c.checked for c in choices] == [True, True, True, False]


def test_database_layers_in_the_settings_file(kb, tmp_path):
    """A settings file keeps the database source as such (no path relative to the file)."""
    boundary = pg_info("kaavarajaus", "alue", BOUNDARY_FIELDS, count=1)
    areas = pg_info("aluevaraukset", "alue", OBJECT_FIELDS)
    theme_list: list = []
    plan.add_theme(
        theme_list,
        plan.make_theme(
            kb, theme_list, "Kaupunkirakenne", [(boundary, "kaavarajaus"), (areas, "aluevaraukset")]
        ),
    )
    settings = plan.PlanSettings(plan.source_of_themes(theme_list, "", PlanSource()), {})
    path = tmp_path / "asetukset.yaml"
    path.write_text(plan.settings_to_yaml(settings, [], {}, path), encoding="utf-8")
    again = plan.load_settings(path)
    sources = [s for _, s in plan.theme_sources(again.source.themes[0])]
    assert [(s.path, s.layer) for s in sources] == [(boundary.path, boundary.key), (areas.path, areas.key)]
    with pytest.raises(plan.PlanError, match="vain QGISissa"):
        plan.read_sources(again)  # the command line reads GeoPackages


def test_credentials_of_a_saved_database_source_are_dropped(tmp_path):
    """0.15.0–0.15.1 saved a PostGIS layer's source as QGIS gave it, with the user name and the
    password when the connection had them: never written again, and dropped when read."""
    from kaavamaaraysavustaja.core.model import (
        BoundarySource,
        ConversionProject,
        LayerSource,
        without_credentials,
    )

    old = (
        "dbname='kaava' host=db.example port=5432 user='kaavoittaja' password='sa\\'la' sslmode=disable "
        'key=\'id\' srid=3067 type=MultiPolygon table="yleiskaava"."aluevaraukset" (geom)'
    )
    clean = without_credentials(old)
    assert "kaavoittaja" not in clean and "password" not in clean and "la'" not in clean
    assert clean.startswith("dbname='kaava' host=db.example port=5432 sslmode=disable")
    assert without_credentials("C:/data/user=x.gpkg") == "C:/data/user=x.gpkg"  # a file path as such
    assert "password" not in LayerSource(old).path and "password" not in BoundarySource(old).path
    project = ConversionProject()
    project.plan_source = PlanSource(BoundarySource(old), [LayerSource(old, role="aluevaraukset")])
    path = tmp_path / "vanha.kma.json"
    raw = project.to_dict()
    raw["plan_source"]["boundary"]["path"] = old  # as 0.15.1 wrote it
    path.write_text(json.dumps(raw), encoding="utf-8")
    loaded = ConversionProject.load(path)
    assert "password" not in loaded.plan_source.boundary.path
    assert "password" not in json.dumps(loaded.to_dict())
