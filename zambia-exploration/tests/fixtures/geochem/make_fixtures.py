"""Regenerate the synthetic geochemistry fixtures in this folder.

    .venv/bin/python tests/fixtures/geochem/make_fixtures.py

All content is invented: sample IDs, values, CRM names and certificate
numbers. The pXRF and lab values follow known calibrations,
log10(lab) = intercept + slope * log10(pxrf), so tests can check that
``fit_calibration`` recovers them:

    Cu: slope 0.93, intercept 0.12
    Zn: slope 1.05, intercept -0.08
    Fe: slope 1.00, intercept 0.04
"""

from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

import numpy as np
import openpyxl

from zamex.field.ids import make_sample_id

HERE = Path(__file__).resolve().parent
rng = np.random.default_rng(20240613)

CAL = {"Cu": (0.93, 0.12), "Zn": (1.05, -0.08), "Fe": (1.00, 0.04)}

ROUTINE = [make_sample_id(n) for n in range(1270, 1294)]  # 24 routine soils
CRM_A, CRM_B = make_sample_id(1294), make_sample_id(1295)
BLANK_1, BLANK_2 = make_sample_id(1296), make_sample_id(1297)
DUP_1, DUP_2 = make_sample_id(1298), make_sample_id(1299)  # duplicates of ROUTINE[2], ROUTINE[10]

# "true" pXRF-scale concentrations, ppm
cu = np.exp(rng.uniform(np.log(15), np.log(3000), len(ROUTINE)))
zn = np.exp(rng.uniform(np.log(20), np.log(900), len(ROUTINE)))
fe = rng.uniform(2.0, 8.0, len(ROUTINE)) * 1e4
cu[0], zn[0], fe[0] = 150.5, 89.13333, 41100.0
cu[5] = 16000.0  # malachite-stained soil: over the ME-MS61 upper limit in the lab
pb_detected = {1: 23.5, 4: 41.0, 7: 18.2, 12: 64.9, 20: 31.3}  # pXRF Pb (others <LOD)
as_detected = {4: 22.0, 9: 35.5, 12: 19.4, 17: 27.1}

samples = {sid: {"Cu": cu[i], "Zn": zn[i], "Fe": fe[i]} for i, sid in enumerate(ROUTINE)}
samples[DUP_1] = {"Cu": cu[2] * 1.04, "Zn": zn[2] * 0.98, "Fe": fe[2] * 1.01}
samples[DUP_2] = {"Cu": cu[10] * 1.75, "Zn": zn[10] * 1.08, "Fe": fe[10] * 0.97}


def lab_value(el: str, px: float) -> float:
    """Lab concentration (ppm) from the 'true' pXRF value, with 2 % noise."""
    slope, intercept = CAL[el]
    return 10 ** (intercept + slope * np.log10(px)) * (1 + rng.normal(0, 0.02))


def write_csv(name: str, rows: list[list[object]], encoding: str = "utf-8", delimiter: str = ",") -> None:
    with open(HERE / name, "w", newline="", encoding=encoding) as fh:
        csv.writer(fh, delimiter=delimiter, lineterminator="\r\n").writerows(rows)


