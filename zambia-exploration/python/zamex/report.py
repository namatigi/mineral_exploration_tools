"""A two-page PDF per target, for an investment committee, a licence application or the field team
(``zamex report``).

Page 1, the case for the target: where it is, its score and uncertainty on a map with the known occurrences and
faults, why it scores high (zamex.model.explain), and how much to trust the model (cross-validation and, when run,
validation on held-out deposits). Page 2, the follow-up: drone flight plans and their safety checks, flights
flown, the soil-sampling plan, samples collected and anomalies found, QA/QC, and where new samples would teach the
model most. Anything not done yet is said to be not done yet, so the report is honest at every stage.

Made with matplotlib only, so it needs nothing beyond what zamex already installs."""

from __future__ import annotations

import json
import textwrap
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from pyproj import Transformer  # noqa: E402

from zamex import licences  # noqa: E402
from zamex.config import Config  # noqa: E402
from zamex.hub import Hub  # noqa: E402
from zamex.model.explain import describe, drivers  # noqa: E402

A4 = (8.27, 11.69)
INK, MUTED, COPPER = "#1c1917", "#78716c", "#b45309"


def _read(path: Path, layer: str | None = None):
    if not path.exists():
        return None
    try:
        if path.suffix == ".gpkg":
            return gpd.read_file(path, layer=layer)
        if path.suffix == ".json":
            return json.loads(path.read_text())
        return pd.read_csv(path)
    except Exception:  # noqa: BLE001 - a damaged or half-written file leaves that part out
        return None


def _vector(hub: Hub, name: str, crs) -> gpd.GeoDataFrame | None:
    try:
        return hub.read_vector(name).to_crs(crs) if hub.has_vector(name) else None
    except Exception:  # noqa: BLE001
        return None


def _block(ax, title: str, lines: list[str], width: int = 92, size: float = 8.6) -> None:
    """A titled block of wrapped text in an empty axes."""
    from matplotlib.transforms import offset_copy

    ax.axis("off")
    ax.text(0, 1, title, fontsize=10.5, fontweight="bold", color=INK, va="top", transform=ax.transAxes)
    text = "\n".join(textwrap.fill(line, width, subsequent_indent="   ") for line in lines) if lines else "–"
    below_title = offset_copy(ax.transAxes, fig=ax.figure, y=-17, units="points")
    ax.text(0, 1, text, fontsize=size, color=INK, va="top", linespacing=1.45, transform=below_title,
            family="DejaVu Sans")


def _tidy_axes(ax) -> None:
    from matplotlib.ticker import MaxNLocator

    ax.xaxis.set_major_locator(MaxNLocator(4))
    ax.yaxis.set_major_locator(MaxNLocator(5))
    ax.tick_params(labelsize=6)
    ax.ticklabel_format(style="plain", useOffset=False)
    ax.set_xlabel("")
    ax.set_ylabel("")


def _header(fig, cfg: Config, tid: str, subtitle: str, page: int) -> None:
    fig.text(0.06, 0.965, f"Target {tid}", fontsize=20, fontweight="bold", color=INK, va="top")
    fig.text(0.06, 0.935, f"{cfg.name}  ·  {subtitle}", fontsize=9.5, color=MUTED, va="top")
    fig.text(0.94, 0.965, f"zamex  ·  page {page} of 2", fontsize=8, color=MUTED, va="top", ha="right")
    fig.text(0.06, 0.02, f"Generated {datetime.now():%d %b %Y %H:%M} by zamex from the project's own files. The model "
                         "finds ground that looks like known deposits; a geologist must review every target.",
             fontsize=6.8, color=MUTED)


