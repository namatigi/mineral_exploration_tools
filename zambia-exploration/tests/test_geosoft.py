"""Geosoft import: binary grids (.grd), GXF grids, XYZ line data, map projections, and their use in
projects, the CLI and zamex Desktop.

Most tests write files in the published layouts. ``TestRealGrids`` reads grids written by Oasis
montaj itself; it is skipped unless these samples are in data/samples/geosoft/ (git ignores it):

* harmonica/: om_byte, om_short, om_long, om_float, om_double, om_compress, om_order, om_rotate and
  incomplete_grid .grd from https://github.com/fatiando/harmonica/tree/main/test/data (BSD-3-Clause)
* gxpy/: "Wittichica Creek Residual Total Field.grd" and bhn_tmi_250m.grd, each with its .grd.xml,
  from https://github.com/GeosoftInc/gxpy/tree/master/examples/data (BSD-2-Clause)
"""

import struct
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import rasterio

from zamex import geosoft as gs
from zamex.app import project as proj
from zamex.config import Config

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples" / "geosoft"
DTYPES = {(1, 0): "<u1", (1, 1): "<i1", (2, 0): "<u2", (2, 1): "<i2", (4, 0): "<u4", (4, 1): "<i4",
          (4, 2): "<f4", (8, 2): "<f8"}
DUMMY = {"<u1": 255, "<i1": -127, "<u2": 65535, "<i2": -32767, "<u4": 4294967295, "<i4": -2147483647,
         "<f4": -1e32, "<f8": -1e32}


def write_grd(path, north_up, x0=500_000.0, y0=8_500_000.0, de=50.0, dv=50.0, es=4, sf=2, kx=1, rot=0.0,
              zbase=0.0, zmult=1.0, compress=False, vectors_per_block=3, label=b"test grid", truncate=0):
    """Write a Geosoft grid the way Oasis montaj lays it out (see zamex.geosoft's docstring)."""
    south_up = np.asarray(north_up, dtype=float)[::-1]
    vectors = south_up if kx == 1 else south_up.T  # rows from the south, or columns from the west
    nv, ne = vectors.shape
    dtype = DTYPES[(es, sf)]
    stored = np.where(np.isnan(vectors), DUMMY[dtype], np.round((np.nan_to_num(vectors) - zbase) * zmult)
                      if sf != 2 else (np.nan_to_num(vectors) - zbase) * zmult)
    raw = stored.astype(dtype).tobytes()
    header = struct.pack("<5i7d48s16s5i4fdi", es + (1024 if compress else 0), sf, ne, nv, kx, de, dv, x0, y0, rot,
                         zbase, zmult, label, b"", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0).ljust(512, b"\0")
    if not compress:
        body = raw
    else:
        step = vectors_per_block * ne * es
        chunks = [zlib.compress(raw[i:i + step]) for i in range(0, len(raw), step)]
        table = 16 + 12 * len(chunks)
        offsets, pos = [], 512 + table
        for c in chunks:
            offsets.append(pos)
            pos += 16 + len(c)
        body = struct.pack("<4i", -119023417, 2, len(chunks), vectors_per_block)  # 0xF8E7D8C7, zlib
        body += struct.pack(f"<{len(chunks)}q", *offsets) + struct.pack(f"<{len(chunks)}i", *[16 + len(c) for c in chunks])
        body += b"".join(bytes.fromhex("0f0efffe78563412") + struct.pack("<2i", 2, 1) + c for c in chunks)
    data = header + body
    Path(path).write_bytes(data[:len(data) - truncate] if truncate else data)
    return Path(path)


def write_xml(grd: Path, **attrs):
    a = " ".join(f'{k}="{v}"' for k, v in attrs.items())
    Path(str(grd) + ".xml").write_text(f'<?xml version="1.0"?><gmeta><dataset><georeference>'
                                       f'<coordinatesystem><projection {a}/><units name="m"/></coordinatesystem>'
                                       f'</georeference></dataset></gmeta>')


def field(rows=7, cols=9):
    yy, xx = np.mgrid[0:rows, 0:cols]
    arr = 30000 + 25.0 * xx - 10.0 * yy + 0.5 * xx * yy  # distinct values: orientation errors show
    arr[2, 3] = np.nan
    return arr


