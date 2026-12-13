"""A ready-to-copy QField project for the soil-sampling plan.

``build_qfield_project`` writes a folder that QField opens directly:

    qfield/
      zamex_field.qgs   QGIS project (forms, defaults, constraints, styles)
      samples.gpkg      planned sites + empty form fields + "choices" table
      targets.gpkg      target outlines, for orientation
      DCIM/             photos taken in QField land here
      README.txt        how to use it in the field and bring it back

How the form works in the field:
* every planned site starts with status "planned" (grey). The crew opens a
  site, sets status to "collected" (green) or "skipped" (red, e.g. no
  access), fills the tabs, and saves.
* dropdowns come from the ``choices`` table (Value Relation widgets), so
  they always match ``schema.py``; multi-select stores ``{a,b}``, which
  ``zamex field-ingest`` reads.
* when a site is marked collected, QField fills ``gps_lat``/``gps_lon`` and
  ``gps_accuracy_m`` from the phone's GNSS position and ``collected_at``
  from the clock. The planned point itself is not moved, so ingest can
  report how far the sample was taken from its planned site.
* required fields are enforced only for collected sites, so a skipped site
  never blocks saving.

The project is written as plain XML from the schema (QGIS itself is not
needed to build it); ``check_project`` verifies its internal consistency.
"""

from __future__ import annotations

import re
import shutil
import uuid
import warnings
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import pyogrio
from pyproj import CRS, Transformer

from zamex.config import Config
from zamex.field import forms
from zamex.field.schema import CHOICES, FIELDS, GPS_ACCURACY_MAX_M, Field
from zamex.hub import Hub

QGIS_VERSION = "3.34.0-Prizren"
PROJECT_NAME = "zamex_field.qgs"
STATUS = [("planned", "Planned"), ("collected", "Collected"), ("skipped", "Skipped (no access / unsafe)")]
STATUS_COLOURS = {"planned": "160,160,160,255", "collected": "40,170,60,255", "skipped": "220,50,50,255"}
OSM_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"

#: Form tabs: (tab title, [field names]). Fields not listed go to "Other".
TABS = [
    ("Sample", ["status", "sample_id", "target_id", "sample_type", "qc_type", "duplicate_of", "collector"]),
    ("Soil", ["horizon", "depth_cm", "munsell", "texture", "moisture", "coarse_fragments_pct", "sieve_fraction", "weight_g"]),
    ("Site", ["landform", "slope_deg", "vegetation", "contamination", "notes"]),
    ("Photos and GPS", ["photo_site", "photo_sample", "gps_lat", "gps_lon", "gps_accuracy_m", "collected_at",
                      "line", "station", "planned_lon", "planned_lat"]),
]
#: Filled from the plan; read-only in the form.
READ_ONLY = {"sample_id", "target_id", "qc_type", "duplicate_of", "line", "station", "planned_lon", "planned_lat"}


# ---- small XML helpers ------------------------------------------------------
def _sub(parent, tag, text=None, **attrs):
    el = ET.SubElement(parent, tag, {k: str(v) for k, v in attrs.items()})
    if text is not None:
        el.text = str(text)
    return el


def _option(parent, name=None, type_="QString", value=None):
    attrs = {"type": type_}
    if name is not None:
        attrs["name"] = name
    if value is not None:
        attrs["value"] = str(value)
    return ET.SubElement(parent, "Option", attrs)


def _option_map(parent, items: dict, name=None):
    m = _option(parent, name, "Map")
    for k, (t, v) in items.items():
        _option(m, k, t, v)
    return m


def _srs(parent, epsg: int):
    crs = CRS.from_epsg(epsg)
    s = _sub(parent, "spatialrefsys", nativeFormat="Wkt")
    _sub(s, "wkt", crs.to_wkt())
    with warnings.catch_warnings():  # PROJ strings are lossy; QGIS reads authid/wkt first anyway
        warnings.simplefilter("ignore", UserWarning)
        _sub(s, "proj4", crs.to_proj4())
    _sub(s, "srid", epsg)
    _sub(s, "authid", f"EPSG:{epsg}")
    _sub(s, "description", crs.name)
    _sub(s, "geographicflag", "true" if crs.is_geographic else "false")
    return s


def _id(name: str) -> str:
    return f"{name}_{uuid.uuid4().hex[:12]}"


def _expr_str(s: str) -> str:
    """Python string → QGIS expression string literal."""
    return "'" + s.replace("\\", "\\\\").replace("'", "''") + "'"


def _collected_or(cond: str) -> str:
    return f"\"status\" <> 'collected' OR ({cond})"


