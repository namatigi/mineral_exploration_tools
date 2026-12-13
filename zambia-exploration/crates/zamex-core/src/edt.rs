//! Exact Euclidean distance transform (Felzenszwalb & Huttenlocher, 2012).
//!
//! Used for "distance to nearest fault", "distance to lithological contact"
//! and buffering of known occurrences. The algorithm is separable: a 1-D
//! lower-envelope-of-parabolas pass down every column, then along every row.
//! Both passes run in parallel. Cost is O(cells), independent of distances.

use crate::{check_cell_size, check_len, Error};
use rayon::prelude::*;

/// Stand-in for "infinitely far" that keeps the parabola arithmetic finite.
const BIG: f64 = 1e20;

struct Scratch {
    f: Vec<f64>,
    v: Vec<usize>,
    z: Vec<f64>,
}

impl Scratch {
    fn new(n: usize) -> Self {
        Self {
            f: Vec::with_capacity(n),
            v: vec![0; n.max(1)],
            z: vec![0.0; n + 1],
        }
    }
}

/// 1-D squared distance transform of a sampled function, in place.
fn dt1d(row: &mut [f64], s: &mut Scratch) {
    let n = row.len();
    if n <= 1 {
        return;
    }
    s.f.clear();
    s.f.extend_from_slice(row);
    let (f, v, z) = (&s.f, &mut s.v, &mut s.z);

    let mut k = 0usize;
    v[0] = 0;
    z[0] = f64::NEG_INFINITY;
    z[1] = f64::INFINITY;
    for q in 1..n {
        let qf = q as f64;
        loop {
            let p = v[k];
            let pf = p as f64;
            // (f[q] - f[p]) first, so two "infinite" cells cancel exactly.
            let s_ = ((f[q] - f[p]) + (qf * qf - pf * pf)) / (2.0 * (qf - pf));
            if s_ <= z[k] {
                // Safe: z[0] is -inf and s_ is always finite, so k > 0 here.
                k -= 1;
            } else {
                k += 1;
                v[k] = q;
                z[k] = s_;
                z[k + 1] = f64::INFINITY;
                break;
            }
        }
    }

    k = 0;
    for (q, out) in row.iter_mut().enumerate() {
        let qf = q as f64;
        while z[k + 1] < qf {
            k += 1;
        }
        let p = v[k];
        let d = qf - p as f64;
        *out = d * d + f[p];
    }
}

fn transform_rows(data: &mut [f64], row_len: usize) {
    data.par_chunks_mut(row_len)
        .for_each_init(|| Scratch::new(row_len), |s, row| dt1d(row, s));
}

/// Transpose an `h x w` row-major buffer into `w x h`.
fn transpose(src: &[f64], h: usize, w: usize) -> Vec<f64> {
    let mut out = vec![0.0; h * w];
    out.par_chunks_mut(h).enumerate().for_each(|(c, col)| {
        for (r, cell) in col.iter_mut().enumerate() {
            *cell = src[r * w + c];
        }
    });
    out
}

/// Squared distance, in cells, from every cell to the nearest `true` cell.
/// Returns +inf everywhere when the mask has no `true` cells.
pub fn squared_distance_cells(mask: &[bool], h: usize, w: usize) -> Result<Vec<f64>, Error> {
    check_len(mask.len(), h, w)?;
    if h == 0 || w == 0 {
        return Ok(Vec::new());
    }
    if !mask.iter().any(|&m| m) {
        return Ok(vec![f64::INFINITY; h * w]);
    }
    let g: Vec<f64> = mask.iter().map(|&m| if m { 0.0 } else { BIG }).collect();
    let mut cols = transpose(&g, h, w); // w rows of length h
    transform_rows(&mut cols, h);
    let mut rows = transpose(&cols, w, h); // back to h rows of length w
    transform_rows(&mut rows, w);
    Ok(rows)
}

/// Euclidean distance (in map units, e.g. metres) from every cell centre to the
/// nearest `true` cell centre. `true` cells get 0. No `true` cells → all +inf.
pub fn distance_transform(
    mask: &[bool],
    h: usize,
    w: usize,
    cell_size: f64,
) -> Result<Vec<f64>, Error> {
    check_cell_size(cell_size)?;
    let sq = squared_distance_cells(mask, h, w)?;
    Ok(sq.into_par_iter().map(|d| d.sqrt() * cell_size).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn brute(mask: &[bool], h: usize, w: usize) -> Vec<f64> {
        let pts: Vec<(usize, usize)> = (0..h * w).filter(|&i| mask[i]).map(|i| (i / w, i % w)).collect();
        (0..h * w)
            .map(|i| {
                let (r, c) = (i / w, i % w);
                pts.iter()
                    .map(|&(pr, pc)| {
                        let dr = r as f64 - pr as f64;
                        let dc = c as f64 - pc as f64;
                        (dr * dr + dc * dc).sqrt()
                    })
                    .fold(f64::INFINITY, f64::min)
            })
            .collect()
    }

    /// Small deterministic pseudo-random generator so tests need no crates.
    fn lcg(seed: &mut u64) -> f64 {
        *seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        ((*seed >> 33) as f64) / ((1u64 << 31) as f64)
    }

    #[test]
    fn matches_brute_force_on_random_masks() {
        let mut seed = 42u64;
        for &(h, w, density) in &[(1, 1, 0.5), (1, 17, 0.2), (23, 1, 0.1), (31, 47, 0.02), (64, 40, 0.3)] {
            let mut mask: Vec<bool> = (0..h * w).map(|_| lcg(&mut seed) < density).collect();
            if !mask.iter().any(|&m| m) {
                mask[(h * w) / 2] = true;
            }
            let fast = distance_transform(&mask, h, w, 1.0).unwrap();
            let slow = brute(&mask, h, w);
            for (a, b) in fast.iter().zip(&slow) {
                assert!((a - b).abs() < 1e-9, "{h}x{w}: {a} vs {b}");
            }
        }
    }

    #[test]
    fn scales_by_cell_size_and_handles_empty_mask() {
        let mut mask = vec![false; 5 * 5];
        mask[0] = true;
        let d = distance_transform(&mask, 5, 5, 100.0).unwrap();
        assert_eq!(d[0], 0.0);
        assert!((d[5 * 5 - 1] - 100.0 * (32.0f64).sqrt()).abs() < 1e-9);

        let none = distance_transform(&[false; 6], 2, 3, 10.0).unwrap();
        assert!(none.iter().all(|v| v.is_infinite()));
    }

    #[test]
    fn rejects_bad_shapes_and_cell_sizes() {
        assert!(distance_transform(&[true; 5], 2, 3, 1.0).is_err());
        assert!(distance_transform(&[true; 6], 2, 3, 0.0).is_err());
    }
}
