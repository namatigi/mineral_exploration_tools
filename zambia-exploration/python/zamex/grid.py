"""The model grid. Every layer is resampled onto one regular, north-up grid
in a projected CRS (default UTM zone 35S, EPSG:32735, which covers most of
Zambia's mining districts)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from affine import Affine
from pyproj import Transformer
from rasterio.transform import from_origin


@dataclass(frozen=True)
class Grid:
    crs: str
    transform: Affine
    width: int
    height: int

    @classmethod
    def from_bbox_wgs84(cls, bbox, crs: str, resolution: float) -> "Grid":
        """Grid covering a lon/lat box, with edges snapped to whole cells."""
        if resolution <= 0:
            raise ValueError("resolution must be positive")
        lon_min, lat_min, lon_max, lat_max = map(float, bbox)
        if not (lon_min < lon_max and lat_min < lat_max):
            raise ValueError("bbox must be [lon_min, lat_min, lon_max, lat_max]")
        tr = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
        xmin, ymin, xmax, ymax = tr.transform_bounds(lon_min, lat_min, lon_max, lat_max, densify_pts=21)
        r = float(resolution)
        xmin, ymin = math.floor(xmin / r) * r, math.floor(ymin / r) * r
        xmax, ymax = math.ceil(xmax / r) * r, math.ceil(ymax / r) * r
        return cls(str(crs), from_origin(xmin, ymax, r, r), int(round((xmax - xmin) / r)), int(round((ymax - ymin) / r)))

    @classmethod
    def from_raster(cls, path: str | Path) -> "Grid":
        with rasterio.open(path) as src:
            t = src.transform
            if t.b or t.d or abs(t.a + t.e) > 1e-9 * abs(t.a):
                raise ValueError(f"{path}: only square, north-up cells are supported")
            return cls(src.crs.to_string(), t, src.width, src.height)

    @property
    def res(self) -> float:
        return float(self.transform.a)

    @property
    def shape(self) -> tuple[int, int]:
        return (self.height, self.width)

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        xmin, ymax = self.transform.c, self.transform.f
        return (xmin, ymax - self.height * self.res, xmin + self.width * self.res, ymax)

    def cell_centers(self) -> tuple[np.ndarray, np.ndarray]:
        """(X, Y) arrays of cell-centre coordinates, each shaped like the grid."""
        xs = self.transform.c + (np.arange(self.width) + 0.5) * self.res
        ys = self.transform.f - (np.arange(self.height) + 0.5) * self.res
        return np.meshgrid(xs, ys)

    def padded(self, n: int) -> "Grid":
        """The same grid with ``n`` extra cells on every side."""
        t = from_origin(self.transform.c - n * self.res, self.transform.f + n * self.res, self.res, self.res)
        return Grid(self.crs, t, self.width + 2 * n, self.height + 2 * n)

    def rowcol(self, xs, ys) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Row/col of points (grid CRS) and a mask of those inside the grid."""
        cols = np.floor((np.asarray(xs, dtype=float) - self.transform.c) / self.res).astype(np.int64)
        rows = np.floor((self.transform.f - np.asarray(ys, dtype=float)) / self.res).astype(np.int64)
        inside = (rows >= 0) & (rows < self.height) & (cols >= 0) & (cols < self.width)
        return rows, cols, inside

    def profile(self, count: int = 1, dtype: str = "float32") -> dict:
        is_float = np.issubdtype(np.dtype(dtype), np.floating)
        return {
            "driver": "GTiff",
            "crs": self.crs,
            "transform": self.transform,
            "width": self.width,
            "height": self.height,
            "count": count,
            "dtype": dtype,
            "nodata": np.nan if is_float else 0,
            "compress": "deflate",
        }
