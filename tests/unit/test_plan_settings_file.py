"""T-28 feedback H4: the settings of a plan to a file and back (*Vie asetukset…* and *Tuo
asetukset…* of the plan view). The same YAML as ``kma kaava`` reads; the logic is in
``core/plan.py`` and is tested here without QGIS and without network."""

import copy
import dataclasses
import json
import shutil

import pytest
import yaml

from kaavamaaraysavustaja import __version__, cli
from kaavamaaraysavustaja.core import plan
from kaavamaaraysavustaja.core.model import ConversionProject, Decision
from kaavamaaraysavustaja.exporters import ryhti_plan

SETTINGS = "tests/data/kaava_asetukset.yaml"
LAYER_FILES = [
    "kaavarajaus",
    "kaava_aluevaraukset",
    "kaava_taydentavat_aluekohteet",
    "kaava_viivakohteet",
    "kaava_pistekohteet",
]
MIXED = "ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE"
HOLIDAY = "LOMA-ASUNTOALUE"
PARK = "KESKUSPUISTOVERKOSTO"


@pytest.fixture(scope="module")
def yaml_settings(root):
    return plan.load_settings(root / SETTINGS)


@pytest.fixture(scope="module")
def data(yaml_settings):
    return plan.read_sources(copy.deepcopy(yaml_settings))


def export(settings, path, **kwargs):
    text = plan.settings_to_yaml(settings, settings.decisions, settings.overrides, path, **kwargs)
    plan.write_settings(path, text)
    return text


def empty_settings(kb):
    return plan.PlanSettings(plan.PlanSource(), plan.default_plan_settings(kb))


def same(a: plan.PlanSettings, b: plan.PlanSettings) -> None:
    assert a.source == b.source
    assert a.plan == b.plan
    assert a.decisions == b.decisions
    assert a.overrides == b.overrides
    assert a.letter_codes == b.letter_codes
    assert a.headings == b.headings


# -- export: the same YAML as kma kaava reads ------------------------------------------------


def test_round_trip(yaml_settings, tmp_path):
    exported = tmp_path / "viety.yaml"
    text = export(yaml_settings, exported)
    assert text.startswith("# Kaavamääräysavustajan kaavan asetukset")
    assert f"versiolla {__version__}" in text.split("\n\n")[0]
    again = plan.load_settings(exported)
    same(yaml_settings, again)
    # the original titles, not the folded keys
    raw = yaml.safe_load(exported.read_text(encoding="utf-8"))
    assert raw["kirjaintunnukset"][MIXED] == "A/V"
    assert raw["kirjaintunnukset"][HOLIDAY] == "RA"
    assert all(k == k.upper() for k in raw["kirjaintunnukset"])
    assert set(raw) <= plan.SETTINGS_FIELDS
    assert raw["ratkaisut"][0] == {
        "tyyppi": "K5",
        "otsikko": yaml_settings.decisions[0].heading,
        "valinta": "koodi:tyopaikkojenAlue",
    }
    # again from the exported file: the text is stable
    assert export(again, tmp_path / "toinen.yaml").split("\n", 2)[2] == text.split("\n", 2)[2]


def test_no_keys_or_secrets(yaml_settings, tmp_path):
    text = export(yaml_settings, tmp_path / "a.yaml")
    lowered = text.lower()
    for word in ("api_key", "apikey", "avain:", "token", "salasana"):
        assert word not in lowered


def test_kma_kaava_gives_the_same_ryhti_json(root, yaml_settings, tmp_path, capsys):
    """A file exported from the plan view runs in kma kaava and gives the same Ryhti JSON."""
    pytest.importorskip("jsonschema")
    exported = tmp_path / "asetukset" / "viety.yaml"
    exported.parent.mkdir()
    export(yaml_settings, exported)
    stem = "Eteläinen_vaiheyleiskaava_2025-2029"
    outputs = []
    for settings_file, folder in ((root / SETTINGS, "alkuperainen"), (exported, "viety")):
        code = cli.main(["kaava", str(settings_file), "--ulos", str(tmp_path / folder)])
        assert code == cli.EXIT_OK, capsys.readouterr().out
        outputs.append(json.loads((tmp_path / folder / f"{stem}.ryhti.json").read_text(encoding="utf-8")))
    assert outputs[0] == outputs[1]


