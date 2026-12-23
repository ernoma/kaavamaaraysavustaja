"""Light UI smoke test with QGIS's own Python, without the QGIS window (not run in CI).

Run locally (OSGeo4W)::

    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_smoke.py

or through pytest: ``KMA_QGIS_PYTHON=C:\\OSGeo4W\\bin\\python-qgis.bat pytest -m qgis``. Pytest runs
it on Qt's offscreen platform, which has no fonts on Windows: the script then uses the system
fonts and the Windows dialog font, so the narrow dock is measured as on the screen.
The script loads the plugin with a minimal ``iface``, opens the dock and goes through the
first-version path: a new regulation (drafting mode) and a regulation in force (VOOKA, pasted
legend), an interpretation question answered and re-run, export, the model path with a test
adapter (cost estimate before the call, no network) and one real ``QgsTask`` run. Feedback
round 1 (0.3.1): plain-language header and policy choices, map choice only for a text with
several maps, one pasted marking, who resolved a question and the policy switch in the card,
the Ryhti JSON view, the file name suggestion and export without overwriting. Round 3
(0.3.3): a regulation type from the code list (K5). Phase B (0.4.0, ADR-0022): the Muokkaa tab
like Arho's regulation group form – cards, additional information inside a card with its
value, the verbal regulation type, the live check, the difference to the proposal, saving the
user's version without a re-run, removal with the information, Peru and Palauta ehdotus, a
temporary building restriction with an optional period, and the language model suggestions
of an edited group; phase C (0.4.1, ADR-0023): the metric in the report and the proposal for
an approved conversion in the export; screenshots of the narrow dock drawn off screen (no
window is shown).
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
from qgis.PyQt.QtCore import QCoreApplication, QDate, QUrl  # noqa: E402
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

    def addToolBar(self, name):  # noqa: N802
        return self.window.addToolBar(name)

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
    dock.review.info_search.setCurrentIndex(dock.review.info_search.findData(info))
    dock.review._info_selected()


def status_text(dock) -> str:
    """The status line without the duration of a save, which varies: (0,3 s)."""
    import re

    return re.sub(r"^Ratkaisu tallennettu \(\d+,\d s\)", "Ratkaisu tallennettu", dock.status.text())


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
    scroll = dock.review.edit_area
    page = scroll.widget()
    page.grab().save(str(out / f"{name}_sivu.png"))
    wide = [w for w in page.findChildren(QWidget) if w.isVisible() and w.width() > page.width() + 1]
    check(
        not wide and dock.width() <= 370 and page.width() <= scroll.viewport().width(),
        f"kapea telakka ({name}, {dock.width()} px): mikään ei levennä sivua",
    )
    card = dock.review.question.parentWidget()  # the question card in its own scroll area
    check(card.width() <= card.parentWidget().width(), f"kapea telakka ({name}): kysymyskortti ei leikkaudu")
    print(f"  kuvakaappaus: {path}")
    return path


def select_question(dock, kind: str) -> None:
    index = next(
        i for i in range(dock.review.question.count()) if dock.review.question.itemData(i).endswith(kind)
    )
    dock.review.question.setCurrentIndex(index)


def pick_verbal(card, code: str) -> None:
    """The type chosen from the list of a verbal regulation: added at once (ADR-0035)."""
    from qgis.PyQt.QtCore import QCoreApplication

    index = card.verbal_search.findData(code)
    card.verbal_search.setCurrentIndex(index)
    card.verbal_search.activated.emit(index)
    card.verbal_search.activated.emit(index)  # Enter in the search tells twice
    for _ in range(3):
        QCoreApplication.processEvents()


def save_buttons(dock) -> list[str]:
    """The saving buttons of the question card (H2: only Tallenna ratkaisu)."""
    from qgis.PyQt.QtWidgets import QPushButton

    card = dock.review.question.parentWidget()
    return [b.text() for b in card.findChildren(QPushButton) if b.text().startswith("Tallenna")]


def search_rows(widget) -> list[tuple[str | None, str]]:
    """The rows of a code search (H1): (code or None for a header, text)."""
    from qgis.PyQt.QtCore import Qt

    items = [widget.results.item(i) for i in range(widget.results.count())]
    return [(item.data(Qt.ItemDataRole.UserRole), item.text()) for item in items]


def pick_code(widget, code: str) -> None:
    """Click the row of ``code`` in a code search (H1)."""
    from qgis.PyQt.QtCore import Qt

    widget.refresh()
    for searched in (False, True):
        if searched:  # the groups are closed: search by the name of the code
            kb = widget._source[0]
            type_search(widget, kb.code("RY_Kaavamaarayslaji", code).name["fi"].strip())
        for i in range(widget.results.count()):
            if widget.results.item(i).data(Qt.ItemDataRole.UserRole) == code:
                widget.results.setCurrentRow(i)
                return
    raise AssertionError(f"{code} ei ole hakutuloksissa")


def results_seen(widget, visible: bool = False):
    """The scroll area of a code search, or with visible=True whether the top of the result list
    is inside its viewport (the list comes into view when the user types)."""
    from qgis.PyQt.QtCore import QPoint
    from qgis.PyQt.QtWidgets import QScrollArea

    area = widget.parentWidget()
    while area is not None and not isinstance(area, QScrollArea):
        area = area.parentWidget()
    if not visible:
        return area
    top = widget.results.mapTo(area.viewport(), QPoint(0, 0)).y()
    return 0 <= top and top + 60 <= area.viewport().height()


def type_search(widget, text: str) -> list[tuple[str | None, str]]:
    widget.field.setText(text)
    widget.refresh()  # the timer would search after 150 ms
    return search_rows(widget)


def keyboard(widget) -> None:
    """Down from the field to the first code, Down to the header under it, Enter opens it."""
    from qgis.PyQt.QtCore import QEvent, Qt
    from qgis.PyQt.QtGui import QKeyEvent

    def press(target, key):
        QCoreApplication.sendEvent(
            target, QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier)
        )

    press(widget.field, Qt.Key.Key_Down)
    check(widget.value() == "virkistysalue", "nuoli alas hakukentässä valitsee ensimmäisen tuloksen")
    press(widget.results, Qt.Key.Key_Down)
    press(widget.results, Qt.Key.Key_Return)


def own_code(dock, code: str) -> None:
    """K5: *Valitsen kaavamääräyslajin itse*, the code from the search and Tallenna ratkaisu (H2)."""
    from kaavamaaraysavustaja.core import workflow

    buttons = dock.review.option_group.buttons()
    only = len(buttons) == 1  # Valitse pääkäyttötarkoitus: the search is the card (ADR-0032)
    check(
        buttons[-1].property("option_id") == workflow.OWN_CODE and (dock.review.code_row.isHidden() or only),
        "K5: viimeinen vaihtoehto Valitsen kaavamääräyslajin itse, haku piilossa",
    )
    buttons[-1].setChecked(True)
    rows = search_rows(dock.review.code_search)
    check(
        not dock.review.code_row.isHidden() and any("Aluevaraukset (" in text for _, text in rows),
        "Valitsen kaavamääräyslajin itse tuo haun näkyviin (ehdotukset ja koodiston ryhmät)",
    )
    # H1: the search tells why a code was found
    rows = type_search(dock.review.code_search, "RA")
    check(
        rows[1][0] == "vapaaAjanAsumisenAlue" and "kirjaintunnus: RA" in rows[1][1],
        f"haku RA: kirjaintunnus ensin ({rows[:2]})",
    )
    rows = type_search(dock.review.code_search, "keskuspuisto")
    check(
        rows[1][0] == "virkistysalue" and "synonyymi: keskuspuisto (hakusanasto)" in rows[1][1],
        "haku keskuspuisto: oma hakusanasto",
    )
    check(rows[2][1].strip().startswith("▸ Tarkempia koodeja ("), "haku keskuspuisto: alakoodit suljettuina")
    keyboard(dock.review.code_search)
    rows = search_rows(dock.review.code_search)
    check(any(value == "puisto" for value, _ in rows), "Enter avaa alakoodit virkistysalueen alle")
    dock.review.code_search._follow(QUrl("koodi:puisto"))
    check(
        dock.review.code_search.value() == "puisto"
        and "→ Virkistysalue → Puisto" in dock.review.code_search.details.toPlainText()
        and search_rows(dock.review.code_search)[0][1] == "Valittu",
        "kuvauksen linkki valitsee koodin ja näyttää sen kuvauksen",
    )
    # ADR-0037 part D: a level of the hierarchy lists its codes and the choice stays
    type_search(dock.review.code_search, "leikki")
    dock.review.code_search._follow(QUrl("haara:virkistysalue"))
    rows = search_rows(dock.review.code_search)
    check(
        rows[0][1] == "← Takaisin hakutuloksiin"
        and any(value == "lahivirkistysalue" for value, _ in rows)
        and dock.review.code_search.value() == "puisto",
        "hierarkian linkki listaa haaran koodit",
    )
    dock.review.code_search.toggle("takaisin")
    rows = search_rows(dock.review.code_search)
    check(rows[1][0] == "leikkipuisto" and "Virkistysalue · " in rows[1][1], f"paluu hakuun ({rows[:2]})")
    rows = type_search(dock.review.code_search, "xyzzy")
    check(len(rows) == 1 and rows[0][0] is None and rows[0][1].startswith("Ei osumia"), "ei osumia")
    type_search(dock.review.code_search, "")
    pick_code(dock.review.code_search, code)
    check(dock.review.chosen_code() == code, f"valittu koodi {code}")
    dock.review.save_decision()


def scope_default(dock) -> None:
    """The card's scope: all similar groups, with the number of groups beside it (ADR-0032 K-3 a)."""
    review = dock.review
    check(
        review.scope.currentData() == "projekti" and "Koskee" in review.scope_info.text(),
        f"laajuuden oletus ja ryhmien määrä ({review.scope_info.text()})",
    )
    check("<small>" not in review.scope_info.text(), "ohjeteksti ei ole pienennettyä")


