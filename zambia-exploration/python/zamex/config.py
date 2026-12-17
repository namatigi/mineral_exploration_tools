"""Project configuration (YAML) for one exploration area.

Relative paths in a config are resolved against ``root``, which is itself
relative to the config file and defaults to ``..`` (configs live in config/).
"""

from __future__ import annotations

import copy
import dataclasses as dc
import warnings
from pathlib import Path
from typing import Any

import yaml

from zamex.grid import Grid

DEFAULT_PATHS = {
    "hub": "data/hub/hub.gpkg",
    "catalog": "data/hub/catalog.csv",
    "grids": "data/interim/grids",
    "outputs": "data/processed",
    "missions": "data/processed/missions",
    "field": "data/field",
}

# Rough national extent, used only to warn about mistyped coordinates.
ZAMBIA_LON = (21.9, 33.8)
ZAMBIA_LAT = (-18.1, -8.2)


def _from_dict(cls, d: dict, what: str):
    known = {f.name for f in dc.fields(cls)}
    unknown = set(d) - known
    if unknown:
        raise ValueError(f"{what}: unknown keys {sorted(unknown)}; allowed: {sorted(known)}")
    return cls(**d)


@dc.dataclass
class LayerSpec:
    """One input layer (raster or vector) and where it came from."""

    name: str
    path: str
    layer: str | None = None  # layer inside a GeoPackage
    field: str | None = None  # attribute: lithology unit or commodity
    crs: str | None = None  # for CSVs, or files missing a .prj
    lon_col: str = "lon"
    lat_col: str = "lat"
    resampling: str = "bilinear"
    derivatives: list[str] = dc.field(default_factory=list)  # hgm, tilt, vdr
    source: str = ""
    licence: str = ""
    year_field: str | None = None  # occurrences: discovery year, for `zamex validate --by year`

    @classmethod
    def from_dict(cls, d: dict, default_name: str | None = None) -> "LayerSpec":
        d = dict(d)
        if default_name and "name" not in d:
            d["name"] = default_name
        if "path" not in d:
            raise ValueError(f"layer '{d.get('name')}' needs a 'path'")
        return _from_dict(cls, d, f"layer '{d.get('name')}'")


@dc.dataclass
class ModelSettings:
    commodity: str = "Cu"
    algorithm: str = "random_forest"  # or "xgboost" (pip install '.[xgboost]')
    n_bags: int = 25  # PU-bagging rounds
    n_estimators: int = 300
    min_samples_leaf: int = 2
    unlabeled_ratio: int = 5  # unlabeled cells sampled per positive cell
    positive_buffer_m: float = 300.0  # cells this close to an occurrence count as positive
    block_size_m: float = 5000.0  # spatial cross-validation block size
    n_folds: int = 5
    target_top_pct: float = 5.0  # area share flagged as targets
    min_target_cells: int = 4
    sample_suggestions: int = 20  # sites where new samples would teach the model most (sample_next.gpkg)
    sample_spacing_m: float = 1000.0  # at least this far apart
    random_state: int = 42
    #: Hub point layers added as positives (e.g. "soil_anomalies" from stage 2).
    extra_positive_layers: list[str] = dc.field(default_factory=list)
    #: Hub point layers whose cells are known barren (e.g. "soil_barren"); always
    #: used as negatives in every bag instead of being left unlabeled.
    reliable_negative_layers: list[str] = dc.field(default_factory=list)


@dc.dataclass
class FeatureSettings:
    """Geology-aware inputs derived from the layers (zamex.features)."""

    #: Ratios of two grids, [numerator, denominator] by layer name; e.g. K/Th, which picks out potassic alteration
    #: where potassium alone also maps granites. Skipped when either grid is not in the project.
    ratios: list[list[str]] = dc.field(default_factory=lambda: [["k_pct", "th_ppm"]])
    #: Distance to the contacts of particular map units: feature name → pattern matched (case ignored) against
    #: the unit names, e.g. {ore_shale: "ore shale"} gives dist_ore_shale_contact_m.
    unit_contacts: dict[str, str] = dc.field(default_factory=dict)
    fault_intersections: bool = True  # distance to where faults cross (dist_fault_intersection_m)
    fault_bend_deg: float = 30.0  # distance to bends sharper than this (dist_fault_bend_m); 0 = off


@dc.dataclass
class FieldSettings:
    """Stage 2: soil sampling over targets and the field / geochemistry workflow."""

    line_spacing_m: float = 100.0
    station_spacing_m: float = 25.0
    heading_deg: float = 45.0  # sample lines across the NW-SE Lufilian strike
    stagger: bool = False
    target_margin_m: float = 100.0
    max_targets: int = 5
    prefer_new_targets: bool = True
    background_samples: int = 20  # controls in low-prospectivity ground, for baseline values
    sample_prefix: str = "ZS"
    first_sample_number: int = 1
    duplicate_every: int = 20  # a field duplicate after every Nth routine sample
    crm_every: int = 25  # pXRF / lab QC inserts reserved in the ID sequence
    blank_every: int = 50
    crm_names: list[str] = dc.field(default_factory=lambda: ["CRM-A"])
    gps_accuracy_max_m: float = 10.0
    location_tolerance_m: float = 30.0
    element: str = ""  # anomaly element; blank = the model commodity
    anomaly_mad_k: float = 2.0  # anomaly threshold: median + k x MAD of log10 values
    #: Pathfinder elements combined with the main element into one anomaly index, e.g. [Co, As] for copper;
    #: empty = the main element alone. Elements without results yet are left out (with a note).
    pathfinders: list[str] = dc.field(default_factory=list)
    anomaly_group_by: str = "horizon"  # form field giving the ground type; "" = one threshold for all ground
    min_group_samples: int = 15  # ground types with fewer usable samples use the statistics of all samples
    grid_cell_m: float = 25.0
    stay_in_licence: bool = True  # with licences: sites outside them are left out of the plan


