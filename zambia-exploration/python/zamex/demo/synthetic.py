"""Generate a SYNTHETIC, Copperbelt-style dataset for testing the pipeline.

Nothing here is real geology or real data. It imitates the kind of inputs the
GSD and satellites provide, in the formats and coordinate systems you will
meet:

* lithology polygons in Arc 1950 / UTM 35S (EPSG:20935), like older GSD maps
* fault lines in WGS 84 / UTM 35S (EPSG:32735)
* magnetics and gravity grids in UTM; potassium radiometrics in lon/lat
* Sentinel-2 style clay and NDVI index grids
* an occurrence table (CSV, lon/lat) with free-text commodities, including
  non-copper distractors that the commodity filter must drop
* a mining licence written as a licence lists it: corner coordinates in
  degrees, minutes and seconds on the Arc 1950 datum, on the 6-second
  cadastre grid. It leaves the north-east of the area out, so some targets
  fall outside it

Deposits are placed where a sediment-hosted Cu model expects them: in the
Lower Roan, close to the basement contact, favoured near faults, with subtle
geophysical and alteration halos. Only some deposits are "revealed" as known
occurrences; the rest are written to a truth file so the demo can check
whether the model finds deposits it was never shown.
"""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Transformer
from rasterio.features import rasterize, shapes
from rasterio.warp import Resampling, calculate_default_transform, reproject
from scipy.ndimage import gaussian_filter
from shapely.geometry import LineString, shape

from zamex import kernels
from zamex.config import Config
from zamex.grid import Grid
from zamex.rasters import write_raster

UNITS = {
    1: "Basement (granite, gneiss)",
    2: "Lower Roan (ore shale, arenite)",
    3: "Upper Roan (dolomite)",
    4: "Mwashia (carbonaceous shale)",
    5: "Kundelungu (diamictite, shale)",
}
LEGACY_CRS = "EPSG:20935"  # Arc 1950 / UTM zone 35S


def _smooth_noise(rng, shape_, sigma_cells: float) -> np.ndarray:
    f = gaussian_filter(rng.normal(size=shape_), sigma=max(sigma_cells, 0.5), mode="reflect")
    return (f - f.mean()) / (f.std() + 1e-12)


def _lut(units: np.ndarray, table: dict[int, float]) -> np.ndarray:
    lut = np.zeros(max(table) + 1)
    for k, v in table.items():
        lut[k] = v
    return lut[units]


def _write_lonlat(path, grid: Grid, arr: np.ndarray, name: str) -> None:
    """Write a grid-CRS array as a lon/lat GeoTIFF (to exercise reprojection)."""
    import rasterio

    xmin, ymin, xmax, ymax = grid.bounds
    t, w, h = calculate_default_transform(grid.crs, "EPSG:4326", grid.width, grid.height, xmin, ymin, xmax, ymax)
    out = np.full((h, w), np.nan, dtype=np.float32)
    reproject(arr.astype(np.float32), out, src_transform=grid.transform, src_crs=grid.crs, src_nodata=np.nan,
              dst_transform=t, dst_crs="EPSG:4326", dst_nodata=np.nan, resampling=Resampling.bilinear)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", crs="EPSG:4326", transform=t, width=w, height=h,
                       count=1, dtype="float32", nodata=np.nan, compress="deflate") as dst:
        dst.write(out, 1)
        dst.set_band_description(1, name)


