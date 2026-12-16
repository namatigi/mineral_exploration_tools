"""Stage 2: sampling plan, field-record validation, anomalies, model feedback,
and a whole synthetic field season end to end."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest

from zamex.demo.field_campaign import simulate_campaign
from zamex.demo.synthetic import generate
from zamex.field.anomaly import detect_anomalies
from zamex.field.design import plan_soil_sampling
from zamex.field.ids import is_valid_sample_id, make_sample_id
from zamex.field.ingest import ingest_field_records, read_field_records
from zamex.hub import Hub
from zamex.pipeline import run_all


@pytest.fixture(scope="module")
def season(tmp_path_factory):
    """Demo area at 400 m, modelled, with a sampling plan and a synthetic season."""
    from conftest import DEMO_YAML
    from zamex.config import Config

    root = tmp_path_factory.mktemp("field")
    cfg = Config.load(DEMO_YAML, overrides={
        "root": str(root),
        "area": {"resolution_m": 400},
        "model": {"n_bags": 4, "n_estimators": 60, "n_folds": 4},
        "field": {"line_spacing_m": 200, "station_spacing_m": 50, "max_targets": 2, "background_samples": 10},
    })
    generate(cfg, seed=3)
    run_all(cfg, plan=False)
    plan = plan_soil_sampling(cfg)
    campaign = simulate_campaign(cfg, cfg.path("field") / "incoming", seed=5)
    return cfg, plan, campaign


def test_check_digit_catches_single_digit_typos():
    sid = make_sample_id(4271)
    assert is_valid_sample_id(sid)
    for pos in range(2, len(sid)):
        for d in "0123456789":
            if d != sid[pos]:
                assert not is_valid_sample_id(sid[:pos] + d + sid[pos + 1:]), (sid, pos, d)


def test_plan_ids_duplicates_and_qc_schedule(season):
    cfg, plan, _ = season
    hub = Hub(cfg)
    planned = hub.read_vector("planned_samples")
    qc = hub.read_table("qc_inserts")
    ids = list(planned["sample_id"]) + list(qc["sample_id"])
    assert len(ids) == len(set(ids)) and all(is_valid_sample_id(s) for s in ids)
    dups = planned[planned["qc_type"] == "field_duplicate"]
    assert len(dups) == plan["routine"] // cfg.field.duplicate_every
    originals = planned.set_index("sample_id")
    for _, d in dups.iterrows():
        assert originals.loc[d["duplicate_of"], "geometry"].equals(d.geometry), "a duplicate is taken at its original's site"
    assert plan["background"] > 0 and set(qc["qc_type"]) == {"crm", "blank"}
    for key in ("xlsform", "qfield", "gpx", "planned_csv"):
        assert plan["files"][key].exists()


def test_field_validation_catches_every_planted_mistake(season):
    cfg, _, campaign = season
    r = ingest_field_records(cfg, campaign["field_records"])
    iss, inj = r["issues"], campaign["injected"]

    def flagged(check, severity):
        return set(iss[(iss["check"] == check) & (iss["severity"] == severity)]["sample_id"])

    assert inj["no_depth"] in flagged("depth_cm", "error")
    assert inj["twice"] in flagged("duplicate_submission", "error")
    assert any(not is_valid_sample_id(s) for s in flagged("sample_id", "error"))
    assert inj["far"] in flagged("location", "warning")
    assert inj["bad_gps"] in flagged("gps_accuracy", "warning")
    assert inj["road"] in flagged("contamination", "warning")
    assert r["rejected"] == 4  # typo, missing depth, and both copies of the double submission
    assert len(iss) == 7, iss  # nothing else was flagged
    samples = Hub(cfg).read_vector("soil_samples")
    assert samples.set_index("sample_id").loc[inj["road"], "contamination_flag"]


def test_qfield_project_and_crew_edits(season, tmp_path):
    """The generated QField project is consistent, and a crew's edits import correctly."""
    import xml.etree.ElementTree as ET

    from zamex.field.qfield_project import check_project
    from zamex.field.schema import FIELDS

    cfg, plan, _ = season
    proj = plan["files"]["qfield"]
    assert proj.suffix == ".qgs" and check_project(proj) == []
    root = ET.parse(proj).getroot()
    widgets = {f.get("name"): f.find("editWidget").get("type") for f in root.iter("field") if f.find("editWidget") is not None}
    for f in FIELDS:
        if f.kind in ("select_one", "select_multiple"):
            assert widgets[f.name] == "ValueRelation", f.name
        elif f.kind == "image":
            assert widgets[f.name] == "ExternalResource", f.name
        elif f.kind in ("integer", "decimal"):
            assert widgets[f.name] == "Range", f.name
    assert widgets["status"] == "ValueMap"
    defaults = {d.get("field"): d.get("expression") for d in root.iter("default")}
    assert "@position_coordinate" in defaults["gps_lat"] and "@position_horizontal_accuracy" in defaults["gps_accuracy_m"]

    # Crew edits in QField: three sites collected, one skipped, the rest untouched.
    q = gpd.read_file(proj.parent / "samples.gpkg", layer="samples")
    hub = Hub(cfg)
    done = set(hub.read_vector("soil_samples")["sample_id"]) if hub.has_vector("soil_samples") else set()
    routine = q[q["qc_type"] == "routine"]
    fresh = routine[~routine["sample_id"].isin(done)].head(1)  # the site to skip: one no crew has sampled yet
    rest = routine.drop(fresh.index).head(5)
    q = pd.concat([rest.iloc[:3], fresh, rest.iloc[3:]]).copy()
    q["status"] = ["collected", "collected", "collected", "skipped", "planned", "planned"]
    filled = {"sample_type": "soil", "collector": "M. Banda", "horizon": "B", "depth_cm": 30, "munsell": "7.5YR 5/6",
              "sieve_fraction": "lt180um", "gps_accuracy_m": 4.0, "collected_at": "2026-06-01 09:15:00"}
    for col, val in filled.items():
        q.loc[q["status"] == "collected", col] = val
    q["contamination"] = ["{none}", "{road,village}", "{none}", None, None, None]
    q.loc[q["status"] == "collected", "gps_lat"] = q["planned_lat"] + 0.00005   # ~5.5 m north of plan
    q.loc[q["status"] == "collected", "gps_lon"] = q["planned_lon"]
    path = tmp_path / "samples.gpkg"
    q.to_file(path, layer="samples", driver="GPKG")

    rec = read_field_records(path)
    assert len(rec) == 3 and rec.attrs["skipped"] == 1
    assert rec.attrs["skipped_ids"] == [q["sample_id"].iloc[3]]
    assert list(rec["contamination"]) == ["none", "road village", "none"]
    np.testing.assert_allclose(rec["gps_latitude"], q.loc[q["status"] == "collected", "gps_lat"])

    from zamex.field.ingest import validate_field_records

    accepted, issues = validate_field_records(rec, cfg, Hub(cfg).read_vector("planned_samples"))
    assert len(accepted) == 3, issues
    assert accepted["distance_from_plan_m"].between(4, 7).all()
    assert accepted["contamination_flag"].tolist() == [False, True, False]

    # The import keeps which site was skipped (for the site map); collecting it later removes it again.
    from zamex.field.ingest import ingest_field_records

    skipped_id = q["sample_id"].iloc[3]
    ingest_field_records(cfg, path)
    assert Hub(cfg).read_table("skipped_sites")["sample_id"].tolist() == [skipped_id]
    day2 = q["sample_id"] == skipped_id
    q.loc[day2, ["status", *filled, "contamination"]] = ["collected", *filled.values(), "{none}"]
    q.loc[q["sample_id"] == skipped_id, ["gps_lat", "gps_lon"]] = q.loc[q["sample_id"] == skipped_id,
                                                                     ["planned_lat", "planned_lon"]].to_numpy()
    q.to_file(tmp_path / "samples_day2.gpkg", layer="samples", driver="GPKG")
    ingest_field_records(cfg, tmp_path / "samples_day2.gpkg")
    assert Hub(cfg).read_table("skipped_sites").empty


