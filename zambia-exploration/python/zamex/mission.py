"""Drone follow-up survey plans for the top targets.

Survey geometry (lawnmower lines, battery sorties, geofence check) runs in
Rust (zamex-core); this module handles CRS conversion and writes:

* ``<target>_sortieNN.waypoints``: QGC WPL 110 mission files that open in
  QGroundControl and Mission Planner (ArduPilot / PX4)
* ``survey_plan.gpkg``: the sorties as lines, for review in QGIS
* ``mission_summary.csv``: line-km, sorties and flight time per target

These are PLANS. Nothing here connects to an aircraft. Live control comes in
stage 3 as a Rust ground-control binary using MAVLink.
"""

from __future__ import annotations

import itertools
import math

import geopandas as gpd
import pandas as pd
import shapely
from pyproj import Transformer
from shapely import affinity
from shapely.geometry import LineString, MultiPoint, box

from zamex import kernels
from zamex import licences as lic_mod
from zamex import progress
from zamex.config import Config
from zamex.model.targets import load_targets

MAV_FRAME_GLOBAL = 0
MAV_FRAME_GLOBAL_RELATIVE_ALT = 3
MAV_CMD_NAV_WAYPOINT = 16
MAV_CMD_NAV_RETURN_TO_LAUNCH = 20
MAV_CMD_NAV_TAKEOFF = 22

SAFETY_NOTE = """\
DRONE SURVEY PLANS: REVIEW BEFORE ANY FLIGHT

These files were generated automatically from a prospectivity model.
They have not been checked against terrain, obstacles, airspace or land access.

Before flying:
1. Open each .waypoints file in QGroundControl or Mission Planner and check every leg.
2. Altitudes are RELATIVE TO THE LAUNCH POINT, not to the ground below the drone.
   On sloping ground use your ground station's terrain-following option.
3. Confirm Zambian approvals are in place: ZCAA RPAS registration, remote pilot
   licence and letter of approval (Part 18), an RPAS operator certificate for
   commercial work, and Zambia Air Force airspace clearance.
4. Get landholder and traditional-authority consent, and keep visual line of
   sight unless you hold a BVLOS approval.
   When the project has its mining licences (licences: in the config), each survey
   covers only the part of the target inside them, and no survey line crosses
   ground outside them; the turns at the ends of the lines can still cross the
   boundary by up to the overshoot. Flights to and from the lines, and between two
   parts of a survey that the boundary separates, can cross other ground:
   m_outside_licence in mission_summary.csv says how far.
5. Change the home/launch point (zamex plan-missions --home LON,LAT) to a real,
   safe take-off site; the default is the target's centroid.

Flying with zamex-gcs (see the project README):
    zamex-gcs check --plan T001_sortie01.waypoints --fence T001_fence.csv
    zamex-gcs fly --connect <address> --plan T001_sortie01.waypoints --fence T001_fence.csv
It checks the plan, uploads and verifies it, runs preflight checks (including the
aircraft's own fence and battery failsafe) and asks you to type FLY before arming.
The RC transmitter always overrides it.
"""


def qgc_wpl(home_lonlat, waypoints_lonlat, altitude_m: float) -> str:
    """QGC WPL 110 text: home, take-off, survey waypoints, return-to-launch."""
    def row(seq, current, frame, cmd, lat, lon, alt):
        return "\t".join([str(seq), str(current), str(frame), str(cmd), "0", "0", "0", "0",
                          f"{lat:.8f}", f"{lon:.8f}", f"{alt:.2f}", "1"])

    hlon, hlat = home_lonlat
    lines = ["QGC WPL 110",
             row(0, 1, MAV_FRAME_GLOBAL, MAV_CMD_NAV_WAYPOINT, hlat, hlon, 0.0),
             row(1, 0, MAV_FRAME_GLOBAL_RELATIVE_ALT, MAV_CMD_NAV_TAKEOFF, hlat, hlon, altitude_m)]
    for i, (lon, lat) in enumerate(waypoints_lonlat, start=2):
        lines.append(row(i, 0, MAV_FRAME_GLOBAL_RELATIVE_ALT, MAV_CMD_NAV_WAYPOINT, lat, lon, altitude_m))
    lines.append(row(len(waypoints_lonlat) + 2, 0, MAV_FRAME_GLOBAL_RELATIVE_ALT,
                     MAV_CMD_NAV_RETURN_TO_LAUNCH, 0.0, 0.0, 0.0))
    return "\n".join(lines) + "\n"


