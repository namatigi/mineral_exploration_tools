"""Mobile field forms for the soil-sampling workflow.

Everything here is generated from :mod:`zamex.field.schema`, so the forms,
field-data import and validation share one definition of a sample record.

* :func:`build_xlsform`            XLSForm for ODK Collect / KoboToolbox
* :func:`build_qfield_geopackage`  GeoPackage of planned samples for QField
* :func:`export_gpx`               GPX 1.1 waypoints for handheld GPS units

The XLSForm is kept flat (no groups or repeats) so that the column names in
ODK Central / KoboToolbox exports are exactly the schema field names.
"""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from datetime import datetime, timezone
from os import PathLike
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
from openpyxl import Workbook
from openpyxl.styles import Font

from . import ids
from .schema import CHOICES, FIELDS, GPS_ACCURACY_MAX_M, Field

__all__ = [
    "SAMPLE_ID_REGEX",
    "build_xlsform",
    "build_qfield_geopackage",
    "choices_table",
    "default_version",
    "export_gpx",
]

# --------------------------------------------------------------------------
# XLSForm (ODK Collect / KoboToolbox)
# --------------------------------------------------------------------------

#: Shape of a sample ID for the form constraint: 1-4 capital letters, then a
#: sequence number and a check digit (at least two digits in all), as in
#: :data:`zamex.field.ids.ID_PATTERN`. ``[0-9]`` rather than ``\d`` so the
#: same expression works in JavaRosa (ODK Collect) and Enketo (Kobo web).
#: The check digit itself is verified at import, not in the form.
SAMPLE_ID_REGEX = "^[A-Z]{1,4}[0-9]{2,}$"

#: Phone photos are 3-6 MB; crews upload over weak mobile data, so photos
#: are downscaled on the phone to at most this many pixels on the long edge.
IMAGE_MAX_PIXELS = 1600

#: Choice list and value used for samples outside any target when
#: ``target_id`` is a select list (``build_xlsform(target_ids=...)``).
TARGET_LIST = "target_id"
BACKGROUND = "background"

#: Metadata recorded automatically by ODK Collect / Enketo (type == name).
METADATA = ("start", "end", "deviceid")

SURVEY_COLUMNS = [
    "type",
    "name",
    "label",
    "hint",
    "required",
    "relevant",
    "constraint",
    "constraint_message",
    "appearance",
    "parameters",
    "body::accuracyThreshold",
]
CHOICES_COLUMNS = ["list_name", "name", "label"]

_SIMPLE_TYPES = {
    "text": "text",
    "integer": "integer",
    "decimal": "decimal",
    "barcode": "barcode",
    "geopoint": "geopoint",
    "image": "image",
}
_SELECT_KINDS = ("select_one", "select_multiple")
_FORM_ID_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.\-]*")


def default_version(now: datetime | None = None) -> str:
    """Date-based form version, ``YYYYMMDDHHMM`` in UTC.

    ODK Central and KoboToolbox need a new version string for every form
    update; this one sorts in time order and is safe to rebuild many times a
    day.
    """
    now = now or datetime.now(timezone.utc)
    return now.astimezone(timezone.utc).strftime("%Y%m%d%H%M")


