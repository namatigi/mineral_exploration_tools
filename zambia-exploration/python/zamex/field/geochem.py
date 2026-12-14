"""Portable XRF (pXRF) and laboratory assay import, and pXRF-to-lab calibration.

Soil samples are read in the field with handheld XRF analysers (Olympus/Evident
Vanta, Thermo Niton XL3t/XL5, Bruker S1 Titan, SciAps X) and a subset goes to a
laboratory (ALS, SGS, Intertek) for ICP assays. Every instrument, firmware and
lab writes a different export, so the readers here find columns by what their
header text says, never by position:

* element columns from headers such as ``Cu``, ``Cu (ppm)``, ``CU %``,
  ``Cu Err``, ``Cu +/- 3 sigma``, ``Cu 2σ``, ``Cu LOD``, ``ME-MS61 Cu ppm``;
* units from the header itself, a units row under it, or a ``Units`` column;
* censored cells such as ``<LOD``, ``ND``, ``<12.5``, ``<LOD 12.5``, ``>10000``.

All concentrations come out in ppm, and every sample ID goes through
:func:`zamex.field.ids.normalise_sample_id`, so pXRF, lab and field tables join
on ``sample_id``.
"""

from __future__ import annotations

import csv
import datetime as _dt
import functools
import io
import json
import math
import re
import warnings
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .ids import normalise_sample_id

__all__ = [
    "ELEMENTS",
    "INSTRUMENTS",
    "UNIT_TO_PPM",
    "CALIBRATION_METHOD",
    "read_pxrf",
    "aggregate_readings",
    "read_lab_assays",
    "fit_calibration",
    "apply_calibration",
    "save_calibration",
    "load_calibration",
]

#: Element symbols recognised in pXRF and lab headers (atomic-number order).
ELEMENTS: tuple[str, ...] = (
    "Li", "Be", "Na", "Mg", "Al", "Si", "P", "S", "Cl", "K", "Ca", "Sc", "Ti", "V",
    "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn", "Ga", "Ge", "As", "Se", "Br", "Rb",
    "Sr", "Y", "Zr", "Nb", "Mo", "Pd", "Ag", "Cd", "In", "Sn", "Sb", "Te", "Cs",
    "Ba", "La", "Ce", "Pr", "Nd", "Sm", "Hf", "Ta", "W", "Re", "Pt", "Au", "Hg",
    "Tl", "Pb", "Bi", "Th", "U",
)

#: Instrument families :func:`read_pxrf` knows; "generic" is anything else.
INSTRUMENTS: tuple[str, ...] = ("vanta", "niton", "s1titan", "sciaps", "generic")

#: Multiply a value in this unit by the factor to get ppm.
UNIT_TO_PPM: dict[str, float] = {"ppm": 1.0, "ppb": 1e-3, "pct": 1e4, "gpt": 1.0}

CALIBRATION_METHOD = "log10 OLS lab~pxrf"
_CALIBRATION_FORMAT = "zamex.pxrf_calibration"

_ELEMENT_LOOKUP = {e.lower(): e for e in ELEMENTS}

_UNIT_ALIASES = {
    "ppm": "ppm", "mg/kg": "ppm", "ug/g": "ppm",
    "ppb": "ppb", "ug/kg": "ppb", "ng/g": "ppb",
    "%": "pct", "pct": "pct", "percent": "pct", "wt%": "pct", "wt.%": "pct", "%wt": "pct",
    "g/t": "gpt", "gpt": "gpt", "g/tonne": "gpt", "g/mt": "gpt",
}

# Header vocabulary --------------------------------------------------------------
_ERR_TOKENS = {
    "err", "error", "errors", "+/-", "+-", "unc", "uncertainty", "sigma", "sd", "stdev",
    "std", "stddev", "s.d", "dev",
}
_LOD_TOKENS = {
    "lod", "lld", "mdl", "dl", "ldl", "lor", "detection", "limit", "limits", "l.o.d", "d.l",
}
_FILLER_TOKENS = {
    "concentration", "conc", "value", "result", "results", "wt", "assay", "grade", "level",
}
_METHOD_WORDS = {
    "icp", "icp-ms", "icp-oes", "icp-aes", "ms", "oes", "aes", "aas", "aa", "fa", "fire",
    "xrf", "pxrf", "ar", "4a", "4acid", "aqua", "regia", "leach", "fusion", "total",
}

# Candidate column names, compared after lower-casing and dropping non-alphanumerics,
# in priority order.
_PXRF_ID_NAMES = (
    "sampleid", "sampleno", "samplenumber", "samplename", "sample", "sampleidentifier",
    "sampid", "sampleref", "samplecode", "sampleinfo", "fieldid", "fieldsampleid",
    "clientid", "clientsampleid", "infofield1", "info1", "info", "name", "note", "notes",
    "id", "label", "barcode", "tag",
)
_LAB_ID_NAMES = (
    "sampleid", "sample", "sampleno", "samplenumber", "sampledescription",
    "clientsampleid", "clientid", "clientsample", "samplename", "sampleref", "samplecode",
    "fieldid", "id", "description",
)
_READING_NAMES = (
    "readingid", "readingno", "readingnumber", "readingnum", "reading", "testno",
    "testnumber", "testid", "test", "fileno", "filenumber", "file", "measurementno",
    "measurement", "shotno", "shot", "index", "no",
)
_DATETIME_NAMES = (
    "timestamp", "datetime", "testdatetime", "readingdatetime", "analysisdatetime",
    "dateandtime",
)
_DATE_NAMES = ("date", "testdate", "readingdate", "analysisdate")
#: Lab certificate columns naming the batch a sample was analysed in (QA/QC batch by batch)
_BATCH_NAMES = ("batch", "batchno", "batchnumber", "batchid", "job", "jobno", "jobnumber", "jobid", "workorder",
                "workorderno", "workordernumber", "certificate", "certificateno", "certificatenumber", "certno",
                "despatch", "despatchno", "dispatch", "dispatchno", "submission", "submissionno")
_TIME_NAMES = ("time", "testtime", "readingtime", "analysistime")
_MODE_NAMES = (
    "mode", "analysismode", "testmode", "method", "methodname", "application", "app",
    "calibration", "calibrationmode", "type", "analysistype",
)
_UNITS_NAMES = ("units", "unit", "concentrationunits", "concunits", "concentrationunit")
_META_NAMES = (
    "instrument", "instrumentmodel", "model", "serial", "serialno", "serialnumber",
    "instrumentserial", "instrumentserialnum", "instrumentserialnumber", "device",
    "analyser", "analyzer", "instrumentid",
)