def generate(cfg: Config, seed: int = 7, n_deposits: int = 30, reveal_fraction: float = 0.6) -> dict:
    grid = cfg.grid()
    res = grid.res
    rng = np.random.default_rng(seed)
    X, Y = grid.cell_centers()
    shp = grid.shape
    u = (X - X.min()) / (X.max() - X.min())
    v = (Y - Y.min()) / (Y.max() - Y.min())

    # Folded stratigraphy: anticlines expose basement domes (cf. the Kafue Anticline).
    s = (np.sin(2 * np.pi * (1.2 * u + 1.0 * v))
         + 0.55 * np.sin(2 * np.pi * (0.7 * u - 1.4 * v) + 1.0)
         + 0.45 * _smooth_noise(rng, shp, 2500 / res))
    q = np.quantile(s, [0.28, 0.43, 0.68, 0.80])
    units = np.select([s >= q[3], s >= q[2], s >= q[1], s >= q[0]], [1, 2, 3, 4], default=5).astype(np.int32)

    # Faults: NE and NW sets; some run beyond the area.
    xmin, ymin, xmax, ymax = grid.bounds
    span = max(xmax - xmin, ymax - ymin)
    faults = []
    for _ in range(8):
        cx, cy = rng.uniform(xmin, xmax), rng.uniform(ymin, ymax)
        az = np.deg2rad(rng.choice([45.0, 135.0]) + rng.normal(0, 12))
        half = rng.uniform(0.2, 0.5) * span
        dx, dy = np.sin(az) * half, np.cos(az) * half
        faults.append(LineString([(cx - dx, cy - dy), (cx + dx, cy + dy)]))
    fault_mask = rasterize(((f, 1) for f in faults), out_shape=shp, transform=grid.transform,
                           all_touched=True, fill=0, dtype="uint8").astype(bool)
    d_fault = kernels.distance_transform(fault_mask, res)

    basement = units == 1
    next_to_basement = np.zeros(shp, dtype=bool)
    next_to_basement[1:, :] |= basement[:-1, :]
    next_to_basement[:-1, :] |= basement[1:, :]
    next_to_basement[:, 1:] |= basement[:, :-1]
    next_to_basement[:, :-1] |= basement[:, 1:]
    d_contact = kernels.distance_transform((units == 2) & next_to_basement, res)

    # Deposits: mostly Lower Roan near the basement contact, favoured near faults,
    # plus some fault-hosted ones in other units that break the main rule, so
    # the demo is not unrealistically easy.
    in_model = np.where((units == 2) & (d_contact <= 1500),
                        np.exp(-d_contact / 700) * (0.25 + np.exp(-d_fault / 1500)), 0.0)
    off_model = np.where((units >= 3) & (d_fault <= 1000), 0.02 * np.exp(-d_fault / 800), 0.0)
    weight = (in_model + off_model).ravel()
    if weight.sum() <= 0:
        raise ValueError("area too small for the synthetic geology; use a finer resolution")
    xs, ys = X.ravel(), Y.ravel()
    deposits: list[tuple[float, float]] = []
    min_sep = 2500.0
    for _ in range(5000):
        if len(deposits) >= n_deposits:
            break
        i = rng.choice(weight.size, p=weight / weight.sum())
        if all((xs[i] - a) ** 2 + (ys[i] - b) ** 2 >= min_sep**2 for a, b in deposits):
            deposits.append((xs[i], ys[i]))
    dep = np.array(deposits)
    order = rng.permutation(len(dep))
    n_rev = int(round(reveal_fraction * len(dep)))
    revealed, hidden = dep[order[:n_rev]], dep[order[n_rev:]]

    # Halo strength varies by deposit; some leave almost no surface signature
    # (deep or under cover, as many Copperbelt orebodies are).
    halo = np.zeros(shp)
    for x0, y0 in dep:
        strength = rng.uniform(0.0, 1.0)
        halo += strength * np.exp(-(((X - x0) ** 2 + (Y - y0) ** 2) / 600.0**2))
    halo = np.clip(halo, 0, 1)

    # Geophysics and satellite stand-ins (units: nT, % K, mGal, ratio).
    mag = (gaussian_filter(_lut(units, {1: 120, 2: 10, 3: 40, 4: 0, 5: -15}), 1500 / res)
           + 25 * _smooth_noise(rng, shp, 4000 / res) - 20 * halo
           + 0.002 * (X - X.mean()) + rng.normal(0, 3, shp))
    k_pct = np.clip(gaussian_filter(_lut(units, {1: 3.2, 2: 2.3, 3: 0.6, 4: 2.0, 5: 1.6}), 400 / res)
                    + 0.35 * halo + 0.25 * _smooth_noise(rng, shp, 1500 / res) + rng.normal(0, 0.08, shp), 0.05, None)
    g = gaussian_filter(s, 6000 / res)
    gravity = 6 * (g - g.mean()) / (g.std() + 1e-12) + 0.6 * _smooth_noise(rng, shp, 8000 / res) + rng.normal(0, 0.15, shp)
    ndvi = np.clip(0.4 + 0.15 * _smooth_noise(rng, shp, 3000 / res) + rng.normal(0, 0.03, shp), 0.05, 0.85)
    clay = (1.15 + 0.05 * halo * (1 - ndvi) - 0.12 * ndvi
            + 0.03 * _smooth_noise(rng, shp, 1000 / res) + rng.normal(0, 0.015, shp))

    # Layers added later draw from their own generator, so everything above stays as it was for a given seed.
    extra = np.random.default_rng(seed + 1000)
    # Thorium follows the rock types like potassium but is not raised over the alteration halos: K/Th picks out
    # the potassic alteration, where potassium alone also lights up the granites.
    th_ppm = np.clip(gaussian_filter(_lut(units, {1: 20.0, 2: 12.0, 3: 3.0, 4: 11.0, 5: 9.0}), 400 / res)
                     + 1.2 * _smooth_noise(extra, shp, 1500 / res) + extra.normal(0, 0.4, shp), 0.5, None)

    rasters = {r.name: cfg.resolve(r.path) for r in cfg.rasters}
    arrays = {"mag_tmi": mag, "gravity_bouguer": gravity, "clay_hydroxyl": clay, "ndvi": ndvi, "th_ppm": th_ppm}
    for name, arr in arrays.items():
        if name in rasters:
            write_raster(rasters[name], grid, arr, [name])
    if "k_pct" in rasters:
        _write_lonlat(rasters["k_pct"], grid, k_pct, "k_pct")

    if cfg.lithology:
        polys = [(shape(geom), UNITS[int(val)]) for geom, val in shapes(units, transform=grid.transform)]
        lith = gpd.GeoDataFrame({cfg.lithology.field or "UNIT": [p[1] for p in polys]},
                                geometry=[p[0] for p in polys], crs=grid.crs).to_crs(LEGACY_CRS)
        path = cfg.resolve(cfg.lithology.path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        lith.to_file(path, layer=cfg.lithology.layer or "lithology", driver="GPKG")
    if cfg.faults:
        path = cfg.resolve(cfg.faults.path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        gpd.GeoDataFrame({"name": [f"F{i + 1:02d}" for i in range(len(faults))]}, geometry=faults,
                         crs=grid.crs).to_file(path, layer=cfg.faults.layer or "faults", driver="GPKG")

    to_ll = Transformer.from_crs(grid.crs, "EPSG:4326", always_xy=True)
    if cfg.occurrences:
        spec = cfg.occurrences
        lon, lat = to_ll.transform(revealed[:, 0], revealed[:, 1])
        occ = pd.DataFrame({
            "name": [f"OCC-{i + 1:03d}" for i in range(len(revealed))],
            spec.field or "commodity": rng.choice(["Cu-Co", "Cu", "Copper", "Cu, Co"], size=len(revealed)),
            spec.lon_col: np.round(lon, 6), spec.lat_col: np.round(lat, 6), "source": "synthetic",
            spec.year_field or "year": extra.integers(1925, 2021, size=len(revealed)),  # discovery year
        })
        n_other = 6
        ox, oy = rng.uniform(xmin, xmax, n_other), rng.uniform(ymin, ymax, n_other)
        olon, olat = to_ll.transform(ox, oy)
        others = pd.DataFrame({
            "name": [f"OCC-{len(revealed) + i + 1:03d}" for i in range(n_other)],
            spec.field or "commodity": rng.choice(["Mn", "Au", "Emerald", "Manganese"], size=n_other),
            spec.lon_col: np.round(olon, 6), spec.lat_col: np.round(olat, 6), "source": "synthetic",
            spec.year_field or "year": extra.integers(1925, 2021, size=n_other),
        })
        path = cfg.resolve(spec.path)
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.concat([occ, others], ignore_index=True).to_csv(path, index=False)

    hlon, hlat = to_ll.transform(hidden[:, 0], hidden[:, 1])
    truth = cfg.path("truth") if "truth" in cfg.paths else cfg.resolve("data/demo/truth/hidden_deposits.csv")
    truth.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"lon": np.round(hlon, 6), "lat": np.round(hlat, 6)}).to_csv(truth, index=False)

    out = {"deposits": len(dep), "revealed": len(revealed), "hidden": len(hidden),
           "distractor_occurrences": 6, "grid": f"{grid.height} x {grid.width} cells at {res:.0f} m"}
    if cfg.licences is not None:
        out["licence"] = write_demo_licence(cfg)
    return out