def _model_lines(rep: dict | None, out: Path) -> list[str]:
    if not rep:
        return ["No model report found."]
    cv = rep["cross_validation"]
    cap = cv["capture_of_held_out_positives"]
    lines = [f"{rep['commodity']} model over {rep['cells_modelled']:,} cells, trained on {rep['occurrences']} known "
             f"occurrences" + (f" (run {rep['run']})" if "run" in rep else "") + ".",
             f"Spatial cross-validation AUC {cv['mean_auc']:.2f} (0.5 = random). Held-out occurrences in the "
             f"top 5 / 10 / 20 % of the area: {cap['top_5pct']:.0%} / {cap['top_10pct']:.0%} / {cap['top_20pct']:.0%}"
             " (a random map: 5 / 10 / 20 %)."]
    for by in ("deposit", "year"):
        v = _read(out / f"validation_{by}.json")
        if v and v.get("deposits"):
            c = v["capture"]
            lines.append(f"Validation, {v['method']}: {v['deposits']} deposits; {c['top_5pct']:.0%} / "
                         f"{c['top_10pct']:.0%} / {c['top_20pct']:.0%} in the top 5 / 10 / 20 % of the area.")
    if len(lines) == 2:
        lines.append("Not yet validated on held-out deposits (zamex validate).")
    return lines


def _map(ax, cfg: Config, hub: Hub, target, targets, margin_m: float, suggestions=None) -> None:
    """Score around the target with its outline, other targets, occurrences, faults and suggested sites."""
    from zamex.grid import Grid
    from zamex.rasters import read_raster

    xmin, ymin, xmax, ymax = target.geometry.bounds
    pad = max(margin_m, 0.6 * max(xmax - xmin, ymax - ymin))
    box = (xmin - pad, xmax + pad, ymin - pad, ymax + pad)
    prosp = cfg.path("outputs") / "prospectivity.tif"
    if prosp.exists():
        score = read_raster(prosp)[0][0]
        gx0, gy0, gx1, gy1 = Grid.from_raster(prosp).bounds
        im = ax.imshow(score, extent=(gx0, gx1, gy0, gy1), cmap="magma", vmin=0, vmax=1, interpolation="nearest")
        plt.colorbar(im, ax=ax, shrink=0.7, pad=0.02, label="score")
    faults = _vector(hub, "faults", targets.crs)
    if faults is not None and len(faults):
        faults.plot(ax=ax, color="#e7e5e4", linewidth=0.8)
    lic = _vector(hub, licences.LAYER, targets.crs)
    if lic is not None and len(lic):
        lic.boundary.plot(ax=ax, color="#f59e0b", linewidth=1.3, linestyle="--", label="your licences")
    targets.boundary.plot(ax=ax, color="#a8a29e", linewidth=0.6)
    gpd.GeoSeries([target.geometry], crs=targets.crs).boundary.plot(ax=ax, color="#22d3ee", linewidth=1.8)
    occ = _vector(hub, "occurrences", targets.crs)
    if occ is not None and len(occ):
        ax.scatter(occ.geometry.x, occ.geometry.y, marker="^", s=34, c="#22d3ee", edgecolors="black",
                   linewidths=0.5, label="known occurrence", zorder=5)
    if suggestions is not None and len(suggestions):
        ax.scatter(suggestions.geometry.x, suggestions.geometry.y, marker="D", s=26, c="#facc15",
                   edgecolors="black", linewidths=0.5, label="sample next", zorder=6)
    ax.set_xlim(box[0], box[1])
    ax.set_ylim(box[2], box[3])
    ax.set_aspect("equal")
    _tidy_axes(ax)
    if ax.get_legend_handles_labels()[0]:
        ax.legend(loc="lower left", fontsize=6.5, framealpha=0.85)
    ax.set_title(f"Score around {target['target_id']} (outlined in cyan), {cfg.crs}", fontsize=8.5)


