"""Reusable pieces: background jobs with live output, a pandas table, a scaling image view."""

from __future__ import annotations

import contextlib
import io
import math
import traceback
import warnings
from pathlib import Path

import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import QHeaderView, QLabel, QSizePolicy, QTableView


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
    """Run a Python callable in the background; stream its printed output."""

    output = Signal(str)
    finished_with = Signal(object, object)  # result, error text (None if ok)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs

    def run(self):
        stream = _Stream(self.output.emit)
        result, error = None, None
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                result = self.fn(*self.args, **self.kwargs)
                if isinstance(result, int) and result != 0:
                    error = f"finished with exit code {result}"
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
        if role == Qt.ItemDataRole.TextAlignmentRole and isinstance(v, (int, float)) and not isinstance(v, bool):
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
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
        self.setStyleSheet("QLabel { background: #f4f4f4; color: #777; border: 1px solid #ddd; }")

    def set_image(self, path) -> None:
        if path and Path(path).exists():
            self._pix = QPixmap(str(path))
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