def choose(dock, kind: str, option: str, scope: str = "merkinta") -> None:
    select_question(dock, kind)
    button = next(b for b in dock.review.option_group.buttons() if b.property("option_id") == option)
    button.setChecked(True)
    dock.review.scope.setCurrentIndex(dock.review.scope.findData(scope))
    dock.review.save_decision()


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
        iface.menu
        == [
            "Tekstimuunnos",
            "Teemaprojekti",
            "Kaavan kokoaminen",
            "Resetoi lomake",
            "Asetukset…",
            "API-avaimet…",
            "Tietoja Kaavamääräysavustajasta",
            "Näytä työkalupalkki",
        ],
        "valikko",
    )
    toolbar = plugin.toolbar
    check(
        [a.text() for a in toolbar.actions()] == iface.menu[:7]
        and all(not a.icon().isNull() for a in toolbar.actions())
        and toolbar.objectName() == "KaavamaaraysavustajaToolbar",
        "oma työkalupalkki: valikon viisi toimintoa kuvakkeineen",
    )
    toggle = toolbar.toggleViewAction()
    toggle.setChecked(True)
    toggle.trigger()
    hidden = toolbar.isHidden()
    toggle.trigger()
    check(
        toggle.isCheckable() and hidden and not toolbar.isHidden(),
        "työkalupalkin voi piilottaa ja näyttää valikosta",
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
        "kaikki suositellussa oletuksessa" in dock.policy_summary.text()
        and "L-0" not in dock.policy_summary.text()
        and dock.read_request().overrides == {},
        "linjaukset: yhteenveto ilman tunnisteita, oletukset ei ohituksia (P1-04)",
    )
    check(
        dock.settings_button.text() == "Asetukset…"
        and dock.theme_panel_button.text() == "Siirry Teemaprojektiin",
        "telakassa Asetukset… ja ohjaus Teemaprojektiin (ADR-0031)",
    )
    # ADR-0031: the window Asetukset… gives the defaults of every panel.
    seen_dialogs = []

    def choose_in_window(choices):
        def run(dialog):
            seen_dialogs.append(dialog)
            for policy_id, value in choices.items():
                box = dialog.boxes[policy_id]
                box.setCurrentIndex(box.findData(value))
            return True

        return run

    plugin.exec_settings_dialog = choose_in_window({"L-06": "katja"})
    dock.settings_button.click()
    window = seen_dialogs[-1]
    check(
        [window.tabs.tabText(n) for n in range(window.tabs.count())] == ["Linjaukset", "Kielimalli"],
        "Asetukset-ikkunan välilehdet",
    )
    check(
        [dock.tabs.tabText(n) for n in range(dock.tabs.count())]
        == ["1 Syöte", "2 Ehdotus", "3 Vienti", "Arhon kaavakohdepohjat", "Tekniset tiedot"]
        and [dock.review.detail_tabs.tabText(n) for n in range(dock.review.detail_tabs.count())]
        == ["Ehdotus", "Muokkaa"],
        "Tekstimuunnoksen välilehdet (ADR-0034)",
    )
    check(
        set(window.boxes) == {"L-01", "L-03", "L-04", "L-05", "L-06", "L-15"}
        and window.more_body.isHidden()
        and window.effects["L-06"].text().startswith("<i>Vaikutus:</i>"),
        "Asetukset-ikkuna: perus näkyvissä, Lisää kiinni, L-02 ja L-07 piilossa, vaikutus näkyy",
    )
    from kaavamaaraysavustaja.plugin import session as session_module

    check(
        session_module.stored_policy_defaults().get("L-06") == "katja"
        and dock.session.policy_value("L-06") == "katja"
        and "muutettu 1" in dock.policy_summary.text(),
        "Asetukset-ikkuna: oletus tallentuu ja tulee telakan muunnokseen",
    )
    plugin.exec_settings_dialog = lambda dialog: (dialog.recommend(), True)[1]
    dock.settings_button.click()
    check(
        "L-06" not in session_module.stored_policy_defaults()
        and dock.session.policy_value("L-06") == "alkuperaiset",
        "Palauta suositukset: asetus poistuu, telakka suositukseen",
    )
    # T-28 feedback: the language model is not remembered; Ei kielimallia at every start.
    key = dock_module.SETTINGS + "kielimalli"
    check(dock.llm.provider == "ei", "kielimalli oletuksena Ei kielimallia")
    check(dock.llm_note.isHidden(), "1 Syöte: ei kielimalliriviä ilman kielimallia (ADR-0034)")

    def choose_claude(dialog):
        dialog.llm.setCurrentIndex(dialog.llm.findData("claude"))
        dialog.budget.setValue(3.5)
        return True

    plugin.exec_settings_dialog = lambda dialog: (choose_claude(dialog), False)[1]
    dock.settings_button.click()
    check(dock.llm.provider == "ei" and dock.llm_note.isHidden(), "Asetukset: Peruuta ei valitse kielimallia")
    asked_llm = []
    plugin.ask_policies_to_open = lambda names: asked_llm.append(names) and False
    plugin.exec_settings_dialog = choose_claude
    dock.settings_button.click()
    check(
        dock.llm.provider == "claude" and dock.llm.budget == 3.5 and not asked_llm and dock.project is None,
        "Asetukset: kielimalli ja budjettiraja Tekstimuunnokseen ilman uudelleenajoa",
    )
    dock.settings.remove(dock_module.SETTINGS + "budjetti")
    dock._restore_settings()
    dock.set_provider("claude")
    check(
        not dock.llm_note.isHidden() and "Kielimalli: Claude, budjettiraja 2,00 $" in dock.llm_note.text(),
        "Muunna-painikkeen yllä valittu kielimalli ja budjettiraja",
    )
    dock._save_settings()
    check(dock.settings.value(key) is None, "kielimallin valintaa ei tallenneta asetuksiin")
    dock.settings.setValue(key, "claude")  # as saved by 0.7.2 and earlier
    dock._restore_settings()
    check(
        dock.llm.provider == "ei" and dock.settings.value(key) is None,
        "aiemmin tallennettu kielimalli ohitetaan ja poistetaan: Ei kielimallia",
    )
    dock.run_synchronously = True
    out = Path(tempfile.mkdtemp(prefix="kma_savutesti_"))

    # -- 1. New regulation (drafting mode), rule-based ------------------------------------
    dock.mode.setCurrentIndex(dock.mode.findData("laadinta"))
    dock.set_provider("ei")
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
    check(
        dock.export_stem.text() == workflow.dated_stem("Pientalovaltainen_asuntoalue"),
        "tiedostonimi ryhmän otsikosta päivämäärän jälkeen (P1-08, ADR-0030)",
    )
    p = project.units[0].proposal
    check(any(r.type.value == "sallittuKerrosala" and r.value.number == 6000 for r in p.regulations), "suure")
    check(
        dock.review.units.count() == 1 and dock.review.units.item(0).text()[0] in "✔?⚠✖–",
        "yksikkölista tilakuvakkeineen",
    )
    html = dock.review.detail.toHtml()
    check("Rakenne" in html and "Tekninen näkymä" in html and "Perustelut" in html, "tarkastelunäkymä")
    check("RY_Kaavamaarayslaji/code/asuinpientaloalue" in html, "tekninen näkymä URIneen")
    check(
        any(dock.review.question.itemData(i).endswith("K13") for i in range(dock.review.question.count())),
        "K13 näkyy",
    )
    check(
        not any("K1" in dock.review.question.itemText(i) for i in range(dock.review.question.count())),
        "kysymyslista ilman K-tunnisteita",
    )
    select_question(dock, "K13")
    check(
        dock.review.view.resolver == "avoin" and dock.review.save_answer.isEnabled(),
        "avoin kysymys: oma ratkaisu mahdollinen",
    )
    check(
        "Ryhti-JSONiin" not in dock.json_notes.text()
        and "Avoimia tulkintakysymyksiä 1" in dock.json_notes.text(),
        "Ryhti-JSON: avoin kysymys kerrotaan (P1-07)",
    )
    check(
        dock.review.detail_tabs.widget(0).isAncestorOf(dock.review.question)
        and dock.review.detail_tabs.tabText(0) == "Ehdotus",
        "tulkintakysymykset vain Ehdotus-välilehdellä, otsikko aina Ehdotus",
    )
    check("ientalovaltainen" in dock.json_unit.text(), "Tekniset tiedot: valitun ryhmän otsikko")
    saves = save_buttons(dock)
    check(saves == ["Tallenna ratkaisu"], f"kortissa yksi tallennuspainike (H2: {saves})")
    # H2, a paid language model: the answer is saved, the conversion waits for the user.
    before = dock.project
    dock.set_provider("claude")
    choose(dock, "K13", "suositus")
    check(len(dock.decisions) == 1 and dock.decisions[0].kind == "K13", "ratkaisu päätöslokiin")
    check(
        dock.project is before
        and status_text(dock).startswith("Ratkaisu tallennettu: Pientalovaltainen asuntoalue → ")
        and "Paina Aja uudelleen ratkaisuin, kun olet valmis (kielimalli on maksullinen)"
        in dock.status.text()
        and dock.review.rerun.property("korostettu"),
        "maksullinen kielimalli: ei uudelleenajoa, Aja uudelleen ratkaisuin korostettu (H2)",
    )
    select_question(dock, "K13")
    check(
        "⏳" in dock.review.resolution.text() and "Aja uudelleen ratkaisuin" in dock.json_notes.text(),
        "tallennettu ratkaisu odottaa uudelleenajoa",
    )
    # H2, rule-based: Tallenna ratkaisu runs the conversion at once.
    dock.set_provider("ei")
    choose(dock, "K13", "suositus")
    check(
        dock.project is not before
        and not dock.review.rerun.property("korostettu")
        and dock.tabs.currentIndex() == 1
        and status_text(dock).startswith("Ratkaisu tallennettu: Pientalovaltainen asuntoalue → ")
        and "Muunnos ajettu, avoimia kysymyksiä" in dock.status.text(),
        f"sääntöpohjainen: tallennus ajaa muunnoksen heti (H2: {dock.status.text()})",
    )
    p = dock.project.units[0].proposal
    check(len(p.recommendations) == 1, "uudelleenajo: kappale kaavasuositukseksi")
    k13 = next(q for q in p.questions if q.kind == "K13")
    check(k13.resolved_by == "kayttaja", "ratkaisu säilyy uudelleenajossa")
    select_question(dock, "K13")
    check(
        dock.review.view.resolver == "kayttaja"
        and dock.review.save_answer.isEnabled()
        and dock.review.remove_answer.isEnabled(),
        "oma ratkaisu aina muutettavissa (P1-06)",
    )
    check("Ratkaisija: sinä" in dock.review.resolution.text(), "kortti kertoo ratkaisijan")
    select_question(dock, "K14")
    check(
        dock.review.view.resolver == "linjaus"
        and not dock.review.save_answer.isEnabled()
        and not dock.review.policy_switch_row.isHidden(),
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
    # Uusi, Avaa… and Tallenna as in the panels (ADR-0030 3.12)
    from qgis.PyQt.QtWidgets import QPushButton

    from kaavamaaraysavustaja.core import panels as panel_roles

    texts = [b.text() for b in dock.findChildren(QPushButton)]
    check(
        "Uusi" in texts
        and "Avaa…" in texts
        and dock.save_button.text() == "Tallenna"
        and "Uusi muunnos" not in texts
        and not any(t.startswith("Avaa aiempi") for t in texts),
        "telakka: Uusi, Avaa… ja Tallenna",
    )
    asked = []
    own = out / "tallennettu" / "oma"
    dock.ask_save_conversion = lambda: asked.append(1) or panel_roles.SaveChoice(own)
    check(
        dock.save_conversion()
        and (own.parent / "oma.kma.json").is_file()
        and dock.save_conversion()
        and asked == [1],
        "telakka: Tallenna kysyy nimen kerran (.kma.json lisätään)",
    )
    check(
        [d.kind for d in ConversionProject.load(own.parent / "oma.kma.json").decisions] == ["K13"],
        "telakka: tallennettu muunnos ratkaisuineen",
    )
    del dock.ask_save_conversion
    dock.ask_open_conversion = lambda: own.parent / "oma.kma.json"
    dock.open_project_file()
    check(
        dock.previous is not None and dock.project_path == own.parent / "oma.kma.json",
        "telakka: Avaa… avaa tallennetun muunnoksen",
    )
    del dock.ask_open_conversion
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
        dock.export_stem.text() == workflow.dated_stem("Keskustatoimintojen_alue"),
        "tiedostonimi päivittyy muunnoksen mukaan (P1-08)",
    )
    for unit in project.units:
        verbal = [r for r in unit.proposal.regulations if r.value and r.value.data_type == "LocalizedText"]
        check("\n\n".join(r.value.text["fin"] for r in verbal) == unit.normalized_text, f"R-19 {unit.id}")
        check(
            not [r for r in unit.proposal.rule_results if r.rule_id == "R-19"], f"ei R-19-virhettä {unit.id}"
        )
    dock.review.filter.setCurrentIndex(dock.review.filter.findData("kysymys"))
    dock.review.filter.setCurrentIndex(dock.review.filter.findData("kaikki"))
    dock.review.units.setCurrentRow(1)
    if any(dock.review.question.itemData(i).endswith("K1") for i in range(dock.review.question.count())):
        scope_default(dock)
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
        dock.review.view.policy_id == "L-06" and dock.review.view.policy_switchable,
        "K14: linjaus vaihdettavissa kortista",
    )
    dock.review.policy_switch.setCurrentIndex(dock.review.policy_switch.findData("katja"))
    dock.review.switch_policy()
    unit = dock.project.units[0]
    choice = next(c for c in dock.project.policy_choices if c.id == "L-06")
    check(
        unit.proposal.letter_code == "cka"
        and choice.source == "kayttaja"
        and dock.session.policy_value("L-06") == "katja"
        and "muutettu 1" in dock.policy_summary.text(),
        "linjaus vaihdettu kortista: muunnoskohtainen valinta (P1-06)",
    )
    # K-3 b: a changed default asks before it changes the open conversion.
    asked_open = []
    plugin.ask_policies_to_open = lambda names: asked_open.append(names) and False
    plugin.exec_settings_dialog = choose_in_window({"L-15": "katja"})
    dock.settings_button.click()
    check(
        asked_open == [["Tekstimuunnos"]]
        and dock.session.policy_value("L-15") == "lahde"
        and dock.session.default_policies["L-15"] == "katja",
        "oletuksen muutos: kysyy avoimesta muunnoksesta; Ei säilyttää sen valinnat",
    )
    plugin.ask_policies_to_open = lambda names: True
    plugin.exec_settings_dialog = lambda dialog: (dialog.recommend(), True)[1]
    dock.settings_button.click()
    check(
        dock.session.policy_value("L-15") == "lahde"
        and "L-15" not in session_module.stored_policy_defaults(),
        "oletukset suositukseen",
    )
    dock.session.set_policy("L-06", "alkuperaiset")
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

    # -- 2c. No suitable code in the code list: the user chooses one (P3-01) --------------------
    dock.new_conversion()
    dock.input_kind.setCurrentIndex(dock.input_kind.findData("yksi"))
    dock.heading.setText(NO_CODE_HEADING)
    dock.text.setPlainText(NO_CODE_TEXT)
    dock.convert()
    first = dock.project.units[0].proposal
    check(
        not first.results("virhe") and [r.rule_id for r in first.results("huomio")] == ["R-08"],
        "ei koodia: vain sanallinen määräys, geometria auki (R-08 huomio; Ryhti hyväksyy sanallisen pisteelle)",
    )
    select_question(dock, "K5")
    check(save_buttons(dock) == ["Tallenna ratkaisu"], "K5: kortissa yksi tallennuspainike (H2)")
    before = dock.project
    own_code(dock, "tyopaikkojenAlue")
    check(
        dock.project is not before
        and status_text(dock).startswith(
            f"Ratkaisu tallennettu: {NO_CODE_HEADING} → Työpaikkojen alue. Muunnos ajettu"
        ),
        f"oma koodi tallennettu ja muunnos ajettu (H2: {status_text(dock)})",
    )
    p = dock.project.units[0].proposal
    check(
        p.regulations[0].additional_infos == []
        and dock.review.question.currentData().endswith("K8")
        and dock.review.question.currentText().startswith(workflow.TYPE_TITLE)
        and dock.review.group_type.currentIndex() == -1,
        "oma koodi: kohteen tyyppi kysytään, ei oleteta aluevarausta (ADR-0034)",
    )
    choose(dock, "K8", "aluevaraus")
    p = dock.project.units[0].proposal
    check(
        p.regulations[0].type.value == "tyopaikkojenAlue"
        and [i.type.value for i in p.regulations[0].additional_infos] == ["paakayttotarkoitus"]
        and p.letter_code == "TP"
        and not p.results("virhe"),
        "rakenne valitusta koodista (P3-01)",
    )
    select_question(dock, "K5")
    check(
        dock.review.view.resolver == "kayttaja"
        and dock.review.code_search.value() == "tyopaikkojenAlue"
        and dock.review.code_search.results.currentItem() is not None
        and dock.review.chosen_option() == "oma_koodi"
        and not dock.review.code_row.isHidden(),
        "kortti: oma koodiratkaisu valittuna ja muutettavissa",
    )
    check("pääkäyttötarkoitus" in dock.review.code_search.details.toPlainText(), "koodin kuvaus näkyy")

    # -- 2d. The group edited like Arho's form and saved as the user's version (ADR-0022) ------
    # Yleiskaava, feedback P3-02–P3-04: Työpaikkojen alue + Asumisen alue, the share 30 % for
    # Asumisen alue, removal, a temporary regulation for a temporary building restriction.
    show_offscreen(dock)
    dock.tabs.setCurrentIndex(1)
    dock.review.detail_tabs.setCurrentIndex(dock.review.edit_tab)
    check(
        dock.review.detail_tabs.tabText(dock.review.edit_tab) == "Muokkaa"
        and not dock.review.group_box.isHidden(),
        "Muokkaa: ryhmän tiedot",
    )
    check(
        dock.review.group_title.text() == dock.project.units[0].proposal.title["fin"]
        and dock.review.group_code.text() == "TP"
        and dock.review.group_type.currentData() == "aluevaraus",
        "otsikko, kirjaintunnus ja tyyppi",
    )
    cards = dock.review.card_widgets
    check(
        "Työpaikkojen alue (päämääräys)" in cards[0].title.text()
        and any("Pääkäyttötarkoitus" in r.label for r in cards[0].card.infos)
        and len(cards[0].info_remove_buttons) == 1,
        "kaavamääräyskortti ja lisätieto kortin sisällä",
    )
    check(
        "Kuten Arhon" in dock.review.detail.toHtml() or "Arhon" in dock.review.detail.toHtml(),
        "ehdotus ohjaa Muokkaa-välilehdelle",
    )
    headers = [text for value, text in search_rows(dock.review.reg_search) if value is None]
    check(headers[1].startswith("▸ Aluevaraukset ("), "haku ryhmitelty otsikoin")
    area = results_seen(dock.review.reg_search)
    if area is not None:
        area.verticalScrollBar().setValue(0)  # the search is further down the tab
        print(
            f"  (ennen kirjoittamista tulokset näkyvissä: {results_seen(dock.review.reg_search, visible=True)})"
        )
    rows = type_search(dock.review.reg_search, "asumisen")
    check(rows[0][1].startswith("Hakutulokset") and "nimen sana" in rows[1][1], "Muokkaa: sama haku (H1)")
    if area is not None:
        check(
            results_seen(dock.review.reg_search, visible=True),
            "Muokkaa: hakutulokset näkyviin kirjoitettaessa",
        )
    pick_code(dock.review.reg_search, "asumisenAlue")
    check("Asumisen alue" in dock.review.reg_search.details.toPlainText(), "kaavamääräyksen kuvaus näkyy")
    dock.review.add_regulation()
    housing = next(c for c in dock.review.card_widgets if c.card.code == "asumisenAlue")
    check(
        "Asumisen alue" in housing.title.text()
        and not dock.review.save_edit_button.text().endswith("Tallenna muutokset"),
        "lisätty kortti näkyy heti, ei ⏳",
    )
    housing.info_button.click()
    housing = next(c for c in dock.review.card_widgets if c.card.code == "asumisenAlue")  # cards are rebuilt
    check(
        not dock.review.info_panel.isHidden() and dock.review.info_panel.parentWidget() is housing,
        "+ Lisätieto avautuu kortin sisään",
    )
    choose_info(dock, "kayttotarkoituksenOsuusKerrosalastaPros")
    check(
        not dock.review.number_row.isHidden() and dock.review.number_unit.text() == "%",
        "luvulle oma kenttä ja yksikkö",
    )
    dock.review.number_value.setValue(30)
    screenshot(dock, out, "muokkaa_1_lisatieto_kortissa")
    dock.review.add_info()
    housing = next(c for c in dock.review.card_widgets if c.card.code == "asumisenAlue")
    check(any("30 %" in r.label for r in housing.card.infos), "osuus 30 % Asumisen alueelle (P3-02)")
    verbal = next(c for c in dock.review.card_widgets if c.card.role == "sanallinen määräys")
    check(
        verbal.verbal_search is not None and verbal.type_combo is not None and verbal.remove_button is None,
        "sanallinen: teksti lukittu, laji valittavissa",
    )
    check(
        len(verbal.verbal_remove_buttons) == len(verbal.card.verbal_classes),
        "sanallisen lajit poistettavissa",
    )
    pick_verbal(verbal, "kehittamisperiaate")
    check("ei virheitä" in dock.review.check_label.text(), "elävä tarkistus: ei virheitä")
    check("+ kaavamääräys ”Asumisen alue”" in dock.review.diff_label.text(), "ero ehdotukseen")
    screenshot(dock, out, "muokkaa_2_ennen_tallennusta")
    dock.review.edit_basis.setText("sekoittunut alue")
    dock.review.save_edits()
    p = dock.project.units[0].proposal
    check(p.status == "muokattu" and len(dock.project.versions) == 1, "käyttäjän versio tallennettu")
    check(
        "asumisenAlue" in dock.json_view.toPlainText()
        and "kayttotarkoituksenOsuusKerrosalastaPros" in dock.json_view.toPlainText(),
        "Ryhti-JSON heti, ilman uudelleenajoa",
    )
    check("käyttäjän versio" in dock.review.detail.toHtml(), "ehdotus kertoo käyttäjän versiosta")
    check(
        dock.review.units.item(0).text().startswith("✔") and not dock.review.save_edit_button.isEnabled(),
        "tila valmis, ei tallentamattomia",
    )
    check(
        "Ryhmä on käyttäjän versio" in dock.review.edit_state_label.text()
        and dock.review.restore_button.isEnabled(),
        "versio näkyy, palautus mahdollinen",
    )
    # removing Asumisen alue removes its share (P3-03); Peru cancels
    housing = next(c for c in dock.review.card_widgets if c.card.code == "asumisenAlue")
    housing.remove_button.click()
    check(
        not any(c.card.code == "asumisenAlue" for c in dock.review.card_widgets)
        and dock.review.save_edit_button.isEnabled(),
        "poisto vie lisätiedot mukanaan (P3-03)",
    )
    check(
        "− kaavamääräys" not in dock.review.diff_label.text()
        and "Asumisen" not in dock.review.diff_label.text(),
        "ero: Asumisen alue poissa",
    )
    screenshot(dock, out, "muokkaa_3_poisto")
    dock.review.cancel_edits()
    check(any(c.card.code == "asumisenAlue" for c in dock.review.card_widgets), "Peru palauttaa tallennetun")
    dock.export_dir.setText(str(out))
    dock.export_stem.setText("versio")
    dock.export()
    saved = ConversionProject.load(out / "versio.kma.json")
    check(
        len(saved.versions) == 1 and saved.versions[0].basis == "sekoittunut alue",
        "versio tallessa projektissa",
    )
    report = (out / "versio_raportti.md").read_text(encoding="utf-8")
    check("käyttäjän versio" in report.lower(), "raportti kertoo käyttäjän versiosta")
    # vaihe C (ADR-0023): the metric in the report and the proposal for an approved conversion
    check("## Muokkaukset ja oppiminen" in report, "raportin mittari")
    proposal = out / "versio_hyvaksyttavat.yaml"
    check(
        proposal.exists() and "asumisenAlue" in proposal.read_text(encoding="utf-8"),
        "vienti: ehdotus hyväksytyksi muunnokseksi",
    )
    check("hyväksytyksi muunnokseksi" in dock.review.edit_state_label.text(), "Muokkaa kertoo ehdotuksesta")
    dock.new_conversion()
    check(dock.review.group_box.isHidden(), "uusi muunnos tyhjentää lomakkeen")
    dock.load_project(saved)
    dock.convert()
    check(
        dock.project.units[0].proposal.status == "muokattu",
        "avattu projekti: versio käytössä uudelleenajossa",
    )
    dock.review.confirm_restore = lambda: True  # the dialog is not shown in the smoke test
    dock.review.restore_proposal()
    check(dock.project.units[0].proposal.status == "ehdotus" and not dock.project.versions, "Palauta ehdotus")

    # -- 2e. Temporary building restriction: a temporary regulation (plan chapter 6) ----------------
    dock.new_conversion()
    dock.input_kind.setCurrentIndex(dock.input_kind.findData("yksi"))
    dock.heading.setText("ALUE, JOTA KOSKEE MÄÄRÄAIKAINEN RAKENTAMISRAJOITUS")
    dock.letter_code.setText("mrr")
    dock.text.setPlainText(
        "Alueella on voimassa maankäyttö- ja rakennuslain 43 §:n mukainen rakentamisrajoitus."
    )
    dock.convert()
    dock.review.detail_tabs.setCurrentIndex(dock.review.edit_tab)
    (restriction,) = dock.review.card_widgets
    check(
        restriction.card.role == "päämääräys"
        and restriction.card.text
        and restriction.info_button is not None,
        "rajoitus kantaa tekstin ja ottaa lisätiedon",
    )
    restriction.info_button.click()
    check(dock.review.info_search.itemData(0) == "valiaikainenMaarays", "väliaikainen määräys ensimmäisenä")
    choose_info(dock, "valiaikainenMaarays")
    check(
        not dock.review.period_given.box.isChecked() and not dock.review.period_row.isEnabled(),
        "aikaväli valinnainen",
    )
    dock.review.add_info()  # without a period: Ryhti accepts, the code list asks for one (ADR-0024, RK-02)
    (restriction,) = dock.review.card_widgets
    check(
        "Ryhdin ja koodiston ristiriitoja 1" in dock.review.check_label.text()
        and any("(RK-02)" in m for m in restriction.card.messages),
        "ristiriitailmoitus näkyy Muokkaa-välilehdellä (RK-02)",
    )
    screenshot(dock, out, "muokkaa_4a_ristiriita")
    restriction.info_button.click()
    choose_info(dock, "valiaikainenMaarays")
    dock.review.period_given.box.setChecked(True)
    dock.review.period_begin.setDate(QDate(2027, 1, 1))
    dock.review.period_end.setDate(QDate(2028, 12, 31))
    dock.review.add_info()
    (restriction,) = dock.review.card_widgets
    pick_verbal(restriction, "rakentamismaarays")
    check(
        "ei virheitä" in dock.review.check_label.text()
        and "ristiriito" not in dock.review.check_label.text(),
        "rajoitus: ei virheitä eikä ristiriitaa (R-03, R-14 korjattu, aikaväli annettu)",
    )
    screenshot(dock, out, "muokkaa_4_rajoitus")
    dock.review.save_edits()
    dock.export_checks["arho"].setChecked(True)
    dock.export_stem.setText("rajoitus")
    dock.export()
    check("ei siirry Arho-kirjastoon" in dock.export_result.toPlainText(), "vienti kertoo aikavälistä")
    check('"TimePeriodDateOnly"' in dock.json_view.toPlainText(), "Ryhti-JSON: aikaväli")
    dock.export_checks["arho"].setChecked(False)
    dock.review.detail_tabs.setCurrentIndex(0)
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
        dock.set_provider("claude")
        dock.convert()
        check(shown and shown[0] > 0, "kustannusarvio näytetään ennen kutsua")
        check(len(fake.requests) == 1 and dock.last_report.totals()["kutsuja"] == 1, "kielimallikutsu")
        check(dock.project.units[0].proposal.model_check is not None, "hybridiehdotus telakassa")
        dock.convert()  # re-run: the earlier answer is reused, no new call
        check(len(fake.requests) == 1, "uudelleenajo käyttää aiemman vastauksen")
        preview = workflow.request_preview(dock.kb, dock.project)
        check("Järjestelmäohje" in preview and "PDF" in preview, "lähetettävän sisällön esikatselu")
        # Pyydä kielimallin ehdotus for a group the user edited (ADR-0022)
        show_offscreen(dock)
        dock.review.detail_tabs.setCurrentIndex(dock.review.edit_tab)
        verbal = next(c for c in dock.review.card_widgets if c.card.verbal and c.card.text)
        for button in list(verbal.verbal_remove_buttons)[:1]:
            button.click()
        verbal = next(c for c in dock.review.card_widgets if c.card.verbal and c.card.text)
        pick_verbal(verbal, "rakentamistapa")
        dock.review.save_edits()
        calls = len(fake.requests)
        dock.review.ask_model()
        check(
            len(fake.requests) == calls + 1 and "kayttajan_versio" in fake.requests[-1].task_input,
            "muokattu ryhmä kielimallille käyttäjän versiona (Pyydä kielimallin ehdotus)",
        )
        unit = dock.project.units[0]
        check(unit.proposal.status == "muokattu" and unit.suggestions, "vastaus näytetään ehdotuksina")
        take = next(b for b, _ in dock.review.suggestion_buttons.values() if b is not None)
        screenshot(dock, out, "muokkaa_5_ehdotukset")
        take.click()
        dock.review.save_edits()
        check(any(s.state == "otettu" for s in dock.project.units[0].suggestions), "ehdotus otettu käyttöön")
        dock.review.detail_tabs.setCurrentIndex(0)
        hide_offscreen(dock)
    finally:
        auth.load_api_key, workflow.llm_unavailable_reason = original
        providers.create_provider = original_create

    from kaavamaaraysavustaja.plugin.dialogs import EstimateDialog, KeysDialog

    plan = workflow.llm_plan(dock.kb, dock.project, "claude")
    EstimateDialog(plan, 2.0, lambda: "sisältö", True).toggle_content()
    KeysDialog()
    check(True, "dialogit rakentuvat")
    keys_dialog_checks(KeysDialog)

    # -- 4. One real QgsTask through the task manager ----------------------------------------
    dock.set_provider("ei")
    dock.run_synchronously = False
    dock.convert()
    deadline = time.monotonic() + 60
    while dock.tasks and time.monotonic() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.05)
    check(not dock.tasks and dock.project.units[0].proposal.model_check is None, "QgsTask-ajo valmistuu")

    # -- 5. Toolbar Resetoi lomake: the dock as when it was opened ----------------------------
    reset_action = next(a for a in toolbar.actions() if a.text() == "Resetoi lomake")
    dock.input_kind.setCurrentIndex(dock.input_kind.findData("selite"))
    dock.text.setPlainText(LEGEND)
    dock.session.set_policy("L-06", "katja")
    dock.export_checks["arho"].setChecked(True)
    dock.overwrite.setChecked(True)
    dock.tabs.setCurrentIndex(2)
    dock.export_stem.setText("oma_nimi")
    asked = []
    dock.confirm_reset = lambda: asked.append(1) and False
    reset_action.trigger()
    check(
        asked and dock.project is not None and dock.text.toPlainText() == LEGEND,
        "resetointi kysyy ensin; Ei peruu",
    )
    dock.confirm_reset = lambda: True
    plugin.dock_action.setChecked(False)
    reset_action.trigger()
    check(
        dock.project is None
        and dock.previous is None
        and not dock.decisions
        and dock.text.toPlainText() == ""
        and dock.input_kind.currentData() == "yksi"
        and not dock.heading.text()
        and dock.session.policy_value("L-06") == "alkuperaiset"
        and "kaikki suositellussa oletuksessa" in dock.policy_summary.text(),
        "Resetoi lomake: syöte, ratkaisut ja linjaukset alkutilaan",
    )
    check(
        all(b.isChecked() == b.property("default") for b in dock.export_checks.values())
        and not dock.overwrite.isChecked()
        and dock.export_stem.text() == ""
        and dock.export_dir.text() == str(out)
        and dock.review.units.count() == 0
        and dock.review.group_box.isHidden(),
        "Resetoi lomake: vientivalinnat oletuksiin, vientikansio muistetaan",
    )
    check(
        dock.tabs.currentIndex() == 0 and plugin.dock_action.isChecked(),
        "Resetoi lomake: Syöte-välilehti ja telakka näkyviin",
    )
    asked.clear()
    dock.confirm_reset = lambda: asked.append(1) or True
    reset_action.trigger()
    check(not asked, "tyhjä lomake: resetointi ei kysy")

    plugin.unload()
    from qgis.PyQt import sip
    from qgis.PyQt.QtCore import QEvent

    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    check(
        not iface.docks and not iface.menu and plugin.toolbar is None and sip.isdeleted(toolbar),
        "lisäosa poistuu siististi (myös työkalupalkki)",
    )
    print(f"Savutesti läpi. Viedyt tiedostot: {out}")


