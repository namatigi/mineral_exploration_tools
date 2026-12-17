"""The pages of zamex Desktop. Each page explains its step, offers buttons
that run the same code as the `zamex` command line, and shows the results
read back from the project's output files."""

from __future__ import annotations

import functools
import importlib.util
import json
import re
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFontDatabase, QGuiApplication, QImage, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTableView,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from zamex import geosoft, licences, progress
from zamex.app import project as proj
from zamex.app import plancheck, status, theme
from zamex.app.resources import access_hint, default_projects_dir, gcs_binary
from zamex.app.coverage import coverage
from zamex.app.licencedialog import LicenceDialog
from zamex.app.mapview import MapView, map_data
from zamex.app.sitemap import PROBLEM_COLOURS, STATUS_COLOURS, SiteMap, site_data
from zamex.app.status import S2_INDICES
from zamex.model.explain import describe, drivers
from zamex.model.history import describe_changes, read_runs
from zamex.app.widgets import Card, CaptureBars, ImageView, PassBars, open_path, run_cli, set_table, table


def _read_csv(path) -> pd.DataFrame | None:
    return pd.read_csv(path) if path and Path(path).exists() else None


def _read_layer(path, layer, columns=None) -> pd.DataFrame | None:
    if not Path(path).exists():
        return None
    import geopandas as gpd

    df = pd.DataFrame(gpd.read_file(path, layer=layer).drop(columns="geometry"))
    return df[[c for c in columns if c in df.columns]] if columns else df


def _licence_words(cfg, targets_path) -> dict[str, str]:
    """Each target's licence cover in a few words ("22270-HQ-LEL", "60% in …", "outside"); empty when the
    project has no licences or they can't be read (the Project page says why)."""
    import geopandas as gpd

    try:
        lic = licences.load(cfg)
        if lic is None:
            return {}
        cover = licences.target_cover(gpd.read_file(targets_path, layer="targets"), lic)
    except Exception:  # noqa: BLE001
        return {}
    return {r.target_id: licences.status(r.licence, r.in_licence_pct, short=True) for r in cover.itertuples()}


S2_FOLDER = "data/raw/satellite"  # where `zamex s2-indices` writes them by default


def earth_engine_available() -> bool:
    """The Earth Engine library is optional: `pip install '.[gee]'`; the installers leave it out."""
    return importlib.util.find_spec("ee") is not None


def compute_s2_indices(cfg_path, tif) -> None:
    """`zamex s2-indices`, then add the index grids to the project's data layers (the CLI leaves that to you)."""
    from zamex.config import Config
    from zamex.satellite.indices import indices_from_geotiff, write_indices

    cfg = Config.load(cfg_path)
    grid = cfg.grid()
    paths = write_indices(indices_from_geotiff(tif, grid), grid, cfg.resolve(S2_FOLDER))
    names = proj.register_rasters(cfg_path, paths, source=f"Sentinel-2 indices from {Path(tif).name}",
                                  licence="Copernicus open licence")
    print(f"Wrote {', '.join(names)} on the {cfg.resolution_m:g} m grid and added them to the data layers.")
    print("Next: '1 · Load data' on the Prospectivity page, then build features and train.")


class Page(QWidget):
    title = ""
    intro = ""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(20, 14, 20, 12)
        self.layout_.setSpacing(8)
        head = QLabel(self.title)
        head.setObjectName("pageTitle")
        self.layout_.addWidget(head)
        if self.intro:
            intro = QLabel(self.intro)
            intro.setObjectName("pageIntro")
            intro.setWordWrap(True)
            self.layout_.addWidget(intro)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(7)
        self.layout_.addLayout(self.actions)

    def add_action(self, text: str, slot, needs_project: bool = True, tip: str = "",
                   primary: bool = False) -> QPushButton:
        b = self.win.button(text, slot, needs_project)
        if tip:
            b.setToolTip(tip)
        if primary:
            b.setProperty("primary", True)  # the page's main action: copper, see theme.STYLE
        self.actions.addWidget(b)
        return b

    def finish_actions(self):
        self.actions.addStretch(1)

    def cfg(self):
        return self.win.config()

    def refresh(self):
        pass


# ---------------------------------------------------------------------------------------------
STATE_TEXT = {status.DONE: ("✓ done", "OK"), status.ATTENTION: ("● look at this", "WARN"),
              status.STARTED: ("◐ in progress", "MUTED"), status.TODO: ("○ not started", "MUTED")}
STATE_BAR = {status.DONE: "#16a34a", status.ATTENTION: "#d97706", status.STARTED: "#d6d3d1", status.TODO: "#e7e5e4"}


