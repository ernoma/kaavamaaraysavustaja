"""Smoke test of the plan view (ADR-0025, 4B) in the panel Teemaprojekti (ADR-0029; the dock's
view *Kaava aineistosta* until 0.13.1) with QGIS's own Python.

Run locally (OSGeo4W, not in CI)::

    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_plan_smoke.py [output folder]

or through pytest: ``KMA_QGIS_PYTHON=C:\\OSGeo4W\\bin\\python-qgis.bat pytest -m qgis``.

The test data (``tests/data/*.gpkg``, EPSG:3878) is copied to a temporary folder and added to
the QGIS project as layers. The script opens the panel, makes one theme of the layers (roles
and fields guessed, no name field; one-map data is one theme, ADR-0028), gathers the regulations, answers the near-same question
(K16) and the regulation types (K5, the test choices of ``kaava_asetukset.yaml``) and gives
the letter codes, converts the plan into EPSG:3067, selects a group's features, fills the plan
information, exports the theme extract (files not replaced, the same keys) and saves and
reopens the project. Last the panel Kaavan kokoaminen assembles the saved theme project
(*Kokoa avoimesta teemaprojektista*) and exports the plan, whose ``.ryhti.json`` the pytest
wrapper checks against the Plan schema.
No network, no API key.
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
from qgis_smoke import Iface, check  # noqa: E402

LAYERS = [
    "kaavarajaus",
    "kaava_aluevaraukset",
    "kaava_taydentavat_aluekohteet",
    "kaava_viivakohteet",
    "kaava_pistekohteet",
]
MIXED = "KESKUSTATOIMINTOJEN JA VIRKISTYKSEN SEKOITTUNUT ALUE"


class Canvas:
    """The part of the map canvas the view uses (zoom to the selected features)."""

    def __init__(self):
        from qgis.core import QgsCoordinateReferenceSystem, QgsMapSettings

        self.settings = QgsMapSettings()
        self.settings.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3067"))
        self.extent = None

    def mapSettings(self):  # noqa: N802
        return self.settings

    def setExtent(self, extent):  # noqa: N802
        self.extent = extent

    def refresh(self):
        pass


class PlanIface(Iface):
    def __init__(self):
        super().__init__()
        self.canvas = Canvas()

    def mapCanvas(self):  # noqa: N802
        return self.canvas


def theme_layers(page) -> int:
    """The plan object layers of the one theme of the view (0 = no theme)."""
    return len(page.themes[0].layers) if page.themes else 0


def first_x(geometry) -> float:
    coords = geometry["coordinates"]
    while isinstance(coords[0], list):
        coords = coords[0]
    return coords[0]


def code_search_card(dock, out: Path) -> None:
    """H1: the K5 search shows suggestions for the heading first; a screenshot of the card in
    the narrow dock (the list must not widen it)."""
    from kaavamaaraysavustaja.core import workflow

    button = dock.review.option_group.buttons()[-1]
    check(button.property("option_id") == workflow.OWN_CODE, "K5: Valitsen kaavamääräyslajin itse")
    button.setChecked(True)
    rows = qgis_smoke.search_rows(dock.review.code_search)
    headers = [text for value, text in rows if value is None]
    check(
        "Koodiston ryhmät" in headers
        and (headers[0] in ("Koodiston ryhmät", "Ehdotukset otsikon perusteella (LOMA-ASUNTOALUE)")),
        f"haku: ehdotukset otsikon perusteella, sitten koodiston ryhmät ({headers})",
    )
    qgis_smoke.show_offscreen(dock)
    qgis_smoke.type_search(dock.review.code_search, "loma")
    dock.review.code_search.results.setCurrentRow(1)
    for _ in range(5):
        QCoreApplication.processEvents()
    card = dock.review.question.parentWidget()
    card.grab().save(str(out / "k5_haku.png"))
    check(
        dock.review.code_search.results.width() <= card.width() and dock.width() <= 370,
        f"kapea telakka: hakulista ei levennä korttia ({out / 'k5_haku.png'})",
    )
    qgis_smoke.type_search(dock.review.code_search, "")
    qgis_smoke.hide_offscreen(dock)
    dock.review.option_group.buttons()[0].setChecked(True)


def answer_in_card(dock, held, out: Path) -> None:
    """H2 in the plan view: K5 of LOMA-ASUNTOALUE answered with *Valitsen kaavamääräyslajin
    itse*; Tallenna ratkaisu converts the plan again (also with a paid model chosen: the plan
    view is rule-based) and the next open question is chosen (the other holiday home area)."""
    from kaavamaaraysavustaja.core import decisions as decision_log
    from kaavamaaraysavustaja.core import workflow

    check(len(held) == 2, "kaksi loma-asuntoaluetta jätetty korttiin")
    target = next(u.id for u in dock.project.units if u.heading == "LOMA-ASUNTOALUE")
    first = next(
        n
        for n in range(dock.review.units.count())
        if dock.review.units.item(n).data(Qt.ItemDataRole.UserRole) == target
    )
    dock.review.units.setCurrentRow(first)
    qgis_smoke.select_question(dock, "K5")
    check(
        qgis_smoke.save_buttons(dock) == ["Tallenna ratkaisu"],
        "kaavan näkymä: kortissa yksi tallennuspainike",
    )
    code_search_card(dock, out)
    before = dock.project
    qgis_smoke.own_code(dock, "vapaaAjanAsumisenAlue")
    count = workflow.open_question_count(dock.project)
    check(
        dock.project is not before
        and dock.project.plan is not None
        and dock.status.text()
        == f"Ratkaisu tallennettu: LOMA-ASUNTOALUE → Vapaa-ajan asumisen alue. Muunnos ajettu, avoimia kysymyksiä {count}."
        and dock.page.conversion_tabs.currentWidget() is dock.review,
        f"kaavan näkymä: tallennus muuntaa kaavan heti ({dock.status.text()})",
    )
    unit, q = dock.review.current_question()
    check(
        unit is not None and unit.heading == "YHTEISÖJEN LOMA-ASUNTOALUE" and q.kind == "K5" and q.is_open,
        f"seuraava avoin kysymys valittu ({unit.heading if unit else None})",
    )
    code = decision_log.chosen_code(next(d for d in held if d.heading == unit.heading).option)
    qgis_smoke.own_code(dock, code)
    check(
        "Ratkaisu tallennettu: YHTEISÖJEN LOMA-ASUNTOALUE → Vapaa-ajan asumisen alue" in dock.status.text(),
        "toinen ratkaisu tallennettu",
    )


def select_unit(dock, heading: str):
    unit_id = next(u.id for u in dock.project.units if u.heading == heading and not u.duplicates_of)
    row = next(
        n
        for n in range(dock.review.units.count())
        if dock.review.units.item(n).data(Qt.ItemDataRole.UserRole) == unit_id
    )
    dock.review.units.setCurrentRow(row)
    return dock.review.selected_unit()


def table_code(page, heading: str) -> str | None:
    for n in range(page.codes.rowCount()):
        if page.codes.item(n, 0).text() == heading:
            return page.codes.item(n, 2).text()
    return None


def letter_codes(dock, page) -> None:
    """H3 (T-28) and ADR-0030 K-6 a: the missing letter code shown on the Ehdotus tab and edited
    only on the Muokkaa tab, for every group of the title or this group only; the table of step 3
    read only, a row opens its group; the link of the summary."""
    from qgis.PyQt.QtWidgets import QAbstractItemView

    from kaavamaaraysavustaja.core import plan
    from kaavamaaraysavustaja.plugin import review_panel

    mixed = "ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE"
    services = "PALVELUJEN JA TYÖPAIKKOJEN SEKOITTUNUT ALUE TAI KOHDE"
    settings = page.settings
    check(
        plan.missing_letter_code_count(dock.project) == 4, "Ryhti vaatii kirjaintunnuksen neljältä ryhmältä"
    )
    check(
        not page.missing_codes.isHidden()
        and page.missing_codes.text() == "Anna puuttuvat kirjaintunnukset (4) →",
        f"yhteenvedossa linkki ({page.missing_codes.text()})",
    )
    page.steps.setCurrentIndex(0)
    page.missing_codes.click()
    current = page.codes.currentRow()
    check(
        page.conversion_tabs.currentWidget() is page.convert_scroll
        and current >= 0
        and page.codes.item(current, 2).data(Qt.ItemDataRole.UserRole)
        and not page.codes.item(current, 2).text(),
        "linkki vie taulukon ensimmäiseen puuttuvaan tunnukseen",
    )

    # The general regulation groups are last, without a code and not to edit (ADR-0032 part D)
    last = page.codes.rowCount() - 1
    check(
        page.codes.item(last, 1).text() == "yleismääräys"
        and page.codes.item(last, 2).text() == "–"
        and page.codes.item(last, 0).text() not in page.letter_codes_in_table(),
        f"yleismääräysryhmä taulukon lopussa ({page.codes.item(last, 1).text()})",
    )
    page._letter_code_row_clicked(last)
    check("ei ole Ryhdissä kirjaintunnusta" in dock.status.text(), "yleismääräysryhmän rivi: selitys")

    # Kysymykset ja muokkaus: the row is highlighted and the suggestion is in the field, not saved
    page.show_review_tab()
    select_unit(dock, mixed)
    view = dock.review.lc_view
    check(
        view is not None
        and not dock.review.lc_row.isHidden()
        and dock.review.lc_row.property("korostettu")
        and plan.LETTER_CODE_MISSING in dock.review.lc_message.text()
        and not dock.review.lc_message.isHidden(),
        "kysymysten alla korostettu rivi: kirjaintunnus puuttuu",
    )
    check(
        view.suggestion is not None
        and view.suggestion.code == "A/V"
        and dock.review.lc_field.isReadOnly()
        and dock.review.lc_field.text() == ""
        and "A/V" in dock.review.lc_field.placeholderText()
        and "liite 4, rivit" in dock.review.lc_basis.text()
        and plan.fold_key(mixed) not in settings.letter_codes,
        f"Ehdotus: tunnus vain luettavana, ehdotus perusteineen ({dock.review.lc_field.placeholderText()})",
    )
    # Muokkaa →: the Muokkaa tab with the suggestion as an unsaved change
    dock.review.lc_edit.click()
    check(
        dock.review.detail_tabs.currentIndex() == dock.review.edit_tab
        and dock.review.group_code.text() == "A/V"
        and dock.review.group_code_scope.currentData() == review_panel.ALL_GROUPS
        and not dock.review.group_code_scope.isHidden()
        and plan.fold_key(mixed) not in settings.letter_codes,
        "Muokkaa →: ehdotus Muokkaa-välilehdellä, kaikille saman otsikon ryhmille, ei vielä tallennettu",
    )
    before = dock.project
    dock.review.save_edits()
    check(
        dock.project is not before
        and dock.status.text()
        == f"Kirjaintunnus tallennettu: {mixed} → A/V. Muunnos ajettu, kirjaintunnus puuttuu vielä 3 ryhmältä."
        and page.conversion_tabs.currentWidget() is dock.review,
        f"Tallenna muutokset ajaa muunnoksen ({dock.status.text()})",
    )
    check(
        settings.letter_codes.get(plan.fold_key(mixed)) == "A/V" and table_code(page, mixed) == "A/V",
        "tunnus letter_codes-kentässä ja taulukossa",
    )
    check(
        dock.review.selected_unit().proposal.letter_code == "A/V"
        and dock.review.lc_row.property("korostettu") is False,
        "valittu ryhmä sai tunnuksen, rivi ei ole enää korostettu",
    )

    # Muokkaa: the group's letter code goes to the same letter_codes
    select_unit(dock, services)
    dock.review.detail_tabs.setCurrentIndex(dock.review.edit_tab)
    dock.review.group_code.setText("P/TP")
    dock.review._code_edited()
    dock.review.save_edits()
    check(
        settings.letter_codes.get(plan.fold_key(services)) == "P/TP"
        and table_code(page, services) == "P/TP"
        and plan.missing_letter_code_count(dock.project) == 2
        and "kirjaintunnus puuttuu vielä 2 ryhmältä" in dock.status.text(),
        f"Muokkaa-välilehden tunnus letter_codes-kenttään ({dock.status.text()})",
    )

    # Vain tälle ryhmälle: the title's code stays; then back to every group (the same end state)
    select_unit(dock, services)
    dock.review.detail_tabs.setCurrentIndex(dock.review.edit_tab)
    dock.review.group_code.setText("P/TP-9")
    dock.review._code_edited()
    dock.review.group_code_scope.setCurrentIndex(
        dock.review.group_code_scope.findData(review_panel.THIS_GROUP)
    )
    dock.review.save_edits()
    unit = dock.review.selected_unit()
    check(
        settings.letter_codes.get(plan.fold_key(services)) == "P/TP"
        and unit.proposal.letter_code == "P/TP-9"
        and plan.own_letter_code(dock.project, unit)
        and "vain tälle ryhmälle" in dock.status.text(),
        f"vain tälle ryhmälle: otsikon tunnus säilyy ({dock.status.text()})",
    )
    dock.review.group_code.setText("P/TP")
    dock.review._code_edited()
    dock.review.group_code_scope.setCurrentIndex(
        dock.review.group_code_scope.findData(review_panel.ALL_GROUPS)
    )
    dock.review.save_edits()
    unit = dock.review.selected_unit()
    check(
        unit.proposal.letter_code == "P/TP" and not plan.own_letter_code(dock.project, unit),
        "takaisin kaikille saman otsikon ryhmille",
    )
    dock.review.detail_tabs.setCurrentIndex(0)

    # 3 Muunnos: the table is read only and a row opens its group on the Muokkaa tab
    centres = "KESKUSTATOIMINTOJEN JA VIRKISTYKSEN SEKOITTUNUT ALUE"
    row = next(n for n in range(page.codes.rowCount()) if page.codes.item(n, 0).text() == centres)
    check(
        page.codes.editTriggers() == QAbstractItemView.EditTrigger.NoEditTriggers
        and page.suggestions[centres].code in page.codes.item(row, 3).text(),
        f"taulukko vain luettava, ehdotus näkyy ({page.codes.item(row, 3).text()})",
    )
    page._letter_code_row_clicked(row)
    check(
        dock.review.detail_tabs.currentIndex() == dock.review.edit_tab
        and dock.review.selected_unit().heading == centres
        and dock.review.group_code.text() == page.suggestions[centres].code,
        "taulukon rivi avaa ryhmän Muokkaa-välilehdelle ehdotuksen kanssa",
    )
    dock.review.cancel_edits()
    dock.review.detail_tabs.setCurrentIndex(0)

    # Käytä kaikkia ehdotuksia…: shown first; No saves nothing, Yes saves them for their titles
    asked = []
    saved_codes = dict(settings.letter_codes)
    missing = plan.missing_letter_code_count(dock.project)
    page.confirm_suggestions = lambda question: asked.append(question) or False
    check(
        page.use_all_button.isEnabled()
        and page.use_all_suggestions() == 0
        and settings.letter_codes == saved_codes,
        "Käytä kaikkia ehdotuksia…: Ei tallenna mitään",
    )
    check(
        asked and f"{centres} → {page.suggestions[centres].code}" in asked[0],
        "ehdotukset näytetään perusteineen ennen tallennusta",
    )
    page.confirm_suggestions = lambda question: True
    count = page.use_all_suggestions()
    check(
        count > 0
        and settings.letter_codes.get(plan.fold_key(centres)) == page.suggestions[centres].code
        and plan.missing_letter_code_count(dock.project) < missing,
        f"Kyllä tallentaa {count} tunnusta ja ajaa muunnoksen ({dock.status.text()})",
    )
    del page.confirm_suggestions
    settings.letter_codes.clear()  # back to the codes before, for the rest of the test
    settings.letter_codes.update(saved_codes)
    page.changed()
    page.convert()


def groups_and_codes(project) -> list[tuple]:
    return sorted(
        (u.heading or "", u.proposal.letter_code or "") for u in project.units if not u.duplicates_of
    )


def settings_file(dock, page, out: Path) -> None:
    """H4 (T-28): *Vie asetukset…*, the view emptied, *Tuo asetukset…* with check boxes and the
    conversion with the imported choices; only letter codes into another state (a conflict and an
    unknown title); the exported file in ``kma kaava``'s core (``load_settings`` → ``build``)."""
    import yaml

    from kaavamaaraysavustaja.core import plan
    from kaavamaaraysavustaja.plugin.dialogs import ImportDialog

    mixed = "ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE"
    before = groups_and_codes(dock.project)
    codes, decisions = dict(page.settings.letter_codes), list(dock.session.decisions)

    # Vie asetukset…
    path = out / "asetukset" / "kaava_asetukset.yaml"
    written = page.export_settings(path)
    check(
        written == path
        and path.is_file()
        and dock.status.text().startswith("Asetukset tallennettu: kaava_asetukset.yaml ("),
        f"asetukset tallennettu ({dock.status.text()})",
    )
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    tasot = raw["teemat"][0]["tasot"]
    check(
        raw["versio"] == 2
        and raw["teemat"][0]["nimi"] == "Kaava"
        and tasot[0]["tiedosto"] == "../aineisto/kaavarajaus.gpkg"
        and len(tasot) == 5,
        f"teema ja polut suhteessa tiedostoon ({tasot[0]['tiedosto']})",
    )
    check(
        raw["kirjaintunnukset"].get(mixed) == "A/V"
        and len(raw["kirjaintunnukset"]) == len(codes)
        and len(raw["ratkaisut"]) == len(decisions)
        and any(item["tyyppi"] == "K16" for item in raw["ratkaisut"])
        and raw["kaava"]["kuvaus"] == "Savutestin kaava"
        and "srid" not in raw["kaava"],
        "kirjaintunnukset alkuperäisin otsikoin, ratkaisut (myös K16) ja kaavan tiedot",
    )
    check(page.export_settings(path) is None, "olemassa olevaa tiedostoa ei korvata kysymättä")
    check("on jo olemassa" in dock.iface.messageBar().messages[-1], "ilmoitus: tiedosto on jo olemassa")

    # The exported file in kma kaava (the same core: load_settings → read_sources → build)
    cli_settings = plan.load_settings(path)
    cli = plan.build(dock.kb, cli_settings, plan.read_sources(cli_settings)).project
    errors = [x for x in plan.check_lines(dock.kb, cli) if x.severity == "virhe"]
    check(
        groups_and_codes(cli) == before and plan.missing_letter_code_count(cli) == 0 and not errors,
        f"viety tiedosto toimii kma kaava -komennossa: samat ryhmät ja tunnukset ({[x.message for x in errors][:2]})",
    )

    # The view emptied (Uusi): the unsaved changes ask first (H6), Älä tallenna
    asked = []
    page.save_changes_answer = lambda text: asked.append(text) or "ala"
    page.new_project()
    check(
        len(asked) == 1 and asked[0].startswith("Teemaprojektissa on tallentamattomia muutoksia ("),
        f"Uusi kysyy tallentamattomista muutoksista ({asked})",
    )
    del page.save_changes_answer
    check(
        dock.project is None
        and not page.themes
        and not dock.session.decisions
        and not page.settings.letter_codes,
        "näkymä tyhjennetty",
    )

    # Tuo asetukset… with check boxes: first everything but the letter codes
    imported = page.read_settings_file(path)
    summary = page.import_summary(imported)
    check(
        summary.text == f"{len(codes)} kirjaintunnusta, {len(decisions)} ratkaisua, kaavan tiedot, 4 tasoa"
        and not summary.conflicts
        and not summary.missing_layers,
        f"yhteenveto: {summary.text}",
    )
    dialog = ImportDialog(summary, page)
    check(
        set(dialog.checks) == set(plan.SETTINGS_PARTS)
        and not dialog.checks["linjaukset"].isEnabled()
        and dialog.chosen() == {"tasot", "kaava", "ratkaisut", "kirjaintunnukset"},
        "rasti jokaiselle osalle; linjauksia ei tiedostossa",
    )
    dialog.checks["kirjaintunnukset"].setChecked(False)
    notice = page.import_settings(imported, dialog.chosen())
    check(
        theme_layers(page) == 4
        and page.themes[0].boundary.layer == "kaavarajaus"
        and page.description.text() == "Savutestin kaava"
        and len(dock.session.decisions) == len(decisions)
        and not page.settings.letter_codes,
        "tuonti täyttää tasot, kaavan tiedot ja ratkaisut, ei kirjaintunnuksia",
    )
    check(
        dock.project is None and "Valinnat odottavat muunnosta" in dock.status.text(),
        f"valinnat odottavat muunnosta ({dock.status.text()})",
    )
    check(
        notice.text == f"{len(decisions)} ratkaisua, kaavan tiedot, 4 tasoa, 1 uusi teema",
        f"tiedote: {notice.text}",
    )
    page.convert()
    check(
        dock.project is not None and plan.missing_letter_code_count(dock.project) == 4,
        "muunnos tuoduin ratkaisuin; kirjaintunnukset puuttuvat vielä",
    )
    # … then the letter codes: the plan is converted again at once (H2)
    dialog = ImportDialog(page.import_summary(imported), page)
    for key, box in dialog.checks.items():
        box.setChecked(key == "kirjaintunnukset")
    project = dock.project
    page.import_settings(imported, dialog.chosen())
    check(
        dock.project is not project
        and dock.status.text()
        == f"Asetukset tuotu: {len(codes)} kirjaintunnusta. Muunnos ajettu, kirjaintunnus puuttuu vielä 0 ryhmältä.",
        f"kirjaintunnusten tuonti ajaa muunnoksen ({dock.status.text()})",
    )
    check(
        groups_and_codes(dock.project) == before and page.settings.letter_codes == codes,
        "tuoduin valinnoin samat ryhmät ja tunnukset kuin ennen vientiä",
    )

    # Only letter codes into another state: a conflict and an unknown title
    other = next(k for k in codes if k != plan.fold_key(mixed))
    title = page.settings.headings[other]
    plan.set_letter_codes(page.settings, {title: ""})
    small = out / "asetukset" / "tunnukset.yaml"
    small.write_text(
        yaml.safe_dump(
            {"kirjaintunnukset": {mixed: "A/V-x", "KESÄMÖKKIALUE": "RM", title: codes[other]}},
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    imported = page.read_settings_file(small)
    summary = page.import_summary(imported)
    check(
        summary.text == "3 kirjaintunnusta"
        and summary.conflicts
        == [f"Kirjaintunnus {mixed}: sinun valintasi A/V, tiedostossa A/V-x (sinun valintasi jää)."]
        and summary.unknown_headings == ["KESÄMÖKKIALUE"],
        f"pelkät kirjaintunnukset: ristiriita ja tuntematon otsikko ({summary.conflicts}, {summary.unknown_headings})",
    )
    dialog = ImportDialog(summary, page)
    check(
        dialog.chosen() == {"kirjaintunnukset"} and "KESÄMÖKKIALUE" in dialog.details.text(),
        "vain kirjaintunnusten rasti; tuntematon otsikko näkyy",
    )
    page.import_settings(imported, dialog.chosen())
    check(
        page.settings.letter_codes[plan.fold_key(mixed)] == "A/V"
        and page.settings.letter_codes[other] == codes[other]
        and plan.fold_key("KESÄMÖKKIALUE") not in page.settings.letter_codes
        and dock.status.text()
        == "Asetukset tuotu: 1 kirjaintunnus. Ristiriitoja 1: omat valintasi jäivät voimaan. Muunnos ajettu, "
        "kirjaintunnus puuttuu vielä 0 ryhmältä.",
        f"ristiriita ei korvaa omaa tunnusta ({dock.status.text()})",
    )
    check(
        "ristiriitoja 1, tuntemattomia otsikoita 1" in dock.iface.messageBar().messages[-1],
        "ristiriidat ilmoitetaan",
    )
    page.show_review_tab()
    select_unit(dock, mixed)
    check(
        "Tuoduissa asetuksissa (tunnukset.yaml) tunnus on A/V-x." in dock.review.lc_basis.text(),
        f"tuotu tunnus näkyy kysymys- ja muokkausosassa ({dock.review.lc_basis.text()})",
    )


def national_map_checks(page, out: Path) -> None:
    """*Näytä kansallinen kaava kartalla* (ADR-0032 part F) in the panel Teemaprojekti."""
    from qgis.core import QgsMapRendererParallelJob, QgsMapSettings
    from qgis.PyQt.QtCore import QSize

    tree = QgsProject.instance().layerTreeRoot()

    def layers():
        group = tree.findGroup("Kansallinen kaava")
        return [n.layer() for n in group.findLayers()] if group else []

    page.update_national_map()
    check(not layers(), "Kansallinen kaava: tasoja ei tehdä itsestään")
    page.show_national_map()
    made = layers()
    check(
        [x.name() for x in made] == ["Pisteet", "Viivat", "Osa-alueet", "Aluevaraukset"]
        and all(x.providerType() == "memory" and x.customProperty("skipMemoryLayersCheck") for x in made),
        "Kansallinen kaava: neljä väliaikaista tasoa, joiden tallentamisesta QGIS ei kysy",
    )
    count = sum(x.featureCount() for x in made)
    check(count >= len(page.project.features), f"Kansallinen kaava: kaikki kohteet kartalla ({count})")
    print("  " + page.national_info.text())
    print("  " + page.national_info.toolTip().replace("\n", "; "))
    check(
        all(x.renderer().type() == "RuleRenderer" and x.labelsEnabled() for x in made),
        "Kansallinen kaava: Arhon tyylit ja kirjaintunnukset",
    )
    check(
        all(
            r.label() == "Ei Arhon tyyliä"
            for x in made
            for r in x.renderer().rootRule().children()
            if r.isElse()
        ),
        "Kansallinen kaava: kohde ilman tyyliä harmaalla",
    )
    settings = QgsMapSettings()
    settings.setLayers(made)
    settings.setDestinationCrs(made[3].crs())
    extent = made[3].extent()
    extent.scale(1.1)
    settings.setExtent(extent)
    settings.setOutputSize(QSize(900, 700))
    job = QgsMapRendererParallelJob(settings)
    job.start()
    job.waitForFinished()
    job.renderedImage().save(str(out / "kansallinen_kaava.png"))
    check(not job.errors(), "Kansallinen kaava piirtyy ilman virheitä")
    group = tree.findGroup("Kansallinen kaava")
    group.setItemVisibilityChecked(False)
    page.convert()
    check(
        [x.id() for x in layers()] == [x.id() for x in made]
        and sum(x.featureCount() for x in layers()) == count
        and not group.isVisible(),
        "Kansallinen kaava: uusi muunnos päivittää samat tasot, näkyvyys säilyy",
    )
    tree.removeChildNode(group)
    page.convert()
    check(not layers(), "Kansallinen kaava: poistettua ryhmää ei tehdä uudelleen")
    page.show_national_map()
    check(len(layers()) == 4, "Kansallinen kaava: painike tekee tasot uudelleen")


def unfinished_work(plugin, iface, out: Path):
    """H6 (T-28): Tallenna and Avaa on the tool row (the second save asks no name), a change
    writes the recovery file and marks the QGIS project changed, closing QGIS asks (Peruuta
    keeps it open, Älä tallenna closes), a new panel offers the recovery and Jatka restores it,
    QgsProject.write saves the conversion project next to it and opening offers it, and
    changing the QGIS project keeps the changes in the recovery file. Returns the new plugin."""
    from qgis.PyQt.QtWidgets import QToolButton

    from kaavamaaraysavustaja import classFactory
    from kaavamaaraysavustaja.core import panels, recovery
    from kaavamaaraysavustaja.core.model import ConversionProject

    dock = plugin.theme_panel
    page = dock.page
    folder = Path(os.environ["KMA_PALAUTUSKANSIO"]) / page.recovery_subfolder  # the panel's own
    qgis_project = QgsProject.instance()

    # Tallenna on the tool row, not in step 1; the first time asks the name, the second does not
    step1 = page.steps.widget(0)
    check(
        isinstance(page.save_button, QToolButton)
        and not step1.isAncestorOf(page.save_button)
        and [a.text() for a in page.save_button.menu().actions()]
        == ["Tallenna nimellä…", "Tallenna vain kaavan asetukset…"]
        and [a.text() for a in page.open_button.menu().actions()] == ["Avaa vain kaavan asetukset…"]
        and not any(b.text().startswith("Tallenna projekti") for b in page.buttons),
        "Tallenna ja Avaa työkalurivillä, Tallenna nimellä… valikossa",
    )
    asked = []
    target = out / "tallennus" / "oma.kma.json"
    page.ask_save = lambda **_: asked.append(1) or panels.SaveChoice(target)
    page.tracker.reset()
    check(page.save() and target.is_file() and len(asked) == 1, "ensimmäinen Tallenna kysyy nimen")
    page.description.setText("Savutestin kaava H6")
    page.save_form()
    check(page.tracker.has_unsaved, "muutos: tallentamattomia muutoksia")
    check(page.save() and len(asked) == 1, "toinen Tallenna ei kysy nimeä")
    saved = ConversionProject.load(target)
    check(
        saved.plan_source.plan.get("kuvaus") == "Savutestin kaava H6" and not page.tracker.has_unsaved,
        "toinen tallennus samaan tiedostoon, tila puhdas",
    )
    page.save_as_action.trigger()
    check(len(asked) == 2, "Tallenna nimellä… kysyy nimen")
    # Tallenna vain kaavan asetukset…: a settings file, the project stays
    recipe = out / "tallennus" / "resepti.kma.json"
    page.ask_save = lambda **_: panels.SaveChoice(recipe, panels.SAVE_SETTINGS)
    written = recipe.with_name("resepti.yaml")
    check(
        page.save_settings_as()
        and written.is_file()
        and not recipe.exists()
        and page.tracker.saved_path == target,
        "Tallenna vain kaavan asetukset… kirjoittaa asetustiedoston (.yaml)",
    )
    del page.ask_save

    # A change: the dock and the QGIS project are marked, the recovery file is written (no pause here)
    qgis_project.setDirty(False)
    page.description.setText("Keskeneräinen")
    page.save_form()
    check(
        qgis_project.isDirty()
        and recovery.UNSAVED in dock.windowTitle()
        and not dock.session.unsaved.isHidden()
        and page._recovery_timer.isActive(),
        f"muutos merkitsee paneelin ja QGIS-projektin ({dock.windowTitle()})",
    )
    written = page.write_recovery_now()
    item = recovery.read_recovery(written)
    check(
        written.parent == folder
        and written.name == "Eteläinen_vaiheyleiskaava_2025-2029.palautus.json"
        and item.saved_path == target
        and recovery.is_newer(item)
        and item.project.plan_source.plan.get("kuvaus") == "Keskeneräinen",
        f"palautustiedosto kirjoitettu ({written})",
    )

    # Closing QGIS's main window: Peruuta keeps it open, Älä tallenna closes
    window = iface.mainWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.show()
    questions = []
    page.save_changes_answer = lambda text: questions.append(text) or "peruuta"
    check(not window.close() and window.isVisible(), "sulkeminen kysyy, Peruuta jättää ikkunan auki")
    check(
        questions and "Tallennetaanko?" in questions[0] and "ratkaisua" in questions[0],
        f"kysymys: {questions[0] if questions else None}",
    )
    check(page.tracker.has_unsaved and written.exists(), "muutokset ja palautus säilyvät")
    page.save_changes_answer = lambda text: questions.append(text) or "ala"
    check(window.close() and not window.isVisible(), "Älä tallenna sulkee ikkunan")
    check(not page.tracker.has_unsaved and not written.exists(), "Älä tallenna: palautus poistettu")
    del page.save_changes_answer
    questions.clear()
    page.save_changes_answer = lambda text: questions.append(text) or "peruuta"
    window.show()
    check(window.close() and not questions, "ilman muutoksia sulkeminen ei kysy")
    del page.save_changes_answer

    # QGIS is closed by force: the recovery file stays; a new dock offers it and Jatka restores
    page.description.setText("Kaatumisen jälkeen")
    page.save_form()
    rows, decisions = page.table.rowCount(), list(dock.session.decisions)
    written = page.write_recovery_now()
    plugin.unload()
    check(
        page._close_guard is None and not page._qgis_connected,
        "unload irrottaa signaalit ja tapahtumasuodattimen",
    )
    check(written.exists(), "palautustiedosto säilyy paneelin sulkemisen jälkeen")
    plugin = classFactory(iface)
    plugin.initGui()
    plugin.toggle_theme_panel(True)
    dock = plugin.theme_panel
    dock.session.run_synchronously = True
    page = dock.page
    offered = []
    page.resume_answer = lambda item: offered.append(recovery.resume_question(item)) or "jatka"
    QCoreApplication.processEvents()  # the offer is queued when the panel opens
    check(
        len(offered) == 1
        and offered[0].startswith("Edellinen kaava jäi kesken (")
        and "Jatketaanko?" in offered[0],
        f"uusi paneeli tarjoaa palautusta ({offered})",
    )
    check(
        theme_layers(page) == 4
        and page.table.rowCount() == rows
        and dock.session.decisions == decisions
        and page.description.text() == "Kaatumisen jälkeen"
        and dock.project is not None
        and page.tracker.has_unsaved
        and page.tracker.saved_path == target,
        "Jatka palauttaa tasot, ryhmät, ratkaisut ja kaavan tiedot",
    )
    del page.resume_answer

    # The QGIS project saved: the conversion project next to it, only its path into the QGIS project
    qgs = out / "qgis" / "kaava.qgz"
    qgs.parent.mkdir(parents=True, exist_ok=True)
    check(qgis_project.write(str(qgs)), "QGIS-projekti tallennettu")
    beside = out / "qgis" / "kaava.kma.json"
    check(beside.is_file(), "muunnosprojekti QGIS-projektin vieressä")
    check(
        ConversionProject.load(beside).plan_source.plan.get("kuvaus") == "Kaatumisen jälkeen"
        and ConversionProject.load(target).plan_source.plan.get("kuvaus") == "Kaatumisen jälkeen",
        "sama tila myös käyttäjän omassa tiedostossa",
    )
    check(
        qgis_project.entryList(recovery.QGIS_SCOPE, "") == [recovery.QGIS_KEY]
        and qgis_project.readEntry(recovery.QGIS_SCOPE, recovery.QGIS_KEY, "")[0] == "kaava.kma.json",
        "QGIS-projektiin vain muunnosprojektin polku",
    )
    check(not page.tracker.has_unsaved and not qgis_project.isDirty(), "tallennuksen jälkeen ei muutoksia")
    check(not list(folder.glob("*.palautus.json")), "tallennus poisti palautustiedoston")

    # Opening the QGIS project offers its conversion project
    asked_open = []
    page.open_sidecar_answer = lambda path: asked_open.append(path) or True
    check(qgis_project.read(str(qgs)), "QGIS-projekti avattu")
    QCoreApplication.processEvents()
    check(asked_open == [beside], f"avaus tarjoaa muunnosprojektia ({asked_open})")
    check(
        theme_layers(page) == 4
        and page.table.rowCount() == rows
        and dock.session.decisions == decisions
        and not page.tracker.has_unsaved
        and page.tracker.saved_path == beside,
        "muunnosprojekti avattu QGIS-projektin vierestä",
    )
    del page.open_sidecar_answer

    # Another QGIS project (cannot be cancelled): the changes go to the recovery file, the user is told
    page.description.setText("Ennen projektin vaihtoa")
    page.save_form()
    qgis_project.clear()
    QCoreApplication.processEvents()
    left = list(folder.glob("*.palautus.json"))
    check(
        len(left) == 1
        and "palautustiedostoon" in iface.messageBar().messages[-1]
        and not page.themes
        and not page.tracker.has_unsaved,
        f"QGIS-projektin vaihto: muutokset palautustiedostoon ({iface.messageBar().messages[-1][:60]}…)",
    )
    item = recovery.latest_recovery(folder)
    page.resolve_recovery(item, "alusta")
    check(not left[0].exists(), "Aloita alusta poistaa palautustiedoston")
    return plugin


def run(out: Path) -> None:
    from qgis.core import Qgis

    from kaavamaaraysavustaja import classFactory
    from kaavamaaraysavustaja.core import panels, plan
    from kaavamaaraysavustaja.core.model import ConversionProject

    print(f"QGIS {Qgis.QGIS_VERSION}")
    data = out / "aineisto"
    data.mkdir(parents=True, exist_ok=True)
    project = QgsProject.instance()
    for name in LAYERS:
        shutil.copy(ROOT / "tests" / "data" / f"{name}.gpkg", data / f"{name}.gpkg")
        layer = QgsVectorLayer(f"{data / f'{name}.gpkg'}|layername={name}", name, "ogr")
        check(layer.isValid(), f"taso {name} latautuu")
        project.addMapLayer(layer)
    yaml_settings = plan.load_settings(ROOT / "tests" / "data" / "kaava_asetukset.yaml")

    iface = PlanIface()
    plugin = classFactory(iface)
    plugin.initGui()
    plugin.toggle_theme_panel(True)
    dock = plugin.theme_panel  # the panel Teemaprojekti (ADR-0029)
    dock.session.run_synchronously = True
    page = dock.page
    check(
        plugin.dock is None
        and [page.steps.tabText(n) for n in range(page.steps.count())] == list(panels.THEME_STEPS),
        "kaava tehdään paneelissa Teemaprojekti, ei telakassa",
    )

    # 1 Tasot: one-map data is one theme (ADR-0028, K-10)
    page.refresh_layers()
    check(
        page.theme_table.rowCount() == 0 and "+ Uusi teema" in page.layers_hint.text(),
        "tyhjä teemataulukko neuvoo: + Uusi teema…",
    )
    by_name = {layer.name(): layer for layer in project.mapLayers().values()}
    page.new_theme("Kaava", [by_name[name] for name in LAYERS])
    theme = page.themes[0]
    check(
        theme.boundary is not None
        and theme.boundary.layer == "kaavarajaus"
        and (theme.boundary.name_field, theme.boundary.number_field) == ("kaavan_nimi", "kunnan_kaava_nro"),
        "rajaustaso tunnistetaan nimestä, nimi- ja numerokenttä arvataan",
    )
    check(
        (theme.boundary.general_title_field, theme.boundary.general_text_field)
        == ("yleismaaraykset_otsikko", "yleismaaraykset_teksti"),
        "yleismääräysten otsikko- ja tekstikenttä arvataan (K-4)",
    )
    roles = [layer.role for layer in theme.layers]
    check(
        roles == ["aluevaraukset", "taydentavat", "viivat", "pisteet"],
        f"roolit tunnistetaan nimestä ({roles})",
    )
    first = theme.layers[0]
    check(
        (first.title_field, first.text_field, first.name_field)
        == ("kaavamaarays_otsikko", "kaavamaarays_teksti", None),
        "otsikko- ja tekstikenttä arvataan, nimikenttää ei valita (K-6)",
    )
    cells = [page.theme_table.cellWidget(0, c).text() for c in range(page.theme_table.columnCount())]
    check(
        cells[0] == "Kaava" and cells[1] == "✓ yleism." and cells[2].isdigit() and cells[-1].startswith("–"),
        f"teemataulukon rivi ({cells})",
    )
    check(page.main_row.isHidden(), "yhden teeman aineistossa ei pääteeman valintaa")
    page.set_layer_fields("Kaava", "kaavarajaus", {"kaavarajaus": {"general_text_field": None}})
    check(
        theme.boundary.general_text_field == "" and page.theme_table.cellWidget(0, 1).text() == "✓",
        "Kentät…: yleismääräysten teksti (ei valittu)",
    )
    page.refresh_layers()
    check(
        page.themes[0].boundary.general_text_field == "", "valinta (ei valittu) säilyy, kun tasot päivitetään"
    )
    page.set_layer_fields(
        "Kaava", "kaavarajaus", {"kaavarajaus": {"general_text_field": "yleismaaraykset_teksti"}}
    )
    theme = page.themes[0]

    # 2 Määräykset
    page.gather()
    check(page.data is not None and len(page.data.features) == 38, "38 kohdetta luettu QGIS-tasoilta")
    check(page.data.features[0].srid == "3067", "kohteet muunnettu EPSG:3067:ään")
    check(page.table.rowCount() > 30, f"ryhmätaulukossa {page.table.rowCount()} ryhmää")
    last = page.table.rowCount() - 1
    check(
        page.table.item(last, 1).text() == "Yleismääräys"
        and page.table.item(last, 2).text() == "koko kaava-alue"
        and page.table.item(last, 0).text() == "YLEISMÄÄRÄYKSET",
        "taulukon viimeisellä rivillä yleismääräykset (koko kaava-alue)",
    )
    check(
        "Yleismääräysryhmä YLEISMÄÄRÄYKSET" in page.groups_summary.text(),
        "yhteenveto kertoo yleismääräyksistä",
    )
    check(
        len(page.merge_groups) == 1 and page.merge_groups[0][0].heading == MIXED, "lähes samat: kysymys K16"
    )
    view, group = page.merge_groups[0]
    check(group.checkedButton().property("option_id") == "erilliset", "K16 oletuksena erilliset ryhmät")
    page.save_merge(view, group)
    check(
        any(d.kind == "K16" and d.option == "erilliset" for d in dock.session.decisions),
        "K16-valinta päätöslokiin",
    )
    # K5: the test choices as if answered; the two holiday home areas are answered in the card (H2).
    held = [d for d in yaml_settings.decisions if "LOMA-ASUNTOALUE" in (d.heading or "")]
    dock.session.decisions = [*dock.session.decisions, *(d for d in yaml_settings.decisions if d not in held)]

    # 3 Muunnos
    page.convert()
    project = dock.project
    check(project is not None and project.plan is not None, "kaava muunnettu")
    answer_in_card(dock, held, out)
    project = dock.project
    check(
        project.plan.srid == "3067" and first_x(project.features[0].geometry) < 1_000_000,
        "geometriat 3067:ssä",
    )
    check(dock.review.units.count() == len(project.units), "ryhmät näkyvät kysymys- ja muokkausosassa")
    national_map_checks(page, out)
    check(page.codes.rowCount() > 0, f"kirjaintunnuksettomia ryhmiä {page.codes.rowCount()}")
    letter_codes(dock, page)
    codes = {  # the test choices of kaava_asetukset.yaml (kirjaintunnukset), as Muokkaa would save them
        page.codes.item(n, 0).text(): yaml_settings.letter_codes.get(
            plan.fold_key(page.codes.item(n, 0).text()), ""
        )
        for n in range(page.codes.rowCount())
    }
    plan.set_letter_codes(page.settings, codes)
    page.changed()
    page.convert()
    check(
        plan.missing_letter_code_count(dock.project) == 0 and page.missing_codes.isHidden(),
        "kaikki Ryhdin vaatimat kirjaintunnukset annettu, yhteenvedon linkki piilossa",
    )
    project = dock.project
    lines = plan.check_lines(dock.kb, project)
    errors = [x for x in lines if x.severity == "virhe"]
    check(not errors, f"ei sääntövirheitä ({[x.message for x in errors][:2]})")
    check("Virheitä 0" in page.checks.toPlainText(), "säännöt vakavuuksittain vaiheessa 3 Muunnos")
    row = next(n for n in range(page.table.rowCount()) if MIXED in page.table.item(n, 0).text())
    page.table.selectRow(row)
    layer = page.layer_map()["kaava_aluevaraukset"]
    check(
        layer.selectedFeatureCount() == 1 and iface.canvas.extent is not None,
        "rivin kohteet valitaan kartalla",
    )
    general = [u for u in project.units if u.kind == "yleismaarays"]
    check(len(general) == 1 and general[0].proposal.kind == "yleismaarays", "yleismääräysryhmä muunnettu")
    row = next(n for n in range(page.table.rowCount()) if page.table.item(n, 1).text() == "Yleismääräys")
    page.table.selectRow(row)
    boundary_layer = page.layer_map()["kaavarajaus"]
    check(
        boundary_layer.selectedFeatureCount() == 1 and "koko kaava-aluetta" in dock.status.text(),
        "yleismääräysrivi valitsee aluerajauksen kartalla",
    )
    check(
        dock.review.units.currentItem() is not None
        and dock.review.units.currentItem().data(Qt.ItemDataRole.UserRole) == general[0].id,
        "yleismääräysryhmä valittuna kysymys- ja muokkausosassa",
    )
    dock.session.host.rerun()  # Aja uudelleen ratkaisuin
    check(
        dock.project is not project and dock.project.plan is not None,
        "Aja uudelleen ratkaisuin muuntaa kaavan",
    )
    project = dock.project

    # The plan information (step 4 Tarkistus of the panel Teemaprojekti)
    page.steps.setCurrentIndex(panels.STEP_CHECKS)
    check(page.plan_type.currentText() == "Vaiheyleiskaava", "kaavalaji ehdotetaan nimestä (Vaiheyleiskaava)")
    check(
        "Yleismääräysryhmä YLEISMÄÄRÄYKSET aluerajauksen kentistä" in page.general_info.text(),
        "kaavan tiedoissa yleismääräysten lähde",
    )
    check(
        page.scale.value() == 8000 and page.lifecycle.currentText() == "03 Valmistelu",
        "oletukset tietopohjasta",
    )
    # H5 (T-28): every lifecycle and legal effect has its name from the code list, the description as a hint
    lifecycles = [page.lifecycle.itemText(n) for n in range(page.lifecycle.count())]
    legal = [page.legal.itemText(n) for n in range(page.legal.count())]
    check(
        len(lifecycles) == 17
        and "04 Kaavaehdotus" in lifecycles
        and not any("koodi" in t for t in lifecycles),
        f"elinkaaren tiloilla nimet koodistosta ({lifecycles[3:5]})",
    )
    check(
        "1 Oikeusvaikutteinen yleiskaava" in legal and not any("koodi" in t for t in legal),
        f"oikeusvaikutteisuudella nimet koodistosta ({legal[:2]})",
    )
    tip = page.lifecycle.itemData(3, Qt.ItemDataRole.ToolTipRole) or ""
    check("ehdotus" in tip.lower(), f"kuvaus vihjeenä ({tip[:40]}…)")
    check("kaavaelinkaari, versio 2024-02-29" in page.lifecycle.toolTip(), "vihjeessä koodisto ja versio")
    check(
        page.code_conflicts.isHidden() and not page.code_conflicts.text(),
        "ei Ryhdin ja koodiston ristiriitaa",
    )
    page.lifecycle.setCurrentIndex(3)
    check("Kaavaehdotus" in page.lifecycle.toolTip(), "valitun tilan kuvaus vihjeessä")
    page.lifecycle.setCurrentIndex(2)
    page.description.setText("Savutestin kaava")
    page.save_form()
    check(dock.project.plan.description == "Savutestin kaava", "kaavan tiedot päivittyvät")

    # H4: the settings to a file and back
    check(
        [b.text() for b in page.buttons[:3]] == ["Tallenna", "Avaa…", "Uusi"],
        f"työkalurivi ({[b.text() for b in page.buttons[:3]]})",
    )
    outer = page.save_button.parentWidget().layout()
    grid = next(  # the tool grid of the save button
        outer.itemAt(n).layout()
        for n in range(outer.count())
        if outer.itemAt(n).layout() is not None and outer.itemAt(n).layout().indexOf(page.save_button) >= 0
    )

    def cell(widget):
        row, column, _, _ = grid.getItemPosition(grid.indexOf(widget))
        return row, column

    check(
        [cell(b) for b in (page.new_button, page.open_button, page.save_button)] == [(0, 0), (0, 1), (0, 2)]
        and grid.rowCount() == 1,
        "yksi rivi: Uusi, Avaa… ja Tallenna (asetukset nuolivalikoissa)",
    )
    texts = [page.tools_help.text()] + [b.toolTip() for b in page.buttons[:3]]
    check(
        "resepti" in page.tools_help.text()
        and "Muokkaa-välilehden muutokset eivät siirry" in page.tools_help.text()
        and not any("kma kaava" in t for t in texts),
        "selitysrivi: projekti ja asetukset (resepti), ei komentorivin mainintaa",
    )
    # Avaa… → vain kaavan asetukset from a saved project: the same summary as from a settings file
    from kaavamaaraysavustaja.core import recovery

    source_file = recovery.save_project(page.current_state(), out / "asetuslahde.kma.json")
    from_project = page.read_settings_file(source_file)
    check(
        from_project is not None and "tasot" in from_project.parts and page.import_summary(from_project).text,
        "Avaa… → vain kaavan asetukset lukee asetukset myös projektista",
    )
    settings_file(dock, page, out)
    check(dock.project.plan.description == "Savutestin kaava", "tuodut kaavan tiedot muunnoksessa")

    # Saving and opening
    saved = out / "kaava.kma.json"
    decisions = list(dock.session.decisions)
    page.save_project(saved)
    rows_before = page.table.rowCount()
    page.reset()
    check(not page.themes and page.table.rowCount() == 0, "näkymä tyhjennetty")
    page.open_project(ConversionProject.load(saved))
    check(
        theme_layers(page) == 4 and page.themes[0].boundary.layer == "kaavarajaus",
        "avaus: tasot ja kentät palautuvat",
    )
    check(
        page.table.rowCount() == rows_before and dock.session.decisions == decisions,
        "avaus: ryhmät ja ratkaisut samat",
    )
    check(page.description.text() == "Savutestin kaava", "avaus: kaavan tiedot samat")
    check(dock.project.plan.srid == "3067", "avaus: koordinaattijärjestelmä sama")
    page.convert()
    final = plan.validate_local(dock.kb, dock.project)
    check(final.ok, "avattu projekti muunnetaan uudelleen ilman virheitä")
    page.save_project(saved)

    # The panel Kaavan kokoaminen: the plan of one theme project (ADR-0029 R3)
    plugin.toggle_assembly_panel(True)
    plugin._connect()  # the callbacks are set on the next turn of the event loop
    assembly = plugin.assembly_panel
    assembly.session.run_synchronously = True
    apage = assembly.page
    check(apage.from_open_theme_project(), f"Kokoa avoimesta teemaprojektista ({assembly.status.text()})")
    final = plan.validate_local(assembly.kb, assembly.project)
    check(final.ok and assembly.project.plan.description == "Savutestin kaava", "koottu kaava ilman virheitä")
    final_stem = "kaava_3067"
    exports = out / "vienti"
    shutil.rmtree(exports, ignore_errors=True)
    apage.folder.setText(str(exports))
    apage.stem.setText(final_stem)
    apage.export()
    check((exports / f"{final_stem}.ryhti.json").is_file(), "koottu kaava viety")
    print(f"Kaavan Ryhti-JSON: {exports / f'{final_stem}.ryhti.json'}")
    # 5 Vienti of the assembled plan: not replaced, the same keys, another coordinate system
    exports = out / "vienti_uusi"
    apage.folder.setText(str(exports))
    apage.stem.setText(plan.suggested_export_stem(assembly.project))
    check(apage.srid.currentData() == "3067", "viennin koordinaattijärjestelmä oletuksena 3067")
    apage.export()
    files = sorted(p.name for p in exports.iterdir())
    stem = plan.suggested_export_stem(assembly.project)  # dated (ADR-0030 K-8 a)
    # Ryhti JSON and report; the conversion project is not exported (ADR-0030 3.11)
    check(
        files == sorted([f"{stem}.ryhti.json", f"{stem}_raportti.html", f"{stem}_raportti.md"]),
        f"viety Ryhti-JSON ja raportti, ei muunnosprojektia ({files})",
    )
    plan_json = json.loads((exports / f"{stem}.ryhti.json").read_text(encoding="utf-8"))
    check(plan_json["geographicalArea"]["srid"] == "3067", "Ryhti-JSON EPSG:3067:ssä")
    apage.export()
    again = json.loads((exports / f"{stem}_2.ryhti.json").read_text(encoding="utf-8"))
    check(again["planKey"] == plan_json["planKey"], "uusi vienti ei korvaa tiedostoja, avaimet pysyvät")
    check(
        [o["planObjectKey"] for o in again["planObjects"]]
        == [o["planObjectKey"] for o in plan_json["planObjects"]],
        "kohteiden avaimet pysyvät",
    )
    check(
        [g["generalRegulationGroupKey"] for g in again.get("generalRegulationGroups", [])]
        == [g["generalRegulationGroupKey"] for g in plan_json.get("generalRegulationGroups", [])]
        and len(plan_json.get("generalRegulationGroups", [])) == 1,
        "yleismääräysryhmä viedään, avain pysyy",
    )
    check("ei virheitä" in assembly.status.text(), f"tarkistus: {assembly.status.text()}")
    apage.srid.setCurrentIndex(apage.srid.findData("3878"))
    apage.validate()
    check(
        assembly.project.plan.srid == "3878" and first_x(assembly.project.features[0].geometry) > 1e7,
        "vaihto 3878:aan",
    )
    check(
        any(x.rule_id == "R-28" for x in plan.check_lines(assembly.kb, assembly.project)),
        "Arho-huomio R-28 (ei 3067)",
    )
    apage.srid.setCurrentIndex(apage.srid.findData("3067"))
    apage.validate()
    check(assembly.project.plan.srid == "3067", "takaisin 3067:ään")

    tree = QgsProject.instance().layerTreeRoot()
    check(tree.findGroup("Kansallinen kaava") is None, "Teemaprojektin tyhjennys poisti tasot")
    page.show_national_map()
    group = tree.findGroup("Kansallinen kaava")
    check(group.customProperty("kma/paneeli") == "teemaprojekti", "tasot ovat Teemaprojektin")
    apage.show_national_map()
    check(
        group.customProperty("kma/paneeli") == "kokoaminen" and "kaavakohdetta" in apage.national_info.text(),
        "Kaavan kokoaminen näyttää koko kaavan samoilla tasoilla",
    )
    apage.save_changes_answer = lambda text: "ala"
    apage.new_project()
    check(
        QgsProject.instance().layerTreeRoot().findGroup("Kansallinen kaava") is None,
        "Kaavan kokoaminen: Uusi poistaa kansallisen kaavan tasot",
    )
    del apage.save_changes_answer
    plugin.toggle_assembly_panel(False)

    qgis_smoke.show_offscreen(dock)
    for index in range(page.steps.count()):
        page.steps.setCurrentIndex(index)
        QCoreApplication.processEvents()
        dock.grab().save(str(out / f"kaava_{index + 1}.png"))
    check(dock.width() <= 370, f"kapea paneeli ({dock.width()} px)")
    qgis_smoke.hide_offscreen(dock)
    plugin = unfinished_work(plugin, iface, out)
    plugin.unload()
    print(f"Kaavan savutesti läpi. Tiedostot: {out}")


def main() -> int:
    QCoreApplication.setOrganizationName("KMA-savutesti")
    QCoreApplication.setApplicationName("KMA-savutesti")
    os.environ.setdefault("QGIS_AUTH_DB_DIR_PATH", tempfile.mkdtemp(prefix="kma_auth_"))
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="kma_kaava_"))
    # The recovery files (T-28 H6) into the output folder, not into the user's QGIS profile.
    os.environ["KMA_PALAUTUSKANSIO"] = str(out.resolve() / "palautus")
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
