"""Where each step of a project stands, read from the files zamex writes: the sidebar's ✓ and problem badges,
and the step cards and "Next" hint on the Start page. Nothing here changes a project."""

from __future__ import annotations

import dataclasses as dc
import json
from pathlib import Path

import pandas as pd

from zamex.app import project as proj

#: The Sentinel-2 index grids that `s2-indices` writes (zamex.satellite.indices).
S2_INDICES = ("iron_oxide", "clay_hydroxyl", "ndvi")

DONE, ATTENTION, STARTED, TODO = "done", "attention", "started", "todo"

#: What to do when a step has not started yet (the Start page's "Next" hint).
NEXT = {
    "Project & data": "add your maps, geophysics grids and occurrence list",
    "Prospectivity": "load the data, build the features and train the model",
    "Drone survey": "plan drone surveys over the best targets",
    "Drone data": "import the flight logs after flying",
    "Field sampling": "plan soil sampling over the targets",
    "Geochemistry": "import the pXRF and lab results",
}


@dc.dataclass
class StepStatus:
    state: str = TODO
    lines: list[str] = dc.field(default_factory=list)  # one or two short facts for the Start page
    count: int = 0  # problems to look at (the sidebar badge)
    problem: str = ""  # what they are, for the "Next" hint


def _csv(path: Path) -> pd.DataFrame | None:
    return pd.read_csv(path) if path.exists() else None


def project_data(cfg, cfg_path) -> StepStatus:
    rows = proj.layer_rows(cfg_path)
    if not rows:
        return StepStatus(TODO, ["No data layers yet"])
    missing = sum(r["status"] != "found" for r in rows)
    s2 = [r["name"] for r in rows if r["name"] in S2_INDICES and r["status"] == "found"]
    lines = [f"{len(rows) - missing} of {len(rows)} data layers found",
             "Sentinel-2 indices added" if s2 else "No Sentinel-2 indices"]
    if missing:
        what = f"{missing} data layer file{'s are' if missing != 1 else ' is'} missing"
        return StepStatus(ATTENTION, lines, missing, what)
    return StepStatus(DONE, lines)


def prospectivity(cfg, cfg_path) -> StepStatus:
    rep = cfg.path("outputs") / "model_report.json"
    if not rep.exists():
        return StepStatus(TODO, ["No model yet"])
    r = json.loads(rep.read_text())
    run = f"Run {r['run']}: " if "run" in r else ""
    return StepStatus(DONE, [f"{run}AUC {r['cross_validation']['mean_auc']:.2f} · {r['occurrences']} occurrences",
                             f"{r['targets']['count']} targets, {r['targets']['new']} new"])


def drone_survey(cfg, cfg_path) -> StepStatus:
    m = _csv(cfg.path("missions") / "mission_summary.csv")
    if m is None or not len(m):
        return StepStatus(TODO, ["No flight plans yet"])
    flights = int(m["sorties"].sum()) if "sorties" in m else 0
    hours = float(m["flight_minutes"].sum()) / 60 if "flight_minutes" in m else 0.0
    lines = [f"{len(m)} targets · {flights} flights", f"{hours:.1f} h of flying planned"]
    from zamex.app import plancheck

    checks = plancheck.by_target(cfg, [str(t) for t in m["target_id"]])
    failed = sum(len(t["failed"]) for t in checks.values())
    if failed:  # zamex-gcs fly would refuse these plans
        what = f"{failed} flight plan{'s' if failed != 1 else ''} fail{'s' if failed == 1 else ''} a check"
        return StepStatus(ATTENTION, lines + [what], failed, what)
    return StepStatus(DONE, lines)


def drone_data(cfg, cfg_path) -> StepStatus:
    from zamex.hub import Hub

    hub = Hub(cfg)
    flights = hub.read_vector("flights") if hub.has_vector("flights") else None
    cat = hub.catalog()
    grids = int((cat["source"] == "drone survey").sum()) if len(cat) else 0
    if flights is None and not grids:
        return StepStatus(TODO, ["No flight logs yet"])
    n = 0 if flights is None else len(flights)
    km = 0.0 if flights is None else float(flights["distance_km"].sum())
    return StepStatus(DONE, [f"{n} flight logs · {km:.0f} km", f"{grids} sensor grid{'s' if grids != 1 else ''}"])


def field_sampling(cfg, cfg_path) -> StepStatus:
    plan = _csv(cfg.path("field") / "plan" / "planned_samples.csv")
    if plan is None:
        return StepStatus(TODO, ["No sampling plan yet"])
    lines = [f"{len(plan):,} sample sites planned"]
    issues = sorted((cfg.path("field") / "qa").glob("*_issues.csv"), key=lambda p: p.stat().st_mtime)
    if not issues:
        return StepStatus(STARTED, lines + ["No field records imported yet"])
    n = len(pd.read_csv(issues[-1]))
    if n:
        problems = f"{n} problem{'s' if n != 1 else ''} in the last import"
        source = issues[-1].name.replace("_issues.csv", "")
        return StepStatus(ATTENTION, lines + [problems], n, f"{problems} ({source})")
    return StepStatus(DONE, lines + ["No problems in the last import"])


def geochemistry(cfg, cfg_path) -> StepStatus:
    tables = cfg.path("hub").parent / "tables"
    counts = {label: len(pd.read_csv(tables / f"{name}.csv")) for name, label in
              (("pxrf_samples", "pXRF"), ("lab_assays", "lab")) if (tables / f"{name}.csv").exists()}
    maps = cfg.path("field") / "maps"
    mapped = maps.exists() and (any(maps.glob("soil_*_log10.png")) or any(maps.glob("soil_*_index.png")))
    if not counts and not mapped:
        return StepStatus(TODO, ["No pXRF or lab results yet"])
    lines = [" · ".join(f"{n:,} {label}" for label, n in counts.items()) or "Results in the hub",
             "Soil anomalies mapped" if mapped else "Soil anomalies not mapped yet"]
    saved = cfg.path("field") / "qa" / "qaqc_summary.json"
    if saved.exists():  # failed QA/QC checks are something to look at
        summary = json.loads(saved.read_text()).get("summary", {})
        checks = [c for source in summary.values() for c in source.values() if c.get("n_checks")]
        failed, total = sum(c["n_failed"] for c in checks), sum(c["n_checks"] for c in checks)
        if failed:
            what = f"{failed} of {total} QA/QC checks failed"
            return StepStatus(ATTENTION, lines + [what], failed, what)
        lines.append(f"QA/QC: all {total} checks passed")
    return StepStatus(DONE if mapped else STARTED, lines)


STEPS = {"Project & data": project_data, "Prospectivity": prospectivity, "Drone survey": drone_survey,
         "Drone data": drone_data, "Field sampling": field_sampling, "Geochemistry": geochemistry}


def project_status(cfg, cfg_path) -> dict[str, StepStatus]:
    """Every step's status; a step whose files can't be read shows as not started rather than failing the rest."""
    out = {}
    for name, fn in STEPS.items():
        try:
            out[name] = fn(cfg, cfg_path)
        except Exception:  # noqa: BLE001
            out[name] = StepStatus(TODO, ["Could not read this step's files"])
    return out


def next_step(status: dict[str, StepStatus]) -> tuple[str, str] | None:
    """(step, what to do): the first step with problems to look at, else the first not started."""
    for name, s in status.items():
        if s.state == ATTENTION:
            return name, f"{name}: {s.problem}"
    for name, s in status.items():
        if s.state in (TODO, STARTED):
            return name, NEXT[name]
    return None
