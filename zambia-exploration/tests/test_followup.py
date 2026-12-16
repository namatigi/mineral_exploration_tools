"""Where to sample next, multi-element anomalies by ground type, QA/QC batch by batch, drone magnetics
corrections, and the per-target report."""

import math
import re

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from pyproj import Transformer
from rasterio.transform import from_origin
from shapely.geometry import Point

from conftest import DEMO_YAML
from zamex import magnetics as mg
from zamex.config import Config
from zamex.field.anomaly import detect_anomalies, detect_multi_element
from zamex.field.qaqc import CRM_COLUMNS, crm_by_batch, crm_control_chart, series_status
from zamex.grid import Grid
from zamex.model.sampling import sampling_value, suggest_sites, target_line


# ---- 7: where to sample next ------------------------------------------------------------------
def test_sampling_value_and_suggestions():
    score = np.array([[0.2, 0.5, 0.8], [0.49, np.nan, 0.51], [0.1, 0.45, 0.9]])
    std = np.array([[0.01, 0.1, 0.01], [0.2, 0.1, 0.01], [0.3, 0.02, 0.05]])
    v = sampling_value(score, std, 0.5)
    assert v[0, 1] == pytest.approx(1.0) and np.isnan(v[1, 1]), "1 on the line; no score, no value"
    assert v[0, 0] < 1e-6 and v[0, 2] < 1e-6, "clearly out or clearly in: nothing to learn"
    assert v[1, 0] > v[1, 2], "same distance from the line, but more uncertain"
    assert target_line(np.arange(100.0), 5) == pytest.approx(94.05)

    grid = Grid("EPSG:32735", from_origin(0, 300, 100, 100), 3, 3)
    s = suggest_sites(v, score, std, grid, 0.5, n=10, spacing_m=150)
    assert s["rank"].tolist() == list(range(1, len(s) + 1)) and len(s) >= 2
    assert (s["straddle"] > 0).all(), "only cells whose 95 % range reaches the line"
    assert s.iloc[0]["score"] == pytest.approx(0.49), "the most uncertain cell near the line first"
    pts = np.c_[s.geometry.x, s.geometry.y]
    d = np.hypot(*(pts[:, None, :] - pts[None, :, :]).transpose(2, 0, 1))
    assert (d[np.triu_indices(len(pts), 1)] >= 150).all(), "spread apart"
    exclude = np.zeros((3, 3), bool)
    exclude[1, 0] = True
    s2 = suggest_sites(v, score, std, grid, 0.5, n=10, spacing_m=150, exclude=exclude)
    assert 0.49 not in s2["score"].round(2).tolist() and "anywhere from" in s2.iloc[0]["reason"]


def test_training_writes_the_sample_next_band_and_sites(small_demo_cfg):
    from zamex.demo.synthetic import generate
    from zamex.pipeline import run_all
    from zamex.rasters import read_raster

    generate(small_demo_cfg, seed=3)
    r = run_all(small_demo_cfg, plan=False)
    out = small_demo_cfg.path("outputs")
    arr, names = read_raster(out / "prospectivity.tif")
    assert names == ["score", "uncertainty_std", "percentile_rank", "sample_next"]
    assert np.nanmax(arr[3]) == pytest.approx(1.0, abs=0.05) and 0 < r["model"]["target_line"] < 1
    s = gpd.read_file(out / "sample_next.gpkg", layer="sample_next")
    assert 0 < len(s) <= small_demo_cfg.model.sample_suggestions and (s["straddle"] > 0).all()


