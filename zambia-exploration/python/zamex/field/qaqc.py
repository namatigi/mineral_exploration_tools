"""QA/QC of geochemical results: certified reference materials, blanks, duplicates.

Every check takes a results table with ``sample_id`` and ``{El}_ppm`` columns
(lab assays from :func:`zamex.field.geochem.read_lab_assays`, or pXRF readings
and sample means from :mod:`zamex.field.geochem`) and returns one row per
sample and element with a ``passed`` column, so the tables can be summarised
and written to one Excel report.
"""

from __future__ import annotations

import math
import re
import warnings
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .geochem import ELEMENTS, _element_symbol, _ppm_elements, _unit_factor
from .ids import normalise_sample_id

__all__ = [
    "read_crm_values",
    "crm_check",
    "blank_check",
    "duplicate_check",
    "qaqc_summary",
    "write_qaqc_report",
]

CRM_COLUMNS = ["sample_id", "crm", "element", "measured_ppm", "certified_ppm", "recovery_pct", "passed"]
BLANK_COLUMNS = ["sample_id", "element", "measured_ppm", "limit_ppm", "passed"]
DUPLICATE_COLUMNS = [
    "original_id", "duplicate_id", "element", "original_ppm", "duplicate_ppm", "hard_pct", "passed",
]

_FAIL_FILL = "FFC7CE"  # light red, Excel's 'bad' style
_HEADER_FILL = "DDEBF7"


def _crm_key(name: Any) -> str:
    """CRM name for matching: upper case, no spaces, dashes or underscores."""
    return re.sub(r"[\s\-_]", "", str(name)).upper()


def _results_ids(results: pd.DataFrame) -> pd.Series:
    """Normalised sample IDs of a results table ('' where missing)."""
    if "sample_id" not in results.columns:
        raise ValueError("results has no 'sample_id' column")
    ids = results["sample_id"]
    return ids.where(ids.notna(), "").map(lambda v: normalise_sample_id(v) if v != "" else "")


def _numeric(results: pd.DataFrame, col: str) -> np.ndarray:
    """Column as a float array (non-numbers become NaN)."""
    return pd.to_numeric(results[col], errors="coerce").to_numpy(dtype=float)


def _frame(rows: list[dict[str, Any]], columns: list[str]) -> pd.DataFrame:
    """DataFrame with fixed columns, and a bool ``passed`` column even when empty."""
    df = pd.DataFrame(rows, columns=columns)
    df["passed"] = df["passed"].astype(bool)
    return df


def read_crm_values(path: str | Path) -> dict[str, dict[str, float]]:
    """Read certified values from a CSV with columns crm, element, value, unit.

    Units may be ppm, ppb, pct, % or g/t (a missing unit column means ppm).
    Returns ``{crm: {El: certified_ppm}}``.
    """
    path = Path(path)
    table = pd.read_csv(path, dtype=str, keep_default_na=False, skipinitialspace=True)
    table.columns = [str(c).strip().lower() for c in table.columns]
    missing = {"crm", "element", "value"} - set(table.columns)
    if missing:
        raise ValueError(f"{path.name}: missing column(s) {sorted(missing)}; need crm, element, value, unit")
    certified: dict[str, dict[str, float]] = {}
    for n, row in enumerate(table.to_dict("records"), start=2):
        crm = str(row["crm"]).strip()
        if not crm and not str(row["element"]).strip():
            continue  # blank line
        if not crm:
            raise ValueError(f"{path.name} line {n}: no CRM name")
        try:
            el = _element_symbol(row["element"])
            value = float(str(row["value"]).strip())
            factor = _unit_factor(str(row.get("unit", "")).strip() or "ppm")
        except ValueError as exc:
            raise ValueError(f"{path.name} line {n}: {exc}") from exc
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{path.name} line {n}: certified value must be a number >= 0")
        certified.setdefault(crm, {})[el] = value * factor
    return certified


