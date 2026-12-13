"""Every training run, kept: ``outputs/model_runs.jsonl`` has one line per run with what went in (settings,
features, occurrences) and how well it did (spatial cross-validation AUC, capture of held-out occurrences,
targets). ``model_report.json`` only ever describes the latest run; this is what lets runs be compared.

``describe_changes`` says in a few words what changed from one run to the next (zamex Desktop's run history)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

HISTORY = "model_runs.jsonl"


def _entry(report: dict, trained_utc: str) -> dict:
    cv = report.get("cross_validation", {})
    targets = report.get("targets", {})
    return {
        "trained_utc": trained_utc,
        "commodity": report.get("commodity"),
        "settings": report.get("settings", {}),
        "features": report.get("features", []),
        "cells_modelled": report.get("cells_modelled"),
        "occurrences": report.get("occurrences"),
        "positive_cells": report.get("positive_cells"),
        "positive_cells_from_occurrences": report.get("positive_cells_from_occurrences"),
        "reliable_negative_cells": report.get("reliable_negative_cells", 0),
        "auc": cv.get("mean_auc"),
        "capture": cv.get("capture_of_held_out_positives", {}),
        "targets": targets.get("count"),
        "new_targets": targets.get("new"),
    }


def read_runs(out_dir) -> list[dict]:
    """The recorded runs, oldest first (a line that can't be read is skipped)."""
    path = Path(out_dir) / HISTORY
    if not path.exists():
        return []
    runs = []
    for line in path.read_text().splitlines():
        try:
            runs.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return runs


def previous_report(out_dir) -> tuple[dict, float] | None:
    """The report of a model trained before runs were recorded, read before the next training overwrites it."""
    out_dir = Path(out_dir)
    old = out_dir / "model_report.json"
    if (out_dir / HISTORY).exists() or not old.exists():
        return None
    try:
        return json.loads(old.read_text()), old.stat().st_mtime
    except (OSError, json.JSONDecodeError):
        return None


def record_run(out_dir, report: dict, previous: tuple[dict, float] | None = None) -> int:
    """Append this run (and, first, a model trained before runs were recorded); returns its run number."""
    path = Path(out_dir) / HISTORY
    runs = read_runs(out_dir)
    lines = []
    if not runs and previous is not None:
        old, mtime = previous
        when = datetime.fromtimestamp(mtime, timezone.utc).isoformat(timespec="seconds")
        lines.append({"run": 1, **_entry(old, when)})
    n = len(runs) + len(lines) + 1
    lines.append({"run": n, **_entry(report, datetime.now(timezone.utc).isoformat(timespec="seconds"))})
    with path.open("a", encoding="utf-8") as f:
        for entry in lines:
            f.write(json.dumps(entry) + "\n")
    return n


# ---- comparing runs -----------------------------------------------------------------------------
NAMES = {"random_forest": "Random forest", "xgboost": "XGBoost", "soil_anomalies": "soil anomalies",
         "soil_barren": "barren soil sites"}


def _inputs(features: list[str]) -> set[str]:
    """Input names, with the geological map's one-hot unit columns (lith_…) counted as one input."""
    return {"geological map" if f.startswith("lith_") else f for f in features}


def describe_changes(prev: dict | None, cur: dict, limit: int = 4) -> str:
    """What changed from ``prev`` to ``cur``, in a few words: "+ soil anomalies as examples, 25 → 40 bags"."""
    if prev is None:
        n = len(_inputs(cur.get("features", [])))
        return f"first recorded run: {n} inputs, {cur.get('occurrences')} occurrences"
    ps, cs = prev.get("settings", {}), cur.get("settings", {})
    out = []
    if ps.get("algorithm") and cs.get("algorithm") and ps["algorithm"] != cs["algorithm"]:
        out.append(f"{NAMES.get(ps['algorithm'], ps['algorithm'])} → {NAMES.get(cs['algorithm'], cs['algorithm'])}")
    if ps.get("n_bags") and cs.get("n_bags") and ps["n_bags"] != cs["n_bags"]:
        out.append(f"{ps['n_bags']} → {cs['n_bags']} bags")
    for key, what in (("extra_positive_layers", "as examples"), ("reliable_negative_layers", "as barren")):
        before, after = set(ps.get(key, [])), set(cs.get(key, []))
        out += [f"+ {NAMES.get(n, n)} {what}" for n in sorted(after - before)]
        out += [f"− {NAMES.get(n, n)} {what}" for n in sorted(before - after)]
    before, after = _inputs(prev.get("features", [])), _inputs(cur.get("features", []))
    out += [f"+ {n}" for n in sorted(after - before)] + [f"− {n}" for n in sorted(before - after)]
    if prev.get("occurrences") != cur.get("occurrences"):
        out.append(f"occurrences {prev.get('occurrences')} → {cur.get('occurrences')}")
    if not out:
        return "same inputs and options"
    return ", ".join(out[:limit]) + (f", and {len(out) - limit} more" if len(out) > limit else "")
