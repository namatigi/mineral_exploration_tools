"""Checking flight plans with zamex-gcs, and remembering the results for the Drone survey page.

``check_plans`` runs ``zamex-gcs check --json`` (the same safety checks as ``zamex-gcs fly``) on each flight
plan and keeps the results in ``<missions>/plan_checks.json``. A result counts only while it is current: the
plan file unchanged since, and the same limits (range, flight length, altitude). Re-planning or changing a
limit makes it out of date rather than wrong."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from zamex import progress

CHECKS = "plan_checks.json"


def limits(cfg) -> dict:
    s = cfg.survey
    return {"max_range_m": float(s.max_range_m), "max_flight_m": float(s.max_sortie_m),
            "max_alt_m": float(s.max_altitude_m)}


def plans_of(cfg, target_id: str) -> list[Path]:
    return sorted(cfg.path("missions").glob(f"{target_id}_sortie*.waypoints"))


def load(cfg) -> dict[str, dict]:
    path = cfg.path("missions") / CHECKS
    try:
        return json.loads(path.read_text()) if path.exists() else {}
    except (OSError, json.JSONDecodeError):
        return {}


def check_plans(cfg, gcs: Path, target_ids: list[str]) -> int:
    """Check every flight plan of ``target_ids``; prints a line per plan; returns how many failed."""
    missions = cfg.path("missions")
    summary = pd.read_csv(missions / "mission_summary.csv")
    fences = dict(zip(summary["target_id"].astype(str), summary.get("fence_file", pd.Series(dtype=str))))
    plans = [(t, p) for t in target_ids for p in plans_of(cfg, t)]
    lim = limits(cfg)
    saved = load(cfg)
    failed = 0
    for i, (tid, plan) in enumerate(plans):
        args = [str(gcs), "check", "--plan", str(plan), "--json", "--max-range", f"{lim['max_range_m']:g}",
                "--max-flight", f"{lim['max_flight_m']:g}", "--max-alt", f"{lim['max_alt_m']:g}"]
        fence = missions / str(fences.get(tid) or f"{tid}_fence.csv")
        if fence.exists():
            args += ["--fence", str(fence)]
        r = subprocess.run(args, capture_output=True, text=True)
        try:
            res = json.loads(r.stdout.strip().splitlines()[-1])
        except (IndexError, json.JSONDecodeError):  # an unreadable plan: zamex-gcs says why on stderr
            msg = (r.stderr or r.stdout).strip()
            res = {"ok": False, "problems": [msg.splitlines()[-1] if msg else f"zamex-gcs stopped ({r.returncode})"]}
        res.update({"target_id": tid, "plan": plan.name, "limits": lim, "plan_mtime": plan.stat().st_mtime,
                    "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        saved[plan.name] = res
        failed += not res["ok"]
        print(f"{plan.name}: " + ("passed" if res["ok"] else "FAILED: " + "; ".join(res["problems"])))
        progress.advance(i + 1, len(plans), "flight plans checked")
    (missions / CHECKS).write_text(json.dumps(saved, indent=2))
    print(f"{len(plans) - failed} of {len(plans)} flight plans passed.")
    return failed


def current(cfg, saved: dict | None = None) -> dict[str, dict]:
    """The saved results that still apply: plan file unchanged and the same limits; by plan file name."""
    lim = limits(cfg)
    out = {}
    for name, res in (load(cfg) if saved is None else saved).items():
        path = cfg.path("missions") / name
        same_file = path.exists() and abs(path.stat().st_mtime - res.get("plan_mtime", 0)) < 1e-3
        if same_file and res.get("limits") == lim:
            out[name] = res
    return out


def by_target(cfg, target_ids) -> dict[str, dict]:
    """Per target: plans, checked (current results), passed, and the failed plans with their problems."""
    saved = load(cfg)
    results = current(cfg, saved)
    out = {}
    for tid in target_ids:
        names = [p.name for p in plans_of(cfg, tid)]
        checked = [results[n] for n in names if n in results]
        out[tid] = {"plans": len(names), "checked": len(checked), "passed": sum(r["ok"] for r in checked),
                    "failed": [r for r in checked if not r["ok"]],
                    "stale": any(n in saved and n not in results for n in names)}
    return out


def label(t: dict) -> str:
    """The Checks column: ✓ 4/4, ✖ 3/4, out of date, or not checked."""
    if t["plans"] and t["checked"] == t["plans"]:
        return f"{'✓' if t['passed'] == t['plans'] else '✖'} {t['passed']}/{t['plans']}"
    return "out of date" if t["stale"] else "not checked"
