"""QGIS plugin: the Kaavamääräysavustaja dock (text conversion), the panel Teemaprojekti
(ADR-0029 part R2), API keys and the about dialog.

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
        self.toolbar = None
        self.own_actions = 0
        add_dependency_path()

    def initGui(self) -> None:  # noqa: N802 (QGIS API name)
        main = self.iface.mainWindow()
        self.dock_action = QAction(
            QgsApplication.getThemeIcon("/mActionOpenTable.svg"), "Kaavamääräysavustaja", main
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
        reset = QAction(QgsApplication.getThemeIcon("/mActionFileNew.svg"), "Resetoi lomake", main)
        reset.setToolTip(
            "Resetoi lomake: palauttaa telakan alkutilaan (syöte, ratkaisut, muokkaukset, tulos ja "
            "valinnat). Kysyy ensin, jos jotain menetetään."
        )
        reset.triggered.connect(self.reset_form)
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
        own = (self.dock_action, self.theme_action, reset, keys, about)
        for action in own:
            self.toolbar.addAction(action)
        for action in (*own, toolbar_toggle):
            self.iface.addPluginToMenu(MENU, action)
            self.actions.append(action)
        self.own_actions = len(own)

    def unload(self) -> None:
        if self.theme_panel is not None:
            self.theme_panel.shutdown()
            self.iface.removeDockWidget(self.theme_panel)
            self.theme_panel.deleteLater()
            self.theme_panel = None
        if self.dock is not None:
            self.dock.shutdown()
            self.iface.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None
        for action in self.actions:
            self.iface.removePluginMenu(MENU, action)
        if self.toolbar is not None:
            self.iface.mainWindow().removeToolBar(self.toolbar)
            self.toolbar.deleteLater()  # also deletes its toggleViewAction
            self.toolbar = None
        for action in self.actions[: self.own_actions]:
            action.deleteLater()
        self.actions = []
        self.dock_action = None
        self.theme_action = None

    def toggle_dock(self, visible: bool) -> None:
        if self.dock is None:
            from kaavamaaraysavustaja.plugin.dock import AvustajaDock

            self.dock = AvustajaDock(self.iface, self.iface.mainWindow())
            self.iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
            self._share_sidecar()
            self.dock.visibilityChanged.connect(self._dock_visibility)
            if self.dock.kb is not None:  # unfinished work of an earlier session (T-28 H6)
                QTimer.singleShot(0, self.dock.offer_recoveries)  # the plan and the templates
        self.dock.setVisible(visible)

    def toggle_theme_panel(self, visible: bool) -> None:
        """The panel Teemaprojekti: made on the first opening, as a tab with the dock when it is
        open (``tabifyDockWidget``); QGIS remembers where the user moves it."""
        if self.theme_panel is None:
            from kaavamaaraysavustaja.plugin.theme_project_panel import ThemeProjectPanel

            self.theme_panel = ThemeProjectPanel(self.iface, self.iface.mainWindow())
            self.iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.theme_panel)
            self.theme_panel.visibilityChanged.connect(self._theme_visibility)
            self._share_sidecar()
            main = self.iface.mainWindow()
            if (
                self.dock is not None
                and self.dock.isVisible()
                and main.dockWidgetArea(self.dock) != Qt.DockWidgetArea.NoDockWidgetArea
                and main.dockWidgetArea(self.theme_panel) != Qt.DockWidgetArea.NoDockWidgetArea
            ):
                main.tabifyDockWidget(self.dock, self.theme_panel)
            if self.theme_panel.kb is not None:  # unfinished work of an earlier session (T-28 H6)
                QTimer.singleShot(0, self.theme_panel.offer_recovery)
        self.theme_panel.setVisible(visible)
        if visible:
            self.theme_panel.raise_()

    def _share_sidecar(self) -> None:
        """The panel Teemaprojekti owns ``<qgis-projekti>.kma.json`` (ADR-0029, plan chapter 5.7):
        while it exists, the dock's *Kaava aineistosta* does not write or offer it."""
        if self.dock is not None and self.theme_panel is not None and self.dock.kb is not None:
            self.dock.plan_page.writes_sidecar = False

    def _theme_visibility(self, visible: bool) -> None:
        if self.theme_action is not None and self.theme_action.isChecked() != visible:
            self.theme_action.blockSignals(True)
            self.theme_action.setChecked(visible)
            self.theme_action.blockSignals(False)

    def _dock_visibility(self, visible: bool) -> None:
        if self.dock_action is not None and self.dock_action.isChecked() != visible:
            self.dock_action.blockSignals(True)
            self.dock_action.setChecked(visible)
            self.dock_action.blockSignals(False)

    def reset_form(self) -> None:
        """Toolbar *Resetoi lomake*: an unopened dock already starts empty, so it is just shown."""
        if self.dock is not None:
            self.dock.reset_form()
        if self.dock_action is not None:
            self.dock_action.setChecked(True)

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
