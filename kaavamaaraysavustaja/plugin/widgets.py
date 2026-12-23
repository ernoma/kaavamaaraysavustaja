"""Labels of the panels (ADR-0032 part D, K-1 a): help texts are in the panel's normal font, in a
dimmer colour. ``<dim>…</dim>`` marks them in the texts of ``plugin/``; it is no HTML element, so a
text shown without :func:`dim` is in the normal colour, never small."""

from __future__ import annotations

import html

from qgis.gui import QgsCollapsibleGroupBox
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor, QPalette
from qgis.PyQt.QtWidgets import QApplication, QLabel, QTextBrowser, QWidget

DIM_SHARE = 0.65  # of the text colour; the rest is the background


def dim_colour() -> str:
    """Between the text and the background, so it follows QGIS's light and dark themes."""
    palette = QApplication.palette()
    text = palette.color(QPalette.ColorRole.WindowText)
    back = palette.color(QPalette.ColorRole.Window)

    def mix(a: int, b: int) -> int:
        return round(DIM_SHARE * a + (1 - DIM_SHARE) * b)

    return QColor(
        mix(text.red(), back.red()), mix(text.green(), back.green()), mix(text.blue(), back.blue())
    ).name()


def dim(text: str) -> str:
    """``<dim>`` and the core's ``<small>`` as dimmer text of the normal size."""
    span = f'<span style="color:{dim_colour()}">'
    for tag in ("dim", "small"):
        text = text.replace(f"<{tag}>", span).replace(f"</{tag}>", "</span>")
    return text


class DimLabel(QLabel):
    """A wrapped label whose texts may have ``<dim>``."""

    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setWordWrap(True)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 (Qt API name)
        super().setText(dim(text))


class DimBrowser(QTextBrowser):
    """A text view of the core's HTML: its ``<small>`` is dimmer, not smaller."""

    def setHtml(self, text: str) -> None:  # noqa: N802 (Qt API name)
        super().setHtml(dim(text))


TITLE_MARGIN = 40  # the arrow and the frame of the group box


class TitledBox(QgsCollapsibleGroupBox):
    """A collapsible part whose title is fitted to the width of the panel (ADR-0036): a long title
    neither widens the narrow panel nor is cut. ``make_title(fits)`` gives the title."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setSaveCollapsedState(False)  # open when the panel opens
        self.setSaveCheckedState(False)
        self._make_title = None

    def set_title(self, make_title) -> None:
        self._make_title = make_title
        self._fit()

    def _fit(self) -> None:
        if self._make_title is None:
            return
        room = self.width() - TITLE_MARGIN
        title = self._make_title(lambda text: self.fontMetrics().horizontalAdvance(text) <= room)
        if title != self.title():
            self.setTitle(title)

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt API name)
        super().resizeEvent(event)
        self._fit()

    def minimumSizeHint(self) -> QSize:  # noqa: N802 (Qt API name)
        hint = super().minimumSizeHint()
        layout = self.layout()
        width = layout.minimumSize().width() if layout is not None and not self.isCollapsed() else 0
        return QSize(min(hint.width(), max(width, 120)), hint.height())


def wrapped(text: str = "") -> DimLabel:
    return DimLabel(text)


def help_label(short: str, full: str) -> DimLabel:
    """A short help text; the whole text is in the tip (ⓘ)."""
    label = DimLabel(f"<dim>{html.escape(short)} ⓘ</dim>")
    label.setToolTip(full)
    return label
