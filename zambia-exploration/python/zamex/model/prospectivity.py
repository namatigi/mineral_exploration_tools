"""Mineral prospectivity model.

Approach: positive-unlabeled (PU) bagging (Mordelet & Vert, 2014). Known
occurrences are positives; every other cell is *unlabeled*, since most of
Zambia is unexplored rather than barren. Each bag trains a tree ensemble on
all positives versus a random sample of unlabeled cells; averaging over bags
gives the prospectivity score, and the spread across bags is an uncertainty
estimate. Unlabeled cells are scored only by bags that did not train on them.

Validation uses spatial block cross-validation (see spatial_cv.py) and
reports, besides ROC AUC, the share of held-out occurrence cells that fall in
the top 5/10/20 % of the area. A random map would score 5/10/20 %.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from rasterio.features import rasterize
from scipy.stats import rankdata
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

from zamex import progress
from zamex.config import Config, ModelSettings
from zamex.features import FeatureStack
from zamex.hub import Hub
from zamex.model.explain import drivers_text, explain_targets
from zamex.model.history import previous_report, record_run
from zamex.model.labels import cluster_positive_mask, positive_mask
from zamex.model.sampling import sampling_value, suggest_sites, target_line
from zamex.model.spatial_cv import assign_folds, block_ids
from zamex.model.targets import extract_targets
from zamex.plots import quicklook
from zamex.rasters import write_raster

#: Cells with fewer finite features than this share are left out of the model.
MIN_VALID_FRACTION = 0.5
CAPTURE_LEVELS = (5, 10, 20)


EXPLAIN_MODELS = 8  # final-model bags kept to explain the targets (memory: a few MB each)

@dataclass
class PUResult:
    score: np.ndarray
    std: np.ndarray
    importance: np.ndarray
    models: list = field(default_factory=list)  # the first few fitted models, when asked for (explanations)


def make_classifier(ms: ModelSettings, seed: int):
    if ms.algorithm == "random_forest":
        # scikit-learn >= 1.4 trees accept NaN, so coverage gaps need no imputation.
        return RandomForestClassifier(
            n_estimators=ms.n_estimators, min_samples_leaf=ms.min_samples_leaf,
            max_features="sqrt", n_jobs=-1, random_state=seed,
        )
    if ms.algorithm == "xgboost":
        try:
            from xgboost import XGBClassifier
        except ImportError as exc:
            raise ImportError("xgboost is optional: pip install '.[xgboost]'") from exc
        return XGBClassifier(
            n_estimators=ms.n_estimators, max_depth=5, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, n_jobs=-1, random_state=seed,
        )
    raise ValueError(f"unknown algorithm '{ms.algorithm}' (use random_forest or xgboost)")


def pu_bagging(X: np.ndarray, y: np.ndarray, ms: ModelSettings, rng: np.random.Generator,
               X_pred: np.ndarray | None = None, reliable: np.ndarray | None = None, keep: int = 0) -> PUResult:
    """Score ``X_pred`` (default: ``X`` itself, out-of-bag for sampled cells).

    ``reliable`` marks cells known to be barren (e.g. soil-tested background).
    They join every bag as negatives instead of waiting to be sampled from
    the unlabeled pool.
    """
    reliable = np.zeros(len(y), dtype=bool) if reliable is None else (np.asarray(reliable, bool) & (y == 0))
    pos = np.flatnonzero(y == 1)
    rel = np.flatnonzero(reliable)
    unl = np.flatnonzero((y == 0) & ~reliable)
    if len(pos) == 0 or len(unl) == 0:
        raise ValueError("PU bagging needs both positive and unlabeled cells")
    k = min(len(unl), max(1, ms.unlabeled_ratio * len(pos)))
    target = X if X_pred is None else X_pred
    n = len(target)
    sums, sq, cnt, all_sums = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
    importances = []
    labels = np.r_[np.ones(len(pos), dtype=int), np.zeros(len(rel) + k, dtype=int)]
    kept: list = []
    for _ in range(ms.n_bags):
        sample = rng.choice(unl, size=k, replace=False)
        clf = make_classifier(ms, int(rng.integers(2**31 - 1)))
        clf.fit(X[np.concatenate([pos, rel, sample])], labels)
        p = clf.predict_proba(target)[:, 1]
        use = np.ones(n, dtype=bool)
        if X_pred is None:
            use[sample] = False
        sums[use] += p[use]
        sq[use] += p[use] ** 2
        cnt[use] += 1
        all_sums += p
        importances.append(getattr(clf, "feature_importances_", np.full(X.shape[1], np.nan)))
        if len(kept) < keep:
            kept.append(clf)
        progress.advance(len(importances), ms.n_bags, "bagging rounds")
    safe = np.maximum(cnt, 1)
    mean = np.where(cnt > 0, sums / safe, all_sums / ms.n_bags)
    var = np.where(cnt > 1, sq / safe - (sums / safe) ** 2, 0.0)
    return PUResult(mean, np.sqrt(np.clip(var, 0.0, None)), np.nanmean(importances, axis=0), kept)


def percentile_rank(score: np.ndarray) -> np.ndarray:
    """0..1, where 0.95 means "higher than 95 % of the area"."""
    return rankdata(score) / len(score)


def cross_validate(X: np.ndarray, y: np.ndarray, folds: np.ndarray, ms: ModelSettings,
                   rng: np.random.Generator, reliable: np.ndarray | None = None) -> dict:
    ranks = np.full(len(y), np.nan)
    per_fold = []
    for f in range(ms.n_folds):
        tr, te = folds != f, folds == f
        if y[tr].sum() == 0 or y[te].sum() == 0 or (y[te] == 0).sum() == 0:
            per_fold.append({"fold": f, "skipped": "fold lacks positives or unlabeled cells"})
            continue
        with progress.stage(f"cross-validation fold {f + 1} of {ms.n_folds}", f + 1, ms.n_folds + 2):
            res = pu_bagging(X[tr], y[tr], ms, rng, X_pred=X[te],
                             reliable=None if reliable is None else reliable[tr])
        ranks[te] = percentile_rank(res.score)
        per_fold.append({
            "fold": f, "test_cells": int(te.sum()), "test_positive_cells": int(y[te].sum()),
            "auc": float(roc_auc_score(y[te], res.score)),
        })
    aucs = [p["auc"] for p in per_fold if "auc" in p]
    held_out_pos = np.isfinite(ranks) & (y == 1)
    capture = {
        f"top_{lvl}pct": float(np.mean(ranks[held_out_pos] >= 1 - lvl / 100)) if held_out_pos.any() else None
        for lvl in CAPTURE_LEVELS
    }
    return {
        "method": f"{ms.n_folds}-fold spatial block CV, {ms.block_size_m:.0f} m blocks",
        "mean_auc": float(np.mean(aucs)) if aucs else None,
        "capture_of_held_out_positives": capture,
        "folds": per_fold,
        "note": "AUC is positives vs unlabeled, a lower bound on true AUC; "
                "capture is the share of held-out occurrence cells inside the top x % of area",
    }


def run_model(cfg: Config, stack: FeatureStack | None = None, hub: Hub | None = None) -> dict:
    hub = hub or Hub(cfg)
    out_dir = cfg.path("outputs")
    out_dir.mkdir(parents=True, exist_ok=True)
    previous = previous_report(out_dir)  # a model trained before runs were recorded becomes run 1
    stack = stack or FeatureStack.load(out_dir / "features.tif")
    grid, ms = stack.grid, cfg.model
    rng = np.random.default_rng(ms.random_state)

    X_all = stack.table()
    valid = np.isfinite(X_all).mean(axis=1) >= MIN_VALID_FRACTION
    occ = hub.read_vector("occurrences")
    pos2d = positive_mask(occ, grid, ms.positive_buffer_m)
    n_occ_pos = int(pos2d.sum())
    # Stage-2 feedback: soil anomalies as extra positives, soil-tested background as reliable negatives.
    # Each anomaly cluster counts as one occurrence, not every sample in it (see cluster_positive_mask).
    for name in ms.extra_positive_layers:
        if hub.has_vector(name) and len(layer := hub.read_vector(name)):
            pos2d |= cluster_positive_mask(layer, grid, ms.positive_buffer_m)
    rel2d = np.zeros(grid.shape, dtype=bool)
    for name in ms.reliable_negative_layers:
        if hub.has_vector(name) and len(layer := hub.read_vector(name)):
            rel2d |= positive_mask(layer, grid, 0.0)
    rel2d &= ~pos2d
    pos, rel = pos2d.ravel(), rel2d.ravel()
    X, y = X_all[valid], pos[valid].astype(int)
    reliable = rel[valid] if rel.any() else None
    if y.sum() == 0:
        raise ValueError("no occurrence falls on a cell with enough data; check layer coverage")

    folds = assign_folds(block_ids(grid, ms.block_size_m).ravel()[valid], y, ms.n_folds, rng)
    cv = cross_validate(X, y, folds, ms, rng, reliable)
    with progress.stage("final model", ms.n_folds + 1, ms.n_folds + 2):
        final = pu_bagging(X, y, ms, rng, reliable=reliable, keep=EXPLAIN_MODELS)

    def to_map(v: np.ndarray) -> np.ndarray:
        m = np.full(grid.height * grid.width, np.nan)
        m[valid] = v
        return m.reshape(grid.shape)

    score_map, std_map = to_map(final.score), to_map(final.std)
    rank_map = to_map(percentile_rank(final.score))
    # Where new samples would teach the model most (model.sampling): near the target line, and uncertain.
    line = target_line(final.score, ms.target_top_pct)
    sample_map = sampling_value(score_map, std_map, line)
    prosp_path = write_raster(
        out_dir / "prospectivity.tif", grid, np.stack([score_map, std_map, rank_map, sample_map]),
        ["score", "uncertainty_std", "percentile_rank", "sample_next"],
    )

    targets = extract_targets(rank_map, score_map, std_map, grid, ms.target_top_pct, ms.min_target_cells, occ)
    # Why each target scores high (model.explain): its inputs set to the area's typical value, one at a time.
    explanations = pd.DataFrame(columns=["target_id", "feature", "label", "contribution", "target_value",
                                         "area_percentile", "unit"])
    if len(targets):
        with progress.stage("explaining the targets", ms.n_folds + 2, ms.n_folds + 2):
            codes = rasterize(((g, i + 1) for i, g in enumerate(targets.geometry)), out_shape=grid.shape,
                              transform=grid.transform, fill=0, dtype="int32").ravel()[valid]
            members = {tid: np.flatnonzero(codes == i + 1) for i, tid in enumerate(targets["target_id"])}
            explanations = explain_targets(final.models, X, stack.names, members)
        targets["drivers"] = [drivers_text(explanations, t) for t in targets["target_id"]]
    sampled = np.zeros(grid.shape, dtype=bool)  # ground already soil-sampled tells the model nothing new
    if hub.has_vector("soil_samples") and len(soil := hub.read_vector("soil_samples")):
        sampled = positive_mask(soil, grid, cfg.field.line_spacing_m)
    suggestions = suggest_sites(sample_map, score_map, std_map, grid, line, ms.sample_suggestions,
                                max(ms.sample_spacing_m, 3 * grid.res), exclude=pos2d | sampled, targets=targets)
    suggestions_path = out_dir / "sample_next.gpkg"
    suggestions_path.unlink(missing_ok=True)
    if len(suggestions):
        suggestions.to_file(suggestions_path, layer="sample_next", driver="GPKG")
    explanations_path = out_dir / "target_explanations.csv"
    explanations.to_csv(explanations_path, index=False)
    targets_path = out_dir / "targets.gpkg"
    targets_path.unlink(missing_ok=True)
    if len(targets):
        targets.to_file(targets_path, layer="targets", driver="GPKG")

    importance = (pd.DataFrame({"feature": stack.names, "importance": final.importance})
                  .sort_values("importance", ascending=False))
    importance.to_csv(out_dir / "feature_importance.csv", index=False)

    png = quicklook(out_dir / "prospectivity.png", grid, score_map, targets, occ,
                    title=f"{cfg.name}: {ms.commodity} prospectivity")

    report = {
        "area": cfg.name,
        "commodity": ms.commodity,
        "grid": {"crs": grid.crs, "resolution_m": grid.res, "rows": grid.height, "cols": grid.width},
        "cells_modelled": int(valid.sum()),
        "positive_cells": int(y.sum()),
        "positive_cells_from_occurrences": n_occ_pos,
        "reliable_negative_cells": int(reliable.sum()) if reliable is not None else 0,
        "occurrences": int(len(occ)),
        "features": stack.names,
        "settings": {  # what this model was trained with (zamex Desktop compares them with the current options)
            "algorithm": ms.algorithm, "n_bags": ms.n_bags, "n_estimators": ms.n_estimators,
            "extra_positive_layers": list(ms.extra_positive_layers),
            "reliable_negative_layers": list(ms.reliable_negative_layers),
        },
        "top_features": importance.head(5)["feature"].tolist(),
        "cross_validation": cv,
        "targets": {
            "count": int(len(targets)),
            "new": int((targets["status"] == "new target").sum()) if len(targets) else 0,
            "top_pct_of_area": ms.target_top_pct,
        },
        "outputs": {
            "prospectivity": str(prosp_path), "targets": str(targets_path) if len(targets) else None,
            "feature_importance": str(out_dir / "feature_importance.csv"), "map": str(png),
            "explanations": str(explanations_path),
            "sample_next": str(suggestions_path) if len(suggestions) else None,
        },
        "target_line": round(line, 4),
    }
    report["run"] = record_run(out_dir, report, previous)  # model_runs.jsonl: every run, for comparing them
    (out_dir / "model_report.json").write_text(json.dumps(report, indent=2))
    return report
