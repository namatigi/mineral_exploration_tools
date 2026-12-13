"""The Rust kernels, checked against independent NumPy/SciPy references."""

import numpy as np
import pytest
from scipy import ndimage

from zamex import kernels


def test_distance_transform_matches_scipy():
    rng = np.random.default_rng(0)
    mask = rng.random((120, 90)) < 0.01
    ours = kernels.distance_transform(mask, 25.0)
    ref = ndimage.distance_transform_edt(~mask) * 25.0
    np.testing.assert_allclose(ours, ref, atol=1e-9)


def test_distance_transform_accepts_non_contiguous_input():
    rng = np.random.default_rng(1)
    mask = (rng.random((60, 80)) < 0.02).T  # Fortran-ordered view
    np.testing.assert_allclose(kernels.distance_transform(mask, 1.0), ndimage.distance_transform_edt(~mask))


def test_ratio_and_ndvi_any_shape():
    a = np.array([2.0, 1.0, np.nan, 0.6])
    b = np.array([1.0, 0.0, 1.0, 0.2])
    r = kernels.ratio(a, b)
    assert r.shape == a.shape
    np.testing.assert_allclose(r, [2.0, np.nan, np.nan, 3.0], equal_nan=True)
    nd = kernels.normalized_difference(a, b)
    np.testing.assert_allclose(nd[[0, 3]], [1 / 3, 0.5])
    with pytest.raises(ValueError):
        kernels.ratio(np.ones(3), np.ones(4))


def test_horizontal_gradient_matches_numpy():
    rng = np.random.default_rng(2)
    f = rng.normal(size=(40, 55)).cumsum(axis=0).cumsum(axis=1)
    gy, gx = np.gradient(f, 30.0)
    np.testing.assert_allclose(kernels.horizontal_gradient(f, 30.0), np.hypot(gx, gy), rtol=1e-12)


def test_labels_match_scipy():
    rng = np.random.default_rng(3)
    mask = ndimage.binary_opening(rng.random((80, 70)) < 0.45)
    ours, n = kernels.label_components(mask)
    ref, n_ref = ndimage.label(mask)  # default structure = 4-connectivity
    assert n == n_ref
    np.testing.assert_array_equal(ours, ref)
    count, mean, mx = kernels.component_stats(ours, np.where(mask, 1.0, np.nan), n)
    np.testing.assert_array_equal(count, np.bincount(ref.ravel())[1:])
    assert np.all(mean == 1.0) and np.all(mx == 1.0)


def test_survey_plan_and_sorties():
    square = [(0, 0), (2000, 0), (2000, 2000), (0, 2000)]
    plan = kernels.plan_lawnmower(square, 100, 0, overshoot_m=50)
    assert plan["n_lines"] == 20
    assert plan["line_length_m"] == pytest.approx(20 * 2100)
    home = (1000.0, -200.0)
    sorties = kernels.split_sorties(plan["waypoints"], home, 12_000)
    assert sum(len(s) for s in sorties) == len(plan["waypoints"])
    assert all(kernels.sortie_length(s, home) <= 12_000 for s in sorties)
    with pytest.raises(ValueError, match="battery"):
        kernels.split_sorties(plan["waypoints"], home, 1000)
    assert kernels.points_in_polygon([(10, 10), (5000, 10)], square).tolist() == [True, False]
