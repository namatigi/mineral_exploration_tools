"""Corrections that turn raw drone magnetometer readings into a grid fit for interpretation and for the model.

Applied in this order (zamex grid-drone --diurnal / --heading / --level / --rtp):

1. **Diurnal**: the Earth's field drifts by tens of nT over a day. A base-station magnetometer left on the ground
   records that drift; it is interpolated to each reading's time and subtracted (less the base station's median,
   so the values stay near the true field).
2. **Heading**: the sensor reads a little differently depending on the direction the aircraft flies (its own
   magnetic signature). Readings are split into flight lines; each line's level is compared with a smooth regional
   field built from all lines, and the median difference per flight direction is removed.
3. **Line levelling**: what is left of each line's level difference (drift the base station missed, height
   changes between sorties) is removed the same way, line by line. This is median levelling against a regional
   field, the simplest form of levelling without tie lines; striping that survives it needs tie lines or
   micro-levelling in the contractor's software.
4. **Reduction to the pole** (on the grid): away from the magnetic poles an anomaly sits off-centre from its
   source, with a low on one side. RTP recalculates the grid as if the field were vertical, so anomalies sit over
   their sources. It needs the field's inclination and declination for the survey area and date (from the NOAA or
   BGS magnetic field calculators). At low inclination (|I| < 20°, near the equator) it becomes unstable; there
   the amplitude part uses 20°, and a warning says so.
"""

from __future__ import annotations

import math
import warnings

import numpy as np
import pandas as pd

from zamex import kernels
from zamex.grid import Grid

TIME_COLUMNS = ("utc_s", "time", "timestamp", "utc", "datetime", "gps_time", "time_s")
HEADING_BIN_DEG = 45.0
RTP_MIN_INCLINATION_DEG = 20.0


