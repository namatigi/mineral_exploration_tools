"""Add a mining licence in zamex Desktop: type or paste its corner coordinates as they appear on the licence, or
choose a boundary file. A live preview says what was understood (corners, area, cadastre units, whether the
corners sit on the 6-second cadastre grid) before anything is saved."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from zamex import licences
from zamex.app import theme
from zamex.geosoft import ZAMBIA_CRS

#: how the corners are written: datum or projection → label
DATUMS = {licences.ARC_1950: "Arc 1950 latitude/longitude (as on the licence and in the cadastre)",
          licences.WGS_84: "WGS 84 latitude/longitude (GPS)",
          **{k: v for k, v in ZAMBIA_CRS.items() if "UTM" in v}}
EXAMPLE = ("Paste or type the corners, one per line, for example:\n"
           "1  12°24'36\"S  27°51'00\"E\n2  12°24'36\"S  27°54'00\"E\n3  12°27'00\"S  27°54'00\"E\n"
           "4  12°27'00\"S  27°51'00\"E\n\nAlso fine: 12 24 36 S 27 51 00 E, or decimal degrees (-12.41, 27.85).")


class LicenceDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add a mining licence")
        self.setMinimumWidth(560)
        self.result_gdf = None
        self.notes: list[str] = []
        lay = QVBoxLayout(self)

        form = QFormLayout()
        self.number = QLineEdit()
        self.number.setPlaceholderText("as on the licence, e.g. 22270-HQ-LEL")
        self.type = QComboBox()
        self.type.setEditable(True)
        self.type.addItems(licences.TYPES)
        self.holder = QLineEdit()
        self.holder.setPlaceholderText("optional")
        expiry = QHBoxLayout()
        self.has_expiry = QCheckBox("Expires on")
        self.expires = QDateEdit(QDate.currentDate().addYears(4))
        self.expires.setCalendarPopup(True)
        self.expires.setDisplayFormat("yyyy-MM-dd")
        self.expires.setEnabled(False)
        self.has_expiry.toggled.connect(self.expires.setEnabled)
        expiry.addWidget(self.has_expiry)
        expiry.addWidget(self.expires)
        expiry.addStretch(1)
        form.addRow("Licence number", self.number)
        form.addRow("Type", self.type)
        form.addRow("Holder", self.holder)
        form.addRow("", expiry)
        lay.addLayout(form)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._corners_tab(), "Corner coordinates")
        self.tabs.addTab(self._file_tab(), "Boundary file")
        lay.addWidget(self.tabs, 1)
        self.preview = QLabel()
        self.preview.setWordWrap(True)
        lay.addWidget(self.preview)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Add licence")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        for signal in (self.number.textChanged, self.corners.textChanged, self.datum.currentIndexChanged,
                       self.tabs.currentChanged, self.field.currentIndexChanged):
            signal.connect(self.update_preview)
        self.update_preview()

    def _corners_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.corners = QPlainTextEdit()
        self.corners.setPlaceholderText(EXAMPLE)
        lay.addWidget(self.corners, 1)
        row = QHBoxLayout()
        row.addWidget(QLabel("Written in"))
        self.datum = QComboBox()
        for code, label in DATUMS.items():
            self.datum.addItem(label, code)
        row.addWidget(self.datum, 1)
        lay.addLayout(row)
        return w

    def _file_tab(self) -> QWidget:
        w = QWidget()
        lay = QFormLayout(w)
        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setReadOnly(True)
        self.path.setPlaceholderText("GeoPackage, shapefile, KML or GeoJSON")
        browse = QPushButton("Choose…")
        browse.clicked.connect(self.choose_file)
        row.addWidget(self.path, 1)
        row.addWidget(browse)
        lay.addRow("File", row)
        self.field = QComboBox()
        self.field.setToolTip("The column with the licence numbers")
        lay.addRow("Licence numbers in", self.field)
        lay.addRow(QLabel("Each polygon in the file is one licence. With a single licence, the number, type, "
                          "holder and expiry above replace what the file says."))
        return w

    def choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Licence boundaries", str(Path.home()),
                                              "Boundary files (*.gpkg *.shp *.kml *.geojson *.json);;All files (*)")
        if path:
            self.set_file(path)

    def set_file(self, path: str) -> None:
        import geopandas as gpd

        self.path.setText(path)
        self.field.blockSignals(True)
        self.field.clear()
        try:
            cols = [c for c in gpd.read_file(path, rows=1).columns if c != "geometry"]
        except Exception:  # noqa: BLE001 - the preview says what is wrong
            cols = []
        guess = licences._column(pd.DataFrame(columns=cols), "licence")
        self.field.addItem("(none: number them)", "")
        for c in cols:
            self.field.addItem(c, c)
        if guess:
            self.field.setCurrentIndex(cols.index(guess) + 1)
        self.field.blockSignals(False)
        self.update_preview()

    # ---- what the dialog would add
    def _form(self) -> dict:
        return {"licence": self.number.text().strip(), "holder": self.holder.text().strip(),
                "type": self.type.currentText().strip(),
                "expires": self.expires.date().toString("yyyy-MM-dd") if self.has_expiry.isChecked() else ""}

    def build(self):
        """(licences, notes) from what has been entered; raises LicenceError with a plain message."""
        f = self._form()
        if self.tabs.currentIndex() == 0:
            if not self.corners.toPlainText().strip():
                raise licences.LicenceError("type or paste the corner coordinates")
            if not f["licence"]:
                raise licences.LicenceError("give the licence number")
            return licences.from_corners(self.corners.toPlainText(), self.datum.currentData(), **f)
        if not self.path.text():
            raise licences.LicenceError("choose a boundary file")
        gdf = licences.read_file(self.path.text(), field=self.field.currentData() or None)
        if len(gdf) == 1:
            for k, v in f.items():
                if v and not (k == "type" and gdf.at[0, "type"] and v == licences.TYPES[0]):
                    gdf.at[0, k] = v
        return gdf, []

    def update_preview(self) -> None:
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        try:
            gdf, notes = self.build()
            d = licences.describe(gdf)
            area = d["area_ha"].sum()
            corners = ""
            if self.tabs.currentIndex() == 0:
                n = len(gdf.geometry.iloc[0].exterior.coords) - 1
                corners = f"{n} corners · "
            names = ", ".join(d["licence"]) if len(d) <= 4 else f"{len(d)} licences"
            text = (f"<span style='color:{theme.OK}'>✓</span> <b>{names}</b>: {corners}{area:,.0f} ha, "
                    f"{int(d['cadastre_units'].sum()):,} cadastre units")
            text += "".join(f"<br><span style='color:{theme.WARN if 'not on' in n else theme.MUTED}'>{n}</span>"
                            for n in notes)
            self.preview.setText(text)
            self.result_gdf, self.notes = gdf, notes
            ok.setEnabled(True)
        except Exception as e:  # noqa: BLE001 - shown to the user as the reason it can't be added yet
            msg = str(e) if isinstance(e, (licences.LicenceError, FileNotFoundError)) else f"can't read this: {e}"
            self.preview.setText(f"<span style='color:{theme.MUTED}'>{msg[:1].upper() + msg[1:]}</span>")
            self.result_gdf = None
            ok.setEnabled(False)