def test_from_the_plan_view_to_kma_kaava_and_back(kb, yaml_settings, data, tmp_path):
    """The settings of the plan view (form defaults, srid of the export, the user's answers with
    their time and unit ids) give the same plan in kma kaava; kma kaava's file gives the same plan
    in the view."""
    view = empty_settings(kb)
    view.source = copy.deepcopy(yaml_settings.source)
    view.plan.update(yaml_settings.plan, srid="3878")
    plan.set_letter_codes(view, {MIXED.title(): "A/V"})  # the title as the table gives it
    plan.set_letter_codes(view, {k: v for k, v in raw_letter_codes(yaml_settings).items() if k != MIXED})
    decisions = [
        dataclasses.replace(
            d, question_id="u005-K5", unit_id="u005", by="kayttaja", at="2026-12-13T10:00:00+00:00"
        )
        for d in yaml_settings.decisions
    ]
    project = plan.build(kb, view, data, decisions=decisions).project
    exported = tmp_path / "qgis.yaml"
    text = plan.settings_to_yaml(view, decisions, {"L-03": "kappaleittain"}, exported, project=project)
    plan.write_settings(exported, text)
    assert "srid" not in yaml.safe_load(text)["kaava"]  # kma kaava uses the system of the layers
    loaded = plan.load_settings(exported)
    assert loaded.overrides == {"L-03": "kappaleittain"}
    assert [d.option for d in loaded.decisions] == [d.option for d in decisions]
    assert loaded.decisions[0].by == "kayttaja" and loaded.decisions[0].at.startswith("2026-12-13")
    from_file = plan.build(kb, loaded, plan.read_sources(loaded)).project
    view.overrides = {"L-03": "kappaleittain"}
    in_view = plan.build(kb, view, data, decisions=decisions).project
    assert ryhti_plan.plan_json(kb, from_file) == ryhti_plan.plan_json(kb, in_view)


def raw_letter_codes(settings):
    return {settings.headings[k]: v for k, v in settings.letter_codes.items()}


def test_paths_relative_to_the_file_in_another_folder(root, tmp_path):
    source = tmp_path / "aineisto"
    source.mkdir()
    for name in LAYER_FILES:
        shutil.copy(root / "tests/data" / f"{name}.gpkg", source / f"{name}.gpkg")
    shutil.copy(root / SETTINGS, source / "asetukset.yaml")
    settings = plan.load_settings(source / "asetukset.yaml")

    here = source / "sama.yaml"
    export(settings, here)
    raw = yaml.safe_load(here.read_text(encoding="utf-8"))
    assert raw["versio"] == 2  # always written as version 2 (ADR-0028, K-11)
    layers = raw["teemat"][0]["tasot"]
    assert layers[0] == {**layers[0], "tiedosto": "kaavarajaus.gpkg", "rooli": "kaavarajaus"}
    assert layers[1]["tiedosto"] == "kaava_aluevaraukset.gpkg" and layers[1]["rooli"] == "aluevaraukset"

    other = tmp_path / "toinen" / "kansio" / "asetukset.yaml"
    other.parent.mkdir(parents=True)
    export(settings, other)
    raw = yaml.safe_load(other.read_text(encoding="utf-8"))
    assert raw["teemat"][0]["tasot"][0]["tiedosto"] == "../../aineisto/kaavarajaus.gpkg"
    again = plan.load_settings(other)
    assert again.source == settings.source
    assert len(plan.read_sources(again).features) == 38


