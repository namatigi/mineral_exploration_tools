//! Drone survey planning: lawnmower flight lines over a target polygon,
//! battery-limited sortie splitting, and geofence checks.
//!
//! All coordinates are projected metres (e.g. UTM 35S, EPSG:32735). Python
//! does the CRS conversion; this module only does geometry.
//!
//! These functions produce PLANS for review in a ground-control station
//! (QGroundControl / Mission Planner). They never talk to an aircraft.

use crate::Error;

pub type Pt = (f64, f64);

/// A planned survey: waypoints come in pairs (line start, line end), flown in
/// order, alternating direction (boustrophedon).
#[derive(Debug, Clone, PartialEq)]
pub struct SurveyPlan {
    pub waypoints: Vec<Pt>,
    pub n_lines: usize,
    /// Total length of the survey lines, including overshoot, in metres.
    pub line_length_m: f64,
    /// Length of the turns between lines, in metres.
    pub transit_length_m: f64,
}

/// Upper bound on lines per plan; protects against a mistyped spacing.
pub const MAX_LINES: usize = 20_000;

fn dist(a: Pt, b: Pt) -> f64 {
    ((a.0 - b.0).powi(2) + (a.1 - b.1).powi(2)).sqrt()
}

/// Polygon ring without a repeated closing vertex; checks it is usable.
fn clean_ring(polygon: &[Pt]) -> Result<Vec<Pt>, Error> {
    let mut ring: Vec<Pt> = polygon.to_vec();
    if ring.len() > 1 && ring.first() == ring.last() {
        ring.pop();
    }
    if ring.len() < 3 {
        return Err(Error::Invalid("polygon needs at least 3 distinct vertices".into()));
    }
    if ring.iter().any(|p| !(p.0.is_finite() && p.1.is_finite())) {
        return Err(Error::Invalid("polygon has non-finite coordinates".into()));
    }
    Ok(ring)
}

/// Plan parallel survey lines across `polygon`.
///
/// * `spacing_m` – distance between flight lines.
/// * `heading_deg` – direction of the flight lines, clockwise from grid north.
///   For magnetics, fly perpendicular to the main geological strike.
/// * `overshoot_m` – extension past the polygon edge at each end, so the
///   sensor is stable and on-line before entering the target.
///
/// Lines are centred across the polygon. For a concave polygon each line runs
/// from its first to its last crossing of the boundary (it may cross gaps).
pub fn plan_lawnmower(
    polygon: &[Pt],
    spacing_m: f64,
    heading_deg: f64,
    overshoot_m: f64,
) -> Result<SurveyPlan, Error> {
    if !(spacing_m.is_finite() && spacing_m > 0.0) {
        return Err(Error::Invalid(format!("line spacing must be > 0, got {spacing_m}")));
    }
    if !(overshoot_m.is_finite() && overshoot_m >= 0.0) {
        return Err(Error::Invalid(format!("overshoot must be >= 0, got {overshoot_m}")));
    }
    if !heading_deg.is_finite() {
        return Err(Error::Invalid("heading must be finite".into()));
    }
    let ring = clean_ring(polygon)?;

    // Rotate into a frame where flight lines run along `a` and are stacked in `b`.
    let th = heading_deg.to_radians();
    let u = (th.sin(), th.cos()); // along-line unit vector (east, north)
    let nrm = (th.cos(), -th.sin()); // across-line unit vector (u turned 90° clockwise)
    let to_ab = |p: Pt| (p.0 * u.0 + p.1 * u.1, p.0 * nrm.0 + p.1 * nrm.1);
    let from_ab = |a: f64, b: f64| (a * u.0 + b * nrm.0, a * u.1 + b * nrm.1);

    let ab: Vec<Pt> = ring.iter().map(|&p| to_ab(p)).collect();
    let (bmin, bmax) = ab
        .iter()
        .fold((f64::INFINITY, f64::NEG_INFINITY), |(lo, hi), p| (lo.min(p.1), hi.max(p.1)));
    let width = bmax - bmin;
    if width.is_nan() || width <= 0.0 {
        return Err(Error::Invalid("polygon has zero width across the flight direction".into()));
    }
    // The small tolerance stops rounding noise from the rotation (e.g. cos 90° ≈ 6e-17)
    // from adding an extra line that grazes the polygon edge.
    let n_lines = ((width / spacing_m - 1e-9).ceil() as usize).max(1);
    if n_lines > MAX_LINES {
        return Err(Error::Invalid(format!(
            "{n_lines} lines needed (limit {MAX_LINES}); is the spacing in metres?"
        )));
    }
    let offset = (width - (n_lines - 1) as f64 * spacing_m) / 2.0;

    let mut lines: Vec<(f64, f64, f64)> = Vec::with_capacity(n_lines);
    let n = ab.len();
    for i in 0..n_lines {
        let b = bmin + offset + i as f64 * spacing_m;
        let mut lo = f64::INFINITY;
        let mut hi = f64::NEG_INFINITY;
        for e in 0..n {
            let (p1, p2) = (ab[e], ab[(e + 1) % n]);
            // Half-open test so a line through a vertex is counted once.
            if (p1.1 <= b && b < p2.1) || (p2.1 <= b && b < p1.1) {
                let t = (b - p1.1) / (p2.1 - p1.1);
                let a = p1.0 + t * (p2.0 - p1.0);
                lo = lo.min(a);
                hi = hi.max(a);
            }
        }
        if lo.is_finite() && hi.is_finite() {
            lines.push((lo - overshoot_m, hi + overshoot_m, b));
        }
    }
    if lines.is_empty() {
        return Err(Error::Invalid("polygon produced no survey lines".into()));
    }

    let mut waypoints = Vec::with_capacity(lines.len() * 2);
    let mut line_length_m = 0.0;
    let mut transit_length_m = 0.0;
    for (i, &(a0, a1, b)) in lines.iter().enumerate() {
        let (s, e) = if i % 2 == 0 { (a0, a1) } else { (a1, a0) };
        let ps = from_ab(s, b);
        let pe = from_ab(e, b);
        if let Some(&last) = waypoints.last() {
            transit_length_m += dist(last, ps);
        }
        waypoints.push(ps);
        waypoints.push(pe);
        line_length_m += (a1 - a0).abs();
    }
    Ok(SurveyPlan { n_lines: lines.len(), waypoints, line_length_m, transit_length_m })
}

