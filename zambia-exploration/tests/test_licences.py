"""Mining licences: corner coordinates as on a Zambian licence, boundary files, and plans that stay inside."""

import datetime as dt
import math

import geopandas as gpd
import numpy as np
import pytest
from pyproj import Geod
from shapely.geometry import Polygon, box

from zamex import licences as L
from zamex.config import Config

SQUARE = [(27.85, -12.41), (27.90, -12.41), (27.90, -12.45), (27.85, -12.45)]  # 12°24'36"S 27°51'00"E ...


@pytest.mark.parametrize("text", [
    ("Corner Latitude Longitude\n1 12°24'36\"S 27°51'00\"E\n2 12°24'36\"S 27°54'00\"E\n3 12°27'00\"S 27°54'00\"E\n"
     "4 12°27'00\"S 27°51'00\"E\n"),
    "S 12 24 36  E 27 51 00\nS 12 24 36 E 27 54 00\nS 12 27 00 E 27 54 00\nS 12 27 0 E 27 51 0",
    "12-24-36 S, 27-51-00 E\n12-24-36 S, 27-54-00 E\n12-27-00 S, 27-54-00 E\n12-27-00 S, 27-51-00 E",
    "lat,lon\n-12.41,27.85\n-12.41,27.90\n-12.45,27.90\n-12.45,27.85\n-12.41,27.85\n",  # ring closed: fine
    "27.85 12.41\n27.90 12.41\n27.90 12.45\n27.85 12.45",  # longitude first, no signs: told apart by range
    "12 24.6 S 27 51.0 E\n12 24.6 S 27 54.0 E\n12 27.0 S 27 54.0 E\n12 27.0 S 27 51.0 E",  # degrees, minutes
    "-12,41 27,85\n-12,41 27,90\n-12,45 27,90\n-12,45 27,85",  # decimal commas
    "1  -12.41 27.85\n2  -12.41 27.90\n3  -12.45 27.90\n4  -12.45 27.85",  # numbered corners
])
def test_corner_lists_in_the_ways_licences_write_them(text):
    points, kind = L.parse_corners(text)
    assert kind == "degrees"
    assert np.allclose(points, SQUARE, atol=1e-9)
    assert L.off_grid(points) == []


def test_map_coordinates_need_their_projection():
    text = "E 595000 N 8628000\n600000 8628000\n8624000 600000\n595000 8624000"  # one pair reversed
    points, kind = L.parse_corners(text)
    assert kind == "map" and points[2] == (600000, 8624000)
    with pytest.raises(L.LicenceError, match="say which projection"):
        L.from_corners(text)
    with pytest.raises(L.LicenceError, match="say which projection"):
        L.from_corners(text, crs="EPSG:4209")
    gdf, _ = L.from_corners(text, crs="EPSG:20935", licence="X")
    assert gdf.crs == "EPSG:20935" and math.isclose(gdf.geometry.iloc[0].area, 5000 * 4000)


@pytest.mark.parametrize("text, message", [
    ("12 24 36 S 27 51 00 E\n12 24 36 S 27 54 00 E", "at least 3 corners"),
    ("12 24 70 S 27 51 00 E\n12 24 36 S 27 54 00 E\n12 27 00 S 27 54 00 E", "below 60"),
    ("12 24 36 S 27 51 00\n12 24 36 S 27 54 00 E\n12 27 00 S 27 54 00 E", "both coordinates"),
    ("1 2 3 4 5", "one latitude"),
    ("12 S 27 E\n12 S 28 E\n13 S 27 E\n13 S 28 E", "crosses itself"),
    ("-12.41 27.85\n-12.41 27.90\n595000 8628000", "mix of degrees and map"),
])
def test_bad_corner_lists_are_explained(text, message):
    with pytest.raises(L.LicenceError, match=message):
        L.from_corners(text, licence="X")