def to_seconds(values) -> np.ndarray:
    """Seconds (UTC) from numbers (already seconds) or date-time text."""
    s = pd.Series(values)
    num = pd.to_numeric(s, errors="coerce")
    if num.notna().mean() > 0.9:
        return num.to_numpy(dtype=float)
    t = pd.to_datetime(s, errors="coerce", utc=True)
    return ((t - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()).to_numpy(dtype=float)


def find_column(columns, names=TIME_COLUMNS) -> str | None:
    low = {str(c).lower(): c for c in columns}
    return next((low[n] for n in names if n in low), None)


def read_base_station(path, value_col: str | None = None, time_col: str | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(seconds, nT) from a base-station CSV: a time column and a total-field column (the first numeric column
    that isn't the time, unless ``value_col`` says)."""
    df = pd.read_csv(path)
    tcol = time_col or find_column(df.columns)
    if tcol is None:
        raise ValueError(f"{path}: no time column (looked for {', '.join(TIME_COLUMNS)})")
    if value_col is None:
        numeric = [c for c in df.columns if c != tcol and pd.to_numeric(df[c], errors="coerce").notna().mean() > 0.9]
        if not numeric:
            raise ValueError(f"{path}: no numeric column for the base-station readings")
        value_col = next((c for c in numeric if any(k in str(c).lower() for k in ("mag", "nt", "tmi", "field"))),
                         numeric[0])
    t, v = to_seconds(df[tcol]), pd.to_numeric(df[value_col], errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(t) & np.isfinite(v)
    order = np.argsort(t[ok])
    return t[ok][order], v[ok][order]


def diurnal_correction(t: np.ndarray, base_t: np.ndarray, base_v: np.ndarray) -> np.ndarray:
    """What to subtract from readings at times ``t``: the base station's change from its median. Readings
    outside the base station's record get NaN (they can't be corrected) and are dropped by the caller."""
    corr = np.interp(t, base_t, base_v - np.median(base_v), left=np.nan, right=np.nan)
    return corr


def split_lines(x: np.ndarray, y: np.ndarray, t: np.ndarray | None = None, min_points: int = 10,
                turn_deg: float = 30.0, gap_s: float = 10.0,
                min_length_m: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Flight-line number for each reading (-1 for turns and short pieces) and each line's direction (degrees
    clockwise from north, 0–360). A new piece starts where the direction of travel turns by more than
    ``turn_deg`` from the piece's start, or after a gap of ``gap_s`` seconds. A piece is a line when it has
    ``min_points`` readings, is at least ``min_length_m`` long end to end, and is straight (end to end at least
    90 % of the distance flown); the rest are turns."""
    n = len(x)
    line = np.full(n, -1)
    if n < 2:
        return line, np.zeros(0)
    dx, dy = np.diff(x), np.diff(y)
    step_dir = np.degrees(np.arctan2(dx, dy)) % 360  # direction of travel, clockwise from north
    step_len = np.hypot(dx, dy)
    k = max(1, min_points // 3)  # smooth over a few readings so sensor noise doesn't look like turns
    ux = np.convolve(np.sin(np.radians(step_dir)) * (step_len > 0), np.ones(k), "same")
    uy = np.convolve(np.cos(np.radians(step_dir)) * (step_len > 0), np.ones(k), "same")
    smooth = np.degrees(np.arctan2(ux, uy)) % 360
    starts = [0]
    ref = smooth[0]
    for i in range(1, n - 1):
        turn = abs((smooth[i] - ref + 180) % 360 - 180)
        gap = t is not None and np.isfinite(t[i]) and np.isfinite(t[i - 1]) and t[i] - t[i - 1] > gap_s
        if turn > turn_deg or gap:
            starts.append(i)
            ref = smooth[i]
    starts.append(n)
    directions = []
    path = np.concatenate([[0.0], np.cumsum(step_len)])
    heading = np.append(smooth, smooth[-1])  # per reading
    for a, b in zip(starts[:-1], starts[1:]):
        chord = np.hypot(x[b - 1] - x[a], y[b - 1] - y[a])
        flown = path[b - 1] - path[a]
        if b - a >= min_points and chord > 0 and chord >= min_length_m and chord >= 0.9 * flown:
            d = math.degrees(math.atan2(x[b - 1] - x[a], y[b - 1] - y[a])) % 360
            # trim the ends of the turns on either side: readings heading more than turn_deg / 2 off the line
            straight = np.abs((heading[a:b] - d + 180) % 360 - 180) <= turn_deg / 2
            idx = np.flatnonzero(straight)
            if len(idx) < min_points:
                continue
            directions.append(d)
            line[a + idx[0]:a + idx[-1] + 1] = len(directions) - 1
    return line, np.asarray(directions)


def _regional_at(xs, ys, vs, xq, yq, radius_m: float, cell_m: float) -> np.ndarray:
    """A smooth field from readings (xs, ys, vs), by IDW over ``radius_m``, sampled at (xq, yq)."""
    from zamex.drone import survey_grid

    ax, ay = np.concatenate([xs, xq]), np.concatenate([ys, yq])
    grid = survey_grid(ax, ay, "EPSG:3857", cell_m, pad_m=radius_m)  # the CRS only labels the grid here
    arr = kernels.grid_idw(xs, ys, vs, grid, radius_m)
    rows, cols, inside = grid.rowcol(xq, yq)
    out = np.full(len(xq), np.nan)
    out[inside] = arr[rows[inside], cols[inside]]
    return out


def _offsets_against_others(x, y, v, line, group_of_line: np.ndarray, radius_m: float, cell_m: float) -> np.ndarray:
    """Each line's median difference from a regional field built only from lines of *other* groups, so a line
    never levels against itself."""
    off = np.zeros(len(group_of_line))
    for g in np.unique(group_of_line):
        mine = group_of_line[line] == g
        if mine.all() or not mine.any():
            continue
        reg = _regional_at(x[~mine], y[~mine], v[~mine], x[mine], y[mine], radius_m, cell_m)
        resid = v[mine] - reg
        for k in np.flatnonzero(group_of_line == g):
            r = resid[line[mine] == k]
            off[k] = float(np.nanmedian(r)) if np.isfinite(r).any() else 0.0
    return off


def heading_bins(directions: np.ndarray) -> np.ndarray:
    """Flight directions in 45° bins (0 = north-bound, 1 = north-east-bound, ...)."""
    return (np.round(directions / HEADING_BIN_DEG).astype(int)) % int(360 / HEADING_BIN_DEG)


def heading_offsets(x, y, v, line, directions, radius_m: float, cell_m: float) -> dict[int, float]:
    """The level of each flight direction (45° bin) relative to the others. A bin's lines are compared with the
    lines flown in other directions: that difference is h_b − mean(other h), which is h_b × B / (B − 1) when the
    B directions' errors add to zero."""
    bins = heading_bins(directions)
    present = np.unique(bins)
    if len(present) < 2:
        return {int(b): 0.0 for b in present}
    off = _offsets_against_others(x, y, v, line, bins, radius_m, cell_m)
    scale = (len(present) - 1) / len(present)
    return {int(b): float(np.median(off[bins == b])) * scale for b in present}


def line_offsets(x, y, v, line, directions, radius_m: float, cell_m: float, iterations: int = 3) -> np.ndarray:
    """Each line's level difference from its neighbours. Lines are numbered across the survey and split into
    alternate sets; each set is levelled against the other in turn (so the corrections converge rather than
    swap back and forth), and the total keeps the survey's overall level."""
    n_lines = len(directions)
    if n_lines < 3:
        return np.zeros(n_lines)
    mean_dir = math.radians(float(np.degrees(np.arctan2(np.sin(np.radians(2 * directions)).mean(),
                                                        np.cos(np.radians(2 * directions)).mean())) / 2))
    across = np.array([np.mean(x[line == k]) * math.cos(mean_dir) - np.mean(y[line == k]) * math.sin(mean_dir)
                       for k in range(n_lines)])  # position across the lines
    group = np.zeros(n_lines, dtype=int)
    group[np.argsort(across)[1::2]] = 1
    total = np.zeros(n_lines)
    work = v.astype(float).copy()
    for _ in range(iterations):
        for g in (0, 1):
            sub = np.where(group == g, 0, 1)  # this set (0) against the other (1)
            off = _offsets_against_others(x, y, work, line, sub, radius_m, cell_m)
            off[group != g] = 0.0
            total += off
            work -= off[line]
    return total - np.median(total)


def correct_readings(x, y, v, t=None, base: tuple[np.ndarray, np.ndarray] | None = None, heading: bool = True,
                     level: bool = True, line_spacing_m: float = 50.0) -> tuple[np.ndarray, np.ndarray, dict]:
    """Corrected values, a mask of the readings kept, and what was done. Turns and pieces too short to be lines
    are dropped once lines are needed (heading or levelling)."""
    x, y, v = (np.asarray(a, dtype=float) for a in (x, y, v))
    keep = np.isfinite(v)
    out = v.copy()
    report: dict = {"readings": int(len(v))}
    if base is not None:
        if t is None:
            raise ValueError("the diurnal correction needs a time column in the survey file")
        corr = diurnal_correction(np.asarray(t, float), *base)
        outside = ~np.isfinite(corr)
        report["diurnal"] = {"range_nT": round(float(np.nanmax(corr) - np.nanmin(corr)), 2) if (~outside).any()
                             else None, "dropped_outside_base_record": int((outside & keep).sum())}
        keep &= ~outside
        out = np.where(keep, out - np.nan_to_num(corr), out)
    if heading or level:
        line, dirs = split_lines(x, y, None if t is None else np.asarray(t, float),
                                 min_length_m=3 * line_spacing_m)
        on = keep & (line >= 0)
        report["lines"] = int(len(dirs))
        report["dropped_turns"] = int((keep & (line < 0)).sum())
        keep = on
        if len(dirs) < 3:
            warnings.warn("fewer than 3 flight lines found: heading and levelling corrections skipped", stacklevel=2)
            report["lines_note"] = "fewer than 3 flight lines: not corrected"
        else:
            radius, cell = 2.5 * line_spacing_m, max(line_spacing_m / 4, 1.0)
            if heading:
                per_bin = heading_offsets(x[on], y[on], out[on], line[on], dirs, radius, cell)
                shift = np.array([per_bin[int(b)] for b in heading_bins(dirs)])
                out[on] -= shift[line[on]]
                report["heading_nT"] = {f"{int(b * HEADING_BIN_DEG)}°": round(s, 2) for b, s in per_bin.items()}
            if level:
                offs = line_offsets(x[on], y[on], out[on], line[on], dirs, radius, cell)
                out[on] -= offs[line[on]]
                report["levelling_nT"] = {"median_abs": round(float(np.median(np.abs(offs))), 2),
                                          "max_abs": round(float(np.max(np.abs(offs))), 2)}
    report["kept"] = int(keep.sum())
    return out, keep, report


def reduce_to_pole(arr: np.ndarray, cell_m: float, inclination_deg: float, declination_deg: float) -> np.ndarray:
    """Reduction to the pole of a gridded total-magnetic-intensity map (north up), assuming the magnetisation is
    along the present field (induced). Gaps are filled for the transform and put back afterwards."""
    from scipy import ndimage

    a = np.asarray(arr, dtype=float)
    gaps = ~np.isfinite(a)
    if gaps.all():
        return a.copy()
    filled = a.copy()
    if gaps.any():  # nearest value, so the transform sees no hard edges
        idx = ndimage.distance_transform_edt(gaps, return_distances=False, return_indices=True)
        filled = a[tuple(idx)]
    mean = filled.mean()
    filled = filled - mean
    pr, pc = a.shape[0] // 2, a.shape[1] // 2  # mirror padding against edge ringing
    padded = np.pad(filled, ((pr, pr), (pc, pc)), mode="reflect")
    ky = np.fft.fftfreq(padded.shape[0], d=cell_m) * 2 * np.pi
    kx = np.fft.fftfreq(padded.shape[1], d=cell_m) * 2 * np.pi
    KX, KY = np.meshgrid(kx, -ky)  # rows run southwards, so north is -row
    k = np.hypot(KX, KY)
    inc, dec = math.radians(inclination_deg), math.radians(declination_deg)
    if abs(inclination_deg) < RTP_MIN_INCLINATION_DEG:
        warnings.warn(f"inclination {inclination_deg:g}° is low: reduction to the pole is unstable there; the "
                      f"amplitude correction uses {RTP_MIN_INCLINATION_DEG:g}°", stacklevel=2)
    amp_inc = math.copysign(max(abs(inclination_deg), RTP_MIN_INCLINATION_DEG), inclination_deg or 1.0)
    l, m = math.cos(inc) * math.sin(dec), math.cos(inc) * math.cos(dec)  # east and north direction cosines
    n_amp = math.sin(math.radians(amp_inc))
    with np.errstate(invalid="ignore", divide="ignore"):
        theta = n_amp + 1j * (l * KX + m * KY) / k
        op = 1.0 / theta ** 2
    op[k == 0] = 1.0
    out = np.real(np.fft.ifft2(np.fft.fft2(padded) * op))[pr:pr + a.shape[0], pc:pc + a.shape[1]] + mean
    out[gaps] = np.nan
    return out


def rtp_grid(grid: Grid, arr: np.ndarray, inclination_deg: float, declination_deg: float) -> np.ndarray:
    return reduce_to_pole(arr, grid.res, inclination_deg, declination_deg)