# -- partial files -------------------------------------------------------------------------


def write_yaml(path, data):
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def test_partial_file_letter_codes_only(tmp_path):
    path = write_yaml(tmp_path / "tunnukset.yaml", {"kirjaintunnukset": {HOLIDAY: "RA"}})
    settings = plan.settings_from_yaml(path)
    assert settings.parts == ("kirjaintunnukset",)
    assert settings.letter_codes == {plan.fold_key(HOLIDAY): "RA"}
    assert settings.headings == {plan.fold_key(HOLIDAY): HOLIDAY}
    assert settings.source.boundary is None and settings.source.layers == []
    with pytest.raises(plan.PlanError, match="aluerajaus puuttuu"):
        plan.load_settings(path)  # kma kaava still requires the layers


def test_partial_file_decisions_only_and_both(yaml_settings, tmp_path):
    raw = {"ratkaisut": [{"tyyppi": "K5", "otsikko": PARK, "valinta": "koodi:virkistysalue"}]}
    settings = plan.settings_from_yaml(write_yaml(tmp_path / "ratkaisut.yaml", raw))
    assert settings.parts == ("ratkaisut",)
    assert [d.heading for d in settings.decisions] == [PARK]
    raw["kirjaintunnukset"] = {PARK: "V"}
    settings = plan.settings_from_yaml(write_yaml(tmp_path / "molemmat.yaml", raw))
    assert settings.parts == ("ratkaisut", "kirjaintunnukset")
    with pytest.raises(plan.PlanError, match="aluerajaus puuttuu"):
        plan.load_settings(tmp_path / "molemmat.yaml")


def test_partial_file_errors(tmp_path):
    with pytest.raises(plan.PlanError, match="tuntemattomat kentät"):
        plan.settings_from_yaml(write_yaml(tmp_path / "a.yaml", {"kirjaintunnukset": {}, "avain": "x"}))
    with pytest.raises(plan.PlanError, match="ei ole tuotavia asetuksia"):
        plan.settings_from_yaml(write_yaml(tmp_path / "b.yaml", {"versio": 1}))
    with pytest.raises(plan.PlanError, match="Asetustiedostoa ei löydy"):
        plan.settings_from_yaml(tmp_path / "puuttuu.yaml")


