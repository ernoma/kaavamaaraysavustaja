"""The dock of the testable version (vaihe 3a, ADR-0016, ADR-0017; feedback round 1 in 0.3.1).

Tabs: 1 Syöte (input, mode, plan level, policy choices explained, language model), 2 Ehdotus
(units with status icons, the proposal in the planner's language and technically, its Ryhti
JSON, the group edited like Arho's regulation group form and saved as the user's version
(Muokkaa, 0.4.0, ADR-0022), with language model suggestions,
with the hint that a saved version can be proposed as an approved conversion (0.4.1, ADR-0023),
rationale, rule results, interpretation questions with who resolved them and how the answer
can be changed) and 3 Vienti (project, report, Ryhti JSON, optional Arho YAML, optional proposal
for the approved conversions, optional Syke validation; existing files are kept unless
overwriting is chosen).

All conversion logic is in ``core/workflow.py``; this module only builds widgets and runs the
work in ``QgsTask``s (``plugin/tasks.py``). The dock works without ``iface`` (tests).
"""

from __future__ import annotations

import copy
import html
from pathlib import Path

from qgis.core import Qgis, QgsApplication, QgsSettings
from qgis.PyQt.QtCore import QDate, Qt, QTimer
from qgis.PyQt.QtGui import QFontDatabase
from qgis.PyQt.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QCompleter,
    QDateEdit,
    QDialog,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTextBrowser,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja.core import editor, plan, search, workflow
from kaavamaaraysavustaja.core.model import ConversionProject
from kaavamaaraysavustaja.core.recovery import UNSAVED
from kaavamaaraysavustaja.plugin.tasks import FunctionTask

SETTINGS = "kaavamaaraysavustaja/telakka/"
TITLE = "Kaavamääräysavustaja"
MODES = [(value, text) for value, text in workflow.MODE_TEXT.items()]
LEVELS = [("yleiskaava", "Yleiskaava"), ("asemakaava", "Asemakaava"), ("maakuntakaava", "Maakuntakaava")]
LLMS = [("ei", "Ei kielimallia (sääntöpohjainen)"), ("claude", "Claude"), ("mistral", "Mistral")]
DEFAULT_LLM = "ei"  # always at start; the choice is not saved in QgsSettings
INPUT_KINDS = [
    ("yksi", "Yksi määräys: otsikko ja teksti erikseen"),
    ("selite", "Liitetty teksti: otsikko ja kirjaintunnus tekstissä (yksi tai useampi merkintä)"),
]
FILTERS = [
    ("kaikki", "Kaikki"),
    ("kysymys", "Avoimet kysymykset"),
    ("ongelma", "Virheet ja varoitukset"),
    ("valmis", "Valmiit"),
]
SCOPES = [("merkinta", "Vain tämä merkintä"), ("projekti", "Kaikki samankaltaiset tässä muunnoksessa")]
EXPORT_LABELS = {
    "projekti": "Muunnosprojekti",
    "markdown": "Muunnosraportti (Markdown)",
    "html": "Muunnosraportti (HTML)",
    "ryhti": "Ryhti-JSON",
    "arho": "Arho-kirjasto",
    "hyvaksyttavat": "Ehdotus hyväksytyiksi muunnoksiksi",
}
SINGLE_HELP = (
    "Kirjoita otsikko ja halutessasi kirjaintunnus omiin kenttiinsä ja määräysteksti alle. "
    "Tyhjä rivi erottaa kappaleet."
)
LEGEND_HELP = (
    "Liitä teksti, jossa merkinnän otsikko on omalla rivillään ISOIN KIRJAIMIN ja kirjaintunnus "
    "otsikon alussa; määräysteksti seuraa otsikkoa. Sopii yhdelle tai usealle merkinnälle: otsikko ja "
    "tunnus luetaan tekstistä, joten niille ei ole omia kenttiä. Yleismääräykset kirjoitetaan otsikon "
    "YLEISMÄÄRÄYKSET alle."
)
SINGLE_PLACEHOLDER = (
    "Kirjoita tai liitä määräyksen teksti. Voimassa olevan määräyksen teksti siirtyy merkki merkiltä; "
    "uuden määräyksen tekstiä ei muuteta."
)
POLICY_INTRO = (
    "Linjaukset ovat tulkintaperiaatteita, joita avustaja noudattaa koko muunnoksessa, esimerkiksi "
    "säilytetäänkö lähteen kirjaintunnus. Oletuksena on suositeltu vaihtoehto. Muuta valintaa vain, jos "
    "tämä muunnos tarvitsee toisen tulkinnan: valinta tallentuu muunnokseen ja raporttiin, ja se näkyy "
    "kysymyskorteissa. Lukittu 🔒 linjaus on Tampereen päätös, eikä sitä voi muuttaa."
)


def _e(text) -> str:
    return html.escape(str(text if text is not None else ""))


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _wrapped(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    return label


def _narrow(combo: QComboBox) -> QComboBox:
    """Long items must not make the dock wide: the combo shrinks, the full text is in the list."""
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(16)
    return combo


def _search_combo(placeholder: str) -> QComboBox:
    """A code list to search by typing a part of the name (K5 codes, additional information)."""
    combo = _narrow(QComboBox())
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    combo.completer().setFilterMode(Qt.MatchFlag.MatchContains)
    combo.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
    combo.lineEdit().setPlaceholderText(placeholder)
    return combo


class _CodeSearch(QWidget):
    """Search field and result list of regulation types (T-28 H1). The rows come from
    core/search.py (``result_rows``): without a query the suggestions for the heading and every
    code to browse, with one the hits with their reasons. ``on_change(value | None)`` is called
    when the user picks a row."""

    def __init__(self, placeholder: str, on_change):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.field = QLineEdit()
        self.field.setPlaceholderText(placeholder)
        self.field.setClearButtonEnabled(True)
        self.field.setToolTip(
            "Hakee nimestä, nimen sanoista ja taivutusmuodoista, synonyymeistä (hakusanasto, Rakennetun "
            "ympäristön pääsanasto, YSO), liitteen 4 otsikoista ja kirjaintunnuksista, ruotsinkielisestä "
            "nimestä ja kuvauksesta. Osuman syy näkyy tuloksen alla."
        )
        layout.addWidget(self.field)
        self.results = QListWidget()
        self.results.setWordWrap(True)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.setMinimumHeight(140)
        self.results.setMaximumHeight(260)
        layout.addWidget(self.results)
        self._timer = QTimer(self)  # a key press does not search at once (long code lists)
        self._timer.setSingleShot(True)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self.refresh)
        self.field.textChanged.connect(self._typed)
        self.results.currentItemChanged.connect(self._picked)
        self._on_change = on_change
        self._source: tuple | None = None
        self._chosen: str | None = None

    def set_source(
        self, kb, plan_level: str, choices, heading: str | None = None, grouped: bool = False
    ) -> None:
        """New codes or a new heading: the field is emptied and the list shows suggestions."""
        self._source = (kb, plan_level, list(choices), heading, grouped)
        self._chosen = None
        self.field.blockSignals(True)
        self.field.clear()
        self.field.blockSignals(False)
        self.refresh()

    def _typed(self, _text: str) -> None:
        self._timer.start()
        self.bring_into_view()

    def bring_into_view(self) -> None:
        """Scroll the page so that the result list is seen while the user types (palaute
        13.12.2026): the field may be at the bottom of the card or the tab. The list first, then
        the field, so that on a low dock the field stays in view and the list below it as far
        as it fits."""
        area = self.parentWidget()
        while area is not None and not isinstance(area, QScrollArea):
            area = area.parentWidget()
        if area is not None:
            area.ensureWidgetVisible(self.results, 0, 8)
            area.ensureWidgetVisible(self.field, 0, 8)

    def refresh(self) -> None:
        self._timer.stop()
        self.results.blockSignals(True)
        self.results.clear()
        current = None
        if self._source is not None:
            kb, plan_level, choices, heading, grouped = self._source
            for row in search.result_rows(
                kb, plan_level, self.field.text(), choices, heading=heading, grouped=grouped
            ):
                item = QListWidgetItem(row.text)
                if row.header:
                    item.setFlags(Qt.ItemFlag.NoItemFlags)
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                else:
                    item.setData(Qt.ItemDataRole.UserRole, row.value)
                    item.setToolTip(row.description)
                    if row.value == self._chosen and current is None:
                        current = item
                self.results.addItem(item)
        if current is not None:
            self.results.setCurrentItem(current)
            self.results.scrollToItem(current)
        self.results.blockSignals(False)

    def _picked(self, item, _previous=None) -> None:
        value = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if value:
            self._chosen = value
        self._on_change(self._chosen)

    def select(self, value: str | None) -> None:
        """Show a saved choice: the list without a query has every code, so it is there."""
        self._chosen = value
        self.field.blockSignals(True)
        self.field.clear()
        self.field.blockSignals(False)
        self.refresh()
        self._on_change(value)

    def value(self) -> str | None:
        return self._chosen

    def reset(self) -> None:
        self.select(None)


def _short(text: str, limit: int = 300) -> str:
    """A long code description shortened at a word; the whole text goes to the tooltip."""
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"


def _typed_index(combo: QComboBox) -> int:
    """The item whose text is in the editable field (-1 if the text is not a list item)."""
    return combo.findText(combo.currentText())


class _OptionRow(QWidget):
    """A radio button with a wrapping label (QRadioButton does not wrap long texts)."""

    def __init__(self, text: str):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.button = QRadioButton()
        layout.addWidget(self.button, 0, Qt.AlignmentFlag.AlignTop)
        self.label = _wrapped(_e(text))
        layout.addWidget(self.label, 1)

    def mousePressEvent(self, event):  # noqa: N802 (Qt API name)
        if self.button.isEnabled():
            self.button.setChecked(True)
        super().mousePressEvent(event)


class _CheckRow(QWidget):
    """A check box with a wrapping label (QCheckBox does not wrap: a long text widens the dock)."""

    def __init__(self, text: str, checked: bool = False):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.box = QCheckBox()
        self.box.setChecked(checked)
        layout.addWidget(self.box, 0, Qt.AlignmentFlag.AlignTop)
        self.label = _wrapped(_e(text))
        self.box.setAccessibleName(text)
        layout.addWidget(self.label, 1)

    def mousePressEvent(self, event):  # noqa: N802 (Qt API name)
        if self.box.isEnabled():
            self.box.toggle()
        super().mousePressEvent(event)