def test_licence_from_corners_on_arc_1950():
    text = "\n".join(f"{-lat} {lon}" for lon, lat in SQUARE)
    gdf, notes = L.from_corners(text, licence=" 22270-HQ-LEL ", holder="Kafue Minerals", type=L.TYPES[0],
                                expires="31/03/2028")
    assert gdf.crs == L.ARC_1950 and gdf.at[0, "licence"] == "22270-HQ-LEL" and gdf.at[0, "expires"] == "2028-03-31"
    assert "on the 6-second cadastre grid" in notes[0] and "Arc 1950" in notes[1]
    d = L.describe(gdf, today=dt.date(2027, 3, 31)).iloc[0]
    # 3' x 2.4' = 30 x 24 cadastre units of 6"; about 3.3 ha each in Zambia (the Act's "3.34")
    assert d["cadastre_units"] == 720 and 2390 < d["area_ha"] < 2420 and d["days_left"] == 366
    assert round(L.cadastre_unit_ha(-12.43), 2) == 3.34
    # the same numbers read as WGS 84 land about 150 m away: the datum matters
    wgs, _ = L.from_corners(text, crs=L.WGS_84, licence="X")
    a, b = (g.to_crs(L.WGS_84).geometry.iloc[0].exterior.coords[0] for g in (gdf, wgs))
    assert 100 < Geod(ellps="WGS84").inv(a[0], a[1], b[0], b[1])[2] < 250
    with pytest.raises(L.LicenceError, match="map projection"):
        L.from_corners(text, crs="EPSG:20935")


def test_corners_off_the_cadastre_grid_are_flagged():
    _, notes = L.from_corners("-12.41 27.85\n-12.41 27.90\n-12.4512 27.90\n-12.45 27.85", licence="X")
    assert notes[0].startswith("corner 3 not on the 6-second cadastre grid")


def test_boundary_files_with_other_column_names(tmp_path):
    polys = [box(27.85, -12.45, 27.90, -12.41), box(27.70, -12.60, 27.75, -12.55)]
    src = gpd.GeoDataFrame({"LICENSE_NO": ["A-1", None], "Holder": ["Co A", "Co B"], "EXPIRY_DATE": ["2030-01-01", None],
                            "area": [1.0, 2.0]}, geometry=polys, crs="EPSG:4326")
    src.to_file(tmp_path / "lic.shp")  # names cut to 10 characters: EXPIRY_DAT
    got = L.read_file(tmp_path / "lic.shp")
    assert got["licence"].tolist() == ["A-1", "lic 1"] and got["holder"].tolist() == ["Co A", "Co B"]
    assert got["expires"].tolist() == ["2030-01-01", ""] and list(got.columns) == L.COLUMNS
    assert L.read_file(tmp_path / "lic.shp", field="Holder")["licence"].tolist() == ["Co A", "Co B"]
    with pytest.raises(L.LicenceError, match="no column 'nope'"):
        L.read_file(tmp_path / "lic.shp", field="nope")
    gpd.GeoDataFrame({"n": [1]}, geometry=[polys[0]]).to_file(tmp_path / "nocrs.geojson", driver="GeoJSON")
    for f in tmp_path.glob("nocrs*"):
        if f.suffix == ".prj":
            f.unlink()
    pts = gpd.GeoDataFrame({"n": [1]}, geometry=gpd.points_from_xy([27.8], [-12.4]), crs="EPSG:4326")
    pts.to_file(tmp_path / "points.gpkg")
    with pytest.raises(L.LicenceError, match="areas, not points"):
        L.read_file(tmp_path / "points.gpkg")


def test_targets_inside_partly_inside_and_outside():
    lic = gpd.GeoDataFrame({"licence": ["A", "B"], "holder": "", "type": "", "expires": ""},
                           geometry=[box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000)], crs="EPSG:32735")
    targets = gpd.GeoDataFrame({"target_id": ["T001", "T002", "T003", "T004"]}, geometry=[
        box(100, 100, 200, 200), box(900, 100, 1100, 200), box(1900, 900, 2100, 1100), box(5000, 5000, 5100, 5100)],
        crs="EPSG:32735")
    cover = L.target_cover(targets, lic).set_index("target_id")
    assert cover.loc["T001", "licence"] == "A" and cover.loc["T001", "in_licence_pct"] == 100
    assert cover.loc["T002", "licence"] in ("A, B", "B, A") and cover.loc["T002", "in_licence_pct"] == 100
    assert cover.loc["T003", "in_licence_pct"] == 25 and cover.loc["T004", "licence"] == ""
    words = [L.status(r.licence, r.in_licence_pct) for r in cover.itertuples()]
    assert words[0] == "inside A" and words[2] == "25% inside B" and words[3] == "outside your licences"
    assert [L.status("A", p, short=True) for p in (100, 25, 0)] == ["A", "25% in A", "outside"]
    got = L.annotate(targets, lic)
    assert {"licence", "in_licence_pct"} <= set(got.columns)
    assert "licence" not in L.annotate(got, None).columns  # no licences: no columns
    whole = L.union(lic)
    assert L.inside(np.array([500, 2000, 2500]), np.array([500, 1000, 500]), whole).tolist() == [True, True, False]


