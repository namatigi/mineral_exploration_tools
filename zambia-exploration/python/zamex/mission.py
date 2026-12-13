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

import math

import geopandas as gpd
import pandas as pd
from pyproj import Transformer
from shapely.geometry import LineString, MultiPoint, box

from zamex import kernels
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


def plan_missions(cfg: Config, home_lonlat: tuple[float, float] | None = None,
                  target_ids: list[str] | None = None) -> pd.DataFrame:
    s = cfg.survey
    if s.altitude_agl_m > s.max_altitude_m:
        raise ValueError(f"altitude {s.altitude_agl_m} m is above the {s.max_altitude_m} m ceiling in the config")
    targets = load_targets(cfg.path("outputs") / "targets.gpkg", target_ids, s.max_targets, s.prefer_new_targets)

    out_dir = cfg.path("missions")
    out_dir.mkdir(parents=True, exist_ok=True)
    for pattern in ("*.waypoints", "*_fence.csv"):
        for old in out_dir.glob(pattern):
            old.unlink()

    crs = targets.crs
    to_wgs = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    from_wgs = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    # Geofence: the study area plus the planned margin, overshoot and one line
    # spacing. Any waypoint outside it means a planning error. Swap in the
    # exploration-licence boundary when it is in the hub.
    slack = s.target_margin_m + s.overshoot_m + s.line_spacing_m
    fence = list(box(*cfg.grid().bounds).buffer(slack, join_style="mitre").exterior.coords)

    summary, sortie_lines = [], []
    for k, t in enumerate(targets.itertuples()):
        progress.advance(k, len(targets), "targets planned")
        area = t.geometry.buffer(s.target_margin_m)
        if area.geom_type != "Polygon":
            area = area.convex_hull
        area = area.simplify(cfg.resolution_m / 2)
        plan = kernels.plan_lawnmower(list(area.exterior.coords), s.line_spacing_m, s.heading_deg, s.overshoot_m)
        home = from_wgs.transform(*home_lonlat) if home_lonlat else (t.geometry.centroid.x, t.geometry.centroid.y)
        sorties = kernels.split_sorties(plan["waypoints"], home, s.max_sortie_m)
        outside = int((~kernels.points_in_polygon(plan["waypoints"], fence)).sum())
        home_ll = to_wgs.transform(*home)
        max_range = max(math.hypot(x - home[0], y - home[1]) for x, y in plan["waypoints"])

        # Per-target polygon geofence for zamex-gcs: everything flown plus a margin.
        fence_poly = MultiPoint([home, *plan["waypoints"]]).convex_hull.buffer(s.fence_margin_m, quad_segs=2)
        fence_file = f"{t.target_id}_fence.csv"
        pd.DataFrame([to_wgs.transform(x, y) for x, y in fence_poly.exterior.coords[:-1]],
                     columns=["lon", "lat"]).round(8).to_csv(out_dir / fence_file, index=False)

        total_m = 0.0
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
        summary.append({
            "target_id": t.target_id, "status": t.status, "area_km2": round(t.area_km2, 3),
            "n_lines": plan["n_lines"], "line_km": round(plan["line_length_m"] / 1000, 2),
            "sorties": len(sorties), "total_km": round(total_m / 1000, 2),
            "flight_minutes": round(total_m / s.speed_mps / 60, 1),
            "waypoints_outside_area": outside,
            "max_range_m": round(max_range), "within_line_of_sight": max_range <= s.max_range_m,
            "fence_file": fence_file,
            "home_lon": round(home_ll[0], 6), "home_lat": round(home_ll[1], 6),
        })

    gpkg = out_dir / "survey_plan.gpkg"
    gpkg.unlink(missing_ok=True)
    gpd.GeoDataFrame(sortie_lines, geometry="geometry", crs=crs).to_file(gpkg, layer="sorties", driver="GPKG")
    table = pd.DataFrame(summary)
    table.to_csv(out_dir / "mission_summary.csv", index=False)
    (out_dir / "README.txt").write_text(SAFETY_NOTE)
    return table
