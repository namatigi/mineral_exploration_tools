//! Flight plans: read QGC WPL 110 mission files (as written by `zamex
//! plan-missions`, QGroundControl or Mission Planner) and geofence CSVs, and
//! check them against safety limits BEFORE anything is sent to an aircraft.

use std::fmt;

use crate::geo::{haversine_m, LocalFrame};

pub const CMD_WAYPOINT: u16 = 16;
pub const CMD_RTL: u16 = 20;
pub const CMD_LAND: u16 = 21;
pub const CMD_TAKEOFF: u16 = 22;
pub const CMD_CHANGE_SPEED: u16 = 178;
pub const CMD_CAM_TRIGG_DIST: u16 = 206;

/// Commands this tool will upload. Anything else is rejected, so an edited or
/// foreign file cannot smuggle in unexpected behaviour.
pub const ALLOWED_COMMANDS: [u16; 6] =
    [CMD_WAYPOINT, CMD_RTL, CMD_LAND, CMD_TAKEOFF, CMD_CHANGE_SPEED, CMD_CAM_TRIGG_DIST];

pub const FRAME_GLOBAL: u8 = 0; // altitude above mean sea level (home row only)
pub const FRAME_RELATIVE_ALT: u8 = 3; // altitude above home
pub const FRAME_TERRAIN_ALT: u8 = 10; // altitude above terrain (ArduPilot terrain data)

#[derive(Debug, Clone, PartialEq)]
pub struct PlanError(pub String);

impl fmt::Display for PlanError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl std::error::Error for PlanError {}

/// One row of a QGC WPL 110 file.
#[derive(Debug, Clone, PartialEq)]
pub struct WplItem {
    pub seq: u16,
    pub current: bool,
    pub frame: u8,
    pub command: u16,
    pub params: [f32; 4],
    pub lat: f64,
    pub lon: f64,
    pub alt: f32,
    pub autocontinue: bool,
}

impl WplItem {
    /// True for items that move the aircraft to a coordinate.
    pub fn is_positional(&self) -> bool {
        matches!(self.command, CMD_WAYPOINT | CMD_TAKEOFF | CMD_LAND) && !(self.lat == 0.0 && self.lon == 0.0)
    }
}

/// A mission. By QGC convention item 0 is the home / launch point.
#[derive(Debug, Clone, PartialEq)]
pub struct Plan {
    pub items: Vec<WplItem>,
}

impl Plan {
    pub fn home(&self) -> (f64, f64) {
        (self.items[0].lat, self.items[0].lon)
    }

    /// Positional items after home: (seq, lat, lon, alt).
    pub fn nav_points(&self) -> Vec<(u16, f64, f64, f32)> {
        self.items[1..]
            .iter()
            .filter(|i| i.is_positional())
            .map(|i| (i.seq, i.lat, i.lon, i.alt))
            .collect()
    }
}

pub fn parse_wpl(text: &str) -> Result<Plan, PlanError> {
    let mut lines = text.lines().map(str::trim).filter(|l| !l.is_empty());
    match lines.next() {
        Some(h) if h.starts_with("QGC WPL 110") => {}
        _ => return Err(PlanError("not a QGC WPL 110 file (first line must be 'QGC WPL 110')".into())),
    }
    let mut items = Vec::new();
    for (n, line) in lines.enumerate() {
        let f: Vec<&str> = line.split_whitespace().collect();
        if f.len() != 12 {
            return Err(PlanError(format!("row {}: expected 12 fields, found {}", n + 1, f.len())));
        }
        let num = |i: usize| -> Result<f64, PlanError> {
            f[i].parse::<f64>()
                .map_err(|_| PlanError(format!("row {}: field {} '{}' is not a number", n + 1, i + 1, f[i])))
        };
        let item = WplItem {
            seq: num(0)? as u16,
            current: num(1)? != 0.0,
            frame: num(2)? as u8,
            command: num(3)? as u16,
            params: [num(4)? as f32, num(5)? as f32, num(6)? as f32, num(7)? as f32],
            lat: num(8)?,
            lon: num(9)?,
            alt: num(10)? as f32,
            autocontinue: num(11)? != 0.0,
        };
        if item.seq as usize != items.len() {
            return Err(PlanError(format!("row {}: sequence number {} should be {}", n + 1, item.seq, items.len())));
        }
        items.push(item);
    }
    if items.len() < 2 {
        return Err(PlanError("plan needs a home row and at least one mission item".into()));
    }
    Ok(Plan { items })
}