class StepCard(QFrame):
    """One step on the Start page: where it stands, one or two facts, and a click opens its page."""

    def __init__(self, name: str, open_page):
        super().__init__()
        self.setObjectName("stepCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._open = open_page
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(3)
        top = QHBoxLayout()
        title = QLabel(name)
        title.setStyleSheet("font-weight: 700; font-size: 13px;")
        self.state = QLabel()
        top.addWidget(title)
        top.addStretch(1)
        top.addWidget(self.state)
        lay.addLayout(top)
        self.lines = QLabel()
        self.lines.setStyleSheet(f"color: {theme.TEXT};")
        lay.addWidget(self.lines)
        link = QLabel("Open →")
        link.setStyleSheet(f"color: {theme.ACCENT};")
        lay.addWidget(link)
        lay.addStretch(1)

    def set_status(self, st) -> None:
        text, colour = STATE_TEXT[st.state]
        self.state.setText(text)
        self.state.setStyleSheet(f"color: {getattr(theme, colour)}; font-size: 11px; font-weight: 600;")
        self.lines.setText("<br>".join(st.lines))
        self.setStyleSheet(f"QFrame#stepCard {{ border-top: 3px solid {STATE_BAR[st.state]}; }}")

    def mousePressEvent(self, e):  # noqa: N802
        self._open()
        super().mousePressEvent(e)


class StartPage(Page):
    title = "zamex Desktop"
    intro = ("Mineral exploration for Zambia: learn from geological, geophysical and satellite data, find targets, "
             "plan drone surveys and soil sampling, and bring field and laboratory results back into the model. "
             "Start with the demo (synthetic data) to see every step, or create a project for your own data.")

    def __init__(self, win):
        super().__init__(win)
        self.add_action("Run the demo", self.run_demo, needs_project=False,
                        tip="Creates a synthetic Copperbelt-style project and runs the whole stage-1 pipeline (2–3 min)")
        self.add_action("New project…", win.new_project, needs_project=False)
        self.add_action("Open project…", win.open_project, needs_project=False)
        self.finish_actions()

        body = QHBoxLayout()
        body.setSpacing(14)
        left = QVBoxLayout()
        left.setSpacing(10)
        self.where = QLabel()
        self.where.setObjectName("cardTitle")
        left.addWidget(self.where)
        self.grid_box = QWidget()
        grid = QGridLayout(self.grid_box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        self.step_cards = {}
        for i, name in enumerate(status.STEPS):
            self.step_cards[name] = StepCard(name, lambda n=name: self.win.show_page(n))
            grid.addWidget(self.step_cards[name], i // 3, i % 3)
        left.addWidget(self.grid_box)
        self.callout = QFrame()
        self.callout.setObjectName("callout")
        cl = QHBoxLayout(self.callout)
        cl.setContentsMargins(14, 10, 12, 10)
        arrow = QLabel("→")
        arrow.setStyleSheet(f"font-size: 20px; color: {theme.ACCENT};")
        self.next_text = QLabel()
        self.next_text.setWordWrap(True)
        self.next_text.setTextFormat(Qt.TextFormat.RichText)
        self.next_button = QPushButton()
        self.next_button.setProperty("primary", True)
        self.next_button.clicked.connect(lambda: self._next and self.win.show_page(self._next))
        self._next: str | None = None
        cl.addWidget(arrow)
        cl.addWidget(self.next_text, 1)
        cl.addWidget(self.next_button)
        left.addWidget(self.callout)
        steps = QLabel(
            "<ol style='margin-left:-20px'>"
            "<li><b>Project &amp; data</b>: set the study area and add your maps, geophysics grids and occurrence "
            "list; compute Sentinel-2 alteration indices.</li>"
            "<li><b>Prospectivity</b>: load the data, build features and train the model; see the map and ranked "
            "targets.</li>"
            "<li><b>Drone survey</b>: flight plans over the best targets, checked for safety.</li>"
            "<li><b>Drone data</b>: import the flight logs and grid what the drone's sensor measured.</li>"
            "<li><b>Field sampling</b>: soil-sampling plan, phone forms (ODK/Kobo, QField) and an offline basemap; "
            "import what the crews collect.</li>"
            "<li><b>Geochemistry</b>: import portable-XRF and lab results, calibrate, check QA/QC and map soil "
            "anomalies, which then improve the model.</li></ol>")
        steps.setWordWrap(True)
        steps.setTextFormat(Qt.TextFormat.RichText)
        self.how = Card("How it works", widget=steps, padded=True)
        left.addWidget(self.how)
        left.addStretch(1)
        body.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(10)
        self.recent = QListWidget()
        self.recent.itemDoubleClicked.connect(
            lambda item: win.set_project(Path(item.data(Qt.ItemDataRole.UserRole))))
        right.addWidget(Card("Recent projects", "double-click to open", self.recent), 1)
        comp = Card("Components", padded=True)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(5)
        self.component_values = {}
        for i, name in enumerate(("zamex-gcs (ground control)", "Earth Engine library", "XGBoost")):
            grid.addWidget(QLabel(name), i, 0)
            self.component_values[name] = QLabel()
            grid.addWidget(self.component_values[name], i, 1, Qt.AlignmentFlag.AlignRight)
        comp.body.addLayout(grid)
        self.components = QLabel()
        self.components.setObjectName("muted")
        self.components.setWordWrap(True)
        comp.body.addWidget(self.components)
        right.addWidget(comp)
        side = QWidget()
        side.setLayout(right)
        side.setFixedWidth(320)
        body.addWidget(side)
        self.layout_.addLayout(body, 1)

    def run_demo(self):
        folder = default_projects_dir() / "Demo (synthetic)"
        cfg = folder / "config" / proj.CONFIG_NAME
        try:
            if not cfg.exists():
                proj.create_demo_project(folder)
        except OSError as e:
            QMessageBox.warning(self, "Demo", f"Could not create the demo project in {folder}:\n\n{e}\n\n{access_hint()}")
            return
        if not self.win.set_project(cfg):
            return
        self.win.run("Demo: generate synthetic data and run the pipeline", run_cli, ["demo", "-c", str(cfg)],
                     after=lambda _: self.win.show_page("Prospectivity"))

    def refresh(self):
        self.recent.clear()
        recent = self.win.recent_projects()
        for p, name in zip(recent, proj.display_names(recent)):
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, str(p))
            item.setToolTip(str(p))
            self.recent.addItem(item)

        for name, ok, yes, no in (("zamex-gcs (ground control)", gcs_binary() is not None, "available", "not found"),
                                  ("Earth Engine library", earth_engine_available(), "installed", "not installed"),
                                  ("XGBoost", xgboost_available(), "installed", "not installed")):
            label = self.component_values[name]
            label.setText(yes if ok else no)
            label.setStyleSheet(f"color: {theme.OK if ok else theme.MUTED}; font-weight: {600 if ok else 400};")
        self.components.setText(f"Projects folder: {default_projects_dir()}")

        st = self.win.step_status
        for w in (self.where, self.grid_box, self.callout):
            w.setVisible(bool(st))
        self.how.setVisible(not st)
        if not st:
            return
        name = (proj.read_config(self.win.cfg_path).get("project") or {}).get("description") or self.cfg().name
        self.where.setText(f"{name.upper()}: WHERE THINGS STAND")
        for step, card in self.step_cards.items():
            card.set_status(st[step])
        nxt = status.next_step(st)
        self._next = nxt[0] if nxt else None
        if nxt:
            self.next_text.setText(f"<b>Next: {nxt[1]}</b>")
            self.next_button.setText(f"Open {nxt[0]}")
        else:
            self.next_text.setText("<b>Every step has results.</b> After new field or lab results, train the model "
                                   "again on the Prospectivity page.")
        self.next_button.setVisible(bool(nxt))


# ---------------------------------------------------------------------------------------------
class ProjectPage(Page):
    title = "Project & data"
    intro = ("The study area and the data the model learns from. Add files with 'Add data file…': they are copied "
             "into the project. Typical sources: GSD Digital Store maps and occurrence records, the national airborne "
             "survey grids, and Sentinel-2 indices.")
    COMMODITIES = ["Cu", "Co", "Au", "Mn", "Ni", "Zn", "Pb", "Li", "U"]
    CRSS = ["EPSG:32735 (UTM 35S, central/eastern Zambia)", "EPSG:32734 (UTM 34S, western Zambia)",
            "EPSG:32736 (UTM 36S, far east)"]

    def __init__(self, win):
        super().__init__(win)
        self.add_action("Save settings", self.save, tip="Study area and satellite settings")
        self.add_action("Add data file…", self.add_data, primary=True)
        self.add_action("Edit configuration file…", self.edit_config, tip="Advanced: all settings, as YAML")
        self.add_action("Open project folder", lambda: open_path(self.win.project_root()))
        self.finish_actions()

        split = QSplitter(Qt.Orientation.Horizontal)
        area = Card("Study area", padded=True)
        form = QFormLayout()
        area.body.addLayout(form)
        self.name = QLineEdit()
        self.commodity = QComboBox()
        self.commodity.addItems(self.COMMODITIES)
        self.crs = QComboBox()
        self.crs.setEditable(True)
        self.crs.addItems(self.CRSS)
        form.addRow("Project name", self.name)
        form.addRow("Commodity", self.commodity)
        form.addRow("Coordinate system", self.crs)
        self.bbox = []
        for label, lo, hi in (("West (longitude)", 21.0, 34.5), ("South (latitude)", -18.5, -8.0),
                              ("East (longitude)", 21.0, 34.5), ("North (latitude)", -18.5, -8.0)):
            sb = QDoubleSpinBox()
            sb.setRange(lo, hi)
            sb.setDecimals(4)
            sb.setSingleStep(0.05)
            self.bbox.append(sb)
            form.addRow(label, sb)
        self.resolution = QSpinBox()
        self.resolution.setRange(10, 5000)
        self.resolution.setSuffix(" m")
        form.addRow("Grid cell size", self.resolution)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(10)
        ll.addWidget(area)
        ll.addWidget(self._licence_card())
        ll.addWidget(self._satellite_box())
        ll.addStretch(1)
        scroll = QScrollArea()  # on a short screen the column scrolls rather than squashing the forms
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        scroll.setWidget(left)
        scroll.setMinimumWidth(left.minimumSizeHint().width() + scroll.verticalScrollBar().sizeHint().width())
        split.addWidget(scroll)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.layers, self.catalog = table(), table()
        self.data_tabs = QTabWidget()
        self.data_tabs.setDocumentMode(True)
        self.data_tabs.addTab(self.layers, "Data layers")
        self.data_tabs.addTab(self.catalog, "Data hub catalog")
        self.data_tabs.setTabToolTip(1, "What has been loaded into the data hub, and where it came from")
        rl.addWidget(Card(None, widget=self.data_tabs), 1)
        rl.addWidget(self._coverage_card())
        split.addWidget(right)
        split.setSizes([400, 760])
        split.setChildrenCollapsible(False)
        self.layout_.addWidget(split, 1)

    def _licence_card(self) -> Card:
        card = Card("Mining licences", "drone flights and soil sampling stay inside them")
        self.lic_table = table()
        self.lic_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        card.body.addWidget(self.lic_table)
        foot = QVBoxLayout()
        foot.setContentsMargins(12, 4, 12, 10)
        self.lic_note = QLabel()
        self.lic_note.setWordWrap(True)
        self.lic_note.setOpenExternalLinks(True)
        foot.addWidget(self.lic_note)
        row = QHBoxLayout()
        add = self.win.button("Add licence…", self.add_licence)
        add.setToolTip("From the corner coordinates on the licence, or a boundary file")
        self.lic_remove = self.win.button("Remove", self.remove_licence)
        row.addWidget(add)
        row.addWidget(self.lic_remove)
        row.addStretch(1)
        foot.addLayout(row)
        card.body.addLayout(foot)
        return card

    def _refresh_licences(self, cfg) -> None:
        try:
            lic = licences.load(cfg)
        except Exception as e:  # noqa: BLE001 - a broken licence file is reported, not fatal
            set_table(self.lic_table, None)
            self.lic_note.setText(f"<span style='color:{theme.BAD}'>Can't read the licences: {e}</span>")
            self.lic_remove.setEnabled(False)
            return
        if lic is None:
            set_table(self.lic_table, None)
            self.lic_table.hide()
            self.lic_note.setText(
                "Add your licence boundaries so drone surveys and soil sampling stay on your ground, and targets "
                "outside them are flagged. Licences are on the public cadastre map: "
                "<a href='https://portals.landfolio.com/Zambia/'>portals.landfolio.com/Zambia</a>.")
            self.lic_remove.setEnabled(False)
            return
        self.lic_table.show()
        d = licences.describe(lic)
        d["expires"] = [e if not e else e + (" (expired)" if left < 0 else f" ({int(left)} days)" if left <= 365
                                             else "") for e, left in zip(d["expires"], d["days_left"].fillna(1e9))]
        set_table(self.lic_table, d[["licence", "type", "area_ha", "expires"]].rename(
            columns={"area_ha": "area (ha)"}))
        rows = min(len(d), 4)  # as tall as its rows, up to four; more scroll
        self.lic_table.setFixedHeight(self.lic_table.horizontalHeader().sizeHint().height() + 2
                                      + rows * self.lic_table.verticalHeader().defaultSectionSize())
        lines = [f"<span style='color:{theme.BAD if 'expired' in n else theme.WARN}'>{n}</span>"
                 for n in licences.expiry_notes(lic)]
        tpath = cfg.path("outputs") / "targets.gpkg"
        if tpath.exists():
            import geopandas as gpd

            cover = licences.target_cover(gpd.read_file(tpath, layer="targets"), lic)
            out = cover[cover["in_licence_pct"] <= 0]["target_id"].tolist()
            part = cover[(cover["in_licence_pct"] > 0) & (cover["in_licence_pct"] < 99.95)]["target_id"].tolist()
            if out or part:
                lines.append(", ".join(filter(None, [
                    f"{len(out)} target{'s' if len(out) != 1 else ''} outside ({', '.join(out[:6])}"
                    f"{'…' if len(out) > 6 else ''})" if out else "",
                    f"{len(part)} partly inside ({', '.join(part[:6])}{'…' if len(part) > 6 else ''})"
                    if part else ""])) + f" of {len(cover)}.")
            else:
                lines.append(f"All {len(cover)} targets are inside your licences.")
        self.lic_note.setText("<br>".join(lines))
        self.lic_remove.setEnabled(True)

    def add_licence(self) -> None:
        cfg = self.cfg()
        if cfg is None:
            return
        dlg = LicenceDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.result_gdf is None:
            return
        try:
            saved = licences.save(cfg, dlg.result_gdf)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Licence not added", str(e))
            return
        self.win.log(f"Licence {', '.join(dlg.result_gdf['licence'])} added; the project has {len(saved)}. "
                     + " ".join(n[:1].upper() + n[1:] + "." for n in dlg.notes) + "\n")
        self.win.refresh_all()

    def remove_licence(self) -> None:
        cfg = self.cfg()
        rows = self.lic_table.selectionModel().selectedRows() if self.lic_table.selectionModel() else []
        frame = self.lic_table.model().frame()
        if cfg is None or frame is None or not len(frame):
            return
        number = str(frame.iloc[rows[0].row() if rows else 0]["licence"])
        if not rows and len(frame) > 1:
            QMessageBox.information(self, "Remove a licence", "Select the licence to remove first.")
            return
        if QMessageBox.question(self, "Remove a licence",
                                f"Take licence {number} out of the project? Plans made since stay as they are; "
                                "plan again to use the change.") != QMessageBox.StandardButton.Yes:
            return
        try:
            licences.remove(cfg, [number])
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Licence not removed", str(e))
            return
        self.win.log(f"Licence {number} removed.\n")
        self.win.refresh_all()

    def _coverage_card(self) -> Card:
        card = Card("Coverage in the study area", "the model learns only where a layer has data")
        row = QHBoxLayout()
        row.setContentsMargins(10, 8, 10, 10)
        row.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(4)
        self.coverage_map = ImageView("Coverage appears here once data layers are added.")
        self.coverage_map.setMinimumSize(190, 150)
        self.coverage_map.setMaximumWidth(220)
        self.coverage_legend = QLabel()
        self.coverage_legend.setObjectName("cardNote")
        self.coverage_legend.setWordWrap(True)
        left.addWidget(self.coverage_map, 1)
        left.addWidget(self.coverage_legend)
        self.coverage_table = table()
        self.coverage_table.setToolTip("Share of the study area where each layer has data. "
                                       "Click a layer to see where it covers.")
        self.coverage_table.selectionModel().selectionChanged.connect(lambda *_: self._show_coverage())
        row.addLayout(left)
        row.addWidget(self.coverage_table, 1)
        card.body.addLayout(row)
        card.setMinimumHeight(230)
        card.setMaximumHeight(270)
        self._coverage, self._coverage_rows = None, []
        return card

    def _refresh_coverage(self, cfg) -> None:
        try:
            self._coverage = coverage(cfg)
        except Exception as e:  # noqa: BLE001
            self._coverage = None
            self.coverage_legend.setText(f"Could not work out the coverage: {e}")
            set_table(self.coverage_table, None)
            self.coverage_map.set_pixmap(None)
            return
        cov = self._coverage
        areas = cov.area_layers
        n = len(areas)
        all_share = float((cov.count() == n).mean()) if n else 0.0
        rows = [{"layer": "All grids and maps", "kind": f"{n} layer{'s' if n != 1 else ''}",
                 "coverage": f"{all_share:.0%} with all" if n else "none yet"}]
        self._coverage_rows = [None]
        for layer in cov.layers:
            rows.append({"layer": layer.name, "kind": layer.kind,
                         "coverage": f"{layer.share:.0%}" if layer.share is not None else layer.note})
            self._coverage_rows.append(layer)
        set_table(self.coverage_table, pd.DataFrame(rows))
        self._show_coverage()

    def _show_coverage(self) -> None:
        cov = self._coverage
        if cov is None or not cov.layers:
            self.coverage_map.set_pixmap(None)
            self.coverage_legend.setText("")
            return
        rows = self.coverage_table.selectionModel().selectedRows()
        layer = self._coverage_rows[rows[0].row()] if rows and rows[0].row() < len(self._coverage_rows) else None
        if layer is not None and layer.mask is None:
            layer = None  # faults and occurrences are not areas: show all layers
        self.coverage_map.set_pixmap(QPixmap.fromImage(coverage_image(cov, layer)))
        n = len(cov.points)
        tri = f" · ▲ {n} known occurrence{'s' if n != 1 else ''}" if n else ""
        self.coverage_legend.setText((f"Teal: where {layer.name} has data" if layer is not None else
                                      "Darker: more layers with data; pale: none") + tri)

    def _satellite_box(self) -> Card:
        box = Card("Satellite: Sentinel-2 alteration indices", padded=True)
        bl = box.body
        form = QFormLayout()
        self.gee_project = QLineEdit()
        self.gee_project.setPlaceholderText("your Google Cloud project id")
        self.s2_start, self.s2_end = QLineEdit(), QLineEdit()
        dates = QHBoxLayout()
        for w, tip in ((self.s2_start, "first day, YYYY-MM-DD"), (self.s2_end, "last day, YYYY-MM-DD")):
            w.setPlaceholderText("YYYY-MM-DD")
            w.setToolTip(tip)
            dates.addWidget(w)
            if w is self.s2_start:
                dates.addWidget(QLabel("to"))
        self.s2_cloud = QSpinBox()
        self.s2_cloud.setRange(1, 100)
        self.s2_cloud.setSuffix(" %")
        form.addRow("Earth Engine project", self.gee_project)
        form.addRow("Images from", dates)
        form.addRow("Max cloud per scene", self.s2_cloud)
        bl.addLayout(form)
        row = QHBoxLayout()
        export = self.win.button("Start Earth Engine export", self.export_s2)
        export.setToolTip("Sends the study area to Google Earth Engine, which writes a dry-season Sentinel-2 composite "
                          "to your Google Drive")
        indices = self.win.button("Compute indices from download…", self.choose_s2_file)
        indices.setToolTip("Iron oxide, clay/hydroxyl and NDVI on the project grid, added to the data layers")
        row.addWidget(export)
        row.addWidget(indices)
        row.addStretch(1)
        bl.addLayout(row)
        self.s2_status = QLabel()
        self.s2_status.setWordWrap(True)
        self.s2_status.setTextFormat(Qt.TextFormat.RichText)
        self.s2_status.setStyleSheet(f"color: {theme.MUTED};")
        bl.addWidget(self.s2_status)
        return box

    def _refresh_satellite(self, cfg) -> None:
        sat = cfg.satellite or {}
        project = str(sat.get("gee_project") or "")
        self.gee_project.setText("" if project == "your-gcp-project" else project)
        self.s2_start.setText(str(sat.get("start_date", "2025-05-01")))
        self.s2_end.setText(str(sat.get("end_date", "2025-09-30")))
        self.s2_cloud.setValue(int(float(sat.get("max_cloud_pct", 10))))
        found = {r["name"] for r in proj.layer_rows(self.win.cfg_path) if r["status"] == "found"}
        have = [n for n in S2_INDICES if n in found]
        lines = [f"Indices in the data layers: <b>{', '.join(have)}</b>" if have else
                 "No Sentinel-2 indices in the data layers yet."]
        if earth_engine_available():
            lines.append(f"The export goes to the Google Drive folder ‘{sat.get('drive_folder', 'zamex')}’. "
                         "Sign in to Earth Engine once, in a terminal: <code>earthengine authenticate</code>.")
        else:
            lines.append("Earth Engine is not part of this installation. Export with the command line "
                         "(<code>zamex s2-export</code>) or the Earth Engine Code Editor, then use "
                         "‘Compute indices from download…’ on the GeoTIFF.")
        self.s2_status.setText("<br>".join(lines))

    def _satellite_settings(self, raw: dict) -> bool:
        """Copy the satellite fields into ``raw``; False (and a message) if they are not valid."""
        start, end = self.s2_start.text().strip(), self.s2_end.text().strip()
        date = re.compile(r"^\d{4}-\d{2}-\d{2}$")
        if not (date.match(start) and date.match(end)) or start >= end:
            QMessageBox.warning(self, "Satellite dates",
                                "Give the image dates as YYYY-MM-DD, the first before the last.")
            return False
        sat = raw.setdefault("satellite", {})
        sat["gee_project"] = self.gee_project.text().strip() or "your-gcp-project"
        sat.update({"start_date": start, "end_date": end, "max_cloud_pct": int(self.s2_cloud.value())})
        return True

    def export_s2(self):
        if not earth_engine_available():
            QMessageBox.information(self, "Earth Engine",
                                    "Earth Engine is not part of this installation of zamex Desktop.\n\n"
                                    "Start the export from a command-line install (pip install '.[gee]', then "
                                    "earthengine authenticate, then zamex s2-export), or from the Earth Engine Code "
                                    "Editor. Then choose ‘Compute indices from download…’ here.")
            return
        if not self.gee_project.text().strip():
            QMessageBox.warning(self, "Earth Engine", "Enter your Google Cloud project id (with Earth Engine enabled).")
            return
        raw = proj.read_config(self.win.cfg_path)
        if not self._satellite_settings(raw):
            return
        try:
            proj.write_config(self.win.cfg_path, raw)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Not saved", str(e))
            return
        folder = raw["satellite"].get("drive_folder", "zamex")
        if QMessageBox.question(self, "Earth Engine export",
                                "Start a Sentinel-2 export on Google Earth Engine? The study-area rectangle and the "
                                f"dates are sent to Google. The GeoTIFF is written to your Google Drive folder "
                                f"‘{folder}’, usually within half an hour. Download it, then choose "
                                "‘Compute indices from download…’.") != QMessageBox.StandardButton.Yes:
            return
        self.win.run("Start the Sentinel-2 export on Earth Engine", run_cli,
                     ["s2-export", "-c", str(self.win.cfg_path)])

    def choose_s2_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Sentinel-2 GeoTIFF (bands B2, B3, B4, B8, B11, B12)",
                                              str(Path.home()), "GeoTIFF (*.tif *.tiff);;All files (*)")
        if path:
            self.compute_indices(path)

    def compute_indices(self, path) -> None:
        self.win.run("Compute Sentinel-2 indices", compute_s2_indices, self.win.cfg_path, path)

    def refresh(self):
        cfg = self.cfg()
        if cfg is None:
            return
        self._refresh_satellite(cfg)
        self._refresh_licences(cfg)
        raw = proj.read_config(self.win.cfg_path)
        self.name.setText(raw.get("project", {}).get("description") or cfg.name)
        self.commodity.setCurrentText(cfg.model.commodity)
        match = [c for c in self.CRSS if c.startswith(cfg.crs)]
        self.crs.setCurrentText(match[0] if match else cfg.crs)
        for sb, v in zip(self.bbox, cfg.bbox_wgs84):
            sb.setValue(v)
        self.resolution.setValue(int(cfg.resolution_m))
        rows = proj.layer_rows(self.win.cfg_path)
        set_table(self.layers, pd.DataFrame(rows))
        cat = _read_csv(cfg.path("catalog"))
        set_table(self.catalog, cat[["name", "kind", "summary", "source", "ingested_utc"]] if cat is not None else None)
        self.data_tabs.setTabText(0, f"Data layers ({len(rows)})")
        self.data_tabs.setTabText(1, f"Data hub catalog ({0 if cat is None else len(cat)})")
        self._refresh_coverage(cfg)

    def save(self):
        raw = proj.read_config(self.win.cfg_path)
        raw.setdefault("project", {})["description"] = self.name.text().strip() or raw.get("project", {}).get("name", "")
        raw.setdefault("area", {})
        raw["area"]["crs"] = self.crs.currentText().split()[0]
        raw["area"]["bbox_wgs84"] = [sb.value() for sb in self.bbox]
        raw["area"]["resolution_m"] = float(self.resolution.value())
        raw.setdefault("model", {})["commodity"] = self.commodity.currentText()
        if not self._satellite_settings(raw):
            return
        try:
            proj.write_config(self.win.cfg_path, raw)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Not saved", str(e))
            return
        self.win.log("Settings saved.\n")
        self.win.refresh_all()

    def add_data(self):
        kinds = list(proj.DATA_KINDS)
        kind, ok = QInputDialog.getItem(self, "Add data", "What kind of data is it?", kinds, 0, False)
        if not ok:
            return
        filters = "Grids (*.tif *.tiff *.img *.asc *.ers *.grd *.gxf);;Geosoft line data (*.xyz);;All files (*)" \
            if proj.DATA_KINDS[kind][0] == "raster" else \
            "Vector data (*.gpkg *.shp *.geojson *.csv *.kml);;All files (*)"
        path, _ = QFileDialog.getOpenFileName(self, "Choose the file", str(Path.home()), filters)
        if not path:
            return
        path = Path(path)
        layer = field = lon = lat = name = None
        try:
            layers = proj.layers_of(path)
            if len(layers) > 1:
                layer, ok = QInputDialog.getItem(self, "Layer", "Which layer in the file?", layers, 0, False)
                if not ok:
                    return
            kind_key = proj.DATA_KINDS[kind][0]
            if kind_key in ("lithology", "occurrences"):
                cols = proj.columns_of(path, layer)
                question = "Which column holds the map-unit name?" if kind_key == "lithology" \
                    else "Which column lists the commodity (e.g. 'Cu-Co')?"
                field, ok = QInputDialog.getItem(self, "Column", question, cols, 0, False)
                if not ok:
                    return
                if kind_key == "occurrences" and path.suffix.lower() == ".csv":
                    guess = lambda keys: next((i for i, c in enumerate(cols) if c.lower() in keys), 0)  # noqa: E731
                    lon, ok1 = QInputDialog.getItem(self, "Longitude", "Longitude column:", cols,
                                                    guess({"lon", "long", "longitude", "x"}), False)
                    lat, ok2 = QInputDialog.getItem(self, "Latitude", "Latitude column:", cols,
                                                    guess({"lat", "latitude", "y"}), False)
                    if not (ok1 and ok2):
                        return
            if kind_key == "raster" and path.suffix.lower() == ".xyz":
                self._add_line_data(path, kind)
                return
            if kind_key == "raster" and proj.DATA_KINDS[kind][2] is None:
                name, ok = QInputDialog.getText(self, "Layer name", "Short name for this grid:", text=proj.slug(path.stem))
                if not ok:
                    return
            add = functools.partial(proj.add_data_file, self.win.cfg_path, path, kind, name=name, layer=layer,
                                    field=field, lon_col=lon, lat_col=lat)
            try:
                used = add()
            except geosoft.CRSNeeded as e:
                crs = self._ask_crs(str(e))
                if not crs:
                    return
                used = add(crs=crs)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Could not add the file", str(e))
            return
        self.win.log(f"Added {path.name} as '{used}'. Run 'Load data' on the Prospectivity page to use it.\n")
        self.refresh()

    def _ask_crs(self, message: str) -> str | None:
        """Ask for a map projection; Zambia's usual ones first, or type any EPSG code."""
        items = [f"{code}  {label}" for code, label in geosoft.ZAMBIA_CRS.items()]
        text, ok = QInputDialog.getItem(self, "Map projection", f"{message}\n\nChoose one, or type an EPSG code:",
                                        items, 0, True)
        return text.split()[0] if ok and text.strip() else None

    def _add_line_data(self, path: Path, kind: str):
        """Geosoft XYZ line data: choose the channel and coordinates, then grid it in the background."""
        sample = geosoft.read_xyz(path, max_rows=5000)
        channels = [c for c in sample.columns if c != "line"]
        gx, gy = geosoft.guess_xy(channels)
        values = [c for c in channels if c not in (gx, gy)] or channels
        channel, ok = QInputDialog.getItem(self, "Channel", f"{path.name}: which channel should be gridded?",
                                           values, 0, False)
        if not ok:
            return
        x, ok1 = QInputDialog.getItem(self, "Coordinates", "Easting (or longitude) channel:", channels,
                                      channels.index(gx) if gx else 0, False)
        y, ok2 = QInputDialog.getItem(self, "Coordinates", "Northing (or latitude) channel:", channels,
                                      channels.index(gy) if gy else min(1, len(channels) - 1), False)
        if not (ok1 and ok2):
            return
        crs = None
        if not geosoft.looks_geographic(pd.to_numeric(sample[x], errors="coerce").to_numpy(float),
                                        pd.to_numeric(sample[y], errors="coerce").to_numpy(float)):
            crs = self._ask_crs(f"{path.name}: which map projection are {x} and {y} in?")
            if not crs:
                return
        name = None
        if proj.DATA_KINDS[kind][2] is None:
            name, ok = QInputDialog.getText(self, "Layer name", "Short name for this grid:",
                                            text=proj.slug(f"{channel}_{path.stem}"))
            if not ok:
                return
        job = functools.partial(proj.add_data_file, self.win.cfg_path, path, kind, name=name, field=channel,
                                crs=crs, x_col=x, y_col=y)
        self.win.run(f"Grid {channel} from {path.name}", job,
                     after=lambda used: self.win.log(f"Added the {channel} grid as '{used}'. Run 'Load data' on the "
                                                     "Prospectivity page to use it.\n"))

    def edit_config(self):
        from zamex.app.window import ConfigEditor

        if ConfigEditor(self.win.cfg_path, self).exec():
            self.win.refresh_all()


# ---------------------------------------------------------------------------------------------
ALGORITHMS = {"random_forest": "Random forest", "xgboost": "XGBoost"}
SOIL_ANOMALIES = "soil_anomalies"  # the hub layer that `soil-anomalies` writes (Geochemistry page)
TRAINING_SETTINGS = ("algorithm", "n_bags", "extra_positive_layers", "reliable_negative_layers")


def xgboost_available() -> bool:
    """XGBoost is optional: `pip install '.[xgboost]'`; the installers leave it out."""
    return importlib.util.find_spec("xgboost") is not None


def runs_frame(runs: list[dict]) -> pd.DataFrame | None:
    """The run history as a table, latest first: what changed since the run before, and how it scored."""
    if not runs:
        return None
    rows = []
    for i, r in enumerate(runs):
        prev = runs[i - 1] if i else None
        auc = r.get("auc")
        delta = None if prev is None or prev.get("auc") is None or auc is None else auc - prev["auc"]
        arrow = "" if delta is None or abs(delta) < 0.005 else f"  {'▲' if delta > 0 else '▼'}{abs(delta):.2f}"
        cap = (r.get("capture") or {}).get("top_10pct")
        try:
            when = f"{datetime.fromisoformat(r['trained_utc']).astimezone():%d %b %H:%M}"
        except (KeyError, TypeError, ValueError):
            when = ""
        rows.append({"run": r.get("run", i + 1), "trained": when, "changes": describe_changes(prev, r),
                     "AUC": "–" if auc is None else f"{auc:.2f}{arrow}",
                     "top 10 %": "–" if cap is None else f"{cap:.0%}",
                     "targets": f"{r.get('targets')} ({r.get('new_targets')} new)"})
    return pd.DataFrame(rows[::-1])


def coverage_image(cov, layer=None, px: int = 360) -> QImage:
    """The coverage map: each coarse cell shaded from pale (no layer has data) to teal (every layer has data), or
    one layer's footprint; known occurrences as copper triangles; the study area framed in copper."""
    g = cov.grid
    if layer is None:
        frac = cov.count() / max(len(cov.area_layers), 1)
    else:
        frac = layer.mask.astype(float)
    pale, teal = np.array([236, 233, 226]), np.array([15, 118, 110])
    rgb = (pale + (teal - pale) * frac[..., None]).astype(np.uint8)
    scale = max(1, px // max(g.width, g.height))
    rgb = np.repeat(np.repeat(rgb, scale, axis=0), scale, axis=1)
    h, w = rgb.shape[:2]
    rgba = np.ascontiguousarray(np.dstack([rgb, np.full((h, w), 255, np.uint8)]))
    img = QImage(rgba.data, w, h, 4 * w, QImage.Format.Format_RGBA8888).copy()
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor("#3b1d0f"), 0.8))
    p.setBrush(QColor(theme.ACCENT))
    inv = ~g.transform
    r = max(4.0, max(w, h) / 40)  # stays visible when the map is shown small
    for x, y in cov.points:
        col, row = inv @ (x, y)
        cx, cy = col * scale, row * scale
        p.drawPolygon(QPolygonF([QPointF(cx, cy - r), QPointF(cx + r, cy + 0.8 * r), QPointF(cx - r, cy + 0.8 * r)]))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(theme.ACCENT), 2))
    p.drawRect(1, 1, w - 2, h - 2)
    p.end()
    return img