# ---- 8: anomalies by ground type and element ------------------------------------------------
def _soils(n=400, seed=1):
    rng = np.random.default_rng(seed)
    ground = np.where(np.arange(n) % 4 == 0, "laterite", "B")
    cu = 10 ** rng.normal(np.log10(40), 0.15, n) * np.where(ground == "laterite", 2.5, 1.0)
    co = 10 ** rng.normal(np.log10(15), 0.15, n) * np.where(ground == "laterite", 2.0, 1.0)
    as_ = 10 ** rng.normal(np.log10(6), 0.15, n)
    real = np.arange(n) >= n - 12  # a real anomaly: copper with cobalt and arsenic
    cu[real] *= 8
    co[real] *= 6
    as_[real] *= 5
    spike = np.arange(n) == 7  # one bag of copper alone (a boulder, or a dirty sample)
    cu[spike] *= 12
    pts = [Point(i * 30.0, 0) for i in range(n)]
    gdf = gpd.GeoDataFrame({"Cu_ppm": cu, "Co_ppm": co, "As_ppm": as_, "horizon": ground}, geometry=pts,
                           crs="EPSG:32735")
    return gdf, real, spike, ground == "laterite"


def test_thresholds_per_ground_type():
    gdf, real, spike, laterite = _soils()
    pooled, s1 = detect_anomalies(gdf, "Cu_ppm", 2.0)
    by_ground, s2 = detect_anomalies(gdf, "Cu_ppm", 2.0, groups=gdf["horizon"])
    false_pooled = (pooled["anomaly"] & laterite & ~real & ~spike).sum()
    false_ground = (by_ground["anomaly"] & laterite & ~real & ~spike).sum()
    assert false_pooled > 10 * max(false_ground, 1), (false_pooled, false_ground)
    assert by_ground["anomaly"][real].all()
    g = {row["ground"]: row for row in s2["by_ground"]}
    assert g["laterite"]["background_ppm"] > 2 * g["B"]["background_ppm"] and g["laterite"]["own_statistics"]
    assert s1["by_ground"][0]["ground"] == "all", "no groups: one set of statistics, as before"
    small, s3 = detect_anomalies(gdf, "Cu_ppm", 2.0, groups=gdf["horizon"], min_group=200)
    assert {r["ground"]: r["own_statistics"] for r in s3["by_ground"]} == {"B": True, "laterite": False}


def test_multi_element_index():
    gdf, real, spike, _ = _soils()
    one, _ = detect_anomalies(gdf, "Cu_ppm", 2.0, groups=gdf["horizon"])
    multi, stats = detect_multi_element(gdf, ["Cu", "Co", "As"], 2.0, groups=gdf["horizon"])
    assert one["anomaly"][spike].all() and not multi["anomaly"][spike].any(), "copper alone is not enough"
    assert multi["anomaly"][real].all() and set(multi.loc[real, "leading_element"]) <= {"Cu", "Co", "As"}
    assert stats["elements"] == ["Cu", "Co", "As"] and {"Cu_z", "Co_z", "As_z", "index"} <= set(multi.columns)
    gdf.loc[:5, ["Co_ppm", "As_ppm"]] = np.nan  # two of three missing: no index
    m2, _ = detect_multi_element(gdf, ["Cu", "Co", "As"], 2.0)
    assert m2["index"][:6].isna().all() and m2["index"][6:].notna().all()


# ---- 9: QA/QC batch by batch -----------------------------------------------------------------
def _crm(recoveries: dict[str, list[float]]) -> tuple[pd.DataFrame, dict]:
    rows, batch_of = [], {}
    for batch, recs in recoveries.items():
        for i, r in enumerate(recs):
            sid = f"S-{batch}-{i}"
            batch_of[sid] = batch
            rows.append({"sample_id": sid, "crm": "CRM-A", "element": "Cu", "measured_ppm": 20 * r,
                         "certified_ppm": 2000.0, "recovery_pct": r, "passed": abs(r - 100) <= 20})
    return pd.DataFrame(rows, columns=CRM_COLUMNS), batch_of


