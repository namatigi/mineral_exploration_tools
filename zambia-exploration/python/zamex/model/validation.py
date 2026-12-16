"""How well the model finds deposits it was not shown, on real data (``zamex validate``).

Spatial cross-validation (run with every training) scores held-out *blocks* of ground. This asks the question an
exploration manager asks, per *deposit*:

* ``by="deposit"``: each known deposit is left out in turn (or in up to ``groups`` groups when there are many),
  the model is trained on the rest, and we see how high the left-out deposit ranks. A deposit is a group of
  occurrences whose positive buffers touch, so its neighbours can't give it away.
* ``by="year"``: the model is trained on discoveries up to ``before`` and tested on deposits found only later
  (needs a discovery-year column, ``occurrences.year_field``). Occurrences with no year are left out.

A left-out deposit becomes unexplored ground for that run, as if it had never been found; soil anomalies and
barren soil sites near it are left out too, so nothing about it leaks into training. Each run scores a sample of
the area plus the left-out deposits; a deposit's rank is the share of the area scoring higher than its best cell
("top 3 %"). A random map puts 5 / 10 / 20 % of deposits in the top 5 / 10 / 20 %.

Results: ``outputs/validation_<by>.json`` and ``.csv``."""

from __future__ import annotations

import dataclasses
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from zamex import progress
from zamex.config import Config
from zamex.features import FeatureStack
from zamex.hub import Hub
from zamex.model.labels import positive_mask
from zamex.model.prospectivity import CAPTURE_LEVELS, MIN_VALID_FRACTION, pu_bagging


def deposit_ids(occ, buffer_m: float) -> np.ndarray:
    """A deposit number per occurrence: occurrences whose ``buffer_m`` buffers touch belong to one deposit."""
    from shapely import STRtree
    from shapely.ops import unary_union

    if not len(occ):
        return np.zeros(0, dtype=int)
    zones = unary_union(list(occ.geometry.buffer(max(buffer_m, 1.0))))
    polys = list(getattr(zones, "geoms", [zones]))
    tree = STRtree(polys)
    return np.array([int(tree.query(p, predicate="intersects")[0]) for p in occ.geometry]) + 1


