"""End to end on a small synthetic area: data → hub → features → model → plans."""

import geopandas as gpd

from zamex.demo.synthetic import generate
from zamex.hub import Hub
from zamex.pipeline import evaluate_hidden, run_all


def test_end_to_end(small_demo_cfg):
    cfg = small_demo_cfg
    summary = generate(cfg, seed=3)
    assert summary["revealed"] > 5

    result = run_all(cfg)

    # Hub: every layer ingested with provenance; distractor commodities dropped.
    cat = Hub(cfg).catalog()
    assert set(cat["name"]) >= {"mag_tmi", "k_pct", "lithology", "faults", "occurrences"}
    assert result["ingest"]["occurrences"] <= summary["revealed"]

    # Features include Rust-computed distances and derivatives.
    assert {"dist_fault_m", "dist_contact_m", "mag_tmi_hgm", "mag_tmi_tilt"} <= set(result["features"])

    # Model beats random on held-out blocks and finds targets.
    model = result["model"]
    assert model["cross_validation"]["mean_auc"] > 0.6
    assert model["targets"]["count"] > 0
    targets = gpd.read_file(cfg.path("outputs") / "targets.gpkg", layer="targets")
    assert targets["rank"].tolist() == sorted(targets["rank"])

    # Drone plans written, within battery limits, inside the study area.
    missions = result["missions"]
    assert (missions["waypoints_outside_area"] == 0).all()
    files = sorted(cfg.path("missions").glob("*.waypoints"))
    assert len(files) == missions["sorties"].sum()
    assert files[0].read_text().startswith("QGC WPL 110")
    # Each target gets a polygon geofence for zamex-gcs.
    for fence_file in missions["fence_file"]:
        fence = (cfg.path("missions") / fence_file).read_text().splitlines()
        assert fence[0] == "lon,lat" and len(fence) >= 4

    hidden = evaluate_hidden(cfg)
    assert hidden["hidden_deposits"] > 0
