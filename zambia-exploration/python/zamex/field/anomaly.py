"""Soil geochemical anomalies, gridded element maps, and training layers for
the prospectivity model.

Thresholds use robust statistics on log10 values: background = median,
spread = 1.4826 x MAD (the median absolute deviation, scaled to match a
standard deviation for normal data), anomaly = median + k x spread. A few
very high values cannot drag the background up, as they would a mean and
standard deviation. Samples flagged as contaminated (roads, mine waste,
smelter fallout, villages) are kept on the map but left out of the
statistics and of the model labels.

Ground types: laterite and ferricrete scavenge metals and carry a higher
background than residual B-horizon soil, and Kalahari sand a much lower one,
so one threshold for the whole area flags laterite and hides anomalies in
the sand. With ``groups`` (the form's horizon field), each ground type gets
its own background and threshold; a type with fewer than ``min_group``
usable samples uses the statistics of all samples together.

Several elements: with pathfinders (e.g. Co and As with Cu), each element
becomes a robust z-score against its own ground type's background, and the
anomaly index is their average, each element counting for at most ±3 (so
one element alone, however high, can't make an anomaly). A sample is
anomalous when its index is above median + k x spread of the index. Copper
with cobalt is far more convincing than copper alone, which can come from a
single mineralised boulder or a contaminated bag.

Two hub layers are written for the model:
* ``soil_anomalies``: anomalous samples, usable as extra positives
* ``soil_barren``: samples at or below background with no anomaly nearby,
  usable as reliable negatives. Use these with care: a quiet surface does not
  rule out mineralisation under deep cover (much of the Copperbelt is deep),
  so the model only uses them if ``model.reliable_negative_layers`` says so.
"""

from __future__ import annotations

import geopandas as gpd
import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

from zamex import kernels  # noqa: E402
from zamex.drone import survey_grid  # noqa: E402
from zamex.rasters import write_raster  # noqa: E402

MAD_TO_SD = 1.4826
Z_CAP = 3.0  # the most one element adds to the multi-element index


def _robust(values: np.ndarray) -> tuple[float, float]:
    """Median and robust spread (1.4826 x MAD, at least 0.02 so a constant background can't give 0)."""
    med = float(np.median(values))
    return med, max(MAD_TO_SD * float(np.median(np.abs(values - med))), 0.02)


def _group_labels(samples: gpd.GeoDataFrame, groups) -> np.ndarray:
    if groups is None:
        return np.full(len(samples), "all", dtype=object)
    g = pd.Series(np.asarray(groups, dtype=object), index=samples.index).fillna("").astype(str).str.strip()
    return np.where(g == "", "not recorded", g).astype(object)


def robust_scores(samples: gpd.GeoDataFrame, column: str, base: np.ndarray, groups=None,
                  min_group: int = 15) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[dict]]:
    """log10 values, their median and spread per sample (from its ground type, or from all samples when the type
    has fewer than ``min_group`` usable values), and a row of statistics per ground type."""
    v = samples[column].astype(float).to_numpy()
    valid = np.isfinite(v) & (v > 0)
    logv = np.full(len(v), np.nan)
    logv[valid] = np.log10(v[valid])
    use = base & valid
    if use.sum() < 5:
        raise ValueError(f"only {int(use.sum())} usable {column} values; need at least 5 for background statistics")
    pooled = _robust(logv[use])
    labels = _group_labels(samples, groups)
    med, spread = np.full(len(v), pooled[0]), np.full(len(v), pooled[1])
    rows = []
    for g in sorted(set(labels)):
        inside = labels == g
        n = int((use & inside).sum())
        own = n >= min_group or groups is None
        m, s = _robust(logv[use & inside]) if own else pooled
        med[inside], spread[inside] = m, s
        rows.append({"ground": g, "samples": int(inside.sum()), "usable": n, "own_statistics": bool(own),
                     "background_ppm": round(10 ** m, 2), "spread_log10": round(s, 3)})
    return logv, med, spread, rows


def _barren(out: gpd.GeoDataFrame, quiet: np.ndarray, clearance_m: float) -> np.ndarray:
    """Quiet samples with no anomaly within ``clearance_m``."""
    if out["anomaly"].any() and quiet.any():
        tree = cKDTree(np.column_stack([out.geometry.x[out["anomaly"]], out.geometry.y[out["anomaly"]]]))
        d, _ = tree.query(np.column_stack([out.geometry.x, out.geometry.y]))
        quiet = quiet & (d > clearance_m)
    return quiet


