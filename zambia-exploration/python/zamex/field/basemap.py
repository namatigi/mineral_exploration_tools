"""Offline basemap for the QField project, built from open data.

* ``fetch_sentinel2``: a cloud-free, dry-season Sentinel-2 true-colour image
  (10 m) of the plan area. Scenes come from the Copernicus Sentinel-2
  Collection 1 L2A archive on AWS, found through the Earth Search STAC API.
  They are mosaicked least-cloudy first, each later scene only filling gaps,
  and only the needed blocks of each cloud-optimised GeoTIFF are read. The
  output is a JPEG-compressed GeoTIFF with overviews, small and fast on a
  phone.
* ``fetch_osm``: roads and tracks, rivers and streams, and place names from
  OpenStreetMap through the Overpass API, written to a GeoPackage.

Both requests send the plan's bounding box (the study-area rectangle, not
the targets) to the data provider. Map tiles from tile.openstreetmap.org are
NOT used: their usage policy forbids bulk downloading for offline use.

Licences: Copernicus Sentinel data are free and open (attribution
"Contains modified Copernicus Sentinel data <year>"). OpenStreetMap data are
under the ODbL (attribution "© OpenStreetMap contributors").
"""

from __future__ import annotations

import json
import math
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from shapely.geometry import LineString, Point, box

from zamex import progress

STAC_SEARCH = "https://earth-search.aws.element84.com/v1/search"
S2_COLLECTION = "sentinel-2-c1-l2a"
#: Public Overpass endpoint; set ZAMEX_OVERPASS_URL to use another instance.
OVERPASS = "https://overpass-api.de/api/interpreter"
USER_AGENT = "zamex-basemap/0.1 (open-source exploration toolkit)"
GDAL_HTTP = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
             "GDAL_HTTP_MULTIRANGE": "YES", "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES", "VSI_CACHE": "TRUE"}

#: OSM highway values → map class.
ROAD_CLASSES = {
    "major": {"motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link", "secondary_link"},
    "minor": {"tertiary", "tertiary_link", "unclassified", "residential", "service", "living_street", "road"},
    "track": {"track"},
    "path": {"path", "footway", "bridleway", "cycleway", "steps"},
}
PLACE_TYPES = ("city", "town", "village", "hamlet", "suburb", "neighbourhood", "locality", "isolated_dwelling")


def _ssl_context() -> ssl.SSLContext:
    """Verified TLS using certifi's CA bundle: python.org builds on macOS ship
    without system root certificates."""
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _gdal_http_env() -> dict:
    env = dict(GDAL_HTTP)
    try:
        import certifi

        env["GDAL_CURL_CA_BUNDLE"] = env["CURL_CA_BUNDLE"] = certifi.where()
    except ImportError:
        pass
    return env


def _http_json(url: str, data: bytes | None = None, content_type: str | None = None, timeout: int = 180):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
    if content_type:
        req.add_header("Content-Type", content_type)
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as r:
        return json.loads(r.read().decode("utf-8"))


def plan_bounds(planned: gpd.GeoDataFrame, margin_m: float = 1000.0) -> tuple[float, float, float, float]:
    """Plan extent in its own CRS, plus a margin."""
    xmin, ymin, xmax, ymax = planned.total_bounds
    return xmin - margin_m, ymin - margin_m, xmax + margin_m, ymax + margin_m


def _wgs84_bbox(bounds, crs) -> list[float]:
    return list(Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform_bounds(*bounds, densify_pts=21))


def search_sentinel2(bbox_wgs84, start: str, end: str, max_cloud: float = 5.0, limit: int = 40) -> list[dict]:
    """STAC items over the box, least cloudy first."""
    body = {"collections": [S2_COLLECTION], "bbox": bbox_wgs84, "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
            "query": {"eo:cloud_cover": {"lt": max_cloud}}, "limit": limit,
            "sortby": [{"field": "properties.eo:cloud_cover", "direction": "asc"}]}
    res = _http_json(STAC_SEARCH, json.dumps(body).encode(), "application/json")
    return [f for f in res.get("features", []) if "visual" in f.get("assets", {})]


