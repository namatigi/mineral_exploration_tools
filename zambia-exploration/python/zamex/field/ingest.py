"""Field soil-sample records → validated hub layer ``soil_samples`` plus a QA issue list.

Reads ODK Central / KoboToolbox exports (CSV or Excel) and QField GeoPackages.
Column names are normalised (group prefixes stripped, the GPS variants of
each export tool unified) and every record is checked against the shared
schema and the sampling plan:

* errors (record rejected): missing or bad sample ID (shape or check digit),
  the same sample ID submitted twice, missing required fields, values outside
  the choice lists or numeric ranges, no GPS position
* warnings (record kept, flagged): GPS accuracy worse than the limit, more
  than the tolerance from the planned site, a sample ID not in the plan,
  a Munsell colour that does not parse, a field duplicate whose original is
  missing, contamination noted (such samples are excluded from anomaly
  statistics later)
"""

from __future__ import annotations

import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
from pyproj import Transformer

from zamex.config import Config
from zamex.field.ids import is_valid_sample_id, normalise_sample_id
from zamex.field.schema import FIELDS, FIELDS_BY_NAME, MUNSELL_PATTERN, choice_values
from zamex.hub import Hub
from zamex.hub.store import sha256_of

BACKGROUND = "background"
#: Contamination notes that make a sample unsafe for anomaly statistics.
CONTAMINATING = {"road", "mine_waste", "smelter_fallout", "village"}
ISSUE_COLUMNS = ["sample_id", "row", "severity", "check", "detail"]

_GPS_PART = re.compile(r"^_?gps[-_. ]?(latitude|longitude|altitude|accuracy|precision)$", re.I)


def _strip_group(col: str) -> str:
    """'site/horizon' or 'site-horizon' → 'horizon' (ODK/Kobo group prefixes)."""
    col = str(col).strip()
    if "/" in col:
        col = col.split("/")[-1]
    m = _GPS_PART.match(col)
    if m:
        part = m.group(1).lower()
        return "gps_" + ("accuracy" if part == "precision" else part)
    if "-" in col and col.split("-")[-1] in FIELDS_BY_NAME:
        col = col.split("-")[-1]
    return col