def vanta() -> None:
    """Vanta-like export: element + '+/-' columns, '<LOD' cells, Fe in %."""
    header = ["Reading #", "Instrument", "Date", "Time", "Method Name", "Elapsed Time Total (s)",
              "Units", "Info", "Cu", "Cu +/-", "Zn", "Zn +/-", "Pb", "Pb +/-", "As", "As +/-",
              "Au", "Au +/-", "Fe %", "Fe % +/-"]
    rows = [header]
    t = dt.datetime(2024, 6, 13, 8, 2, 0)
    rows.append([1, "Vanta M (demo unit)", t.date().isoformat(), t.strftime("%H:%M:%S"), "Cal Check",
                 30, "ppm", "", "", "", "", "", "", "", "", "", "", "", "", ""])
    reading = 2
    pinned = {  # first sample: fixed values the tests check exactly
        "Cu": [152.4, 148.9, 150.2], "Zn": [88.1, 90.3, 89.0], "Fe": [4.112, 4.087, 4.131],
        "Pb": ["<LOD", "12.1", "<LOD 7.9"],
    }
    for s, sid in enumerate([*ROUTINE, DUP_1, DUP_2]):
        n_read = 3 if s % 3 == 0 else 2
        styles = [sid, sid.lower(), f"{sid[:2]}-{sid[2:-1]}-{sid[-1]}"]  # how people type IDs
        for k in range(n_read):
            t += dt.timedelta(minutes=3, seconds=int(rng.integers(5, 50)))
            true = samples[sid]
            if s == 0:
                cu_v, zn_v, fe_pct = pinned["Cu"][k], pinned["Zn"][k], pinned["Fe"][k]
                pb = pinned["Pb"][k]
            else:
                cu_v = round(true["Cu"] * (1 + rng.normal(0, 0.01)), 1)
                zn_v = round(true["Zn"] * (1 + rng.normal(0, 0.01)), 1)
                fe_pct = round(true["Fe"] * (1 + rng.normal(0, 0.01)) / 1e4, 3)
                pb = f"{pb_detected[s] * (1 + rng.normal(0, 0.03)):.1f}" if s in pb_detected else "<LOD"
            as_v = f"{as_detected[s] * (1 + rng.normal(0, 0.03)):.1f}" if s in as_detected else (
                "< LOD" if k % 2 else "<LOD")
            rows.append([
                reading, "Vanta M (demo unit)", t.date().isoformat(), t.strftime("%H:%M:%S"),
                "GeoChem", 60, "ppm", styles[k % 3],
                f"{cu_v:.1f}", f"{0.04 * cu_v + 4:.1f}", f"{zn_v:.1f}", f"{0.04 * zn_v + 5:.1f}",
                pb, "" if pb.startswith("<") else "4.2", as_v, "" if as_v.startswith("<") else "3.1",
                "<LOD", "", f"{fe_pct:.3f}", f"{0.004 + fe_pct * 0.01:.3f}",
            ])
            reading += 1
    write_csv("vanta_geochem_2024-06-13.csv", rows, encoding="utf-8-sig")


def niton() -> None:
    """Niton-like export: 'Element Error' columns, '< LOD' with the LOD in the error column,
    a day-first 'Time' column, a calibration check without a sample, cp1252 text."""
    header = ["Reading No", "Time", "Type", "Duration", "Units", "SAMPLE", "LOCATION", "Note",
              "Instrument", "Mo", "Mo Error", "Pb", "Pb Error", "As", "As Error", "Zn", "Zn Error",
              "Cu", "Cu Error", "Fe", "Fe Error"]
    rows = [header,
            ["1", "13/06/2024 14:01:05", "Cal Check", "30.1", "ppm", "", "", "", "Niton XL3t (demo)",
             "", "", "", "", "", "", "", "", "", "", "", ""]]
    data = [
        # sample as typed, note, Mo, MoErr, Pb, PbErr, As, AsErr, Zn, ZnErr, Cu, CuErr, Fe, FeErr
        ("zs-001270-8", "slope 5°", "< LOD", "4.2", "14.8", "3.9", "< LOD", "9.6", "91.2", "6.1", "149.0", "8.8", "41623.5", "310.2"),
        ("zs-001270-8", "", "< LOD", "4.4", "< LOD", "11.3", "< LOD", "9.9", "88.7", "6.0", "153.6", "8.9", "40987.1", "305.7"),
        ("ZS 0012716", "termite mound", "6.3", "2.1", "26.0", "4.4", "< LOD", "10.4", "301.4", "9.8", "1012.3", "21.5", "55210.0", "402.0"),
        ("zs0012716", "", "5.9", "2.0", "24.1", "4.3", "12.2", "4.0", "296.0", "9.6", "998.7", "21.1", "54873.2", "399.1"),
    ]
    t = dt.datetime(2024, 6, 13, 14, 6, 40)
    for k, d in enumerate(data, start=2):
        rows.append([str(k), t.strftime("%d/%m/%Y %H:%M:%S"), "Soil", "60.2", "ppm", d[0], "L4", d[1],
                     "Niton XL3t (demo)", *d[2:]])
        t += dt.timedelta(minutes=2, seconds=17)
    write_csv("readings_batch07.csv", rows, encoding="cp1252")


