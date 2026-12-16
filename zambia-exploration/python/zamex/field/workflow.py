"""Stage-2 workflow steps behind the CLI: pXRF and lab results into the hub,
pXRF calibration against the lab, QA/QC, the merged soil geochemistry
layer, and soil anomalies for the map and the model.

Hub contents written here:
* tables ``pxrf_readings``, ``pxrf_samples`` (averaged per sample), ``lab_assays``
* layer ``soil_geochem``: field samples with the best value per element
  (lab assay, else calibrated pXRF, else raw pXRF) and its source
* layers ``soil_anomalies`` and ``soil_barren`` for the prospectivity model
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from zamex.config import Config
from zamex.field import anomaly, geochem, qaqc
from zamex.hub import Hub

ELEMENT_COL = re.compile(r"^([A-Z][a-z]?)_ppm$")
#: Major elements: present at % level in any blank material, so not blank-checked.
MAJOR_ELEMENTS = {"Na", "Mg", "Al", "Si", "P", "S", "Cl", "K", "Ca", "Ti", "Mn", "Fe"}


def _elements(df: pd.DataFrame) -> list[str]:
    return [m.group(1) for c in df.columns if (m := ELEMENT_COL.match(c))]


def _calibration_path(cfg: Config) -> Path:
    return cfg.path("field") / "qa" / "pxrf_calibration.json"


def ingest_pxrf(cfg: Config, paths, instrument: str = "auto") -> dict:
    """Add pXRF exports to the hub (re-importing a file replaces its readings)."""
    hub = Hub(cfg)
    new = pd.concat([geochem.read_pxrf(p, instrument).assign(source_file=Path(p).name) for p in paths],
                    ignore_index=True)
    if hub.has_table("pxrf_readings"):
        old = hub.read_table("pxrf_readings")
        old = old[~old["source_file"].isin(set(new["source_file"]))]
        readings = pd.concat([old, new], ignore_index=True) if len(old) else new
    else:
        readings = new
    readings["timestamp"] = pd.to_datetime(readings["timestamp"], errors="coerce")
    hub.write_table(readings, "pxrf_readings")
    samples = geochem.aggregate_readings(readings)
    hub.write_table(samples, "pxrf_samples")
    hub.register(name="pxrf", kind="table", source_path=";".join(str(p) for p in paths),
                 stored_as=str(hub.table_path("pxrf_samples")), crs="",
                 summary=f"{len(readings)} readings, {len(samples)} samples, elements {', '.join(_elements(samples))}",
                 source=f"pXRF ({', '.join(sorted(set(new['instrument'])))})")
    return {"readings": int(len(new)), "readings_in_hub": int(len(readings)), "samples": int(len(samples)),
            "elements": _elements(samples)}


def ingest_lab(cfg: Config, paths) -> dict:
    """Add lab assay sheets to the hub (a re-assayed sample replaces the old result)."""
    hub = Hub(cfg)
    new = pd.concat([geochem.read_lab_assays(p).assign(source_file=Path(p).name) for p in paths], ignore_index=True)
    if hub.has_table("lab_assays"):
        old = hub.read_table("lab_assays")
        old = old[~old["sample_id"].isin(set(new["sample_id"]))]
        lab = pd.concat([old, new], ignore_index=True) if len(old) else new
    else:
        lab = new
    hub.write_table(lab, "lab_assays")
    hub.register(name="lab_assays", kind="table", source_path=";".join(str(p) for p in paths),
                 stored_as=str(hub.table_path("lab_assays")), crs="",
                 summary=f"{len(lab)} assayed samples, elements {', '.join(_elements(lab))}", source="laboratory")
    return {"samples": int(len(new)), "samples_in_hub": int(len(lab)), "elements": _elements(new)}


def calibrate_pxrf(cfg: Config, min_pairs: int = 8) -> dict:
    """Fit pXRF → lab calibration on samples measured both ways (QC inserts excluded)."""
    hub = Hub(cfg)
    pxrf, lab = hub.read_table("pxrf_samples"), hub.read_table("lab_assays")
    qc_ids = set(hub.read_table("qc_inserts")["sample_id"]) if hub.has_table("qc_inserts") else set()
    cal = geochem.fit_calibration(pxrf[~pxrf["sample_id"].isin(qc_ids)], lab[~lab["sample_id"].isin(qc_ids)],
                                  min_pairs=min_pairs)
    if not cal:
        raise ValueError(f"no element has {min_pairs} samples with both pXRF and lab values")
    path = _calibration_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    geochem.save_calibration(cal, path)
    return {"calibration": cal, "file": path}


def _calibrated_pxrf(cfg: Config, hub: Hub) -> pd.DataFrame | None:
    if not hub.has_table("pxrf_samples"):
        return None
    pxrf = hub.read_table("pxrf_samples")
    if _calibration_path(cfg).exists():
        pxrf = geochem.apply_calibration(pxrf, geochem.load_calibration(_calibration_path(cfg)))
    return pxrf


def _as_ppm(df: pd.DataFrame, use_calibrated: bool) -> pd.DataFrame:
    """Frame with sample_id and {El}_ppm, taking calibrated values where asked and present."""
    out = df[["sample_id"]].copy()
    for el in _elements(df):
        cal = f"{el}_cal_ppm"
        out[f"{el}_ppm"] = df[cal] if use_calibrated and cal in df.columns else df[f"{el}_ppm"]
    return out


def _batches(hub: Hub) -> dict[str, tuple[dict, list, dict]]:
    """How the results were grouped when analysed: lab results by batch (the certificate's batch or job column,
    else the file they came in), pXRF results by the day they were read. Per source: (batch of each sample,
    batches in order, date of each batch)."""
    out = {}
    if hub.has_table("lab_assays"):
        lab = hub.read_table("lab_assays")
        given = lab["batch"].fillna("").astype(str).str.strip() if "batch" in lab.columns else None
        file = lab["source_file"].fillna("").astype(str).map(lambda f: Path(f).stem) if "source_file" in lab \
            else pd.Series("", index=lab.index)
        batch = given.where(given != "", file) if given is not None else file
        out["lab"] = (dict(zip(lab["sample_id"], batch)), list(dict.fromkeys(b for b in batch if b)), {})
    if hub.has_table("pxrf_samples"):
        px = hub.read_table("pxrf_samples")
        if "first_timestamp" in px.columns:
            day = pd.to_datetime(px["first_timestamp"], errors="coerce").dt.strftime("%Y-%m-%d").fillna("")
            days = sorted(d for d in set(day) if d)
            out["pxrf"] = (dict(zip(px["sample_id"], day)), days, {d: d for d in days})
    return out


def run_qaqc(cfg: Config, crm_values_path, blank_limit_ppm: float = 20.0) -> dict:
    """CRM recovery, blanks and field duplicates for pXRF (raw and calibrated) and lab results."""
    hub = Hub(cfg)
    certified = qaqc.read_crm_values(crm_values_path)
    qc = hub.read_table("qc_inserts") if hub.has_table("qc_inserts") else pd.DataFrame(columns=["sample_id", "qc_type", "material"])
    crm_of = dict(zip(qc.loc[qc["qc_type"] == "crm", "sample_id"], qc.loc[qc["qc_type"] == "crm", "material"]))
    blanks = list(qc.loc[qc["qc_type"] == "blank", "sample_id"])
    pairs: list[tuple[str, str]] = []
    if hub.has_vector("soil_samples"):
        s = hub.read_vector("soil_samples")
        d = s[s["qc_type"] == "field_duplicate"]
        pairs = [(o, dup) for o, dup in zip(d["duplicate_of"], d["sample_id"]) if isinstance(o, str) and o]

    sources = {}
    pxrf = _calibrated_pxrf(cfg, hub)
    if pxrf is not None:
        sources["pxrf_raw"] = _as_ppm(pxrf, use_calibrated=False)
        if any(c.endswith("_cal_ppm") for c in pxrf.columns):
            sources["pxrf_calibrated"] = _as_ppm(pxrf, use_calibrated=True)
    if hub.has_table("lab_assays"):
        sources["lab"] = _as_ppm(hub.read_table("lab_assays"), use_calibrated=False)

    tables, summary, batch_tables = {}, {}, {}
    batches = _batches(hub)
    for name, res in sources.items():
        els = _elements(res)
        crm = qaqc.crm_check(res, crm_of, certified)
        b = batches.get("lab" if name == "lab" else "pxrf")
        if b and len(b[1]) >= 2:  # one batch has nothing to compare with
            batch_tables[name] = qaqc.crm_by_batch(crm, *b)
        blank = qaqc.blank_check(res, blanks, {el: blank_limit_ppm for el in els if el not in MAJOR_ELEMENTS})
        have = set(res["sample_id"])  # e.g. the lab assays only a subset
        dups = qaqc.duplicate_check(res, [(o, d) for o, d in pairs if o in have and d in have], els)
        tables.update({f"{name}_crm": crm, f"{name}_blanks": blank, f"{name}_duplicates": dups})
        summary[name] = qaqc.qaqc_summary(crm=crm, blanks=blank, duplicates=dups)
    report = cfg.path("field") / "qa" / "qaqc_report.xlsx"
    report.parent.mkdir(parents=True, exist_ok=True)
    qaqc.write_qaqc_report(report, **{k: v for k, v in tables.items() if len(v)},
                           **{f"{k}_crm_batches": v for k, v in batch_tables.items() if len(v)})
    chart = report.parent / "crm_control.png"
    chart.unlink(missing_ok=True)
    chart = qaqc.crm_control_chart(chart, batch_tables)
    alerts = qaqc.batch_alerts(batch_tables)
    series = qaqc.series_status(batch_tables)
    # The same results for zamex Desktop's QA/QC tab: counts, the criteria, and every failed check.
    summary_file = report.parent / "qaqc_summary.json"
    summary_file.write_text(json.dumps({
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "crm_values": Path(crm_values_path).name, "blank_limit_ppm": blank_limit_ppm,
        "criteria": {"crm": "recovery within ±20 % of the certified value",
                     "blanks": f"below {blank_limit_ppm:g} ppm (major elements not checked)",
                     "duplicates": "half absolute relative difference (HARD) at most 20 %",
                     "batches": "CRM mean recovery per batch: outside ±20 %; 2 batches in a row beyond ±10 % on "
                                "the same side (drift); 5 in a row each higher or each lower (trend)"},
        "summary": summary, "failures": qaqc_failures(tables),
        "batches": {k: v.to_dict("records") for k, v in batch_tables.items()}, "batch_alerts": alerts,
        "batch_series": series,
        "control_chart": chart.name if chart else None}, indent=2, default=str))
    return {"summary": summary, "report": report, "summary_file": summary_file, "tables": tables,
            "batch_tables": batch_tables, "batch_alerts": alerts, "batch_series": series, "control_chart": chart}


def qaqc_failures(tables: dict[str, pd.DataFrame], limit: int = 500) -> list[dict]:
    """Every failed check (at most ``limit``) as {source, check, sample, element, detail}, worst first in each
    table: CRMs by how far the recovery is from 100 %, blanks and duplicates by value."""
    def g(v) -> str:
        return "–" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:,.4g}"

    out = []
    for name, table in tables.items():
        if not len(table) or "passed" not in table:
            continue
        source, check = name.rsplit("_", 1)
        bad = table[~table["passed"].astype(bool)]
        if check == "crm":
            bad = bad.assign(_o=(bad["recovery_pct"] - 100).abs()).sort_values("_o", ascending=False)
            rows = [{"sample": r.sample_id, "element": r.element,
                     "detail": f"{r.crm}: measured {g(r.measured_ppm)} ppm, certified {g(r.certified_ppm)} ppm "
                               f"({g(r.recovery_pct)} % recovery)"} for r in bad.itertuples()]
        elif check == "blanks":
            bad = bad.sort_values("measured_ppm", ascending=False)
            rows = [{"sample": r.sample_id, "element": r.element,
                     "detail": f"measured {g(r.measured_ppm)} ppm, limit {g(r.limit_ppm)} ppm"}
                    for r in bad.itertuples()]
        else:
            bad = bad.sort_values("hard_pct", ascending=False)
            rows = [{"sample": f"{r.original_id} / {r.duplicate_id}", "element": r.element,
                     "detail": f"{g(r.original_ppm)} and {g(r.duplicate_ppm)} ppm: HARD {g(r.hard_pct)} %"}
                    for r in bad.itertuples()]
        out += [{"source": source, "check": check, **row} for row in rows]
    return out[:limit]


def soil_geochem(cfg: Config) -> gpd.GeoDataFrame:
    """Field samples + best available value per element → hub layer ``soil_geochem``."""
    hub = Hub(cfg)
    samples = hub.read_vector("soil_samples")
    out = samples.copy()
    pxrf = _calibrated_pxrf(cfg, hub)
    lab = hub.read_table("lab_assays") if hub.has_table("lab_assays") else None
    elements = sorted(set(_elements(pxrf) if pxrf is not None else []) | set(_elements(lab) if lab is not None else []))
    for el in elements:
        value = pd.Series(np.nan, index=out.index)
        source = pd.Series("", index=out.index, dtype=object)
        for name, frame, col in (("pxrf", pxrf, f"{el}_ppm"), ("pxrf_calibrated", pxrf, f"{el}_cal_ppm"),
                                 ("lab", lab, f"{el}_ppm")):  # later entries take precedence
            if frame is None or col not in frame.columns:
                continue
            v = out["sample_id"].map(frame.set_index("sample_id")[col])
            hit = v.notna()
            value[hit], source[hit] = v[hit], name
        out[f"{el}_ppm"], out[f"{el}_source"] = value, source
    hub.write_vector(out, "soil_geochem")
    hub.register(name="soil_geochem", kind="vector", source_path="soil_samples + pxrf + lab",
                 stored_as=f"{hub.gpkg.name}:soil_geochem", crs=cfg.crs,
                 summary=f"{len(out)} samples, elements {', '.join(elements)}", source="zamex soil-geochem")
    return out


def soil_anomalies(cfg: Config, element: str | None = None, pathfinders: list[str] | None = None,
                   group_by: str | None = None) -> dict:
    """Anomalies on routine samples → hub layers soil_anomalies / soil_barren, plus a map.

    ``pathfinders`` (default ``field.pathfinders``) combine with the main element into one anomaly index;
    ``group_by`` (default ``field.anomaly_group_by``, "" for none) gives each ground type its own threshold."""
    fs = cfg.field
    el = element or fs.element or cfg.model.commodity
    hub = Hub(cfg)
    geo = soil_geochem(cfg)
    routine = geo[geo["qc_type"] == "routine"].reset_index(drop=True)  # duplicates would double-count sites
    col = f"{el}_ppm"
    if col not in routine.columns:
        raise ValueError(f"no {el} values yet; import pXRF or lab results first")
    group_by = fs.anomaly_group_by if group_by is None else group_by
    groups = routine[group_by] if group_by and group_by in routine.columns else None
    notes = []
    if group_by and groups is None:
        notes.append(f"no '{group_by}' field in the field records: one threshold for all ground")
    wanted = [p for p in (fs.pathfinders if pathfinders is None else pathfinders) if p != el]
    have = [p for p in wanted if f"{p}_ppm" in routine.columns and routine[f"{p}_ppm"].notna().sum() >= 5]
    if set(wanted) - set(have):
        notes.append(f"no results yet for {', '.join(sorted(set(wanted) - set(have)))}: left out of the index")
    common = dict(exclude=routine["contamination_flag"].astype(bool).to_numpy(),
                  barren_clearance_m=2 * fs.station_spacing_m, groups=groups, min_group=fs.min_group_samples)
    if have:
        flagged, stats = anomaly.detect_multi_element(routine, [el, *have], fs.anomaly_mad_k, **common)
        what = f"{el} + {', '.join(have)} index"
        title = f"{cfg.name}: soil anomaly index ({', '.join([el, *have])}), anomalies ≥ {stats['threshold_index']:.1f}"
        stats.update({"background_ppm": None, "threshold_ppm": None})
    else:
        flagged, stats = anomaly.detect_anomalies(routine, col, fs.anomaly_mad_k, **common)
        what = el
        by_type = groups is not None and sum(g["own_statistics"] for g in stats["by_ground"]) > 1
        title = (f"{cfg.name}: soil {el} (log10), anomalies " + ("above each ground type's threshold" if by_type
                                                                  else f"≥ {stats['threshold_ppm']:.0f} ppm"))
    stats["notes"] = notes
    stats["group_by"] = group_by if groups is not None else ""
    for name, mask in (("soil_anomalies", flagged["anomaly"]), ("soil_barren", flagged["barren"])):
        layer = flagged[mask.to_numpy()]
        if len(layer):
            hub.write_vector(layer, name)
            hub.register(name=name, kind="vector", source_path="soil_geochem", stored_as=f"{hub.gpkg.name}:{name}",
                         crs=cfg.crs, summary=f"{len(layer)} {what} samples", source="zamex soil-anomalies")
    out_dir = cfg.path("field") / "maps"
    stem = f"soil_{el}_{'_'.join(have)}_index" if have else f"soil_{el}_log10"
    mapped = anomaly.soil_map(out_dir / f"{stem}.tif", flagged, stats, fs.grid_cell_m, 1.5 * fs.line_spacing_m, title)
    by_target = (flagged.groupby("target_id").agg(samples=("anomaly", "size"), anomalies=("anomaly", "sum"),
                                                  max_ppm=(col, "max")).reset_index())
    return {**stats, "element": el, "by_target": by_target, **mapped}