# ---- widgets ------------------------------------------------------------------
def _widget(fc, name: str, wtype: str, config: dict | None = None, raw=None):
    f = _sub(fc, "field", name=name, configurationFlags="NoFlag")
    w = _sub(f, "editWidget", type=wtype)
    cfg = _sub(w, "config")
    if raw is not None:
        raw(cfg)
    else:
        _option_map(cfg, config or {})


def _value_relation(fc, name: str, list_name: str, choices_id: str, multi: bool):
    _widget(fc, name, "ValueRelation", {
        "AllowMulti": ("bool", "true" if multi else "false"),
        "AllowNull": ("bool", "true"),
        "Description": ("QString", ""),
        "FilterExpression": ("QString", f"\"list_name\" = {_expr_str(list_name)}"),
        "Key": ("QString", "value"),
        "Layer": ("QString", choices_id),
        "LayerName": ("QString", "Form choices"),
        "LayerProviderName": ("QString", "ogr"),
        "LayerSource": ("QString", "./samples.gpkg|layername=choices"),
        "NofColumns": ("int", "1"),
        "OrderByValue": ("bool", "false"),
        "UseCompleter": ("bool", "false"),
        "Value": ("QString", "label"),
    })


def _value_map(fc, name: str, pairs: list[tuple[str, str]]):
    def raw(cfg):
        m = _option(cfg, None, "Map")
        lst = _option(m, "map", "List")
        for value, label in pairs:
            _option_map(lst, {label: ("QString", value)})
    _widget(fc, name, "ValueMap", raw=raw)


def _range(fc, name: str, f: Field):
    decimal = f.kind == "decimal"
    t = "double" if decimal else "int"
    _widget(fc, name, "Range", {
        "AllowNull": ("bool", "true"),
        "Max": (t, f.max if f.max is not None else 1e9),
        "Min": (t, f.min if f.min is not None else 0),
        "Precision": ("int", 1 if decimal else 0),
        "Step": (t, 0.1 if decimal else 1),
        "Style": ("QString", "SpinBox"),
    })


def _camera(fc, name: str):
    _widget(fc, name, "ExternalResource", {
        "DocumentViewer": ("int", "1"),  # 1 = image
        "DocumentViewerHeight": ("int", "0"),
        "DocumentViewerWidth": ("int", "0"),
        "FileWidget": ("bool", "true"),
        "FileWidgetButton": ("bool", "true"),
        "FileWidgetFilter": ("QString", ""),
        "RelativeStorage": ("int", "1"),  # paths relative to the project
        "StorageMode": ("int", "0"),  # files
        "DefaultRoot": ("QString", "DCIM"),
    })


def _text(fc, name: str, multiline=False):
    _widget(fc, name, "TextEdit", {"IsMultiline": ("bool", "true" if multiline else "false"),
                                   "UseHtml": ("bool", "false")})