def test_expiry_warnings():
    lic = gpd.GeoDataFrame({"licence": ["A", "B", "C", "D"], "holder": "", "type": "",
                            "expires": ["2026-01-01", "2026-03-01", "2027-01-01", ""]},
                           geometry=[box(27.8, -12.5, 27.9, -12.4)] * 4, crs="EPSG:4326")
    notes = L.expiry_notes(lic, today=dt.date(2026, 2, 1))
    assert len(notes) == 2 and "A expired on 2026-01-01" in notes[0] and "B expires on 2026-03-01 (28 days)" in notes[1]
    assert L.expiry_notes(None) == []


def _project(tmp_path, extra: str = "") -> Config:
    cfg_file = tmp_path / "config" / "p.yaml"
    cfg_file.parent.mkdir(parents=True)
    cfg_file.write_text("# my notes stay\nroot: ..\narea:\n  crs: EPSG:32735\n  bbox_wgs84: [27.6, -12.7, 28.0, -12.3]\n"
                        "  resolution_m: 500\n" + extra)
    return Config.load(cfg_file)


def test_save_and_remove_keep_the_config_and_hub_in_step(tmp_path):
    from zamex.hub import Hub

    cfg = _project(tmp_path)
    a, _ = L.from_corners("-12.41 27.85\n-12.41 27.90\n-12.45 27.90\n-12.45 27.85", licence="A")
    L.save(cfg, a)
    text = cfg.source.read_text()
    assert text.startswith("# my notes stay") and "licences:\n  path: data/raw/licences/licences.gpkg" in text
    assert Config.load(cfg.source).licences.path == L.PROJECT_FILE
    b, _ = L.from_corners("-12.50 27.70\n-12.50 27.75\n-12.55 27.75\n-12.55 27.70", licence="B", expires="2030-06-30")
    assert L.save(cfg, b)["licence"].tolist() == ["A", "B"]
    a2, _ = L.from_corners("-12.40 27.85\n-12.40 27.95\n-12.45 27.95\n-12.45 27.85", licence="A")
    saved = L.save(cfg, a2)  # same number: replaced, not doubled
    assert sorted(saved["licence"]) == ["A", "B"]
    assert text.count("licences:") == cfg.source.read_text().count("licences:")  # not appended twice
    lic = L.load(Config.load(cfg.source))
    assert lic.crs == "EPSG:32735" and sorted(lic["licence"]) == ["A", "B"]
    assert "2 licences" in Hub(cfg).catalog().set_index("name").loc["licences", "summary"]
    assert L.remove(cfg, ["A"])["licence"].tolist() == ["B"]
    with pytest.raises(L.LicenceError, match="no licence A"):
        L.remove(cfg, ["A"])
    assert len(L.remove(cfg, ["B"])) == 0 and L.load(cfg) is None


def test_a_licence_file_the_user_made_is_not_rewritten(tmp_path):
    own = tmp_path / "theirs.gpkg"
    gpd.GeoDataFrame({"LIC": ["X"], "notes": ["keep me"]}, geometry=[box(27.8, -12.5, 27.9, -12.4)],
                     crs="EPSG:4326").to_file(own)
    cfg = _project(tmp_path, f"licences:\n  path: {own}\n  field: LIC\n")
    assert L.load(cfg)["licence"].tolist() == ["X"]
    new, _ = L.from_corners("-12.41 27.85\n-12.41 27.90\n-12.45 27.90", licence="Y")
    with pytest.raises(L.LicenceError, match="a file zamex didn't make"):
        L.save(cfg, new)
    assert gpd.read_file(own)["notes"].tolist() == ["keep me"]