# ------------------------------------------------------------------------------------------- binary grids
@pytest.mark.parametrize("es,sf", [(1, 0), (1, 1), (2, 0), (2, 1), (4, 0), (4, 1), (4, 2), (8, 2)])
@pytest.mark.parametrize("kx", [1, -1])
@pytest.mark.parametrize("compress", [False, True])
def test_grid_round_trip_every_storage(tmp_path, es, sf, kx, compress):
    arr = field()
    zbase, zmult = (29900.0 if sf == 0 else 30000.0, 1.0 if es > 1 else 0.5) if sf != 2 else (0.0, 1.0)
    if sf == 1 and es == 1:
        zbase, zmult = 30150.0, 0.4  # int8 range: -127 is the dummy, so keep values within ±126
    p = write_grd(tmp_path / "g.grd", arr, es=es, sf=sf, kx=kx, compress=compress, zbase=zbase, zmult=zmult)
    assert gs.is_geosoft_grid(p)
    g = gs.read_grid(p, crs="EPSG:20935")
    assert g.shape == arr.shape and g.cell == (50.0, 50.0)
    assert np.array_equal(np.isnan(g.data), np.isnan(arr))
    tol = 0.5 / zmult + 1e-9 if sf != 2 else 1e-3
    assert np.nanmax(np.abs(g.data - arr)) <= tol
    # point-registered: the south-west point is (x0, y0); the GeoTIFF corner is half a cell out
    assert g.transform @ (0.5, arr.shape[0] - 0.5) == pytest.approx((500_000.0, 8_500_000.0))
    assert (g.transform.c, g.transform.f) == pytest.approx((499_975.0, 8_500_000.0 + 6 * 50 + 25))


def test_rotated_grid_and_north_up_geotiff(tmp_path):
    arr = np.full((20, 30), 7.0)
    g = gs.read_grid(write_grd(tmp_path / "r.grd", arr, rot=30.0), crs="EPSG:20935")
    x0, y0 = g.transform @ (0.5, 19.5)
    xe, ye = g.transform @ (29.5, 19.5)
    assert (x0, y0) == pytest.approx((500_000, 8_500_000))
    assert np.degrees(np.arctan2(ye - y0, xe - x0)) == pytest.approx(30.0)  # counter-clockwise
    out = gs.write_geotiff(g, tmp_path / "r.tif")
    with rasterio.open(out) as src:
        assert src.transform.b == 0 and src.transform.d == 0  # north-up
        data = src.read(1)
    assert np.nanmin(data) == pytest.approx(7.0) and np.nanmax(data) == pytest.approx(7.0)
    assert 0.3 < np.isfinite(data).mean() < 0.9  # the rotated footprint inside its bounding box


def test_damaged_and_unsupported_grids(tmp_path):
    with pytest.raises(ValueError, match="incomplete or damaged"):
        gs.read_grid(write_grd(tmp_path / "short.grd", field(), truncate=40), crs="EPSG:20935")
    with pytest.raises(ValueError, match="incomplete or damaged"):
        gs.read_grid(write_grd(tmp_path / "shortz.grd", field(), compress=True, truncate=10), crs="EPSG:20935")
    p = write_grd(tmp_path / "colour.grd", field())
    b = bytearray(p.read_bytes())
    b[4:8] = struct.pack("<i", 3)
    p.write_bytes(bytes(b))
    with pytest.raises(ValueError, match="colour"):
        gs.read_grid(p)
    p = write_grd(tmp_path / "lzrw.grd", field(), compress=True)
    b = bytearray(p.read_bytes())
    b[516:520] = struct.pack("<i", 1)
    p.write_bytes(bytes(b))
    with pytest.raises(ValueError, match="only zlib"):
        gs.read_grid(p)


def test_surfer_grids_are_not_mistaken_for_geosoft(tmp_path):
    (tmp_path / "surfer.grd").write_bytes(b"DSBB" + struct.pack("<2h", 4, 3) + bytes(60))
    (tmp_path / "text.grd").write_text("DSAA\n4 3\n")
    assert not gs.is_geosoft_grid(tmp_path / "surfer.grd")
    assert not gs.is_geosoft_grid(tmp_path / "text.grd")


# ------------------------------------------------------------------------------------------- projections
def test_projection_from_oasis_xml(tmp_path):
    p = write_grd(tmp_path / "a.grd", field())
    write_xml(p, type="TRANSVERSE_MERCATOR", name="Arc 1950 / UTM zone 35S", datum="Arc 1950")
    assert gs.read_grid(p).crs == "EPSG:20935"

    write_xml(p, type="TRANSVERSE_MERCATOR", name="whatever the contractor typed", wellknown_epsg="32735")
    assert gs.read_grid(p).crs == "EPSG:32735"

    write_xml(p, type="TRANSVERSE_MERCATOR", name="Survey grid", datum="WGS 84", projection="UTM zone 36S")
    assert gs.read_grid(p).crs == "EPSG:32736"

    write_xml(p, type="TRANSVERSE_MERCATOR", name="Arc 1950")  # a datum name, but the grid is projected
    g = gs.read_grid(p)
    assert g.crs is None and g.crs_note == "Arc 1950"
    with pytest.raises(gs.CRSNeeded, match="Arc 1950"):
        gs.write_geotiff(g, tmp_path / "a.tif")

    Path(str(p) + ".xml").unlink()
    up = tmp_path / "B.GRD"
    write_grd(up, field())
    (tmp_path / "B.GRD.xml").write_text('<gmeta><projection type="TRANSVERSE_MERCATOR" name="WGS 84 / UTM zone 35S"/></gmeta>')
    assert gs.read_grid(up).crs == "EPSG:32735"  # upper-case names, as Oasis montaj often writes them


