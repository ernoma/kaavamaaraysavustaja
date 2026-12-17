"""Smoke test of the panel Teemaprojekti (ADR-0029 part R2) with QGIS's own Python.

Run locally (OSGeo4W, not in CI)::

    $env:QT_QPA_PLATFORM="offscreen"
    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_panels_smoke.py work\\paneelit_savu

The synthetic three-theme data (``tests/data/teemat/*.gpkg``) is copied to the output folder. The
toolbar opens the panel Teemaprojekti without the dock. Two planners' theme projects are made in
the panel only: A (Kaupunkirakenne and Viherverkko) and B (Liikennejärjestelmä). A is converted
and its theme extract (``Vie teemaote…``) is the same as the theme project made with the
settings file (``kma kaava``); the readiness row and its links, the plan information of the
checks (K-8), *Tarkista*, an interpretation question answered in the same panel and the handover
(the note, the readiness and the versions in the saved file, format 12). A plain save after a
change marks the handover changed. *Uusi* empties the panel; B gets a user's version on the tab
Kysymykset ja muokkaus and is handed over. The handed-over projects merge (``core/merge.py``),
A opens again with its handover, a merged plan is refused, the QGIS project gets the theme project
next to it, the dock opened later leaves that file to the panel, and the recovery file goes to
the panel's own folder. With ``KMA_SYKE=1`` A is also checked in Syke's test environment without
files (the development key ``RYHTI_API_KEY`` from the user environment; never printed).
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
from qgis.core import QgsApplication, QgsProject  # noqa: E402
from qgis.PyQt.QtCore import QCoreApplication, Qt  # noqa: E402
from qgis_smoke import check  # noqa: E402
from qgis_themes_smoke import DATA, PREFIX, add_layers  # noqa: E402

PROJECTS = DATA / "projektit"
TAKE = {"tasot", "kaava", "ratkaisut", "kirjaintunnukset"}
NOTE = "Viherverkon aluevaraustaso on mukana kansallisten teemojen vuoksi."


def canonical(data) -> str:
    return json.dumps(data, sort_keys=True, ensure_ascii=False)


def make_themes(page, layers, names, settings_file, srid) -> None:
    for name in names:
        page.new_theme(name, [layer for key, layer in layers.items() if key.startswith(PREFIX[name])])
    page.import_settings(page.read_settings_file(settings_file), TAKE)
    page.settings.plan["srid"] = srid


def items(page) -> dict:
    return {item.key: item for item in page.readiness_items()}


def answer_question(panel, page) -> None:
    """An interpretation question answered on the tab Kysymykset ja muokkaus of 3 Muunnos."""
    from qgis.PyQt.QtWidgets import QPushButton

    from kaavamaaraysavustaja.core import workflow

    review = panel.review
    page.review_button.click()
    check(
        page.steps.currentIndex() == 2 and page.conversion_tabs.currentWidget() is review,
        "Ratkaise kysymykset vie saman paneelin välilehdelle Kysymykset ja muokkaus",
    )
    before_count = workflow.open_question_count(panel.project)
    unit = next(u for u in panel.project.units if u.proposal and any(q.is_open for q in u.proposal.questions))
    question = next(q for q in unit.proposal.questions if q.is_open)
    row = next(
        n
        for n in range(review.units.count())
        if review.units.item(n).data(Qt.ItemDataRole.UserRole) == unit.id
    )
    review.units.setCurrentRow(row)
    qgis_smoke.select_question(panel, question.kind)
    chosen = question.recommendation or question.options[0].id
    button = next(b for b in review.option_group.buttons() if b.property("option_id") == chosen)
    button.setChecked(True)
    card = review.question.parentWidget()
    save = next(b for b in card.findChildren(QPushButton) if b.text() == "Tallenna ratkaisu")
    before = panel.project
    save.click()
    after = workflow.open_question_count(panel.project)
    check(
        panel.project is not before
        and after < before_count
        and "Ratkaisu tallennettu" in panel.status.text(),
        f"kysymys ratkaistu paneelissa: avoimia {before_count} → {after} ({panel.status.text()})",
    )
    check(any(d.unit_id == unit.id for d in panel.session.decisions), "ratkaisu paneelin istunnossa")


def run(out: Path) -> None:
    from qgis.core import Qgis
    from qgis_plan_smoke import PlanIface

    from kaavamaaraysavustaja import __version__, classFactory
    from kaavamaaraysavustaja.core import merge, panels, plan
    from kaavamaaraysavustaja.core.model import ConversionProject
    from kaavamaaraysavustaja.exporters import ryhti_plan
    from kaavamaaraysavustaja.plugin.theme_project_panel import TITLE

    print(f"QGIS {Qgis.QGIS_VERSION}")
    out = out.resolve()
    if out.exists():
        shutil.rmtree(out)
    os.environ["KMA_PALAUTUSKANSIO"] = str(out / "palautus")
    layers = add_layers(DATA, out / "aineisto")
    shared = out / "jaettu"  # the assembler's shared folder

    iface = PlanIface()
    plugin = classFactory(iface)
    plugin.initGui()
    check(
        iface.menu[:2] == ["Kaavamääräysavustaja", "Teemaprojekti"]
        and [a.text() for a in plugin.toolbar.actions()][:2] == ["Kaavamääräysavustaja", "Teemaprojekti"],
        f"työkalupalkissa ja valikossa Teemaprojekti ({iface.menu})",
    )
    plugin.theme_action.setChecked(True)
    panel = plugin.theme_panel
    check(
        panel is not None and plugin.dock is None and panel in iface.docks and panel.windowTitle() == TITLE,
        "Teemaprojekti avautuu omaksi paneelikseen ilman telakkaa",
    )
    panel.session.run_synchronously = True
    page = panel.page
    kb = panel.kb
    steps = [page.steps.tabText(n) for n in range(page.steps.count())]
    check(steps == list(panels.THEME_STEPS), f"vaiheet {steps}")
    check(
        page.merge_area.isHidden() and page.settings.source.theme_project,
        "ei yhdistämistä eikä rastia Teemaprojekti: projekti on aina teemaprojekti",
    )
    check("ei tallennettu" in page.title_row.text(), f"otsikkorivi ({page.title_row.text()})")
    check(
        page.readiness_row.text().count("kma:") == 2, f"valmius ennen muunnosta ({page.readiness_row.text()})"
    )

    # -- planner A: Kaupunkirakenne and Viherverkko -----------------------------------------------
    settings_a = plan.load_settings(PROJECTS / "projekti_a_asetukset.yaml")
    reference = plan.build(kb, settings_a, plan.read_sources(settings_a)).project  # as kma kaava
    srid = reference.plan.srid
    make_themes(
        page, layers, ["Kaupunkirakenne", "Viherverkko"], PROJECTS / "projekti_a_asetukset.yaml", srid
    )
    check("Kokoaja vahvistaa pääteeman" in page.main_text.text(), "pääteeman rivi: kokoaja vahvistaa")
    page.convert()
    project = panel.project
    check(
        project is not None and project.plan_source.theme_project and page.steps.currentIndex() == 2,
        "A: muunnettu teemaprojektina, vaihe 3 Muunnos",
    )
    check(page.conversion_tabs.currentIndex() == 0, "3 Muunnos: tulokset ensin")
    ready = items(page)
    check(
        ready["tallennettu"].mark == panels.WARN
        and ready["kysymykset"].mark == panels.WARN
        and ready["kansalliset"].mark == panels.OK
        and ready["tasot"].mark == panels.OK,
        f"A: valmius ({[i.line for i in ready.values()]})",
    )
    check("● tallentamaton" in page.title_row.text(), "otsikkorivi: tallentamaton")
    page._readiness_link("kma:geometria")
    check(
        page.steps.currentIndex() == panels.STEP_CHECKS and page.check_tabs.currentIndex() == 1,
        "valmiusrivin geometria vie tarkistuksen geometriaan",
    )
    page._readiness_link("kma:kysymykset")
    check(page.conversion_tabs.currentWidget() is panel.review, "valmiusrivin kysymykset vie kysymyksiin")

    # 4 Tarkistus: the plan information of the checks (K-8), Tarkista, the theme extract
    hidden = [
        w.isHidden() for w in (page.name, page.number, page.level, page.legal, page.scale, page.description)
    ]
    shown = [w.isHidden() for w in (page.plan_type, page.municipality, page.lifecycle)]
    check(all(hidden) and not any(shown), "tarkistuksen kaavatiedot: kaavalaji, kunta ja elinkaaren tila")
    page.validate()
    check(panel.status.text().startswith("Kaava tarkistettu"), f"Tarkista ({panel.status.text()})")
    check(not (out / "vienti").exists(), "Tarkista ei kirjoita tiedostoja")
    if os.environ.get("KMA_SYKE") == "1":
        page.validate_syke()
        print(f"  Syke ({panel.status.text()})")
        check(not (out / "vienti").exists(), "Tarkista Sykellä ei kirjoita tiedostoja")
        check(items(page)["syke"].mark == panels.OK, f"Syke hyväksyi teemaotteen ({panel.status.text()})")
    exports = out / "vienti"
    page.folder.setText(str(exports))
    page.srid.setCurrentIndex(page.srid.findData(srid))
    page.stem.setText("a")
    page.export()
    extract = exports / "a_teemaote.ryhti.json"
    check(extract.exists() and page.check_tabs.currentIndex() == 2, "Vie teemaote: a_teemaote")
    check(
        canonical(json.loads(extract.read_text(encoding="utf-8")))
        == canonical(ryhti_plan.plan_json(kb, reference)),
        "A: teemaote on sama kuin asetustiedoston teemaprojektin",
    )
    answer_question(panel, page)

    # 5 Luovutus
    page.handover_note.setPlainText(NOTE)
    path_a = shared / "projekti_a.kma.json"
    page.ask_handover_path = lambda: str(path_a)
    check(page.hand_over() == path_a and path_a.exists(), "Luovuta kokoajalle tallentaa jaettuun kansioon")
    saved = ConversionProject.load(path_a)
    handover = saved.plan_source.handover
    check(
        saved.format_version == 12
        and handover is not None
        and handover.note == NOTE
        and handover.tool_version == __version__
        and handover.knowledge_version == kb.version
        and handover.readiness[0] == "✔ Projekti on tallennettu."
        and not handover.changed_after,
        f"luovutus tiedostossa ({handover})",
    )
    check(
        "luovutettu" in page.title_row.text()
        and "projekti_a.kma.json" in page.title_row.text()
        and "tallentamaton" not in page.title_row.text()
        and "Muistiinpano: Viherverkon" in page.handover_info.text(),
        f"otsikkorivi ja vaihe 5 luovutuksen jälkeen ({page.title_row.text()})",
    )
    check(
        page.readiness_list.count() == 8
        and page.readiness_list.item(0).text() == "✔ Projekti on tallennettu.",
        "valmiuslista",
    )
    page.changed()
    page.save()
    check(
        ConversionProject.load(path_a).plan_source.handover.changed_after,
        "tallennus muutoksen jälkeen: muutettu",
    )
    check(
        "muutettu luovutuksen jälkeen" in page.title_row.text(), "otsikkorivi: muutettu luovutuksen jälkeen"
    )
    page.hand_over()
    check(not ConversionProject.load(path_a).plan_source.handover.changed_after, "uusi luovutus")

    # The QGIS project: the theme project next to it
    qgz = out / "kaava.qgz"
    QgsProject.instance().write(str(qgz))
    beside = out / "kaava.kma.json"
    check(
        beside.exists() and panels.project_role(ConversionProject.load(beside)) == panels.THEME_ROLE,
        "QGIS-projektin mukana kaava.kma.json",
    )

    # Recovery in the panel's own folder
    page.changed()
    recovered = page.write_recovery_now()
    check(
        recovered is not None and recovered.parent == out / "palautus" / "teemaprojekti",
        f"palautustiedosto paneelin kansioon ({recovered})",
    )

    # -- Uusi, planner B: Liikennejärjestelmä and a user's version ---------------------------------
    page.save_changes_answer = lambda text: "ala"
    check(page.new_project(), "Uusi")
    del page.save_changes_answer
    check(
        panel.project is None and not page.themes and "ei tallennettu" in page.title_row.text(),
        "Uusi tyhjentää paneelin",
    )
    make_themes(page, layers, ["Liikennejärjestelmä"], PROJECTS / "projekti_b_asetukset.yaml", srid)
    page.convert()
    review = panel.review
    unit = next(u for u in panel.project.units if u.proposal and u.proposal.letter_code and u.heading)
    heading = unit.heading
    page.show_review_tab()
    row = next(
        n
        for n in range(review.units.count())
        if review.units.item(n).data(Qt.ItemDataRole.UserRole) == unit.id
    )
    review.units.setCurrentRow(row)
    review.detail_tabs.setCurrentIndex(2)
    review.group_code.setText("LX")
    review._code_edited()
    review.save_edits()
    edited = next(u for u in panel.project.units if u.heading == heading and u.proposal)
    check(
        edited.proposal.letter_code == "LX" and panel.project.versions,
        f"B: ryhmää muokattu paneelissa ({heading} → LX)",
    )
    review.detail_tabs.setCurrentIndex(0)
    path_b = shared / "projekti_b.kma.json"
    page.ask_handover_path = lambda: str(path_b)
    check(page.hand_over() == path_b, "B luovutettu")

    # The handed-over projects merge (the assembly comes in part R3)
    result = merge.merge_projects(kb, merge.load_theme_projects([path_a, path_b]))
    check(
        len(result.project.features) == 38 and result.project.plan_source.handover is None,
        "luovutetut teemaprojektit yhdistyvät: 38 kaavakohdetta",
    )
    merged_path = out / "yhdistetty.kma.json"
    result.project.save(merged_path)

    # Open: A with its handover; a merged plan belongs to the assembly
    check(page.open_path(path_a), "A avautuu")
    check(
        page.handover_note.toPlainText() == NOTE and "luovutettu" in page.title_row.text(),
        "avattu A: muistiinpano ja luovutus",
    )
    check(
        items(page)["geometria"].mark == panels.WARN,
        "avattu A: geometriaa ei ole tarkistettu (ei B:n tarkistusta)",
    )
    check(not page.open_path(merged_path), "yhdistettyä kaavaa ei avata teemaprojektina")
    check("kaavan kokoaminen" in panel.session.last_notice, f"ilmoitus ({panel.session.last_notice})")

    # The dock opened later: the panel owns the file next to the QGIS project
    plugin.toggle_dock(True)
    check(
        plugin.dock is not None and not plugin.dock.plan_page.writes_sidecar,
        "telakka jättää kaava.kma.json paneelille",
    )

    qgis_smoke.show_offscreen(panel)
    for index in range(page.steps.count()):
        page.steps.setCurrentIndex(index)
        QCoreApplication.processEvents()
        panel.grab().save(str(out / f"teemaprojekti_{index + 1}.png"))
    check(panel.width() <= 370, f"kapea paneeli ({panel.width()} px)")
    qgis_smoke.hide_offscreen(panel)
    page.discard_changes()
    plugin.unload()
    check(plugin.theme_panel is None and plugin.dock is None, "unload poistaa paneelit")
    print(f"Paneelien savutesti läpi. Tiedostot: {out}")


def main() -> int:
    QCoreApplication.setOrganizationName("KMA-savutesti")
    QCoreApplication.setApplicationName("KMA-savutesti")
    os.environ.setdefault("QGIS_AUTH_DB_DIR_PATH", tempfile.mkdtemp(prefix="kma_auth_"))
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="kma_paneelit_"))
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