# ---- plans on the demo -----------------------------------------------------------------------------------
@pytest.fixture
def trained(small_demo_cfg):
    from zamex.demo.synthetic import DEMO_LICENCE, generate
    from zamex.pipeline import run_all

    cfg = small_demo_cfg
    assert generate(cfg, seed=3)["licence"] == DEMO_LICENCE
    result = run_all(cfg)
    assert result["ingest"]["licences"] == 1
    return cfg, result


def _cut_out_best_target(cfg):
    """Cut the best target out of the demo licence (a hole, as when a neighbour holds that ground): the small
    test demo has no target in the north-east corner the licence leaves out."""
    targets = gpd.read_file(cfg.path("outputs") / "targets.gpkg", layer="targets")
    best = targets.sort_values("rank").iloc[0]
    whole = L.union(L.load(cfg))
    holed = gpd.GeoDataFrame({"licence": ["DEMO-HQ-LEL"], "holder": [""], "type": [""], "expires": [""]},
                             geometry=[whole.difference(best.geometry.buffer(400))], crs=cfg.crs)
    L.save(cfg, holed, replace=True)
    return best


def test_demo_plans_stay_inside_the_licence(trained):
    from zamex.field.design import plan_soil_sampling
    from zamex.mission import plan_missions
    from zamex.model.targets import load_targets

    cfg, result = trained
    lic = L.load(cfg)
    whole = L.union(lic)
    assert lic["licence"].tolist() == ["DEMO-HQ-LEL"] and L.off_grid(
        list(lic.to_crs(L.ARC_1950).geometry.iloc[0].exterior.coords)) == []
    assert (result["missions"]["in_licence_pct"] > 0).all()  # run_all planned targets with ground inside
    best = _cut_out_best_target(cfg)
    every = gpd.read_file(cfg.path("outputs") / "targets.gpkg", layer="targets")
    lic = L.load(cfg)
    whole = L.union(lic)
    every = L.annotate(every, lic)
    assert len(load_targets(cfg.path("outputs") / "targets.gpkg", max_targets=1000, licences=lic)) == \
        int((every["in_licence_pct"] > 0).sum())  # picked automatically: only targets with ground inside
    outside = every[every["in_licence_pct"] <= 0]["target_id"].tolist()
    assert outside[0] == best["target_id"]

    missions = plan_missions(cfg)
    assert {"licence", "in_licence_pct"} <= set(missions.columns) and (missions["in_licence_pct"] > 0).all()
    assert best["target_id"] not in set(missions["target_id"])
    assert (missions["waypoints_outside_area"] == 0).all()
    sorties = gpd.read_file(cfg.path("missions") / "survey_plan.gpkg", layer="sorties")
    turns = whole.buffer(cfg.survey.overshoot_m + cfg.survey.line_spacing_m, join_style="mitre")
    over = sorties.assign(m=[g.difference(turns).length for g in sorties.geometry]).groupby("target_id")["m"].sum()
    for r in missions.itertuples():  # what is flown over other ground (beyond the room to turn) is reported
        assert abs(r.m_outside_licence - over.get(r.target_id, 0.0)) <= 1
    with pytest.raises(ValueError, match=f"{outside[0]} is outside your licences"):
        plan_missions(cfg, target_ids=[outside[0]])
    cfg.survey.stay_in_licence = False
    assert "licence" not in plan_missions(cfg, target_ids=[outside[0]]).columns

    plan = plan_soil_sampling(cfg, write=False)
    sites = plan["planned"]
    assert L.inside(sites["x"].to_numpy(), sites["y"].to_numpy(), whole).all()
    assert plan["background"] > 0 and plan["licence_notes"] == []
    part = every[(every["in_licence_pct"] > 0) & (every["in_licence_pct"] < 99.95)]["target_id"].tolist()
    if part:  # a target the boundary cuts: its sites outside are left out, and counted
        cut = plan_soil_sampling(cfg, target_ids=part[:1], write=False)
        assert cut["outside_licence"] > 0
    cfg.field.stay_in_licence = False
    free = plan_soil_sampling(cfg, target_ids=[outside[0]], write=False)
    assert free["outside_licence"] == 0 and not L.inside(free["planned"]["x"].to_numpy(),
                                                       free["planned"]["y"].to_numpy(), whole).all()


