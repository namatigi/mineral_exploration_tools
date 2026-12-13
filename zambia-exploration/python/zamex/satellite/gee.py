"""Sentinel-2 dry-season composite and alteration indices via Google Earth Engine.

Earth Engine does the heavy lifting (thousands of scenes) on Google's servers;
this module only builds the request and starts an export to Google Drive.

One-time setup::

    pip install '.[gee]'
    earthengine authenticate
    # put your Cloud project id in the config under satellite.gee_project
"""

from __future__ import annotations

from zamex.config import Config
from zamex.satellite.indices import S2_EXPORT_BANDS

# Sentinel-2 Scene Classification values to drop: cloud shadow, cloud
# (medium and high probability) and thin cirrus.
SCL_MASK_VALUES = (3, 8, 9, 10)


def _ee():
    try:
        import ee
    except ImportError as exc:
        raise ImportError("Earth Engine needs: pip install '.[gee]'") from exc
    return ee


def build_alteration_image(bbox, start: str, end: str, max_cloud_pct: float):
    """Median surface-reflectance composite plus iron-oxide, clay and NDVI bands."""
    ee = _ee()
    aoi = ee.Geometry.Rectangle(list(bbox))

    def mask_clouds(img):
        scl = img.select("SCL")
        bad = scl.eq(SCL_MASK_VALUES[0])
        for v in SCL_MASK_VALUES[1:]:
            bad = bad.Or(scl.eq(v))
        return img.updateMask(bad.Not())

    col = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(aoi)
        .filterDate(start, end)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_cloud_pct))
        .map(mask_clouds)
    )
    s2 = col.select(S2_EXPORT_BANDS).median()
    iron = s2.select("B4").divide(s2.select("B2")).rename("iron_oxide")
    clay = s2.select("B11").divide(s2.select("B12")).rename("clay_hydroxyl")
    ndvi = s2.normalizedDifference(["B8", "B4"]).rename("ndvi")
    image = ee.Image.cat([s2.multiply(0.0001), iron, clay, ndvi]).toFloat().clip(aoi)
    return image, col.size(), aoi


def export_alteration(cfg: Config) -> dict:
    """Start a Drive export of the composite. Returns the task id and scene count.

    The GeoTIFF's first six bands are B2, B3, B4, B8, B11, B12 (reflectance);
    feed it to ``zamex s2-indices`` to put the indices on the model grid.
    """
    ee = _ee()
    sat = cfg.satellite
    project = sat.get("gee_project")
    if not project or project == "your-gcp-project":
        raise ValueError("set satellite.gee_project in the config to your Google Cloud project id")
    ee.Initialize(project=project)
    image, n_scenes, aoi = build_alteration_image(
        cfg.bbox_wgs84, sat.get("start_date", "2025-05-01"), sat.get("end_date", "2025-09-30"),
        float(sat.get("max_cloud_pct", 10)),
    )
    task = ee.batch.Export.image.toDrive(
        image=image,
        description=f"{cfg.name}_s2_alteration",
        folder=sat.get("drive_folder", "zamex"),
        fileNamePrefix=f"{cfg.name}_s2_alteration",
        region=aoi,
        scale=float(sat.get("export_scale_m", 20)),
        crs=cfg.crs,
        maxPixels=int(1e10),
        fileFormat="GeoTIFF",
    )
    task.start()
    return {"task_id": task.id, "scenes_in_composite": n_scenes.getInfo()}