QA_SOURCES = {"lab": "lab", "pxrf_calibrated": "pXRF calibrated", "pxrf_raw": "pXRF raw"}
QA_CHECKS = {"crm": "CRM", "blanks": "blank", "duplicates": "duplicate"}


def _discovery_years(cfg) -> list[int]:
    """The occurrences' discovery years, when the project names a year column (occurrences.year_field)."""
    field = cfg.occurrences.year_field if cfg.occurrences else None
    if not field:
        return []
    try:
        from zamex.hub import Hub

        occ = Hub(cfg).read_vector("occurrences")
    except Exception:  # noqa: BLE001 - no hub yet, or no occurrences loaded
        return []
    if field not in occ.columns:
        return []
    return [int(y) for y in pd.to_numeric(occ[field], errors="coerce").dropna()]


def _training_settings(source) -> dict:
    """The settings that change a trained model, from ModelSettings or a report's "settings"."""
    get = source.get if isinstance(source, dict) else lambda k, d=None: getattr(source, k, d)
    return {k: sorted(get(k, [])) if k.endswith("layers") else get(k) for k in TRAINING_SETTINGS}


class ValidateDialog(QDialog):
    """How to check the model on deposits it was not shown (the options of `zamex validate`)."""

    def __init__(self, parent, n_bags: int, years: list[int]):
        super().__init__(parent)
        self.setWindowTitle("Validate the model")
        self.method = QComboBox()
        self.method.addItem("Leave each known deposit out in turn", "deposit")
        self.method.addItem("Train on earlier discoveries, test on later ones", "year")
        self.before = QSpinBox()
        self.groups = QSpinBox()
        self.groups.setRange(2, 500)
        self.groups.setValue(20)
        self.groups.setToolTip("With more deposits than this, they are left out in this many groups instead of one "
                               "at a time, which keeps the number of trainings down")
        self.bags = QSpinBox()
        self.bags.setRange(1, 200)
        self.bags.setValue(n_bags)
        self.bags.setToolTip("Bagging rounds in each training; fewer is quicker, more is steadier")
        if years:
            self.before.setRange(min(years), max(years) - 1 if max(years) > min(years) else max(years))
            self.before.setValue(int(np.percentile(years, 70)))  # about a third of the finds come later
            self.before.setToolTip(f"Discovery years run from {min(years)} to {max(years)}")
        else:
            self.method.model().item(1).setEnabled(False)
            self.method.setItemData(1, "Needs a discovery-year column for the occurrences (occurrences.year_field "
                                       "in the project settings)", Qt.ItemDataRole.ToolTipRole)
        self.hint = QLabel()
        self.hint.setObjectName("muted")
        self.hint.setWordWrap(True)
        self.hint.setMinimumWidth(380)
        form = QFormLayout(self)
        form.addRow("Method", self.method)
        form.addRow("Train on discoveries up to", self.before)
        form.addRow("Runs at most", self.groups)
        form.addRow("Bags per run", self.bags)
        form.addRow(self.hint)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self.method.currentIndexChanged.connect(self._update)
        self.before.valueChanged.connect(self._update)
        self._years = years
        self._update()

    def _update(self):
        by = self.method.currentData()
        form = self.layout()
        form.setRowVisible(self.before, by == "year")
        form.setRowVisible(self.groups, by == "deposit")
        if by == "year":
            later = sum(y > self.before.value() for y in self._years)
            self.hint.setText(f"Trains only on what was known by {self.before.value()}, then checks how high the "
                              f"{later} later find{'s' if later != 1 else ''} rank, as if they were still unexplored "
                              "ground. Occurrences with no year are left out.")
        else:
            self.hint.setText("Each known deposit is treated as unexplored ground in turn, the model is trained on "
                              "the rest, and we see how high the left-out deposit ranks. Occurrences close together "
                              "count as one deposit, so a neighbour can't give it away.")

    def args(self) -> list[str]:
        out = ["--by", self.method.currentData(), "--bags", str(self.bags.value())]
        if self.method.currentData() == "year":
            return out + ["--before", str(self.before.value())]
        return out + ["--groups", str(self.groups.value())]


