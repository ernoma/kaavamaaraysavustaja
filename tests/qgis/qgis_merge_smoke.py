"""Smoke test of merging theme projects in the dock (ADR-0028 part T3) with QGIS's own Python.

Run locally (OSGeo4W, not in CI)::

    $env:QT_QPA_PLATFORM="offscreen"
    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_merge_smoke.py work\\yhdistys_savu

The synthetic three-theme data (``tests/data/teemat/*.gpkg``) is copied to the output folder.
Two planners' theme projects are made in the dock: A (Kaupunkirakenne and Viherverkko) and B
(Liikennejärjestelmä, another plan number, and a user's version of a group A has too). Each is
marked *Teemaprojekti*, converted, exported as a theme extract and saved. Then the merger opens
*Yhdistä teemaprojektit…*, merges, checks the theme table (column *Projekti*), the card *Kaksi
muunnosta samasta kaavamääräyksestä* and that the export is the Ryhti JSON of the whole plan made
in one project, chooses B's conversion, updates the merge after B is saved again (the choice
stays), saves, and opens the merged plan without the layers (converted from the saved objects
and exported in another coordinate system). With ``KMA_SYKE=1`` the merged plan is also validated
in Syke's test environment (the development key ``RYHTI_API_KEY`` from the user environment;
never printed).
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


def reset(dock, page) -> None:
    dock.confirm_reset = lambda: True
    page.save_changes_answer = lambda text: "ala"
    dock.reset_form()
    del page.save_changes_answer


def theme_project(dock, page, layers, names, settings_file, srid, out, stem):
    """A planner's theme project: the themes, the settings, *Teemaprojekti*, conversion."""
    for name in names:
        page.new_theme(name, [layer for key, layer in layers.items() if key.startswith(PREFIX[name])])
    page.import_settings(page.read_settings_file(settings_file), TAKE)
    page.set_theme_project(True)
    check(page.theme_project.isChecked(), f"{stem}: Teemaprojekti rastitettu")
    page.settings.plan["srid"] = srid
    page.convert()
    check(dock.project is not None and dock.project.plan_source.theme_project, f"{stem}: muunnettu")
    return dock.project


