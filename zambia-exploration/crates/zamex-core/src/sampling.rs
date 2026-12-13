//! Soil-sampling grids: stations along parallel sample lines, clipped to a
//! target polygon. Coordinates are projected metres (e.g. UTM 35S).
//!
//! Lines usually run across the geological strike so each line crosses the
//! mineralised horizon. Line and station numbers are global grid indices
//! (position / spacing in the rotated frame), so for a given spacing and
//! heading a site keeps its number when the target outline changes, and
//! grids over neighbouring targets never reuse a number for another place.

use crate::survey::Pt;
use crate::Error;

/// One planned sample site.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Station {
    pub x: f64,
    pub y: f64,
    /// Global line index (across-line position / line spacing).
    pub line: i32,
    /// Global station index (along-line position / station spacing).
    pub station: i32,
}

/// Upper bound on sites per call; protects against a mistyped spacing.
pub const MAX_STATIONS: usize = 200_000;

fn inside(ring: &[Pt], x: f64, y: f64) -> bool {
    let n = ring.len();
    let mut c = false;
    let mut j = n - 1;
    for i in 0..n {
        let (xi, yi) = ring[i];
        let (xj, yj) = ring[j];
        if (yi > y) != (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi {
            c = !c;
        }
        j = i;
    }
    c
}

/// Stations inside `polygon` on lines `line_spacing` apart, with stations
/// `station_spacing` apart along each line. Lines run along `heading_deg`
/// (clockwise from grid north). With `stagger`, every second line is shifted
/// by half a station spacing (a triangular pattern that leaves smaller gaps).
pub fn grid_in_polygon(
    polygon: &[Pt],
    line_spacing: f64,
    station_spacing: f64,
    heading_deg: f64,
    stagger: bool,
) -> Result<Vec<Station>, Error> {
    for (name, v) in [("line spacing", line_spacing), ("station spacing", station_spacing)] {
        if !(v.is_finite() && v > 0.0) {
            return Err(Error::Invalid(format!("{name} must be > 0, got {v}")));
        }
    }
    if !heading_deg.is_finite() {
        return Err(Error::Invalid("heading must be finite".into()));
    }
    let mut ring: Vec<Pt> = polygon.to_vec();
    if ring.len() > 1 && ring.first() == ring.last() {
        ring.pop();
    }
    if ring.len() < 3 || ring.iter().any(|p| !(p.0.is_finite() && p.1.is_finite())) {
        return Err(Error::Invalid("polygon needs at least 3 finite vertices".into()));
    }

    // a = along the line, b = across the lines (same convention as survey.rs).
    let th = heading_deg.to_radians();
    let u = (th.sin(), th.cos());
    let nrm = (th.cos(), -th.sin());
    let ab: Vec<Pt> = ring.iter().map(|p| (p.0 * u.0 + p.1 * u.1, p.0 * nrm.0 + p.1 * nrm.1)).collect();
    let (amin, amax, bmin, bmax) = ab.iter().fold(
        (f64::INFINITY, f64::NEG_INFINITY, f64::INFINITY, f64::NEG_INFINITY),
        |(a0, a1, b0, b1), p| (a0.min(p.0), a1.max(p.0), b0.min(p.1), b1.max(p.1)),
    );

    // Global origin snapped to the spacing, so numbering is stable.
    let first_line = (bmin / line_spacing).floor() as i64;
    let last_line = (bmax / line_spacing).ceil() as i64;
    let first_st = (amin / station_spacing).floor() as i64 - 1;
    let last_st = (amax / station_spacing).ceil() as i64 + 1;
    let estimate = ((last_line - first_line + 1) as f64) * ((last_st - first_st + 1) as f64);
    if estimate > (MAX_STATIONS * 4) as f64 {
        return Err(Error::Invalid(format!(
            "about {estimate:.0} candidate sites; check the spacings are in metres"
        )));
    }

    let mut out = Vec::new();
    for li in first_line..=last_line {
        let b = li as f64 * line_spacing;
        let shift = if stagger && li.rem_euclid(2) == 1 { station_spacing / 2.0 } else { 0.0 };
        for si in first_st..=last_st {
            let a = si as f64 * station_spacing + shift;
            if inside(&ab, a, b) {
                out.push(Station {
                    x: a * u.0 + b * nrm.0,
                    y: a * u.1 + b * nrm.1,
                    line: li as i32,
                    station: si as i32,
                });
                if out.len() > MAX_STATIONS {
                    return Err(Error::Invalid(format!("more than {MAX_STATIONS} sites; use wider spacing")));
                }
            }
        }
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn square(size: f64) -> Vec<Pt> {
        vec![(0.0, 0.0), (size, 0.0), (size, size), (0.0, size)]
    }

    #[test]
    fn regular_grid_counts_and_spacing() {
        // 1000 m square offset by 5 m (so no site sits on an edge), lines north-south
        // (heading 0) every 100 m, stations every 25 m.
        let sq: Vec<Pt> = square(1000.0).iter().map(|p| (p.0 + 5.0, p.1 + 5.0)).collect();
        let s = grid_in_polygon(&sq, 100.0, 25.0, 0.0, false).unwrap();
        // Lines at x = 100..1000 (10), stations at y = 25..1000 (40).
        assert_eq!(s.len(), 10 * 40);
        assert_eq!((s[0].line, s[0].station), (1, 1), "indices are position / spacing");
        let line1: Vec<&Station> = s.iter().filter(|p| p.line == s[0].line).collect();
        assert!(line1.iter().all(|p| (p.x - line1[0].x).abs() < 1e-9), "a line has constant x");
        assert!((line1[1].y - line1[0].y - 25.0).abs() < 1e-9);
    }

    #[test]
    fn stagger_shifts_alternate_lines_and_numbering_is_stable() {
        let s = grid_in_polygon(&square(400.0), 100.0, 50.0, 0.0, true).unwrap();
        let ys = |line: i32| -> Vec<f64> { s.iter().filter(|p| p.line == line).map(|p| p.y).collect() };
        let lines: Vec<i32> = {
            let mut l: Vec<i32> = s.iter().map(|p| p.line).collect();
            l.dedup();
            l
        };
        let (a, b) = (ys(lines[0]), ys(lines[1]));
        assert!(((a[0] - b[0]).abs() - 25.0).abs() < 1e-9, "neighbouring lines are offset by half a spacing");
        // A differently shaped polygon keeps the line and station numbers of shared sites.
        let other = grid_in_polygon(&[(130.0, 140.0), (600.0, 140.0), (600.0, 700.0)], 100.0, 50.0, 0.0, true).unwrap();
        let shared: Vec<&Station> = other
            .iter()
            .filter(|p| s.iter().any(|q| (q.x - p.x).abs() < 1e-9 && (q.y - p.y).abs() < 1e-9))
            .collect();
        assert!(!shared.is_empty());
        for p in shared {
            assert!(s.iter().any(|q| (q.x - p.x).abs() < 1e-9 && (q.y - p.y).abs() < 1e-9 && q.station == p.station && q.line == p.line));
        }
    }

    #[test]
    fn rotated_grid_stays_inside_and_bad_input_is_rejected() {
        let tri = vec![(0.0, 0.0), (800.0, 0.0), (0.0, 800.0)];
        let s = grid_in_polygon(&tri, 50.0, 20.0, 45.0, false).unwrap();
        assert!(!s.is_empty());
        assert!(s.iter().all(|p| p.x >= 0.0 && p.y >= 0.0 && p.x + p.y <= 800.0));
        assert!(grid_in_polygon(&tri, 0.0, 20.0, 0.0, false).is_err());
        assert!(grid_in_polygon(&tri[..2], 50.0, 20.0, 0.0, false).is_err());
        assert!(grid_in_polygon(&square(1e6), 0.5, 0.5, 0.0, false).is_err());
    }
}
