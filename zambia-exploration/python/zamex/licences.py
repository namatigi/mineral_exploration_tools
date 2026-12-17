"""Mining licences: where the project may work.

A Zambian licence boundary is set by its cadastral coordinates: latitude and longitude in degrees, minutes and
seconds on the Arc 1950 datum, every corner on the 6-second cadastre grid (General Regulations 2016; the
Minerals Regulation Commission Act 2024 keeps the 6-second cadastre unit, about 3.3 ha). They are listed on the
licence and in the Mining Cadastre. This module reads them, or a boundary file, into the project's licence
layer (``data/raw/licences/licences.gpkg``, ``licences:`` in the config), and answers three questions:

* which licence each target lies in, and how much of it (``target_cover``);
* where soil may be sampled and what the drone may survey (``inside``, ``union``);
* which licences are expired or about to expire (``expiry_notes``).

The licence layer limits plans; it never changes the model, which learns from the whole study area.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
import yaml
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

ARC_1950 = "EPSG:4209"  # the cadastre's datum
WGS_84 = "EPSG:4326"
CADASTRE_STEP_S = 6.0  # cadastral coordinates are exact multiples of 6 seconds
PROJECT_FILE = "data/raw/licences/licences.gpkg"
LAYER = "licences"
COLUMNS = ["licence", "holder", "type", "expires", "geometry"]
TYPES = ["Large-scale exploration licence", "Small-scale exploration licence", "Large-scale mining licence",
         "Small-scale mining licence", "Artisanal mining right", "Other"]
WARN_DAYS = 90  # licences expiring this soon are flagged
#: column names other files use for the same facts (case ignored)
ALIASES = {
    "licence": ["licence", "license", "licence_no", "license_no", "licence_number", "license_number", "lic_no",
                "licence_nu", "license_nu", "code", "number", "title", "name"],
    "holder": ["holder", "owner", "company", "applicant", "parties", "licensee"],
    "type": ["type", "licence_type", "license_type", "licence_ty", "license_ty", "lic_type", "category"],
    "expires": ["expires", "expiry", "expiry_date", "expiry_dat", "expiration", "expiration_date", "expiratio",
                "valid_to", "end_date", "date_expiry", "date_expir"],
}  # shapefiles cut names to 10 characters: licence_nu(mber), expiry_dat(e)
# Rough Zambian ranges in degrees (with a margin): they tell latitude from longitude whatever the order.
_LAT = (7.5, 19.0)
_LON = (21.0, 34.5)


class LicenceError(ValueError):
    """The licence input can't be used; the message says why in plain words."""


# ---- corner coordinates ---------------------------------------------------------------------------------
_NUMBER = re.compile(r"[-−]?\d+(?:\.\d+)?")
_HEMI = re.compile(r"(?<![A-Za-z])[NSEW](?![A-Za-z])", re.IGNORECASE)


def _tokens(line: str) -> list[tuple[str, str]]:
    """Numbers and hemisphere letters in order: [("n", "12"), ("h", "S"), ...]."""
    if "." not in line:
        line = re.sub(r"(?<=\d),(?=\d)", ".", line)  # 12,41 is a decimal comma when nothing else uses a point
    line = re.sub(r"\b(?:lat(?:itude)?|lon(?:g(?:itude)?)?|east(?:ing)?|north(?:ing)?|south|west)\b", " ", line,
                  flags=re.IGNORECASE)
    out = []
    for m in re.finditer(rf"{_NUMBER.pattern}|{_HEMI.pattern}", line, re.IGNORECASE):
        t = m.group(0).replace("−", "-")
        out.append(("h", t.upper()) if t.isalpha() else ("n", t))
    return out