class _RegulationCard(QFrame):
    """A regulation card like Arho's: name, main regulation, removal, value, additional
    information inside the card, the locked text and the verbal regulation types."""

    def __init__(self, dock, card, verbal_classes, verbal_types):
        super().__init__()
        self.card = card
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        head = QHBoxLayout()
        self.title = _wrapped(f"▣ <b>{_e(card.title)}</b> <small>({_e(card.code)})</small>")
        self.title.setToolTip(card.description)
        head.addWidget(self.title, 1)
        self.remove_button = None
        if card.removable:
            self.remove_button = QToolButton()
            self.remove_button.setText("✕")
            self.remove_button.setToolTip("Poista kaavamääräys; sen lisätiedot poistuvat mukana.")
            self.remove_button.clicked.connect(lambda: dock.remove_regulation_card(card.index))
            head.addWidget(self.remove_button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(head)
        if card.text:
            text = _wrapped(f"<i>”{_e(_short(card.text, 400))}”</i>")
            text.setToolTip("Lähdeteksti sellaisenaan: ei muokattavissa (" + card.text[:600] + ")")
            layout.addWidget(text)
        self.type_combo = None
        if card.type_changeable:
            row = QHBoxLayout()
            row.addWidget(QLabel("Kaavamääräyslaji"))
            self.type_combo = _narrow(QComboBox())
            for choice in verbal_types:
                self.type_combo.addItem(choice.name, choice.value)
            self.type_combo.setCurrentIndex(max(0, self.type_combo.findData(card.code)))
            self.type_combo.currentIndexChanged.connect(
                lambda *_: dock.set_verbal_type(card.index, self.type_combo.currentData())
            )
            row.addWidget(self.type_combo, 1)
            layout.addLayout(row)
        self.value_boxes: list = []
        self.value_button = None
        if card.value_input:
            row = QHBoxLayout()
            row.addWidget(QLabel("Arvo"))
            count = 2 if card.value_input == "arvovali" else 1
            for n in range(count):
                if card.value_input == "desimaali":
                    box = QDoubleSpinBox()
                    box.setDecimals(2)
                    box.setRange(-1e9, 1e9)
                else:
                    box = QSpinBox()
                    box.setRange(-2_147_483_647, 2_147_483_647)
                    box.setGroupSeparatorShown(True)
                value = (
                    card.value.number_max if n and card.value else (card.value.number if card.value else None)
                )
                if value is not None:
                    box.setValue(value)
                if n:
                    row.addWidget(QLabel("–"))
                row.addWidget(box, 1)
                self.value_boxes.append(box)
            row.addWidget(QLabel(_e(card.value_unit)))
            self.value_button = QPushButton("Aseta")
            self.value_button.setToolTip("Asettaa suureen arvon (arvotyyppi ja yksikkö Arhon asetuksista).")
            self.value_button.clicked.connect(
                lambda: dock.set_card_value(card.index, *(b.value() for b in self.value_boxes))
            )
            row.addWidget(self.value_button)
            layout.addLayout(row)
        self.info_remove_buttons: list[QToolButton] = []
        for info in card.infos:
            row = QHBoxLayout()
            label = _wrapped(f"• {_e(info.label)}")
            label.setToolTip(f"{info.description} (koodi {info.code})")
            row.addWidget(label, 1)
            button = QToolButton()
            button.setText("✕")
            button.setToolTip("Poista lisätieto")
            button.clicked.connect(lambda _=False, m=info.index: dock.remove_info_row(card.index, m))
            row.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
            self.info_remove_buttons.append(button)
            layout.addLayout(row)
        self.verbal_remove_buttons: list[QToolButton] = []
        self.verbal_search = self.verbal_add = None
        if card.verbal:
            for n, (code, name) in enumerate(card.verbal_classes):
                row = QHBoxLayout()
                row.addWidget(_wrapped(f"Laji: {_e(name)} <small>({_e(code)})</small>"), 1)
                button = QToolButton()
                button.setText("✕")
                button.setToolTip("Poista laji")
                button.clicked.connect(lambda _=False, m=n: dock.remove_verbal_class(card.index, m))
                row.addWidget(button)
                self.verbal_remove_buttons.append(button)
                layout.addLayout(row)
            row = QHBoxLayout()
            self.verbal_search = _search_combo("sanallisen määräyksen laji")
            for choice in verbal_classes:
                self.verbal_search.addItem(choice.name, choice.value)
            self.verbal_search.setCurrentIndex(-1)
            self.verbal_search.setEditText("")
            row.addWidget(self.verbal_search, 1)
            self.verbal_add = QPushButton("+ Laji")
            self.verbal_add.setToolTip(
                "Lisää sanallisen määräyksen laji (RY_Sanallisen_Kaavamaarayksen_Laji)."
            )
            self.verbal_add.clicked.connect(
                lambda: dock.add_verbal_class(
                    card.index,
                    self.verbal_search.itemData(_typed_index(self.verbal_search))
                    if _typed_index(self.verbal_search) >= 0
                    else None,
                )
            )
            row.addWidget(self.verbal_add)
            layout.addLayout(row)
        self.info_button = None
        if card.can_add_info:
            self.info_button = QPushButton("+ Lisätieto")
            self.info_button.setToolTip("Lisää lisätieto tähän kaavamääräykseen.")
            self.info_button.clicked.connect(lambda: dock.open_info_panel(card.index))
            layout.addWidget(self.info_button)
        self.messages = _wrapped("<br>".join(f"<small>{_e(m)}</small>" for m in card.messages))
        self.messages.setVisible(bool(card.messages))
        layout.addWidget(self.messages)


class AvustajaDock(QDockWidget):
    def __init__(self, iface=None, parent=None):
        super().__init__(TITLE, parent)
        self.setObjectName("KaavamaaraysavustajaDock")
        self.iface = iface
        self.settings = QgsSettings()
        self.kb = None
        self.glossary = None
        self.policy_opts: list[workflow.PolicyOption] = []
        self.project: ConversionProject | None = None
        self.previous: ConversionProject | None = None  # model answers reused on re-runs
        self.decisions: list = []
        self.drafts: dict = {}  # unit id -> the group being edited on the Muokkaa tab (ADR-0022)
        self.form = editor.FormView(False, "")  # the Muokkaa tab shown
        self.request: workflow.ConversionRequest | None = None
        self.tasks: list[FunctionTask] = []
        self.policy_boxes: dict[str, QComboBox] = {}
        self.policy_effects: dict[str, QLabel] = {}
        self.option_group: QButtonGroup | None = None
        self.view: workflow.QuestionView | None = None  # the question card shown
        self._saved = None  # (unit, question, decision) of Tallenna ratkaisu until its re-run ends
        self._saved_code = None  # (title, letter code) of a saved letter code until its re-run ends (H3)
        self.lc_view = None  # the row Kirjaintunnus of the Ehdotus tab (plan only, H3)
        self.last_report = None
        self.last_notice = ""
        self.last_export: workflow.ExportResult | None = None
        self._confirmed_budget = 2.0
        self._stem_suggestion: str | None = None
        self._texts: dict[str, str] = {}  # input type -> its text while the other type is shown
        self._shown_kind = INPUT_KINDS[0][0]
        self.run_synchronously = False  # tests: run tasks in the calling thread
        self._map_timer = QTimer(self)
        self._map_timer.setSingleShot(True)
        self._map_timer.setInterval(500)
        self._map_timer.timeout.connect(self._refresh_maps)

        root = QWidget()
        layout = QVBoxLayout(root)
        self.header = _wrapped()
        layout.addWidget(self.header)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.status = _wrapped()
        row = QHBoxLayout()
        row.addWidget(self.progress, 1)
        self.cancel_button = QPushButton("Keskeytä")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_tasks)
        row.addWidget(self.cancel_button)
        layout.addLayout(row)
        layout.addWidget(self.status)
        self.unsaved = _wrapped(f"<small><b>{UNSAVED}</b> kaavan muunnoksessa</small>")  # T-28 H6
        self.unsaved.setToolTip(
            "Tallenna kaavan näkymän työkalurivillä. Muutokset tallentuvat myös palautustiedostoon, joka "
            "tarjotaan, jos QGIS suljetaan kesken."
        )
        self.unsaved.setVisible(False)
        layout.addWidget(self.unsaved)
        self.setWidget(root)

        try:
            from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

            self.kb = KnowledgeBase.load()
            self.policy_opts = workflow.policy_options(self.kb)
            self.glossary = workflow.glossary(self.kb)
        except Exception as error:  # noqa: BLE001 - shown to the user
            self.kb = None
            self.header.setText(f"<b>Tietopohjaa ei voitu ladata:</b> {_e(error)}")
            return
        self.tabs.addTab(self._input_tab(), "1 Syöte")
        self.tabs.addTab(self._review_tab(), "2 Ehdotus")
        self.tabs.addTab(self._export_tab(), "3 Vienti")
        from kaavamaaraysavustaja.plugin.plan_page import PlanPage  # ADR-0025, 4B

        self.plan_page = PlanPage(self)
        self.plan_page.connect_qgis()  # removed in shutdown (T-28 H6)
        self.tabs.addTab(self.plan_page, "Kaava aineistosta")
        self.tabs.setTabToolTip(
            3,
            "Koko kaava paikkatietoaineistosta: aluerajaus ja kaavakohteiden tasot → kaavamääräysryhmät → "
            "Ryhti-JSON.",
        )
        from kaavamaaraysavustaja.plugin.templates_page import TemplatesPage  # ADR-0026, 5B

        self.templates_page = TemplatesPage(self)
        # The checks depend on the plan level (code memberships): check again when it changes.
        self.level.currentIndexChanged.connect(lambda _=0: self.templates_page.refresh())
        self.tabs.addTab(self.templates_page, "Kaavakohdepohjat")
        self.tabs.setTabToolTip(
            4,
            "Kaavakohdepohjat Arhon kirjastomuodossa: kohdetyyppi, maanalaisuus ja kaavamääräysryhmät; avaa, kokoa, "
            "tarkista ja tallenna kirjasto, jonka lisäät Arhossa.",
        )
        self._restore_settings()
        self._update_header()

    # ==================================================================================
    # 1 Syöte

    def _input_tab(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        layout = QVBoxLayout(inner)
        scroll.setWidget(inner)
        outer.addWidget(scroll)

        form = QFormLayout()
        self.input_form = form
        self.mode = QComboBox()
        for value, text in MODES:
            self.mode.addItem(text, value)
        self.mode.setToolTip(
            "Uusi määräys: avustaja ehdottaa rakenteen eikä muuta tekstiä. Voimassa oleva määräys: "
            "teksti siirtyy merkki merkiltä lähteen mukaisena (VOOKA = voimassa olevan kaavan muunnos)."
        )
        self.mode.currentIndexChanged.connect(self._update_header)
        form.addRow("Tila", self.mode)
        self.level = QComboBox()
        for value, text in LEVELS:
            self.level.addItem(text, value)
        form.addRow("Kaavataso", self.level)
        self.input_kind = _narrow(QComboBox())
        for value, text in INPUT_KINDS:
            self.input_kind.addItem(text, value)
        self.input_kind.currentIndexChanged.connect(self._update_input_fields)
        form.addRow("Syöte", self.input_kind)
        self.input_help = _wrapped()
        self.input_help.setTextFormat(Qt.TextFormat.RichText)
        form.addRow(self.input_help)
        # The format example in a marked box so that it is not mistaken for input (P2-01).
        lines = "<br>".join(_e(line) for line in workflow.LEGEND_EXAMPLE.splitlines())
        self.legend_example = _wrapped(
            f"<i>Esimerkki yhdestä merkinnästä (malli, ei syötettä):</i><br><tt>{lines}</tt>"
        )
        self.legend_example.setTextFormat(Qt.TextFormat.RichText)
        self.legend_example.setStyleSheet("QLabel { border: 1px dashed gray; padding: 4px; }")
        form.addRow(self.legend_example)
        self.group_kind = QComboBox()
        self.group_kind.addItem("Kaavakohteen määräys (merkintä)", "merkinta")
        self.group_kind.addItem("Yleismääräys (koko kaava-alue)", "yleismaarays")
        form.addRow("Ryhmän tyyppi", self.group_kind)
        self.heading = QLineEdit()
        self.heading.setPlaceholderText("esim. Kerrostalovaltainen asuntoalue")
        form.addRow("Otsikko", self.heading)
        self.letter_code = QLineEdit()
        self.letter_code.setPlaceholderText("valinnainen, esim. AK")
        form.addRow("Kirjaintunnus", self.letter_code)
        self.map_choice = _narrow(QComboBox())
        self.map_choice.setToolTip(
            "Rajaa muunnoksen valitun kartan merkintöihin. Kartan nimi kirjataan muunnosraporttiin ja "
            "Arho-kirjaston kuvaukseen, ja merkinnät ryhmitellään kirjastossa kartan mukaan."
        )
        form.addRow("Kartta", self.map_choice)
        self.map_help = _wrapped()
        form.addRow(self.map_help)
        layout.addLayout(form)
        layout.addWidget(QLabel("Määräysteksti (tyhjä rivi = kappaleraja):"))
        self.text = QPlainTextEdit()
        self.text.setMinimumHeight(140)
        self.text.textChanged.connect(self._text_changed)
        layout.addWidget(self.text, 1)
        files = QHBoxLayout()
        open_text = QPushButton("Avaa tekstitiedosto…")
        open_text.clicked.connect(self.open_text_file)
        files.addWidget(open_text)
        open_project = QPushButton("Avaa aiempi muunnos (*.kma.json)…")
        open_project.clicked.connect(self.open_project_file)
        files.addWidget(open_project)
        layout.addLayout(files)
        layout.addWidget(self._policy_section())

        llm = QGroupBox("Kielimalli (valinnainen)")
        lform = QFormLayout(llm)
        self.llm = QComboBox()
        for value, text in LLMS:
            self.llm.addItem(text, value)
        lform.addRow("Kielimalli", self.llm)
        self.budget = QDoubleSpinBox()
        self.budget.setRange(0.01, 100.0)
        self.budget.setDecimals(2)
        self.budget.setSuffix(" $")
        self.budget.setValue(2.0)
        lform.addRow("Budjettiraja ajoa kohden", self.budget)
        self.show_content = QCheckBox("Näytä lähetettävä sisältö ennen lähetystä")
        lform.addRow(self.show_content)
        keys = QPushButton("Avaimet…")
        keys.clicked.connect(self.open_keys)
        lform.addRow(keys)
        layout.addWidget(llm)

        buttons = QHBoxLayout()
        self.convert_button = QPushButton("Muunna")
        self.convert_button.setDefault(True)
        self.convert_button.clicked.connect(self.convert)
        buttons.addWidget(self.convert_button)
        clear = QPushButton("Uusi muunnos")
        clear.setToolTip("Tyhjentää syötteen, ratkaisut ja tuloksen.")
        clear.clicked.connect(self.new_conversion)
        buttons.addWidget(clear)
        outer.addLayout(buttons)
        self._update_input_fields()
        return page

    def _set_row_visible(self, field: QWidget, visible: bool) -> None:
        """Qt 5 has no QFormLayout.setRowVisible: hide the label and the field."""
        label = self.input_form.labelForField(field)
        if label is not None:
            label.setVisible(visible)
        field.setVisible(visible)

    def _update_input_fields(self) -> None:
        kind = self.input_kind.currentData()
        single = kind == "yksi"
        if kind != self._shown_kind:  # each input type keeps its own text (P2-01)
            self._texts[self._shown_kind] = self.text.toPlainText()
            self.text.setPlainText(self._texts.get(kind, ""))
            self._shown_kind = kind
        for widget in (self.group_kind, self.heading, self.letter_code):
            self._set_row_visible(widget, single)
        self.legend_example.setVisible(not single)
        if single:
            self.input_help.setText(_e(SINGLE_HELP))
            self.text.setPlaceholderText(SINGLE_PLACEHOLDER)
        else:
            self.input_help.setText(_e(LEGEND_HELP))
            self.text.setPlaceholderText("Liitä teksti tähän. Muoto: ks. esimerkki yllä.")
        self._refresh_maps()

    def _text_changed(self) -> None:
        if self.input_kind.currentData() == "selite":
            self._map_timer.start()

    def _refresh_maps(self) -> None:
        """The map choice is shown only when the pasted text has several maps (P1-02, P1-03)."""
        legend = self.input_kind.currentData() == "selite"
        maps = workflow.legend_maps(self.text.toPlainText()) if legend else []
        current = self.map_choice.currentData()
        self.map_choice.blockSignals(True)
        self.map_choice.clear()
        self.map_choice.addItem("Kaikki kartat", None)
        for title in maps:
            self.map_choice.addItem(title, title)
        self.map_choice.setCurrentIndex(max(0, self.map_choice.findData(current)) if current else 0)
        self.map_choice.blockSignals(False)
        hint = workflow.map_hint(maps)
        self._set_row_visible(self.map_choice, bool(hint))
        self.map_help.setText(hint)
        self.map_help.setVisible(bool(hint))

    # -- policy choices (P1-04) ------------------------------------------------------------

    def _policy_section(self) -> QWidget:
        box = QGroupBox()
        layout = QVBoxLayout(box)
        self.policy_toggle = QToolButton()
        self.policy_toggle.setCheckable(True)
        self.policy_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.policy_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.policy_toggle.setStyleSheet("QToolButton { border: none; font-weight: bold; }")
        self.policy_toggle.toggled.connect(self._toggle_policies)
        layout.addWidget(self.policy_toggle)
        layout.addWidget(_wrapped(POLICY_INTRO))
        self.policy_body = QWidget()
        body = QVBoxLayout(self.policy_body)
        body.setContentsMargins(0, 0, 0, 0)
        for option in self.policy_opts:
            body.addWidget(self._policy_row(option))
        self.policy_body.setVisible(False)
        layout.addWidget(self.policy_body)
        self._update_policy_summary()
        return box

    def _policy_row(self, option: workflow.PolicyOption) -> QWidget:
        row = QWidget()
        layout = QVBoxLayout(row)
        layout.setContentsMargins(0, 6, 0, 0)
        title = QLabel(f"<b>{_e(option.title)}</b>" + (" 🔒" if option.locked else ""))
        title.setToolTip(f"Linjaus {option.id}: {option.question}")
        layout.addWidget(title)
        if option.explanation:
            layout.addWidget(_wrapped(_e(option.explanation)))
        combo = _narrow(QComboBox())
        for value in option.options:
            combo.addItem(
                _capital(option.label(value)) + (" (suositus)" if value == option.default else ""), value
            )
            combo.setItemData(combo.count() - 1, option.effect(value), Qt.ItemDataRole.ToolTipRole)
        combo.setCurrentIndex(max(0, combo.findData(option.default)))
        combo.setEnabled(option.changeable)
        combo.setToolTip(f"Linjaus {option.id}")
        layout.addWidget(combo)
        effect = _wrapped()
        layout.addWidget(effect)
        if option.locked:
            layout.addWidget(_wrapped("🔒 " + _e(option.lock_reason)))
        elif len(option.options) < 2:
            layout.addWidget(
                _wrapped("<i>Muita vaihtoehtoja ei ole vielä käytettävissä tässä versiossa.</i>")
            )
        self.policy_boxes[option.id] = combo
        self.policy_effects[option.id] = effect
        combo.currentIndexChanged.connect(lambda _=0, o=option: self._policy_changed(o))
        combo.activated.connect(self._plan_changed)  # the user's choice only (T-28 H6)
        self._policy_changed(option, summary=False)
        return row

    def _policy_changed(self, option: workflow.PolicyOption, summary: bool = True) -> None:
        value = self.policy_boxes[option.id].currentData()
        self.policy_effects[option.id].setText(f"<i>Vaikutus:</i> {_e(option.effect(value))}")
        if summary:
            self._update_policy_summary()

    def _update_policy_summary(self) -> None:
        self.policy_toggle.setText(
            "Linjausvalinnat – " + workflow.policy_summary(self.policy_opts, self._overrides())
        )

    def _toggle_policies(self, checked: bool) -> None:
        self.policy_toggle.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)
        self.policy_body.setVisible(checked)

    def _overrides(self) -> dict[str, str]:
        selected = {pid: box.currentData() for pid, box in self.policy_boxes.items()}
        return workflow.policy_overrides(self.policy_opts, selected)

    def _update_header(self) -> None:
        if self.kb is None:
            return
        text, details = workflow.header(self.kb, self.mode.currentData())
        self.header.setText(text)
        self.header.setToolTip(details)

    def read_request(self) -> workflow.ConversionRequest:
        legend = self.input_kind.currentData() == "selite"
        if legend:
            self._refresh_maps()  # the text may have changed just before Muunna
        return workflow.ConversionRequest(
            text=self.text.toPlainText(),
            heading=None if legend else self.heading.text(),
            letter_code=None if legend else self.letter_code.text(),
            kind=self.group_kind.currentData(),
            legend=legend,
            map=self.map_choice.currentData() if legend else None,
            mode=self.mode.currentData(),
            plan_level=self.level.currentData(),
            overrides=self._overrides(),
            decisions=list(self.decisions),
            versions=list(self.versions()),
        )

    def versions(self) -> list:
        """The user's versions (ADR-0022): of the shown conversion, or of an opened project."""
        source = self.project or self.previous
        return list(source.versions) if source is not None else []

    def open_text_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Avaa tekstitiedosto", "", "Teksti (*.txt *.md);;Kaikki (*)"
        )
        if path:
            self.text.setPlainText(Path(path).read_text(encoding="utf-8-sig"))

    def open_project_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Avaa muunnosprojekti", "", "Muunnosprojekti (*.kma.json)"
        )
        if path:
            project = ConversionProject.load(Path(path))
            if project.plan_source is not None:  # a plan: its own view, asks about unsaved changes
                if self.plan_page.ask_save_changes():
                    self.plan_page.open_project(project, Path(path))
                return
            self.load_project(project)

    def show_unsaved(self, on: bool) -> None:
        """ "• tallentamattomia muutoksia" in the dock's title and under the status (T-28 H6)."""
        self.setWindowTitle(f"{TITLE} {UNSAVED}" if on else TITLE)
        self.unsaved.setVisible(on)

    def _plan_changed(self, *_args) -> None:
        """A change in the plan (decisions, letter codes, versions, policies) for H6."""
        if self.kb is not None and (self.is_plan() or self.plan_page.has_work()):
            self.plan_page.changed()

    def is_plan(self) -> bool:
        """The shown conversion is a plan from spatial data (tab *Kaava aineistosta*)."""
        return self.project is not None and self.project.plan is not None

    def restore_policies(self, project: ConversionProject) -> None:
        changeable = {o.id for o in self.policy_opts if o.changeable}
        for choice in project.policy_choices:
            box = self.policy_boxes.get(choice.id)
            if box is not None and choice.id in changeable:
                box.setCurrentIndex(max(0, box.findData(choice.option)))

    def rerun_current(self) -> None:
        """*Aja uudelleen ratkaisuin*: a plan is read from its layers and converted again."""
        if self.is_plan():
            self.plan_page.convert()
        else:
            self.convert()

    def load_project(self, project: ConversionProject) -> None:
        """An earlier conversion: its decisions and model answers are kept on re-runs."""
        if project.plan is not None:  # a plan from spatial data opens in its own view
            self.plan_page.open_project(project)
            return
        self.previous = project
        self.decisions = list(project.decisions)
        self.drafts = {}
        self.mode.setCurrentIndex(max(0, self.mode.findData(project.meta.mode)))
        self.level.setCurrentIndex(max(0, self.level.findData(project.meta.plan_level)))
        self.restore_policies(project)
        if len(project.units) == 1:
            unit = project.units[0]
            self.input_kind.setCurrentIndex(self.input_kind.findData("yksi"))
            self.heading.setText(unit.heading_raw or unit.heading or "")
            self.letter_code.setText(unit.letter_code_raw or "")
            self.group_kind.setCurrentIndex(max(0, self.group_kind.findData(unit.kind)))
            self.text.setPlainText(unit.raw_text)
        else:
            self.input_kind.setCurrentIndex(self.input_kind.findData("selite"))
            self.notify(
                "Monen yksikön muunnos avattu. Liitä teksti uudelleen Syöte-välilehdelle, jos haluat ajaa "
                "sen uudelleen (ratkaisut ja kielimallin vastaukset säilyvät)."
            )
        self.set_project(project)

    def new_conversion(self) -> None:
        self.project = self.previous = None
        self.decisions = []
        self.drafts = {}
        self.heading.clear()
        self.letter_code.clear()
        self.text.clear()
        self._texts = {}
        self.units.clear()
        self.detail.clear()
        self._show_questions(None)
        self._show_edits(None)
        self._show_json()
        self._update_counts()
        if self.export_stem.text() == (self._stem_suggestion or ""):
            self.export_stem.clear()
        self._stem_suggestion = None
        self.status.setText("")

    def has_work(self) -> bool:
        """Something a reset would discard: a text, a heading or a conversion."""
        texts = [self.text.toPlainText(), self.heading.text(), self.letter_code.text(), *self._texts.values()]
        return (
            self.project is not None
            or self.previous is not None
            or any(t.strip() for t in texts)
            or self.plan_page.has_layers()
        )

    def has_text_work(self) -> bool:
        """Work of the text conversion (tab 1 Syöte) that a reset would discard."""
        texts = [self.text.toPlainText(), self.heading.text(), self.letter_code.text(), *self._texts.values()]
        return (self.project is not None and not self.is_plan()) or any(t.strip() for t in texts)

    def confirm_reset(self) -> bool:
        answer = QMessageBox.question(
            self,
            "Resetoi lomake",
            "Syöte, ratkaisut, muokkaukset ja tulos tyhjennetään, ja valinnat palautuvat oletuksiin. "
            "Vientiä tekemättömät muutokset menetetään. Jatketaanko?",
        )
        return answer == QMessageBox.StandardButton.Yes

    def reset_form(self) -> bool:
        """The dock as when it was opened (toolbar *Resetoi lomake*): Uusi muunnos, and the input
        type, group type, policy choices, export choices and tabs back to their defaults. The
        saved preferences (mode, plan level, budget, export folder) are read again and the
        language model is Ei kielimallia. Not while a task runs; asks first when there is something to lose."""
        if self.kb is None:
            return False
        if self.tasks:
            self.notify("Muunnos on käynnissä. Keskeytä tai odota se ensin.", warning=True)
            return False
        if self.plan_page.tracker.has_unsaved:  # the plan: Tallenna… / Älä tallenna / Peruuta (H6)
            if not self.plan_page.ask_save_changes():
                return False
            if self.has_text_work() and not self.confirm_reset():
                return False
        elif self.has_work() and not self.confirm_reset():
            return False
        self._map_timer.stop()
        self.new_conversion()
        self.export_stem.clear()
        self.input_kind.setCurrentIndex(0)
        self._texts = {}
        self.text.clear()
        self.group_kind.setCurrentIndex(0)
        for option in self.policy_opts:
            box = self.policy_boxes[option.id]
            box.setCurrentIndex(max(0, box.findData(option.default)))
        self.policy_toggle.setChecked(False)
        self._update_policy_summary()
        self._restore_settings()
        for box in self.export_checks.values():
            box.setChecked(bool(box.property("default")))
        self.include_incomplete.setChecked(False)
        self.overwrite.setChecked(False)
        self.export_result.clear()
        self.last_export = None
        self.filter.setCurrentIndex(0)
        self.json_scope.setCurrentIndex(0)
        self.detail_tabs.setCurrentIndex(0)
        self.plan_page.reset()
        self.tabs.setCurrentIndex(0)
        self._update_input_fields()
        self._update_header()
        self.notify("Lomake palautettu alkutilaan.")
        return True

    # ==================================================================================
    # Conversion (QgsTask)

    def convert(self) -> None:
        """Rule-based conversion; then, if chosen, the cost estimate and the model run."""
        try:
            request = self.read_request()
            workflow.build_units(request)
        except workflow.InputError as error:
            self.notify(str(error), warning=True)
            return
        self.request = request
        if self.project is not None:
            self.previous = self.project
        self._save_settings()
        kb = self.kb

        def work(task: FunctionTask):
            return workflow.rule_based(kb, request)

        self.start_task("Kaavamääräysavustaja: sääntöpohjainen muunnos", work, self._rule_based_done)

    def _rule_based_done(self, task: FunctionTask) -> None:
        if task.error is not None:
            self.notify(f"Muunnos epäonnistui: {task.error}", warning=True, details=task.error_text)
            return
        project = task.result
        unsaved = (
            [u for u in project.units if editor.dirty(self.project, u, self.drafts.get(u.id))]
            if self.project
            else []
        )
        self.drafts = {}
        self.set_project(project)
        if unsaved:
            self.notify(
                "Muokkaa-välilehden tallentamattomat muutokset hylättiin, kun muunnos ajettiin uudelleen."
            )
        skipped = workflow.input_warnings(project)
        note = ""
        if skipped:
            self.notify(
                "Liitetystä tekstistä ohitettiin rivejä, joita ei tunnistettu merkinnöiksi: "
                + "; ".join(skipped[:3])
                + (" …" if len(skipped) > 3 else ""),
                warning=True,
            )
            note = f" Tekstistä ohitettiin {len(skipped)} riviä (otsikkoa ei tunnistettu)."
        provider = self.llm.currentData()
        if provider == "ei":
            self.status.setText(workflow.summary_text(project) + " Sääntöpohjainen muunnos." + note)
            return
        self.run_model(project, provider)

    def run_model(self, project: ConversionProject, provider: str, only: list[str] | None = None) -> None:
        from kaavamaaraysavustaja.core.llm.base import LLMError
        from kaavamaaraysavustaja.core.llm.providers import create_provider
        from kaavamaaraysavustaja.plugin import auth

        summary = workflow.summary_text(project)
        try:
            key = auth.load_api_key(provider)
        except auth.AuthError as error:
            key = None
            self.notify(str(error), warning=True)
        reason = workflow.llm_unavailable_reason(provider, key)
        if reason:
            self.notify(reason, warning=True)
            self.status.setText(summary + " Sääntöpohjainen muunnos (kielimalli ei käytössä).")
            return
        plan = workflow.llm_plan(self.kb, project, provider, previous=self.previous, only=only)
        budget = self.budget.value()
        if plan.estimate.units:
            if not self.confirm_estimate(plan, project):
                self.status.setText(summary + " Kielimallia ei kutsuttu.")
                return
            budget = self._confirmed_budget
        elif only:
            pass  # the same version was sent earlier: its answer is used again
        elif not plan.reuse:
            self.status.setText(
                summary + " Kaikki yksiköt ratkesivat sääntöpohjaisesti; kielimallia ei tarvittu."
            )
            return
        try:
            model_provider = create_provider(provider, plan.model, api_key=key)
        except LLMError as error:
            self.notify(str(error), warning=True)
            return
        working = copy.deepcopy(project)
        kb, decisions = self.kb, list(self.decisions)

        def work(task: FunctionTask):
            report = workflow.run_llm(
                kb,
                working,
                model_provider,
                plan.model,
                budget=budget,
                reuse=plan.reuse,
                decisions=decisions,
                should_stop=task.stopped,
                progress=task.say,
                only=only,
            )
            return working, report

        self.start_task(f"Kaavamääräysavustaja: kielimalli {provider}", work, self._model_done)

    def confirm_estimate(self, plan, project) -> bool:
        from kaavamaaraysavustaja.plugin.dialogs import EstimateDialog

        dialog = EstimateDialog(
            plan,
            self.budget.value(),
            lambda: workflow.request_preview(self.kb, project, reuse=plan.reuse, only=plan.only),
            self.show_content.isChecked(),
            self,
        )
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        self._confirmed_budget = dialog.budget.value()
        return accepted

    def _model_done(self, task: FunctionTask) -> None:
        if task.error is not None:
            self.notify(f"Kielimalliajo epäonnistui: {task.error}", warning=True, details=task.error_text)
            return
        project, report = task.result
        self.last_report = report
        self.set_project(project)  # the drafts of the Muokkaa tab stay (an answer is suggestions)
        t = report.totals()
        parts = [
            f"Kielimalli: {t['kutsuja']} kutsua, {t['kustannus_usd']:.2f} $",
            f"uudelleenkäytetty {t['uudelleenkaytettyja']}",
        ]
        if t["budjetin_takia_ohitettuja"]:
            parts.append(f"budjettirajan takia sääntöpohjaisiksi {t['budjetin_takia_ohitettuja']}")
        if t["keskeytettyja"]:
            parts.append(f"keskeytetty {t['keskeytettyja']}")
        if t["virheita"]:
            parts.append(f"virheitä {t['virheita']}")
        self.status.setText(workflow.summary_text(project) + " " + ", ".join(parts) + ".")

    def start_task(self, description: str, function, on_done) -> None:
        task = FunctionTask(description, function, lambda t: self._task_done(t, on_done))
        task.message.connect(self.status.setText)
        task.progressChanged.connect(lambda value: self.progress.setValue(int(value)))
        self.tasks.append(task)
        self.progress.setValue(0)
        self.progress.setVisible(True)
        self.cancel_button.setEnabled(True)
        self.convert_button.setEnabled(False)
        self.rerun.setEnabled(False)
        self.highlight_rerun(False)
        self.plan_page.set_busy(True)
        self.templates_page.set_busy(True)
        self.status.setText(description + " …")
        if self.run_synchronously:
            ok = task.run()
            task.finished(ok)
        else:
            QgsApplication.taskManager().addTask(task)

    def _task_done(self, task: FunctionTask, on_done) -> None:
        if task in self.tasks:
            self.tasks.remove(task)
        if not self.tasks:
            self.progress.setVisible(False)
            self.cancel_button.setEnabled(False)
            self.convert_button.setEnabled(True)
            self.rerun.setEnabled(True)
            self.plan_page.set_busy(False)
            self.templates_page.set_busy(False)
        on_done(task)
        if self._saved is not None:
            self.after_rerun(task)
        if self._saved_code is not None:
            self.after_letter_code(task)

    def cancel_tasks(self) -> None:
        for task in list(self.tasks):
            task.cancel()
        self.status.setText(
            "Keskeytetään: käsittelyssä oleva kutsu valmistuu, loput jäävät sääntöpohjaisiksi."
        )

    # ==================================================================================
    # 2 Ehdotus

    def _review_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        top = QHBoxLayout()
        top.addWidget(QLabel("Suodata:"))
        self.filter = QComboBox()
        for value, text in FILTERS:
            self.filter.addItem(text, value)
        self.filter.currentIndexChanged.connect(self._fill_units)
        top.addWidget(self.filter, 1)
        layout.addLayout(top)
        splitter = QSplitter(Qt.Orientation.Vertical)
        self.units = QListWidget()
        self.units.currentItemChanged.connect(self._unit_selected)
        splitter.addWidget(self.units)
        self.detail_tabs = QTabWidget()
        proposal_page = QWidget()
        proposal_layout = QVBoxLayout(proposal_page)
        proposal_layout.setContentsMargins(0, 0, 0, 0)
        proposal_layout.addWidget(self._letter_code_row())
        self.detail = QTextBrowser()
        self.detail.setOpenExternalLinks(False)
        proposal_layout.addWidget(self.detail, 1)
        self.detail_tabs.addTab(proposal_page, "Ehdotus")
        self.detail_tabs.addTab(self._json_page(), "Ryhti-JSON")
        self.detail_tabs.addTab(self._edits_page(), "Muokkaa")
        self.detail_tabs.setTabToolTip(
            2,
            "Muokkaa valitun yksikön kaavamääräysryhmää kuten Arhon kaavamääräysryhmälomakkeella.",
        )
        splitter.addWidget(self.detail_tabs)
        questions = QScrollArea()
        questions.setWidgetResizable(True)
        questions.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # texts wrap
        questions.setWidget(self._questions_box())
        splitter.addWidget(questions)
        splitter.setSizes([140, 340, 300])
        layout.addWidget(splitter, 1)
        self._show_questions(None)
        self._show_edits(None)
        return page

    def _letter_code_row(self) -> QWidget:
        """*Kirjaintunnus* of the Ehdotus tab in a plan (H3): the code, its suggestion and Tallenna.
        The logic is in ``core/plan.py`` (``letter_code_view``); hidden in a text conversion."""
        self.lc_row = QFrame()
        self.lc_row.setObjectName("kirjaintunnusrivi")
        layout = QVBoxLayout(self.lc_row)
        layout.setContentsMargins(4, 4, 4, 4)
        self.lc_message = _wrapped()
        layout.addWidget(self.lc_message)
        row = QHBoxLayout()
        row.addWidget(QLabel("Kirjaintunnus"))
        self.lc_field = QLineEdit()
        self.lc_field.setPlaceholderText("esim. A/V")
        self.lc_field.returnPressed.connect(self.save_letter_code)
        row.addWidget(self.lc_field, 1)
        self.lc_save = QPushButton("Tallenna")
        self.lc_save.setToolTip(
            "Tallentaa tunnuksen kaikille saman otsikon ryhmille (sama kuin vaiheen 3 Muunnos taulukossa) ja "
            "ajaa muunnoksen heti uudelleen."
        )
        self.lc_save.clicked.connect(self.save_letter_code)
        row.addWidget(self.lc_save)
        layout.addLayout(row)
        self.lc_basis = _wrapped()
        layout.addWidget(self.lc_basis)
        self.lc_row.setVisible(False)
        return self.lc_row

    def _show_letter_code(self, unit) -> None:
        view = None
        if unit is not None and self.is_plan():
            view = plan.letter_code_view(self.kb, self.project, unit, self.plan_page.settings)
        self.lc_view = view
        self.lc_row.setVisible(view is not None)
        if view is None:
            return
        self.lc_message.setText(f"<b>⚠ {_e(view.message)}</b>")
        self.lc_message.setVisible(view.missing)
        self.lc_field.setText(view.value)
        self.lc_field.setCursorPosition(0)
        self.lc_basis.setText(f"<small>{_e(view.basis)}</small>")
        self.lc_row.setProperty("korostettu", view.missing)
        self.lc_row.setStyleSheet(
            "QFrame#kirjaintunnusrivi { background: #fde8c8; border: 2px solid #d08000; }"
            if view.missing
            else ""
        )

    def save_letter_code(self) -> None:
        """*Tallenna* of the row Kirjaintunnus: to ``letter_codes`` of the plan (all groups of the
        title); the conversion runs again at once by the rule of H2."""
        unit = self.selected_unit()
        if unit is None or self.lc_view is None:
            return
        code = plan.save_letter_code(self.plan_page.settings, unit.heading, self.lc_field.text())
        self._letter_code_saved(unit.heading, code)

    def _letter_code_saved(self, heading: str | None, code: str) -> None:
        self._plan_changed()
        if workflow.rerun_after_decision(self.run_settings()):
            self._saved_code = (heading, code)
            self.rerun_current()
            if self._saved_code is not None and not self.tasks:  # the re-run could not start
                self._saved_code = None
                self.status.setText(plan.letter_code_status(heading, code, rerun=False))
            return
        self.status.setText(plan.letter_code_status(heading, code, rerun=False))
        self.highlight_rerun(True)

    def after_letter_code(self, task) -> None:
        """After the re-run of a saved letter code: the plain status, back on the Ehdotus tab."""
        saved, self._saved_code = self._saved_code, None
        if saved is None or task.error is not None or self.project is None:
            return
        heading, code = saved
        self.status.setText(plan.letter_code_status(heading, code, project=self.project, rerun=True))
        self.tabs.setCurrentIndex(1)

    def _json_page(self) -> QWidget:
        """Ryhti JSON of the selected unit or the whole conversion, as exported (P1-07)."""
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        row.addWidget(QLabel("Näytä:"))
        self.json_scope = QComboBox()
        self.json_scope.addItem("Valittu yksikkö", "yksikko")
        self.json_scope.addItem("Koko muunnos", "kaikki")
        self.json_scope.currentIndexChanged.connect(self._show_json)
        row.addWidget(self.json_scope, 1)
        copy_button = QPushButton("Kopioi")
        copy_button.setToolTip("Kopioi näkyvä Ryhti-JSON leikepöydälle.")
        copy_button.clicked.connect(self.copy_json)
        row.addWidget(copy_button)
        layout.addLayout(row)
        self.json_notes = _wrapped()
        layout.addWidget(self.json_notes)
        self.json_view = QPlainTextEdit()
        self.json_view.setReadOnly(True)
        self.json_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.json_view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        layout.addWidget(self.json_view, 1)
        return page

    def _questions_box(self) -> QWidget:
        questions = QGroupBox("Tulkintakysymykset")
        qlayout = QVBoxLayout(questions)
        self.question = _narrow(QComboBox())
        self.question.currentIndexChanged.connect(self._question_selected)
        qlayout.addWidget(self.question)
        self.question_text = _wrapped()
        qlayout.addWidget(self.question_text)
        self.resolution = _wrapped()
        qlayout.addWidget(self.resolution)
        self.options_box = QVBoxLayout()
        qlayout.addLayout(self.options_box)
        self.policy_switch_row = QWidget()
        switch = QVBoxLayout(self.policy_switch_row)  # one above the other: the dock may be narrow
        switch.setContentsMargins(0, 0, 0, 0)
        self.policy_switch = _narrow(QComboBox())
        switch.addWidget(self.policy_switch)
        self.policy_switch_button = QPushButton("Vaihda linjaus ja aja uudelleen")
        self.policy_switch_button.setToolTip(
            "Vaihtaa linjausvalinnan tälle muunnokselle (sama kuin Syöte-välilehden linjausvalinnoissa) ja "
            "ajaa muunnoksen uudelleen."
        )
        self.policy_switch_button.clicked.connect(self.switch_policy)
        switch.addWidget(self.policy_switch_button)
        qlayout.addWidget(self.policy_switch_row)
        # K5: the card's last choice *Valitsen kaavamääräyslajin itse* shows the search of the
        # national code list (P3-01, H2); otherwise the search is hidden.
        self.code_row = QWidget()
        code = QVBoxLayout(self.code_row)
        code.setContentsMargins(20, 0, 0, 0)
        code.addWidget(
            _wrapped(
                "<i>Kaavamääräyslaji kansallisesta koodistosta (RY_Kaavamaarayslaji). Ehdotukset otsikon "
                "perusteella ovat ylimpänä; hae nimellä, synonyymillä tai kirjaintunnuksella.</i>"
            )
        )
        self.code_search = _CodeSearch("hae, esim. loma-asunto, työpaikka tai RA", self._code_selected)
        code.addWidget(self.code_search)
        self.code_info = _wrapped()
        code.addWidget(self.code_info)
        self._codes_key: tuple | None = None
        self._code_choices: dict = {}
        self.code_row.setVisible(False)
        qlayout.addWidget(self.code_row)
        form = QFormLayout()
        self.scope = _narrow(QComboBox())
        for value, text in SCOPES:
            self.scope.addItem(text, value)
        form.addRow("Laajuus", self.scope)
        self.basis = QLineEdit()
        self.basis.setPlaceholderText("valinnainen perustelu päätöslokiin")
        form.addRow("Perustelu", self.basis)
        qlayout.addLayout(form)
        buttons = QGridLayout()  # two rows: three buttons side by side would widen a narrow dock
        self.save_answer = QPushButton("Tallenna ratkaisu")
        self.save_answer.setToolTip(
            "Tallentaa valitun vaihtoehdon tai itse valitun kaavamääräyslajin päätöslokiin ja ajaa "
            "muunnoksen heti uudelleen (maksullisen kielimallin kanssa vasta Aja uudelleen ratkaisuin)."
        )
        self.save_answer.clicked.connect(self.save_decision)
        buttons.addWidget(self.save_answer, 0, 0)
        self.remove_answer = QPushButton("Poista oma ratkaisu")
        self.remove_answer.setToolTip("Kysymys palaa avoimeksi, kun ajat muunnoksen uudelleen.")
        self.remove_answer.clicked.connect(self.remove_own_decision)
        buttons.addWidget(self.remove_answer, 0, 1)
        self.rerun = QPushButton("Aja uudelleen ratkaisuin")
        self.rerun.setToolTip(
            "Sääntöpohjainen muunnos uudelleen ratkaisujen ja käyttäjän versioiden kanssa; aiemmat "
            "kielimallin vastaukset käytetään uudelleen ilman kustannusta."
        )
        self.rerun.clicked.connect(lambda: self.rerun_current())
        buttons.addWidget(self.rerun, 1, 0, 1, 2)
        qlayout.addLayout(buttons)
        self.decision_count = _wrapped()
        qlayout.addWidget(self.decision_count)
        return questions

    def _update_counts(self, note: str = "") -> None:
        text = f"Ratkaisuja päätöslokissa: {len(self.decisions)}"
        versions = len(self.project.versions) if self.project else 0
        if versions:
            text += f" · käyttäjän versioita: {versions}"
        self.decision_count.setText(text + (f". {note}" if note else ""))

    # -- Muokkaa: the group like Arho's regulation group form, in the dock (ADR-0022) -------------
    # All logic is in core/editor.py; here only the widgets. The parts are one below the other
    # because the dock is narrow: the group, the regulation cards with their additional
    # information, the recommendations, the search to add a regulation, the check, the language
    # model suggestions and the difference to the assistant's proposal.

    def _edits_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # texts wrap
        page = QWidget()
        self.edit_page = page
        layout = QVBoxLayout(page)
        self.edit_message = _wrapped()
        layout.addWidget(self.edit_message)
        self.edit_state_label = _wrapped()
        layout.addWidget(self.edit_state_label)
        self.stale_button = QPushButton("Käytä silti")
        self.stale_button.setToolTip(
            "Ottaa käyttäjän version rakenteen käyttöön muuttuneelle lähdetekstille: sanalliset määräykset "
            "tulevat uudesta tekstistä. Tallenna muutokset tallentaa sen."
        )
        self.stale_button.clicked.connect(self.use_stale_version)
        layout.addWidget(self.stale_button)

        # Ryhmän tiedot
        self.group_box = QGroupBox("Ryhmän tiedot")
        form = QFormLayout(self.group_box)
        self.group_title = QLineEdit()
        self.group_title.editingFinished.connect(self._title_edited)
        form.addRow("Otsikko", self.group_title)
        self.group_code = QLineEdit()
        self.group_code.setMaximumWidth(90)
        self.group_code.editingFinished.connect(self._code_edited)
        self.group_type = QComboBox()
        for value, label in editor.TYPE_LABELS.items():
            self.group_type.addItem(label, value)
        self.group_type.setToolTip(
            "Arhon kaavamääräysryhmän tyyppi. Johdetaan geometriasta ja pääkäyttötarkoituksesta tai "
            "osa-alueesta; vaihto muuttaa geometrian."
        )
        self.group_type.currentIndexChanged.connect(self._type_changed)
        row = QHBoxLayout()
        row.addWidget(self.group_code)
        row.addWidget(QLabel("Tyyppi"))
        row.addWidget(self.group_type, 1)
        form.addRow("Kirjaintunnus", row)
        self.group_source = _wrapped()
        form.addRow("Lähde", self.group_source)
        layout.addWidget(self.group_box)

        # Kaavamääräykset (cards, rebuilt after every change)
        self.cards_title = QLabel("<b>Kaavamääräykset</b>")
        layout.addWidget(self.cards_title)
        self.cards_box = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_box)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.cards_box)
        self.card_widgets: list[_RegulationCard] = []
        self._info_panel()
        self.recs_label = _wrapped()
        layout.addWidget(self.recs_label)

        # Kaavamääräyksen haku ja lisäys
        self.reg_box = QGroupBox("Lisää kaavamääräys")
        regs = QVBoxLayout(self.reg_box)
        regs.addWidget(
            _wrapped(
                "<i>Hae kaavatason koodeista (RY_Kaavamaarayslaji); otsikkotason koodit ryhmittelevät. "
                "Aluevaraus saa saman pääkäyttötarkoituksen kuin päämääräys.</i>"
            )
        )
        self.reg_search = _CodeSearch("hae, esim. asumisen, loma-asunto tai RA", self._reg_selected)
        regs.addWidget(self.reg_search)
        self.reg_desc = _wrapped()
        regs.addWidget(self.reg_desc)
        self.add_reg_button = QPushButton("Lisää kaavamääräys")
        self.add_reg_button.clicked.connect(self.add_regulation)
        regs.addWidget(self.add_reg_button)
        self._regs_level: str | None = None
        self._reg_choices: dict = {}
        layout.addWidget(self.reg_box)

        # Tarkistus
        self.check_label = _wrapped()
        layout.addWidget(self.check_label)
        self.group_msgs = _wrapped()
        layout.addWidget(self.group_msgs)

        # Kielimallin ehdotukset (ADR-0022)
        self.suggest_box = QGroupBox("Kielimallin ehdotukset")
        suggest = QVBoxLayout(self.suggest_box)
        self.suggest_help = _wrapped(
            "<i>Kielimalli saa ryhmän käyttäjän versiona. Vastaus ei korvaa sitä: ota ehdotukset käyttöön "
            "yksitellen ja tallenna. Kustannusarvio näytetään ennen lähetystä.</i>"
        )
        suggest.addWidget(self.suggest_help)
        self.suggest_rows = QWidget()
        self.suggest_layout = QVBoxLayout(self.suggest_rows)
        self.suggest_layout.setContentsMargins(0, 0, 0, 0)
        suggest.addWidget(self.suggest_rows)
        self.ask_model_button = QPushButton("Pyydä kielimallin ehdotus")
        self.ask_model_button.setToolTip(
            "Lähettää tämän ryhmän kielimallille (Syöte-välilehden kielimalli) kustannusarvion jälkeen."
        )
        self.ask_model_button.clicked.connect(self.ask_model)
        suggest.addWidget(self.ask_model_button)
        layout.addWidget(self.suggest_box)

        # Ero, perustelu ja tallennus
        basis = QFormLayout()
        self.edit_basis = QLineEdit()
        self.edit_basis.setPlaceholderText("valinnainen, näkyy perusteluissa")
        basis.addRow("Perustelu", self.edit_basis)
        layout.addLayout(basis)
        self.diff_label = _wrapped()
        layout.addWidget(self.diff_label)
        buttons = QGridLayout()  # two rows: three buttons side by side would widen a narrow dock
        self.restore_button = QPushButton("Palauta ehdotus")
        self.restore_button.setToolTip("Poistaa käyttäjän version: avustajan ehdotus on taas tulos.")
        self.restore_button.clicked.connect(self.restore_proposal)
        buttons.addWidget(self.restore_button, 0, 0)
        self.cancel_edit_button = QPushButton("Peru")
        self.cancel_edit_button.setToolTip("Hylkää tallentamattomat muutokset.")
        self.cancel_edit_button.clicked.connect(self.cancel_edits)
        buttons.addWidget(self.cancel_edit_button, 0, 1)
        self.save_edit_button = QPushButton("Tallenna muutokset")
        self.save_edit_button.setToolTip(
            "Tallentaa käyttäjän version; tulos näkyy heti Ehdotus- ja Ryhti-JSON-välilehdillä."
        )
        self.save_edit_button.clicked.connect(self.save_edits)
        buttons.addWidget(self.save_edit_button, 1, 0, 1, 2)
        layout.addLayout(buttons)
        layout.addStretch(1)
        scroll.setWidget(page)
        return scroll

    def _info_panel(self) -> None:
        """*+ Lisätieto*: one panel, shown inside the card it adds to."""
        self.info_panel = QFrame()
        self.info_panel.setFrameShape(QFrame.Shape.StyledPanel)
        add = QVBoxLayout(self.info_panel)
        add.setContentsMargins(6, 4, 6, 4)
        add.addWidget(
            _wrapped(
                "<i>Lisätieto (RY_Kaavamaarayksen_Lisatiedonlaji); arvo, jos lisätiedolla on sellainen.</i>"
            )
        )
        self.info_search = _search_combo("hae nimellä, esim. osuus")
        self.info_search.currentIndexChanged.connect(self._info_selected)
        add.addWidget(self.info_search)
        self.info_desc = _wrapped()
        add.addWidget(self.info_desc)
        self.value_label = _wrapped()
        add.addWidget(self.value_label)
        self.value_row = QWidget()
        value = QVBoxLayout(self.value_row)
        value.setContentsMargins(0, 0, 0, 0)
        self.value_search = _search_combo("hae nimellä, esim. asumisen")
        self.value_search.currentIndexChanged.connect(self._value_selected)
        value.addWidget(self.value_search)
        self.value_desc = _wrapped()
        value.addWidget(self.value_desc)
        add.addWidget(self.value_row)
        self.number_row = QWidget()
        number = QHBoxLayout(self.number_row)
        number.setContentsMargins(0, 0, 0, 0)
        self.number_value = QSpinBox()
        self.number_value.setRange(1, 2_147_483_647)
        self.number_value.setGroupSeparatorShown(True)
        number.addWidget(self.number_value, 1)
        self.number_unit = QLabel()
        number.addWidget(self.number_unit)
        add.addWidget(self.number_row)
        self.range_row = QWidget()
        span = QHBoxLayout(self.range_row)
        span.setContentsMargins(0, 0, 0, 0)
        self.range_min, self.range_max = QSpinBox(), QSpinBox()
        for box in (self.range_min, self.range_max):
            box.setRange(-999, 9999)
            box.setValue(1)
        span.addWidget(self.range_min, 1)
        span.addWidget(QLabel("–"))
        span.addWidget(self.range_max, 1)
        self.range_unit = QLabel()
        span.addWidget(self.range_unit)
        add.addWidget(self.range_row)
        # a period; optional for a temporary regulation (ADR-0021): the dates only when ticked
        self.period_given = _CheckRow("Anna aikaväli")
        self.period_given.setToolTip(
            "Aikaväli on valinnainen: Ryhti hyväksyy väliaikaisen määräyksen ilman sitä, ja Arho-kirjastoon "
            "se ei siirry. Koodisto ohjaa antamaan aikavälin, joten ilman sitä avustaja näyttää Ryhdin ja "
            "koodiston ristiriidan (ei estä vientiä)."
        )
        self.period_given.box.toggled.connect(self._period_toggled)
        add.addWidget(self.period_given)
        self.period_row = QWidget()
        period = QFormLayout(self.period_row)
        period.setContentsMargins(0, 0, 0, 0)
        self.period_begin = QDateEdit(QDate.currentDate())
        self.period_end = QDateEdit(QDate.currentDate().addYears(3))
        for box in (self.period_begin, self.period_end):
            box.setCalendarPopup(True)
            box.setDisplayFormat("d.M.yyyy")
        period.addRow("Alkaa", self.period_begin)
        period.addRow("Päättyy", self.period_end)
        add.addWidget(self.period_row)
        row = QHBoxLayout()
        self.add_info_button = QPushButton("Lisää")
        self.add_info_button.clicked.connect(self.add_info)
        row.addWidget(self.add_info_button)
        close = QPushButton("Sulje")
        close.clicked.connect(self.close_info_panel)
        row.addWidget(close)
        add.addLayout(row)
        for widget in (
            self.value_row,
            self.number_row,
            self.range_row,
            self.period_given,
            self.period_row,
            self.value_label,
        ):
            widget.setVisible(False)
        self.info_panel.setParent(self.edit_page)
        self.info_panel.hide()
        self._info_target: int | None = None
        self._info_choices: dict[str, editor.InfoChoice] = {}
        self._infos_key: tuple | None = None
        self._values_key: tuple[str, str] | None = None

    # -- the draft and the view

    def current_draft(self):
        unit = self.selected_unit()
        if unit is None or self.project is None or unit.proposal is None:
            return None
        draft = self.drafts.get(unit.id)
        if draft is None:
            try:
                draft = editor.start(self.project, unit)
            except editor.EditError:
                return None
            self.drafts[unit.id] = draft
        return draft

    def _show_edits(self, unit) -> None:
        if unit is None or self.project is None:
            view = editor.FormView(False, "Muunna ensin määräys ja valitse yksikkö listalta.")
        else:
            view = editor.view(self.kb, self.project, unit, self.current_draft())
        self.form = view
        self.edit_message.setText(_e(view.message))
        self.edit_state_label.setText(f"<b>{_e(view.state)}</b>" if view.state else "")
        self.edit_state_label.setVisible(bool(view.state))
        self.stale_button.setVisible(view.stale)
        for widget in (self.group_box, self.cards_title, self.cards_box, self.reg_box, self.suggest_box):
            widget.setVisible(view.available)
        for widget in (self.diff_label, self.check_label, self.group_msgs, self.recs_label):
            widget.setVisible(view.available)
        for widget in (self.restore_button, self.cancel_edit_button, self.save_edit_button, self.edit_basis):
            widget.setVisible(view.available)
        if not view.available:
            self._clear_cards()
            return
        for box, text in ((self.group_title, view.title), (self.group_code, view.letter_code)):
            box.blockSignals(True)
            box.setText(text)
            box.setCursorPosition(0)
            box.blockSignals(False)
        self.group_type.blockSignals(True)
        self.group_type.setCurrentIndex(max(0, self.group_type.findData(view.group_type)))
        self.group_type.blockSignals(False)
        self.group_source.setText(f"<small>{_e(view.source)}</small>")
        self._fill_cards(view)
        self.recs_label.setText(
            "<b>Suositukset</b> (lähteen mukaiset, lukittu):<br>"
            + "<br>".join(f"”{_e(r)}”" for r in view.recommendations)
            if view.recommendations
            else ""
        )
        self.recs_label.setVisible(bool(view.recommendations))
        self._fill_regs(self.project.meta.plan_level)
        self.check_label.setText(f"<b>{_e(view.summary)}</b>")
        self.group_msgs.setText("<br>".join(_e(m) for m in view.group_messages))
        self.group_msgs.setVisible(bool(view.group_messages))
        self._fill_suggestions(view)
        diff = "<br>".join(_e(line) for line in view.diff) if view.diff else "ei eroa"
        self.diff_label.setText(f"<b>Ero ehdotukseen:</b> {diff}")
        draft = self.current_draft()
        if draft is not None and self.edit_basis.text() != draft.basis:
            self.edit_basis.setText(draft.basis)
        self.save_edit_button.setEnabled(view.dirty)
        self.cancel_edit_button.setEnabled(view.dirty)
        self.restore_button.setEnabled(view.has_version)
        self.save_edit_button.setText("Tallenna muutokset" + (" *" if view.dirty else ""))

    def _clear_cards(self) -> None:
        self.info_panel.hide()
        self.info_panel.setParent(self.edit_page)
        while self.cards_layout.count():
            widget = self.cards_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                # not setParent(None): the sender of the click may be a child (deleted later)
                widget.deleteLater()
        self.card_widgets = []

    def _fill_cards(self, view) -> None:
        self._clear_cards()
        level = self.project.meta.plan_level
        verbal_classes = editor.verbal_class_choices(self.kb)
        verbal_types = editor.verbal_type_choices(self.kb, level)
        for card in view.cards:
            widget = _RegulationCard(self, card, verbal_classes, verbal_types)
            self.cards_layout.addWidget(widget)
            self.card_widgets.append(widget)
        if self._info_target is not None and self._info_target < len(self.card_widgets):
            self.card_widgets[self._info_target].layout().addWidget(self.info_panel)
            self.info_panel.show()
        else:
            self._info_target = None

    def _fill_suggestions(self, view) -> None:
        while self.suggest_layout.count():
            widget = self.suggest_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                # not setParent(None): the sender of the click may be a child (deleted later)
                widget.deleteLater()
        self.suggestion_buttons: dict[str, tuple[QPushButton | None, QPushButton | None]] = {}
        states = {"otettu": "✔ otettu käyttöön", "hylatty": "hylätty", "tehty": "✔ jo ryhmässä"}
        for row in view.suggestions:
            box = QWidget()
            line = QVBoxLayout(box)
            line.setContentsMargins(0, 2, 0, 2)
            state = states.get(row.state, "")
            line.addWidget(_wrapped(f"• {_e(row.text)}" + (f" <i>({_e(state)})</i>" if state else "")))
            take = drop = None
            if row.actionable:
                buttons = QHBoxLayout()
                take = QPushButton("Ota käyttöön")
                take.clicked.connect(lambda _=False, i=row.id: self.take_suggestion(i))
                drop = QPushButton("Hylkää")
                drop.clicked.connect(lambda _=False, i=row.id: self.dismiss_suggestion(i))
                buttons.addWidget(take)
                buttons.addWidget(drop)
                line.addLayout(buttons)
            self.suggestion_buttons[row.id] = (take, drop)
            self.suggest_layout.addWidget(box)
        if not view.suggestions:
            self.suggest_layout.addWidget(_wrapped("<small>Ei ehdotuksia.</small>"))

    # -- changes (each one checked at once)

    def _edit(self, change) -> bool:
        draft = self.current_draft()
        if draft is None:
            return False
        try:
            change(draft)
        except editor.EditError as error:
            self.notify(str(error), warning=True)
            return False
        self._show_edits(self.selected_unit())
        return True

    def _title_edited(self) -> None:
        if self.form.available and self.group_title.text() != self.form.title:
            self._edit(lambda d: editor.set_title(d, self.group_title.text()))

    def _code_edited(self) -> None:
        if self.form.available and self.group_code.text() != self.form.letter_code:
            self._edit(lambda d: editor.set_letter_code(d, self.group_code.text()))

    def _type_changed(self, *_args) -> None:
        if self.form.available and self.group_type.currentData() != self.form.group_type:
            self._edit(lambda d: editor.set_group_type(d, self.group_type.currentData()))

    def remove_regulation_card(self, index: int) -> None:
        self._info_target = None
        self._edit(lambda d: editor.remove_regulation(self.kb, d, index))

    def remove_info_row(self, index: int, info_index: int) -> None:
        self._edit(lambda d: editor.remove_info(d, index, info_index))

    def set_card_value(self, index: int, number, number_max=None) -> None:
        self._edit(lambda d: editor.set_value(self.kb, d, index, number, number_max))

    def add_verbal_class(self, index: int, code) -> None:
        if not code:
            self.notify("Valitse laji listasta.", warning=True)
            return
        self._edit(lambda d: editor.add_verbal_class(self.kb, d, index, code))

    def remove_verbal_class(self, index: int, number: int) -> None:
        self._edit(lambda d: editor.remove_verbal_class(d, index, number))

    def set_verbal_type(self, index: int, code) -> None:
        if code and code != self.form.cards[index].code:
            self._edit(
                lambda d: editor.set_verbal_type(self.kb, self.project.meta.plan_level, d, index, code)
            )

    def open_info_panel(self, index: int) -> None:
        """*+ Lisätieto* on a card: the panel opens inside it."""
        self._info_target = index
        draft = self.current_draft()
        if draft is None:
            return
        self._fill_infos(self.project.meta.plan_level, draft.proposal.regulations[index], index)
        self._show_edits(self.selected_unit())

    def close_info_panel(self) -> None:
        self._info_target = None
        self._show_edits(self.selected_unit())

    def _fill_regs(self, plan_level: str) -> None:
        """The codes to add, grouped by header-level codes as in Arho's search tree; the same
        search as on the K5 card (H1), also quantities and restrictions."""
        if self._regs_level == plan_level:
            return
        self._reg_choices = {c.value: c for c in editor.regulation_choices(self.kb, plan_level)}
        self.reg_search.set_source(self.kb, plan_level, self._reg_choices.values(), grouped=True)
        self._regs_level = plan_level
        self._reg_selected(None)

    def _reg_selected(self, value: str | None) -> None:
        choice = self._reg_choices.get(value) if value else None
        text = choice.description if choice else ""
        self.reg_desc.setText(
            f"<small>{'<b>' + _e(choice.label) + '</b><br>' if choice else ''}{_e(_short(text))}</small>"
        )
        self.reg_desc.setToolTip(text)

    def add_regulation(self) -> None:
        code = self.reg_search.value()
        if not code:
            self.notify("Valitse kaavamääräyslaji listasta.", warning=True)
            return
        if self._edit(lambda d: editor.add_regulation(self.kb, self.project.meta.plan_level, d, code)):
            self.reg_search.reset()

    def _fill_infos(self, plan_level: str, regulation, index: int) -> None:
        key = (plan_level, regulation.type.uri, index)
        if self._infos_key == key:
            return
        self.info_search.blockSignals(True)
        self.info_search.clear()
        choices = editor.card_info_choices(self.kb, plan_level, regulation)
        self._info_choices = {c.value: c for c in choices}
        for choice in choices:
            self.info_search.addItem(choice.label, choice.value)
            self.info_search.setItemData(
                self.info_search.count() - 1, choice.description, Qt.ItemDataRole.ToolTipRole
            )
        self.info_search.setCurrentIndex(-1)
        self.info_search.setEditText("")
        self.info_search.blockSignals(False)
        self._infos_key = key
        self._info_selected()

    def selected_info(self) -> editor.InfoChoice | None:
        index = _typed_index(self.info_search)
        return self._info_choices.get(self.info_search.itemData(index)) if index >= 0 else None

    def _info_selected(self, *_args) -> None:
        choice = self.selected_info() if self.info_search.currentIndex() >= 0 else None
        self.info_desc.setText(f"<small>{_e(_short(choice.description))}</small>" if choice else "")
        self.info_desc.setToolTip(choice.description if choice else "")
        self.info_search.lineEdit().setCursorPosition(0)  # the name, not the end of a long label
        kind = choice.value_input if choice else None
        optional = bool(choice and choice.value_optional)
        self.value_label.setVisible(bool(kind))
        self.value_row.setVisible(kind == "koodi")
        self.number_row.setVisible(kind == "luku")
        self.range_row.setVisible(kind == "arvovali")
        self.period_row.setVisible(kind == "aikavali")
        self.period_given.setVisible(kind == "aikavali" and optional)
        self.period_given.box.setChecked(False)  # an optional period is given only when ticked
        self._period_toggled()
        if not kind:
            return
        hint = f" – {choice.value_hint}" if choice.value_hint else ""
        if kind == "koodi":
            self.value_label.setText(f"<i>Arvo ({_e(choice.value_kind)}) kansallisesta koodistosta:</i>")
        else:
            what = editor.INPUT_TEXT[kind] + (" (valinnainen)" if optional else "")
            self.value_label.setText(f"<i>Arvo: {_e(what)}{_e(hint)}</i>")
            self.number_unit.setText(choice.unit or "")
            self.range_unit.setText(choice.unit or "")
            return
        key = (self.project.meta.plan_level if self.project else "", choice.value)
        if self._values_key != key:
            self.value_search.blockSignals(True)
            self.value_search.clear()
            for value in editor.value_choices(self.kb, key[0], choice.value):
                self.value_search.addItem(value.label, value.value)
                self.value_search.setItemData(
                    self.value_search.count() - 1, value.description, Qt.ItemDataRole.ToolTipRole
                )
            self.value_search.setCurrentIndex(-1)
            self.value_search.setEditText("")
            self.value_search.blockSignals(False)
            self._values_key = key
        self._value_selected()

    def _period_toggled(self, *_args) -> None:
        """The dates are entered always when the period is required, when optional only when ticked."""
        choice = self.selected_info() if self.info_search.currentIndex() >= 0 else None
        required = not (choice and choice.value_optional)
        self.period_row.setEnabled(required or self.period_given.box.isChecked())

    def _value_selected(self, *_args) -> None:
        index = self.value_search.currentIndex()
        text = self.value_search.itemData(index, Qt.ItemDataRole.ToolTipRole) if index >= 0 else ""
        self.value_desc.setText(f"<small>{_e(_short(text or ''))}</small>")
        self.value_desc.setToolTip(text or "")
        self.value_search.lineEdit().setCursorPosition(0)

    def add_info(self) -> None:
        choice, target = self.selected_info(), self._info_target
        if target is None:
            return
        if choice is None:
            self.notify("Valitse lisätiedon laji listasta.", warning=True)
            return
        values: dict = {}
        if choice.value_input == "koodi":
            index = _typed_index(self.value_search)
            values["value"] = self.value_search.itemData(index) if index >= 0 else None
        elif choice.value_input == "luku":
            values["number"] = self.number_value.value()
        elif choice.value_input == "arvovali":
            values.update(number=self.range_min.value(), number_max=self.range_max.value())
        elif choice.value_input == "aikavali" and (
            not choice.value_optional or self.period_given.box.isChecked()
        ):
            values.update(
                begin=self.period_begin.date().toString("yyyy-MM-dd"),
                end=self.period_end.date().toString("yyyy-MM-dd"),
            )
        level = self.project.meta.plan_level
        if self._edit(lambda d: editor.add_info(self.kb, level, d, target, choice.value, **values)):
            self.info_search.setCurrentIndex(-1)
            self.info_search.setEditText("")
            self._info_selected()

    def take_suggestion(self, suggestion_id: str) -> None:
        unit = self.selected_unit()
        self._edit(lambda d: editor.take_suggestion(self.kb, unit, d, suggestion_id))

    def dismiss_suggestion(self, suggestion_id: str) -> None:
        unit = self.selected_unit()
        self._edit(lambda d: editor.dismiss_suggestion(unit, d, suggestion_id))

    # -- saving

    def save_edits(self) -> None:
        unit, draft = self.selected_unit(), self.current_draft()
        if unit is None or draft is None:
            return
        draft.basis = self.edit_basis.text().strip()
        before = unit.proposal.letter_code if unit.proposal is not None else None
        try:
            editor.save(self.kb, self.project, unit, draft)
        except editor.EditError as error:
            self.notify(str(error), warning=True)
            return
        self.drafts.pop(unit.id, None)
        self.edit_basis.clear()
        self._plan_changed()
        self._after_version(unit, "Käyttäjän versio tallennettu: tulos näkyy ehdotuksessa ja Ryhti-JSONissa.")
        # In a plan the letter code has one place, letter_codes of all groups of the title (H3).
        if plan.record_edited_letter_code(self.project, self.plan_page.settings, unit, before):
            self._letter_code_saved(unit.heading, unit.proposal.letter_code or "")

    def cancel_edits(self) -> None:
        unit = self.selected_unit()
        if unit is not None:
            self.drafts.pop(unit.id, None)
            self._info_target = None
            self.edit_basis.clear()
            self._show_edits(unit)

    def confirm_restore(self) -> bool:
        answer = QMessageBox.question(
            self,
            "Palauta avustajan ehdotus",
            "Käyttäjän versio poistetaan, ja avustajan ehdotus on taas ryhmän tulos. Jatketaanko?",
        )
        return answer == QMessageBox.StandardButton.Yes

    def restore_proposal(self) -> None:
        unit = self.selected_unit()
        if unit is None or not self.confirm_restore():
            return
        editor.restore(self.project, unit)
        self.drafts.pop(unit.id, None)
        self._plan_changed()
        self._after_version(unit, "Avustajan ehdotus palautettu.")

    def use_stale_version(self) -> None:
        unit = self.selected_unit()
        if unit is None:
            return
        try:
            self.drafts[unit.id] = editor.start_from_stale(self.kb, self.project, unit)
        except editor.EditError as error:
            self.notify(str(error), warning=True)
            return
        self._show_edits(unit)

    def _after_version(self, unit, note: str) -> None:
        self._info_target = None
        self._fill_units()
        self._unit_selected()
        self._update_counts()
        self.status.setText(note)

    def ask_model(self) -> None:
        """*Pyydä kielimallin ehdotus* for the selected group (the model of the Syöte tab)."""
        unit = self.selected_unit()
        provider = self.llm.currentData()
        if unit is None or self.project is None:
            return
        if provider == "ei":
            self.notify("Valitse kielimalli Syöte-välilehdellä (Claude tai Mistral).", warning=True)
            return
        if editor.dirty(self.project, unit, self.drafts.get(unit.id)):
            self.notify(
                "Tallenna tai peru muutokset ensin: kielimalli saa tallennetun version.", warning=True
            )
            return
        self.run_model(self.project, provider, only=[unit.id])

    def set_project(self, project: ConversionProject) -> None:
        self.project = project
        self._fill_units()
        self._update_counts()
        stem, self._stem_suggestion = workflow.stem_after_conversion(
            self.export_stem.text(), self._stem_suggestion, project
        )
        self.export_stem.setText(stem)
        self._show_json()
        self.tabs.setCurrentIndex(1)

    def _fill_units(self) -> None:
        current = (
            self.units.currentItem().data(Qt.ItemDataRole.UserRole) if self.units.currentItem() else None
        )
        self.units.clear()
        if self.project is None:
            return
        wanted = self.filter.currentData()
        select = None
        for unit in self.project.units:
            status = workflow.unit_status(unit)
            if wanted == "kysymys" and status != "kysymys":
                continue
            if wanted == "ongelma" and status not in ("virhe", "varoitus"):
                continue
            if wanted == "valmis" and status != "valmis":
                continue
            item = QListWidgetItem(workflow.unit_label(unit))
            item.setData(Qt.ItemDataRole.UserRole, unit.id)
            item.setToolTip(workflow.STATUS_TEXT[status])
            self.units.addItem(item)
            if select is None or unit.id == current:
                select = item
        if select is not None:
            self.units.setCurrentItem(select)
        else:
            self.detail.clear()
            self._show_letter_code(None)
            self._show_questions(None)
            self._show_edits(None)
            self._show_json()

    def selected_unit(self):
        item = self.units.currentItem()
        if item is None or self.project is None:
            return None
        return self.project.unit(item.data(Qt.ItemDataRole.UserRole))

    def _unit_selected(self, *_args) -> None:
        unit = self.selected_unit()
        if unit is None:
            return
        self.detail.setHtml(workflow.detail_html(self.kb, unit, self.glossary))
        self._show_letter_code(unit)
        self._show_questions(unit)
        self._show_edits(unit)
        self._show_json()

    def _question_view(self, unit, q) -> workflow.QuestionView:
        return workflow.question_view(
            self.kb,
            self.project,
            unit,
            q,
            decisions=self.decisions,
            options=self.policy_opts,
            g=self.glossary,
        )

    def _show_questions(self, unit) -> None:
        self.question.blockSignals(True)
        self.question.clear()
        questions = [] if unit is None or unit.proposal is None else unit.proposal.questions
        ordered = [q for q in questions if q.is_open] + [q for q in questions if not q.is_open]
        for q in ordered:
            view = self._question_view(unit, q)
            self.question.addItem(f"{view.title} – {view.status}", q.id)
            self.question.setItemData(self.question.count() - 1, view.tooltip, Qt.ItemDataRole.ToolTipRole)
        self.question.blockSignals(False)
        if not ordered:
            self.view = None
            self.question_text.setText("Ei tulkintakysymyksiä." if unit is not None else "")
            self.resolution.setText("")
            self.policy_switch_row.setVisible(False)
            self.remove_answer.setEnabled(False)
            self._set_options(None, None)
            return
        self.question.setCurrentIndex(0)
        self._question_selected()

    def current_question(self):
        unit = self.selected_unit()
        qid = self.question.currentData()
        if unit is None or qid is None:
            return unit, None
        return unit, next((q for q in unit.proposal.questions if q.id == qid), None)

    def _question_selected(self, *_args) -> None:
        """The card: the question, who resolved it and how the answer can be changed (P1-06)."""
        unit, q = self.current_question()
        if q is None:
            self.view = None
            self._set_options(None, None)
            return
        view = self._question_view(unit, q)
        self.view = view
        self.question.setToolTip(view.tooltip)
        self.question_text.setText(
            f"<b>{_e(view.title)}</b>" + (f"<br>{_e(view.basis)}" if view.basis else "")
        )
        text = f"<b>{_e(workflow.RESOLVER_TEXT[view.resolver])}</b> – {_e(view.explanation)}"
        if view.how_to_change:
            text += f"<br><i>Muuttaminen:</i> {_e(view.how_to_change)}"
        if view.pending:
            text += f"<br>⏳ {_e(view.pending)}"
        self.resolution.setText(text)
        self.policy_switch_row.setVisible(view.policy_switchable)
        if view.policy_switchable:
            self.policy_switch.clear()
            for value, label in view.policy_choices:
                self.policy_switch.addItem(_capital(label), value)
            self.policy_switch.setCurrentIndex(max(0, self.policy_switch.findData(view.policy_value)))
        self.remove_answer.setEnabled(view.own_decision)
        if view.code_choice:
            self._fill_codes(self.project.meta.plan_level, unit.heading_raw or unit.heading)
            self.code_search.select(view.chosen_code)
        self._set_options(unit, q, editable=view.editable)

    def _fill_codes(self, plan_level: str, heading: str | None) -> None:
        """The K5 search: the plan level's codes, suggestions for the group heading (H1)."""
        if self._codes_key == (plan_level, heading):
            return
        self._code_choices = {c.value: c for c in workflow.code_choices(self.kb, plan_level)}
        self.code_search.set_source(self.kb, plan_level, self._code_choices.values(), heading=heading)
        self._codes_key = (plan_level, heading)

    def _code_selected(self, value: str | None) -> None:
        choice = self._code_choices.get(value) if value else None
        if choice is None:
            self.code_info.setText("")
            return
        self.code_info.setText(
            f"<small><b>{_e(choice.label)}</b><br>{_e(choice.description)}"
            + (" Aluevarauksena ryhmä saa lisätiedon pääkäyttötarkoitus." if choice.reservation else "")
            + "</small>"
        )

    def _set_options(self, unit, q, editable: bool = True) -> None:
        """The radio buttons of the card (core: workflow.card_choices); the last one of K5,
        *Valitsen kaavamääräyslajin itse*, shows the code search."""
        while self.options_box.count():
            widget = self.options_box.takeAt(0).widget()
            if widget is not None:  # hidden and detached at once, not only when the event loop runs
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if self.option_group is not None:
            self.option_group.deleteLater()
        self.option_group = QButtonGroup(self)
        enabled = bool(q is not None and q.options and editable)
        for widget in (self.save_answer, self.scope, self.basis):
            widget.setEnabled(enabled)
        self.code_row.setVisible(False)
        if q is None or self.view is None:
            return
        for choice in workflow.card_choices(unit, q, self.view, self.decisions):
            row = _OptionRow(choice.label)
            row.button.setProperty("option_id", choice.id)
            row.button.setChecked(choice.checked)
            row.setEnabled(editable)
            self.option_group.addButton(row.button)
            self.options_box.addWidget(row)
            if choice.id == workflow.OWN_CODE:
                row.button.toggled.connect(self.code_row.setVisible)
                self.code_row.setVisible(choice.checked)

    def chosen_option(self) -> str | None:
        button = self.option_group.checkedButton() if self.option_group is not None else None
        return button.property("option_id") if button is not None else None

    def chosen_code(self) -> str | None:
        return self.code_search.value()

    def run_settings(self) -> workflow.RunSettings:
        return workflow.RunSettings(provider=self.llm.currentData() or "ei", plan=self.is_plan())

    def save_decision(self) -> None:
        """*Tallenna ratkaisu*: the chosen option or own code to the decision log; then the
        conversion is run again at once, except with a paid language model (H2)."""
        unit, q = self.current_question()
        try:
            decision = workflow.choice_decision(
                unit,
                q,
                self.chosen_option(),
                code=self.chosen_code(),
                scope=self.scope.currentData(),
                basis=self.basis.text().strip(),
            )
        except workflow.InputError as error:
            self.notify(str(error), warning=True)
            return
        self.decisions = workflow.add_decision(self.decisions, decision)
        self._plan_changed()
        self.basis.clear()
        self._show_json()
        if workflow.rerun_after_decision(self.run_settings()):
            self._saved = (unit, q, decision)
            self.rerun_current()
            if self._saved is not None and not self.tasks:  # the re-run could not start
                self._saved = None
                self._update_counts("Aja uudelleen, jotta ratkaisu vaikuttaa rakenteeseen.")
                self._question_selected()
            return
        self._update_counts()
        self.status.setText(workflow.saved_status(self.kb, unit, q, decision, rerun=False))
        self.highlight_rerun(True)
        self._question_selected()
        self.select_next_question(decision)

    def after_rerun(self, task) -> None:
        """After the re-run started by *Tallenna ratkaisu*: the plain status and the next open
        question in the Ehdotus tab."""
        saved, self._saved = self._saved, None
        if saved is None or task.error is not None or self.project is None:
            return
        unit, q, decision = saved
        self.status.setText(
            workflow.saved_status(self.kb, unit, q, decision, rerun=True, project=self.project)
        )
        self.tabs.setCurrentIndex(1)
        self.select_next_question(decision)

    def select_next_question(self, decision) -> None:
        target = workflow.next_open_question(self.project, self.decisions, decision)
        if target is None:
            return
        unit_id, question_id = target
        row = next(
            (
                n
                for n in range(self.units.count())
                if self.units.item(n).data(Qt.ItemDataRole.UserRole) == unit_id
            ),
            None,
        )
        if row is None:  # hidden by the list filter
            return
        if self.units.currentRow() != row:
            self.units.setCurrentRow(row)
        index = self.question.findData(question_id)
        if index >= 0:
            self.question.setCurrentIndex(index)

    def highlight_rerun(self, on: bool) -> None:
        """*Aja uudelleen ratkaisuin* stands out while saved answers wait for it (paid model)."""
        self.rerun.setProperty("korostettu", on)
        self.rerun.setStyleSheet(
            "QPushButton { font-weight: bold; border: 2px solid #d08000; }" if on else ""
        )

    def remove_own_decision(self) -> None:
        unit, q = self.current_question()
        if q is None:
            return
        self.decisions = workflow.remove_decision(self.decisions, unit, q.kind)
        self._plan_changed()
        self._update_counts("Aja uudelleen, jotta kysymys palaa avoimeksi.")
        self._question_selected()
        self._show_json()

    def switch_policy(self) -> None:
        """Change the policy of the shown question for this conversion and re-run (ADR-0008)."""
        view = self.view
        if view is None or not view.policy_switchable:
            return
        value = self.policy_switch.currentData()
        try:
            workflow.set_policy(self.policy_opts, self._overrides(), view.policy_id, value)
        except workflow.InputError as error:
            self.notify(str(error), warning=True)
            return
        box = self.policy_boxes[view.policy_id]
        box.setCurrentIndex(max(0, box.findData(value)))
        self.rerun_current()

    def _show_json(self, *_args) -> None:
        if self.project is None:
            self.json_notes.setText("Muunna ensin määräys.")
            self.json_view.clear()
            return
        unit = self.selected_unit() if self.json_scope.currentData() == "yksikko" else None
        if self.json_scope.currentData() == "yksikko" and unit is None:
            self.json_notes.setText("Valitse yksikkö listalta.")
            self.json_view.clear()
            return
        view = workflow.ryhti_view(self.project, unit.id if unit else None, decisions=self.decisions)
        icon = "⚠ " if view.open_questions or not view.included else "✔ "
        self.json_notes.setText(icon + "<br>".join(_e(note) for note in view.notes))
        self.json_view.setPlainText(view.text or "(Tätä yksikköä ei viedä Ryhti-JSONiin; syy yllä.)")

    def copy_json(self) -> None:
        if self.json_view.toPlainText():
            QApplication.clipboard().setText(self.json_view.toPlainText())
            self.status.setText("Ryhti-JSON kopioitu leikepöydälle.")

    # ==================================================================================
    # 3 Vienti

    def _export_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        row = QHBoxLayout()
        self.export_dir = QLineEdit()
        row.addWidget(self.export_dir, 1)
        choose = QPushButton("Valitse…")
        choose.clicked.connect(self.choose_export_dir)
        row.addWidget(choose)
        form.addRow("Kansio", row)
        self.export_stem = QLineEdit()
        self.export_stem.setToolTip(
            "Ehdotus tulee ehdotuksen ensimmäisen kaavamääräysryhmän otsikosta (tai kirjaintunnuksesta) ja "
            "päivittyy jokaisen muunnoksen jälkeen, ellet ole muuttanut nimeä itse."
        )
        form.addRow("Tiedostonimen alku", self.export_stem)
        layout.addLayout(form)
        self.export_checks: dict[str, QCheckBox] = {}
        for key, text, checked in [
            (
                "projekti",
                "Muunnosprojekti (*.kma.json): ratkaisut, perustelut ja kielimallin vastaukset",
                True,
            ),
            ("markdown", "Muunnosraportti (Markdown)", True),
            ("html", "Muunnosraportti (HTML)", False),
            ("ryhti", "Ryhti-JSON (kaavamääräysryhmät ja yleismääräysryhmät)", True),
            ("arho", "Arhon kaavamääräysryhmäkirjasto (YAML, valinnainen; Arhoa ei tarvita)", False),
            (
                "hyvaksyttavat",
                "Ehdotus hyväksytyiksi muunnoksiksi (YAML): muokatut ryhmät linjauksista vastaavan "
                "hyväksyttäviksi, jotta samat otsikot muuntuvat jatkossa suoraan oikein",
                False,
            ),
        ]:
            row = _CheckRow(text, checked)
            row.box.setProperty("default", checked)
            self.export_checks[key] = row.box
            layout.addWidget(row)
        row = _CheckRow("Vie Arho-kirjastoon myös ryhmät, joissa on sääntövirheitä")
        self.include_incomplete = row.box
        layout.addWidget(row)
        row = _CheckRow("Korvaa samannimiset tiedostot (kysytään ensin)")
        self.overwrite = row.box
        layout.addWidget(row)
        layout.addWidget(
            _wrapped(
                "<small>Jos kansiossa on jo samannimisiä tiedostoja, niitä ei korvata: nimeen lisätään "
                "juokseva numero (esim. _2), ellei korvaamista ole valittu.</small>"
            )
        )
        export = QPushButton("Vie")
        export.clicked.connect(self.export)
        layout.addWidget(export)
        syke = QGroupBox("Syken validointirajapinta (testiympäristö, valinnainen)")
        sform = QFormLayout(syke)
        self.syke_limit = QSpinBox()
        self.syke_limit.setRange(1, 50)
        self.syke_limit.setValue(5)
        sform.addRow("Validoitavia ryhmiä enintään", self.syke_limit)
        validate = QPushButton("Validoi Syken testiympäristössä")
        validate.clicked.connect(self.validate_syke)
        sform.addRow(validate)
        layout.addWidget(syke)
        self.export_result = QTextBrowser()
        self.export_result.setOpenExternalLinks(True)
        layout.addWidget(self.export_result, 1)
        return page

    def choose_export_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Vientikansio", self.export_dir.text())
        if path:
            self.export_dir.setText(path)

    def confirm_overwrite(self, paths: list[Path]) -> bool:
        names = "\n".join(f"• {p.name}" for p in paths)
        answer = QMessageBox.question(
            self,
            "Korvataanko tiedostot?",
            f"Kansiossa on jo nämä tiedostot:\n{names}\n\nKorvataanko ne? Ei peruu viennin.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _plan_elsewhere(self) -> bool:
        """A plan is exported and validated as a whole on the tab *Kaava aineistosta*."""
        if not self.is_plan():
            return False
        self.notify(
            "Tämä on kaava aineistosta: vie ja validoi se välilehden Kaava aineistosta kohdassa 6 Vienti."
        )
        self.tabs.setCurrentWidget(self.plan_page)
        self.plan_page.steps.setCurrentIndex(4)
        return True

    def export(self) -> None:
        if self.project is None:
            self.notify("Muunna ensin määräys.", warning=True)
            return
        if self._plan_elsewhere():
            return
        directory = self.export_dir.text().strip()
        if not directory:
            self.choose_export_dir()
            directory = self.export_dir.text().strip()
            if not directory:
                return
        formats = [key for key, box in self.export_checks.items() if box.isChecked()]
        if not formats:
            self.notify("Valitse vähintään yksi vietävä tiedosto.", warning=True)
            return
        stem = workflow.file_stem(self.export_stem.text() or workflow.suggested_stem(self.project))
        overwrite = False
        if self.overwrite.isChecked():
            existing = workflow.existing_exports(Path(directory), stem, formats)
            if existing:
                if not self.confirm_overwrite(existing):
                    self.status.setText("Vienti peruttu: tiedostoja ei korvattu.")
                    return
                overwrite = True
        try:
            result = workflow.export(
                self.kb,
                self.project,
                Path(directory),
                stem,
                formats,
                include_incomplete=self.include_incomplete.isChecked(),
                overwrite=overwrite,
            )
        except (workflow.InputError, OSError) as error:
            self.notify(f"Vienti epäonnistui: {error}", warning=True)
            return
        self.last_export = result
        self._save_settings()
        problems = workflow.schema_problems(self.kb, self.project)
        lines = ["<b>Viety:</b><ul>"]
        lines += [
            f'<li>{_e(EXPORT_LABELS.get(label, label))}: <a href="{p.as_uri()}">{_e(p)}</a></li>'
            for label, p in result.paths.items()
        ]
        lines.append("</ul>")
        if result.renamed:
            lines.append(
                f"<p>Kansiossa oli jo tiedostoja nimellä <b>{_e(result.requested_stem)}</b>, joten niitä ei "
                f"korvattu: nimeen lisättiin numero (<b>{_e(result.stem)}</b>). Jos haluat korvata tiedostot, "
                "valitse Korvaa samannimiset tiedostot.</p>"
            )
        if result.replaced:
            lines.append(f"<p>Korvattiin {len(result.replaced)} aiempaa tiedostoa.</p>")
        for note in result.notes:  # e.g. a period that the Arho library cannot carry (ADR-0021)
            lines.append(f"<p><b>Huomautus:</b> {_e(note)}</p>")
        if not problems:
            lines.append("<p>Ryhti-skeema: ei virheitä.</p>")
        elif "skeema" in problems:
            lines.append(
                "<p>Ryhti-skeema: paikallista skeematarkistusta ei tehty, koska QGISista puuttuu "
                "jsonschema-paketti. Tämä ei ole virhe. Ryhdin oman tarkistuksen saat painikkeella "
                f"<i>Validoi Syken testiympäristössä</i>.<br><small>{_e(problems['skeema'][0])}</small></p>"
            )
        else:
            lines.append(
                "<p>Ryhti-skeema: " + _e("; ".join(f"{k}: {v[0]}" for k, v in problems.items())) + "</p>"
            )
        self.export_result.setHtml("".join(lines))
        self.status.setText(f"Viety {len(result.paths)} tiedostoa nimellä {result.stem}.")

    def validate_syke(self) -> None:
        if self.project is None:
            self.notify("Muunna ensin määräys.", warning=True)
            return
        if self._plan_elsewhere():
            return
        from kaavamaaraysavustaja.plugin import auth
        from kaavamaaraysavustaja.validation.syke_public_api import api_key

        try:
            key = auth.load_api_key("syke") or api_key()
        except auth.AuthError as error:
            self.notify(str(error), warning=True)
            return
        if not key:
            self.notify("Syken API-avain puuttuu: tallenna se kohdassa Avaimet…", warning=True)
            return
        kb, project, limit = self.kb, self.project, self.syke_limit.value()

        def work(task: FunctionTask):
            return workflow.syke_validate(kb, project, key, limit=limit, should_stop=task.stopped)

        self.start_task("Kaavamääräysavustaja: Syke-validointi", work, self._syke_done)

    def _syke_done(self, task: FunctionTask) -> None:
        if task.error is not None:
            self.notify(f"Syke-validointi epäonnistui: {task.error}", warning=True)
            return
        self.export_result.setHtml(workflow.syke_html(task.result))
        self.status.setText("Syke-validointi valmis.")

    # ==================================================================================
    # Helpers

    def open_keys(self) -> None:
        from kaavamaaraysavustaja.plugin.dialogs import KeysDialog

        KeysDialog(self).exec()

    def notify(self, text: str, warning: bool = False, details: str = "") -> None:
        if self.iface is not None:
            level = Qgis.MessageLevel.Warning if warning else Qgis.MessageLevel.Info
            self.iface.messageBar().pushMessage("Kaavamääräysavustaja", text, level=level, duration=8)
            if details:
                QgsApplication.messageLog().logMessage(
                    details, "Kaavamääräysavustaja", Qgis.MessageLevel.Warning
                )
        else:
            self.status.setText(text)
        self.last_notice = text

    def _restore_settings(self) -> None:
        s = self.settings
        self.mode.setCurrentIndex(max(0, self.mode.findData(s.value(SETTINGS + "tila", "laadinta"))))
        self.level.setCurrentIndex(max(0, self.level.findData(s.value(SETTINGS + "kaavataso", "yleiskaava"))))
        # The language model is not remembered: the dock always opens with Ei kielimallia, also
        # after QGIS or the plugin is reinstalled (T-28 feedback, 13.12.2026). Older versions
        # saved the choice; it is removed.
        s.remove(SETTINGS + "kielimalli")
        self.llm.setCurrentIndex(max(0, self.llm.findData(DEFAULT_LLM)))
        self.budget.setValue(float(s.value(SETTINGS + "budjetti", 2.0)))
        self.show_content.setChecked(s.value(SETTINGS + "nayta_sisalto", "false") in (True, "true"))
        self.export_dir.setText(s.value(SETTINGS + "vientikansio", ""))

    def _save_settings(self) -> None:
        s = self.settings
        s.setValue(SETTINGS + "tila", self.mode.currentData())
        s.setValue(SETTINGS + "kaavataso", self.level.currentData())
        s.setValue(SETTINGS + "budjetti", self.budget.value())
        s.setValue(SETTINGS + "nayta_sisalto", "true" if self.show_content.isChecked() else "false")
        s.setValue(SETTINGS + "vientikansio", self.export_dir.text())

    def shutdown(self) -> None:
        """Plugin unload: running tasks are cancelled (a call in progress finishes); the QGIS
        project's signals and the close filter are removed, and unsaved changes of the plan go
        to the recovery file at once (T-28 H6)."""
        self._map_timer.stop()
        self.cancel_tasks()
        if self.kb is not None:
            self.plan_page.write_recovery_now()
            self.templates_page.write_recovery_now()
            self.plan_page.disconnect_qgis()

    def ask_save_on_close(self) -> bool:
        """Closing QGIS: the plan and the template library each ask *Tallenna… / Älä tallenna /
        Peruuta* when they have unsaved changes (T-28 H6). Returns whether to close."""
        if self.kb is None:
            return True
        return self.plan_page.ask_save_changes() and self.templates_page.ask_save_changes()

    def offer_recoveries(self) -> None:
        """When the dock opens: unfinished work of an earlier session (the plan, the templates)."""
        if self.kb is not None:
            self.plan_page.offer_recovery()
            self.templates_page.offer_recovery()
