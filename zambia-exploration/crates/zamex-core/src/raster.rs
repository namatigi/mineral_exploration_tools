//! Per-cell raster kernels: spectral ratios, gradients, lithological contacts.
//!
//! All functions are NaN-aware: missing input gives NaN output rather than a
//! misleading number, so gaps in satellite or geophysics coverage stay visible.

use crate::{check_cell_size, check_len, Error};
use rayon::prelude::*;

fn same_len(a: usize, b: usize) -> Result<(), Error> {
    if a != b {
        return Err(Error::Shape(format!("inputs differ in length: {a} vs {b}")));
    }
    Ok(())
}

/// `a / b`, NaN where either input is missing or `|b| <= eps`.
/// Used for Sentinel-2 iron-oxide (B4/B2) and clay/hydroxyl (B11/B12) ratios.
pub fn ratio(a: &[f64], b: &[f64], eps: f64) -> Result<Vec<f64>, Error> {
    same_len(a.len(), b.len())?;
    Ok(a.par_iter()
        .zip(b.par_iter())
        .map(|(&x, &y)| {
            if x.is_finite() && y.is_finite() && y.abs() > eps {
                x / y
            } else {
                f64::NAN
            }
        })
        .collect())
}

/// `(a - b) / (a + b)`, NaN where an input is missing or `|a + b| <= eps`.
/// NDVI is `normalized_difference(B8, B4)`.
pub fn normalized_difference(a: &[f64], b: &[f64], eps: f64) -> Result<Vec<f64>, Error> {
    same_len(a.len(), b.len())?;
    Ok(a.par_iter()
        .zip(b.par_iter())
        .map(|(&x, &y)| {
            let s = x + y;
            if x.is_finite() && y.is_finite() && s.abs() > eps {
                (x - y) / s
            } else {
                f64::NAN
            }
        })
        .collect())
}

/// Derivative along one axis at index `i` of a line of length `n`, using the
/// same stencil as `numpy.gradient` (central inside, one-sided at the edges).
#[inline]
fn deriv(get: impl Fn(usize) -> f64, i: usize, n: usize, cell: f64) -> f64 {
    if n < 2 {
        0.0
    } else if i == 0 {
        (get(1) - get(0)) / cell
    } else if i == n - 1 {
        (get(n - 1) - get(n - 2)) / cell
    } else {
        (get(i + 1) - get(i - 1)) / (2.0 * cell)
    }
}

/// Magnitude of the horizontal gradient (per map unit). For magnetics this
/// is the horizontal gradient magnitude (HGM) that peaks over contacts and
/// faults. NaN propagates from missing neighbours.
pub fn horizontal_gradient(data: &[f64], h: usize, w: usize, cell_size: f64) -> Result<Vec<f64>, Error> {
    check_len(data.len(), h, w)?;
    check_cell_size(cell_size)?;
    let mut out = vec![0.0; h * w];
    if w == 0 {
        return Ok(out);
    }
    out.par_chunks_mut(w).enumerate().for_each(|(r, row)| {
        for (c, cell) in row.iter_mut().enumerate() {
            let gx = deriv(|j| data[r * w + j], c, w, cell_size);
            let gy = deriv(|i| data[i * w + c], r, h, cell_size);
            *cell = (gx * gx + gy * gy).sqrt();
        }
    });
    Ok(out)
}

/// Cells that touch (4-neighbour) a different, non-zero unit code.
/// Code 0 means "no mapped unit" and never forms a contact.
pub fn contacts(codes: &[i32], h: usize, w: usize) -> Result<Vec<bool>, Error> {
    check_len(codes.len(), h, w)?;
    let mut out = vec![false; h * w];
    if w == 0 {
        return Ok(out);
    }
    out.par_chunks_mut(w).enumerate().for_each(|(r, row)| {
        for (c, cell) in row.iter_mut().enumerate() {
            let v = codes[r * w + c];
            if v == 0 {
                continue;
            }
            let differs = |n: i32| n != 0 && n != v;
            *cell = (r > 0 && differs(codes[(r - 1) * w + c]))
                || (r + 1 < h && differs(codes[(r + 1) * w + c]))
                || (c > 0 && differs(codes[r * w + c - 1]))
                || (c + 1 < w && differs(codes[r * w + c + 1]));
        }
    });
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ratio_handles_zero_and_nan() {
        let r = ratio(&[2.0, 1.0, f64::NAN, 4.0], &[1.0, 0.0, 1.0, 2.0], 1e-9).unwrap();
        assert_eq!(r[0], 2.0);
        assert!(r[1].is_nan());
        assert!(r[2].is_nan());
        assert_eq!(r[3], 2.0);
        assert!(ratio(&[1.0], &[1.0, 2.0], 0.0).is_err());
    }

    #[test]
    fn ndvi_values() {
        let nd = normalized_difference(&[0.5, 0.1, 0.0], &[0.1, 0.1, 0.0], 1e-9).unwrap();
        assert!((nd[0] - 0.4 / 0.6).abs() < 1e-12);
        assert_eq!(nd[1], 0.0);
        assert!(nd[2].is_nan());
    }

    #[test]
    fn gradient_of_plane_is_constant() {
        // f = 3x + 4y (x along columns, y along rows) → |grad| = 5 per cell.
        let (h, w) = (6, 7);
        let data: Vec<f64> = (0..h * w).map(|i| 3.0 * (i % w) as f64 + 4.0 * (i / w) as f64).collect();
        let g = horizontal_gradient(&data, h, w, 1.0).unwrap();
        assert!(g.iter().all(|v| (v - 5.0).abs() < 1e-12));
        let g10 = horizontal_gradient(&data, h, w, 10.0).unwrap();
        assert!(g10.iter().all(|v| (v - 0.5).abs() < 1e-12));
    }

    #[test]
    fn contacts_between_units_only() {
        // 1 1 2
        // 1 1 2
        // 0 0 2
        let codes = [1, 1, 2, 1, 1, 2, 0, 0, 2];
        let c = contacts(&codes, 3, 3).unwrap();
        assert_eq!(c, vec![false, true, true, false, true, true, false, false, false]);
    }
}
