"""Smoke test of merging theme projects (ADR-0028 part T3) in the panels Teemaprojekti and Kaavan
kokoaminen (ADR-0029; the dock until 0.13.1) with QGIS's own Python.

Run locally (OSGeo4W, not in CI)::

    $env:QT_QPA_PLATFORM="offscreen"
    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_merge_smoke.py work\\yhdistys_savu

The synthetic three-theme data (``tests/data/teemat/*.gpkg``) is copied to the output folder.
Two planners' theme projects are made in the panel Teemaprojekti: A (Kaupunkirakenne and
Viherverkko) and B (Liikennejärjestelmä, another plan number, and a user's version of a group A
has too). Each is converted and handed over; A is also exported as a theme extract. Then the
merger adds them in the panel Kaavan kokoaminen (the list and its states, the differences),
merges, checks the theme table (column *Teemaprojekti*), the card *Kaksi muunnosta samasta
kaavamääräyksestä* and that the export is the Ryhti JSON of the whole plan made in one project,
chooses B's conversion, updates the merge after B is saved again (*muuttunut*; the choice stays),
saves (relative paths), and opens the assembled plan without the layers (converted from the saved
objects and exported in another coordinate system). With ``KMA_SYKE=1`` the assembled plan is
also validated in Syke's test environment (the development key ``RYHTI_API_KEY`` from the user
environment; never printed).
"""

from __future__ import annotations

import copy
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
from qgis.core import QgsApplication, QgsProject  # noqa: E402
from qgis.PyQt.QtCore import QCoreApplication  # noqa: E402
from qgis_smoke import check  # noqa: E402
from qgis_themes_smoke import DATA, PREFIX, add_layers  # noqa: E402

PROJECTS = DATA / "projektit"
TAKE = {"tasot", "kaava", "ratkaisut", "kirjaintunnukset"}


def reset(page) -> None:
    """*Uusi* in a panel, unsaved changes dropped."""
    page.save_changes_answer = lambda text: "ala"
    page.new_project()
    del page.save_changes_answer


def theme_project(dock, page, layers, names, settings_file, srid, out, stem):
    """A planner's theme project in the panel Teemaprojekti: the themes, the settings, conversion."""
    for name in names:
        page.new_theme(name, [layer for key, layer in layers.items() if key.startswith(PREFIX[name])])
    page.import_settings(page.read_settings_file(settings_file), TAKE)
    page.settings.plan["srid"] = srid
    page.convert()
    check(dock.project is not None and dock.project.plan_source.theme_project, f"{stem}: muunnettu")
    return dock.project


def hand_over(page, path: Path) -> None:
    """*Tallenna ja luovuta…* to ``path`` (the dialogs answered)."""
    from kaavamaaraysavustaja.core import panels

    page.open_questions_answer = lambda text: "luovuta"
    page.ask_save = lambda **options: panels.SaveChoice(path)
    check(page.hand_over() == path, f"{path.name}: luovutettu")
    del page.ask_save