class ProspectivityPage(Page):
    title = "Prospectivity"
    intro = ("Load the data into the hub, build the model inputs, and train the model. Known occurrences teach it "
             "what mineralised ground looks like; it scores every cell and outlines the best areas as targets. "
             "Spatial cross-validation checks it on areas it was not trained on.")

    def __init__(self, win):
        super().__init__(win)
        self.add_action("1 · Load data", lambda: self._cli("Load data into the hub", "ingest"))
        self.add_action("2 · Build features", lambda: self._cli("Build features", "features"))
        self.add_action("3 · Train model", lambda: self._cli("Train the model", "train"))
        self.add_action("Run all steps", lambda: self._cli("Load, build and train", "run"),
                        tip="Also writes drone survey plans for the top targets", primary=True)
        self.add_action("Validate…", self.validate,
                        tip="How well the model finds deposits it was not shown: each known deposit left out in "
                            "turn, or later discoveries")
        self.finish_actions()
        self.layout_.addLayout(self._options_row())
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(10)
        self.quality = Card("Model quality", padded=True)
        self.metrics = QLabel("No model yet.")
        self.metrics.setWordWrap(True)
        self.metrics.setTextFormat(Qt.TextFormat.RichText)
        self.metrics.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.capture_caption = QLabel("Held-out occurrences in the best-scored part of the map "
                                      "(black line: a random map)")
        self.capture_caption.setObjectName("muted")
        self.capture_caption.setWordWrap(True)
        self.capture = CaptureBars()
        for w in (self.metrics, self.capture_caption, self.capture):
            self.quality.body.addWidget(w)
        self.quality.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)  # never cut short
        ll.addWidget(self.quality)
        self.targets, self.runs = table(), table()
        self.targets.setToolTip("Ranked; ‘new target’ = no known occurrence inside. "
                                "Click one to find it on the map.")
        self.runs.setToolTip("Every training of this project, latest first. ‘Changes’ compares a run with the one "
                             "before it; the arrow shows how the spatial cross-validation AUC moved.")
        self.lists = QTabWidget()
        self.lists.setDocumentMode(True)
        self.lists.addTab(self.targets, "Targets")
        self.lists.addTab(self.runs, "Run history")
        self.lists.addTab(self._validation_tab(), "Validation")
        ll.addWidget(Card(None, widget=self.lists), 1)
        split.addWidget(left)
        split.addWidget(self._map_card())
        split.setSizes([430, 700])
        self.layout_.addWidget(split, 1)
        self.targets.selectionModel().selectionChanged.connect(lambda *_: self._table_selected())
        self.targets.doubleClicked.connect(lambda *_: self.mapview.zoom_to_target(self.mapview.selected or ""))
        self._map_key = None
        self._expl_key, self._expl = None, None

    def _validation_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 0)
        self.val_summary = QLabel()
        self.val_summary.setTextFormat(Qt.TextFormat.RichText)
        self.val_summary.setWordWrap(True)
        self.val_table = table()
        self.val_table.setToolTip("How high each left-out deposit ranked: the share of the area that scored higher. "
                                  "Low is good; the hardest to find are at the bottom.")
        lay.addWidget(self.val_summary)
        lay.addWidget(self.val_table, 1)
        return w

    def validate(self):
        cfg = self.cfg()
        if cfg is None:
            return
        if not (cfg.path("outputs") / "features.tif").exists():
            QMessageBox.information(self, "Validate the model", "Build the features first (step 2).")
            return
        dlg = ValidateDialog(self, cfg.model.n_bags, _discovery_years(cfg))
        if not dlg.exec():
            return
        self.win.run("Validate the model", run_cli, ["validate", "-c", str(self.win.cfg_path), *dlg.args()],
                     after=lambda _: self.lists.setCurrentIndex(2))

    def _refresh_validation(self, out: Path) -> None:
        reports = []
        for by in ("deposit", "year"):
            p = out / f"validation_{by}.json"
            if p.exists():
                try:
                    reports.append((p.stat().st_mtime, json.loads(p.read_text())))
                except (OSError, ValueError):
                    continue
        if not reports:
            self.val_summary.setText(f"<span style='color:{theme.MUTED}'>Not validated yet. <b>Validate…</b> "
                                     "leaves each known deposit out in turn (or trains on earlier discoveries only) "
                                     "and checks how high the left-out ones rank.</span>")
            set_table(self.val_table, None)
            self.lists.setTabText(2, "Validation")
            return
        reports.sort(key=lambda r: r[0], reverse=True)
        lines = []
        for when, r in reports:
            cap = r["capture"]
            pct = lambda v: "–" if v is None else f"{v:.0%}"  # noqa: E731
            lines.append(f"<b>{r['method'][:1].upper() + r['method'][1:]}</b> "
                         f"<span style='color:{theme.MUTED}'>({datetime.fromtimestamp(when):%d %b %Y})</span><br>"
                         f"{r['deposits']} deposits; in the top 5 / 10 / 20 % of the area: "
                         f"<b>{pct(cap['top_5pct'])} / {pct(cap['top_10pct'])} / {pct(cap['top_20pct'])}</b> "
                         f"<span style='color:{theme.MUTED}'>(a random map: 5 / 10 / 20 %)</span>"
                         + (f"<br><span style='color:{theme.MUTED}'>{r['note']}</span>" if r.get("note") else ""))
        self.val_summary.setText("<br><br>".join(lines))
        latest = reports[0][1]
        df = pd.DataFrame(latest["by_deposit"])
        if len(df):
            df = df.rename(columns={"names": "deposit (occurrences)", "top_pct": "top % of area"})
            keep = ["deposit (occurrences)", "occurrences"] + (["year"] if latest["by"] == "year" else []) \
                + ["top % of area"]
            df = df[[c for c in keep if c in df.columns]]
        set_table(self.val_table, df if len(df) else None)
        self.lists.setTabText(2, f"Validation ({latest['deposits']})")

    def _explanations(self, out: Path) -> pd.DataFrame | None:
        """outputs/target_explanations.csv, read again only when it changes."""
        p = out / "target_explanations.csv"
        key = (str(p), p.stat().st_mtime_ns if p.exists() else 0)
        if key != self._expl_key:
            self._expl_key = key
            try:
                self._expl = pd.read_csv(p, dtype={"target_id": str, "unit": str}) if p.exists() else None
            except (OSError, ValueError, pd.errors.EmptyDataError):
                self._expl = None
        return self._expl

    def _options_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(QLabel("<b>Model options</b>"))
        self.algorithm = QComboBox()
        for key, label in ALGORITHMS.items():
            self.algorithm.addItem(label, key)
        self.algorithm.setToolTip("The classifier trained in every bagging round")
        self.bags = QSpinBox()
        self.bags.setRange(1, 200)
        self.bags.setSuffix(" bags")
        self.bags.setToolTip("Bagging rounds: more give a steadier score and uncertainty map, "
                             "but training takes longer")
        self.soil = QCheckBox("Learn from soil anomalies")
        self.soil.setToolTip("Cells near the soil anomalies found on the Geochemistry page count as mineralised, "
                             "alongside the known occurrences")
        self.soil_hint = QLabel()
        self.soil_hint.setStyleSheet("color: #777;")
        for w in (self.algorithm, self.bags, self.soil):
            self.win.track(w)
            row.addWidget(w)
        row.insertSpacing(3, 12)
        row.addWidget(self.soil_hint)
        row.addStretch(1)
        self._loading = False
        self.algorithm.currentIndexChanged.connect(self._save_options)
        self.bags.editingFinished.connect(self._save_options)
        self.soil.toggled.connect(self._save_options)
        return row

    def _save_options(self, *_):
        cfg = self.cfg()
        if self._loading or cfg is None:
            return
        raw = proj.read_config(self.win.cfg_path)
        model = raw.setdefault("model", {})
        others = [n for n in cfg.model.extra_positive_layers if n != SOIL_ANOMALIES]
        wanted = {"algorithm": self.algorithm.currentData(), "n_bags": int(self.bags.value()),
                  "extra_positive_layers": others + ([SOIL_ANOMALIES] if self.soil.isChecked() else [])}
        if all(getattr(cfg.model, k) == v for k, v in wanted.items()):
            return  # e.g. the bags box lost focus without a change
        model.update(wanted)
        try:
            proj.write_config(self.win.cfg_path, raw)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Model options not saved", str(e))
        self.refresh()

    def _refresh_options(self, cfg) -> None:
        ms = cfg.model
        self._loading = True
        try:
            self.algorithm.setCurrentIndex(max(self.algorithm.findData(ms.algorithm), 0))
            xgb = self.algorithm.model().item(self.algorithm.findData("xgboost"))
            xgb.setEnabled(xgboost_available() or ms.algorithm == "xgboost")  # keep a configured choice visible
            xgb.setToolTip("" if xgboost_available() else
                           "XGBoost is not part of this installation (from source: pip install '.[xgboost]')")
            self.bags.setValue(int(ms.n_bags))
            self.soil.setChecked(SOIL_ANOMALIES in ms.extra_positive_layers)
        finally:
            self._loading = False
        from zamex.hub import Hub

        try:
            have = Hub(cfg).has_vector(SOIL_ANOMALIES)
        except Exception:  # noqa: BLE001  (an unreachable PostGIS hub must not hide the page)
            have = True
        self.soil_hint.setText("" if have else "(none yet: Geochemistry → Find soil anomalies)")

    # ---- the interactive map ------------------------------------------------------------------
    def _map_card(self) -> Card:
        card = Card(None)
        bar_frame = QFrame()
        bar_frame.setObjectName("cardHead")
        rows = QVBoxLayout(bar_frame)  # two rows, so the bands and every layer fit a 1366-pixel laptop screen
        rows.setContentsMargins(10, 6, 12, 6)
        rows.setSpacing(5)
        bar = QHBoxLayout()
        bar.setSpacing(10)
        layers = QHBoxLayout()
        layers.setSpacing(12)
        rows.addLayout(bar)
        rows.addLayout(layers)
        seg = QHBoxLayout()
        seg.setSpacing(0)
        self.band_group = QButtonGroup(self)
        for i, (key, label) in enumerate((("score", "Score"), ("uncertainty", "Uncertainty"),
                                          ("percentile", "Percentile"), ("sample_next", "Sample next"))):
            b = QPushButton(label)
            b.setObjectName("segment")
            b.setCheckable(True)
            b.setChecked(i == 0)
            b.setProperty("band", key)
            b.setToolTip({"score": "The model's score (PU-bagged probability)",
                          "uncertainty": "How much the score varies between bagging rounds",
                          "percentile": "Rank of each cell's score, 100 = best",
                          "sample_next": "Where new samples would teach the model most: the chance a cell is on "
                                         "the other side of the target line, given how much the bagging rounds "
                                         "disagree. 1 = right on the line"}[key])
            self.band_group.addButton(b, i)
            seg.addWidget(b)
        self.band_group.buttonClicked.connect(lambda b: self.mapview.show_band(b.property("band")))
        bar.addLayout(seg)
        bar.addStretch(1)
        self.layer_boxes = {}
        for key, label in (("targets", "Targets"), ("occurrences", "Occurrences"), ("faults", "Faults"),
                           ("soil_anomalies", "Soil anomalies"), ("sample_next", "Sample next"),
                           ("licences", "Licences")):
            cb = QCheckBox(label)
            cb.setChecked(key not in ("soil_anomalies", "sample_next"))
            if key == "sample_next":
                cb.setToolTip("The best sites to sample next (yellow diamonds), spread apart: uncertain ground "
                              "near the target line. outputs/sample_next.gpkg")
            if key == "licences":
                cb.setToolTip("Your mining licences (amber outlines), added on Project & data")
                cb.hide()
            cb.toggled.connect(lambda on, k=key: self.mapview.set_layer_visible(k, on))
            layers.addWidget(cb)
            self.layer_boxes[key] = cb
        layers.addStretch(1)
        card.body.addWidget(bar_frame)
        self.mapview = MapView()
        self.mapview.target_clicked.connect(self._map_clicked)
        card.body.addWidget(self.mapview, 1)
        self.popup = self._target_popup()
        self.mapview.add_overlay(self.popup, "tr")
        self.popup.hide()
        return card

    def _target_popup(self) -> QFrame:
        box = QFrame()
        box.setObjectName("mapPopup")
        box.setFixedWidth(236)
        shadow = QGraphicsDropShadowEffect(box)
        shadow.setBlurRadius(18)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(0, 0, 0, 90))
        box.setGraphicsEffect(shadow)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(6)
        top = QHBoxLayout()
        self.pop_title = QLabel()
        self.pop_title.setStyleSheet("font-size: 15px; font-weight: 700;")
        self.pop_status = QLabel()
        close = QToolButton()
        close.setText("×")
        close.setAutoRaise(True)
        close.setToolTip("Close")
        close.clicked.connect(lambda: self._select(None))
        top.addWidget(self.pop_title)
        top.addWidget(self.pop_status)
        top.addStretch(1)
        top.addWidget(close)
        lay.addLayout(top)
        self.pop_detail = QLabel()
        self.pop_detail.setObjectName("muted")
        self.pop_detail.setWordWrap(True)
        lay.addWidget(self.pop_detail)
        self.pop_why = QLabel()
        self.pop_why.setTextFormat(Qt.TextFormat.RichText)
        self.pop_why.setWordWrap(True)
        self.pop_why.setToolTip("Each input set to the area's typical value in turn: how much lower the target "
                                "would then score")
        lay.addWidget(self.pop_why)
        self.pop_drone = self.win.button("Plan drone survey", lambda: self.plan_drone_for(self.mapview.selected))
        self.pop_soil = self.win.button("Plan soil sampling", lambda: self.plan_soil_for(self.mapview.selected))
        zoom = self.win.button("Zoom to target", lambda: self.mapview.zoom_to_target(self.mapview.selected or ""))
        report = self.win.button("Report (PDF)", lambda: self.report_for(self.mapview.selected))
        report.setToolTip("Two pages for a committee or a licence application: the case for this target and its "
                          "follow-up (outputs/reports/)")
        for b in (self.pop_drone, self.pop_soil, zoom, report):
            lay.addWidget(b)
        return box

    def _refresh_map(self, cfg) -> None:
        out = cfg.path("outputs")
        files = [out / "prospectivity.tif", out / "targets.gpkg", cfg.path("hub")]
        key = (str(self.win.cfg_path), *(f.stat().st_mtime_ns if f.exists() else 0 for f in files))  # per project
        if key != self._map_key:  # re-read only when the model or the hub changed
            self._map_key = key
            selected = self.mapview.selected
            data = map_data(cfg)
            self.mapview.set_data(data)
            for name, cb in self.layer_boxes.items():
                there = data is not None and (name in self.mapview.groups)
                cb.setEnabled(there)
                if name == "licences":  # only for projects that have licences
                    cb.setVisible(there)
                self.mapview.set_layer_visible(name, cb.isChecked())
            has_next = data is not None and "sample_next" in data["bands"]
            self.band_group.button(3).setEnabled(has_next)
            if not has_next and self.mapview.band == "sample_next":
                self.band_group.button(0).click()
            self._select(selected if selected in self.mapview.target_items else None)
        elif self.mapview.selected:
            self._show_popup(self.mapview.selected)  # the planned / not-planned buttons may have changed

    def _map_clicked(self, tid: str) -> None:
        self._select(tid or None)

    def _table_selected(self) -> None:
        rows = self.targets.selectionModel().selectedRows()
        df = self.targets.model().frame()
        if rows and len(df):
            tid = str(df.iloc[rows[0].row()]["target_id"])
            if tid != self.mapview.selected:
                self._select(tid)

    def _select(self, tid: str | None) -> None:
        """Select a target on the map, in the table and in the pop-up (None: clear all three)."""
        self.mapview.select_target(tid)
        df = self.targets.model().frame()
        if tid and len(df) and "target_id" in df:
            match = df.index[df["target_id"].astype(str) == tid]
            if len(match):
                row = df.index.get_loc(match[0])
                if not any(r.row() == row for r in self.targets.selectionModel().selectedRows()):
                    self.targets.selectRow(row)
                self.targets.scrollTo(self.targets.model().index(row, 0),
                                      QTableView.ScrollHint.PositionAtCenter)
        elif not tid:
            self.targets.clearSelection()
        if tid:
            self._show_popup(tid)
        else:
            self.popup.hide()

    def _plans(self) -> dict:
        """What is planned already: flight plans and the soil-sampling plan, each with the targets it covers
        (only those that still exist) and whether it predates the targets (made before the model was last
        trained, when target numbers may have pointed at other areas)."""
        cfg = self.cfg()
        targets = cfg.path("outputs") / "targets.gpkg"
        made = targets.stat().st_mtime if targets.exists() else 0
        exist = set(self.mapview.target_items)
        out = {}
        for kind, path in (("drone", cfg.path("missions") / "mission_summary.csv"),
                           ("soil", cfg.path("field") / "plan" / "planned_samples.csv")):
            df = _read_csv(path)
            ids = [] if df is None else [t for t in dict.fromkeys(df["target_id"].dropna().astype(str)) if t in exist]
            stale = df is not None and path.stat().st_mtime < made
            out[kind] = {"exists": df is not None, "stale": stale, "ids": [] if stale else ids,
                         "old_ids": ids if stale else []}
        return out

    def _show_popup(self, tid: str) -> None:
        targets = self.mapview.data["targets"] if self.mapview.data else None
        if targets is None or tid not in set(targets["target_id"]):
            self.popup.hide()
            return
        t = targets[targets["target_id"] == tid].iloc[0]
        new = t["status"] == "new target"
        self.pop_title.setText(tid)
        self.pop_status.setText(t["status"])
        self.pop_status.setStyleSheet(
            f"background: {'#dbeafe' if new else theme.LINE_SOFT}; color: {'#1d4ed8' if new else theme.TEXT}; "
            "border-radius: 8px; padding: 1px 7px; font-size: 11px; font-weight: 700;")
        unc = t.get("mean_uncertainty", float("nan"))
        known = int(t.get("known_occurrences", 0) or 0)
        plans = self._plans()
        stale = [w for w, k in (("flight plans", "drone"), ("sampling plan", "soil")) if plans[k]["stale"]]
        self.pop_detail.setTextFormat(Qt.TextFormat.RichText)
        self.pop_detail.setText(
            f"{t['area_km2']:.1f} km² · mean score {t['mean_score']:.2f}"
            + (f" · uncertainty ±{unc:.2f}" if unc == unc else "")
            + f"<br>{known} known occurrence{'s' if known != 1 else ''} inside"
            + self._licence_html(t)
            + (f"<br><span style='color:{theme.WARN}'>The {' and '.join(stale)} predate the last training; target "
               "numbers may have changed since.</span>" if stale else ""))
        self.pop_why.setText(self._why_html(tid))
        self.pop_drone.setText("Show flight plans" if tid in plans["drone"]["ids"] else "Plan drone survey")
        self.pop_soil.setText("Show sampling plan" if tid in plans["soil"]["ids"] else "Plan soil sampling")
        cfg = self.cfg()
        outside = "in_licence_pct" in t and t["in_licence_pct"] <= 0
        for b, planned, stay in ((self.pop_drone, tid in plans["drone"]["ids"], cfg and cfg.survey.stay_in_licence),
                                 (self.pop_soil, tid in plans["soil"]["ids"], cfg and cfg.field.stay_in_licence)):
            blocked = bool(outside and stay and not planned)
            b.setEnabled(not blocked and not self.win.busy.isVisible())
            b.setToolTip("Outside your licences: plans stay inside them" if blocked else "")
        self.popup.show()
        self.popup.raise_()
        self.mapview.place_overlays()  # its height follows the text

    @staticmethod
    def _licence_html(t) -> str:
        if "in_licence_pct" not in t:
            return ""
        pct = float(t["in_licence_pct"])
        words = licences.status(t["licence"], pct)
        colour = theme.BAD if pct <= 0 else theme.WARN if pct < 99.95 else theme.MUTED
        return f"<br><span style='color:{colour}'>{'⚠ ' if pct < 99.95 else ''}{words[:1].upper() + words[1:]}</span>"

    def _why_html(self, tid: str) -> str:
        cfg = self.cfg()
        expl = self._explanations(cfg.path("outputs")) if cfg is not None else None
        if expl is None:
            return f"<span style='color:{theme.MUTED}'>Train the model again to see why it scores high.</span>"
        top = drivers(expl, tid)
        if not top:
            return f"<span style='color:{theme.MUTED}'>No single input stands out for this target.</span>"
        items = "<br>".join(f"<b>+{d['contribution']:.2f}</b>&nbsp; {describe(d)}" for d in top)
        return (f"<b>Why it scores high</b><br>{items}<br><span style='color:{theme.MUTED}; font-size:11px'>"
                "Score lost if the input were typical of the area</span>")

    def _ask(self, title: str, text: str) -> bool:
        """A Yes/No question whose default is No."""
        box = QMessageBox(QMessageBox.Icon.Warning, title, text,
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box.exec() == QMessageBox.StandardButton.Yes

    def report_for(self, tid: str | None) -> None:
        """Write the target's PDF report, then open it."""
        cfg = self.cfg()
        if not tid or cfg is None:
            return
        path = cfg.path("outputs") / "reports" / f"{tid}.pdf"
        self.win.run(f"Write the report for {tid}", run_cli, ["report", "-c", str(self.win.cfg_path), "--targets", tid],
                     after=lambda _: open_path(path) if path.exists() else None)

    def plan_drone_for(self, tid: str | None) -> None:
        """Flight plans for this target. plan-missions --targets replaces the whole set, so the targets that
        already have plans are planned again with it; plans that predate the targets are replaced, after asking."""
        if not tid:
            return
        p = self._plans()["drone"]
        if tid in p["ids"]:
            self.win.show_page("Drone survey")
            return
        if p["stale"] and not self._ask(
                "Plan drone survey",
                "The current flight plans were made before the model was last trained"
                + (f" (for {', '.join(p['old_ids'])})" if p["old_ids"] else "")
                + f", when target numbers may have pointed at other areas.\n\nPlanning {tid} replaces them.\n\n"
                  "Replace the old flight plans?"):
            return
        args = ["plan-missions", "-c", str(self.win.cfg_path), "--targets", *p["ids"], tid]
        home = self.win.pages["Drone survey"].home.text().strip()
        if home:
            args += ["--home", home]
        self.win.run(f"Plan a drone survey of {tid}", run_cli, args, after=lambda _: self.win.show_page("Drone survey"))

    def plan_soil_for(self, tid: str | None) -> None:
        """Soil sampling for this target. Any existing plan is replaced, and the sample IDs are numbered again
        from the start, so it asks first, and No is the default."""
        if not tid:
            return
        p = self._plans()["soil"]
        if tid in p["ids"]:
            self.win.show_page("Field sampling")
            return
        if p["exists"]:
            covers = ", ".join(p["ids"] or p["old_ids"]) or "other targets"
            when = " It was made before the model was last trained, so its target numbers may point at other areas." \
                if p["stale"] else ""
            new_set = ", ".join(p["ids"] + [tid])
            if not self._ask("Plan soil sampling",
                             f"A sampling plan already exists for {covers}.{when}\n\n"
                             f"Planning {tid} replaces it with a plan for {new_set}, and the sample IDs are numbered "
                             "again from the start. IDs already printed on bags or used in the phone form would no "
                             "longer match.\n\nPlan again only if no crew has used the current plan."):
                return
        self.win.run(f"Plan soil sampling over {tid}", run_cli,
                     ["field-plan", "-c", str(self.win.cfg_path), "--targets", *p["ids"], tid],
                     after=lambda _: self.win.show_page("Field sampling"))

    def _cli(self, label, cmd):
        self.win.run(label, run_cli, [cmd, "-c", str(self.win.cfg_path)])

    def refresh(self):
        cfg = self.cfg()
        if cfg is None:
            return
        self._refresh_options(cfg)
        out = cfg.path("outputs")
        rep = out / "model_report.json"
        if rep.exists():
            r = json.loads(rep.read_text())
            cv = r["cross_validation"]
            cap = cv["capture_of_held_out_positives"]
            self.capture.set_values(cap)
            self.quality.note.setText((f"run {r['run']} · " if "run" in r else "")
                                      + f"trained {datetime.fromtimestamp(rep.stat().st_mtime):%d %b %Y, %H:%M}")
            text = (f"<b>{r['commodity']} model</b> over {r['cells_modelled']:,} cells "
                    f"({r['occurrences']} known occurrences)<br>"
                    f"Spatial cross-validation AUC <b style='font-size:16px'>{cv['mean_auc']:.2f}</b> "
                    f"<span style='color:{theme.MUTED}'>&nbsp;0.5 = random, 1 = perfect</span><br>"
                    f"<span style='color:{theme.MUTED}'>Most useful inputs:</span> "
                    f"{', '.join(r['top_features'][:4])}<br>"
                    f"Targets: <b>{r['targets']['count']}</b>, of which {r['targets']['new']} new")
            if "settings" in r:  # reports from before zamex Desktop had model options don't say
                s = r["settings"]
                used = f"{ALGORITHMS.get(s['algorithm'], s['algorithm'])}, {s['n_bags']} bags"
                if SOIL_ANOMALIES in s.get("extra_positive_layers", []):
                    used += ", soil anomalies as extra examples"
                text += f"<br>Trained with: {used}"
                if _training_settings(s) != _training_settings(cfg.model):
                    text += ("<br><span style='color:#b45309'>The model options differ from the ones this model was "
                             "trained with; ‘3 · Train model’ uses the options above.</span>")
            self.metrics.setText(text)
        else:
            self.metrics.setText("No model yet: run the steps above.")
            self.capture.set_values(None)
            self.quality.note.setText("")
        runs = runs_frame(read_runs(out))
        set_table(self.runs, runs)
        self.lists.setTabText(1, f"Run history ({0 if runs is None else len(runs)})")
        self.capture_caption.setVisible(self.capture.isVisibleTo(self.quality))
        targets = _read_layer(out / "targets.gpkg", "targets",
                              ["target_id", "status", "area_km2", "mean_score", "known_occurrences", "drivers"])
        if targets is not None:
            words = _licence_words(cfg, out / "targets.gpkg")
            if words:
                targets.insert(2, "licence", targets["target_id"].map(words).fillna(""))
        if targets is not None and "drivers" in targets:
            targets = targets.rename(columns={"drivers": "main drivers"})
        set_table(self.targets, targets)
        self._refresh_validation(out)
        self.lists.setTabText(0, f"Targets ({0 if targets is None else len(targets)})")
        self._refresh_map(cfg)


# ---------------------------------------------------------------------------------------------
class DronePage(Page):
    title = "Drone survey"
    intro = ("Survey flight plans (lawnmower lines) over the best targets, split into battery-sized flights, with a "
             "geofence per target. 'Check flight plans' runs the same safety checks as the ground-control program. "
             "Flying itself is a deliberate step in a terminal with zamex-gcs (you type FLY to confirm).")

    def __init__(self, win):
        super().__init__(win)
        self.home = QLineEdit()
        self.home.setPlaceholderText("launch point LON,LAT (optional; default: each target's centre)")
        self.home.setMinimumWidth(330)
        self.actions.addWidget(self.home)
        self.add_action("Plan drone surveys", self.plan, primary=True)
        self.add_action("Check all flight plans", self.check_all,
                        tip="zamex-gcs check on every flight plan: the same safety checks as zamex-gcs fly")
        self.add_action("Check selected target", self.check)
        self.add_action("Open flight-plans folder", lambda: open_path(self.cfg().path("missions")))
        self.finish_actions()
        self.missions = table()
        self.missions.selectionModel().selectionChanged.connect(lambda *_: self._update_command())
        self.layout_.addWidget(Card("Flight plans", "select a target to see how to fly it", self.missions), 1)
        self.check_box = QFrame()
        cl = QHBoxLayout(self.check_box)
        cl.setContentsMargins(12, 8, 12, 9)
        self.check_mark = QLabel()
        self.check_mark.setStyleSheet("font-size: 16px; font-weight: 700;")
        self.check_text = QLabel()
        self.check_text.setWordWrap(True)
        self.check_text.setTextFormat(Qt.TextFormat.RichText)
        cl.addWidget(self.check_mark, 0, Qt.AlignmentFlag.AlignTop)
        cl.addWidget(self.check_text, 1)
        self.check_box.hide()
        self.layout_.addWidget(self.check_box)
        box = Card("Flying a plan", "in a terminal, with the RC transmitter in hand", padded=True)
        bl = QHBoxLayout()
        self.command = QLineEdit()
        self.command.setReadOnly(True)
        self.command.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        bl.addWidget(self.command, 1)
        copy = QPushButton("Copy command")
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.command.text()))
        bl.addWidget(copy)
        box.body.addLayout(bl)
        note = QLabel("Flying is deliberately not a button: zamex-gcs runs the preflight checks, then asks you to "
                      "type FLY.")
        note.setObjectName("muted")
        box.body.addWidget(note)
        self.fly_warning = QLabel()
        self.fly_warning.setWordWrap(True)
        self.fly_warning.setStyleSheet(f"color: {theme.BAD};")
        self.fly_warning.hide()
        box.body.addWidget(self.fly_warning)
        self.layout_.addWidget(box)

    def plan(self):
        args = ["plan-missions", "-c", str(self.win.cfg_path)]
        if self.home.text().strip():
            args += ["--home", self.home.text().strip()]
        self.win.run("Plan drone surveys", run_cli, args)

    def _selected(self):
        rows = self.missions.selectionModel().selectedRows()
        df = self.missions.model().frame()
        if not len(df):
            return None
        return df.iloc[rows[0].row() if rows else 0]

    def _update_command(self):
        row = self._selected()
        gcs = gcs_binary()
        if row is None:
            self.command.setText("")
            return
        missions = self.cfg().path("missions")
        plan = missions / f"{row['target_id']}_sortie01.waypoints"
        fence = missions / str(row.get("fence_file", f"{row['target_id']}_fence.csv"))
        import os

        port = "serial:COM3:57600" if os.name == "nt" else "serial:/dev/ttyUSB0:57600"  # the telemetry radio
        self.command.setText(f'"{gcs or "zamex-gcs"}" fly --connect {port} '
                             f'--plan "{plan}" --fence "{fence}"')
        t = getattr(self, "_checks", {}).get(str(row["target_id"]))
        self.fly_warning.setVisible(bool(t and t["failed"]))
        if t and t["failed"]:
            self.fly_warning.setText(f"{len(t['failed'])} of {row['target_id']}'s flight plans fail a check: "
                                     "zamex-gcs fly would refuse them. See above.")

    def check(self):
        row = self._selected()
        if row is None:
            QMessageBox.information(self, "Check flight plans", "Plan drone surveys first.")
            return
        self._check([str(row["target_id"])], f"Check the flight plans of {row['target_id']}")

    def check_all(self):
        df = self.missions.model().frame()
        if not len(df):
            QMessageBox.information(self, "Check flight plans", "Plan drone surveys first.")
            return
        self._check([str(t) for t in df["target_id"]], "Check all flight plans")

    def _check(self, target_ids: list[str], label: str) -> None:
        gcs = gcs_binary()
        if gcs is None:
            QMessageBox.information(self, "Check flight plans",
                                    "zamex-gcs was not found. It comes with the installers; from source, build it "
                                    "with: cargo build --release -p zamex-gcs")
            return
        cfg = self.cfg()

        def job():  # plans that fail are a result, shown on the page, not a failed task
            plancheck.check_plans(cfg, gcs, target_ids)

        self.win.run(label, job)

    def _show_checks(self, cfg, df) -> dict:
        """The Checks column's values, and the alert below the table."""
        checks = plancheck.by_target(cfg, [str(t) for t in df["target_id"]]) if df is not None else {}
        failed = [r for t in checks.values() for r in t["failed"]]
        n_plans = sum(t["plans"] for t in checks.values())
        n_checked = sum(t["checked"] for t in checks.values())
        self.check_box.setVisible(bool(n_checked))
        if failed:
            self.check_box.setObjectName("alertBad")
            self.check_mark.setText("✖")
            self.check_mark.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {theme.BAD};")
            shown = "".join(f"<br><b>{r['plan'].replace('.waypoints', '')}</b>: {'; '.join(r['problems'])}"
                            for r in failed[:6])
            more = f"<br>… and {len(failed) - 6} more (see the activity log)" if len(failed) > 6 else ""
            self.check_text.setText(
                f"<b>{len(failed)} of {n_checked} checked flight plan{'s' if n_checked != 1 else ''} fail"
                f"{'s' if len(failed) == 1 else ''} a check</b>; zamex-gcs fly would refuse them.{shown}{more}"
                f"<br><span style='color:{theme.MUTED}'>Move the launch point (box above) and plan again, or change "
                "the limits under survey in the configuration.</span>")
        else:
            self.check_box.setObjectName("alertGood")
            self.check_mark.setText("✓")
            self.check_mark.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {theme.OK};")
            rest = n_plans - n_checked
            self.check_text.setText(f"<b>{n_checked} flight plan{'s' if n_checked != 1 else ''} passed every check"
                                    "</b>: geofence, altitude, distance from launch, flight length and mission "
                                    "structure." + (f" {rest} not checked yet, or changed since." if rest else ""))
        self.check_box.style().unpolish(self.check_box)  # the object name picks the colours
        self.check_box.style().polish(self.check_box)
        return checks

    def refresh(self):
        cfg = self.cfg()
        if cfg is None:
            return
        df = _read_csv(cfg.path("missions") / "mission_summary.csv")
        if df is not None:
            df = df[[c for c in ("target_id", "status", "area_km2", "n_lines", "line_km", "sorties", "flight_minutes",
                                 "max_range_m", "within_line_of_sight", "fence_file") if c in df.columns]]
        self._checks = self._show_checks(cfg, df)
        if df is not None:
            df.insert(1, "checks", [plancheck.label(self._checks[str(t)]) for t in df["target_id"]])
        set_table(self.missions, df)
        self._update_command()


