"""Reusable pieces: background jobs with live output, a pandas table, a scaling image view, card panels."""

from __future__ import annotations

import contextlib
import io
import math
import traceback
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QRectF, QSize, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from zamex import progress
from zamex.app import theme


class _Stream(io.TextIOBase):
    def __init__(self, emit):
        self._emit = emit

    def write(self, s):
        if s:
            self._emit(s)
        return len(s)

    def flush(self):
        pass


class Job(QThread):
    """Run a Python callable in the background; stream its printed output and its progress (zamex.progress).
    ``cancel()`` asks it to stop at its next checkpoint; it then finishes with the error ``Job.CANCELLED``."""

    CANCELLED = "cancelled"
    output = Signal(str)
    progressed = Signal(float, str)  # share done (0–1), and where it is
    finished_with = Signal(object, object)  # result, error text (None if ok)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs
        self.progress = progress.Progress(self.progressed.emit)

    def cancel(self) -> None:
        self.progress.cancel()

    def run(self):
        stream = _Stream(self.output.emit)
        result, error = None, None
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream), warnings.catch_warnings(), \
                progress.running(self.progress):
            warnings.simplefilter("ignore")
            try:
                result = self.fn(*self.args, **self.kwargs)
                if isinstance(result, int) and result != 0:
                    error = f"finished with exit code {result}"
            except progress.Cancelled:
                error = Job.CANCELLED
            except SystemExit as e:
                if e.code not in (0, None):
                    error = str(e.code)
            except Exception as e:  # noqa: BLE001
                error = f"{e}\n\n{traceback.format_exc(limit=6)}"
        self.finished_with.emit(result, error)


def run_cli(args: list[str]):
    """Run a `zamex` command-line command in-process (same code, same output)."""
    from zamex.cli import main

    return main(args)


#: Status words in tables, coloured like the design's pills.
STATUS_COLOURS = {"error": theme.BAD, "rejected": theme.BAD, "missing": theme.WARN, "warning": theme.WARN,
                  "flagged": theme.WARN, "found": theme.OK, "new target": "#1d4ed8", "out of date": theme.WARN}


class PandasModel(QAbstractTableModel):
    def __init__(self, df: pd.DataFrame | None = None):
        super().__init__()
        self._df = pd.DataFrame() if df is None else df.reset_index(drop=True)

    def set_frame(self, df: pd.DataFrame | None) -> None:
        self.beginResetModel()
        self._df = pd.DataFrame() if df is None else df.reset_index(drop=True)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self._df)

    def columnCount(self, parent=QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self._df.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        v = self._df.iat[index.row(), index.column()]
        if role == Qt.ItemDataRole.DisplayRole:
            if v is None or (isinstance(v, float) and math.isnan(v)):
                return ""
            if isinstance(v, float):
                return f"{v:,.3f}".rstrip("0").rstrip(".") if abs(v) < 1e6 else f"{v:,.0f}"
            return str(v)
        numeric = isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, (bool, np.bool_))
        if role == Qt.ItemDataRole.TextAlignmentRole and numeric:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.ForegroundRole and isinstance(v, str):
            if v.lower() in STATUS_COLOURS:
                return QColor(STATUS_COLOURS[v.lower()])
            if v[:1] in ("✓", "✖"):  # check results: ✓ 4/4, ✖ 3/4
                return QColor(theme.OK if v[0] == "✓" else theme.BAD)
        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return str(self._df.columns[section]).replace("_", " ")
        return str(section + 1)

    def frame(self) -> pd.DataFrame:
        return self._df


def table(df: pd.DataFrame | None = None) -> QTableView:
    view = QTableView()
    view.setModel(PandasModel(df))
    view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
    view.setSelectionMode(QTableView.SelectionMode.SingleSelection)
    view.setAlternatingRowColors(True)
    view.setShowGrid(False)
    view.verticalHeader().setVisible(False)
    view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    view.horizontalHeader().setStretchLastSection(True)
    return view


def set_table(view: QTableView, df: pd.DataFrame | None) -> None:
    view.model().set_frame(df)


class ImageView(QLabel):
    """Shows an image scaled to fit, keeping its proportions."""

    def __init__(self, placeholder: str = "No image yet"):
        super().__init__(placeholder)
        self._placeholder = placeholder
        self._pix: QPixmap | None = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(320, 240)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setStyleSheet(f"QLabel {{ background: #fafaf9; color: {theme.MUTED}; border: none; }}")

    def set_image(self, path) -> None:
        self.set_pixmap(QPixmap(str(path)) if path and Path(path).exists() else None)

    def set_pixmap(self, pix: QPixmap | None) -> None:
        """Show an image made in memory (None: the placeholder text)."""
        if pix is not None and not pix.isNull():
            self._pix = pix
            self._rescale()
        else:
            self._pix = None
            self.setPixmap(QPixmap())
            self.setText(self._placeholder)

    def resizeEvent(self, e):  # noqa: N802
        super().resizeEvent(e)
        self._rescale()

    def _rescale(self):
        if self._pix is not None and not self._pix.isNull():
            size = self.size() - QSize(6, 6)
            self.setPixmap(self._pix.scaled(size, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))