def test_a_partial_export_is_partial(kb, tmp_path):
    settings = empty_settings(kb)
    plan.set_letter_codes(settings, {HOLIDAY: "RA"})
    path = tmp_path / "osittainen.yaml"
    export(settings, path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert "aluerajaus" not in raw and "kohdetasot" not in raw and "teemat" not in raw
    assert plan.settings_from_yaml(path).letter_codes == {plan.fold_key(HOLIDAY): "RA"}


# -- import: summary, check boxes, conflicts -------------------------------------------------


def test_summary_counts(kb, yaml_settings):
    summary = plan.import_summary(empty_settings(kb), yaml_settings)
    assert summary.text == "7 kirjaintunnusta, 10 ratkaisua, kaavan tiedot, 4 tasoa"
    parts = {p.key: p for p in summary.parts}
    assert list(parts) == list(plan.SETTINGS_PARTS)
    assert parts["linjaukset"].available is False and parts["linjaukset"].count == 0
    assert parts["tasot"].text == "4 tasoa ja aluerajaus"
    assert parts["kirjaintunnukset"].available and parts["kirjaintunnukset"].count == 7
    assert not summary.conflicts and not summary.unknown_headings and not summary.missing_layers


def test_check_boxes_choose_the_parts(kb, yaml_settings):
    current = empty_settings(kb)
    new, notice = plan.merge_settings(current, yaml_settings, {"kirjaintunnukset"})
    assert len(new.letter_codes) == 7 and not new.decisions
    assert new.source == current.source and new.plan == current.plan
    assert notice.text == "7 kirjaintunnusta"
    assert current.letter_codes == {}  # the current settings are not changed

    new, notice = plan.merge_settings(current, yaml_settings, {"ratkaisut", "kaava", "tasot"})
    assert new.letter_codes == {} and len(new.decisions) == 10
    assert new.plan["kaavalaji"] == "vaiheyleiskaava" and new.plan["mittakaava"] == 8000
    assert new.plan["srid"] == current.plan["srid"]  # kept: not in the file
    assert new.source == yaml_settings.source
    assert notice.text == "10 ratkaisua, kaavan tiedot, 4 tasoa"
    assert new.imported_letter_codes == {}  # suggestions only from the chosen letter codes


def test_import_does_not_replace_the_users_choices(kb, yaml_settings):
    current = empty_settings(kb)
    plan.set_letter_codes(current, {HOLIDAY: "RA-1", "Kesäkahvila": "Ka"})
    own = Decision("u010-K5", "u010", "koodi:viheralue", kind="K5", heading=PARK, by="kayttaja")
    same_choice = next(d for d in yaml_settings.decisions if d.heading == "RAITIOTIEVARIKKO")
    current.decisions = [own, dataclasses.replace(same_choice, question_id="u030-K5", unit_id="u030")]
    headings = [h for h in raw_letter_codes(yaml_settings) if h != "YHTEISÖJEN LOMA-ASUNTOALUE"] + [
        PARK,
        "RAITIOTIEVARIKKO",
    ]
    summary = plan.import_summary(current, yaml_settings, headings=headings)
    assert summary.conflicts == [
        f"Kirjaintunnus {HOLIDAY}: sinun valintasi RA-1, tiedostossa RA (sinun valintasi jää).",
        f"Ratkaisu {PARK} (K5): sinun valintasi koodi:viheralue, tiedostossa koodi:virkistysalue "
        "(sinun valintasi jää).",
    ]
    assert summary.unknown_headings == ["YHTEISÖJEN LOMA-ASUNTOALUE"]

    new, notice = plan.merge_settings(current, yaml_settings, set(plan.SETTINGS_PARTS), headings=headings)
    assert new.letter_codes[plan.fold_key(HOLIDAY)] == "RA-1"
    assert new.letter_codes[plan.fold_key("Kesäkahvila")] == "Ka"
    assert plan.fold_key("YHTEISÖJEN LOMA-ASUNTOALUE") not in new.letter_codes  # unknown: told only
    assert len(new.letter_codes) == 2 + 5
    assert new.imported_letter_codes[plan.fold_key("YHTEISÖJEN LOMA-ASUNTOALUE")] == "RA"
    park = [d for d in new.decisions if d.heading == PARK]
    assert park == [own]
    assert len(new.decisions) == 2 + 8  # the same choice is not doubled
    assert notice.text == "5 kirjaintunnusta, 8 ratkaisua, kaavan tiedot, 4 tasoa"
    assert notice.conflicts == summary.conflicts and notice.unknown_headings == summary.unknown_headings
    assert notice.same == 1


def test_layers_only_when_found(kb, yaml_settings, tmp_path):
    imported = copy.deepcopy(yaml_settings)
    imported.source.layers[1].path = str(tmp_path / "puuttuu.gpkg")
    current = empty_settings(kb)
    summary = plan.import_summary(current, imported)
    assert summary.missing_layers == [str(tmp_path / "puuttuu.gpkg")]
    new, notice = plan.merge_settings(current, imported, {"tasot"})
    assert len(new.source.layers) == 3 and new.source.boundary == imported.source.boundary
    assert notice.missing_layers == summary.missing_layers
    assert notice.text == "3 tasoa"
    # another test of being found (e.g. a layer of the QGIS project)
    new, _ = plan.merge_settings(current, imported, {"tasot"}, available=lambda source: True)
    assert len(new.source.layers) == 4


def test_import_status(kb, yaml_settings, data):
    new, notice = plan.merge_settings(empty_settings(kb), yaml_settings, {"kirjaintunnukset", "ratkaisut"})
    assert plan.import_status(notice) == (
        "Asetukset tuotu: 7 kirjaintunnusta, 10 ratkaisua. Valinnat odottavat muunnosta: ne otetaan käyttöön, "
        "kun muunnat kaavan (2 Määräykset → Muunna ja tarkista)."
    )
    new.source, new.plan = copy.deepcopy(yaml_settings.source), dict(yaml_settings.plan)
    project = plan.build(kb, new, data).project
    assert plan.import_status(notice, project) == (
        "Asetukset tuotu: 7 kirjaintunnusta, 10 ratkaisua. Muunnos ajettu, kirjaintunnus puuttuu vielä 0 ryhmältä."
    )
    empty = plan.ImportNotice()
    assert plan.import_status(empty) == "Asetuksia ei tuotu: mitään ei valittu tai kaikki olivat jo käytössä."


def test_notice_details_and_parts_text(kb, yaml_settings, tmp_path):
    assert (
        plan.settings_parts_text(yaml_settings) == "7 kirjaintunnusta, 10 ratkaisua, kaavan tiedot, 4 tasoa"
    )
    imported = copy.deepcopy(yaml_settings)
    imported.source.layers[0].path = str(tmp_path / "puuttuu.gpkg")
    current = empty_settings(kb)
    plan.set_letter_codes(current, {HOLIDAY: "RA-1"})
    _, notice = plan.merge_settings(
        current, imported, {"tasot", "kirjaintunnukset"}, headings=[HOLIDAY, MIXED]
    )
    assert notice.details == [
        f"Kirjaintunnus {HOLIDAY}: sinun valintasi RA-1, tiedostossa RA (sinun valintasi jää).",
        "Kirjaintunnukset otsikoille, joita kaavassa ei ole (vain ehdotuksiksi): "
        + ", ".join(h for h in raw_letter_codes(yaml_settings) if h not in (HOLIDAY, MIXED))
        + ".",
        f"Tasoja ei löytynyt, joten niitä ei otettu: {tmp_path / 'puuttuu.gpkg'}.",
    ]
    summary = plan.import_summary(empty_settings(kb), imported)
    assert any("kokoa määräykset ensin" in n for n in summary.notes)  # titles not known yet
    k16 = dataclasses.replace(yaml_settings.decisions[0], kind="K16", question_id="u012-K16", unit_id="u012")
    imported.decisions = [k16]
    assert any("Lähes samojen valinnat" in n for n in plan.import_summary(empty_settings(kb), imported).notes)


# -- the imported letter codes are H3's source b -------------------------------------------


def test_imported_code_is_a_suggestion_in_order(kb, yaml_settings, data):
    current = empty_settings(kb)
    current.source, current.plan = copy.deepcopy(yaml_settings.source), dict(yaml_settings.plan)
    plan.set_letter_codes(current, {MIXED: "A/V-oma"})
    imported = copy.deepcopy(yaml_settings)
    new, notice = plan.merge_settings(current, imported, {"kirjaintunnukset"})
    assert notice.conflicts == [
        f"Kirjaintunnus {MIXED}: sinun valintasi A/V-oma, tiedostossa A/V (sinun valintasi jää)."
    ]
    assert new.imported_from == "kaava_asetukset.yaml"
    new.letter_codes.pop(plan.fold_key(MIXED))  # a. removed: the imported one is suggested
    project = plan.build(kb, new, data, decisions=list(yaml_settings.decisions)).project
    unit = next(u for u in project.units if u.heading == MIXED and not u.duplicates_of)
    found = plan.suggest_letter_code(kb, project, unit, new)
    assert (found.code, found.source, found.basis) == (
        "A/V",
        "asetukset",
        "tuodut asetukset (kaava_asetukset.yaml)",
    )
    assert plan.letter_code_suggestions(kb, project, new)[MIXED] == found
    view = plan.letter_code_view(kb, project, unit, new)
    assert view.value == "A/V" and "tuodut asetukset (kaava_asetukset.yaml)" in view.basis

    # b before c (approved) and d (annex 4)
    approved = [{"lahde": {"otsikko": MIXED, "kaavataso": "yleiskaava"}, "ryhma": {"kirjaintunnus": "A/V-h"}}]
    kb_approved = dataclasses.replace(kb, approved=approved)
    assert plan.suggest_letter_code(kb_approved, project, unit, new).source == "asetukset"
    without = dataclasses.replace(new, imported_letter_codes={})
    assert plan.suggest_letter_code(kb_approved, project, unit, without).source == "hyvaksytty"
    assert plan.suggest_letter_code(kb, project, unit, without).source == "liite4"
    # a before b: the user's own code
    plan.set_letter_codes(new, {MIXED: "A/V-oma"})
    assert plan.suggest_letter_code(kb, project, unit, new).source == "projekti"


def test_view_tells_the_imported_code_of_a_conflict(kb, yaml_settings, data):
    current = empty_settings(kb)
    current.source, current.plan = copy.deepcopy(yaml_settings.source), dict(yaml_settings.plan)
    plan.set_letter_codes(current, {MIXED: "A/V-oma"})
    new, _ = plan.merge_settings(current, yaml_settings, {"kirjaintunnukset"})
    project = plan.build(kb, new, data, decisions=list(yaml_settings.decisions)).project
    unit = next(u for u in project.units if u.heading == MIXED and not u.duplicates_of)
    view = plan.letter_code_view(kb, project, unit, new)
    assert view.code == "A/V-oma"
    assert "Tuoduissa asetuksissa (kaava_asetukset.yaml) tunnus on A/V." in view.basis


# -- the file is not replaced without asking ---------------------------------------------------


def test_existing_file_is_not_replaced(yaml_settings, tmp_path):
    path = tmp_path / "asetukset.yaml"
    assert plan.existing_settings_file(path) is None
    text = plan.settings_to_yaml(yaml_settings, yaml_settings.decisions, {}, path)
    plan.write_settings(path, text)
    assert plan.existing_settings_file(path) == path
    path.write_text("# oma\n", encoding="utf-8")
    with pytest.raises(plan.PlanError, match="on jo olemassa"):
        plan.write_settings(path, text)
    assert path.read_text(encoding="utf-8") == "# oma\n"
    plan.write_settings(path, text, overwrite=True)
    assert plan.load_settings(path).letter_codes == yaml_settings.letter_codes


def test_suffix_is_added(tmp_path):
    assert plan.settings_file_path(tmp_path / "asetukset") == tmp_path / "asetukset.yaml"
    assert plan.settings_file_path(tmp_path / "a.yml") == tmp_path / "a.yml"


# -- old projects ----------------------------------------------------------------------------


def test_old_project_opens_and_exports_with_the_original_titles(kb, yaml_settings, data, tmp_path):
    settings = copy.deepcopy(yaml_settings)
    project = plan.build(kb, settings, data).project
    saved = plan.project_for_saving(project, settings, list(yaml_settings.decisions))
    raw = saved.to_dict()
    raw["format_version"] = 7  # 0.7.5 wrote the same format
    opened = ConversionProject.from_dict(copy.deepcopy(raw))
    again = plan.settings_from_project(opened)
    assert again.letter_codes == yaml_settings.letter_codes
    assert again.imported_letter_codes == {} and again.headings == {}
    path = tmp_path / "projektista.yaml"
    plan.write_settings(
        path, plan.settings_to_yaml(again, opened.decisions, again.overrides, path, project=opened)
    )
    raw_codes = yaml.safe_load(path.read_text(encoding="utf-8"))["kirjaintunnukset"]
    assert raw_codes == raw_letter_codes(yaml_settings)
