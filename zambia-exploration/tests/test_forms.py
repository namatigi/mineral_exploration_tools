"""Mobile field forms: XLSForm (ODK/Kobo), QField GeoPackage and GPX waypoints."""

import re
import shutil
import sqlite3
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import pytest
from openpyxl import load_workbook
from pyproj import Transformer
from pyxform.xls2xform import convert
from shapely.geometry import LineString

from zamex.field import forms
from zamex.field.forms import build_qfield_geopackage, build_xlsform, export_gpx
from zamex.field.ids import ID_PATTERN, make_sample_id
from zamex.field.schema import CHOICES, FIELDS, GPS_ACCURACY_MAX_M, MUNSELL_PATTERN, Field

XF = "http://www.w3.org/2002/xforms"
H = "http://www.w3.org/1999/xhtml"
JR = "http://openrosa.org/javarosa"
ORX = "http://openrosa.org/xforms"
GPX = "http://www.topografix.com/GPX/1/1"

BIND_TYPE = {
    "text": "string", "barcode": "barcode", "integer": "int", "decimal": "decimal",
    "select_one": "string", "select_multiple": "string", "geopoint": "geopoint",
    "image": "binary",
}
BODY_TAG = {"select_one": "select1", "select_multiple": "select", "image": "upload"}

# Planned samples near lon 27.85, lat -12.55 (Copperbelt), sample 4 duplicates 1.
LONLAT = [(27.85, -12.55), (27.8505, -12.55), (27.851, -12.5505), (27.85, -12.55)]


# --------------------------------------------------------------------------
# helpers and fixtures
# --------------------------------------------------------------------------

class XForm:
    """The parts of a pyxform-generated XForm the tests look at."""

    def __init__(self, xml: str):
        self.xml = xml
        root = ET.fromstring(xml)
        model = root.find(f"{{{H}}}head/{{{XF}}}model")
        self.title = root.findtext(f"{{{H}}}head/{{{H}}}title")
        instances = model.findall(f"{{{XF}}}instance")
        self.data = next(i for i in instances if i.get("id") is None)[0]
        self.binds = {b.get("nodeset"): b for b in model.findall(f"{{{XF}}}bind")}
        self.body = list(root.find(f"{{{H}}}body"))
        self.controls = {c.get("ref"): c for c in self.body}
        self.lists = {
            inst.get("id"): [(it.findtext(f"{{{XF}}}name"), it.findtext(f"{{{XF}}}label"))
                             for it in inst.iter(f"{{{XF}}}item")]
            for inst in instances if inst.get("id")
        }

    def path(self, name: str) -> str:
        return f"/{self.data.tag.split('}')[-1]}/{name}"

    def bind(self, name: str) -> ET.Element:
        return self.binds[self.path(name)]

    def control(self, name: str) -> ET.Element:
        return self.controls[self.path(name)]


def to_xform(path) -> tuple[XForm, list[str]]:
    warnings: list[str] = []
    result = convert(str(path), warnings=warnings)
    return XForm(result.xform), warnings + list(result.warnings)


def regex_of(constraint: str) -> str:
    m = re.search(r"regex\(\., '([^']*)'\)", constraint)
    assert m, constraint
    return m.group(1)


