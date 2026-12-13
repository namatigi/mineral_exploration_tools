"""Command line: ``zamex <command> [-c CONFIG]``."""

from __future__ import annotations

import argparse
import json
import sys
import time

from zamex import progress
from zamex.config import Config

DEFAULT_CONFIG = "config/pilot_area.yaml"
DEMO_CONFIG = "config/demo.yaml"


def _print_model(report: dict) -> None:
    cv = report["cross_validation"]
    cap = cv["capture_of_held_out_positives"]
    fmt = lambda v: "n/a" if v is None else f"{v:.0%}"  # noqa: E731
    print(f"  cells modelled       {report['cells_modelled']:,} ({report['positive_cells']} positive)")
    print(f"  spatial-CV AUC       {cv['mean_auc']:.3f}" if cv["mean_auc"] is not None else "  spatial-CV AUC       n/a")
    print(f"  held-out occurrences in top 5/10/20% of area: "
          f"{fmt(cap['top_5pct'])} / {fmt(cap['top_10pct'])} / {fmt(cap['top_20pct'])}  (random = 5/10/20%)")
    print(f"  top features         {', '.join(report['top_features'])}")
    t = report["targets"]
    print(f"  targets              {t['count']} ({t['new']} new) in top {t['top_pct_of_area']}% of area")
    print(f"  map                  {report['outputs']['map']}")


def _print_field_plan(r: dict) -> None:
    print(f"Sampling plan for {', '.join(r['targets'])}: {r['routine']} sites "
          f"({r['background']} background), {r['field_duplicates']} field duplicates, "
          f"{r['crm_inserts']} CRM and {r['blank_inserts']} blank inserts; IDs {r['first_id']}–{r['last_id']}")
    print(r["by_target"].to_string(index=False))
    for k, v in r.get("files", {}).items():
        print(f"  {k:13s} {v}")


def _print_field_ingest(path, r: dict) -> None:
    skipped = f", {r['skipped_in_field']} sites marked skipped" if r.get("skipped_in_field") else ""
    print(f"{path}: {r['accepted']} accepted, {r['rejected']} rejected, {r['warnings']} warnings{skipped} "
          f"({r['in_hub']} samples in hub); issues → {r['issues_file']}")
    iss = r["issues"]
    if len(iss):
        print(iss.head(15).to_string(index=False))


def _print_calibration(r: dict) -> None:
    for el, c in r["calibration"].items():
        print(f"  {el}: log10(lab) = {c['intercept']:.3f} + {c['slope']:.3f} x log10(pXRF)   R² {c['r2']:.3f}   n {c['n']}")
    print(f"  saved {r['file']}")


def _print_qaqc(r: dict) -> None:
    for source, summ in r["summary"].items():
        parts = [f"{check} {s['n_passed']}/{s['n_checks']} passed" for check, s in summ.items() if s.get("n_checks")]
        print(f"  {source:16s} " + ("; ".join(parts) if parts else "nothing to check"))
    print(f"  report {r['report']}")


def _print_anomalies(r: dict) -> None:
    print(f"Soil {r['element']}: background {r['background_ppm']} ppm, threshold {r['threshold_ppm']} ppm "
          f"(median + {r['k']} x robust spread); {r['anomalies']} anomalous, {r['barren']} barren of {r['usable']} "
          f"usable samples ({r['excluded_contaminated']} excluded as contaminated)")
    print(r["by_target"].to_string(index=False))
    print(f"  map {r['map']}")