def _angle(parts: list[str]) -> float:
    """Degrees from [deg], [deg, min] or [deg, min, sec]; the sign of the degrees applies to the whole."""
    vals = [abs(float(p)) for p in parts]
    if len(vals) > 1 and not (vals[1] < 60 and (len(vals) < 3 or vals[2] < 60)):
        raise LicenceError(f"minutes and seconds must be below 60: {' '.join(parts)}")
    deg = vals[0] + (vals[1] / 60 if len(vals) > 1 else 0) + (vals[2] / 3600 if len(vals) > 2 else 0)
    return -deg if parts[0].startswith("-") else deg


def _readings(tokens: list[tuple[str, str]]) -> list[list[tuple[list[str], str]]]:
    """The ways a corner line can be read, most likely first: each is two coordinates, as (numbers,
    hemisphere letter or "")."""
    nums = [t for k, t in tokens if k == "n"]
    hemis = [i for i, (k, _) in enumerate(tokens) if k == "h"]
    if len(hemis) == 2:
        h1, h2 = hemis
        part = lambda a, b: [t for k, t in tokens[a:b] if k == "n"]  # noqa: E731
        before, between, after = part(0, h1), part(h1 + 1, h2), part(h2 + 1, len(tokens))
        l1, l2 = tokens[h1][1], tokens[h2][1]
        # letters after the numbers (12 24 36 S 27 51 00 E): a corner number may come first, notes after
        behind = [(before[1:] if len(before) == len(between) + 1 else before, l1), (between, l2)]
        # letters in front (S 12 24 36 E 27 51 00): a corner number may come first, an elevation after
        front = [(between, l1), (after[:len(between)] if len(after) > len(between) else after, l2)]
        return [behind, front] if tokens[-1][0] == "h" else [front, behind]
    if hemis:
        raise LicenceError("give a hemisphere letter for both coordinates (e.g. 12°24'36\"S 27°51'00\"E), or none")
    if len(nums) % 2:  # a corner number in front: 1  -12.41 27.85
        nums = nums[1:]
    if len(nums) not in (2, 4, 6):
        raise LicenceError("expected two coordinates: decimal degrees, degrees and minutes, or degrees, minutes "
                           "and seconds")
    half = len(nums) // 2
    return [[(nums[:half], ""), (nums[half:], "")]]


def _read(coords: list[tuple[list[str], str]]) -> tuple[str, tuple[float, float]]:
    """("map", (easting, northing)) or ("degrees", (lon, lat)) from one reading of a corner line."""
    if any(not 1 <= len(parts) <= 3 for parts, _ in coords):
        raise LicenceError("each coordinate needs degrees, degrees and minutes, or degrees, minutes and seconds")
    if all(len(c) == 1 and abs(float(c[0])) > 1000 for c, _ in coords):
        x, y = (abs(float(c[0])) for c, _ in coords)
        return "map", (min(x, y), max(x, y))  # in Zambia the northing (~8 000 000) is the larger
    lat = lon = None
    for parts, hemi in coords:
        value = abs(_angle(parts))
        if hemi in ("N", "S") or (not hemi and _LAT[0] <= value <= _LAT[1]):
            if not _LAT[0] <= value <= _LAT[1] or hemi == "N":
                raise LicenceError(f"latitude {value:.4f}° {hemi} is not in Zambia (about 8–18° S)")
            lat = -value  # Zambia is south of the equator
        elif hemi in ("E", "W") or (not hemi and _LON[0] <= value <= _LON[1]):
            if not _LON[0] <= value <= _LON[1] or hemi == "W":
                raise LicenceError(f"longitude {value:.4f}° {hemi} is not in Zambia (about 22–34° E)")
            lon = value
    if lat is None or lon is None:
        raise LicenceError("one latitude (about 8–18° S) and one longitude (about 22–34° E) are needed")
    return "degrees", (lon, lat)


