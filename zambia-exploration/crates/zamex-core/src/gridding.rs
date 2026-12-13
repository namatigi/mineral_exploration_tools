//! Gridding scattered survey readings (drone magnetometer, gamma, soil pXRF)
//! onto a raster by inverse-distance weighting.
//!
//! Points are bucketed into a coarse grid of `radius`-sized cells first, so
//! each output cell only looks at the 3 x 3 neighbouring buckets. Rows of the
//! output are filled in parallel.

use crate::Error;
use rayon::prelude::*;

/// Output raster: north-up, `x0` = west edge, `y0` = north edge.
#[derive(Debug, Clone, Copy)]
pub struct GridSpec {
    pub x0: f64,
    pub y0: f64,
    pub cell: f64,
    pub width: usize,
    pub height: usize,
}

const MAX_BUCKETS: usize = 50_000_000;

/// IDW estimate at every cell centre from points within `radius`.
/// Cells with fewer than `min_points` neighbours are NaN; a point that sits
/// exactly on a cell centre gives that cell its own value.
pub fn idw(
    xs: &[f64],
    ys: &[f64],
    values: &[f64],
    spec: &GridSpec,
    radius: f64,
    power: f64,
    min_points: usize,
) -> Result<Vec<f64>, Error> {
    if xs.len() != ys.len() || xs.len() != values.len() {
        return Err(Error::Shape("xs, ys and values must have the same length".into()));
    }
    if !(radius.is_finite() && radius > 0.0 && spec.cell.is_finite() && spec.cell > 0.0) {
        return Err(Error::Invalid("radius and cell size must be positive".into()));
    }
    if !(power.is_finite() && power >= 0.0) {
        return Err(Error::Invalid("power must be >= 0".into()));
    }
    let n_out = spec.width * spec.height;
    let pts: Vec<(f64, f64, f64)> = xs
        .iter()
        .zip(ys)
        .zip(values)
        .filter(|((x, y), v)| x.is_finite() && y.is_finite() && v.is_finite())
        .map(|((x, y), v)| (*x, *y, *v))
        .collect();
    if pts.is_empty() || n_out == 0 {
        return Ok(vec![f64::NAN; n_out]);
    }

    // Bucket the points (compressed-row layout: start offsets + sorted indices).
    let (minx, maxx) = pts.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |a, p| (a.0.min(p.0), a.1.max(p.0)));
    let (miny, maxy) = pts.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |a, p| (a.0.min(p.1), a.1.max(p.1)));
    let nbx = ((maxx - minx) / radius).floor() as usize + 1;
    let nby = ((maxy - miny) / radius).floor() as usize + 1;
    if nbx.saturating_mul(nby) > MAX_BUCKETS {
        return Err(Error::Invalid("points spread too widely for this radius; grid in pieces".into()));
    }
    let bucket_of = |x: f64, y: f64| -> usize {
        let bx = (((x - minx) / radius) as usize).min(nbx - 1);
        let by = (((y - miny) / radius) as usize).min(nby - 1);
        by * nbx + bx
    };
    let mut starts = vec![0usize; nbx * nby + 1];
    for p in &pts {
        starts[bucket_of(p.0, p.1) + 1] += 1;
    }
    for i in 1..starts.len() {
        starts[i] += starts[i - 1];
    }
    let mut fill = starts.clone();
    let mut order = vec![0usize; pts.len()];
    for (i, p) in pts.iter().enumerate() {
        let b = bucket_of(p.0, p.1);
        order[fill[b]] = i;
        fill[b] += 1;
    }

    let r2 = radius * radius;
    let half_power = power / 2.0;
    let mut out = vec![f64::NAN; n_out];
    out.par_chunks_mut(spec.width).enumerate().for_each(|(row, line)| {
        let cy = spec.y0 - (row as f64 + 0.5) * spec.cell;
        for (col, cell_out) in line.iter_mut().enumerate() {
            let cx = spec.x0 + (col as f64 + 0.5) * spec.cell;
            let bx = ((cx - minx) / radius).floor() as isize;
            let by = ((cy - miny) / radius).floor() as isize;
            let (mut sw, mut swv, mut n) = (0.0, 0.0, 0usize);
            let mut exact = None;
            for gy in by - 1..=by + 1 {
                if gy < 0 || gy >= nby as isize {
                    continue;
                }
                for gx in bx - 1..=bx + 1 {
                    if gx < 0 || gx >= nbx as isize {
                        continue;
                    }
                    let b = gy as usize * nbx + gx as usize;
                    for &i in &order[starts[b]..starts[b + 1]] {
                        let (px, py, v) = pts[i];
                        let d2 = (px - cx).powi(2) + (py - cy).powi(2);
                        if d2 > r2 {
                            continue;
                        }
                        if d2 < 1e-18 {
                            exact = Some(v);
                        }
                        let w = 1.0 / d2.powf(half_power).max(1e-300);
                        sw += w;
                        swv += w * v;
                        n += 1;
                    }
                }
            }
            *cell_out = match exact {
                Some(v) => v,
                None if n >= min_points.max(1) => swv / sw,
                None => f64::NAN,
            };
        }
    });
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn spec() -> GridSpec {
        GridSpec { x0: 0.0, y0: 100.0, cell: 10.0, width: 10, height: 10 }
    }

    #[test]
    fn constant_field_is_reproduced_and_gaps_are_nan() {
        // Points only in the western half.
        let mut xs = vec![];
        let mut ys = vec![];
        for i in 0..20 {
            for j in 0..40 {
                xs.push(i as f64 * 2.5);
                ys.push(j as f64 * 2.5);
            }
        }
        let vs = vec![7.0; xs.len()];
        let g = idw(&xs, &ys, &vs, &spec(), 12.0, 2.0, 3).unwrap();
        assert!((g[0] - 7.0).abs() < 1e-12); // north-west cell
        assert!(g[9].is_nan()); // north-east cell, > 12 m from any point
    }

    #[test]
    fn exact_point_wins_and_weights_favour_near_points() {
        let s = spec();
        // One point on the centre of cell (row 0, col 0) = (5, 95); another 8 m east.
        let g = idw(&[5.0, 13.0], &[95.0, 95.0], &[1.0, 9.0], &s, 20.0, 2.0, 1).unwrap();
        assert_eq!(g[0], 1.0);
        // Cell (0,1) centre (15, 95): 10 m from the first, 2 m from the second.
        let expected = (1.0 / 100.0 * 1.0 + 1.0 / 4.0 * 9.0) / (1.0 / 100.0 + 1.0 / 4.0);
        assert!((g[1] - expected).abs() < 1e-12);
        // min_points = 3 with only two points: everything is empty except the
        // cell that has a reading exactly on its centre.
        let g3 = idw(&[5.0, 13.0], &[95.0, 95.0], &[1.0, 9.0], &s, 20.0, 2.0, 3).unwrap();
        assert_eq!(g3[0], 1.0);
        assert!(g3[1..].iter().all(|v| v.is_nan()));
    }

    #[test]
    fn rejects_bad_input() {
        assert!(idw(&[1.0], &[1.0, 2.0], &[1.0], &spec(), 5.0, 2.0, 1).is_err());
        assert!(idw(&[1.0], &[1.0], &[1.0], &spec(), 0.0, 2.0, 1).is_err());
    }
}
