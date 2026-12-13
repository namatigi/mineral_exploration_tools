"""Stage 3, Python side: geofence files, flight logs and drone-survey gridding."""

import math

import numpy as np
import pandas as pd
import pytest
from pyproj import Transformer

from zamex import kernels
from zamex.config import Config
from zamex.drone import grid_drone_survey, ingest_flight_log, survey_grid
from zamex.hub import Hub

from conftest import DEMO_YAML


@pytest.fixture
def cfg(tmp_path) -> Config:
    return Config.load(DEMO_YAML, overrides={"root": str(tmp_path)})


def test_idw_matches_python_reference():
    rng = np.random.default_rng(0)
    x, y = rng.uniform(0, 500, 300), rng.uniform(0, 500, 300)
    v = np.sin(x / 80) + np.cos(y / 60)
    grid = survey_grid(x, y, "EPSG:32735", 20.0, 0.0)
    ours = kernels.grid_idw(x, y, v, grid, 45.0, power=2.0, min_points=3)

    X, Y = grid.cell_centers()
    ref = np.full(grid.shape, np.nan)
    for r in range(grid.height):
        for c in range(grid.width):
            d2 = (x - X[r, c]) ** 2 + (y - Y[r, c]) ** 2
            near = d2 <= 45.0**2
            if near.sum() >= 3:
                w = 1 / d2[near]
                ref[r, c] = (w * v[near]).sum() / w.sum()
    np.testing.assert_allclose(ours, ref, rtol=1e-12, equal_nan=True)


def test_grid_drone_survey_recovers_an_anomaly(cfg):
    """A synthetic magnetometer survey along 50 m lines over a buried source."""
    to_utm = Transformer.from_crs("EPSG:4326", cfg.crs, always_xy=True)
    to_ll = Transformer.from_crs(cfg.crs, "EPSG:4326", always_xy=True)
    x0, y0 = to_utm.transform(27.85, -12.55)
    xs, ys = np.meshgrid(np.arange(0, 1000, 50.0), np.arange(0, 1000, 2.0))  # lines N-S, 2 m sampling
    xs, ys = xs.ravel() + x0, ys.ravel() + y0
    src = (x0 + 600, y0 + 400)
    mag = 33000 + 80 * np.exp(-((xs - src[0]) ** 2 + (ys - src[1]) ** 2) / (2 * 60.0**2))
    lon, lat = to_ll.transform(xs, ys)
    csv = cfg.root / "mag.csv"
    pd.DataFrame({"lon": lon, "lat": lat, "mag_nT": mag}).to_csv(csv, index=False)

    r = grid_drone_survey(cfg, csv, "mag_nT", cell_m=10.0)
    assert r["radius_m"] == pytest.approx(0.75 * cfg.survey.line_spacing_m)
    assert r["coverage"] > 0.9 and r["max"] > 33060
    from zamex.grid import Grid
    from zamex.rasters import read_raster

    arr = read_raster(r["raster"])[0][0]
    g = Grid.from_raster(r["raster"])
    row, col = np.unravel_index(np.nanargmax(arr), arr.shape)
    X, Y = g.cell_centers()
    assert math.hypot(X[row, col] - src[0], Y[row, col] - src[1]) < 30, "peak within 30 m of the source"
    assert r["map"].exists()
    assert r["raster"].name in Hub(cfg).catalog()["stored_as"].iloc[-1]


def test_ingest_flight_log(cfg):
    to_ll = Transformer.from_crs(cfg.crs, "EPSG:4326", always_xy=True)
    x0, y0 = Transformer.from_crs("EPSG:4326", cfg.crs, always_xy=True).transform(27.85, -12.55)
    n = 200
    xs = x0 + np.r_[np.zeros(20), np.linspace(0, 300, 160), np.full(20, 300.0)]
    ys = np.full(n, y0)
    lon, lat = to_ll.transform(xs, ys)
    log = pd.DataFrame({
        "utc_s": 1_765_600_000 + np.arange(n) * 0.5, "time_boot_ms": np.arange(n) * 500,
        "lat": lat, "lon": lon, "rel_alt_m": np.r_[np.linspace(0, 40, 20), np.full(160, 40.0), np.linspace(40, 0, 20)],
        "alt_msl_m": 1300.0, "ground_speed_mps": 8.0, "heading_deg": 90.0, "mode": "AUTO",
        "armed": 1, "battery_pct": np.linspace(95, 70, n).round(), "voltage_v": 16.0, "gps_fix": 3,
        "satellites": 14, "mission_seq": 2,
    })
    path = cfg.root / "T001_sortie01.flight-1.csv"
    log.to_csv(path, index=False)

    r = ingest_flight_log(cfg, path)
    assert r["distance_km"] == pytest.approx(0.3, abs=0.005)
    assert r["max_alt_m"] == 40.0 and r["duration_min"] == pytest.approx(199 * 0.5 / 60, abs=0.01)
    ingest_flight_log(cfg, path)  # re-ingesting replaces, not duplicates
    flights = Hub(cfg).read_vector("flights")
    assert flights["flight_id"].tolist() == ["T001_sortie01.flight-1"]
    with pytest.raises(ValueError, match="not a zamex-gcs flight log"):
        bad = cfg.root / "bad.csv"
        pd.DataFrame({"a": [1]}).to_csv(bad, index=False)
        ingest_flight_log(cfg, bad)
