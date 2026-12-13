"""The training-run history (outputs/model_runs.jsonl) and how runs are compared."""

import json

from zamex.model.history import HISTORY, describe_changes, previous_report, read_runs, record_run


def _report(auc=0.8, bags=25, extra=(), features=("mag_tmi", "dist_fault_m", "lith_a", "lith_b"), occ=40):
    return {"commodity": "Cu", "features": list(features), "occurrences": occ, "cells_modelled": 1000,
            "positive_cells": 50, "positive_cells_from_occurrences": 50,
            "settings": {"algorithm": "random_forest", "n_bags": bags, "extra_positive_layers": list(extra),
                         "reliable_negative_layers": []},
            "cross_validation": {"mean_auc": auc, "capture_of_held_out_positives": {"top_10pct": 0.5}},
            "targets": {"count": 7, "new": 3}}


def test_runs_are_numbered_and_an_older_model_becomes_run_one(tmp_path):
    (tmp_path / "model_report.json").write_text(json.dumps(_report(auc=0.7)))  # trained before runs were kept
    prev = previous_report(tmp_path)
    assert prev is not None and prev[0]["cross_validation"]["mean_auc"] == 0.7
    assert record_run(tmp_path, _report(auc=0.8), prev) == 2
    assert previous_report(tmp_path) is None, "once the history exists, nothing is seeded again"
    assert record_run(tmp_path, _report(auc=0.85), None) == 3
    (tmp_path / HISTORY).open("a").write("not json\n")  # a damaged line is skipped, not fatal
    runs = read_runs(tmp_path)
    assert [r["run"] for r in runs] == [1, 2, 3] and [r["auc"] for r in runs] == [0.7, 0.8, 0.85]
    assert runs[2]["capture"]["top_10pct"] == 0.5 and runs[2]["targets"] == 7


def test_describe_changes():
    first = _report()
    assert describe_changes(None, first) == "first recorded run: 3 inputs, 40 occurrences"  # lith_* count as one input
    assert describe_changes(first, _report()) == "same inputs and options"
    assert describe_changes(first, _report(bags=40, extra=["soil_anomalies"])) == \
        "25 → 40 bags, + soil anomalies as examples"
    changed = describe_changes(first, _report(features=("mag_tmi", "iron_oxide", "lith_a"), occ=46))
    # a different set of lith_ units is still the one geological map
    assert changed == "+ iron_oxide, − dist_fault_m, occurrences 40 → 46"
    many = describe_changes(first, _report(features=("a", "b", "c", "d", "e")), limit=2)
    assert many.endswith("and 6 more")