def detect_anomalies(samples: gpd.GeoDataFrame, column: str, k: float = 2.0, exclude=None,
                     barren_clearance_m: float = 50.0, groups=None,
                     min_group: int = 15) -> tuple[gpd.GeoDataFrame, dict]:
    """Flag anomalous and barren samples for one element column (ppm), with one background per ground type when
    ``groups`` is given."""
    out = samples.copy()
    v = out[column].astype(float).to_numpy()
    valid = np.isfinite(v) & (v > 0)
    excl = np.zeros(len(out), bool) if exclude is None else np.asarray(exclude, bool)
    base = valid & ~excl
    logv, med, spread, by_group = robust_scores(out, column, base, groups, min_group)
    thr = med + k * spread
    out["ground"] = _group_labels(out, groups)
    out["log10_value"] = logv
    out["robust_z"] = (logv - med) / spread
    out["threshold_ppm"] = np.round(10 ** thr, 2)
    out["anomaly"] = base & (logv >= thr)
    out["barren"] = _barren(out, base & (logv <= med), barren_clearance_m)
    pm, ps = _robust(logv[base])
    for row in by_group:
        inside = out["ground"].to_numpy() == row["ground"]
        row["threshold_ppm"] = round(10 ** (np.log10(row["background_ppm"]) + k * row["spread_log10"]), 2)
        row["anomalies"] = int(out["anomaly"].to_numpy()[inside].sum())
    stats = {
        "column": column, "samples": int(len(out)), "usable": int(valid.sum()), "excluded_contaminated": int((valid & excl).sum()),
        "background_ppm": round(10**pm, 2), "threshold_ppm": round(10 ** (pm + k * ps), 2), "k": k,
        "anomalies": int(out["anomaly"].sum()), "barren": int(out["barren"].sum()),
        "max_ppm": float(np.nanmax(v)) if valid.any() else None,
        "by_ground": by_group,
    }
    return out, stats


