"""Dialogs of the dock: cost estimate before a model call, content preview, API keys and the
default policy choices of every panel (Asetukset…, ADR-0031)."""

from __future__ import annotations

import os
from collections.abc import Callable

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from kaavamaaraysavustaja.plugin import auth
from kaavamaaraysavustaja.plugin.widgets import wrapped


class TextDialog(QDialog):
    def __init__(self, title: str, text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(900, 700)
        layout = QVBoxLayout(self)
        view = QPlainTextEdit(text)
        view.setReadOnly(True)
        layout.addWidget(view)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class EstimateDialog(QDialog):
    """Shown before every model run (ADR-0013): estimate, budget limit and, on request, the content."""

    def __init__(self, plan, budget: float, preview: Callable[[], str], show_content: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Kielimallin kustannusarvio")
        self.preview = preview
        layout = QVBoxLayout(self)
        e = plan.estimate
        lines = [
            f"<b>Kielimalli:</b> {plan.provider} ({plan.model})",
            f"<b>Kutsuja:</b> {e.units} (yksiköt, joita sääntöpohjainen vaihe ei ratkaissut)",
            f"<b>Arvio:</b> noin {e.usd:.2f} $" + ("" if e.verified_prices else " (hinta vahvistamaton)"),
            f"<dim>{e.describe()}</dim>",
        ]
        if plan.reuse:
            lines.append(f"Aiempia vastauksia käytetään uudelleen ilman kustannusta: {len(plan.reuse)}.")
        lines.append(
            "Mallille lähetetään vain määräysteksti ja tietopohjan konteksti (ei PDF:iä, kuvia eikä avaimia)."
        )
        info = wrapped("<br>".join(lines))
        info.setWordWrap(True)
        layout.addWidget(info)
        form = QFormLayout()
        self.budget = QDoubleSpinBox()
        self.budget.setRange(0.01, 100.0)
        self.budget.setDecimals(2)
        self.budget.setSuffix(" $")
        self.budget.setValue(budget)
        form.addRow("Budjettiraja tälle ajolle", self.budget)
        layout.addLayout(form)
        self.warning = QLabel()
        self.warning.setWordWrap(True)
        layout.addWidget(self.warning)
        self.budget.valueChanged.connect(lambda _: self._update_warning(e.usd))
        self._update_warning(e.usd)
        self.content = QPlainTextEdit()
        self.content.setReadOnly(True)
        self.content.setVisible(False)
        layout.addWidget(self.content, 1)
        toggle = QPushButton("Näytä lähetettävä sisältö")
        toggle.clicked.connect(self.toggle_content)
        layout.addWidget(toggle)
        buttons = QDialogButtonBox()
        buttons.addButton("Lähetä kielimallille", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Peruuta (vain sääntöpohjainen)", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        if show_content:
            self.toggle_content()
        self.resize(760, 520 if show_content else 300)

    def _update_warning(self, usd: float) -> None:
        if usd > self.budget.value():
            self.warning.setText(
                "⚠ Arvio ylittää budjettirajan: kun raja tulee vastaan, loput yksiköt jäävät sääntöpohjaisiksi."
            )
        else:
            self.warning.setText("")

    def toggle_content(self) -> None:
        if not self.content.toPlainText():
            self.content.setPlainText(self.preview())
        self.content.setVisible(not self.content.isVisible())
        if self.content.isVisible():
            self.resize(max(self.width(), 900), max(self.height(), 650))


class ImportDialog(QDialog):
    """*Tuo asetukset…* (T-28 H4): the summary of the file with a check box for each part, the
    conflicts (the user's own choice stays), unknown titles and missing layers. The logic is in
    ``core/plan.py`` (``import_summary``)."""

    def __init__(self, summary, parent=None):
        import html

        super().__init__(parent)
        self.setWindowTitle("Tuo kaavan asetukset")
        layout = QVBoxLayout(self)
        intro = wrapped(
            f"<b>{html.escape(summary.source)}</b>: {html.escape(summary.text)}.<br>"
            "<dim>Valitse, mitkä osat otetaan käyttöön. Tuonti ei korvaa omia valintojasi: jos sinulla on jo "
            "kirjaintunnus tai ratkaisu samalle otsikolle, omasi jää, ja tiedoston tunnus näkyy "
            "ehdotuksena.</dim>"
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.checks: dict[str, QCheckBox] = {}
        for part in summary.parts:
            box = QCheckBox(f"{part.label}: {part.text}")
            box.setChecked(part.available)
            box.setEnabled(part.available)
            self.checks[part.key] = box
            layout.addWidget(box)
        lines = []
        if summary.conflicts:
            lines.append("<b>Ristiriidat (omasi jää):</b><ul>")
            lines += [f"<li>{html.escape(c)}</li>" for c in summary.conflicts]
            lines.append("</ul>")
        if summary.unknown_headings:
            lines.append(
                "<b>Otsikot, joita kaavassa ei ole</b> (tunnukset vain ehdotuksiksi):<ul>"
                + "".join(f"<li>{html.escape(h)}</li>" for h in summary.unknown_headings)
                + "</ul>"
            )
        if summary.missing_layers:
            lines.append(
                "<b>Tasoja ei löytynyt</b> (niitä ei oteta):<ul>"
                + "".join(f"<li>{html.escape(p)}</li>" for p in summary.missing_layers)
                + "</ul>"
            )
        lines += [f"<p><dim>{html.escape(n)}</dim></p>" for n in summary.notes]
        self.details = wrapped("".join(lines))
        self.details.setWordWrap(True)
        self.details.setVisible(bool(lines))
        layout.addWidget(self.details)
        buttons = QDialogButtonBox()
        buttons.addButton("Ota käyttöön", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Peruuta", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(520, 360)

    def chosen(self) -> set[str]:
        return {key for key, box in self.checks.items() if box.isChecked() and box.isEnabled()}


class KeysDialog(QDialog):
    """API keys in the QGIS authentication database (ADR-0004). Keys are never shown.
    Syke (0.15.4): a key for each environment and the environment that the validation uses."""

    SERVICES = [
        ("claude", "Claude (Anthropic)"),
        ("mistral", "Mistral"),
        ("syke", "Syke Ryhti, testiympäristö"),
        ("syke_prod", "Syke Ryhti, tuotantoympäristö"),
    ]
    SYKE_ENVS = {"syke": "test", "syke_prod": "prod"}

    def __init__(self, parent=None):
        from kaavamaaraysavustaja.validation import syke_public_api

        super().__init__(parent)
        self.setWindowTitle("Kaavamääräysavustaja – API-avaimet")
        layout = QVBoxLayout(self)
        note = QLabel(
            "Avaimet tallennetaan QGISin salattuun tunnistetietovarastoon (pääsalasana). Niitä ei "
            "kirjoiteta projektiin, muunnokseen eikä lokiin. Kehityksessä käytetään ympäristömuuttujaa, "
            "jos varastossa ei ole avainta."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        grid = QGridLayout()
        self.status: dict[str, QLabel] = {}
        self.fields: dict[str, QLineEdit] = {}
        self.test_buttons: dict[str, QPushButton] = {}
        for row, (service, title) in enumerate(self.SERVICES):
            grid.addWidget(QLabel(f"<b>{title}</b>"), row, 0)
            status = QLabel()
            self.status[service] = status
            grid.addWidget(status, row, 1)
            field = QLineEdit()
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setPlaceholderText("uusi avain")
            field.setMinimumWidth(200)  # four rows and long states squeezed it (0.15.4)
            self.fields[service] = field
            grid.addWidget(field, row, 2)
            save = QPushButton("Tallenna")
            save.clicked.connect(lambda _=False, s=service: self.save(s))
            grid.addWidget(save, row, 3)
            remove = QPushButton("Poista")
            remove.clicked.connect(lambda _=False, s=service: self.remove(s))
            grid.addWidget(remove, row, 4)
            env = self.SYKE_ENVS.get(service)
            if env:  # 0.15.3: does Syke accept the key (an empty request, no plan)
                button = QPushButton("Testaa")
                button.setToolTip(
                    f"Kysyy Syken {syke_public_api.environment_name(env)}ltä, hyväksyykö se tallennetun "
                    "avaimen. Kaavaa ei lähetetä."
                )
                button.clicked.connect(lambda _=False, e=env: self.test_syke(e))
                self.test_buttons[env] = button
                grid.addWidget(button, row, 5)
        layout.addLayout(grid)
        # 0.15.4 (T-59): the environment of Syke's validation; each has its own developer portal
        choice = QFormLayout()
        self.syke_env = QComboBox()
        for env in ("test", "prod"):
            self.syke_env.addItem(syke_public_api.environment_name(env).capitalize(), env)
        self.syke_env.setCurrentIndex(max(0, self.syke_env.findData(auth.syke_environment())))
        self.syke_env.setToolTip(
            "Kumpaa Syken ympäristöä Ryhti-validointi käyttää (Tarkista Sykellä, Validoi myös Sykellä, "
            "pohjien ja määräysryhmien Syke-validointi). Kummallakin ympäristöllä on oma "
            f"kehittäjäportaali ja omat avaimet: testi {syke_public_api.PORTALS['test']}, "
            f"tuotanto {syke_public_api.PORTALS['prod']}."
        )
        self.syke_env.currentIndexChanged.connect(self.choose_syke_env)
        choice.addRow("Syken validoinnissa käytetään", self.syke_env)
        layout.addLayout(choice)
        portals = QLabel(
            "Avaimet saa Syken kehittäjäportaalista: testiympäristö "
            f'<a href="{syke_public_api.PORTALS["test"]}">{syke_public_api.PORTALS["test"]}</a>, '
            f'tuotantoympäristö <a href="{syke_public_api.PORTALS["prod"]}">'
            f"{syke_public_api.PORTALS['prod']}</a>. Toisen ympäristön avain ei käy."
        )
        portals.setWordWrap(True)
        portals.setOpenExternalLinks(True)
        layout.addWidget(portals)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.refresh()

    @staticmethod
    def describe(service: str) -> str:
        if auth.stored_authcfg_id(service):
            return "tallennettu tunnistetietovarastoon"
        if os.environ.get(auth.KEYS[service].env_var):
            return f"ympäristömuuttuja {auth.KEYS[service].env_var} (kehitys)"
        return "puuttuu"

    def refresh(self) -> None:
        chosen = auth.syke_environment()
        for service, label in self.status.items():
            text = self.describe(service)
            if self.SYKE_ENVS.get(service) == chosen:
                text += " – käytössä"
            label.setText(text)

    def choose_syke_env(self, *_args) -> None:
        auth.set_syke_environment(self.syke_env.currentData() or "test")
        self.refresh()

    def save(self, service: str) -> None:
        from kaavamaaraysavustaja.validation import syke_public_api

        value = syke_public_api.clean_key(self.fields[service].text())  # no spaces or invisible characters
        if not value:
            return
        try:
            auth.store_api_key(service, value)
        except auth.AuthError as error:
            QMessageBox.warning(self, "API-avaimet", str(error))
            return
        finally:
            self.fields[service].clear()
            self.refresh()
        syke = service in self.SYKE_ENVS
        note = syke_public_api.key_note(value) if syke else ""
        self.notice(f"Avain tallennettu.{' ' + note if note else ''}" + (" Paina Testaa." if syke else ""))

    def notice(self, text: str) -> None:
        """A message box (the smoke test replaces it)."""
        QMessageBox.information(self, "API-avaimet", text)

    def test_syke(self, env: str | None = None) -> tuple[bool, str]:
        """Does Syke's environment ``env`` (the chosen one by default) accept its key?"""
        from qgis.PyQt.QtWidgets import QApplication

        from kaavamaaraysavustaja.validation import syke_public_api

        try:
            key, env, origin = auth.syke_key(env)
        except auth.AuthError as error:
            self.notice(str(error))
            return False, str(error)
        where = syke_public_api.environment_name(env)
        if not key:
            self.notice(f"Syken {where}n API-avain puuttuu: kirjoita se kenttään ja paina Tallenna.")
            return False, "puuttuu"
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            accepted, text = syke_public_api.check_key(key, env=env)
        finally:
            QApplication.restoreOverrideCursor()
        note = syke_public_api.key_note(syke_public_api.clean_key(key))
        message = f"Syken {where}: {text} Avain luettiin {origin}." + (
            f" {note}" if note and not accepted else ""
        )
        if accepted and env != auth.syke_environment():
            message += (
                " Validointi käyttää nyt toista ympäristöä: vaihda se kohdassa Syken validoinnissa käytetään."
            )
        self.notice(message)
        return accepted, message

    def remove(self, service: str) -> None:
        try:
            auth.remove_api_key(service)
        except auth.AuthError as error:
            QMessageBox.warning(self, "API-avaimet", str(error))
        self.refresh()


POLICY_INTRO = (
    "Linjaukset ovat tulkintaperiaatteita, joita avustaja noudattaa muunnoksessa, esimerkiksi "
    "säilytetäänkö lähteen kirjaintunnus. Tässä valitut ovat oletuksia kaikille paneeleille "
    "(Tekstimuunnos, Teemaprojekti, Kaavan kokoaminen). Avatun projektin omat valinnat säilyvät. "
    "Lukittu 🔒 linjaus on Tampereen päätös, eikä sitä voi muuttaa."
)


LLM_INTRO = (
    "Kielimalli on valinnainen ja maksullinen, ja sitä käytetään vain paneelissa Tekstimuunnos. "
    "Kustannusarvio vahvistetaan ennen jokaista lähetystä. Valintaa ei muisteta: QGISin käynnistyksen ja "
    "Resetoi lomake -toiminnon jälkeen on aina Ei kielimallia."
)


class SettingsDialog(QDialog):
    """*Asetukset…* (ADR-0034, earlier Linjaukset): the tab *Linjaukset* has the default policy
    choices of every panel (``perus`` shown, ``lisa`` behind *Lisää*, ``piilo`` not at all), the tab
    *Kielimalli* the language model of Tekstimuunnos (``llm``: ``session.LlmSettings``)."""

    def __init__(self, options: list, defaults: dict[str, str], llm, parent=None):
        super().__init__(parent)
        from kaavamaaraysavustaja.core import workflow
        from kaavamaaraysavustaja.plugin.review_panel import _capital, _e, _narrow, _wrapped

        self._capital, self._e, self._narrow, self._wrapped = _capital, _e, _narrow, _wrapped
        self.setWindowTitle("Kaavamääräysavustaja – Asetukset")
        self.options = options
        self.boxes: dict[str, QComboBox] = {}
        self.effects: dict[str, QLabel] = {}
        window = QVBoxLayout(self)
        self.tabs = QTabWidget()
        window.addWidget(self.tabs, 1)
        policies = QWidget()
        outer = QVBoxLayout(policies)
        self.tabs.addTab(policies, "Linjaukset")
        self.tabs.addTab(self._llm_tab(llm), "Kielimalli")
        outer.addWidget(_wrapped(_e(POLICY_INTRO)))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        layout = QVBoxLayout(inner)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)
        for option in workflow.shown_policies(options, "perus"):
            layout.addWidget(self._row(option, defaults))
        more = workflow.shown_policies(options, "lisa")
        self.more_toggle = QToolButton()
        self.more_toggle.setCheckable(True)
        self.more_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.more_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.more_toggle.setStyleSheet("QToolButton { border: none; font-weight: bold; }")
        self.more_toggle.setText(f"Lisää ({len(more)})")
        self.more_toggle.setToolTip("Harvemmin tarvittavat linjaukset.")
        self.more_toggle.toggled.connect(self._toggle_more)
        self.more_toggle.setVisible(bool(more))
        layout.addWidget(self.more_toggle)
        self.more_body = QWidget()
        body = QVBoxLayout(self.more_body)
        body.setContentsMargins(0, 0, 0, 0)
        for option in more:
            body.addWidget(self._row(option, defaults))
        self.more_body.setVisible(False)
        layout.addWidget(self.more_body)
        layout.addStretch(1)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.reset_button = QPushButton("Palauta suositukset")
        self.reset_button.clicked.connect(self.recommend)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.reset_button)
        outer.addLayout(row)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        window.addWidget(buttons)
        self.resize(560, 640)

    def _llm_tab(self, llm) -> QWidget:
        from kaavamaaraysavustaja.core import workflow

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(self._wrapped(self._e(LLM_INTRO)))
        form = QFormLayout()
        self.llm = QComboBox()
        for value, text in workflow.LLM_CHOICES:
            self.llm.addItem(text, value)
        self.llm.setCurrentIndex(max(0, self.llm.findData(llm.provider)))
        form.addRow("Kielimalli", self.llm)
        self.budget = QDoubleSpinBox()
        self.budget.setRange(0.01, 100.0)
        self.budget.setDecimals(2)
        self.budget.setSuffix(" $")
        self.budget.setValue(llm.budget)
        form.addRow("Budjettiraja ajoa kohden", self.budget)
        layout.addLayout(form)
        self.show_content = QCheckBox("Näytä lähetettävä sisältö ennen lähetystä")
        self.show_content.setChecked(llm.show_content)
        layout.addWidget(self.show_content)
        row = QHBoxLayout()
        self.keys_button = QPushButton("API-avaimet…")
        self.keys_button.setToolTip("Kielimallien ja Syken avaimet. Ne tallennetaan heti omassa ikkunassaan.")
        self.keys_button.clicked.connect(self.open_keys)
        row.addWidget(self.keys_button)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addStretch(1)
        return page

    def open_keys(self) -> None:
        KeysDialog(self).exec()

    def store_llm(self, llm) -> None:
        """The choices of the tab *Kielimalli* to ``llm`` (*OK*)."""
        llm.provider = self.llm.currentData()
        llm.budget = self.budget.value()
        llm.show_content = self.show_content.isChecked()
        llm.store()

    def _row(self, option, defaults: dict[str, str]) -> QWidget:
        _e, _wrapped = self._e, self._wrapped
        row = QWidget()
        layout = QVBoxLayout(row)
        layout.setContentsMargins(0, 6, 0, 0)
        title = QLabel(f"<b>{_e(option.title)}</b>" + (" 🔒" if option.locked else ""))
        title.setToolTip(option.question)
        layout.addWidget(title)
        if option.explanation:
            layout.addWidget(_wrapped(_e(option.explanation)))
        combo = self._narrow(QComboBox())
        for value in option.options:
            combo.addItem(
                self._capital(option.label(value)) + (" (suositus)" if value == option.default else ""), value
            )
            combo.setItemData(combo.count() - 1, option.effect(value), Qt.ItemDataRole.ToolTipRole)
        combo.setCurrentIndex(max(0, combo.findData(defaults.get(option.id, option.default))))
        combo.setEnabled(option.changeable)
        layout.addWidget(combo)
        effect = _wrapped()
        layout.addWidget(effect)
        if option.locked:
            layout.addWidget(_wrapped("🔒 " + _e(option.lock_reason)))
        self.boxes[option.id] = combo
        self.effects[option.id] = effect
        combo.currentIndexChanged.connect(lambda _=0, o=option: self._show_effect(o))
        self._show_effect(option)
        return row

    def _show_effect(self, option) -> None:
        value = self.boxes[option.id].currentData()
        self.effects[option.id].setText(f"<i>Vaikutus:</i> {self._e(option.effect(value))}")

    def _toggle_more(self, checked: bool) -> None:
        self.more_toggle.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)
        self.more_body.setVisible(checked)

    def recommend(self) -> None:
        """*Palauta suositukset*: every shown policy to its recommended option."""
        for option in self.options:
            box = self.boxes.get(option.id)
            if box is not None:
                box.setCurrentIndex(max(0, box.findData(option.default)))

    def chosen(self, defaults: dict[str, str]) -> dict[str, str]:
        """The new defaults: the shown choices, the hidden policies as they were."""
        out = dict(defaults)
        for policy_id, box in self.boxes.items():
            out[policy_id] = box.currentData()
        return out
