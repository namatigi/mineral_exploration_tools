"""Why a target scores high: each input's contribution to that target's score.

For every target, each input in turn is set to the area's typical value (its median; for the geological map, the
most common unit) in the target's cells, and the target is scored again with the trained models. The drop in its
mean score is that input's contribution: "if T004's magnetic tilt were typical of the area, it would score 0.21
lower". A negative contribution means the input holds the target back. This works the same for random forest and
XGBoost, and the geological map's one-hot unit columns count as one input.

Results go to ``outputs/target_explanations.csv``: target_id, feature, label, contribution, target_value (the
target's median), area_percentile (share of the area at or below that value), unit (the target's most common map
unit, for the geological map)."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from zamex import progress

MAP_UNIT = "geological map unit"
NAMES = {"dist_fault_m": "distance to faults", "dist_contact_m": "distance to unit contacts",
         "dist_fault_intersection_m": "distance to fault intersections", "dist_fault_bend_m": "distance to fault bends"}
DERIVATIVES = {"hgm": "horizontal gradient", "tilt": "tilt", "vdr": "vertical derivative"}


def feature_label(name: str) -> str:
    """A readable name for a model input: dist_ore_shale_contact_m → distance to the ore shale contact."""
    if name == MAP_UNIT or name.startswith("lith_"):
        return MAP_UNIT
    if name in NAMES:
        return NAMES[name]
    if m := re.fullmatch(r"dist_(.+)_contact_m", name):
        return f"distance to the {m[1].replace('_', ' ')} contact"
    if m := re.fullmatch(r"(.+)_over_(.+)", name):
        return f"{m[1]} / {m[2]} ratio"
    base, _, suffix = name.rpartition("_")
    if base and suffix in DERIVATIVES:
        return f"{base} ({DERIVATIVES[suffix]})"
    return name


def _mean_score(models, X: np.ndarray) -> np.ndarray:
    return np.mean([m.predict_proba(X)[:, 1] for m in models], axis=0)


def explain_targets(models, X: np.ndarray, names: list[str], members: dict[str, np.ndarray]) -> pd.DataFrame:
    """``X``: the cells the model scored (rows) by input (columns); ``members``: target id → its rows in ``X``."""
    cols = ["target_id", "feature", "label", "contribution", "target_value", "area_percentile", "unit"]
    members = {t: r for t, r in members.items() if len(r)}
    if not models or not members:
        return pd.DataFrame(columns=cols)
    lith = [i for i, n in enumerate(names) if n.startswith("lith_")]
    groups = [(MAP_UNIT, lith)] if lith else []
    groups += [(n, [i]) for i, n in enumerate(names) if i not in lith]
    typical = np.nanmedian(X, axis=0)
    if lith:  # the most common unit, as one-hot
        counts = np.nansum(X[:, lith], axis=0)
        unit = np.zeros(len(lith))
        unit[int(np.argmax(counts))] = 1.0

    order = list(members)
    rows = np.concatenate([members[t] for t in order])
    bounds = np.cumsum([0] + [len(members[t]) for t in order])
    Xt = X[rows]
    base = _mean_score(models, Xt)
    out = []
    for k, (feature, idx) in enumerate(groups):
        Xm = Xt.copy()
        if feature == MAP_UNIT:
            mapped = np.isfinite(Xt[:, lith]).all(axis=1)
            Xm[np.ix_(mapped, lith)] = unit  # unmapped cells stay unmapped
        else:
            if not np.isfinite(typical[idx[0]]):
                continue
            Xm[:, idx[0]] = typical[idx[0]]
        changed = _mean_score(models, Xm)
        col = X[:, idx[0]] if feature != MAP_UNIT else None
        finite = col[np.isfinite(col)] if col is not None else None
        for i, tid in enumerate(order):
            sl = slice(bounds[i], bounds[i + 1])
            value = pct = np.nan
            unit_name = ""
            if feature == MAP_UNIT:
                share = np.nansum(Xt[sl][:, lith], axis=0)
                if share.max() > 0:
                    unit_name = names[lith[int(np.argmax(share))]].removeprefix("lith_").replace("_", " ")
            if col is not None:
                v = Xt[sl, idx[0]]
                if np.isfinite(v).any():
                    value = float(np.nanmedian(v))
                    pct = float(np.mean(finite <= value)) if len(finite) else np.nan
            out.append({"target_id": tid, "feature": feature, "label": feature_label(feature),
                        "contribution": float(base[sl].mean() - changed[sl].mean()),
                        "target_value": value, "area_percentile": pct, "unit": unit_name})
        progress.advance(k + 1, len(groups), "inputs explained")
    df = pd.DataFrame(out, columns=cols)
    return df.sort_values(["target_id", "contribution"], ascending=[True, False]).reset_index(drop=True)


def describe(row) -> str:
    """One driver in words: "distance to faults 210 m (closer than 88 % of the area)"; percentiles are given
    the way round that reads naturally, e.g. "farther than 99 %" rather than "closer than 1 %"."""
    label, value, pct = row["label"], row.get("target_value"), row.get("area_percentile")
    unit = row.get("unit")
    if isinstance(unit, str) and unit:
        return f"{label}: {unit}"
    if value is None or value != value or pct is None or pct != pct:
        return label
    is_distance = str(row["feature"]).startswith("dist_")
    shown = f"{value:,.0f} m" if is_distance else f"{value:,.3g}"
    high = pct >= 0.5
    word = ("farther" if high else "closer") if is_distance else ("higher" if high else "lower")
    return f"{label} {shown} ({word} than {100 * (pct if high else 1 - pct):.0f} % of the area)"


def drivers(expl: pd.DataFrame, target_id: str, n: int = 3) -> list[dict]:
    """The ``n`` inputs that raise this target's score most (positive contributions only)."""
    t = expl[(expl["target_id"] == target_id) & (expl["contribution"] > 0)]
    return t.nlargest(n, "contribution").to_dict("records")


def drivers_text(expl: pd.DataFrame, target_id: str, n: int = 3) -> str:
    """For the targets layer: "mag_tmi (tilt) +0.21; distance to faults +0.12"."""
    return "; ".join(f"{d['label']} +{d['contribution']:.2f}" for d in drivers(expl, target_id, n))
