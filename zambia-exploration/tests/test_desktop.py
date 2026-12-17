"""zamex Desktop: project helpers, and the window driving a real (small) run headlessly."""

import json
import os
import re
import sys
import textwrap
import time

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Polygon

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from zamex.app import project as proj  # noqa: E402
from zamex.config import Config  # noqa: E402


def test_new_project_and_add_data(tmp_path):
    cfg = proj.create_project(tmp_path / "Pilot", "Kafue pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=200)
    c = Config.load(cfg)
    assert c.name == "kafue_pilot" and c.rasters == [] and c.root == (tmp_path / "Pilot").resolve()

    src = tmp_path / "incoming"
    src.mkdir()
    with rasterio.open(src / "TMI grid.tif", "w", driver="GTiff", width=4, height=4, count=1, dtype="float32",
                       crs="EPSG:32735", transform=from_origin(590000, 8620000, 100, 100)) as d:
        d.write(np.ones((1, 4, 4), dtype="float32"))
    assert proj.add_data_file(cfg, src / "TMI grid.tif", "Magnetics grid (total magnetic intensity)") == "mag_tmi"
    pd.DataFrame({"name": ["A"], "commodity": ["Cu-Co"], "Long": [27.8], "Lat": [-12.5]}).to_csv(src / "occ.csv", index=False)
    assert "Long" in proj.columns_of(src / "occ.csv")
    proj.add_data_file(cfg, src / "occ.csv", "Mineral occurrences (points or CSV)", field="commodity",
                       lon_col="Long", lat_col="Lat")
    gpd.GeoDataFrame({"UNIT": ["Lower Roan"]}, geometry=[Polygon([(0, 0), (1, 0), (1, 1)])], crs="EPSG:4326") \
        .to_file(src / "geology.shp")
    proj.add_data_file(cfg, src / "geology.shp", "Geological map (polygons)", field="UNIT")

    c = Config.load(cfg)
    assert [r.name for r in c.rasters] == ["mag_tmi"] and c.rasters[0].derivatives == ["hgm", "tilt"]
    assert c.occurrences.lon_col == "Long" and c.lithology.field == "UNIT"
    assert (tmp_path / "Pilot" / "data" / "raw" / "geology" / "geology.dbf").exists(), "shapefile parts copied"
    assert {r["status"] for r in proj.layer_rows(cfg)} == {"found"}
    with pytest.raises(ValueError):  # longitude/latitude columns are required for a CSV
        proj.add_data_file(cfg, src / "occ.csv", "Mineral occurrences (points or CSV)", field="commodity")


def test_window_runs_the_demo_and_shows_results(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from zamex.app.widgets import run_cli
    from zamex.app.window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setOrganizationName("zamex-test")
    cfg = proj.create_demo_project(tmp_path / "Demo")
    raw = proj.read_config(cfg)
    raw["area"]["resolution_m"] = 800  # coarse and quick, yet a few separate targets
    raw["model"].update({"n_bags": 2, "n_estimators": 20, "n_folds": 2})
    raw["survey"].update({"max_targets": 1, "line_spacing_m": 400})
    proj.write_config(cfg, raw)

    win = MainWindow(project=cfg)
    win.run("demo", run_cli, ["demo", "-c", str(cfg)])
    win.wait()
    log = win.console.toPlainText()
    assert "demo: done" in log and "Generating SYNTHETIC" in log, log[-2000:]

    pros = win.pages["Prospectivity"]
    assert "cross-validation AUC" in pros.metrics.text()
    assert pros.targets.model().rowCount() > 0
    report = json.loads((Config.load(cfg).path("outputs") / "model_report.json").read_text())
    assert report["settings"]["algorithm"] == "random_forest" and report["settings"]["n_bags"] == 2
    assert "Trained with: Random forest, 2 bags" in pros.metrics.text() and "differ" not in pros.metrics.text()
    pros.bags.setValue(3)
    pros.bags.editingFinished.emit()
    assert Config.load(cfg).model.n_bags == 3
    assert "differ from the ones this model was trained with" in pros.metrics.text()
    pros.bags.setValue(2)
    pros.bags.editingFinished.emit()
    assert "differ" not in pros.metrics.text()
    assert win.pages["Drone survey"].missions.model().rowCount() == 1
    st = win.step_status  # the sidebar and Start page, read from the project's files
    assert st["Prospectivity"].state == "done" and st["Drone survey"].state == "done"
    assert st["Drone data"].state == "todo" and win.nav.items["Prospectivity"][2].text() == "✓"
    from zamex.app.status import next_step

    assert next_step(st) == ("Drone data", "import the flight logs after flying")
    assert win.pages["Start"].next_button.text() == "Open Drone data"
    _check_the_map(win, cfg, monkeypatch)
    _check_validation(win, cfg, monkeypatch)

    # the run history: train again with one more bag, and both runs are listed, latest first
    runs = pros.runs.model().frame()
    assert runs["run"].tolist() == [1] and runs["changes"].iloc[0].startswith("first recorded run")
    pros.bags.setValue(3)
    pros.bags.editingFinished.emit()
    win.run("train", run_cli, ["train", "-c", str(cfg)])
    win.wait()
    runs = pros.runs.model().frame()
    assert runs["run"].tolist() == [2, 1] and runs["changes"].iloc[0] == "2 → 3 bags"
    assert json.loads((Config.load(cfg).path("outputs") / "model_report.json").read_text())["run"] == 2
    assert pros.quality.note.text().startswith("run 2 · trained")

    from zamex.app.resources import gcs_binary

    if gcs_binary() is not None:  # the real zamex-gcs, where it has been built: its --json output end to end
        drone = win.pages["Drone survey"]
        drone.check_all()
        win.wait()
        labels = drone.missions.model().frame()["checks"].tolist()
        assert labels and all(re.fullmatch(r"[✓✖] \d+/\d+", label) for label in labels), labels
        saved = json.loads((Config.load(cfg).path("missions") / "plan_checks.json").read_text())
        assert saved and all(r["fenced"] and r["max_range_m"] > 0 for r in saved.values())
    assert win.save_screenshots(tmp_path / "shots") == 0 and len(list((tmp_path / "shots").glob("*.png"))) == 7


def _check_the_map(win, cfg, monkeypatch):
    """The Prospectivity page's interactive map, on the demo's trained model."""
    from PySide6.QtCore import QPointF

    from zamex.app import pages

    pros, c = win.pages["Prospectivity"], Config.load(cfg)
    m = pros.mapview
    assert m.data is not None and len(m.target_items) == pros.targets.model().rowCount() >= 3
    assert {"targets", "occurrences", "faults"} <= set(m.groups)
    ids = sorted(m.target_items)
    p = m.data["targets"].set_index("target_id").geometry[ids[0]].representative_point()
    assert m.target_at(QPointF(p.x, -p.y)) == ids[0], "a click inside a target finds it"
    assert m.value_at(p.x, p.y) is not None and " · score " in m.readout(p.x, p.y)
    pros.layer_boxes["targets"].setChecked(False)
    assert not m.groups["targets"].isVisible() and m.target_at(QPointF(p.x, -p.y)) == ""
    pros.layer_boxes["targets"].setChecked(True)
    pros.band_group.button(1).click()
    assert m.band == "uncertainty" and m.range[1] > m.range[0]
    pros.band_group.button(0).click()

    pros._select(ids[0])  # as a click on the map does
    assert not pros.popup.isHidden() and pros.pop_title.text() == ids[0]
    why = pros.pop_why.text()  # why it scores high: the inputs that raise its score most
    expl = pd.read_csv(c.path("outputs") / "target_explanations.csv", dtype={"target_id": str})
    top = expl[expl["target_id"] == ids[0]].nlargest(1, "contribution").iloc[0]
    assert "Why it scores high" in why and top["label"] in why and f"+{top['contribution']:.2f}" in why
    assert "main drivers" in pros.targets.model().frame().columns
    # the demo licence: drawn on the map, and each target's licence cover in the table and on its card
    assert "licences" in m.groups and pros.layer_boxes["licences"].isEnabled() and pros.layer_boxes["licences"].isChecked()
    words = pros.targets.model().frame().set_index("target_id")["licence"]
    assert all(w == "DEMO-HQ-LEL" or w.endswith("% in DEMO-HQ-LEL") or w == "outside" for w in words)
    card = pros.pop_detail.text()
    assert ("Inside DEMO-HQ-LEL" in card) if words[ids[0]] == "DEMO-HQ-LEL" else ("Outside your licences" in card
                                                                                   or "% inside" in card)
    assert pros.band_group.button(3).isEnabled() and pros.layer_boxes["sample_next"].isEnabled()
    assert not pros.layer_boxes["sample_next"].isChecked() and "sample_next" in m.groups
    pros.band_group.button(3).click()
    assert m.band == "sample_next" and "sample next" in m.readout(p.x, p.y)
    pros.band_group.button(0).click()
    row = pros.targets.selectionModel().selectedRows()[0].row()
    assert pros.targets.model().frame()["target_id"].iloc[row] == ids[0], "the table follows the map"
    opened = []
    monkeypatch.setattr(pages, "open_path", lambda path: opened.append(path))
    pros.report_for(ids[0])
    win.wait()
    assert opened == [c.path("outputs") / "reports" / f"{ids[0]}.pdf"] and opened[0].exists()
    before = m.transform().m11()
    m.zoom_to_target(ids[0])
    assert m.transform().m11() > before

    missions = c.path("missions") / "mission_summary.csv"
    planned = pd.read_csv(missions)["target_id"].tolist()
    other = next(t for t in ids if t not in planned)
    pros.plan_drone_for(other)
    win.wait()
    assert set(pd.read_csv(missions)["target_id"]) == set(planned) | {other}, "earlier flight plans are kept"

    soil = c.path("field") / "plan" / "planned_samples.csv"
    assert not soil.exists()
    pros.plan_soil_for(ids[0])  # no plan yet: planned straight away
    win.wait()
    first = pd.read_csv(soil)["sample_id"].tolist()
    assert ids[0] in set(pd.read_csv(soil)["target_id"])

    class Ask:  # the "re-plan and renumber?" question, answered without a modal dialog
        Icon = type("Icon", (), {"Warning": 0})
        StandardButton = type("StandardButton", (), {"Yes": 1, "No": 2})
        answer, default, text = 2, None, ""

        def __init__(self, _icon, _title, text, *_args):
            Ask.text = text

        def setDefaultButton(self, b):  # noqa: N802
            Ask.default = b

        def exec(self):
            return Ask.answer

    monkeypatch.setattr(pages, "QMessageBox", Ask)
    pros.plan_soil_for(ids[1])
    win.wait()
    assert Ask.default == 2 and "numbered again" in Ask.text
    assert pd.read_csv(soil)["sample_id"].tolist() == first, "No keeps the plan and its sample IDs"
    Ask.answer = 1
    pros.plan_soil_for(ids[1])
    win.wait()
    assert {ids[0], ids[1]} <= set(pd.read_csv(soil)["target_id"])

    # Retraining can renumber targets: plans older than targets.gpkg are out of date. The card says so, and
    # replacing them asks first.
    later = time.time() + 60
    os.utime(c.path("outputs") / "targets.gpkg", (later, later))
    pros._select(ids[2])
    assert "predate the last training" in pros.pop_detail.text() and pros.pop_drone.text() == "Plan drone survey"
    before = pd.read_csv(missions)["target_id"].tolist()
    Ask.answer = 2
    pros.plan_drone_for(ids[2])
    win.wait()
    assert pd.read_csv(missions)["target_id"].tolist() == before, "No keeps the old flight plans"
    Ask.answer = 1
    pros.plan_drone_for(ids[2])
    win.wait()
    assert pd.read_csv(missions)["target_id"].tolist() == [ids[2]]


def test_bundled_templates_match_the_cli_configs():
    """The app's templates are copies of config/*.yaml; keep them identical."""
    from pathlib import Path

    from zamex.app.resources import template

    root = Path(__file__).resolve().parents[1]
    assert template("demo.yaml").read_text() == (root / "config" / "demo.yaml").read_text()
    assert template("project.yaml").read_text() == (root / "config" / "pilot_area.yaml").read_text()


@pytest.mark.skipif(os.name == "nt" or getattr(os, "geteuid", lambda: 1)() == 0,
                    reason="needs POSIX permissions and a non-root user")
def test_window_survives_a_project_folder_it_may_not_read(tmp_path, monkeypatch):
    """macOS can refuse the app access to ~/Documents (the user clicked "Don't Allow"). Starting with,
    or opening, a project there must show a message, not crash the app."""
    from PySide6.QtWidgets import QApplication

    from zamex.app import window as window_mod
    from zamex.app.resources import can_see

    app = QApplication.instance() or QApplication([])
    app.setOrganizationName("zamex-test")
    shown = []

    class Box:  # records the warnings instead of opening modal dialogs
        @staticmethod
        def warning(_parent, _title, text):
            shown.append(text)

    monkeypatch.setattr(window_mod, "QMessageBox", Box)
    cfg = proj.create_project(tmp_path / "Locked", "Locked", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    (tmp_path / "Locked").chmod(0)
    try:
        assert not can_see(cfg)
        win = window_mod.MainWindow(project=cfg)  # the last project is unreadable at startup
        assert win.cfg_path is None
        assert win.set_project(cfg) is False and shown, "explains instead of crashing"
        assert str(cfg) not in win.recent_projects(as_str=True)
        win.close()
    finally:
        (tmp_path / "Locked").chmod(0o755)


# ---- Sentinel-2 card (Project & data) and the Drone data page --------------------------------------------------
def _check_validation(win, cfg, monkeypatch):
    """Validate…: the dialog's options, a run, and the Validation tab."""
    from zamex.app import pages

    pros, c = win.pages["Prospectivity"], Config.load(cfg)
    assert "Not validated yet" in pros.val_summary.text() and pros.lists.tabText(2) == "Validation"
    years = pages._discovery_years(c)
    assert len(years) > 10 and min(years) >= 1925, "the demo's occurrences carry discovery years"
    dlg = pages.ValidateDialog(pros, 2, years)
    assert dlg.args() == ["--by", "deposit", "--bags", "2", "--groups", "20"]
    dlg.method.setCurrentIndex(1)
    dlg.before.setValue(1990)
    assert dlg.args() == ["--by", "year", "--bags", "2", "--before", "1990"] and "later find" in dlg.hint.text()
    assert not pages.ValidateDialog(pros, 2, []).method.model().item(1).isEnabled(), "no years: by deposit only"

    shown = []
    monkeypatch.setattr(pages.ValidateDialog, "exec", lambda self: shown.append(self.args()) or 1)
    pros.validate()
    win.wait()
    assert shown == [["--by", "deposit", "--bags", "2", "--groups", "20"]]
    assert (c.path("outputs") / "validation_deposit.json").exists(), win.console.toPlainText()[-2000:]
    win.refresh_all()
    assert pros.lists.currentIndex() == 2 and pros.lists.tabText(2).startswith("Validation (")
    assert "each known deposit left out in turn" in pros.val_summary.text().lower()
    frame = pros.val_table.model().frame()
    assert len(frame) > 0 and "top % of area" in frame.columns


def _window(cfg):
    from PySide6.QtWidgets import QApplication

    from zamex.app.window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setOrganizationName("zamex-test")
    return MainWindow(project=cfg)


class _Box:
    """Records message boxes instead of opening modal dialogs (they would block a headless test)."""

    StandardButton = type("StandardButton", (), {"Yes": 1, "No": 0})

    def __init__(self, answer=0):
        self.shown, self.answer = [], answer

    def warning(self, _parent, _title, text):
        self.shown.append(text)

    information = warning

    def question(self, _parent, _title, text):
        self.shown.append(text)
        return self.answer


def test_register_rasters_only_inside_the_project(tmp_path):
    cfg = proj.create_project(tmp_path / "Pilot", "Pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    sat = tmp_path / "Pilot" / "data" / "raw" / "satellite"
    for name in ("iron_oxide", "ndvi"):
        (sat / f"{name}.tif").write_bytes(b"")
    names = proj.register_rasters(cfg, [sat / "iron_oxide.tif", sat / "ndvi.tif"], "test", "open")
    assert names == ["iron_oxide", "ndvi"]
    assert proj.register_rasters(cfg, [sat / "ndvi.tif"], "again") == ["ndvi"]  # replaced, not doubled
    c = Config.load(cfg)
    assert [(r.name, r.path, r.source) for r in c.rasters] == [
        ("iron_oxide", "data/raw/satellite/iron_oxide.tif", "test"), ("ndvi", "data/raw/satellite/ndvi.tif", "again")]
    assert c.rasters[0].licence == "open"
    with pytest.raises(ValueError, match="not inside the project"):
        proj.register_rasters(cfg, [tmp_path / "elsewhere.tif"], "test")


def test_sentinel2_indices_from_the_project_page(tmp_path, monkeypatch):
    from zamex.app import pages

    cfg = proj.create_project(tmp_path / "Pilot", "Pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    grid = Config.load(cfg).grid()
    tif = tmp_path / "download" / "pilot_s2_alteration.tif"
    tif.parent.mkdir()
    rng = np.random.default_rng(1)
    with rasterio.open(tif, "w", driver="GTiff", width=grid.width, height=grid.height, count=6, dtype="float32",
                       crs=grid.crs, transform=grid.transform) as d:
        for i, band in enumerate(["B2", "B3", "B4", "B8", "B11", "B12"], start=1):
            d.write(rng.uniform(0.05, 0.4, (grid.height, grid.width)).astype("float32"), i)
            d.set_band_description(i, band)

    win = _window(cfg)
    page = win.pages["Project & data"]
    page.compute_indices(tif)
    win.wait()
    assert "Compute Sentinel-2 indices: done" in win.console.toPlainText(), win.console.toPlainText()[-1500:]
    c = Config.load(cfg)
    assert {r.name for r in c.rasters} == set(pages.S2_INDICES)
    assert all(r.licence == "Copernicus open licence" for r in c.rasters)
    assert {r["status"] for r in proj.layer_rows(cfg)} == {"found"}
    assert "iron_oxide, clay_hydroxyl, ndvi" in page.s2_status.text()

    box = _Box()
    monkeypatch.setattr(pages, "QMessageBox", box)
    page.gee_project.setText("my-ee-project")
    page.s2_start.setText("2025-09-30")  # after the end date: refused
    page.save()
    assert box.shown and Config.load(cfg).satellite["gee_project"] == "your-gcp-project"
    page.s2_start.setText("2025-06-01")
    page.save()
    assert Config.load(cfg).satellite["gee_project"] == "my-ee-project"
    assert Config.load(cfg).satellite["start_date"] == "2025-06-01"


def test_earth_engine_export_is_explained_not_run_when_missing(tmp_path, monkeypatch):
    from zamex.app import pages

    cfg = proj.create_project(tmp_path / "Pilot", "Pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    win = _window(cfg)
    box = _Box()
    monkeypatch.setattr(pages, "QMessageBox", box)
    monkeypatch.setattr(pages, "earth_engine_available", lambda: False)
    win.pages["Project & data"].export_s2()
    assert win._job is None and "not part of this installation" in box.shown[0]

    monkeypatch.setattr(pages, "earth_engine_available", lambda: True)
    win.pages["Project & data"].gee_project.setText("my-ee-project")
    win.pages["Project & data"].export_s2()  # the user answers No to "send the area to Google?"
    assert win._job is None and "sent to Google" in box.shown[-1]


def _flight_log(cfg, path, x_off=0.0):
    from pyproj import Transformer

    to_ll = Transformer.from_crs(cfg.crs, "EPSG:4326", always_xy=True)
    x0, y0 = Transformer.from_crs("EPSG:4326", cfg.crs, always_xy=True).transform(27.85, -12.55)
    n = 120
    lon, lat = to_ll.transform(x0 + x_off + np.linspace(0, 500, n), np.full(n, y0))
    pd.DataFrame({"utc_s": 1_765_600_000 + np.arange(n), "lat": lat, "lon": lon, "rel_alt_m": 40.0, "armed": 1,
                  "battery_pct": np.linspace(95, 60, n).round()}).to_csv(path, index=False)
    return path


def test_drone_data_page_imports_flights_and_grids_a_survey(tmp_path):
    from pyproj import Transformer

    from zamex.app.pages import GridSurveyDialog, flight_coverage

    cfg = proj.create_project(tmp_path / "Pilot", "Pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    c = Config.load(cfg)
    missions = c.path("missions")
    missions.mkdir(parents=True)
    plans = pd.DataFrame({"target_id": ["T001", "T002"], "sorties": [2, 1]})
    plans.to_csv(missions / "mission_summary.csv", index=False)
    logs = tmp_path / "logs"
    logs.mkdir()
    a = _flight_log(c, logs / "T001_sortie01.flight-20261128T081200.csv")
    b = _flight_log(c, logs / "T001_sortie01.flight-20261128T093000.csv", 50)  # the same plan flown again

    win = _window(cfg)
    page = win.pages["Drone data"]
    page.ingest_logs([a, b])
    win.wait()
    assert "Import flight logs: done" in win.console.toPlainText(), win.console.toPlainText()[-1500:]
    assert page.flights.model().rowCount() == 2
    cov = page.coverage.model().frame().set_index("target_id")
    assert cov.loc["T001", ["flight_plans", "plans_flown", "logs"]].tolist() == [2, 1, 2]
    assert cov.loc["T002", "logs"] == 0 and cov.loc["T001", "km_flown"] == pytest.approx(1.0, abs=0.02)
    assert flight_coverage(None, None) is None

    to_ll = Transformer.from_crs(c.crs, "EPSG:4326", always_xy=True)
    x0, y0 = Transformer.from_crs("EPSG:4326", c.crs, always_xy=True).transform(27.85, -12.55)
    xs, ys = np.meshgrid(np.arange(0, 600, 50.0), np.arange(0, 600, 5.0))
    lon, lat = to_ll.transform(xs.ravel() + x0, ys.ravel() + y0)
    survey = tmp_path / "T001_mag.csv"
    pd.DataFrame({"utc_s": np.arange(lon.size), "longitude": lon, "latitude": lat, "rel_alt_m": 40.0,
                  "mag_nT": 33000 + 0.01 * xs.ravel()}).to_csv(survey, index=False)

    dlg = GridSurveyDialog(page, survey, c.survey.line_spacing_m)
    assert dlg.options() == {"value_col": "mag_nT", "lon_col": "longitude", "lat_col": "latitude", "cell_m": 5.0,
                             "radius_m": None, "name": None}
    m = dlg.mag_options()  # a magnetometer column: heading and levelling are offered ticked
    assert m["heading"] and m["level"] and not m["rtp"] and m["diurnal"] is None and m["inc"] is None
    dlg.rtp.setChecked(True)
    dlg.inc.setValue(-50)
    dlg.dec.setValue(-5)
    assert dlg.inc.isEnabled() and dlg.mag_options()["inc"] == -50 and dlg.mag_options()["dec"] == -5
    page.grid_survey(survey, **{**dlg.options(), "cell_m": 10.0})
    win.wait()
    assert "done" in win.console.toPlainText().splitlines()[-1], win.console.toPlainText()[-1500:]
    assert page.grids.model().rowCount() == 1
    assert page.grids.model().frame()["name"].iloc[0] == "drone_mag_nT_T001_mag"
    assert page.map._pix is not None, "the quick-look map is shown"


def test_model_options_on_the_prospectivity_page(tmp_path, monkeypatch):
    from zamex.app import pages

    cfg = proj.create_project(tmp_path / "Pilot", "Pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    raw = proj.read_config(cfg)
    raw["model"]["extra_positive_layers"] = ["my_layer"]  # set by hand in the YAML: must survive the tick box
    proj.write_config(cfg, raw)
    monkeypatch.setattr(pages, "xgboost_available", lambda: False)
    win = _window(cfg)
    page = win.pages["Prospectivity"]
    assert page.algorithm.currentData() == "random_forest" and page.bags.value() == 25 and not page.soil.isChecked()
    xgb = page.algorithm.model().item(page.algorithm.findData("xgboost"))
    assert not xgb.isEnabled() and "not part of this installation" in xgb.toolTip()
    assert "none yet" in page.soil_hint.text()

    page.bags.setValue(40)
    page.bags.editingFinished.emit()
    page.soil.setChecked(True)
    model = Config.load(cfg).model
    assert model.n_bags == 40 and model.extra_positive_layers == ["my_layer", "soil_anomalies"]
    page.soil.setChecked(False)
    assert Config.load(cfg).model.extra_positive_layers == ["my_layer"]

    monkeypatch.setattr(pages, "xgboost_available", lambda: True)
    page.refresh()
    assert xgb.isEnabled()
    page.algorithm.setCurrentIndex(page.algorithm.findData("xgboost"))
    assert Config.load(cfg).model.algorithm == "xgboost"

    win._job = object()  # a task is running: the options are locked like the buttons
    win._set_enabled()
    assert not (page.algorithm.isEnabled() or page.bags.isEnabled() or page.soil.isEnabled())
    win._job = None
    win._set_enabled()
    assert page.bags.isEnabled()


def test_project_page_adds_and_removes_a_licence(tmp_path, monkeypatch):
    """'Add licence…' on the Project page: the corners as on the licence, with a live preview, or a boundary
    file; then the licence card lists it, and 'Remove' takes it out again."""
    import geopandas as gpd
    from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QMessageBox
    from shapely.geometry import box

    from zamex import licences
    from zamex.app import pages
    from zamex.app.licencedialog import LicenceDialog
    from zamex.app.window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setOrganizationName("zamex-test")
    cfg = proj.create_project(tmp_path / "P", "Licences", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    dlg = LicenceDialog()
    ok = dlg.buttons.button(QDialogButtonBox.StandardButton.Ok)
    assert not ok.isEnabled() and "corner coordinates" in dlg.preview.text()
    dlg.corners.setPlainText("Corner Latitude Longitude\n1 12°24'36\"S 27°51'00\"E\n2 12°24'36\"S 27°54'00\"E\n"
                             "3 12°27'00\"S 27°54'00\"E\n4 12°27'00\"S 27°51'00\"E\n")
    assert not ok.isEnabled() and "licence number" in dlg.preview.text()
    dlg.number.setText("22270-HQ-LEL")
    assert ok.isEnabled() and "4 corners" in dlg.preview.text() and "720 cadastre units" in dlg.preview.text()
    assert "6-second cadastre grid" in dlg.preview.text()
    dlg.datum.setCurrentIndex(dlg.datum.findData("EPSG:20935"))
    assert not ok.isEnabled() and "map projection" in dlg.preview.text()
    dlg.datum.setCurrentIndex(0)
    shp = tmp_path / "two.gpkg"
    gpd.GeoDataFrame({"LIC_NO": ["A", "B"]}, geometry=[box(27.7, -12.6, 27.75, -12.55), box(27.8, -12.6, 27.85, -12.55)],
                     crs="EPSG:4326").to_file(shp)
    dlg.tabs.setCurrentIndex(1)
    dlg.set_file(str(shp))
    assert dlg.field.currentData() == "LIC_NO" and ok.isEnabled() and "<b>A, B</b>" in dlg.preview.text()
    dlg.tabs.setCurrentIndex(0)
    assert dlg.result_gdf["licence"].tolist() == ["22270-HQ-LEL"]

    dlg.exec = lambda: QDialog.DialogCode.Accepted
    monkeypatch.setattr(pages, "LicenceDialog", lambda parent: dlg)
    monkeypatch.setattr(pages.QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    win = MainWindow(project=cfg)
    page = win.pages["Project & data"]
    win.show_page("Project & data")
    assert page.lic_table.isHidden() and "portals.landfolio.com" in page.lic_note.text()
    page.add_licence()
    assert page.lic_table.model().frame()["licence"].tolist() == ["22270-HQ-LEL"] and not page.lic_table.isHidden()
    assert proj.read_config(cfg)["licences"]["path"] == licences.PROJECT_FILE
    assert "Licence 22270-HQ-LEL added" in win.console.toPlainText()
    page.remove_licence()
    assert page.lic_table.isHidden() and licences.load(Config.load(cfg)) is None
    win.close()


def test_add_data_dialog_grids_geosoft_line_data(tmp_path, monkeypatch):
    """The Project page's 'Add data file…' with a Geosoft XYZ file: pick the channel, coordinates and
    projection, then the gridding runs as a background job and the grid becomes a raster layer."""
    from PySide6.QtWidgets import QApplication
    from test_geosoft import survey_xyz

    from zamex.app import pages
    from zamex.app.window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setOrganizationName("zamex-test")
    cfg = proj.create_project(tmp_path / "P", "Lines", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    survey_xyz(tmp_path / "mag.xyz")
    answers, asked = ["MAG", "X", "Y", "EPSG:32735"], []

    class Dialogs:  # answers the questions in order, recording what was asked
        @staticmethod
        def getItem(_parent, title, _label, items, *_args):
            asked.append(title)
            want = answers.pop(0)
            return next(i for i in items if i.split()[0] == want), True

    monkeypatch.setattr(pages, "QInputDialog", Dialogs)
    win = MainWindow(project=cfg)
    win.pages["Project & data"]._add_line_data(tmp_path / "mag.xyz", "Magnetics grid (total magnetic intensity)")
    win.wait()
    assert asked == ["Channel", "Coordinates", "Coordinates", "Map projection"] and not answers
    spec = next(r for r in proj.read_config(cfg)["layers"]["rasters"] if r["name"] == "mag_tmi")
    assert spec["path"] == "data/raw/geophysics/mag_tmi.tif" and spec["derivatives"] == ["hgm", "tilt"]
    assert "readings on 14 lines" in win.console.toPlainText()
    win.close()


def test_coverage_preview(tmp_path):
    """Project & data's coverage card: a grid over half the area, a map over all of it, the commodity's
    occurrences inside the area, faults counted, and a missing file named rather than fatal."""
    from shapely.geometry import LineString, box

    from zamex.app.coverage import coverage

    cfg = proj.create_project(tmp_path / "Pilot", "Pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    g = Config.load(cfg).grid()
    src = tmp_path / "incoming"
    src.mkdir()
    xmin, _, _, ymax = g.bounds
    with rasterio.open(src / "mag.tif", "w", driver="GTiff", width=g.width // 2, height=g.height, count=1,
                       dtype="float32", crs=g.crs, transform=from_origin(xmin, ymax, g.res, g.res)) as d:
        d.write(np.ones((1, g.height, g.width // 2), dtype="float32"))  # the west half only
    proj.add_data_file(cfg, src / "mag.tif", "Magnetics grid (total magnetic intensity)")
    gpd.GeoDataFrame({"UNIT": ["Roan"]}, geometry=[box(27.5, -12.8, 28.1, -12.2)], crs="EPSG:4326") \
        .to_file(src / "geology.shp")
    proj.add_data_file(cfg, src / "geology.shp", "Geological map (polygons)", field="UNIT")
    pd.DataFrame({"commodity": ["Cu-Co", "Cu", "Au", "Cu"], "lon": [27.7, 27.9, 27.8, 29.0],
                  "lat": [-12.5, -12.4, -12.5, -12.5]}).to_csv(src / "occ.csv", index=False)
    proj.add_data_file(cfg, src / "occ.csv", "Mineral occurrences (points or CSV)", field="commodity",
                       lon_col="lon", lat_col="lat")
    gpd.GeoDataFrame(geometry=[LineString([(27.65, -12.6), (27.95, -12.35)]), LineString([(29, -12), (29.5, -12.1)])],
                     crs="EPSG:4326").to_file(src / "faults.shp")
    proj.add_data_file(cfg, src / "faults.shp", "Faults (lines)")

    cov = coverage(Config.load(cfg))
    by = {layer.name: layer for layer in cov.layers}
    assert by["mag_tmi"].share == pytest.approx(0.5, abs=0.05) and by["lithology"].share > 0.95
    assert by["faults"].note == "1 fault in the area" and by["occurrences"].note == "2 Cu occurrences in the area"
    assert cov.points.shape == (2, 2) and cov.count().max() == 2
    assert coverage(Config.load(cfg)) is cov, "cached while nothing changes"
    later = time.time() + 60
    os.utime(tmp_path / "Pilot" / "data" / "raw" / "geophysics" / "mag.tif", (later, later))
    assert coverage(Config.load(cfg)) is not cov, "a changed file is read again"

    gone = tmp_path / "Pilot" / "data" / "raw" / "other" / "gone.tif"
    gone.parent.mkdir(parents=True, exist_ok=True)
    gone.write_bytes(b"")
    proj.register_rasters(cfg, [gone], "test")
    gone.unlink()
    assert {layer.name: layer for layer in coverage(Config.load(cfg)).layers}["gone"].note == "file missing"

    win = _window(cfg)
    page = win.pages["Project & data"]
    frame = page.coverage_table.model().frame()
    assert frame["layer"].iloc[0] == "All grids and maps" and len(frame) == 1 + 5
    assert frame.set_index("layer").loc["mag_tmi", "coverage"] == "50%"
    assert page.coverage_map._pix is not None and "more layers with data" in page.coverage_legend.text()
    page.coverage_table.selectRow(1)
    assert page.coverage_legend.text().startswith("Teal: where mag_tmi has data") and "▲ 2 known" in \
        page.coverage_legend.text()


def test_site_map(tmp_path):
    """Field sampling's site map: each routine site's status (collected, skipped, planned), a ring where the
    latest import found a problem, one outline per target, and the page's target picker and problem rows."""
    from PySide6.QtCore import QPointF
    from shapely.geometry import Point

    from zamex.app.sitemap import site_data
    from zamex.hub import Hub

    cfg = proj.create_project(tmp_path / "Pilot", "Pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    c = Config.load(cfg)
    xmin, ymin, xmax, ymax = c.grid().bounds
    x0, y0 = (xmin + xmax) / 2, (ymin + ymax) / 2
    rows, n = [], 0
    for tid, dx in (("T001", 0), ("T002", 5000)):
        for i in range(4):
            n += 1
            rows.append({"target_id": tid, "x": x0 + dx + i * 100, "y": y0, "sample_id": f"ZS{n:07d}",
                         "qc_type": "routine"})
    rows.append({"target_id": "T001", "x": x0, "y": y0, "sample_id": "ZS0000099", "qc_type": "field_duplicate"})
    (c.path("field") / "plan").mkdir(parents=True)
    pd.DataFrame(rows).to_csv(c.path("field") / "plan" / "planned_samples.csv", index=False)
    hub = Hub(c)
    hub.write_vector(gpd.GeoDataFrame({"sample_id": ["ZS0000001", "ZS0000002"],
                                       "collected_at": ["2026-12-06 09:10", "2026-12-06 09:40"],
                                       "distance_from_plan_m": [4.0, 42.0]},
                                      geometry=[Point(x0, y0 + 4), Point(x0 + 100, y0 + 42)], crs=c.crs),
                     "soil_samples")
    hub.write_table(pd.DataFrame({"sample_id": ["ZS0000003"], "source_file": ["day1.gpkg"]}), "skipped_sites")
    (c.path("field") / "qa").mkdir(parents=True)
    pd.DataFrame({"sample_id": ["ZS0000002", "ZS0000006"], "row": [3, 4], "severity": ["warning", "error"],
                  "check": ["location", "sample_id"],
                  "detail": ["42 m from the planned site (tolerance 30 m)", "fails the check digit"]}) \
        .to_csv(c.path("field") / "qa" / "day1_issues.csv", index=False)

    d = site_data(c)
    st = d["sites"].set_index("sample_id")
    assert len(st) == 8, "a field duplicate is not a separate site"
    assert [st.loc[s, "status"] for s in ("ZS0000001", "ZS0000003", "ZS0000004")] == ["collected", "skipped", "planned"]
    assert st.loc["ZS0000002", "problem"] == "flagged" and st.loc["ZS0000006", "problem"] == "rejected"
    assert set(d["areas"]) == {"T001", "T002"} and d["image"] is None

    win = _window(cfg)
    page = win.pages["Field sampling"]
    m = page.sitemap
    assert len(m.items) == 8 and page.site_target.currentData() == "T001", "opens on the first target"
    assert page.sites_card.note.text() == "2 of 4 sites collected · 1 skipped"
    page.site_target.setCurrentIndex(0)
    assert page.site_target.currentData() is None
    assert page.sites_card.note.text() == "2 of 8 sites collected · 1 skipped"
    page.site_target.setCurrentIndex(page.site_target.findData("T002"))
    assert page.sites_card.note.text() == "0 of 4 sites collected"
    page.issues.selectRow(0)  # the flagged record: its site is selected, with what was wrong
    assert m.selected == "ZS0000002" and "42 m from the planned site" in page.site_info.text()
    assert m.site_at(QPointF(x0 + 300, -y0)) == "ZS0000004"
    m.on_click(QPointF(x0 + 200, -y0))
    assert m.selected == "ZS0000003" and "skipped" in page.site_info.text()


def test_inline_qaqc(tmp_path):
    """Geochemistry's QA/QC tab, read from qaqc_summary.json: a bar per check and source, the failed checks,
    and failures marked as something to look at in the sidebar."""
    from zamex.app import theme
    from zamex.app.widgets import PassBars
    from zamex.hub import Hub

    def counts(passed, total):
        return {"n_checks": total, "n_passed": passed, "n_failed": total - passed,
                "pass_rate_pct": round(100 * passed / total, 2) if total else None}

    cfg = proj.create_project(tmp_path / "Pilot", "Pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    c = Config.load(cfg)
    Hub(c).write_table(pd.DataFrame({"sample_id": ["ZS0000001", "ZS0000002"]}), "pxrf_samples")
    qa = c.path("field") / "qa"
    qa.mkdir(parents=True)
    summary = {"lab": {"crm": counts(23, 24), "blanks": counts(22, 22), "duplicates": counts(0, 0)},
               "pxrf_raw": {"crm": counts(3, 24)}}
    failures = [{"source": "pxrf_raw", "check": "crm", "sample": "ZS0000020", "element": "Cu",
                 "detail": "OREAS 501d: measured 3,120 ppm, certified 2,400 ppm (130 % recovery)"},
                {"source": "lab", "check": "crm", "sample": "ZS0000040", "element": "Cu",
                 "detail": "OREAS 501d: measured 1,800 ppm, certified 2,400 ppm (75 % recovery)"}]
    saved = {"written_utc": "2026-12-10T12:00:00+00:00", "crm_values": "crm_values.csv", "blank_limit_ppm": 20,
             "criteria": {"crm": "recovery within ±20 % of the certified value", "blanks": "below 20 ppm",
                          "duplicates": "HARD at most 20 %"}, "summary": summary, "failures": failures}
    (qa / "qaqc_summary.json").write_text(json.dumps(saved))

    win = _window(cfg)
    page = win.pages["Geochemistry"]
    assert page.qa_bars.cells == {("CRM recovery", "lab"): (23, 24), ("CRM recovery", "pXRF raw"): (3, 24),
                                  ("Blanks", "lab"): (22, 22)}, "checks with nothing checked are left out"
    assert page.qa_bars.checks == ["CRM recovery", "Blanks"] and page.qa_bars.sources == ["lab", "pXRF raw"]
    assert page.geo_tabs.tabText(0) == "QA/QC (22 failed)" and "crm_values.csv" in page.qa_text.text()
    f = page.qa_failures.model().frame()
    assert f["source"].tolist() == ["pXRF raw", "lab"] and f["check"].tolist() == ["CRM", "CRM"]
    assert [PassBars.colour(*r) for r in ((23, 24), (20, 24), (3, 24))] == [theme.OK, theme.WARN, theme.BAD]
    st = win.step_status["Geochemistry"]
    assert st.state == "attention" and st.count == 22 and win.nav.items["Geochemistry"][2].text() == "22"

    assert page.geo_tabs.tabText(2) == "Batches" and "two or more batches" in page.batch_text.text()

    saved["summary"], saved["failures"] = {"lab": {"crm": counts(24, 24)}}, []
    (qa / "qaqc_summary.json").write_text(json.dumps(saved))
    win.refresh_all()
    assert page.geo_tabs.tabText(0) == "QA/QC ✓" and page.qa_failures.isHidden()
    assert win.step_status["Geochemistry"].lines[-1] == "QA/QC: all 24 checks passed"

    # batch by batch: a lab creeping up is an alert; raw pXRF reading high every day is expected, not one
    from zamex.field.qaqc import crm_control_chart

    batches = pd.DataFrame({"crm": "OREAS 501d", "element": "Cu", "batch": [f"J{i}" for i in range(1, 7)],
                            "date": "", "n": 2, "mean_recovery_pct": [100, 102, 105, 108, 112, 116],
                            "status": ["ok"] * 4 + ["trend", "drift"], "note": ""})
    saved["batch_series"] = [
        {"source": "lab", "crm": "OREAS 501d", "element": "Cu", "batches": 6, "flagged": 2, "status": "drift",
         "latest": {"batch": "J6", "mean_recovery_pct": 116.0, "note": "2 batches in a row more than 10 % high"}},
        {"source": "pxrf_raw", "crm": "OREAS 501d", "element": "Cu", "batches": 9, "flagged": 9, "status": "outside",
         "latest": {"batch": "2026-07-09", "mean_recovery_pct": 130.0, "note": "outside ±20 %"}},
        {"source": "pxrf_calibrated", "crm": "OREAS 501d", "element": "Cu", "batches": 9, "flagged": 0,
         "status": "ok", "latest": None}]
    saved["control_chart"] = crm_control_chart(qa / "crm_control.png", {"lab": batches}).name
    (qa / "qaqc_summary.json").write_text(json.dumps(saved))
    win.refresh_all()
    assert page.geo_tabs.tabText(2) == "Batches (1 alert)", "raw pXRF doesn't count"
    text = page.batch_text.text()
    assert "lab, OREAS 501d Cu" in text and "J6 reads 116.0 %" in text and "1 other CRM series steady" in text
    assert page.batch_chart._pix is not None

    # anomaly options: saved to the project
    page.pathfinders.setText("co; as")
    page.pathfinders.editingFinished.emit()
    page.by_ground.setChecked(False)
    assert Config.load(cfg).field.pathfinders == ["Co", "As"] and Config.load(cfg).field.anomaly_group_by == ""
    page.by_ground.setChecked(True)
    assert Config.load(cfg).field.anomaly_group_by == "horizon" and "ground type from ‘horizon’" in \
        page.anomaly_note.text()


def test_project_switcher(tmp_path):
    """The project name in the bar opens a menu: recent projects with the open one ticked, Open, New, the demo."""
    a = proj.create_project(tmp_path / "A", "Alpha pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    b = proj.create_project(tmp_path / "B", "Beta pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    win = _window(a)
    win.settings.setValue("recent", [])  # forget other tests' projects
    win.set_project(a)
    win.set_project(b)
    assert win.switcher.text().startswith("Beta pilot") and win.project_path.text() == str(tmp_path / "B")
    win._fill_switcher()
    recent = [x for x in win.switcher_menu.actions() if x.isCheckable()]
    assert [x.text() for x in recent] == ["Beta pilot", "Alpha pilot"] and recent[0].isChecked()
    assert {"Open project…", "New project…"} <= {x.text() for x in win.switcher_menu.actions()}
    recent[1].trigger()  # switch to Alpha
    assert win.cfg_path == a.resolve() and win.switcher.text().startswith("Alpha pilot")
    assert win.windowTitle().endswith("Alpha pilot")

    win._job = object()  # while a task runs, the project can't change under it
    win._set_enabled()
    assert not (win.switcher.isEnabled() or win.open_action.isEnabled() or win.new_action.isEnabled())
    win._job = None
    win._set_enabled()
    assert win.switcher.isEnabled() and win.open_action.isEnabled()

    twin = proj.create_project(tmp_path / "other" / "A", "Alpha pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    assert proj.display_names([a, twin]) == [f"Alpha pilot ({tmp_path.name})", "Alpha pilot (other)"]

    raw = proj.read_config(b)
    raw["project"]["description"] = "A very long project name that goes on and on about the area and the season"
    proj.write_config(b, raw)
    win.set_project(b)
    assert win.switcher.text().endswith("…  ▾") and "goes on and on" in win.switcher.toolTip()
    assert win.minimumSizeHint().width() <= 1320, "a long name or path must not widen the window"

    win.cfg_path = None
    win._update_project_label()
    assert win.switcher.text().startswith("No project open")


def test_progress_and_cancel_in_the_status_bar(tmp_path):
    """A running task shows how far it is and can be cancelled; a cancelled task skips its follow-up."""
    from zamex import progress

    cfg = proj.create_project(tmp_path / "Pilot", "Pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    win = _window(cfg)

    def slow():
        for i in range(300):
            time.sleep(0.01)
            progress.advance(i + 1, 300, "steps")

    after, seen = [], []

    def on_progress(fraction, _where):
        seen.append(fraction)
        if fraction >= 0.1:
            win.cancel_job()

    win.run("Slow task", slow, after=lambda _: after.append("slow"))
    win._job.progressed.connect(on_progress)
    assert not win.cancel_button.isHidden() and win.cancel_button.isEnabled() and not win.busy.isHidden()
    assert win.status.text().startswith("Slow task")
    win.wait()
    log = win.console.toPlainText()
    assert "■ Slow task: cancelled" in log and log.count("■ Cancel: stopping") == 1 and not after
    assert 0.1 <= max(seen) < 1.0 and win.busy.maximum() == 1000, "the bar filled while it ran"
    assert win.busy.isHidden() and win.cancel_button.isHidden()
    assert win.status.text() == "Slow task: cancelled" and "■" in win.last_run.text()

    win.run("Quick task", lambda: progress.advance(1, 1), after=lambda _: after.append("quick"))
    win.wait()
    assert after == ["quick"] and win.status.text() == "Quick task: done" and win.cancel_button.isHidden()


FAKE_GCS = """
import json, sys
args = sys.argv
plan = args[args.index("--plan") + 1]
bad = "T001_sortie02" in plan
print(json.dumps({"plan": plan, "ok": not bad, "problems": ["a waypoint is 1052 m from launch, beyond the 1000 m limit"]
                  if bad else [], "items": 19, "positional": 17, "max_alt_m": 40.0, "max_range_m": 1052.0 if bad else
                  800.0, "flight_m": 8971.0, "est_minutes": 18.7, "fenced": "--fence" in args}))
sys.exit(2 if bad else 0)
"""


@pytest.mark.skipif(os.name == "nt", reason="the stand-in for zamex-gcs is a shell script")
def test_flight_plan_checks_on_the_drone_page(tmp_path, monkeypatch):
    """Check results in the flight-plan table, an alert naming each failing plan and why, the sidebar, and
    results that go out of date when a plan changes."""
    from zamex.app import pages

    cfg = proj.create_project(tmp_path / "Pilot", "Pilot", (27.6, -12.7, 28.0, -12.3), resolution_m=500)
    m = Config.load(cfg).path("missions")
    m.mkdir(parents=True)
    pd.DataFrame({"target_id": ["T001", "T002"], "status": ["new target"] * 2, "sorties": [2, 1],
                  "fence_file": ["T001_fence.csv", "T002_fence.csv"]}).to_csv(m / "mission_summary.csv", index=False)
    for name in ("T001_sortie01", "T001_sortie02", "T002_sortie01"):
        (m / f"{name}.waypoints").write_text("QGC WPL 110\n")
    for tid in ("T001", "T002"):
        (m / f"{tid}_fence.csv").write_text("lon,lat\n")
    (tmp_path / "fake_gcs.py").write_text(textwrap.dedent(FAKE_GCS))
    fake = tmp_path / "zamex-gcs"  # a #! line can't hold a path with spaces: a shell script runs the Python one
    fake.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{tmp_path / "fake_gcs.py"}" "$@"\n')
    fake.chmod(0o755)
    monkeypatch.setattr(pages, "gcs_binary", lambda: fake)

    win = _window(cfg)
    page = win.pages["Drone survey"]
    assert page.missions.model().frame()["checks"].tolist() == ["not checked"] * 2 and page.check_box.isHidden()
    page.check_all()
    win.wait()
    assert "Check all flight plans: done" in win.console.toPlainText(), "failing plans are a result, not an error"
    assert page.missions.model().frame()["checks"].tolist() == ["✖ 1/2", "✓ 1/1"]
    text = page.check_text.text()
    assert not page.check_box.isHidden() and page.check_box.objectName() == "alertBad"
    assert "1 of 3 checked flight plans fails a check" in text and "T001_sortie02</b>: a waypoint is 1052 m" in text
    st = win.step_status["Drone survey"]
    assert st.state == "attention" and st.count == 1 and win.nav.items["Drone survey"][2].text() == "1"
    page.missions.selectRow(0)
    assert not page.fly_warning.isHidden() and page.fly_warning.text().startswith("1 of T001's flight plans fail")
    page.missions.selectRow(1)
    assert page.fly_warning.isHidden()

    later = time.time() + 60  # T001 planned again: its results no longer apply
    os.utime(m / "T001_sortie02.waypoints", (later, later))
    win.refresh_all()
    assert page.missions.model().frame()["checks"].tolist() == ["out of date", "✓ 1/1"]
    assert win.step_status["Drone survey"].state == "done" and page.check_box.objectName() == "alertGood"
    assert page.check_text.text().startswith("<b>2 flight plans passed every check</b>")