_INSTRUMENT_PATTERNS = {
    "vanta": (r"vanta", r"olympus", r"evident", r"info\s*field", r"elapsed\s*time\s*total"),
    "niton": (r"niton", r"thermo", r"(?<![a-z0-9])xl[235]t?(?![a-z0-9])", r"(?<![a-z])ndt(?![a-z])"),
    "s1titan": (r"bruker", r"titan", r"s1\s*titan"),
    "sciaps": (r"sciaps", r"(?<![a-z0-9])x-?[25]\d\d(?![0-9])"),
}
_LAB_PATTERNS = (
    ("ALS", (r"(?<![a-z])als(?![a-z])", r"alsglobal", r"me-ms\d", r"me-icp\d", r"au-aa\d")),
    ("SGS", (r"(?<![a-z])sgs(?![a-z])",)),
    ("Intertek", (r"intertek", r"genalysis")),
    ("Bureau Veritas", (r"bureau\s*veritas",)),
    ("Actlabs", (r"actlabs", r"activation\s+laboratories")),
)

# Cell vocabulary ---------------------------------------------------------------
_NUM = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_UNITS = r"(?:ppm|ppb|pct|%|g/t|gpt|mg/kg|ug/g|ug/kg|ng/g)"
_LODWORD = r"(?:lod|lld|ldl|mdl|lor|dl|l\.o\.d\.?|d\.l\.?)"
_RE_NUMBER = re.compile(rf"({_NUM})\s*({_UNITS})?", re.I)
_RE_LESS = re.compile(
    rf"(?:<\s*(?:{_LODWORD}\s*[:=]?\s*)?|{_LODWORD}\s*[:=]?\s*<?\s*)\(?\s*({_NUM})\s*\)?\s*({_UNITS})?",
    re.I,
)
_RE_GREATER = re.compile(rf">\s*\(?\s*({_NUM})\s*\)?\s*({_UNITS})?", re.I)
_RE_ND = re.compile(r"nd|n\.d\.?|not\s+detected|none\s+detected", re.I)
_RE_BELOW = re.compile(
    rf"<\s*{_LODWORD}|<\s*ql|{_LODWORD}|bdl|b\.d\.l\.?|bd|<|below\s+(?:detection|lod|dl).*", re.I
)
_RE_ABOVE = re.compile(r">\s*(?:ul|ol|lor|range|limit)|>|or|over\s*range|over\s*limit|ol", re.I)
_RE_MISSING = re.compile(
    r"-+|n/?a|nan|null|none|is|i\.s\.?|nss|nr|lnr|nrs|x|\?|n/r|not\s+analy[sz]ed|"
    r"not\s+received|insufficient(?:\s+sample)?",
    re.I,
)
_LOOSE_NUMBER = re.compile(r"[<>]?\s*[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?")
_DL_LABEL = re.compile(
    r"(?:lod|l\.o\.d\.?|dl|d\.l\.?|ldl|mdl|lld|lor|detection\s+limits?|"
    r"lower\s+(?:detection\s+)?limits?|min(?:imum)?\s+(?:detection\s+)?limits?)\s*(?:\(.*\))?\s*:?",
    re.I,
)
_UL_LABEL = re.compile(
    r"(?:ul|upper|upper\s+(?:detection\s+)?limits?|max(?:imum)?\s+limits?|ol|over\s*limit)\s*:?",
    re.I,
)

_MAX_HEADER_SCAN = 60
_MAX_SUBHEADER_ROWS = 6
_BLANK = ("blank", math.nan, None)


# ---------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Header:
    """What an element column header says: element, value/err/lod, unit."""

    element: str
    kind: str  # "value" | "err" | "lod"
    unit: str | None  # key of UNIT_TO_PPM, or None if the header gives none


@dataclass
class _Table:
    """A rectangular grid of raw cells from one CSV file or worksheet."""

    name: str
    rows: list[list[Any]]
    delimiter: str | None = None


@dataclass
class _Layout:
    """Where the header, sub-header rows and data sit in a table."""

    table: _Table
    header_row: int
    columns: dict[int, _Header]
    id_col: int | None = None
    data_start: int = 0
    unit_row: dict[int, str] = field(default_factory=dict)
    dl_row: dict[int, str] = field(default_factory=dict)

    @property
    def score(self) -> int:
        return len({h.element for h in self.columns.values() if h.kind == "value"})


def _element_symbol(name: Any) -> str:
    """Canonical element symbol for ``name`` in any case; ValueError if unknown."""
    sym = _ELEMENT_LOOKUP.get(str(name).strip().lower())
    if sym is None:
        raise ValueError(f"unknown element {name!r}")
    return sym


def _unit_key(text: Any) -> str | None:
    """Unit key ('ppm', 'ppb', 'pct', 'gpt') for unit text such as 'mg/kg' or '%'."""
    t = _cell_text(text).lower().replace("µ", "u").replace("μ", "u")
    t = re.sub(r"[\s()\[\]]", "", t)
    return _UNIT_ALIASES.get(t)


def _unit_factor(text: Any) -> float:
    """Factor to ppm for a unit text; ValueError if the unit is not recognised."""
    key = _unit_key(text)
    if key is None:
        raise ValueError(f"unknown unit {text!r}; use ppm, ppb, pct, % or g/t")
    return UNIT_TO_PPM[key]


def _to_ppm(value: float, factor: float) -> float:
    """``value * factor`` rounded to 12 significant digits (5.512 % → 55120.0, not 55119.99...)."""
    out = value * factor
    return float(f"{out:.12g}") if factor != 1.0 and math.isfinite(out) else out


def _cell_text(v: Any) -> str:
    """A cell as stripped text ('' for empty); whole floats lose their '.0'."""
    if v is None:
        return ""
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (float, np.floating)):
        f = float(v)
        if math.isnan(f):
            return ""
        return str(int(f)) if f.is_integer() and abs(f) < 1e15 else repr(f)
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, _dt.datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, (_dt.date, _dt.time)):
        return v.isoformat()
    return str(v).strip()


def _norm_name(text: Any) -> str:
    """Column name reduced to lower-case letters and digits, for matching."""
    return re.sub(r"[^a-z0-9]", "", _cell_text(text).lower())


def _ppm_elements(df: pd.DataFrame) -> list[str]:
    """Elements with a ``{El}_ppm`` column in ``df``, in ELEMENTS order."""
    return [el for el in ELEMENTS if f"{el}_ppm" in df.columns]


# ---------------------------------------------------------------------------------
# Header parsing
# ---------------------------------------------------------------------------------


def _header_tokens(text: str) -> list[str]:
    """Split a header such as 'Cu +/- 2σ (ppm)' into lower-case tokens."""
    s = str(text)
    s = s.replace("±", " +/- ")
    s = re.sub(r"[σΣ]", " sigma ", s)
    s = s.replace("µ", "u").replace("μ", "u")
    s = re.sub(r"\s*/\s*", "/", s)
    s = re.sub(r"(\d)\s*-?\s*sigma", r"\1sigma", s, flags=re.I)
    s = s.replace("%", " % ")
    s = re.sub(r"[()\[\]{},:;_|=#*]", " ", s)
    tokens: list[str] = []
    for tok in s.split():
        low = tok.lower()
        if "-" in low and low not in ("+/-", "+-") and not low.startswith("-"):
            head, _, rest = low.partition("-")
            if head in _ELEMENT_LOOKUP and rest:  # 'Au-AA24', 'Cu-OG62', 'Cu-ppm'
                tokens.extend([head, rest])
                continue
        tokens.append(low)
    return tokens