WINDOWS_FONT, WINDOWS_FONT_SIZE = "Tahoma", 8.25  # the dialog font of Windows (MS Shell Dlg 2)


def keys_dialog_checks(dialog_class) -> None:
    """T-56 (0.15.3): the Syke key saved in API-avaimet… was refused on another workstation (HTTP
    401). The key is cleaned when saved, and Testaa asks Syke. The temporary auth database of this
    test; with ``KMA_SYKE=1`` the development key is stored there and tested against Syke."""
    from qgis.core import QgsApplication

    from kaavamaaraysavustaja.plugin import auth
    from kaavamaaraysavustaja.validation import syke_public_api

    manager = QgsApplication.authManager()
    if manager.isDisabled() or not manager.setMasterPassword("kma-savutesti", True):
        check(True, "API-avaimet: tunnistetietovarasto ei käytössä, ohitetaan")
        return
    dev_key = os.environ.pop("RYHTI_API_KEY", None)  # only the stored key here (never printed)
    os.environ.pop("RYHTI_PROD_API_KEY", None)
    original = syke_public_api.check_key
    try:
        dialog = dialog_class()
        said: list[str] = []
        dialog.notice = said.append
        dialog.fields["syke"].setText(" 0123456789abcdef\u200b0123456789abcdef\u00a0")
        dialog.save("syke")
        check(
            auth.load_api_key("syke") == "0123456789abcdef0123456789abcdef" and "Testaa" in said[-1],
            "API-avaimet: avain tallennetaan ilman välilyöntejä ja näkymättömiä merkkejä",
        )
        sent: list[str] = []
        syke_public_api.check_key = lambda key, **_: (sent.append(key), (False, "HTTP 401: ei hyväksytty."))[
            1
        ]
        accepted, message = dialog.test_syke()
        check(
            not accepted
            and sent == ["0123456789abcdef0123456789abcdef"]
            and "tunnistetietovarastosta" in message,
            f"API-avaimet: Testaa kertoo tuloksen ja avaimen lähteen ({message})",
        )
        # 0.15.4 (T-59): a key for each environment and the environment of the validation
        check(
            dialog.syke_env.currentData() == "test" and "käytössä" in dialog.status["syke"].text(),
            "API-avaimet: Syken testiympäristö oletuksena",
        )
        dialog.fields["syke_prod"].setText("fedcba9876543210fedcba9876543210")
        dialog.save("syke_prod")
        dialog.syke_env.setCurrentIndex(dialog.syke_env.findData("prod"))
        envs: list[str] = []
        syke_public_api.check_key = lambda key, env="test", **_: (
            envs.append((key, env)),
            (True, "Syke hyväksyi API-avaimen."),
        )[1]
        accepted, message = dialog.test_syke()
        check(
            auth.syke_environment() == "prod"
            and auth.syke_key()[:2] == ("fedcba9876543210fedcba9876543210", "prod")
            and envs == [("fedcba9876543210fedcba9876543210", "prod")]
            and "tuotantoympäristö" in message
            and "käytössä" in dialog.status["syke_prod"].text()
            and "käytössä" not in dialog.status["syke"].text(),
            f"API-avaimet: tuotantoympäristö valittavissa omalla avaimellaan ({message})",
        )
        accepted, message = dialog.test_syke("test")
        check(
            envs[-1] == ("0123456789abcdef0123456789abcdef", "test") and "toista ympäristöä" in message,
            "API-avaimet: Testaa testiympäristön rivillä kertoo, ettei validointi käytä sitä",
        )
        dialog.syke_env.setCurrentIndex(dialog.syke_env.findData("test"))
        auth.remove_api_key("syke_prod")
        check(auth.syke_environment() == "test", "API-avaimet: takaisin testiympäristöön")
        syke_public_api.check_key = original
        if dev_key and os.environ.get("KMA_SYKE") == "1":
            dialog.fields["syke"].setText(dev_key)
            dialog.save("syke")
            accepted, message = dialog.test_syke()
            check(
                accepted, f"API-avaimet: Syke hyväksyy tunnistetietovarastoon tallennetun avaimen ({message})"
            )
            accepted, message = syke_public_api.check_key("0123456789abcdef0123456789abcdef")
            check(not accepted and "ei hyväksynyt" in message, "API-avaimet: Syke torjuu väärän avaimen")
            # the production environment answers too (an empty request: no plan); a test key is refused
            accepted, message = syke_public_api.check_key("0123456789abcdef0123456789abcdef", env="prod")
            check(
                not accepted and "tuotantoympäristöä" in message,
                f"API-avaimet: Syken tuotantoympäristö vastaa ({message[:60]}…)",
            )
        auth.remove_api_key("syke")
        check(not auth.stored_authcfg_id("syke"), "API-avaimet: avain poistettu")
    finally:
        syke_public_api.check_key = original
        if dev_key is not None:
            os.environ["RYHTI_API_KEY"] = dev_key