def test_cli_and_report(trained, tmp_path, capsys):
    import shutil

    from zamex import cli
    from zamex.report import target_report

    cfg, _ = trained
    best = _cut_out_best_target(cfg)
    cfg_file = tmp_path / "config" / "demo.yaml"  # a config file of its own to add licences to
    cfg_file.parent.mkdir(exist_ok=True)
    shutil.copy(cfg.source, cfg_file)
    text = cfg_file.read_text().replace("root: ..", f"root: {cfg.root}")
    cfg_file.write_text(text)
    corners = tmp_path / "corners.txt"
    corners.write_text("1 12°40'00\"S 27°38'00\"E\n2 12°40'00\"S 27°40'00\"E\n3 12°41'00\"S 27°40'00\"E\n"
                       "4 12°41'00\"S 27°38'00\"E\n")
    cli.main(["licence-add", "-c", str(cfg_file), "--corners", str(corners), "--licence", "11111-HQ-SEL",
              "--type", "Small-scale exploration licence", "--expires", str(dt.date.today() + dt.timedelta(days=30))])
    out = capsys.readouterr().out
    assert "all corners on the 6-second cadastre grid" in out and "the project has 2 licences" in out
    assert "11111-HQ-SEL" in out and "expires on" in out and "WARNING" in out
    assert "Targets:" in out and "outside your licences" in out
    with pytest.raises(SystemExit, match="give the licence number"):
        cli.main(["licence-add", "-c", str(cfg_file), "--corners", str(corners)])
    cli.main(["licence-remove", "-c", str(cfg_file), "11111-HQ-SEL"])
    assert "1 licence left" in capsys.readouterr().out
    cli.main(["licences", "-c", str(cfg_file)])
    assert "DEMO-HQ-LEL" in capsys.readouterr().out

    c = Config.load(cfg_file)
    out_id = best["target_id"]
    pdf = target_report(c, out_id, tmp_path / "reports")
    assert pdf.exists() and pdf.stat().st_size > 10_000
    from zamex.report import _steps

    steps = _steps(out_id, {"plans": [], "checks_ok": None, "flown": []}, {"planned": 0, "collected": 0,
                                                                         "anomalies": None, "alerts": []}, 0.0)
    assert steps[0].startswith(f"{out_id} is outside your licences")


@pytest.mark.parametrize("heading", [0, 17.3, 45, 90, 135])
def test_survey_pieces_keep_every_line_off_ground_outside(heading):
    """The drone survey of a target the licence boundary cuts: split into pieces each flight line crosses once,
    so no line runs across a notch, round an L, or over a hole (ground someone else holds)."""
    from shapely.geometry import LineString, Point

    from zamex import kernels
    from zamex.mission import survey_cells

    notch = box(-200, 1000, 1500, 3000).intersection(box(0, 0, 4000, 4000).difference(box(0, 1700, 600, 2300)))
    ell = Polygon([(0, 0), (3000, 0), (3000, 1000), (1000, 1000), (1000, 3000), (0, 3000)])
    hole = box(0, 0, 2000, 2000).difference(box(800, 800, 1200, 1200))
    apart = box(0, 0, 500, 500).union(box(800, 0, 1300, 500))
    round_cut = Point(0, 0).buffer(800).intersection(box(-1000, -1000, 300, 1000))
    for area in (notch, ell, hole, apart, round_cut, box(0, 0, 1000, 1000)):
        cells = survey_cells(area, heading, 0.1 * 50 ** 2)
        assert math.isclose(gpd.GeoSeries(cells).union_all().area, area.area, rel_tol=1e-6)  # all of it surveyed
        for cell in cells:
            w = kernels.plan_lawnmower(list(cell.exterior.coords), 50, heading, 100)["waypoints"]
            for a, b in zip(w[0::2], w[1::2]):  # each survey line: inside, apart from the overshoot at its ends
                assert LineString([a, b]).difference(area.buffer(100.001)).length < 1e-6