# ---- the samples layer ------------------------------------------------------------
def _samples_layer(projectlayers, layer_fields: list[str], crs_epsg: int, choices_id: str) -> str:
    lid = _id("soil_samples")
    ml = _sub(projectlayers, "maplayer", type="vector", geometry="Point", wkbType="Point", readOnly="0",
              autoRefreshEnabled="0", refreshOnNotifyEnabled="0", hasScaleBasedVisibilityFlag="0",
              minScale="100000000", maxScale="0", simplifyDrawingHints="0", labelsEnabled="0",
              styleCategories="AllStyleCategories")
    _sub(ml, "id", lid)
    _sub(ml, "datasource", "./samples.gpkg|layername=samples")
    _sub(ml, "layername", "Soil samples")
    _srs(_sub(ml, "srs"), crs_epsg)
    _sub(ml, "provider", "ogr", encoding="UTF-8")
    flags = _sub(ml, "flags")
    for k, v in (("Identifiable", 1), ("Removable", 1), ("Searchable", 1), ("Private", 0)):
        _sub(flags, k, v)

    # Symbology: categorised by status.
    r = _sub(ml, "renderer-v2", type="categorizedSymbol", attr="status", symbollevels="0", enableorderby="0",
             forceraster="0", referencescale="-1")
    cats, syms = _sub(r, "categories"), _sub(r, "symbols")
    for i, (value, label) in enumerate(STATUS):
        _sub(cats, "category", symbol=i, value=value, label=label, render="true", type="string")
        sym = _sub(syms, "symbol", type="marker", name=i, alpha="1", clip_to_extent="1", force_rhr="0")
        lay = _sub(sym, "layer", **{"class": "SimpleMarker"}, enabled="1", locked="0", **{"pass": "0"})
        _option_map(lay, {"color": ("QString", STATUS_COLOURS[value]), "name": ("QString", "circle"),
                          "outline_color": ("QString", "35,35,35,255"), "outline_style": ("QString", "solid"),
                          "outline_width": ("QString", "0.4"), "outline_width_unit": ("QString", "MM"),
                          "size": ("QString", "3.2"), "size_unit": ("QString", "MM")})

    by_name = {f.name: f for f in FIELDS}
    fc = _sub(ml, "fieldConfiguration")
    aliases = _sub(ml, "aliases")
    defaults = _sub(ml, "defaults")
    constraints = _sub(ml, "constraints")
    cexprs = _sub(ml, "constraintExpressions")
    editable = _sub(ml, "editable")

    def default(name, expr, on_update=True):
        _sub(defaults, "default", field=name, expression=expr, applyOnUpdate="1" if on_update else "0")

    def constraint(name, expr, desc, hard=True):
        _sub(constraints, "constraint", field=name, constraints="4", notnull_strength="0", unique_strength="0",
             exp_strength="1" if hard else "2")
        _sub(cexprs, "constraint", field=name, exp=expr, desc=desc)

    extra_alias = {"status": "Status", "gps_lat": "GPS latitude (automatic)", "gps_lon": "GPS longitude (automatic)",
                   "gps_accuracy_m": "GPS accuracy, m (automatic)", "collected_at": "Collected at (automatic)",
                   "line": "Line", "station": "Station", "planned_lon": "Planned longitude",
                   "planned_lat": "Planned latitude", "fid": "fid"}
    for idx, name in enumerate(layer_fields):
        f = by_name.get(name)
        _sub(aliases, "alias", field=name, index=idx, name=f.label if f else extra_alias.get(name, name))
        _sub(editable, "field", name=name, editable="0" if name in READ_ONLY or name == "fid" else "1")
        if name == "fid":
            _widget(fc, name, "Hidden")
        elif name == "status":
            _value_map(fc, name, STATUS)
        elif f is None:  # plan and automatic columns
            _text(fc, name)
        elif f.kind in ("select_one", "select_multiple"):
            _value_relation(fc, name, f.choices, choices_id, multi=f.kind == "select_multiple")
        elif f.kind in ("integer", "decimal"):
            _range(fc, name, f)
        elif f.kind == "image":
            _camera(fc, name)
        else:
            _text(fc, name, multiline=name == "notes")

    # Automatic values, set once when the crew marks the site collected.
    default("gps_lat", "coalesce(\"gps_lat\", if(\"status\" = 'collected', round(y(@position_coordinate), 7), NULL))")
    default("gps_lon", "coalesce(\"gps_lon\", if(\"status\" = 'collected', round(x(@position_coordinate), 7), NULL))")
    default("gps_accuracy_m",
            "coalesce(\"gps_accuracy_m\", if(\"status\" = 'collected', round(@position_horizontal_accuracy, 1), NULL))")
    default("collected_at",
            "coalesce(\"collected_at\", if(\"status\" = 'collected', format_date(now(), 'yyyy-MM-dd HH:mm:ss'), NULL))")
    default("sample_type", "coalesce(\"sample_type\", 'soil')")
    default("collector", "coalesce(\"collector\", @user_full_name)")

    # Checks, enforced only for collected sites.
    for f in FIELDS:
        if f.name not in layer_fields or f.kind == "image" or f.name in ("sample_id",):
            continue
        parts = []
        if f.required and not f.relevant:
            parts.append(f"\"{f.name}\" IS NOT NULL AND \"{f.name}\" <> ''" if f.kind not in ("integer", "decimal")
                         else f"\"{f.name}\" IS NOT NULL")
        if f.kind in ("integer", "decimal") and (f.min is not None or f.max is not None):
            parts.append(f"\"{f.name}\" IS NULL OR (\"{f.name}\" >= {f.min} AND \"{f.name}\" <= {f.max})")
        if f.name == "duplicate_of":
            parts.append("\"qc_type\" <> 'field_duplicate' OR (\"duplicate_of\" IS NOT NULL AND \"duplicate_of\" <> '')")
        if f.name == "contamination":
            parts.append("NOT (\"contamination\" LIKE '%none%' AND \"contamination\" LIKE '%,%')")
        if parts:
            constraint(f.name, _collected_or(" AND ".join(f"({p})" for p in parts)),
                       "Required / allowed values for a collected sample")
        if f.pattern:
            constraint(f.name, _collected_or(f"\"{f.name}\" IS NULL OR regexp_match(\"{f.name}\", {_expr_str(f.pattern)})"),
                       "Format, e.g. 7.5YR 5/6", hard=False)
    constraint("gps_accuracy_m", _collected_or(f"\"gps_accuracy_m\" IS NULL OR \"gps_accuracy_m\" <= {GPS_ACCURACY_MAX_M}"),
               f"GPS accuracy worse than {GPS_ACCURACY_MAX_M:.0f} m: wait for a better fix", hard=False)
    constraint("sample_id", "regexp_match(\"sample_id\", '^[A-Z]{1,4}[0-9]{2,}$')", "Sample ID like ZS0001271")

    for tag, text in (("editform", ""), ("editforminit", ""), ("editforminitcodesource", "0"),
                      ("editforminitfilepath", ""), ("featformsuppress", "0"), ("editorlayout", "tablayout")):
        el = _sub(ml, tag, text)
        if tag == "editform":
            el.set("tolerant", "1")

    form = _sub(ml, "attributeEditorForm")
    tabs = [(t, [n for n in names if n in layer_fields]) for t, names in TABS]
    rest = [n for n in layer_fields if n != "fid" and not any(n in names for _, names in tabs)]
    if rest:
        tabs.append(("Other", rest))
    for title, names in tabs:
        tab = _sub(form, "attributeEditorContainer", name=title, type="Tab", groupBox="0", columnCount="1",
                   showLabel="1", visibilityExpressionEnabled="0", visibilityExpression="", collapsed="0",
                   collapsedExpressionEnabled="0", collapsedExpression="")
        for n in names:
            parent = tab
            if n == "duplicate_of":  # only shown for field duplicates
                parent = _sub(tab, "attributeEditorContainer", name="Duplicate", type="GroupBox", groupBox="1",
                              columnCount="1", showLabel="0", visibilityExpressionEnabled="1",
                              visibilityExpression="\"qc_type\" = 'field_duplicate'", collapsed="0",
                              collapsedExpressionEnabled="0", collapsedExpression="")
            _sub(parent, "attributeEditorField", name=n, index=layer_fields.index(n), showLabel="1")
    _sub(ml, "previewExpression", "\"sample_id\"")
    return lid