# ---------------------------------------------------------------------------------------------
DRONE_FOLDER = "data/raw/drone"  # where `zamex grid-drone` writes grids and quick-look maps by default
FLIGHT_COLUMNS = ["flight_id", "start_utc", "duration_min", "distance_km", "max_alt_m", "min_battery_pct", "samples"]


def flight_coverage(flights: pd.DataFrame | None, missions: pd.DataFrame | None) -> pd.DataFrame | None:
    """Flights per target. zamex-gcs names each log after its plan (T001_sortie02.flight-<time>.csv), so a log
    is matched to its target and flight plan by name; a plan flown twice counts once under 'plans_flown'."""
    rows: dict[str, dict] = {}
    if missions is not None:
        for m in missions.to_dict("records"):
            rows[str(m["target_id"])] = {"target_id": str(m["target_id"]), "flight_plans": m.get("sorties"),
                                         "plans": set(), "logs": 0, "km_flown": 0.0}
    for f in (flights.to_dict("records") if flights is not None else []):
        match = re.match(r"(T\d+)_sortie(\d+)", str(f["flight_id"]))
        if not match:
            continue
        r = rows.setdefault(match[1], {"target_id": match[1], "flight_plans": None, "plans": set(), "logs": 0,
                                       "km_flown": 0.0})
        r["plans"].add(int(match[2]))
        r["logs"] += 1
        r["km_flown"] += float(f.get("distance_km") or 0.0)
    if not rows:
        return None
    out = pd.DataFrame([{"target_id": r["target_id"], "flight_plans": r["flight_plans"], "plans_flown": len(r["plans"]),
                         "logs": r["logs"], "km_flown": round(r["km_flown"], 2)} for r in rows.values()])
    out["flight_plans"] = out["flight_plans"].astype("Int64")
    return out


