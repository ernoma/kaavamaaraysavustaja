"""Smoke test of the panels Teemaprojekti and Kaavan kokoaminen (ADR-0029 parts R2–R4) with
QGIS's own Python.

Run locally (OSGeo4W, not in CI)::

    $env:QT_QPA_PLATFORM="offscreen"
    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_panels_smoke.py work\\paneelit_savu

The synthetic three-theme data (``tests/data/teemat/*.gpkg``) is copied to the output folder. The
toolbar opens the panel Teemaprojekti without the dock. Two planners' theme projects are made in
the panel only: A (Kaupunkirakenne and Viherverkko) and B (Liikennejärjestelmä). A is converted
and its theme extract (``Vie teeman Ryhti-JSON…``) is the same as the theme project made with the
settings file (``kma kaava``); the readiness row and its links, the plan information of the
checks (K-8), *Tarkista*, an interpretation question answered in the same panel and the handover
(the note, the readiness and the versions in the saved file, format 12). A plain save after a
change marks the handover changed. *Uusi* empties the panel; B gets a user's version on the tab
Kysymykset ja muokkaus and is handed over. The panel Kaavan kokoaminen opens beside it (R3):
*Lisää kansiosta…* and the states of the list, merging (the Ryhti JSON the same as ``kma kaava
yhdista``), a card, the plan information, B changed and *Päivitä yhdistelmä* keeping the choices,
the QGIS project with both panels' files and relative paths, the assembly's recovery folder,
closing QGIS asking about each panel, *Kokoa avoimesta teemaprojektista*, an assembled plan
opened from the panel Teemaprojekti going to its own panel, and the templates' source. With
``KMA_SYKE=1`` A and the assembled plan are also checked in Syke's test environment without
files (the development key ``RYHTI_API_KEY`` from the user environment; never printed).

R4 last: two theme projects from the broken data (``tests/data/teemat/rikottu/``) are assembled,
the column Muistiinpano, *Palaute kaavasuunnittelijalle* and *Lähetä havainnot ja palaute…*
(ADR-0030 3.9) write each its file with the assembler's text and its own findings, and the panel
Teemaprojekti tells about it when opened, shows the text and the findings and selects a row's
features on the map.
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


def verbal_question_checks(panel, out) -> None:
    """ADR-0035 part B: a verbal regulation without a type is asked on the tab Ehdotus, the error's
    link opens the question, and the answer removes the error."""
    from qgis.PyQt.QtCore import QUrl

    from kaavamaaraysavustaja.core import verbal_question
    from kaavamaaraysavustaja.core.rules import RuleEngine

    review, tabs = panel.review, panel.review.detail_tabs
    kb, project = panel.session.kb, panel.project
    unit = next(
        u
        for u in project.units
        if u.proposal.kind == "kaavakohde" and [q for q in u.proposal.questions if q.is_open] == []
    )
    for regulation in unit.proposal.regulations:
        regulation.verbal_types = []
    verbal_question.settle(kb, unit)
    RuleEngine(kb).apply(unit, plan_level=project.meta.plan_level, mode=project.meta.mode)
    qgis_smoke.show_offscreen(panel)
    try:
        review.filter.setCurrentIndex(review.filter.findData("kysymys"))
        review.refresh_units()
        review.select_unit(unit.id)
        check(review.selected_unit() is unit, "suodatin Avoimet kysymykset näyttää myös virheellisen ryhmän")
        check("Korjaa →" in review.detail.toPlainText(), "virheessä linkki Korjaa →")
        review._fix_link(QUrl("kma:korjaa/kysymys/K18"))
        for _ in range(5):
            QCoreApplication.processEvents()
        picker = review.verbal_picker
        check(picker.isVisible() and tabs.currentIndex() == 0, "linkki avaa lajin kysymyksen Ehdotuksessa")
        check(picker.items.count() == 38 and picker.values() == [], "koodiston lajit, mitään ei valittu")
        check(not picker.field.visibleRegion().isEmpty(), "lajin hakukenttä näkyy matalassa paneelissa")
        picker.field.setText("liiken")
        shown = [i for i in picker._all() if not i.isHidden()]
        check(0 < len(shown) < 8, f"haku rajaa lajeja ({len(shown)})")
        panel.grab().save(str(out / "laji_kysymys.png"))
        for item in shown[:2]:
            item.setCheckState(Qt.CheckState.Checked)
        picker.field.clear()
        check(len(picker.values()) == 2, "useita lajeja voi valita")
        review._fix_link(QUrl("kma:korjaa/maarays/0"))
        check(tabs.currentIndex() == review.edit_tab, "linkki määräykseen avaa Muokkaa-välilehden")
        review._fix_link(QUrl("https://example.invalid/"))
        room = review.questions_area.viewport().width()
        check(review.questions_area.widget().width() <= room, "lajin kortti ei leikkaudu")
    finally:
        qgis_smoke.hide_offscreen(panel)
    review.filter.setCurrentIndex(0)
    tabs.setCurrentIndex(0)
    panel.session.rerun()  # the types back from the vocabulary


def top_box_checks(panel, out) -> None:
    """ADR-0036 part A: the top part collapses after a finished action, not after a cancelled one,
    its title has the file and the state, and the bottom has rows only when there is something."""
    page, box = panel.page, panel.page.top_box
    qgis_smoke.show_offscreen(panel)
    try:
        for _ in range(5):
            QCoreApplication.processEvents()
        check(
            all(box.isAncestorOf(w) for w in (page.open_button, page.save_button, page.readiness_row))
            and not box.isAncestorOf(page.steps),
            "työkalut ja valmius ovat yläosan laatikossa, vaiheet sen ulkopuolella",
        )
        check(not panel.session.task_row.isVisible(), "Keskeytä näkyy vain työn aikana")
        check(panel.session.unsaved.parentWidget() is None, "ei erillistä tallentamattomien riviä")
        box.setCollapsed(False)
        for _ in range(5):
            QCoreApplication.processEvents()
        width, before = panel.width(), page.steps.height()
        panel.grab().save(str(out / "ylaosa_auki.png"))
        page.ask_save = lambda **_: None  # cancelled
        page.save_as()
        check(not box.isCollapsed(), "peruttu tallennus ei sulje yläosaa")
        del page.ask_save
        page._readiness_link("kma:virheet")
        for _ in range(5):
            QCoreApplication.processEvents()
        after = page.steps.height()
        check(box.isCollapsed() and after > before + 60, f"valmiuslinkki sulkee yläosan ({before} → {after})")
        check(panel.width() == width, "paneeli ei levene")
        room = box.fontMetrics().horizontalAdvance(box.title())
        check(room <= box.width() and "tallentamaton" in box.title(), f"otsikko mahtuu ({box.title()})")
        panel.grab().save(str(out / "ylaosa_kiinni.png"))
        panel.session.status.setText("")
        check(not panel.session.status.isVisible(), "tyhjä tilarivi ei vie tilaa")
        panel.session.status.setText("Valmis.")
        check(panel.session.status.isVisible(), "viimeisin viesti näkyy")
    finally:
        qgis_smoke.hide_offscreen(panel)


def result_link_checks(panel, out) -> None:
    """ADR-0036 part B: an empty group is one row without its internal id, and *Korjaa →* opens
    the group from the results, also when the list's filter hides it."""
    import copy

    from qgis.PyQt.QtCore import QUrl

    from kaavamaaraysavustaja.core import workflow

    page, review, project = panel.page, panel.review, panel.project
    unit = next(u for u in project.units if sum(f.unit_id == u.id for f in project.features))
    kept = copy.deepcopy(unit.proposal)
    unit.proposal.regulations, unit.proposal.recommendations = [], []
    try:
        page._check_lines = None
        page.show_checks()
        text = page.checks.toPlainText()
        check(text.count("Ryhmä on tyhjä") == 1 and unit.id not in text, "tyhjä ryhmä kerran, ei u-tunnusta")
        page.checks.grab().save(str(out / "tulokset_virhe.png"))
        review.filter.setCurrentIndex(review.filter.findData("kysymys"))
        page.conversion_tabs.setCurrentIndex(0)
        page._check_link(QUrl(workflow.GroupLink(unit.id, workflow.FixTarget("ryhma")).link()))
        check(
            page.conversion_tabs.currentWidget() is review
            and review.selected_unit() is unit
            and review.detail_tabs.currentIndex() == review.edit_tab,
            "Tulosten Korjaa → avaa ryhmän",
        )
    finally:
        unit.proposal = kept
        page._check_lines = None
        page.show_checks()
        review.filter.setCurrentIndex(0)
        review.detail_tabs.setCurrentIndex(0)


