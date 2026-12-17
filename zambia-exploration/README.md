# zamex: Zambia mineral exploration toolkit

**Stage 1** learns from existing geological data, satellite imagery and geophysics to produce a **mineral prospectivity map**. It turns the best areas into **ranked targets** and writes **drone survey plans** for following them up.

**Stage 2** sends field crews to those targets. It plans soil sampling and generates the mobile forms (ODK Collect / KoboToolbox, QField). It validates what comes back and imports portable XRF (pXRF) and lab assays with QA/QC. Soil anomalies are fed back into the model.

**Stage 3** flies the drone plans. `zamex-gcs` is a Rust ground-control program for ArduPilot drones; it brings the flight logs and drone sensor data back into the data hub.

It is written in **Python and Rust**. Each language does what it is best at:

| Part | Language | Why |
|---|---|---|
| Reading GSD maps, shapefiles, GeoPackages, GeoTIFFs; CRS handling | Python (geopandas, rasterio/GDAL, pyproj) | These libraries already handle every GIS format and datum, including Arc 1950 |
| Satellite composites | Python (Google Earth Engine) | Earth Engine processes thousands of Sentinel-2 scenes on Google's servers |
| Machine learning | Python (scikit-learn, optional XGBoost) | Mature, well-tested models and metrics |
| FFT derivatives (vertical derivative, tilt) | Python (NumPy FFT, written in C) | Already as fast as custom code |
| Distance transforms (to faults and contacts), gradients, band ratios, target labelling | **Rust** (`crates/zamex-core`) | Loops over millions of cells. Rust runs them in one parallel pass with no temporary arrays, and releases Python's GIL |
| Drone survey planning (flight lines, battery sorties, geofence) | **Rust** | Geometry that becomes flight commands. It must be correct and tested, and it is shared with the ground-control binary |
| Drone ground control: MAVLink link, mission upload/verify, preflight, live monitoring, auto-RTL | **Rust** (`crates/zamex-gcs`) | Talks to an aircraft in real time. It is a single binary for the field laptop, with no Python runtime and no garbage-collector pauses |
| Gridding drone and point surveys (IDW) | **Rust** | A neighbour search for every output cell |
| Flight-log and sensor-file ingestion | Python (pandas, pyproj) | Many CSV formats; the GIS work is already in Python |
| Soil sampling grids in target polygons | **Rust** (`sampling.rs`) | Geometry with stable line/station numbering, shared style with the survey planner |
| Field forms, field-record validation, pXRF/lab parsing, QA/QC, anomaly statistics | Python | Format-heavy work with pandas, openpyxl and pyxform |
| Orchestration, config, command line | Python | Easy to read and change |

```
zambia-exploration/
├── crates/
│   ├── zamex-core/     pure Rust: edt.rs, raster.rs, labels.rs, survey.rs, gridding.rs (+ unit tests)
│   ├── zamex-py/       PyO3 bindings → Python module zamex._core
│   └── zamex-gcs/      ground-control binary: plan checks, MAVLink, preflight, flight monitor, simulator
├── python/zamex/
│   ├── kernels.py      the only place Python calls Rust
│   ├── config.py grid.py rasters.py
│   ├── hub/            data hub: GeoPackage or PostGIS, grid rasters, provenance catalog
│   ├── satellite/      Sentinel-2 indices (Rust) + Earth Engine export
│   ├── features/       feature stack: geophysics, derivatives, lithology, distances
│   ├── model/          PU-bagging prospectivity model, spatial CV, targets
│   ├── mission.py      targets → drone survey plans (QGC .waypoints) + geofence CSVs
│   ├── drone.py        flight logs → hub; drone sensor surveys → gridded GeoTIFFs
│   ├── geosoft.py      Geosoft/Oasis montaj grids (.grd, .gxf) and XYZ line data
│   ├── licences.py     mining licences: corner coordinates or boundary files; plans stay inside them
│   ├── field/          stage 2: schema, sample IDs, sampling plans, forms, field import,
│   │                   pXRF/lab import, QA/QC, soil anomalies
│   ├── demo/           synthetic Copperbelt-style data
│   └── cli.py          `zamex` command
├── config/             demo.yaml (synthetic), pilot_area.yaml (real data template)
└── tests/              pytest (Rust kernels checked against SciPy/NumPy, end-to-end run)
```

## zamex Desktop (no terminal needed)

zamex Desktop is a window over everything below, for geologists and field teams who don't use the command line.
- **Pages:** a sidebar takes you through Start → Project & data → Prospectivity → Drone survey → Drone data → Field sampling → Geochemistry.
- **Projects:** the project's name at the top of the window opens a menu of recent projects, *Open project…* (Ctrl/⌘+O), *New project…* (Ctrl/⌘+N) and the demo.
- **Buttons:** each button runs the same tested code as the `zamex` commands, in the background, with a live activity log. The status bar shows how far a long step has got (data loading, features, each cross-validation fold and bagging round, flight planning, the demos) and the time so far. **Cancel** stops the task at its next step; training writes its results only at the end, so a cancelled training leaves the last model as it was.
- **Results:** maps and tables appear in the window, and "Open …" buttons open folders, the QField project, the phone form and the QA/QC workbook.