DEMO_LICENCE = "DEMO-HQ-LEL"
#: the licence's corners as fractions of the study area (west→east, south→north): all of it but the north-east
DEMO_CORNERS = [(0.0, 0.0), (1.0, 0.0), (1.0, 0.62), (0.7, 0.62), (0.7, 1.0), (0.0, 1.0)]


def _dms(value: float, pos: str, neg: str) -> str:
    total = round(abs(value) * 3600)
    return f"{total // 3600}°{total % 3600 // 60:02d}'{total % 60:02d}\"{neg if value < 0 else pos}"


def demo_licence_text(bbox_wgs84) -> str:
    """The demo licence's corners as a licence lists them (Arc 1950 latitude/longitude, 6-second grid)."""
    w, s_, e, n = bbox_wgs84
    lines = ["Corner  Latitude  Longitude"]
    for i, (fx, fy) in enumerate(DEMO_CORNERS, start=1):
        lon = round((w + fx * (e - w)) * 600) / 600  # 6 seconds = 1/600 degree
        lat = round((s_ + fy * (n - s_)) * 600) / 600
        lines.append(f"{i}  {_dms(lat, 'N', 'S')}  {_dms(lon, 'E', 'W')}")
    return "\n".join(lines) + "\n"


def write_demo_licence(cfg: Config) -> str:
    """Write the demo's mining licence where ``licences:`` in the config points; returns its number."""
    import datetime as dt

    from zamex import licences

    gdf, _ = licences.from_corners(
        demo_licence_text(cfg.bbox_wgs84), licences.ARC_1950, licence=DEMO_LICENCE,
        holder="Copperbelt Demo Exploration Ltd (SYNTHETIC)", type=licences.TYPES[0],
        expires=(dt.date.today() + dt.timedelta(days=3 * 365)).isoformat())
    path = cfg.resolve(cfg.licences.path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    gdf.to_crs(licences.WGS_84)[licences.COLUMNS].to_file(path, layer=cfg.licences.layer or licences.LAYER,
                                                          driver="GPKG")
    return DEMO_LICENCE
