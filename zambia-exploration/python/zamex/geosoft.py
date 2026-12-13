"""Geosoft (Oasis montaj) data: binary grids (.grd), GXF grids (.gxf) and XYZ line data (.xyz).

Airborne magnetic, radiometric and gravity surveys are normally delivered in
these formats. Grids can be used directly as raster layers (ingest reads them
through :func:`read_grid`); ``zamex import-geosoft`` also converts them to
GeoTIFF, and grids XYZ line data with the Rust IDW kernel.

A Geosoft database (.gdb) is a closed format with no public description. The
same line data is normally delivered as XYZ as well; otherwise export it from
Oasis montaj (Database → Export → XYZ).

Binary grid layout (little-endian), checked against grids written by Oasis
montaj (see tests/test_geosoft.py):

* a 512-byte header: element size ES (+1024 when compressed), sign flag SF
  (0 unsigned, 1 signed, 2 float, 3 colour), NE elements per vector, NV
  vectors, KX (1: vectors are rows, -1: columns), element and vector spacing,
  the origin X0/Y0 (the south-west grid point), rotation (degrees,
  counter-clockwise), ZBASE and ZMULT (value = stored / ZMULT + ZBASE);
* uncompressed: NE x NV values from the origin, one vector after another;
* compressed: a 16-byte block header (signature 0xF8E7D8C7, type 2 = zlib,
  block count, vectors per block), 64-bit block offsets, 32-bit block sizes;
  each block is a 16-byte header followed by a zlib stream;
* Geosoft "dummy" values mark cells without data.

The map projection is in a sidecar ``<grid>.grd.xml`` written by Oasis montaj.
"""

from __future__ import annotations

import io
import math
import re
import struct
import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from affine import Affine

#: Map projections Zambian survey data normally uses (offered first when one must be chosen).
ZAMBIA_CRS = {
    "EPSG:20935": "Arc 1950 / UTM zone 35S",
    "EPSG:20934": "Arc 1950 / UTM zone 34S",
    "EPSG:20936": "Arc 1950 / UTM zone 36S",
    "EPSG:32735": "WGS 84 / UTM zone 35S",
    "EPSG:32734": "WGS 84 / UTM zone 34S",
    "EPSG:32736": "WGS 84 / UTM zone 36S",
    "EPSG:4326": "WGS 84 (longitude/latitude)",
    "EPSG:4209": "Arc 1950 (longitude/latitude)",
}

_HEADER = struct.Struct("<5i7d48s16s5i4fdi")  # the defined first 188 bytes of the 512-byte header
_COMPRESSED_SIGNATURE = 0xF8E7D8C7
_ZLIB = 2
# (element size, sign flag) -> numpy dtype, and the dummy (no data) value Geosoft uses for it
_DTYPES = {(1, 0): "<u1", (1, 1): "<i1", (2, 0): "<u2", (2, 1): "<i2",
           (4, 0): "<u4", (4, 1): "<i4", (4, 2): "<f4", (8, 2): "<f8"}
_DUMMIES = {"<u1": 255, "<i1": -127, "<u2": 65535, "<i2": -32767,
            "<u4": 4294967295, "<i4": -2147483647, "<f4": -1e32, "<f8": -1e32}
GRID_SUFFIXES = (".grd", ".gxf")
LINE_SUFFIXES = (".xyz",)
_LINE_KEYWORDS = {"line", "tie", "trend", "test", "random", "baseline"}


class CRSNeeded(ValueError):
    """The file has no map projection we can use; the caller must supply one."""

    def __init__(self, path, said: str = ""):
        self.path, self.said = Path(path), said
        hint = f" (its metadata says '{said}', which isn't a known EPSG name)" if said else ""
        super().__init__(
            f"{self.path.name} has no usable map projection{hint}. Say which one it is, e.g. "
            "EPSG:20935 for Arc 1950 / UTM zone 35S or EPSG:32735 for WGS 84 / UTM zone 35S.")


