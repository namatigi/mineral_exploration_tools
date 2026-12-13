//! Connected-component labelling and per-component statistics.
//!
//! Turns the "top N % prospectivity" mask into numbered target areas and
//! summarises each one (cell count, mean and max score) in a single pass.

use crate::{check_len, Error};

/// Label 4-connected groups of `true` cells as 1, 2, 3, … in raster-scan order
/// of their first cell (the same order as `scipy.ndimage.label`). Background
/// cells get 0. Returns the labels and the number of components.
pub fn label_components(mask: &[bool], h: usize, w: usize) -> Result<(Vec<i32>, usize), Error> {
    check_len(mask.len(), h, w)?;
    let mut labels = vec![0i32; h * w];
    let mut n = 0usize;
    let mut stack: Vec<usize> = Vec::new();
    for start in 0..h * w {
        if !mask[start] || labels[start] != 0 {
            continue;
        }
        n += 1;
        let id = i32::try_from(n).map_err(|_| Error::Invalid("too many components".into()))?;
        labels[start] = id;
        stack.push(start);
        while let Some(i) = stack.pop() {
            let (r, c) = (i / w, i % w);
            let mut visit = |j: usize| {
                if mask[j] && labels[j] == 0 {
                    labels[j] = id;
                    stack.push(j);
                }
            };
            if r > 0 {
                visit(i - w);
            }
            if r + 1 < h {
                visit(i + w);
            }
            if c > 0 {
                visit(i - 1);
            }
            if c + 1 < w {
                visit(i + 1);
            }
        }
    }
    Ok((labels, n))
}

/// Statistics per component; index `k` describes label `k + 1`.
#[derive(Debug, Clone, PartialEq)]
pub struct ComponentStats {
    pub count: Vec<usize>,
    /// Mean of finite values (NaN if the component has none).
    pub mean: Vec<f64>,
    /// Max of finite values (NaN if the component has none).
    pub max: Vec<f64>,
}

/// One-pass count / mean / max of `values` for labels `1..=n`.
pub fn component_stats(labels: &[i32], values: &[f64], n: usize) -> Result<ComponentStats, Error> {
    if labels.len() != values.len() {
        return Err(Error::Shape(format!(
            "labels ({}) and values ({}) differ in length",
            labels.len(),
            values.len()
        )));
    }
    let mut count = vec![0usize; n];
    let mut finite = vec![0usize; n];
    let mut sum = vec![0.0f64; n];
    let mut max = vec![f64::NEG_INFINITY; n];
    for (&l, &v) in labels.iter().zip(values) {
        if l <= 0 {
            continue;
        }
        let k = (l - 1) as usize;
        if k >= n {
            return Err(Error::Invalid(format!("label {l} is larger than n = {n}")));
        }
        count[k] += 1;
        if v.is_finite() {
            finite[k] += 1;
            sum[k] += v;
            if v > max[k] {
                max[k] = v;
            }
        }
    }
    let mean = (0..n)
        .map(|k| if finite[k] > 0 { sum[k] / finite[k] as f64 } else { f64::NAN })
        .collect();
    let max = max.into_iter().map(|m| if m.is_finite() { m } else { f64::NAN }).collect();
    Ok(ComponentStats { count, mean, max })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn labels_in_scan_order_with_4_connectivity() {
        // 1 1 0 1
        // 0 1 0 1
        // 1 0 0 0   (diagonal touch is NOT connected)
        let m = [true, true, false, true, false, true, false, true, true, false, false, false];
        let (l, n) = label_components(&m, 3, 4).unwrap();
        assert_eq!(n, 3);
        assert_eq!(l, vec![1, 1, 0, 2, 0, 1, 0, 2, 3, 0, 0, 0]);
    }

    #[test]
    fn stats_ignore_nan() {
        let labels = [1, 1, 2, 0, 2];
        let values = [0.2, 0.4, f64::NAN, 9.0, 0.9];
        let s = component_stats(&labels, &values, 2).unwrap();
        assert_eq!(s.count, vec![2, 2]);
        assert!((s.mean[0] - 0.3).abs() < 1e-12);
        assert_eq!(s.max[0], 0.4);
        assert_eq!(s.mean[1], 0.9);
        assert_eq!(s.max[1], 0.9);
    }
}