def detect_multi_element(samples: gpd.GeoDataFrame, elements: list[str], k: float = 2.0, exclude=None,
                         barren_clearance_m: float = 50.0, groups=None,
                         min_group: int = 15) -> tuple[gpd.GeoDataFrame, dict]:
    """Anomalies on the average robust z-score of several elements (``{El}_ppm`` columns), each against its own
    ground type's background. A sample needs values for at least half of the elements."""
    out = samples.copy()
    excl = np.zeros(len(out), bool) if exclude is None else np.asarray(exclude, bool)
    zs, per_element = [], {}
    for el in elements:
        col = f"{el}_ppm"
        v = out[col].astype(float).to_numpy()
        logv, med, spread, by_group = robust_scores(out, col, ~excl, groups, min_group)
        z = (logv - med) / spread
        out[f"{el}_z"] = z
        zs.append(z)
        per_element[el] = {"by_ground": by_group, "usable": int((np.isfinite(v) & (v > 0)).sum())}
    Z = np.column_stack(zs)
    have = np.isfinite(Z).sum(axis=1)
    total = np.where(np.isfinite(Z), np.clip(Z, -Z_CAP, Z_CAP), 0.0).sum(axis=1)  # no element carries it alone
    index = np.where(have >= max(1, -(-len(elements) // 2)), total / np.maximum(have, 1), np.nan)
    base = np.isfinite(index) & ~excl
    if base.sum() < 5:
        raise ValueError(f"only {int(base.sum())} samples have enough of {', '.join(elements)}; need at least 5")
    med, spread = _robust(index[base])
    thr = med + k * spread
    out["ground"] = _group_labels(out, groups)
    out["index"] = index
    out["log10_value"] = index  # what the soil map grids
    out["robust_z"] = (index - med) / spread
    out["anomaly"] = base & (index >= thr)
    out["barren"] = _barren(out, base & (index <= med), barren_clearance_m)
    leading = np.array([elements[int(np.nanargmax(r))] if np.isfinite(r).any() else "" for r in Z], dtype=object)
    out["leading_element"] = np.where(out["anomaly"], leading, "")
    stats = {
        "column": "index", "elements": list(elements), "samples": int(len(out)), "usable": int(base.sum()),
        "excluded_contaminated": int((np.isfinite(index) & excl).sum()), "k": k,
        "background_index": round(med, 2), "threshold_index": round(thr, 2),
        "anomalies": int(out["anomaly"].sum()), "barren": int(out["barren"].sum()),
        "per_element": per_element,
        "by_ground": [{"ground": g, "samples": int((out["ground"] == g).sum()),
                       "anomalies": int(out.loc[out["ground"] == g, "anomaly"].sum())}
                      for g in sorted(set(out["ground"]))],
    }
    return out, stats


def _legend(stats: dict) -> str:
    if "elements" in stats:
        return f"anomaly (index ≥ {stats['threshold_index']:.1f})"
    own = [g for g in stats.get("by_ground", []) if g["own_statistics"] and g["ground"] != "all"]
    if len(own) > 1:
        return "anomaly (threshold by ground type)"
    return f"anomaly ≥ {stats['threshold_ppm']:.0f} ppm"


def grid_log_values(samples: gpd.GeoDataFrame, cell_m: float, radius_m: float):
    """IDW grid (Rust kernel) of log10 values over the sampled area."""
    ok = samples[np.isfinite(samples["log10_value"])]
    x, y = ok.geometry.x.to_numpy(), ok.geometry.y.to_numpy()
    grid = survey_grid(x, y, str(samples.crs), cell_m, pad_m=radius_m / 2)
    return grid, kernels.grid_idw(x, y, ok["log10_value"].to_numpy(), grid, radius_m)


def soil_map(path, samples: gpd.GeoDataFrame, stats: dict, cell_m: float, radius_m: float, title: str) -> dict:
    """Write a GeoTIFF of log10 values plus a PNG with anomalies marked."""
    grid, arr = grid_log_values(samples, cell_m, radius_m)
    tif = write_raster(path, grid, arr, ["anomaly_index" if "elements" in stats else f"log10_{stats['column']}"])
    xmin, ymin, xmax, ymax = grid.bounds
    # One zoomed panel per sampled target (background sites are scattered far
    # apart, so a single map of everything shrinks the targets to specks).
    groups = [(tid, g) for tid, g in samples.groupby("target_id")
              if str(tid).lower() not in ("background", "", "nan")] if "target_id" in samples else []
    groups = groups or [(None, samples)]
    ncol = min(3, len(groups))
    nrow = -(-len(groups) // ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(5.2 * ncol, 4.8 * nrow), squeeze=False)
    finite = arr[np.isfinite(arr)]
    vmin, vmax = (np.percentile(finite, [2, 98]) if finite.size else (0, 1))
    im = None
    for ax, (tid, g) in zip(axes.ravel(), groups):
        gx0, gy0, gx1, gy1 = g.total_bounds
        pad = max(gx1 - gx0, gy1 - gy0) * 0.08 + radius_m
        im = ax.imshow(arr, extent=(xmin, xmax, ymin, ymax), cmap="YlOrRd", vmin=vmin, vmax=vmax,
                       interpolation="nearest")
        ax.scatter(g.geometry.x, g.geometry.y, s=4, c="#555555", label="samples")
        a = g[g["anomaly"]]
        ax.scatter(a.geometry.x, a.geometry.y, s=18, facecolors="none", edgecolors="#0033cc", linewidths=0.8,
                   label=_legend(stats))
        c = g[g["contamination_flag"].astype(bool)] if "contamination_flag" in g else g.iloc[0:0]
        if len(c):
            ax.scatter(c.geometry.x, c.geometry.y, s=22, marker="x", c="black", label="contamination noted")
        ax.set_xlim(gx0 - pad, gx1 + pad)
        ax.set_ylim(gy0 - pad, gy1 + pad)
        ax.set_aspect("equal")
        n_anom = int(g["anomaly"].sum())
        ax.set_title(f"{tid}: {n_anom} of {len(g)} samples anomalous" if tid else title, fontsize=10)
        ax.ticklabel_format(style="plain", useOffset=False)
        ax.tick_params(labelsize=6)
    for ax in axes.ravel()[len(groups):]:
        ax.axis("off")
    axes.ravel()[0].legend(loc="lower left", fontsize=7)
    fig.suptitle(title, fontsize=12)
    fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.8,
                 label=("anomaly index (mean robust z of " + ", ".join(stats["elements"]) + ")")
                 if "elements" in stats else f"log10 {stats['column']}")
    png = tif.with_suffix(".png")
    fig.savefig(png, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return {"raster": tif, "map": png, "rows": grid.height, "cols": grid.width,
            "filled": float(np.isfinite(arr).mean())}