/// Inclusion geofence polygon as (lat, lon) vertices.
#[derive(Debug, Clone, PartialEq)]
pub struct Fence {
    pub vertices: Vec<(f64, f64)>,
}

/// Read a fence CSV with `lon` and `lat` columns (any order, header required).
pub fn parse_fence_csv(text: &str) -> Result<Fence, PlanError> {
    let mut lines = text.lines().map(str::trim).filter(|l| !l.is_empty());
    let header: Vec<String> = lines
        .next()
        .ok_or_else(|| PlanError("fence file is empty".into()))?
        .split(',')
        .map(|s| s.trim().to_lowercase())
        .collect();
    let col = |name: &str| {
        header.iter().position(|h| h == name).ok_or_else(|| PlanError(format!("fence file needs a '{name}' column")))
    };
    let (ilon, ilat) = (col("lon")?, col("lat")?);
    let mut vertices = Vec::new();
    for (n, line) in lines.enumerate() {
        let f: Vec<&str> = line.split(',').map(str::trim).collect();
        let get = |i: usize| -> Result<f64, PlanError> {
            f.get(i)
                .and_then(|v| v.parse::<f64>().ok())
                .ok_or_else(|| PlanError(format!("fence row {}: bad number", n + 2)))
        };
        vertices.push((get(ilat)?, get(ilon)?));
    }
    if vertices.len() > 1 && vertices.first() == vertices.last() {
        vertices.pop();
    }
    if vertices.len() < 3 {
        return Err(PlanError("fence needs at least 3 vertices".into()));
    }
    Ok(Fence { vertices })
}

impl Fence {
    /// Is (lat, lon) inside the fence? Uses the zamex-core polygon test in a local frame.
    pub fn contains(&self, lat: f64, lon: f64) -> bool {
        self.contains_all(&[(lat, lon)])[0]
    }

    pub fn contains_all(&self, points: &[(f64, f64)]) -> Vec<bool> {
        let frame = LocalFrame::new(self.vertices[0].0, self.vertices[0].1);
        let ring: Vec<(f64, f64)> = self.vertices.iter().map(|&(la, lo)| frame.to_local(la, lo)).collect();
        let pts: Vec<(f64, f64)> = points.iter().map(|&(la, lo)| frame.to_local(la, lo)).collect();
        zamex_core::survey::points_in_polygon(&pts, &ring).unwrap_or_else(|_| vec![false; points.len()])
    }
}

/// Limits a plan must respect. Defaults are conservative; see README.
#[derive(Debug, Clone)]
pub struct Limits {
    /// Highest allowed altitude above launch (ZCAA Part 18 ceiling is reported as 120 m).
    pub max_alt_m: f64,
    /// Furthest any waypoint may be from launch (visual line of sight).
    pub max_range_m: f64,
    /// Longest allowed flight, launch → waypoints → launch (battery).
    pub max_flight_m: f64,
    pub speed_mps: f64,
    pub max_items: usize,
}

impl Default for Limits {
    fn default() -> Self {
        Self { max_alt_m: 120.0, max_range_m: 1000.0, max_flight_m: 10_000.0, speed_mps: 8.0, max_items: 700 }
    }
}

#[derive(Debug, Clone)]
pub struct PlanReport {
    pub n_items: usize,
    pub n_nav: usize,
    pub max_alt_m: f64,
    pub max_range_m: f64,
    pub flight_m: f64,
    pub est_minutes: f64,
    /// Some item uses terrain-relative altitude (frame 10).
    pub uses_terrain_frame: bool,
    /// Every reason the plan must not be flown. Empty means the plan passed.
    pub problems: Vec<String>,
}

impl PlanReport {
    pub fn ok(&self) -> bool {
        self.problems.is_empty()
    }
}