def _censoring_limits(results: pd.DataFrame, el: str) -> np.ndarray:
    """Detection limit per row from ``{El}_dl_ppm`` (lab) or ``{El}_lod_ppm`` (pXRF)."""
    limits = np.full(len(results), np.nan)
    for col in (f"{el}_dl_ppm", f"{el}_lod_ppm"):
        if col in results.columns:
            limits = np.where(np.isnan(limits), _numeric(results, col), limits)
    return limits


def crm_check(
    results: pd.DataFrame, crm_of_sample: Mapping[str, str],
    certified: Mapping[str, Mapping[str, float]], tolerance_pct: float = 20.0,
) -> pd.DataFrame:
    """Recovery of certified reference materials.

    ``crm_of_sample`` maps sample_id → CRM name (matched to ``certified``
    ignoring case, spaces and dashes). A result passes when its recovery
    (measured / certified × 100) is within ±``tolerance_pct`` of 100 %. A
    below-detection result passes only if the certified value is itself at or
    below the recorded detection limit. Columns: sample_id, crm, element,
    measured_ppm, certified_ppm, recovery_pct, passed.
    """
    if tolerance_pct < 0:
        raise ValueError("tolerance_pct must be >= 0")
    ids = _results_ids(results)
    table = results.reset_index(drop=True)
    by_key = {_crm_key(name): (name, values) for name, values in certified.items()}
    mapping = {normalise_sample_id(s): c for s, c in crm_of_sample.items()}
    unknown = sorted({str(c) for c in mapping.values() if _crm_key(c) not in by_key})
    if unknown:
        raise ValueError(f"no certified values for CRM(s) {unknown}; known: {sorted(certified)}")
    measured_by_el = {el: _numeric(table, f"{el}_ppm") for el in _ppm_elements(table)}
    limits_by_el: dict[str, np.ndarray] = {}
    rows: list[dict[str, Any]] = []
    for i, sid in enumerate(ids):
        if sid not in mapping:
            continue
        name, values = by_key[_crm_key(mapping[sid])]
        cert_ppm = {_element_symbol(el): float(v) for el, v in values.items()}
        for el in ELEMENTS:
            if el not in cert_ppm or el not in measured_by_el:
                continue
            cert = cert_ppm[el]
            measured = float(measured_by_el[el][i])
            if math.isnan(measured):
                recovery = math.nan
                if el not in limits_by_el:
                    limits_by_el[el] = _censoring_limits(table, el)
                limit = float(limits_by_el[el][i])
                passed = not math.isnan(limit) and cert <= limit
            else:
                recovery = measured / cert * 100.0 if cert > 0 else math.nan
                passed = not math.isnan(recovery) and abs(recovery - 100.0) <= tolerance_pct + 1e-9
            rows.append({
                "sample_id": sid, "crm": name, "element": el, "measured_ppm": measured,
                "certified_ppm": cert, "recovery_pct": recovery, "passed": bool(passed),
            })
    return _frame(rows, CRM_COLUMNS)


CRM_BATCH_COLUMNS = ["crm", "element", "batch", "date", "n", "mean_recovery_pct", "status", "note"]


