"""Turn the prospectivity map into ranked target polygons.

Labelling and per-target statistics run in Rust; polygon tracing uses GDAL
(rasterio.features.shapes)."""

from __future__ import annotations

from collections import defaultdict

import geopandas as gpd
import numpy as np
import shapely
from rasterio.features import shapes
from shapely.geometry import shape

from zamex import kernels
from zamex.grid import Grid

COLUMNS = [
    "target_id", "rank", "status", "area_km2", "cells", "mean_score", "max_score",
    "mean_uncertainty", "known_occurrences", "geometry",
]


def extract_targets(rank_map: np.ndarray, score_map: np.ndarray, std_map: np.ndarray, grid: Grid,
                    top_pct: float, min_cells: int, occurrences: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Connected areas in the top ``top_pct`` % of the map, ranked by mean score.

    ``status`` is "known occurrence" when a known occurrence lies inside the
    target (useful as a sanity check) and "new target" otherwise.
    """
    empty = gpd.GeoDataFrame(columns=COLUMNS, geometry="geometry", crs=grid.crs)
    mask = np.isfinite(rank_map) & (rank_map >= 1 - top_pct / 100.0)
    labels, n = kernels.label_components(mask)
    if n == 0:
        return empty
    count, mean_score, max_score = kernels.component_stats(labels, score_map, n)
    _, mean_std, _ = kernels.component_stats(labels, std_map, n)
    keep = np.flatnonzero(count >= min_cells) + 1
    if len(keep) == 0:
        return empty

    kept = np.where(np.isin(labels, keep), labels, 0).astype(np.int32)
    parts: dict[int, list] = defaultdict(list)
    for geom, value in shapes(kept, mask=kept > 0, transform=grid.transform):
        parts[int(value)].append(shape(geom))

    rows = []
    for lab in keep:
        k = lab - 1
        rows.append({
            "cells": int(count[k]),
            "area_km2": float(count[k] * grid.res**2 / 1e6),
            "mean_score": float(mean_score[k]),
            "max_score": float(max_score[k]),
            "mean_uncertainty": float(mean_std[k]),
            "geometry": shapely.union_all(parts[int(lab)]),
        })
    gdf = (gpd.GeoDataFrame(rows, geometry="geometry", crs=grid.crs)
           .sort_values("mean_score", ascending=False).reset_index(drop=True))
    gdf["rank"] = np.arange(1, len(gdf) + 1)
    gdf["target_id"] = [f"T{i:03d}" for i in gdf["rank"]]

    occ = occurrences.to_crs(grid.crs)[["geometry"]]
    hits = gpd.sjoin(occ, gdf[["target_id", "geometry"]], predicate="within")["target_id"].value_counts()
    gdf["known_occurrences"] = gdf["target_id"].map(hits).fillna(0).astype(int)
    gdf["status"] = np.where(gdf["known_occurrences"] > 0, "known occurrence", "new target")
    return gdf[COLUMNS]


def load_targets(targets_path, target_ids=None, max_targets: int = 5, prefer_new: bool = True,
                 licences: gpd.GeoDataFrame | None = None) -> gpd.GeoDataFrame:
    """Targets to follow up: the given IDs, or the top ``max_targets`` by rank,
    with targets that have no known occurrence first when ``prefer_new``.

    With ``licences`` (zamex.licences) the targets get ``licence`` and ``in_licence_pct`` columns, the top
    targets are picked among those with ground inside the licences, and a target asked for by ID that lies
    wholly outside them is refused."""
    from zamex import licences as lic_mod

    if not targets_path.exists():
        raise FileNotFoundError("no targets yet; run `zamex train` first")
    targets = lic_mod.annotate(gpd.read_file(targets_path, layer="targets"), licences)
    has_lic = "in_licence_pct" in targets.columns
    if target_ids:
        missing = sorted(set(target_ids) - set(targets["target_id"]))
        if missing:
            raise ValueError(f"unknown target ids {missing}")
        targets = targets[targets["target_id"].isin(target_ids)]
        outside = sorted(targets.loc[targets["in_licence_pct"] <= 0, "target_id"]) if has_lic else []
        if outside:
            raise ValueError(f"{', '.join(outside)} {'is' if len(outside) == 1 else 'are'} outside your licences; "
                             "check who holds that ground before any work there. To plan it anyway, set "
                             "stay_in_licence: false under survey: or field: in the config")
    else:
        if has_lic:
            targets = targets[targets["in_licence_pct"] > 0]
            if targets.empty:
                raise ValueError("none of the targets has ground inside your licences")
        if prefer_new:  # new ideas first, each group still in rank order
            targets = targets.sort_values(["status", "rank"], key=lambda c: c.ne("new target") if c.name == "status" else c)
        targets = targets.head(max_targets)
    if targets.empty:
        raise ValueError("no matching targets")
    return targets