pub fn check_plan(plan: &Plan, fence: Option<&Fence>, limits: &Limits) -> PlanReport {
    let mut problems = Vec::new();
    let (hlat, hlon) = plan.home();
    let valid_coord = |lat: f64, lon: f64| (-90.0..=90.0).contains(&lat) && (-180.0..=180.0).contains(&lon);
    if !valid_coord(hlat, hlon) || (hlat == 0.0 && hlon == 0.0) {
        problems.push("home row (item 0) has no valid launch coordinate".into());
    }
    if plan.items.len() > limits.max_items {
        problems.push(format!("{} items, more than the {} allowed", plan.items.len(), limits.max_items));
    }

    for it in &plan.items[1..] {
        if !ALLOWED_COMMANDS.contains(&it.command) {
            problems.push(format!("item {}: command {} is not allowed (allowed: {:?})", it.seq, it.command, ALLOWED_COMMANDS));
        }
        // Checked whatever the coordinates: ArduPilot flies a 0,0 item at its current position.
        if matches!(it.command, CMD_WAYPOINT | CMD_TAKEOFF | CMD_LAND) {
            if ![FRAME_RELATIVE_ALT, FRAME_TERRAIN_ALT].contains(&it.frame) {
                problems.push(format!(
                    "item {}: frame {} not allowed; use 3 (relative to launch) or 10 (terrain)",
                    it.seq, it.frame
                ));
            }
            if it.command != CMD_LAND && !(it.alt > 0.0 && (it.alt as f64) <= limits.max_alt_m) {
                problems.push(format!("item {}: altitude {} m outside 0–{} m", it.seq, it.alt, limits.max_alt_m));
            }
        }
        if it.command == CMD_WAYPOINT && it.lat == 0.0 && it.lon == 0.0 {
            problems.push(format!(
                "item {}: waypoint has no coordinate (0, 0); the aircraft would fly it wherever it happens to be",
                it.seq
            ));
        }
        if it.is_positional() && !valid_coord(it.lat, it.lon) {
            problems.push(format!("item {}: invalid coordinate {}, {}", it.seq, it.lat, it.lon));
        }
    }
    let uses_terrain_frame = plan.items[1..].iter().any(|i| i.frame == FRAME_TERRAIN_ALT);
    if !plan.items[1..].iter().any(|i| i.command == CMD_TAKEOFF) {
        problems.push("no TAKEOFF item".into());
    }
    match plan.items.last().map(|i| i.command) {
        Some(CMD_RTL) | Some(CMD_LAND) => {}
        _ => problems.push("last item must be RTL or LAND, or the aircraft will hover at the end".into()),
    }

    let nav = plan.nav_points();
    if nav.is_empty() {
        problems.push("no positional waypoints".into());
    }
    let mut max_range: f64 = 0.0;
    let mut flight = 0.0;
    let mut prev = (hlat, hlon);
    for &(_, lat, lon, _) in &nav {
        max_range = max_range.max(haversine_m(hlat, hlon, lat, lon));
        flight += haversine_m(prev.0, prev.1, lat, lon);
        prev = (lat, lon);
    }
    flight += haversine_m(prev.0, prev.1, hlat, hlon);
    // Every waypoint and takeoff altitude counts, including items without coordinates.
    let max_alt = plan.items[1..]
        .iter()
        .filter(|i| matches!(i.command, CMD_WAYPOINT | CMD_TAKEOFF))
        .map(|i| i.alt as f64)
        .fold(0.0, f64::max);
    for it in &plan.items[1..] {
        if it.command == CMD_TAKEOFF {
            flight += 2.0 * it.alt as f64; // climb and final descent
        }
    }
    if max_range > limits.max_range_m {
        problems.push(format!("a waypoint is {max_range:.0} m from launch, beyond the {:.0} m limit", limits.max_range_m));
    }
    if flight > limits.max_flight_m {
        problems.push(format!("flight is {flight:.0} m, more than the {:.0} m battery limit", limits.max_flight_m));
    }

    if let Some(f) = fence {
        let mut pts = vec![(hlat, hlon)];
        pts.extend(nav.iter().map(|&(_, la, lo, _)| (la, lo)));
        let inside = f.contains_all(&pts);
        if !inside[0] {
            problems.push("launch point is outside the geofence".into());
        }
        let outside: Vec<u16> = nav.iter().zip(&inside[1..]).filter(|(_, &ok)| !ok).map(|(p, _)| p.0).collect();
        if !outside.is_empty() {
            problems.push(format!("items {outside:?} are outside the geofence"));
        }
        // Legs too: with a concave fence a straight leg between two inside
        // points can still cross outside. Sample every leg, including the
        // return home, at most 10 m apart.
        let names: Vec<String> = std::iter::once("launch".to_string())
            .chain(nav.iter().map(|p| format!("item {}", p.0)))
            .chain(std::iter::once("launch".to_string()))
            .collect();
        let mut path = pts.clone();
        path.push((hlat, hlon));
        let frame = LocalFrame::new(hlat, hlon);
        let (mut samples, mut leg_of) = (Vec::new(), Vec::new());
        for (k, w) in path.windows(2).enumerate() {
            let (a, b) = (frame.to_local(w[0].0, w[0].1), frame.to_local(w[1].0, w[1].1));
            let n = (((b.0 - a.0).hypot(b.1 - a.1)) / 10.0).ceil().max(1.0) as usize;
            for s in 1..n {
                let t = s as f64 / n as f64;
                samples.push(frame.to_global(a.0 + t * (b.0 - a.0), a.1 + t * (b.1 - a.1)));
                leg_of.push(k);
            }
        }
        let mut bad_legs: Vec<usize> =
            f.contains_all(&samples).iter().zip(&leg_of).filter(|(ok, _)| !**ok).map(|(_, k)| *k).collect();
        bad_legs.dedup();
        if let Some(&k) = bad_legs.first() {
            problems.push(format!(
                "{} flight leg(s) cross outside the geofence (first: {} → {})",
                bad_legs.len(),
                names[k],
                names[k + 1]
            ));
        }
    }

    PlanReport {
        n_items: plan.items.len(),
        n_nav: nav.len(),
        max_alt_m: max_alt,
        max_range_m: max_range,
        flight_m: flight,
        est_minutes: flight / limits.speed_mps.max(0.1) / 60.0,
        uses_terrain_frame,
        problems,
    }
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;

    /// A small valid plan: home, takeoff, 4 survey points, RTL.
    pub fn sample_wpl(home: (f64, f64), alt: f32) -> String {
        let f = LocalFrame::new(home.0, home.1);
        let mut rows = vec![format!("0\t1\t0\t16\t0\t0\t0\t0\t{}\t{}\t0\t1", home.0, home.1)];
        rows.push(format!("1\t0\t3\t22\t0\t0\t0\t0\t{}\t{}\t{alt}\t1", home.0, home.1));
        for (i, (e, n)) in [(50.0, 50.0), (50.0, 250.0), (100.0, 250.0), (100.0, 50.0)].iter().enumerate() {
            let (la, lo) = f.to_global(*e, *n);
            rows.push(format!("{}\t0\t3\t16\t0\t0\t0\t0\t{la:.8}\t{lo:.8}\t{alt}\t1", i + 2));
        }
        rows.push("6\t0\t3\t20\t0\t0\t0\t0\t0\t0\t0\t1".into());
        format!("QGC WPL 110\n{}\n", rows.join("\n"))
    }

    pub fn square_fence(home: (f64, f64), half: f64) -> Fence {
        let f = LocalFrame::new(home.0, home.1);
        Fence {
            vertices: [(-half, -half), (half, -half), (half, half), (-half, half)]
                .iter()
                .map(|&(e, n)| f.to_global(e, n))
                .collect(),
        }
    }

    const HOME: (f64, f64) = (-12.55, 27.85);

    #[test]
    fn valid_plan_passes() {
        let plan = parse_wpl(&sample_wpl(HOME, 40.0)).unwrap();
        let r = check_plan(&plan, Some(&square_fence(HOME, 400.0)), &Limits::default());
        assert!(r.ok(), "{:?}", r.problems);
        assert_eq!(r.n_nav, 5); // takeoff + 4 waypoints
        assert!((r.max_range_m - (100f64.powi(2) + 250f64.powi(2)).sqrt()).abs() < 1.0);
    }

    #[test]
    fn rejects_unsafe_plans() {
        let limits = Limits::default();
        // Too high.
        let plan = parse_wpl(&sample_wpl(HOME, 150.0)).unwrap();
        assert!(check_plan(&plan, None, &limits).problems.iter().any(|p| p.contains("altitude")));
        // Outside the fence.
        let plan = parse_wpl(&sample_wpl(HOME, 40.0)).unwrap();
        let r = check_plan(&plan, Some(&square_fence(HOME, 150.0)), &limits);
        assert!(r.problems.iter().any(|p| p.contains("outside the geofence")), "{:?}", r.problems);
        // Beyond line of sight.
        let short = Limits { max_range_m: 100.0, ..Limits::default() };
        assert!(check_plan(&plan, None, &short).problems.iter().any(|p| p.contains("beyond")));
        // Unknown command and no RTL at the end.
        let text = sample_wpl(HOME, 40.0).replace("6\t0\t3\t20", "6\t0\t3\t183");
        let r = check_plan(&parse_wpl(&text).unwrap(), None, &limits);
        assert!(r.problems.iter().any(|p| p.contains("not allowed")));
        assert!(r.problems.iter().any(|p| p.contains("last item")));
    }

    #[test]
    fn zero_coordinate_waypoint_is_rejected_and_its_altitude_checked() {
        // A waypoint at 0,0 with a 500 m altitude: flown wherever the aircraft is.
        let mut plan = parse_wpl(&sample_wpl(HOME, 40.0)).unwrap();
        plan.items[3].lat = 0.0;
        plan.items[3].lon = 0.0;
        plan.items[3].alt = 500.0;
        let r = check_plan(&plan, None, &Limits::default());
        assert!(r.problems.iter().any(|p| p.contains("no coordinate")), "{:?}", r.problems);
        assert!(r.problems.iter().any(|p| p.contains("altitude 500")), "{:?}", r.problems);
        assert_eq!(r.max_alt_m, 500.0);
    }

    #[test]
    fn legs_crossing_a_concave_fence_are_caught() {
        // U-shaped fence: every waypoint is inside, but the leg across the notch is not.
        let f = LocalFrame::new(HOME.0, HOME.1);
        // Base of the U (y -50..50) holds the launch point; arms at x -75..-25 and 175..275.
        let u = [(-75.0, -50.0), (275.0, -50.0), (275.0, 400.0), (175.0, 400.0), (175.0, 50.0),
                 (-25.0, 50.0), (-25.0, 400.0), (-75.0, 400.0)];
        let fence = Fence { vertices: u.iter().map(|&(e, n)| f.to_global(e, n)).collect() };
        let mut rows = vec![format!("0\t1\t0\t16\t0\t0\t0\t0\t{}\t{}\t0\t1", HOME.0, HOME.1)];
        rows.push(format!("1\t0\t3\t22\t0\t0\t0\t0\t{}\t{}\t40\t1", HOME.0, HOME.1));
        for (i, (e, n)) in [(-50.0, 300.0), (225.0, 300.0)].iter().enumerate() {
            let (la, lo) = f.to_global(*e, *n);
            rows.push(format!("{}\t0\t3\t16\t0\t0\t0\t0\t{la:.8}\t{lo:.8}\t40\t1", i + 2));
        }
        rows.push("4\t0\t3\t20\t0\t0\t0\t0\t0\t0\t0\t1".into());
        let plan = parse_wpl(&format!("QGC WPL 110\n{}\n", rows.join("\n"))).unwrap();
        let r = check_plan(&plan, Some(&fence), &Limits::default());
        assert!(!r.problems.iter().any(|p| p.contains("items")), "all waypoints are inside: {:?}", r.problems);
        assert!(r.problems.iter().any(|p| p.contains("cross outside")), "{:?}", r.problems);
    }

    #[test]
    fn parse_errors_are_clear() {
        assert!(parse_wpl("hello").unwrap_err().0.contains("QGC WPL 110"));
        assert!(parse_wpl("QGC WPL 110\n0\t1\t0\t16\n").unwrap_err().0.contains("12 fields"));
        let fence = parse_fence_csv("lon,lat\n27.8,-12.5\n27.9,-12.5\n27.9,-12.6\n27.8,-12.5\n").unwrap();
        assert_eq!(fence.vertices.len(), 3);
        assert!(fence.contains(-12.52, 27.88));
        assert!(parse_fence_csv("x,y\n1,2\n").is_err());
    }
}
