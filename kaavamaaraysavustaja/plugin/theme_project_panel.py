"""The panel *Kaavamääräysavustaja: teemaprojekti* (ADR-0029 part R2, plan chapter 5.2).

The planner makes the theme project of one or more source themes, checks it and hands it over to
the assembler. Steps: 1 Teemat (the theme table without merging), 2 Määräykset, 3 Muunnos (the
results and the questions and editing in the same panel, ``plugin/review_panel.py``), 4 Tarkistus
(the plan information the checks need, K-8; the rules, Syke without files, the geometry and the
optional theme extract) and 5 Luovutus (readiness, K-9, and *Luovuta kokoajalle…*).

The panel has its own session (``plugin/session.py``) and project: the unsaved changes, the
recovery files (``…/palautus/teemaprojekti``) and *Tallenna*. The views are those of the dock's
*Kaava aineistosta* (``plugin/plan_page.py``) in the theme role; the readiness and the handover
are in ``core/panels.py``.
"""

from __future__ import annotations

import copy
from pathlib import Path

from qgis.core import QgsSettings
from qgis.gui import QgsCollapsibleGroupBox
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QBrush, QColor
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QDockWidget,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja import __version__
from kaavamaaraysavustaja.core import geometry, panels, plan, recovery
from kaavamaaraysavustaja.core.model import ConversionProject
from kaavamaaraysavustaja.linking import layers as qlayers
from kaavamaaraysavustaja.plugin.plan_page import SEVERITY_COLORS, PlanPage, _combo, _e, _scroll, _wrapped
from kaavamaaraysavustaja.plugin.review_panel import ReviewPanel
from kaavamaaraysavustaja.plugin.session import PanelSession, SessionHost
from kaavamaaraysavustaja.plugin.widgets import DimBrowser, help_label

TITLE = "Kaavamääräysavustaja: teemaprojekti"
OBJECT_NAME = "KaavamaaraysavustajaTeemaprojekti"
SETTINGS = "kaavamaaraysavustaja/teemaprojekti/"
INTRO = (
    "Tee teemaprojekti omista teemoistasi: kokoa teemat ja tasot, kokoa ja muunna kaavamääräykset, "
    "ratkaise kysymykset, tarkista ja luovuta projekti kokoajalle (pääkäyttäjälle). Kokoaja yhdistää teemaprojektit "
    "kaavaksi ja vie sen."
)
CHECK_INFO_SHORT = (
    "Säännöt ja Syken tarkistus tarvitsevat nämä. Muut kaavan tiedot antaa kokoaja (pääkäyttäjä)."
)
CHECK_INFO_HELP = (
    "Kaavalaji vaikuttaa siihen, mitkä koodit ovat sallittuja (määrityshierarkiat), joten säännöt "
    "tarvitsevat sen. Kunta ja elinkaaren tila tarvitaan Syken tarkistukseen. Muut kaavan tiedot antaa "
    "kokoaja, myös kaavan nimen: teemaprojektin nimi tulee rajaustason nimikentästä tai, jos sitä ei ole, "
    "teemojen nimistä."
)
HANDOVER_HELP = (
    "Lista on neuvoa-antava: voit luovuttaa projektin, vaikka siinä on ⚠ tai ✖ (esim. kun kokoaja "
    "ratkaisee asian). Napsauta kohtaa, niin pääset vaiheeseen, jossa sen voi korjata."
)
SAVE_AND_HAND_OVER_HELP = (
    "Tallentaa saman tiedoston kuin Tallenna ja merkitsee sen valmiiksi kokoajalle (pääkäyttäjälle). Voit avata luovutetun "
    "projektin myöhemmin (Avaa…), jatkaa sitä ja luovuttaa uudelleen."
)
NO_FEEDBACK = (
    "<dim>Kokoajalta (pääkäyttäjältä) ei ole palautetta eikä havaintoja tälle projektille. Ne tulevat projektin viereen "
    "(&lt;teemaprojekti&gt;.kokoajalta.json), kun kokoaja lähettää ne.</dim>"
)
STATUS_DELAY_MS = 300  # a change refreshes the readiness after this pause
CONVERSION_RESULTS, CONVERSION_REVIEW = 0, 1  # the tabs of 3 Muunnos
CHECK_RULES, CHECK_GEOMETRY, CHECK_EXTRACT = 0, 1, 2  # the tabs of 4 Tarkistus


