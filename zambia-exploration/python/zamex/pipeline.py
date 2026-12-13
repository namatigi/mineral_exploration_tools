"""Stage-1 pipeline: ingest → features → model → drone survey plans."""

from __future__ import annotations

import numpy as np
import pandas as pd
import geopandas as gpd
from pyproj import Transformer

from zamex import progress
from zamex.config import Config
from zamex.features import FeatureStack, build_feature_stack
from zamex.grid import Grid
from zamex.hub.ingest import ingest_all
from zamex.mission import plan_missions
from zamex.model.prospectivity import run_model
from zamex.rasters import read_raster


def run_features(cfg: Config) -> FeatureStack:
    stack = build_feature_stack(cfg)
    stack.save(cfg.path("outputs") / "features.tif")
    return stack


def run_all(cfg: Config, plan: bool = True) -> dict:
    n = 4 if plan else 3
    with progress.stage("Load data", 1, n):
        result = {"ingest": ingest_all(cfg)}
    with progress.stage("Build features", 2, n):
        stack = run_features(cfg)
    result["features"] = stack.names
    with progress.stage("Train the model", 3, n):
        result["model"] = run_model(cfg, stack=stack)
    if plan and result["model"]["targets"]["count"]:
        with progress.stage("Plan drone surveys", 4, n):
            result["missions"] = plan_missions(cfg)
    return result


def evaluate_hidden(cfg: Config) -> dict:
    """Demo only: how well does the map rank deposits the model never saw?"""
    truth = pd.read_csv(cfg.path("truth"))
    prosp = cfg.path("outputs") / "prospectivity.tif"
    grid = Grid.from_raster(prosp)
    rank = read_raster(prosp)[0][2]
    x, y = Transformer.from_crs("EPSG:4326", grid.crs, always_xy=True).transform(truth["lon"], truth["lat"])
    rows, cols, inside = grid.rowcol(x, y)
    r = np.full(len(truth), np.nan)
    r[inside] = rank[rows[inside], cols[inside]]
    out = {"hidden_deposits": int(len(truth))}
    for pct in (5, 10, 20):
        out[f"in_top_{pct}pct_of_area"] = float(np.nanmean(r >= 1 - pct / 100)) if len(truth) else None
    targets_path = cfg.path("outputs") / "targets.gpkg"
    if targets_path.exists():
        targets = gpd.read_file(targets_path, layer="targets")
        pts = gpd.GeoDataFrame(geometry=gpd.points_from_xy(x, y), crs=grid.crs)
        out["inside_a_target"] = int(gpd.sjoin(pts, targets[["geometry"]], predicate="within").index.nunique())
    return out
