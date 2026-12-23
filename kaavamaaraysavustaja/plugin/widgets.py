"""Labels of the panels (ADR-0032 part D, K-1 a): help texts are in the panel's normal font, in a
dimmer colour. ``<dim>…</dim>`` marks them in the texts of ``plugin/``; it is no HTML element, so a
text shown without :func:`dim` is in the normal colour, never small."""

from __future__ import annotations

import html

from qgis.gui import QgsCollapsibleGroupBox
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor, QPalette
from qgis.PyQt.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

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


WIDGET_MAX = 16777215  # Qt's QWIDGETSIZE_MAX: no limit


class SplitterBox(TitledBox):
    """A collapsible part of a vertical splitter (ADR-0037): closed it takes only its title, and the
    parts below get the room; opened it gets its earlier height back."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._open_height = 0
        self.collapsedStateChanged.connect(self._share_room)

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt API name)
        super().resizeEvent(event)
        if not self.isCollapsed() and self.maximumHeight() == WIDGET_MAX:
            self._open_height = self.height()

    def _share_room(self, collapsed: bool) -> None:
        splitter = self.parentWidget()
        self.setMaximumHeight(self.fontMetrics().height() + 12 if collapsed else WIDGET_MAX)
        if collapsed or not isinstance(splitter, QSplitter) or not self._open_height:
            return
        sizes, place = splitter.sizes(), splitter.indexOf(self)
        total = sum(sizes)
        others = total - sizes[place]
        height = min(self._open_height, total - 60)
        if others > 0 and height > sizes[place]:
            left = total - height
            splitter.setSizes(
                [height if n == place else size * left // others for n, size in enumerate(sizes)]
            )


class NextStep(QWidget):
    """The row under a tab that leads to the next step (ADR-0037 K-1 a): always in view, below the
    part that scrolls. ``note`` is a short text with a link on its left."""

    def __init__(self, text: str = "", slot=None, tip: str = ""):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 0, 4, 2)
        self.note = DimLabel()
        self.note.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(self.note, 1)
        self.button = QPushButton()
        layout.addWidget(self.button)
        self.setVisible(False)
        if slot is not None:
            self.lead(text, slot, tip)

    def lead(self, text: str, slot, tip: str = "") -> None:
        self.button.setText(text)
        self.button.setToolTip(tip)
        self.button.clicked.connect(lambda: slot())
        self.setVisible(True)


def with_next(content: QWidget, row: NextStep) -> QWidget:
    """``content`` (it scrolls by itself) and the row of the next step under it."""
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(2)
    layout.addWidget(content, 1)
    layout.addWidget(row)
    return page


def wrapped(text: str = "") -> DimLabel:
    return DimLabel(text)


def help_label(short: str, full: str) -> DimLabel:
    """A short help text; the whole text is in the tip (ⓘ)."""
    label = DimLabel(f"<dim>{html.escape(short)} ⓘ</dim>")
    label.setToolTip(full)
    return label