def _classify_token(tok: str) -> tuple[str, str | None]:
    """Class of one header token: el, unit, err, lod, fill, method, mult or other."""
    bare = tok.rstrip(".")
    for t in (tok, bare):
        if t in _UNIT_ALIASES:
            return "unit", _UNIT_ALIASES[t]
    if bare in _ERR_TOKENS or re.fullmatch(r"[1-3](?:sigma|sd|s\.d)", bare):
        return "err", None
    if bare in _LOD_TOKENS:
        return "lod", None
    if bare in _FILLER_TOKENS:
        return "fill", None
    if bare in _ELEMENT_LOOKUP:
        return "el", _ELEMENT_LOOKUP[bare]
    if bare in _METHOD_WORDS or (
        re.search(r"\d", bare) and re.search(r"[a-z]", bare)
        and re.fullmatch(r"[a-z0-9][a-z0-9\-/.]*", bare)
    ):
        return "method", None
    if re.fullmatch(r"[1-3]", bare):
        return "mult", None
    return "other", None


def _parse_element_header(text: Any) -> _Header | None:
    """Parse an element column header, or None if it is not one.

    A header qualifies when it has exactly one element symbol and every other
    token is a unit, error, detection-limit, filler or method word.
    """
    if not isinstance(text, str):
        return None
    raw = text.strip()
    if not raw or len(raw) > 60 or raw in ("ND", "nd"):  # 'ND' = not detected, not neodymium
        return None
    tokens = _header_tokens(raw)
    if not tokens:
        return None
    classes = [_classify_token(t) for t in tokens]
    kinds = [c[0] for c in classes]
    elements = [c[1] for c in classes if c[0] == "el"]
    if len(set(elements)) != 1 or "other" in kinds:  # 'Au-AA24 Au ppm' names Au twice
        return None
    if "mult" in kinds and "err" not in kinds:
        return None
    units = {c[1] for c in classes if c[0] == "unit"}
    if len(units) > 1:
        return None
    kind = "lod" if "lod" in kinds else "err" if "err" in kinds else "value"
    return _Header(elements[0], kind, next(iter(units), None))


def _element_columns(row: list[Any]) -> dict[int, _Header]:
    """Element columns of a candidate header row, keyed by column index."""
    cols = {j: h for j, cell in enumerate(row) if (h := _parse_element_header(cell))}
    names = {_cell_text(c).lower() for c in row if isinstance(c, str)}
    if names & {"x", "easting", "east"}:  # a bare 'Y' next to 'X' is a coordinate
        for j in [j for j in cols if _cell_text(row[j]).lower() == "y"]:
            del cols[j]
    return cols


def _is_method_code(text: str) -> bool:
    """True for analytical method codes such as 'ME-MS61' or 'Au-ICP21'."""
    return bool(
        re.fullmatch(r"[A-Za-z][A-Za-z0-9]*(?:[-_/ .][A-Za-z0-9]+)*", text)
        and re.search(r"\d", text)
    )


# ---------------------------------------------------------------------------------
# Cell parsing
# ---------------------------------------------------------------------------------


@functools.lru_cache(maxsize=65536)
def _parse_text(s: str, decimal_comma: bool) -> tuple[str, float, str | None]:
    """Classify a text cell: (kind, number, unit-in-cell).

    kind is num | lt (``<x``) | gt (``>x``) | lod (``<LOD``) | nd | missing | blank | bad.
    """
    if not s:
        return _BLANK
    if decimal_comma:
        s = re.sub(r"(?<=\d),(?=\d)", ".", s)
    else:
        s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)  # thousands separators
    s = s.replace("≤", "<").replace("≥", ">").replace("µ", "u")
    for kind, pattern in (("num", _RE_NUMBER), ("lt", _RE_LESS), ("gt", _RE_GREATER)):
        m = pattern.fullmatch(s)
        if m:
            unit = _unit_key(m.group(2)) if m.group(2) else None
            return kind, float(m.group(1)), unit
    if _RE_ND.fullmatch(s):
        return "nd", math.nan, None
    if _RE_BELOW.fullmatch(s):
        return "lod", math.nan, None
    if _RE_ABOVE.fullmatch(s):
        return "gt", math.nan, None
    if _RE_MISSING.fullmatch(s):
        return "missing", math.nan, None
    return "bad", math.nan, None


def _parse_cell(v: Any, decimal_comma: bool = False) -> tuple[str, float, str | None]:
    """Classify any raw cell (text, number, None); see :func:`_parse_text`."""
    if v is None:
        return _BLANK
    if isinstance(v, bool):
        return "bad", math.nan, None
    if isinstance(v, (int, float, np.integer, np.floating)):
        f = float(v)
        return _BLANK if math.isnan(f) else ("num", f, None)
    if isinstance(v, str):
        return _parse_text(v.strip(), decimal_comma)
    return "bad", math.nan, None


def _uses_decimal_comma(layout: _Layout) -> bool:
    """Guess whether numbers in the table are written like '12,5'."""
    if layout.table.delimiter == ",":
        return False
    comma = dot = 0
    for _, row, _ in _data_rows(layout):
        for j in layout.columns:
            t = row[j]
            if isinstance(t, str):
                t = t.strip()
                if re.fullmatch(r"[<>]?\s*-?\d+,\d+", t):
                    comma += 1
                elif re.fullmatch(r"[<>]?\s*-?\d+\.\d+", t):
                    dot += 1
    return comma > dot


# ---------------------------------------------------------------------------------
# File reading and table layout
# ---------------------------------------------------------------------------------