def parse_corners(text: str) -> tuple[list[tuple[float, float]], str]:
    """Corner coordinates, one corner per line, in any order of latitude and longitude.

    Returns ``(points, kind)``: (lon, lat) pairs in degrees with south negative when ``kind`` is "degrees", or
    (easting, northing) pairs when ``kind`` is "map" (large numbers, e.g. Arc 1950 / UTM 35S). Lines without
    numbers (headings) and lines starting with # are skipped. Accepted, for example::

        1  12°24'36"S  27°51'00"E
        12 24 36 S, 27 51 00 E
        S 12 24 36   E 27 51 00
        -12.41, 27.85
        27.85 -12.41
        12 24.6 S 27 51.0 E
        425000 8627000
    """
    points: list[tuple[float, float]] = []
    kinds = set()
    for n, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        tokens = _tokens(line)
        if not any(k == "n" for k, _ in tokens):
            continue  # a heading such as "Latitude  Longitude"
        try:
            found, errors = [], []
            for reading in _readings(tokens):
                try:
                    found.append(_read(reading))
                except LicenceError as e:
                    errors.append(e)
            if not found:
                raise errors[0]
            if any(f != found[0] for f in found[1:]):
                raise LicenceError("this line can be read more than one way; write it as 12°24'36\"S 27°51'00\"E")
            kind, point = found[0]
            kinds.add(kind)
            points.append(point)
        except LicenceError as e:
            raise LicenceError(f"line {n} ({line!r}): {e}") from None
    if len(kinds) > 1:
        raise LicenceError("mix of degrees and map coordinates (eastings/northings); use one kind for all corners")
    if len(points) and points[0] == points[-1]:
        points = points[:-1]  # the list may close the ring itself
    if len(points) < 3:
        raise LicenceError(f"a licence needs at least 3 corners; found {len(points)}")
    return points, kinds.pop()


def off_grid(points_deg: list[tuple[float, float]], tol_s: float = 0.05) -> list[int]:
    """1-based numbers of the corners that are not on the 6-second cadastre grid."""
    bad = []
    for i, (lon, lat) in enumerate(points_deg, start=1):
        for v in (lon, lat):
            s = abs(v) * 3600 / CADASTRE_STEP_S
            if abs(s - round(s)) * CADASTRE_STEP_S > tol_s:
                bad.append(i)
                break
    return bad


def from_corners(text: str, crs: str | None = None, licence: str = "", holder: str = "", type: str = "",
                 expires: str = "") -> tuple[gpd.GeoDataFrame, list[str]]:
    """One licence from its corner coordinates (see ``parse_corners``), and notes on what was assumed.

    Degrees are read on the Arc 1950 datum, as the cadastre gives them, unless ``crs`` says otherwise (e.g.
    EPSG:4326 for WGS 84). Map coordinates need ``crs`` (e.g. EPSG:20935, Arc 1950 / UTM zone 35S)."""
    from pyproj import CRS

    points, kind = parse_corners(text)
    notes = []
    if kind == "map":
        if not crs or CRS.from_user_input(crs).is_geographic:
            raise LicenceError("these corners are map coordinates (eastings and northings): say which projection "
                               "they are in, e.g. EPSG:20935 (Arc 1950 / UTM zone 35S) or EPSG:32735 (WGS 84 / "
                               "UTM zone 35S)")
    else:
        crs = crs or ARC_1950
        if not CRS.from_user_input(crs).is_geographic:
            raise LicenceError(f"these corners are in degrees, but {crs} is a map projection: choose Arc 1950 "
                               "(EPSG:4209, as the cadastre gives them) or WGS 84 (EPSG:4326)")
        bad = off_grid(points)
        if bad:
            notes.append(f"corner{'s' if len(bad) > 1 else ''} {', '.join(map(str, bad))} not on the 6-second "
                         "cadastre grid: check they were copied correctly")
        else:
            notes.append("all corners on the 6-second cadastre grid")
        if crs == ARC_1950:
            notes.append("read as Arc 1950, the cadastre's datum (about 150 m from the same numbers in WGS 84)")
    poly = Polygon(points)
    if not poly.is_valid:
        fixed = shapely.make_valid(poly)
        raise LicenceError("the boundary crosses itself: check the corners are listed in order around the licence"
                           if fixed.area > 0 else "the corners don't enclose an area")
    gdf = gpd.GeoDataFrame([{"licence": licence.strip(), "holder": holder.strip(), "type": type.strip(),
                             "expires": _date_text(expires)}], geometry=[orient(poly)], crs=crs)
    return gdf, notes


