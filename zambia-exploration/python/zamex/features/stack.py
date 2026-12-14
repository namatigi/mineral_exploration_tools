"""Build the feature stack: every model input as a band on the grid.

Feature families:
* geophysics / satellite rasters as ingested, plus optional derivatives
  (``hgm`` horizontal gradient, ``tilt``, ``vdr``)
* lithology one-hot bands (NaN where the map has no unit)
* distance to any lithological contact and to the nearest fault (Rust EDT)
* geology-aware inputs (``features:`` in the config): ratios of two grids (K/Th by default), distance to the
  contacts of named units (e.g. the Ore Shale), and distance to fault intersections and fault bends
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from rasterio.features import rasterize

from zamex import kernels
from zamex import progress
from zamex.config import Config
from zamex.features.derivatives import tilt_derivative, vertical_derivative
from zamex.features.structure import fault_bends, fault_intersections
from zamex.grid import Grid
from zamex.hub import Hub
from zamex.hub.ingest import VECTOR_PAD_M
from zamex.rasters import read_raster, write_raster


@dataclass
class FeatureStack:
    grid: Grid
    names: list[str]
    data: np.ndarray  # (n_features, rows, cols), float64

    def table(self) -> np.ndarray:
        """(cells, features) matrix in row-major cell order."""
        return self.data.reshape(len(self.names), -1).T

    def save(self, path) -> Path:
        return write_raster(path, self.grid, self.data, self.names)

    @classmethod
    def load(cls, path) -> "FeatureStack":
        data, names = read_raster(path)
        return cls(Grid.from_raster(path), names, data)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40] or "unit"


def build_feature_stack(cfg: Config, hub: Hub | None = None) -> FeatureStack:
    hub = hub or Hub(cfg)
    grid = cfg.grid()
    res = grid.res
    names: list[str] = []
    layers: list[np.ndarray] = []

    def add(name: str, arr: np.ndarray) -> None:
        if arr.shape != grid.shape:
            raise ValueError(f"{name}: shape {arr.shape} != grid {grid.shape}")
        if name in names:
            name = f"{name}_{len(names)}"
        names.append(name)
        layers.append(np.asarray(arr, dtype=np.float64))

    derivative_fns = {
        "hgm": lambda a: kernels.horizontal_gradient(a, res),
        "tilt": lambda a: tilt_derivative(a, res),
        "vdr": lambda a: vertical_derivative(a, res),
    }
    for spec in cfg.rasters:
        path = hub.raster_path(spec.name)
        if not path.exists():
            raise FileNotFoundError(f"{spec.name} is not in the hub; run `zamex ingest` first")
        arr = read_raster(path)[0][0]
        add(spec.name, arr)
        for d in spec.derivatives:
            if d not in derivative_fns:
                raise ValueError(f"{spec.name}: unknown derivative '{d}' (use {sorted(derivative_fns)})")
            add(f"{spec.name}_{d}", derivative_fns[d](arr))
        progress.advance(cfg.rasters.index(spec) + 1, len(cfg.rasters), "grids")

    raw = {spec.name: layers[names.index(spec.name)] for spec in cfg.rasters}
    for num, den in cfg.features.ratios:
        if num in raw and den in raw:  # e.g. K/Th: potassic alteration, not just potassium-rich rock
            with np.errstate(divide="ignore", invalid="ignore"):
                ratio = raw[num] / raw[den]
            ratio[~np.isfinite(ratio) | ~(raw[den] > 0)] = np.nan
            add(f"{num}_over_{den}", ratio)

    # Vectors are rasterised on a padded grid so features near the edges
    # still see faults and contacts just outside the area.
    pad = int(math.ceil(VECTOR_PAD_M / res))
    pgrid = grid.padded(pad)

    def crop(a: np.ndarray) -> np.ndarray:
        return a[pad:pad + grid.height, pad:pad + grid.width]

    if cfg.lithology:
        lith = hub.read_vector("lithology")
        field = cfg.lithology.field
        units = sorted(lith[field].astype(str).unique())
        code_of = {u: i + 1 for i, u in enumerate(units)}
        codes_p = rasterize(
            ((geom, code_of[str(u)]) for geom, u in zip(lith.geometry, lith[field])),
            out_shape=pgrid.shape, transform=pgrid.transform, fill=0, dtype="int32",
        )
        codes = crop(codes_p)
        mapped = codes > 0
        for unit, code in code_of.items():
            add(f"lith_{_slug(unit)}", np.where(mapped, (codes == code).astype(float), np.nan))
        add("dist_contact_m", crop(kernels.distance_transform(kernels.contacts(codes_p), res)))
        for fname, pattern in cfg.features.unit_contacts.items():
            rx = re.compile(pattern, re.IGNORECASE)
            chosen = [code for unit, code in code_of.items() if rx.search(unit)]
            if not chosen:
                print(f"features: no map unit matches '{pattern}' (unit_contacts.{fname}); skipped")
                continue
            # 1 = the chosen units, 2 = any other mapped unit, 0 = unmapped (contacts() ignores 0)
            two = np.where(codes_p == 0, 0, np.where(np.isin(codes_p, chosen), 1, 2)).astype(np.int32)
            add(f"dist_{_slug(fname)}_contact_m", crop(kernels.distance_transform(kernels.contacts(two), res)))

    if cfg.faults:
        faults = hub.read_vector("faults")
        if len(faults):
            fmask = rasterize(
                ((g, 1) for g in faults.geometry),
                out_shape=pgrid.shape, transform=pgrid.transform, fill=0, all_touched=True, dtype="uint8",
            ).astype(bool)
            add("dist_fault_m", crop(kernels.distance_transform(fmask, res)))
            sites = {}
            if cfg.features.fault_intersections:
                sites["dist_fault_intersection_m"] = fault_intersections(faults.geometry)
            if cfg.features.fault_bend_deg > 0:
                sites["dist_fault_bend_m"] = fault_bends(faults.geometry, cfg.features.fault_bend_deg, simplify_m=res)
            for fname, points in sites.items():
                if points:
                    pmask = rasterize(((p, 1) for p in points), out_shape=pgrid.shape, transform=pgrid.transform,
                                      fill=0, dtype="uint8").astype(bool)
                    if pmask.any():
                        add(fname, crop(kernels.distance_transform(pmask, res)))

    if not layers:
        raise ValueError("no features: add rasters, lithology or faults to the config")
    data = np.stack(layers)
    data[~np.isfinite(data)] = np.nan  # "no fault anywhere" (inf) becomes missing
    return FeatureStack(grid, names, data)