def build_xlsform(
    path: str | PathLike,
    title: str = "zamex soil sample",
    form_id: str = "zamex_soil_v1",
    version: str | None = None,
    target_ids: Iterable[str] | None = None,
) -> Path:
    """Write the soil-sample XLSForm (sheets ``survey``, ``choices``, ``settings``).

    The survey rows come from :data:`schema.FIELDS` in order, after the
    ``start``, ``end`` and ``deviceid`` metadata rows; the choice lists are
    :data:`schema.CHOICES`. If ``target_ids`` is given, ``target_id`` becomes
    a select list of those IDs plus ``"background"``; otherwise it is free
    text (blank for background samples).

    Returns the path written. The parent folder is created if needed.
    """
    path = _output_path(path, ".xlsx")
    if not title or not str(title).strip():
        raise ValueError("title must not be empty")
    if not _FORM_ID_RE.fullmatch(form_id or ""):
        raise ValueError(
            f"form_id {form_id!r} must start with a letter or underscore and "
            "contain only letters, digits, '_', '.' or '-'"
        )
    version = default_version() if version is None else str(version).strip()
    if not version:
        raise ValueError("version must not be empty")
    targets = None if target_ids is None else _clean_target_ids(target_ids)
    _check_schema()

    survey = [{"type": m, "name": m} for m in METADATA]
    survey += [_survey_row(f, targets) for f in FIELDS]

    choices = [
        {"list_name": key, "name": value, "label": label}
        for key, items in CHOICES.items()
        for value, label in items
    ]
    if targets is not None:
        choices += [{"list_name": TARGET_LIST, "name": t, "label": t} for t in targets]
        choices.append({"list_name": TARGET_LIST, "name": BACKGROUND,
                        "label": "Background (no target)"})

    settings = {"form_title": str(title).strip(), "form_id": form_id, "version": version}
    if any(f.name == "sample_id" for f in FIELDS):
        # Saved and sent forms are listed by sample ID in ODK Collect.
        settings["instance_name"] = "${sample_id}"

    wb = Workbook()
    wb.remove(wb.active)
    _write_sheet(wb, "survey", SURVEY_COLUMNS, survey)
    _write_sheet(wb, "choices", CHOICES_COLUMNS, choices)
    _write_sheet(wb, "settings", list(settings), [settings])
    wb.save(path)
    return path


def _survey_row(field: Field, targets: list[str] | None) -> dict[str, str]:
    row = {"name": field.name, "label": field.label, "hint": field.hint}
    if field.name == "target_id" and targets is not None:
        row["type"] = f"select_one {TARGET_LIST}"
        row["hint"] = "Choose 'Background (no target)' for samples outside any target"
        row["appearance"] = "autocomplete"
    elif field.kind in _SELECT_KINDS:
        row["type"] = f"{field.kind} {field.choices}"
    else:
        row["type"] = _SIMPLE_TYPES[field.kind]

    if field.required:
        row["required"] = "yes"
    if field.relevant:
        row["relevant"] = field.relevant
    if field.kind == "geopoint":
        row["body::accuracyThreshold"] = _fmt_number(GPS_ACCURACY_MAX_M)
    if field.kind == "image":
        row["parameters"] = f"max-pixels={IMAGE_MAX_PIXELS}"

    parts = _constraints(field)
    if parts:
        row["constraint"] = " and ".join(f"({e})" if len(parts) > 1 else e for e, _ in parts)
        row["constraint_message"] = "; ".join(m for _, m in parts)
    return row


def _constraints(field: Field) -> list[tuple[str, str]]:
    """(XPath expression, message) pairs that a value of ``field`` must meet."""
    out: list[tuple[str, str]] = []
    if field.name == "sample_id":
        out.append((f"regex(., {_xpath_string(SAMPLE_ID_REGEX)})",
                    "Sample ID must be 1-4 capital letters followed by digits, "
                    "e.g. ZS0001275"))
    if field.name == "duplicate_of":
        out.append((f"regex(., {_xpath_string(SAMPLE_ID_REGEX)})",
                    "Must be a sample ID: 1-4 capital letters followed by digits"))
        if any(f.name == "sample_id" for f in FIELDS):
            out.append((". != ${sample_id}",
                        "A duplicate cannot duplicate itself"))
    if field.pattern:
        out.append((f"regex(., {_xpath_string(field.pattern)})",
                    f"{field.label}: value is not in the expected format"))
    if field.kind in ("integer", "decimal") and (field.min is not None or field.max is not None):
        lo, hi = field.min, field.max
        if lo is not None and hi is not None:
            expr = f". >= {_fmt_number(lo)} and . <= {_fmt_number(hi)}"
            msg = f"{field.label} must be between {_fmt_number(lo)} and {_fmt_number(hi)}"
        elif lo is not None:
            expr, msg = f". >= {_fmt_number(lo)}", f"{field.label} must be at least {_fmt_number(lo)}"
        else:
            expr, msg = f". <= {_fmt_number(hi)}", f"{field.label} must be at most {_fmt_number(hi)}"
        out.append((expr, msg))
    if field.kind == "select_multiple" and "none" in [v for v, _ in CHOICES[field.choices]]:
        none_label = dict(CHOICES[field.choices])["none"]
        out.append(("not(selected(., 'none') and count-selected(.) > 1)",
                    f"'{none_label}' cannot be combined with other choices"))
    return out