# ---- boundary files -------------------------------------------------------------------------------------
def _date_text(value) -> str:
    """An ISO date (YYYY-MM-DD), or "" for none."""
    if value is None or (isinstance(value, float) and math.isnan(value)) or str(value).strip() in ("", "NaT", "None"):
        return ""
    if isinstance(value, (dt.date, pd.Timestamp)):  # a date column in the file
        return pd.Timestamp(value).date().isoformat()
    text = str(value).strip()
    try:
        return dt.date.fromisoformat(text[:10]).isoformat()  # 2028-03-31
    except ValueError:
        pass
    try:  # otherwise day first, as dates are written in Zambia: 05/06/2027 is 5 June
        return pd.to_datetime(text, dayfirst=True).date().isoformat()
    except (ValueError, TypeError):
        raise LicenceError(f"expiry date {value!r} is not a date (use YYYY-MM-DD)") from None


def _column(gdf: pd.DataFrame, what: str, given: str | None = None) -> str | None:
    if given:
        if given not in gdf.columns:
            raise LicenceError(f"no column '{given}'; the file has {[c for c in gdf.columns if c != 'geometry']}")
        return given
    lower = {str(c).lower(): c for c in gdf.columns}
    return next((lower[a] for a in ALIASES[what] if a in lower), None)


def standardise(gdf: gpd.GeoDataFrame, field: str | None = None, unnamed: str = "licence") -> gpd.GeoDataFrame:
    """Licence polygons with the standard columns (licence, holder, type, expires), whatever the file called
    them; ``field`` names the licence-number column when it isn't one of the usual names. Licences without a
    number are called "<unnamed> 1", "<unnamed> 2"…"""
    if gdf.empty:
        return empty(gdf.crs)
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()
    gdf["geometry"] = shapely.force_2d(gdf.geometry.make_valid().values)  # KML from Google Earth has heights
    gdf = gdf[gdf.geom_type.isin(["Polygon", "MultiPolygon", "GeometryCollection"])]
    gdf["geometry"] = [g if g.geom_type != "GeometryCollection" else
                       shapely.union_all([p for p in g.geoms if p.geom_type in ("Polygon", "MultiPolygon")])
                       for g in gdf.geometry]
    gdf = gdf[~gdf.geometry.is_empty]
    if gdf.empty:
        raise LicenceError("no licence polygons in the file (licences are areas, not points or lines)")
    out = pd.DataFrame(index=gdf.index)
    for what in ("licence", "holder", "type", "expires"):
        col = _column(gdf, what, field if what == "licence" else None)
        out[what] = gdf[col].astype(object) if col else ""
    out["licence"] = [str(v).strip() if v is not None and str(v) != "nan" else "" for v in out["licence"]]
    out["holder"] = [str(v).strip() if v is not None and str(v) != "nan" else "" for v in out["holder"]]
    out["type"] = [str(v).strip() if v is not None and str(v) != "nan" else "" for v in out["type"]]
    out["expires"] = [_date_text(v) for v in out["expires"]]
    blank = out["licence"] == ""
    out.loc[blank, "licence"] = [f"{unnamed} {i}" for i in range(1, int(blank.sum()) + 1)]
    return gpd.GeoDataFrame(out, geometry=gdf.geometry.values, crs=gdf.crs).reset_index(drop=True)


def empty(crs=WGS_84) -> gpd.GeoDataFrame:
    """A licence layer with no licences (what is left after the last one is removed)."""
    return gpd.GeoDataFrame({c: pd.Series(dtype=str) for c in COLUMNS[:-1]}, geometry=gpd.GeoSeries([], crs=crs))


