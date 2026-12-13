"""NumPy-friendly access to the Rust kernels in ``zamex._core``.

Rust does the per-cell work (in parallel, with the GIL released); these
wrappers only fix dtypes and shapes so callers can pass any array-like.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np

try:
    from zamex import _core
except ImportError as exc:  # pragma: no cover - only hit when the extension is not built
    raise ImportError(
        "The Rust extension zamex._core is not built. From the project folder run:\n"
        "    .venv/bin/maturin develop --uv --release\n"
        "(needs a Rust toolchain: https://rustup.rs)"
    ) from exc

Point = tuple[float, float]


def _as_2d(a: np.ndarray) -> np.ndarray:
    return a if a.ndim == 2 else a.reshape(1, -1)


def distance_transform(mask: np.ndarray, cell_size: float) -> np.ndarray:
    """Distance (map units) from each cell to the nearest True cell; +inf if none."""
    m = np.asarray(mask, dtype=bool)
    if m.ndim != 2:
        raise ValueError("mask must be 2-D")
    return _core.distance_transform(m, float(cell_size))


def ratio(a, b, eps: float = 1e-9) -> np.ndarray:
    """a / b, NaN where an input is missing or |b| <= eps (any matching shapes)."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    if a.shape != b.shape:
        raise ValueError(f"shape mismatch {a.shape} vs {b.shape}")
    return _core.ratio(_as_2d(a), _as_2d(b), eps).reshape(a.shape)


def normalized_difference(a, b, eps: float = 1e-9) -> np.ndarray:
    """(a - b) / (a + b), NaN where undefined (any matching shapes)."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    if a.shape != b.shape:
        raise ValueError(f"shape mismatch {a.shape} vs {b.shape}")
    return _core.normalized_difference(_as_2d(a), _as_2d(b), eps).reshape(a.shape)


def horizontal_gradient(data: np.ndarray, cell_size: float) -> np.ndarray:
    """Horizontal gradient magnitude per map unit (same stencil as numpy.gradient)."""
    d = np.asarray(data, dtype=np.float64)
    if d.ndim != 2:
        raise ValueError("data must be 2-D")
    return _core.horizontal_gradient(d, float(cell_size))


def contacts(codes: np.ndarray) -> np.ndarray:
    """Cells that touch a different non-zero unit code (4-neighbour)."""
    c = np.asarray(codes, dtype=np.int32)
    if c.ndim != 2:
        raise ValueError("codes must be 2-D")
    return _core.contacts(c)


def label_components(mask: np.ndarray) -> tuple[np.ndarray, int]:
    """4-connected labels 1..n in scan order (0 = background) and n."""
    m = np.asarray(mask, dtype=bool)
    if m.ndim != 2:
        raise ValueError("mask must be 2-D")
    return _core.label_components(m)


def component_stats(labels: np.ndarray, values: np.ndarray, n: int):
    """(count, mean, max) of finite values per label; index k is label k + 1."""
    return _core.component_stats(
        np.ascontiguousarray(labels, dtype=np.int32).ravel(),
        np.ascontiguousarray(values, dtype=np.float64).ravel(),
        int(n),
    )


def grid_idw(xs, ys, values, grid, radius_m: float, power: float = 2.0, min_points: int = 3) -> np.ndarray:
    """Inverse-distance-weighted raster on ``grid`` (a zamex.grid.Grid) from
    scattered readings in the grid's CRS. Cells with fewer than ``min_points``
    readings within ``radius_m`` are NaN."""
    f = lambda a: np.ascontiguousarray(a, dtype=np.float64).ravel()  # noqa: E731
    return _core.grid_idw(
        f(xs), f(ys), f(values), float(grid.transform.c), float(grid.transform.f), float(grid.res),
        int(grid.width), int(grid.height), float(radius_m), float(power), int(min_points),
    )


def _points(coords: Sequence[Sequence[float]]) -> list[Point]:
    return [(float(p[0]), float(p[1])) for p in coords]


def plan_lawnmower(polygon, spacing_m: float, heading_deg: float, overshoot_m: float = 0.0) -> dict:
    """Parallel survey lines across a polygon given in projected metres.

    Returns a dict with ``waypoints`` (start/end pairs, boustrophedon order),
    ``n_lines``, ``line_length_m`` and ``transit_length_m``.
    """
    wp, n_lines, line_m, transit_m = _core.plan_lawnmower(
        _points(polygon), float(spacing_m), float(heading_deg), float(overshoot_m)
    )
    return {"waypoints": wp, "n_lines": n_lines, "line_length_m": line_m, "transit_length_m": transit_m}


def sample_grid(polygon, line_spacing_m: float, station_spacing_m: float, heading_deg: float,
                stagger: bool = False) -> list[tuple[float, float, int, int]]:
    """Soil-sampling sites inside a polygon (projected metres) as
    (x, y, line, station). Lines run along ``heading_deg``; line and station
    numbers are global grid indices, stable for a given spacing and heading."""
    return _core.sample_grid(_points(polygon), float(line_spacing_m), float(station_spacing_m),
                             float(heading_deg), bool(stagger))


def split_sorties(waypoints, home: Point, max_distance_m: float) -> list[list[Point]]:
    """Split start/end waypoint pairs into sorties that each fit one battery."""
    return _core.split_sorties(_points(waypoints), (float(home[0]), float(home[1])), float(max_distance_m))


def sortie_length(sortie, home: Point) -> float:
    """Distance flown: home → waypoints → home."""
    return _core.sortie_length(_points(sortie), (float(home[0]), float(home[1])))


def points_in_polygon(points, polygon) -> np.ndarray:
    """Even-odd point-in-polygon test (geofence check)."""
    return np.asarray(_core.points_in_polygon(_points(points), _points(polygon)), dtype=bool)
