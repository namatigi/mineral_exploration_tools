"""Quick-look map of the prospectivity result (matplotlib)."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from zamex.grid import Grid  # noqa: E402


def quicklook(path, grid: Grid, score_map: np.ndarray, targets: gpd.GeoDataFrame,
              occurrences: gpd.GeoDataFrame, title: str = "", label_top: int = 10) -> Path:
    xmin, ymin, xmax, ymax = grid.bounds
    fig, ax = plt.subplots(figsize=(9, 8))
    im = ax.imshow(score_map, extent=(xmin, xmax, ymin, ymax), cmap="magma", vmin=0, vmax=1,
                   interpolation="nearest")
    if len(targets):
        targets.boundary.plot(ax=ax, color="#33d6ff", linewidth=0.9)
        for _, t in targets.head(label_top).iterrows():
            p = t.geometry.representative_point()
            ax.annotate(t.target_id, (p.x, p.y), color="white", fontsize=8, ha="center",
                        va="center", weight="bold")
    if len(occurrences):
        occ = occurrences.to_crs(grid.crs)
        ax.scatter(occ.geometry.x, occ.geometry.y, marker="^", s=28, c="#7CFC00",
                   edgecolors="black", linewidths=0.5, label="known occurrences", zorder=3)
        ax.legend(loc="lower right", fontsize=8)
    fig.colorbar(im, ax=ax, shrink=0.8, label="prospectivity score (PU-bagged probability)")
    ax.set_title(title or "Prospectivity")
    ax.set_xlabel(f"Easting (m, {grid.crs})")
    ax.set_ylabel("Northing (m)")
    ax.ticklabel_format(style="plain", useOffset=False)
    ax.tick_params(labelsize=7)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path
