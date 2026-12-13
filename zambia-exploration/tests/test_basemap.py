"""Offline basemap: OSM parsing and project integration (no network needed)."""

import xml.etree.ElementTree as ET

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point

from zamex.field.basemap import osm_to_layers, overpass_query
from zamex.field.qfield_project import BASEMAP_DIR, OSM_GPKG, SATELLITE, check_project, write_project


def _way(i, tags, coords):
    return {"type": "way", "id": i, "tags": tags, "geometry": [{"lon": x, "lat": y} for x, y in coords]}


def test_overpass_json_to_layers():
    data = {"elements": [
        _way(1, {"highway": "primary", "name": "T5"}, [(27.80, -12.50), (27.81, -12.51)]),
        _way(2, {"highway": "track"}, [(27.80, -12.52), (27.82, -12.52)]),
        _way(3, {"highway": "footway"}, [(27.83, -12.52), (27.84, -12.53)]),
        _way(4, {"highway": "proposed"}, [(27.80, -12.50), (27.81, -12.50)]),       # not a road yet: dropped
        _way(5, {"waterway": "river", "name": "Kafue"}, [(27.70, -12.40), (27.75, -12.45)]),
        {"type": "node", "id": 6, "lat": -12.53, "lon": 27.85, "tags": {"place": "town", "name": "Chingola"}},
    ]}
    layers = osm_to_layers(data, "EPSG:32735")
    roads = layers["roads"]
    assert sorted(roads["class"]) == ["major", "path", "track"]
    assert roads.crs.to_epsg() == 32735 and roads.loc[roads["class"] == "major", "name"].item() == "T5"
    assert layers["waterways"]["name"].item() == "Kafue"
    assert layers["places"]["name"].item() == "Chingola"
    q = overpass_query([27.6, -12.7, 28.0, -12.3])
    assert "(-12.70000,27.60000,-12.30000,28.00000)" in q and "out geom" in q  # Overpass wants south,west,north,east


def test_project_includes_offline_basemap(tmp_path):
    """With basemap files present the project adds them and turns the online map off."""
    crs = "EPSG:32735"
    x0, y0 = 600_000, 8_600_000
    from zamex.field.forms import build_qfield_geopackage
    from zamex.field.ids import make_sample_id

    planned = gpd.GeoDataFrame({"sample_id": [make_sample_id(i) for i in (1, 2, 3)], "target_id": "T001",
                                "qc_type": "routine", "duplicate_of": None},
                               geometry=[Point(x0 + 100 * i, y0 - 500) for i in (1, 2, 3)], crs=crs)
    build_qfield_geopackage(planned, tmp_path / "samples.gpkg")
    gpd.GeoDataFrame({"target_id": ["T001"]}, geometry=[Point(x0, y0).buffer(300)], crs=crs).to_file(
        tmp_path / "targets.gpkg", layer="targets", driver="GPKG")
    bm = tmp_path / BASEMAP_DIR
    bm.mkdir()
    with rasterio.open(bm / SATELLITE, "w", driver="GTiff", width=100, height=100, count=3, dtype="uint8",
                       crs=crs, transform=from_origin(x0, y0, 10, 10)) as dst:
        dst.write(np.full((3, 100, 100), 120, dtype=np.uint8))
    for name, geom in (("roads", LineString([(x0, y0), (x0 + 900, y0 - 900)])),
                       ("waterways", LineString([(x0, y0 - 900), (x0 + 900, y0)]))):
        cols = {"class": ["track"]} if name == "roads" else {"waterway": ["stream"]}
        gpd.GeoDataFrame(cols, geometry=[geom], crs=crs).to_file(bm / OSM_GPKG, layer=name, driver="GPKG")

    project = write_project(tmp_path / "zamex_field.qgs", tmp_path / "samples.gpkg", "test")
    assert check_project(project) == []
    tree = {t.get("name"): t.get("checked") for t in ET.parse(project).getroot().iter("layer-tree-layer")}
    assert tree["Satellite, Sentinel-2 (offline)"] == "Qt::Checked"
    assert tree["Roads and tracks (OSM)"] == "Qt::Checked" and tree["Rivers and streams (OSM)"] == "Qt::Checked"
    assert "Places (OSM)" not in tree  # no places layer in this basemap: not referenced
    assert tree["OpenStreetMap (needs internet)"] == "Qt::Unchecked"