def fetch_sentinel2(planned: gpd.GeoDataFrame, out_path: Path, start: str = "2025-05-01", end: str = "2025-09-30",
                    max_cloud: float = 5.0, resolution_m: float = 10.0, margin_m: float = 1000.0,
                    max_scenes: int = 12) -> dict:
    """True-colour mosaic over the plan → JPEG GeoTIFF with overviews."""
    crs = str(planned.crs)
    xmin, ymin, xmax, ymax = plan_bounds(planned, margin_m)
    r = resolution_m
    xmin, ymin = math.floor(xmin / r) * r, math.floor(ymin / r) * r
    xmax, ymax = math.ceil(xmax / r) * r, math.ceil(ymax / r) * r
    width, height = int(round((xmax - xmin) / r)), int(round((ymax - ymin) / r))
    transform = from_origin(xmin, ymax, r, r)
    items = search_sentinel2(_wgs84_bbox((xmin, ymin, xmax, ymax), crs), start, end, max_cloud)
    if not items:
        raise RuntimeError(f"no Sentinel-2 scene under {max_cloud}% cloud between {start} and {end}")

    mosaic = np.zeros((3, height, width), dtype=np.uint8)
    used = []
    with rasterio.Env(**_gdal_http_env()):
        for item in items[:max_scenes]:
            empty = (mosaic == 0).all(axis=0)
            if not empty.any():
                break
            with rasterio.open(item["assets"]["visual"]["href"]) as src, \
                    WarpedVRT(src, crs=crs, transform=transform, width=width, height=height,
                              resampling=Resampling.bilinear, nodata=0) as vrt:
                data = vrt.read()
            fill = empty & (data != 0).any(axis=0)
            if fill.any():
                mosaic[:, fill] = data[:, fill]
                used.append({"id": item["id"], "date": item["properties"].get("datetime", "")[:10],
                             "cloud_pct": item["properties"].get("eo:cloud_cover")})
    coverage = float((mosaic != 0).any(axis=0).mean())

    out_path.parent.mkdir(parents=True, exist_ok=True)
    profile = {"driver": "GTiff", "width": width, "height": height, "count": 3, "dtype": "uint8", "crs": crs,
               "transform": transform, "nodata": 0, "tiled": True, "blockxsize": 512, "blockysize": 512,
               "compress": "JPEG", "photometric": "YCBCR", "jpeg_quality": 85, "interleave": "pixel"}
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(mosaic)
        dst.build_overviews([f for f in (2, 4, 8, 16, 32, 64) if min(width, height) // f >= 256] or [2],
                            Resampling.average)
        dst.update_tags(ns="rio_overview", resampling="average")
        years = sorted({u["date"][:4] for u in used})
        dst.update_tags(SOURCE="Copernicus Sentinel-2 L2A (Collection 1), true colour",
                        ATTRIBUTION=f"Contains modified Copernicus Sentinel data {', '.join(years)}",
                        SCENES=";".join(u["id"] for u in used))
    return {"path": out_path, "size_mb": round(out_path.stat().st_size / 1e6, 1), "pixels": f"{width} x {height}",
            "resolution_m": r, "coverage": round(coverage, 3), "scenes": used}


def overpass_query(bbox_wgs84) -> str:
    w, s, e, n = bbox_wgs84
    b = f"{s:.5f},{w:.5f},{n:.5f},{e:.5f}"
    places = "|".join(PLACE_TYPES)
    return (f"[out:json][timeout:180];("
            f'way["highway"]({b});'
            f'way["waterway"~"^(river|stream|canal|drain|ditch)$"]({b});'
            f'node["place"~"^({places})$"]({b});'
            f");out geom;")


def osm_to_layers(data: dict, crs: str) -> dict[str, gpd.GeoDataFrame]:
    """Overpass JSON (``out geom``) → roads, waterways and places in ``crs``."""
    roads, water, places = [], [], []
    road_class = {v: k for k, vals in ROAD_CLASSES.items() for v in vals}
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        if el["type"] == "node" and "place" in tags:
            places.append({"name": tags.get("name", ""), "place": tags["place"], "osm_id": el["id"],
                           "geometry": Point(el["lon"], el["lat"])})
        elif el["type"] == "way" and len(el.get("geometry", [])) >= 2:
            line = LineString([(p["lon"], p["lat"]) for p in el["geometry"]])
            if "highway" in tags and tags["highway"] in road_class:
                roads.append({"class": road_class[tags["highway"]], "highway": tags["highway"],
                              "name": tags.get("name", ""), "surface": tags.get("surface", ""), "osm_id": el["id"],
                              "geometry": line})
            elif "waterway" in tags:
                water.append({"waterway": tags["waterway"], "name": tags.get("name", ""), "osm_id": el["id"],
                              "geometry": line})
    cols = {"roads": ["class", "highway", "name", "surface", "osm_id"], "waterways": ["waterway", "name", "osm_id"],
            "places": ["name", "place", "osm_id"]}
    out = {}
    for name, rows in (("roads", roads), ("waterways", water), ("places", places)):
        gdf = gpd.GeoDataFrame(rows, columns=cols[name] + ["geometry"], geometry="geometry", crs="EPSG:4326")
        out[name] = gdf.to_crs(crs)
    return out


def fetch_osm(planned: gpd.GeoDataFrame, out_path: Path, margin_m: float = 1000.0) -> dict:
    """OSM roads, waterways and places over the plan → GeoPackage."""
    crs = str(planned.crs)
    bounds = plan_bounds(planned, margin_m)
    bbox = _wgs84_bbox(bounds, crs)
    payload = urllib.parse.urlencode({"data": overpass_query(bbox)}).encode()
    url = os.environ.get("ZAMEX_OVERPASS_URL", OVERPASS)
    data, errors = None, []
    for attempt in range(5):  # a busy server answers 429/502/504 or an error page: back off, retry
        try:
            reply = _http_json(url, payload, "application/x-www-form-urlencoded", timeout=240)
            if "runtime error" in str(reply.get("remark", "")):
                raise ValueError(reply["remark"])
            data = reply
            break
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError) as e:
            errors.append(f"attempt {attempt + 1}: {str(e)[:120]}")
            time.sleep(15 * (attempt + 1))
    if data is None:
        raise RuntimeError("Overpass API unavailable; try again later. " + " | ".join(errors[-3:]))
    # Overpass returns whole ways that cross the box: clip them to the basemap area.
    area = box(*bounds)
    layers = {name: g.clip(area).explode(index_parts=False).reset_index(drop=True)
              for name, g in osm_to_layers(data, crs).items()}
    layers = {name: g[~g.is_empty] for name, g in layers.items()}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.unlink(missing_ok=True)
    for name, gdf in layers.items():
        if len(gdf):  # an empty layer cannot be written; the project skips missing layers
            gdf.to_file(out_path, layer=name, driver="GPKG")
    return {"path": out_path, "size_mb": round(out_path.stat().st_size / 1e6, 2),
            **{name: int(len(g)) for name, g in layers.items()},
            "road_classes": layers["roads"]["class"].value_counts().to_dict()}