def java_works() -> bool:
    java = shutil.which("java")
    if not java:
        return False
    try:  # macOS ships a /usr/bin/java stub that fails without a JDK
        return subprocess.run([java, "-version"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


@pytest.fixture(scope="module")
def form_file(tmp_path_factory):
    return build_xlsform(tmp_path_factory.mktemp("xlsform") / "soil.xlsx", version="2026121301")


@pytest.fixture(scope="module")
def xform(form_file):
    xf, warnings = to_xform(form_file)
    assert warnings == []
    return xf


@pytest.fixture
def planned() -> gpd.GeoDataFrame:
    lon, lat = map(list, zip(*LONLAT))
    x, y = Transformer.from_crs(4326, 32735, always_xy=True).transform(lon, lat)
    ids = [make_sample_id(n) for n in (1, 2, 3, 4)]
    return gpd.GeoDataFrame({
        "sample_id": ids,
        "target_id": ["T014", "T014", None, "T014"],
        "qc_type": ["routine", "routine", "routine", "field_duplicate"],
        "duplicate_of": [None, None, None, ids[0]],
        "lon": lon,
        "lat": lat,
        "line": [1, 1, 2, 1],
        "station": ["S010", "S020", "S010", "S010"],
    }, geometry=gpd.points_from_xy(x, y), crs="EPSG:32735")


# --------------------------------------------------------------------------
# XLSForm
# --------------------------------------------------------------------------

def test_form_is_flat_and_export_columns_are_schema_names(xform):
    tags = [el.tag.split("}")[-1] for el in xform.data]
    assert tags == ["start", "end", "deviceid", *[f.name for f in FIELDS], "meta"]
    body_tags = {el.tag.split("}")[-1] for el in xform.body}
    assert not body_tags & {"group", "repeat"}
    for f in FIELDS:
        assert xform.path(f.name) in xform.binds


@pytest.mark.parametrize("field", FIELDS, ids=lambda f: f.name)
def test_field_type_label_and_required(xform, field):
    bind = xform.bind(field.name)
    assert bind.get("type") == BIND_TYPE[field.kind]
    assert bind.get("required") == ("true()" if field.required else None)
    control = xform.control(field.name)
    assert control.tag == f"{{{XF}}}{BODY_TAG.get(field.kind, 'input')}"
    assert control.findtext(f"{{{XF}}}label") == field.label
    if field.hint:
        assert control.findtext(f"{{{XF}}}hint") == field.hint
    if field.kind in ("select_one", "select_multiple"):
        itemset = control.find(f"{{{XF}}}itemset")
        assert f"instance('{field.choices}')" in itemset.get("nodeset")
    if field.kind == "image":
        assert control.get("mediatype") == "image/*"


def test_relevance(xform):
    for f in FIELDS:
        relevant = xform.bind(f.name).get("relevant")
        if f.relevant is None:
            assert relevant is None, f.name
        else:
            # pyxform turns ${qc_type} into an absolute path
            expected = re.sub(r"\$\{(\w+)\}", lambda m: xform.path(m.group(1)), f.relevant)
            assert " ".join(relevant.split()) == " ".join(expected.split())
    assert "/qc_type" in xform.bind("duplicate_of").get("relevant")


def test_numeric_range_constraints(xform):
    ranged = [f for f in FIELDS if f.kind in ("integer", "decimal") and f.min is not None]
    assert {f.name for f in ranged} >= {"depth_cm", "coarse_fragments_pct", "slope_deg", "weight_g"}
    for f in ranged:
        bind = xform.bind(f.name)
        assert bind.get("constraint") == f". >= {f.min:g} and . <= {f.max:g}"
        assert f"between {f.min:g} and {f.max:g}" in bind.get(f"{{{JR}}}constraintMsg")
    assert xform.bind("depth_cm").get("constraint") == ". >= 0 and . <= 300"


def test_pattern_fields_use_regex(xform):
    patterned = [f for f in FIELDS if f.pattern]
    assert [f.name for f in patterned] == ["munsell"]
    for f in patterned:
        bind = xform.bind(f.name)
        assert bind.get("constraint") == f"regex(., '{f.pattern}')"
        assert bind.get(f"{{{JR}}}constraintMsg")
    rx = re.compile(regex_of(xform.bind("munsell").get("constraint")))
    assert rx.pattern == MUNSELL_PATTERN
    for ok in ("10YR 4/6", "7.5YR 5/8", "2.5Y 6/4", "N 5/0", "5YR4/6"):
        assert rx.search(ok), ok
    for bad in ("10yr 4/6", "YR 4/6", "10YR 4", "brown"):
        assert not rx.search(bad), bad


def test_sample_id_shape_constraint(xform):
    bind = xform.bind("sample_id")
    assert bind.get("type") == "barcode"
    assert bind.get(f"{{{JR}}}constraintMsg")
    rx = re.compile(regex_of(bind.get("constraint")))
    for n in (0, 7, 1275, 999_999):
        assert rx.search(make_sample_id(n)) and ID_PATTERN.match(make_sample_id(n))
    assert rx.search(make_sample_id(42, prefix="ABCD", width=3))
    for bad in ("zs0001275", "ZS", "Z1", "ZSABCD12", "ABCDE0001275", "ZS-0001275", "ZS0001275 ", "1275"):
        assert not rx.search(bad), bad
        assert not ID_PATTERN.match(bad), bad  # the form agrees with ids.ID_PATTERN


def test_duplicate_of_must_be_another_sample_id(xform):
    constraint = xform.bind("duplicate_of").get("constraint")
    assert regex_of(constraint) == forms.SAMPLE_ID_REGEX
    assert re.search(r"\. != +/\w+/sample_id", constraint)


def test_contamination_none_is_exclusive(xform):
    bind = xform.bind("contamination")
    assert bind.get("constraint") == "not(selected(., 'none') and count-selected(.) > 1)"
    assert "None seen" in bind.get(f"{{{JR}}}constraintMsg")
    assert xform.control("contamination").tag == f"{{{XF}}}select"


def test_gps_accuracy_threshold(xform):
    gps = [f for f in FIELDS if f.kind == "geopoint"]
    assert [f.name for f in gps] == ["gps"]
    control = xform.control("gps")
    assert float(control.get("accuracyThreshold")) == GPS_ACCURACY_MAX_M


def test_photos_are_downscaled(xform):
    for f in FIELDS:
        if f.kind == "image":
            assert xform.bind(f.name).get(f"{{{ORX}}}max-pixels") == str(forms.IMAGE_MAX_PIXELS)


def test_choice_lists_match_schema(xform):
    assert set(xform.lists) == set(CHOICES)
    for key, items in CHOICES.items():
        assert xform.lists[key] == items, key


def test_metadata_rows(xform):
    for name, preload, param in [("start", "timestamp", "start"), ("end", "timestamp", "end"),
                                 ("deviceid", "property", "deviceid")]:
        bind = xform.bind(name)
        assert bind.get(f"{{{JR}}}preload") == preload
        assert bind.get(f"{{{JR}}}preloadParams") == param
        assert xform.path(name) not in xform.controls  # not shown to the crew


def test_settings(xform):
    assert xform.title == "zamex soil sample"
    assert xform.data.get("id") == "zamex_soil_v1"
    assert xform.data.get("version") == "2026121301"
    assert "sample_id" in xform.binds[xform.path("meta/instanceName")].get("calculate")


def test_default_version_is_date_based(tmp_path):
    before = forms.default_version()
    xf, _ = to_xform(build_xlsform(tmp_path / "f.xlsx", title="Soil v2", form_id="soil_v2"))
    after = forms.default_version()
    assert xf.title == "Soil v2" and xf.data.get("id") == "soil_v2"
    version = xf.data.get("version")
    assert re.fullmatch(r"\d{12}", version) and before <= version <= after
    lusaka = timezone(timedelta(hours=2))
    assert forms.default_version(datetime(2026, 12, 13, 9, 5, tzinfo=lusaka)) == "202612130705"


def test_survey_sheet_contract(form_file):
    wb = load_workbook(form_file)
    assert wb.sheetnames == ["survey", "choices", "settings"]
    ws = wb["survey"]
    header = [c.value for c in ws[1]]
    rows = [dict(zip(header, r)) for r in ws.iter_rows(min_row=2, values_only=True)]
    by_name = {r["name"]: r for r in rows}
    assert [r["name"] for r in rows[:3]] == ["start", "end", "deviceid"]
    assert [r["name"] for r in rows[3:]] == [f.name for f in FIELDS]
    assert by_name["horizon"]["type"] == "select_one horizon"
    assert by_name["contamination"]["type"] == "select_multiple contamination"
    assert by_name["sample_id"]["type"] == "barcode"
    assert by_name["target_id"]["type"] == "text"
    assert by_name["depth_cm"]["constraint"] == ". >= 0 and . <= 300"
    assert by_name["depth_cm"]["required"] == "yes"
    assert by_name["gps"]["body::accuracyThreshold"] == "10"
    assert by_name["duplicate_of"]["relevant"] == "${qc_type} = 'field_duplicate'"
    choices = list(wb["choices"].iter_rows(min_row=2, values_only=True))
    assert choices == [(k, v, lab) for k, items in CHOICES.items() for v, lab in items]
    settings = dict(zip(*wb["settings"].iter_rows(values_only=True)))
    assert settings["form_id"] == "zamex_soil_v1" and settings["version"] == "2026121301"


def test_target_ids_make_target_a_select(tmp_path):
    path = build_xlsform(tmp_path / "t.xlsx", target_ids=["T014", "T002", "T014", np.nan])
    xf, warnings = to_xform(path)
    assert warnings == []
    control = xf.control("target_id")
    assert control.tag == f"{{{XF}}}select1"
    assert "autocomplete" in control.get("appearance")
    assert [v for v, _ in xf.lists["target_id"]] == ["T014", "T002", "background"]
    assert xf.bind("target_id").get("required") is None  # still optional, like the schema


def test_target_id_is_free_text_by_default(xform):
    assert xform.control("target_id").tag == f"{{{XF}}}input"
    assert xform.bind("target_id").get("type") == "string"
    assert "target_id" not in xform.lists


@pytest.mark.parametrize("bad, err", [
    ([], ValueError), (["T 1"], ValueError), ([""], ValueError),
    (["Background"], ValueError), ("T014", TypeError),
])
def test_bad_target_ids(tmp_path, bad, err):
    with pytest.raises(err):
        build_xlsform(tmp_path / "f.xlsx", target_ids=bad)


@pytest.mark.parametrize("kwargs", [
    {"path": "form.xls"}, {"form_id": "1bad"}, {"form_id": "has space"}, {"title": " "},
])
def test_bad_form_arguments(tmp_path, kwargs):
    kwargs = {"path": "form.xlsx", **kwargs}
    kwargs["path"] = tmp_path / kwargs["path"]
    with pytest.raises(ValueError):
        build_xlsform(**kwargs)


def test_form_follows_schema_changes(tmp_path, monkeypatch):
    extra = Field("pit_depth_m", "decimal", "Pit depth (m)", min=0.5, hint="Only for pits")
    monkeypatch.setattr(forms, "FIELDS", [*FIELDS, extra])
    xf, warnings = to_xform(build_xlsform(tmp_path / "f.xlsx"))
    assert warnings == []
    assert xf.bind("pit_depth_m").get("type") == "decimal"
    assert xf.bind("pit_depth_m").get("constraint") == ". >= 0.5"


@pytest.mark.skipif(not java_works(), reason="ODK Validate needs a working Java runtime")
@pytest.mark.parametrize("target_ids", [None, ["T014", "T015"]])
def test_odk_validate_accepts_form(tmp_path, target_ids):
    """ODK Validate parses the form with JavaRosa, the engine in ODK Collect."""
    path = build_xlsform(tmp_path / "f.xlsx", target_ids=target_ids)
    convert(str(path), validate=True)  # raises ODKValidateError on failure


# --------------------------------------------------------------------------
# QField GeoPackage
# --------------------------------------------------------------------------

def expected_columns():
    return ([f.name for f in FIELDS if f.kind != "geopoint"]
            + ["planned_lon", "planned_lat", "line", "station",
               "gps_lat", "gps_lon", "gps_accuracy_m", "collected_at", "status"])


def test_geopackage_layers_and_crs(tmp_path, planned):
    path = build_qfield_geopackage(planned, tmp_path / "field" / "samples.gpkg")
    assert path.exists()
    layers = {name: geom for name, geom in pyogrio.list_layers(path)}
    assert layers == {"samples": "Point", "choices": None}
    got = gpd.read_file(path, layer="samples")
    assert got.crs == planned.crs
    np.testing.assert_allclose(got.geometry.x, planned.geometry.x, atol=1e-6)
    np.testing.assert_allclose(got.geometry.y, planned.geometry.y, atol=1e-6)
    with sqlite3.connect(path) as con:
        contents = dict(con.execute("SELECT table_name, data_type FROM gpkg_contents"))
    assert contents == {"samples": "features", "choices": "attributes"}


def test_geopackage_columns_and_types(tmp_path, planned):
    path = build_qfield_geopackage(planned, tmp_path / "s.gpkg", layer="plan_t014")
    info = pyogrio.read_info(path, layer="plan_t014")
    assert list(info["fields"]) == expected_columns()
    assert "gps" not in info["fields"]
    ogr = dict(zip(info["fields"], info["ogr_types"]))
    for f in FIELDS:
        if f.kind == "geopoint":
            continue
        expected = {"integer": "OFTInteger", "decimal": "OFTReal"}.get(f.kind, "OFTString")
        assert ogr[f.name] == expected, f.name
    assert ogr["planned_lon"] == ogr["planned_lat"] == ogr["gps_accuracy_m"] == "OFTReal"
    assert ogr["gps_lat"] == ogr["gps_lon"] == "OFTReal"
    assert ogr["collected_at"] == ogr["status"] == ogr["station"] == "OFTString"
    assert ogr["line"] in ("OFTInteger", "OFTInteger64")


def test_geopackage_prefill_and_empty_columns(tmp_path, planned):
    path = build_qfield_geopackage(planned, tmp_path / "s.gpkg")
    got = gpd.read_file(path, layer="samples")
    assert list(got["sample_id"]) == list(planned["sample_id"])
    assert list(got["target_id"].fillna("-")) == ["T014", "T014", "-", "T014"]
    assert list(got["qc_type"]) == list(planned["qc_type"])
    assert list(got["duplicate_of"].fillna("-")) == ["-", "-", "-", planned["sample_id"][0]]
    assert list(got["status"]) == ["planned"] * 4
    assert list(got["line"]) == [1, 1, 2, 1] and list(got["station"]) == list(planned["station"])
    lon, lat = map(np.array, zip(*LONLAT))
    np.testing.assert_allclose(got["planned_lon"], lon, atol=1e-6)
    np.testing.assert_allclose(got["planned_lat"], lat, atol=1e-6)

    empty = [f.name for f in FIELDS if f.kind != "geopoint" and f.name not in forms.PREFILLED]
    empty += ["gps_lat", "gps_lon", "gps_accuracy_m", "collected_at"]
    with sqlite3.connect(path) as con:  # real SQL NULLs, not "" or NaN
        for col in empty:
            n = con.execute(f'SELECT COUNT(*) FROM samples WHERE "{col}" IS NOT NULL').fetchone()[0]
            assert n == 0, col


def test_geopackage_choices_table(tmp_path, planned):
    path = build_qfield_geopackage(planned, tmp_path / "s.gpkg")
    choices = gpd.read_file(path, layer="choices")
    assert not isinstance(choices, gpd.GeoDataFrame)
    assert list(choices.columns) == ["list_name", "value", "label"]
    rows = list(choices.itertuples(index=False, name=None))
    assert rows == [(k, v, lab) for k, items in CHOICES.items() for v, lab in items]


def test_geopackage_overwrites_existing_file(tmp_path, planned):
    path = tmp_path / "s.gpkg"
    pyogrio.write_dataframe(planned.iloc[:1], path, layer="stale", driver="GPKG")
    build_qfield_geopackage(planned, path)
    build_qfield_geopackage(planned.iloc[1:3], path)
    assert {name for name, _ in pyogrio.list_layers(path)} == {"samples", "choices"}
    assert list(gpd.read_file(path, layer="samples")["sample_id"]) == list(planned["sample_id"][1:3])


def test_geopackage_accepts_any_crs_and_index(tmp_path, planned):
    wgs = planned.to_crs(4326).set_index(pd.Index([10, 20, 30, 40]))
    path = build_qfield_geopackage(wgs, tmp_path / "s.gpkg")
    got = gpd.read_file(path, layer="samples")
    assert got.crs.to_epsg() == 4326
    np.testing.assert_allclose(got["planned_lon"], got.geometry.x, atol=1e-9)
    assert list(got["sample_id"]) == list(planned["sample_id"])


def _breakers():
    def no_crs(g):
        return g.set_crs(None, allow_override=True)

    def bad_check_digit(g):
        g.loc[0, "sample_id"] = g.loc[0, "sample_id"][:-1] + str((int(g.loc[0, "sample_id"][-1]) + 1) % 10)
        return g

    def duplicate_ids(g):
        g.loc[1, "sample_id"] = g.loc[0, "sample_id"]
        return g

    def line_geometry(g):
        return g.set_geometry([LineString([(0, 0), (1, 1)])] * len(g), crs=g.crs)

    def missing_column(g):
        return g.drop(columns="qc_type")

    def bad_qc(g):
        g.loc[0, "qc_type"] = "blank"
        return g

    def duplicate_without_parent(g):
        g.loc[3, "duplicate_of"] = None
        return g

    def empty(g):
        return g.iloc[:0]

    return [no_crs, bad_check_digit, duplicate_ids, line_geometry, missing_column, bad_qc,
            duplicate_without_parent, empty]


@pytest.mark.parametrize("breaker", _breakers(), ids=lambda f: f.__name__)
def test_bad_planned_samples_are_rejected(tmp_path, planned, breaker):
    bad = breaker(planned.copy())
    with pytest.raises(ValueError):
        build_qfield_geopackage(bad, tmp_path / "s.gpkg")
    with pytest.raises(ValueError):
        export_gpx(bad, tmp_path / "s.gpx")
    assert not (tmp_path / "s.gpkg").exists() and not (tmp_path / "s.gpx").exists()


def test_geopackage_rejects_reserved_layer_name_and_non_geodataframe(tmp_path, planned):
    with pytest.raises(ValueError):
        build_qfield_geopackage(planned, tmp_path / "s.gpkg", layer="choices")
    with pytest.raises(ValueError):
        build_qfield_geopackage(planned, tmp_path / "s.shp")
    with pytest.raises(TypeError):
        build_qfield_geopackage(pd.DataFrame(planned.drop(columns="geometry")), tmp_path / "s.gpkg")


# --------------------------------------------------------------------------
# GPX
# --------------------------------------------------------------------------

def read_gpx(path):
    root = ET.parse(path).getroot()
    wpts = root.findall(f"{{{GPX}}}wpt")
    return root, wpts


def test_gpx_waypoints_in_wgs84(tmp_path, planned):
    path = export_gpx(planned, tmp_path / "gps" / "samples.gpx")
    root, wpts = read_gpx(path)
    assert root.tag == f"{{{GPX}}}gpx" and root.get("version") == "1.1"
    assert root.get("creator")
    assert GPX in root.get("{http://www.w3.org/2001/XMLSchema-instance}schemaLocation")
    assert len(wpts) == len(planned)
    for wpt, sid, (lon, lat) in zip(wpts, planned["sample_id"], LONLAT):
        assert wpt.findtext(f"{{{GPX}}}name") == sid
        assert abs(float(wpt.get("lat")) - lat) < 1e-6
        assert abs(float(wpt.get("lon")) - lon) < 1e-6
        # GPX 1.1 schema order: name before desc before type
        assert [c.tag.split("}")[-1] for c in wpt] == ["name", "desc", "type"]
    descs = [w.findtext(f"{{{GPX}}}desc") for w in wpts]
    assert descs[0] == "Target T014; Routine sample"
    assert descs[2] == "Background (no target); Routine sample"
    assert descs[3] == f"Target T014; Field duplicate of {planned['sample_id'][0]}"
    assert [w.findtext(f"{{{GPX}}}type") for w in wpts] == list(planned["qc_type"])
    bounds = root.find(f"{{{GPX}}}metadata/{{{GPX}}}bounds")
    assert float(bounds.get("minlon")) == pytest.approx(27.85, abs=1e-6)
    assert float(bounds.get("maxlat")) == pytest.approx(-12.55, abs=1e-6)


def test_gpx_uses_default_namespace(tmp_path, planned):
    text = export_gpx(planned, tmp_path / "s.gpx").read_text(encoding="utf-8")
    assert text.startswith("<?xml")
    assert f'xmlns="{GPX}"' in text
    assert "ns0:" not in text and "<wpt " in text


def test_gpx_from_wgs84_input_matches(tmp_path, planned):
    a = [(float(w.get("lat")), float(w.get("lon"))) for w in read_gpx(export_gpx(planned, tmp_path / "a.gpx"))[1]]
    b = [(float(w.get("lat")), float(w.get("lon"))) for w in
         read_gpx(export_gpx(planned.to_crs(4326), tmp_path / "b.gpx"))[1]]
    np.testing.assert_allclose(a, b, atol=1e-8)


def test_gpx_escapes_text(tmp_path, planned):
    planned["target_id"] = ["T<1>&", "T014", None, "T014"]
    _, wpts = read_gpx(export_gpx(planned, tmp_path / "s.gpx"))
    assert wpts[0].findtext(f"{{{GPX}}}desc").startswith("Target T<1>&;")