def run(out: Path) -> None:
    from qgis.core import Qgis
    from qgis_plan_smoke import PlanIface

    from kaavamaaraysavustaja import classFactory
    from kaavamaaraysavustaja.core import merge, panels, plan, workflow
    from kaavamaaraysavustaja.core import versions as versions_log
    from kaavamaaraysavustaja.exporters import ryhti_plan

    print(f"QGIS {Qgis.QGIS_VERSION}")
    out = out.resolve()
    if out.exists():
        shutil.rmtree(out)
    os.environ["KMA_PALAUTUSKANSIO"] = str(out / "palautus")
    layers = add_layers(DATA, out / "aineisto")
    yaml_settings = plan.load_settings(DATA / "teemat_asetukset.yaml")

    iface = PlanIface()
    plugin = classFactory(iface)
    plugin.initGui()
    plugin.toggle_theme_panel(True)
    dock = plugin.theme_panel  # the panel Teemaprojekti (ADR-0029)
    dock.session.run_synchronously = True
    page = dock.page
    kb = dock.kb
    page.refresh_layers()
    single = plan.build(kb, yaml_settings, plan.read_sources(yaml_settings)).project  # one project
    srid = single.plan.srid

    # -- planner A: Kaupunkirakenne and Viherverkko -----------------------------------------
    project_a = theme_project(
        dock,
        page,
        layers,
        ["Kaupunkirakenne", "Viherverkko"],
        PROJECTS / "projekti_a_asetukset.yaml",
        srid,
        out,
        "A",
    )
    exports = out / "vienti"
    path_a = out / "projekti_a.kma.json"
    hand_over(page, path_a)
    reset(page)

    # -- planner B: Liikennejärjestelmä, plan number 999, a user's version ---------------------
    project_b = theme_project(
        dock, page, layers, ["Liikennejärjestelmä"], PROJECTS / "projekti_b_asetukset.yaml", srid, out, "B"
    )
    keys_a = set(merge.unit_keys(project_a).values())
    keys_b = merge.unit_keys(project_b)
    unit = next(
        u
        for u in project_b.units
        if keys_b.get(u.id) in keys_a and keys_b[u.id][0] == "aluevaraus" and u.proposal
    )
    heading = unit.heading
    proposal = copy.deepcopy(unit.proposal)
    proposal.letter_code = "LX"
    dock.project.versions.append(
        versions_log.from_proposal(unit, proposal, assistant=unit.proposal, changes=["kirjaintunnus"])
    )
    page.convert()
    edited = next(u for u in dock.project.units if u.heading == heading and u.proposal)
    check(edited.proposal.letter_code == "LX", f"B: käyttäjän versio ryhmälle {heading}")
    path_b = out / "projekti_b.kma.json"
    hand_over(page, path_b)
    reset(page)

    # -- the merger: the panel Kaavan kokoaminen ---------------------------------------------------
    plugin.toggle_assembly_panel(True)
    plugin._connect()  # the callbacks are set on the next turn of the event loop
    assembly = plugin.assembly_panel
    assembly.session.run_synchronously = True
    apage = assembly.page
    check(apage.add_paths([path_a, path_b]) == 2, "1 Teemaprojektit: kaksi lisätty")
    table = apage.list_table
    rows = [table.item(n, 0).text() for n in range(table.rowCount())]
    check(rows == ["projekti_a.kma.json", "projekti_b.kma.json"], f"luettelo: tiedostot ({rows})")
    check(
        table.item(0, 1).text() == "Kaupunkirakenne, Viherverkko"
        and [r.state for r in apage.rows] == [panels.NEW, panels.NEW],
        f"luettelo: teemat ja tila uusi ({[r.state for r in apage.rows]})",
    )
    # Vie teeman Ryhti-JSON… of the selected theme project (ADR-0032 K-2 a)
    check(not apage.theme_json_button.isEnabled(), "Vie teeman Ryhti-JSON… vaatii valitun rivin")
    table.selectRow(0)
    check(apage.theme_json_button.isEnabled(), "valittu teemaprojekti voidaan viedä")
    before = path_a.read_bytes()
    apage.ask_theme_json_folder = lambda: ""
    apage.export_theme_json()
    check(not exports.exists(), "Peruuta ei vie mitään")
    apage.ask_theme_json_folder = lambda: str(exports)
    apage.export_theme_json()
    del apage.ask_theme_json_folder
    theme_stem = workflow.dated_stem("projekti_a_teema")  # today (ADR-0030 K-8 a)
    check(
        (exports / f"{theme_stem}.ryhti.json").exists()
        and f"{theme_stem}.ryhti.json" in apage.theme_json_result.text(),
        f"teeman Ryhti-JSON viety ({assembly.status.text()})",
    )
    report = (exports / f"{theme_stem}_raportti.md").read_text(encoding="utf-8")
    check("Teeman Ryhti-JSON" in report, "raportti kertoo teeman Ryhti-JSONista")
    check(path_a.read_bytes() == before, "vienti ei muuta teemaprojektia")
    check(
        "kaavanumero" in apage.check_notes.text() and "999" in apage.check_notes.text(),
        "luettelo: ero kaavanumerossa",
    )
    check(
        apage.merge_button.text() == "Yhdistä" and apage.merge_button.isEnabled(), "Yhdistä on käytettävissä"
    )
    apage.merge_listed()
    project = assembly.project
    check(project is not None and len(project.features) == 38, "yhdistetty: 38 kaavakohdetta")
    check([t.name for t in apage.themes] == list(PREFIX), "teemataulukossa kaikki teemat")
    owners = [apage.themes_table.item(n, 1).text() for n in range(3)]
    check(owners == ["projekti_a", "projekti_a", "projekti_b"], f"sarake Teemaprojekti ({owners})")
    check(apage.merge_button.text() == "Päivitä yhdistelmä", "Päivitä yhdistelmä näkyy")
    check([r.state for r in apage.rows] == [panels.CURRENT] * 2, "yhdistämisen jälkeen ajan tasalla")
    cards = [q for q, _ in apage.merge_card_groups]
    card = next((q for q in cards if heading in q.question), None)
    check(
        not apage.merge_cards.isHidden()
        and card is not None
        and card.question.startswith(merge.GROUP_QUESTION)
        and apage.steps.currentIndex() == panels.STEP_DIFFERENCES,
        f"2 Erot: kortti {merge.GROUP_QUESTION}",
    )
    check(card.recommendation == "projekti_a.kma.json" and card.answer is None, "oletus: pääteeman projekti")
    check("projekti_a.kma.json" in apage.general_info.text(), "3 Kaava: teemaprojektit")
    check(
        any("valitsematta" in n or "kortti" in n.lower() for n in panels.export_notes(apage.rows, project)),
        f"5 Vienti: valitsemattomat kortit ({panels.export_notes(apage.rows, project)})",
    )

    # The export: the whole plan as made in one project (K-20)
    check(apage.extract_note.isHidden(), "5 Vienti: koottu kaava ei ole teeman Ryhti-JSON")
    apage.folder.setText(str(exports))
    apage.srid.setCurrentIndex(apage.srid.findData(srid))
    apage.stem.setText("yhdistetty")
    apage.export()
    dock_json = json.loads((exports / "yhdistetty.ryhti.json").read_text(encoding="utf-8"))
    single_json = ryhti_plan.plan_json(kb, single)
    check(
        json.dumps(dock_json, sort_keys=True) == json.dumps(single_json, sort_keys=True),
        "kootun kaavan Ryhti-JSON on sama kuin yhden projektin kaavan",
    )
    check("ei virheitä" in assembly.status.text(), f"tarkistus: {assembly.status.text()}")
    check(apage.steps.currentIndex() == panels.STEP_EXPORT, "vienti näyttää vaiheen 5 Vienti")
    # 4 Tarkistus → Ryhti-JSON: the whole plan and one group (ADR-0032 part E)
    check(apage.json_view.toPlainText() == "", "Ryhti-JSON tehdään vasta, kun välilehti avataan")
    apage.check_tabs.setCurrentIndex(2)
    check(
        apage.json_view.toPlainText() == (exports / "yhdistetty.ryhti.json").read_text(encoding="utf-8"),
        "Ryhti-JSON: koko kaava on sama kuin viety tiedosto",
    )
    group = next(u for u in project.units if u.heading == heading and u.proposal)
    apage.json_scope.setCurrentIndex(apage.json_scope.findData(group.id))
    apage.show_json()
    check(
        json.loads(apage.json_view.toPlainText())["titleOfPlanRegulation"] == dict(group.proposal.title),
        "Ryhti-JSON: valittu ryhmä",
    )
    tabs = apage.review.detail_tabs
    check(
        [tabs.tabText(n).split(" (")[0] for n in range(tabs.count())] == ["Ehdotus", "Muokkaa"],
        "Korjaa kokoajana: ei Ryhti-JSON-välilehteä",
    )
    if os.environ.get("KMA_SYKE") == "1":
        apage.validate_syke()
        print(f"  Syke ({assembly.status.text()})")
        check(
            "Syke hyväksyi" in assembly.status.text(),
            f"Syke hyväksyi kootun kaavan ({assembly.status.text()})",
        )

    # The merger chooses B's conversion
    apage.answer_merge(card.id, "projekti_b.kma.json")
    unit = next(u for u in assembly.project.units if u.heading == heading and u.proposal)
    check(unit.proposal.letter_code == "LX", "valinta: B:n muunnos (käyttäjän versio)")
    answered = next(q for q, _ in apage.merge_card_groups if heading in q.question)
    check(answered.answer == "projekti_b.kma.json", "kortin tila: valintasi")
    check(any(d.kind == "KY" for d in assembly.session.decisions), "valinta päätöslokissa")

    # B saved again: muuttunut, and Päivitä yhdistelmä keeps the choice
    data = json.loads(path_b.read_text(encoding="utf-8"))
    data["provenance"][0]["at"] = "2026-12-16T12:00:00+00:00"
    path_b.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    apage.refresh_list()
    check(
        [r.state for r in apage.rows] == [panels.CURRENT, panels.CHANGED],
        f"B muuttunut ({[r.state for r in apage.rows]})",
    )
    check(
        any("projekti_b" in n for n in panels.export_notes(apage.rows, assembly.project)),
        "5 Vienti: muuttunut projekti mainitaan",
    )
    apage.merge_listed()  # Päivitä yhdistelmä
    unit = next(u for u in assembly.project.units if u.heading == heading and u.proposal)
    check(unit.proposal.letter_code == "LX", "päivitys: valinta säilyi")
    check([r.state for r in apage.rows] == [panels.CURRENT] * 2, "päivityksen jälkeen ajan tasalla")
    merged_json = ryhti_plan.plan_json(kb, assembly.project)

    # Save, and open on a computer without the layers
    saved = out / "yhdistetty.kma.json"
    apage.save_project(saved)
    stored = json.loads(saved.read_text(encoding="utf-8"))
    relative = [m.get("relative") for m in stored["plan_source"]["merged_from"]]
    check(relative == ["projekti_a.kma.json", "projekti_b.kma.json"], f"suhteelliset polut ({relative})")
    reset(apage)
    check(apage.project is None and not apage.entries, "Uusi tyhjentää kokoamisen")
    QgsProject.instance().clear()
    QCoreApplication.processEvents()
    (out / "aineisto").rename(out / "aineisto_pois")
    apage.open_path(saved)
    check(
        assembly.project is not None and len(assembly.project.features) == 38,
        "avaus ilman tasoja: 38 kaavakohdetta",
    )
    check("Koottu kaava avattu" in assembly.status.text(), f"avaus kertoo ({assembly.status.text()})")
    check(
        len(QgsProject.instance().mapLayers()) == 0,
        "kokoaminen ei lisää kaavasuunnittelijoiden tasoja kartalle",
    )
    apage.convert()
    check(
        json.dumps(ryhti_plan.plan_json(kb, assembly.project), sort_keys=True)
        == json.dumps(merged_json, sort_keys=True),
        "muunnos tallennetuista kohteista antaa saman kaavan",
    )
    other = next(c for c, _ in plan.export_srids(kb)[0] if c != srid)
    apage.srid.setCurrentIndex(apage.srid.findData(other))
    apage.stem.setText("yhdistetty_muu")
    apage.export()
    moved = json.loads((exports / "yhdistetty_muu.ryhti.json").read_text(encoding="utf-8"))
    check(other in json.dumps(moved.get("geographicalArea", {})), f"vienti ilman tasoja EPSG:{other}")
    check(apage.merge_button.text() == "Päivitä yhdistelmä", "avattu kokoaminen: Päivitä yhdistelmä")

    qgis_smoke.show_offscreen(assembly)
    for index in range(apage.steps.count()):
        apage.steps.setCurrentIndex(index)
        QCoreApplication.processEvents()
        assembly.grab().save(str(out / f"kokoaminen_{index + 1}.png"))
    check(assembly.width() <= 370, f"kapea paneeli ({assembly.width()} px)")
    qgis_smoke.hide_offscreen(assembly)
    plugin.unload()
    print(f"Yhdistämisen savutesti läpi. Tiedostot: {out}")


def main() -> int:
    QCoreApplication.setOrganizationName("KMA-savutesti")
    QCoreApplication.setApplicationName("KMA-savutesti")
    os.environ.setdefault("QGIS_AUTH_DB_DIR_PATH", tempfile.mkdtemp(prefix="kma_auth_"))
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="kma_yhdistys_"))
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