def _page_one(pdf, cfg: Config, hub: Hub, t, targets, expl, rep, out: Path, suggestions) -> None:
    fig = plt.figure(figsize=A4)
    status = str(t["status"])
    _header(fig, cfg, t["target_id"], f"{status} · rank {int(t['rank']) if 'rank' in t else '–'} of {len(targets)}", 1)
    lon, lat = Transformer.from_crs(targets.crs, "EPSG:4326", always_xy=True).transform(
        t.geometry.centroid.x, t.geometry.centroid.y)
    unc = t.get("mean_uncertainty", t.get("mean_std", np.nan))
    facts = [f"Area: {t['area_km2']:.2f} km²", f"Mean score: {t['mean_score']:.2f}",
             f"Peak score: {t['max_score']:.2f}" if "max_score" in t else "",
             f"Uncertainty (spread across bagging rounds): ±{unc:.2f}" if unc == unc else "",
             f"Known occurrences inside: {int(t.get('known_occurrences', 0) or 0)}",
             f"Licence: {licences.status(t['licence'], t['in_licence_pct'])}" if "in_licence_pct" in t else "",
             f"Centre: {lat:.5f}, {lon:.5f} (lat, lon, WGS 84)"]
    ax_map = fig.add_axes([0.06, 0.47, 0.6, 0.43])
    _map(ax_map, cfg, hub, t, targets, 1500, suggestions)
    _block(fig.add_axes([0.70, 0.62, 0.26, 0.28]), "Key facts", [f for f in facts if f], width=36)
    why = drivers(expl, t["target_id"], n=5) if expl is not None else []
    why_lines = [f"+{d['contribution']:.2f}  {describe(d)}" for d in why] or [
        "No explanation saved with this model: train it again to see why the target scores high."]
    if why:
        why_lines.append("Each figure is the score the target would lose if that input were typical of the area.")
    _block(fig.add_axes([0.06, 0.25, 0.88, 0.19]), "Why it scores high", why_lines)
    _block(fig.add_axes([0.06, 0.05, 0.88, 0.18]), "How far to trust the model", _model_lines(rep, out))
    pdf.savefig(fig)
    plt.close(fig)


SOURCES = {"pxrf_raw": "raw pXRF (uncalibrated)", "pxrf_calibrated": "calibrated pXRF", "lab": "lab"}


def _near(layer: gpd.GeoDataFrame | None, geom, margin_m: float) -> gpd.GeoDataFrame | None:
    """The features on the target's ground (inside it or within ``margin_m``), whatever target they were planned
    for: retraining renumbers targets, so the ground, not the label, says what belongs to this target."""
    if layer is None or not len(layer):
        return None
    hit = layer[layer.intersects(geom.buffer(margin_m))]
    return hit if len(hit) else None


def _labels_note(found: gpd.GeoDataFrame, tid: str) -> str:
    other = sorted({str(v) for v in found.get("target_id", pd.Series(dtype=str)).dropna()} - {tid, "background"})
    return f" (planned as {', '.join(other)} before the model was last retrained)" if other else ""


