"""Geology-aware inputs, why a target scores high, and validation on held-out deposits and later discoveries."""

import json

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import LineString, Point, Polygon

from conftest import DEMO_YAML
from zamex.config import Config
from zamex.demo.synthetic import generate
from zamex.features.structure import fault_bends, fault_intersections
from zamex.model.explain import MAP_UNIT, describe, drivers, drivers_text, explain_targets, feature_label
from zamex.model.validation import deposit_ids, validate
from zamex.pipeline import run_all


def test_fault_intersections_and_bends():
    a, b = LineString([(0, 0), (10, 10)]), LineString([(0, 10), (10, 0)])
    bent = LineString([(20, 0), (25, 0), (30, 5), (35, 5.05)])  # 45° turn at (25, 0); a wiggle at (30, 5)
    tee = LineString([(-5, 20), (5, 20)])
    stem = LineString([(0, 20), (0, 30)])  # ends on the tee: a junction counts too
    crossings = sorted((round(p.x, 6), round(p.y, 6)) for p in fault_intersections([a, b, bent, tee, stem]))
    assert crossings == [(0.0, 20.0), (5.0, 5.0)]
    assert fault_intersections([a]) == [] and fault_intersections([]) == []
    bends = [(p.x, p.y) for p in fault_bends([a, b, bent], 30, simplify_m=0.1)]
    assert (25.0, 0.0) in bends and (30.0, 5.0) in bends  # 45° each
    assert [(p.x, p.y) for p in fault_bends([bent], 50, simplify_m=0.1)] == []
    assert fault_bends([bent], 0, simplify_m=0.1) == [], "0 turns bends off"
    zigzag = LineString([(0, 0), (10, 0.3), (20, 0), (30, 0.3), (40, 0)])  # digitising noise, not bends
    assert fault_bends([zigzag], 30, simplify_m=1.0) == [] and fault_bends([zigzag], 1, simplify_m=0.01)
    square = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])  # a shear zone mapped as an area: its outline
    assert len(fault_bends([square], 30, simplify_m=0.1)) == 3  # the start/end corner is not a vertex of a turn


def test_feature_settings_in_the_config(small_demo_cfg):
    f = small_demo_cfg.features
    assert f.ratios == [["k_pct", "th_ppm"]] and f.unit_contacts == {"ore_shale": "ore shale"}
    assert f.fault_intersections and f.fault_bend_deg == 30
    assert small_demo_cfg.occurrences.year_field == "year"
    with pytest.raises(ValueError, match="features"):
        Config.load(DEMO_YAML, overrides={"features": {"ratio": []}})  # a misspelt key is refused
    bare = Config.load(DEMO_YAML, overrides={"features": None})
    assert bare.features.ratios == [["k_pct", "th_ppm"]] and bare.features.unit_contacts == {}


def test_feature_labels():
    assert feature_label("lith_lower_roan_ore_shale_arenite") == MAP_UNIT
    assert feature_label("dist_ore_shale_contact_m") == "distance to the ore shale contact"
    assert feature_label("dist_fault_intersection_m") == "distance to fault intersections"
    assert feature_label("k_pct_over_th_ppm") == "k_pct / th_ppm ratio"
    assert feature_label("mag_tmi_tilt") == "mag_tmi (tilt)" and feature_label("ndvi") == "ndvi"
    row = {"feature": "dist_fault_m", "label": "distance to faults", "target_value": 210.0, "area_percentile": 0.12}
    assert describe(row) == "distance to faults 210 m (closer than 88 % of the area)"
    assert describe({**row, "target_value": 6597.0, "area_percentile": 0.99}) == \
        "distance to faults 6,597 m (farther than 99 % of the area)"
    row = {"feature": "k_pct", "label": "k_pct", "target_value": 3.1, "area_percentile": 0.9}
    assert describe(row) == "k_pct 3.1 (higher than 90 % of the area)"
    row = {"feature": MAP_UNIT, "label": MAP_UNIT, "target_value": np.nan, "area_percentile": np.nan,
           "unit": "lower roan ore shale arenite"}
    assert describe(row) == "geological map unit: lower roan ore shale arenite"


class _OnlyFirst:
    """A stand-in model whose score depends on the first input and the first map unit only."""

    def predict_proba(self, X):
        p = 1 / (1 + np.exp(-(X[:, 0] + 2 * X[:, 2])))
        return np.c_[1 - p, p]


