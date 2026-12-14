"""Training labels from known occurrences."""

from __future__ import annotations

import geopandas as gpd
import numpy as np
from scipy import ndimage

from zamex import kernels
from zamex.grid import Grid


def positive_mask(occurrences: gpd.GeoDataFrame, grid: Grid, buffer_m: float) -> np.ndarray:
    """Cells containing, or within ``buffer_m`` of, a known occurrence.

    Everything else is *unlabeled*, not negative: absence of a recorded
    occurrence is not evidence of absence of mineralisation.
    """
    pts = occurrences.to_crs(grid.crs).geometry.representative_point()
    rows, cols, inside = grid.rowcol(pts.x.to_numpy(), pts.y.to_numpy())
    mask = np.zeros(grid.shape, dtype=bool)
    mask[rows[inside], cols[inside]] = True
    if buffer_m > 0 and mask.any():
        mask = kernels.distance_transform(mask, grid.res) <= buffer_m
    return mask


def cluster_centres(points: gpd.GeoDataFrame, grid: Grid, buffer_m: float,
                    strength: str = "robust_z") -> gpd.GeoDataFrame:
    """One point per cluster of ``points``: the member nearest the cluster's strength-weighted centre.

    Points whose ``buffer_m`` footprints touch on the grid form one cluster. Within it, the
    ``strength`` column (if there is one) pulls the centre towards the strongest points; the
    weakest point gets no pull, so the centre sits under the peak of an anomaly rather than in
    the middle of the sampled area. Snapping to a member keeps the centre on a sampled site.
    """
    pts = points.to_crs(grid.crs).geometry.representative_point()
    x, y = pts.x.to_numpy(), pts.y.to_numpy()
    rows, cols, inside = grid.rowcol(x, y)
    footprint = positive_mask(points, grid, buffer_m)
    cluster_of_cell, n = ndimage.label(footprint, structure=np.ones((3, 3), dtype=bool))
    cluster = np.zeros(len(points), dtype=int)
    cluster[inside] = cluster_of_cell[rows[inside], cols[inside]]
    z = (np.nan_to_num(points[strength].to_numpy(float)) if strength in points.columns
         else np.zeros(len(points)))
    keep = []
    for c in range(1, n + 1):
        i = np.flatnonzero(cluster == c)
        w = z[i] - z[i].min() + 1e-3
        cx, cy = np.average(x[i], weights=w), np.average(y[i], weights=w)
        keep.append(i[np.argmin((x[i] - cx) ** 2 + (y[i] - cy) ** 2)])
    return points.iloc[keep]


def cluster_positive_mask(points: gpd.GeoDataFrame, grid: Grid, buffer_m: float,
                          strength: str = "robust_z") -> np.ndarray:
    """Positive cells for extra positive layers such as stage-2 ``soil_anomalies``: one occurrence per cluster.

    A soil anomaly is a dispersion halo several hundred metres across around one source, and
    sampling every 25 m puts hundreds of anomalous samples on it. Buffered one by one, as
    occurrences are, they made a single target dozens of positive cells (half again as many as
    all the occurrences in the demo), spilling onto the basement and cover rocks around the
    source, and the model learnt that one target and ranked unseen deposits elsewhere lower.
    Counting each cluster once, at its centre (see ``cluster_centres``), gives a confirmed
    anomaly the same weight as a known occurrence. Scattered points, such as occurrences added
    by hand, are each their own cluster and are labelled exactly as ``positive_mask`` would.
    """
    return positive_mask(cluster_centres(points, grid, buffer_m, strength), grid, buffer_m)