def sub_area_checks(panel, out) -> None:
    """ADR-0036 parts C and D: the type of a sub-area is chosen freely and targeted at several uses;
    saving the answer does not read the layers again and tells how long it took."""
    import copy

    from qgis.PyQt.QtCore import Qt

    from kaavamaaraysavustaja.core import workflow
    from kaavamaaraysavustaja.linking import layers as qlayers

    page, review, heading = panel.page, panel.review, "KAUPAN KOKEILUALUE"
    kept, decisions = page.data, list(panel.session.decisions)
    reads, read = [], qlayers.read
    qlayers.read = lambda *a, **k: reads.append(1) or read(*a, **k)
    try:
        page.data = copy.deepcopy(kept)  # as if read from the layer
        feature = next(f for f in page.data.features if f.feature_type == "osa-alue")
        feature.title, feature.text, feature.letter_code = heading, "Alueelle saa sijoittaa kauppaa.", "km"
        page.convert(reread=False)
        check(not reads, "ratkaisun uudelleenajo käyttää luettuja kohteita")
        unit = next(u for u in panel.project.units if u.heading == heading)
        review.filter.setCurrentIndex(0)
        panel.session.show_questions()
        panel.session.select_unit(unit.id)
        qgis_smoke.select_question(panel, "K1")
        buttons = {b.property("option_id"): b for b in review.option_group.buttons()}
        check(
            list(buttons) == ["laji_osa_alueena", "osa_alue", workflow.OWN_CODE]
            and buttons["laji_osa_alueena"].isChecked(),
            f"osa-alueen lajin vaihtoehdot ({list(buttons)})",
        )
        qgis_smoke.show_offscreen(panel)
        width, picker = panel.width(), review.target_picker
        card = review.question.parentWidget()
        check(not picker.isVisible(), "suosituksessa ei ole kohdistusta")
        buttons["osa_alue"].setChecked(True)
        check(
            picker.isVisible()
            and not picker.box.isCollapsed()
            and picker.values() == ["vahittaiskaupanSuuryksikko"],
            f"kehittämisvyöhykkeen kohdistus on auki ja vastaava laji valittu ({picker.values()})",
        )
        buttons[workflow.OWN_CODE].setChecked(True)
        check(
            picker.box.isCollapsed() and not picker.values() and review.code_row.isVisible(),
            "oma laji: haku näkyy, kohdistus on suljettu ja tyhjä",
        )
        review.code_search.select("tyopaikkojenAlue")
        picker.box.setCollapsed(False)
        picker.field.setText("asumi")
        shown = [i for i in picker._all() if not i.isHidden()]
        check(0 < len(shown) < picker.items.count(), f"kohdistuksen haku rajaa ({len(shown)})")
        picker.field.clear()
        for item in picker._all():
            if item.data(Qt.ItemDataRole.UserRole) in ("asumisenAlue", "keskustatoimintojenAlue"):
                item.setCheckState(Qt.CheckState.Checked)
        for _ in range(5):
            QCoreApplication.processEvents()
        review.target_picker.grab().save(str(out / "osa_alue_kortti.png"))
        panel.grab().save(str(out / "osa_alue_paneeli.png"))
        check(panel.width() == width and picker.width() <= card.width(), "kortti ei levennä paneelia")
        review.save_decision()
        unit = next(u for u in panel.project.units if u.heading == heading)
        regulation = unit.proposal.regulations[0]
        infos = sorted(i.type.value for i in regulation.additional_infos)
        check(
            regulation.type.value == "tyopaikkojenAlue"
            and infos == ["kayttotarkoituskohdistus", "kayttotarkoituskohdistus", "osaAlue"],
            f"oma laji osa-alueena, kaksi kohdistusta ({regulation.type.value}, {infos})",
        )
        text = panel.status.text()
        check(text.startswith("Ratkaisu tallennettu (") and " s)" in text, f"tilarivi kertoo keston ({text})")
        check(not reads, "Tallenna ratkaisu ei lue tasoja uudelleen")
        review.filter.setCurrentIndex(0)
        panel.session.select_unit(unit.id)
        qgis_smoke.select_question(panel, "K1")
        check(
            set(picker.values()) == {"asumisenAlue", "keskustatoimintojenAlue"}
            and not picker.box.isCollapsed(),
            "tallennetut kohdistukset näkyvät kortilla",
        )
    finally:
        qlayers.read = read
        qgis_smoke.hide_offscreen(panel)
        panel.session.decisions = decisions
        page.convert()
    check(all(u.heading != heading for u in panel.project.units), "Muunna lukee tasot uudelleen")


def background_save_checks(panel, path_a, out) -> None:
    """ADR-0037 part E: the handover is written in a real background task; a change made meanwhile
    stays unsaved, closing waits, and an error leaves the project not handed over."""
    import time

    from kaavamaaraysavustaja.core import panels, recovery
    from kaavamaaraysavustaja.core.model import ConversionProject

    page, session = panel.page, panel.session
    write = recovery.save_project

    def slow(project, path):
        time.sleep(0.6)
        return write(project, path)

    page.show_handover_step()
    qgis_smoke.show_offscreen(panel)
    session.run_synchronously = False
    recovery.save_project = slow
    try:
        check(page.hand_over_to(panels.SaveChoice(path_a, asked=True)) == path_a, "luovutus alkoi")
        QCoreApplication.processEvents()
        check(
            page.saving
            and page.handover_busy.isVisible()
            and not page.handover_button.isVisible()
            and not page.save_button.isEnabled(),
            "Tallennetaan luovutusta… painikkeen paikalla, painikkeet pois käytöstä",
        )
        page.handover_busy.parentWidget().grab().save(str(out / "luovutus_kaynnissa.png"))
        page.changed()  # the user goes on working
        check(page.wait_for_saving(10), "sulkeminen odottaa tallennuksen")
        QCoreApplication.processEvents()
        text = page.handover_result.text()
        check(
            page.handover_button.isVisible()
            and "✔ Luovutettu kokoajalle: projekti_a.kma.json" in text
            and page.save_button.isEnabled(),
            f"lopputulos samassa kohdassa ({text})",
        )
        check(page.tracker.has_unsaved, "tallennuksen aikana tehty muutos jää tallentamattomaksi")
        page.handover_result.parentWidget().grab().save(str(out / "luovutus_valmis.png"))
        page.save(background=True)
        check(page.saving and page.ask_save_changes() and not page.tracker.has_unsaved, "Tallenna taustalla")
        saved = ConversionProject.load(path_a).plan_source.handover
        check(saved.changed_after, "taustatallennus kirjaa muutoksen luovutuksen jälkeen")

        def broken(_project, _path):
            raise OSError("verkkolevy ei vastaa")

        before = page.settings.source.handover
        recovery.save_project = broken
        page.hand_over_to(panels.SaveChoice(path_a, asked=True))
        page.wait_for_saving(10)
        check(
            "ei luovutettu" in page.handover_result.text()
            and "verkkolevy" in page.handover_result.text()
            and page.settings.source.handover is before
            and page.handover_button.isVisible(),
            f"virhe kerrotaan, ei luovutettu ({page.handover_result.text()})",
        )
    finally:
        recovery.save_project = write
        session.run_synchronously = True
        qgis_smoke.hide_offscreen(panel)
    page.hand_over()  # as before these checks