def _clean_target_ids(target_ids: Iterable[str]) -> list[str]:
    if isinstance(target_ids, (str, bytes)):
        raise TypeError("target_ids must be a list of IDs, not a single string")
    out: list[str] = []
    for t in target_ids:
        if t is None or (isinstance(t, float) and math.isnan(t)):
            continue  # background rows in a planned table
        s = str(t).strip()
        if not s or re.search(r"\s", s):
            raise ValueError(f"target ID {t!r} is empty or contains spaces")
        if s.lower() == BACKGROUND:
            raise ValueError(f"{BACKGROUND!r} is reserved for background samples")
        if s not in out:
            out.append(s)
    if not out:
        raise ValueError("target_ids is empty; pass None for a free-text target_id")
    return out


def _check_schema() -> None:
    names = [f.name for f in FIELDS]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise ValueError(f"duplicate field names in schema: {dupes}")
    clash = sorted(set(names) & set(METADATA))
    if clash:
        raise ValueError(f"schema field names clash with form metadata: {clash}")
    for f in FIELDS:
        if f.kind in _SELECT_KINDS:
            if f.choices not in CHOICES:
                raise ValueError(f"field {f.name!r}: choice list {f.choices!r} not in CHOICES")
        elif f.kind not in _SIMPLE_TYPES:
            raise ValueError(f"field {f.name!r}: unknown kind {f.kind!r}")


def _xpath_string(s: str) -> str:
    """XPath 1.0 string literal (there are no escapes, only two quote styles)."""
    if "'" not in s:
        return f"'{s}'"
    if '"' not in s:
        return f'"{s}"'
    raise ValueError(f"cannot quote {s!r} as an XPath literal (contains both quote types)")


def _fmt_number(x: float) -> str:
    x = float(x)
    return str(int(x)) if x.is_integer() else repr(x)


def _write_sheet(wb: Workbook, title: str, columns: list[str], rows: list[dict]) -> None:
    ws = wb.create_sheet(title)
    for c, name in enumerate(columns, start=1):
        ws.cell(row=1, column=c, value=name).font = Font(bold=True)
    for r, row in enumerate(rows, start=2):
        for c, name in enumerate(columns, start=1):
            value = row.get(name)
            if value in (None, ""):
                continue
            cell = ws.cell(row=r, column=c, value=str(value))
            cell.data_type = "s"  # never let openpyxl read "=..." as a formula
    ws.freeze_panes = "A2"
    for c, name in enumerate(columns, start=1):
        width = max([len(name)] + [len(str(row.get(name) or "")) for row in rows])
        ws.column_dimensions[ws.cell(row=1, column=c).column_letter].width = min(width + 2, 60)


# --------------------------------------------------------------------------
# Planned samples: QField GeoPackage and GPX
# --------------------------------------------------------------------------

#: Columns ``planned`` must have; they are copied into the field layer.
PREFILLED = ("sample_id", "target_id", "qc_type", "duplicate_of")
#: Optional planned columns carried into the field layer to help navigation.
PLANNED_EXTRAS = ("line", "station")
CHOICES_LAYER = "choices"
STATUS_PLANNED = "planned"

_TEXT_KINDS = ("text", "barcode", "select_one", "select_multiple", "image")


def choices_table() -> pd.DataFrame:
    """All schema choice lists as one table: ``list_name``, ``value``, ``label``."""
    rows = [(key, v, lab) for key, items in CHOICES.items() for v, lab in items]
    return pd.DataFrame(
        {name: pd.Series(col, dtype=object)
         for name, col in zip(("list_name", "value", "label"), zip(*rows))}
    )