def titan_xlsx() -> None:
    """S1 Titan-like workbook: an info sheet first, preamble rows, mixed-case headers,
    2σ columns, numeric cells, '<LOD 12.5' strings and real Excel date-times."""
    wb = openpyxl.Workbook()
    about = wb.active
    about.title = "About"
    about.append(["Exported for QA review"])
    about.append(["Readings are on the next sheet"])
    ws = wb.create_sheet("Results")
    ws.append(["Bruker S1 TITAN 800 export"])
    ws.append(["Serial", "S1T-DEMO-01"])
    ws.append(["Exported", dt.datetime(2024, 6, 20, 17, 5)])
    ws.append([])
    ws.append(["File #", "Date/Time", "Application", "Sample Name", "cu (ppm)", "CU 2σ", "Zn (ppm)",
               "Zn 2 Sigma", "Fe (%)", "Fe 2σ (%)", "As", "As 2σ", "Ni", "Ni LOD"])
    ws.append([1, dt.datetime(2024, 6, 20, 9, 15, 2), "GeoExploration", "ZS 0012716", 1004.5, 20.1,
               298.2, 9.1, 5.512, 0.041, "<LOD 12.5", None, 41.0, 15.0])
    ws.append([2, dt.datetime(2024, 6, 20, 9, 17, 40), "GeoExploration", "zs0012716", 1010.1, 20.3,
               301.7, 9.2, 5.498, 0.040, "<12.5", None, "<LOD", 15.0])
    ws.append([3, dt.datetime(2024, 6, 20, 9, 21, 9), "GeoExploration", "ZS0012724", 88.0, 6.2,
               45.3, 4.0, 3.205, 0.031, 18.4, 4.1, "<LOD", 14.0])
    ws.append([4, dt.datetime(2024, 6, 20, 9, 24, 55), "GeoExploration", "ZS0012724", 91.6, 6.4,
               44.1, 3.9, 3.188, 0.030, 17.2, 4.0, "<LOD", 14.5])
    wb.save(HERE / "field_xrf_batch3.xlsx")


def sciaps() -> None:
    """SciAps-like export: semicolons, decimal commas, 'ND' cells, dotted dates."""
    rows = [
        ["Test #", "Date", "Time", "App", "Name", "Cu", "Cu 2 Sigma", "Ni", "Ni 2 Sigma", "Co", "Co 2σ",
         "Mn %", "Mn % 2σ"],
        ["101", "14.06.2024", "10:02:11", "Soils", "ZS0012716", "1234,5", "23,4", "ND", "", "56,7", "8,9", "0,125", "0,004"],
        ["102", "14.06.2024", "10:04:40", "Soils", "ZS0012716", "1221,0", "23,1", "ND", "", "54,2", "8,7", "0,131", "0,004"],
        ["103", "14.06.2024", "10:07:02", "Soils", "ZS0012724", "88,3", "5,9", "31,2", "6,0", "ND", "", "0,062", "0,003"],
    ]
    write_csv("sciaps_x550_export.csv", rows, delimiter=";")


def fmt(v: float, dp: int) -> str:
    return f"{v:.{dp}f}"