class _ThemeHost(SessionHost):
    """What the panel provides to its session."""

    def __init__(self, panel: ThemeProjectPanel):
        self.panel = panel

    @property
    def page(self) -> ThemeProjectPage | None:
        return getattr(self.panel, "page", None)

    def show_review(self) -> None:
        if self.page is not None:
            self.page.show_review_tab()

    def show_page(self, page) -> None:
        """The views of the plan are the panel itself: 3 Muunnos shows its results."""
        if self.page is not None:
            self.page.conversion_tabs.setCurrentIndex(CONVERSION_RESULTS)

    def rerun(self) -> None:
        if self.page is not None:
            self.page.convert()

    def plan_settings(self):
        return self.page.settings if self.page is not None else None

    def changed(self) -> None:
        if self.page is not None:
            self.page.changed()

    def busy(self, on: bool) -> None:
        if self.page is not None:
            self.page.set_busy(on)

    def export_folder(self) -> str:
        return str(QgsSettings().value(SETTINGS + "vientikansio", "") or "")

    def remember_export_folder(self, folder: str) -> None:
        QgsSettings().setValue(SETTINGS + "vientikansio", folder)

    def ask_save_on_close(self) -> bool:
        return self.page.ask_save_changes() if self.page is not None else True


class ThemeProjectPage(PlanPage):
    """The steps of the theme project: the dock's plan view in the theme role."""

    theme_role = True
    intro_text = INTRO
    work_where = "Teemaprojektissa"
    work_what = "Teemaprojektin"
    panel_where = "teemaprojektin paneelin"
    recovery_subfolder = "teemaprojekti"

    def __init__(self, session: PanelSession):
        self._opened_themes: list | None = None  # the themes of an opened project
        super().__init__(session)
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.setInterval(STATUS_DELAY_MS)
        self._status_timer.timeout.connect(self.refresh_status)
        self.refresh_status()

    # -- the title row, the tools and the steps -----------------------------------------------

    def _add_header(self, layout: QVBoxLayout) -> None:
        self.title_row = _wrapped()
        self.title_row.setToolTip(
            "Tehtävä, tulos ja projektin tiedosto. ● tallentamaton: projektissa on muutoksia, joita ei ole "
            "tallennettu."
        )
        layout.addWidget(self.title_row)

    def _add_tools(self, tools: QGridLayout) -> None:
        self.new_button = self._button(
            "Uusi",
            self.new_project,
            "Aloittaa uuden teemaprojektin tässä paneelissa. Tallentamattomista muutoksista kysytään ensin.",
        )
        tools.addWidget(self.new_button, 0, 0)

    def _add_steps(self, layout: QVBoxLayout) -> None:
        self.readiness_row = _wrapped()
        self.readiness_row.setTextFormat(Qt.TextFormat.RichText)
        self.readiness_row.setToolTip(
            "Valmius ennen luovutusta (neuvoa-antava). Napsauta kohtaa, niin pääset vaiheeseen, jossa sen voi "
            "korjata."
        )
        self.readiness_row.linkActivated.connect(self._readiness_link)
        layout.addWidget(self.readiness_row)
        self.steps.addTab(_scroll(self._layers_step()), panels.THEME_STEPS[panels.STEP_THEMES])
        self.steps.addTab(self._groups_step(), panels.THEME_STEPS[panels.STEP_GROUPS])
        self.convert_scroll = _scroll(self._convert_step())
        self.review_button.setToolTip(
            "Tulkintakysymykset (esim. kaavamääräyslaji, lähes samat) ja ryhmän muokkaus tämän vaiheen "
            "välilehdellä Kysymykset ja muokkaus. Tallenna ratkaisu muuntaa kaavan heti uudelleen."
        )
        self.conversion_tabs = QTabWidget()
        self.conversion_tabs.addTab(self.convert_scroll, "Tulokset")
        self.review = ReviewPanel(self.session)
        self.conversion_tabs.addTab(self.review, "Kysymykset ja muokkaus")
        self.steps.addTab(self.conversion_tabs, panels.THEME_STEPS[panels.STEP_CONVERSION])
        self.steps.addTab(self._checks_step(), panels.THEME_STEPS[panels.STEP_CHECKS])
        self.steps.addTab(_scroll(self._handover_step()), panels.THEME_STEPS[panels.STEP_HANDOVER])
        layout.addWidget(self.steps, 1)

    # -- 4 Tarkistus ------------------------------------------------------------------------------

    def _checks_step(self) -> QWidget:
        self.check_tabs = QTabWidget()
        self.check_tabs.addTab(_scroll(self._rules_tab()), "Säännöt ja Syke")
        geometry_page = QWidget()
        layout = QVBoxLayout(geometry_page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_wrapped(f"<dim>ⓘ {_e(panels.COVERAGE_NOTE)}</dim>"))
        layout.addWidget(self._geometry_step(), 1)
        self.check_tabs.addTab(geometry_page, "Geometria")
        self.check_tabs.addTab(_scroll(self._extract_tab()), "Teeman Ryhti-JSON")
        return self.check_tabs

    def _rules_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        box = QGroupBox("Tarkistuksen kaavatiedot")
        box.setToolTip(CHECK_INFO_HELP)
        box_layout = QVBoxLayout(box)
        box_layout.addWidget(self._plan_step())
        box_layout.addWidget(help_label(CHECK_INFO_SHORT, CHECK_INFO_HELP))
        # K-8: the plan type, the municipality and the lifecycle; the rest is the assembler's.
        for widget in (self.name, self.number, self.level, self.legal, self.scale, self.description):
            widget.setVisible(False)
            label = self.plan_form.labelForField(widget)
            if label is not None:
                label.setVisible(False)
        self.general_info.setVisible(False)
        self.plan_note.setVisible(False)
        layout.addWidget(box)
        row = QHBoxLayout()  # Tarkista Sykellä is the only check to run (ADR-0030 3.3)
        row.addWidget(
            self._button(
                "Tarkista Sykellä",
                self.validate_syke,
                "Validoi teeman Ryhti-JSONin Sykellä (API-avain ja ympäristö: API-avaimet…) kirjoittamatta tiedostoja. Valinnainen: "
                "kokoaja tarkistaa kootun kaavan.",
            )
        )
        layout.addLayout(row)
        self.national_note = _wrapped()
        self.national_note.setVisible(False)
        layout.addWidget(self.national_note)
        self.result = DimBrowser()
        self.result.setOpenLinks(False)  # kma:geometria opens the tab Geometria, files open outside
        self.result.anchorClicked.connect(self._result_link)
        self.result.setMinimumHeight(220)
        layout.addWidget(self.result, 1)
        return page

    def _extract_tab(self) -> QWidget:
        """*Vie teeman Ryhti-JSON…* (optional, K-19; ADR-0030 K-5): the Ryhti JSON and the report ending
        ``_teema``."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(
            _wrapped(
                "<dim>Valinnainen. Teeman Ryhti-JSON tarkistukseen: teemaprojektin Ryhti-JSON ja raportti (tiedostonimen loppu "
                f"{plan.THEME_EXTRACT_SUFFIX}) tarkistusta varten; sitä ei toimiteta Ryhtiin. Kokoaja tarvitsee "
                "vain luovutetun teemaprojektin.</dim>"
            )
        )
        form = QFormLayout()
        self.srid = _combo()
        self.srid.setToolTip(
            "Ryhdin sallimat järjestelmät. Oletus 3067 (ETRS-TM35FIN). Geometriat muunnetaan QGISissa."
        )
        form.addRow("Koordinaattijärjestelmä", self.srid)
        row = QHBoxLayout()
        self.folder = QLineEdit()
        row.addWidget(self.folder, 1)
        row.addWidget(self._button("Valitse…", self.choose_folder))
        form.addRow("Kansio", row)
        self.stem = QLineEdit()
        self.stem.setToolTip("Tiedostonimen alku; oletus kaavan nimestä.")
        form.addRow("Tiedostonimen alku", self.stem)
        layout.addLayout(form)
        self.overwrite = QCheckBox("Korvaa samannimiset tiedostot (kysytään ensin)")
        layout.addWidget(self.overwrite)
        self.syke = QCheckBox("Validoi myös Sykellä")  # Tarkista Sykellä does it here
        self.syke.setVisible(False)
        layout.addWidget(self.syke)
        self.extract_note = _wrapped()
        self.extract_note.setVisible(False)
        layout.addWidget(self.extract_note)
        layout.addWidget(
            self._button(
                "Vie teeman Ryhti-JSON…", self.export, "Kirjoittaa teeman Ryhti-JSONin ja raportin kansioon."
            )
        )
        layout.addStretch(1)
        self.fill_export()
        return page

    def show_geometry_step(self) -> None:
        self.steps.setCurrentIndex(panels.STEP_CHECKS)
        self.check_tabs.setCurrentIndex(CHECK_GEOMETRY)

    def show_conversion_step(self) -> None:
        self.steps.setCurrentIndex(panels.STEP_CONVERSION)
        self.conversion_tabs.setCurrentIndex(CONVERSION_RESULTS)

    def show_review_tab(self) -> None:
        self.steps.setCurrentIndex(panels.STEP_CONVERSION)
        self.conversion_tabs.setCurrentIndex(CONVERSION_REVIEW)

    def _done(self, task) -> None:
        super()._done(task)
        if task.error is None:
            self.check_tabs.setCurrentIndex(CHECK_EXTRACT if task.result[1] is not None else CHECK_RULES)

    # -- 5 Luovutus -------------------------------------------------------------------------------

    def _handover_step(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(self._message_box())  # what the assembler sent first (ADR-0030 3.9)
        layout.addWidget(self._feedback_box())
        layout.addWidget(QLabel("<b>Valmius</b>"))
        self.readiness_list = QListWidget()
        self.readiness_list.setWordWrap(True)
        self.readiness_list.itemClicked.connect(self._readiness_item_clicked)
        self.readiness_list.setMinimumHeight(200)
        layout.addWidget(self.readiness_list)
        layout.addWidget(_wrapped(f"<dim>{_e(HANDOVER_HELP)}</dim>"))
        layout.addWidget(QLabel("<b>Luovutus</b>"))
        self.handover_info = _wrapped()
        layout.addWidget(self.handover_info)
        layout.addWidget(self._handover_options())
        self.handover_button = self._button(
            "Tallenna ja luovuta…",
            self.hand_over,
            "Avaa tallennusikkunan (oletuksena viimeksi käytetty luovutuskansio, esim. jaettu kansio). Luovutus "
            "kirjaa ajan, muistiinpanon, valmiuden sekä lisäosan ja tietopohjan version. Tekijän nimeä ei "
            "tallenneta.",
        )
        layout.addWidget(self.handover_button)
        layout.addWidget(_wrapped(f"<dim>{_e(SAVE_AND_HAND_OVER_HELP)}</dim>"))
        layout.addStretch(1)
        return page

    def _handover_options(self) -> QWidget:
        """*Lisävalinnat*, closed at first: the note to the assembler (ADR-0032 part C)."""
        self.handover_options = QgsCollapsibleGroupBox()
        self.handover_options.setSaveCollapsedState(False)
        layout = QVBoxLayout(self.handover_options)
        layout.addWidget(QLabel("Muistiinpano kokoajalle"))
        self.handover_note = QPlainTextEdit()
        self.handover_note.setPlaceholderText(
            "Esim. Viherverkon aluevaraustaso on mukana kansallisten teemojen vuoksi."
        )
        self.handover_note.setMaximumHeight(90)
        self.handover_note.textChanged.connect(self._note_edited)
        layout.addWidget(self.handover_note)
        self.handover_options.setCollapsed(True)
        self._show_note_state()
        return self.handover_options

    def _show_note_state(self) -> None:
        """The closed box tells that a note goes along."""
        written = bool(self.handover_note.toPlainText().strip())
        self.handover_options.setTitle(
            "Lisävalinnat (muistiinpano kirjoitettu)" if written else "Lisävalinnat"
        )

    def _note_edited(self) -> None:
        """The draft is saved with the project (format 17)."""
        text = self.handover_note.toPlainText()
        self.settings.source.handover_note = text
        project = self.project
        if project is not None and project.plan_source is not None:
            project.plan_source.handover_note = text
        self._show_note_state()
        self.changed()

    def _show_note(self) -> None:
        text = panels.handover_note(self.settings.source)
        if text != self.handover_note.toPlainText():
            self.handover_note.blockSignals(True)
            self.handover_note.setPlainText(text)
            self.handover_note.blockSignals(False)
        self._show_note_state()

    # -- Palaute kokoajalta and Havainnot kokoajan työkalusta (part R4, ADR-0030 3.9) -------------

    def _message_box(self) -> QGroupBox:
        self.message_box = QGroupBox("Palaute kokoajalta")
        self.message_box.setToolTip("Kokoajan oma teksti sinulle. Kokoajan työkalun havainnot ovat alla.")
        layout = QVBoxLayout(self.message_box)
        self.message_text = _wrapped()
        self.message_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.message_text)
        self.message_box.setVisible(False)
        return self.message_box

    def _feedback_box(self) -> QGroupBox:
        box = QGroupBox("Havainnot kokoajan työkalusta")
        box.setToolTip(panels.FEEDBACK_HELP)
        layout = QVBoxLayout(box)
        self.feedback_info = _wrapped()
        layout.addWidget(self.feedback_info)
        self.feedback_list = QListWidget()
        self.feedback_list.setWordWrap(True)
        self.feedback_list.setToolTip(panels.FEEDBACK_HELP)
        self.feedback_list.setMinimumHeight(160)
        self.feedback_list.itemSelectionChanged.connect(self._feedback_selected)
        layout.addWidget(self.feedback_list)  # read when opened, saved or shown: no button (ADR-0030)
        self.feedback = None
        self.feedback_rows: list[panels.FeedbackRow] = []
        self.feedback_info.setText(NO_FEEDBACK)
        self.feedback_list.setVisible(False)
        return box

    def feedback_layers(self) -> dict[str, set]:
        """The planner's layers on the map: key name → fids (a missing feature is told)."""
        return {key: set(layer.allFeatureIds()) for key, layer in self.layer_map().items()}

    def load_feedback(self) -> panels.Feedback | None:
        """What the assembler sent, next to the saved project (``<teemaprojekti>.kokoajalta.json``;
        the file of 0.13.2–0.14.1 ``.palaute.json`` is read too)."""
        self.feedback, why = panels.read_feedback(self.tracker.saved_path)
        self.show_feedback(why)
        if hasattr(self, "_status_timer"):
            self._status_timer.start()  # the readiness item palaute
        return self.feedback

    def notify_feedback(self) -> str:
        """When a project is opened: the message bar tells about the assembler's feedback that is
        newer than the handover, with a button to 5 Luovutus ("" = nothing new)."""
        text = panels.feedback_notice(self.feedback, self.settings.source.handover)
        if text:
            self.session.inform(text, "Näytä", self.show_handover_step)
        return text

    def show_handover_step(self) -> None:
        self.steps.setCurrentIndex(panels.STEP_HANDOVER)

    def show_feedback(self, why_not: str = "") -> None:
        message = panels.message_text(self.feedback)
        self.message_text.setText("<br>".join(_e(line) for line in message.splitlines()))
        self.message_box.setVisible(bool(message))
        self.feedback_rows = panels.feedback_rows(
            self.feedback, self.feedback_layers() if self.feedback else None
        )
        text = panels.feedback_text(self.feedback, self.settings.source.handover, why_not)
        self.feedback_info.setText(
            "<dim>" + "<br>".join(_e(line) for line in text.splitlines()) + "</dim>" if text else NO_FEEDBACK
        )
        self.feedback_list.clear()
        for row in self.feedback_rows:
            entry = QListWidgetItem(row.text)
            entry.setToolTip(row.tip)
            entry.setData(Qt.ItemDataRole.UserRole, row.index)
            if row.severity in SEVERITY_COLORS:
                entry.setBackground(QBrush(QColor(SEVERITY_COLORS[row.severity])))
            self.feedback_list.addItem(entry)
        self.feedback_list.setVisible(bool(self.feedback_rows))

    def select_feedback(self, index: int) -> int:
        """A row's features on the planner's source layers (and the map moves to them)."""
        row = next(r for r in self.feedback_rows if r.index == index)
        return qlayers.select_features(row.selection, self.layer_map(), self._canvas())

    def _feedback_selected(self) -> None:
        items = self.feedback_list.selectedItems()
        if not items:
            return
        index = items[0].data(Qt.ItemDataRole.UserRole)
        count = self.select_feedback(index)
        row = next(r for r in self.feedback_rows if r.index == index)
        text = f"Kartalla valittu {count} kohdetta (havainto kokoajan työkalusta)."
        if row.missing:
            text += f" Ei löydy tasoilta: {', '.join(row.missing[:5])} (taso tai fid on muuttunut)."
        self.session.status.setText(text)

    def handover_folder(self) -> str:
        return str(QgsSettings().value(SETTINGS + "luovutuskansio", "") or "")

    def _handover_start(self) -> str:
        saved = self.tracker.saved_path
        project = self.project
        if saved is not None:
            name = saved.name
        else:
            stem = (
                plan.suggested_plan_stem(project).removesuffix(plan.THEME_EXTRACT_SUFFIX) if project else ""
            )
            name = f"{stem or 'teemaprojekti'}{recovery.PROJECT_SUFFIX}"
        folder = (
            self.handover_folder() or self.work_folder() or (str(saved.parent) if saved is not None else "")
        )
        return str(Path(folder or ".") / name)

    def _set_handover(self, handover) -> None:
        self.settings.source.handover = handover
        project = self.project
        if project is not None and project.plan_source is not None:
            project.plan_source.handover = handover

    def hand_over(self) -> Path | None:
        """*Tallenna ja luovuta…*: open interpretation questions are asked about first, then the
        system's save dialog in the shared folder used last (ADR-0032 part C)."""
        if self.session.tasks:
            self.session.notify("Työ on käynnissä. Odota se ensin.", warning=True)
            return None
        question = panels.handover_question(self.project)
        if question:
            answer = self.open_questions_answer(question)
            if answer == "nayta":
                self.show_open_questions()
            if answer != "luovuta":
                return None
        choice = self.ask_save(start=self._handover_start(), title="Tallenna ja luovuta")
        return self.hand_over_to(choice) if choice is not None else None

    def open_questions_answer(self, text: str) -> str:
        """The dialog (a wrapper: offscreen tests cannot run exec())."""
        box = QMessageBox(QMessageBox.Icon.Warning, "Kaavamääräysavustaja", text, parent=self)
        show = box.addButton("Näytä kysymykset", QMessageBox.ButtonRole.ActionRole)
        hand_over = box.addButton("Luovuta silti", QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton("Peruuta", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(show)
        box.setEscapeButton(cancel)
        box.exec()
        clicked = box.clickedButton()
        return "nayta" if clicked is show else "luovuta" if clicked is hand_over else "peruuta"

    def show_open_questions(self) -> None:
        """3 Muunnos: the groups with open questions."""
        self.show_review_tab()
        self.review.filter.setCurrentIndex(self.review.filter.findData("kysymys"))

    def hand_over_to(self, choice: panels.SaveChoice) -> Path | None:
        """The readiness as it is (advisory, K-9), the note and the versions into the project, which
        is saved where the assembler reads it. The panel's own work folder stays."""
        chosen = panels.save_target(choice.path, panels.SAVE_PROJECT)
        if not self.may_replace(chosen, choice.asked):
            self.session.status.setText("Luovutus peruttu: tiedostoa ei korvattu.")
            return None
        items = self.readiness_items(saved=True)
        handover = panels.make_handover(
            items,
            panels.handover_note(self.settings.source).strip(),
            tool_version=__version__,
            knowledge_version=self.kb.version,
        )
        previous = self.settings.source.handover
        self._set_handover(handover)
        saved = self.save_project(chosen, handing_over=True)
        if saved is None:
            self._set_handover(previous)
            return None
        QgsSettings().setValue(SETTINGS + "luovutuskansio", str(saved.parent))
        self.session.done(
            f"Luovutettu kokoajalle: {saved.name}. Valmius: {panels.readiness_summary(items) or 'ei kohtia'}.",
            saved.parent,
        )
        self.refresh_status()
        return saved

    def save_project(self, path: Path, *, handing_over: bool = False) -> Path | None:
        """A plain save after a handover with changes since it marks the project unfinished for
        the assembler (``Handover.changed_after``)."""
        if not handing_over:
            changed = self.tracker.has_unsaved
            panels.saved_after_handover(self.settings.source, changed)
            project = self.project
            if project is not None and project.plan_source is not self.settings.source:
                panels.saved_after_handover(project.plan_source, changed)
        return super().save_project(path)

    # -- readiness and the title row --------------------------------------------------------------

    def layers_changed(self) -> bool:
        """The themes or their layers differ from those of the conversion (or of the opened project)."""
        if self.project is None:
            return False
        if self._read_themes is not None:
            return self._read_themes != self.themes
        return self._opened_themes is not None and self._opened_themes != self.themes

    def readiness_items(self, *, saved: bool | None = None) -> list[panels.ReadinessItem]:
        project = self.project
        check = self.geometry_check
        if saved is None:
            saved = self.tracker.saved_path is not None and not self.tracker.has_unsaved
        converted = project is not None and project.plan is not None
        return panels.readiness(
            project,
            saved=saved,
            layers_changed=self.layers_changed(),
            lines=self.current_check_lines() if converted else [],
            missing_letter_codes=plan.missing_letter_code_count(project) if converted else 0,
            geometry_check=check,
            geometry_stale=bool(
                check is not None and converted and geometry.is_stale(self.kb, project, check)
            ),
            syke=self.syke_result,
            feedback=getattr(self, "feedback", None),
            syke_stale=bool(
                self.syke_result is not None
                and converted
                and self.syke_digest != geometry.check_digest(self.kb, project)
            ),
        )

    def refresh_status(self) -> None:
        """The title row, the readiness row and the list of 5 Luovutus."""
        if not hasattr(self, "handover_info") or not hasattr(self, "tracker"):
            return  # still building
        if hasattr(self, "_status_timer"):
            self._status_timer.stop()
        self.show_title()
        self._show_note()
        items = self.readiness_items()
        self.readiness_row.setText(
            "<dim>Valmius: "
            + " · ".join(f'<a href="kma:{item.key}">{_e(item.mark)} {_e(item.short)}</a>' for item in items)
            + "</dim>"
        )
        self.readiness_list.clear()
        for item in items:
            entry = QListWidgetItem(item.line)
            entry.setToolTip(f"{item.text}\n\nVaihe {panels.THEME_STEPS[item.step]}")
            entry.setData(Qt.ItemDataRole.UserRole, item.key)
            self.readiness_list.addItem(entry)
        self._readiness = {item.key: item for item in items}
        text = panels.handover_text(self.settings.source)
        self.handover_info.setText(
            "<dim>" + "<br>".join(_e(line) for line in text.splitlines()) + "</dim>"
            if text
            else "<dim>Projektia ei ole luovutettu.</dim>"
        )

    def show_title(self) -> None:
        saved = self.tracker.saved_path
        file = saved.name if saved is not None else "ei tallennettu"
        unsaved = " ● tallentamaton" if self.tracker.has_unsaved else ""
        state = panels.handover_state(self.settings.source)
        self.title_row.setText(
            f"<b>Teemaprojekti</b> · tulos: teemaprojekti kokoajalle (pääkäyttäjälle)<br><dim>{_e(file)}{_e(unsaved)} · "
            f"{_e(state)}</dim>"
        )

    def go_to(self, key: str) -> None:
        """A readiness item: the step where it is fixed."""
        item = getattr(self, "_readiness", {}).get(key)
        if key == "kysymykset":
            self.show_review_tab()
        elif key == "kirjaintunnukset":
            self.go_to_letter_codes()
        elif key == "geometria":
            self.show_geometry_step()
        elif key in ("virheet", "syke"):
            self.steps.setCurrentIndex(panels.STEP_CHECKS)
            self.check_tabs.setCurrentIndex(CHECK_RULES)
        elif key == "kansalliset":  # the choice opens at the first theme without one (ADR-0030)
            self.steps.setCurrentIndex(panels.STEP_THEMES)
            without = next((t.name for t in self.themes if t.name and not t.national_themes), None)
            if without is not None:
                self._national_dialog(without)
        elif item is not None:
            self.steps.setCurrentIndex(item.step)

    def _readiness_link(self, link: str) -> None:
        self.go_to(link.removeprefix("kma:"))

    def _readiness_item_clicked(self, entry: QListWidgetItem) -> None:
        self.go_to(entry.data(Qt.ItemDataRole.UserRole))

    # -- the hooks of the plan view ---------------------------------------------------------------

    def changed(self, *_args) -> None:
        super().changed()
        if hasattr(self, "_status_timer"):
            self.show_title()
            self._status_timer.start()

    def _saved(self, path: Path | None) -> None:
        super()._saved(path)
        self.refresh_status()
        self.load_feedback()

    def discard_changes(self) -> None:
        super().discard_changes()
        self.refresh_status()

    def after_project(self) -> None:
        super().after_project()
        self.refresh_status()

    def show_themes(self) -> None:
        super().show_themes()
        if hasattr(self, "_status_timer"):
            self._status_timer.start()

    def show_geometry(self) -> None:
        super().show_geometry()
        if hasattr(self, "_status_timer"):
            self._status_timer.start()

    def after_checks(self) -> None:
        self.refresh_status()

    def open_project(
        self, project: ConversionProject, path: Path | None = None, *, unsaved: bool = False
    ) -> bool:
        """Only theme projects: a merged plan belongs to the assembly and a text conversion to the
        dock (``core/panels.py``, ``project_role``); they are offered to their own panel."""
        if panels.project_role(project) != self.role:
            return super().open_project(project, path, unsaved=unsaved)
        self.geometry_check = None  # of the earlier project
        self.syke_result = None
        opened = super().open_project(project, path, unsaved=unsaved)
        if opened:
            self._opened_themes = copy.deepcopy(self.themes)
            self.refresh_status()
            self.load_feedback()
            self.notify_feedback()
        return opened

    def new_project(self) -> bool:
        """*Uusi*: an empty theme project (unsaved changes ask first)."""
        if self.session.tasks:
            self.session.notify("Työ on käynnissä. Keskeytä tai odota se ensin.", warning=True)
            return False
        if not self.ask_save_changes():
            return False
        self.forget_plan()
        self.review.clear()
        self._opened_themes = None
        self.session.status.setText("Uusi teemaprojekti.")
        self.refresh_status()
        self.load_feedback()
        return True

    def reset(self) -> None:
        super().reset()
        self._opened_themes = None
        self.refresh_status()
        if hasattr(self, "feedback_list"):
            self.load_feedback()


class ThemeProjectPanel(QDockWidget):
    """The QGIS panel (Näytä → Paneelit) with its own session and project."""

    def __init__(self, iface=None, parent=None):
        super().__init__(TITLE, parent)
        self.setObjectName(OBJECT_NAME)
        self.iface = iface
        self.page: ThemeProjectPage | None = None
        self.session = PanelSession(
            self,
            iface,
            title=TITLE,
            host=_ThemeHost(self),
            unsaved_text=f"<dim><b>{recovery.UNSAVED}</b> teemaprojektissa</dim>",
            unsaved_tip=(
                "Tallenna työkalurivillä tai luovuta projekti kokoajalle. Muutokset tallentuvat myös "
                "palautustiedostoon, joka tarjotaan, jos QGIS suljetaan kesken."
            ),
        )
        root = QWidget()
        layout = QVBoxLayout(root)
        self.setWidget(root)
        try:
            from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

            self.session.use_knowledge(KnowledgeBase.load())
        except Exception as error:  # noqa: BLE001 - shown to the user
            self.session.kb = None
            layout.addWidget(_wrapped(f"<b>Tietopohjaa ei voitu ladata:</b> {_e(error)}"))
            return
        self.page = ThemeProjectPage(self.session)
        layout.addWidget(self.page, 1)
        row = QHBoxLayout()
        row.addWidget(self.session.progress, 1)
        row.addWidget(self.session.cancel_button)
        layout.addLayout(row)
        layout.addWidget(self.session.status)
        layout.addWidget(self.session.unsaved)
        self.page.connect_qgis()  # removed in shutdown
        self.visibilityChanged.connect(self._shown)

    def _shown(self, visible: bool) -> None:
        """The assembler's feedback may have come while the panel was hidden: read it again."""
        if visible and self.page is not None:
            self.page.load_feedback()

    @property
    def kb(self):
        return self.session.kb

    @property
    def project(self) -> ConversionProject | None:
        return self.session.project

    @property
    def status(self) -> QLabel:
        return self.session.status

    @property
    def review(self) -> ReviewPanel | None:
        return self.page.review if self.page is not None else None

    def offer_recovery(self) -> None:
        if self.page is not None:
            self.page.offer_recovery()

    def shutdown(self) -> None:
        """Plugin unload: tasks cancelled, unsaved changes to the recovery file, the QGIS
        project's signals and the close filter removed."""
        self.session.cancel()
        if self.page is not None:
            self.page.write_recovery_now()
            self.page.disconnect_qgis()