def _choices_layer(projectlayers) -> str:
    lid = _id("choices")
    ml = _sub(projectlayers, "maplayer", type="vector", geometry="No geometry", wkbType="NoGeometry", readOnly="1",
              autoRefreshEnabled="0", refreshOnNotifyEnabled="0", hasScaleBasedVisibilityFlag="0",
              minScale="100000000", maxScale="0", styleCategories="AllStyleCategories")
    _sub(ml, "id", lid)
    _sub(ml, "datasource", "./samples.gpkg|layername=choices")
    _sub(ml, "layername", "Form choices")
    _sub(ml, "provider", "ogr", encoding="UTF-8")
    flags = _sub(ml, "flags")
    for k, v in (("Identifiable", 0), ("Removable", 1), ("Searchable", 0), ("Private", 1)):
        _sub(flags, k, v)
    return lid


def _targets_layer(projectlayers, crs_epsg: int) -> str:
    lid = _id("targets")
    ml = _sub(projectlayers, "maplayer", type="vector", geometry="Polygon", wkbType="MultiPolygon", readOnly="1",
              autoRefreshEnabled="0", refreshOnNotifyEnabled="0", hasScaleBasedVisibilityFlag="0",
              minScale="100000000", maxScale="0", styleCategories="AllStyleCategories")
    _sub(ml, "id", lid)
    _sub(ml, "datasource", "./targets.gpkg|layername=targets")
    _sub(ml, "layername", "Targets")
    _srs(_sub(ml, "srs"), crs_epsg)
    _sub(ml, "provider", "ogr", encoding="UTF-8")
    r = _sub(ml, "renderer-v2", type="singleSymbol", symbollevels="0", enableorderby="0", forceraster="0",
             referencescale="-1")
    sym = _sub(_sub(r, "symbols"), "symbol", type="fill", name="0", alpha="1", clip_to_extent="1", force_rhr="0")
    lay = _sub(sym, "layer", **{"class": "SimpleFill"}, enabled="1", locked="0", **{"pass": "0"})
    _option_map(lay, {"color": ("QString", "0,0,0,0"), "style": ("QString", "no"),
                      "outline_color": ("QString", "230,120,0,255"), "outline_style": ("QString", "solid"),
                      "outline_width": ("QString", "0.8"), "outline_width_unit": ("QString", "MM")})
    _sub(ml, "previewExpression", "\"target_id\"")
    return lid