@dataclass
class GeosoftGrid:
    data: np.ndarray  # float64 (rows, cols), north row first, NaN = no data
    transform: Affine  # top-left corner of the top-left cell; includes any rotation
    crs: str | None
    cell: tuple[float, float]  # (x, y) spacing in map units
    rotation: float = 0.0  # degrees, counter-clockwise
    label: str = ""
    crs_note: str = ""  # where the projection came from, or what the file said when it was unusable
    source: Path | None = None

    @property
    def shape(self) -> tuple[int, int]:
        return self.data.shape


# --------------------------------------------------------------------------------------------- grids
def is_geosoft_grid(path) -> bool:
    """True for a Geosoft binary grid (not, say, a Surfer grid that also ends in .grd)."""
    path = Path(path)
    if path.suffix.lower() != ".grd":
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(20)
    except OSError:
        return False
    if len(head) < 20 or head[:4] in (b"DSBB", b"DSAA", b"DSRB"):  # Surfer binary/ASCII/v7 grids
        return False
    es, sf, ne, nv, kx = struct.unpack("<5i", head)
    return 0 < es < 2048 and es % 1024 in (1, 2, 4, 8) and sf in (0, 1, 2, 3) and kx in (1, -1) and ne > 0 and nv > 0


def is_geosoft(path) -> bool:
    suffix = Path(path).suffix.lower()
    return is_geosoft_grid(path) or suffix in (".gxf",) or suffix in LINE_SUFFIXES


def read_grid(path, crs: str | None = None) -> GeosoftGrid:
    """Read a Geosoft .grd or .gxf grid. ``crs`` overrides (or supplies) the map projection."""
    path = Path(path)
    if path.suffix.lower() == ".gxf":
        return _read_gxf(path, crs)
    if not is_geosoft_grid(path):
        raise ValueError(f"{path.name} is not a Geosoft grid")
    with open(path, "rb") as f:
        buf = f.read()
    (es, sf, ne, nv, kx, de, dv, x0, y0, rot, zbase, zmult, label, _mapno,
     *_rest) = _HEADER.unpack_from(buf, 0)
    compressed, es = es >= 1024, es % 1024
    if sf == 3:
        raise ValueError(f"{path.name} is a colour (image) grid, not a data grid")
    dtype = _DTYPES.get((es, sf))
    if dtype is None:
        raise ValueError(f"{path.name}: unsupported storage ({es}-byte elements, sign flag {sf})")
    if de <= 0 or dv <= 0:
        raise ValueError(f"{path.name}: grid spacing must be positive (got {de}, {dv})")
    n = ne * nv
    raw_bytes = _decompress(buf, path, n * es) if compressed else buf[512:512 + n * es]
    if len(raw_bytes) < n * es:
        raise ValueError(f"{path.name} is shorter than its header says ({len(raw_bytes):,} of {n * es:,} data bytes): "
                         "the file is incomplete or damaged")
    raw = np.frombuffer(raw_bytes, dtype=dtype, count=n)
    dummy = _DUMMIES[dtype]
    nodata = np.abs(raw - dummy) <= 1e26 if dtype in ("<f4", "<f8") else raw == dummy
    values = raw.astype(np.float64) / (zmult or 1.0) + zbase
    values[nodata] = np.nan

    if kx == 1:  # each vector is a row, running east from the south-west point; rows go north
        arr, dx, dy = values.reshape(nv, ne), de, dv
    else:  # each vector is a column, running north; columns go east
        arr, dx, dy = values.reshape(nv, ne).T, dv, de
    arr = np.ascontiguousarray(arr[::-1])  # north row first, as in a GeoTIFF
    rows = arr.shape[0]
    transform = (Affine.translation(x0, y0) @ Affine.rotation(rot)
                 @ Affine.translation(-dx / 2, (rows - 1) * dy + dy / 2) @ Affine.scale(dx, -dy))
    found, note = crs_from_metadata(path)
    return GeosoftGrid(arr, transform, crs or found, (dx, dy), rot, label.split(b"\0")[0].decode("latin-1").strip(),
                       "given" if crs else note, path)