| Page | What you do there |
|---|---|
| Start | Run the demo (a synthetic project), create a new project, open a recent one |
| Project & data | Set the study area and commodity; **Add data file…** copies a map, grid or occurrence list into the project and registers it, asking which column holds what. It also takes Geosoft grids (`.grd`, `.gxf`) and grids Geosoft XYZ line data. See what's loaded in the data hub. **Mining licences:** add yours from the corner coordinates on the licence or a boundary file, see their area and expiry, and which targets fall outside them ([details](#mining-licences)). **Sentinel-2:** **Start Earth Engine export** (`s2-export`) and **Compute indices from download…** (`s2-indices`), which also adds iron oxide, clay/hydroxyl and NDVI to the data layers. **Coverage:** how much of the study area each grid and map covers (the model learns only where a layer has data), the known occurrences of the commodity inside it, and the faults; click a layer to see its footprint |
| Prospectivity | Load data → build features → train. **Model options:** random forest or XGBoost (offered only when installed with `pip install '.[xgboost]'`; the installers leave it out), the number of bagging rounds, and **Learn from soil anomalies**. Model quality, what the model was trained with (and a note when the options have changed since), and the ranked targets. **Interactive map:** drag to pan, scroll to zoom; switch between score, uncertainty, percentile and **sample next** (where new samples would teach the model most); show or hide targets, known occurrences, faults, soil anomalies and the suggested sample sites. Click a target (or its row) for its area, score and uncertainty, **why it scores high** (the three inputs that raise its score most, e.g. "distance to the ore shale contact 200 m, closer than 89 % of the area"), to plan a drone survey or soil sampling over it, and **Report (PDF)**. Earlier plans are kept, but a soil plan is only redone after asking, because its sample IDs would be numbered again. Plans made before the last training are marked as out of date. **Validate…** checks the model on deposits it was not shown: each known deposit left out in turn, or trained on earlier discoveries and tested on later ones; the **Validation** tab shows how high each one ranked |
| Drone survey | Flight plans per target, **Check flight plans** (the same safety checks as `zamex-gcs`), and a ready-to-copy `zamex-gcs fly` command. The **Checks** column shows each target's result (✓ 4/4, ✖ 3/4, or out of date once a plan changes); a failing plan is named with the reason, and Drone survey shows a count in the sidebar |
| Drone data | **Import flight logs…** (`ingest-flight`) and **Grid a sensor survey…** (`grid-drone`, asking which column to grid and, for magnetometer data, which corrections to apply: base-station diurnal file, heading, line levelling, reduction to the pole); the flights, flights logged per target against the plans, and each gridded survey's map |
| Field sampling | Soil-sampling plan, offline basemap download, QField folder, phone form; **Import field records…** lists every problem found. **Site map:** every sample site of a target, grey when planned, green when collected, red when skipped, with an amber or red ring where the latest import flagged or rejected its record; click a problem to find its site, or a site for its details |
| Geochemistry | Import pXRF and lab files, calibrate, QA/QC report, soil anomaly maps (one panel per target). **Anomaly options:** pathfinder elements combined with the main one, and a threshold per ground type. **Batches tab:** CRM recovery batch by batch (lab jobs, pXRF days) with a control chart, and an alert when results drift. **QA/QC tab:** pass rates of the CRM, blank and duplicate checks for lab, calibrated and raw pXRF results (green at 95 % or more, amber from 80 %, red below) and every failed check, worst first; failed checks also show as a count on Geochemistry in the sidebar |

The installers leave out the Earth Engine library, so there the export button explains how to export from the command line or the Earth Engine Code Editor instead; computing the indices from the downloaded GeoTIFF works everywhere. A gridded drone survey is not added to the model automatically: it covers only the surveyed targets, so the model could learn where the drone flew rather than the geology. Add one by hand with **Add data file…** if you want it.

Flying a drone is deliberately **not** a button. It stays in a terminal with `zamex-gcs fly`, where you type FLY to confirm and keep the RC transmitter in hand.

Run it from source with `.venv/bin/zamex-desktop`, or `.venv/bin/python -m zamex.app.main`. `zamex-desktop --selftest` checks that the scientific stack works. Projects are saved in `~/Documents/zamex projects/`, and each project folder can also be used with the command line (`zamex … -c <project>/config/project.yaml`).

## Quick start