def crm_by_batch(
    crm: pd.DataFrame, batch_of: Mapping[str, str], order: Sequence[str] | None = None,
    date_of: Mapping[str, str] | None = None, tolerance_pct: float = 20.0, warn_pct: float = 10.0,
    trend_run: int = 5,
) -> pd.DataFrame:
    """CRM recovery batch by batch, so that a lab or an instrument drifting off its certified values is caught
    while the season is still on, not when every sample has been assayed.

    ``crm`` is a :func:`crm_check` table; ``batch_of`` maps sample_id → batch (a lab job, or a pXRF day);
    ``order`` lists the batches in the order they were analysed (default: first appearance). Each batch's mean
    recovery per CRM and element is checked against three rules, adapted from laboratory control charts
    (Westgard rules) with ±``warn_pct`` playing the part of 2 standard deviations:

    * ``outside``: the batch mean is beyond ±``tolerance_pct`` (the per-sample limit);
    * ``drift``: two batches in a row more than ±``warn_pct`` off, on the same side;
    * ``trend``: ``trend_run`` batches in a row, each higher than the last (or each lower).

    Every CRM can pass the per-sample check while the batches creep steadily one way; the last two rules catch
    that. Columns: crm, element, batch, date, n, mean_recovery_pct, status (ok / drift / trend / outside), note.
    """
    if crm is None or crm.empty:
        return pd.DataFrame(columns=CRM_BATCH_COLUMNS)
    t = crm.dropna(subset=["recovery_pct"]).copy()
    ids = {normalise_sample_id(s): b for s, b in batch_of.items()}
    t["batch"] = [ids.get(normalise_sample_id(s), "") for s in t["sample_id"]]
    t = t[t["batch"].astype(str) != ""]
    if t.empty:
        return pd.DataFrame(columns=CRM_BATCH_COLUMNS)
    seq = [b for b in (order or list(dict.fromkeys(t["batch"]))) if b in set(t["batch"])]
    rank = {b: i for i, b in enumerate(seq)}
    rows: list[dict[str, Any]] = []
    for (name, el), g in t.groupby(["crm", "element"], sort=False):
        means = g.groupby("batch")["recovery_pct"].agg(["mean", "size"])
        series = sorted(means.index, key=lambda b: rank.get(b, len(rank)))
        devs: list[float] = []
        for b in series:
            m, n = float(means.loc[b, "mean"]), int(means.loc[b, "size"])
            dev = m - 100.0
            devs.append(dev)
            status, note = "ok", ""
            if abs(dev) > tolerance_pct:
                status, note = "outside", f"mean recovery {m:.0f} %: outside ±{tolerance_pct:g} %"
            elif len(devs) >= 2 and abs(dev) > warn_pct and abs(devs[-2]) > warn_pct and dev * devs[-2] > 0:
                way = "high" if dev > 0 else "low"
                status, note = "drift", f"2 batches in a row more than {warn_pct:g} % {way}"
            elif len(devs) >= trend_run:
                last = np.diff(devs[-trend_run:])
                if (last > 0).all() or (last < 0).all():
                    way = "higher" if last[0] > 0 else "lower"
                    status, note = "trend", f"{trend_run} batches in a row, each {way} than the last"
            rows.append({"crm": name, "element": el, "batch": b, "date": (date_of or {}).get(b, ""), "n": n,
                         "mean_recovery_pct": round(m, 1), "status": status, "note": note})
    return pd.DataFrame(rows, columns=CRM_BATCH_COLUMNS)


def batch_alerts(tables: Mapping[str, pd.DataFrame]) -> list[dict[str, Any]]:
    """Every batch that broke a rule, as {source, crm, element, batch, status, mean_recovery_pct, note}."""
    out = []
    for source, table in tables.items():
        if table is None or table.empty:
            continue
        for row in table[table["status"] != "ok"].to_dict("records"):
            out.append({"source": source, **{k: row[k] for k in ("crm", "element", "batch", "status",
                                                                  "mean_recovery_pct", "note")}})
    return out


def series_status(tables: Mapping[str, pd.DataFrame]) -> list[dict[str, Any]]:
    """One line per source, CRM and element: how many batches broke a rule, and the latest one that did."""
    out = []
    for source, table in tables.items():
        if table is None or table.empty:
            continue
        for (name, el), g in table.groupby(["crm", "element"], sort=False):
            bad = g[g["status"] != "ok"]
            last = bad.iloc[-1] if len(bad) else None
            out.append({"source": source, "crm": name, "element": el, "batches": int(len(g)),
                        "flagged": int(len(bad)), "status": "ok" if last is None else str(last["status"]),
                        "latest": None if last is None else {k: last[k] for k in ("batch", "mean_recovery_pct",
                                                                                   "note")}})
    return out


