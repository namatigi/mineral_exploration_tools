import numpy as np
import pytest

from zamex.config import Config
from zamex.features.derivatives import tilt_derivative, vertical_derivative
from zamex.grid import Grid
from zamex.hub.ingest import matches_commodity
from zamex.mission import qgc_wpl
from zamex.model.spatial_cv import assign_folds, block_ids


def test_grid_snaps_to_whole_cells():
    g = Grid.from_bbox_wgs84([27.6, -12.7, 28.0, -12.3], "EPSG:32735", 200)
    xmin, ymin, xmax, ymax = g.bounds
    assert xmin % 200 == 0 and ymax % 200 == 0
    assert g.width == round((xmax - xmin) / 200) and g.height == round((ymax - ymin) / 200)
    assert 200 < g.width < 240 and 200 < g.height < 240  # ~44 km square at 200 m
    X, Y = g.cell_centers()
    rows, cols, inside = g.rowcol(X.ravel()[:5], Y.ravel()[:5])
    assert inside.all() and (rows == 0).all() and cols.tolist() == [0, 1, 2, 3, 4]


@pytest.mark.parametrize("value,expected", [
    ("Cu-Co", True), ("Copper, cobalt", True), ("cu", True), ("Mn", False),
    ("Emerald", False), ("Accumulated", False),
])
def test_commodity_matching(value, expected):
    assert matches_commodity(value, "Cu") is expected


def test_spatial_folds_keep_blocks_together():
    g = Grid.from_bbox_wgs84([27.6, -12.7, 28.0, -12.3], "EPSG:32735", 1000)
    blocks = block_ids(g, 5000).ravel()
    y = np.zeros(blocks.size, dtype=int)
    y[::97] = 1
    folds = assign_folds(blocks, y, 4, np.random.default_rng(0))
    for b in np.unique(blocks):
        assert len(np.unique(folds[blocks == b])) == 1
    for f in range(4):
        assert y[folds == f].sum() > 0


def test_tilt_is_bounded_and_vdr_of_constant_is_zero():
    yy, xx = np.mgrid[0:64, 0:64]
    anomaly = 100 * np.exp(-((xx - 32) ** 2 + (yy - 32) ** 2) / 50.0)
    tilt = tilt_derivative(anomaly, 50.0)
    assert np.nanmax(np.abs(tilt)) <= np.pi / 2 + 1e-12
    assert tilt[32, 32] > 1.0  # over the source the tilt approaches +90°
    assert np.allclose(vertical_derivative(np.full((16, 16), 5.0), 10.0), 0.0)


def test_qgc_wpl_format():
    text = qgc_wpl((28.0, -12.5), [(28.001, -12.501), (28.002, -12.502)], 40)
    lines = text.strip().split("\n")
    assert lines[0] == "QGC WPL 110"
    assert len(lines) == 1 + 1 + 1 + 2 + 1  # header, home, takeoff, 2 waypoints, RTL
    assert all(len(l.split("\t")) == 12 for l in lines[1:])
    assert lines[2].split("\t")[3] == "22" and lines[-1].split("\t")[3] == "20"


def test_config_rejects_unknown_keys(tmp_path):
    with pytest.raises(ValueError, match="unknown keys"):
        Config.from_dict({"area": {"crs": "EPSG:32735", "bbox_wgs84": [27.6, -12.7, 28, -12.3], "resolution_m": 100},
                          "model": {"comodity": "Cu"}}, source=tmp_path / "x.yaml")


def test_sentinel2_geotiff_to_indices(tmp_path):
    """A 6-band export without band names (like a GEE download) → indices on the grid."""
    from zamex.rasters import write_raster
    from zamex.satellite.indices import S2_EXPORT_BANDS, indices_from_geotiff, write_indices

    grid = Grid.from_bbox_wgs84([27.80, -12.55, 27.85, -12.50], "EPSG:32735", 100)
    refl = {"B2": 0.05, "B3": 0.08, "B4": 0.10, "B8": 0.30, "B11": 0.24, "B12": 0.16}
    stack = np.stack([np.full(grid.shape, refl[b]) for b in S2_EXPORT_BANDS])
    src = write_raster(tmp_path / "s2.tif", grid, stack)  # no band descriptions
    idx = indices_from_geotiff(src, grid)
    np.testing.assert_allclose(np.nanmean(idx["iron_oxide"]), 2.0, rtol=1e-5)
    np.testing.assert_allclose(np.nanmean(idx["clay_hydroxyl"]), 1.5, rtol=1e-5)
    np.testing.assert_allclose(np.nanmean(idx["ndvi"]), 0.5, rtol=1e-5)
    paths = write_indices(idx, grid, tmp_path / "out")
    assert sorted(p.name for p in paths) == ["clay_hydroxyl.tif", "iron_oxide.tif", "ndvi.tif"]
