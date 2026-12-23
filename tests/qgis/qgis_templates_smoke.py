"""Smoke test of the dock tab *Kaavakohdepohjat* (ADR-0026, part 5B) with QGIS's own Python.

Run locally (OSGeo4W, not in CI)::

    $env:QT_QPA_PLATFORM="offscreen"
    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_templates_smoke.py [output folder]

or through pytest: ``KMA_QGIS_PYTHON=C:\\OSGeo4W\\bin\\python-qgis.bat pytest -m qgis``.

The tab opens; the test library (``tests/data/kaavakohdepohjat.yaml``) loads and its templates
are grouped by Arho's layer; a group library gives its groups to *Lisää ryhmä…*; templates are
made from a text conversion (chosen with check boxes; a template already in the library is not
preselected again); the buttons stay disabled while a task runs; a new template gets a group,
its feature type is changed and checked again at once (nothing removed, the advice shown); the
library is saved (incomplete templates only when chosen, an existing file not replaced without
asking); an unknown layer is kept until a type is chosen, which removes the block; the saved
library is read again and saved to its own file; closing asks, and after a forced close a new
dock offers the recovery. No network, no API key; the recovery file goes into the output folder.
"""

from __future__ import annotations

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
import yaml  # noqa: E402
from qgis.core import QgsApplication  # noqa: E402
from qgis.PyQt.QtCore import QCoreApplication  # noqa: E402
from qgis_smoke import Iface, check  # noqa: E402

LEGEND = """\
@kartta Kartta 1 - Maankäyttö
TYÖPAIKKOJEN ALUE
Alue varataan työpaikoille.
TUULIVOIMALAN ALUE
Alueelle saa sijoittaa tuulivoimaloita.
"""


