"""QGIS plugin: the dock Tekstimuunnos (text conversion, kaavakohdepohjat; ADR-0031), the panels
Teemaprojekti (ADR-0029 part R2) and Kaavan kokoaminen (part R3), API keys and the about dialog.

Each panel has its own session and project; the plugin connects them: a project opened in the
wrong place goes to its own panel, *Kokoa avoimesta teemaprojektista* takes the panel
Teemaprojekti's saved project, and the templates take their source from any of them.

``kma_deps`` (language model SDKs installed with ``pip install --target``, ADR-0002) is added to
the end of ``sys.path`` so that QGIS's own packages keep precedence.
"""

from __future__ import annotations

import sys
from pathlib import Path

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtWidgets import QAction, QMessageBox

from kaavamaaraysavustaja import __version__

MENU = "&Kaavamääräysavustaja"
TOOLBAR = "Kaavamääräysavustaja"
TOOLBAR_NAME = "KaavamaaraysavustajaToolbar"


def add_dependency_path() -> Path | None:
    """``<profile>/python/kma_deps`` to the end of ``sys.path`` (ADR-0002, option C)."""
    path = Path(QgsApplication.qgisSettingsDirPath()) / "python" / "kma_deps"
    if path.is_dir() and str(path) not in sys.path:
        sys.path.append(str(path))
    return path if path.is_dir() else None


class KaavamaaraysavustajaPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.actions: list[QAction] = []
        self.dock = None
        self.dock_action: QAction | None = None
        self.theme_panel = None  # ADR-0029 part R2
        self.theme_action: QAction | None = None
        self.assembly_panel = None  # ADR-0029 part R3
        self.assembly_action: QAction | None = None
        self.toolbar = None
        self.llm = None  # the language model of Tekstimuunnos (llm_settings)
        self.own_actions = 0
        add_dependency_path()

    def initGui(self) -> None:  # noqa: N802 (QGIS API name)
        main = self.iface.mainWindow()
        self.dock_action = QAction(
            QgsApplication.getThemeIcon("/mActionOpenTable.svg"), "Tekstimuunnos", main
        )
        self.dock_action.setToolTip(
            "Tekstimuunnos: sanallisten määräysten muunnos tekstistä kaavamääräysryhmiksi ja kaavakohdepohjat "
            "(oma paneeli)."
        )
        self.dock_action.setCheckable(True)
        self.dock_action.toggled.connect(self.toggle_dock)
        self.theme_action = QAction(
            QgsApplication.getThemeIcon("/mActionAddLayer.svg"), "Teemaprojekti", main
        )
        self.theme_action.setToolTip(
            "Teemaprojekti: kaavasuunnittelijan teemat paikkatietoaineistosta, muunnos, tarkistus ja luovutus "
            "kokoajalle (oma paneeli)."
        )
        self.theme_action.setCheckable(True)
        self.theme_action.toggled.connect(self.toggle_theme_panel)
        self.assembly_action = QAction(
            QgsApplication.getThemeIcon("/mActionMergeFeatures.svg"), "Kaavan kokoaminen", main
        )
        self.assembly_action.setToolTip(
            "Kaavan kokoaminen: teemaprojektien yhdistäminen kaavaksi, erot, kaavan tiedot, tarkistus ja "
            "kaavasuunnitelman Ryhti-JSON (oma paneeli)."
        )
        self.assembly_action.setCheckable(True)
        self.assembly_action.toggled.connect(self.toggle_assembly_panel)
        reset = QAction(QgsApplication.getThemeIcon("/mActionFileNew.svg"), "Resetoi lomake", main)
        reset.setToolTip(
            "Resetoi lomake: palauttaa Tekstimuunnoksen alkutilaan (syöte, ratkaisut, muokkaukset, tulos ja "
            "valinnat). Kysyy ensin, jos jotain menetetään."
        )
        reset.triggered.connect(self.reset_form)
        policies = QAction(QgsApplication.getThemeIcon("/mActionOptions.svg"), "Asetukset…", main)
        policies.setToolTip(
            "Asetukset: linjausten eli tulkintaperiaatteiden oletukset kaikille paneeleille (esim. "
            "kirjaintunnukset ja tekstin jako) sekä Tekstimuunnoksen kielimalli."
        )
        policies.triggered.connect(self.show_settings)
        keys = QAction(QgsApplication.getThemeIcon("/locked.svg"), "API-avaimet…", main)
        keys.triggered.connect(self.show_keys)
        about = QAction(
            QgsApplication.getThemeIcon("/mActionHelpAbout.svg"), "Tietoja Kaavamääräysavustajasta", main
        )
        about.triggered.connect(self.show_about)
        # Own toolbar with the menu actions; QGIS remembers its visibility by objectName
        # (Näytä → Työkalupalkit, or the checkable menu item below).
        self.toolbar = self.iface.addToolBar(TOOLBAR)
        self.toolbar.setObjectName(TOOLBAR_NAME)
        self.toolbar.setToolTip(TOOLBAR)
        toolbar_toggle = self.toolbar.toggleViewAction()
        toolbar_toggle.setText("Näytä työkalupalkki")
        own = (self.dock_action, self.theme_action, self.assembly_action, reset, policies, keys, about)
        for action in own:
            self.toolbar.addAction(action)
        for action in (*own, toolbar_toggle):
            self.iface.addPluginToMenu(MENU, action)
            self.actions.append(action)
        self.own_actions = len(own)

    def unload(self) -> None:
        for name in ("assembly_panel", "theme_panel", "dock"):
            widget = getattr(self, name)
            if widget is not None:
                widget.shutdown()
                self.iface.removeDockWidget(widget)
                widget.deleteLater()
                setattr(self, name, None)
        for action in self.actions:
            self.iface.removePluginMenu(MENU, action)
        if self.toolbar is not None:
            self.iface.mainWindow().removeToolBar(self.toolbar)
            self.toolbar.deleteLater()  # also deletes its toggleViewAction
            self.toolbar = None
        for action in self.actions[: self.own_actions]:
            action.deleteLater()
        self.actions = []
        self.dock_action = self.theme_action = self.assembly_action = None

    # -- the dock and the panels ------------------------------------------------------------

    def toggle_dock(self, visible: bool) -> None:
        if self.dock is None:
            from kaavamaaraysavustaja.plugin.dock import AvustajaDock

            self.dock = AvustajaDock(self.iface, self.iface.mainWindow())
            self.dock.use_llm(self.llm_settings())
            self.iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
            self.dock.visibilityChanged.connect(lambda on: self._checked(self.dock_action, on))
            self._connect()
            if self.dock.kb is not None:  # unfinished work of an earlier session (T-28 H6)
                QTimer.singleShot(0, self.dock.offer_recoveries)  # the templates
        self.dock.setVisible(visible)

    def toggle_theme_panel(self, visible: bool) -> None:
        """The panel Teemaprojekti: made on the first opening, as a tab with an open panel
        (``tabifyDockWidget``); QGIS remembers where the user moves it."""
        if self.theme_panel is None:
            from kaavamaaraysavustaja.plugin.theme_project_panel import ThemeProjectPanel

            self.theme_panel = self._new_panel(ThemeProjectPanel, self.theme_action)
        self.theme_panel.setVisible(visible)
        if visible:
            self.theme_panel.raise_()

    def toggle_assembly_panel(self, visible: bool) -> None:
        """The panel Kaavan kokoaminen (ADR-0029 part R3), like the panel Teemaprojekti."""
        if self.assembly_panel is None:
            from kaavamaaraysavustaja.plugin.assembly_panel import AssemblyPanel

            self.assembly_panel = self._new_panel(AssemblyPanel, self.assembly_action)
        self.assembly_panel.setVisible(visible)
        if visible:
            self.assembly_panel.raise_()

    def _new_panel(self, kind, action: QAction | None):
        main = self.iface.mainWindow()
        panel = kind(self.iface, main)
        self.iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, panel)
        panel.visibilityChanged.connect(lambda on: self._checked(action, on))
        beside = next(
            (
                w
                for w in (self.dock, self.theme_panel, self.assembly_panel)
                if w is not None and w is not panel and w.isVisible()
            ),
            None,
        )
        no_area = Qt.DockWidgetArea.NoDockWidgetArea
        if (
            beside is not None
            and main.dockWidgetArea(beside) != no_area
            and main.dockWidgetArea(panel) != no_area
        ):
            main.tabifyDockWidget(beside, panel)
        if panel.kb is not None:  # unfinished work of an earlier session (T-28 H6)
            QTimer.singleShot(0, panel.offer_recovery)
        # The callbacks are set after the panel is stored (the caller does it): next turn of the loop.
        QTimer.singleShot(0, self._connect)
        return panel

    def _connect(self) -> None:
        """The callbacks between the dock and the panels (each has its own session)."""
        from kaavamaaraysavustaja.core import panels

        if self.dock is not None and self.dock.kb is not None:
            self.dock.open_plan_project = self.open_in_panel
            self.dock.open_settings = self.show_settings
            self.dock.open_theme_panel = lambda: self.panel(panels.THEME_ROLE)
            self.dock.templates_page.panel_project = self.panel_project
        for panel in (self.theme_panel, self.assembly_panel):
            if panel is not None and panel.page is not None:
                panel.page.open_elsewhere = self.open_in_panel
        if self.assembly_panel is not None and self.assembly_panel.page is not None:
            self.assembly_panel.page.open_theme_project = self.saved_theme_project

    def panel(self, role: str):
        """The panel of a project role, made and shown (``core/panels.py``)."""
        from kaavamaaraysavustaja.core import panels

        if role == panels.THEME_ROLE:
            self.theme_action.setChecked(True)
            self.toggle_theme_panel(True)
            panel = self.theme_panel
        elif role == panels.ASSEMBLY_ROLE:
            self.assembly_action.setChecked(True)
            self.toggle_assembly_panel(True)
            panel = self.assembly_panel
        else:
            self.dock_action.setChecked(True)
            self.toggle_dock(True)
            panel = self.dock
        self._connect()
        return panel

    def open_in_panel(self, role: str, path: Path) -> bool:
        """A project opened in the wrong place: in its own panel (unsaved changes ask first)."""
        from kaavamaaraysavustaja.core import panels
        from kaavamaaraysavustaja.core.model import ConversionProject

        panel = self.panel(role)
        if panel is None or panel.kb is None:
            return False
        if role == panels.TEXT_ROLE:
            panel.load_project(ConversionProject.load(Path(path)))
            return True
        page = panel.page
        if page is None or not page.ask_save_changes():
            return False
        return page.open_path(Path(path))

    def saved_theme_project(self) -> tuple[Path | None, str]:
        """*Kokoa avoimesta teemaprojektista*: the panel Teemaprojekti's saved file, or why not."""
        page = self.theme_panel.page if self.theme_panel is not None else None
        if page is None or page.project is None:
            return None, "Avaa ensin teemaprojekti paneelissa Teemaprojekti."
        if page.tracker.has_unsaved or page.tracker.saved_path is None:
            return (
                None,
                "Tallenna ensin teemaprojekti paneelissa Teemaprojekti: kokoaminen lukee tallennetun tiedoston.",
            )
        return page.tracker.saved_path, ""

    def panel_project(self, role: str):
        """The project of a panel for the templates' source (None if there is none)."""
        from kaavamaaraysavustaja.core import panels

        panel = {panels.THEME_ROLE: self.theme_panel, panels.ASSEMBLY_ROLE: self.assembly_panel}.get(role)
        return panel.project if panel is not None else None

    @staticmethod
    def _checked(action: QAction | None, visible: bool) -> None:
        if action is not None and action.isChecked() != visible:
            action.blockSignals(True)
            action.setChecked(visible)
            action.blockSignals(False)

    def reset_form(self) -> None:
        """Toolbar *Resetoi lomake*: an unopened dock already starts empty, so it is just shown."""
        if self.dock is not None:
            self.dock.reset_form()
        if self.dock_action is not None:
            self.dock_action.setChecked(True)

    # -- Asetukset… (ADR-0031) ---------------------------------------------------------------

    def open_sessions(self) -> list[tuple[str, object]]:
        """(the panel's name, its session) of the panels made so far."""
        named = (
            ("Tekstimuunnos", self.dock),
            ("Teemaprojekti", self.theme_panel),
            ("Kaavan kokoaminen", self.assembly_panel),
        )
        return [
            (name, w.session) for name, w in named if w is not None and getattr(w, "kb", None) is not None
        ]

    def llm_settings(self):
        """The language model choice, shared by the window Asetukset… and Tekstimuunnos."""
        if self.llm is None:
            from kaavamaaraysavustaja.plugin.session import LlmSettings

            self.llm = LlmSettings()
        return self.llm

    def exec_settings_dialog(self, dialog) -> bool:
        """The window *Asetukset…* (the smoke tests replace it)."""
        return bool(dialog.exec())

    def ask_policies_to_open(self, names: list[str]) -> bool:
        """K-3 b: the changed defaults also to the open conversions (the smoke tests replace it)."""
        answer = QMessageBox.question(
            self.iface.mainWindow(),
            "Linjaukset",
            "Muutetut linjaukset koskevat uusia muunnoksia. Käytetäänkö niitä myös avoimissa muunnoksissa "
            f"({', '.join(names)})? Ne ajetaan uudelleen; ratkaisut ja muokkaukset säilyvät.",
        )
        return answer == QMessageBox.StandardButton.Yes

    def show_settings(self) -> None:
        """*Asetukset…*: the default policy choices of every panel and the language model."""
        from kaavamaaraysavustaja.core import workflow
        from kaavamaaraysavustaja.plugin import session as session_module
        from kaavamaaraysavustaja.plugin.dialogs import SettingsDialog

        sessions = self.open_sessions()
        if sessions:
            options = sessions[0][1].policy_opts
        else:
            try:
                from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

                options = workflow.policy_options(KnowledgeBase.load())
            except Exception as error:  # noqa: BLE001 - shown to the user
                QMessageBox.warning(
                    self.iface.mainWindow(), "Asetukset", f"Tietopohjaa ei voitu ladata: {error}"
                )
                return
        old = workflow.policy_defaults(options, session_module.stored_policy_defaults())
        llm = self.llm_settings()
        dialog = SettingsDialog(options, old, llm, self.iface.mainWindow())
        if not self.exec_settings_dialog(dialog):
            return
        dialog.store_llm(llm)
        if self.dock is not None and self.dock.kb is not None:
            self.dock.show_llm()
        new = dialog.chosen(old)
        session_module.store_policy_defaults(options, new)
        changed = workflow.changed_policies(old, new)
        if not changed:
            return
        open_names = [
            name
            for name, s in sessions
            if s.project is not None and workflow.differs_from(s.policy_choices(), new, changed)
        ]
        to_open = bool(open_names) and self.ask_policies_to_open(open_names)
        for _name, s in sessions:
            if s.apply_policy_defaults(new, changed, to_open) and s.project is not None:
                s.rerun()

    def show_keys(self) -> None:
        from kaavamaaraysavustaja.plugin.dialogs import KeysDialog

        KeysDialog(self.iface.mainWindow()).exec()

    def show_about(self) -> None:
        try:
            from kaavamaaraysavustaja.core.workflow import knowledge_label
            from kaavamaaraysavustaja.knowledge import load_manifest

            text, details = knowledge_label(load_manifest())
            knowledge_text = f"{text}\n{details}"
        except Exception as exc:  # pragma: no cover - shown to the user
            knowledge_text = f"Tietopohjaa ei voitu ladata: {exc}"
        from kaavamaaraysavustaja.core.llm.providers import sdk_available

        sdks = ", ".join(f"{n} {'✓' if sdk_available(n) else 'puuttuu'}" for n in ("claude", "mistral"))
        QMessageBox.information(
            self.iface.mainWindow(),
            "Kaavamääräysavustaja",
            f"Kaavamääräysavustaja {__version__} (kokeiluversio)\n\n{knowledge_text}\n\n"
            f"Kielimallien SDK:t: {sdks}\nSDK-kansio (kma_deps): {add_dependency_path() or 'ei asennettu'}",
        )