def _drone_lines(cfg: Config, hub: Hub, t, crs) -> tuple[list[str], dict]:
    lines = []
    info = {"plans": False, "checks_ok": None, "flown": 0}
    tid = t["target_id"]
    sorties = _near(_read(cfg.path("missions") / "survey_plan.gpkg", "sorties"), t.geometry, cfg.survey.target_margin_m)
    if sorties is not None:
        summary = _read(cfg.path("missions") / "mission_summary.csv")
        labels = sorted(set(sorties["target_id"].astype(str)))
        rows = summary[summary["target_id"].astype(str).isin(labels)] if summary is not None else None
        info["plans"] = True
        km = sorties["length_km"].sum() if "length_km" in sorties else np.nan
        if rows is not None and len(rows):
            lines.append(f"Flight plans: {int(rows['sorties'].sum())} sorties, {int(rows['n_lines'].sum())} lines, "
                         f"{rows['line_km'].sum():.1f} line-km, about {rows['flight_minutes'].sum():.0f} minutes of "
                         f"flying{_labels_note(sorties, tid)}.")
        else:
            lines.append(f"Flight plans: {len(sorties)} sorties, {km:.1f} km{_labels_note(sorties, tid)}.")
        try:
            from zamex.app import plancheck

            checks = plancheck.by_target(cfg, labels)
            plans = sum(c["plans"] for c in checks.values())
            checked = sum(c["checked"] for c in checks.values())
            passed = sum(c["passed"] for c in checks.values())
            failed = [f for c in checks.values() for f in c["failed"]]
            if plans and checked == plans:
                info["checks_ok"] = passed == plans
                lines.append(f"Safety checks (zamex-gcs check): {passed} of {plans} plans pass."
                             + ("" if not failed else " Failing: " + "; ".join(
                                 f"{f.get('plan', '')}: {', '.join(f.get('problems', []))}" for f in failed[:3])))
            else:
                stale = any(c["stale"] for c in checks.values())
                lines.append("Safety checks: " + ("out of date; check the plans again" if stale else
                                                  "not run yet (Check flight plans, or zamex-gcs check)") + ".")
        except Exception:  # noqa: BLE001
            pass
    else:
        lines.append("No drone flight plans cover this target yet.")
    flights = _near(_vector(hub, "flights", crs), t.geometry, cfg.survey.target_margin_m)
    if flights is not None:
        info["flown"] = len(flights)
        lines.append(f"Flights flown over it: {len(flights)}, {flights['distance_km'].sum():.1f} km in all.")
    try:
        cat = hub.catalog()
        grids = sorted({n for n, src in zip(cat["name"], cat["source"]) if src == "drone survey"})
        if grids:
            lines.append(f"Drone grids in the project: {', '.join(grids[:6])}.")
    except Exception:  # noqa: BLE001
        pass
    return lines, info


def _soil_lines(cfg: Config, hub: Hub, t, crs) -> tuple[list[str], gpd.GeoDataFrame | None, dict]:
    tid = t["target_id"]
    margin = cfg.field.target_margin_m
    planned = _near(_vector(hub, "planned_samples", crs), t.geometry, margin)
    collected = _vector(hub, "soil_geochem", crs)
    if collected is None:
        collected = _vector(hub, "soil_samples", crs)
    mine = _near(collected, t.geometry, margin)
    info = {"planned": planned is not None, "collected": 0, "anomalies": None, "alerts": 0}
    if planned is None and mine is None:
        return ["No soil sampling planned on this target yet."], None, info
    lines = [f"Sampling plan: {len(planned)} sites{_labels_note(planned, tid)}." if planned is not None
             else "No sampling plan on file for this ground."]
    if mine is not None:
        routine = mine[mine["qc_type"] == "routine"] if "qc_type" in mine else mine
        info["collected"] = len(routine)
        lines.append(f"Collected: {len(routine)} routine samples"
                     + (f" of {len(planned)} planned" if planned is not None else "") + ".")
        hub_anom = _vector(hub, "soil_anomalies", crs)
        hits = _near(hub_anom, t.geometry, margin)
        if hub_anom is not None:
            el = cfg.field.element or cfg.model.commodity
            what = f"{el} with {', '.join(cfg.field.pathfinders)}" if cfg.field.pathfinders else el
            peak = routine[f"{el}_ppm"].max() if f"{el}_ppm" in routine else np.nan
            info["anomalies"] = 0 if hits is None else len(hits)
            lines.append(f"Soil anomalies ({what}): {0 if hits is None else len(hits)} samples"
                         + (f"; highest {el} {peak:,.0f} ppm" if peak == peak else "") + ".")
        else:
            lines.append("Anomalies not worked out yet (zamex soil-anomalies).")
    else:
        lines.append("No samples collected yet.")
    qa = _read(cfg.path("field") / "qa" / "qaqc_summary.json")
    if qa:
        parts = [f"{SOURCES.get(src, src)} CRMs {s['crm']['pass_rate_pct']:.0f} % pass"
                 for src, s in qa.get("summary", {}).items() if s.get("crm", {}).get("n_checks")]
        lines.append(("QA/QC (whole project): " + "; ".join(parts) + ".") if parts else "QA/QC: nothing checked yet.")
        flagged = [s for s in qa.get("batch_series", []) if s["flagged"] and s["source"] != "pxrf_raw"]
        info["alerts"] = len(flagged)
        for s in flagged[:3]:
            last = s["latest"]
            lines.append(f"Batch alert, {SOURCES.get(s['source'], s['source'])} {s['crm']} {s['element']}: latest "
                         f"{last['batch']} reads {last['mean_recovery_pct']} % ({last['note']}).")
    else:
        lines.append("QA/QC not run yet (zamex qaqc).")
    return lines, mine, info