def next_step_checks(panel, out) -> None:
    """ADR-0037 parts A–C: the open questions among the results, the buttons to the next step, the
    parts that collapse and unsaved changes that are asked about and never vanish."""
    from qgis.PyQt.QtCore import QUrl

    from kaavamaaraysavustaja.core import editor, panels, plan, search, workflow

    page, review, tabs = panel.page, panel.review, panel.review.detail_tabs
    session = panel.session

    def settle() -> None:
        for _ in range(6):
            QCoreApplication.processEvents()

    qgis_smoke.show_offscreen(panel)
    try:
        # A: the results
        count = workflow.open_question_count(panel.project)
        text = page.checks.toPlainText()
        check(count and f"Avoimet tulkintakysymykset ({count})" in text, "tuloksissa avoimet kysymykset")
        check(f"Ratkaise {count} " in page.review_button.text(), f"painike ({page.review_button.text()})")
        page.show_conversion_step()
        settle()
        page.checks.grab().save(str(out / "tulokset_kysymykset.png"))
        unit = next(u for u in panel.project.units if u.proposal.open_questions())
        asked = workflow.ordered_questions(unit.proposal.questions)[0]
        link = workflow.GroupLink(unit.id, workflow.FixTarget("kysymys", question=asked.kind)).link()
        page._check_link(QUrl(link))
        settle()
        check(
            review.selected_unit() is unit and review.current_question()[1].id == asked.id,
            "Ratkaise → avaa ryhmän kysymyksen",
        )
        # C: the parts that collapse
        review.filter.setCurrentIndex(0)
        settle()
        total = len(panel.project.units)
        check(review.units_box.title() == f"Kaavamääräysryhmät ({total})", review.units_box.title())
        check(review.detail_box.title().startswith("Valittu "), review.detail_box.title())
        width, before = panel.width(), review.questions_area.height()
        opened = (review.units_box.height(), review.detail_box.height())
        panel.grab().save(str(out / "laatikot_auki.png"))
        review.units_box.setCollapsed(True)
        review.detail_box.setCollapsed(True)
        settle()
        after = review.questions_area.height()
        check(after > before + 80, f"suljetut laatikot antavat tilan kysymykselle ({before} → {after})")
        k5 = next((u for u in panel.project.units for q in u.proposal.questions if q.kind == "K5"), None)
        if k5 is not None:
            session.select_unit(k5.id)
            qgis_smoke.select_question(panel, "K5")
            for button in review.option_group.buttons():
                if button.property("option_id") == workflow.OWN_CODE:
                    button.setChecked(True)
            review.code_search.field.setText("puisto")
            review.code_search.refresh()
            settle()
            results = review.code_search.results
            check(results.height() >= 170 and results.isVisible(), f"tuloslista {results.height()} px")
            panel.grab().save(str(out / "haku_laatikot_kiinni.png"))
            results.setCurrentRow(1)
            level = search.hierarchy(session.kb, "puisto", session.review.code_search._source[2])[0]
            review.code_search._follow(QUrl(search.BRANCH + level.value))
            settle()
            check(results.item(0).text().startswith("← Takaisin"), f"haara {level.name}")
            panel.grab().save(str(out / "haku_haara.png"))
            review.code_search.toggle(search.BACK)
            room = review.questions_area.viewport().height()
            check(results.height() <= max(170, room), "tuloslista mahtuu näkymään")
        check(review.units_box.isCollapsed(), "ryhmän vaihto ei avaa laatikkoa")
        review.units_box.setCollapsed(False)
        review.detail_box.setCollapsed(False)
        settle()
        again = (review.units_box.height(), review.detail_box.height())
        check(
            all(abs(a - b) < 40 for a, b in zip(opened, again, strict=True)),
            f"korkeus palaa ({opened} → {again})",
        )
        check(panel.width() == width, "paneeli ei levene")
        # B: the next steps
        page.show_review_tab()
        tabs.setCurrentIndex(0)
        review.to_edit.button.click()
        settle()
        check(tabs.currentIndex() == review.edit_tab, "Siirry Muokkaa-välilehdelle")
        check(
            review.next_step.isVisible() and str(count) in review.next_step.note.text(),
            f"Muokkaa: painike ja avoimet kysymykset ({review.next_step.note.text()})",
        )
        panel.grab().save(str(out / "muokkaa_seuraava.png"))
        groups = [u for u in panel.project.units if u.proposal.kind == "kaavakohde"]
        first, second = groups[0], groups[1]
        kept_versions, kept_codes = list(panel.project.versions), dict(page.settings.letter_codes)

        def edit(unit, name):
            draft = editor.start(panel.project, unit)
            editor.set_title(draft, name)
            session.drafts[unit.id] = draft

        edit(first, "KOKEILU YKSI")
        page.convert(reread=False)
        check(
            [u.id for u in editor.unsaved(panel.project, session.drafts)] == [first.id],
            "uusi muunnos ei hävitä tallentamattomia muokkauksia",
        )
        asked_texts, answers = [], ["peruuta", "hylkaa"]
        review.unsaved_edits_answer = lambda text: asked_texts.append(text) or answers.pop(0)
        page.show_review_tab()
        review.next_step.button.click()
        check(page.steps.currentIndex() == panels.STEP_CONVERSION and session.drafts, "Peruuta: ei siirrytä")
        check("tallentamattomia" in asked_texts[0], "kysymys kertoo ryhmät")
        review.next_step.button.click()
        check(
            page.steps.currentIndex() == panels.STEP_CHECKS
            and not editor.unsaved(panel.project, session.drafts),
            "Hylkää: vaihe 4",
        )
        edit(panel.project.unit(first.id), "KOKEILU YKSI")
        edit(panel.project.unit(second.id), "KOKEILU KAKSI")
        answers.append("tallenna")
        page.show_review_tab()
        review.next_step.button.click()
        titles = [plan.html_text.one_line(u.proposal.title.get("fin", "")) for u in panel.project.units]
        check(
            page.steps.currentIndex() == panels.STEP_CHECKS
            and {"KOKEILU YKSI", "KOKEILU KAKSI"} <= set(titles)
            and not editor.unsaved(panel.project, session.drafts),
            "Tallenna: molemmat ryhmät tallennettu ja vaihe 4 auki",
        )
        settle()
        check(page.to_handover.isVisible(), "4 Tarkistus: painike näkyy")
        panel.grab().save(str(out / "tarkistus_seuraava.png"))
        page.to_handover.button.click()
        check(page.steps.currentIndex() == panels.STEP_HANDOVER, "Siirry vaiheeseen 5 Luovutus")
        panel.project.versions = kept_versions
        page.settings.letter_codes.clear()
        page.settings.letter_codes.update(kept_codes)
    finally:
        review.__dict__.pop("unsaved_edits_answer", None)
        qgis_smoke.hide_offscreen(panel)
        session.drafts = {}
        page.convert()
        review.filter.setCurrentIndex(0)
        tabs.setCurrentIndex(0)