def read_field_records(path) -> pd.DataFrame:
    """Read an export into one row per record with normalised columns:
    schema fields (except gps) plus gps_latitude, gps_longitude, gps_altitude,
    gps_accuracy, collected_at, submission_id."""
    path = Path(path)
    suffix = path.suffix.lower()
    skipped, skipped_ids = 0, []
    if suffix == ".gpkg":
        layers = set(pyogrio.list_layers(path)[:, 0])
        gdf = gpd.read_file(path, layer="samples" if "samples" in layers else None)
        if gdf.crs is None:
            raise ValueError(f"{path.name} has no CRS")
        if "status" in gdf.columns:  # QField project: only sites marked Collected are samples
            status = gdf["status"].astype(str).str.strip().str.lower()
            skipped = int((status == "skipped").sum())
            if "sample_id" in gdf.columns:  # which sites, for the Field sampling page's site map
                skipped_ids = gdf.loc[status == "skipped", "sample_id"].dropna().astype(str).tolist()
            gdf = gdf[status == "collected"]
        ll = gdf.to_crs("EPSG:4326")
        df = pd.DataFrame(gdf.drop(columns="geometry"))
        # Position recorded by the phone at collection; else the (possibly moved) point.
        lon, lat = ll.geometry.x.to_numpy(), ll.geometry.y.to_numpy()
        if "gps_lat" in df and "gps_lon" in df:
            glat, glon = pd.to_numeric(df["gps_lat"], errors="coerce"), pd.to_numeric(df["gps_lon"], errors="coerce")
            have = (glat.notna() & glon.notna()).to_numpy()
            lat, lon = np.where(have, glat, lat), np.where(have, glon, lon)
        df["gps_longitude"], df["gps_latitude"] = lon, lat
        if "gps_accuracy_m" in df:
            df["gps_accuracy"] = df["gps_accuracy_m"]
        df = df.drop(columns=[c for c in ("gps_lat", "gps_lon") if c in df])
    elif suffix in (".xlsx", ".xls"):
        df = pd.read_excel(path, dtype=str)
    elif suffix == ".csv":
        df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    else:
        raise ValueError(f"{path.name}: expected .csv, .xlsx or .gpkg")

    df = df.rename(columns={c: _strip_group(c) for c in df.columns})
    df = df.loc[:, ~df.columns.duplicated()]
    # Combined geopoint "lat lon alt accuracy" (ODK/Kobo) when split columns are absent.
    if "gps" in df.columns and "gps_latitude" not in df.columns:
        parts = df["gps"].fillna("").astype(str).str.split(r"\s+", expand=True).reindex(columns=range(4))
        for i, name in enumerate(["gps_latitude", "gps_longitude", "gps_altitude", "gps_accuracy"]):
            df[name] = parts[i]
    for c in ["gps_latitude", "gps_longitude", "gps_altitude", "gps_accuracy"]:
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    for src in ("collected_at", "end", "start", "SubmissionDate", "_submission_time"):
        if src in df.columns:
            df["collected_at"] = df[src]
            break
    else:
        df["collected_at"] = None
    for src in ("_uuid", "instanceID", "KEY", "meta/instanceID"):
        if src in df.columns:
            df["submission_id"] = df[src]
            break
    else:
        df["submission_id"] = None
    for f in FIELDS:  # QGIS stores multi-select as {a,b}; ODK/Kobo as "a b"
        if f.kind == "select_multiple" and f.name in df.columns:
            df[f.name] = df[f.name].map(_multi)
    df["source_row"] = np.arange(2, len(df) + 2)  # spreadsheet row number, header = 1
    df = df.reset_index(drop=True)
    df.attrs["skipped"] = skipped
    df.attrs["skipped_ids"] = skipped_ids
    return df


def _multi(v):
    if _blank(v):
        return v
    s = str(v).strip()
    if s.startswith("{") and s.endswith("}"):
        s = s[1:-1]
    return " ".join(p.strip().strip('"') for p in re.split(r"[,\s]+", s) if p.strip().strip('"'))


def _blank(v) -> bool:
    return v is None or (isinstance(v, float) and np.isnan(v)) or str(v).strip() == ""


