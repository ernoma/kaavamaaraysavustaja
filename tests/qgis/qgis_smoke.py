"""Light UI smoke test with QGIS's own Python, without the QGIS window (not run in CI).

Run locally (OSGeo4W)::

    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_smoke.py

or through pytest: ``KMA_QGIS_PYTHON=C:\\OSGeo4W\\bin\\python-qgis.bat pytest -m qgis``.
The script loads the plugin with a minimal ``iface``, opens the dock and goes through the
first-version path: a new regulation (drafting mode) and a regulation in force (VOOKA, pasted
legend), an interpretation question answered and re-run, export, the model path with a test
adapter (cost estimate before the call, no network) and one real ``QgsTask`` run. Feedback
round 1 (0.3.1): plain-language header and policy choices, map choice only for a text with
several maps, one pasted marking, who resolved a question and the policy switch in the card,
the Ryhti JSON view, the file name suggestion and export without overwriting. Round 3
(0.3.3–0.3.4): a regulation type from the code list (K5) and additional information added,
given a value, removed and restored on the Muokkaa tab, kept in the project and on
reopening; numbers, periods and a second regulation (0.3.5); an optional period ("Anna
aikaväli"), notes R-21 and R-22 and the Arho export telling that a period is left out (0.3.6);
screenshots of the narrow dock drawn off screen (no window is shown).
No API key is used; settings go to a separate organisation (``KMA-savutesti``).
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from qgis.core import QgsApplication  # noqa: E402
from qgis.PyQt.QtCore import QCoreApplication, QDate  # noqa: E402
from qgis.PyQt.QtWidgets import QMainWindow, QWidget  # noqa: E402

NEW_TEXT = (
    "Alueelle saa rakentaa enintään 6 000 k-m² pientaloja.\n\nPihoille suositellaan hulevesien viivyttämistä."
)
LEGEND = """\
@kartta Kartta 1 - Yhdyskuntarakenne
KESKUSTATOIMINTOJEN ALUE
Alue varataan julkisille ja yksityisille palveluille. Alueen suunnittelussa tulee kiinnittää huomiota kulttuuriympäristön arvoihin.
c-1 TÄYDENTYVÄ KESKUSTA
Aluetta kehitetään täydennettävänä keskustatoimintojen alueena.
"""
ONE_MARKING = "c-1 TÄYDENTYVÄ KESKUSTA\nAluetta kehitetään täydennettävänä keskustatoimintojen alueena.\n"
NO_CODE_HEADING = (
    "TYÖPAIKKOJEN JA ELINKEINOJEN ALUE, JOLLA YMPÄRISTÖ ASETTAA TOIMINNAN LAADULLE ERITYISIÄ VAATIMUKSIA"
)
NO_CODE_TEXT = (
    "Alue varataan toimisto- ja työpaikkatiloille. Alueelle ei tule sijoittaa sellaisia toimintoja, "
    "jotka häiriintyvät raskaasta liikenteestä, melusta ja tärinästä."
)
QUALITY = "ymparistoAsettaaToiminnanLaadulleErityisiaVaatimuksia"
TWO_MAPS = """\
@kartta Kartta 1 - Yhdyskuntarakenne
KESKUSTATOIMINTOJEN ALUE
Alue varataan julkisille ja yksityisille palveluille.
@kartta Kartta 2 - Liikenne
RAITIOTIE
Raitiotie on ohjeellinen.
"""


class MessageBar:
    def __init__(self):
        self.messages: list[str] = []

    def pushMessage(self, title, text, level=None, duration=None):  # noqa: N802
        self.messages.append(text)


class Iface:
    """The part of QgisInterface the plugin uses."""

    def __init__(self):
        self.window = QMainWindow()
        self.bar = MessageBar()
        self.docks = []
        self.menu = []

    def mainWindow(self):  # noqa: N802
        return self.window

    def messageBar(self):  # noqa: N802
        return self.bar

    def addPluginToMenu(self, menu, action):  # noqa: N802
        self.menu.append(action.text())

    def removePluginMenu(self, menu, action):  # noqa: N802
        self.menu.remove(action.text())

    def addToolBarIcon(self, action):  # noqa: N802
        pass

    def removeToolBarIcon(self, action):  # noqa: N802
        pass

    def addDockWidget(self, area, dock):  # noqa: N802
        self.docks.append(dock)

    def removeDockWidget(self, dock):  # noqa: N802
        self.docks.remove(dock)


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print(f"  ok: {message}")


def infos_of(proposal):
    return [
        (i.type.value, i.value.code.value if i.value and i.value.code else None)
        for i in proposal.regulations[0].additional_infos
    ]


def choose_info(dock, info: str) -> None:
    dock.info_search.setCurrentIndex(dock.info_search.findData(info))
    dock._info_selected()


def show_offscreen(dock, width: int = 360, height: int = 1000) -> None:
    """A narrow floating dock that Qt lays out and draws, but not on the screen."""
    from qgis.PyQt.QtCore import Qt

    dock.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dock.setFloating(True)
    dock.resize(width, height)
    dock.show()
    QCoreApplication.processEvents()


def hide_offscreen(dock) -> None:
    dock.hide()
    dock.setFloating(False)
    QCoreApplication.processEvents()


def screenshot(dock, out: Path, name: str) -> Path:
    """The dock and the Muokkaa page at full height (layout check of the narrow dock)."""
    for _ in range(5):  # layout requests cascade: label → page → scroll area
        QCoreApplication.processEvents()
        time.sleep(0.02)
    path = out / f"{name}.png"
    dock.grab().save(str(path))
    scroll = dock.detail_tabs.widget(2)
    page = scroll.widget()
    page.grab().save(str(out / f"{name}_sivu.png"))
    wide = [w for w in page.findChildren(QWidget) if w.isVisible() and w.width() > page.width() + 1]
    check(
        not wide and dock.width() <= 370 and page.width() <= scroll.viewport().width(),
        f"kapea telakka ({name}, {dock.width()} px): mikään ei levennä sivua",
    )
    card = dock.question.parentWidget()  # the question card in its own scroll area
    check(card.width() <= card.parentWidget().width(), f"kapea telakka ({name}): kysymyskortti ei leikkaudu")
    print(f"  kuvakaappaus: {path}")
    return path


def select_question(dock, kind: str) -> None:
    index = next(i for i in range(dock.question.count()) if dock.question.itemData(i).endswith(kind))
    dock.question.setCurrentIndex(index)


def choose(dock, kind: str, option: str, scope: str = "merkinta") -> None:
    select_question(dock, kind)
    button = next(b for b in dock.option_group.buttons() if b.property("option_id") == option)
    button.setChecked(True)
    dock.scope.setCurrentIndex(dock.scope.findData(scope))
    dock.save_decision()


def run() -> None:
    from qgis.core import Qgis

    from kaavamaaraysavustaja import classFactory
    from kaavamaaraysavustaja.core import workflow
    from kaavamaaraysavustaja.core.model import ConversionProject
    from kaavamaaraysavustaja.plugin import dock as dock_module

    print(f"QGIS {Qgis.QGIS_VERSION}")
    iface = Iface()
    plugin = classFactory(iface)
    plugin.initGui()
    check(
        iface.menu == ["Kaavamääräysavustaja", "API-avaimet…", "Tietoja Kaavamääräysavustajasta"], "valikko"
    )
    plugin.dock_action.setChecked(True)
    dock = plugin.dock
    check(dock is not None and dock in iface.docks, "telakka avautuu")
    header = dock.header.text()
    check(
        "Koodistot ja säännöt" in header and "TP-" not in header and "prompts/" not in header,
        "otsikkorivi selkokielinen (P1-01)",
    )
    check(
        "TP-" in dock.header.toolTip() and "kehotteen versio" in dock.header.toolTip(),
        "tunnisteet työkaluvihjeessä",
    )
    check(
        "kaikki suositellussa oletuksessa" in dock.policy_toggle.text()
        and "L-0" not in dock.policy_toggle.text(),
        "linjausvalinnat: yhteenveto ilman tunnisteita (P1-04)",
    )
    dock.policy_toggle.setChecked(True)
    check(
        not dock.policy_body.isHidden() and dock.read_request().overrides == {},
        "linjaukset auki, oletukset ei ohituksia",
    )
    check(
        dock.policy_effects["L-06"].text().startswith("<i>Vaikutus:</i>")
        and dock.policy_boxes["L-06"].currentText() == "Lähteen tunnus (suositus)",
        "linjauksen vaikutus näkyvissä",
    )
    dock.run_synchronously = True
    out = Path(tempfile.mkdtemp(prefix="kma_savutesti_"))

    # -- 1. New regulation (drafting mode), rule-based ------------------------------------
    dock.mode.setCurrentIndex(dock.mode.findData("laadinta"))
    dock.llm.setCurrentIndex(dock.llm.findData("ei"))
    dock.input_kind.setCurrentIndex(dock.input_kind.findData("yksi"))
    check(
        dock.map_choice.isHidden() and not dock.heading.isHidden(), "yksi määräys: ei karttavalintaa (P1-03)"
    )
    dock.heading.setText("Pientalovaltainen asuntoalue")
    dock.text.setPlainText(NEW_TEXT)
    dock.input_kind.setCurrentIndex(dock.input_kind.findData("selite"))
    check(
        dock.text.toPlainText() == "" and not dock.legend_example.isHidden() and dock.heading.isHidden(),
        "liitetty teksti: oma tyhjä teksti, esimerkki merkittynä mallina (P2-01)",
    )
    dock.input_kind.setCurrentIndex(dock.input_kind.findData("yksi"))
    check(
        dock.text.toPlainText() == NEW_TEXT and dock.legend_example.isHidden(),
        "yksi määräys: oma teksti palaa",
    )
    dock.convert()
    project = dock.project
    check(project is not None and project.meta.mode == "laadinta", "uusi määräys muunnettu (laadinta)")
    check(dock.export_stem.text() == "Pientalovaltainen_asuntoalue", "tiedostonimi ryhmän otsikosta (P1-08)")
    p = project.units[0].proposal
    check(any(r.type.value == "sallittuKerrosala" and r.value.number == 6000 for r in p.regulations), "suure")
    check(
        dock.units.count() == 1 and dock.units.item(0).text()[0] in "✔?⚠✖–", "yksikkölista tilakuvakkeineen"
    )
    html = dock.detail.toHtml()
    check("Rakenne" in html and "Tekninen näkymä" in html and "Perustelut" in html, "tarkastelunäkymä")
    check("RY_Kaavamaarayslaji/code/asuinpientaloalue" in html, "tekninen näkymä URIneen")
    check(any(dock.question.itemData(i).endswith("K13") for i in range(dock.question.count())), "K13 näkyy")
    check(
        not any("K1" in dock.question.itemText(i) for i in range(dock.question.count())),
        "kysymyslista ilman K-tunnisteita",
    )
    select_question(dock, "K13")
    check(
        dock.view.resolver == "avoin" and dock.save_answer.isEnabled(),
        "avoin kysymys: oma ratkaisu mahdollinen",
    )
    check(
        "Ryhti-JSONiin" not in dock.json_notes.text()
        and "Avoimia tulkintakysymyksiä 1" in dock.json_notes.text(),
        "Ryhti-JSON: avoin kysymys kerrotaan (P1-07)",
    )
    choose(dock, "K13", "suositus")
    check(len(dock.decisions) == 1 and dock.decisions[0].kind == "K13", "ratkaisu päätöslokiin")
    check(
        "⏳" in dock.resolution.text() and "Aja uudelleen ratkaisuin" in dock.json_notes.text(),
        "tallennettu ratkaisu odottaa uudelleenajoa",
    )
    dock.convert()  # re-run with the decision
    p = dock.project.units[0].proposal
    check(len(p.recommendations) == 1, "uudelleenajo: kappale kaavasuositukseksi")
    k13 = next(q for q in p.questions if q.kind == "K13")
    check(k13.resolved_by == "kayttaja", "ratkaisu säilyy uudelleenajossa")
    select_question(dock, "K13")
    check(
        dock.view.resolver == "kayttaja" and dock.save_answer.isEnabled() and dock.remove_answer.isEnabled(),
        "oma ratkaisu aina muutettavissa (P1-06)",
    )
    check("Ratkaisija: sinä" in dock.resolution.text(), "kortti kertoo ratkaisijan")
    select_question(dock, "K14")
    check(
        dock.view.resolver == "linjaus"
        and not dock.save_answer.isEnabled()
        and not dock.policy_switch_row.isHidden(),
        "linjauksella ratkaistu: vaihto kortista",
    )
    check("Ei avoimia tulkintakysymyksiä" in dock.json_notes.text(), "Ryhti-JSON: ei avoimia kysymyksiä")
    unit_json = json.loads(dock.json_view.toPlainText())
    check(
        unit_json["planRegulationGroupKey"] == p.key and unit_json.get("planRecommendations"),
        "Ryhti-JSON valitusta yksiköstä",
    )
    dock.export_dir.setText(str(out))
    dock.export_stem.setText("uusi")
    for key in dock.export_checks:
        dock.export_checks[key].setChecked(True)
    dock.export()
    for suffix in (".kma.json", "_raportti.md", "_raportti.html", ".ryhti.json", ".arho.yaml"):
        check((out / f"uusi{suffix}").exists(), f"vienti uusi{suffix}")
    saved = ConversionProject.load(out / "uusi.kma.json")
    check([d.kind for d in saved.decisions] == ["K13"], "päätösloki tallessa projektissa")
    result = dock.export_result.toHtml()
    check(
        "Ryhti-skeema: ei virheitä" in result or "paikallista skeematarkistusta ei tehty" in result,
        "Ryhti-skeema",
    )
    check(
        "Avustajan tarkistussäännöt: ei virheitä" in dock.json_notes.text(),
        "Ryhti-JSON: ei estäviä virheitä (P2-02)",
    )
    check(
        not json.loads((out / "uusi.ryhti.json").read_text(encoding="utf-8")).get("plan"), "Ryhti-fragmentit"
    )
    dock.json_scope.setCurrentIndex(dock.json_scope.findData("kaikki"))
    check(
        dock.json_view.toPlainText() == (out / "uusi.ryhti.json").read_text(encoding="utf-8"),
        "Ryhti-JSON-näkymä = viety tiedosto",
    )
    dock.json_scope.setCurrentIndex(dock.json_scope.findData("yksikko"))
    # -- export does not overwrite without asking (P1-09) ------------------------------------
    (out / "uusi_raportti.md").write_text("oma muokkaus", encoding="utf-8")
    dock.export()
    check(
        (out / "uusi_2.kma.json").exists()
        and dock.last_export.renamed
        and "uusi_2" in dock.export_result.toHtml(),
        "toinen vienti: juokseva numero",
    )
    check(
        (out / "uusi_raportti.md").read_text(encoding="utf-8") == "oma muokkaus",
        "olemassa olevaa ei korvattu",
    )
    dock.overwrite.setChecked(True)
    asked = []
    dock.confirm_overwrite = lambda paths: asked.append(paths) and False
    dock.export()
    check(
        asked and (out / "uusi_raportti.md").read_text(encoding="utf-8") == "oma muokkaus",
        "korvaus kysytään; Ei peruu",
    )
    dock.confirm_overwrite = lambda paths: True
    dock.export()
    check(
        "Muunnosraportti" in (out / "uusi_raportti.md").read_text(encoding="utf-8")
        and dock.last_export.replaced,
        "korvaus erillisenä valintana",
    )
    dock.overwrite.setChecked(False)

    # -- 2. Regulation in force (VOOKA), pasted legend ------------------------------------
    dock.new_conversion()
    dock.export_stem.clear()
    dock.mode.setCurrentIndex(dock.mode.findData("vooka"))
    dock.input_kind.setCurrentIndex(dock.input_kind.findData("selite"))
    check(
        dock.heading.isHidden()
        and dock.letter_code.isHidden()
        and "ISOIN KIRJAIMIN" in dock.input_help.text(),
        "liitetty teksti: otsikko tekstistä, ohje ja esimerkki näkyvissä (P1-05)",
    )
    dock.text.setPlainText(LEGEND)
    dock._refresh_maps()
    check(dock.map_choice.isHidden(), "yksi kartta: ei karttavalintaa")
    dock.convert()
    project = dock.project
    check(project.meta.mode == "vooka" and len(project.units) == 2, "voimassa oleva selite muunnettu (VOOKA)")
    check(project.meta.map == "Kartta 1 - Yhdyskuntarakenne", "tekstin kartta kirjattu")
    check(
        dock.export_stem.text() == "Keskustatoimintojen_alue",
        "tiedostonimi päivittyy muunnoksen mukaan (P1-08)",
    )
    for unit in project.units:
        verbal = [r for r in unit.proposal.regulations if r.value and r.value.data_type == "LocalizedText"]
        check("\n\n".join(r.value.text["fin"] for r in verbal) == unit.normalized_text, f"R-19 {unit.id}")
        check(
            not [r for r in unit.proposal.rule_results if r.rule_id == "R-19"], f"ei R-19-virhettä {unit.id}"
        )
    dock.filter.setCurrentIndex(dock.filter.findData("kysymys"))
    dock.filter.setCurrentIndex(dock.filter.findData("kaikki"))
    dock.units.setCurrentRow(1)
    if any(dock.question.itemData(i).endswith("K1") for i in range(dock.question.count())):
        choose(dock, "K1", "osa_alue", scope="projekti")
        dock.convert()
        k1 = next(q for q in dock.project.units[1].proposal.questions if q.kind == "K1")
        check(k1.answer == "osa_alue" and k1.resolved_by == "kayttaja", "K1 ratkaistu (laajuus projekti)")
    dock.export_stem.setText("voimassa")
    dock.export()
    check((out / "voimassa.ryhti.json").exists(), "VOOKA-vienti")

    # -- 2b. One pasted marking, map choice and a policy changed from the card ---------------
    dock.new_conversion()
    dock.input_kind.setCurrentIndex(dock.input_kind.findData("selite"))
    dock.text.setPlainText(ONE_MARKING)
    dock.convert()
    check(
        len(dock.project.units) == 1 and dock.project.units[0].letter_code == "c-1",
        "liitetty teksti, yksi merkintä (P1-05)",
    )
    select_question(dock, "K14")
    check(
        dock.view.policy_id == "L-06" and dock.view.policy_switchable, "K14: linjaus vaihdettavissa kortista"
    )
    dock.policy_switch.setCurrentIndex(dock.policy_switch.findData("katja"))
    dock.switch_policy()
    unit = dock.project.units[0]
    choice = next(c for c in dock.project.policy_choices if c.id == "L-06")
    check(
        unit.proposal.letter_code == "cka"
        and choice.source == "kayttaja"
        and dock.policy_boxes["L-06"].currentData() == "katja"
        and "muutettu 1" in dock.policy_toggle.text(),
        "linjaus vaihdettu kortista: muunnoskohtainen valinta (P1-06)",
    )
    dock.policy_boxes["L-06"].setCurrentIndex(dock.policy_boxes["L-06"].findData("alkuperaiset"))
    dock.text.setPlainText(TWO_MAPS)
    dock._refresh_maps()
    check(
        not dock.map_choice.isHidden()
        and dock.map_choice.count() == 3
        and "2 karttaa" in dock.map_help.text(),
        "useita karttoja: karttavalinta näkyy (P1-02)",
    )
    dock.map_choice.setCurrentIndex(dock.map_choice.findData("Kartta 2 - Liikenne"))
    dock.convert()
    check(
        [u.heading for u in dock.project.units] == ["RAITIOTIE"]
        and dock.project.meta.map == "Kartta 2 - Liikenne",
        "valittu kartta muunnettu",
    )

    # -- 2c. No suitable Katja code: the user chooses one from the code list (P3-01) ----------
    dock.new_conversion()
    dock.input_kind.setCurrentIndex(dock.input_kind.findData("yksi"))
    dock.heading.setText(NO_CODE_HEADING)
    dock.text.setPlainText(NO_CODE_TEXT)
    dock.convert()
    check(dock.project.units[0].proposal.results("virhe"), "ei koodia: vain sanallinen määräys (R-09)")
    select_question(dock, "K5")
    check(not dock.code_row.isHidden() and dock.code_search.count() > 100, "K5: koodivalinta näkyy")
    dock.code_search.setCurrentIndex(dock.code_search.findData("tyopaikkojenAlue"))
    check("pääkäyttötarkoitus" in dock.code_info.text(), "koodin kuvaus näkyy")
    dock.save_code_decision()
    check("⏳" in dock.resolution.text(), "koodiratkaisu odottaa uudelleenajoa")
    dock.convert()
    p = dock.project.units[0].proposal
    check(
        p.regulations[0].type.value == "tyopaikkojenAlue"
        and p.letter_code == "TP"
        and not p.results("virhe"),
        "rakenne valitusta koodista (P3-01)",
    )
    select_question(dock, "K5")
    check(
        dock.view.resolver == "kayttaja" and dock.code_search.currentData() == "tyopaikkojenAlue",
        "kortti: oma koodiratkaisu muutettavissa",
    )

    # -- 2d. Additional information added and removed by the user (P3-01, ADR-0019) ----------
    show_offscreen(dock)
    dock.tabs.setCurrentIndex(1)
    dock.detail_tabs.setCurrentIndex(2)
    check(
        dock.detail_tabs.tabText(2) == "Muokkaa" and not dock.add_box.isHidden(),
        "Muokkaa-välilehti: lisäys mahdollinen",
    )
    check(
        "Päämääräys: Työpaikkojen alue" in dock.edit_main.text()
        and dock.info_list.item(0).text() == "Pääkäyttötarkoitus (avustajan ehdotus)",
        "päämääräys ja avustajan lisätieto",
    )
    check("välilehdellä Muokkaa" in dock.detail.toHtml(), "ehdotus ohjaa Muokkaa-välilehdelle")
    dock.info_search.setCurrentIndex(dock.info_search.findData(QUALITY))
    check(
        "kaavamääräyksellä määrätään" in dock.info_desc.text() and dock.value_row.isHidden(),
        "lisätiedon kuvaus näkyy, ei arvoa",
    )
    dock.add_info()
    check(
        "⏳" in dock.edit_pending.text() and "⏳" in dock.info_list.item(1).text(),
        "lisäys odottaa uudelleenajoa",
    )
    check("lisätietojen muutoksia" in dock.json_notes.text(), "Ryhti-JSON kertoo odottavasta muutoksesta")
    screenshot(dock, out, "lisatiedot_1_lisays")
    dock.convert()
    p = dock.project.units[0].proposal
    check(
        infos_of(p) == [("paakayttotarkoitus", None), (QUALITY, None)]
        and p.letter_code == "TP"
        and not p.results("virhe")
        and p.status == "muokattu",
        "lisätieto rakenteessa (P3-01)",
    )
    check(dock.detail_tabs.currentIndex() == 2, "Muokkaa-välilehti pysyy auki uudelleenajossa")
    check(
        dock.info_list.item(1).text().endswith("(lisäsit)") and dock.edit_pending.isHidden(),
        "lisäys tehty, ei odottavia",
    )
    check("Käyttäjä lisäsi lisätiedon" in dock.detail.toHtml(), "perustelu Perustelut-osassa")
    check(QUALITY in dock.json_view.toPlainText(), "Ryhti-JSON näyttää lisätiedon")
    dock.info_search.setCurrentIndex(dock.info_search.findData("kayttotarkoituskohdistus"))
    check(not dock.value_row.isHidden() and dock.value_search.count() > 100, "arvo valitaan koodistosta")
    dock.value_search.setCurrentIndex(dock.value_search.findData("teollisuusalue"))
    check("Teollisuusalue" in dock.value_search.currentText(), "arvo valittu")
    screenshot(dock, out, "lisatiedot_2_arvo")
    dock.add_info()
    dock.info_list.setCurrentRow(0)
    check(dock.info_item_button.text() == "Poista lisätieto", "poistopainike avustajan lisätiedolle")
    dock.change_info_item()
    check("poistetaan" in dock.info_list.item(0).text(), "poisto odottaa uudelleenajoa")
    dock.convert()
    p = dock.project.units[0].proposal
    check(
        ("kayttotarkoituskohdistus", "teollisuusalue") in infos_of(p)
        and "paakayttotarkoitus" not in [i for i, _ in infos_of(p)],
        "arvollinen lisätieto lisätty, pääkäyttötarkoitus poistettu",
    )
    check(
        [r.rule_id for r in p.results("virhe")] == ["R-08"] and dock.units.item(0).text().startswith("✖"),
        "poiston seuraus näkyy sääntövirheenä",
    )
    check("tarkistussääntö R-08" in dock.detail.toHtml(), "virhe selkokielisenä")
    removed = next(i for i in range(dock.info_list.count()) if "poistit" in dock.info_list.item(i).text())
    dock.info_list.setCurrentRow(removed)
    check(dock.info_item_button.text() == "Palauta lisätieto", "poistetun voi palauttaa")
    screenshot(dock, out, "lisatiedot_3_poistettu")
    dock.change_info_item()
    dock.convert()
    p = dock.project.units[0].proposal
    check("paakayttotarkoitus" in [i for i, _ in infos_of(p)] and not p.results("virhe"), "palautettu")
    dock.export_dir.setText(str(out))
    dock.export_stem.setText("lisatiedot")
    dock.export()
    saved = ConversionProject.load(out / "lisatiedot.kma.json")
    check(
        sorted(e.info.value for e in saved.edits) == ["kayttotarkoituskohdistus", QUALITY],
        "muokkaukset tallessa projektissa",
    )
    report = (out / "lisatiedot_raportti.md").read_text(encoding="utf-8")
    check("Käyttäjä lisäsi lisätiedon" in report, "perustelu raportissa")
    dock.new_conversion()
    check(
        dock.edits == [] and dock.info_box.isHidden() and dock.reg_box.isHidden(),
        "uusi muunnos tyhjentää muokkaukset",
    )
    dock.load_project(saved)
    check(len(dock.edits) == 2 and dock.edit_pending.isHidden(), "aiempi muunnos: muokkaukset palautuvat")
    dock.convert()
    check(infos_of(dock.project.units[0].proposal) == infos_of(p), "uudelleenajo avatusta muunnoksesta")

    # -- 2e. A number, a period and a second regulation (ADR-0020) ----------------------------
    choose_info(dock, "kayttotarkoituksenOsuusKerrosalastaPros")
    check(
        not dock.number_row.isHidden() and dock.number_unit.text() == "%" and dock.value_row.isHidden(),
        "luvulle oma kenttä ja yksikkö",
    )
    dock.number_value.setValue(30)
    screenshot(dock, out, "muokkaa_1_luku")
    dock.add_info()
    choose_info(dock, "valiaikainenMaarays")
    check(not dock.period_row.isHidden() and dock.number_row.isHidden(), "aikavälille omat kentät")
    # ADR-0021: the period is optional; the dates are used only when "Anna aikaväli" is ticked
    check(
        not dock.period_given.isHidden()
        and not dock.period_given.box.isChecked()
        and not dock.period_row.isEnabled()
        and "(valinnainen)" in dock.value_label.text(),
        "aikaväli valinnainen: päivämäärät käytössä vasta, kun Anna aikaväli on valittu",
    )
    dock.period_given.box.setChecked(True)
    check(dock.period_row.isEnabled(), "Anna aikaväli ottaa päivämäärät käyttöön")
    dock.period_begin.setDate(QDate(2027, 1, 1))
    dock.period_end.setDate(QDate(2030, 12, 31))
    screenshot(dock, out, "muokkaa_2_aikavali")
    dock.add_info()
    check(
        dock.edits[-1].amount is not None and dock.edits[-1].amount.end == "2030-12-31", "aikaväli tallessa"
    )
    check(
        "Työpaikkojen alue (tyopaikkojenAlue) – päämääräys" in dock.reg_list.item(0).text()
        and not dock.reg_box.isHidden(),
        "kaavamääräykset listattu",
    )
    dock.reg_search.setCurrentIndex(dock.reg_search.findData("asumisenAlue"))
    check("asuminen" in dock.reg_desc.text().lower() or dock.reg_desc.text(), "kaavamääräyksen kuvaus näkyy")
    dock.add_regulation()
    check("⏳" in dock.reg_list.item(dock.reg_list.count() - 1).text(), "kaavamääräyksen lisäys odottaa")
    dock.convert()
    p = dock.project.units[0].proposal
    structural = [
        r.type.value for r in p.regulations if not (r.value and r.value.data_type == "LocalizedText")
    ]
    values = {i.type.value: i.value for r in p.regulations for i in r.additional_infos if i.value}
    check(
        structural == ["tyopaikkojenAlue", "asumisenAlue"]
        and values["kayttotarkoituksenOsuusKerrosalastaPros"].number == 30
        and values["valiaikainenMaarays"].end == "2030-12-31"
        and not p.results("virhe"),
        "luku, aikaväli ja toinen käyttötarkoitus rakenteessa",
    )
    check(
        not dock.edit_target_row.isHidden() and dock.edit_target.count() == 2,
        "lisätiedon kohteeksi voi valita lisätyn kaavamääräyksen",
    )
    check('"TimePeriodDateOnly"' in dock.json_view.toPlainText(), "Ryhti-JSON: aikaväli")
    check(
        [(r.rule_id, r.severity) for r in p.rule_results if r.rule_id in ("R-21", "R-22")]
        == [("R-22", "huomio")],
        "huomio R-22: väliaikainen määräys aluevarauksella",
    )
    screenshot(dock, out, "muokkaa_3_kaksi_maaraysta")
    # The Arho library has no field for a period: the export tells it (ADR-0021)
    dock.export_checks["arho"].setChecked(True)
    dock.export_stem.setText("aikavali")
    dock.export()
    check(
        "Huomautus" in dock.export_result.toHtml()
        and "ei siirry Arho-kirjastoon" in dock.export_result.toPlainText(),
        "vienti kertoo, ettei aikaväli siirry Arho-kirjastoon",
    )
    library_text = (out / "aikavali.arho.yaml").read_text(encoding="utf-8")
    report_text = (out / "aikavali_raportti.md").read_text(encoding="utf-8")
    check(
        "Aikaväli ei siirry Arho-kirjastoon" in library_text
        and "2030" not in library_text
        and "## Arho-kirjasto" in report_text,
        "kirjaston kuvaus ja raportti kertovat aikavälistä",
    )
    dock.export_checks["arho"].setChecked(False)
    # A temporary regulation without a period ("Anna aikaväli" not ticked) on the added regulation
    dock.detail_tabs.setCurrentIndex(2)
    dock.edit_target.setCurrentIndex(1)
    check("Asumisen alue" in dock.edit_target.currentText(), "kohde: lisätty kaavamääräys")
    choose_info(dock, "valiaikainenMaarays")
    check(not dock.period_given.box.isChecked() and not dock.period_row.isEnabled(), "aikaväli jätetään pois")
    screenshot(dock, out, "muokkaa_4_ei_aikavalia")
    dock.add_info()
    check(dock.edits[-1].amount is None, "väliaikainen määräys ilman aikaväliä tallessa")
    dock.convert()
    p = dock.project.units[0].proposal
    housing = next(r for r in p.regulations if r.type.value == "asumisenAlue")
    check(
        [(i.type.value, i.value) for i in housing.additional_infos if i.type.value == "valiaikainenMaarays"]
        == [("valiaikainenMaarays", None)],
        "väliaikainen määräys ilman arvoa rakenteessa",
    )
    notes = sorted({(r.rule_id, r.severity) for r in p.rule_results if r.rule_id in ("R-21", "R-22")})
    check(
        notes == [("R-21", "huomio"), ("R-22", "huomio")] and not p.results("virhe"),
        "puuttuva aikaväli on huomio (R-21), ei virhe",
    )
    added = next(i for i in range(dock.reg_list.count()) if "Asumisen alue" in dock.reg_list.item(i).text())
    dock.reg_list.setCurrentRow(added)
    check(dock.reg_item_button.text() == "Poista kaavamääräys", "lisätyn kaavamääräyksen voi poistaa")
    dock.change_reg_item()
    dock.convert()
    check(
        "asumisenAlue" not in [r.type.value for r in dock.project.units[0].proposal.regulations],
        "kaavamääräys poistettu",
    )
    dock.detail_tabs.setCurrentIndex(0)
    hide_offscreen(dock)

    # -- 3. Model path with a test adapter: estimate before the call, no network ------------
    from kaavamaaraysavustaja.core.llm.fake import FakeProvider
    from kaavamaaraysavustaja.plugin import auth

    shown = []

    def respond(request):
        task = json.loads(request.task_input)
        return {
            "ryhmat": [
                {
                    "otsikko": "Pientalovaltainen asuntoalue",
                    "kirjaintunnus": "AP",
                    "ryhmatyyppi": "kaavakohde",
                    "geometria": ["alue"],
                    "maaraykset": [
                        {
                            "laji": "asuinpientaloalue",
                            "arvo": None,
                            "lisatiedot": [{"laji": "paakayttotarkoitus", "arvo": None}],
                            "sanallisen_lajit": [],
                            "tekstiviitteet": [],
                        },
                        {
                            "laji": "sanallinenMaarays",
                            "arvo": task["yksikko"]["teksti"],
                            "lisatiedot": [],
                            "sanallisen_lajit": ["rakennusoikeus"],
                            "tekstiviitteet": [],
                        },
                    ],
                    "suositukset": [],
                }
            ],
            "perustelut": [],
            "vaihtoehdot": [],
            "tulkintakysymykset": [],
            "ratkaistut_kysymykset": [],
            "kokonaisvarmuus": "keskitaso",
        }

    fake = FakeProvider(respond)
    original = (auth.load_api_key, workflow.llm_unavailable_reason)
    import kaavamaaraysavustaja.core.llm.providers as providers

    original_create = providers.create_provider
    auth.load_api_key = lambda name: "testiavain"
    workflow.llm_unavailable_reason = lambda name, key: None
    providers.create_provider = lambda name, model=None, api_key=None: fake
    dock_module.AvustajaDock.confirm_estimate = lambda self, plan, project: (
        shown.append(plan.estimate.usd) or setattr(self, "_confirmed_budget", 1.0) or True
    )
    try:
        dock.new_conversion()
        dock.mode.setCurrentIndex(dock.mode.findData("laadinta"))
        dock.input_kind.setCurrentIndex(dock.input_kind.findData("yksi"))
        dock.heading.setText("Pientalovaltainen asuntoalue")
        dock.text.setPlainText("Alueen rakennukset tulee sovittaa maisemaan.")
        dock.llm.setCurrentIndex(dock.llm.findData("claude"))
        dock.convert()
        check(shown and shown[0] > 0, "kustannusarvio näytetään ennen kutsua")
        check(len(fake.requests) == 1 and dock.last_report.totals()["kutsuja"] == 1, "kielimallikutsu")
        check(dock.project.units[0].proposal.model_check is not None, "hybridiehdotus telakassa")
        dock.convert()  # re-run: the earlier answer is reused, no new call
        check(len(fake.requests) == 1, "uudelleenajo käyttää aiemman vastauksen")
        preview = workflow.request_preview(dock.kb, dock.project)
        check("Järjestelmäohje" in preview and "PDF" in preview, "lähetettävän sisällön esikatselu")
    finally:
        auth.load_api_key, workflow.llm_unavailable_reason = original
        providers.create_provider = original_create

    from kaavamaaraysavustaja.plugin.dialogs import EstimateDialog, KeysDialog

    plan = workflow.llm_plan(dock.kb, dock.project, "claude")
    EstimateDialog(plan, 2.0, lambda: "sisältö", True).toggle_content()
    KeysDialog()
    check(True, "dialogit rakentuvat")

    # -- 4. One real QgsTask through the task manager ----------------------------------------
    dock.llm.setCurrentIndex(dock.llm.findData("ei"))
    dock.run_synchronously = False
    dock.convert()
    deadline = time.monotonic() + 60
    while dock.tasks and time.monotonic() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.05)
    check(not dock.tasks and dock.project.units[0].proposal.model_check is None, "QgsTask-ajo valmistuu")

    plugin.unload()
    check(not iface.docks and not iface.menu, "lisäosa poistuu siististi")
    print(f"Savutesti läpi. Viedyt tiedostot: {out}")


def main() -> int:
    QCoreApplication.setOrganizationName("KMA-savutesti")
    QCoreApplication.setApplicationName("KMA-savutesti")
    os.environ.setdefault("QGIS_AUTH_DB_DIR_PATH", tempfile.mkdtemp(prefix="kma_auth_"))
    app = QgsApplication([], True)  # GUI-enabled widgets, no main window shown
    app.initQgis()
    try:
        run()
    except Exception:
        import traceback

        traceback.print_exc()
        return 1
    finally:
        app.exitQgis()
    return 0


if __name__ == "__main__":
    sys.exit(main())