def test_anomaly_statistics_are_robust():
    rng = np.random.default_rng(0)
    v = 10 ** rng.normal(np.log10(35), 0.15, 300)
    v[:12] = rng.uniform(400, 2000, 12)          # real anomalies
    v[12] = 50_000                               # a contaminated sample near a smelter
    excl = np.zeros(300, bool)
    excl[12] = True
    gdf = gpd.GeoDataFrame({"Cu_ppm": v}, geometry=gpd.points_from_xy(np.arange(300) * 100.0, np.zeros(300)),
                           crs="EPSG:32735")
    out, stats = detect_anomalies(gdf, "Cu_ppm", k=2.0, exclude=excl)
    assert 30 < stats["background_ppm"] < 40
    assert out["anomaly"][:12].all() and not out["anomaly"][12], "contaminated sample is not an anomaly"
    assert stats["anomalies"] < 25  # few false positives from the background tail
    assert not out["barren"][out["anomaly"]].any()


def test_soil_anomaly_clusters_count_as_one_occurrence_each():
    """Hundreds of samples on one soil halo must not flood the model's positives (it then ranked unseen deposits
    lower): each cluster counts as one occurrence, under its strongest samples; scattered points are unchanged."""
    from rasterio.transform import from_origin
    from zamex.grid import Grid
    from zamex.model.labels import cluster_positive_mask, positive_mask

    grid = Grid("EPSG:32735", from_origin(500_000, 8_600_000, 200, 200), 60, 60)
    src = (506_100.0, 8_593_900.0)  # a cell centre
    dx, dy = np.meshgrid(np.arange(-600, 601, 25.0), np.arange(-600, 601, 100.0))  # 25 m stations, 100 m lines
    halo = np.hypot(dx, dy) <= 600
    z = 2 + 4 * np.exp(-(dx[halo] ** 2 + dy[halo] ** 2) / 400**2) + np.random.default_rng(1).normal(0, 0.2, halo.sum())
    lone = (509_100.0, 8_591_100.0)  # one weak anomaly on its own, 4 km away
    anomalies = gpd.GeoDataFrame({"robust_z": np.r_[z, 2.1]},
                                 geometry=gpd.points_from_xy(np.r_[src[0] + dx[halo], lone[0]],
                                                             np.r_[src[1] + dy[halo], lone[1]]), crs=grid.crs)

    def at(*xy):
        return gpd.GeoDataFrame(geometry=gpd.points_from_xy(*zip(*xy)), crs=grid.crs)

    one = positive_mask(at(src), grid, 300).sum()
    assert positive_mask(anomalies, grid, 300).sum() > 5 * one  # every sample buffered: the old flood
    clustered = cluster_positive_mask(anomalies, grid, 300)
    assert clustered.sum() == 2 * one
    assert (clustered & positive_mask(at(src), grid, 0)).any() and (clustered & positive_mask(at(lone), grid, 0)).any()
    scattered = at((501_100, 8_599_100), (505_100, 8_595_100), (511_100, 8_589_100))  # e.g. occurrences added by hand
    assert (cluster_positive_mask(scattered, grid, 300) == positive_mask(scattered, grid, 300)).all()