def build_qfield_geopackage(
    planned: gpd.GeoDataFrame,
    path: str | PathLike,
    layer: str = "samples",
) -> Path:
    """Write a GeoPackage for QField with one point per planned sample.

    Layer ``layer`` keeps the planned points (and their CRS) and has one
    column per schema field except the geopoint (the feature geometry takes
    its place: crews move the point to where they actually sampled). Text,
    select and image fields are TEXT (select_multiple as space-separated
    codes, as in ODK exports; images as file paths), integers INTEGER and
    decimals REAL. ``sample_id``, ``target_id``, ``qc_type`` and
    ``duplicate_of`` are prefilled from ``planned``; the other field columns
    are empty. Extra columns: ``planned_lon``/``planned_lat`` (WGS84),
    ``line``/``station`` (if ``planned`` has them), ``gps_lat``/``gps_lon``
    (WGS84 position recorded at collection), ``gps_accuracy_m``,
    ``collected_at`` (ISO 8601 text) and ``status`` (``"planned"``; the
    QField project offers planned / collected / skipped).

    A second, non-spatial table ``choices`` (``list_name``, ``value``,
    ``label``) lists the codes for the select fields.

    An existing file at ``path`` is replaced. Returns the path written.
    """
    path = _output_path(path, ".gpkg")
    if not layer or layer == CHOICES_LAYER:
        raise ValueError(f"layer name must be non-empty and not {CHOICES_LAYER!r}")
    _check_schema()
    planned = _check_planned(planned)
    n = len(planned)
    wgs84 = planned.geometry.to_crs(4326)

    cols: dict[str, object] = {}
    for f in FIELDS:
        if f.kind == "geopoint":
            continue
        if f.name in PREFILLED:
            cols[f.name] = pd.Series([_as_text(v) for v in planned[f.name]], dtype=object)
        elif f.kind in _TEXT_KINDS:
            cols[f.name] = pd.Series([None] * n, dtype=object)
        elif f.kind == "integer":
            cols[f.name] = pd.Series([pd.NA] * n, dtype="Int32")
        elif f.kind == "decimal":
            cols[f.name] = np.full(n, np.nan)
        else:  # pragma: no cover - _check_schema rejects unknown kinds
            raise ValueError(f"field {f.name!r}: unknown kind {f.kind!r}")
    extras: dict[str, object] = {
        "planned_lon": wgs84.x.to_numpy(dtype=float),
        "planned_lat": wgs84.y.to_numpy(dtype=float),
    }
    for name in PLANNED_EXTRAS:
        if name in planned.columns:
            extras[name] = _passthrough(planned[name])
    extras["gps_lat"] = np.full(n, np.nan)
    extras["gps_lon"] = np.full(n, np.nan)
    extras["gps_accuracy_m"] = np.full(n, np.nan)
    extras["collected_at"] = pd.Series([None] * n, dtype=object)
    extras["status"] = pd.Series([STATUS_PLANNED] * n, dtype=object)
    clash = sorted(set(cols) & set(extras))
    if clash:
        raise ValueError(f"schema field names clash with GeoPackage columns: {clash}")
    cols.update(extras)

    out = gpd.GeoDataFrame(cols, geometry=planned.geometry.to_numpy(), crs=planned.crs)

    _remove_existing(path)
    pyogrio.write_dataframe(out, path, layer=layer, driver="GPKG")
    # GDAL writes a frame without geometry as a GeoPackage "attributes" table.
    pyogrio.write_dataframe(choices_table(), path, layer=CHOICES_LAYER, driver="GPKG")
    return path


GPX_NS = "http://www.topografix.com/GPX/1/1"
GPX_XSD = "http://www.topografix.com/GPX/1/1/gpx.xsd"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"


def export_gpx(planned: gpd.GeoDataFrame, path: str | PathLike) -> Path:
    """Write planned samples as GPX 1.1 waypoints (WGS84) for handheld GPS units.

    Waypoint ``name`` is the sample ID, ``desc`` the target and QC type,
    ``type`` the QC code. Coordinates are reprojected to WGS84 if needed and
    written with 8 decimals (~1 mm). Returns the path written.
    """
    path = _output_path(path, ".gpx")
    planned = _check_planned(planned)
    wgs84 = planned.geometry.to_crs(4326)
    lon, lat = wgs84.x.to_numpy(dtype=float), wgs84.y.to_numpy(dtype=float)
    qc_labels = dict(CHOICES["qc_type"])

    # Namespace declarations are written as plain attributes so the GPX
    # namespace is the default one (no "ns0:" prefixes, which some GPS units
    # reject) without changing ElementTree's global prefix registry.
    root = ET.Element("gpx", {
        "version": "1.1",
        "creator": "zamex",
        "xmlns": GPX_NS,
        "xmlns:xsi": XSI_NS,
        "xsi:schemaLocation": f"{GPX_NS} {GPX_XSD}",
    })
    meta = ET.SubElement(root, "metadata")
    ET.SubElement(meta, "name").text = "zamex planned soil samples"
    ET.SubElement(meta, "time").text = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ET.SubElement(meta, "bounds", {
        "minlat": _fmt_coord(lat.min()), "minlon": _fmt_coord(lon.min()),
        "maxlat": _fmt_coord(lat.max()), "maxlon": _fmt_coord(lon.max()),
    })
    rows = zip(planned["sample_id"], planned["target_id"], planned["qc_type"],
               planned["duplicate_of"], lon, lat)
    for sid, target, qc, dup, x, y in rows:
        wpt = ET.SubElement(root, "wpt", {"lat": _fmt_coord(y), "lon": _fmt_coord(x)})
        target, dup = _as_text(target), _as_text(dup)
        desc = f"Target {target}" if target else "Background (no target)"
        desc += f"; {qc_labels.get(qc, qc)}"
        if dup:
            desc += f" of {dup}"
        # GPX 1.1 fixes the child order: name, cmt, desc, src, link, sym, type.
        ET.SubElement(wpt, "name").text = str(sid)
        ET.SubElement(wpt, "desc").text = desc
        ET.SubElement(wpt, "type").text = str(qc)

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(path, encoding="UTF-8", xml_declaration=True)
    return path