def _decode(raw: bytes) -> str:
    """Decode CSV bytes: BOM-marked UTF-16/8, then UTF-8, then Windows-1252."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    if b"\x00" in raw[:2000]:
        try:
            return raw.decode("utf-16-le")
        except UnicodeDecodeError:
            pass
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _sniff_delimiter(lines: list[str]) -> str:
    """Pick the delimiter that splits the most lines into the same number of fields."""
    best, best_score = ",", -1
    for delim in (",", ";", "\t", "|"):
        counts = [len(r) for r in csv.reader(lines, delimiter=delim) if r and any(c.strip() for c in r)]
        counts = [c for c in counts if c > 1]
        if not counts:
            continue
        mode = max(set(counts), key=lambda c: (counts.count(c), c))
        score = counts.count(mode) * mode
        if score > best_score:
            best, best_score = delim, score
    return best


def _read_delimited(path: Path) -> _Table:
    """Read a CSV/TSV export into a padded grid of text cells."""
    text = _decode(path.read_bytes())
    lines = text.splitlines()
    delim = _sniff_delimiter(lines[:80])
    rows = [list(r) for r in csv.reader(io.StringIO(text), delimiter=delim)]
    width = max((len(r) for r in rows), default=0)
    rows = [r + [""] * (width - len(r)) for r in rows]
    return _Table(path.name, rows, delim)


def _read_workbook(path: Path) -> list[_Table]:
    """Read every worksheet of an .xlsx workbook into padded grids of cell values."""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        tables = []
        for ws in wb.worksheets:
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            while rows and all(c is None or _cell_text(c) == "" for c in rows[-1]):
                rows.pop()
            width = max((len(r) for r in rows), default=0)
            tables.append(_Table(ws.title, [r + [None] * (width - len(r)) for r in rows]))
        return tables
    finally:
        wb.close()


def _read_tables(path: Path) -> list[_Table]:
    """All candidate tables in a .csv/.tsv/.txt or .xlsx/.xlsm file."""
    if not path.exists():
        raise FileNotFoundError(path)
    suffix = path.suffix.lower()
    if suffix in (".csv", ".tsv", ".txt"):
        return [_read_delimited(path)]
    if suffix in (".xlsx", ".xlsm"):
        return _read_workbook(path)
    if suffix == ".xls":
        raise ValueError(f"{path.name}: legacy .xls is not supported; save it as .xlsx or .csv")
    raise ValueError(f"{path.name}: unsupported file type {suffix!r}; expected .csv or .xlsx")


def _header_names(rows: list[list[Any]], h: int, j: int) -> tuple[set[str], set[str]]:
    """(primary, secondary) normalised names for column j of a header at row h.

    Secondary names come from the rows just above and below, for two-row headers
    such as ALS's 'SAMPLE' / 'DESCRIPTION'.
    """
    cell = _cell_text(rows[h][j])
    primary = {_norm_name(cell)} - {""}
    secondary: set[str] = set()
    above = _cell_text(rows[h - 1][j]) if h > 0 else ""
    below = [_cell_text(rows[k][j]) for k in (h + 1, h + 2) if k < len(rows)]
    for t in [above, *below, f"{above} {cell}", f"{cell} {below[0] if below else ''}"]:
        secondary.add(_norm_name(t))
    return primary, secondary - {""}


def _find_column(
    rows: list[list[Any]], h: int, exclude: Iterable[int], names: tuple[str, ...],
    prefer_filled: bool = False, secondary: bool = False,
) -> int | None:
    """Index of the column whose header matches ``names`` (in priority order)."""
    exclude = set(exclude)
    width = len(rows[h])
    cols = [j for j in range(width) if j not in exclude]
    headers = {j: _header_names(rows, h, j) for j in cols}
    levels = [{j: p for j, (p, _) in headers.items()}]
    if secondary:
        levels.append({j: s for j, (_, s) in headers.items()})
    first_match = None
    for level in levels:
        for name in names:
            matches = [j for j, found in level.items() if name in found]
            if not matches:
                continue
            if not prefer_filled:
                return matches[0]
            first_match = matches[0] if first_match is None else first_match
            for j in matches:
                if any(_cell_text(r[j]) for r in rows[h + 1:]):
                    return j
    return first_match


def _find_id_column(
    rows: list[list[Any]], h: int, el_cols: Iterable[int], names: tuple[str, ...],
    explicit: str | None,
) -> int | None:
    """Sample-ID column: the one named ``explicit``, else the best-named one."""
    el_cols = set(el_cols)
    if explicit is not None:
        target = str(explicit).strip().lower()
        for j, cell in enumerate(rows[h]):
            if _cell_text(cell).lower() == target:
                return j
        for j, cell in enumerate(rows[h]):
            if _norm_name(cell) and _norm_name(cell) == _norm_name(explicit):
                return j
        return None
    j = _find_column(rows, h, el_cols, names, prefer_filled=True, secondary=True)
    if j is None:  # e.g. 'Sample ID (scanned)'
        for k, cell in enumerate(rows[h]):
            n = _norm_name(cell)
            if k not in el_cols and n.startswith(("sampleid", "samplename", "sampleno")):
                return k
    return j


def _scan_subheaders(
    rows: list[list[Any]], h: int, el_cols: dict[int, _Header], id_col: int | None, lab: bool
) -> tuple[int, dict[int, str], dict[int, str]]:
    """Skip unit, detection-limit, upper-limit and method rows below the header.

    Returns (first data row, unit key per column, raw detection limit per column).
    """
    unit_row: dict[int, str] = {}
    dl_row: dict[int, str] = {}
    i = h + 1
    limit = min(len(rows), h + 1 + _MAX_SUBHEADER_ROWS)
    while i < limit:
        row = rows[i]
        filled = {j: t for j in el_cols if (t := _cell_text(row[j]))}
        labels = [t for k, c in enumerate(row) if k not in el_cols and (t := _cell_text(c))]
        id_text = _cell_text(row[id_col]) if id_col is not None else ""
        if not filled:
            if labels:
                break
            i += 1  # blank line between header and data
            continue
        need = max(1, math.ceil(0.6 * len(filled)))
        units = {j: _unit_key(t) for j, t in filled.items()}
        if sum(u is not None for u in units.values()) >= need:
            unit_row.update({j: u for j, u in units.items() if u})
            i += 1
            continue
        numeric = sum(bool(_LOOSE_NUMBER.fullmatch(t)) for t in filled.values())
        labelled_dl = any(_DL_LABEL.fullmatch(t) for t in labels)
        if numeric >= need and (labelled_dl or (lab and unit_row and not dl_row and not id_text)):
            dl_row = filled
            i += 1
            continue
        if numeric >= need and any(_UL_LABEL.fullmatch(t) for t in labels):
            i += 1
            continue
        if sum(_is_method_code(t) for t in filled.values()) >= need:
            i += 1
            continue
        break
    return i, unit_row, dl_row


def _locate(table: _Table, id_names: tuple[str, ...], sample_col: str | None, lab: bool) -> _Layout | None:
    """Find header row, element columns, ID column and data start in a table."""
    rows = table.rows
    best: tuple[int, int, dict[int, _Header]] | None = None
    for i, row in enumerate(rows[:_MAX_HEADER_SCAN]):
        cols = _element_columns(row)
        n = len({hd.element for hd in cols.values() if hd.kind == "value"})
        if n and (best is None or n > best[0]):
            best = (n, i, cols)
    if best is None:
        return None
    _, h, cols = best
    layout = _Layout(table, h, cols)
    layout.id_col = _find_id_column(rows, h, cols, id_names, sample_col)
    layout.data_start, layout.unit_row, layout.dl_row = _scan_subheaders(rows, h, cols, layout.id_col, lab)
    return layout


def _choose_layout(path: Path, id_names: tuple[str, ...], sample_col: str | None, lab: bool) -> _Layout:
    """Best table in the file; ValueError if no element or sample-ID columns."""
    layouts = [lay for t in _read_tables(path) if (lay := _locate(t, id_names, sample_col, lab))]
    if not layouts:
        raise ValueError(
            f"{path.name}: no element columns found; expected headers such as "
            "'Cu', 'Cu (ppm)', 'Cu %' or 'Au_ppb'"
        )
    with_id = [lay for lay in layouts if lay.id_col is not None]
    if not with_id:
        best = max(layouts, key=lambda lay: lay.score)
        headers = [_cell_text(c) for c in best.table.rows[best.header_row] if _cell_text(c)]
        if sample_col is not None:
            raise ValueError(f"{path.name}: sample column {sample_col!r} not found; headers are {headers}")
        raise ValueError(
            f"{path.name}: no sample-ID column found (looked for names like Sample, "
            f"Sample ID, Info, Name, Note); pass sample_col=... Headers are {headers}"
        )
    return max(with_id, key=lambda lay: lay.score)


def _data_rows(layout: _Layout) -> Iterable[tuple[int, list[Any], str]]:
    """(row index, row, raw sample ID) for data rows with a sample ID."""
    rows, j = layout.table.rows, layout.id_col
    if j is None:
        return
    header_id = _norm_name(rows[layout.header_row][j])
    for i in range(layout.data_start, len(rows)):
        row = rows[i]
        raw = _cell_text(row[j])
        if not raw or (header_id and _norm_name(raw) == header_id):  # repeated header line
            continue
        yield i, row, raw


def _group_columns(layout: _Layout) -> dict[str, dict[str, list[int]]]:
    """Column indices per element and kind: {El: {"value": [..], "err": [..], "lod": [..]}}."""
    groups: dict[str, dict[str, list[int]]] = {}
    for j in sorted(layout.columns):
        hd = layout.columns[j]
        groups.setdefault(hd.element, {"value": [], "err": [], "lod": []})[hd.kind].append(j)
    return {el: g for el, g in groups.items() if g["value"]}


def _header_text(layout: _Layout) -> str:
    """Preamble + header text plus the file name, lower-cased, for keyword detection."""
    parts = [layout.table.name]
    for r in layout.table.rows[: layout.data_start]:
        parts.extend(_cell_text(c) for c in r)
    return " ".join(parts).lower().replace("_", " ")


# ---------------------------------------------------------------------------------
# Timestamps
# ---------------------------------------------------------------------------------

_RE_DMY = re.compile(
    r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})"
    r"(?:[ T]+(\d{1,2}):(\d{2})(?::(\d{2})(?:\.(\d+))?)?\s*([AaPp][Mm])?)?"
)


def _guess_dayfirst(values: Iterable[str]) -> bool:
    """True unless some slash date can only be month-first (e.g. 06/13/2024)."""
    month_first = False
    for v in values:
        m = _RE_DMY.match(v)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a > 12:
                return True
            if b > 12:
                month_first = True
    return not month_first


def _parse_timestamp(v: Any, dayfirst: bool) -> pd.Timestamp:
    """One cell (text, datetime or date) as a naive Timestamp, or NaT."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return pd.NaT
    if isinstance(v, (_dt.datetime, _dt.date)):
        ts = pd.Timestamp(v)
        return ts.tz_localize(None) if ts.tzinfo else ts
    if not isinstance(v, str) or not v.strip():
        return pd.NaT
    s = v.strip()
    if re.fullmatch(r"\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?\s*(?:[AaPp][Mm])?", s):
        return pd.NaT  # a time with no date
    try:
        ts = pd.Timestamp(_dt.datetime.fromisoformat(s))
        return ts.tz_localize(None) if ts.tzinfo else ts
    except ValueError:
        pass
    m = _RE_DMY.fullmatch(s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        day, month = (a, b) if dayfirst else (b, a)
        year = y + 2000 if y < 100 else y
        hour, minute = int(m.group(4) or 0), int(m.group(5) or 0)
        second = int(m.group(6) or 0)
        micro = int((m.group(7) or "0")[:6].ljust(6, "0"))
        if m.group(8):
            hour = hour % 12 + (12 if m.group(8).lower() == "pm" else 0)
        try:
            return pd.Timestamp(_dt.datetime(year, month, day, hour, minute, second, micro))
        except ValueError:
            return pd.NaT
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ts = pd.to_datetime(s, dayfirst=dayfirst, errors="coerce")
    if ts is pd.NaT or pd.isna(ts):
        return pd.NaT
    return ts.tz_localize(None) if ts.tzinfo else ts


def _combine_date_time(date: Any, time: Any) -> Any:
    """Join separate date and time cells into one value for :func:`_parse_timestamp`."""
    if isinstance(time, _dt.datetime) and (time.year > 1900 or date in (None, "")):
        return time  # some 'Time' columns hold the full date and time
    if isinstance(time, str) and re.search(r"\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}", time):
        return time
    if isinstance(time, _dt.datetime):
        time = time.time()  # Excel stores bare times on 1899-12-30
    if isinstance(date, _dt.datetime):
        date = date.date()
    if isinstance(date, _dt.date) and isinstance(time, _dt.time):
        return _dt.datetime.combine(date, time)
    d = date.isoformat() if isinstance(date, _dt.date) else _cell_text(date)
    t = _cell_text(time)
    return f"{d} {t}".strip() or None


def _timestamps(layout: _Layout, data: list[tuple[int, list[Any], str]], exclude: set[int]) -> list[pd.Timestamp]:
    """Timestamp per data row from a date-time column or separate date and time columns."""
    rows, h = layout.table.rows, layout.header_row
    dt_col = _find_column(rows, h, exclude, _DATETIME_NAMES)
    if dt_col is not None:
        values = [row[dt_col] for _, row, _ in data]
    else:
        d_col = _find_column(rows, h, exclude, _DATE_NAMES)
        t_col = _find_column(rows, h, exclude | ({d_col} if d_col is not None else set()), _TIME_NAMES)
        if d_col is None and t_col is None:
            return [pd.NaT] * len(data)
        if d_col is not None and t_col is not None:
            values = [_combine_date_time(row[d_col], row[t_col]) for _, row, _ in data]
        else:
            col = d_col if d_col is not None else t_col
            values = [row[col] for _, row, _ in data]
    dayfirst = _guess_dayfirst(v for v in values if isinstance(v, str))
    return [_parse_timestamp(v, dayfirst) for v in values]


def _as_datetime64(values: list[pd.Timestamp]) -> pd.Series:
    """List of Timestamps/NaT as a datetime64[ns] Series."""
    return pd.Series(pd.to_datetime(values), dtype="datetime64[ns]")


# ---------------------------------------------------------------------------------
# pXRF
# ---------------------------------------------------------------------------------


def _detect_instrument(path: Path, layout: _Layout, data: list[tuple[int, list[Any], str]]) -> str:
    """Instrument family from file name, preamble, headers and model/serial columns."""
    rows, h = layout.table.rows, layout.header_row
    parts = [path.name.lower().replace("_", " "), _header_text(layout)]
    meta = [j for j, c in enumerate(rows[h]) if _norm_name(c) in _META_NAMES and j not in layout.columns]
    for _, row, _ in data[:20]:
        parts.extend(_cell_text(row[j]).lower() for j in meta)
    text = " ".join(parts)
    scores = {name: sum(bool(re.search(p, text)) for p in pats) for name, pats in _INSTRUMENT_PATTERNS.items()}
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else "generic"


def read_pxrf(path: str | Path, instrument: str = "auto", sample_col: str | None = None) -> pd.DataFrame:
    """Read a pXRF export (.csv or .xlsx) into one row per reading.

    Columns: ``reading_id``, ``sample_id`` (normalised), ``timestamp`` (NaT if
    absent), ``instrument``, ``mode`` and, for each element present,
    ``{El}_ppm`` (NaN when not detected), ``{El}_err_ppm``, ``{El}_lod_ppm`` and
    ``{El}_flag`` ('' | '<LOD' | 'ND'). Rows without a sample ID (calibration
    checks, blank lines) are dropped. ``instrument`` may be "auto" or one of
    :data:`INSTRUMENTS`; ``sample_col`` names the sample-ID column explicitly.
    """
    path = Path(path)
    if instrument not in ("auto", *INSTRUMENTS):
        raise ValueError(f"instrument must be 'auto' or one of {INSTRUMENTS}, not {instrument!r}")
    layout = _choose_layout(path, _PXRF_ID_NAMES, sample_col, lab=False)
    rows, h = layout.table.rows, layout.header_row
    data = list(_data_rows(layout))
    if instrument == "auto":
        instrument = _detect_instrument(path, layout, data)
    dc = _uses_decimal_comma(layout)

    used = set(layout.columns) | {layout.id_col}
    reading_col = _find_column(rows, h, used, _READING_NAMES)
    units_col = _find_column(rows, h, used, _UNITS_NAMES)
    mode_col = _find_column(rows, h, used | {units_col, reading_col} - {None}, _MODE_NAMES)
    taken = used | {c for c in (reading_col, units_col, mode_col) if c is not None}

    n = len(data)
    out: dict[str, Any] = {
        "reading_id": [
            _cell_text(row[reading_col]) if reading_col is not None and _cell_text(row[reading_col])
            else f"{path.stem}:{i + 1}"
            for i, row, _ in data
        ],
        "sample_id": [normalise_sample_id(raw) for _, _, raw in data],
        "timestamp": _as_datetime64(_timestamps(layout, data, taken)),
        "instrument": [instrument] * n,
        "mode": [_cell_text(row[mode_col]) if mode_col is not None else "" for _, row, _ in data],
    }
    row_units = [_unit_key(row[units_col]) if units_col is not None else None for _, row, _ in data]

    groups = _group_columns(layout)
    for el in ELEMENTS:
        if el not in groups:
            continue
        g = groups[el]
        if len(g["value"]) > 1:
            warnings.warn(f"{path.name}: several {el} columns; using the first", stacklevel=2)
        cols = _pxrf_element(layout, el, g, data, row_units, dc, instrument)
        if cols is None:
            warnings.warn(f"{path.name}: {el} column is mostly not numeric; skipped", stacklevel=2)
            continue
        out.update(cols)

    if not any(k.endswith("_ppm") for k in out):
        raise ValueError(f"{path.name}: no usable element columns found")
    df = pd.DataFrame(out)
    # drop lines with an ID but no element data at all (comments, empty records)
    flags = [c for c in df.columns if c.endswith("_flag")]
    values = [c for c in df.columns if c.endswith("_ppm") and not c.endswith(("_err_ppm", "_lod_ppm"))]
    has_data = df[values].notna().any(axis=1) | (df[flags] != "").any(axis=1)
    return df[has_data].reset_index(drop=True)


def _pxrf_element(
    layout: _Layout, el: str, g: dict[str, list[int]], data: list[tuple[int, list[Any], str]],
    row_units: list[str | None], dc: bool, instrument: str,
) -> dict[str, Any] | None:
    """Value, error, LOD and flag columns for one element, or None if not numeric."""
    hdr = layout.columns
    vcol = g["value"][0]
    ecol = g["err"][0] if g["err"] else None
    lcol = g["lod"][0] if g["lod"] else None
    header_lod = math.nan  # from a 'LOD' row under the header, if any
    if vcol in layout.dl_row:
        k, num, cu = _parse_cell(layout.dl_row[vcol], dc)
        if k in ("num", "lt"):
            header_lod = _to_ppm(abs(num), UNIT_TO_PPM[cu or hdr[vcol].unit or layout.unit_row.get(vcol) or "ppm"])
    vals, errs, lods, flags = [], [], [], []
    n_bad = n_filled = 0
    for (_, row, _), row_unit in zip(data, row_units):
        vunit = hdr[vcol].unit or layout.unit_row.get(vcol) or row_unit or "ppm"
        kind, num, cunit = _parse_cell(row[vcol], dc)
        f = UNIT_TO_PPM[cunit or vunit]
        value, lod, flag = math.nan, math.nan, ""
        if kind not in ("blank", "missing"):
            n_filled += 1
        if kind == "num":
            if num > 0:
                value = _to_ppm(num, f)
            else:
                flag = "<LOD"  # zero or negative concentration = not detected
        elif kind == "lt":
            flag, lod = "<LOD", _to_ppm(num, f)
        elif kind == "lod":
            flag = "<LOD"
        elif kind == "nd":
            flag = "ND"
        elif kind == "bad":
            n_bad += 1
        err = math.nan
        if ecol is not None:
            ek, en, eu = _parse_cell(row[ecol], dc)
            if ek == "num":
                err = _to_ppm(en, UNIT_TO_PPM[eu or hdr[ecol].unit or layout.unit_row.get(ecol) or vunit])
        if lcol is not None and math.isnan(lod):
            lk, ln, lu = _parse_cell(row[lcol], dc)
            if lk in ("num", "lt"):
                lod = _to_ppm(ln, UNIT_TO_PPM[lu or hdr[lcol].unit or layout.unit_row.get(lcol) or vunit])
        if instrument == "niton" and kind == "lod" and lcol is None and not math.isnan(err):
            lod, err = err, math.nan  # Niton puts the detection limit in the error column
        if math.isnan(lod):
            lod = header_lod
        vals.append(value)
        errs.append(err)
        lods.append(lod)
        flags.append(flag)
    if n_filled and n_bad > 0.5 * n_filled:
        return None
    return {
        f"{el}_ppm": np.array(vals, dtype=float),
        f"{el}_err_ppm": np.array(errs, dtype=float),
        f"{el}_lod_ppm": np.array(lods, dtype=float),
        f"{el}_flag": flags,
    }


def aggregate_readings(readings: pd.DataFrame) -> pd.DataFrame:
    """Combine repeat pXRF readings into one row per sample.

    Columns: ``sample_id``, ``n_readings``, ``first_timestamp``,
    ``last_timestamp`` and per element ``{El}_ppm`` (mean of detected readings,
    NaN if none), ``{El}_rsd_pct`` (relative standard deviation of detected
    readings, NaN with fewer than two) and ``{El}_flag`` ('<LOD' when no reading
    detected the element but at least one was censored, else '').
    """
    if "sample_id" not in readings.columns:
        raise ValueError("readings has no 'sample_id' column")
    df = readings[readings["sample_id"].notna()].copy()
    df["sample_id"] = df["sample_id"].map(normalise_sample_id)
    df = df[df["sample_id"] != ""]
    key = df["sample_id"]
    out = key.groupby(key, sort=False).size().rename("n_readings").reset_index()
    ids = out["sample_id"]
    if "timestamp" in df.columns:
        ts = pd.to_datetime(df["timestamp"], errors="coerce")
        first = ts.groupby(key, sort=False).min().reindex(ids).to_numpy()
        last = ts.groupby(key, sort=False).max().reindex(ids).to_numpy()
    else:
        first = last = np.full(len(out), np.datetime64("NaT"))
    out["first_timestamp"] = pd.Series(first, dtype="datetime64[ns]")
    out["last_timestamp"] = pd.Series(last, dtype="datetime64[ns]")
    for el in _ppm_elements(df):
        v = pd.to_numeric(df[f"{el}_ppm"], errors="coerce")
        v = v.where(v > 0)
        g = v.groupby(key, sort=False)
        count = g.count().reindex(ids).to_numpy()
        mean = g.mean().reindex(ids).to_numpy()
        std = g.std(ddof=1).reindex(ids).to_numpy()
        with np.errstate(invalid="ignore", divide="ignore"):
            rsd = np.where(count >= 2, std / mean * 100.0, np.nan)
        if f"{el}_flag" in df.columns:
            censored = df[f"{el}_flag"].fillna("").astype(str).str.strip().isin(["<LOD", "ND"])
            any_censored = censored.groupby(key, sort=False).any().reindex(ids).to_numpy()
        else:
            any_censored = np.ones(len(out), dtype=bool)
        out[f"{el}_ppm"] = mean
        out[f"{el}_rsd_pct"] = rsd
        out[f"{el}_flag"] = np.where((count == 0) & any_censored, "<LOD", "").tolist()
    return out


# ---------------------------------------------------------------------------------
# Laboratory assays
# ---------------------------------------------------------------------------------


def _detect_lab(path: Path, layout: _Layout) -> str:
    """Laboratory name from file name, preamble and headers ('' if unknown)."""
    text = f"{path.name.lower().replace('_', ' ')} {_header_text(layout)}"
    for name, patterns in _LAB_PATTERNS:
        if any(re.search(p, text) for p in patterns):
            return name
    return ""


def _lab_cell(
    kind: str, num: float, cunit: str | None, factor: float, header_dl: float
) -> tuple[float, str, float]:
    """(ppm, flag, dl_ppm) for one parsed lab cell; negative values mean '<|x|'."""
    f = UNIT_TO_PPM[cunit] if cunit else factor
    if kind == "num" and num < 0:
        kind, num = "lt", -num
    if kind == "num":
        return _to_ppm(num, f), "", header_dl
    if kind == "lt":
        return math.nan, "<DL", _to_ppm(num, f)
    if kind in ("lod", "nd"):
        return math.nan, "<DL", header_dl
    if kind == "gt":
        return math.nan, ">UL", header_dl
    return math.nan, "", header_dl


def read_lab_assays(path: str | Path, lab_name: str | None = None) -> pd.DataFrame:
    """Read a laboratory assay certificate (.csv or .xlsx) into one row per sample.

    Columns: ``sample_id``, ``lab`` (``lab_name``, or detected from the file:
    ALS, SGS, Intertek, ... or ''), ``batch`` when the sheet has a batch, job
    or work-order column, then per element ``{El}_ppm``,
    ``{El}_flag`` ('' | '<DL' | '>UL') and ``{El}_dl_ppm``. Handles single-row
    headers ('Cu_ppm', 'Au ppb', 'Fe %', 'Au g/t') and multi-row headers
    (element row, then unit, detection-limit or method rows), preamble lines
    and blank rows. ``<0.5`` and negative values are below detection; ``>10000``
    is over the upper limit. When an element has several columns (e.g. an
    ore-grade over-limit method) the first detected value wins.
    """
    path = Path(path)
    layout = _choose_layout(path, _LAB_ID_NAMES, None, lab=True)
    data = list(_data_rows(layout))
    dc = _uses_decimal_comma(layout)
    lab = lab_name if lab_name is not None else _detect_lab(path, layout)
    hdr = layout.columns

    def unit_of(j: int, fallback: str | None = None) -> str | None:
        return hdr[j].unit or layout.unit_row.get(j) or fallback

    groups = _group_columns(layout)
    no_unit = sorted({el for el, g in groups.items() for j in g["value"] if unit_of(j) is None})
    if no_unit:
        warnings.warn(f"{path.name}: no unit given for {', '.join(no_unit)}; assuming ppm", stacklevel=2)

    out: dict[str, Any] = {"sample_id": [normalise_sample_id(raw) for _, _, raw in data]}
    filled_any = np.zeros(len(data), dtype=bool)
    element_cols: dict[str, Any] = {}
    for el in ELEMENTS:
        if el not in groups:
            continue
        g = groups[el]
        specs = []
        for j in g["value"]:
            f = UNIT_TO_PPM[unit_of(j, "ppm")]
            dl = math.nan
            if j in layout.dl_row:
                k, num, cu = _parse_cell(layout.dl_row[j], dc)
                if k in ("num", "lt"):
                    dl = _to_ppm(abs(num), UNIT_TO_PPM[cu] if cu else f)
            specs.append((j, f, dl))
        dl_col = g["lod"][0] if g["lod"] else None
        vals, flags, dls = [], [], []
        n_bad = n_filled = 0
        for r, (_, row, _) in enumerate(data):
            chosen = None
            for j, f, dl in specs:
                kind, num, cunit = _parse_cell(row[j], dc)
                n_bad += kind == "bad"
                n_filled += kind not in ("blank", "missing")
                if kind not in ("blank", "bad"):  # 'IS' (insufficient sample) keeps the row
                    filled_any[r] = True
                ppm, flag, dlv = _lab_cell(kind, num, cunit, f, dl)
                if not math.isnan(ppm):
                    chosen = (ppm, flag, dlv)
                    break
                if chosen is None and flag:
                    chosen = (ppm, flag, dlv)
            if chosen is None:
                chosen = (math.nan, "", specs[0][2])
            ppm, flag, dlv = chosen
            if dl_col is not None and math.isnan(dlv):
                k, num, cu = _parse_cell(row[dl_col], dc)
                if k in ("num", "lt"):
                    dlv = _to_ppm(abs(num), UNIT_TO_PPM[cu or unit_of(dl_col, unit_of(specs[0][0], "ppm"))])
            vals.append(ppm)
            flags.append(flag)
            dls.append(dlv)
        if n_filled and n_bad > 0.5 * n_filled:
            warnings.warn(f"{path.name}: {el} column is mostly not numeric; skipped", stacklevel=2)
            continue
        element_cols[f"{el}_ppm"] = np.array(vals, dtype=float)
        element_cols[f"{el}_flag"] = flags
        element_cols[f"{el}_dl_ppm"] = np.array(dls, dtype=float)
    if not element_cols:
        raise ValueError(f"{path.name}: no usable element columns found")
    out["lab"] = [lab] * len(data)
    rows = layout.table.rows
    b_col = _find_column(rows, layout.header_row, set(hdr) | {layout.id_col}, _BATCH_NAMES)
    if b_col is not None:  # the batch / job / work order, when the sheet says
        out["batch"] = [_cell_text(row[b_col]).strip() if b_col < len(row) else "" for _, row, _ in data]
    out.update(element_cols)
    df = pd.DataFrame(out)[filled_any].reset_index(drop=True)
    dup = df["sample_id"].duplicated()
    if dup.any():
        warnings.warn(
            f"{path.name}: repeated sample IDs {sorted(set(df.loc[dup, 'sample_id']))[:5]}; "
            "keeping the first row of each",
            stacklevel=2,
        )
        df = df[~dup].reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------------


def _by_sample(df: pd.DataFrame, name: str) -> pd.DataFrame:
    """``df`` indexed by normalised sample_id; ValueError if IDs repeat."""
    if "sample_id" not in df.columns:
        raise ValueError(f"{name} has no 'sample_id' column")
    out = df[df["sample_id"].notna()].copy()
    out["sample_id"] = out["sample_id"].map(normalise_sample_id)
    out = out[out["sample_id"] != ""]
    dup = out["sample_id"].duplicated()
    if dup.any():
        examples = sorted(set(out.loc[dup, "sample_id"]))[:5]
        raise ValueError(
            f"{name} has repeated sample_ids {examples}; aggregate pXRF readings "
            "with aggregate_readings() first"
        )
    return out.set_index("sample_id")


def fit_calibration(
    pxrf_samples: pd.DataFrame, lab: pd.DataFrame, elements: Iterable[str] | None = None,
    min_pairs: int = 8,
) -> dict[str, dict[str, Any]]:
    """Fit log10(lab) = intercept + slope * log10(pxrf) per element.

    Joins on sample_id and uses pairs where both values are detected and > 0.
    Elements with fewer than ``min_pairs`` pairs (or no spread in pXRF values)
    are left out. Returns ``{El: {"slope", "intercept", "r2", "n", "method"}}``.
    """
    if min_pairs < 3:
        raise ValueError("min_pairs must be at least 3")
    px = _by_sample(pxrf_samples, "pxrf_samples")
    lb = _by_sample(lab, "lab")
    common = px.index.intersection(lb.index)
    if elements is None:
        els = [el for el in _ppm_elements(px) if f"{el}_ppm" in lb.columns]
    else:
        els = list(dict.fromkeys(_element_symbol(e) for e in elements))
    calibration: dict[str, dict[str, Any]] = {}
    for el in els:
        col = f"{el}_ppm"
        if col not in px.columns or col not in lb.columns:
            continue
        x = pd.to_numeric(px.loc[common, col], errors="coerce").to_numpy(dtype=float)
        y = pd.to_numeric(lb.loc[common, col], errors="coerce").to_numpy(dtype=float)
        ok = np.isfinite(x) & np.isfinite(y) & (x > 0) & (y > 0)
        n = int(ok.sum())
        if n < min_pairs:
            continue
        lx, ly = np.log10(x[ok]), np.log10(y[ok])
        if np.ptp(lx) == 0:
            continue
        slope, intercept = np.polyfit(lx, ly, 1)
        ss_res = float(np.sum((ly - (intercept + slope * lx)) ** 2))
        ss_tot = float(np.sum((ly - ly.mean()) ** 2))
        calibration[el] = {
            "slope": float(slope),
            "intercept": float(intercept),
            "r2": 1.0 - ss_res / ss_tot if ss_tot > 0 else math.nan,
            "n": n,
            "method": CALIBRATION_METHOD,
        }
    return calibration


def apply_calibration(df: pd.DataFrame, calibration: Mapping[str, Mapping[str, Any]]) -> pd.DataFrame:
    """Copy of ``df`` with ``{El}_cal_ppm`` for each calibrated element present.

    The calibrated value is NaN where the input is NaN or <= 0.
    """
    out = df.copy()
    for name, params in calibration.items():
        el = _element_symbol(name)
        col = f"{el}_ppm"
        if col not in out.columns:
            continue
        try:
            slope, intercept = float(params["slope"]), float(params["intercept"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"calibration for {el} needs numeric 'slope' and 'intercept'") from exc
        x = pd.to_numeric(out[col], errors="coerce").to_numpy(dtype=float)
        good = np.isfinite(x) & (x > 0)
        cal = np.full(x.shape, np.nan)
        cal[good] = 10.0 ** (intercept + slope * np.log10(x[good]))
        name_cal = f"{el}_cal_ppm"
        if name_cal in out.columns:
            out[name_cal] = cal
        else:
            out.insert(out.columns.get_loc(col) + 1, name_cal, cal)
    return out


def _json_number(v: Any) -> Any:
    """JSON-safe scalar: numpy → Python, NaN/inf → None."""
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        f = float(v)
        return f if math.isfinite(f) else None
    return v


def save_calibration(calibration: Mapping[str, Mapping[str, Any]], path: str | Path) -> Path:
    """Write a calibration to JSON (NaN stored as null); returns the path."""
    path = Path(path)
    payload = {
        "format": _CALIBRATION_FORMAT,
        "version": 1,
        "elements": {
            _element_symbol(el): {k: _json_number(v) for k, v in params.items()}
            for el, params in calibration.items()
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return path


def load_calibration(path: str | Path) -> dict[str, dict[str, Any]]:
    """Read a calibration written by :func:`save_calibration` (or a plain {El: {...}} JSON)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and data.get("format") == _CALIBRATION_FORMAT:
        data = data.get("elements", {})
    if not isinstance(data, dict):
        raise ValueError(f"{path}: not a calibration file")
    calibration: dict[str, dict[str, Any]] = {}
    for name, params in data.items():
        el = _element_symbol(name)
        if not isinstance(params, dict) or not all(
            isinstance(params.get(k), (int, float)) for k in ("slope", "intercept")
        ):
            raise ValueError(f"{path}: calibration for {name} needs numeric 'slope' and 'intercept'")
        entry = dict(params)
        entry["slope"] = float(entry["slope"])
        entry["intercept"] = float(entry["intercept"])
        if "r2" in entry:
            entry["r2"] = math.nan if entry["r2"] is None else float(entry["r2"])
        if "n" in entry and entry["n"] is not None:
            entry["n"] = int(entry["n"])
        calibration[el] = entry
    return calibration