def offscreen() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").startswith("offscreen")


def offscreen_fonts_before_app() -> None:
    """Qt's offscreen platform has no fonts on Windows: it looks in QT_QPA_FONTDIR (by default
    the Qt installation's lib/fonts, missing in OSGeo4W), every glyph is a wide box and the
    narrow dock checks fail. Point it at the system fonts (set before the application exists)."""
    if offscreen() and sys.platform == "win32":
        os.environ.setdefault(
            "QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
        )


def offscreen_font(app) -> None:
    """The font of a Windows dialog (MS Shell Dlg 2 8.25 pt is Tahoma): the dock is measured with
    the same text widths as on the screen."""
    if not offscreen():
        return
    from qgis.PyQt.QtGui import QFont, QFontInfo

    font = QFont(WINDOWS_FONT)
    font.setPointSizeF(WINDOWS_FONT_SIZE)
    app.setFont(font)
    check(
        QFontInfo(app.font()).family() == WINDOWS_FONT,
        f"offscreen: fontti {WINDOWS_FONT} löytyy (QT_QPA_FONTDIR={os.environ.get('QT_QPA_FONTDIR')})",
    )


def main() -> int:
    QCoreApplication.setOrganizationName("KMA-savutesti")
    QCoreApplication.setApplicationName("KMA-savutesti")
    os.environ.setdefault("QGIS_AUTH_DB_DIR_PATH", tempfile.mkdtemp(prefix="kma_auth_"))
    # the recovery files of the plan view (T-28 H6) not into the user's QGIS profile
    os.environ["KMA_PALAUTUSKANSIO"] = tempfile.mkdtemp(prefix="kma_palautus_")
    offscreen_fonts_before_app()
    app = QgsApplication([], True)  # GUI-enabled widgets, no main window shown
    app.initQgis()
    try:
        offscreen_font(app)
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