def _osm_layer(projectlayers) -> str:
    lid = _id("osm")
    ml = _sub(projectlayers, "maplayer", type="raster", autoRefreshEnabled="0", refreshOnNotifyEnabled="0",
              hasScaleBasedVisibilityFlag="0", minScale="100000000", maxScale="0", styleCategories="AllStyleCategories")
    _sub(ml, "id", lid)
    _sub(ml, "datasource", f"type=xyz&url={OSM_URL}&zmax=19&zmin=0")
    _sub(ml, "layername", "OpenStreetMap (needs internet)")
    _srs(_sub(ml, "srs"), 3857)
    _sub(ml, "provider", "wms")
    pipe = _sub(ml, "pipe")
    _sub(pipe, "rasterrenderer", type="singlebandcolordata", opacity="1", alphaBand="-1", band="1", nodataColor="")
    return lid


BASEMAP_DIR = "basemap"
SATELLITE = "sentinel2_true_colour.tif"
OSM_GPKG = "osm.gpkg"
ROAD_STYLES = {  # class: (colour, width mm, line style)
    "major": ("210,110,20,255", 1.1, "solid"),
    "minor": ("110,110,110,255", 0.55, "solid"),
    "track": ("140,90,40,255", 0.45, "dash"),
    "path": ("140,90,40,255", 0.3, "dot"),
}
WATER_STYLES = {"river": ("50,110,220,255", 0.9, "solid"), "stream": ("70,140,230,255", 0.45, "solid"),
                "canal": ("70,140,230,255", 0.6, "solid"), "drain": ("90,160,235,255", 0.3, "dash"),
                "ditch": ("90,160,235,255", 0.3, "dash")}


def _vector_maplayer(projectlayers, name, source, geometry, wkb, crs_epsg, prefix):
    lid = _id(prefix)
    ml = _sub(projectlayers, "maplayer", type="vector", geometry=geometry, wkbType=wkb, readOnly="1",
              autoRefreshEnabled="0", refreshOnNotifyEnabled="0", hasScaleBasedVisibilityFlag="0",
              minScale="100000000", maxScale="0", styleCategories="AllStyleCategories", labelsEnabled="0")
    _sub(ml, "id", lid)
    _sub(ml, "datasource", source)
    _sub(ml, "layername", name)
    _srs(_sub(ml, "srs"), crs_epsg)
    _sub(ml, "provider", "ogr", encoding="UTF-8")
    return lid, ml


def _line_symbol(symbols, name, colour, width, style):
    sym = _sub(symbols, "symbol", type="line", name=name, alpha="1", clip_to_extent="1", force_rhr="0")
    lay = _sub(sym, "layer", **{"class": "SimpleLine"}, enabled="1", locked="0", **{"pass": "0"})
    _option_map(lay, {"line_color": ("QString", colour), "line_width": ("QString", str(width)),
                      "line_width_unit": ("QString", "MM"), "line_style": ("QString", style),
                      "capstyle": ("QString", "round"), "joinstyle": ("QString", "round")})


def _categorized_lines(ml, attr, styles):
    r = _sub(ml, "renderer-v2", type="categorizedSymbol", attr=attr, symbollevels="0", enableorderby="0",
             forceraster="0", referencescale="-1")
    cats, syms = _sub(r, "categories"), _sub(r, "symbols")
    for i, (value, (colour, width, style)) in enumerate(styles.items()):
        _sub(cats, "category", symbol=i, value=value, label=value, render="true", type="string")
        _line_symbol(syms, i, colour, width, style)


def _place_labels(ml):
    ml.set("labelsEnabled", "1")
    lab = _sub(ml, "labeling", type="simple")
    st = _sub(lab, "settings", calloutType="simple")
    ts = _sub(st, "text-style", fieldName="name", isExpression="0", fontSize="10", fontSizeUnit="Point",
              fontWeight="75", textColor="20,20,20,255", textOpacity="1", fontFamily="", namedStyle="",
              allowHtml="0", capitalization="0")
    _sub(ts, "text-buffer", bufferDraw="1", bufferSize="1", bufferSizeUnits="MM", bufferColor="255,255,255,255",
         bufferOpacity="1", bufferNoFill="1", bufferJoinStyle="128", bufferBlendMode="0")
    _sub(st, "placement", placement="0", dist="1.5", distUnits="MM", priority="5")
    _sub(st, "rendering", scaleVisibility="0", drawLabels="1", obstacle="1", displayAll="0", fontMinPixelSize="3",
         fontMaxPixelSize="10000", upsidedownLabels="0")


