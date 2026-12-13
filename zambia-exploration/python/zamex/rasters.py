"""GeoTIFF read/write and reprojection onto the model grid (rasterio/GDAL)."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject

from zamex.grid import Grid


def _nodata_to_nan(data: np.ndarray, nodata) -> np.ndarray:
    if nodata is not None and not np.isnan(nodata):
        data[data == nodata] = np.nan
    return data


def write_raster(path, grid: Grid, data, names: Sequence[str] | None = None, dtype: str = "float32") -> Path:
    arr = np.asarray(data)
    if arr.ndim == 2:
        arr = arr[None]
    if arr.shape[1:] != grid.shape:
        raise ValueError(f"array shape {arr.shape[1:]} does not match grid {grid.shape}")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", **grid.profile(count=arr.shape[0], dtype=dtype)) as dst:
        dst.write(arr.astype(dtype))
        for i, name in enumerate(names or [], start=1):
            dst.set_band_description(i, name)
    return path


def read_raster(path) -> tuple[np.ndarray, list[str]]:
    """All bands as float64 (bands, rows, cols) with nodata → NaN, plus band names."""
    with rasterio.open(path) as src:
        data = _nodata_to_nan(src.read().astype(np.float64), src.nodata)
        names = [d or f"band_{i}" for i, d in enumerate(src.descriptions, start=1)]
    return data, names


def reproject_to_grid(path, grid: Grid, band: int = 1, resampling: str = "bilinear",
                      crs: str | None = None) -> np.ndarray:
    """Read one band of any GDAL raster, or a Geosoft grid (.grd/.gxf), and resample it onto ``grid``.
    ``crs`` is used when the file has no map projection of its own."""
    try:
        method = Resampling[resampling]
    except KeyError:
        raise ValueError(f"unknown resampling '{resampling}' (try bilinear, nearest, cubic, average)") from None
    from zamex import geosoft

    if geosoft.is_geosoft_grid(path) or Path(path).suffix.lower() == ".gxf":
        g = geosoft.read_grid(path, crs)
        if not g.crs:
            raise geosoft.CRSNeeded(path, g.crs_note)
        data, src_transform, src_crs = g.data, g.transform, g.crs
    else:
        with rasterio.open(path) as src:
            src_crs = src.crs or crs
            if src_crs is None:
                raise ValueError(f"{path} has no CRS; add 'crs: EPSG:...' to the layer in the configuration")
            data = _nodata_to_nan(src.read(band).astype(np.float64), src.nodata)
            src_transform = src.transform
    out = np.full(grid.shape, np.nan, dtype=np.float64)
    reproject(
        source=data,
        destination=out,
        src_transform=src_transform,
        src_crs=src_crs,
        src_nodata=np.nan,
        dst_transform=grid.transform,
        dst_crs=grid.crs,
        dst_nodata=np.nan,
        resampling=method,
    )
    return out