def read_file(path: str | Path, layer: str | None = None, field: str | None = None,
              crs: str | None = None) -> gpd.GeoDataFrame:
    """Licence polygons from a GeoPackage, shapefile, KML or GeoJSON, with the standard columns."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"licences: {path} not found (it is named under licences: in the config; restore "
                                "it, or remove licences: to plan without licence limits)")
    gdf = gpd.read_file(path, layer=layer)
    if gdf.crs is None:
        if not crs:
            raise LicenceError(f"{path.name} has no coordinate system: say which one it is (e.g. EPSG:4209 for "
                               "Arc 1950 latitude/longitude, or EPSG:20935 for Arc 1950 / UTM zone 35S)")
        gdf = gdf.set_crs(crs)
    return standardise(gdf, field, unnamed=path.stem)


# ---- the project's licence layer ------------------------------------------------------------------------
def load(cfg) -> gpd.GeoDataFrame | None:
    """The project's licences in its map projection, or None when the config names none (or the file has none).

    Always read from the file under ``licences:``, so edits to it count at once; the data hub keeps a copy for
    the catalogue and other tools. A file the config names but that is missing is an error, not "no licences":
    plans would otherwise go ahead without the licence limits."""
    s = cfg.licences
    if s is None:
        return None
    gdf = read_file(cfg.resolve(s.path), s.layer, s.field, s.crs)
    if gdf.empty:
        return None
    gdf = gdf.to_crs(cfg.crs)
    for c in ("licence", "holder", "type", "expires"):
        if c not in gdf.columns:
            gdf[c] = ""
        gdf[c] = gdf[c].fillna("").astype(str)
    return gdf


def union(lic: gpd.GeoDataFrame | None):
    """All licences as one area, or None."""
    if lic is None or lic.empty:
        return None
    return shapely.union_all(lic.geometry.values)


def ingest(cfg, hub=None) -> int:
    """Copy the licences named in the config into the data hub (whole licences, in the project's projection)."""
    from zamex.hub import Hub
    from zamex.hub.store import sha256_of

    s = cfg.licences
    if s is None:
        return 0
    hub = hub or Hub(cfg)
    src = cfg.resolve(s.path)
    gdf = read_file(src, s.layer, s.field, s.crs).to_crs(cfg.crs)
    stored = hub.write_vector(gdf, LAYER)
    names = ", ".join(gdf["licence"])
    hub.register(name=LAYER, kind="vector", source_path=str(src), stored_as=stored, crs=str(gdf.crs),
                 summary=f"{len(gdf)} licence{'s' if len(gdf) != 1 else ''}" + (f": {names}" if names else ""),
                 source=s.source or "Zambia Mining Cadastre", licence=s.licence, sha256=sha256_of(src))
    return len(gdf)


def _managed_file(cfg) -> tuple[Path, str]:
    """The GeoPackage zamex keeps the project's licences in, and its layer.

    With no ``licences:`` in the config, ``licences:`` pointing at ``data/raw/licences/licences.gpkg`` is
    appended to the config file as text (so its comments are kept). A ``licences:`` entry is used as it is when
    it names a GeoPackage zamex wrote (the standard columns only); any other file is the user's own, and zamex
    won't rewrite it."""
    from zamex.config import LayerSpec

    if cfg.source is None:
        raise LicenceError("the configuration has no file to record the licences in")
    s = cfg.licences
    if s is None:
        text = Path(cfg.source).read_text()
        if "licences" in (yaml.safe_load(text) or {}):
            raise LicenceError(f"licences: in {Path(cfg.source).name} is empty; give it a path, or delete the line")
        block = (("\n" if text and not text.endswith("\n") else "")
                 + "\n# Mining licences (zamex licence-add): plans stay inside them. See README, 'Mining "
                 + f"licences'.\nlicences:\n  path: {PROJECT_FILE}\n  layer: {LAYER}\n"
                 + "  source: Zambia Mining Cadastre\n")
        Path(cfg.source).write_text(text + block)
        cfg.licences = s = LayerSpec(name=LAYER, path=PROJECT_FILE, layer=LAYER, source="Zambia Mining Cadastre")
    path, layer = cfg.resolve(s.path), s.layer or LAYER
    own = path.suffix.lower() != ".gpkg" or (s.field not in (None, "licence"))
    if not own and path.exists():
        import pyogrio

        try:
            own = set(pyogrio.read_info(path, layer=layer)["fields"]) != set(COLUMNS[:-1])
        except Exception:  # noqa: BLE001 - no such layer, or not readable: not one zamex wrote
            own = True
    if own:
        raise LicenceError(f"this project's licences come from {s.path} (licences: in {Path(cfg.source).name}), "
                           "a file zamex didn't make: add the licence to that file (e.g. in QGIS), or remove "
                           "licences: from the configuration to let zamex keep its own list")
    return path, layer


def save(cfg, new: gpd.GeoDataFrame, replace: bool = False) -> gpd.GeoDataFrame:
    """Add licences to the project (same number = replaced), record them in the config and update the hub.

    ``replace`` drops the licences already there first. Returns all of the project's licences."""
    path, layer = _managed_file(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = standardise(new).to_crs(WGS_84)
    if path.exists() and not replace:
        old = read_file(path, layer).to_crs(WGS_84)
        old = old[~old["licence"].isin(new["licence"])]
        new = pd.concat([old, new], ignore_index=True) if len(old) else new
    new = gpd.GeoDataFrame(new[COLUMNS], geometry="geometry", crs=WGS_84) if len(new) else empty()
    path.unlink(missing_ok=True)
    new.to_file(path, layer=layer, driver="GPKG")
    ingest(cfg)
    return new


def remove(cfg, numbers: list[str]) -> gpd.GeoDataFrame:
    """Take licences out of the project by number; returns the ones left."""
    path, layer = _managed_file(cfg)
    have = read_file(path, layer) if path.exists() else empty()
    missing = sorted(set(numbers) - set(have["licence"]))
    if missing:
        raise LicenceError(f"no licence {', '.join(missing)} in the project"
                           + (f"; it has {', '.join(have['licence'])}" if len(have) else ""))
    return save(cfg, have[~have["licence"].isin(numbers)], replace=True)


# ---- what the licences mean for the work --------------------------------------------------------------
def _middle_lonlat(gdf: gpd.GeoDataFrame) -> tuple[np.ndarray, np.ndarray]:
    b = gdf.to_crs(WGS_84).geometry.bounds
    return ((b["minx"] + b["maxx"]) / 2).to_numpy(), ((b["miny"] + b["maxy"]) / 2).to_numpy()


def _equal_area(gdf: gpd.GeoDataFrame) -> gpd.GeoSeries:
    lon, lat = (float(np.mean(v)) for v in _middle_lonlat(gdf)) if len(gdf) else (28.0, -13.0)
    return gdf.to_crs(f"+proj=laea +lat_0={lat:.4f} +lon_0={lon:.4f} +datum=WGS84 +units=m").geometry


def cadastre_unit_ha(lat: float) -> float:
    """Area of one 6 x 6 second cadastre unit at this latitude, in hectares (on the WGS 84 ellipsoid; about
    3.3 ha in Zambia)."""
    a, e2 = 6_378_137.0, 0.00669437999014
    s2 = math.sin(math.radians(lat)) ** 2
    m = a * (1 - e2) / (1 - e2 * s2) ** 1.5  # north-south radius of curvature
    n = a / math.sqrt(1 - e2 * s2)  # east-west
    step = math.radians(CADASTRE_STEP_S / 3600)
    return (m * step) * (n * step * math.cos(math.radians(lat))) / 1e4


def describe(lic: gpd.GeoDataFrame, today: dt.date | None = None) -> pd.DataFrame:
    """One row per licence: number, holder, type, area, cadastre units, expiry and days left."""
    today = today or dt.date.today()
    area = _equal_area(lic).area.to_numpy() / 1e4
    lat = _middle_lonlat(lic)[1] if len(lic) else []
    rows = []
    for (_, r), ha, y in zip(lic.iterrows(), area, lat):
        left = (dt.date.fromisoformat(r["expires"]) - today).days if r.get("expires") else None
        rows.append({"licence": r["licence"], "holder": r.get("holder", ""), "type": r.get("type", ""),
                     "area_ha": round(float(ha), 1), "cadastre_units": round(ha / cadastre_unit_ha(y)),
                     "expires": r.get("expires", ""), "days_left": left})
    return pd.DataFrame(rows, columns=["licence", "holder", "type", "area_ha", "cadastre_units", "expires",
                                       "days_left"])


def expiry_notes(lic: gpd.GeoDataFrame | None, today: dt.date | None = None,
                 warn_days: int = WARN_DAYS) -> list[str]:
    """Warnings for licences that have expired or expire within ``warn_days``."""
    if lic is None or lic.empty:
        return []
    notes = []
    for r in describe(lic, today).itertuples():
        if r.days_left is None or pd.isna(r.days_left):
            continue
        left = int(r.days_left)
        if left < 0:
            notes.append(f"Licence {r.licence} expired on {r.expires}: renew it before any work on its ground.")
        elif left <= warn_days:
            notes.append(f"Licence {r.licence} expires on {r.expires} ({left} day{'s' if left != 1 else ''}): "
                         "apply for renewal in good time.")
    return notes


def target_cover(targets: gpd.GeoDataFrame, lic: gpd.GeoDataFrame | None) -> pd.DataFrame:
    """For each target: the licences it overlaps (most first) and the share of its area inside any licence."""
    cols = ["target_id", "licence", "in_licence_pct"]
    if lic is None or lic.empty or targets is None or targets.empty:
        return pd.DataFrame(columns=cols)
    lic = lic.to_crs(targets.crs)
    whole = union(lic)
    rows = []
    for t in targets.itertuples():
        g = t.geometry
        share = g.intersection(whole).area / g.area if g.area > 0 else 0.0
        over = [(g.intersection(lg).area, n) for n, lg in zip(lic["licence"], lic.geometry) if g.intersects(lg)]
        names = [n for a, n in sorted(over, key=lambda v: -v[0]) if a > 0]
        rows.append({"target_id": t.target_id, "licence": ", ".join(names), "in_licence_pct": round(100 * share, 1)})
    return pd.DataFrame(rows, columns=cols)


def annotate(targets: gpd.GeoDataFrame, lic: gpd.GeoDataFrame | None) -> gpd.GeoDataFrame:
    """Targets with ``licence`` and ``in_licence_pct`` columns (left out when the project has no licences)."""
    targets = targets.drop(columns=[c for c in ("licence", "in_licence_pct") if c in targets.columns])
    if lic is None or lic.empty:
        return targets
    cover = target_cover(targets, lic).set_index("target_id")
    targets["licence"] = targets["target_id"].map(cover["licence"]).fillna("")
    targets["in_licence_pct"] = targets["target_id"].map(cover["in_licence_pct"]).fillna(0.0)
    return targets


def status(licence: str, pct: float, short: bool = False) -> str:
    """Plain words for a target's licence cover: "inside 22270-HQ-LEL", "60% inside …", "outside your licences";
    ``short`` for a table column: "22270-HQ-LEL", "60% in …", "outside"."""
    if not pct or pct <= 0:
        return "outside" if short else "outside your licences"
    if pct >= 99.95:
        return licence if short else f"inside {licence}"
    return f"{pct:.0f}% {'in' if short else 'inside'} {licence}"


def inside(x: np.ndarray, y: np.ndarray, whole) -> np.ndarray:
    """True for the points inside the licences (all True when the project has none)."""
    if whole is None:
        return np.ones(len(x), dtype=bool)
    return shapely.contains_xy(whole, np.asarray(x, float), np.asarray(y, float)) | \
        shapely.intersects_xy(whole.boundary, np.asarray(x, float), np.asarray(y, float))