def als_csv() -> None:
    """ALS-like certificate: preamble, method row, analyte row, unit row, DL row,
    '<' censored values, a '>10000' Cu with an ore-grade (Cu-OG62, %) re-assay,
    CRMs, blanks, field duplicates and a trailing comment line."""
    methods = ["SAMPLE", "WEI-21", "ME-MS61", "ME-MS61", "ME-MS61", "ME-MS61", "ME-MS61", "Au-ICP21", "Cu-OG62"]
    analytes = ["DESCRIPTION", "Recvd Wt.", "Cu", "Zn", "As", "Pb", "Fe", "Au", "Cu"]
    units = ["", "kg", "ppm", "ppm", "ppm", "ppm", "%", "ppm", "%"]
    dls = ["", "0.02", "0.2", "2", "0.2", "0.5", "0.01", "0.001", "0.001"]
    w = len(methods)
    rows = [
        ["CERTIFICATE ZM24-DEMO-0042"] + [""] * (w - 1),
        ["Client: Demo Exploration Ltd (invented)"] + [""] * (w - 1),
        ["Project: KAFUE-SOIL-ORIENTATION"] + [""] * (w - 1),
        ["Finalized Date: 2024-07-18"] + [""] * (w - 1),
        [""] * w,
        methods, analytes, units, dls,
    ]
    au_lab = {0: "0.004", 3: "0.021", 5: "0.152", 8: "0.007", 13: "0.033"}
    as_lab = {4: 18.7, 9: 31.2, 12: 16.9, 17: 24.4, 2: "<0.2", 15: "<0.2"}
    pb_lab = {1: 21.9, 4: 38.6, 7: 16.8, 12: 60.2, 20: 29.0}
    for s, sid in enumerate([*ROUTINE, DUP_1, DUP_2]):
        true = samples[sid]
        cu_lab = lab_value("Cu", true["Cu"])
        cu_ms61, cu_og = (fmt(cu_lab, 1), "") if cu_lab <= 10000 else (">10000", fmt(cu_lab / 1e4, 3))
        a = as_lab.get(s, round(4 + 6 * rng.random(), 1))
        p = pb_lab.get(s, round(6 + 8 * rng.random(), 1))
        rows.append([
            sid, fmt(1.0 + rng.random() * 0.8, 2), cu_ms61, fmt(lab_value("Zn", true["Zn"]), 0),
            a if isinstance(a, str) else fmt(a, 1), fmt(p, 1), fmt(lab_value("Fe", true["Fe"]) / 1e4, 2),
            au_lab.get(s, "<0.001"), cu_og,
        ])
    rows += [
        [CRM_A, "0.10", "1210.0", "300", "6.1", "12.4", "4.71", "0.262", ""],
        [CRM_B, "0.10", "2210.0", "95", "112.0", "<0.5", "2.10", "1.310", ""],
        [BLANK_1, "0.52", "1.2", "<2", "<0.2", "0.8", "0.05", "<0.001", ""],
        [BLANK_2, "0.49", "35.0", "4", "0.3", "1.1", "0.08", "0.004", ""],
        [""] * w,
        ["Comments: over-limit Cu re-assayed by Cu-OG62"] + [""] * (w - 1),
    ]
    write_csv("als_ZM24-DEMO-0042.csv", rows)


def simple_lab_csv() -> None:
    """Single-header lab CSV with Au in ppb, Fe in pct, '<', '>', negative-DL and 'IS' cells."""
    rows = [
        ["Sample ID", "Au_ppb", "Cu_ppm", "Zn ppm", "As (ppm)", "Fe_pct", "Co_ppm"],
        ["ZS0012708", "<1", "141.9", "86", "5.2", "4.51", "18"],
        ["zs-001271-6", "12", ">10000", "310", "-2", "3.45", "IS"],
        ["ZS 0012724", "250", "1022.5", "302", "<0.5", "5.98", "41"],
        ["ZS0012732", "3", "77.0", "51", "12.0", "2.22", ""],
        ["", "", "", "", "", "", ""],
        ["End of report", "", "", "", "", "", ""],
    ]
    write_csv("lab_simple_au_ppb.csv", rows)


def crm_values() -> None:
    """Certified values for two invented CRMs in mixed units."""
    rows = [
        ["crm", "element", "value", "unit"],
        ["ZMX-SOIL-A", "Cu", "1250", "ppm"],
        ["ZMX-SOIL-A", "Zn", "380", "ppm"],
        ["ZMX-SOIL-A", "Au", "250", "ppb"],
        ["ZMX-SOIL-A", "Fe", "4.85", "%"],
        ["ZMX-SOIL-B", "cu", "0.215", "pct"],
        ["ZMX-SOIL-B", "Au", "1.2", "g/t"],
        ["ZMX-SOIL-B", "Pb", "0.3", "ppm"],
        ["ZMX-SOIL-B", "As", "85", "ppm"],
    ]
    write_csv("crm_values.csv", rows)


if __name__ == "__main__":
    vanta()
    niton()
    titan_xlsx()
    sciaps()
    als_csv()
    simple_lab_csv()
    crm_values()
    print("sample IDs:", ROUTINE[0], ROUTINE[2], ROUTINE[10], CRM_A, CRM_B, BLANK_1, BLANK_2, DUP_1, DUP_2)
