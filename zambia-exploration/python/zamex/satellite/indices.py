"""Sentinel-2 alteration indices computed with the Rust ratio kernels.

Indices (surface reflectance, ratios are unaffected by the 1e-4 scaling):

* ``iron_oxide``    B4 / B2   ferric iron, gossans, laterite
* ``clay_hydroxyl`` B11 / B12 Al-OH / Mg-OH clays, sericite (hydrothermal alteration)
* ``ndvi``          (B8 - B4) / (B8 + B4)  vegetation; kept as a model input so
  the model can learn to discount the ratios under miombo woodland

Sentinel-2 has only two SWIR bands, so it flags alteration but cannot tell
clay species apart; use ASTER or EnMAP/EMIT for that.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio

from zamex import kernels
from zamex.grid import Grid
from zamex.rasters import reproject_to_grid, write_raster

#: Band order of the GeoTIFF written by ``zamex.satellite.gee.export_alteration``.
S2_EXPORT_BANDS = ["B2", "B3", "B4", "B8", "B11", "B12"]
REQUIRED = ("B2", "B4", "B8", "B11", "B12")


def iron_oxide(b4, b2) -> np.ndarray:
    return kernels.ratio(b4, b2)


def clay_hydroxyl(b11, b12) -> np.ndarray:
    return kernels.ratio(b11, b12)


def ndvi(b8, b4) -> np.ndarray:
    return kernels.normalized_difference(b8, b4)


def alteration_indices(bands: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    missing = [b for b in REQUIRED if b not in bands]
    if missing:
        raise ValueError(f"missing Sentinel-2 bands {missing}")
    return {
        "iron_oxide": iron_oxide(bands["B4"], bands["B2"]),
        "clay_hydroxyl": clay_hydroxyl(bands["B11"], bands["B12"]),
        "ndvi": ndvi(bands["B8"], bands["B4"]),
    }


def indices_from_geotiff(path, grid: Grid, band_names: list[str] | None = None) -> dict[str, np.ndarray]:
    """Resample a multi-band Sentinel-2 GeoTIFF onto ``grid`` and compute indices.

    Band names come from the file's band descriptions when present, otherwise
    from ``band_names`` (default: the order used by our Earth Engine export).
    """
    with rasterio.open(path) as src:
        desc = list(src.descriptions)
        count = src.count
    names = desc if all(desc) else (band_names or S2_EXPORT_BANDS)
    if len(names) < count:
        names = list(names) + [f"band_{i}" for i in range(len(names) + 1, count + 1)]
    index = {n: i for i, n in enumerate(names[:count], start=1)}
    missing = [b for b in REQUIRED if b not in index]
    if missing:
        raise ValueError(f"{Path(path).name}: bands {missing} not found; bands are {names[:count]}")
    bands = {b: reproject_to_grid(path, grid, band=index[b]) for b in REQUIRED}
    return alteration_indices(bands)


def write_indices(indices: dict[str, np.ndarray], grid: Grid, out_dir) -> list[Path]:
    out_dir = Path(out_dir)
    return [write_raster(out_dir / f"{name}.tif", grid, arr, [name]) for name, arr in indices.items()]