class GridSurveyDialog(QDialog):
    """Which columns of a drone sensor CSV to grid, and how finely (the options of `zamex grid-drone`)."""

    LON = {"lon", "long", "longitude", "x"}
    LAT = {"lat", "latitude", "y"}
    NOT_READINGS = LON | LAT | {"utc_s", "time", "timestamp", "time_boot_ms", "alt", "alt_m", "rel_alt_m",
                                "alt_msl_m", "heading_deg", "ground_speed_mps", "gps_fix", "satellites"}

    def __init__(self, parent, path: Path, line_spacing_m: float, inclination: float | None = None,
                 declination: float | None = None):
        super().__init__(parent)
        self.path = Path(path)
        self.setWindowTitle(f"Grid a sensor survey · {self.path.name}")
        self._inc_dec = (inclination, declination)
        head = pd.read_csv(self.path, nrows=200)
        cols = list(head.columns)
        numeric = [c for c in cols if pd.api.types.is_numeric_dtype(head[c])]
        readings = [c for c in numeric if c.lower() not in self.NOT_READINGS] or numeric or cols

        def pick(combo, items, wanted):
            combo.addItems(items)
            combo.setCurrentIndex(next((i for i, c in enumerate(items) if c.lower() in wanted), 0))
            return combo

        self.value = pick(QComboBox(), readings, {"mag_nt", "mag", "tmi", "total_field"})
        self.lon = pick(QComboBox(), cols, self.LON)
        self.lat = pick(QComboBox(), cols, self.LAT)
        self.cell = QDoubleSpinBox()
        self.cell.setRange(0.5, 500.0)
        self.cell.setDecimals(1)
        self.cell.setValue(5.0)
        self.cell.setSuffix(" m")
        self.radius = QDoubleSpinBox()
        self.radius.setRange(0.0, 5000.0)
        self.radius.setDecimals(1)
        self.radius.setSuffix(" m")
        self.radius.setSpecialValueText(f"automatic ({0.75 * line_spacing_m:g} m: 0.75 × line spacing)")
        self.name = QLineEdit()
        self.value.currentTextChanged.connect(self._name_hint)
        self._name_hint()

        form = QFormLayout(self)
        form.addRow("Reading to grid", self.value)
        form.addRow("Longitude column", self.lon)
        form.addRow("Latitude column", self.lat)
        form.addRow("Cell size", self.cell)
        form.addRow("Search radius", self.radius)
        form.addRow("Layer name", self.name)
        self._magnetics(form, cols)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _magnetics(self, form: QFormLayout, cols: list[str]) -> None:
        """Magnetometer corrections (zamex.magnetics), offered for every reading, ticked for magnetic ones."""
        head = QLabel("<b>Magnetics corrections</b>")
        self.has_time = any(c.lower() in ("utc_s", "time", "timestamp", "utc", "datetime", "gps_time", "time_s")
                            for c in cols)
        self.base = QLineEdit()
        self.base.setPlaceholderText("base-station CSV (time + nT), for the daily drift" if self.has_time
                                     else "needs a time column in the survey file")
        self.base.setEnabled(self.has_time)
        browse = QPushButton("Browse…")
        browse.setEnabled(self.has_time)
        browse.clicked.connect(self._browse_base)
        base_row = QHBoxLayout()
        base_row.addWidget(self.base, 1)
        base_row.addWidget(browse)
        self.heading = QCheckBox("Heading: remove the level shift per flight direction")
        self.level = QCheckBox("Level each flight line against its neighbours")
        self.rtp = QCheckBox("Also write the grid reduced to the pole")
        self.inc, self.dec = QDoubleSpinBox(), QDoubleSpinBox()
        for box, lo, hi, tip in ((self.inc, -90.0, 90.0, "Inclination of the Earth's field here, degrees (negative "
                                  "south of the magnetic equator)"),
                                 (self.dec, -180.0, 180.0, "Declination, degrees east of true north")):
            box.setRange(lo, hi)
            box.setDecimals(1)
            box.setSuffix("°")
            box.setToolTip(tip + "; from the NOAA or BGS magnetic field calculator for the survey date")
        inc, dec = self._inc_dec
        self.inc.setValue(inc if inc is not None else 0.0)
        self.dec.setValue(dec if dec is not None else 0.0)
        rtp_row = QHBoxLayout()
        rtp_row.addWidget(self.rtp)
        rtp_row.addWidget(QLabel("I"))
        rtp_row.addWidget(self.inc)
        rtp_row.addWidget(QLabel("D"))
        rtp_row.addWidget(self.dec)
        rtp_row.addStretch(1)
        self.rtp.toggled.connect(lambda on: (self.inc.setEnabled(on), self.dec.setEnabled(on)))
        self.inc.setEnabled(False)
        self.dec.setEnabled(False)
        form.addRow(head)
        form.addRow("Diurnal", base_row)
        form.addRow("", self.heading)
        form.addRow("", self.level)
        form.addRow("", rtp_row)
        self.value.currentTextChanged.connect(self._magnetic_defaults)
        self._magnetic_defaults()

    def _magnetic_defaults(self, *_):
        magnetic = any(k in self.value.currentText().lower() for k in ("mag", "tmi", "_nt", "nt_"))
        self.heading.setChecked(magnetic)
        self.level.setChecked(magnetic)

    def _browse_base(self):
        path, _ = QFileDialog.getOpenFileName(self, "Base-station magnetometer record", str(self.path.parent),
                                              "CSV (*.csv);;All files (*)")
        if path:
            self.base.setText(path)

    def mag_options(self) -> dict:
        rtp = self.rtp.isChecked()
        return {"diurnal": self.base.text().strip() or None, "heading": self.heading.isChecked(),
                "level": self.level.isChecked(), "rtp": rtp, "inc": self.inc.value() if rtp else None,
                "dec": self.dec.value() if rtp else None}

    def _name_hint(self):
        self.name.setPlaceholderText(f"drone_{self.value.currentText()}_{self.path.stem}")

    def options(self) -> dict:
        return {"value_col": self.value.currentText(), "lon_col": self.lon.currentText(),
                "lat_col": self.lat.currentText(), "cell_m": self.cell.value(),
                "radius_m": self.radius.value() or None, "name": self.name.text().strip() or None}