def validate(cfg: Config, by: str = "deposit", year_field: str | None = None, before: int | None = None,
             groups: int = 20, n_bags: int | None = None, sample: int = 50_000,
             stack: FeatureStack | None = None, hub: Hub | None = None) -> dict:
    if by not in ("deposit", "year"):
        raise ValueError("by must be 'deposit' or 'year'")
    hub = hub or Hub(cfg)
    out_dir = cfg.path("outputs")
    stack = stack or FeatureStack.load(out_dir / "features.tif")
    grid = stack.grid
    ms = dataclasses.replace(cfg.model, n_bags=n_bags or cfg.model.n_bags)
    rng = np.random.default_rng(ms.random_state)

    X_all = stack.table()
    valid = np.isfinite(X_all).mean(axis=1) >= MIN_VALID_FRACTION
    X = X_all[valid]
    row_of_cell = np.full(valid.size, -1)
    row_of_cell[valid] = np.arange(valid.sum())
    occ = hub.read_vector("occurrences").reset_index(drop=True)
    if not len(occ):
        raise ValueError("no occurrences in the hub; run `zamex ingest` first")
    occ["deposit"] = deposit_ids(occ, ms.positive_buffer_m)
    rows, cols, inside = grid.rowcol(occ.geometry.x.to_numpy(), occ.geometry.y.to_numpy())
    occ["row"] = np.where(inside, row_of_cell[np.where(inside, rows * grid.width + cols, 0)], -1)

    extra = np.zeros(grid.shape, dtype=bool)  # the same stage-2 feedback the model uses
    for name in ms.extra_positive_layers:
        if hub.has_vector(name) and len(layer := hub.read_vector(name)):
            extra |= positive_mask(layer, grid, ms.positive_buffer_m)
    barren = np.zeros(grid.shape, dtype=bool)
    for name in ms.reliable_negative_layers:
        if hub.has_vector(name) and len(layer := hub.read_vector(name)):
            barren |= positive_mask(layer, grid, 0.0)

    usable = np.ones(len(occ), dtype=bool)  # occurrences the runs may use at all
    train_ok = usable  # ... and may train on
    note = ""
    if by == "deposit":
        ids = rng.permutation(occ["deposit"].unique())
        runs = [set(part.tolist()) for part in np.array_split(ids, min(groups, len(ids))) if len(part)]
        method = ("each known deposit left out in turn" if len(runs) == len(ids)
                  else f"{len(ids)} deposits left out in {len(runs)} groups")
    else:
        field = year_field or (cfg.occurrences.year_field if cfg.occurrences else None)
        if not field or field not in occ.columns:
            raise ValueError(f"--by year needs the occurrences' discovery-year column (set occurrences.year_field or "
                             f"pass --year-col); columns are {[c for c in occ.columns if c != 'geometry']}")
        if before is None:
            raise ValueError("--by year needs --before YEAR")
        years = pd.to_numeric(occ[field], errors="coerce")
        usable = years.notna().to_numpy()
        later = (years > before).to_numpy()
        test = {d for d, g in occ[usable].groupby("deposit") if later[g.index].all()}
        train_ok = usable & ~later  # only what was known by then
        if not test:
            raise ValueError(f"no deposit was found only after {before}")
        runs = [test]
        method = f"trained on discoveries up to {before}, tested on deposits found later"
        if (~usable).any():
            note = f"{int((~usable).sum())} occurrences without a year were left out"

    results = []
    for i, held in enumerate(runs):
        with progress.stage(f"validation run {i + 1} of {len(runs)}", i + 1, len(runs)):
            out = occ["deposit"].isin(held).to_numpy()
            zone = positive_mask(occ[out], grid, 2 * ms.positive_buffer_m)
            pos2d = positive_mask(occ[train_ok & ~out], grid, ms.positive_buffer_m) | (extra & ~zone)
            rel2d = barren & ~zone & ~pos2d
            y = pos2d.ravel()[valid].astype(int)
            if y.sum() == 0:
                continue
            reliable = rel2d.ravel()[valid] if rel2d.any() else None
            held_rows = occ.loc[out & (occ["row"] >= 0).to_numpy(), "row"].to_numpy()
            sample_rows = rng.choice(len(X), size=min(sample, len(X)), replace=False)
            pred_rows = np.unique(np.concatenate([sample_rows, held_rows]))
            res = pu_bagging(X, y, ms, rng, X_pred=X[pred_rows], reliable=reliable)
            score = np.full(len(X), np.nan)
            score[pred_rows] = res.score
            ref = np.sort(score[sample_rows])
            for d in sorted(held):
                members = occ[occ["deposit"] == d]
                d_rows = members.loc[members["row"] >= 0, "row"].to_numpy()
                best = float(np.nanmax(score[d_rows])) if len(d_rows) else np.nan
                top = 100.0 * (1 - np.searchsorted(ref, best, side="right") / len(ref)) if best == best else np.nan
                results.append({
                    "deposit": int(d), "names": ", ".join(members["name"].astype(str)) if "name" in members else "",
                    "occurrences": int(len(members)),
                    "year": (int(pd.to_numeric(members[field], errors="coerce").min()) if by == "year" else None),
                    "top_pct": None if top != top else round(top, 2),
                })

    table = pd.DataFrame(results, columns=["deposit", "names", "occurrences", "year", "top_pct"])
    ranked = table["top_pct"].dropna().astype(float)
    table = table.sort_values("top_pct", na_position="last")
    records = table.astype(object).where(table.notna(), None).to_dict("records")
    report = {
        "by": by, "method": method, "note": note,
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "deposits": int(len(ranked)), "outside_the_model": int(table["top_pct"].isna().sum()),
        "capture": {f"top_{lvl}pct": float((ranked <= lvl).mean()) if len(ranked) else None
                    for lvl in CAPTURE_LEVELS},
        "median_top_pct": float(ranked.median()) if len(ranked) else None,
        "settings": {"n_bags": ms.n_bags, "runs": len(runs), "sample_cells": int(min(sample, len(X))),
                     "before": before, "algorithm": ms.algorithm},
        "by_deposit": records,
    }
    (out_dir / f"validation_{by}.json").write_text(json.dumps(report, indent=2, default=_plain))
    table.to_csv(out_dir / f"validation_{by}.csv", index=False)
    return report


def _plain(v):
    """numpy numbers in the report as plain JSON numbers."""
    return v.item() if hasattr(v, "item") else str(v)
