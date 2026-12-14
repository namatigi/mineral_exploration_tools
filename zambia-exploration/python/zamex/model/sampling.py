"""Where new samples would teach the model most.

A cell is worth sampling when the model can't tell which side of the target line it is on: its score is close to
the score that makes a target, and the bagging rounds disagree about it. The ``sample_next`` value is the chance
that the cell's score is really on the other side of that line, given its spread across the bagging rounds:

    sample_next = 2 × P(Z > |score − line| / spread)

1 on the line itself; about 0.3 one spread away; near 0 for cells that are clearly in or clearly out. A soil line
or a drone line over such ground settles the question either way, which is what moves targets on or off the map.
The middle of a strong target and clearly quiet ground both score near 0: sampling there would change little.

``suggest_sites`` ranks cells by how far their 95 % range reaches across the line (the "straddle" rule of
Bryan et al., 2005: 1.96 × spread − |score − line|), so that among cells near the line the most uncertain come
first. It keeps the best of them, spread apart, away from known occurrences and from ground already soil-sampled."""

from __future__ import annotations

import geopandas as gpd
import numpy as np
from scipy.stats import norm
from shapely.geometry import Point

from zamex.grid import Grid

COLUMNS = ["rank", "straddle", "sample_value", "score", "uncertainty", "line", "near_target", "reason", "geometry"]


def target_line(score: np.ndarray, top_pct: float) -> float:
    """The score that makes a target: the top ``top_pct`` % of the area scores at least this."""
    s = score[np.isfinite(score)]
    return float(np.quantile(s, 1 - top_pct / 100.0)) if len(s) else float("nan")


def sampling_value(score: np.ndarray, std: np.ndarray, line: float) -> np.ndarray:
    """The chance each cell is on the other side of the target line (NaN where the model has no score)."""
    spread = np.maximum(np.nan_to_num(std, nan=0.0), 1e-3)  # a spread of 0 would make every cell certain
    value = 2 * norm.sf(np.abs(score - line) / spread)
    return np.where(np.isfinite(score), value, np.nan)


def suggest_sites(value: np.ndarray, score: np.ndarray, std: np.ndarray, grid: Grid, line: float, n: int,
                  spacing_m: float, exclude: np.ndarray | None = None,
                  targets: gpd.GeoDataFrame | None = None) -> gpd.GeoDataFrame:
    """The ``n`` best cells to sample, at least ``spacing_m`` apart, skipping ``exclude`` (known occurrences,
    ground already sampled)."""
    straddle = 1.96 * np.nan_to_num(std, nan=0.0) - np.abs(score - line)
    v = np.where(np.isfinite(score), straddle, -1.0)
    if exclude is not None:
        v = np.where(exclude, -1.0, v)
    order = np.argsort(v, axis=None)[::-1]
    X, Y = grid.cell_centers()
    picked: list[tuple[float, float, int]] = []
    for flat in order:
        if v.flat[flat] <= 0 or len(picked) >= n:  # the 95 % range doesn't reach the line: fairly sure either way
            break
        x, y = X.flat[flat], Y.flat[flat]
        if all((x - px) ** 2 + (y - py) ** 2 >= spacing_m ** 2 for px, py, _ in picked):
            picked.append((x, y, flat))
    rows = []
    for i, (x, y, flat) in enumerate(picked):
        s, sd = float(score.flat[flat]), float(std.flat[flat])
        near = ""
        if targets is not None and len(targets):
            d = targets.distance(Point(x, y))
            if d.min() <= spacing_m:
                near = str(targets["target_id"].iloc[int(np.argmin(d.to_numpy()))])
        lo, hi = max(s - 1.96 * sd, 0.0), min(s + 1.96 * sd, 1.0)
        side = "below" if s < line else "above"
        rows.append({"rank": i + 1, "straddle": round(float(v.flat[flat]), 3),
                     "sample_value": round(float(value.flat[flat]), 3), "score": round(s, 3),
                     "uncertainty": round(sd, 3), "line": round(line, 3), "near_target": near,
                     "reason": f"score {s:.2f}, {side} the target line {line:.2f}, but the bagging rounds put it "
                               f"anywhere from {lo:.2f} to {hi:.2f}",
                     "geometry": Point(x, y)})
    return gpd.GeoDataFrame(rows, columns=COLUMNS, geometry="geometry", crs=grid.crs)