def _steps(tid: str, drone: dict, soil: dict, in_licence_pct: float | None = None) -> list[str]:
    """What to do next, from what has been done (and, when the project has licences, how much of the target
    is inside them)."""
    steps = []
    if in_licence_pct is not None and in_licence_pct <= 0:
        return [(f"{tid} is outside your licences: check who holds this ground on the Mining Cadastre map, and "
                 "apply for it or approach the holder, before any work here.")]
    if in_licence_pct is not None and in_licence_pct < 99.95:
        steps.append(f"Only {in_licence_pct:.0f}% of {tid} is inside your licences; plans cover that part. Check "
                     "who holds the rest before extending work there.")
    if not drone["plans"]:
        steps.append(f"Plan a drone magnetic survey (zamex plan-missions --targets {tid}).")
    elif drone["checks_ok"] is None:
        steps.append("Check the flight plans (Check flight plans, or zamex-gcs check) before flying.")
    elif not drone["checks_ok"]:
        steps.append("Fix the flight plans that fail their checks before flying them.")
    elif not drone["flown"]:
        steps.append("Fly the survey, then import the flight logs and the magnetometer data.")
    if not soil["planned"] and not soil["collected"]:
        steps.append(f"Plan soil sampling (zamex field-plan --targets {tid}).")
    elif not soil["collected"]:
        steps.append("Collect the soil samples and send them for pXRF and lab analysis.")
    elif soil["anomalies"] is None:
        steps.append("Work out the soil anomalies (zamex soil-anomalies).")
    elif soil["anomalies"]:
        steps.append(f"Follow up the {soil['anomalies']} anomalous soil samples on the ground (infill sampling, "
                     "pitting or trenching), and train the model again with the soil anomalies as extra examples.")
    else:
        steps.append("The soil shows no anomaly here: weigh that against the cover (deep Kalahari sand can hide "
                     "mineralisation) before dropping the target.")
    if soil["alerts"]:
        steps.append("Resolve the QA/QC batch alerts with the lab before relying on the affected results.")
    return steps


def _rows(lines: list[str], width: int) -> int:
    return sum(len(textwrap.wrap(line, width)) or 1 for line in lines) or 1