/// Split a lawnmower plan into sorties that each fit one battery.
///
/// Every sortie starts and ends at `home`. `max_distance_m` is the usable
/// flight distance per battery, including the trip out and back; keep a
/// reserve (e.g. use 70 % of the rated endurance x cruise speed).
/// Whole lines are never split.
pub fn split_sorties(waypoints: &[Pt], home: Pt, max_distance_m: f64) -> Result<Vec<Vec<Pt>>, Error> {
    if waypoints.len() % 2 != 0 {
        return Err(Error::Invalid("waypoints must come in (start, end) pairs".into()));
    }
    if !(max_distance_m.is_finite() && max_distance_m > 0.0) {
        return Err(Error::Invalid(format!("max distance must be > 0, got {max_distance_m}")));
    }
    let mut sorties: Vec<Vec<Pt>> = Vec::new();
    let mut cur: Vec<Pt> = Vec::new();
    let mut used = 0.0; // distance flown from home to the end of the current line

    for line in waypoints.chunks(2) {
        let (s, e) = (line[0], line[1]);
        let len = dist(s, e);
        let alone = dist(home, s) + len + dist(e, home);
        if alone > max_distance_m {
            return Err(Error::Invalid(format!(
                "one survey line needs {alone:.0} m including the trip from and back to home, \
                 more than the {max_distance_m:.0} m allowed per battery; shorten the lines \
                 (split the target) or launch closer"
            )));
        }
        let from = cur.last().copied().unwrap_or(home);
        let needed = used + dist(from, s) + len + dist(e, home);
        if !cur.is_empty() && needed > max_distance_m {
            sorties.push(std::mem::take(&mut cur));
            used = dist(home, s) + len;
        } else {
            used += dist(from, s) + len;
        }
        cur.push(s);
        cur.push(e);
    }
    if !cur.is_empty() {
        sorties.push(cur);
    }
    Ok(sorties)
}

/// Total flown distance of one sortie, home → waypoints → home.
pub fn sortie_length(sortie: &[Pt], home: Pt) -> f64 {
    let mut total = 0.0;
    let mut prev = home;
    for &p in sortie {
        total += dist(prev, p);
        prev = p;
    }
    total + dist(prev, home)
}

