//! Python bindings for zamex-core, imported as `zamex._core`.
//!
//! Each wrapper copies the NumPy input into a Rust buffer, releases the GIL
//! while the Rust kernel runs (so other Python threads keep working), and
//! returns a new NumPy array. Errors become Python `ValueError`s.
//!
//! Python code should call these through `zamex.kernels`, which also handles
//! dtype conversion and documents each function.

use pyo3::prelude::*;

#[pymodule]
mod _core {
    use numpy::ndarray::Array2;
    use numpy::{Element, IntoPyArray, PyArray1, PyArray2, PyReadonlyArray1, PyReadonlyArray2};
    use pyo3::exceptions::PyValueError;
    use pyo3::prelude::*;
    use zamex_core::{edt, labels, raster, survey};

    type Pt = (f64, f64);

    fn err(e: zamex_core::Error) -> PyErr {
        PyValueError::new_err(e.to_string())
    }

    /// Copy a 2-D array (any memory layout) into a row-major Vec.
    fn flat<T: Element + Copy>(a: &PyReadonlyArray2<'_, T>) -> (Vec<T>, usize, usize) {
        let v = a.as_array();
        let (h, w) = v.dim();
        (v.iter().copied().collect(), h, w)
    }

    fn to_2d<T: Element>(py: Python<'_>, data: Vec<T>, h: usize, w: usize) -> PyResult<Bound<'_, PyArray2<T>>> {
        Array2::from_shape_vec((h, w), data)
            .map(|a| a.into_pyarray(py))
            .map_err(|e| PyValueError::new_err(e.to_string()))
    }

    /// Euclidean distance (map units) from each cell to the nearest True cell.
    #[pyfunction]
    fn distance_transform<'py>(
        py: Python<'py>,
        mask: PyReadonlyArray2<'py, bool>,
        cell_size: f64,
    ) -> PyResult<Bound<'py, PyArray2<f64>>> {
        let (m, h, w) = flat(&mask);
        let out = py.detach(|| edt::distance_transform(&m, h, w, cell_size)).map_err(err)?;
        to_2d(py, out, h, w)
    }

    /// a / b with NaN where an input is missing or |b| <= eps.
    #[pyfunction]
    #[pyo3(signature = (a, b, eps = 1e-9))]
    fn ratio<'py>(
        py: Python<'py>,
        a: PyReadonlyArray2<'py, f64>,
        b: PyReadonlyArray2<'py, f64>,
        eps: f64,
    ) -> PyResult<Bound<'py, PyArray2<f64>>> {
        let (av, h, w) = flat(&a);
        let (bv, hb, wb) = flat(&b);
        if (h, w) != (hb, wb) {
            return Err(PyValueError::new_err(format!("shape mismatch: {h}x{w} vs {hb}x{wb}")));
        }
        let out = py.detach(|| raster::ratio(&av, &bv, eps)).map_err(err)?;
        to_2d(py, out, h, w)
    }

    /// (a - b) / (a + b) with NaN where undefined.
    #[pyfunction]
    #[pyo3(signature = (a, b, eps = 1e-9))]
    fn normalized_difference<'py>(
        py: Python<'py>,
        a: PyReadonlyArray2<'py, f64>,
        b: PyReadonlyArray2<'py, f64>,
        eps: f64,
    ) -> PyResult<Bound<'py, PyArray2<f64>>> {
        let (av, h, w) = flat(&a);
        let (bv, hb, wb) = flat(&b);
        if (h, w) != (hb, wb) {
            return Err(PyValueError::new_err(format!("shape mismatch: {h}x{w} vs {hb}x{wb}")));
        }
        let out = py.detach(|| raster::normalized_difference(&av, &bv, eps)).map_err(err)?;
        to_2d(py, out, h, w)
    }

    /// Horizontal gradient magnitude per map unit (numpy.gradient stencil).
    #[pyfunction]
    fn horizontal_gradient<'py>(
        py: Python<'py>,
        data: PyReadonlyArray2<'py, f64>,
        cell_size: f64,
    ) -> PyResult<Bound<'py, PyArray2<f64>>> {
        let (d, h, w) = flat(&data);
        let out = py.detach(|| raster::horizontal_gradient(&d, h, w, cell_size)).map_err(err)?;
        to_2d(py, out, h, w)
    }

    /// Cells touching a different non-zero unit code (4-neighbour).
    #[pyfunction]
    fn contacts<'py>(py: Python<'py>, codes: PyReadonlyArray2<'py, i32>) -> PyResult<Bound<'py, PyArray2<bool>>> {
        let (c, h, w) = flat(&codes);
        let out = py.detach(|| raster::contacts(&c, h, w)).map_err(err)?;
        to_2d(py, out, h, w)
    }

    /// 4-connected component labels (1..n, scan order) and the count n.
    #[pyfunction]
    fn label_components<'py>(
        py: Python<'py>,
        mask: PyReadonlyArray2<'py, bool>,
    ) -> PyResult<(Bound<'py, PyArray2<i32>>, usize)> {
        let (m, h, w) = flat(&mask);
        let (labels, n) = py.detach(|| labels::label_components(&m, h, w)).map_err(err)?;
        Ok((to_2d(py, labels, h, w)?, n))
    }

    /// Per-label (count, mean, max) of finite values; index k is label k + 1.
    #[pyfunction]
    #[allow(clippy::type_complexity)]
    fn component_stats<'py>(
        py: Python<'py>,
        labels: PyReadonlyArray1<'py, i32>,
        values: PyReadonlyArray1<'py, f64>,
        n: usize,
    ) -> PyResult<(Bound<'py, PyArray1<i64>>, Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>)> {
        let l: Vec<i32> = labels.as_array().iter().copied().collect();
        let v: Vec<f64> = values.as_array().iter().copied().collect();
        let s = py.detach(|| labels::component_stats(&l, &v, n)).map_err(err)?;
        let count: Vec<i64> = s.count.into_iter().map(|c| c as i64).collect();
        Ok((PyArray1::from_vec(py, count), PyArray1::from_vec(py, s.mean), PyArray1::from_vec(py, s.max)))
    }

    /// Inverse-distance-weighted grid of scattered readings (projected metres).
    /// x0 / y0 are the west / north edges of the output raster.
    #[pyfunction]
    #[allow(clippy::too_many_arguments)]
    #[pyo3(signature = (xs, ys, values, x0, y0, cell, width, height, radius, power = 2.0, min_points = 3))]
    fn grid_idw<'py>(
        py: Python<'py>,
        xs: PyReadonlyArray1<'py, f64>,
        ys: PyReadonlyArray1<'py, f64>,
        values: PyReadonlyArray1<'py, f64>,
        x0: f64,
        y0: f64,
        cell: f64,
        width: usize,
        height: usize,
        radius: f64,
        power: f64,
        min_points: usize,
    ) -> PyResult<Bound<'py, PyArray2<f64>>> {
        let (x, y, v): (Vec<f64>, Vec<f64>, Vec<f64>) = (
            xs.as_array().iter().copied().collect(),
            ys.as_array().iter().copied().collect(),
            values.as_array().iter().copied().collect(),
        );
        let spec = zamex_core::gridding::GridSpec { x0, y0, cell, width, height };
        let out = py.detach(|| zamex_core::gridding::idw(&x, &y, &v, &spec, radius, power, min_points)).map_err(err)?;
        to_2d(py, out, height, width)
    }

    /// Soil-sampling sites inside a polygon: (x, y, line, station) with global
    /// line/station indices for the given spacing and heading.
    #[pyfunction]
    #[pyo3(signature = (polygon, line_spacing, station_spacing, heading_deg, stagger = false))]
    fn sample_grid(
        polygon: Vec<Pt>,
        line_spacing: f64,
        station_spacing: f64,
        heading_deg: f64,
        stagger: bool,
    ) -> PyResult<Vec<(f64, f64, i32, i32)>> {
        let sites = zamex_core::sampling::grid_in_polygon(&polygon, line_spacing, station_spacing, heading_deg, stagger)
            .map_err(err)?;
        Ok(sites.into_iter().map(|s| (s.x, s.y, s.line, s.station)).collect())
    }

    /// Lawnmower survey over a polygon (projected metres).
    /// Returns (waypoints, n_lines, line_length_m, transit_length_m).
    #[pyfunction]
    #[pyo3(signature = (polygon, spacing_m, heading_deg, overshoot_m = 0.0))]
    fn plan_lawnmower(
        polygon: Vec<Pt>,
        spacing_m: f64,
        heading_deg: f64,
        overshoot_m: f64,
    ) -> PyResult<(Vec<Pt>, usize, f64, f64)> {
        let p = survey::plan_lawnmower(&polygon, spacing_m, heading_deg, overshoot_m).map_err(err)?;
        Ok((p.waypoints, p.n_lines, p.line_length_m, p.transit_length_m))
    }

    /// Split (start, end) waypoint pairs into battery-sized sorties from home.
    #[pyfunction]
    fn split_sorties(waypoints: Vec<Pt>, home: Pt, max_distance_m: f64) -> PyResult<Vec<Vec<Pt>>> {
        survey::split_sorties(&waypoints, home, max_distance_m).map_err(err)
    }

    /// Distance flown for one sortie: home → waypoints → home.
    #[pyfunction]
    fn sortie_length(sortie: Vec<Pt>, home: Pt) -> f64 {
        survey::sortie_length(&sortie, home)
    }

    /// Even-odd point-in-polygon test (geofence check).
    #[pyfunction]
    fn points_in_polygon(points: Vec<Pt>, polygon: Vec<Pt>) -> PyResult<Vec<bool>> {
        survey::points_in_polygon(&points, &polygon).map_err(err)
    }
}