def _page_two(pdf, cfg: Config, hub: Hub, t, targets, suggestions) -> None:
    fig = plt.figure(figsize=A4)
    _header(fig, cfg, t["target_id"], "follow-up: drone survey, soil sampling, QA/QC", 2)
    drone, drone_info = _drone_lines(cfg, hub, t, targets.crs)
    soil, samples, soil_info = _soil_lines(cfg, hub, t, targets.crs)
    steps = _steps(t["target_id"], drone_info, soil_info, t.get("in_licence_pct"))
    y = 0.905
    line_h = 0.0158
    for title, lines in (("Drone survey", drone), ("Soil sampling and geochemistry", soil)):
        h = 0.03 + line_h * _rows(lines, 92)
        _block(fig.add_axes([0.06, y - h, 0.88, h]), title, lines)
        y -= h + 0.015
    map_h = min(0.36, y - 0.17)
    ax = fig.add_axes([0.08, y - map_h, 0.5, map_h])
    if samples is not None and len(samples):
        outline = gpd.GeoSeries([t.geometry], crs=targets.crs)
        outline.boundary.plot(ax=ax, color="#0891b2", linewidth=1.2)
        anom = _vector(hub, "soil_anomalies", targets.crs)
        hit = samples["sample_id"].isin(set(anom["sample_id"])).to_numpy() if anom is not None and \
            "sample_id" in samples and "sample_id" in anom else np.zeros(len(samples), bool)
        ax.scatter(samples.geometry.x, samples.geometry.y, s=5, c="#a8a29e", label="sample")
        ax.scatter(samples.geometry.x[hit], samples.geometry.y[hit], s=16, c=COPPER, label="anomaly")
        ax.legend(loc="lower left", fontsize=6.5)
        ax.set_aspect("equal")
        _tidy_axes(ax)
        ax.set_title("Soil samples and anomalies (target outlined)", fontsize=8.5)
    else:
        ax.axis("off")
    near = suggestions[suggestions["near_target"] == t["target_id"]] if suggestions is not None and len(suggestions) \
        else None
    lines = [f"#{int(r['rank'])}: {r['reason']}." for _, r in near.iterrows()] if near is not None and len(near) else [
        "None near this target: the model is fairly sure about the ground around it."]
    _block(fig.add_axes([0.62, y - map_h, 0.32, map_h]), "Where to sample next", lines, width=46, size=7.6)
    y -= map_h + 0.045
    h = 0.03 + line_h * _rows(steps, 92)
    _block(fig.add_axes([0.06, max(y - h, 0.04), 0.88, h]), "Next steps", steps)
    pdf.savefig(fig)
    plt.close(fig)


def target_report(cfg: Config, target_id: str, out_dir: Path | None = None) -> Path:
    """Write ``outputs/reports/<target_id>.pdf``; returns its path."""
    out = cfg.path("outputs")
    targets = _read(out / "targets.gpkg", "targets")
    if targets is None or target_id not in set(targets["target_id"]):
        raise ValueError(f"no target {target_id}; train the model first (targets are in {out / 'targets.gpkg'})")
    targets = targets.reset_index(drop=True)
    if "rank" not in targets:
        targets["rank"] = np.arange(1, len(targets) + 1)
    try:
        lic = licences.load(cfg)
    except Exception:  # noqa: BLE001 - an unreadable licence file leaves the licence lines out
        lic = None
    targets = licences.annotate(targets, lic)
    t = targets[targets["target_id"] == target_id].iloc[0]
    hub = Hub(cfg)
    expl = _read(out / "target_explanations.csv")
    if expl is not None:
        expl["target_id"] = expl["target_id"].astype(str)
    rep = _read(out / "model_report.json")
    suggestions = _read(out / "sample_next.gpkg", "sample_next")
    path = (out_dir or out / "reports") / f"{target_id}.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(path) as pdf:
        _page_one(pdf, cfg, hub, t, targets, expl, rep, out, suggestions)
        _page_two(pdf, cfg, hub, t, targets, suggestions)
        info = pdf.infodict()
        info["Title"] = f"{cfg.name}: target {target_id}"
        info["Creator"] = "zamex"
    return path


def target_reports(cfg: Config, target_ids: list[str] | None = None, top: int = 5) -> list[Path]:
    """Reports for these targets, or the ``top`` best-ranked."""
    from zamex import progress

    if not target_ids:
        targets = _read(cfg.path("outputs") / "targets.gpkg", "targets")
        if targets is None or not len(targets):
            raise ValueError("no targets yet; train the model first")
        target_ids = targets["target_id"].head(top).tolist()
    paths = []
    for i, tid in enumerate(target_ids):
        paths.append(target_report(cfg, tid))
        progress.advance(i + 1, len(target_ids), "reports")
    return paths