def test_check_crs():
    assert gs.check_crs("20935") == "EPSG:20935"
    assert gs.check_crs("Arc 1950 / UTM zone 35S") == "EPSG:20935"
    with pytest.raises(ValueError, match="unknown map projection"):
        gs.check_crs("not a projection")


# ------------------------------------------------------------------------------------------- GXF
def test_gxf_grid(tmp_path):
    p = tmp_path / "t.gxf"
    p.write_text("#POINTS\n4\n#ROWS\n3\n#PTSEPARATION\n100\n#RWSEPARATION\n50\n#XORIGIN\n500000\n#YORIGIN\n"
                 "8500000\n#ROTATION\n0\n#DUMMY\n-99999\n#GRID\n1 2 3 4\n5 6 7 -99999\n9 10 11 12\n")
    g = gs.read_grid(p, crs="EPSG:20935")
    assert g.data[0].tolist() == [9, 10, 11, 12] and g.data[2].tolist() == [1, 2, 3, 4]  # first row is south
    assert np.isnan(g.data[1, 3])
    assert g.transform @ (0.5, 2.5) == pytest.approx((500_000, 8_500_000)) and g.cell == (100, 50)


# ------------------------------------------------------------------------------------------- XYZ lines
XYZ = """/ ------------------------------------------------------------------
/ XYZ EXPORT [12/13/2026]
/ DATABASE   [.\\survey.gdb]
/
/        X           Y        MAG      RADALT
/ ======== =========== ========== ========
//Flight 7
Line 1010
  500000.0  8500000.0   31234.5   80.1
  500050.0  8500000.0   31236.0   *
Tie 9010
  500025.0  8500100.0   31240.0   79.0
"""


def test_read_xyz(tmp_path):
    p = tmp_path / "s.xyz"
    p.write_text(XYZ)
    df = gs.read_xyz(p)
    assert list(df.columns) == ["line", "X", "Y", "MAG", "RADALT"]
    assert df["line"].tolist() == ["Line 1010", "Line 1010", "Tie 9010"]
    assert np.isnan(df.loc[1, "RADALT"]) and df.loc[2, "MAG"] == 31240.0
    assert gs.guess_xy(df.columns) == ("X", "Y")
    assert len(gs.read_xyz(p, max_rows=2)) == 2
    p.write_text(XYZ + "  1 2 3\n")
    with pytest.raises(ValueError, match="3 values where earlier rows have 4"):
        gs.read_xyz(p)


def survey_xyz(path, crs_origin=(600_000.0, 8_400_000.0), spacing=200.0, n_lines=12, step=20.0, length=2000.0):
    """North-south flight lines every ``spacing`` m and two east-west tie lines over a smooth anomaly."""
    x0, y0 = crs_origin
    f = lambda x, y: 31000 + 0.05 * (x - x0) + 300 * np.exp(-(((x - x0 - 1100) ** 2 + (y - y0 - 1000) ** 2) / 4e5))  # noqa: E731
    out = ["/ X Y MAG"]
    for i in range(n_lines):
        out.append(f"Line {1000 + 10 * i}")
        ys = np.arange(0, length, step) + y0
        for y in ys:
            x = x0 + i * spacing + np.sin(y / 300) * 5  # flight lines aren't perfectly straight
            out.append(f"{x:.1f} {y:.1f} {f(x, y):.2f}")
    for j, yt in enumerate((y0 + 400, y0 + 1600)):
        out.append(f"Tie {9000 + 10 * j}")
        for x in np.arange(0, (n_lines - 1) * spacing, step) + x0:
            out.append(f"{x:.1f} {yt:.1f} {f(x, yt):.2f}")
    Path(path).write_text("\n".join(out) + "\n")
    return f