def test_corner_lines_with_notes_heights_or_wrong_hemispheres():
    for text in ("12 24 36 S 27 51 00 E (BP1)\n12 24 36 S 27 54 00 E (BP2)\n12 27 00 S 27 54 00 E (BP3)",
                 "12 24 36 S 27 51 00 E 1250 m\n12 24 36 S 27 54 00 E 1260 m\n12 27 00 S 27 54 00 E 1270 m",
                 "1 S 12 24 36 E 27 51 00 1250\n2 S 12 24 36 E 27 54 00 1250\n3 S 12 27 00 E 27 54 00 1250"):
        assert np.allclose(L.parse_corners(text)[0], SQUARE[:3])
    for text, message in (("S 12 24 36 27 51 00 E", "each coordinate needs"),
                          ("12 24 36 N 27 51 00 E", "not in Zambia"), ("12 24 36 S 27 51 00 W", "not in Zambia"),
                          ("12 24 36 S 1 0 0 E", "not in Zambia")):
        with pytest.raises(L.LicenceError, match=message):
            L.parse_corners(text + "\n12 24 36 S 27 54 00 E\n12 27 00 S 27 54 00 E")


def test_dates_are_day_first_unless_iso():
    assert [L._date_text(d) for d in ("05/06/2027", "2027-06-05", "31/12/2027", "5 June 2027", "", None)] == \
        ["2027-06-05", "2027-06-05", "2027-12-31", "2027-06-05", "", ""]
    with pytest.raises(L.LicenceError, match="not a date"):
        L._date_text("soon")


def test_kml_heights_and_unnamed_licences(tmp_path):
    from shapely.geometry import Polygon as P

    from zamex.app.mapview import _path

    three_d = P([(27.85, -12.41, 0), (27.90, -12.41, 0), (27.90, -12.45, 0), (27.85, -12.45, 0)])
    for name in ("block_a", "block_b"):
        gpd.GeoDataFrame({"note": ["x"]}, geometry=[three_d], crs="EPSG:4326").to_file(tmp_path / f"{name}.geojson")
    a = L.read_file(tmp_path / "block_a.geojson")
    assert not a.geometry.iloc[0].has_z and a["licence"].tolist() == ["block_a 1"]
    assert L.read_file(tmp_path / "block_b.geojson")["licence"].tolist() == ["block_b 1"]  # not "licence 1" twice
    assert not _path(a.geometry.iloc[0]).isEmpty() and not _path(three_d).isEmpty()  # the map draws either


def test_the_config_decides_which_licences_count(tmp_path):
    cfg = _project(tmp_path)
    a, _ = L.from_corners("-12.41 27.85\n-12.41 27.90\n-12.45 27.90\n-12.45 27.85", licence="A")
    L.save(cfg, a)
    gone = Config.load(cfg.source)
    gone.resolve(gone.licences.path).unlink()  # the file it names is missing: an error, not "no licences"
    with pytest.raises(FileNotFoundError, match="remove licences: to plan without"):
        L.load(gone)
    text = cfg.source.read_text()
    cfg.source.write_text(text[:text.index("\n# Mining licences")] + "\n")
    assert L.load(Config.load(cfg.source)) is None  # taken out of the config: the hub's old copy doesn't count
    cfg.source.write_text(cfg.source.read_text() + "licences:\n")
    with pytest.raises(L.LicenceError, match="is empty"):
        L.save(Config.load(cfg.source), a)


def test_polygon_orientation_and_holes_are_handled():
    ring = [(27.85, -12.41), (27.85, -12.45), (27.90, -12.45), (27.90, -12.41)]  # clockwise or not: same licence
    text = "\n".join(f"{lat} {lon}" for lon, lat in ring)
    gdf, _ = L.from_corners(text, licence="X")
    assert Polygon(gdf.geometry.iloc[0].exterior).is_valid and gdf.geometry.iloc[0].area > 0