def open_path(path) -> None:
    """Open a file or folder with the system's default app (Finder, Excel, ...)."""
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class Card(QFrame):
    """A white panel with a small upper-case title and an optional note on the right."""

    def __init__(self, title: str | None, note: str = "", widget: QWidget | None = None, padded: bool = False):
        """``title=None``: no header row (for a card whose content brings its own, such as tabs)."""
        super().__init__()
        self.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        outer.setSpacing(0)
        if title is not None:
            head = QFrame()
            head.setObjectName("cardHead")
            self.head = QHBoxLayout(head)
            self.head.setContentsMargins(11, 7, 10, 7)
            self.head.setSpacing(8)
            self.title = QLabel(title.upper())
            self.title.setObjectName("cardTitle")
            self.note = QLabel(note)
            self.note.setObjectName("cardNote")
            self.head.addWidget(self.title)
            self.head.addStretch(1)
            self.head.addWidget(self.note)
            outer.addWidget(head)
        self.body = QVBoxLayout()
        self.body.setContentsMargins(*((12, 9, 12, 10) if padded else (0, 0, 0, 0)))
        self.body.setSpacing(6)
        outer.addLayout(self.body, 1)
        if widget is not None:
            self.body.addWidget(widget, 1)

    def set_title(self, text: str) -> None:
        self.title.setText(text.upper())


class PassBars(QWidget):
    """QA/QC pass rates as a grid: a row per check, a column per data source, each cell a bar and passed/checked;
    green at 95 % or more, amber from 80 %, red below."""

    ROW, HEAD, LABEL = 24, 18, 96

    def __init__(self):
        super().__init__()
        self.checks: list[str] = []
        self.sources: list[str] = []
        self.cells: dict[tuple[str, str], tuple[int, int]] = {}  # (check, source) → (passed, checked)

    def set_cells(self, cells: dict[tuple[str, str], tuple[int, int]]) -> None:
        self.cells = cells
        self.checks = list(dict.fromkeys(c for c, _ in cells))
        self.sources = list(dict.fromkeys(s for _, s in cells))
        self.setFixedHeight(self.HEAD + max(1, len(self.checks)) * self.ROW + 2)
        self.setVisible(bool(cells))
        self.update()

    @staticmethod
    def colour(passed: int, total: int) -> str:
        rate = passed / total if total else 1.0
        return theme.OK if rate >= 0.95 else theme.WARN if rate >= 0.8 else theme.BAD

    def paintEvent(self, _event):  # noqa: N802
        if not self.sources:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        col_w = (self.width() - self.LABEL) / len(self.sources)
        font = p.font()
        small = QFont(font)
        small.setPixelSize(11)
        p.setFont(small)
        p.setPen(QColor(theme.MUTED))
        for j, source in enumerate(self.sources):
            p.drawText(QRectF(self.LABEL + j * col_w, 0, col_w - 8, self.HEAD), Qt.AlignmentFlag.AlignLeft, source)
        for i, check in enumerate(self.checks):
            y = self.HEAD + i * self.ROW
            p.setFont(font)
            p.setPen(QColor(theme.INK))
            p.drawText(QRectF(0, y, self.LABEL - 6, self.ROW), Qt.AlignmentFlag.AlignVCenter, check)
            for j, source in enumerate(self.sources):
                x = self.LABEL + j * col_w
                if (check, source) not in self.cells:
                    p.setPen(QColor(theme.FAINT))
                    p.drawText(QRectF(x, y, col_w, self.ROW), Qt.AlignmentFlag.AlignVCenter, "–")
                    continue
                passed, total = self.cells[(check, source)]
                colour = QColor(self.colour(passed, total))
                bar_w = max(16.0, col_w - 70)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(theme.LINE_SOFT))
                p.drawRoundedRect(QRectF(x, y + 8, bar_w, 8), 3, 3)
                p.setBrush(colour)
                p.drawRoundedRect(QRectF(x, y + 8, max(2.0, bar_w * (passed / total if total else 0)), 8), 3, 3)
                p.setPen(colour)
                bold = QFont(small)
                bold.setBold(True)
                p.setFont(bold)
                p.drawText(QRectF(x + bar_w + 4, y, col_w - bar_w - 10, self.ROW),
                           Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, f"{passed}/{total}")
        p.end()


class CaptureBars(QWidget):
    """Held-out occurrences in the top 5 / 10 / 20 % of the map, each against what a random map would get."""

    ROWS = (("Top 5 %", "top_5pct", 0.05), ("Top 10 %", "top_10pct", 0.10), ("Top 20 %", "top_20pct", 0.20))

    def __init__(self):
        super().__init__()
        self.values: dict = {}
        self.setFixedHeight(66)
        self.setToolTip("Bar: share of held-out known occurrences inside the best-scored part of the map. "
                        "Black line: what a random map would capture.")

    def set_values(self, capture: dict | None) -> None:
        self.values = capture or {}
        self.setVisible(bool(capture))
        self.update()

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        label_w, value_w, h = 62, 44, 12
        bar_w = max(10, self.width() - label_w - value_w - 12)
        for i, (label, key, random_share) in enumerate(self.ROWS):
            y = 4 + i * 21
            p.setPen(QColor(theme.INK))
            p.drawText(0, y - 2, label_w, h + 4, Qt.AlignmentFlag.AlignVCenter, label)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.LINE_SOFT))
            p.drawRoundedRect(label_w, y, bar_w, h, 3, 3)
            v = self.values.get(key)
            if v is not None:
                p.setBrush(QColor(theme.ACCENT))
                p.drawRoundedRect(label_w, y, max(2.0, bar_w * float(v)), h, 3, 3)
            p.setBrush(QColor(theme.INK))
            p.drawRect(int(label_w + bar_w * random_share) - 1, y - 3, 2, h + 6)
            p.setPen(QColor(theme.INK))
            font = p.font()
            font.setBold(True)
            p.setFont(font)
            p.drawText(label_w + bar_w + 6, y - 2, value_w, h + 4,
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, "–" if v is None else f"{v:.0%}")
            font.setBold(False)
            p.setFont(font)
        p.end()