def test_explain_targets_finds_the_inputs_that_matter():
    rng = np.random.default_rng(0)
    n = 400
    unit = (rng.random(n) < 0.3).astype(int)  # ore shale is the rarer unit, so dolomite is the typical one
    X = np.c_[rng.normal(0, 1, n), rng.normal(0, 1, n), unit == 1, unit == 0].astype(float)
    X[:5, 2:] = np.nan  # unmapped cells stay unmapped
    names = ["mag", "noise", "lith_ore_shale", "lith_dolomite"]
    hot = np.flatnonzero((X[:, 0] > 1) & (unit == 1))[:20]
    cold = np.flatnonzero(X[:, 0] < -1)[:20]
    e = explain_targets([_OnlyFirst()], X, names, {"T001": hot, "T002": cold, "T003": np.array([], int)})
    assert set(e["target_id"]) == {"T001", "T002"}, "a target with no cells is left out"
    t1 = e[e["target_id"] == "T001"].set_index("feature")
    assert set(t1.index) == {"mag", "noise", MAP_UNIT}, "the map's units count as one input"
    assert t1.loc["mag", "contribution"] > 0.05 and t1.loc[MAP_UNIT, "contribution"] > 0.1
    assert t1.loc["noise", "contribution"] == pytest.approx(0, abs=1e-12)
    assert t1.loc["mag", "area_percentile"] > 0.8 and t1.loc[MAP_UNIT, "unit"] == "ore shale"
    t2 = e[e["target_id"] == "T002"].set_index("feature")
    assert t2.loc["mag", "contribution"] < 0, "a low value holds the target back"
    assert "mag" not in [d["feature"] for d in drivers(e, "T002")], "only what raises the score is a driver"
    assert drivers_text(e, "T001").startswith(("mag +", "geological map unit +"))
    assert explain_targets([], X, names, {"T001": hot}).empty


def test_deposit_ids_group_close_occurrences():
    occ = gpd.GeoDataFrame(geometry=[Point(0, 0), Point(300, 0), Point(5000, 0), Point(5300, 0), Point(9000, 0)])
    ids = deposit_ids(occ, 200)
    assert ids[0] == ids[1] and ids[2] == ids[3] and len(set(ids)) == 3
    assert len(set(deposit_ids(occ, 100))) == 5 and len(deposit_ids(occ.iloc[:0], 200)) == 0


def test_explanations_and_validation_on_the_demo(small_demo_cfg):
    cfg = small_demo_cfg
    generate(cfg, seed=3)
    result = run_all(cfg)
    names = result["features"]
    for f in ("th_ppm", "k_pct_over_th_ppm", "dist_ore_shale_contact_m", "dist_fault_intersection_m"):
        assert f in names, f
    out = cfg.path("outputs")

    # why each target scores high
    expl = pd.read_csv(out / "target_explanations.csv", dtype={"target_id": str})
    targets = gpd.read_file(out / "targets.gpkg", layer="targets")
    assert set(expl["target_id"]) == set(targets["target_id"])
    assert all(targets["drivers"].str.len() > 0), "every target has at least one input raising its score"
    lith = [n for n in names if n.startswith("lith_")]
    assert MAP_UNIT in set(expl["feature"]) and not set(lith) & set(expl["feature"])
    best = expl[expl["target_id"] == targets["target_id"].iloc[0]]
    assert best["contribution"].max() > 0.05
    assert json.loads((out / "model_report.json").read_text())["outputs"]["explanations"].endswith(".csv")

    # leave each deposit out in turn
    r = validate(cfg, by="deposit", n_bags=2)
    assert r["deposits"] >= 10 and r["deposits"] == len(r["by_deposit"]) - r["outside_the_model"]
    assert r["capture"]["top_20pct"] > 0.4, "far better than a random map (20 %)"
    saved = json.loads((out / "validation_deposit.json").read_text())
    assert saved["capture"] == r["capture"] and (out / "validation_deposit.csv").exists()
    tops = [d["top_pct"] for d in r["by_deposit"] if d["top_pct"] is not None]
    assert tops == sorted(tops), "best ranked first"
    g = validate(cfg, by="deposit", n_bags=2, groups=3)
    assert g["settings"]["runs"] == 3 and "in 3 groups" in g["method"]

    # later discoveries
    y = validate(cfg, by="year", before=1990, n_bags=2)
    occ = pd.read_csv(cfg.resolve(cfg.occurrences.path))
    assert 0 < y["deposits"] <= int((occ["year"] > 1990).sum())
    assert all(d["year"] > 1990 for d in y["by_deposit"])
    with pytest.raises(ValueError, match="--before"):
        validate(cfg, by="year")
    with pytest.raises(ValueError, match="year"):
        validate(cfg, by="year", before=1990, year_field="discovered")
    with pytest.raises(ValueError, match="no deposit was found only after"):
        validate(cfg, by="year", before=2100)


def test_demo_thorium_and_discovery_years(small_demo_cfg):
    import rasterio

    generate(small_demo_cfg, seed=7)
    occ = pd.read_csv(small_demo_cfg.resolve(small_demo_cfg.occurrences.path))
    assert occ["year"].between(1925, 2020).all() and occ["year"].nunique() > 5
    th_path = small_demo_cfg.resolve(next(r.path for r in small_demo_cfg.rasters if r.name == "th_ppm"))
    with rasterio.open(th_path) as ds:
        th = ds.read(1)
    assert np.nanmin(th) >= 0.5 and np.nanmax(th) > 10
