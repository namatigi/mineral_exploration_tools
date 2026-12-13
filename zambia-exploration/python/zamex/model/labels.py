"""Training labels from known occurrences."""

from __future__ import annotations

import geopandas as gpd
import numpy as np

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