def _demo_field(cfg: Config) -> None:
    """Plan → synthetic field season → import → calibrate → QA/QC → anomalies → retrain."""
    from zamex.demo.field_campaign import simulate_campaign
    from zamex.field.design import plan_soil_sampling
    from zamex.field.ingest import ingest_field_records
    from zamex.field.workflow import calibrate_pxrf, ingest_lab, ingest_pxrf, run_qaqc, soil_anomalies
    from zamex.model.prospectivity import run_model
    from zamex.pipeline import evaluate_hidden

    if not (cfg.path("outputs") / "targets.gpkg").exists():
        raise SystemExit("run `zamex demo` first: the field season needs its targets")
    before = evaluate_hidden(cfg)
    progress.advance(0, 8, "field-season steps")
    print("1. Sampling plan"); _print_field_plan(plan_soil_sampling(cfg))
    progress.advance(1, 8, "field-season steps")
    print("2. SYNTHETIC field season (not real data)")
    c = simulate_campaign(cfg, cfg.path("field") / "incoming")
    print(f"   {c['samples']} samples, {c['pxrf_readings']} pXRF readings, {c['lab_samples']} lab results; "
          f"mistakes planted: {c['injected']}")
    progress.advance(2, 8, "field-season steps")
    print("3. Field records"); _print_field_ingest(c["field_records"], ingest_field_records(cfg, c["field_records"]))
    progress.advance(3, 8, "field-season steps")
    print("4. pXRF and lab"); print("  ", ingest_pxrf(cfg, [c["pxrf"]])); print("  ", ingest_lab(cfg, [c["lab"]]))
    progress.advance(4, 8, "field-season steps")
    print("5. Calibration"); _print_calibration(calibrate_pxrf(cfg))
    progress.advance(5, 8, "field-season steps")
    print("6. QA/QC"); _print_qaqc(run_qaqc(cfg, c["crm_values"]))
    progress.advance(6, 8, "field-season steps")
    print("7. Anomalies"); _print_anomalies(soil_anomalies(cfg))
    progress.advance(7, 8, "field-season steps")
    print("8. Retrain with soil anomalies as extra positives")
    cfg.model.extra_positive_layers = ["soil_anomalies"]
    report = run_model(cfg)
    after = evaluate_hidden(cfg)
    cap = report["cross_validation"]["capture_of_held_out_positives"]
    print(f"   positives: {report['positive_cells_from_occurrences']} cells from occurrences → "
          f"{report['positive_cells']} with soil anomalies; spatial-CV AUC {report['cross_validation']['mean_auc']:.3f}, "
          f"top-10% capture {cap['top_10pct']:.0%}")
    print(f"   hidden deposits inside a target polygon: {before.get('inside_a_target')} → {after.get('inside_a_target')} "
          f"of {after['hidden_deposits']}; in top 5% of area: {before['in_top_5pct_of_area']:.0%} → {after['in_top_5pct_of_area']:.0%}")


def _import_geosoft(cfg: Config, args) -> None:
    from zamex import geosoft

    if args.info:
        print(geosoft.describe(args.input))
        return
    try:
        r = geosoft.import_geosoft(cfg, args.input, args.crs, args.channel, args.x_col, args.y_col,
                                   args.cell, args.radius, args.name)
    except geosoft.CRSNeeded as e:
        raise SystemExit(f"{e}\nRun again with --crs.")
    except ValueError as e:
        raise SystemExit(str(e))
    print(f"{args.input} → '{r['name']}': {r['summary']}")
    print(f"  range {r['min']:.6g} to {r['max']:.6g}, projection {r['crs']}")
    print(f"  raster {r['raster']}\n  map    {r['map']}")
    print(f"  to model with it, add to layers.rasters in {args.config}:\n"
          f"    - {{name: {r['name']}, path: {cfg_relative(cfg, r['raster'])}}}")


def cfg_relative(cfg: Config, path) -> str:
    from pathlib import Path

    try:
        return Path(path).resolve().relative_to(cfg.root).as_posix()
    except ValueError:
        return str(path)