def _satellite_layer(projectlayers, crs_epsg) -> str:
    lid = _id("sentinel2")
    ml = _sub(projectlayers, "maplayer", type="raster", autoRefreshEnabled="0", refreshOnNotifyEnabled="0",
              hasScaleBasedVisibilityFlag="0", minScale="100000000", maxScale="0", styleCategories="AllStyleCategories")
    _sub(ml, "id", lid)
    _sub(ml, "datasource", f"./{BASEMAP_DIR}/{SATELLITE}")
    _sub(ml, "layername", "Satellite, Sentinel-2 (offline)")
    _srs(_sub(ml, "srs"), crs_epsg)
    _sub(ml, "provider", "gdal")
    pipe = _sub(ml, "pipe")
    rr = _sub(pipe, "rasterrenderer", type="multibandcolor", redBand="1", greenBand="2", blueBand="3",
              opacity="1", alphaBand="-1", nodataColor="")
    _sub(rr, "rasterTransparency")
    for band in ("red", "green", "blue"):  # TCI is display-ready 8-bit: no stretch
        ce = _sub(rr, f"{band}ContrastEnhancement")
        _sub(ce, "minValue", "0")
        _sub(ce, "maxValue", "255")
        _sub(ce, "algorithm", "NoEnhancement")
    _sub(pipe, "brightnesscontrast", brightness="0", contrast="0", gamma="1")
    _sub(pipe, "rasterresampler", maxOversampling="2")
    return lid


def _basemap_layers(projectlayers, folder: Path, crs_epsg: int) -> list[tuple]:
    """Offline basemap layers that exist in ``folder/basemap``: (id, name, source, provider), top first."""
    out = []
    osm = folder / BASEMAP_DIR / OSM_GPKG
    osm_layers = set(pyogrio.list_layers(osm)[:, 0]) if osm.exists() else set()
    if "places" in osm_layers:
        src = f"./{BASEMAP_DIR}/{OSM_GPKG}|layername=places"
        lid, ml = _vector_maplayer(projectlayers, "Places (OSM)", src, "Point", "Point", crs_epsg, "osm_places")
        r = _sub(ml, "renderer-v2", type="singleSymbol", symbollevels="0", enableorderby="0", forceraster="0",
                 referencescale="-1")
        sym = _sub(_sub(r, "symbols"), "symbol", type="marker", name="0", alpha="1", clip_to_extent="1", force_rhr="0")
        lay = _sub(sym, "layer", **{"class": "SimpleMarker"}, enabled="1", locked="0", **{"pass": "0"})
        _option_map(lay, {"color": ("QString", "40,40,40,255"), "name": ("QString", "square"),
                          "outline_color": ("QString", "255,255,255,255"), "outline_width": ("QString", "0.3"),
                          "size": ("QString", "2"), "size_unit": ("QString", "MM")})
        _place_labels(ml)
        out.append((lid, "Places (OSM)", src, "ogr"))
    if "roads" in osm_layers:
        src = f"./{BASEMAP_DIR}/{OSM_GPKG}|layername=roads"
        lid, ml = _vector_maplayer(projectlayers, "Roads and tracks (OSM)", src, "Line", "LineString", crs_epsg, "osm_roads")
        _categorized_lines(ml, "class", ROAD_STYLES)
        out.append((lid, "Roads and tracks (OSM)", src, "ogr"))
    if "waterways" in osm_layers:
        src = f"./{BASEMAP_DIR}/{OSM_GPKG}|layername=waterways"
        lid, ml = _vector_maplayer(projectlayers, "Rivers and streams (OSM)", src, "Line", "LineString", crs_epsg, "osm_water")
        _categorized_lines(ml, "waterway", WATER_STYLES)
        out.append((lid, "Rivers and streams (OSM)", src, "ogr"))
    if (folder / BASEMAP_DIR / SATELLITE).exists():
        lid = _satellite_layer(projectlayers, crs_epsg)
        out.append((lid, "Satellite, Sentinel-2 (offline)", f"./{BASEMAP_DIR}/{SATELLITE}", "gdal"))
    return out


def _tree_layer(group, lid, name, source, provider, checked=True):
    el = _sub(group, "layer-tree-layer", id=lid, name=name, source=source, providerKey=provider,
              checked="Qt::Checked" if checked else "Qt::Unchecked", expanded="1", legend_exp="",
              patch_size="-1,-1", legend_split_behavior="0")
    _sub(el, "customproperties")
    return el


