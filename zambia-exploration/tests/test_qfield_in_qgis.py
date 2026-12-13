"""Open a freshly generated QField project in real QGIS (opt-in).

Skipped unless a QGIS Python is available. By default it looks for the
micromamba environment described in the README (~/.zamex/qgis-3.44); set
ZAMEX_QGIS_CMD to the command prefix that runs QGIS's Python instead, e.g.
"/Applications/QGIS.app/Contents/MacOS/bin/python3".
"""

import json
import os
import shlex
import subprocess
from pathlib import Path

import pytest

from zamex.demo.synthetic import generate
from zamex.field.design import plan_soil_sampling
from zamex.pipeline import run_all

PROJECT = Path(__file__).resolve().parents[1]
ENV = Path.home() / ".zamex" / "qgis-3.44"
MICROMAMBA = Path.home() / ".zamex" / "micromamba" / "bin" / "micromamba"


def qgis_command() -> list[str] | None:
    if os.environ.get("ZAMEX_QGIS_CMD"):
        return shlex.split(os.environ["ZAMEX_QGIS_CMD"])
    if MICROMAMBA.exists() and (ENV / "bin" / "qgis").exists():
        return [str(MICROMAMBA), "run", "-p", str(ENV), "python"]
    return None


@pytest.mark.skipif(qgis_command() is None, reason="QGIS Python not available (see README)")
def test_generated_project_loads_and_behaves_in_qgis(small_demo_cfg, tmp_path):
    cfg = small_demo_cfg
    cfg.field.line_spacing_m, cfg.field.station_spacing_m, cfg.field.max_targets = 200, 50, 1
    generate(cfg, seed=3)
    run_all(cfg, plan=False)
    project = plan_soil_sampling(cfg)["files"]["qfield"]
    # A small synthetic offline basemap (no network in tests), then rebuild the project with it.
    import geopandas as gpd
    import numpy as np
    import rasterio
    from rasterio.transform import from_origin
    from shapely.geometry import LineString

    from zamex.field.qfield_project import BASEMAP_DIR, OSM_GPKG, SATELLITE, build_qfield_project
    from zamex.hub import Hub

    planned = Hub(cfg).read_vector("planned_samples")
    xmin, ymin, xmax, ymax = planned.total_bounds
    bm = project.parent / BASEMAP_DIR
    bm.mkdir(exist_ok=True)
    w, h = int((xmax - xmin) / 50) + 1, int((ymax - ymin) / 50) + 1
    with rasterio.open(bm / SATELLITE, "w", driver="GTiff", width=w, height=h, count=3, dtype="uint8",
                       crs=str(planned.crs), transform=from_origin(xmin, ymax, 50, 50), nodata=0) as dst:
        dst.write(np.full((3, h, w), 100, dtype=np.uint8))
    gpd.GeoDataFrame({"class": ["track", "major"]}, geometry=[LineString([(xmin, ymin), (xmax, ymax)]),
                     LineString([(xmin, ymax), (xmax, ymin)])], crs=planned.crs).to_file(bm / OSM_GPKG, layer="roads")
    project = build_qfield_project(cfg)["project"]

    out = tmp_path / "qgis_check"
    env = dict(os.environ, MAMBA_ROOT_PREFIX=str(MICROMAMBA.parents[1]))
    r = subprocess.run([*qgis_command(), str(PROJECT / "tools" / "qgis_check_project.py"), str(project),
                        "--out", str(out)], capture_output=True, text=True, timeout=300, env=env)
    report = json.loads((out / "report.json").read_text())
    assert r.returncode == 0, (report["problems"], r.stderr[-2000:])
    assert report["read_ok"] and report["problems"] == []
    samples = next(lay for lay in report["layers"] if lay["name"] == "Soil samples")
    assert samples["valid"] and samples["features"] > 0
    assert samples["tabs"] == ["Sample", "Soil", "Site", "Photos and GPS"]
    assert samples["fields"]["horizon"]["widget"] == "ValueRelation"
    assert samples["fields"]["horizon"]["value_relation_entries"] == 9
    assert samples["fields"]["contamination"]["config"]["AllowMulti"] is True
    assert samples["fields"]["photo_site"]["widget"] == "ExternalResource"
    b = report["behaviour"]
    assert b["collected site, horizon empty -> passes rules"] is False
    assert b["planned site, horizon empty -> passes rules"] is True
    assert b["sample_type defaults to soil"] == "soil"
    names = {lay["name"]: lay for lay in report["layers"]}
    assert names["Satellite, Sentinel-2 (offline)"]["valid"] and names["Roads and tracks (OSM)"]["valid"]
    assert [c[0] for c in names["Roads and tracks (OSM)"]["categories"]] == ["major", "minor", "track", "path"]
    for image in ("map.png", "map_target.png", "form.png"):
        assert (out / image).stat().st_size > 5000