def test_crm_batch_rules(tmp_path):
    steady, b1 = _crm({f"B{i}": [100 + (-1) ** i * 2, 99] for i in range(6)})
    t = crm_by_batch(steady, b1)
    assert (t["status"] == "ok").all() and t["batch"].tolist() == [f"B{i}" for i in range(6)]

    creep, b2 = _crm({"J1": [100], "J2": [102], "J3": [105], "J4": [108], "J5": [112], "J6": [116]})
    t = crm_by_batch(creep, b2).set_index("batch")
    assert creep["passed"].all(), "every CRM passes on its own"
    assert t.loc["J5", "status"] == "trend" and t.loc["J6", "status"] == "drift"
    assert "2 batches in a row more than 10 % high" in t.loc["J6", "note"]

    bad, b3 = _crm({"J1": [100], "J2": [125, 123]})
    assert crm_by_batch(bad, b3).set_index("batch").loc["J2", "status"] == "outside"
    order = crm_by_batch(creep, b2, order=["J6", "J5", "J4", "J3", "J2", "J1"])
    assert order["batch"].tolist()[0] == "J6" and order.set_index("batch").loc["J1", "status"] == "trend"

    s = series_status({"lab": crm_by_batch(creep, b2), "pxrf": crm_by_batch(steady, b1)})
    assert [(x["source"], x["flagged"], x["status"]) for x in s] == [("lab", 2, "drift"), ("pxrf", 0, "ok")]
    png = crm_control_chart(tmp_path / "c.png", {"lab": crm_by_batch(creep, b2)})
    assert png.exists() and crm_control_chart(tmp_path / "d.png", {}) is None
    assert crm_by_batch(creep.iloc[0:0], b2).empty and crm_by_batch(creep, {}).empty


def test_lab_batch_column_is_kept(tmp_path):
    from zamex.field.geochem import read_lab_assays

    p = tmp_path / "lab.csv"
    pd.DataFrame({"Sample ID": ["ZS0000018", "ZS0000026"], "Job No.": ["ZM-01", "ZM-02"], "Cu_ppm": [35.6, 40.1],
                  "Zn_ppm": [20, 22]}).to_csv(p, index=False)
    lab = read_lab_assays(p)
    assert lab["batch"].tolist() == ["ZM-01", "ZM-02"] and "Cu_ppm" in lab
    pd.DataFrame({"Sample ID": ["ZS0000018"], "Cu_ppm": [35.6]}).to_csv(p, index=False)
    assert "batch" not in read_lab_assays(p)


# ---- 10: drone magnetics ---------------------------------------------------------------------
def _lawnmower(seed=0, inc=-50.0, dec=-5.0, spacing=50.0, size=1000.0, step=0.8):
    """A survey of N-S lines with U-turns over a buried source, with a 20 nT diurnal swing, a ±6 nT heading error
    and random line offsets; the true field is known."""
    rng = np.random.default_rng(seed)
    cell, n = 5.0, int(size * 1.6 / 5.0)
    gx = (np.arange(n) - n / 2) * cell + size / 2
    X, Y = np.meshgrid(gx, gx[::-1])
    src = (620.0, 380.0)
    pole = 60 * np.exp(-((X - src[0]) ** 2 + (Y - src[1]) ** 2) / (2 * 70.0 ** 2))
    k = np.fft.fftfreq(n, d=cell) * 2 * np.pi
    KX, KY = np.meshgrid(k, -k)
    kk = np.hypot(KX, KY)
    I, D = math.radians(inc), math.radians(dec)
    with np.errstate(invalid="ignore", divide="ignore"):
        th = math.sin(I) + 1j * (math.cos(I) * math.sin(D) * KX + math.cos(I) * math.cos(D) * KY) / kk
    th[kk == 0] = 1
    tmi = np.real(np.fft.ifft2(np.fft.fft2(pole) * th ** 2))
    xs, ys, lid = [], [], []
    for i, x0 in enumerate(np.arange(0, size + 1, spacing)):
        yy = np.arange(-60, size + 60, step)[:: -1 if i % 2 else 1]
        xs.append(np.full(len(yy), x0))
        ys.append(yy)
        lid.append(np.full(len(yy), i))
        if x0 + spacing <= size:  # a U-turn to the next line
            a = np.linspace(0, math.pi, int(math.pi * spacing / 2 / step))
            xs.append(x0 + spacing / 2 - spacing / 2 * np.cos(a))
            ys.append(yy[-1] + (1 if i % 2 == 0 else -1) * spacing / 2 * np.sin(a))
            lid.append(np.full(len(a), -1))
    x, y, lid = np.concatenate(xs), np.concatenate(ys), np.concatenate(lid)
    t = 1_780_000_000 + np.arange(len(x)) / 10.0
    c = np.clip(((x - gx[0]) / cell).round().astype(int), 0, n - 1)
    r = np.clip(((gx[-1] - y) / cell).round().astype(int), 0, n - 1)
    true = 33_000 + tmi[r, c]
    diurnal = 20 * np.sin(2 * np.pi * (t - t[0]) / 5400.0)
    heading = np.where(np.gradient(y) > 0, 6.0, -6.0)
    offsets = rng.normal(0, 3, lid.max() + 1)
    measured = true + diurnal + heading + np.where(lid >= 0, offsets[np.maximum(lid, 0)], 0) + rng.normal(0, .2, len(x))
    base_t = np.arange(t[0] - 60, t[-1] + 60, 5.0)
    base_v = 33_010 + 20 * np.sin(2 * np.pi * (base_t - t[0]) / 5400.0)
    return dict(x=x, y=y, t=t, v=measured, true=true, base=(base_t, base_v), src=src, inc=inc, dec=dec, lines=lid)