def run(out: Path) -> None:
    from qgis.core import Qgis
    from qgis_plan_smoke import PlanIface

    from kaavamaaraysavustaja import classFactory
    from kaavamaaraysavustaja.core import merge, plan
    from kaavamaaraysavustaja.core import versions as versions_log
    from kaavamaaraysavustaja.core.model import ConversionProject
    from kaavamaaraysavustaja.exporters import ryhti_plan
    from kaavamaaraysavustaja.plugin.merge_dialog import MergeDialog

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
    plugin.toggle_dock(True)
    dock = plugin.dock
    dock.run_synchronously = True
    page = dock.plan_page
    kb = dock.kb
    dock.tabs.setCurrentWidget(page)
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
    check(
        not page.extract_note.isHidden() and "teemaote" in page.extract_note.text(),
        "A: 6 Vienti kertoo teemaotteesta",
    )
    exports = out / "vienti"
    page.folder.setText(str(exports))
    page.srid.setCurrentIndex(page.srid.findData(srid))
    page.stem.setText("a")
    page.export()
    check((exports / "a_teemaote.ryhti.json").exists(), "A: teemaote viety nimellä a_teemaote")
    report = (exports / "a_teemaote_raportti.md").read_text(encoding="utf-8")
    check("Teemaote" in report, "A: raportti kertoo teemaotteesta")
    path_a = out / "projekti_a.kma.json"
    page.save_project(path_a)
    reset(dock, page)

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
    page.save_project(path_b)
    reset(dock, page)

    # -- the merger: Yhdistä teemaprojektit… -----------------------------------------------------
    dialog = MergeDialog(page.check_theme_projects, [path_a, path_b], str(out), page)
    rows = [dialog.table.item(n, 0).text() for n in range(dialog.table.rowCount())]
    check(rows == ["projekti_a.kma.json", "projekti_b.kma.json"], f"luettelo: tiedostot ({rows})")
    check(
        dialog.table.item(0, 1).text() == "Kaupunkirakenne, Viherverkko"
        and dialog.table.item(1, 2).text() != "",
        "luettelo: teemat ja ryhmät",
    )
    check(
        "kaavanumero" in dialog.notes.text() and "999" in dialog.notes.text(), "luettelo: ero kaavanumerossa"
    )
    check(dialog.buttons.buttons()[0].isEnabled(), "Yhdistä on käytettävissä")
    dialog.reject()
    page.merge_theme_projects(dialog.paths)
    project = dock.project
    check(project is not None and len(project.features) == 38, "yhdistetty: 38 kaavakohdetta")
    check([t.name for t in page.themes] == list(PREFIX), "teemataulukossa kaikki teemat")
    owner_column = page.theme_table.columnCount() - 1
    owners = [page.theme_table.cellWidget(n, owner_column).text() for n in range(3)]
    check(
        not page.theme_table.isColumnHidden(owner_column)
        and owners == ["projekti_a", "projekti_a", "projekti_b"],
        f"sarake Projekti ({owners})",
    )
    check(not page.update_merge_button.isHidden(), "Päivitä yhdistelmä näkyy")
    check(page.theme_project.isHidden(), "yhdistelmä ei ole teemaprojekti")
    cards = [q for q, _ in page.merge_card_groups]
    card = next((q for q in cards if heading in q.question), None)
    check(
        not page.merge_cards.isHidden()
        and card is not None
        and card.question.startswith(merge.GROUP_QUESTION),
        f"3 Muunnos: kortti {merge.GROUP_QUESTION}",
    )
    check(card.recommendation == "projekti_a.kma.json" and card.answer is None, "oletus: pääteeman projekti")
    check("projekti_a.kma.json" in page.general_info.text(), "4 Kaava: teemaprojektit")

    # The export: the whole plan as made in one project (K-20)
    check(page.extract_note.isHidden(), "6 Vienti: yhdistelmä ei ole teemaote")
    page.stem.setText("yhdistetty")
    page.export()
    dock_json = json.loads((exports / "yhdistetty.ryhti.json").read_text(encoding="utf-8"))
    single_json = ryhti_plan.plan_json(kb, single)
    check(
        json.dumps(dock_json, sort_keys=True) == json.dumps(single_json, sort_keys=True),
        "yhdistetyn kaavan Ryhti-JSON on sama kuin yhden projektin kaavan",
    )
    check("ei virheitä" in dock.status.text(), f"tarkistus: {dock.status.text()}")
    if os.environ.get("KMA_SYKE") == "1":
        page.syke.setChecked(True)
        page.validate()
        page.syke.setChecked(False)
        print(f"  Syke ({dock.status.text()})")
        check(
            "Syke hyväksyi" in dock.status.text(), f"Syke hyväksyi yhdistetyn kaavan ({dock.status.text()})"
        )

    # The merger chooses B's conversion
    page.answer_merge(card.id, "projekti_b.kma.json")
    unit = next(u for u in dock.project.units if u.heading == heading and u.proposal)
    check(unit.proposal.letter_code == "LX", "valinta: B:n muunnos (käyttäjän versio)")
    answered = next(q for q, _ in page.merge_card_groups if heading in q.question)
    check(answered.answer == "projekti_b.kma.json", "kortin tila: valintasi")
    check(any(d.kind == "KY" for d in dock.decisions), "valinta päätöslokissa")

    # B saved again: Päivitä yhdistelmä keeps the choice
    data = json.loads(path_b.read_text(encoding="utf-8"))
    data["provenance"][0]["at"] = "2026-12-16T12:00:00+00:00"
    path_b.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    page.show_themes()
    check(
        "projekti_b.kma.json" in page.merge_state.text(),
        f"muuttunut projekti näkyy ({page.merge_state.text()})",
    )
    page.update_merge()
    unit = next(u for u in dock.project.units if u.heading == heading and u.proposal)
    check(unit.proposal.letter_code == "LX", "päivitys: valinta säilyi")
    check("ennallaan" in page.merge_state.text(), "päivityksen jälkeen projektit ennallaan")
    merged_json = ryhti_plan.plan_json(kb, dock.project)

    # Save, and open on a computer without the layers
    saved = out / "yhdistetty.kma.json"
    page.save_project(saved)
    reset(dock, page)
    QgsProject.instance().clear()
    QCoreApplication.processEvents()
    (out / "aineisto").rename(out / "aineisto_pois")
    page.open_project(ConversionProject.load(saved), saved)
    check(
        dock.project is not None and len(dock.project.features) == 38, "avaus ilman tasoja: 38 kaavakohdetta"
    )
    check("tallennetuista kohteista" in dock.status.text(), f"avaus kertoo ({dock.status.text()})")
    page.convert()
    check(
        json.dumps(ryhti_plan.plan_json(kb, dock.project), sort_keys=True)
        == json.dumps(merged_json, sort_keys=True),
        "muunnos tallennetuista kohteista antaa saman kaavan",
    )
    other = next(c for c, _ in plan.export_srids(kb)[0] if c != srid)
    page.srid.setCurrentIndex(page.srid.findData(other))
    page.stem.setText("yhdistetty_muu")
    page.export()
    moved = json.loads((exports / "yhdistetty_muu.ryhti.json").read_text(encoding="utf-8"))
    check(other in json.dumps(moved.get("geographicalArea", {})), f"vienti ilman tasoja EPSG:{other}")
    check(not page.update_merge_button.isHidden(), "avattu yhdistelmä: Päivitä yhdistelmä näkyy")

    qgis_smoke.show_offscreen(dock)
    for index in (0, 2, 3, 5):
        page.steps.setCurrentIndex(index)
        QCoreApplication.processEvents()
        dock.grab().save(str(out / f"yhdistys_{index + 1}.png"))
    check(dock.width() <= 370, f"kapea telakka ({dock.width()} px)")
    qgis_smoke.hide_offscreen(dock)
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
