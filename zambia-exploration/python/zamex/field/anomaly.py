"""Soil geochemical anomalies, gridded element maps, and training layers for
the prospectivity model.

Thresholds use robust statistics on log10 values: background = median,
spread = 1.4826 x MAD (the median absolute deviation, scaled to match a
standard deviation for normal data), anomaly = median + k x spread. A few
very high values cannot drag the background up, as they would a mean and
standard deviation. Samples flagged as contaminated (roads, mine waste,
smelter fallout, villages) are kept on the map but left out of the
statistics and of the model labels.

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

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

from zamex import kernels  # noqa: E402
from zamex.drone import survey_grid  # noqa: E402
from zamex.rasters import write_raster  # noqa: E402

MAD_TO_SD = 1.4826


def detect_anomalies(samples: gpd.GeoDataFrame, column: str, k: float = 2.0, exclude=None,
                     barren_clearance_m: float = 50.0) -> tuple[gpd.GeoDataFrame, dict]:
    """Flag anomalous and barren samples for one element column (ppm)."""
    out = samples.copy()
    v = out[column].astype(float).to_numpy()
    valid = np.isfinite(v) & (v > 0)
    excl = np.zeros(len(out), bool) if exclude is None else np.asarray(exclude, bool)
    base = valid & ~excl
    if base.sum() < 5:
        raise ValueError(f"only {int(base.sum())} usable {column} values; need at least 5 for background statistics")
    logv = np.full(len(out), np.nan)
    logv[valid] = np.log10(v[valid])
    med = float(np.median(logv[base]))
    spread = max(MAD_TO_SD * float(np.median(np.abs(logv[base] - med))), 0.02)  # floor guards against zero MAD
    thr = med + k * spread
    out["log10_value"] = logv
    out["robust_z"] = (logv - med) / spread
    out["anomaly"] = base & (logv >= thr)
    quiet = base & (logv <= med)
    if out["anomaly"].any() and quiet.any():  # keep "barren" clear of anomalies
        tree = cKDTree(np.column_stack([out.geometry.x[out["anomaly"]], out.geometry.y[out["anomaly"]]]))
        d, _ = tree.query(np.column_stack([out.geometry.x, out.geometry.y]))
        quiet &= d > barren_clearance_m
    out["barren"] = quiet
    stats = {
        "column": column, "samples": int(len(out)), "usable": int(valid.sum()), "excluded_contaminated": int((valid & excl).sum()),
        "background_ppm": round(10**med, 2), "threshold_ppm": round(10**thr, 2), "k": k,
        "anomalies": int(out["anomaly"].sum()), "barren": int(out["barren"].sum()),
        "max_ppm": float(np.nanmax(v)) if valid.any() else None,
    }
    return out, stats


def grid_log_values(samples: gpd.GeoDataFrame, cell_m: float, radius_m: float):
    """IDW grid (Rust kernel) of log10 values over the sampled area."""
    ok = samples[np.isfinite(samples["log10_value"])]
    x, y = ok.geometry.x.to_numpy(), ok.geometry.y.to_numpy()
    grid = survey_grid(x, y, str(samples.crs), cell_m, pad_m=radius_m / 2)
    return grid, kernels.grid_idw(x, y, ok["log10_value"].to_numpy(), grid, radius_m)


def soil_map(path, samples: gpd.GeoDataFrame, stats: dict, cell_m: float, radius_m: float, title: str) -> dict:
    """Write a GeoTIFF of log10 values plus a PNG with anomalies marked."""
    grid, arr = grid_log_values(samples, cell_m, radius_m)
    tif = write_raster(path, grid, arr, [f"log10_{stats['column']}"])
    xmin, ymin, xmax, ymax = grid.bounds
    fig, ax = plt.subplots(figsize=(8, 7))
    im = ax.imshow(arr, extent=(xmin, xmax, ymin, ymax), cmap="YlOrRd", interpolation="nearest")
    s = samples
    ax.scatter(s.geometry.x, s.geometry.y, s=3, c="#555555", label="samples")
    a = s[s["anomaly"]]
    ax.scatter(a.geometry.x, a.geometry.y, s=16, facecolors="none", edgecolors="#0033cc", linewidths=0.8,
               label=f"anomaly ≥ {stats['threshold_ppm']:.0f} ppm")
    c = s[s.get("contamination_flag", False) == True]  # noqa: E712
    if len(c):
        ax.scatter(c.geometry.x, c.geometry.y, s=18, marker="x", c="black", label="contamination noted")
    fig.colorbar(im, ax=ax, shrink=0.8, label=f"log10 {stats['column']}")
    ax.set_title(title)
    ax.legend(loc="lower right", fontsize=7)
    ax.ticklabel_format(style="plain", useOffset=False)
    ax.tick_params(labelsize=7)
    png = tif.with_suffix(".png")
    fig.savefig(png, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return {"raster": tif, "map": png, "rows": grid.height, "cols": grid.width,
            "filled": float(np.isfinite(arr).mean())}