def selection_checks(panel, out) -> None:
    """ADR-0035 part A: the user's choice of a group opens the tab Ehdotus from the top, the tool's
    own choice does not; the heading of the questions stays; an unsaved type marks Muokkaa."""
    from qgis.PyQt.QtCore import QCoreApplication, Qt
    from qgis.PyQt.QtTest import QTest

    review, tabs = panel.review, panel.review.detail_tabs
    qgis_smoke.show_offscreen(panel)
    try:
        for _ in range(5):
            QCoreApplication.processEvents()
        bar = review.questions_area.verticalScrollBar()
        review.units.setCurrentRow(0)
        tabs.setCurrentIndex(review.edit_tab)
        review.units.setCurrentRow(1)
        check(tabs.currentIndex() == review.edit_tab, "työkalun valinta ei vaihda välilehteä")
        place = review.units.visualItemRect(review.units.item(0)).center()
        QTest.mouseClick(
            review.units.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, place
        )
        check(tabs.currentIndex() == 0, "ryhmän valinta hiirellä avaa Ehdotus-välilehden")
        QCoreApplication.processEvents()
        bar.setValue(bar.maximum())
        scrolled = bar.value()
        tabs.setCurrentIndex(review.edit_tab)
        QTest.keyClick(review.units, Qt.Key.Key_Down)
        check(tabs.currentIndex() == 0 and review.units.currentRow() == 1, "nuolinäppäin avaa Ehdotuksen")
        check(scrolled > 0 and bar.value() == 0, f"kysymysten näkymä palaa yläreunaan ({scrolled} -> 0)")
        check(
            not review.questions_area.isAncestorOf(review.question),
            "otsikko ja kysymysten lista pysyvät paikallaan",
        )
        row = next(
            n
            for n, u in enumerate(panel.project.units)
            if u.proposal.kind == "kaavakohde" and any(r.verbal_types for r in u.proposal.regulations)
        )
        review.filter.setCurrentIndex(0)
        review.units.setCurrentRow(row)
        unit = review.selected_unit()
        tabs.setCurrentIndex(review.edit_tab)
        card = next(c for c in review.card_widgets if c.card.verbal)
        have = {code for code, _name in card.card.verbal_classes}
        combo = card.verbal_search
        code = next(combo.itemData(i) for i in range(combo.count()) if combo.itemData(i) not in have)
        qgis_smoke.pick_verbal(card, code)
        check(
            review.save_edit_button.isEnabled() and tabs.tabText(review.edit_tab) == "Muokkaa *",
            "valittu laji lisätään heti: Tallenna muutokset käytössä ja välilehdessä tähti",
        )
        draft = panel.session.drafts[unit.id]
        kinds = [v.value for r in draft.proposal.regulations for v in r.verbal_types]
        check(kinds.count(code) == 1, "laji lisätään yhden kerran")
        panel.grab().save(str(out / "muokkaa_laji_heti.png"))
        room = review.edit_page.parentWidget().width()
        check(
            review.edit_page.width() <= room, f"Muokkaa ei leikkaudu ({review.edit_page.width()} / {room} px)"
        )
        review.cancel_edits()
        check(tabs.tabText(review.edit_tab) == "Muokkaa", "peruttu: ei tähteä")
        tabs.setCurrentIndex(0)
        QCoreApplication.processEvents()
        panel.grab().save(str(out / "ehdotus_otsikot.png"))
        check(panel.width() <= 370, f"kapea paneeli ei levene ({panel.width()} px)")
    finally:
        qgis_smoke.hide_offscreen(panel)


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