def build_basemap(cfg, imagery: bool = True, osm: bool = True, start: str = "2025-05-01", end: str = "2025-09-30",
                  max_cloud: float = 5.0, resolution_m: float = 10.0) -> dict:
    """Fetch the offline basemap into the QField project folder and rebuild the project."""
    from zamex.field.qfield_project import BASEMAP_DIR, OSM_GPKG, SATELLITE, build_qfield_project
    from zamex.hub import Hub

    planned = Hub(cfg).read_vector("planned_samples")
    folder = cfg.path("field") / "plan" / "qfield" / BASEMAP_DIR
    out: dict = {}
    if imagery:
        with progress.stage("Sentinel-2 image", 1, 2 if osm else 1):
            out["satellite"] = fetch_sentinel2(planned, folder / SATELLITE, start, end, max_cloud, resolution_m)
    if osm:
        with progress.stage("OpenStreetMap roads, rivers and places", 2 if imagery else 1, 2 if imagery else 1):
            out["osm"] = fetch_osm(planned, folder / OSM_GPKG)
    lines = ["Offline basemap for the zamex QField project", ""]
    if "satellite" in out:
        sat = out["satellite"]
        years = sorted({sc["date"][:4] for sc in sat["scenes"]})
        lines += [f"{SATELLITE}: Contains modified Copernicus Sentinel data {', '.join(years)}.",
                  "  Sentinel-2 L2A Collection 1, true colour (TCI), via the Earth Search STAC catalogue (AWS open data).",
                  "  Scenes: " + ", ".join(f"{sc['id']} ({sc['date']}, {sc['cloud_pct']}% cloud)" for sc in sat["scenes"]), ""]
    elif (folder / SATELLITE).exists():  # kept from an earlier run: credit it from its own metadata
        with rasterio.open(folder / SATELLITE) as src:
            tags = src.tags()
        lines += [f"{SATELLITE}: {tags.get('ATTRIBUTION', 'Contains modified Copernicus Sentinel data')}.",
                  f"  Scenes: {tags.get('SCENES', 'see image metadata').replace(';', ', ')}", ""]
    if "osm" in out:
        lines += [f"{OSM_GPKG}: (c) OpenStreetMap contributors, available under the Open Database Licence (ODbL),",
                  "  https://www.openstreetmap.org/copyright. Extracted via the Overpass API.", ""]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ATTRIBUTION.txt").write_text("\n".join(lines))
    out["project"] = build_qfield_project(cfg)["project"]
    return out