def validate_field_records(records: pd.DataFrame, cfg: Config, planned: gpd.GeoDataFrame | None = None
                           ) -> tuple[gpd.GeoDataFrame, pd.DataFrame]:
    """Check records; return (accepted samples in the grid CRS, issues)."""
    fs = cfg.field
    issues: list[dict] = []
    df = records.copy()
    df["sample_id"] = df.get("sample_id", pd.Series([None] * len(df))).map(
        lambda v: None if _blank(v) else normalise_sample_id(v))

    def issue(i, severity, check, detail):
        issues.append({"sample_id": df.at[i, "sample_id"], "row": int(df.at[i, "source_row"]),
                       "severity": severity, "check": check, "detail": detail})

    rejected = np.zeros(len(df), dtype=bool)
    counts = df["sample_id"].value_counts()
    for i in df.index:
        sid = df.at[i, "sample_id"]
        if sid is None:
            issue(i, "error", "sample_id", "missing sample ID")
            rejected[i] = True
            continue
        if not is_valid_sample_id(sid):
            issue(i, "error", "sample_id", f"{sid} fails the check digit or format (typo?)")
            rejected[i] = True
        if counts.get(sid, 0) > 1:
            issue(i, "error", "duplicate_submission", f"{sid} was submitted {counts[sid]} times; resolve which is right")
            rejected[i] = True

        is_dup = "qc_type" in df.columns and str(df.at[i, "qc_type"]).strip() == "field_duplicate"
        for f in FIELDS:
            if f.name in ("sample_id", "gps") or f.kind == "image":
                continue
            # The schema's only relevance rule: duplicate_of applies to field duplicates.
            if f.relevant and "field_duplicate" in f.relevant and not is_dup:
                continue
            v = df.at[i, f.name] if f.name in df.columns else None
            if _blank(v):
                if f.required:
                    issue(i, "error", f.name, "required value missing")
                    rejected[i] = True
                continue
            if f.choices:
                allowed = set(choice_values(f.choices))
                values = str(v).split() if f.kind == "select_multiple" else [str(v).strip()]
                bad = [x for x in values if x not in allowed]
                if bad:
                    issue(i, "error", f.name, f"{bad} not in the {f.choices} list")
                    rejected[i] = True
            elif f.kind in ("integer", "decimal"):
                x = pd.to_numeric(v, errors="coerce")
                if pd.isna(x) or (f.min is not None and x < f.min) or (f.max is not None and x > f.max):
                    issue(i, "error", f.name, f"{v!r} is not a number in {f.min}–{f.max}")
                    rejected[i] = True
            elif f.pattern and not re.match(MUNSELL_PATTERN if f.name == "munsell" else f.pattern, str(v).strip()):
                issue(i, "warning", f.name, f"{v!r} does not look like Munsell notation (e.g. 7.5YR 5/6)")

        lat, lon = df.at[i, "gps_latitude"], df.at[i, "gps_longitude"]
        if pd.isna(lat) or pd.isna(lon) or (lat == 0 and lon == 0):
            issue(i, "error", "gps", "no GPS position")
            rejected[i] = True
        acc = df.at[i, "gps_accuracy"]
        if pd.notna(acc) and acc > fs.gps_accuracy_max_m:
            issue(i, "warning", "gps_accuracy", f"GPS accuracy {acc:.0f} m (limit {fs.gps_accuracy_max_m:.0f} m)")

    # Location against the plan, unplanned IDs, duplicates without originals.
    ok = df[~rejected].copy()
    to_grid = Transformer.from_crs("EPSG:4326", cfg.crs, always_xy=True)
    x, y = to_grid.transform(ok["gps_longitude"].to_numpy(float), ok["gps_latitude"].to_numpy(float))
    ok["x"], ok["y"] = x, y
    ok["distance_from_plan_m"] = np.nan
    if planned is not None and len(planned):
        plan = planned.to_crs(cfg.crs).set_index("sample_id")
        for i in ok.index:
            sid = ok.at[i, "sample_id"]
            if sid not in plan.index:
                issue(i, "warning", "unplanned", f"{sid} is not in the sampling plan")
                continue
            p = plan.at[sid, "geometry"]
            d = float(np.hypot(ok.at[i, "x"] - p.x, ok.at[i, "y"] - p.y))
            ok.at[i, "distance_from_plan_m"] = round(d, 1)
            if d > fs.location_tolerance_m:
                issue(i, "warning", "location", f"{d:.0f} m from the planned site (tolerance {fs.location_tolerance_m:.0f} m)")
    present = set(ok["sample_id"])
    for i in ok.index:
        if ok.at[i, "qc_type"] == "field_duplicate":
            orig = normalise_sample_id(ok.at[i, "duplicate_of"]) if not _blank(ok.at[i, "duplicate_of"]) else None
            ok.at[i, "duplicate_of"] = orig
            if orig not in present:
                issue(i, "warning", "duplicate_of", f"original sample {orig} has no accepted record")

    contamination = ok["contamination"].fillna("").astype(str).str.split()
    ok["contamination_flag"] = contamination.map(lambda c: bool(set(c) & CONTAMINATING))
    for i in ok.index[ok["contamination_flag"]]:
        issue(i, "warning", "contamination", f"noted: {ok.at[i, 'contamination']}; excluded from anomaly statistics")
    tid = ok.get("target_id", pd.Series([None] * len(ok), index=ok.index))
    ok["is_background"] = tid.map(lambda v: _blank(v) or str(v).strip().lower() == BACKGROUND)

    for f in FIELDS:  # numeric dtypes for numeric fields
        if f.kind in ("integer", "decimal") and f.name in ok.columns:
            ok[f.name] = pd.to_numeric(ok[f.name], errors="coerce")
    keep = [f.name for f in FIELDS if f.name in ok.columns and f.name != "gps" and f.kind != "image"]
    extra = ["gps_latitude", "gps_longitude", "gps_altitude", "gps_accuracy", "collected_at", "submission_id",
             "distance_from_plan_m", "contamination_flag", "is_background", "source_row"]
    accepted = gpd.GeoDataFrame(ok[keep + extra].rename(columns={"gps_latitude": "lat", "gps_longitude": "lon",
                                                                  "gps_altitude": "alt_m", "gps_accuracy": "gps_accuracy_m"}),
                                geometry=gpd.points_from_xy(ok["x"], ok["y"]), crs=cfg.crs)
    issues_df = pd.DataFrame(issues, columns=ISSUE_COLUMNS).sort_values(["severity", "row"]).reset_index(drop=True)
    return accepted.reset_index(drop=True), issues_df