def test_line_spacing_and_gridding(tmp_path):
    f = survey_xyz(tmp_path / "s.xyz")
    df = gs.read_xyz(tmp_path / "s.xyz")
    assert gs.line_spacing(df, "X", "Y") == pytest.approx(200, abs=2)  # tie lines ignored
    grid, arr, info = gs.grid_lines(df, "X", "Y", "MAG", "EPSG:32735")
    assert info["cell_m"] == 50 and info["radius_m"] == pytest.approx(150, abs=2) and info["lines"] == 14
    xs, ys = grid.cell_centers()
    inside = np.isfinite(arr)
    assert inside.mean() > 0.8
    err = np.abs(arr[inside] - f(xs[inside], ys[inside]))
    assert np.median(err) < 15 and arr[inside].max() > 31250  # the anomaly is there, in the right place


def test_nice_cell_sizes():
    assert [gs.nice(v) for v in (50, 49.9, 62.5, 37.5, 12, 0.7, 9.6)] == [50, 50, 50, 25, 10, 0.5, 10]


# ------------------------------------------------------------------------------------------- in a project
@pytest.fixture
def project(tmp_path):
    return proj.create_project(tmp_path / "P", "Geosoft test", (27.6, -12.7, 28.0, -12.3), resolution_m=500)


def test_import_geosoft_grid_and_lines(project, tmp_path):
    cfg = Config.load(project)
    grd = write_grd(tmp_path / "TMI.grd", field(), x0=620_000, y0=8_610_000, compress=True)
    with pytest.raises(gs.CRSNeeded):
        gs.import_geosoft(cfg, grd)
    r = gs.import_geosoft(cfg, grd, crs="EPSG:32735")
    assert r["kind"] == "grid" and r["raster"].exists() and r["map"].exists() and r["name"] == "test_grid"
    with rasterio.open(r["raster"]) as src:
        assert src.crs.to_string() == "EPSG:32735" and src.read(1)[0, 0] == pytest.approx(field()[0, 0])

    survey_xyz(tmp_path / "mag.xyz")
    r = gs.import_geosoft(cfg, tmp_path / "mag.xyz", crs="EPSG:32735", channel="MAG")
    assert r["kind"] == "lines" and r["lines"] == 14 and r["cell_m"] == 50
    from zamex.hub import Hub

    assert {"test_grid", "mag_mag"} <= set(pd.read_csv(Hub(cfg).catalog_path)["name"])  # provenance recorded

    (tmp_path / "survey.gdb").write_bytes(b"\0" * 64)
    with pytest.raises(ValueError, match="closed format"):
        gs.import_geosoft(cfg, tmp_path / "survey.gdb")


def test_ingest_reads_geosoft_grids_directly(project, tmp_path):
    from zamex.grid import Grid
    from zamex.rasters import reproject_to_grid

    cfg = Config.load(project)
    grid = Grid.from_bbox_wgs84(cfg.bbox_wgs84, cfg.crs, 500)
    xmin, ymin, _, _ = grid.bounds
    arr = np.full((40, 40), 42.0)
    p = write_grd(tmp_path / "m.grd", arr, x0=xmin + 2000, y0=ymin + 2000, de=200, dv=200, compress=True)
    with pytest.raises(gs.CRSNeeded):
        reproject_to_grid(p, grid)
    write_xml(p, type="TRANSVERSE_MERCATOR", name="WGS 84 / UTM zone 35S")
    out = reproject_to_grid(p, grid)
    assert np.nanmax(out) == pytest.approx(42.0) and np.isfinite(out).sum() > 100
    Path(str(p) + ".xml").unlink()
    assert np.isfinite(reproject_to_grid(p, grid, crs="EPSG:32735")).sum() == np.isfinite(out).sum()


