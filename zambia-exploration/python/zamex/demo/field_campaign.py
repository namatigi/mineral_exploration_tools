"""SYNTHETIC soil-sampling campaign for the demo and tests (not real data).

Given a sampling plan (``zamex field-plan``) over the synthetic demo area,
this writes what a field season would produce:

* a KoboToolbox-style CSV export of the field forms, with realistic mistakes
  (a mistyped sample ID, a site recorded far from its planned position, a
  missing depth, a double submission, a poor GPS fix, a sample next to a
  road)
* a portable-XRF export: two readings per sample, reading 30 % high (an
  instrument bias the lab calibration must remove), "<LOD" for low values
* a lab assay sheet for a subset of samples, with CRMs and blanks
* the certified values of the reference material

Soil Cu follows the synthetic deposits, hidden ones included: a log-normal
background around 35 ppm plus a dispersion halo about 400 m wide.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from pyproj import Transformer

from zamex.config import Config
from zamex.field.ids import luhn_check_digit
from zamex.hub import Hub

CRM_CERTIFIED = {"Cu": 2000.0, "Zn": 450.0}
PXRF_LOD = {"Cu": 12.0, "Zn": 8.0, "Co": 25.0, "As": 6.0}
#: Laterite scavenges metals: its background is this many times that of residual soil (zamex.field.anomaly).
LATERITE_FACTOR = {"Cu": 1.8, "Zn": 1.3, "Co": 2.0, "As": 3.0}
#: The lab's results creep up batch by batch; every CRM still passes the ±20 % check, only a trend shows it.
LAB_DRIFT = [1.00, 1.02, 1.05, 1.08, 1.12, 1.16]


def _deposit_xy(cfg: Config) -> np.ndarray:
    hub = Hub(cfg)
    occ = hub.read_vector("occurrences").to_crs(cfg.crs)
    xy = [np.column_stack([occ.geometry.x, occ.geometry.y])]
    if "truth" in cfg.paths and cfg.path("truth").exists():
        t = pd.read_csv(cfg.path("truth"))
        x, y = Transformer.from_crs("EPSG:4326", cfg.crs, always_xy=True).transform(t["lon"], t["lat"])
        xy.append(np.column_stack([x, y]))
    return np.vstack(xy)


def true_soil(x: np.ndarray, y: np.ndarray, deposits: np.ndarray, rng: np.random.Generator) -> dict[str, np.ndarray]:
    d = np.sqrt((x[:, None] - deposits[None, :, 0]) ** 2 + (y[:, None] - deposits[None, :, 1]) ** 2).min(axis=1)
    halo = np.exp(-((d / 400.0) ** 2))
    cu = 10 ** rng.normal(np.log10(35), 0.18, len(x)) + 900 * halo * rng.uniform(0.6, 1.4, len(x))
    zn = 10 ** rng.normal(np.log10(30), 0.15, len(x)) + 120 * halo
    return {"Cu": cu, "Zn": zn}


def pathfinders(x: np.ndarray, y: np.ndarray, deposits: np.ndarray, rng: np.random.Generator) -> dict:
    """Cobalt and arsenic: Copperbelt pathfinders, with a halo like copper's but noisier."""
    d = np.sqrt((x[:, None] - deposits[None, :, 0]) ** 2 + (y[:, None] - deposits[None, :, 1]) ** 2).min(axis=1)
    halo = np.exp(-((d / 450.0) ** 2))
    co = 10 ** rng.normal(np.log10(18), 0.2, len(x)) + 160 * halo * rng.uniform(0.4, 1.6, len(x))
    as_ = 10 ** rng.normal(np.log10(6), 0.25, len(x)) + 25 * halo * rng.uniform(0.3, 1.7, len(x))
    return {"Co": co, "As": as_}


def _spread(ids: list[str], *inserts: list[str]) -> dict[str, float]:
    """Where each sample falls in the order of analysis (0 to 1): samples in ID order, with each set of QC inserts
    spread evenly through them, as a lab or a pXRF operator puts them in every batch."""
    pos = {s: i / max(len(ids), 1) for i, s in enumerate(sorted(ids))}
    for group in inserts:
        pos.update({s: (k + 0.5) / len(group) for k, s in enumerate(sorted(group))})
    return pos


def _typo(sample_id: str) -> str:
    """Change one digit so the check digit no longer matches."""
    digits = sample_id[2:-1]
    i = len(digits) // 2
    bad = digits[:i] + str((int(digits[i]) + 3) % 10) + digits[i + 1:]
    wrong = str((int(luhn_check_digit(bad)) + 1) % 10)
    return sample_id[:2] + bad + wrong