def _check_planned(planned: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Validate a planned-samples frame; return a copy with a fresh index."""
    if not isinstance(planned, gpd.GeoDataFrame):
        raise TypeError("planned must be a GeoDataFrame")
    missing = [c for c in PREFILLED if c not in planned.columns]
    if missing:
        raise ValueError(f"planned is missing columns: {missing}")
    if planned.crs is None:
        raise ValueError("planned has no CRS; set it (usually EPSG:32735) first")
    if len(planned) == 0:
        raise ValueError("planned has no samples")
    planned = planned.reset_index(drop=True)

    geom = planned.geometry
    bad = geom.isna() | geom.is_empty | (geom.geom_type != "Point")
    if bad.any():
        raise ValueError(f"geometry must be non-empty Points; bad rows: {_first(planned, bad)}")

    sid = planned["sample_id"]
    bad = pd.Series([not (isinstance(s, str) and s == ids.normalise_sample_id(s)
                          and ids.is_valid_sample_id(s)) for s in sid])
    if bad.any():
        raise ValueError(f"invalid sample IDs (shape or check digit): {list(sid[bad])[:5]}")
    dup = sid.duplicated(keep=False)
    if dup.any():
        raise ValueError(f"duplicate sample IDs: {sorted(set(sid[dup]))[:5]}")

    allowed = {v for v, _ in CHOICES["qc_type"]}
    bad = ~planned["qc_type"].isin(allowed)
    if bad.any():
        raise ValueError(f"qc_type must be one of {sorted(allowed)}; bad rows: {_first(planned, bad)}")
    bad = (planned["qc_type"] == "field_duplicate") & planned["duplicate_of"].isna()
    if bad.any():
        raise ValueError(f"field duplicates without duplicate_of: {_first(planned, bad)}")
    return planned


def _first(planned: pd.DataFrame, mask: pd.Series, k: int = 5) -> list:
    return list(planned.loc[mask.to_numpy(), "sample_id"].head(k))


def _as_text(v) -> str | None:
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):  # array-like values are not missing
        pass
    s = str(v).strip()
    return s or None


def _passthrough(s: pd.Series):
    """A planned column as written to the GeoPackage: numbers as is, else text."""
    if pd.api.types.is_numeric_dtype(s.dtype) and not pd.api.types.is_bool_dtype(s.dtype):
        return s.reset_index(drop=True)
    return pd.Series([_as_text(v) for v in s], dtype=object)


def _fmt_coord(v: float) -> str:
    if not math.isfinite(v):
        raise ValueError("coordinate is not finite after reprojection to WGS84")
    return f"{v:.8f}"


def _output_path(path: str | PathLike, suffix: str) -> Path:
    path = Path(path)
    if path.suffix.lower() != suffix:
        raise ValueError(f"{path.name!r}: expected a {suffix} file")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _remove_existing(path: Path) -> None:
    """Delete a GeoPackage and any SQLite journal files left beside it."""
    for p in (path, path.with_name(path.name + "-wal"), path.with_name(path.name + "-shm"),
              path.with_name(path.name + "-journal")):
        p.unlink(missing_ok=True)