def crm_control_chart(path: str | Path, tables: Mapping[str, pd.DataFrame], tolerance_pct: float = 20.0,
                      warn_pct: float = 10.0) -> Path | None:
    """One small chart per source, CRM and element: mean recovery per batch against the ±warn and ±tolerance
    lines, batches that broke a rule in red. Nothing is written when no source has two batches."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    series = [(source, key, g) for source, t in tables.items() if t is not None and not t.empty
              for key, g in t.groupby(["crm", "element"], sort=False) if len(g) >= 2]
    if not series:
        return None
    ncol = min(3, len(series))
    nrow = -(-len(series) // ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(4.6 * ncol, 2.9 * nrow), squeeze=False)
    for ax, (source, (name, el), g) in zip(axes.ravel(), series):
        x = np.arange(len(g))
        y = g["mean_recovery_pct"].to_numpy(dtype=float)
        ax.axhspan(100 - warn_pct, 100 + warn_pct, color="#ecfdf5", zorder=0)
        for level, style in ((100, ("#9ca3af", "-")), (100 + warn_pct, ("#d97706", "--")),
                             (100 - warn_pct, ("#d97706", "--")), (100 + tolerance_pct, ("#dc2626", "-")),
                             (100 - tolerance_pct, ("#dc2626", "-"))):
            ax.axhline(level, color=style[0], linestyle=style[1], linewidth=0.8, zorder=1)
        ax.plot(x, y, color="#44403c", linewidth=1.2, zorder=2)
        bad = (g["status"] != "ok").to_numpy()
        ax.scatter(x[~bad], y[~bad], s=22, color="#16a34a", zorder=3)
        ax.scatter(x[bad], y[bad], s=30, color="#dc2626", zorder=4)
        step = max(1, -(-len(x) // 10))  # at most about 10 labels
        ax.set_xticks(x[::step])
        ax.set_xticklabels([str(b)[-10:] for b in g["batch"].iloc[::step]], rotation=40, ha="right", fontsize=6.5)
        lo = min(100 - tolerance_pct - 4, float(np.nanmin(y)) - 3)
        hi = max(100 + tolerance_pct + 4, float(np.nanmax(y)) + 3)
        ax.set_ylim(lo, hi)
        ax.set_ylabel("recovery %", fontsize=7)
        ax.tick_params(axis="y", labelsize=7)
        ax.set_title(f"{source.replace('_', ' ')} · {name} · {el}", fontsize=8.5)
    for ax in axes.ravel()[len(series):]:
        ax.axis("off")
    fig.suptitle(f"CRM recovery batch by batch (green band ±{warn_pct:g} %, red lines ±{tolerance_pct:g} %)",
                 fontsize=10)
    fig.tight_layout()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def blank_check(
    results: pd.DataFrame, blank_ids: Iterable[str], limits: Mapping[str, float]
) -> pd.DataFrame:
    """Contamination check on blanks.

    ``limits`` maps element → maximum acceptable ppm. Below-detection (NaN)
    results pass. Columns: sample_id, element, measured_ppm, limit_ppm, passed.
    """
    ids = _results_ids(results)
    table = results.reset_index(drop=True)
    blanks = {normalise_sample_id(b) for b in blank_ids}
    lim = {_element_symbol(el): float(v) for el, v in limits.items()}
    cols = {el: _numeric(table, f"{el}_ppm") for el in ELEMENTS if el in lim and f"{el}_ppm" in table.columns}
    rows: list[dict[str, Any]] = []
    for i, sid in enumerate(ids):
        if sid not in blanks:
            continue
        for el, values in cols.items():
            measured = float(values[i])
            rows.append({
                "sample_id": sid, "element": el, "measured_ppm": measured, "limit_ppm": lim[el],
                "passed": bool(math.isnan(measured) or measured <= lim[el]),
            })
    return _frame(rows, BLANK_COLUMNS)


def _pair_list(pairs: Any) -> list[tuple[str, str]]:
    """(original_id, duplicate_id) pairs from a list of 2-tuples or a DataFrame.

    A DataFrame may have columns original_id/duplicate_id, or sample_id plus
    duplicate_of as in field records (the sample is the duplicate).
    """
    if isinstance(pairs, pd.DataFrame):
        cols = set(pairs.columns)
        if {"original_id", "duplicate_id"} <= cols:
            raw = zip(pairs["original_id"], pairs["duplicate_id"])
        elif {"sample_id", "duplicate_of"} <= cols:
            sub = pairs[pairs["duplicate_of"].notna() & (pairs["duplicate_of"].astype(str).str.strip() != "")]
            raw = zip(sub["duplicate_of"], sub["sample_id"])
        else:
            raise ValueError("pairs DataFrame needs original_id/duplicate_id or sample_id/duplicate_of columns")
    elif isinstance(pairs, Mapping) or isinstance(pairs, (str, bytes)):
        raise TypeError("pairs must be a sequence of (original_id, duplicate_id) or a DataFrame")
    else:
        raw = pairs
    out = []
    for p in raw:
        a, b = p
        out.append((normalise_sample_id(a), normalise_sample_id(b)))
    return out


def duplicate_check(
    results: pd.DataFrame, pairs: Any, elements: Iterable[str] | None = None,
    max_hard_pct: float = 20.0,
) -> pd.DataFrame:
    """Precision of duplicate pairs by half absolute relative difference.

    HARD = |a − b| / (a + b) × 100; a pair passes when HARD <= ``max_hard_pct``.
    Pairs where either value is missing (or both are zero) are skipped; if a
    sample appears in several rows its values are averaged. Columns:
    original_id, duplicate_id, element, original_ppm, duplicate_ppm, hard_pct, passed.
    """
    ids = _results_ids(results)
    table = results.reset_index(drop=True)
    els = _ppm_elements(table) if elements is None else [_element_symbol(e) for e in elements]
    els = [el for el in els if f"{el}_ppm" in table.columns]
    values = pd.DataFrame({el: _numeric(table, f"{el}_ppm") for el in els}, index=ids.to_numpy())
    values = values.groupby(level=0, sort=False).mean()
    pair_list = _pair_list(pairs)
    missing = sorted({s for p in pair_list for s in p if s not in values.index})
    if missing:
        warnings.warn(f"duplicate_check: no results for {missing[:10]}", stacklevel=2)
    rows: list[dict[str, Any]] = []
    for orig, dup in pair_list:
        if orig not in values.index or dup not in values.index:
            continue
        for el in els:
            a, b = float(values.at[orig, el]), float(values.at[dup, el])
            if math.isnan(a) or math.isnan(b) or a + b <= 0:
                continue
            hard = abs(a - b) / (a + b) * 100.0
            rows.append({
                "original_id": orig, "duplicate_id": dup, "element": el, "original_ppm": a,
                "duplicate_ppm": b, "hard_pct": hard, "passed": bool(hard <= max_hard_pct + 1e-9),
            })
    return _frame(rows, DUPLICATE_COLUMNS)


def _counts(passed: pd.Series) -> dict[str, Any]:
    """n_checks, n_passed, n_failed and pass_rate_pct (None when nothing checked)."""
    n = int(len(passed))
    ok = int(passed.astype(bool).sum())
    return {
        "n_checks": n, "n_passed": ok, "n_failed": n - ok,
        "pass_rate_pct": round(100.0 * ok / n, 2) if n else None,
    }


def _summarise(table: pd.DataFrame, extra_groups: tuple[str, ...] = ()) -> dict[str, Any]:
    """Counts and pass rates overall and by element (and other columns)."""
    if "passed" not in table.columns:
        raise ValueError("table has no 'passed' column")
    summary = _counts(table["passed"])
    for col in ("element", *extra_groups):
        if col in table.columns:
            summary[f"by_{col}"] = {str(k): _counts(g["passed"]) for k, g in table.groupby(col, sort=False)}
    return summary


def qaqc_summary(
    crm: pd.DataFrame | None = None, blanks: pd.DataFrame | None = None,
    duplicates: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Counts and pass rates per check.

    Returns ``{"crm": {...}, "blanks": {...}, "duplicates": {...}}`` for the
    tables given; each has n_checks, n_passed, n_failed, pass_rate_pct and
    by_element (plus by_crm for CRMs).
    """
    out: dict[str, Any] = {}
    if crm is not None:
        out["crm"] = _summarise(crm, ("crm",))
    if blanks is not None:
        out["blanks"] = _summarise(blanks)
    if duplicates is not None:
        out["duplicates"] = _summarise(duplicates)
    return out