def _parse_home(text: str | None):
    if not text:
        return None
    lon, lat = (float(v) for v in text.split(","))
    return (lon, lat)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="zamex", description="Zambia mineral exploration toolkit, stage 1")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name: str, help_: str, default=DEFAULT_CONFIG):
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("-c", "--config", default=default, help=f"YAML config (default {default})")
        return sp

    sd = add("demo", "generate synthetic data and run the whole pipeline", DEMO_CONFIG)
    sd.add_argument("--seed", type=int, default=7)
    add("ingest", "load raw layers into the data hub")
    add("features", "build the feature stack from the hub")
    add("train", "train the prospectivity model and extract targets")
    add("run", "ingest + features + train + plan-missions")
    sm = add("plan-missions", "drone survey plans for the top targets")
    sm.add_argument("--home", help="launch point as LON,LAT (default: each target's centroid)")
    sm.add_argument("--targets", nargs="*", help="target ids, e.g. T001 T004 (default: top N)")
    add("s2-export", "start a Sentinel-2 alteration export on Google Earth Engine")
    si = add("s2-indices", "compute alteration indices from a Sentinel-2 GeoTIFF onto the grid")
    si.add_argument("--input", required=True, help="multi-band Sentinel-2 GeoTIFF (e.g. the GEE export)")
    si.add_argument("--out-dir", default="data/raw/satellite")
    add("catalog", "list what is in the data hub and where it came from")
    sf = add("ingest-flight", "add a zamex-gcs flight log to the hub's flights layer")
    sf.add_argument("--log", required=True, nargs="+", help="flight log CSV(s) written by zamex-gcs")
    sg = add("grid-drone", "grid a drone sensor survey (CSV with lon/lat) into a GeoTIFF")
    sg.add_argument("--input", required=True, help="survey CSV, e.g. magnetometer export")
    sg.add_argument("--value-col", required=True, help="column to grid, e.g. mag_nT")
    sg.add_argument("--lon-col", default="lon")
    sg.add_argument("--lat-col", default="lat")
    sg.add_argument("--cell", type=float, default=5.0, help="cell size in metres (default 5)")
    sg.add_argument("--radius", type=float, help="search radius in metres (default 0.75 x line spacing)")
    sg.add_argument("--name", help="layer name (default drone_<value>_<file>)")
    sx = add("import-geosoft", "convert a Geosoft grid (.grd/.gxf), or grid XYZ line data, to GeoTIFF")
    sx.add_argument("--input", required=True, help="Geosoft .grd, .gxf or .xyz file")
    sx.add_argument("--info", action="store_true", help="only describe the file (projection, size, channels)")
    sx.add_argument("--crs", help="map projection if the file has none, e.g. EPSG:20935 (Arc 1950 / UTM zone 35S)")
    sx.add_argument("--channel", help="XYZ: channel to grid, e.g. MAG")
    sx.add_argument("--x-col", help="XYZ: easting/longitude channel (default: guessed, e.g. X)")
    sx.add_argument("--y-col", help="XYZ: northing/latitude channel (default: guessed, e.g. Y)")
    sx.add_argument("--cell", type=float, help="XYZ: cell size in metres (default: a quarter of the line spacing)")
    sx.add_argument("--radius", type=float, help="XYZ: search radius in metres (default: 0.75 x line spacing)")
    sx.add_argument("--name", help="layer name (default: from the file)")

    # ---- stage 2: field and soil ------------------------------------------
    sp = add("field-plan", "plan soil sampling over targets; write forms, QField/GPX files and QC schedule")
    sp.add_argument("--targets", nargs="*", help="target ids (default: top targets, new ones first)")
    sfi = add("field-ingest", "validate field records (Kobo/ODK CSV or Excel, QField GeoPackage) into the hub")
    sfi.add_argument("--input", required=True, nargs="+")
    spx = add("pxrf-ingest", "import portable-XRF exports (CSV/Excel) into the hub")
    spx.add_argument("--input", required=True, nargs="+")
    spx.add_argument("--instrument", default="auto", help="auto, vanta, niton, s1titan, sciaps or generic")
    sl = add("lab-ingest", "import laboratory assay sheets into the hub")
    sl.add_argument("--input", required=True, nargs="+")
    sc = add("pxrf-calibrate", "fit pXRF-to-lab calibration on samples measured both ways")
    sc.add_argument("--min-pairs", type=int, default=8)
    sq = add("qaqc", "CRM, blank and duplicate checks; writes an Excel QA/QC report")
    sq.add_argument("--crm-values", required=True, help="CSV with crm, element, value, unit")
    sq.add_argument("--blank-limit", type=float, default=20.0, help="max ppm in a blank (default 20)")
    sa = add("soil-anomalies", "soil anomalies, soil map, and model training layers")
    sa.add_argument("--element", help="element symbol (default: the model commodity)")
    sb = add("field-basemap", "offline basemap for the QField project: Sentinel-2 image + OpenStreetMap roads/rivers/places")
    sb.add_argument("--no-imagery", action="store_true", help="skip the Sentinel-2 image")
    sb.add_argument("--no-osm", action="store_true", help="skip OpenStreetMap features")
    sb.add_argument("--start", default="2025-05-01", help="imagery from (dry season recommended)")
    sb.add_argument("--end", default="2025-09-30")
    sb.add_argument("--max-cloud", type=float, default=5.0, help="max scene cloud cover %%")
    sb.add_argument("--resolution", type=float, default=10.0, help="image pixel size in metres (10 = full Sentinel-2)")
    add("demo-field", "SYNTHETIC field season on the demo targets, then retrain with the soil results", DEMO_CONFIG)

    args = p.parse_args(argv)
    cfg = Config.load(args.config)
    t0 = time.time()

    if args.cmd == "demo":
        from zamex.demo.synthetic import generate
        from zamex.pipeline import evaluate_hidden, run_all

        print("Generating SYNTHETIC Copperbelt-style data (not real geology)...")
        with progress.stage("Generate synthetic data", share=(0.0, 0.2)):
            print(" ", generate(cfg, seed=args.seed))
        with progress.stage("Run the pipeline", share=(0.2, 1.0)):
            result = run_all(cfg)
        print(f"Ingested: {result['ingest']}")
        print(f"Features ({len(result['features'])}): {', '.join(result['features'])}")
        print("Model:")
        _print_model(result["model"])
        hidden = evaluate_hidden(cfg)
        print(f"Deposits the model never saw ({hidden['hidden_deposits']}): "
              f"{hidden['in_top_10pct_of_area']:.0%} in top 10% of area, "
              f"{hidden.get('inside_a_target', 0)} inside a target polygon")
        if "missions" in result:
            print("Drone survey plans:")
            print(result["missions"][["target_id", "status", "area_km2", "n_lines", "line_km",
                                      "sorties", "flight_minutes"]].to_string(index=False))
    elif args.cmd == "ingest":
        from zamex.hub.ingest import ingest_all

        print(json.dumps(ingest_all(cfg), indent=2))
    elif args.cmd == "features":
        from zamex.pipeline import run_features

        stack = run_features(cfg)
        print(f"{len(stack.names)} features → {cfg.path('outputs') / 'features.tif'}")
    elif args.cmd == "train":
        from zamex.model.prospectivity import run_model

        _print_model(run_model(cfg))
    elif args.cmd == "run":
        from zamex.pipeline import run_all

        result = run_all(cfg)
        _print_model(result["model"])
        if "missions" in result:
            print(result["missions"].to_string(index=False))
    elif args.cmd == "plan-missions":
        from zamex.mission import plan_missions

        table = plan_missions(cfg, home_lonlat=_parse_home(args.home), target_ids=args.targets)
        print(table.to_string(index=False))
        print(f"Plans in {cfg.path('missions')}; read README.txt there before flying.")
    elif args.cmd == "s2-export":
        from zamex.satellite.gee import export_alteration

        print(json.dumps(export_alteration(cfg), indent=2))
        print("When the task finishes, download the GeoTIFF from Drive and run `zamex s2-indices --input <file>`.")
    elif args.cmd == "s2-indices":
        from zamex.satellite.indices import indices_from_geotiff, write_indices

        grid = cfg.grid()
        paths = write_indices(indices_from_geotiff(args.input, grid), grid, cfg.resolve(args.out_dir))
        for path in paths:
            print(path)
        print("Add these files under layers.rasters in the config, then run `zamex ingest`.")
    elif args.cmd == "catalog":
        from zamex.hub import Hub

        cat = Hub(cfg).catalog()
        print(cat[["name", "kind", "summary", "source", "ingested_utc"]].to_string(index=False) if len(cat) else "hub is empty")

    elif args.cmd == "ingest-flight":
        from zamex.drone import ingest_flight_log

        for log in args.log:
            r = ingest_flight_log(cfg, log)
            print(f"{r['flight_id']}: {r['distance_km']} km, {r['duration_min']} min, "
                  f"max {r['max_alt_m']} m, {r['samples']} samples → hub layer 'flights'")
    elif args.cmd == "grid-drone":
        from zamex.drone import grid_drone_survey

        r = grid_drone_survey(cfg, args.input, args.value_col, args.lon_col, args.lat_col,
                              args.cell, args.radius, args.name)
        print(f"{r['readings']} readings → {r['rows']} x {r['cols']} cells at {r['cell_m']:g} m "
              f"(radius {r['radius_m']:g} m, {r['coverage']:.0%} filled), range {r['min']:.2f} to {r['max']:.2f}")
        print(f"  raster {r['raster']}\n  map    {r['map']}")
    elif args.cmd == "import-geosoft":
        _import_geosoft(cfg, args)

    elif args.cmd == "field-plan":
        from zamex.field.design import plan_soil_sampling

        r = plan_soil_sampling(cfg, target_ids=args.targets)
        _print_field_plan(r)
    elif args.cmd == "field-ingest":
        from zamex.field.ingest import ingest_field_records

        for f in args.input:
            _print_field_ingest(f, ingest_field_records(cfg, f))
    elif args.cmd == "pxrf-ingest":
        from zamex.field.workflow import ingest_pxrf

        r = ingest_pxrf(cfg, args.input, args.instrument)
        print(f"{r['readings']} readings → {r['samples']} samples in hub; elements {', '.join(r['elements'])}")
    elif args.cmd == "lab-ingest":
        from zamex.field.workflow import ingest_lab

        r = ingest_lab(cfg, args.input)
        print(f"{r['samples']} assayed samples ({r['samples_in_hub']} in hub); elements {', '.join(r['elements'])}")
    elif args.cmd == "pxrf-calibrate":
        from zamex.field.workflow import calibrate_pxrf

        _print_calibration(calibrate_pxrf(cfg, args.min_pairs))
    elif args.cmd == "qaqc":
        from zamex.field.workflow import run_qaqc

        _print_qaqc(run_qaqc(cfg, args.crm_values, args.blank_limit))
    elif args.cmd == "soil-anomalies":
        from zamex.field.workflow import soil_anomalies

        _print_anomalies(soil_anomalies(cfg, args.element))
    elif args.cmd == "field-basemap":
        from zamex.field.basemap import build_basemap

        r = build_basemap(cfg, imagery=not args.no_imagery, osm=not args.no_osm, start=args.start, end=args.end,
                          max_cloud=args.max_cloud, resolution_m=args.resolution)
        if "satellite" in r:
            s = r["satellite"]
            print(f"Satellite: {s['path']} ({s['size_mb']} MB, {s['pixels']} px at {s['resolution_m']:g} m, "
                  f"{s['coverage']:.0%} covered by {len(s['scenes'])} scene(s))")
        if "osm" in r:
            o = r["osm"]
            print(f"OSM: {o['path']} ({o['size_mb']} MB): {o['roads']} road segments {o['road_classes']}, "
                  f"{o['waterways']} waterways, {o['places']} places")
        print(f"Project rebuilt: {r['project']}")
    elif args.cmd == "demo-field":
        _demo_field(cfg)

    print(f"done in {time.time() - t0:.1f} s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