def test_full_season_and_model_feedback(season):
    """pXRF + lab → calibration → QA/QC → anomalies → retrain with soil positives."""
    from zamex.field.workflow import calibrate_pxrf, ingest_lab, ingest_pxrf, run_qaqc, soil_anomalies
    from zamex.model.prospectivity import run_model

    cfg, _, c = season
    ingest_field_records(cfg, c["field_records"])
    px = ingest_pxrf(cfg, [c["pxrf"]])
    assert "Cu" in px["elements"] and px["samples"] > 50
    ingest_lab(cfg, [c["lab"]])

    cal = calibrate_pxrf(cfg)["calibration"]["Cu"]
    # Synthetic pXRF reads 30 % high: the lab~pXRF fit should find slope ~1, intercept ~log10(1/1.3).
    assert cal["r2"] > 0.9 and 0.95 < cal["slope"] < 1.05
    assert abs(cal["intercept"] - np.log10(1 / 1.3)) < 0.05

    result = run_qaqc(cfg, c["crm_values"])
    q = result["summary"]
    # Raw pXRF fails the +/-20 % CRM check (reads 30 % high); calibrated and lab results pass.
    assert q["pxrf_raw"]["crm"]["pass_rate_pct"] < 20, q
    assert q["pxrf_calibrated"]["crm"]["pass_rate_pct"] >= 90 and q["lab"]["crm"]["pass_rate_pct"] >= 90, q
    assert q["pxrf_calibrated"]["duplicates"]["n_checks"] > 0
    # ... and the same results are saved for the desktop app, with every failed check spelled out
    import json

    saved = json.loads(result["summary_file"].read_text())
    assert saved["summary"] == q and saved["crm_values"] == Path(c["crm_values"]).name
    raw_crm = [f for f in saved["failures"] if (f["source"], f["check"]) == ("pxrf_raw", "crm")]
    assert len(raw_crm) == q["pxrf_raw"]["crm"]["n_failed"] and "% recovery" in raw_crm[0]["detail"]

    # QA/QC batch by batch: the demo lab creeps up 2-16 % over six batches; every CRM passes the +/-20 % check,
    # but the batch rules catch the drift, and the chart is drawn.
    lab_series = [s for s in saved["batch_series"] if s["source"] == "lab"]
    assert lab_series and all(s["batches"] == 6 and s["flagged"] >= 1 for s in lab_series), lab_series
    assert lab_series[0]["latest"]["batch"] == "ZM26-006" and result["control_chart"].exists()
    import openpyxl

    assert "lab_crm_batches" in openpyxl.load_workbook(result["report"]).sheetnames

    a = soil_anomalies(cfg)  # the demo config: Cu with Co and As, thresholds per horizon
    assert a["anomalies"] > 0 and a["map"].exists() and a["elements"] == ["Cu", "Co", "As"]
    assert {g["ground"] for g in a["by_ground"]} >= {"B", "laterite"} and a["map"].name == "soil_Cu_Co_As_index.png"
    single = soil_anomalies(cfg, pathfinders=[], group_by="")
    by_ground = soil_anomalies(cfg, pathfinders=[])
    lat = {g["ground"]: g for g in by_ground["by_ground"]}
    assert lat["laterite"]["background_ppm"] > 1.3 * lat["B"]["background_ppm"], "laterite carries more copper"
    geo = Hub(cfg).read_vector("soil_geochem")
    on_laterite = geo[(geo["qc_type"] == "routine") & (geo["horizon"] == "laterite")]
    assert single["by_ground"][0]["ground"] == "all" and len(on_laterite) > 0
    a = soil_anomalies(cfg)  # back to the index for the model below
    base = run_model(cfg)
    cfg.model.extra_positive_layers = ["soil_anomalies"]
    cfg.model.reliable_negative_layers = ["soil_barren"]
    fed = run_model(cfg)
    assert fed["positive_cells"] > base["positive_cells"]
    assert fed["reliable_negative_cells"] > 0
    # ... with each anomaly cluster adding no more than one occurrence's worth of positive cells
    from zamex.model.labels import cluster_centres, positive_mask

    soil, grid, buffer_m = Hub(cfg).read_vector("soil_anomalies"), cfg.grid(), cfg.model.positive_buffer_m
    per_point = positive_mask(soil.iloc[:1], grid, buffer_m).sum()
    clusters = cluster_centres(soil, grid, buffer_m)
    assert len(clusters) < len(soil)
    assert fed["positive_cells"] - base["positive_cells"] <= len(clusters) * per_point

    # a report on a target over the sampled ground tells its follow-up, whatever number the target had.
    # Trained on the soil anomalies alone (the default): at 400 m each anomaly cluster is one positive cell, and with
    # the barren sites as negatives around it, no target of min_target_cells is left on the sampled ground.
    cfg.model.reliable_negative_layers = []
    run_model(cfg)
    import re

    from zamex.report import target_report

    targets = gpd.read_file(cfg.path("outputs") / "targets.gpkg", layer="targets")
    samples = Hub(cfg).read_vector("soil_samples")
    on_ground = targets[targets.intersects(samples.geometry.buffer(cfg.field.target_margin_m).union_all())]
    pdf = target_report(cfg, on_ground["target_id"].iloc[0])
    assert len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes())) == 2, "two pages"