def test_desktop_add_geosoft_data(project, tmp_path):
    cfg0 = Config.load(project)
    grid_label = "Magnetics grid (total magnetic intensity)"
    (tmp_path / "incoming").mkdir()
    grd = write_grd(tmp_path / "incoming" / "TMI.grd", field(), x0=620_000, y0=8_610_000)
    with pytest.raises(gs.CRSNeeded):
        proj.add_data_file(project, grd, grid_label)
    assert proj.add_data_file(project, grd, grid_label, crs="32735") == "mag_tmi"
    spec = next(r for r in proj.read_config(project)["layers"]["rasters"] if r["name"] == "mag_tmi")
    assert spec["crs"] == "EPSG:32735" and spec["path"].endswith("TMI.grd")

    write_xml(grd, type="TRANSVERSE_MERCATOR", name="WGS 84 / UTM zone 35S")
    proj.add_data_file(project, grd, "Gravity grid (Bouguer)")
    assert (cfg0.root / "data" / "raw" / "geophysics" / "TMI.grd.xml").exists(), "projection file copied"
    spec = next(r for r in proj.read_config(project)["layers"]["rasters"] if r["name"] == "gravity_bouguer")
    assert "crs" not in spec

    survey_xyz(tmp_path / "incoming" / "mag.xyz")
    assert proj.columns_of(tmp_path / "incoming" / "mag.xyz") == ["X", "Y", "MAG"]
    used = proj.add_data_file(project, tmp_path / "incoming" / "mag.xyz", "Other grid (raster)", name="Drone MAG",
                              field="MAG", crs="EPSG:32735")
    spec = next(r for r in proj.read_config(project)["layers"]["rasters"] if r["name"] == used)
    assert used == "drone_mag" and spec["path"].endswith("drone_mag.tif")
    assert (cfg0.root / spec["path"]).exists() and (cfg0.root / "data" / "raw" / "other" / "mag.xyz").exists()
    Config.load(project)  # the configuration is still valid

    (tmp_path / "incoming" / "x.gdb").write_bytes(b"\0")
    with pytest.raises(ValueError, match="closed format"):
        proj.add_data_file(project, tmp_path / "incoming" / "x.gdb", grid_label)


def test_cli_import_geosoft(project, tmp_path, capsys):
    from zamex.cli import main

    grd = write_grd(tmp_path / "TMI.grd", field(), x0=620_000, y0=8_610_000)
    write_xml(grd, type="TRANSVERSE_MERCATOR", name="Arc 1950 / UTM zone 35S")
    assert main(["import-geosoft", "-c", str(project), "--input", str(grd), "--info"]) == 0
    out = capsys.readouterr().out
    assert "7 rows x 9 columns" in out and "EPSG:20935" in out
    main(["import-geosoft", "-c", str(project), "--input", str(grd), "--name", "tmi"])
    out = capsys.readouterr().out
    assert "→ 'tmi'" in out and "{name: tmi, path: data/raw/geophysics/tmi.tif}" in out
    Path(str(grd) + ".xml").unlink()
    with pytest.raises(SystemExit, match="--crs"):
        main(["import-geosoft", "-c", str(project), "--input", str(grd)])


# ------------------------------------------------------------------------------------------- real grids
@pytest.mark.skipif(not (SAMPLES / "harmonica" / "om_double.grd").exists(), reason="sample grids not downloaded")
class TestRealGrids:
    """Grids written by Oasis montaj: every storage variant must decode to the same values."""

    def test_storage_variants_agree(self):
        ref = gs.read_grid(SAMPLES / "harmonica" / "om_double.grd")
        tolerance = {"om_short": 1e-3, "om_byte": 0.15}  # as harmonica's own tests
        for name in ("om_float", "om_short", "om_long", "om_byte", "om_order", "om_compress", "om_rotate"):
            g = gs.read_grid(SAMPLES / "harmonica" / f"{name}.grd")
            assert g.shape == ref.shape, name
            assert np.array_equal(np.isnan(g.data), np.isnan(ref.data)), name
            assert np.nanmax(np.abs(g.data - ref.data)) <= tolerance.get(name, 1e-6), name
        r = gs.read_grid(SAMPLES / "harmonica" / "om_rotate.grd")
        x0, y0 = r.transform @ (0.5, r.shape[0] - 0.5)
        xe, ye = r.transform @ (r.shape[1] - 0.5, r.shape[0] - 0.5)
        assert r.rotation == -30 and (x0, y0) == pytest.approx((1, -24))
        assert np.degrees(np.arctan2(ye - y0, xe - x0)) == pytest.approx(-30)
        with pytest.raises(ValueError, match="incomplete or damaged"):
            gs.read_grid(SAMPLES / "harmonica" / "incomplete_grid.grd")

    @pytest.mark.skipif(not (SAMPLES / "gxpy" / "bhn_tmi_250m.grd").exists(), reason="gxpy samples not downloaded")
    def test_geosoft_grids_with_projection_files(self):
        for name, crs in (("Wittichica Creek Residual Total Field.grd", "EPSG:26910"), ("bhn_tmi_250m.grd", None)):
            path = SAMPLES / "gxpy" / name
            g = gs.read_grid(path)
            zmin, zmax = struct.unpack("<2f", path.read_bytes()[160:168])  # Oasis montaj's own statistics
            assert np.nanmin(g.data) == pytest.approx(zmin, abs=0.01) and np.nanmax(g.data) == pytest.approx(zmax, abs=0.01)
            assert g.crs == crs
        assert gs.read_grid(SAMPLES / "gxpy" / "bhn_tmi_250m.grd").crs_note == "AGD66 / Australian Map Grid zone 53"
