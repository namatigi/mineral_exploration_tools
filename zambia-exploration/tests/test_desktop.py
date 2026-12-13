"""zamex Desktop: project helpers, and the window driving a real (small) run headlessly."""

import os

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


def test_window_runs_the_demo_and_shows_results(tmp_path):
    from PySide6.QtWidgets import QApplication

    from zamex.app.widgets import run_cli
    from zamex.app.window import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setOrganizationName("zamex-test")
    cfg = proj.create_demo_project(tmp_path / "Demo")
    raw = proj.read_config(cfg)
    raw["area"]["resolution_m"] = 1000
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
    assert win.pages["Drone survey"].missions.model().rowCount() == 1
    assert win.save_screenshots(tmp_path / "shots") == 0 and len(list((tmp_path / "shots").glob("*.png"))) == 6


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
