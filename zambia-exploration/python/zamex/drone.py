"""Bring drone flights back into the data hub.

* ``ingest_flight_log``: the CSV that ``zamex-gcs fly`` writes becomes a
  flight-track line in the hub's ``flights`` layer (for coverage checks and
  the audit trail).
* ``grid_drone_survey``: readings from a drone-borne sensor (magnetometer,
  gamma spectrometer) or any point survey with lon/lat become a GeoTIFF,
  gridded by the Rust IDW kernel, and are registered in the hub catalog.

Sensor data usually needs corrections before gridding (diurnal/base-station
correction and heading/lag correction for magnetics, height correction for
gamma). Apply those in the sensor's own software first; this module grids
what it is given.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from pyproj import Transformer  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402
from shapely.geometry import LineString  # noqa: E402

from zamex import kernels  # noqa: E402
from zamex.config import Config  # noqa: E402
from zamex.grid import Grid  # noqa: E402
from zamex.hub import Hub  # noqa: E402
from zamex.hub.store import sha256_of  # noqa: E402
from zamex.rasters import write_raster  # noqa: E402

FLIGHT_LOG_REQUIRED = ["utc_s", "lat", "lon", "rel_alt_m", "armed"]


def read_flight_log(path) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = [c for c in FLIGHT_LOG_REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"{Path(path).name} is not a zamex-gcs flight log (missing {missing})")
    return df.dropna(subset=["lat", "lon"])


def _duration_s(track: pd.DataFrame) -> float:
    """Flight time from the autopilot's clock (time_boot_ms) when it is usable,
    otherwise from the laptop clock. They agree on real flights; in a
    time-accelerated simulation only the autopilot clock is right."""
    if "time_boot_ms" in track and track["time_boot_ms"].is_monotonic_increasing:
        return float(track["time_boot_ms"].iloc[-1] - track["time_boot_ms"].iloc[0]) / 1000.0
    return float(track["utc_s"].iloc[-1] - track["utc_s"].iloc[0])


def ingest_flight_log(cfg: Config, path) -> dict:
    path = Path(path)
    df = read_flight_log(path)
    airborne = df[df["armed"] == 1]
    track = airborne if len(airborne) >= 2 else df
    if len(track) < 2:
        raise ValueError(f"{path.name}: fewer than two positions logged")
    to_grid = Transformer.from_crs("EPSG:4326", cfg.crs, always_xy=True)
    x, y = to_grid.transform(track["lon"].to_numpy(), track["lat"].to_numpy())
    line = LineString(np.column_stack([x, y]))
    flight_id = path.stem
    row = {
        "flight_id": flight_id,
        "start_utc": datetime.fromtimestamp(float(track["utc_s"].iloc[0]), tz=timezone.utc).isoformat(timespec="seconds"),
        "duration_min": round(_duration_s(track) / 60.0, 2),
        "distance_km": round(line.length / 1000.0, 3),
        "max_alt_m": round(float(track["rel_alt_m"].max()), 1),
        "min_battery_pct": float(track["battery_pct"].min()) if "battery_pct" in track else np.nan,
        "samples": int(len(track)),
        "source_file": str(path),
    }
    new = gpd.GeoDataFrame([row], geometry=[line], crs=cfg.crs)
    hub = Hub(cfg)
    if hub.has_vector("flights"):
        old = hub.read_vector("flights")
        old = old[old["flight_id"] != flight_id]
        new = pd.concat([old, new], ignore_index=True) if len(old) else new
    stored = hub.write_vector(gpd.GeoDataFrame(new, geometry="geometry", crs=cfg.crs), "flights")
    hub.register(
        name=f"flight:{flight_id}", kind="flight", source_path=str(path), stored_as=stored, crs=cfg.crs,
        summary=f"{row['distance_km']} km, {row['duration_min']} min, max {row['max_alt_m']} m",
        source="zamex-gcs flight log", sha256=sha256_of(path),
    )
    return row


def survey_grid(x: np.ndarray, y: np.ndarray, crs: str, cell_m: float, pad_m: float) -> Grid:
    """Smallest cell-aligned grid covering the readings plus ``pad_m``."""
    xmin = math.floor((x.min() - pad_m) / cell_m) * cell_m
    ymin = math.floor((y.min() - pad_m) / cell_m) * cell_m
    xmax = math.ceil((x.max() + pad_m) / cell_m) * cell_m
    ymax = math.ceil((y.max() + pad_m) / cell_m) * cell_m
    width, height = int(round((xmax - xmin) / cell_m)), int(round((ymax - ymin) / cell_m))
    if width * height > 50_000_000:
        raise ValueError(f"grid would be {width} x {height} cells; use a larger --cell")
    return Grid(crs, from_origin(xmin, ymax, cell_m, cell_m), width, height)


def grid_drone_survey(cfg: Config, path, value_col: str, lon_col: str = "lon", lat_col: str = "lat",
                      cell_m: float = 5.0, radius_m: float | None = None, name: str | None = None,
                      out_dir: str = "data/raw/drone") -> dict:
    """Grid a point survey CSV (lon/lat + one value column) to a GeoTIFF.

    The search radius defaults to 0.75 x the planned line spacing (so the gap
    between flight lines is filled) and at least 3 cells.
    """
    path = Path(path)
    df = pd.read_csv(path)
    missing = [c for c in (lon_col, lat_col, value_col) if c not in df.columns]
    if missing:
        raise ValueError(f"{path.name}: columns {missing} not found; have {list(df.columns)}")
    df = df[[lon_col, lat_col, value_col]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(df) < 3:
        raise ValueError(f"{path.name}: fewer than 3 usable readings")
    x, y = Transformer.from_crs("EPSG:4326", cfg.crs, always_xy=True).transform(
        df[lon_col].to_numpy(), df[lat_col].to_numpy())
    x, y, v = np.asarray(x), np.asarray(y), df[value_col].to_numpy(dtype=float)
    radius = radius_m or max(0.75 * cfg.survey.line_spacing_m, 3 * cell_m)
    grid = survey_grid(x, y, cfg.crs, cell_m, pad_m=radius / 2)
    arr = kernels.grid_idw(x, y, v, grid, radius)

    name = name or f"drone_{value_col}_{path.stem}"
    out = write_raster(cfg.resolve(out_dir) / f"{name}.tif", grid, arr, [value_col])
    png = out.with_suffix(".png")
    _quicklook(png, grid, arr, x, y, f"{name} ({value_col})")
    coverage = float(np.isfinite(arr).mean())
    Hub(cfg).register(
        name=name, kind="raster", source_path=str(path), stored_as=str(out), crs=cfg.crs,
        summary=f"{len(v)} readings gridded at {cell_m:g} m (radius {radius:g} m), {coverage:.0%} of extent filled",
        source="drone survey", sha256=sha256_of(path),
    )
    return {"raster": out, "map": png, "readings": int(len(v)), "cell_m": cell_m, "radius_m": radius,
            "rows": grid.height, "cols": grid.width, "coverage": coverage,
            "min": float(np.nanmin(arr)), "max": float(np.nanmax(arr))}


def _quicklook(path: Path, grid: Grid, arr: np.ndarray, x, y, title: str) -> None:
    xmin, ymin, xmax, ymax = grid.bounds
    fig, ax = plt.subplots(figsize=(7, 6))
    lo, hi = np.nanpercentile(arr, [2, 98])
    im = ax.imshow(arr, extent=(xmin, xmax, ymin, ymax), cmap="viridis", vmin=lo, vmax=hi, interpolation="nearest")
    step = max(1, len(x) // 4000)
    ax.plot(x[::step], y[::step], ",", color="white", alpha=0.5)
    fig.colorbar(im, ax=ax, shrink=0.8)
    ax.set_title(title)
    ax.ticklabel_format(style="plain", useOffset=False)
    ax.tick_params(labelsize=7)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