You need Python 3.10+ and Rust (`rustup`, https://rustup.rs).

```bash
cd zambia-exploration
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"     # also compiles the Rust extension
```

After editing anything in `crates/`, rebuild the Rust part with:

```bash
env -u CONDA_PREFIX VIRTUAL_ENV="$PWD/.venv" .venv/bin/maturin develop --uv --release
```

The `env -u CONDA_PREFIX` part is needed only if Anaconda is active.

Run the demo. It uses **synthetic** data, not real geology:

```bash
.venv/bin/zamex demo
```

The demo generates a fake Copperbelt-style area and runs the whole pipeline. Only 60 % of the synthetic deposits are shown to the model; the demo then reports how many of the hidden 40 % it found. Its occurrences carry made-up discovery years, so both kinds of `zamex validate -c config/demo.yaml` work on it. Outputs go to `data/demo/processed/`:

| File | What it is |
|---|---|
| `prospectivity.tif` | band 1 score, band 2 uncertainty (spread across bags), band 3 percentile rank |
| `prospectivity.png` | quick-look map with targets and known occurrences |
| `targets.gpkg` | ranked target polygons; status is "new target" or "known occurrence"; `drivers` lists the inputs that raise each target's score most |
| `target_explanations.csv` | why each target scores high: every input's contribution to its score, its value there and how it compares with the rest of the area |
| `feature_importance.csv`, `model_report.json` | what drove the model, and the cross-validation metrics |
| `sample_next.gpkg` | where new samples would teach the model most: sites near the target line where the bagging rounds disagree, spread apart, each with the reason (band 4 of `prospectivity.tif` maps the same for every cell) |
| `reports/<target>.pdf` | from `zamex report`: two pages per target, the case for it and its follow-up |
| `validation_deposit.*`, `validation_year.*` | from `zamex validate`: how high each deposit ranked when the model was not shown it (JSON summary, CSV per deposit) |
| `model_runs.jsonl` | one line per training run (inputs, options, AUC, capture, targets), so runs can be compared; zamex Desktop shows it as the run history |
| `missions/*.waypoints` | drone survey sorties (QGC WPL 110) for QGroundControl / Mission Planner |
| `missions/survey_plan.gpkg`, `mission_summary.csv` | sorties as lines for QGIS; line-km and flight time per target |

Run the tests:

```bash
cargo test --workspace --exclude zamex-py   # Rust tests, including flights against the simulator
.venv/bin/pytest             # Python tests, including Rust-vs-SciPy checks and an end-to-end run
```

## Using real Zambian data

1. **Get the data** (where each layer comes from: [Getting the data](#getting-the-data) below) and place it at the paths in `config/pilot_area.yaml`, or edit the paths.

   Check each dataset's licence and record it in the config. The `source` and `licence` fields end up in the hub catalog. If the occurrence list has a discovery year, name its column with `year_field:` so that `zamex validate --by year` can use it.

2. Old GSD files are often in **Arc 1950** (e.g. EPSG:20935, UTM 35S). If a file has no `.prj`, set `crs:` for that layer and ingestion will convert it.

3. Run the pipeline:

   ```bash
   .venv/bin/zamex ingest          # → data/hub/, plus catalog.csv with checksums
   .venv/bin/zamex catalog         # what is in the hub and where it came from
   .venv/bin/zamex features
   .venv/bin/zamex train
   .venv/bin/zamex validate                            # leave each known deposit out in turn
   .venv/bin/zamex validate --by year --before 1990    # train on finds up to 1990, test on later ones
   .venv/bin/zamex report --targets T001 T004          # a two-page PDF per target (default: the best five)
   .venv/bin/zamex plan-missions --home 27.85,-12.55   # set a real launch point
   ```

   Or run `zamex run` to do ingest, features, train and plan-missions in one go.

4. **Earth Engine setup** (once): `uv pip install --python .venv/bin/python -e ".[gee]"`, then `earthengine authenticate`, then set `satellite.gee_project` in the config.

### Getting the data

Status as of December 2026. Access terms change, so check with the Geological Survey Department (GSD) before relying on this.

**Model layers**

| Layer | Source | Availability |
|---|---|---|
| Geological map (units, faults) | GSD Digital Store (launched September 2025 with KoBold Metals and Smart Zambia). The national 1:1M map covers the whole country and 1:250k sheets cover the Copperbelt. 1:100k sheets come from the GSD on request | Available. About 156 of the roughly 260 1:100k sheets have been published (1957–2015). Most of the Kalahari-covered west has no 1:100k sheet |
| Mineral occurrences | GSD occurrence records and legacy exploration reports (1920s onward) in the Digital Store. The ZCCM-IH archives were digitised with KoBold Metals: ask ZCCM-IH about access. Compile them into a CSV with lon/lat and a free-text `commodity` column | Available. Compiling the CSV is manual work |
| Airborne geophysics, Copperbelt | First Quantum's Copperbelt survey, handed to the GSD in January 2025 | Available from the GSD to holders of mining rights |
| Airborne geophysics, national | GSD national high-resolution survey, flown by Xcalibur Smart Mapping | **Not yet released.** About 98% flown by late 2026, with results expected in 2027. Access terms are unresolved: some reports say investors will buy the data for a fee, others that it will stay classified |
| Airborne geophysics, 1970s | GSD national survey from the early 1970s | Available from the GSD, but its lines are 0.8–5 km apart and much of it is analogue: regional use only |
| Magnetics, gravity (global) | EMAG2 magnetics and WGM2012 gravity grids | Free, but the cells are about 2 arc-minutes (~3.7 km): regional context only, not a stand-in on the 100 m model grid |
| Sentinel-2 indices | `zamex s2-export`, then `zamex s2-indices --input <download>.tif` | Free (Copernicus) |

Ask the GSD which channels (magnetics, radiometrics (K, Th), gravity) each airborne survey includes and in what format. Geosoft deliveries are covered [below](#geosoft-oasis-montaj-survey-data). The survey status comes from news reports: [results expected in 2027](https://diggers.news/local/2026/11/27/aerial-geophysical-survey-results-will-be-ready-in-2027-kapala/), [data to stay classified](https://zambianbusinesstimes.com/who-owns-zambias-mineral-wealth-govt-classifies-survey-data-as-project-nears-completion/), [Copperbelt survey handed over](https://www.miningweekly.com/article/first-quantum-hands-over-aerial-geological-survey-of-copperbelt-to-zambian-govt-2025-01-29).

**Other sources worth checking** (not model layers yet)

- **Other licences:** the public licence map at <https://portals.landfolio.com/Zambia/> needs no login and shows who holds the ground around yours. Applications go through <https://portal.miningcadastre.com>. The system was offline for a while in mid-2025. Your own licences go into the project: see [Mining licences](#mining-licences).
- **GSD public GIS data portal:** <https://ngdr.gsb.gov.zm> serves spatial mining data. Its contents have not been checked against zamex.
- **National geoportal (ZNSDI):** [launched in June 2026](https://spaceinafrica.com/2026/06/18/zambia-launches-national-spatial-data-infrastructure-policy-and-geoportal-built-on-open-source-software/) by the Smart Zambia Institute for general national spatial data.
- **Regional geochemistry:** the national low-density stream-sediment survey at 1:1M, by the GSD with the China Geological Survey ([example study](https://www.frontiersin.org/articles/10.3389/feart.2024.1454929/full)). Ask the GSD for the data. Some 1960s reconnaissance stream-sediment maps are catalogued by the [Royal Museum for Central Africa](https://geocatalogue.africamuseum.be/geonetwork/srv/api/records/BE-RMCA-EARTHS-001078).
- **Groundwater** (water supply, site water balance): the BGS [national hydrogeology map](https://earthwise.bgs.ac.uk/index.php/Hydrogeology_of_Zambia), downloadable as a shapefile. The BGR and WARMA groundwater programme made [hydrogeological maps](https://gdk.gdi-de.org/geonetwork/srv/api/records/27685FF5-50F6-4444-A671-74C4BA2CE9AC) at 1:75k to 1:250k, mainly for Southern and Lusaka provinces.
- **Elevation:** SRTM or Copernicus GLO-30 (30 m, free).
- **ASTER:** its shortwave-infrared bands separate clay and carbonate alteration better than Sentinel-2. That detector failed in 2008, so only 2000–2008 scenes have them. Free from NASA Earthdata.

### Geosoft (Oasis montaj) survey data

Airborne magnetic, radiometric and gravity surveys are usually delivered in Geosoft formats. zamex reads them without Oasis montaj:

| File | What zamex does with it |
|---|---|
| `.grd` grid (Oasis montaj binary, compressed or not) | Used directly as a raster layer: put its path in `layers.rasters`. The map projection comes from the `<grid>.grd.xml` next to it. |
| `.gxf` grid (Geosoft exchange format, text) | The same. |
| `.xyz` line data (the XYZ export of a survey database) | `zamex import-geosoft` grids one channel to a GeoTIFF. |
| `.gdb` database | Can't be read: it's a closed format. Ask the contractor for the XYZ export of the same data (they usually deliver it anyway), or export it in Oasis montaj (Database → Export → XYZ). |

```bash
.venv/bin/zamex import-geosoft --info --input MAG_TMI.grd             # size, cell, projection, value range
.venv/bin/zamex import-geosoft --input MAG_TMI.grd                    # → data/raw/geophysics/<name>.tif + .png
.venv/bin/zamex import-geosoft --input survey.xyz --channel MAG --crs EPSG:20935
```

- **Map projection:** zamex reads it from the `.grd.xml` file (an EPSG code, or a name such as "Arc 1950 / UTM zone 35S"). When a file has none, or a name zamex can't match, it stops and asks; give it with `--crs`, or with `crs:` on the layer in the config. Older Zambian surveys are usually Arc 1950 / UTM zone 35S (EPSG:20935), sometimes zone 34S or 36S. Newer ones are usually WGS 84 / UTM zone 35S (EPSG:32735).
- **Line data gridding:** the cell size defaults to a quarter of the line spacing and the search radius to 0.75 × the line spacing, both measured from the data (tie lines are ignored). Override them with `--cell` and `--radius`. The gridding is inverse-distance weighting (the Rust kernel used for drone data), which can leave a slight striped texture along the lines. For final interpretation maps, prefer the contractor's grids, which are usually minimum-curvature.
- **Rotated grids** are resampled to north-up when converted to GeoTIFF. Used directly as layers, they go straight onto the model grid.
- **Checked against real files:** the reader decodes the Oasis montaj test grids from the harmonica project (every storage type, compressed and rotated) and Geosoft's own example grids, matching the minimum and maximum Oasis montaj stored with them. To run those checks, download the samples listed in `tests/test_geosoft.py` to `data/samples/geosoft/`; without them those tests are skipped.

### Mining licences

Add your licences, and zamex keeps the follow-up work on your ground:

- **Targets** are marked inside, partly inside or outside your licences: on the desktop map (amber outlines), on each target's card, in the targets table and in the PDF report. The model itself still learns from the whole study area.
- **Drone surveys** cover only the part of a target inside the licences. Where the boundary cuts a target with a notch or a hole (ground someone else holds), the survey is split into pieces, so that no survey line crosses that ground. Surveys launch from inside the licences, and every waypoint is checked against the licences plus room to turn.
  - The turns at the ends of the lines can still cross the boundary by up to the overshoot (100 m by default).
  - Flights to and from the lines, and between pieces, can cross other ground without surveying it. `m_outside_licence` in `mission_summary.csv` says how far; it is 0 for most targets.
- **Soil sampling** leaves out sites outside the licences and says how many. Background control sites are picked inside them too.
- **Picking targets automatically** (the top five) skips targets with no ground inside your licences. Asking for one by number refuses it with a reason. To plan outside anyway, set `stay_in_licence: false` under `survey:` or `field:`.
- **Expiry:** licences that have expired or expire within 90 days are flagged when planning and on the Project page.

A Zambian licence boundary is fixed by its **cadastral coordinates**. These are latitude and longitude in degrees, minutes and seconds on the **Arc 1950** datum, with every corner on the 6-second cadastre grid. A cadastre unit is 6″ × 6″, about 3.34 ha. The licence document and the cadastre list them. Type or paste them as they are written:

```bash
.venv/bin/zamex licence-add --licence 22270-HQ-LEL --corners corners.txt --expires 2029-03-31 \
    --type "Large-scale exploration licence" --holder "Kafue Minerals Ltd"
.venv/bin/zamex licence-add --file licences.shp        # or a boundary file, one polygon per licence
.venv/bin/zamex licences                               # area, cadastre units, expiry, targets outside
.venv/bin/zamex licence-remove 22270-HQ-LEL
```

`corners.txt` has one corner per line. Any of these styles works: `1  12°24'36"S  27°51'00"E`, `12 24 36 S 27 51 00 E`, `-12.41, 27.85`, or eastings and northings with `--crs EPSG:20935`.

- **Datum:** degrees are read as Arc 1950 unless you say otherwise (`--crs EPSG:4326` for WGS 84). It matters: the same numbers on the two datums land about 150 m apart. The conversion uses the Arc 1950 parameters published for Zambia, which are good to about 40 m.
- **Checks:** zamex reports corners that are not on the 6-second grid, as a sign of a typing mistake. It also reports the area in hectares and cadastre units, to compare with the licence.
- **Where they are kept:** `data/raw/licences/licences.gpkg`, with `licences:` added to the config automatically. That file is what counts, so edits to it apply at once. The data hub keeps a copy for the catalogue. If the config names a licence file that is missing, planning stops with an error rather than going ahead without the limits.
- **Your own boundary file:** `licences:` can point straight at a GeoPackage, shapefile or KML you maintain. Use `field:` to name its licence-number column if zamex doesn't guess it. zamex then reads that file but never rewrites it.
- **In zamex Desktop:** use **Project & data → Mining licences → Add licence…**. It has the same two ways in, with a live preview of what was understood.
- **The demo** has one synthetic licence, `DEMO-HQ-LEL`. It is far larger than any real licence, so that it covers most of the demo area. It leaves the north-east out, so a few targets fall outside it.

## How the model works

- **Inputs:** each grid and its derivatives, the geological map's units, and distances to unit contacts and faults. Geology-aware inputs come from the `features:` section of the config:
  - **ratios of two grids**, by default K/Th (`k_pct_over_th_ppm`), which picks out potassic alteration where potassium alone also maps granites;
  - **distance to a named unit's contacts**, e.g. `unit_contacts: {ore_shale: "ore shale"}` (the name is matched against the map's unit names, case ignored);
  - **distance to fault intersections and fault bends** (bends sharper than `fault_bend_deg`, default 30°, after smoothing the faults to the cell size), where many hydrothermal deposits sit.
  An input whose layers are missing is skipped.
- **Labels:** cells at or near a known occurrence are *positive*. Everything else is **unlabeled**, not negative, because most of Zambia is unexplored rather than barren.
- **PU bagging:** each round trains a random forest (or XGBoost) on all positives against a random sample of unlabeled cells. The average over rounds is the score, and the spread is the uncertainty. Random forests accept missing values, so gaps in geophysics coverage do not drop cells.
- **Spatial block cross-validation:** whole 5 km blocks are held out. This stops neighbouring cells from leaking into the test set and inflating the accuracy. The key metric is the share of held-out occurrences in the top 5/10/20 % of the area; a random map scores 5/10/20 %.
- **Targets:** connected areas in the top N % of the map, ranked by mean score. Targets with no known occurrence are the new ideas.
- **Why a target scores high:** each input in turn is set to the area's typical value (its median; for the geological map, the most common unit) inside the target, and the target is scored again. The drop in its score is that input's contribution. A negative contribution means the input holds the target back.
- **Where to sample next:** a cell is worth sampling when the model can't tell which side of the target line it is on. Band 4 of `prospectivity.tif` (`sample_next`) is the chance that a cell is really on the other side, given how much the bagging rounds disagree about it. `sample_next.gpkg` lists the best sites (default 20, at least 1 km apart): they're ranked by how far their 95 % range reaches across the line, skipping known occurrences and ground already soil-sampled. The model's spread understates the real uncertainty, so treat the list as an order of priority, not a probability.
- **Target reports (`zamex report`):** two A4 pages per target.
  - **Page 1:** the map, the key facts, why the target scores high, and how far to trust the model.
  - **Page 2:** its flight plans and safety checks, the flights flown, the soil sampling and anomalies, QA/QC alerts, where to sample next, and what to do next.

  Plans, samples and flights are found by location, so a report stays right after retraining renumbers the targets.
- **Validation on deposits (`zamex validate`):** spatial cross-validation holds out blocks of ground; this holds out *deposits*. With `--by deposit`, each known deposit is left out in turn (in up to `--groups` groups, default 20, when there are many); occurrences whose buffers touch count as one deposit, so a neighbour can't give it away. With `--by year --before Y`, the model learns only from discoveries up to Y and is tested on deposits found later, which is the closest check to real use. A left-out deposit is treated as unexplored ground, soil results near it are set aside, and its rank is the share of the area scoring higher than its best cell. A random map puts 5/10/20 % of deposits in the top 5/10/20 %.

A geologist must review the results. The model finds areas that *look like* known deposits, given the data it was shown.

## Drone plans: read before flying

`zamex plan-missions` writes **plans only**; nothing connects to an aircraft. Altitudes are relative to the launch point. Each missions folder contains a `README.txt` safety checklist.

Flying in Zambia needs:
- ZCAA RPAS registration, a remote pilot licence and a letter of approval (ZCARs Part 18)
- an operator certificate for commercial work
- Zambia Air Force airspace clearance
- landholder consent

The 120 m ceiling in the config is the figure reported for Part 18; confirm it with ZCAA.

## Stage 2: field and soil module

The loop: targets → soil-sampling plan → crews collect samples offline → field records, pXRF and lab results come back → validated, calibrated and QA/QC'd → soil anomalies → the model retrains with them.

```bash
zamex field-plan                                   # plan over the top targets (new ones first)
zamex field-ingest --input kobo_export.csv         # or an Excel export, or the QField GeoPackage
zamex pxrf-ingest  --input vanta_day1.csv vanta_day2.csv
zamex lab-ingest   --input als_certificate.csv
zamex pxrf-calibrate                               # pXRF → lab, per element
zamex qaqc --crm-values crm_values.csv             # CRMs, blanks, field duplicates → Excel report
zamex soil-anomalies --element Cu                  # anomalies, soil map, model training layers
zamex soil-anomalies --pathfinders Co,As           # one index from Cu with cobalt and arsenic
zamex demo-field                                   # all of the above on SYNTHETIC data (after `zamex demo`)
```

**Sampling plan** (`field-plan`, settings under `field:` in the config):
- **Sites:** sample lines run across strike, `line_spacing_m` apart, with sites every `station_spacing_m` inside each target plus a margin. Line and station numbers are global grid indices, so a site keeps its label when the targets change. Background control sites go in low-prospectivity ground away from targets and known occurrences.
- **Sample IDs:** each ID carries a check digit (e.g. `ZS0000018`), which catches every single-digit typo on bags, forms and lab sheets.
- **QC:** a field duplicate follows every 20th routine sample. CRM and blank IDs are reserved in the same sequence; `qc_inserts.csv` says where each goes.
- **Output, in `data/field/plan/`:**
  - the XLSForm for ODK Collect / KoboToolbox, validated with pyxform and ODK's validator;
  - a **QField project folder** (`qfield/`, described below);
  - a GPX file for handheld GPS units;
  - a CSV of the plan.

**The mobile form** has one definition, `python/zamex/field/schema.py`, which drives the form, the GeoPackage and validation. It records:
- sample type (soil, termite mound, stream sediment, rock chip) and horizon (including laterite, ferricrete and Kalahari sand);
- depth, Munsell colour (pattern-checked), texture and moisture;
- landform (including dambo), vegetation (including miombo) and contamination (road, mine waste, smelter fallout, village);
- sieve fraction, weight, photos, and GPS with a 10 m accuracy threshold.

The form is flat (no groups), so export columns match the field names.

**The QField project** (`data/field/plan/qfield/`) holds `zamex_field.qgs`, `samples.gpkg`, `targets.gpkg`, a `DCIM/` photo folder and a README. Copy the folder to the phone and open the `.qgs` in QField.
- **Status and colours:** planned sites are grey. The crew sets each site to *Collected* (green) or *Skipped*, meaning no access or unsafe (red).
- **Form:** four tabs (Sample, Soil, Site, Photos & GPS). Dropdowns and multi-select lists come from the `choices` table, so they always match `schema.py`.
- **Inputs:** numbers use range spinners, and photos use the camera.
- **Automatic values:** marking a site *Collected* records the phone's GNSS position, accuracy and time in separate fields. The planned point is not moved, so the import can measure how far from plan each sample was taken.
- **Required fields:** enforced only for collected sites. A poor GPS fix only warns.
- **Bringing it back:** `zamex field-ingest --input samples.gpkg` imports only collected sites and reports the skipped count.
- **Offline basemap:** `zamex field-basemap` adds two layers to the `qfield/basemap/` folder and rebuilds the project. The online OpenStreetMap layer then starts switched off.
  - **Satellite image:** a cloud-free dry-season Sentinel-2 true-colour image at 10 m. Scenes come from Copernicus Sentinel-2 Collection 1 on AWS, found through Earth Search. They are mosaicked least-cloudy first and saved as a JPEG GeoTIFF with built-in zoom levels.
  - **OpenStreetMap features:** roads and tracks (styled by class), rivers and streams, and place names, from the Overpass API, clipped to the area.
  - **Size:** for the 44 km demo area the image is 6.5 MB and the OSM data 3.3 MB; the whole QField folder is under 10 MB.
  - **Credits:** `basemap/ATTRIBUTION.txt` holds the required credits: "Contains modified Copernicus Sentinel data", the scene IDs, and "© OpenStreetMap contributors" (ODbL).
  - **Privacy and limits:** the request sends the plan's bounding box (not the targets) to the two services. OSM map *tiles* are deliberately not downloaded, because their usage policy forbids bulk offline use.
  - **Options:** `--no-imagery` and `--no-osm` refresh one part only; `--start`, `--end` and `--max-cloud` choose the imagery season.
- **How it was built and checked:** the project is written straight from the schema as QGIS XML. It has been opened in real QGIS 3.44 LTR (below):
  - **Loaded:** every layer and widget, with the dropdowns resolving to the right lists.
  - **Behaviour tested on a real feature:** a collected site with no horizon is blocked while a planned one is allowed; a depth of 500 cm and "none" + "road" are blocked; the timestamp and sample type fill in.
  - **Not yet tried on a phone:** the GPS defaults use QField's position variables, which desktop QGIS doesn't have.

**Checking the QField project in QGIS** (optional). On this Intel Mac QGIS comes from conda-forge via micromamba. Homebrew's QGIS 4 build is a 1.8 GB download and Homebrew no longer supports Intel Macs. The conda-forge route downloads about 480 MB and uses 2.3 GB on disk:

```bash
mkdir -p ~/.zamex/micromamba && cd ~/.zamex/micromamba
curl -Ls https://micro.mamba.pm/api/micromamba/osx-64/latest | tar -xj bin/micromamba
MAMBA_ROOT_PREFIX=~/.zamex/micromamba bin/micromamba create -y -p ~/.zamex/qgis-3.44 -c conda-forge "qgis=3.44" "python=3.12"
```

Then, from the project folder:

```bash
MAMBA_ROOT_PREFIX=~/.zamex/micromamba ~/.zamex/micromamba/bin/micromamba run -p ~/.zamex/qgis-3.44 \
    python tools/qgis_check_project.py data/field/plan/qfield/zamex_field.qgs --out qgis_check
.venv/bin/pytest tests/test_qfield_in_qgis.py      # the same check as a test; skipped when QGIS is absent
```

The check writes three things:
- **`report.json`:** layers, the widget/default/rule of every field, expression parse errors, dropdown entry counts, and the behaviour checks.
- **`map.png` and `map_target.png`:** the whole plan, and a close-up of one target.
- **`form.png`:** the Soil tab of the form.

The environment path must contain no spaces, which is why it lives in `~/.zamex`.


**Field-record validation** (`field-ingest`) writes `data/field/qa/<file>_issues.csv`. Sites a crew marks *Skipped* in QField are kept in the hub table `skipped_sites` until a later import collects them.
- **Rejected:**
  - a bad or mistyped sample ID;
  - the same ID submitted twice;
  - a missing required field;
  - a value outside the choice lists or ranges;
  - no GPS.
- **Flagged but kept:**
  - GPS accuracy worse than 10 m;
  - more than 30 m from the planned site;
  - a sample ID not in the plan;
  - an odd Munsell colour;
  - a duplicate whose original is missing;
  - contamination noted (excluded from anomaly statistics).

**pXRF and lab** (`pxrf-ingest`, `lab-ingest`):
- **Formats:** Vanta-, Niton-, S1 Titan- and SciAps-style exports, and lab sheets with one or two header rows. Columns are recognised from the header text, so their order doesn't matter.
- **Units:** values in %, ppb and g/t are converted to ppm.
- **Censored values:** `<LOD` and `<0.5` are stored as censored, never as zero.

`pxrf-calibrate` fits log10(lab) = a + b·log10(pXRF) per element on samples measured both ways. `qaqc` checks:
- **CRM recovery:** within ±20 %, for raw pXRF, calibrated pXRF and lab results.
- **Blanks:** below a limit.
- **Field duplicates:** half absolute relative difference at most 20 %.

- **Batch by batch:**
  - **What's checked:** CRM recovery is averaged per batch (a lab certificate's batch, job or work-order column, else the file it came in; for pXRF, the day it was read).
  - **The rules:** a batch is flagged when its mean is outside ±20 %, when two batches in a row are more than 10 % off on the same side (drift), or after five batches in a row each higher, or each lower (trend).
  - **Why:** a lab creeping up a few percent a batch passes every per-sample check; these rules catch it mid-season.
  - **Output:** an extra sheet per source in the report and a control chart (`crm_control.png`).

`qaqc` also writes `qaqc_summary.json` next to the report: the counts, the criteria, every failed check and the batch alerts, which zamex Desktop shows on the Geochemistry page.

**Anomalies and the model.** The soil map uses the Rust IDW gridding. The anomaly threshold is median + k × MAD (median absolute deviation) on log10 values, so a few very high values can't inflate the background.
- **Per ground type** (`field.anomaly_group_by: horizon`, the default): laterite scavenges metals and carries a higher background than residual soil, and Kalahari sand a much lower one. Each horizon recorded on the form therefore gets its own background and threshold. A horizon with fewer than `min_group_samples` (15) samples uses the statistics of all samples.
- **Several elements** (`field.pathfinders`, e.g. `[Co, As]` for copper):
  - each element becomes a robust z-score against its own ground type, and the anomaly index is their average;
  - each element counts for at most ±3, so copper alone (a mineralised boulder, a dirty bag) can't make an anomaly;
  - a sample needs results for at least half of the elements.

The results go to two hub layers:
- **`soil_anomalies`:** add it to `model.extra_positive_layers` and retrain (`zamex train`) to teach the model what was found on the ground. In zamex Desktop, tick **Learn from soil anomalies** on the Prospectivity page and train again. Each cluster of anomalous samples counts as one more occurrence, placed under its strongest samples. Labelling every anomalous sample made one well-sampled target outweigh the known occurrences, and the model then ranked unseen deposits lower.
- **`soil_barren`:** background sites with no anomaly nearby. They can be used as `model.reliable_negative_layers`, but only with care: a quiet surface doesn't rule out a deposit under deep cover, as in much of the Copperbelt, so this is off by default.

## Stage 3: flying the plans with `zamex-gcs`

Build the ground-control binary once:

```bash
cargo build --release -p zamex-gcs        # → target/release/zamex-gcs
```

On Linux, the serial-port support for telemetry radios needs `libudev-dev`. Without it, build with `--no-default-features` and connect over UDP or TCP.

### Field workflow

1. Check the plan on the laptop. No aircraft is needed:

   ```bash
   zamex-gcs check --plan missions/T014_sortie01.waypoints --fence missions/T014_fence.csv
   ```

   Add `--json` for one machine-readable line instead of the report (zamex Desktop's Drone survey page uses it).

   It rejects:
   - unknown commands, or altitude frames other than "relative to launch" or "terrain"
   - altitudes above the ceiling (`--max-alt`, default 120 m)
   - waypoints beyond line of sight (`--max-range`, default 1000 m)
   - flights longer than one battery (`--max-flight`)
   - any point outside the polygon geofence
   - plans that do not end in RTL or LAND

2. Fly, with the telemetry radio or Wi-Fi connected:

   ```bash
   zamex-gcs fly --connect serial:/dev/ttyUSB0:57600 \
       --plan missions/T014_sortie01.waypoints --fence missions/T014_fence.csv
   ```

   Other addresses: `udpin:0.0.0.0:14550`, `tcpout:192.168.4.1:5760`.

   In order, it:
   - checks the plan
   - uploads the mission and **reads it back to verify it**
   - runs the **preflight checks** (below)
   - asks you to **type `FLY`**, then arms in GUIDED, switches to AUTO and starts the mission
   - watches the flight, printing status every 2 s and logging telemetry to a CSV

   While flying, type `rtl`, `land`, `loiter`, `status` or `quit`. `quit` stops watching only; the aircraft carries on.

3. Bring the data home:

   ```bash
   zamex ingest-flight --log missions/T014_sortie01.flight-*.csv             # track → hub layer "flights"
   zamex grid-drone --input magarrow_T014.csv --value-col mag_nT --cell 5    # sensor → GeoTIFF
   zamex grid-drone --input magarrow_T014.csv --value-col mag_nT --cell 5 \
       --diurnal base_station.csv --heading --level --rtp --inc -45 --dec -4   # I and D: your area and date
   ```

   `grid-drone` takes any CSV with lon/lat and a value column. For magnetometer data it can correct the readings first (`zamex.magnetics`):
   - **`--diurnal base.csv`:** subtracts the daily drift recorded by a base-station magnetometer, which needs a time column in both files.
   - **`--heading`:** removes the level shift between flight directions. Each direction is compared only with lines flown the other way.
   - **`--level`:** levels each flight line against its neighbours. This is median levelling without tie lines; striping that survives it needs tie lines or micro-levelling.
   - **`--rtp --inc I --dec D`:** also writes the grid reduced to the pole, so anomalies sit over their sources. Take the inclination and declination for the survey date from the NOAA or BGS calculator, or set `survey.mag_inclination_deg` / `mag_declination_deg`. It is unstable near the magnetic equator (|I| < 20°).

   Readings on turns are dropped once lines are needed. On a synthetic survey with a 20 nT diurnal swing, a ±6 nT heading error and random line offsets, the corrections bring the grid from 8.8 nT to 0.8 nT of the true field. Height correction for gamma still belongs in the sensor's software.

`zamex-gcs upload` (upload and verify only), `zamex-gcs watch` (monitor and log, no automatic actions) and `zamex-gcs rtl` (immediate return) are also available.

### Preflight checks (all must pass before it asks for `FLY`)

- **Plan:** all plan checks pass.
- **Link and aircraft:** heartbeat less than 3 s old; ArduPilot autopilot; multirotor airframe; disarmed.
- **GPS and battery:** 3D GPS fix with at least 8 satellites; battery at least 80 %.
- **Position:** aircraft within 30 m of the planned launch point.
- **The aircraft's own fence:**
  - `FENCE_ENABLE = 1`
  - `FENCE_TYPE` includes the altitude and circle fences
  - `FENCE_ACTION` is not 0 (report only)
  - `FENCE_ALT_MAX` is above the plan and at or below the ceiling
  - `FENCE_RADIUS` covers the plan
- **Battery failsafe:** `BATT_FS_LOW_ACT` is set.

The ground-control program does not change aircraft parameters. Set them in QGroundControl or Mission Planner.

### Safety layers

1. **The aircraft's own failsafes and fences**, which keep working if the laptop or radio fails.
2. **Plan checks** before upload.
3. **Read-back verification**, so the aircraft holds exactly what was checked.
4. **Live monitoring:** automatic RTL when the battery falls below `--battery-rtl` (default 25 %) or the aircraft leaves the polygon geofence. Operator commands work at any time.
5. **The pilot's RC transmitter**, which always overrides all of the above.

The polygon fence is enforced by the ground-control program, not uploaded to the aircraft. The MAVLink library's generated messages lack the field needed for fence upload. The aircraft relies on its own circle and altitude fences, which preflight requires to be on.

### Simulator and testing

`zamex-gcs simulate --plan <file> --time-scale 10` runs a built-in simulated ArduCopter. Point `fly` at it with `--connect udpout:127.0.0.1:14560` for a dry run. The simulator is **kinematic only**: straight lines at constant speed and a linear battery drain, with no wind, GPS noise or failures. The tests run the ground-control code over real MAVLink/UDP against it:
- a full mission
- automatic RTL on low battery
- automatic RTL on leaving the geofence
- operator RTL
- preflight rejecting a disabled fence and a wrong launch spot
- read-back verification

**Before any real flight**, also test against ArduPilot's own SITL simulator (next section), then do a supervised test flight in an open area.

### Testing against ArduPilot SITL

SITL runs the real ArduCopter flight code on the laptop: the same arming checks, EKF, flight modes, mission engine and failsafes as the aircraft. The one-time build needs about 1 GB of downloads and some time to compile. Only the submodules SITL needs are fetched; ChibiOS and the other hardware-board modules are skipped.

```bash
mkdir -p third_party && cd third_party
git clone --depth 1 --branch Copter-4.7.3 https://github.com/ArduPilot/ardupilot.git
cd ardupilot
git submodule update --init --depth 1 modules/waf modules/mavlink modules/littlefs modules/lwip \
    modules/DroneCAN/DSDL modules/DroneCAN/dronecan_dsdlc modules/DroneCAN/libcanard modules/DroneCAN/pydronecan
(cd modules/mavlink && git submodule update --init --depth 1)
uv venv --python 3.12 ../sitl-venv
uv pip install --python ../sitl-venv/bin/python setuptools lxml pymavlink pexpect "empy==3.3.4" dronecan future
export SDKROOT="$(xcrun --show-sdk-path)"     # macOS: use the Xcode SDK headers (see below)
PATH="$PWD/../sitl-venv/bin:$PATH" ../sitl-venv/bin/python waf configure --board sitl
PATH="$PWD/../sitl-venv/bin:$PATH" ../sitl-venv/bin/python waf copter     # → build/sitl/bin/arducopter
```

Setting `SDKROOT` makes clang use the Xcode SDK headers. Without it, Macs that still have old SDK header symlinks in `/usr/local/include` (left by an old Command Line Tools install) fail with "pointer is missing a nullability type specifier" or `__STDC_VERSION__` errors.

Dry-run a plan. SITL starts at the plan's launch point with [config/sitl/zamex-copter.parm](config/sitl/zamex-copter.parm), the fence and failsafe settings a pilot would make. The second argument is the time speed-up.

```bash
tools/sitl.sh data/demo/processed/missions/T014_sortie01.waypoints 5          # terminal 1
target/release/zamex-gcs fly --connect tcpout:127.0.0.1:5760 \
    --plan data/demo/processed/missions/T014_sortie01.waypoints \
    --fence data/demo/processed/missions/T014_fence.csv                         # terminal 2
```

**What SITL testing found and fixed.** Each item below worked in the built-in simulator but needed a fix for real ArduCopter 4.7.3:

| Found against SITL | Fix in zamex-gcs |
|---|---|
| ArduPilot sends position, battery and GPS only when the ground station asks | Requests streams (SET_MESSAGE_INTERVAL plus the legacy REQUEST_DATA_STREAM) on connect |
| The Rust MAVLink library accepts only exact MAVLink 2 frames by default | Accepts MAVLink 1 and 2 |
| An autopilot restart closes the TCP link for good | Reopens TCP or serial links automatically after end-of-stream |
| Mission upload right after power-on is refused (`MAV_MISSION_NO_SPACE`) | Waits for the heartbeat to leave BOOT/CALIBRATING before uploading |
| GPS lock and EKF settling take time after boot | `fly` waits (`--wait-ready`, default 120 s); ArduPilot's own pre-arm status is a preflight check |

**Battery planning:** on the stock SITL quad (3,300 mAh), the 6 km demo sortie did not fit one battery. zamex-gcs ordered RTL at 25 %, and the aircraft landed safely at home with **10 %** left, because the return and descent used another 14 %. Set `survey.max_sortie_m` and `--battery-rtl` from your own aircraft's measured endurance, with margin for the trip home. `config/sitl/zamex-copter.parm` gives the SITL aircraft a 10,000 mAh pack, on which the same sortie completes with 40 % left.

The automated SITL tests fly a survey and a geofence auto-RTL against real ArduCopter:

```bash
cargo test -p zamex-gcs --test sitl -- --ignored --nocapture
```

Only ArduPilot Copter is supported. PX4 and fixed-wing aircraft use different flight modes and are refused at preflight.

## What is still open

- **Real-world checks still needed:**
  - the field forms inside the ODK Collect, Kobo and QField apps on a phone;
  - pXRF parsers against real exports from your instruments (formats vary by firmware);
  - Geosoft import against real Zambian survey deliveries. Grids are checked against files written by Oasis montaj, but XYZ line data only against files written to the format description (exports vary in their header lines);
  - licence corner lists against real licence documents and cadastre exports. The Arc 1950 datum and the 6-second grid follow the 2016 General Regulations; check that current documents still use them;
  - zamex-gcs on a real aircraft after SITL.
- **The QField project on a phone:** it is verified in desktop QGIS 3.44, offline basemap included, but not yet in the QField app. That includes the automatic GPS fields and the camera.