def _decompress(buf: bytes, path: Path, expected: int) -> bytes:
    sig, kind, n_blocks, _vectors_per_block = struct.unpack_from("<4i", buf, 512)
    if sig & 0xFFFFFFFF != _COMPRESSED_SIGNATURE:
        raise ValueError(f"{path.name}: unknown compressed-grid layout")
    if kind != _ZLIB:
        raise ValueError(f"{path.name} uses Geosoft compression type {kind}; only zlib (type 2) can be read. "
                         "Save it uncompressed from Oasis montaj.")
    table = 512 + 16
    offsets = struct.unpack_from(f"<{n_blocks}q", buf, table)
    sizes = struct.unpack_from(f"<{n_blocks}i", buf, table + 8 * n_blocks)
    out = bytearray()
    for offset, size in zip(offsets, sizes):
        block = buf[offset:offset + size]
        if len(block) < size:
            raise ValueError(f"{path.name} is shorter than its block table says: the file is incomplete or damaged")
        try:
            out += zlib.decompress(block[16:])  # each block starts with a 16-byte header
        except zlib.error as e:
            raise ValueError(f"{path.name}: damaged compressed block at byte {offset} ({e})") from None
    return bytes(out[:expected])


def _read_gxf(path: Path, crs: str | None) -> GeosoftGrid:
    import rasterio

    with rasterio.open(path) as src:
        data = src.read(1).astype(np.float64)
        if src.nodata is not None and not np.isnan(src.nodata):
            data[data == src.nodata] = np.nan
        t = src.transform
        found = src.crs.to_string() if src.crs else None
        rot = math.degrees(math.atan2(t.d, t.a))
        cell = (math.hypot(t.a, t.d), math.hypot(t.b, t.e))
    return GeosoftGrid(data, t, crs or found, cell, rot, "", "given" if crs else ("GXF header" if found else ""), path)


def crs_from_metadata(path) -> tuple[str | None, str]:
    """(CRS, note) from the Oasis montaj sidecar ``<grid>.grd.xml``; (None, what it said) when unusable."""
    xml = _sidecar_xml(Path(path))
    if xml is None:
        return None, ""
    try:
        root = ET.parse(xml).getroot()
    except ET.ParseError:
        return None, ""
    said = ""
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1].lower()
        if tag not in ("projection", "coordinatesystem"):
            continue
        a = {k.rsplit("}", 1)[-1].lower(): v.strip() for k, v in el.attrib.items()}
        said = said or a.get("name", "")
        geographic_type = a.get("type", "").upper() in ("GEOGRAPHIC", "LONGLAT", "LATLONG", "")
        candidates = [f"EPSG:{a[k]}" for k in ("wellknown_epsg", "epsg") if a.get(k, "").isdigit()]
        candidates += [v for v in a.values() if v.upper().startswith(("PROJCS[", "GEOGCS[", "PROJCRS[", "GEOGCRS["))]
        if a.get("name"):
            candidates.append(a["name"])
        if a.get("datum") and a.get("projection"):
            candidates.append(f"{a['datum']} / {a['projection']}")
        for c in candidates:
            found = _crs_string(c, geographic_ok=geographic_type)
            if found:
                return found, f"{xml.name}: {a.get('name') or found}"
    return None, said


def _sidecar_xml(path: Path) -> Path | None:
    exact = Path(str(path) + ".xml")
    if exact.exists():
        return exact
    want = (path.name + ".xml").lower()
    return next((p for p in path.parent.glob("*.xml") if p.name.lower() == want), None)


def _crs_string(text: str, geographic_ok: bool = True) -> str | None:
    from pyproj import CRS
    from pyproj.exceptions import CRSError

    try:
        c = CRS.from_user_input(text)
    except CRSError:
        return None
    if c.is_geographic and not geographic_ok:  # a datum name matched, but the grid is projected
        return None
    return c.to_string()


def check_crs(text: str) -> str:
    """Normalise a user-supplied CRS ('EPSG:20935', '20935', a name or WKT); ValueError if unknown."""
    text = text.strip()
    found = _crs_string(f"EPSG:{text}" if text.isdigit() else text)
    if not found:
        raise ValueError(f"unknown map projection '{text}' (try an EPSG code such as EPSG:20935)")
    return found


