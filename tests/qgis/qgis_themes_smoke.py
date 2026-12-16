"""Smoke test of the theme table of the dock (ADR-0028 part T2) with QGIS's own Python.

Run locally (OSGeo4W, not in CI)::

    $env:QT_QPA_PLATFORM="offscreen"
    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_themes_smoke.py work\\teemat_savu

The synthetic three-theme data (``tests/data/teemat/*.gpkg``) is copied to the output folder
and added to the QGIS project. The script checks the dialog *+ Uusi teema…* (roles from the
names, an error keeps it open), makes the three themes, takes their national planning themes
with *Tuo asetukset…* from ``teemat_asetukset.yaml`` (and the plan form, decisions and letter
codes), gathers (38 plan objects from 45 sources, copies, the main theme ★, the general
regulations by theme), selects a group's features and their copies on the map, converts and
exports, and compares the Ryhti-JSON with the command line (``kma kaava``'s core). Then it
saves and opens the project, and with the broken data (``tests/data/teemat/rikottu/``) checks
the data notes (their features and copies on the map) and the comparison of the boundaries
(step 2 and step 5). With ``KMA_SYKE=1`` the plan is also validated in Syke's test environment
(the development key ``RYHTI_API_KEY`` from the user environment; never printed).
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import qgis_smoke  # noqa: E402
from qgis.core import QgsApplication, QgsProject, QgsVectorLayer  # noqa: E402
from qgis.PyQt.QtCore import QCoreApplication, Qt  # noqa: E402
from qgis_smoke import check  # noqa: E402

DATA = ROOT / "tests" / "data" / "teemat"
FILES = ["kaupunkirakenne", "viherverkko", "liikennejarjestelma"]
PREFIX = {
    "Kaupunkirakenne": "kaupunkirakenne_",
    "Viherverkko": "viherverkko_",
    "Liikennejärjestelmä": "liikenne_",
}


def add_layers(source: Path, target: Path) -> dict:
    """The GeoPackages copied and all their tables added to the QGIS project: name → layer."""
    from kaavamaaraysavustaja.core import gpkg

    target.mkdir(parents=True, exist_ok=True)
    project = QgsProject.instance()
    layers = {}
    for name in FILES:
        path = target / f"{name}.gpkg"
        shutil.copy(source / f"{name}.gpkg", path)
        for table in gpkg.layers(path):
            layer = QgsVectorLayer(f"{path}|layername={table.name}", table.name, "ogr")
            check(layer.isValid(), f"taso {table.name} latautuu")
            project.addMapLayer(layer)
            layers[table.name] = layer
    return layers


def theme_dialog(page, kb) -> None:
    """+ Uusi teema…: the layers with the roles recognized from their names; without a name or
    with a role missing the dialog stays open and tells why."""
    from qgis.PyQt.QtWidgets import QDialog

    from kaavamaaraysavustaja.core import plan
    from kaavamaaraysavustaja.plugin.theme_dialogs import ThemeDialog

    choices = plan.layer_choices(kb, page.layer_infos(), page.themes)
    made = []
    dialog = ThemeDialog(choices, lambda n, c: made.append(plan.make_theme(kb, page.themes, n, c)), page)
    roles = {c.info.name: dialog.combos[n].currentData() for n, c in enumerate(choices)}
    check(
        roles["viherverkko_täydentävät_aluekohteet"] == "taydentavat"
        and roles["liikenne_pistekohteet"] == "pisteet"
        and roles["kaupunkirakenne_kaavarajaus"] == "kaavarajaus",
        "dialogi: roolit tunnistetaan tason nimestä",
    )
    for n, choice in enumerate(choices):
        state = (
            Qt.CheckState.Checked
            if choice.info.name.startswith("kaupunkirakenne_")
            else Qt.CheckState.Unchecked
        )
        dialog.table.item(n, 0).setCheckState(state)
    dialog.accept()
    check(
        dialog.result() != QDialog.DialogCode.Accepted and not made and "nimi" in dialog.error.text(),
        f"dialogi: ilman nimeä ei hyväksytä ({dialog.error.text()})",
    )
    dialog.name.setText("Kaupunkirakenne")
    dialog.accept()
    check(
        dialog.result() == QDialog.DialogCode.Accepted
        and len(made) == 1
        and [layer.role for layer in made[0].layers] == ["aluevaraukset", "taydentavat", "viivat"],
        "dialogi: teema hyväksytään nimen ja tasojen kanssa",
    )


def cell(page, row: int, column: int) -> str:
    return page.theme_table.cellWidget(row, column).text()


def run(out: Path) -> None:
    from qgis.core import Qgis
    from qgis_plan_smoke import PlanIface

    from kaavamaaraysavustaja import classFactory
    from kaavamaaraysavustaja.core import plan
    from kaavamaaraysavustaja.core.model import ConversionProject
    from kaavamaaraysavustaja.exporters import ryhti_plan

    print(f"QGIS {Qgis.QGIS_VERSION}")
    out = out.resolve()
    os.environ["KMA_PALAUTUSKANSIO"] = str(out / "palautus")
    layers = add_layers(DATA, out / "aineisto")
    yaml_settings = plan.load_settings(DATA / "teemat_asetukset.yaml")

    iface = PlanIface()
    plugin = classFactory(iface)
    plugin.initGui()
    plugin.toggle_dock(True)
    dock = plugin.dock
    dock.run_synchronously = True
    page = dock.plan_page
    kb = dock.kb
    dock.tabs.setCurrentWidget(page)

    # 1 Tasot: the theme table
    page.refresh_layers()
    check(not page.has_layers() and "+ Uusi teema" in page.layers_hint.text(), "tyhjä taulukko neuvoo")
    theme_dialog(page, kb)
    for name, prefix in PREFIX.items():
        page.new_theme(name, [layer for key, layer in layers.items() if key.startswith(prefix)])
    check([t.name for t in page.themes] == list(PREFIX), "kolme teemaa taulukossa")
    check(
        page.theme_table.rowCount() == 3
        and cell(page, 0, 1) == "✓ yleism."
        and cell(page, 0, 2) == "15"
        and cell(page, 2, 5) == "8"
        and cell(page, 1, 5) == "–",
        f"solut: rajaus ja kohdemäärät ({[cell(page, 0, c) for c in range(7)]})",
    )
    check(
        not page.main_row.isHidden() and page.main_combo.currentData() == "",
        "pääteeman valinta näkyy, oletuksena päätellään",
    )
    common = {a: c.currentData() for a, c in page.common_combos.items()}
    check(
        common
        == {
            "title_field": "kaavamaarays_otsikko",
            "text_field": "kaavamaarays_teksti",
            "letter_code_field": None,
        },
        f"yhteiset kentät ({common})",
    )
    check(cell(page, 0, 6).startswith("–"), "kansalliset: ei valittu")

    # Tuo asetukset… (v2): the national planning themes by theme name, the plan form,
    # the decisions and the letter codes; the layers of the view stay
    summary = page.import_summary(yaml_settings)
    check(
        "3 teemaa" in summary.text or any("3 teemaa" in p.text for p in summary.parts),
        f"yhteenveto ({summary.text})",
    )
    notice = page.import_settings(yaml_settings, {"tasot", "kaava", "ratkaisut", "kirjaintunnukset"})
    check(
        notice.national_themes == 3 and notice.themes == 0,
        f"kansalliset kaavoitusteemat kolmelle teemalle ({notice.text})",
    )
    check(
        [[c.value for c in t.national_themes] for t in page.themes] == [["01", "02"], ["17", "18"], ["12"]]
        and cell(page, 0, 6).startswith("2 teemaa")
        and "01 Alue- ja yhdyskuntarakenne" in page.theme_table.cellWidget(0, 6).toolTip(),
        "kansalliset teemat soluissa, nimet vihjeessä",
    )
    check(
        all(layer.path.startswith(str(out)) for t in page.themes for layer in t.layers),
        "tuonti ei vaihtanut näkymän tasoja",
    )

    # 2 Määräykset: gathering
    page.gather()
    check(
        page.grouping is not None and len(page.grouping.features) == 38 and len(page.data.features) == 45,
        f"38 kaavakohdetta 45 lähdekohteesta ({len(page.grouping.features)})",
    )
    check(page.gathered_main == "Kaupunkirakenne", "pääteema päätellään: Kaupunkirakenne")
    check(cell(page, 0, 0) == "★ Kaupunkirakenne", f"★ pääteemalla ({cell(page, 0, 0)})")
    check(cell(page, 1, 2) == "3 kopiota", f"Viherverkon aluevaraukset ovat kopioita ({cell(page, 1, 2)})")
    check(
        "Kopiot: 5 aluevarausta ja 2 muuta kohdetta on useammalla teemalla" in page.groups_summary.text()
        and "Kaavakohteita 38 (lähdekohteita 45)" in page.groups_summary.text(),
        "yhteenvedossa kopiot",
    )
    check(not page.table.isColumnHidden(5), "sarake Teemat näkyy")
    general = [
        n
        for n in range(page.table.rowCount())
        if page.table.item(n, 1).text() == plan.TYPE_LABELS[plan.GENERAL_TYPE]
    ]
    check(
        [page.table.item(n, 5).text() for n in general] == list(PREFIX),
        f"yleismääräysrivi teemaa kohden ({[page.table.item(n, 5).text() for n in general]})",
    )
    page.table.selectRow(general[1])
    check(
        layers["viherverkko_kaavarajaus"].selectedFeatureCount() == 1,
        "yleismääräysrivi valitsee teeman rajauksen",
    )
    park = next(
        n
        for n in range(page.table.rowCount())
        if page.table.item(n, 0).text().endswith("KESKUSPUISTOVERKOSTO")
    )
    page.table.selectRow(park)
    check(
        layers["kaupunkirakenne_aluevaraukset"].selectedFeatureCount() >= 1
        and layers["viherverkko_aluevaraukset"].selectedFeatureCount() >= 1,
        "ryhmän kohteet ja kopiot valitaan kartalla kaikilla tasoilla",
    )

    # 3 Muunnos
    page.convert()
    project = dock.project
    check(project is not None and len(project.features) == 38, "kaava muunnettu: 38 kaavakohdetta")
    general_units = [u for u in project.units if u.kind == "yleismaarays"]
    check(len(general_units) == 3, f"kolme yleismääräysryhmää ({len(general_units)})")

    # 4 Kaava and 6 Vienti
    check("Pääteema Kaupunkirakenne" in page.general_info.text(), "4 Kaava: pääteema")
    check(page.national_note.isHidden(), "6 Vienti: kaikilla teemoilla kansallinen teema")
    cli = plan.build(kb, yaml_settings, plan.read_sources(yaml_settings)).project
    page.srid.setCurrentIndex(page.srid.findData(cli.plan.srid))
    exports = out / "vienti"
    page.folder.setText(str(exports))
    page.stem.setText("teemat")
    page.export()
    dock_json = json.loads((exports / "teemat.ryhti.json").read_text(encoding="utf-8"))
    cli_json = ryhti_plan.plan_json(kb, cli)
    (out / "teemat_cli.ryhti.json").write_text(
        json.dumps(cli_json, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    check(
        len(dock_json["planObjects"]) == 38
        and len(dock_json["generalRegulationGroups"]) == 3
        and all(r.get("planThemes") for g in dock_json["planRegulationGroups"] for r in g["planRegulations"]),
        "Ryhti-JSON: 38 kohdetta, 3 yleismääräysryhmää, planThemes",
    )
    check(
        json.dumps(dock_json, sort_keys=True) == json.dumps(cli_json, sort_keys=True),
        f"telakan vienti on sama kuin komentorivin ({out / 'teemat_cli.ryhti.json'})",
    )
    check("ei virheitä" in dock.status.text(), f"tarkistus: {dock.status.text()}")
    if os.environ.get("KMA_SYKE") == "1":
        page.syke.setChecked(True)
        page.validate()
        page.syke.setChecked(False)
        print(f"  Syke ({dock.status.text()})")
        check("Syke hyväksyi" in dock.status.text(), f"Syke hyväksyi kaavan ({dock.status.text()})")

    # The main theme changed in a converted plan: asked first
    asked = []
    page.confirm_main_change = lambda text: asked.append(text) or False
    page.set_main_theme("Viherverkko")
    check(asked and page.main_choice == "", "pääteeman vaihto kysyy; Peruuta jättää valinnan")
    del page.confirm_main_change

    # Saving and opening
    saved = out / "teemat.kma.json"
    page.save_project(saved)
    page.reset()
    check(not page.themes and page.theme_table.rowCount() == 0, "näkymä tyhjennetty")
    page.open_project(ConversionProject.load(saved))
    check(
        [t.name for t in page.themes] == list(PREFIX)
        and [[c.value for c in t.national_themes] for t in page.themes]
        == [["01", "02"], ["17", "18"], ["12"]]
        and cell(page, 0, 0) == "★ Kaupunkirakenne",
        "avaus: teemat, kansalliset teemat ja pääteema palautuvat",
    )
    check(len(dock.project.features) == 38, "avaus: kaavakohteet samat")

    qgis_smoke.show_offscreen(dock)
    for index in range(page.steps.count()):
        page.steps.setCurrentIndex(index)
        QCoreApplication.processEvents()
        dock.grab().save(str(out / f"teemat_{index + 1}.png"))
    check(dock.width() <= 370, f"kapea telakka ({dock.width()} px)")
    qgis_smoke.hide_offscreen(dock)

    # The broken data: data notes and the comparison of the boundaries
    dock.confirm_reset = lambda: True
    page.save_changes_answer = lambda text: "ala"
    dock.reset_form()
    del page.save_changes_answer
    QgsProject.instance().clear()
    QCoreApplication.processEvents()
    broken = out / "rikottu"
    broken.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copy(DATA / "rikottu" / f"{name}.gpkg", broken / f"{name}.gpkg")
    shutil.copy(DATA / "rikottu" / "teemat_rikottu_asetukset.yaml", broken / "teemat_rikottu_asetukset.yaml")
    imported = page.read_settings_file(broken / "teemat_rikottu_asetukset.yaml")
    page.import_settings(imported, {"tasot", "kaava", "ratkaisut", "kirjaintunnukset"})
    check(
        [t.name for t in page.themes] == list(PREFIX) and len(page.layer_map()) == 13,
        f"rikottu aineisto: teemat tuotu ja tasot lisätty kartalle ({len(page.layer_map())})",
    )
    page.gather()
    rows = page.note_rows
    check(not page.notes_box.isHidden() and rows, f"Aineiston huomiot näkyvät ({len(rows)})")
    copy_note = next(n for n, r in enumerate(rows) if "(K-4)" in r.text)
    page.notes_list.setCurrentRow(copy_note)
    selected = sum(layer.selectedFeatureCount() for layer in page.layer_map().values())
    check(selected >= 2, f"huomion kohde ja kopio valitaan kartalla ({selected})")
    boundary = next((r for r in rows if "rajaus eroaa" in r.text), None)
    check(
        boundary is not None and "Liikennejärjestelmä" in boundary.text and "m²" in boundary.text,
        f"rajausten vertailu QGISissa ({boundary.text if boundary else None})",
    )
    page.convert()
    issues = [i for i in page.geometry_check.all_issues if i.rule_id == "K-6"]
    check(issues and issues[0].severity == "huomio", "5 Geometria: rajausten ero huomiona")
    row = next(
        n
        for n in range(page.geometry_table.rowCount())
        if page.geometry_check.all_issues[
            page.geometry_table.item(n, 0).data(Qt.ItemDataRole.UserRole)
        ].rule_id
        == "K-6"
    )
    page.geometry_table.selectRow(row)
    check(
        page.layer_map()["liikenne_kaavarajaus"].selectedFeatureCount() == 1,
        "rajausten eron rivi valitsee teeman rajauksen kartalla",
    )
    plugin.unload()
    print(f"Teemojen savutesti läpi. Tiedostot: {out}")


def main() -> int:
    QCoreApplication.setOrganizationName("KMA-savutesti")
    QCoreApplication.setApplicationName("KMA-savutesti")
    os.environ.setdefault("QGIS_AUTH_DB_DIR_PATH", tempfile.mkdtemp(prefix="kma_auth_"))
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="kma_teemat_"))
    qgis_smoke.offscreen_fonts_before_app()
    app = QgsApplication([], True)
    app.initQgis()
    try:
        qgis_smoke.offscreen_font(app)
        run(out)
    except Exception:
        import traceback

        traceback.print_exc()
        return 1
    finally:
        app.exitQgis()
    return 0


if __name__ == "__main__":
    sys.exit(main())