def write_project(path: Path, samples_gpkg: Path, title: str) -> Path:
    """Write the .qgs next to samples.gpkg and targets.gpkg."""
    info = pyogrio.read_info(samples_gpkg, layer="samples")
    layer_fields = ["fid"] + list(info["fields"])
    epsg = CRS.from_user_input(info["crs"]).to_epsg()
    if epsg is None:
        raise ValueError("samples.gpkg CRS has no EPSG code")

    root = ET.Element("qgis", projectname=title, version=QGIS_VERSION, saveUser="zamex",
                      saveDateTime=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    _sub(root, "homePath", path="")
    _sub(root, "title", title)
    _sub(root, "transaction", mode="Disabled")
    _sub(root, "projectFlags", set="")
    _srs(_sub(root, "projectCrs"), 3857)

    projectlayers = ET.Element("projectlayers")
    choices_id = _choices_layer(projectlayers)
    samples_id = _samples_layer(projectlayers, layer_fields, epsg, choices_id)
    targets_id = _targets_layer(projectlayers, epsg)
    basemap = _basemap_layers(projectlayers, path.parent, epsg)
    osm_id = _osm_layer(projectlayers)

    tree = _sub(root, "layer-tree-group")
    _sub(tree, "customproperties")
    _tree_layer(tree, samples_id, "Soil samples", "./samples.gpkg|layername=samples", "ogr")
    _tree_layer(tree, targets_id, "Targets", "./targets.gpkg|layername=targets", "ogr")
    for lid, name, source, provider in basemap:
        _tree_layer(tree, lid, name, source, provider)
    _tree_layer(tree, choices_id, "Form choices", "./samples.gpkg|layername=choices", "ogr", checked=False)
    # The online map is only a fallback once an offline basemap is present.
    _tree_layer(tree, osm_id, "OpenStreetMap (needs internet)", f"type=xyz&url={OSM_URL}&zmax=19&zmin=0", "wms",
                checked=not basemap)

    # Start the map on the planned samples.
    pts = gpd.read_file(samples_gpkg, layer="samples").to_crs(3857)
    xmin, ymin, xmax, ymax = pts.total_bounds
    pad = max(xmax - xmin, ymax - ymin) * 0.05 + 100
    canvas = _sub(root, "mapcanvas", name="theMapCanvas", annotationsVisible="1")
    _sub(canvas, "units", "meters")
    ext = _sub(canvas, "extent")
    for k, v in (("xmin", xmin - pad), ("ymin", ymin - pad), ("xmax", xmax + pad), ("ymax", ymax + pad)):
        _sub(ext, k, f"{v:.3f}")
    _sub(canvas, "rotation", "0")
    _srs(_sub(canvas, "destinationsrs"), 3857)
    _sub(canvas, "rendermaptile", "0")

    root.append(projectlayers)
    props = _sub(root, "properties")
    paths = _sub(props, "Paths")
    _sub(paths, "Absolute", "false", type="bool")

    ET.indent(root)
    xml = "<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>\n" + ET.tostring(root, encoding="unicode")
    path.write_text(xml, encoding="utf-8")
    return path


README = """\
QField project: soil sampling (generated by zamex)

1. Copy this whole folder to the phone, e.g. with a USB cable into
   Android/data/ch.opengis.qfield/files/Imported Projects/
   (or use QFieldCloud). Open zamex_field.qgs in QField.
2. Turn on positioning (GNSS). Grey dots are planned sites.
3. At a site: tap the dot, edit, set Status = Collected (or Skipped if there is
   no access), fill in the Soil and Site tabs, take the photos, save.
   GPS position, accuracy and time are recorded automatically on Collected.
   The dot turns green (collected) or red (skipped).
4. Field duplicates are separate dots on the same spot: bag and fill them too.
5. Offline basemap: if a basemap/ folder is present, the Sentinel-2 satellite
   image and the OpenStreetMap roads, tracks, rivers and place names work with
   no signal (create or refresh it with `zamex field-basemap`). The layer
   "OpenStreetMap (needs internet)" is only a fallback when online.
6. Back at camp, copy samples.gpkg (and the DCIM photo folder) back and run:
       zamex field-ingest --input samples.gpkg
   Only sites marked Collected are imported; skipped sites are counted.
"""


def build_qfield_project(cfg: Config, out_dir: Path | None = None) -> dict:
    """Write the QField project folder for the current sampling plan."""
    hub = Hub(cfg)
    if not hub.has_vector("planned_samples"):
        raise FileNotFoundError("no sampling plan yet; run `zamex field-plan` first")
    planned = hub.read_vector("planned_samples")
    out = Path(out_dir) if out_dir else cfg.path("field") / "plan" / "qfield"
    out.mkdir(parents=True, exist_ok=True)
    (out / "DCIM").mkdir(exist_ok=True)
    samples = forms.build_qfield_geopackage(planned, out / "samples.gpkg")

    targets_src = cfg.path("outputs") / "targets.gpkg"
    targets = out / "targets.gpkg"
    targets.unlink(missing_ok=True)
    tg = gpd.read_file(targets_src, layer="targets")
    tg = tg[tg["target_id"].isin(set(planned["target_id"]))][["target_id", "status", "area_km2", "geometry"]]
    tg.to_crs(planned.crs).to_file(targets, layer="targets", driver="GPKG")

    project = write_project(out / PROJECT_NAME, samples, f"{cfg.name} soil sampling")
    (out / "README.txt").write_text(README)
    problems = check_project(project)
    if problems:
        raise RuntimeError("generated project failed its own checks: " + "; ".join(problems))
    return {"folder": out, "project": project, "samples": samples, "targets": targets,
            "sites": int(len(planned)), "layers": ["Soil samples", "Targets", "Form choices", "OpenStreetMap"]}


_FIELD_REF = re.compile(r'"([A-Za-z_][A-Za-z0-9_]*)"')


def check_project(project: Path) -> list[str]:
    """Internal consistency of a generated project: every data source exists,
    every configured or referenced field exists, every dropdown list exists.
    Returns a list of problems (empty = consistent)."""
    problems: list[str] = []
    root = ET.parse(project).getroot()
    base = project.parent
    layers = {ml.findtext("id"): ml for ml in root.iter("maplayer")}
    for ml in layers.values():
        src = ml.findtext("datasource") or ""
        if ml.findtext("provider") == "gdal":
            if not (base / src).resolve().exists():
                problems.append(f"{ml.findtext('layername')}: {src} missing")
            continue
        if ml.findtext("provider") != "ogr":
            continue
        file, _, layer = src.partition("|layername=")
        f = (base / file).resolve()
        if not f.exists():
            problems.append(f"{ml.findtext('layername')}: {file} missing")
            continue
        if layer not in set(pyogrio.list_layers(f)[:, 0]):
            problems.append(f"{ml.findtext('layername')}: layer {layer} not in {file}")
    for tl in root.iter("layer-tree-layer"):
        if tl.get("id") not in layers:
            problems.append(f"layer tree refers to unknown layer {tl.get('id')}")

    samples = next((m for m in layers.values() if m.findtext("layername") == "Soil samples"), None)
    if samples is None:
        return problems + ["no Soil samples layer"]
    fields = set(["fid"] + list(pyogrio.read_info(base / "samples.gpkg", layer="samples")["fields"]))
    lists = set(gpd.read_file(base / "samples.gpkg", layer="choices")["list_name"])
    for f in samples.iter("field"):
        if f.get("name") not in fields:
            problems.append(f"widget for unknown field {f.get('name')}")
        w = f.find("editWidget")
        if w is not None and w.get("type") == "ValueRelation":
            opts = {o.get("name"): o.get("value") for o in w.iter("Option")}
            m = re.search(r"= '([^']+)'", opts.get("FilterExpression", ""))
            if not m or m.group(1) not in lists:
                problems.append(f"{f.get('name')}: choice list missing ({opts.get('FilterExpression')})")
            if opts.get("Layer") not in layers:
                problems.append(f"{f.get('name')}: value relation points at an unknown layer")
    for tag, attr in (("default", "expression"), ("constraint", "exp")):
        for el in samples.iter(tag):
            if el.get("field") and el.get("field") not in fields:
                problems.append(f"{tag} on unknown field {el.get('field')}")
            for ref in _FIELD_REF.findall(el.get(attr) or ""):
                if ref not in fields:
                    problems.append(f"{tag} for {el.get('field')} refers to unknown field {ref}")
    for el in samples.iter("attributeEditorField"):
        if el.get("name") not in fields:
            problems.append(f"form shows unknown field {el.get('name')}")
    shown = {el.get("name") for el in samples.iter("attributeEditorField")}
    missing = fields - shown - {"fid"}
    if missing:
        problems.append(f"fields not on any form tab: {sorted(missing)}")
    if not set(CHOICES) <= lists:
        problems.append(f"choices table lacks lists {sorted(set(CHOICES) - lists)}")
    return problems