def north_up(g: GeosoftGrid) -> tuple[np.ndarray, Affine]:
    """The grid as a north-up array: unchanged unless it is rotated, then resampled (bilinear)."""
    if abs(g.rotation) < 1e-9:
        return g.data, g.transform
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, reproject

    rows, cols = g.shape
    corners = [g.transform @ (c, r) for c in (0, cols) for r in (0, rows)]
    xs, ys = zip(*corners)
    res = min(g.cell)
    width, height = math.ceil((max(xs) - min(xs)) / res), math.ceil((max(ys) - min(ys)) / res)
    dst_t = from_origin(min(xs), max(ys), res, res)
    out = np.full((height, width), np.nan)
    crs = g.crs or "EPSG:3857"  # same CRS on both sides: a pure resampling, the CRS itself is not used
    reproject(source=g.data, destination=out, src_transform=g.transform, src_crs=crs, src_nodata=np.nan,
              dst_transform=dst_t, dst_crs=crs, dst_nodata=np.nan, resampling=Resampling.bilinear)
    return out, dst_t


def write_geotiff(g: GeosoftGrid, out, name: str = "value") -> Path:
    import rasterio

    if not g.crs:
        raise CRSNeeded(g.source or out, g.crs_note)
    data, transform = north_up(g)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    profile = {"driver": "GTiff", "width": data.shape[1], "height": data.shape[0], "count": 1, "dtype": "float32",
               "crs": g.crs, "transform": transform, "nodata": np.nan, "compress": "deflate", "tiled": True}
    if data.shape[0] < 16 or data.shape[1] < 16:
        profile["tiled"] = False
    with rasterio.open(out, "w", **profile) as dst:
        dst.write(data.astype("float32"), 1)
        dst.set_band_description(1, name)
    return out


# --------------------------------------------------------------------------------------------- XYZ line data
def read_xyz(path, columns: list[str] | None = None, max_rows: int | None = None) -> pd.DataFrame:
    """Read Geosoft XYZ line data into a table with a ``line`` column ("Line 1010", "Tie 9010"...).

    Channel names come from the last comment line ("/ X Y MAG ...") before the data whose
    number of names matches the number of values; "*" is a missing value. ``max_rows`` stops
    early (enough to see the channels and the coordinates).
    """
    path = Path(path)
    comments: list[list[str]] = []
    data_lines: list[str] = []
    labels: list[str] = []
    current = ""
    n_values = None
    with open(path, encoding="latin-1") as f:
        for number, raw in enumerate(f, start=1):
            s = raw.strip()
            if not s:
                continue
            if s.startswith("/"):
                if n_values is None:
                    comments.append(s.lstrip("/").split())
                continue
            tokens = s.split()
            if tokens[0].lower() in _LINE_KEYWORDS:
                current = " ".join([tokens[0].capitalize()] + tokens[1:2])
                continue
            if n_values is None:
                n_values = len(tokens)
            elif len(tokens) != n_values:
                raise ValueError(f"{path.name}, line {number}: {len(tokens)} values where earlier rows have {n_values}")
            data_lines.append(s)
            labels.append(current)
            if max_rows and len(data_lines) >= max_rows:
                break
    if not data_lines:
        raise ValueError(f"{path.name}: no data rows found (is it a Geosoft XYZ file?)")
    names = columns or _channel_names(comments, n_values)
    if len(names) != n_values:
        raise ValueError(f"{path.name}: {len(names)} channel names for {n_values} values per row")
    df = pd.read_csv(io.StringIO("\n".join(data_lines)), sep=r"\s+", header=None, names=names,
                     na_values=["*"], engine="c")
    df.insert(0, "line", labels)
    return df