def run(out: Path) -> None:
    from qgis.core import Qgis

    from kaavamaaraysavustaja import classFactory
    from kaavamaaraysavustaja.core import template_dock, templates

    print(f"QGIS {Qgis.QGIS_VERSION}")
    folder = Path(os.environ["KMA_PALAUTUSKANSIO"])
    library_file = out / "kirjastot" / "kaavakohdepohjat.yaml"
    library_file.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "tests" / "data" / "kaavakohdepohjat.yaml", library_file)

    iface = Iface()
    plugin = classFactory(iface)
    plugin.initGui()
    plugin.toggle_dock(True)
    dock = plugin.dock
    dock.run_synchronously = True
    page = dock.templates_page
    check(dock.tabs.tabText(3) == "Arhon kaavakohdepohjat", "telakassa on välilehti Arhon kaavakohdepohjat")
    dock.tabs.setCurrentWidget(page)
    check(
        page.library is None and not page.save_button.isEnabled(), "aluksi ei kirjastoa, Tallenna ei käytössä"
    )

    # Avaa kirjasto…: the test library
    page.ask_open_path = lambda: str(library_file)
    page.open_library_file()
    sections = [page.tree.topLevelItem(n).text(0) for n in range(page.tree.topLevelItemCount())]
    check(sections == ["Aluevaraus (1)", "Pisteet (1)"], f"pohjat kohdetyypeittäin ({sections})")
    first = page.tree.topLevelItem(0).child(0).text(0)
    check(first.startswith("✔ TP Työpaikkojen alue"), f"merkki ja nimi ({first})")
    check("Testin kaavakohdepohjat (versio 4" in page.heading.text(), "kirjaston nimi ja versio otsikossa")
    check(page.name_field.text() == first.removeprefix("✔ "), "ensimmäinen pohja näkyy lomakkeessa")
    check(page.underground_combo.currentData() == "02", "maanalaisuus 02")
    check(
        page.group_list.count() == 2 and "Ryhti-säännöt" in page.check_label.text(), "ryhmät ja tarkistusrivi"
    )
    page.show_check()
    shown = page.result.toPlainText()
    check(first.removeprefix("✔ ") in shown and "Ryhti-säännöt" in shown, "Näytä: tarkistus selkokielellä")

    # A group library: told, its groups to Lisää ryhmä…, the open library stays
    data = yaml.safe_load(library_file.read_text(encoding="utf-8"))
    group_file = out / "kirjastot" / "ryhmat.yaml"
    group_file.write_text(
        yaml.safe_dump(
            {
                "format_version": 2,
                "name": "Ryhmät",
                "library_type": "regulation_group",
                "plan_regulation_groups": data["plan_objects"][1]["regulation_groups"],
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    check(
        page.open_path(group_file) and len(page.sources) == 1,
        "ryhmäkirjaston ryhmät Lisää ryhmä… -luetteloon",
    )
    check(
        "kaavamääräysryhmäkirjasto" in page.result.toPlainText()
        and page.library.name == "Testin kaavakohdepohjat",
        "ryhmäkirjastosta kerrotaan, avoin kirjasto säilyy",
    )

    # Tee pohjat muunnoksesta…: the text conversion, chosen with check boxes
    dock.input_kind.setCurrentIndex(dock.input_kind.findData("selite"))
    dock.text.setPlainText(LEGEND)
    dock.convert()
    check(dock.project is not None and len(dock.project.units) == 2, "tekstimuunnos tehty")
    offered = []
    page.choose_candidates = lambda found, notes: offered.extend(found) or [0]
    dock.tabs.setCurrentWidget(page)
    page.templates_from_conversion()
    check(
        offered and len(page.library.templates) == 3, f"yksi valittu pohja lisätty ({len(offered)} tarjottu)"
    )
    check(page.tracker.has_unsaved and "tallentamattomia" in page.heading.text(), "muutos merkitty")
    again = []
    page.choose_candidates = lambda found, notes: again.extend(found) or []
    page.templates_from_conversion()
    check(
        len(again) == len(offered) and not again[0].checked and "jo kirjastossa" in again[0].note,
        f"kirjastossa jo oleva pohja ei ole valmiiksi valittu ({again[0].note})",
    )
    check(len(page.library.templates) == 3, "mitään ei lisätty, kun mitään ei valittu")
    del page.choose_candidates

    # The dialog: rows preselected as offered; filled again (another library read), the rows
    # chosen so far stay chosen
    from qgis.PyQt.QtCore import Qt

    from kaavamaaraysavustaja.plugin.templates_page import ChoiceDialog

    rows = [("a", "", True), ("b", "", False), ("c", "", False)]
    dialog = ChoiceDialog(page, "Testi", "", rows)
    check(dialog.chosen() == [0], "valmiiksi valitut rivit valittuina, muut valitsematta")
    dialog.items.item(2).setCheckState(Qt.CheckState.Checked)
    dialog.fill([*rows, ("d", "", False)])
    check(dialog.chosen() == [0, 2], "uudelleen täytettäessä valinnat säilyvät")
    dialog.deleteLater()

    # While a task runs the buttons stay disabled, also when the list is shown again
    page.set_busy(True)
    page.refresh()
    check(
        not page.save_button.isEnabled()
        and not page.new_button.isEnabled()
        and not page.syke_button.isEnabled(),
        "työn aikana napit pysyvät pois käytöstä",
    )
    page.set_busy(False)
    check(page.save_button.isEnabled() and page.new_button.isEnabled(), "työn jälkeen napit käytössä")

    # Uusi pohja: a point with a group of the group library
    page.add_template()
    new = page.template()
    check(
        new.label == "Uusi pohja" and "✖" in page.check_label.text(), "uusi pohja ilman ryhmää: virhe (R-23)"
    )
    page.name_field.setText("Tuulivoimala 2")
    page._form_edited()
    page.type_combo.setCurrentIndex(page.type_combo.findData("piste"))
    check(new.feature_type == "piste" and new.layer_name == "Pisteet", "kohdetyyppi vaihdettu pisteeksi")
    choices = page.group_choices()
    sources = {c.source.split(":")[0] for c in choices}
    check(
        {"Tekstimuunnos", "Ryhmäkirjasto", "Avoin kirjasto"} <= sources,
        f"Lisää ryhmä…: lähteet näkyvät ({sorted(sources)})",
    )
    wanted = next(n for n, c in enumerate(choices) if c.source.startswith("Ryhmäkirjasto"))
    page.choose_groups = lambda found: [wanted]
    page.add_groups()
    check(len(new.groups) == 1 and page.group_list.count() == 1, "ryhmä lisätty pohjaan")
    check("✖" not in page.check_label.text(), f"pohja läpäisee säännöt ({page.check_label.text()})")
    page.add_groups()
    check(len(new.groups) == 1 and "on jo pohjassa" in dock.status.text(), "samaa ryhmää ei lisätä kahdesti")
    # The same group (letter code, title) with other content: asked whether to replace it everywhere
    import copy

    tp = page.library.templates[0].groups[0]
    other = copy.deepcopy(tp)
    other.raw = other.snapshot = None
    other.proposal.regulations = other.proposal.regulations[:1]
    page.sources.append(template_dock.GroupChoice(other.label, "Savutesti: muutettu", other))
    asked = []
    page.ask_replace = lambda text: asked.append(text) or None  # Peruuta
    page.choose_groups = lambda found: [n for n, c in enumerate(found) if c.source == "Savutesti: muutettu"]
    page.add_groups()
    check(
        len(asked) == 1
        and "eri sisältöisenä" in asked[0]
        and len(new.groups) == 1
        and len(tp.proposal.regulations) == 2,
        "eri sisältöinen samanniminen ryhmä: kysytään korvataanko kaikissa (Peruuta ei muuta)",
    )
    page.sources.pop()
    del page.choose_groups, page.ask_replace

    # Feature type changed: checked at once, the assistant tells what to change and removes nothing
    page.current = 0
    page.show_template()
    area = page.template()
    groups_before = [g.label for g in area.groups]
    page.type_combo.setCurrentIndex(page.type_combo.findData("piste"))
    check(
        "✖" in page.check_label.text()
        and page.advice.isVisibleTo(page)
        and "pääkäyttötarkoitus" in page.advice.text(),
        "kohdetyypin vaihto: uusi tarkistus ja ohje heti",
    )
    check([g.label for g in area.groups] == groups_before, "avustaja ei poista lisätietoja itse")
    page.type_combo.setCurrentIndex(page.type_combo.findData("aluevaraus"))
    check(
        "✖" not in page.check_label.text() and not page.advice.isVisibleTo(page), "takaisin aluevaraukseksi"
    )

    # An incomplete template (no group) for K-5
    page.add_template()
    check(page.template().label == "Uusi pohja", "keskeneräinen pohja")

    # The recovery file after the pause (written at once here)
    written = page.write_recovery_now()
    check(
        written is not None and written.parent == folder and written.exists(), f"palautustiedosto ({written})"
    )

    # Tallenna nimellä…: an existing file is not replaced without asking
    page.ask_save_path = lambda: str(group_file)
    page.confirm_overwrite = lambda path: False
    before = group_file.read_text(encoding="utf-8")
    check(
        not page.save_as() and group_file.read_text(encoding="utf-8") == before, "olemassa olevaa ei korvata"
    )
    expected = sum(1 for c in page.checks if c.savable())
    target = out / "tallennus" / "omat_pohjat.yaml"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)  # an earlier run into the same folder
    page.ask_save_path = lambda: str(target.with_suffix(""))
    check(page.save_as() and target.is_file(), "Tallenna nimellä… kirjoittaa kirjaston (.yaml lisätään)")
    saved = templates.load_library(dock.kb, target)
    check(
        len(saved.templates) == expected < 5
        and saved.version == 5
        and "file_path" not in target.read_text(encoding="utf-8"),
        f"keskeneräinen jätetty pois, versio kasvaa ({len(saved.templates)} pohjaa, versio {saved.version})",
    )
    check(page.tracker.has_unsaved, "pois jätetty pohja on yhä tallentamaton työ")
    page.include_incomplete.setChecked(True)
    asked = []
    page.ask_save_path = lambda: asked.append(1) or ""
    check(page.save() and not asked, "Tallenna omaan tiedostoon ei kysy nimeä")
    saved = templates.load_library(dock.kb, target)
    check(
        len(saved.templates) == 5 and not page.tracker.has_unsaved, "keskeneräiset mukana valittaessa (K-5)"
    )
    check(not written.exists(), "tallennus poistaa palautustiedoston")
    unknown = [r for t in saved.templates for g in t.groups for r in g.problems]
    check(not unknown, "tallennetussa kirjastossa ei tuntemattomia koodeja")
    check(
        saved.templates[0].groups[0].raw["plan_regulations"][0]["subject_identifiers"] == ["testitunniste"],
        "tuntemattomat kentät säilyvät (K-4)",
    )
    del page.ask_save_path, page.confirm_overwrite

    # An unknown layer: shown empty and kept when the name is edited; choosing a type removes the block
    odd = yaml.safe_load(library_file.read_text(encoding="utf-8"))
    odd["plan_objects"][1]["layer_name"] = "Tuntematon"
    odd_file = out / "kirjastot" / "tuntematon_taso.yaml"
    odd_file.write_text(yaml.safe_dump(odd, allow_unicode=True, sort_keys=False), encoding="utf-8")
    page.ask_open_path = lambda: str(odd_file)
    page.open_library_file()
    page.current = 1
    page.show_template()
    point = page.template()
    check(
        page.type_combo.currentIndex() == -1 and "⛔" in page.check_label.text(),
        f"tuntematon kohdetaso: ei valintaa, estää tallennuksen ({page.check_label.text()})",
    )
    page.name_field.setText("Tuulivoimala uusi")
    page._form_edited()
    check(
        point.layer_name == "Tuntematon" and point.label == "Tuulivoimala uusi",
        "nimen muokkaus ei vaihda tasoa",
    )
    page.type_combo.setCurrentIndex(page.type_combo.findData("piste"))
    check(
        point.layer_name == "Pisteet" and "⛔" not in page.check_label.text(),
        f"kohdetyypin valinta poistaa eston ({page.check_label.text()})",
    )
    page.save_changes_answer = lambda text: "ala"  # opening the next library: do not save this one

    # Reopen the saved library: nothing changed, the version stays when saved again
    page.ask_open_path = lambda: str(target)
    page.open_library_file()
    del page.save_changes_answer
    check(len(page.library.templates) == 5 and not page.tracker.has_unsaved, "tallennettu kirjasto avautuu")
    check(page.save() and templates.load_library(dock.kb, target).version == 6, "muuttumaton tallennus")

    # Closing QGIS asks; Peruuta keeps it open
    page.library_name.setText("Muutettu nimi")
    page._library_name_edited()
    questions = []
    page.save_changes_answer = lambda text: questions.append(text) or "peruuta"
    check(
        not dock.ask_save_on_close() and questions and "Kaavakohdepohjakirjastossa" in questions[0],
        "sulkeminen kysyy",
    )
    del page.save_changes_answer

    # QGIS closed by force: the recovery stays, a new dock offers it and Jatka restores it
    written = page.write_recovery_now()
    plugin.unload()
    check(written.exists(), "palautustiedosto säilyy telakan sulkemisen jälkeen")
    plugin = classFactory(iface)
    plugin.initGui()
    offered = []
    from kaavamaaraysavustaja.plugin import templates_page

    original = templates_page.TemplatesPage.resume_answer
    templates_page.TemplatesPage.resume_answer = lambda self, item: (
        offered.append(template_dock.resume_question(item)) or "jatka"
    )
    try:
        plugin.toggle_dock(True)
        QCoreApplication.processEvents()  # the offer is queued when the dock opens
    finally:
        templates_page.TemplatesPage.resume_answer = original
    page = plugin.dock.templates_page
    check(offered and "Muutettu nimi" in offered[0], f"uusi telakka tarjoaa palautusta ({offered})")
    check(
        page.library is not None
        and page.library.name == "Muutettu nimi"
        and len(page.library.templates) == 5
        and page.tracker.has_unsaved
        and page.library.path == str(target),
        "Jatka palauttaa kirjaston",
    )
    plugin.dock.tabs.setCurrentWidget(page)
    qgis_smoke.show_offscreen(plugin.dock)
    for _ in range(5):
        QCoreApplication.processEvents()
    plugin.dock.grab().save(str(out / "kaavakohdepohjat.png"))
    check(plugin.dock.width() <= 370, f"kapea telakka ({plugin.dock.width()} px)")
    qgis_smoke.hide_offscreen(plugin.dock)
    page.tracker.mark_saved(None)  # nothing to ask on unload
    plugin.unload()
    print(f"Pohjien savutesti läpi. Tiedostot: {out}")


def main() -> int:
    QCoreApplication.setOrganizationName("KMA-savutesti")
    QCoreApplication.setApplicationName("KMA-savutesti")
    os.environ.setdefault("QGIS_AUTH_DB_DIR_PATH", tempfile.mkdtemp(prefix="kma_auth_"))
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="kma_pohjat_"))
    out.mkdir(parents=True, exist_ok=True)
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