/// Even-odd point-in-polygon test for each point. Used to check that every
/// waypoint stays inside a geofence (e.g. the licence boundary).
pub fn points_in_polygon(points: &[Pt], polygon: &[Pt]) -> Result<Vec<bool>, Error> {
    let ring = clean_ring(polygon)?;
    let n = ring.len();
    Ok(points
        .iter()
        .map(|&(x, y)| {
            let mut inside = false;
            let mut j = n - 1;
            for i in 0..n {
                let (xi, yi) = ring[i];
                let (xj, yj) = ring[j];
                if (yi > y) != (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi {
                    inside = !inside;
                }
                j = i;
            }
            inside
        })
        .collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn square(size: f64) -> Vec<Pt> {
        vec![(0.0, 0.0), (size, 0.0), (size, size), (0.0, size), (0.0, 0.0)]
    }

    #[test]
    fn north_south_lines_over_square() {
        // 1000 m square, lines heading north (0°), 100 m apart → 10 lines at x = 50..950.
        let p = plan_lawnmower(&square(1000.0), 100.0, 0.0, 0.0).unwrap();
        assert_eq!(p.n_lines, 10);
        assert_eq!(p.waypoints.len(), 20);
        let xs: Vec<f64> = p.waypoints.iter().step_by(2).map(|w| w.0).collect();
        for (i, x) in xs.iter().enumerate() {
            assert!((x - (50.0 + 100.0 * i as f64)).abs() < 1e-6, "line {i} at x={x}");
        }
        // Alternating direction: first line flies north, second south.
        assert!(p.waypoints[1].1 > p.waypoints[0].1);
        assert!(p.waypoints[3].1 < p.waypoints[2].1);
        assert!((p.line_length_m - 10_000.0).abs() < 1e-6);
        assert!((p.transit_length_m - 900.0).abs() < 1e-6);
    }

    #[test]
    fn overshoot_extends_lines_and_east_west_heading() {
        let p = plan_lawnmower(&square(1000.0), 250.0, 90.0, 50.0).unwrap();
        assert_eq!(p.n_lines, 4);
        // Heading 90° → lines run east-west, so y is constant along a line.
        for pair in p.waypoints.chunks(2) {
            assert!((pair[0].1 - pair[1].1).abs() < 1e-6);
            assert!(((pair[0].0 - pair[1].0).abs() - 1100.0).abs() < 1e-6);
        }
    }

    #[test]
    fn narrow_polygon_gets_one_centre_line() {
        let poly = vec![(0.0, 0.0), (30.0, 0.0), (30.0, 500.0), (0.0, 500.0)];
        let p = plan_lawnmower(&poly, 100.0, 0.0, 0.0).unwrap();
        assert_eq!(p.n_lines, 1);
        assert!((p.waypoints[0].0 - 15.0).abs() < 1e-9);
    }

    #[test]
    fn rejects_bad_input() {
        assert!(plan_lawnmower(&square(100.0), 0.0, 0.0, 0.0).is_err());
        assert!(plan_lawnmower(&[(0.0, 0.0), (1.0, 1.0)], 10.0, 0.0, 0.0).is_err());
        assert!(plan_lawnmower(&square(1e6), 0.01, 0.0, 0.0).is_err()); // too many lines
    }

    #[test]
    fn sorties_respect_battery_limit() {
        let p = plan_lawnmower(&square(1000.0), 100.0, 0.0, 0.0).unwrap();
        let home = (500.0, -100.0);
        let max = 4000.0;
        let sorties = split_sorties(&p.waypoints, home, max).unwrap();
        assert!(sorties.len() > 1);
        let flown: usize = sorties.iter().map(|s| s.len()).sum();
        assert_eq!(flown, p.waypoints.len());
        for s in &sorties {
            assert!(sortie_length(s, home) <= max + 1e-6);
        }
        // A battery too small for even one line is an error, not a silent plan.
        assert!(split_sorties(&p.waypoints, home, 500.0).is_err());
    }

    #[test]
    fn geofence_check() {
        let inside = points_in_polygon(&[(5.0, 5.0), (15.0, 5.0), (-1.0, 0.5)], &square(10.0)).unwrap();
        assert_eq!(inside, vec![true, false, false]);
    }
}