def simulate_campaign(cfg: Config, out_dir, seed: int = 11, lab_fraction: float = 0.3) -> dict:
    rng = np.random.default_rng(seed)
    hub = Hub(cfg)
    planned = hub.read_vector("planned_samples").to_crs(cfg.crs)
    qc = hub.read_table("qc_inserts")
    out_dir.mkdir(parents=True, exist_ok=True)

    x, y = planned.geometry.x.to_numpy(), planned.geometry.y.to_numpy()
    deposits = _deposit_xy(cfg)
    truth = true_soil(x, y, deposits, rng)
    # Pathfinders, ground types and lab batches came later: they draw from their own generator, so the values
    # above stay as they were for a given seed.
    extra = np.random.default_rng(seed + 1000)
    truth.update(pathfinders(x, y, deposits, extra))
    # A field duplicate is the same soil as its original, give or take sampling error.
    dup_of = planned["duplicate_of"].fillna("")
    idx = {s: i for i, s in enumerate(planned["sample_id"])}
    for i in np.flatnonzero(dup_of.to_numpy() != ""):
        j = idx[dup_of.iloc[i]]
        for el in truth:
            truth[el][i] = truth[el][j] * (rng if el in CRM_CERTIFIED else extra).normal(1.0, 0.08)

    # ---- field forms (KoboToolbox CSV export) ---------------------------
    jx, jy = x + rng.normal(0, 3, len(x)), y + rng.normal(0, 3, len(y))
    lon, lat = Transformer.from_crs(cfg.crs, "EPSG:4326", always_xy=True).transform(jx, jy)
    t0 = datetime(2026, 6, 1, 7, 0, tzinfo=timezone.utc)
    n = len(planned)
    acc = rng.uniform(2, 8, n).round(1)
    rec = pd.DataFrame({
        "start": [(t0 + timedelta(minutes=12 * i)).isoformat() for i in range(n)],
        "end": [(t0 + timedelta(minutes=12 * i + 9)).isoformat() for i in range(n)],
        "deviceid": "collect:demo",
        "sample_id": planned["sample_id"].to_numpy(),
        "target_id": planned["target_id"].to_numpy(),
        "sample_type": "soil",
        "qc_type": planned["qc_type"].to_numpy(),
        "duplicate_of": dup_of.to_numpy(),
        "gps": [f"{la:.7f} {lo:.7f} 1300 {a}" for la, lo, a in zip(lat, lon, acc)],
        "_gps_latitude": np.round(lat, 7), "_gps_longitude": np.round(lon, 7),
        "_gps_altitude": 1300, "_gps_precision": acc,
        "collector": rng.choice(["M. Banda", "C. Phiri", "J. Mwale"], n),
        "horizon": rng.choice(["B", "B", "B", "laterite"], n),
        "depth_cm": rng.integers(20, 45, n),
        "munsell": rng.choice(["7.5YR 5/6", "5YR 4/6", "10YR 6/4", "2.5YR 4/8"], n),
        "texture": rng.choice(["sandy_loam", "loam", "sandy_clay_loam"], n),
        "moisture": "dry",
        "coarse_fragments_pct": rng.integers(0, 30, n),
        "landform": rng.choice(["upper_slope", "mid_slope", "flat"], n),
        "slope_deg": rng.integers(0, 8, n),
        "vegetation": rng.choice(["miombo", "miombo", "grassland", "cultivated"], n),
        "contamination": "none",
        "sieve_fraction": "lt180um",
        "weight_g": rng.uniform(300, 600, n).round(0),
        "notes": "",
        "_uuid": [f"uuid-{i:05d}" for i in range(n)],
        "_submission_time": [(t0 + timedelta(minutes=12 * i + 20)).isoformat() for i in range(n)],
    })
    for i in np.flatnonzero(dup_of.to_numpy() != ""):  # a duplicate comes from the same hole as its original
        rec.at[i, "horizon"] = rec.at[idx[dup_of.iloc[i]], "horizon"]
    laterite = rec["horizon"].to_numpy() == "laterite"
    for el, factor in LATERITE_FACTOR.items():
        truth[el][laterite] *= factor
    routine = np.flatnonzero(rec["qc_type"].to_numpy() == "routine")
    typo, far, nodepth, twice, badgps, road = rng.choice(routine, 6, replace=False)
    good_id = rec.at[typo, "sample_id"]
    rec.at[typo, "sample_id"] = _typo(good_id)
    lo2, la2 = Transformer.from_crs(cfg.crs, "EPSG:4326", always_xy=True).transform(x[far] + 85, y[far])
    rec.at[far, "_gps_latitude"], rec.at[far, "_gps_longitude"] = round(la2, 7), round(lo2, 7)
    rec.at[far, "gps"] = f"{la2:.7f} {lo2:.7f} 1300 {acc[far]}"
    rec.at[nodepth, "depth_cm"] = None
    rec.at[badgps, "_gps_precision"] = 25.0
    rec.at[badgps, "gps"] = rec.at[badgps, "gps"].rsplit(" ", 1)[0] + " 25.0"
    rec.at[road, "contamination"] = "road"
    rec = pd.concat([rec, rec.iloc[[twice]]], ignore_index=True)  # the same form sent twice
    field_csv = out_dir / "kobo_export_soil.csv"
    rec.to_csv(field_csv, index=False)

    # ---- portable XRF ---------------------------------------------------
    rows = []
    reading = 1000
    crm_ids = qc.loc[qc["qc_type"] == "crm", "sample_id"].tolist()
    blank_ids = qc.loc[qc["qc_type"] == "blank", "sample_id"].tolist()
    order = _spread(planned["sample_id"].tolist(), crm_ids, blank_ids)
    n_days = max(1, round((len(planned) + len(crm_ids) + len(blank_ids)) / 100))  # about 100 samples a day
    measured: list[tuple[str, dict]] = [(s, {el: truth[el][i] for el in truth}) for i, s in enumerate(planned["sample_id"])]
    measured += [(s, dict(CRM_CERTIFIED)) for s in crm_ids]
    measured += [(s, {el: rng.uniform(0, 3) for el in CRM_CERTIFIED}) for s in blank_ids]
    for sid, vals in measured:
        for _ in range(2):
            reading += 1
            day = (datetime(2026, 6, 20) + timedelta(days=min(int(order[sid] * n_days), n_days - 1))).strftime(
                "%Y-%m-%d")
            row = {"Reading #": reading, "Date": day, "Time": f"{8 + reading % 9:02d}:{reading % 60:02d}:00",
                   "Sample ID": sid, "Mode": "Soil"}
            for el, v in vals.items():
                # Instrument reads 30 % high (a typical uncalibrated soil-mode bias), 6 % noise.
                m = 1.3 * v * (rng if el in CRM_CERTIFIED else extra).lognormal(0, 0.06)
                row[el] = "<LOD" if m < PXRF_LOD[el] else round(m, 1)
                row[f"{el} Err"] = round(max(m, PXRF_LOD[el]) * 0.08, 1)
            # Laterite soils carry a few % Fe; blank material (quartz sand) almost none.
            row["Fe %"] = round(rng.uniform(0.02, 0.08) if sid in blank_ids else rng.uniform(2.0, 6.0), 2)
            rows.append(row)
    pxrf_csv = out_dir / "pxrf_vanta_export.csv"
    pd.DataFrame(rows).to_csv(pxrf_csv, index=False)

    # ---- lab assays (subset + CRMs + blanks) ----------------------------
    sent = rng.choice(routine, int(lab_fraction * len(routine)), replace=False)
    lab_rows = []
    for i in sent:
        sid = planned["sample_id"].iloc[i]
        lab_rows.append({"Sample_ID": sid, **{f"{el}_ppm": round(truth[el][i] * rng.lognormal(0, 0.03), 1)
                                              for el in CRM_CERTIFIED}})
        lab_rows[-1].update({f"{el}_ppm": round(truth[el][i] * extra.lognormal(0, 0.03), 1)
                             for el in truth if el not in CRM_CERTIFIED})
    for s in crm_ids:
        lab_rows.append({"Sample_ID": s, **{f"{el}_ppm": round(v * rng.lognormal(0, 0.02), 1) for el, v in CRM_CERTIFIED.items()}})
    for s in blank_ids:
        lab_rows.append({"Sample_ID": s, **{f"{el}_ppm": "<0.5" for el in CRM_CERTIFIED}})
    # The samples went to the lab in six batches, each with its share of CRMs and blanks; each batch reads a
    # little higher than the one before.
    lab = pd.DataFrame(lab_rows)
    lab_order = _spread([planned["sample_id"].iloc[i] for i in sent], crm_ids, blank_ids)
    lab = lab.assign(_o=lab["Sample_ID"].map(lab_order)).sort_values(["_o", "Sample_ID"], kind="stable")
    lab = lab.drop(columns="_o").reset_index(drop=True)
    batch = np.minimum((lab["Sample_ID"].map(lab_order).to_numpy() * len(LAB_DRIFT)).astype(int), len(LAB_DRIFT) - 1)
    for col in [c for c in lab.columns if c.endswith("_ppm")]:
        num = pd.to_numeric(lab[col], errors="coerce")
        drifted = (num * np.asarray(LAB_DRIFT)[batch]).round(1)
        lab[col] = np.where(num.notna(), drifted.astype(object), lab[col].astype(object))
    lab.insert(1, "Batch", [f"ZM26-{b + 1:03d}" for b in batch])
    lab_csv = out_dir / "lab_assays.csv"
    lab.to_csv(lab_csv, index=False)

    crm_csv = out_dir / "crm_values.csv"
    pd.DataFrame([{"crm": "CRM-A", "element": el, "value": v, "unit": "ppm"} for el, v in CRM_CERTIFIED.items()]).to_csv(
        crm_csv, index=False)

    return {"field_records": field_csv, "pxrf": pxrf_csv, "lab": lab_csv, "crm_values": crm_csv,
            "injected": {"typo_of": good_id, "far": rec.at[far, "sample_id"], "no_depth": rec.at[nodepth, "sample_id"],
                         "twice": rec.at[twice, "sample_id"], "bad_gps": rec.at[badgps, "sample_id"],
                         "road": rec.at[road, "sample_id"]},
            "samples": int(len(planned)), "pxrf_readings": len(rows), "lab_samples": len(lab_rows)}
