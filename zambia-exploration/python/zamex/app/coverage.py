"""How much of the study area each data layer covers: the coverage preview on the Project & data page.

The model can only learn from a layer where it has data, and an airborne survey often covers part of a study
area. This reads the configured source files onto a coarse version of the model grid (at most ``MAX_CELLS``
cells a side) and reports, per layer, the share of the area with data; the known occurrences of the model's
commodity inside the area; and the faults. Nothing is changed. The result is cached until a file, the study
area, the cell size or the commodity changes."""

from __future__ import annotations

import dataclasses as dc
import math

import numpy as np

from zamex.grid import Grid

MAX_CELLS = 160


@dc.dataclass
class LayerCoverage:
    name: str
    kind: str  # "grid", "geological map", "faults", "occurrences"
    share: float | None = None  # share of the area with data; None for layers that are not areas
    mask: np.ndarray | None = None  # coarse cells with data
    note: str = ""  # "file missing", "312 faults in the area", or why the file could not be read


@dc.dataclass
class Coverage:
    grid: Grid  # the coarse grid over the study area
    layers: list[LayerCoverage]
    points: np.ndarray  # (n, 2) map coordinates of the known occurrences inside the area

    @property
    def area_layers(self) -> list[LayerCoverage]:
        return [layer for layer in self.layers if layer.mask is not None]

    def count(self) -> np.ndarray:
        """How many of the grids and maps have data in each coarse cell."""
        masks = [layer.mask for layer in self.area_layers]
        return np.sum(masks, axis=0) if masks else np.zeros(self.grid.shape, dtype=int)


def coarse_grid(cfg) -> Grid:
    full = cfg.grid()
    factor = max(1, math.ceil(max(full.width, full.height) / MAX_CELLS))
    return Grid.from_bbox_wgs84(cfg.bbox_wgs84, cfg.crs, cfg.resolution_m * factor)


def _specs(cfg) -> list:
    out = [(r, "grid") for r in cfg.rasters]
    out += [(spec, kind) for spec, kind in ((cfg.lithology, "geological map"), (cfg.faults, "faults"),
                                            (cfg.occurrences, "occurrences")) if spec is not None]
    return out


def _key(cfg) -> tuple:
    files = []
    for spec, kind in _specs(cfg):
        path = cfg.resolve(spec.path)
        files.append((spec.name, kind, str(path), path.stat().st_mtime_ns if path.exists() else None, spec.crs,
                      spec.layer, spec.field))
    return (cfg.crs, tuple(cfg.bbox_wgs84), cfg.resolution_m, cfg.model.commodity, tuple(files))


_cache: dict[tuple, Coverage] = {}


def coverage(cfg) -> Coverage:
    key = _key(cfg)
    if key in _cache:
        return _cache[key]
    from rasterio.features import rasterize
    from shapely.geometry import box

    from zamex.hub.ingest import matches_commodity, read_vector_source
    from zamex.rasters import reproject_to_grid

    grid = coarse_grid(cfg)
    area = box(*grid.bounds)
    layers, points = [], np.empty((0, 2))
    for spec, kind in _specs(cfg):
        if not cfg.resolve(spec.path).exists():
            layers.append(LayerCoverage(spec.name, kind, note="file missing"))
            continue
        try:
            if kind == "grid":
                mask = np.isfinite(reproject_to_grid(cfg.resolve(spec.path), grid, resampling="nearest", crs=spec.crs))
                layers.append(LayerCoverage(spec.name, kind, float(mask.mean()), mask))
                continue
            gdf = read_vector_source(cfg, spec).to_crs(grid.crs)
            if kind == "geological map":
                shapes = [(g, 1) for g in gdf.geometry if g is not None and not g.is_empty]
                mask = rasterize(shapes, out_shape=grid.shape, transform=grid.transform, fill=0,
                                 dtype="uint8").astype(bool) if shapes else np.zeros(grid.shape, bool)
                layers.append(LayerCoverage(spec.name, kind, float(mask.mean()), mask))
            elif kind == "faults":
                n = int(gdf.intersects(area).sum())
                layers.append(LayerCoverage(spec.name, kind, note=f"{n:,} fault{'s' if n != 1 else ''} in the area"))
            else:
                commodity = cfg.model.commodity
                if spec.field and spec.field in gdf.columns:
                    gdf = gdf[gdf[spec.field].map(lambda v: matches_commodity(v, commodity))]
                pts = gdf.geometry.representative_point()
                pts = pts[pts.within(area)]
                points = np.column_stack([pts.x.to_numpy(), pts.y.to_numpy()]) if len(pts) else points
                n = len(pts)
                layers.append(LayerCoverage(spec.name, kind,
                                            note=f"{n:,} {commodity} occurrence{'s' if n != 1 else ''} in the area"))
        except Exception as e:  # noqa: BLE001  (one unreadable file must not hide the others)
            layers.append(LayerCoverage(spec.name, kind, note=f"could not read: {str(e).splitlines()[0][:80]}"))
    result = Coverage(grid, layers, points)
    _cache.clear()  # one project's result is plenty to keep
    _cache[key] = result
    return result