def _channel_names(comments: list[list[str]], n: int) -> list[str]:
    def is_number(t: str) -> bool:
        try:
            float(t)
            return True
        except ValueError:
            return False

    for tokens in reversed(comments):
        if len(tokens) == n and not any(is_number(t) for t in tokens) and not all(set(t) <= set("=-_*") for t in tokens):
            return _unique(tokens)
    return ["X", "Y"] + [f"CH{i}" for i in range(3, n + 1)] if n >= 2 else ["CH1"]


def _unique(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for name in names:
        seen[name] = seen.get(name, 0) + 1
        out.append(name if seen[name] == 1 else f"{name}_{seen[name]}")
    return out


def guess_xy(columns) -> tuple[str | None, str | None]:
    """Likely coordinate columns: X/Y, Easting/Northing, or longitude/latitude."""
    lower = {c.lower(): c for c in columns}
    for x, y in (("x", "y"), ("easting", "northing"), ("east", "north"), ("e", "n"), ("x_utm", "y_utm"),
                 ("utm_x", "utm_y"), ("long", "lat"), ("lon", "lat"), ("longitude", "latitude")):
        if x in lower and y in lower:
            return lower[x], lower[y]
    return None, None


def looks_geographic(x: np.ndarray, y: np.ndarray) -> bool:
    x, y = x[np.isfinite(x)], y[np.isfinite(y)]
    return bool(len(x)) and np.abs(x).max() <= 180 and np.abs(y).max() <= 90


def line_spacing(df: pd.DataFrame, x_col: str, y_col: str) -> float | None:
    """Median distance between neighbouring survey lines (tie lines, across the main direction, are ignored)."""
    angles, weights, centres = [], [], []
    for _, g in df.groupby("line", sort=False):
        g = g[[x_col, y_col]].dropna()
        if len(g) < 5:
            continue
        dx, dy = g[x_col].iloc[-1] - g[x_col].iloc[0], g[y_col].iloc[-1] - g[y_col].iloc[0]
        length = math.hypot(dx, dy)
        if length == 0:
            continue
        angles.append(math.atan2(dy, dx))
        weights.append(length)
        centres.append((g[x_col].median(), g[y_col].median()))
    if len(angles) < 2:
        return None
    a, w = np.array(angles), np.array(weights)
    main = 0.5 * math.atan2((w * np.sin(2 * a)).sum(), (w * np.cos(2 * a)).sum())  # lines have no direction
    off = np.abs(((a - main) + math.pi / 2) % math.pi - math.pi / 2)
    keep = off < math.radians(20)
    if keep.sum() < 2:
        return None
    normal = np.array([-math.sin(main), math.cos(main)])
    positions = np.sort(np.array(centres)[keep] @ normal)
    gaps = np.diff(positions)
    gaps = gaps[gaps > 1e-6 * max(1.0, float(np.abs(positions).max()))]
    return float(np.median(gaps)) if len(gaps) else None


def nice(value: float) -> float:
    """Round down to 1, 2, 2.5 or 5 x 10^k (cell sizes people expect), allowing 5% slack so that a
    measured 199.6 m line spacing still gives 50 m cells."""
    if value <= 0:
        return value
    k = math.floor(math.log10(value * 1.05))
    for m in (5, 2.5, 2, 1):
        if m * 10 ** k <= value * 1.05:
            return m * 10 ** k
    return 10 ** k


def grid_lines(df: pd.DataFrame, x_col: str, y_col: str, channel: str, crs: str, cell: float | None = None,
               radius: float | None = None, target_crs: str | None = None):
    """Grid one channel of line data with inverse-distance weighting (Rust kernel).

    Coordinates in longitude/latitude are first projected to ``target_crs`` (a metric CRS).
    Defaults follow common practice for line data: cell = a quarter of the line spacing,
    search radius = 0.75 x the line spacing (so the gap between lines is filled).
    Returns (Grid, array, info).
    """
    from pyproj import CRS, Transformer

    from zamex import kernels
    from zamex.drone import survey_grid

    for c in (x_col, y_col, channel):
        if c not in df.columns:
            raise ValueError(f"column '{c}' not found; channels are {[c for c in df.columns if c != 'line']}")
    d = df[["line", x_col, y_col, channel]].copy()
    for c in (x_col, y_col, channel):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna()
    if len(d) < 3:
        raise ValueError(f"fewer than 3 readings with {x_col}, {y_col} and {channel}")
    x, y = d[x_col].to_numpy(float), d[y_col].to_numpy(float)
    out_crs = crs
    if CRS.from_user_input(crs).is_geographic:
        if not target_crs or CRS.from_user_input(target_crs).is_geographic:
            raise ValueError("longitude/latitude data needs a projected (metric) CRS to grid in")
        x, y = Transformer.from_crs(crs, target_crs, always_xy=True).transform(x, y)
        x, y, out_crs = np.asarray(x), np.asarray(y), target_crs
        d[x_col], d[y_col] = x, y
    spacing = line_spacing(d, x_col, y_col)
    if (cell is None or radius is None) and spacing is None:
        raise ValueError("can't tell the line spacing (no 'Line' markers or too few lines); give the cell size "
                         "and search radius")
    cell = cell or nice(spacing / 4)
    radius = radius or max(0.75 * spacing, 3 * cell)
    grid = survey_grid(x, y, out_crs, cell, pad_m=radius / 2)
    arr = kernels.grid_idw(x, y, d[channel].to_numpy(float), grid, radius)
    info = {"readings": len(d), "lines": int(d["line"].nunique()), "line_spacing_m": spacing,
            "cell_m": cell, "radius_m": radius, "crs": out_crs, "x": x, "y": y}
    return grid, arr, info


# --------------------------------------------------------------------------------------------- one call
def import_geosoft(cfg, path, crs: str | None = None, channel: str | None = None, x_col: str | None = None,
                   y_col: str | None = None, cell: float | None = None, radius: float | None = None,
                   name: str | None = None, out_dir: str = "data/raw/geophysics") -> dict:
    """Convert a Geosoft grid, or grid one channel of XYZ line data, to a GeoTIFF in the project,
    with a quick-look PNG, and record it in the data hub."""
    from zamex.drone import quicklook
    from zamex.grid import Grid
    from zamex.hub import Hub
    from zamex.hub.store import sha256_of
    from zamex.rasters import write_raster

    path = Path(path)
    crs = check_crs(crs) if crs else None
    suffix = path.suffix.lower()
    if suffix == ".gdb":
        raise ValueError(f"{path.name} is a Geosoft database, a closed format. Use the XYZ export of the same data "
                         "(contractors usually deliver it too, or export it in Oasis montaj: Database → Export → XYZ).")
    slug = lambda s: re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")  # noqa: E731
    if suffix in LINE_SUFFIXES:
        df = read_xyz(path)
        channels = [c for c in df.columns if c != "line"]
        gx, gy = guess_xy(channels)
        x_col, y_col = x_col or gx, y_col or gy
        if not (x_col and y_col):
            raise ValueError(f"which columns are the coordinates? Channels: {channels}")
        if not channel:
            raise ValueError(f"choose the channel to grid; channels: {[c for c in channels if c not in (x_col, y_col)]}")
        if crs is None:
            if not looks_geographic(pd.to_numeric(df[x_col], errors="coerce").to_numpy(float),
                                    pd.to_numeric(df[y_col], errors="coerce").to_numpy(float)):
                raise CRSNeeded(path)
            crs = "EPSG:4326"
        grid, arr, info = grid_lines(df, x_col, y_col, channel, crs, cell, radius, target_crs=cfg.crs)
        name = slug(name or f"{channel}_{path.stem}")
        out = write_raster(cfg.resolve(out_dir) / f"{name}.tif", grid, arr, [channel])
        png = out.with_suffix(".png")
        quicklook(png, grid, arr, info["x"], info["y"], f"{name} ({channel})")
        coverage = float(np.isfinite(arr).mean())
        spacing = f"{info['line_spacing_m']:.0f} m line spacing, " if info["line_spacing_m"] else ""
        summary = (f"{info['readings']:,} readings on {info['lines']} lines ({spacing}{info['cell_m']:g} m cells, "
                   f"radius {info['radius_m']:g} m), {coverage:.0%} of extent filled")
        result = {"raster": out, "map": png, "kind": "lines", "channel": channel, "crs": info["crs"],
                  "rows": grid.height, "cols": grid.width, "coverage": coverage,
                  **{k: info[k] for k in ("readings", "lines", "line_spacing_m", "cell_m", "radius_m")}}
        source, out_crs = "Geosoft XYZ line data", info["crs"]
    else:
        g = read_grid(path, crs)
        if not g.crs:
            raise CRSNeeded(path, g.crs_note)
        name = slug(name or g.label or path.stem)
        out = write_geotiff(g, cfg.resolve(out_dir) / f"{name}.tif", name)
        data, transform = north_up(g)
        png = out.with_suffix(".png")
        quicklook(png, Grid(g.crs, transform, data.shape[1], data.shape[0]), data, np.array([]), np.array([]), name)
        coverage = float(np.isfinite(data).mean())
        summary = (f"{g.shape[0]} x {g.shape[1]} grid, {g.cell[0]:g} m cells"
                   + (f", rotated {g.rotation:g}° (resampled north-up)" if g.rotation else "")
                   + f", {coverage:.0%} with data; projection from {g.crs_note or 'the file'}")
        result = {"raster": out, "map": png, "kind": "grid", "crs": g.crs, "crs_from": g.crs_note,
                  "rows": data.shape[0], "cols": data.shape[1], "cell_m": g.cell[0], "rotation": g.rotation,
                  "coverage": coverage}
        source, out_crs = "Geosoft grid", g.crs
    finite = np.isfinite(arr if result["kind"] == "lines" else data)
    values = (arr if result["kind"] == "lines" else data)[finite]
    result.update({"min": float(values.min()) if values.size else None,
                   "max": float(values.max()) if values.size else None, "name": name, "summary": summary})
    Hub(cfg).register(name=name, kind="raster", source_path=str(path), stored_as=str(out), crs=out_crs,
                      summary=summary, source=source, sha256=sha256_of(path))
    return result


def describe(path) -> str:
    """A short, human-readable description: size, spacing, projection, value range or channels."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".gdb":
        return (f"{path.name}: Geosoft database (closed format, can't be read). Use the XYZ export of the same "
                "line data (Oasis montaj: Database → Export → XYZ).")
    if suffix in LINE_SUFFIXES:
        df = read_xyz(path)
        channels = [c for c in df.columns if c != "line"]
        x, y = guess_xy(channels)
        lines = [f"{path.name}: XYZ line data, {len(df):,} readings on {df['line'].nunique()} lines",
                 f"  channels: {', '.join(channels)}"]
        if x and y:
            xs = pd.to_numeric(df[x], errors="coerce").to_numpy(float)
            ys = pd.to_numeric(df[y], errors="coerce").to_numpy(float)
            geo = looks_geographic(xs, ys)
            lines.append(f"  coordinates: {x}, {y}" + (" (longitude/latitude)" if geo else " (projected: give --crs)"))
            spacing = None if geo else line_spacing(df, x, y)
            if spacing:
                lines.append(f"  line spacing ≈ {spacing:.0f} → default cell {nice(spacing / 4):g}, "
                             f"radius {0.75 * spacing:.0f} (map units)")
        return "\n".join(lines)
    g = read_grid(path)
    finite = g.data[np.isfinite(g.data)]
    lines = [f"{path.name}: Geosoft grid {g.shape[0]} rows x {g.shape[1]} columns, cells {g.cell[0]:g} x {g.cell[1]:g}"
             + (f", rotated {g.rotation:g}°" if g.rotation else "") + (f", label '{g.label}'" if g.label else ""),
             f"  projection: {g.crs} ({g.crs_note})" if g.crs else
             f"  projection: unknown{f' (file says {g.crs_note!r})' if g.crs_note else ''}: give --crs",
             f"  values: {finite.min():.6g} to {finite.max():.6g}, {1 - finite.size / g.data.size:.0%} without data"
             if finite.size else "  values: none (all cells empty)"]
    return "\n".join(lines)