def _record_skipped(hub: Hub, skipped_ids: list[str], source: str, collected: pd.DataFrame) -> None:
    """Hub table ``skipped_sites``: sites a crew marked Skipped (no access, unsafe). A later import that marks
    the site again replaces its row; one that collects it removes it."""
    if not skipped_ids and not hub.has_table("skipped_sites"):
        return
    old = hub.read_table("skipped_sites") if hub.has_table("skipped_sites") else \
        pd.DataFrame(columns=["sample_id", "source_file"])
    new = pd.DataFrame({"sample_id": skipped_ids, "source_file": source})
    table = pd.concat([old[~old["sample_id"].isin(new["sample_id"])], new], ignore_index=True)
    if len(collected):
        table = table[~table["sample_id"].isin(collected["sample_id"].astype(str))]
    hub.write_table(table.reset_index(drop=True), "skipped_sites")


def ingest_field_records(cfg: Config, path) -> dict:
    """Validate an export and merge accepted samples into the hub layer ``soil_samples``."""
    path = Path(path)
    hub = Hub(cfg)
    planned = hub.read_vector("planned_samples") if hub.has_vector("planned_samples") else None
    records = read_field_records(path)
    accepted, issues = validate_field_records(records, cfg, planned)
    accepted["source_file"] = path.name

    if hub.has_vector("soil_samples"):
        old = hub.read_vector("soil_samples")
        old = old[~old["sample_id"].isin(accepted["sample_id"])]
        merged = pd.concat([old, accepted], ignore_index=True) if len(old) else accepted
    else:
        merged = accepted
    merged = gpd.GeoDataFrame(merged, geometry="geometry", crs=cfg.crs)
    if len(merged):
        stored = hub.write_vector(merged, "soil_samples")
        hub.register(name="soil_samples", kind="vector", source_path=str(path), stored_as=stored, crs=cfg.crs,
                     summary=f"{len(merged)} field samples", source="field records", sha256=sha256_of(path))

    _record_skipped(hub, records.attrs.get("skipped_ids", []), path.name, merged)

    qa_dir = cfg.path("field") / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    report = qa_dir / f"{path.stem}_issues.csv"
    issues.to_csv(report, index=False)
    errors = issues[issues["severity"] == "error"]
    return {"records": int(len(accepted) + errors["row"].nunique()), "accepted": int(len(accepted)),
            "skipped_in_field": int(records.attrs.get("skipped", 0)),
            "rejected": int(errors["row"].nunique()), "warnings": int((issues["severity"] == "warning").sum()),
            "in_hub": int(len(merged)), "issues_file": report, "issues": issues}