def broken_settings(folder: Path, name: str, themes: list[str]) -> Path:
    """A theme project's settings from the broken data's settings: only ``themes``."""
    import yaml

    data = yaml.safe_load((DATA / "rikottu" / "teemat_rikottu_asetukset.yaml").read_text(encoding="utf-8"))
    data["teemaprojekti"] = True
    data["teemat"] = [t for t in data["teemat"] if t["nimi"] in themes]
    for theme in data["teemat"]:
        for layer in theme["tasot"]:
            layer["tiedosto"] = str(folder / layer["tiedosto"])
    path = folder / f"{name}_asetukset.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def broken_feedback(plugin, out: Path, srid: int) -> None:
    """R4 with the broken data: A (Kaupunkirakenne) and B (Viherverkko and Liikennejärjestelmä)
    assembled; *Lähetä havainnot ja palaute…* gives each its findings: the Viherverkko copies with
    another text and 2 cm aside are not copies in the merged plan but overlapping area
    reservations (R-33), to both with each one's own features; the copy outside the boundary
    (R-34) to B only. The boundary comparison (K-6) needs the boundary layers and is made in the
    panel Teemaprojekti, not in the assembly. The panel Teemaprojekti shows A's feedback (the
    assembler's text and the findings) and selects its features on the map."""
    from kaavamaaraysavustaja.core import panels
    from kaavamaaraysavustaja.core.model import ConversionProject

    panel, assembly = plugin.theme_panel, plugin.assembly_panel
    page, apage = panel.page, assembly.page
    page.discard_changes()
    apage.discard_changes()
    QgsProject.instance().clear()
    QCoreApplication.processEvents()
    folder = out / "rikottu"
    layers = add_layers(DATA / "rikottu", folder)
    shared = out / "rikottu_jaettu"
    paths = {}
    for name, themes in (("a", ["Kaupunkirakenne"]), ("b", ["Viherverkko", "Liikennejärjestelmä"])):
        page.save_changes_answer = lambda text: "ala"
        page.new_project()
        del page.save_changes_answer
        make_themes(page, layers, themes, broken_settings(folder, name, themes), srid)
        page.convert()
        path = shared / f"projekti_{name}.kma.json"
        page.open_questions_answer = lambda text: "luovuta"
        page.ask_save = lambda path=path, **options: panels.SaveChoice(path)
        check(page.hand_over() == path, f"rikottu {name.upper()} luovutettu")
        paths[name] = path
    del page.ask_save
    check(
        "ei ole palautetta" in page.feedback_info.text()
        and page.feedback_list.isHidden()
        and page.message_box.isHidden(),
        "ei palautetta ennen kokoamista",
    )

    apage.save_changes_answer = lambda text: "ala"
    apage.new_project()
    del apage.save_changes_answer
    apage.add_paths([paths["a"], paths["b"]])
    check(
        apage.merge_listed() and apage.geometry_check is not None,
        "rikottu: yhdistetty ja geometria tarkistettu",
    )
    column = apage.geometry_table.horizontalHeaderItem(3).text()
    owners = [
        apage.geometry_table.item(n, 3).text()
        for n in range(apage.geometry_table.rowCount())
        if apage.geometry_table.item(n, 3) is not None
    ]
    check(
        column == "Teemaprojekti"
        and not apage.geometry_table.isColumnHidden(3)
        and any("projekti_a.kma.json" in o and "projekti_b.kma.json" in o for o in owners),
        f"geometriassa sarake Teemaprojekti ({sorted(set(owners))})",
    )
    check(not hasattr(page, "geometry_table"), "teemaprojektin paneelissa ei geometrian luetteloa")
    # 1 Teemaprojektit: the column Muistiinpano, the note in full and the feedback to A's planner
    notes = [apage.list_table.item(n, 5).text() for n in range(apage.list_table.rowCount())]
    check(
        apage.list_table.horizontalHeaderItem(5).text() == "Muistiinpano"
        and notes == ["ei muistiinpanoa"] * 2,
        f"sarake Muistiinpano ({notes})",
    )
    apage.list_table.selectRow(0)
    check(
        "ei kirjoittanut muistiinpanoa" in apage.note_view.text() and apage.message_field.isEnabled(),
        f"valittu rivi: muistiinpano ja palautekenttä ({apage.note_view.text()})",
    )
    message = "Tarkista Kaupunkirakenteen aluevaraus, joka on Viherverkon päällä."
    apage.message_field.setPlainText(message)
    check(apage.tracker.has_unsaved, "palauteluonnos on kootun kaavan muutos")
    apage.list_table.selectRow(1)
    check(apage.message_field.toPlainText() == "", "B:n palautekenttä on oma")
    asked = []
    apage.confirm_feedback = lambda question: asked.append(question) or True
    apage.send_feedback()
    written = {name: panels.read_feedback(path)[0] for name, path in paths.items()}
    check(
        all(written.values())
        and "Havainnot ja palaute lähetetty" in assembly.status.text()
        and written["a"].message == message
        and written["b"].message == ""
        and panels.feedback_path(paths["a"]).name == "projekti_a.kokoajalta.json",
        f"Lähetä havainnot ja palaute…: kaksi tiedostoa, A:lle palaute ({assembly.status.text()})",
    )
    check(
        len(asked) == 1
        and f"projekti_a.kma.json: havainnot {panels.feedback_count_text(written['a'])}; palaute: {message}"
        in asked[0]
        and "korvaa aiemman" not in asked[0],
        "ennen lähetystä näytetään havaintojen määrä ja palaute",
    )
    for name, fb in written.items():
        print(f"  palaute {name}: " + "; ".join(f"{i.kind} {i.rule_id} {i.theme}" for i in fb.items))
    rules = {name: {i.rule_id for i in fb.items} for name, fb in written.items()}
    overlap = {name: [i for i in fb.items if i.rule_id == "R-33"] for name, fb in written.items()}
    check(
        overlap["a"]
        and overlap["b"]
        and all(t.theme == "Kaupunkirakenne" for i in overlap["a"] for t in i.features)
        and all(t.theme == "Viherverkko" for i in overlap["b"] for t in i.features)
        and "R-34" in rules["b"]
        and "R-34" not in rules["a"],
        f"havainnot oikeille projekteille: päällekkäisyys molemmille, R-34 B:lle ({rules})",
    )
    check(
        not any(i.kind == "korjaus" for fb in written.values() for i in fb.items),
        "projektien omat ratkaisut eivät ole kokoajan korjauksia",
    )
    apage.confirm_feedback = lambda question: asked.append(question) and False
    apage.send_feedback()
    check(
        len(asked) == 2
        and asked[1].count("(korvaa aiemman)") == 2
        and panels.read_feedback(paths["a"])[0] == written["a"],
        "uusi lähetys kertoo korvattavat; Ei ei kirjoita",
    )
    del apage.confirm_feedback
    # the draft is saved with the assembled plan (format 15), no file of its own
    plan_file = out / "rikottu_koottu.kma.json"
    check(apage.save_project(plan_file) == plan_file, "koottu kaava tallennettu")
    stored = ConversionProject.load(plan_file).plan_source.merged_from
    check(
        [m.message for m in stored] == [message, ""],
        "luonnos kootun kaavan tiedostossa",
    )
    apage.messages = {}
    check(apage.open_path(plan_file), "koottu kaava avattu uudelleen")
    apage.list_table.selectRow(0)
    check(apage.message_field.toPlainText() == message, "luonnos palautuu avattaessa")

    # The panel Teemaprojekti: A's feedback, a row selects its features on the map
    page.save_changes_answer = lambda text: "ala"
    check(page.open_path(paths["a"]), "rikottu A avautuu")
    del page.save_changes_answer
    check(
        panel.session.last_notice.startswith("Kokoajalta on palaute ja havainnot:"),
        f"avattaessa ilmoitus kokoajan palautteesta ({panel.session.last_notice})",
    )
    check(
        not page.message_box.isHidden() and message in page.message_text.text(),
        f"5 Luovutus: Palaute kokoajalta näkyvästi ({page.message_text.text()[:60]})",
    )
    rows = page.feedback_rows
    check(
        rows
        and page.feedback_list.count() == len(rows)
        and not page.feedback_list.isHidden()
        and "nykyistä luovutustasi" in page.feedback_info.text(),
        f"Havainnot kokoajan työkalusta: {len(rows)} riviä ({page.feedback_info.text()[:80]})",
    )
    page.refresh_status()
    found = next((i for i in page.readiness_items() if i.key == "palaute"), None)
    check(found is not None, f"valmiuslistassa kohta palaute ({found.text if found else '-'})")
    overlap = next(r for r in rows if written["a"].items[r.index].rule_id == "R-33" and r.selection)
    for layer in page.layer_map().values():
        layer.removeSelection()
    page.feedback_list.setCurrentRow(rows.index(overlap))
    selected = sum(layer.selectedFeatureCount() for layer in page.layer_map().values())
    check(
        selected >= 1 and not overlap.missing,
        f"palauterivin valinta valitsee kohteet kartalla ({selected})",
    )
    page.discard_changes()
    apage.discard_changes()


