"""Soil-sampling plans over prospectivity targets.

For each selected target the plan puts sample sites on lines across strike,
inside the target outline plus a margin (grid geometry in Rust). It also
places background control sites in low-prospectivity ground, so later
anomalies can be judged against local background. Then it:

* gives every site a check-digit sample ID, in plan order
* adds a field duplicate after every Nth routine sample (same site, new ID)
* reserves IDs in the same sequence for the QC inserts the pXRF operator and
  lab add: certified reference materials (CRMs) and blanks
* writes the field-device files: XLSForm (ODK Collect / KoboToolbox), a QField
  project folder (``qfield/``), GPX for handheld GPS, CSV, and a QC
  insertion schedule
"""

from __future__ import annotations

import math

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Transformer

from zamex import kernels
from zamex import licences as lic_mod
from zamex.config import Config
from zamex.field import forms
from zamex.field.ids import make_sample_id
from zamex.grid import Grid
from zamex.hub import Hub
from zamex.model.targets import load_targets
from zamex.rasters import read_raster

BACKGROUND = "background"


def _target_sites(cfg: Config, targets: gpd.GeoDataFrame) -> list[dict]:
    fs = cfg.field
    rows = []
    for t in targets.itertuples():
        area = t.geometry.buffer(fs.target_margin_m)
        if area.geom_type != "Polygon":
            area = area.convex_hull
        sites = kernels.sample_grid(list(area.exterior.coords), fs.line_spacing_m, fs.station_spacing_m,
                                    fs.heading_deg, fs.stagger)
        rows += [{"target_id": t.target_id, "line": line, "station": st, "x": x, "y": y}
                 for x, y, line, st in sites]
    return rows


def _background_sites(cfg: Config, targets: gpd.GeoDataFrame, n: int, seed: int, whole=None) -> list[dict]:
    """Sites in the lower half of the prospectivity ranking, well away from
    targets and known occurrences (and inside the licences, when ``whole`` is given)."""
    prosp = cfg.path("outputs") / "prospectivity.tif"
    if n <= 0 or not prosp.exists():
        return []
    grid = Grid.from_raster(prosp)
    rank = read_raster(prosp)[0][2]
    X, Y = grid.cell_centers()
    ok = np.isfinite(rank) & (rank < 0.5)
    if whole is not None:
        ok &= lic_mod.inside(X.ravel(), Y.ravel(), whole).reshape(ok.shape)
    keep_out = targets.geometry.buffer(500).union_all()
    hub = Hub(cfg)
    if hub.has_vector("occurrences"):
        keep_out = keep_out.union(hub.read_vector("occurrences").to_crs(grid.crs).buffer(1000).union_all())
    idx = np.flatnonzero(ok.ravel())
    rng = np.random.default_rng(seed)
    rows: list[dict] = []
    for i in rng.permutation(idx):
        x, y = float(X.ravel()[i]), float(Y.ravel()[i])
        if keep_out.contains(gpd.points_from_xy([x], [y])[0]):
            continue
        rows.append({"target_id": BACKGROUND, "line": 0, "station": 0, "x": x, "y": y})
        if len(rows) >= n:
            break
    return rows