def survey_cells(area, heading_deg: float, min_area_m2: float = 0.0) -> list:
    """Split ``area`` (a polygon or multipolygon, holes allowed) into pieces that every flight line at
    ``heading_deg`` crosses only once, so the lines planned in each piece never cross ground outside ``area``
    (a boustrophedon decomposition). Pieces smaller than ``min_area_m2`` are dropped."""
    if area.is_empty:
        return []
    alpha = 90.0 - heading_deg  # the flight direction, in degrees anticlockwise from east
    origin = area.centroid
    rot = affinity.rotate(area, -alpha, origin=origin)  # flight lines now run along x, stacked in y
    cells: list[list] = []
    for poly in (g for g in getattr(rot, "geoms", [rot]) if g.geom_type == "Polygon" and g.area > 0):
        ys: list[float] = []  # slab edges at every vertex; vertices within a micrometre share one
        for y in sorted(y for ring in (poly.exterior, *poly.interiors) for _, y in ring.coords):
            if not ys or y - ys[-1] > 1e-6:
                ys.append(y)
        x0, _, x1, _ = poly.bounds
        below: list[tuple[int, object]] = []  # (cell, piece) in the slab underneath
        for y0, y1 in itertools.pairwise(ys):
            slab = poly.intersection(box(x0 - 1, y0, x1 + 1, y1))
            pieces = [g for g in getattr(slab, "geoms", [slab]) if g.geom_type == "Polygon" and g.area > 0]
            touch = {(i, j) for i, (_, b) in enumerate(below) for j, pc in enumerate(pieces)
                     if b.buffer(1e-3).intersection(pc).area > 1e-6}
            now = []
            for j, pc in enumerate(pieces):
                under = [i for i, jj in touch if jj == j]
                if len(under) == 1 and sum(1 for i, _ in touch if i == under[0]) == 1:
                    cell = below[under[0]][0]  # one piece below, which touches only this one: same cell
                    cells[cell].append(pc)
                else:
                    cell = len(cells)
                    cells.append([pc])
                now.append((cell, pc))
            below = now
    out = []
    for parts in cells:
        joined = shapely.union_all(parts)
        if joined.geom_type != "Polygon":  # rounding left hairline gaps between the slabs: close them
            joined = shapely.union_all([pc.buffer(1e-6, join_style="mitre") for pc in parts]).buffer(
                -1e-6, join_style="mitre")
        cell = affinity.rotate(joined, alpha, origin=origin)
        if cell.geom_type == "Polygon" and cell.area >= min_area_m2:
            out.append(cell)
    return out