class DroneDataPage(Page):
    title = "Drone data"
    intro = ("Bring the flights back. Flight logs written by zamex-gcs go into the data hub’s flights layer. A drone "
             "sensor survey (a CSV with longitude, latitude and a reading, such as a magnetometer export) is gridded "
             "into a GeoTIFF with a quick-look map. Magnetometer readings can be corrected on the way (daily drift "
             "from a base station, heading, line levelling) and the grid reduced to the pole.")

    def __init__(self, win):
        super().__init__(win)
        self.add_action("Import flight logs…", self.import_logs, tip="The CSV flight logs that zamex-gcs writes",
                        primary=True)
        self.add_action("Grid a sensor survey…", self.choose_survey,
                        tip="Inverse-distance gridding of one reading column (the same code as zamex grid-drone)")
        self.add_action("Open drone folder", lambda: open_path(self._drone_dir()))
        self.finish_actions()
        self._grid_files: list[str] = []

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        left = QSplitter(Qt.Orientation.Vertical)
        left.setChildrenCollapsible(False)
        self.flights, self.coverage = table(), table()
        left.addWidget(Card("Flights", "from zamex-gcs flight logs", self.flights))
        left.addWidget(Card("Flights per target", "logs are matched to flight plans by name", self.coverage))
        split.addWidget(left)
        right = Card("Sensor grids", "select one to see its map")
        self.grids = table()
        self.grids.setMaximumHeight(130)
        self.grids.selectionModel().selectionChanged.connect(lambda *_: self._show_grid())
        right.body.addWidget(self.grids)
        self.map = ImageView("The map of a gridded survey appears here.")
        right.body.addWidget(self.map, 1)
        split.addWidget(right)
        split.setSizes([600, 580])
        self.layout_.addWidget(split, 1)

    def _drone_dir(self) -> Path:
        folder = self.cfg().resolve(DRONE_FOLDER)
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def import_logs(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "zamex-gcs flight logs", str(Path.home()),
                                                "Flight logs (*.csv);;All files (*)")
        if paths:
            self.ingest_logs(paths)

    def ingest_logs(self, paths) -> None:
        self.win.run("Import flight logs", run_cli,
                     ["ingest-flight", "-c", str(self.win.cfg_path), "--log", *map(str, paths)])

    def choose_survey(self):
        path, _ = QFileDialog.getOpenFileName(self, "Drone sensor survey (CSV with longitude, latitude and readings)",
                                              str(Path.home()), "CSV (*.csv);;All files (*)")
        if not path:
            return
        try:
            s = self.cfg().survey
            dlg = GridSurveyDialog(self, Path(path), s.line_spacing_m, s.mag_inclination_deg, s.mag_declination_deg)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Grid a sensor survey", f"Could not read {Path(path).name}:\n\n{e}")
            return
        if dlg.exec():
            self.grid_survey(path, **dlg.options(), **dlg.mag_options())

    def grid_survey(self, path, value_col: str, lon_col: str = "lon", lat_col: str = "lat", cell_m: float = 5.0,
                    radius_m: float | None = None, name: str | None = None, diurnal: str | None = None,
                    heading: bool = False, level: bool = False, rtp: bool = False, inc: float | None = None,
                    dec: float | None = None) -> None:
        args = ["grid-drone", "-c", str(self.win.cfg_path), "--input", str(path), "--value-col", value_col,
                "--lon-col", lon_col, "--lat-col", lat_col, "--cell", f"{cell_m:g}"]
        if radius_m:
            args += ["--radius", f"{radius_m:g}"]
        if name:
            args += ["--name", name]
        if diurnal:
            args += ["--diurnal", diurnal]
        args += ["--heading"] * heading + ["--level"] * level
        if rtp:
            args += ["--rtp", "--inc", f"{inc:g}", "--dec", f"{dec:g}"]
        self.win.run(f"Grid {Path(path).name} ({value_col})", run_cli, args)

    def _show_grid(self):
        rows = self.grids.selectionModel().selectedRows()
        if not self._grid_files:
            self.map.set_image(None)
            return
        stored = Path(self._grid_files[rows[0].row() if rows else 0])
        png = stored.with_suffix(".png")
        if not png.exists():  # the project folder was moved: look in its drone folder
            png = self.cfg().resolve(DRONE_FOLDER) / png.name
        self.map.set_image(png)

    def refresh(self):
        cfg = self.cfg()
        if cfg is None:
            return
        from zamex.hub import Hub

        hub = Hub(cfg)
        flights = None
        if hub.has_vector("flights"):
            f = pd.DataFrame(hub.read_vector("flights").drop(columns="geometry"))
            flights = f[[c for c in FLIGHT_COLUMNS if c in f.columns]].sort_values("start_utc").reset_index(drop=True)
        set_table(self.flights, flights)
        set_table(self.coverage, flight_coverage(flights, _read_csv(cfg.path("missions") / "mission_summary.csv")))
        cat = hub.catalog()
        grids = cat[cat["source"] == "drone survey"].sort_values("ingested_utc", ascending=False) if len(cat) else cat
        self._grid_files = [str(p) for p in grids["stored_as"]] if len(grids) else []
        set_table(self.grids, grids[["name", "summary", "ingested_utc"]].reset_index(drop=True) if len(grids) else None)
        self._show_grid()


# ---------------------------------------------------------------------------------------------
class FieldPage(Page):
    title = "Field sampling"
    intro = ("Soil-sampling plan over the targets: sample sites, check-digit sample IDs, duplicates and QC inserts. "
             "Crews use the phone form (ODK Collect / KoboToolbox) or the QField project, which works offline with the "
             "satellite and road basemap. Import their records here: every record is checked and problems are listed.")

    def __init__(self, win):
        super().__init__(win)
        self.add_action("Plan soil sampling", lambda: self.win.run(
            "Plan soil sampling", run_cli, ["field-plan", "-c", str(self.win.cfg_path)]))
        self.add_action("Download offline basemap", self.basemap, tip="Needs internet: Sentinel-2 image + OpenStreetMap roads")
        self.add_action("Open QField folder", lambda: open_path(self.cfg().path("field") / "plan" / "qfield"))
        self.add_action("Open phone form (XLSForm)", lambda: open_path(self.cfg().path("field") / "plan" / "zamex_soil_form.xlsx"))
        self.add_action("Import field records…", self.import_records, primary=True)
        self.demo_btn = self.add_action("Run field-season demo", lambda: self.win.run(
            "Field-season demo (synthetic)", run_cli, ["demo-field", "-c", str(self.win.cfg_path)]),
            tip="Synthetic: plan, simulated crews, pXRF and lab, QA/QC, anomalies, retraining")
        self.finish_actions()
        outer = QSplitter(Qt.Orientation.Horizontal)
        outer.setChildrenCollapsible(False)
        split = QSplitter(Qt.Orientation.Vertical)
        split.setChildrenCollapsible(False)
        self.plan, self.issues = table(), table()
        self.plan.setToolTip("Click a target to show it on the site map")
        self.issues.setToolTip("Click a problem to find its site on the map")
        split.addWidget(Card("Sampling plan", "sample sites per target, with QC inserts", self.plan))
        self.issues_card = Card("Field-record problems", "latest import", self.issues)
        split.addWidget(self.issues_card)
        outer.addWidget(split)
        outer.addWidget(self._site_card())
        outer.setSizes([620, 500])
        self.layout_.addWidget(outer, 1)
        self.plan.selectionModel().selectionChanged.connect(lambda *_: self._plan_selected())
        self.issues.selectionModel().selectionChanged.connect(lambda *_: self._issue_selected())
        self._sites_key = None

    # ---- the site map -------------------------------------------------------------------------
    def _site_card(self) -> Card:
        card = Card("Sample sites")
        self.site_target = QComboBox()
        self.site_target.setToolTip("Zoom to one target's sites")
        self.site_target.currentIndexChanged.connect(lambda *_: self._target_chosen())
        card.head.insertWidget(1, self.site_target)
        self.sitemap = SiteMap()
        self.sitemap.site_clicked.connect(self._site_clicked)
        card.body.addWidget(self.sitemap, 1)
        foot = QVBoxLayout()
        foot.setContentsMargins(12, 6, 12, 9)
        foot.setSpacing(3)
        dots = "".join(f"<span style='color:{c}'>●</span> {n}&nbsp;&nbsp; " for n, c in STATUS_COLOURS.items())
        rings = "".join(f"<span style='color:{c}'>◯</span> {n}&nbsp;&nbsp; " for n, c in PROBLEM_COLOURS.items())
        legend = QLabel(dots + rings + f"<span style='color:{theme.MUTED}'>(rings: the latest import)</span>")
        legend.setObjectName("cardNote")
        self.site_info = QLabel("Click a site for its details.")
        self.site_info.setObjectName("muted")
        self.site_info.setWordWrap(True)
        self.site_info.setTextFormat(Qt.TextFormat.RichText)
        foot.addWidget(legend)
        foot.addWidget(self.site_info)
        card.body.addLayout(foot)
        self.sites_card = card
        return card

    def _refresh_sites(self, cfg) -> None:
        field = cfg.path("field")
        files = [field / "plan" / "planned_samples.csv", cfg.path("hub"),
                 cfg.path("hub").parent / "tables" / "skipped_sites.csv", *sorted((field / "qa").glob("*_issues.csv"))]
        key = tuple((str(f), f.stat().st_mtime_ns) for f in files if f.exists())
        if key == self._sites_key:
            return
        self._sites_key = key
        data = site_data(cfg)
        chosen = self.site_target.currentData()
        self.sitemap.set_data(data)
        self.site_target.blockSignals(True)
        self.site_target.clear()
        self.site_target.addItem("All targets", None)
        for tid in (data["areas"] if data else {}):
            self.site_target.addItem(tid, tid)
        i = self.site_target.findData(chosen) if chosen is not None else -1
        # the previous choice, else the first target: with every target at once the sites merge into blobs
        self.site_target.setCurrentIndex(i if i >= 0 else min(1, self.site_target.count() - 1))
        self.site_target.blockSignals(False)
        self._target_chosen()

    def _target_chosen(self) -> None:
        tid = self.site_target.currentData()
        self.sitemap.zoom_to_target(tid)
        data = self.sitemap.data
        if data is None:
            self.sites_card.note.setText("")
            return
        s = data["sites"] if tid is None else data["sites"][data["sites"]["target_id"] == tid]
        done, skipped = int((s["status"] == "collected").sum()), int((s["status"] == "skipped").sum())
        self.sites_card.note.setText(f"{done} of {len(s)} sites collected"
                                     + (f" · {skipped} skipped" if skipped else ""))

    def _plan_selected(self) -> None:
        rows = self.plan.selectionModel().selectedRows()
        df = self.plan.model().frame()
        if rows and len(df) and "target_id" in df:
            i = self.site_target.findData(str(df.iloc[rows[0].row()]["target_id"]))
            self.site_target.setCurrentIndex(max(i, 0))

    def _issue_selected(self) -> None:
        rows = self.issues.selectionModel().selectedRows()
        df = self.issues.model().frame()
        if rows and len(df) and "sample_id" in df:
            sid = str(df.iloc[rows[0].row()]["sample_id"])
            if sid in self.sitemap.items:
                self.sitemap.select_site(sid)
                self.sitemap.zoom_to_site(sid)
                self._site_clicked(sid)

    def _site_clicked(self, sid: str) -> None:
        r = self.sitemap.site(sid) if sid else None
        if r is None:
            self.site_info.setText("Click a site for its details.")
            return
        colour = STATUS_COLOURS[r["status"]]
        text = f"<b>{sid}</b> · {r['target_id']} · <span style='color:{colour}'>{r['status']}</span>"
        if r["status"] == "collected":
            when = str(r.get("collected_at") or "")[:16]
            dist = r.get("distance_from_plan_m")
            text += (f" {when}" if when and when != "nan" else "") + \
                (f" · {dist:.0f} m from the planned site" if dist == dist and dist is not None else "")
        if r["problem"] in PROBLEM_COLOURS:
            text += f"<br><span style='color:{PROBLEM_COLOURS[r['problem']]}'>{r['problem']}: {r['detail']}</span>"
        self.site_info.setText(text)

    def basemap(self):
        if QMessageBox.question(self, "Offline basemap",
                                "Download a Sentinel-2 satellite image and OpenStreetMap roads, rivers and places for "
                                "the plan area (about 10 MB, needs internet)? The study-area rectangle is sent to the "
                                "Copernicus catalogue and the OpenStreetMap Overpass service.") \
                == QMessageBox.StandardButton.Yes:
            self.win.run("Download offline basemap", run_cli, ["field-basemap", "-c", str(self.win.cfg_path)])

    def import_records(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Field records (Kobo/ODK export or QField samples.gpkg)",
                                                str(Path.home()), "Field records (*.csv *.xlsx *.gpkg);;All files (*)")
        if paths:
            self.win.run("Import field records", run_cli, ["field-ingest", "-c", str(self.win.cfg_path), "--input", *paths])

    def refresh(self):
        cfg = self.cfg()
        if cfg is None:
            return
        self.demo_btn.setVisible("truth" in cfg.paths)
        planned = _read_csv(cfg.path("field") / "plan" / "planned_samples.csv")
        if planned is not None:
            planned = (planned.groupby("target_id")["qc_type"].value_counts().unstack(fill_value=0).reset_index())
        set_table(self.plan, planned)
        issues = sorted((cfg.path("field") / "qa").glob("*_issues.csv"), key=lambda p: p.stat().st_mtime)
        set_table(self.issues, _read_csv(issues[-1]) if issues else None)
        self.issues_card.note.setText(issues[-1].name.replace("_issues.csv", "") if issues else "no import yet")
        self._refresh_sites(cfg)