def _sheet_name(name: str, taken: set[str]) -> str:
    """Valid, unique Excel sheet name (<= 31 chars, no []:*?/\\)."""
    base = re.sub(r"[\[\]:*?/\\]", "_", str(name)).strip("'") or "sheet"
    base = base[:31]
    candidate, n = base, 2
    while candidate.lower() in taken:
        suffix = f"_{n}"
        candidate = base[: 31 - len(suffix)] + suffix
        n += 1
    taken.add(candidate.lower())
    return candidate


def _style_sheet(ws: Any, df: pd.DataFrame, startrow: int = 0, failed: list[bool] | None = None) -> None:
    """Bold header, freeze it, set column widths and shade failed rows.

    ``failed`` marks rows to shade; by default the rows where ``passed`` is False.
    """
    from openpyxl.styles import Font, PatternFill

    header_fill = PatternFill("solid", fgColor=_HEADER_FILL)
    for cell in ws[startrow + 1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
    if startrow == 0:
        ws.freeze_panes = "A2"
    for k, col in enumerate(df.columns, start=1):
        sample = [str(v) for v in df[col].head(200).tolist()]
        width = min(40, max([len(str(col)), *map(len, sample)]) + 2)
        letter = ws.cell(row=1, column=k).column_letter
        ws.column_dimensions[letter].width = max(ws.column_dimensions[letter].width or 0, width)
    if failed is None and "passed" in df.columns:
        failed = [not bool(ok) for ok in df["passed"].tolist()]
    if failed is None and "status" in df.columns:  # batch tables: a batch that broke a rule
        failed = [str(s) != "ok" for s in df["status"].tolist()]
    fill = PatternFill("solid", fgColor=_FAIL_FILL)
    for r, bad in enumerate(failed or [], start=startrow + 2):
        if bad:
            for cell in ws[r][: len(df.columns)]:
                cell.fill = fill


def write_qaqc_report(path: str | Path, **tables: pd.DataFrame | None) -> Path:
    """Write QA/QC tables to an Excel workbook; returns the path.

    One sheet per non-empty table (named by its keyword, e.g. ``crm=``,
    ``blanks=``, ``duplicates=``) plus a first "summary" sheet with counts and
    pass rates for every table that has a ``passed`` column and a list of sheets.
    Failed rows are shaded red.
    """
    if "summary" in tables:
        raise ValueError("'summary' is reserved for the summary sheet")
    for name, table in tables.items():
        if table is not None and not isinstance(table, pd.DataFrame):
            raise TypeError(f"{name} must be a pandas DataFrame, not {type(table).__name__}")
    present = {name: t for name, t in tables.items() if t is not None and not t.empty}

    counts = ["n_checks", "n_passed", "n_failed", "pass_rate_pct"]
    checks = []
    for name, table in present.items():
        if "passed" not in table.columns:
            continue
        s = _summarise(table)
        checks.append({"check": name, "element": "ALL", **{k: s[k] for k in counts}})
        for el, c in s.get("by_element", {}).items():
            checks.append({"check": name, "element": el, **c})
    checks_df = pd.DataFrame(checks, columns=["check", "element", *counts])

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    taken = {"summary"}
    sheets = {name: _sheet_name(name, taken) for name in present}
    sheets_df = pd.DataFrame(
        {"sheet": list(sheets.values()), "rows": [len(t) for t in present.values()]}, columns=["sheet", "rows"]
    )
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        checks_df.to_excel(writer, sheet_name="summary", index=False)
        sheets_row = len(checks_df) + 3
        sheets_df.to_excel(writer, sheet_name="summary", index=False, startrow=sheets_row)
        ws = writer.sheets["summary"]
        _style_sheet(ws, checks_df, failed=[bool(n) for n in checks_df["n_failed"]])
        _style_sheet(ws, sheets_df, startrow=sheets_row)
        for name, table in present.items():
            table.to_excel(writer, sheet_name=sheets[name], index=False)
            _style_sheet(writer.sheets[sheets[name]], table)
    return path