def plan_soil_sampling(cfg: Config, target_ids: list[str] | None = None, write: bool = True) -> dict:
    """Plan soil sampling for the selected targets; write field files and the hub layer."""
    fs = cfg.field
    lic = lic_mod.load(cfg) if fs.stay_in_licence else None
    whole = lic_mod.union(lic)
    targets = load_targets(cfg.path("outputs") / "targets.gpkg", target_ids, fs.max_targets, fs.prefer_new_targets,
                           licences=lic)
    sites = _target_sites(cfg, targets)
    keep = lic_mod.inside([p["x"] for p in sites], [p["y"] for p in sites], whole)
    outside_licence = int((~keep).sum())
    sites = [p for p, k in zip(sites, keep) if k]
    sites += _background_sites(cfg, targets, fs.background_samples, cfg.model.random_state, whole)
    if not sites:
        raise ValueError("the plan has no sample sites; check the spacings and targets"
                         + (" (and your licences)" if whole is not None else ""))

    n = fs.first_sample_number
    planned: list[dict] = []
    routine = 0
    for s in sites:
        sid = make_sample_id(n, fs.sample_prefix)
        n += 1
        planned.append({**s, "sample_id": sid, "qc_type": "routine", "duplicate_of": None})
        routine += 1
        if fs.duplicate_every and routine % fs.duplicate_every == 0:
            planned.append({**s, "sample_id": make_sample_id(n, fs.sample_prefix), "qc_type": "field_duplicate",
                            "duplicate_of": sid})
            n += 1

    # Reserved IDs for QC inserts. A CRM after every crm_every samples, a blank after every blank_every.
    inserts = []
    total = len(planned)
    for kind, every in (("crm", fs.crm_every), ("blank", fs.blank_every)):
        if not every:
            continue
        for k in range(math.ceil(total / every)):
            after = planned[min((k + 1) * every, total) - 1]["sample_id"]
            inserts.append({"sample_id": make_sample_id(n, fs.sample_prefix), "qc_type": kind,
                            "material": fs.crm_names[k % len(fs.crm_names)] if kind == "crm" else "blank",
                            "insert_after": after})
            n += 1

    gdf = gpd.GeoDataFrame(planned, geometry=gpd.points_from_xy([p["x"] for p in planned], [p["y"] for p in planned]),
                           crs=cfg.crs)
    lon, lat = Transformer.from_crs(cfg.crs, "EPSG:4326", always_xy=True).transform(gdf["x"].to_numpy(), gdf["y"].to_numpy())
    gdf["lon"], gdf["lat"] = np.round(lon, 7), np.round(lat, 7)
    qc = pd.DataFrame(inserts, columns=["sample_id", "qc_type", "material", "insert_after"])

    by_target = (gdf.groupby("target_id")["qc_type"].value_counts().unstack(fill_value=0)
                 .reindex(columns=["routine", "field_duplicate"], fill_value=0).reset_index())
    summary = {"targets": list(targets["target_id"]), "routine": int((gdf["qc_type"] == "routine").sum()),
               "field_duplicates": int((gdf["qc_type"] == "field_duplicate").sum()),
               "background": int((gdf["target_id"] == BACKGROUND).sum()),
               "crm_inserts": int((qc["qc_type"] == "crm").sum()), "blank_inserts": int((qc["qc_type"] == "blank").sum()),
               "first_id": gdf["sample_id"].iloc[0], "last_id": (qc["sample_id"].iloc[-1] if len(qc) else gdf["sample_id"].iloc[-1]),
               "by_target": by_target, "outside_licence": outside_licence,
               "licence_notes": lic_mod.expiry_notes(lic)}
    if not write:
        summary["planned"], summary["qc_inserts"] = gdf, qc
        return summary

    out = cfg.path("field") / "plan"
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "planned_gpkg": out / "planned_samples.gpkg",
        "planned_csv": out / "planned_samples.csv",
        "qc_inserts": out / "qc_inserts.csv",
        "xlsform": out / "zamex_soil_form.xlsx",
        "gpx": out / "planned_samples.gpx",
    }
    files["planned_gpkg"].unlink(missing_ok=True)
    gdf.drop(columns=["x", "y"]).to_file(files["planned_gpkg"], layer="samples", driver="GPKG")
    gdf.drop(columns="geometry").to_csv(files["planned_csv"], index=False)
    qc.to_csv(files["qc_inserts"], index=False)
    forms.build_xlsform(files["xlsform"], target_ids=list(targets["target_id"]))
    forms.export_gpx(gdf, files["gpx"])

    hub = Hub(cfg)
    stored = hub.write_vector(gdf.drop(columns=["x", "y"]), "planned_samples")
    hub.register(name="planned_samples", kind="vector", source_path=str(files["planned_gpkg"]), stored_as=stored,
                 crs=cfg.crs, summary=f"{len(gdf)} planned sites/duplicates over {len(targets)} targets",
                 source="zamex field-plan")
    hub.write_table(qc, "qc_inserts")
    from zamex.field.qfield_project import build_qfield_project  # needs the hub layer written above

    files["qfield"] = build_qfield_project(cfg)["project"]
    summary["files"] = files
    return summary