# ---------------------------------------------------------------------------------------------
class GeochemPage(Page):
    title = "Geochemistry"
    intro = ("Import portable-XRF exports and laboratory assay sheets, calibrate the pXRF against the lab, check the "
             "certified reference materials, blanks and duplicates, and map soil anomalies. Anomalies can be added to "
             "the model as extra training examples: tick ‘Learn from soil anomalies’ on the Prospectivity page and "
             "train again.")

    def __init__(self, win):
        super().__init__(win)
        self.add_action("Import pXRF files…", lambda: self._import("pxrf-ingest", "pXRF exports"))
        self.add_action("Import lab assays…", lambda: self._import("lab-ingest", "Lab assay sheets"))
        self.add_action("Calibrate pXRF", lambda: self.win.run(
            "Calibrate pXRF against the lab", run_cli, ["pxrf-calibrate", "-c", str(self.win.cfg_path)]))
        self.add_action("Run QA/QC…", self.qaqc)
        self.add_action("Find soil anomalies", lambda: self.win.run(
            "Find soil anomalies", run_cli, ["soil-anomalies", "-c", str(self.win.cfg_path)]), primary=True)
        self.finish_actions()
        self.layout_.addLayout(self._anomaly_options())
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(10)
        self.summary = QLabel("No geochemistry yet.")
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.TextFormat.RichText)
        ll.addWidget(Card("In the hub", widget=self.summary, padded=True))
        self.geo_tabs = QTabWidget()
        self.geo_tabs.setDocumentMode(True)
        qa = QWidget()
        ql = QVBoxLayout(qa)
        ql.setContentsMargins(12, 10, 12, 10)
        ql.setSpacing(8)
        self.qa_text = QLabel()
        self.qa_text.setObjectName("muted")
        self.qa_text.setWordWrap(True)
        self.qa_bars = PassBars()
        self.qa_failures = table()
        self.qa_failures.setToolTip("Every check that failed, worst first; the QA/QC report has all of them")
        self.qa_failures_label = QLabel("<b>Failed checks</b>")
        report = self.win.button("Open QA/QC report",
                                 lambda: open_path(self.cfg().path("field") / "qa" / "qaqc_report.xlsx"))
        row = QHBoxLayout()
        row.addWidget(report)
        row.addStretch(1)
        for w in (self.qa_text, self.qa_bars, self.qa_failures_label):
            ql.addWidget(w)
        ql.addWidget(self.qa_failures, 1)
        ql.addLayout(row)
        self.geo_tabs.addTab(qa, "QA/QC")
        cal = QWidget()
        cl = QVBoxLayout(cal)
        cl.setContentsMargins(0, 0, 0, 0)
        formula = QLabel("log10 lab = a + b × log10 pXRF, fitted on samples measured both ways")
        formula.setObjectName("cardNote")
        formula.setContentsMargins(12, 8, 12, 4)
        self.calibration = table()
        cl.addWidget(formula)
        cl.addWidget(self.calibration, 1)
        self.geo_tabs.addTab(cal, "pXRF calibration")
        bt = QWidget()
        bl = QVBoxLayout(bt)
        bl.setContentsMargins(12, 10, 12, 10)
        self.batch_text = QLabel()
        self.batch_text.setWordWrap(True)
        self.batch_text.setTextFormat(Qt.TextFormat.RichText)
        self.batch_chart = ImageView("Run QA/QC on results from two or more batches to see the control chart.")
        self.batch_chart.setMinimumSize(320, 200)
        bl.addWidget(self.batch_text)
        bl.addWidget(self.batch_chart, 1)
        self.geo_tabs.addTab(bt, "Batches")
        ll.addWidget(Card(None, widget=self.geo_tabs), 1)
        split.addWidget(left)
        self.map = ImageView("The soil anomaly map appears here.")
        self.map_card = Card("Soil anomalies", "one panel per target", self.map)
        split.addWidget(self.map_card)
        split.setSizes([470, 690])
        self.layout_.addWidget(split, 1)

    def _anomaly_options(self) -> QHBoxLayout:
        self._loading = False
        row = QHBoxLayout()
        row.addWidget(QLabel("<b>Anomalies</b>"))
        row.addWidget(QLabel("Pathfinders"))
        self.pathfinders = QLineEdit()
        self.pathfinders.setPlaceholderText("e.g. Co, As")
        self.pathfinders.setMaximumWidth(140)
        self.pathfinders.setToolTip("Elements combined with the main one into a single anomaly index (each as a robust "
                                    "z-score against its own ground type). Blank: the main element alone")
        self.pathfinders.editingFinished.connect(self._save_anomaly_options)
        self.by_ground = QCheckBox("Threshold per ground type")
        self.by_ground.setToolTip("Laterite carries a higher background than residual soil, Kalahari sand a lower "
                                  "one: give each horizon recorded on the form its own threshold")
        self.by_ground.toggled.connect(self._save_anomaly_options)
        self.anomaly_note = QLabel()
        self.anomaly_note.setObjectName("muted")
        for w in (self.pathfinders, self.by_ground, self.anomaly_note):
            row.addWidget(w)
        row.addStretch(1)
        return row

    def _save_anomaly_options(self, *_):
        cfg = self.cfg()
        if self._loading or cfg is None:
            return
        wanted = {"pathfinders": [p.strip().capitalize() for p in re.split(r"[,;\s]+", self.pathfinders.text())
                                  if p.strip()],
                  "anomaly_group_by": "horizon" if self.by_ground.isChecked() else ""}
        if all(getattr(cfg.field, k) == v for k, v in wanted.items()):
            return
        raw = proj.read_config(self.win.cfg_path)
        raw.setdefault("field", {}).update(wanted)
        try:
            proj.write_config(self.win.cfg_path, raw)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Anomaly options not saved", str(e))
        self.refresh()

    def _refresh_batches(self, q: dict | None, qa: Path) -> None:
        series = (q or {}).get("batch_series", [])
        chart = qa / (q or {}).get("control_chart") if q and q.get("control_chart") else None
        self.batch_chart.set_image(chart if chart is not None and chart.exists() else None)
        if not series:
            self.batch_text.setText(f"<span style='color:{theme.MUTED}'>CRM results batch by batch (lab jobs, pXRF "
                                    "days) appear here once QA/QC has run on two or more batches.</span>")
            self.geo_tabs.setTabText(2, "Batches")
            return
        flagged = [s for s in series if s["flagged"]]
        flagged.sort(key=lambda s: s["source"] == "pxrf_raw")  # real alerts first
        lines = []
        for s in flagged:
            last = s["latest"]
            what = (f"<b>{QA_SOURCES.get(s['source'], s['source'])}, {s['crm']} {s['element']}</b>: {s['flagged']} of "
                    f"{s['batches']} batches flagged; latest {last['batch']} reads {last['mean_recovery_pct']} %")
            if s["source"] == "pxrf_raw":  # uncalibrated: expected to be off, and calibration takes care of it
                lines.append(f"<span style='color:{theme.MUTED}'>● {what} (uncalibrated, so expected)</span>")
                continue
            colour = theme.WARN if s["status"] in ("drift", "trend") else "#b91c1c"
            lines.append(f"<span style='color:{colour}'>●</span> {what} ({last['note']})")
        ok = len(series) - len(flagged)
        if ok:
            lines.append(f"<span style='color:{theme.MUTED}'>{ok} other CRM series steady.</span>")
        self.batch_text.setText("<br>".join(lines))
        real = [s for s in flagged if s["source"] != "pxrf_raw"]  # raw pXRF is expected to be off
        self.geo_tabs.setTabText(2, f"Batches ({len(real)} alert{'s' if len(real) != 1 else ''})" if real
                                 else "Batches ✓")

    def _refresh_qaqc(self, qa: Path) -> None:
        """The QA/QC tab from qaqc_summary.json: a bar per check and data source, and every failed check."""
        saved = qa / "qaqc_summary.json"
        report = qa / "qaqc_report.xlsx"
        if not saved.exists():
            self._refresh_batches(None, qa)
            self.qa_bars.set_cells({})
            set_table(self.qa_failures, None)
            self.qa_failures_label.hide()
            self.qa_failures.hide()
            self.geo_tabs.setTabText(0, "QA/QC")
            self.qa_text.setText(
                f"Report written {datetime.fromtimestamp(report.stat().st_mtime):%d %b %Y, %H:%M}; run QA/QC again "
                "to see its results here." if report.exists() else
                "No QA/QC yet: ‘Run QA/QC…’ with a CSV of your certified reference values "
                "(crm, element, value, unit).")
            return
        q = json.loads(saved.read_text())
        self._refresh_batches(q, qa)
        cells = {}
        for check, what in (("crm", "CRM recovery"), ("blanks", "Blanks"), ("duplicates", "Duplicates")):
            for source in ("lab", "pxrf_calibrated", "pxrf_raw"):
                s = q.get("summary", {}).get(source, {}).get(check) or {}
                if s.get("n_checks"):
                    cells[(what, QA_SOURCES[source])] = (int(s["n_passed"]), int(s["n_checks"]))
        self.qa_bars.set_cells(cells)
        failures = pd.DataFrame(q.get("failures", []), columns=["source", "check", "sample", "element", "detail"])
        failures["source"] = failures["source"].map(lambda v: QA_SOURCES.get(v, v))
        failures["check"] = failures["check"].map(lambda v: QA_CHECKS.get(v, v))
        set_table(self.qa_failures, failures if len(failures) else None)
        n_failed = sum(total - passed for passed, total in cells.values())
        self.qa_failures_label.setVisible(bool(len(failures)))
        self.qa_failures.setVisible(bool(len(failures)))
        self.geo_tabs.setTabText(0, f"QA/QC ({n_failed} failed)" if n_failed else "QA/QC ✓")
        try:
            when = f"{datetime.fromisoformat(q['written_utc']).astimezone():%d %b %Y, %H:%M}"
        except (KeyError, ValueError):
            when = ""
        self.qa_text.setText(f"Run {when} with {q.get('crm_values', '?')}. Pass: CRMs within ±20 % of certified · "
                             f"blanks below {q.get('blank_limit_ppm', 20):g} ppm · duplicates HARD ≤ 20 %."
                             + ("" if n_failed else " Everything passed."))
        self.qa_text.setToolTip("\n".join(f"{k}: {v}" for k, v in q.get("criteria", {}).items()))

    def _import(self, cmd, what):
        paths, _ = QFileDialog.getOpenFileNames(self, what, str(Path.home()),
                                                "Spreadsheets (*.csv *.xlsx *.txt *.tsv);;All files (*)")
        if paths:
            self.win.run(f"Import {what}", run_cli, [cmd, "-c", str(self.win.cfg_path), "--input", *paths])

    def qaqc(self):
        path, _ = QFileDialog.getOpenFileName(self, "Certified reference values (CSV: crm, element, value, unit)",
                                              str(self.win.project_root()), "CSV (*.csv)")
        if path:
            self.win.run("QA/QC", run_cli, ["qaqc", "-c", str(self.win.cfg_path), "--crm-values", path])

    def refresh(self):
        cfg = self.cfg()
        if cfg is None:
            return
        qa = cfg.path("field") / "qa"
        cal = qa / "pxrf_calibration.json"
        rows = None
        if cal.exists():
            from zamex.field.geochem import load_calibration

            rows = pd.DataFrame([{"element": el, "b": round(c["slope"], 3), "a": round(c["intercept"], 3),
                                  "R²": round(c["r2"], 3), "n": c["n"]}
                                 for el, c in load_calibration(cal).items() if isinstance(c, dict) and "slope" in c])
        set_table(self.calibration, rows)
        tables = cfg.path("hub").parent / "tables"
        parts = [f"<b style='font-size:16px'>{len(pd.read_csv(tables / f'{name}.csv')):,}</b> {label}"
                 for name, label in (("pxrf_samples", "pXRF samples"), ("lab_assays", "lab-assayed samples"))
                 if (tables / f"{name}.csv").exists()]
        self.summary.setText("<br>".join(parts) if parts else "No geochemistry yet: import pXRF or lab results.")
        self._refresh_qaqc(qa)
        folder = cfg.path("field") / "maps"
        maps = sorted([*folder.glob("soil_*_log10.png"), *folder.glob("soil_*_index.png")],
                      key=lambda p: p.stat().st_mtime) if folder.exists() else []
        note = "one panel per target"
        if maps:
            parts = maps[-1].stem.split("_")[1:]
            note = f"{parts[0]}, log10 ppm" if parts[-1] == "log10" else f"index of {', '.join(parts[:-1])}"
        self.map_card.note.setText(note)
        self.map.set_image(maps[-1] if maps else None)
        self._loading = True
        try:
            self.pathfinders.setText(", ".join(cfg.field.pathfinders))
            self.by_ground.setChecked(bool(cfg.field.anomaly_group_by))
        finally:
            self._loading = False
        el = cfg.field.element or cfg.model.commodity
        self.anomaly_note.setText(f"main element {el}" + (f"; ground type from ‘{cfg.field.anomaly_group_by}’"
                                                          if cfg.field.anomaly_group_by else ""))