def run(out: Path) -> None:
    from qgis.core import Qgis
    from qgis_plan_smoke import PlanIface

    from kaavamaaraysavustaja import __version__, classFactory, cli
    from kaavamaaraysavustaja.core import panels, plan, recovery, workflow
    from kaavamaaraysavustaja.core.model import ConversionProject
    from kaavamaaraysavustaja.exporters import ryhti_plan
    from kaavamaaraysavustaja.plugin.assembly_panel import TITLE as ASSEMBLY_TITLE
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
        iface.menu[:3] == ["Tekstimuunnos", "Teemaprojekti", "Kaavan kokoaminen"]
        and [a.text() for a in plugin.toolbar.actions()][:3]
        == ["Tekstimuunnos", "Teemaprojekti", "Kaavan kokoaminen"],
        f"työkalupalkissa ja valikossa Teemaprojekti ja Kaavan kokoaminen ({iface.menu})",
    )
    plugin.theme_action.setChecked(True)
    panel = plugin.theme_panel
    check(
        panel is not None and plugin.dock is None and panel in iface.docks and panel.windowTitle() == TITLE,
        "Teemaprojekti avautuu omaksi paneelikseen ilman telakkaa",
    )
    panel.session.run_synchronously = True
    # ADR-0031: the defaults of the window Asetukset… reach the panel Teemaprojekti too.
    from kaavamaaraysavustaja.plugin import session as session_module

    def _pick(dialog, value):
        dialog.boxes["L-06"].setCurrentIndex(dialog.boxes["L-06"].findData(value))
        return True

    plugin.exec_settings_dialog = lambda dialog: _pick(dialog, "katja")
    plugin.show_settings()
    check(
        panel.session.policy_value("L-06") == "katja" and panel.session.overrides() == {"L-06": "katja"},
        "Asetukset-ikkunan oletus tulee Teemaprojektiin (ADR-0031)",
    )
    plugin.exec_settings_dialog = lambda dialog: _pick(dialog, "alkuperaiset")
    plugin.show_settings()
    check(
        panel.session.overrides() == {} and "L-06" not in session_module.stored_policy_defaults(),
        "oletus takaisin suositukseen",
    )
    page = panel.page
    kb = panel.kb
    steps = [page.steps.tabText(n) for n in range(page.steps.count())]
    check(steps == list(panels.THEME_STEPS), f"vaiheet {steps}")
    check(
        not hasattr(page, "merge_area") and page.settings.source.theme_project,
        "ei yhdistämistä eikä rastia Teemaprojekti: projekti on aina teemaprojekti",
    )
    check("ei tallennettu" in page.top_box.title(), f"otsikkorivi ({page.top_box.title()})")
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
    # T-56 (0.15.1): no boundary name field and no name on the form (hidden here, K-8): the name
    # comes from the themes and the conversion goes through (was: Kaavan nimi puuttuu).
    kept = ([t.boundary.name_field if t.boundary else None for t in page.themes], page.name.text())
    for theme in page.themes:
        if theme.boundary is not None:
            theme.boundary.name_field = None
    page.name.setText("")
    page.settings.plan["nimi"] = None
    page.convert()
    check(
        panel.project is not None and panel.project.plan.name == "Kaupunkirakenne, Viherverkko",
        f"A ilman nimikenttää: nimi teemoista ({panel.project.plan.name if panel.project else '–'})",
    )
    for theme, field in zip(page.themes, kept[0], strict=True):
        if theme.boundary is not None:
            theme.boundary.name_field = field
    page.name.setText(kept[1])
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
    check("● tallentamaton" in page.top_box.title(), "otsikkorivi: tallentamaton")
    page._readiness_link("kma:virheet")
    check(page.steps.currentIndex() == panels.STEP_CHECKS, "valmiusrivin validointi vie tarkistukseen")
    check("geometria" not in ready, "geometria ei ole valmiuslistassa (kokoajan asia)")
    tabs = panel.review.detail_tabs
    check(
        [tabs.tabText(n).split(" (")[0] for n in range(tabs.count())] == ["Ehdotus", "Muokkaa"],
        "Teemaprojektissa ei ole Ryhti-JSON-välilehteä",
    )
    check(
        tabs.widget(0).isAncestorOf(panel.review.question)
        and tabs.widget(0).isAncestorOf(panel.review.lc_edit)
        and not tabs.widget(1).isAncestorOf(panel.review.question),
        "tulkintakysymykset ja Kirjaintunnus-rivi vain Ehdotus-välilehdellä (ADR-0034)",
    )
    for name, go in (
        ("valmiusrivin kysymykset", lambda: page._readiness_link("kma:kysymykset")),
        ("Näytä kysymykset", page.show_open_questions),
        ("Siirry ratkaisemaan kysymyksiä", page.review_button.click),
    ):
        tabs.setCurrentIndex(panel.review.edit_tab)
        page.conversion_tabs.setCurrentIndex(0)
        go()
        check(
            page.conversion_tabs.currentWidget() is panel.review and tabs.currentIndex() == 0,
            f"{name} avaa Ehdotus-välilehden kysymykset",
        )
    panel.review.filter.setCurrentIndex(0)
    top_box_checks(panel, out)
    result_link_checks(panel, out)
    selection_checks(panel, out)
    verbal_question_checks(panel, out)
    sub_area_checks(panel, out)
    next_step_checks(panel, out)

    # 4 Tarkistus: the plan information of the checks (K-8), Tarkista, the theme extract
    hidden = [
        w.isHidden() for w in (page.name, page.number, page.level, page.legal, page.scale, page.description)
    ]
    shown = [w.isHidden() for w in (page.plan_type, page.municipality, page.lifecycle)]
    check(all(hidden) and not any(shown), "tarkistuksen kaavatiedot: kaavalaji, kunta ja elinkaaren tila")
    from qgis.PyQt.QtWidgets import QPushButton

    buttons = [b.text() for b in page.steps.widget(panels.STEP_CHECKS).findChildren(QPushButton)]
    check("Tarkista" not in buttons and "Tarkista Sykellä" in buttons, f"vain Tarkista Sykellä ({buttons})")
    check(
        "Avustajan tarkistus:" in page.result.toPlainText()
        and "ks. Geometria" not in page.result.toPlainText(),
        f"avustajan tarkistus näkyy ilman painiketta ({page.result.toPlainText()[:80]})",
    )
    check(not (out / "vienti").exists(), "tarkistus ei kirjoita tiedostoja")
    if os.environ.get("KMA_SYKE") == "1":
        page.validate_syke()
        print(f"  Syke ({panel.status.text()})")
        check(not (out / "vienti").exists(), "Tarkista Sykellä ei kirjoita tiedostoja")
        check(
            items(page)["syke"].mark == panels.OK,
            f"Syke hyväksyi teeman Ryhti-JSONin ({panel.status.text()})",
        )
    exports = out / "vienti"
    check(
        canonical(ryhti_plan.plan_json(kb, panel.project)) == canonical(ryhti_plan.plan_json(kb, reference)),
        "A: teeman Ryhti-JSON on sama kuin asetustiedoston teemaprojektin",
    )
    answer_question(panel, page)

    # 5 Luovutus: the note behind Lisävalinnat, the question and the system's dialog (ADR-0032 C)
    from qgis.PyQt.QtWidgets import QFileDialog

    from kaavamaaraysavustaja.plugin import file_dialog

    path_a = shared / "projekti_a.kma.json"
    asked_options, questions = [], []

    def answer_save(**options):
        asked_options.append(options)
        return panels.SaveChoice(path_a)

    page.ask_save = answer_save
    check(
        page.handover_button.text() == "Tallenna ja luovuta…"
        and page.handover_options.isCollapsed()
        and page.handover_options.title() == "Lisävalinnat",
        "vaihe 5: Tallenna ja luovuta…, muistiinpano suljetun Lisävalinnat-kohdan takana",
    )
    page.handover_note.setPlainText(NOTE)
    check(
        page.settings.source.handover_note == NOTE
        and page.tracker.has_unsaved
        and "muistiinpano" in page.handover_options.title(),
        "muistiinpanon luonnos on projektissa",
    )
    question = panels.handover_question(panel.project)
    check(question.startswith("Tulkintakysymyksiä on ratkaisematta"), f"avoimia kysymyksiä ({question})")
    page.open_questions_answer = lambda text: questions.append(text) or "nayta"
    check(
        page.hand_over() is None
        and questions == [question]
        and not asked_options
        and page.steps.currentIndex() == panels.STEP_CONVERSION
        and panel.review.filter.currentData() == "kysymys",
        "Näytä kysymykset: ei luovutusta, avoimet kysymykset näkyvissä",
    )
    page.open_questions_answer = lambda text: "peruuta"
    check(page.hand_over() is None and not asked_options, "Peruuta: ei luovutusta")
    panel.review.filter.setCurrentIndex(0)
    page.open_questions_answer = lambda text: "luovuta"
    work_before = page.work_folder()
    check(page.hand_over() == path_a and path_a.exists(), "Tallenna ja luovuta… tallentaa jaettuun kansioon")
    check(
        page.work_folder() == work_before and page.handover_folder() == str(shared),
        "luovutus ei siirrä omaa työkansiota",
    )
    # The system's dialogs: static functions of QFileDialog, answered here
    calls = []
    originals = (QFileDialog.getSaveFileName, QFileDialog.getOpenFileName)
    QFileDialog.getSaveFileName = staticmethod(
        lambda parent, title, start, filters: calls.append((title, start, filters)) or (str(path_a), "")
    )
    QFileDialog.getOpenFileName = staticmethod(
        lambda parent, title, start, filters: (
            calls.append((title, start, filters)) or (str(DATA / "teemat_asetukset.yaml"), "")
        )
    )
    try:
        choice = file_dialog.ask_save(page, "Tallenna nimellä", str(out / "x.kma.json"))
        check(
            choice == panels.SaveChoice(path_a, asked=True),
            f"järjestelmän ikkuna kysyy korvaamisen ({choice})",
        )
        file_dialog.ask_save(
            page, "Tallenna vain kaavan asetukset", str(out / "x.kma.json"), panels.SAVE_SETTINGS
        )
        check(
            Path(calls[-1][1]).name == "x.yaml" and calls[-1][2] == file_dialog.SETTINGS_FILTER,
            f"Tallenna vain kaavan asetukset…: .yaml ({calls[-1]})",
        )
        file_dialog.remember_folder(page.recovery_subfolder, path_a)
        opened = page.ask_open()
        check(
            opened.what == panels.SAVE_SETTINGS and calls[-1][1] == str(shared),
            f"Avaa…: viimeksi käytetty kansio, asetustiedosto asetuksina ({opened}, {calls[-1][1]})",
        )
    finally:
        QFileDialog.getSaveFileName, QFileDialog.getOpenFileName = originals
    saved = ConversionProject.load(path_a)
    handover = saved.plan_source.handover
    check(
        saved.format_version == 17
        and handover is not None
        and handover.note == NOTE
        and handover.tool_version == __version__
        and handover.knowledge_version == kb.version
        and handover.readiness[0] == "✔ Projekti on tallennettu."
        and not handover.changed_after,
        f"luovutus tiedostossa ({handover})",
    )
    check(
        "luovutettu" in page.top_box.title()
        and "projekti_a" in page.top_box.title()
        and "tallentamaton" not in page.top_box.title()
        and "Muistiinpano: Viherverkon" in page.handover_info.text(),
        f"otsikkorivi ja vaihe 5 luovutuksen jälkeen ({page.top_box.title()})",
    )
    check(
        page.readiness_list.count() == 7
        and page.readiness_list.item(0).text() == "✔ Projekti on tallennettu.",
        "valmiuslista",
    )
    page.changed()
    page.save()
    check(
        ConversionProject.load(path_a).plan_source.handover.changed_after,
        "tallennus muutoksen jälkeen: muutettu",
    )
    check("muutettu luovutuksen jälkeen" in page.top_box.title(), "otsikkorivi: muutettu luovutuksen jälkeen")
    page.hand_over()
    check(not ConversionProject.load(path_a).plan_source.handover.changed_after, "uusi luovutus")
    check(page.handover_note.toPlainText() == NOTE, "uusi luovutus: aiempi muistiinpano valmiina")
    background_save_checks(panel, path_a, out)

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
        panel.project is None and not page.themes and "ei tallennettu" in page.top_box.title(),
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
    review.detail_tabs.setCurrentIndex(review.edit_tab)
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
    page.ask_save = lambda **options: panels.SaveChoice(path_b)
    check(page.hand_over() == path_b, "B luovutettu")

    # -- R3: the panel Kaavan kokoaminen beside the panel Teemaprojekti ---------------------------
    plugin.assembly_action.setChecked(True)
    QCoreApplication.processEvents()  # the callbacks between the panels
    assembly = plugin.assembly_panel
    check(
        assembly is not None
        and assembly in iface.docks
        and assembly.windowTitle() == ASSEMBLY_TITLE
        and panel in iface.docks
        and plugin.dock is None,
        "Kaavan kokoaminen avautuu omaksi paneelikseen Teemaprojektin rinnalle",
    )
    assembly.session.run_synchronously = True
    apage = assembly.page
    steps = [apage.steps.tabText(n) for n in range(apage.steps.count())]
    check(steps == list(panels.ASSEMBLY_STEPS), f"kokoamisen vaiheet {steps}")

    # 1 Teemaprojektit: Lisää kansiosta…, the states, the tip
    (shared / "keskenerainen.kma.json").write_text("{ katkennut", encoding="utf-8")  # broken JSON
    check(apage.add_folder(shared) == 3, f"Lisää kansiosta: kolme tiedostoa ({assembly.status.text()})")
    states = {r.file: r.state for r in apage.rows}
    check(
        states
        == {
            "keskenerainen.kma.json": panels.UNREADABLE,
            "projekti_a.kma.json": panels.NEW,
            "projekti_b.kma.json": panels.NEW,
        },
        f"tilat: uusi ja ei luettavissa ({states})",
    )
    row_a = next(r for r in apage.rows if r.file == "projekti_a.kma.json")
    check(
        NOTE in row_a.tip and __version__ in row_a.tip and row_a.readiness,
        "vihjeessä muistiinpano ja versiot",
    )
    check(
        apage.add_paths([path_a]) == 0 and "Jo luettelossa" in assembly.status.text(), "sama tiedosto kerran"
    )
    apage.remove_paths([shared / "keskenerainen.kma.json"])
    check([r.file for r in apage.rows] == ["projekti_a.kma.json", "projekti_b.kma.json"], "Poista")
    check(apage.merge_listed(), "Yhdistä")
    check(
        len(assembly.project.features) == 38 and [r.state for r in apage.rows] == [panels.CURRENT] * 2,
        "yhdistetty: 38 kaavakohdetta, ajan tasalla",
    )
    check(len(QgsProject.instance().mapLayers()) == len(layers), "kokoaminen ei lisää tasoja kartalle")

    # The same as kma kaava yhdista
    cli_out = out / "cli"
    check(
        cli.main(["kaava", "yhdista", str(path_a), str(path_b), "--ulos", str(cli_out)]) == 0,
        "kma kaava yhdista",
    )
    cli_json = next(cli_out.glob("*.ryhti.json"))
    exports = out / "kokoaminen"
    apage.folder.setText(str(exports))
    apage.srid.setCurrentIndex(apage.srid.findData(srid))
    apage.stem.setText("koottu")
    # 5 Vienti (ADR-0030 3.11): Ryhti-JSON always, the report by default, Arho files by choice
    check(
        not apage.export_ryhti.isEnabled()
        and apage.export_ryhti.isChecked()
        and apage.export_report.isChecked()
        and not apage.export_arho.isChecked()
        and not apage.export_templates.isChecked(),
        "vientivalinnat: Ryhti-JSON aina, raportti oletuksena",
    )
    apage.export_arho.setChecked(True)
    apage.export_templates.setChecked(True)
    apage.export()
    written = sorted(p.name for p in exports.iterdir())
    check(
        written
        == [
            "koottu.arho.yaml",
            "koottu.ryhti.json",
            "koottu_pohjat.yaml",
            "koottu_raportti.html",
            "koottu_raportti.md",
        ],
        f"vienti valinnoin, ei muunnosprojektia ({written})",
    )
    check(
        "Kaavakohdepohjat (Arho)" in apage.export_result.toPlainText()
        and "Kaavakohdepohjat: " in apage.export_result.toPlainText(),
        "viennin tulos kertoo pohjat",
    )
    apage.export_arho.setChecked(False)
    apage.export_templates.setChecked(False)
    check(
        canonical(json.loads((exports / "koottu.ryhti.json").read_text(encoding="utf-8")))
        == canonical(json.loads(cli_json.read_text(encoding="utf-8"))),
        "kootun kaavan Ryhti-JSON on sama kuin kma kaava yhdista",
    )
    if os.environ.get("KMA_SYKE") == "1":
        apage.validate_syke()
        print(f"  Syke, koottu kaava ({assembly.status.text()})")
        check(
            "Syke hyväksyi" in assembly.status.text(),
            f"Syke hyväksyi kootun kaavan ({assembly.status.text()})",
        )

    # 2 Erot: a card answered; 3 Kaava: the plan information
    cards = [q for q, _ in apage.merge_card_groups]
    if cards:
        card = cards[0]
        other = next(o.id for o in card.options if o.id != card.recommendation)
        apage.answer_merge(card.id, other)
        check(
            next(q for q, _ in apage.merge_card_groups if q.id == card.id).answer == other,
            f"kortti valittu ({card.question[:40]}…)",
        )
    apage.description.setText("Koottu savutestissä")
    apage.save_form()
    check(assembly.project.plan.description == "Koottu savutestissä", "3 Kaava: kaavan tiedot")

    # B handed over again: muuttunut, Päivitä yhdistelmä keeps the choices
    data = json.loads(path_b.read_text(encoding="utf-8"))
    data["provenance"][0]["at"] = "2026-12-17T12:00:00+00:00"
    path_b.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    apage.refresh_list()
    check([r.state for r in apage.rows] == [panels.CURRENT, panels.CHANGED], "B muuttunut")
    apage.merge_listed()
    check(
        [r.state for r in apage.rows] == [panels.CURRENT] * 2
        and assembly.project.plan.description == "Koottu savutestissä"
        and (not cards or next(q for q, _ in apage.merge_card_groups if q.id == card.id).answer == other),
        "Päivitä yhdistelmä: valinnat säilyvät",
    )

    # Saving: the QGIS project gets both panels' files; the assembly's recovery in its own folder
    QgsProject.instance().write(str(qgz))
    assembled = out / "kaava.kokoaminen.kma.json"
    stored = json.loads(assembled.read_text(encoding="utf-8")) if assembled.exists() else {}
    check(
        assembled.exists()
        and panels.project_role(ConversionProject.load(assembled)) == panels.ASSEMBLY_ROLE
        and beside.exists()
        and panels.project_role(ConversionProject.load(beside)) == panels.THEME_ROLE,
        "QGIS-projektin mukana kaava.kma.json ja kaava.kokoaminen.kma.json",
    )
    check(
        [m.get("relative") for m in stored["plan_source"]["merged_from"]]
        == ["jaettu/projekti_a.kma.json", "jaettu/projekti_b.kma.json"],
        "kootussa kaavassa suhteelliset polut",
    )
    keys = sorted(QgsProject.instance().entryList(recovery.QGIS_SCOPE, ""))
    check(keys == sorted([recovery.QGIS_KEY, recovery.QGIS_ASSEMBLY_KEY]), f"QGIS-projektin avaimet ({keys})")
    apage.changed()
    recovered = apage.write_recovery_now()
    check(
        recovered is not None and recovered.parent == out / "palautus" / "kokoaminen",
        f"kokoamisen palautustiedosto omaan kansioon ({recovered})",
    )

    # Kokoa avoimesta teemaprojektista: the theme panel's saved project (A)
    apage.save_changes_answer = lambda text: "ala"
    check(apage.new_project(), "Uusi kokoaminen")
    page.discard_changes()
    check(page.open_path(path_a), "A avautuu")
    check(apage.from_open_theme_project(), f"Kokoa avoimesta teemaprojektista ({assembly.status.text()})")
    check(
        [Path(p).name for p in apage.entries] == ["projekti_a.kma.json"] and assembly.project is not None,
        "avoin teemaprojekti koottu",
    )

    # Open: A with its handover; an assembled plan is offered to its own panel
    check(
        NOTE in page.handover_info.text() and "luovutettu" in page.top_box.title(),
        "avattu A: muistiinpano ja luovutus",
    )
    check(page.geometry_check is None, "avattu A: ei B:n geometrian tarkistusta")
    page.ask_open_elsewhere = lambda text: False
    check(not page.open_path(assembled), "koottua kaavaa ei avata teemaprojektina")
    check("kaavan kokoaminen" in panel.session.last_notice, f"ilmoitus ({panel.session.last_notice})")
    page.ask_open_elsewhere = lambda text: True
    check(
        page.open_path(assembled) and assembly.project is not None and len(apage.entries) == 2,
        "koottu kaava avautuu kokoamisen paneeliin",
    )
    del page.ask_open_elsewhere

    # Kokeiluhuomiot 0.20.1: a declined theme project gets the hint; an old date is not suggested
    apage.ask_open_elsewhere = lambda text: False
    check(not apage.open_path(path_a), "teemaprojektia ei avata kokoamisessa")
    check("Lisää teemaprojekteja…" in assembly.session.last_notice, f"vihje ({assembly.session.last_notice})")
    del apage.ask_open_elsewhere
    saved_before = apage.tracker.saved_path
    apage.tracker.saved_path = out / "20200101_koottu.kma.json"
    check(
        Path(apage._start_path()).name == workflow.dated_stem("koottu.kma.json"),
        f"Tallenna nimellä…: tämän päivän päivämäärä ({apage._start_path()})",
    )
    apage.tracker.saved_path = saved_before
    apage.stem.setPlaceholderText("20200101_vanha")
    apage.steps.setCurrentIndex(panels.STEP_PROJECTS)
    apage.steps.setCurrentIndex(panels.STEP_EXPORT)
    check(
        apage.stem.placeholderText() == plan.suggested_export_stem(assembly.project),
        f"viennin nimiehdotus päivittyy ({apage.stem.placeholderText()})",
    )
    del apage.save_changes_answer

    # The dock opened later: the source of the kaavakohdepohjat
    plugin.toggle_dock(True)
    QCoreApplication.processEvents()
    templates = plugin.dock.templates_page
    sources = [templates.source_combo.itemData(n) for n in range(templates.source_combo.count())]
    templates.set_source("teemaprojekti")
    from_theme = templates.source_project()
    templates.set_source("kokoaminen")
    from_assembly = templates.source_project()
    check(
        sources == ["tekstimuunnos", "teemaprojekti", "kokoaminen", "tiedosto"]
        and from_theme is panel.project
        and from_assembly is assembly.project,
        "kaavakohdepohjien lähde: teemaprojekti ja koottu kaava",
    )
    check(
        "Kaava aineistosta" not in [plugin.dock.tabs.tabText(n) for n in range(plugin.dock.tabs.count())],
        "telakassa ei ole Kaava aineistosta",
    )

    qgis_smoke.show_offscreen(assembly)
    for index in range(apage.steps.count()):
        apage.steps.setCurrentIndex(index)
        QCoreApplication.processEvents()
        assembly.grab().save(str(out / f"kokoaminen_{index + 1}.png"))
    check(assembly.width() <= 370, f"kapea kokoamisen paneeli ({assembly.width()} px)")
    qgis_smoke.hide_offscreen(assembly)
    apage.discard_changes()

    qgis_smoke.show_offscreen(panel)
    for index in range(page.steps.count()):
        page.steps.setCurrentIndex(index)
        QCoreApplication.processEvents()
        panel.grab().save(str(out / f"teemaprojekti_{index + 1}.png"))

    check(panel.width() <= 370, f"kapea paneeli ({panel.width()} px)")
    qgis_smoke.hide_offscreen(panel)
    # Closing QGIS asks about each panel and names it (last: the main window shown changes the
    # panels' sizes)
    window = iface.mainWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.show()
    asked = []
    page.changed()
    apage.changed()
    page.save_changes_answer = lambda text: asked.append(text) or "peruuta"
    apage.save_changes_answer = lambda text: asked.append(text) or "ala"
    check(not window.close(), "sulkeminen kysyy kummastakin paneelista, Peruuta jättää QGISin auki")
    check(
        len(asked) == 2
        and any(t.startswith("Kaavan kokoamisessa") for t in asked)
        and any(t.startswith("Teemaprojektissa") for t in asked),
        f"kysymykset nimeävät paneelin ({[t[:24] for t in asked]})",
    )
    del page.save_changes_answer, apage.save_changes_answer
    window.hide()

    page.discard_changes()
    apage.discard_changes()
    broken_feedback(plugin, out, srid)
    plugin.unload()
    check(
        plugin.theme_panel is None and plugin.assembly_panel is None and plugin.dock is None,
        "unload poistaa paneelit",
    )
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