def _grid_error(s, vals, keep):
    from zamex import kernels
    from zamex.drone import survey_grid

    x, y = s["x"][keep], s["y"][keep]
    g = survey_grid(x, y, "EPSG:32735", 10.0, pad_m=20)
    a = kernels.grid_idw(x, y, vals[keep], g, 40.0)
    b = kernels.grid_idw(x, y, s["true"][keep], g, 40.0)
    return float(np.nanstd(a - b)), g, a


def test_flight_lines_are_found():
    s = _lawnmower()
    line, dirs = mg.split_lines(s["x"], s["y"], s["t"], min_length_m=150)
    assert len(dirs) == s["lines"].max() + 1
    assert sorted(set(np.round(dirs / 90).astype(int) % 4)) == [0, 2], "north-bound and south-bound"
    on_turns = s["lines"] < 0  # the start and end of each U-turn still run along the line, and may stay
    assert (line[on_turns] < 0).mean() > 0.8 and (line[~on_turns] >= 0).mean() > 0.95
    kept = on_turns & (line >= 0)
    assert np.abs(s["x"][kept] - np.round(s["x"][kept] / 50) * 50).max() < 5, "only the nearly straight ends"


def test_magnetics_corrections_recover_the_field():
    s = _lawnmower()
    raw, _, _ = _grid_error(s, s["v"], np.ones(len(s["v"]), bool))
    out, keep, rep = mg.correct_readings(s["x"], s["y"], s["v"], s["t"], base=s["base"], line_spacing_m=50)
    fixed, g, arr = _grid_error(s, out, keep)
    assert raw > 6 and fixed < 1.5, (raw, fixed)
    h = rep["heading_nT"]
    assert h["0°"] == pytest.approx(6, abs=1) and h["180°"] == pytest.approx(-6, abs=1)
    swing = np.ptp(np.interp(s["t"], *s["base"]))
    assert rep["diurnal"]["range_nT"] == pytest.approx(swing, abs=0.5) and rep["lines"] == 21
    # Reduced to the pole, the anomaly sits over its source.
    X, Y = g.cell_centers()
    r, c = np.unravel_index(np.nanargmax(arr), arr.shape)
    before = math.hypot(X[r, c] - s["src"][0], Y[r, c] - s["src"][1])
    rtp = mg.reduce_to_pole(arr, g.res, s["inc"], s["dec"])
    r, c = np.unravel_index(np.nanargmax(rtp), rtp.shape)
    after = math.hypot(X[r, c] - s["src"][0], Y[r, c] - s["src"][1])
    assert before > 40 and after < 25, (before, after)
    assert np.isnan(rtp[np.isnan(arr)]).all()
    with pytest.warns(UserWarning, match="low"):
        mg.reduce_to_pole(arr, g.res, 8.0, 0.0)
    flat = np.full((20, 20), 5.0)
    assert np.allclose(mg.reduce_to_pole(flat, 10, -90, 0), 5.0), "at the pole nothing changes"