@dc.dataclass
class SurveySettings:
    """Drone follow-up survey design (plans only; see zamex.mission)."""

    line_spacing_m: float = 50.0
    heading_deg: float = 45.0  # flight-line direction; ~perpendicular to the NW-SE Lufilian strike
    overshoot_m: float = 100.0
    altitude_agl_m: float = 40.0
    speed_mps: float = 8.0
    max_sortie_m: float = 10_000.0  # usable distance per battery, reserve already removed
    target_margin_m: float = 100.0  # survey this far beyond each target outline
    max_targets: int = 5
    fence_margin_m: float = 50.0  # geofence = area flown + this margin
    max_range_m: float = 1000.0  # furthest from launch (line of sight); zamex-gcs --max-range
    prefer_new_targets: bool = True  # plan targets without known occurrences first
    max_altitude_m: float = 120.0  # regulatory ceiling reported for ZCAA Part 18; verify
    #: The Earth's field over the area at the survey date, for reduction to the pole of drone magnetics
    #: (zamex grid-drone --rtp). From the NOAA or BGS magnetic field calculators; blank = not set.
    mag_inclination_deg: float | None = None
    mag_declination_deg: float | None = None
    #: With licences (``licences:``): survey only the part of each target inside them, check every waypoint
    #: against them (plus room to turn), and pick targets that have ground inside them.
    stay_in_licence: bool = True


@dc.dataclass
class Config:
    source: Path | None
    root: Path
    name: str
    description: str
    crs: str
    bbox_wgs84: tuple[float, float, float, float]
    resolution_m: float
    paths: dict[str, str]
    rasters: list[LayerSpec]
    lithology: LayerSpec | None
    faults: LayerSpec | None
    occurrences: LayerSpec | None
    satellite: dict[str, Any]
    model: ModelSettings
    survey: SurveySettings
    field: FieldSettings
    features: FeatureSettings = dc.field(default_factory=FeatureSettings)
    postgis_url: str | None = None
    #: The project's mining licences (zamex.licences): drone and sampling plans stay inside them.
    licences: LayerSpec | None = None

    @classmethod
    def load(cls, path: str | Path, overrides: dict | None = None) -> "Config":
        path = Path(path).resolve()
        raw = yaml.safe_load(path.read_text()) or {}
        if overrides:
            raw = _deep_merge(raw, overrides)
        return cls.from_dict(raw, source=path)

    @classmethod
    def from_dict(cls, raw: dict, source: Path | None = None) -> "Config":
        base = source.parent if source else Path.cwd()
        root = Path(raw.get("root", ".."))
        root = root if root.is_absolute() else (base / root).resolve()

        project = raw.get("project", {})
        area = raw.get("area", {})
        for key in ("crs", "bbox_wgs84", "resolution_m"):
            if key not in area:
                raise ValueError(f"config 'area' needs '{key}'")
        bbox = tuple(float(v) for v in area["bbox_wgs84"])
        if len(bbox) != 4:
            raise ValueError("area.bbox_wgs84 must be [lon_min, lat_min, lon_max, lat_max]")
        if not (ZAMBIA_LON[0] <= bbox[0] <= ZAMBIA_LON[1] and ZAMBIA_LAT[0] <= bbox[1] <= ZAMBIA_LAT[1]):
            warnings.warn(f"bbox {bbox} is outside Zambia; check lon/lat order", stacklevel=2)

        layers = raw.get("layers", {})
        single = lambda key: LayerSpec.from_dict(layers[key], key) if layers.get(key) else None  # noqa: E731
        rasters = [LayerSpec.from_dict(r) for r in layers.get("rasters", [])]
        names = [r.name for r in rasters]
        if len(names) != len(set(names)):
            raise ValueError(f"raster layer names must be unique: {names}")

        hub = raw.get("hub", {})
        return cls(
            source=source,
            root=root,
            name=project.get("name", "exploration_area"),
            description=project.get("description", ""),
            crs=str(area["crs"]),
            bbox_wgs84=bbox,  # type: ignore[arg-type]
            resolution_m=float(area["resolution_m"]),
            paths={**DEFAULT_PATHS, **raw.get("paths", {})},
            rasters=rasters,
            lithology=single("lithology"),
            faults=single("faults"),
            occurrences=single("occurrences"),
            satellite=raw.get("satellite", {}),
            model=_from_dict(ModelSettings, raw.get("model", {}), "model"),
            survey=_from_dict(SurveySettings, raw.get("survey", {}), "survey"),
            field=_from_dict(FieldSettings, raw.get("field", {}), "field"),
            features=_from_dict(FeatureSettings, raw.get("features") or {}, "features"),
            postgis_url=hub.get("postgis_url"),
            licences=LayerSpec.from_dict(raw["licences"], "licences") if raw.get("licences") else None,
        )

    def resolve(self, p: str | Path) -> Path:
        p = Path(p)
        return p if p.is_absolute() else self.root / p

    def path(self, key: str) -> Path:
        if key not in self.paths:
            raise KeyError(f"no '{key}' entry under paths: in the config")
        return self.resolve(self.paths[key])

    def grid(self) -> Grid:
        return Grid.from_bbox_wgs84(self.bbox_wgs84, self.crs, self.resolution_m)


def _deep_merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out