def plan_missions(cfg: Config, home_lonlat: tuple[float, float] | None = None,
                  target_ids: list[str] | None = None) -> pd.DataFrame:
    s = cfg.survey
    if s.altitude_agl_m > s.max_altitude_m:
        raise ValueError(f"altitude {s.altitude_agl_m} m is above the {s.max_altitude_m} m ceiling in the config")
    lic = lic_mod.load(cfg) if s.stay_in_licence else None
    whole = lic_mod.union(lic)
    targets = load_targets(cfg.path("outputs") / "targets.gpkg", target_ids, s.max_targets, s.prefer_new_targets,
                           licences=lic)

    out_dir = cfg.path("missions")
    out_dir.mkdir(parents=True, exist_ok=True)
    for pattern in ("*.waypoints", "*_fence.csv"):
        for old in out_dir.glob(pattern):
            old.unlink()

    crs = targets.crs
    to_wgs = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    from_wgs = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    # Planning fence: the study area plus the planned margin, overshoot and one line spacing; with licences,
    # the licences plus room to turn. Any waypoint outside it means a planning error.
    if whole is None:
        slack = s.target_margin_m + s.overshoot_m + s.line_spacing_m
        fence = box(*cfg.grid().bounds).buffer(slack, join_style="mitre")
    else:
        fence = whole.buffer(s.overshoot_m + s.line_spacing_m, join_style="mitre")

    summary, sortie_lines = [], []
    for k, t in enumerate(targets.itertuples()):
        progress.advance(k, len(targets), "targets planned")
        area = t.geometry.buffer(s.target_margin_m)
        if area.geom_type != "Polygon":
            area = area.convex_hull
        if whole is not None and area.difference(whole).area > 1e-6 * area.area:
            # Cut by the licence boundary: survey only the ground inside, in pieces each flight line crosses
            # once, so no line runs across a notch or a hole (ground someone else holds).
            area = area.intersection(whole)
            cells = survey_cells(area.simplify(cfg.resolution_m / 2), s.heading_deg,
                                 0.1 * s.line_spacing_m ** 2)
        else:
            cells = [area.simplify(cfg.resolution_m / 2)]
        plans = [kernels.plan_lawnmower(list(c.exterior.coords), s.line_spacing_m, s.heading_deg, s.overshoot_m)
                 for c in cells]
        plan = {"waypoints": [w for p in plans for w in p["waypoints"]],
                "n_lines": sum(p["n_lines"] for p in plans),
                "line_length_m": sum(p["line_length_m"] for p in plans)}
        if not plan["waypoints"]:
            continue
        if home_lonlat:
            home = from_wgs.transform(*home_lonlat)
        elif whole is None:
            home = (t.geometry.centroid.x, t.geometry.centroid.y)
        else:  # launch from inside the licences
            c = area.centroid if area.contains(area.centroid) else area.representative_point()
            home = (c.x, c.y)
        sorties = kernels.split_sorties(plan["waypoints"], home, s.max_sortie_m)
        if fence.geom_type == "Polygon" and not fence.interiors:
            outside = int((~kernels.points_in_polygon(plan["waypoints"], list(fence.exterior.coords))).sum())
        else:  # licences in several pieces, or with holes
            wx, wy = zip(*plan["waypoints"]) if plan["waypoints"] else ((), ())
            outside = int((~lic_mod.inside(wx, wy, fence)).sum())
        home_ll = to_wgs.transform(*home)
        max_range = max(math.hypot(x - home[0], y - home[1]) for x, y in plan["waypoints"])

        # Per-target polygon geofence for zamex-gcs: everything flown plus a margin.
        fence_poly = MultiPoint([home, *plan["waypoints"]]).convex_hull.buffer(s.fence_margin_m, quad_segs=2)
        fence_file = f"{t.target_id}_fence.csv"
        pd.DataFrame([to_wgs.transform(x, y) for x, y in fence_poly.exterior.coords[:-1]],
                     columns=["lon", "lat"]).round(8).to_csv(out_dir / fence_file, index=False)

        total_m, over_m = 0.0, 0.0
        for k, sortie in enumerate(sorties, start=1):
            length = kernels.sortie_length(sortie, home)
            total_m += length
            fname = f"{t.target_id}_sortie{k:02d}.waypoints"
            (out_dir / fname).write_text(qgc_wpl(home_ll, [to_wgs.transform(x, y) for x, y in sortie], s.altitude_agl_m))
            sortie_lines.append({
                "target_id": t.target_id, "sortie": k, "length_km": length / 1000,
                "minutes": length / s.speed_mps / 60, "file": fname,
                "geometry": LineString([home, *sortie, home]),
            })
            if whole is not None:  # flown over ground outside the licences, beyond the room to turn
                over_m += sortie_lines[-1]["geometry"].difference(fence).length
        summary.append({
            "target_id": t.target_id, "status": t.status, "area_km2": round(t.area_km2, 3),
            "n_lines": plan["n_lines"], "line_km": round(plan["line_length_m"] / 1000, 2),
            "sorties": len(sorties), "total_km": round(total_m / 1000, 2),
            "flight_minutes": round(total_m / s.speed_mps / 60, 1),
            "waypoints_outside_area": outside,
            "max_range_m": round(max_range), "within_line_of_sight": max_range <= s.max_range_m,
            "fence_file": fence_file,
            "home_lon": round(home_ll[0], 6), "home_lat": round(home_ll[1], 6),
            **({"licence": t.licence, "in_licence_pct": t.in_licence_pct, "m_outside_licence": round(over_m)}
               if lic is not None else {}),
        })

    gpkg = out_dir / "survey_plan.gpkg"
    gpkg.unlink(missing_ok=True)
    gpd.GeoDataFrame(sortie_lines, geometry="geometry", crs=crs).to_file(gpkg, layer="sorties", driver="GPKG")
    table = pd.DataFrame(summary)
    table.to_csv(out_dir / "mission_summary.csv", index=False)
    (out_dir / "README.txt").write_text(SAFETY_NOTE)
    table.attrs["notes"] = lic_mod.expiry_notes(lic)
    return table