def test_grid_drone_with_corrections(tmp_path):
    from zamex.drone import grid_drone_survey

    cfg = Config.load(DEMO_YAML, overrides={"root": str(tmp_path), "survey": {"line_spacing_m": 50}})
    s = _lawnmower()
    x0, y0 = Transformer.from_crs("EPSG:4326", cfg.crs, always_xy=True).transform(27.85, -12.55)
    lon, lat = Transformer.from_crs(cfg.crs, "EPSG:4326", always_xy=True).transform(s["x"] + x0, s["y"] + y0)
    pd.DataFrame({"utc_s": s["t"], "lon": lon, "lat": lat, "mag_nT": s["v"]}).to_csv(tmp_path / "m.csv", index=False)
    stamps = pd.to_datetime(s["base"][0], unit="s", utc=True).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    pd.DataFrame({"time": stamps, "base_nT": s["base"][1]}).to_csv(tmp_path / "base.csv", index=False)
    with pytest.raises(ValueError, match="inclination"):
        grid_drone_survey(cfg, tmp_path / "m.csv", "mag_nT", cell_m=10, rtp=True)
    r = grid_drone_survey(cfg, tmp_path / "m.csv", "mag_nT", cell_m=10, diurnal=tmp_path / "base.csv",
                          heading=True, level=True, rtp=True, inclination_deg=-50, declination_deg=-5)
    assert r["corrections"]["lines"] == 21 and r["rtp_raster"].exists() and r["rtp_map"].exists()
    from zamex.hub import Hub

    cat = Hub(cfg).catalog()
    assert {"drone_mag_nT_m", "drone_mag_nT_m_rtp"} <= set(cat["name"])
    assert "corrected: diurnal, heading, levelled" in cat.set_index("name").loc["drone_mag_nT_m", "summary"]
    pd.DataFrame({"lon": lon, "lat": lat, "mag_nT": s["v"]}).to_csv(tmp_path / "n.csv", index=False)
    with pytest.raises(ValueError, match="time column"):
        grid_drone_survey(cfg, tmp_path / "n.csv", "mag_nT", diurnal=tmp_path / "base.csv")


def test_base_station_reader(tmp_path):
    p = tmp_path / "b.csv"
    base = pd.DataFrame({"utc_s": [3.0, 1.0, 2.0], "temp_c": [20, 21, 22], "mag_nT": [10.0, 12.0, 11.0]})
    base.to_csv(p, index=False)
    t, v = mg.read_base_station(p)
    assert t.tolist() == [1.0, 2.0, 3.0] and v.tolist() == [12.0, 11.0, 10.0], "sorted, the magnetic column"
    assert np.isnan(mg.diurnal_correction(np.array([0.0, 5.0]), t, v)).all(), "outside the record"


# ---- 11: report --------------------------------------------------------------------------
def test_target_report(small_demo_cfg):
    from zamex.cli import main
    from zamex.demo.synthetic import generate
    from zamex.pipeline import run_all
    from zamex.report import target_report

    generate(small_demo_cfg, seed=3)
    run_all(small_demo_cfg)
    targets = gpd.read_file(small_demo_cfg.path("outputs") / "targets.gpkg", layer="targets")
    tid = targets["target_id"].iloc[0]
    pdf = target_report(small_demo_cfg, tid)
    data = pdf.read_bytes()
    assert pdf.name == f"{tid}.pdf" and len(re.findall(rb"/Type\s*/Page[^s]", data)) == 2
    with pytest.raises(ValueError, match="no target T999"):
        target_report(small_demo_cfg, "T999")
    import yaml

    cfg_file = small_demo_cfg.root / "cfg.yaml"
    raw = yaml.safe_load(DEMO_YAML.read_text())
    raw.update({"root": str(small_demo_cfg.root)})
    raw["area"]["resolution_m"] = 400
    cfg_file.write_text(yaml.safe_dump(raw))
    main(["report", "-c", str(cfg_file), "--top", "2"])
    assert len(list((small_demo_cfg.path("outputs") / "reports").glob("*.pdf"))) == 2
