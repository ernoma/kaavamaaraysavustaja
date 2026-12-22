"""Smoke test of the geometry checks (ADR-0025 part 4C-1) with QGIS's own Python, without the dock.

Run locally (OSGeo4W, not in CI)::

    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_geometry_smoke.py

or through pytest: ``KMA_QGIS_PYTHON=C:\\OSGeo4W\\bin\\python-qgis.bat pytest -m qgis``.

Reads the deliberately broken plan ``tests/data/rikottu/`` (``tools/make_broken_plan.py``) as
``kma kaava`` does, runs ``linking.geometry.run_checks`` through ``core.geometry.run_check`` and
compares the issues with ``tests/data/rikottu/odotetut.yaml``: every expected error is found,
nothing else is (the 5 mm controls). Then it fixes the self-intersecting sub-area (K-10),
approves the fix and checks again: the validity error is gone, the export uses the fixed
geometry and the source layer is unchanged. Also the test plan of ``kaava_asetukset.yaml`` as a
general plan (21): its only gap is the Selvitysalue (T-26).

Then the tab *Geometria* of the panel Teemaprojekti's step 4 Tarkistus (part 4C-2; the dock's
view *Kaava aineistosta* until 0.13.1) with the broken plan as QGIS layers: the check runs
after the conversion, the list has the expected rows, the group *Ryhti-tarkistus* has the memory
layers, a row selects its feature, *Korjaa viennissä…* approves the recommended fix, the export's
report and summary carry the geometry, and the fix survives saving and opening the project.
No network, no API key.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import os  # noqa: E402
import tempfile  # noqa: E402

import qgis_smoke  # noqa: E402
import yaml  # noqa: E402
from qgis.core import QgsApplication  # noqa: E402
from qgis.PyQt.QtCore import QCoreApplication  # noqa: E402
from qgis_smoke import check  # noqa: E402

DATA = ROOT / "tests" / "data"


def load(settings_path: Path, plan_type: str | None = None):
    from kaavamaaraysavustaja.core import plan as plan_log
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    kb = KnowledgeBase.load()
    settings = plan_log.load_settings(settings_path)
    if plan_type:
        settings.plan["kaavalaji"] = plan_type
    project = plan_log.build(kb, settings, plan_log.read_sources(settings)).project
    return kb, project


def summary(issues) -> list[tuple]:
    return sorted((i.rule_id, i.layer or "", str(i.fid or "")) for i in issues)


def main() -> int:
    from kaavamaaraysavustaja.core import geometry
    from kaavamaaraysavustaja.exporters import ryhti_plan
    from kaavamaaraysavustaja.linking import geometry as qgis_geometry

    kb, project = load(DATA / "rikottu" / "kaava_rikottu_asetukset.yaml")
    expected = yaml.safe_load((DATA / "rikottu" / "odotetut.yaml").read_text(encoding="utf-8"))
    result = geometry.run_check(kb, project, qgis_geometry.run_checks)
    for issue in result.issues:
        print(f"  {issue.rule_id} {issue.target}: {issue.message}")
    wanted = sorted((e["saanto"], e.get("taso", ""), str(e.get("fid", ""))) for e in expected["virheet"])
    check(summary(result.issues) == wanted, f"odotetut virheet: {summary(result.issues)} != {wanted}")
    gaps = [i for i in result.issues if i.rule_id == "R-32"]
    check(any("SELVITYSALUE" in i.message for i in gaps), "aukon viesti nimeää selvitysalueen")
    check(
        any("2 kaavakohteena" in note for note in result.notes),
        f"moniosainen jaetaan viennissä: {result.notes}",
    )
    plan = ryhti_plan.plan_json(kb, project)
    check(len(plan["planObjects"]) == len(project.features) + 1, "moniosainen aluevaraus kahtena kohteena")

    # K-10: fix the bow tie, approve, check again
    invalid = next(i for i in result.issues if i.rule_id == "R-35")
    feature = next(f for f in project.features if f.key == invalid.key)
    source = feature.geometry
    fixed = qgis_geometry.fix_geometry(geometry.clean_geometry(source), feature.feature_type)
    proposal = geometry.fix_proposal(
        kb, project, feature.key, fixed, self_intersecting=geometry.is_self_intersection(invalid)
    )
    print(f"  korjaus: {proposal.text}")
    check(proposal.geometry is not None and proposal.parts_after == 2, "rusetti korjautuu kahdeksi osaksi")
    check(proposal.recommended, "korjaus tarjotaan hyväksyttäväksi (tyyppi sama, osia ei katoa)")
    geometry.approve_fixes(project, [proposal])
    again = geometry.run_check(kb, project, qgis_geometry.run_checks)
    check(not [i for i in again.issues if i.rule_id == "R-35"], "korjauksen jälkeen ei kelvollisuusvirhettä")
    check(feature.geometry == source, "lähdegeometria ei muuttunut")
    exported = ryhti_plan.plan_json(kb, project)["planObjects"]
    item = next(o for o in exported if o["planObjectKey"] == feature.key)
    check(
        item["geometry"]["geometry"] == geometry.clean_geometry(proposal.geometry), "vienti käyttää korjausta"
    )

    # The test plan as a general plan: only the Selvitysalue gap (T-26); as a phase plan no gaps
    kb, plan21 = load(DATA / "kaava_asetukset.yaml", "21")
    result21 = geometry.run_check(kb, plan21, qgis_geometry.run_checks)
    for issue in result21.issues:
        print(f"  21: {issue.rule_id} {issue.target}: {issue.message}")
    check([i.rule_id for i in result21.issues] == ["R-32"], "testikaava 21: vain selvitysalueen aukko")
    kb, plan22 = load(DATA / "kaava_asetukset.yaml")
    result22 = geometry.run_check(kb, plan22, qgis_geometry.run_checks)
    check(not result22.issues and not result22.cover_checked, "testikaava 22: ei virheitä, ei peittävyyttä")
    dock_tab(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="kma_geometria_")))
    print("OK: geometriatarkistukset")
    return 0


TYPES = {
    "rikottu_aluevaraukset": "aluevaraus",
    "rikottu_osa_alueet": "osa-alue",
    "rikottu_viivat": "viiva",
    "rikottu_pisteet": "piste",
}


def dock_tab(out: Path) -> None:
    """The broken plan: one line in Teemaprojekti (ADR-0032 P-a), the tab Geometria in Kaavan
    kokoaminen (part 4C-2)."""
    import shutil

    from qgis.core import QgsProject, QgsVectorLayer
    from qgis_plan_smoke import PlanIface

    from kaavamaaraysavustaja import classFactory
    from kaavamaaraysavustaja.core import geometry, panels
    from kaavamaaraysavustaja.core.model import ConversionProject

    out = out.resolve()
    data = out / "aineisto"
    data.mkdir(parents=True, exist_ok=True)
    os.environ["KMA_PALAUTUSKANSIO"] = str(out / "palautus")
    project = QgsProject.instance()
    for name in ["kaavarajaus", *TYPES]:
        shutil.copy(DATA / "rikottu" / f"{name}.gpkg", data / f"{name}.gpkg")
        layer = QgsVectorLayer(f"{data / f'{name}.gpkg'}|layername={name}", name, "ogr")
        check(layer.isValid(), f"taso {name} latautuu")
        project.addMapLayer(layer)
    iface = PlanIface()
    plugin = classFactory(iface)
    plugin.initGui()
    plugin.toggle_theme_panel(True)
    dock = plugin.theme_panel  # the panel Teemaprojekti (ADR-0029)
    dock.session.run_synchronously = True
    page = dock.page
    check(
        not hasattr(page, "check_tabs") and not hasattr(page, "geometry_table"),
        "Teemaprojekti: 4 Tarkistus on yksi näkymä ilman geometriaa",
    )
    page.refresh_layers()
    from kaavamaaraysavustaja.core import themes

    layers = {layer.name(): layer for layer in project.mapLayers().values()}
    roles = {layers[name].id(): themes.FEATURE_TYPE_ROLE[kind] for name, kind in TYPES.items()}
    roles[layers["kaavarajaus"].id()] = themes.BOUNDARY_ROLE
    page.new_theme("Rikottu", [layers[name] for name in ["kaavarajaus", *TYPES]], roles)
    page.gather()
    page.convert()
    if geometry.plan_type_value(dock.project) != "21":  # the form: Yleiskaava
        page.plan_type.setCurrentIndex(
            max(
                0,
                next(
                    n
                    for n in range(page.plan_type.count())
                    if str(page.plan_type.itemData(n)).endswith("/21")
                ),
            )
        )
        page.save_form()
        page.check_geometry()
    check(geometry.plan_type_value(dock.project) == "21", "kaavalaji yleiskaava (21)")
    result = page.geometry_check
    check(
        result is not None and result.count() == 7,
        f"muunnoksen jälkeen 7 virhettä ({result and result.count()})",
    )
    text = page.result.toPlainText()
    check("Geometriahavaintoja 5: kokoaja käsittelee ne." in text, f"yksi rivi geometriasta ({text[:200]})")
    check("geometria" not in page._readiness, "geometria ei ole valmiuslistassa")
    check(
        project.layerTreeRoot().findGroup("Ryhti-tarkistus") is None, "Teemaprojekti ei tee tarkistustasoja"
    )

    # The assembler: the same plan in the panel Kaavan kokoaminen
    page.save_project(out / "rikottu_projekti.kma.json")
    plugin.toggle_assembly_panel(True)
    plugin._connect()  # the callbacks are set on the next turn of the event loop
    dock = plugin.assembly_panel
    dock.session.run_synchronously = True
    page = dock.page
    check(page.from_open_theme_project(), f"Kokoa avoimesta teemaprojektista ({dock.status.text()})")
    check(
        [page.check_tabs.tabText(n) for n in range(page.check_tabs.count())]
        == ["Säännöt ja Syke", "Geometria", "Ryhti-JSON"],
        "Kaavan kokoamisen vaiheen 4 Tarkistus välilehdet",
    )
    check(page.geometry_check.count() == 7, f"kootussa kaavassa 7 virhettä ({page.geometry_check.count()})")
    rows = [
        tuple(page.geometry_table.item(n, c).text() for c in range(3))
        for n in range(page.geometry_table.rowCount())
    ]
    check(
        sorted(r[0] for r in rows)
        == sorted(
            ["(aluerajaus)"] * 2
            + [
                "rikottu_aluevaraukset/1",
                "rikottu_aluevaraukset/2",
                "rikottu_osa_alueet/1",
                "rikottu_pisteet/1",
                "rikottu_viivat/1",
            ]
        ),
        f"luettelon rivit ({[r[0] for r in rows]})",
    )
    check(
        all(r[2] == "avustaja" for r in rows)
        and page.geometry_table.item(0, 0).toolTip().startswith("virhe: "),
        "lähde avustaja, vakavuus vihjeessä",
    )
    group = project.layerTreeRoot().findGroup("Ryhti-tarkistus")
    names = sorted(layer.name() for layer in group.findLayers()) if group else []
    check(names == ["alueet", "pisteet", "viivat"], f"karttatasot ryhmässä Ryhti-tarkistus ({names})")
    over = next(n for n, r in enumerate(rows) if r[0] == "rikottu_aluevaraukset/1")
    page.geometry_table.selectRow(over)
    selected = project.mapLayersByName("rikottu_aluevaraukset")[0].selectedFeatureIds()
    check(
        selected == [1] and iface.canvas.extent is not None,
        f"rivi valitsee kohteen ja kohdistaa ({selected})",
    )
    gap = next(n for n, r in enumerate(rows) if r[0] == "(aluerajaus)")
    page.geometry_table.selectRow(gap)
    check(iface.canvas.extent is not None, "aukon rivi kohdistaa aukkoon")

    # Korjaa viennissä… (the dialog answered: the recommended ones)
    check(page.fix_button.isEnabled(), "Korjaa viennissä… käytössä (R-35)")
    page.ask_fixes = lambda proposals: [p for p in proposals if p.recommended]
    page.fix_geometries()
    fixes = dock.project.plan_source.geometry_fixes
    check(
        len(fixes) == 1 and page.geometry_check.count() == 6,
        f"korjaus hyväksytty, virheitä 6 ({page.geometry_check.count()})",
    )
    check(
        not any(i.rule_id == "R-35" for i in page.geometry_check.issues),
        "korjattu kohde tarkistettu uudelleen",
    )
    page.show_on_map.setChecked(False)
    check(project.layerTreeRoot().findGroup("Ryhti-tarkistus") is None, "tasot pois, kun ruutu tyhjennetään")
    page.show_on_map.setChecked(True)

    # 5 Vienti: the geometry in the summary and the report
    exports = out / "vienti"
    page.folder.setText(str(exports))
    page.stem.setText("rikottu")
    page.export()
    report = (exports / "rikottu_raportti.md").read_text(encoding="utf-8")
    check("## Geometria ja topologia" in report and "6 virhettä" in report, "raportissa geometria")
    check("korjattiin viennissä" in report, "raportti luettelee korjatun kohteen")
    html = page.result.toHtml()
    check("kma:geometria" in html and "virheitä 6" in html, "viennin yhteenvedossa geometria ja linkki")
    page._result_link(__import__("qgis.PyQt.QtCore", fromlist=["QUrl"]).QUrl("kma:geometria"))
    check(
        page.steps.currentIndex() == panels.STEP_ASSEMBLY_CHECKS and page.check_tabs.currentIndex() == 1,
        "linkki avaa välilehden Geometria",
    )

    # The fix survives saving, opening and a new conversion
    saved = out / "rikottu.kma.json"
    page.save_project(saved)
    page.reset()
    page.open_project(ConversionProject.load(saved))
    check(len(dock.project.plan_source.geometry_fixes) == 1, "avaus: korjaus tallessa")
    page.convert()
    check(
        len(dock.project.plan_source.geometry_fixes) == 1
        and not any(i.rule_id == "R-35" for i in page.geometry_check.issues),
        "uusi muunnos: korjaus käytössä",
    )
    qgis_smoke.show_offscreen(dock)
    page.show_geometry_step()
    QCoreApplication.processEvents()
    dock.grab().save(str(out / "geometria.png"))
    qgis_smoke.hide_offscreen(dock)
    plugin.unload()
    print(f"  Geometria-välilehti: {out}")


if __name__ == "__main__":
    QCoreApplication.setOrganizationName("KMA-savutesti")
    QCoreApplication.setApplicationName("KMA-savutesti")
    os.environ.setdefault("QGIS_AUTH_DB_DIR_PATH", tempfile.mkdtemp(prefix="kma_auth_"))
    qgis_smoke.offscreen_fonts_before_app()
    app = QgsApplication([], True)
    app.initQgis()
    qgis_smoke.offscreen_font(app)
    try:
        code = main()
    finally:
        app.exitQgis()
    sys.exit(code)
