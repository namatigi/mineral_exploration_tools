"""pXRF and lab assay import, pXRF→lab calibration and QA/QC.

Fixtures in tests/fixtures/geochem are synthetic (see make_fixtures.py there);
the pXRF and lab values follow known log-log calibrations.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import pytest

from zamex.field.geochem import (
    CALIBRATION_METHOD,
    ELEMENTS,
    aggregate_readings,
    apply_calibration,
    fit_calibration,
    load_calibration,
    read_lab_assays,
    read_pxrf,
    save_calibration,
)
from zamex.field.ids import is_valid_sample_id
from zamex.field.qaqc import (
    BLANK_COLUMNS,
    CRM_COLUMNS,
    DUPLICATE_COLUMNS,
    blank_check,
    crm_check,
    duplicate_check,
    qaqc_summary,
    read_crm_values,
    write_qaqc_report,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "geochem"
VANTA = FIXTURES / "vanta_geochem_2024-06-13.csv"
NITON = FIXTURES / "readings_batch07.csv"
TITAN = FIXTURES / "field_xrf_batch3.xlsx"
SCIAPS = FIXTURES / "sciaps_x550_export.csv"
ALS = FIXTURES / "als_ZM24-DEMO-0042.csv"
SIMPLE_LAB = FIXTURES / "lab_simple_au_ppb.csv"
CRM_VALUES = FIXTURES / "crm_values.csv"

# sample IDs used in the fixtures (make_sample_id(1270...1299))
S0, S1, S2, S3, S5, S10 = "ZS0012708", "ZS0012716", "ZS0012724", "ZS0012732", "ZS0012757", "ZS0012807"
CRM_A, CRM_B = "ZS0012948", "ZS0012955"
BLANK_1, BLANK_2 = "ZS0012963", "ZS0012971"
DUP_1, DUP_2 = "ZS0012989", "ZS0012997"  # field duplicates of S2 and S10

PER_ELEMENT = ("ppm", "err_ppm", "lod_ppm", "flag")


def write_text(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def vanta() -> pd.DataFrame:
    return read_pxrf(VANTA)


@pytest.fixture(scope="module")
def als() -> pd.DataFrame:
    return read_lab_assays(ALS)


@pytest.fixture(scope="module")
def certified() -> dict:
    return read_crm_values(CRM_VALUES)


@pytest.fixture(scope="module")
def qc_tables(als, certified) -> dict[str, pd.DataFrame]:
    return {
        "crm": crm_check(als, {CRM_A: "ZMX-SOIL-A", CRM_B: "ZMX-SOIL-B"}, certified),
        "blanks": blank_check(als, [BLANK_1, BLANK_2], {"Cu": 10, "Zn": 20, "Au": 0.005}),
        "duplicates": duplicate_check(als, [(S2, DUP_1), (S10, DUP_2)], elements=["Cu", "Zn"]),
    }


def synthetic_pairs(slope: float, intercept: float, n: int = 20, seed: int = 1):
    """pXRF and lab tables that follow log10(lab) = intercept + slope·log10(pxrf) exactly."""
    rng = np.random.default_rng(seed)
    x = 10 ** rng.uniform(1, 4, n)
    ids = [f"ZS{1000 + i:07d}" for i in range(n)]
    pxrf = pd.DataFrame({"sample_id": ids, "Cu_ppm": x})
    lab = pd.DataFrame({
        "sample_id": [f"{i[:2].lower()}-{i[2:].lower()}" for i in ids],  # typed differently
        "Cu_ppm": 10 ** (intercept + slope * np.log10(x)),
    })
    return pxrf, lab


# ---------------------------------------------------------------------------------
# pXRF import
# ---------------------------------------------------------------------------------


def test_elements_cover_required_symbols():
    required = ("Mg Al Si P S Cl K Ca Ti V Cr Mn Fe Co Ni Cu Zn As Se Rb Sr Y Zr Nb Mo Ag Cd Sn "
                "Sb Te Ba La Ce Ta W Au Hg Pb Bi Th U").split()
    assert set(required) <= set(ELEMENTS)
    assert len(set(ELEMENTS)) == len(ELEMENTS)


@pytest.mark.parametrize("header,cell,expected", [
    ("Cu", "120", 120.0),
    ("cu", "120", 120.0),
    ("Cu (ppm)", "120", 120.0),
    ("Cu ppm", "120", 120.0),
    ("CU_PPM", "120", 120.0),
    ("Cu Concentration", "120", 120.0),
    ("Cu %", "0.012", 120.0),
    ("Cu (%)", "1.5", 15000.0),
    ("Cu", "1.2%", 12000.0),  # unit inside the cell wins
])
def test_pxrf_value_header_and_unit_variants(tmp_path, header, cell, expected):
    df = read_pxrf(write_text(tmp_path / "x.csv", f"Sample,{header}\nZS0012708,{cell}\n"))
    assert df["Cu_ppm"].iloc[0] == pytest.approx(expected)
    assert df["Cu_flag"].iloc[0] == ""


@pytest.mark.parametrize("header", [
    "Cu Err", "Cu +/-", "Cu Error", "Cu 2σ", "Cu 2 Sigma", "Cu ±", "cu +/- 3 sigma", "Cu Err (ppm)", "CU_ERR",
])
def test_pxrf_error_header_variants(tmp_path, header):
    df = read_pxrf(write_text(tmp_path / "x.csv", f"Sample ID,Cu,{header}\nZS0012708,120,8.5\n"))
    assert df["Cu_ppm"].iloc[0] == 120.0
    assert df["Cu_err_ppm"].iloc[0] == 8.5


def test_pxrf_error_and_lod_follow_value_unit(tmp_path):
    text = "Sample,Fe %,Fe Err,Fe LOD\nZS0012708,4.25,0.05,0.01\nZS0012716,<0.02,,\n"
    df = read_pxrf(write_text(tmp_path / "x.csv", text))
    assert df["Fe_ppm"].tolist()[0] == 42500.0
    assert df["Fe_err_ppm"].iloc[0] == 500.0
    assert df["Fe_lod_ppm"].tolist() == [100.0, 200.0]
    assert df["Fe_flag"].tolist() == ["", "<LOD"]


@pytest.mark.parametrize("cell,ppm,lod,flag", [
    ("45.6", 45.6, math.nan, ""),
    ("<LOD", math.nan, math.nan, "<LOD"),
    ("< LOD", math.nan, math.nan, "<LOD"),
    ("<lod", math.nan, math.nan, "<LOD"),
    ("ND", math.nan, math.nan, "ND"),
    ("<12.5", math.nan, 12.5, "<LOD"),
    ("< 12.5", math.nan, 12.5, "<LOD"),
    ("<LOD 12.5", math.nan, 12.5, "<LOD"),
    ("< LOD (12.5)", math.nan, 12.5, "<LOD"),
    ("0", math.nan, math.nan, "<LOD"),
    ("-3.2", math.nan, math.nan, "<LOD"),
    ("", math.nan, math.nan, ""),
])
def test_pxrf_censored_cells(tmp_path, cell, ppm, lod, flag):
    df = read_pxrf(write_text(tmp_path / "x.csv", f"Sample,Cu,Zn\nZS0012708,{cell},10\n"))
    row = df.iloc[0]
    assert row["Cu_ppm"] == pytest.approx(ppm, nan_ok=True)
    assert row["Cu_lod_ppm"] == pytest.approx(lod, nan_ok=True)
    assert row["Cu_flag"] == flag


def test_read_vanta_like_export(vanta):
    assert len(vanta) == 61  # 26 samples x 2-3 readings; the calibration check has no sample
    assert list(vanta.columns[:5]) == ["reading_id", "sample_id", "timestamp", "instrument", "mode"]
    for el in ("Cu", "Zn", "Pb", "As", "Au", "Fe"):
        assert all(f"{el}_{s}" in vanta.columns for s in PER_ELEMENT)
    assert set(vanta["instrument"]) == {"vanta"}
    assert pd.api.types.is_datetime64_any_dtype(vanta["timestamp"])
    assert vanta["Cu_ppm"].dtype == float
    assert set(vanta["Pb_flag"]) <= {"", "<LOD", "ND"}

    first = vanta.iloc[0]
    assert first["reading_id"] == "2"
    assert first["sample_id"] == S0
    assert first["timestamp"] == pd.Timestamp("2024-06-13 08:05:08")
    assert first["mode"] == "GeoChem"
    assert (first["Cu_ppm"], first["Cu_err_ppm"]) == (152.4, 10.1)
    assert (first["Fe_ppm"], first["Fe_err_ppm"]) == (41120.0, 450.0)  # 'Fe %' column: x 10 000
    assert math.isnan(first["Au_ppm"]) and first["Au_flag"] == "<LOD"
    assert vanta["Pb_lod_ppm"].iloc[2] == 7.9  # '<LOD 7.9'


def test_pxrf_sample_ids_are_normalised(vanta):
    # the first sample was typed as 'ZS0012708', 'zs0012708' and 'ZS-001270-8'
    assert vanta["sample_id"].iloc[:3].tolist() == [S0, S0, S0]
    assert all(is_valid_sample_id(s) for s in vanta["sample_id"])


def test_read_niton_like_export():
    df = read_pxrf(NITON)  # file name says nothing; the instrument column does
    assert set(df["instrument"]) == {"niton"}
    assert df["sample_id"].tolist() == [S0, S0, S1, S1]  # SAMPLE column, not Note
    assert df["reading_id"].tolist() == ["2", "3", "4", "5"]
    assert df["timestamp"].iloc[0] == pd.Timestamp("2024-06-13 14:06:40")  # dd/mm/yyyy
    assert set(df["mode"]) == {"Soil"}
    assert df["Fe_ppm"].iloc[0] == 41623.5
    # Niton writes the detection limit into the error column of '< LOD' cells
    assert df["Mo_flag"].iloc[0] == "<LOD"
    assert df["Mo_lod_ppm"].iloc[0] == 4.2 and math.isnan(df["Mo_err_ppm"].iloc[0])
    assert df["Pb_ppm"].tolist()[:2] == [14.8, pytest.approx(math.nan, nan_ok=True)]
    assert df["Pb_lod_ppm"].iloc[1] == 11.3
    assert df["Mo_ppm"].iloc[2] == 6.3 and df["Mo_err_ppm"].iloc[2] == 2.1


def test_read_s1_titan_like_workbook():
    df = read_pxrf(TITAN)  # data on the second sheet, below preamble rows
    assert set(df["instrument"]) == {"s1titan"}
    assert df["sample_id"].tolist() == [S1, S1, S2, S2]
    assert df["reading_id"].tolist() == ["1", "2", "3", "4"]
    assert df["timestamp"].iloc[0] == pd.Timestamp("2024-06-20 09:15:02")
    assert set(df["mode"]) == {"GeoExploration"}
    assert (df["Cu_ppm"].iloc[0], df["Cu_err_ppm"].iloc[0]) == (1004.5, 20.1)  # 'cu (ppm)', 'CU 2σ'
    assert df["Zn_err_ppm"].iloc[0] == 9.1  # 'Zn 2 Sigma'
    assert (df["Fe_ppm"].iloc[0], df["Fe_err_ppm"].iloc[0]) == (55120.0, 410.0)  # 'Fe (%)', 'Fe 2σ (%)'
    assert df["As_flag"].tolist() == ["<LOD", "<LOD", "", ""]
    assert df["As_lod_ppm"].tolist()[:2] == [12.5, 12.5]  # '<LOD 12.5' and '<12.5'
    assert df["As_ppm"].iloc[2] == 18.4
    assert df["Ni_ppm"].iloc[0] == 41.0 and df["Ni_lod_ppm"].tolist() == [15.0, 15.0, 14.0, 14.5]


def test_read_sciaps_like_semicolon_decimal_comma():
    df = read_pxrf(SCIAPS)
    assert set(df["instrument"]) == {"sciaps"}
    assert df["sample_id"].tolist() == [S1, S1, S2]  # 'Name' column
    assert df["timestamp"].iloc[0] == pd.Timestamp("2024-06-14 10:02:11")
    assert (df["Cu_ppm"].iloc[0], df["Cu_err_ppm"].iloc[0]) == (1234.5, 23.4)
    assert df["Ni_flag"].tolist() == ["ND", "ND", ""]
    assert df["Co_err_ppm"].iloc[0] == 8.9  # 'Co 2σ'
    assert (df["Mn_ppm"].iloc[0], df["Mn_err_ppm"].iloc[0]) == (1250.0, 40.0)  # 'Mn %'


def test_instrument_override_and_generic_detection(tmp_path):
    assert set(read_pxrf(VANTA, instrument="generic")["instrument"]) == {"generic"}
    plain = write_text(tmp_path / "export.csv", "Sample,Cu\nZS0012708,12\n")
    assert read_pxrf(plain)["instrument"].tolist() == ["generic"]
    with pytest.raises(ValueError, match="instrument"):
        read_pxrf(VANTA, instrument="xrf9000")


def test_sample_column_detection_and_override(tmp_path):
    p = write_text(tmp_path / "x.csv", "Name,Site,Cu\nwrong,zs-001270-8,12\n")
    assert read_pxrf(p)["sample_id"].tolist() == ["WRONG"]  # 'Name' is a known ID header
    assert read_pxrf(p, sample_col="Site")["sample_id"].tolist() == [S0]
    assert read_pxrf(p, sample_col="site")["sample_id"].tolist() == [S0]
    with pytest.raises(ValueError, match="sample column 'Bag' not found"):
        read_pxrf(p, sample_col="Bag")


def test_empty_preferred_id_column_falls_back(tmp_path):
    p = write_text(tmp_path / "x.csv", "SAMPLE,Note,Cu\n,ZS0012708,12\n,ZS0012716,15\n")
    assert read_pxrf(p)["sample_id"].tolist() == [S0, S1]


def test_preamble_repeated_header_coordinates_and_units_column(tmp_path):
    text = (
        "Exported from a demo unit\n\n"
        "Sample,X,Y,Units,Cu,Cu Err,Pb\n"
        "ZS0012708,512300,8634000,%,0.0120,0.0010,<LOD\n"
        "Sample,X,Y,Units,Cu,Cu Err,Pb\n"  # second export appended to the file
        "ZS0012716,512350,8634000,ppm,95,6,15\n"
    )
    df = read_pxrf(write_text(tmp_path / "x.csv", text))
    assert df["sample_id"].tolist() == [S0, S1]
    assert "Y_ppm" not in df.columns  # 'Y' next to 'X' is a coordinate, not yttrium
    assert df["Cu_ppm"].tolist() == [120.0, 95.0]
    assert df["Cu_err_ppm"].tolist() == [10.0, 6.0]
    assert df["timestamp"].isna().all() and df["mode"].tolist() == ["", ""]
    assert df["reading_id"].tolist() == ["x:4", "x:6"]  # no reading column: file stem + line


def test_read_pxrf_errors(tmp_path):
    with pytest.raises(ValueError, match="no sample-ID column"):
        read_pxrf(write_text(tmp_path / "a.csv", "Reading,Cu,Zn\n1,12,30\n"))
    with pytest.raises(ValueError, match="no element columns"):
        read_pxrf(write_text(tmp_path / "b.csv", "Sample,Depth,Colour\nZS0012708,20,red\n"))
    with pytest.raises(ValueError, match="unsupported file type"):
        read_pxrf(write_text(tmp_path / "c.json", "{}"))
    with pytest.raises(FileNotFoundError):
        read_pxrf(tmp_path / "missing.csv")


# ---------------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------------


def test_aggregate_readings_on_fixture(vanta):
    agg = aggregate_readings(vanta)
    assert len(agg) == 26 and agg["sample_id"].is_unique
    assert list(agg.columns[:4]) == ["sample_id", "n_readings", "first_timestamp", "last_timestamp"]
    first = agg.set_index("sample_id").loc[S0]
    assert first["n_readings"] == 3
    assert first["first_timestamp"] == pd.Timestamp("2024-06-13 08:05:08")
    assert first["last_timestamp"] == pd.Timestamp("2024-06-13 08:11:41")
    cu = [152.4, 148.9, 150.2]
    assert first["Cu_ppm"] == pytest.approx(np.mean(cu))
    assert first["Cu_rsd_pct"] == pytest.approx(np.std(cu, ddof=1) / np.mean(cu) * 100)
    assert first["Pb_ppm"] == 12.1 and math.isnan(first["Pb_rsd_pct"])  # one detected reading
    assert first["Pb_flag"] == ""
    assert math.isnan(first["As_ppm"]) and first["As_flag"] == "<LOD"
    assert first["Au_flag"] == "<LOD"


def test_aggregate_readings_by_hand():
    readings = pd.DataFrame({
        "sample_id": ["zs-001270-8", "ZS0012708", "ZS0012716", "ZS0012716"],
        "timestamp": pd.to_datetime(["2024-06-13 10:00", "2024-06-13 09:00", None, None]),
        "Cu_ppm": [100.0, 110.0, np.nan, np.nan],
        "Cu_flag": ["", "", "<LOD", "ND"],
        "Zn_ppm": [np.nan] * 4,
        "Zn_flag": [""] * 4,  # not reported at all
    })
    agg = aggregate_readings(readings).set_index("sample_id")
    assert agg.loc[S0, "n_readings"] == 2
    assert agg.loc[S0, "first_timestamp"] == pd.Timestamp("2024-06-13 09:00")
    assert agg.loc[S0, "Cu_ppm"] == 105.0
    assert agg.loc[S0, "Cu_rsd_pct"] == pytest.approx(np.std([100, 110], ddof=1) / 105 * 100)
    assert math.isnan(agg.loc[S1, "Cu_ppm"]) and agg.loc[S1, "Cu_flag"] == "<LOD"
    assert pd.isna(agg.loc[S1, "first_timestamp"])
    assert agg["Zn_flag"].tolist() == ["", ""]
    with pytest.raises(ValueError, match="sample_id"):
        aggregate_readings(pd.DataFrame({"Cu_ppm": [1.0]}))


# ---------------------------------------------------------------------------------
# Lab assays
# ---------------------------------------------------------------------------------


def test_read_als_like_certificate(als):
    assert len(als) == 30  # 26 soils + 2 CRMs + 2 blanks; comment line dropped
    assert set(als["lab"]) == {"ALS"}
    assert all(is_valid_sample_id(s) for s in als["sample_id"])
    for el in ("Cu", "Zn", "As", "Pb", "Fe", "Au"):
        assert all(f"{el}_{s}" in als.columns for s in ("ppm", "flag", "dl_ppm"))
    assert not any("wt" in c.lower() for c in als.columns)  # 'Recvd Wt.' is not an element
    r = als.set_index("sample_id")
    assert (r.loc[S0, "Cu_ppm"], r.loc[S0, "Cu_flag"], r.loc[S0, "Cu_dl_ppm"]) == (138.5, "", 0.2)
    assert (r.loc[S0, "Fe_ppm"], r.loc[S0, "Fe_dl_ppm"]) == (45900.0, 100.0)  # % row unit, DL row
    assert r.loc[S0, "Au_ppm"] == 0.004
    assert math.isnan(r.loc[S2, "As_ppm"])
    assert (r.loc[S2, "As_flag"], r.loc[S2, "As_dl_ppm"]) == ("<DL", 0.2)  # '<0.2'
    assert (r.loc[S1, "Au_flag"], r.loc[S1, "Au_dl_ppm"]) == ("<DL", 0.001)
    # '>10000' by ME-MS61, re-assayed as 1.115 % by the ore-grade method
    assert (r.loc[S5, "Cu_ppm"], r.loc[S5, "Cu_flag"], r.loc[S5, "Cu_dl_ppm"]) == (11150.0, "", 10.0)
    assert r.loc[CRM_B, "Pb_flag"] == "<DL"


def test_read_simple_lab_csv_units_and_censoring():
    lab = read_lab_assays(SIMPLE_LAB, lab_name="Intertek")
    assert lab["sample_id"].tolist() == [S0, S1, S2, S3]  # blank and 'End of report' rows dropped
    assert set(lab["lab"]) == {"Intertek"}
    r = lab.set_index("sample_id")
    assert math.isnan(r.loc[S0, "Au_ppm"])
    assert (r.loc[S0, "Au_flag"], r.loc[S0, "Au_dl_ppm"]) == ("<DL", 0.001)  # '<1' ppb
    assert r.loc[S1, "Au_ppm"] == 0.012 and r.loc[S2, "Au_ppm"] == 0.25  # ppb ÷ 1000
    assert math.isnan(r.loc[S1, "Cu_ppm"]) and r.loc[S1, "Cu_flag"] == ">UL"
    assert (r.loc[S1, "As_flag"], r.loc[S1, "As_dl_ppm"]) == ("<DL", 2.0)  # '-2' = below 2
    assert (r.loc[S2, "As_flag"], r.loc[S2, "As_dl_ppm"]) == ("<DL", 0.5)
    assert math.isnan(r.loc[S1, "Co_ppm"]) and r.loc[S1, "Co_flag"] == ""  # 'IS'
    assert r.loc[S0, "Fe_ppm"] == 45100.0  # Fe_pct x 10 000
    assert (r.loc[S0, "Zn_ppm"], r.loc[S0, "As_ppm"]) == (86.0, 5.2)
    assert read_lab_assays(SIMPLE_LAB)["lab"].tolist() == [""] * 4


@pytest.mark.parametrize("header,cell,el,ppm,flag,dl", [
    ("Cu_ppm", "12.5", "Cu", 12.5, "", math.nan),
    ("Cu ppm", "12.5", "Cu", 12.5, "", math.nan),
    ("Cu (ppm)", "12.5", "Cu", 12.5, "", math.nan),
    ("Au_ppb", "250", "Au", 0.25, "", math.nan),
    ("AU PPB", "5", "Au", 0.005, "", math.nan),
    ("Fe_pct", "4.5", "Fe", 45000.0, "", math.nan),
    ("Fe %", "4.5", "Fe", 45000.0, "", math.nan),
    ("Au g/t", "1.2", "Au", 1.2, "", math.nan),
    ("Au_gpt", "1.2", "Au", 1.2, "", math.nan),
    ("Au-AA24 Au ppm", "0.7", "Au", 0.7, "", math.nan),
    ("Au_ppb", "<5", "Au", math.nan, "<DL", 0.005),
    ("Fe_pct", "<0.01", "Fe", math.nan, "<DL", 100.0),
    ("Cu_ppm", "< 0.5", "Cu", math.nan, "<DL", 0.5),
    ("Cu_ppm", ">10000", "Cu", math.nan, ">UL", math.nan),
    ("Au_ppb", "BDL", "Au", math.nan, "<DL", math.nan),
])
def test_lab_header_and_unit_variants(tmp_path, header, cell, el, ppm, flag, dl):
    lab = read_lab_assays(write_text(tmp_path / "lab.csv", f"Sample ID,{header}\nZS0012708,{cell}\n"))
    row = lab.iloc[0]
    assert row[f"{el}_ppm"] == pytest.approx(ppm, nan_ok=True)
    assert row[f"{el}_flag"] == flag
    assert row[f"{el}_dl_ppm"] == pytest.approx(dl, nan_ok=True)


def test_read_lab_workbook_with_method_unit_and_lod_rows(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["SGS demo certificate (invented)"])
    ws.append([])
    ws.append(["Sample", "Cu", "Au", "Fe"])
    ws.append(["Method", "ICP40B", "FAA505", "ICP40B"])
    ws.append(["Units", "ppm", "ppb", "%"])
    ws.append(["LOD", 0.5, 5, 0.01])
    ws.append([])
    ws.append(["ZS0012708", 141.0, "<5", 4.4])
    ws.append(["zs-001271-6", ">10000", 27, 3.1])
    path = tmp_path / "sgs_demo.xlsx"
    wb.save(path)
    lab = read_lab_assays(path).set_index("sample_id")
    assert list(lab.index) == [S0, S1]
    assert set(lab["lab"]) == {"SGS"}
    assert (lab.loc[S0, "Cu_ppm"], lab.loc[S0, "Cu_dl_ppm"]) == (141.0, 0.5)
    assert (lab.loc[S0, "Au_flag"], lab.loc[S0, "Au_dl_ppm"]) == ("<DL", 0.005)
    assert lab.loc[S1, "Au_ppm"] == 0.027
    assert lab.loc[S0, "Fe_ppm"] == 44000.0
    assert lab.loc[S1, "Cu_flag"] == ">UL"


def test_read_lab_errors_and_warnings(tmp_path):
    with pytest.raises(ValueError, match="no sample-ID column"):
        read_lab_assays(write_text(tmp_path / "a.csv", "Cu_ppm,Zn_ppm\n12,30\n"))
    with pytest.raises(ValueError, match="no element columns"):
        read_lab_assays(write_text(tmp_path / "b.csv", "Sample ID,Weight\nZS0012708,1.2\n"))
    with pytest.warns(UserWarning, match="assuming ppm"):
        read_lab_assays(write_text(tmp_path / "c.csv", "Sample ID,Cu\nZS0012708,12\n"))
    with pytest.warns(UserWarning, match="repeated sample IDs"):
        lab = read_lab_assays(write_text(tmp_path / "d.csv", "Sample ID,Cu_ppm\nZS0012708,12\nzs0012708,15\n"))
    assert lab["Cu_ppm"].tolist() == [12.0]


# ---------------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------------


def test_fit_calibration_recovers_exact_line():
    pxrf, lab = synthetic_pairs(0.87, 0.21)
    cal = fit_calibration(pxrf, lab)
    assert set(cal) == {"Cu"}
    c = cal["Cu"]
    assert set(c) == {"slope", "intercept", "r2", "n", "method"}
    assert c["slope"] == pytest.approx(0.87, abs=1e-9)
    assert c["intercept"] == pytest.approx(0.21, abs=1e-9)
    assert c["r2"] == pytest.approx(1.0)
    assert c["n"] == 20 and c["method"] == CALIBRATION_METHOD == "log10 OLS lab~pxrf"


def test_fit_calibration_on_fixture_data(vanta, als):
    cal = fit_calibration(aggregate_readings(vanta), als)
    assert set(cal) == {"Cu", "Zn", "Fe"}  # Pb, As, Au: too few pairs detected by both
    assert cal["Cu"]["slope"] == pytest.approx(0.93, abs=0.02)
    assert cal["Cu"]["intercept"] == pytest.approx(0.12, abs=0.05)
    assert cal["Zn"]["slope"] == pytest.approx(1.05, abs=0.02)
    assert cal["Zn"]["intercept"] == pytest.approx(-0.08, abs=0.05)
    assert cal["Cu"]["n"] == 26 and cal["Cu"]["r2"] > 0.99
    fe = cal["Fe"]  # narrow range: check the prediction rather than the intercept
    assert 10 ** (fe["intercept"] + fe["slope"] * np.log10(50000)) == pytest.approx(10 ** 0.04 * 50000, rel=0.03)


def test_fit_calibration_pair_selection():
    pxrf, lab = synthetic_pairs(1.0, 0.0, n=10)
    lab.loc[:2, "Cu_ppm"] = np.nan  # censored in the lab
    assert fit_calibration(pxrf, lab, min_pairs=8) == {}
    assert fit_calibration(pxrf, lab, min_pairs=7)["Cu"]["n"] == 7
    pxrf.loc[3, "Cu_ppm"] = 0.0  # not a detection
    assert fit_calibration(pxrf, lab, elements=["cu"], min_pairs=6)["Cu"]["n"] == 6
    assert fit_calibration(pxrf, lab, elements=["Zn"], min_pairs=6) == {}
    with pytest.raises(ValueError, match="unknown element"):
        fit_calibration(pxrf, lab, elements=["Xx"])
    with pytest.raises(ValueError, match="min_pairs"):
        fit_calibration(pxrf, lab, min_pairs=2)


def test_fit_calibration_needs_one_row_per_sample(vanta, als):
    with pytest.raises(ValueError, match="aggregate_readings"):
        fit_calibration(vanta, als)


def test_apply_calibration():
    df = pd.DataFrame({
        "sample_id": ["A", "B", "C", "D"],
        "Cu_ppm": [100.0, np.nan, 0.0, -5.0],
        "Zn_ppm": [50.0] * 4,
    })
    cal = {
        "Cu": {"slope": 0.9, "intercept": 0.1, "r2": 0.99, "n": 20, "method": CALIBRATION_METHOD},
        "Pb": {"slope": 1.0, "intercept": 0.0, "r2": 0.9, "n": 9, "method": CALIBRATION_METHOD},
    }
    out = apply_calibration(df, cal)
    assert list(out.columns) == ["sample_id", "Cu_ppm", "Cu_cal_ppm", "Zn_ppm"]
    assert out["Cu_cal_ppm"].iloc[0] == pytest.approx(10 ** (0.1 + 0.9 * 2))
    assert out["Cu_cal_ppm"].iloc[1:].isna().all()
    assert "Cu_cal_ppm" not in df.columns  # input untouched
    with pytest.raises(ValueError, match="slope"):
        apply_calibration(df, {"Cu": {"intercept": 0.1}})


def test_calibration_json_round_trip(tmp_path):
    pxrf, lab = synthetic_pairs(0.93, 0.12)
    cal = fit_calibration(pxrf, lab)
    path = save_calibration(cal, tmp_path / "cal" / "pxrf.json")
    assert path.exists()
    loaded = load_calibration(path)
    assert loaded == cal
    pd.testing.assert_frame_equal(apply_calibration(pxrf, loaded), apply_calibration(pxrf, cal))
    assert json.loads(path.read_text())["elements"]["Cu"]["method"] == CALIBRATION_METHOD

    nan_r2 = {"Zn": {"slope": 1.0, "intercept": 0.0, "r2": float("nan"), "n": 3, "method": CALIBRATION_METHOD}}
    p2 = save_calibration(nan_r2, tmp_path / "nan.json")
    assert "NaN" not in p2.read_text()  # strict JSON
    assert math.isnan(load_calibration(p2)["Zn"]["r2"])

    plain = write_text(tmp_path / "plain.json", json.dumps({"cu": {"slope": 1.1, "intercept": -0.2}}))
    assert load_calibration(plain) == {"Cu": {"slope": 1.1, "intercept": -0.2}}
    with pytest.raises(ValueError, match="slope"):
        load_calibration(write_text(tmp_path / "bad.json", json.dumps({"Cu": {"intercept": 1}})))


# ---------------------------------------------------------------------------------
# QA/QC
# ---------------------------------------------------------------------------------


def test_read_crm_values(certified):
    assert certified["ZMX-SOIL-A"] == pytest.approx({"Cu": 1250, "Zn": 380, "Au": 0.25, "Fe": 48500})
    assert certified["ZMX-SOIL-B"] == pytest.approx({"Cu": 2150, "Au": 1.2, "Pb": 0.3, "As": 85})


@pytest.mark.parametrize("body,message", [
    ("crm,element,value,unit\nA,Cu,12,ppt\n", "unknown unit"),
    ("crm,element,value,unit\nA,Xx,12,ppm\n", "unknown element"),
    ("crm,element,value,unit\nA,Cu,abc,ppm\n", "line 2"),
    ("crm,element\nA,Cu\n", "missing column"),
])
def test_read_crm_values_rejects_bad_rows(tmp_path, body, message):
    with pytest.raises(ValueError, match=message):
        read_crm_values(write_text(tmp_path / "crm.csv", body))


def test_crm_check(als, certified):
    # names and IDs are matched loosely: 'zmx soil b', 'zs-001295-5'
    out = crm_check(als, {CRM_A: "ZMX-SOIL-A", "zs-001295-5": "zmx soil b"}, certified)
    assert list(out.columns) == CRM_COLUMNS
    assert len(out) == 8 and out["passed"].sum() == 6
    r = out.set_index(["crm", "element"])
    assert r.loc[("ZMX-SOIL-A", "Cu"), "recovery_pct"] == pytest.approx(1210 / 1250 * 100)
    assert r.loc[("ZMX-SOIL-A", "Au"), "certified_ppm"] == pytest.approx(0.25)
    assert not r.loc[("ZMX-SOIL-A", "Zn"), "passed"]  # 78.9 %
    assert not r.loc[("ZMX-SOIL-B", "As"), "passed"]  # 131.8 %
    pb = r.loc[("ZMX-SOIL-B", "Pb")]  # '<0.5' against a certified 0.3: consistent
    assert math.isnan(pb["measured_ppm"]) and math.isnan(pb["recovery_pct"]) and pb["passed"]
    assert set(out["sample_id"]) == {CRM_A, CRM_B}

    tight = crm_check(als, {CRM_A: "ZMX-SOIL-A", CRM_B: "ZMX-SOIL-B"}, certified, tolerance_pct=5)
    assert tight.set_index(["crm", "element"]).loc[("ZMX-SOIL-B", "Au"), "passed"] == False  # noqa: E712
    with pytest.raises(ValueError, match="no certified values"):
        crm_check(als, {CRM_A: "OREAS-NONE"}, certified)
    with pytest.raises(ValueError, match="tolerance"):
        crm_check(als, {}, certified, tolerance_pct=-1)


def test_crm_check_censored_needs_a_limit():
    certified = {"STD-1": {"Cu": 100.0}}
    no_limit = pd.DataFrame({"sample_id": ["ZS0012708"], "Cu_ppm": [np.nan]})
    assert not crm_check(no_limit, {S0: "STD-1"}, certified)["passed"].iloc[0]
    pxrf_lod = no_limit.assign(Cu_lod_ppm=[150.0])  # pXRF LOD above the certified value
    assert crm_check(pxrf_lod, {S0: "STD-1"}, certified)["passed"].iloc[0]
    assert crm_check(no_limit, {}, certified).empty


def test_blank_check(als):
    out = blank_check(als, [BLANK_1, "zs 001297 1"], {"Cu": 10, "zn": 20, "Au": 0.005})
    assert list(out.columns) == BLANK_COLUMNS
    assert len(out) == 6
    failed = out[~out["passed"]]
    assert failed[["sample_id", "element", "measured_ppm"]].values.tolist() == [[BLANK_2, "Cu", 35.0]]
    zn = out.set_index(["sample_id", "element"]).loc[(BLANK_1, "Zn")]
    assert math.isnan(zn["measured_ppm"]) and zn["passed"]  # '<2' counts as a pass
    assert blank_check(als, [], {"Cu": 10}).empty


def test_duplicate_check(als):
    out = duplicate_check(als, [(S2, DUP_1), (S10, DUP_2)], elements=["Cu", "Zn"])
    assert list(out.columns) == DUPLICATE_COLUMNS
    assert len(out) == 4 and out["passed"].sum() == 3
    a, b = out["original_ppm"], out["duplicate_ppm"]
    assert np.allclose(out["hard_pct"], (a - b).abs() / (a + b) * 100)
    bad = out[~out["passed"]].iloc[0]
    assert (bad["original_id"], bad["duplicate_id"], bad["element"]) == (S10, DUP_2, "Cu")
    assert bad["hard_pct"] == pytest.approx(abs(203.1 - 360.2) / (203.1 + 360.2) * 100)
    assert duplicate_check(als, [(S10, DUP_2)], ["Cu"], max_hard_pct=30)["passed"].all()

    # all elements; pairs with a censored value (As, Au for S2) are skipped
    every = duplicate_check(als, [(S2, DUP_1)])
    assert set(every["element"]) == {"Fe", "Cu", "Zn", "Pb"}

    # field-record style pairs: the sample is the duplicate of 'duplicate_of'
    records = pd.DataFrame({"sample_id": [DUP_1, DUP_2, S0], "duplicate_of": [S2, S10, ""]})
    pd.testing.assert_frame_equal(duplicate_check(als, records, ["Cu", "Zn"]), out)

    with pytest.warns(UserWarning, match="no results"):
        assert duplicate_check(als, [(S0, "ZS0000000")]).empty
    with pytest.raises(TypeError):
        duplicate_check(als, {S2: DUP_1})


def test_qaqc_summary(qc_tables):
    s = qaqc_summary(**qc_tables)
    assert {k: s["crm"][k] for k in ("n_checks", "n_passed", "n_failed", "pass_rate_pct")} == {
        "n_checks": 8, "n_passed": 6, "n_failed": 2, "pass_rate_pct": 75.0}
    assert s["crm"]["by_element"]["Zn"] == {"n_checks": 1, "n_passed": 0, "n_failed": 1, "pass_rate_pct": 0.0}
    assert s["crm"]["by_crm"]["ZMX-SOIL-B"]["n_failed"] == 1
    assert s["blanks"]["pass_rate_pct"] == pytest.approx(83.33)
    assert s["duplicates"]["n_failed"] == 1 and s["duplicates"]["by_element"]["Zn"]["n_failed"] == 0
    assert qaqc_summary() == {}
    assert qaqc_summary(crm=qc_tables["crm"].iloc[0:0])["crm"]["pass_rate_pct"] is None


def test_write_qaqc_report(tmp_path, qc_tables):
    path = write_qaqc_report(
        tmp_path / "out" / "qaqc.xlsx", **qc_tables, empty=pd.DataFrame(), skipped=None,
        **{"pxrf:cal": pd.DataFrame({"element": ["Cu"], "slope": [0.93]})},
    )
    assert isinstance(path, Path) and path.exists()
    wb = openpyxl.load_workbook(path)
    assert wb.sheetnames == ["summary", "crm", "blanks", "duplicates", "pxrf_cal"]
    summary_rows = list(wb["summary"].iter_rows(values_only=True))
    assert ("crm", "ALL", 8, 6, 2, 75) in summary_rows
    assert ("blanks", "Cu", 2, 1, 1, 50) in summary_rows

    crm = pd.read_excel(path, sheet_name="crm")
    assert list(crm.columns) == CRM_COLUMNS and len(crm) == 8 and crm["passed"].sum() == 6
    ws = wb["crm"]
    passed_col = CRM_COLUMNS.index("passed") + 1
    fills = {ws.cell(row=r, column=passed_col).value: ws.cell(row=r, column=1).fill.fgColor.rgb
             for r in range(2, ws.max_row + 1)}
    assert fills[False].endswith("FFC7CE") and not fills[True].endswith("FFC7CE")

    with pytest.raises(TypeError):
        write_qaqc_report(tmp_path / "x.xlsx", crm=[1, 2, 3])
    with pytest.raises(ValueError, match="summary"):
        write_qaqc_report(tmp_path / "x.xlsx", summary=pd.DataFrame({"a": [1]}))
