"""Load raw layers (GSD maps, geophysics grids, occurrence tables, satellite
indices) into the hub: reproject to the model CRS, clip, clean geometry,
resample rasters onto the grid, and record provenance."""

from __future__ import annotations

import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box

from zamex import progress
from zamex.config import Config, LayerSpec
from zamex.grid import Grid
from zamex.hub.store import Hub, sha256_of
from zamex.rasters import reproject_to_grid, write_raster

# Vectors are kept this far beyond the grid so distance-to-fault/contact
# features are right at the edges of the area.
VECTOR_PAD_M = 10_000.0

COMMODITY_SYNONYMS = {
    "cu": {"cu", "copper"},
    "co": {"co", "cobalt"},
    "au": {"au", "gold"},
    "ag": {"ag", "silver"},
    "mn": {"mn", "manganese"},
    "ni": {"ni", "nickel"},
    "zn": {"zn", "zinc"},
    "pb": {"pb", "lead"},
    "li": {"li", "lithium"},
    "u": {"u", "uranium"},
    "fe": {"fe", "iron"},
    "emerald": {"emerald", "emeralds", "be", "beryl"},
}

POLYGONAL = ("Polygon", "MultiPolygon")
LINEAR = ("LineString", "MultiLineString")


def matches_commodity(value, commodity: str) -> bool:
    """True if a free-text commodity field mentions ``commodity`` as a whole word,
    e.g. 'Cu-Co', 'Copper, cobalt' and 'cu' all match 'Cu'."""
    wanted = COMMODITY_SYNONYMS.get(commodity.lower(), {commodity.lower()})
    tokens = {t.lower() for t in re.split(r"[^A-Za-z]+", str(value)) if t}
    return bool(tokens & wanted)


def read_vector_source(cfg: Config, spec: LayerSpec) -> gpd.GeoDataFrame:
    path = cfg.resolve(spec.path)
    if not path.exists():
        raise FileNotFoundError(f"{spec.name}: {path} not found (see README, 'Getting the data')")
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path)
        missing = [c for c in (spec.lon_col, spec.lat_col) if c not in df.columns]
        if missing:
            raise ValueError(f"{spec.name}: columns {missing} not in {path.name}; have {list(df.columns)}")
        df = df.dropna(subset=[spec.lon_col, spec.lat_col])
        gdf = gpd.GeoDataFrame(
            df, geometry=gpd.points_from_xy(df[spec.lon_col], df[spec.lat_col]), crs=spec.crs or "EPSG:4326"
        )
    else:
        gdf = gpd.read_file(path, layer=spec.layer)
        if gdf.crs is None:
            if not spec.crs:
                raise ValueError(
                    f"{spec.name}: {path.name} has no CRS. Set 'crs:' for this layer in the config "
                    "(older Zambian maps are often Arc 1950, e.g. EPSG:20935 for UTM 35S)."
                )
            gdf = gdf.set_crs(spec.crs)
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()
    gdf["geometry"] = gdf.geometry.make_valid()
    return gdf


def _prepare(gdf: gpd.GeoDataFrame, grid: Grid, pad_m: float, keep: tuple[str, ...] | None) -> gpd.GeoDataFrame:
    gdf = gdf.to_crs(grid.crs)
    xmin, ymin, xmax, ymax = grid.bounds
    gdf = gdf.clip(box(xmin - pad_m, ymin - pad_m, xmax + pad_m, ymax + pad_m))
    gdf = gdf.explode(index_parts=False)
    if keep:
        gdf = gdf[gdf.geom_type.isin(keep)]
    return gdf.reset_index(drop=True)


def _register_vector(hub: Hub, cfg: Config, spec: LayerSpec, gdf, stored: str, summary: str) -> None:
    src = cfg.resolve(spec.path)
    hub.register(
        name=spec.name, kind="vector", source_path=str(src), stored_as=stored, crs=str(gdf.crs),
        summary=summary, source=spec.source, licence=spec.licence, sha256=sha256_of(src),
    )


def ingest_rasters(cfg: Config, grid: Grid, hub: Hub) -> list[str]:
    done = []
    for spec in cfg.rasters:
        src = cfg.resolve(spec.path)
        if not src.exists():
            raise FileNotFoundError(f"{spec.name}: {src} not found (see README, 'Getting the data')")
        arr = reproject_to_grid(src, grid, resampling=spec.resampling, crs=spec.crs)
        cover = float(np.isfinite(arr).mean())
        if cover == 0:
            raise ValueError(f"{spec.name}: no data inside the area; check the file's CRS and extent")
        out = write_raster(hub.raster_path(spec.name), grid, arr, [spec.name])
        hub.register(
            name=spec.name, kind="raster", source_path=str(src), stored_as=str(out), crs=grid.crs,
            summary=f"{cover:.0%} of grid covered", source=spec.source, licence=spec.licence,
            sha256=sha256_of(src),
        )
        done.append(spec.name)
        progress.advance(len(done), len(cfg.rasters), "grids loaded")
    return done


def ingest_lithology(cfg: Config, grid: Grid, hub: Hub) -> int:
    spec = cfg.lithology
    gdf = read_vector_source(cfg, spec)
    if not spec.field or spec.field not in gdf.columns:
        raise ValueError(f"lithology: set 'field' to the unit column; available: {list(gdf.columns)}")
    gdf = _prepare(gdf, grid, VECTOR_PAD_M, POLYGONAL)[[spec.field, "geometry"]]
    stored = hub.write_vector(gdf, "lithology")
    _register_vector(hub, cfg, spec, gdf, stored, f"{len(gdf)} polygons, {gdf[spec.field].nunique()} units")
    return len(gdf)


def ingest_faults(cfg: Config, grid: Grid, hub: Hub) -> int:
    spec = cfg.faults
    gdf = _prepare(read_vector_source(cfg, spec), grid, VECTOR_PAD_M, LINEAR)[["geometry"]]
    stored = hub.write_vector(gdf, "faults")
    _register_vector(hub, cfg, spec, gdf, stored, f"{len(gdf)} lines")
    return len(gdf)


def ingest_occurrences(cfg: Config, grid: Grid, hub: Hub) -> int:
    spec = cfg.occurrences
    gdf = read_vector_source(cfg, spec)
    commodity = cfg.model.commodity
    if spec.field:
        if spec.field not in gdf.columns:
            raise ValueError(f"occurrences: no column '{spec.field}'; have {list(gdf.columns)}")
        gdf = gdf[gdf[spec.field].map(lambda v: matches_commodity(v, commodity))]
    gdf = _prepare(gdf, grid, 0.0, None)
    gdf["geometry"] = gdf.geometry.representative_point()
    if gdf.empty:
        raise ValueError(f"no {commodity} occurrences fall inside the area; the model needs at least a few")
    stored = hub.write_vector(gdf, "occurrences")
    _register_vector(hub, cfg, spec, gdf, stored, f"{len(gdf)} {commodity} occurrences")
    return len(gdf)


def ingest_all(cfg: Config) -> dict:
    grid = cfg.grid()
    hub = Hub(cfg)
    report = {"rasters": ingest_rasters(cfg, grid, hub)}
    if cfg.lithology:
        report["lithology_polygons"] = ingest_lithology(cfg, grid, hub)
    if cfg.faults:
        report["fault_lines"] = ingest_faults(cfg, grid, hub)
    if cfg.occurrences:
        report["occurrences"] = ingest_occurrences(cfg, grid, hub)
    if cfg.licences:
        from zamex import licences

        report["licences"] = licences.ingest(cfg, hub)
    return report
