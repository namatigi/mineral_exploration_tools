# -*- coding: utf-8 -*-
"""
Capital cost estimate (CAPEX) workbook for the CIP Au-Cu concentrator - AACE Class 5 concept estimate.

Inputs : CIP_Au_Cu_equipment_list.csv (from the model generator) and cost/mto.json (cost/mto_extract.py)
Output : CIP_Au_Cu_Capital_Cost_Estimate.xlsx (live formulas: change any blue input and the totals update)
Run    : python3 cost/make_cost_estimate.py      (needs openpyxl)

The script also evaluates the same arithmetic in Python and writes cost/capex_check.json, used to verify the
workbook after Excel has recalculated it.
"""
import os
import sys
import csv
import json

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from pricing import price, AREA_WBS, GROUP_WBS, WBS, WBS_FACTORS  # noqa: E402
from opex import add_opex  # noqa: E402
from finance import add_finance  # noqa: E402
from schedule import add_schedule  # noqa: E402
from risks import add_risks, monte_carlo  # noqa: E402
from esia import add_esia  # noqa: E402
import closure as CLO  # noqa: E402
from water import add_water  # noqa: E402
import opex as OPX  # noqa: E402

OUT = os.path.join(ROOT, "CIP_Au_Cu_Capital_Cost_Estimate.xlsx")   # CAPEX + OPEX
MTO = json.load(open(os.path.join(HERE, "mto.json")))
EQ = [r for r in list(csv.reader(open(os.path.join(ROOT, "CIP_Au_Cu_equipment_list.csv"))))[1:] if r]

# ---------------------------------------------------------------------------------------------- styles
F = "Arial"
f_norm = Font(name=F, size=10)
f_bold = Font(name=F, size=10, bold=True)
f_title = Font(name=F, size=14, bold=True, color="1F4E79")
f_sub = Font(name=F, size=10, italic=True, color="595959")
f_head = Font(name=F, size=10, bold=True, color="FFFFFF")
f_input = Font(name=F, size=10, color="0000FF")
f_link = Font(name=F, size=10, color="008000")
f_total = Font(name=F, size=11, bold=True)
fill_head = PatternFill("solid", fgColor="1F4E79")
fill_key = PatternFill("solid", fgColor="FFFF00")
fill_tot = PatternFill("solid", fgColor="DDEBF7")
fill_band = PatternFill("solid", fgColor="F2F2F2")
thin = Side(style="thin", color="A6A6A6")
box = Border(top=thin, bottom=thin, left=thin, right=thin)
USD = '$#,##0;($#,##0);"-"'
NUM = '#,##0;(#,##0);"-"'
NUM1 = '#,##0.0;(#,##0.0);"-"'
PCT = '0.0%;(0.0%);"-"'
FAC = '0.00;(0.00);"-"'


def head(ws, row, labels, widths=None):
    for i, lab in enumerate(labels):
        c = ws.cell(row=row, column=i + 1, value=lab)
        c.font, c.fill, c.border = f_head, fill_head, box
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[row].height = 30
    if widths:
        for i, w in enumerate(widths):
            ws.column_dimensions[get_column_letter(i + 1)].width = w


def put(ws, ref, value, font=f_norm, fmt=None, fill=None, comment=None, border=True):
    c = ws[ref]
    c.value = value
    c.font = font
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    if border:
        c.border = box
    if comment:
        c.comment = Comment(comment, "estimate")
    return c


CLIENT = "FAWAL ZAMBIA COMPANY LIMITED"            # also in drawings/tools/drawing_common.py (title blocks)
CONTRACTOR = "OXOAFRICA ZAMBIA COMPANY LIMITED"
REV, REV_DATE = "E", "2026-12-13"   # Rev E: oxide Cu open points closed; Rev D: SART open points closed; Rev C: elution open points closed; Rev B: client and contractor added


def title(ws, text, sub):
    ws["A1"] = "%s  -  %s" % (CLIENT, text)
    ws["A1"].font = f_title
    ws["A2"] = "Contractor: %s  |  Rev %s (%s)  |  %s" % (CONTRACTOR, REV, REV_DATE, sub)
    ws["A2"].font = f_sub
    ws.sheet_view.showGridLines = False


wb = Workbook()
ws_sum = wb.active
ws_sum.title = "CAPEX Summary"
ws_in = wb.create_sheet("Inputs")
ws_fac = wb.create_sheet("WBS Factors")
ws_dir = wb.create_sheet("Directs")
ws_eq = wb.create_sheet("Equipment")
ws_inf = wb.create_sheet("Infrastructure")
ws_mto = wb.create_sheet("MTO")
ws_bas = wb.create_sheet("Basis")

# ---------------------------------------------------------------------------------------------- Inputs
title(ws_in, "Inputs - rates, factors and key assumptions",
      "Blue = input value (edit to test sensitivities). Yellow fill = key assumption. All costs in US$, Q4-2026, excl. escalation.")
head(ws_in, 4, ["Parameter", "Value", "Unit", "Basis / source"], [58, 16, 14, 92])
INPUTS = [
    ("sec", "General"),
    ("throughput", "Plant throughput (design)", 1000000, "t/a", "Design basis - 1.0 Mtpa (cip_au_cu_plant.py BASIS)", NUM, False),
    ("acc_low", "Accuracy range - low", -0.30, "", "AACE 18R-97 Class 5 typical range (-20% to -50%); -30% adopted", PCT, False),
    ("acc_high", "Accuracy range - high", 0.50, "", "AACE 18R-97 Class 5 typical range (+30% to +100%); +50% adopted", PCT, False),
    ("sec", "Direct cost factors"),
    ("freight", "Freight & logistics to site", 0.08, "of equipment", "Remote-site sea + road freight, port handling, insurance - estimator allowance", PCT, False),
    ("conc_rate", "Concrete - foundations, plinths, bunds (installed)", 1250, "US$/m3", "Incl. formwork, rebar ~110 kg/m3, labour; remote-site rate", USD, False),
    ("conc_unmod", "Concrete - unmodelled allowance", 0.30, "of MTO", "Mill & crusher mass concrete, sumps, trenches, grout not in the 3D model", PCT, False),
    ("slab_rate", "Concrete - slabs on grade 300 mm (installed)", 750, "US$/m3", "Incl. sub-base preparation, mesh, joints, sealing", USD, False),
    ("steel_rate", "Structural steel - supply, fabricate, erect, paint", 7800, "US$/t", "Platforms, stair towers, pipe racks, supports", USD, False),
    ("steel_misc", "Structural steel - connections & minor steel allowance", 0.25, "of MTO", "Connections, bracing, equipment supports not modelled", PCT, False),
    ("grating_rate", "Grating & decking (supplied & installed)", 380, "US$/m2", "Hot-dip galvanised serrated grating incl. clips & toe plates", USD, False),
    ("rail_rate", "Handrails & ladders (supplied & installed)", 260, "US$/m", "Galvanised tubular handrail, posts, kick plates; ladders incl.", USD, False),
    ("p100", "Piping - modelled lines up to DN100 (installed)", 320, "US$/m", "Incl. fittings, valves allowance, supports, testing", USD, False),
    ("p200", "Piping - modelled lines DN150-200 (installed)", 520, "US$/m", "Incl. fittings, valves allowance, supports, testing", USD, False),
    ("p300", "Piping - modelled lines DN250-300 (installed)", 780, "US$/m", "HDPE / lined steel average", USD, False),
    ("p400", "Piping - modelled lines DN350+ (installed)", 1050, "US$/m", "HDPE / lined steel average", USD, False),
    ("sec", "Indirect costs, owner's costs and contingency"),
    ("constr_ind", "Construction indirects", 0.07, "of direct", "Temporary facilities, construction power & water, cranage, site services", PCT, False),
    ("epcm", "EPCM services", 0.12, "of direct", "Engineering, procurement & construction management - typical 10-15% for this scale", PCT, True),
    ("vendor", "Vendor representatives & commissioning assistance", 0.015, "of direct", "Estimator allowance", PCT, False),
    ("spares", "Capital & commissioning spares", 0.03, "of equipment", "Estimator allowance", PCT, False),
    ("first_fills", "First fills & initial consumables", 3200000, "US$ lump", "Grinding media charge, carbon inventory, 2 months reagents, SX extractant + diluent, fuels & lubes", USD, False),
    ("owner", "Owner's costs", 0.05, "of direct", "Owner's team, permits, insurances, recruitment & training, pre-production G&A", PCT, False),
    ("contingency", "Contingency", 0.25, "of subtotal", "Class 5 concept estimate - typical 25-35% of direct + indirect + owner's", PCT, True),
]
CELL = {}
r = 5
for it in INPUTS:
    if it[0] == "sec":
        c = put(ws_in, "A%d" % r, it[1], f_bold, border=False)
        r += 1
        continue
    key, lab, val, unit, basis, fmt, keyfill = it
    put(ws_in, "A%d" % r, lab)
    put(ws_in, "B%d" % r, val, f_input, fmt, fill_key if keyfill else None)
    put(ws_in, "C%d" % r, unit)
    put(ws_in, "D%d" % r, basis)
    CELL[key] = "Inputs!$B$%d" % r
    r += 1
VAL = {it[0]: it[2] for it in INPUTS if it[0] != "sec"}

# ---------------------------------------------------------------------------------------------- WBS factors
title(ws_fac, "WBS factors - installation & bulks factored on equipment supply cost",
      "Fractions of the WBS equipment supply cost (blue = input). Concrete, steelwork, modelled piping and buildings are priced from model quantities instead.")
head(ws_fac, 4, ["WBS", "Description", "Mechanical installation", "Platework (chutes, launders)", "Piping in-area", "Electrical bulks",
                 "Instrumentation & control", "Total factor"], [8, 48, 15, 15, 13, 13, 15, 12])
for i, (w, name) in enumerate(WBS):
    rr = 5 + i
    put(ws_fac, "A%d" % rr, w)
    put(ws_fac, "B%d" % rr, name)
    for j, v in enumerate(WBS_FACTORS[w]):
        put(ws_fac, "%s%d" % ("CDEFG"[j], rr), v, f_input, FAC)
    put(ws_fac, "H%d" % rr, "=SUM(C%d:G%d)" % (rr, rr), f_norm, FAC)

# ---------------------------------------------------------------------------------------------- Equipment
title(ws_eq, "Equipment list pricing (supply, ex-works, excl. freight)",
      "All %d items of CIP_Au_Cu_equipment_list.csv. Blue = estimator's budget price. Buildings & civil items are priced on the Infrastructure sheet." % len(EQ))
head(ws_eq, 4, ["Tag", "Description", "Area", "WBS", "Size / rating", "Category", "Qty", "Unit price (US$)", "Supply cost (US$)",
                "Pricing basis"], [14, 46, 7, 7, 30, 26, 6, 15, 16, 80])
EQ_ROWS = []
for i, rrow in enumerate(EQ):
    tag, desc, area_s, size = rrow[0], rrow[1], rrow[2], rrow[3]
    area = area_s.split()[0]
    cat, q, p, basis = price(tag, desc, area, size)
    w = AREA_WBS[area]
    rr = 5 + i
    put(ws_eq, "A%d" % rr, tag)
    put(ws_eq, "B%d" % rr, desc)
    put(ws_eq, "C%d" % rr, area)
    put(ws_eq, "D%d" % rr, w)
    put(ws_eq, "E%d" % rr, size)
    put(ws_eq, "F%d" % rr, cat)
    put(ws_eq, "G%d" % rr, q, f_input, NUM)
    put(ws_eq, "H%d" % rr, p, f_input, USD)
    put(ws_eq, "I%d" % rr, "=G%d*H%d" % (rr, rr), f_norm, USD)
    put(ws_eq, "J%d" % rr, basis)
    EQ_ROWS.append((w, q * p))
EQ_LAST = 4 + len(EQ)
put(ws_eq, "H%d" % (EQ_LAST + 1), "Total", f_bold)
put(ws_eq, "I%d" % (EQ_LAST + 1), "=SUM(I5:I%d)" % EQ_LAST, f_total, USD, fill_tot)
ws_eq.freeze_panes = "C5"
ws_eq.auto_filter.ref = "A4:J%d" % EQ_LAST

# ---------------------------------------------------------------------------------------------- MTO
items = MTO["items"]
slab_items = {k: v for k, v in items.items() if k.startswith("Slab")}
slab_total = sum(v["volume_m3"] for v in slab_items.values())
title(ws_mto, "Material take-off (MTO) from the 3D model CIP_Au_Cu_Plant.FCStd",
      "Extracted by cost/mto_extract.py. Steel = modelled I-section volume x 7.85 t/m3; grating = deck volume / 0.05 m; "
      "handrail = rail volume / 0.0048 m3/m; pipe length = segment volume / (pi r^2).")
head(ws_mto, 4, ["Model group", "Area", "WBS", "Concrete (m3)", "Structural steel (t)", "Grating (m2)", "Handrail (m)",
                 "Pipe <= DN100 (m)", "Pipe DN150-200 (m)", "Pipe DN250-300 (m)", "Pipe DN350+ (m)"], [10, 62, 7, 13, 13, 12, 12, 13, 13, 13, 13])
MTO_ROWS = []
groups = sorted(MTO["groups"].items(), key=lambda kv: kv[0])
for i, (gname, q) in enumerate(groups):
    rr = 5 + i
    w = GROUP_WBS.get(gname, "1000")
    conc = q["concrete_m3"]
    note = None
    if gname == "G000":
        conc = round(conc - slab_total, 1)
        note = "Site concrete excluding slabs on grade (%.0f m3 of slabs are priced on the Infrastructure sheet)" % slab_total
    pm = q["pipe_m"]
    vals = [conc, q["steel_t"], q["grating_m2"], q["handrail_m"], pm.get("DN50", 0) + pm.get("DN100", 0), pm.get("DN150-200", 0),
            pm.get("DN250-300", 0), pm.get("DN350+", 0)]
    put(ws_mto, "A%d" % rr, gname)
    put(ws_mto, "B%d" % rr, q["label"])
    put(ws_mto, "C%d" % rr, w)
    for j, v in enumerate(vals):
        put(ws_mto, "%s%d" % ("DEFGHIJK"[j], rr), round(v, 1), f_input, NUM1, comment=note if j == 0 else None)
    MTO_ROWS.append((w, vals))
MTO_LAST = 4 + len(groups)
put(ws_mto, "B%d" % (MTO_LAST + 1), "Total", f_bold)
for j in range(8):
    col = "DEFGHIJK"[j]
    put(ws_mto, "%s%d" % (col, MTO_LAST + 1), "=SUM(%s5:%s%d)" % (col, col, MTO_LAST), f_bold, NUM1, fill_tot)
ws_mto.freeze_panes = "D5"


# ---------------------------------------------------------------------------------------------- Infrastructure
def it(name):
    return items[name]


def crest_len():
    c = it("950-TSF-001 Crest road")
    return 2 * (c["x_m"] + c["y_m"])


fence_air = it("970-FN-001 Airside perimeter fence mesh")
liner = it("950-TSF-001 HDPE liner (floor + upstream face)")
pond_liner = it("950-PD-001 Return water pond HDPE liner")
INFRA = [
    # WBS, item, qty, unit, rate, quantity source, rate basis, key?
    ("1000", "Bulk earthworks & platform preparation - plant & support precinct", 440 * 265, "m2", 14,
     "Precinct E-128..312 x N-70..195 (440 x 265 m), model extents", "Clear & grub, cut/fill, compaction", False),
    ("1000", "Site roads (sealed)", it("Roads")["plan_area_m2"] + it("Site access road (from public road, east)")["plan_area_m2"]
     + it("Substation access road")["plan_area_m2"], "m2", 65, "Model: Roads + site access + substation access road", "Pavement incl. base course & drainage", False),
    ("1000", "Haul road ROM ramp to site road (gravel)", it("Haul road (ROM ramp to site road)")["plan_area_m2"], "m2", 30,
     "Model: haul road", "Compacted gravel wearing course", False),
    ("1000", "Stormwater drainage, sediment ponds & site lighting", 1, "lump", 1200000, "Allowance", "Estimator allowance", False),
    ("1000", "Plant security fence & gates", 2 * (440 + 265), "m", 160, "Precinct perimeter", "2.4 m security fence", False),
]
for k, w in (("Slab A", "1400"), ("Slab B", "1300"), ("Slab D", "1500"), ("Slab E", "1600"), ("Slab F", "1400"), ("Slab G", "1700"),
             ("Slab H", "1700"), ("Slab I", "1200"), ("Slab J", "1100"), ("Slab K", "1100"), ("Slab L", "1800"), ("Slab M", "2100"),
             ("Slab N", "2200"), ("Slab O", "2300")):
    nm = [n for n in slab_items if n.startswith(k + " ")][0]
    rate_note = "slab_rate"
    INFRA.append((w, nm + " (slab on grade)", slab_items[nm]["volume_m3"], "m3", rate_note, "Model solid volume", "See Inputs", False))
INFRA += [
    ("1100", "ROM pad & haul truck ramp - engineered fill", it("100-PD-001 ROM pad (engineered fill)")["volume_m3"]
     + it("100-PD-002 Haul truck ramp (12.5%)")["volume_m3"], "m3", 12, "Model: ROM pad + ramp volumes", "Selected fill, placed & compacted", False),
    ("1100", "MSE reinforced-earth tipping wall (face area)", it("100-WL-001 MSE retaining wall (tipping face)")["x_m"]
     * it("100-WL-001 MSE retaining wall (tipping face)")["z_m"], "m2", 1200, "Model: wall length x height", "Panels, straps, select backfill", False),
    ("1100", "Crusher building (open sided) 100-BD-001", 13 * 17, "m2", 1400, "Equipment list 13 x 17 m", "Steel portal frame, roof, part cladding", False),
    ("1200", "Grinding mill building 160-BD-001 (clad portal frame, 22.5 m)", 36 * 30.5, "m2", 2100, "Model walls 36 x 30.5 m",
     "Heavy portal frame, crane rails, cladding (crane priced as equipment)", False),
    ("1300", "Cu concentrate filter & storage shed 210-BD-001", 20 * 14, "m2", 1500, "Model walls 20 x 14 m", "Clad steel shed, push walls", False),
    ("1500", "Gold room (secure) 420-BD-001", 14 * 12, "m2", 5500, "Model walls 14 x 12 m", "Reinforced masonry, security, HVAC, fume extraction", False),
    ("1700", "EW tankhouse 260-BD-001", 28 * 16, "m2", 2200, "Model walls 28 x 16 m", "Clad portal frame, acid-resistant floor, ventilation", False),
    ("1800", "Reagent shed 720-BD-001 (bunded)", 21 * 13, "m2", 1300, "Model walls 21 x 13 m", "Open-sided clad shed, bunded floor", False),
    ("1800", "Fire pump house 810-BD-001", 10.5 * 5.5, "m2", 1800, "Model walls 10.5 x 5.5 m", "Block-work pump house", False),
    ("1900", "Substation yard gravel & earthing grid", it("Substation yard gravel")["plan_area_m2"], "m2", 180, "Model: yard 41 x 41 m",
     "Crushed rock surfacing, buried earth grid, cable trenches", False),
    ("2000", "TSF Stage 1 perimeter embankment", it("950-TSF-001 Perimeter embankment (Stage 1, rockfill/earthfill)")["volume_m3"], "m3", 8.5,
     "Model embankment solid volume", "Load, haul, place & compact local borrow / mine rock", True),
    ("2000", "TSF HDPE liner 1.5 mm incl. GCL (floor + upstream face)", round(liner["surface_m2"] / 2.0, 0), "m2", 16,
     "Model liner surface / 2 (thin solid)", "Supply & install, QA/QC", True),
    ("2000", "TSF underdrain & seepage collection system", 1, "lump", 1500000, "Allowance", "Estimator allowance", False),
    ("2000", "TSF decant works, spillway & access", 1, "lump", 600000, "Allowance", "Estimator allowance", False),
    ("2000", "TSF crest road (8 m gravel)", round(crest_len() * 8, 0), "m2", 25, "Model crest perimeter x 8 m", "Gravel wearing course", False),
    ("2000", "Return water pond - berm earthworks", it("950-PD-001 Return water pond berm")["volume_m3"], "m3", 12, "Model berm volume", "Placed & compacted", False),
    ("2000", "Return water pond - HDPE liner", round(pond_liner["surface_m2"] / 2.0, 0), "m2", 16, "Model liner surface / 2", "Supply & install", False),
    ("2100", "Administration building 910-BD-001 (2 storeys)", 40 * 14 * 2, "m2", 3400, "Equipment list 40 x 14 m x 2 floors", "Offices, first aid, fit-out, HVAC", False),
    ("2100", "Maintenance workshop 920-BD-001", 36 * 24, "m2", 2400, "Model walls 36 x 24 m", "Portal frame, crane rails, workshop services", False),
    ("2100", "Warehouse 930-BD-001", 30 * 20, "m2", 1900, "Model walls 30 x 20 m", "Portal frame, racking, issue counter", False),
    ("2100", "Vehicle washdown bay 920-WB-001", 1, "lump", 280000, "Equipment list 13 x 6.5 m", "Slab, ramps, oil separator", False),
    ("2100", "Gatehouse 910-GH-001", 1, "lump", 180000, "Equipment list 6 x 4 m", "Modular building", False),
    ("2100", "Car park 910-CP-001 (asphalt)", it("910-CP-001 Car park (asphalt)")["plan_area_m2"], "m2", 75, "Model car park", "Asphalt, lighting", False),
    ("2100", "Laydown yard 930-LY-001 (gravel) & fence", 37 * 28 * 25 + 2 * (37 + 28) * 160, "US$", 1, "37 x 28 m + 130 m fence",
     "Gravel US$25/m2 + fence US$160/m", False),
    ("2200", "Assay laboratory building 940-BD-001", 32 * 18, "m2", 4800, "Model walls 32 x 18 m", "Lab building incl. HVAC, fume extraction ducting, services", False),
    ("2300", "Accommodation blocks 960-AB-001 (192 ensuite rooms)", 192, "room", 85000, "Equipment list: 12 blocks x 16 rooms",
     "Modular 2-storey ensuite units incl. services, installed", True),
    ("2300", "Wet mess, kitchen & dining 960-MH-001", 26 * 14, "m2", 4500, "Model walls 26 x 14 m", "Incl. commercial kitchen equipment", False),
    ("2300", "Reception & camp administration 960-RC-001", 12 * 7, "m2", 2800, "Model walls 12 x 7 m", "Modular", False),
    ("2300", "Laundry 960-LD-001", 12 * 5.5, "m2", 3200, "Model walls 12 x 5.5 m", "Incl. commercial laundry equipment", False),
    ("2300", "Gym & recreation 960-GY-001", 14 * 11, "m2", 2600, "Model walls 14 x 11 m", "Incl. fit-out", False),
    ("2300", "Swimming pool with shade sail 960-PL-001", 1, "lump", 350000, "Equipment list 12 x 5 m", "Estimator allowance", False),
    ("2300", "Multi-sports court 960-SC-001", 1, "lump", 180000, "Equipment list 26 x 16 m", "Estimator allowance", False),
    ("2300", "BBQ & recreation shelter 960-BB-001", 1, "lump", 90000, "Equipment list 16 x 9 m", "Estimator allowance", False),
    ("2300", "Camp perimeter fence 960-FN-001", 2 * (90 + 76), "m", 160, "Model fence 90 x 76 m", "Security fence + pedestrian gate", False),
    ("2300", "Camp car park & bus bay 960-CP-001", it("Camp car park & bus bay (asphalt)")["plan_area_m2"], "m2", 75, "Model car park", "Asphalt", False),
    ("2400", "Runway 09/27 sealed pavement 970-RW-001", it("970-RW-001 Runway 09/27 (sealed)")["plan_area_m2"], "m2", 110,
     "Model 2,000 x 30 m", "Flexible pavement incl. base, sealing, markings", True),
    ("2400", "Runway shoulders", it("970 runway shoulders")["plan_area_m2"] - it("970-RW-001 Runway 09/27 (sealed)")["plan_area_m2"], "m2", 40,
     "Model shoulders minus runway", "Sealed shoulders", False),
    ("2400", "Graded runway strip & RESA", it("970 graded runway strip & end safety areas")["plan_area_m2"] - it("970 runway shoulders")["plan_area_m2"],
     "m2", 5, "Model strip minus shoulders", "Grading & compaction", False),
    ("2400", "Taxiway 970-TW-001", it("970-TW-001 Taxiway (sealed)")["plan_area_m2"], "m2", 110, "Model 18 x 73 m", "Sealed pavement", False),
    ("2400", "Apron 970-AP-001 (concrete)", it("970-AP-001 Apron (concrete)")["plan_area_m2"], "m2", 160, "Model 120 x 60 m", "Concrete pavement", False),
    ("2400", "Airside path & landside car park", it("970 airside path & landside car park")["plan_area_m2"], "m2", 70, "Model", "Asphalt", False),
    ("2400", "Air terminal 970-TB-001", 30 * 12, "m2", 3800, "Model walls 30 x 12 m", "Terminal incl. screening area fit-out", False),
    ("2400", "ARFF & airport equipment shed 970-AR-001", 22 * 14, "m2", 2200, "Model walls 22 x 14 m", "Clad shed, appliance bay", False),
    ("2400", "Airside security / fauna fence 970-FN-001", 2 * (fence_air["x_m"] + fence_air["y_m"]), "m", 110, "Model fence perimeter",
     "2.4 m fauna fence + gates", False),
    ("2500", "132 kV transmission line from grid (single circuit)", 25, "km", 480000, "ASSUMED 25 km to grid connection (route not studied)",
     "Lattice towers, ACSR conductor, ROW clearing; utility connection fees excluded", True),
    ("2500", "Bore field - production bores & pump sets", 6, "bore", 180000, "Assumed 6 bores", "Drilling, casing, submersible pump, headworks", False),
    ("2500", "Raw water pipeline bore field to plant (DN250 HDPE)", 3000, "m", 320, "Assumed 3 km", "Supply, lay, bury, test", False),
    ("2500", "Communications & IT (fibre, radio, CCTV, access control)", 1, "lump", 2200000, "Allowance", "Estimator allowance", False),
    ("2500", "Plant mobile equipment fleet", 1, "lump", 4500000, "Allowance", "Loader, telehandler, 25 t crane, light vehicles, ambulance", False),
    ("2500", "Public road junction & off-site access upgrade", 2000, "m", 350, "Assumed 2 km", "Gravel road upgrade", False),
]
title(ws_inf, "Buildings, civil works & infrastructure",
      "Quantities from the 3D model (MTO) or the equipment list; blue = input rate. Yellow = key assumption.")
head(ws_inf, 4, ["WBS", "Item", "Quantity", "Unit", "Rate (US$/unit)", "Quantity source", "Cost (US$)", "Rate basis"],
     [7, 62, 13, 8, 15, 46, 16, 60])
INF_ROWS = []
for i, (w, nm, q, unit, rate, src, basis, key) in enumerate(INFRA):
    rr = 5 + i
    put(ws_inf, "A%d" % rr, w)
    put(ws_inf, "B%d" % rr, nm)
    put(ws_inf, "C%d" % rr, round(q, 1), f_input, NUM1 if q < 1000 else NUM, fill_key if key else None)
    put(ws_inf, "D%d" % rr, unit)
    if rate == "slab_rate":
        put(ws_inf, "E%d" % rr, "=" + CELL["slab_rate"], f_link, USD)
        rate_v = VAL["slab_rate"]
    else:
        put(ws_inf, "E%d" % rr, rate, f_input, USD, fill_key if key else None)
        rate_v = rate
    put(ws_inf, "F%d" % rr, src)
    put(ws_inf, "G%d" % rr, "=C%d*E%d" % (rr, rr), f_norm, USD)
    put(ws_inf, "H%d" % rr, basis)
    INF_ROWS.append((w, round(q, 1) * rate_v))
INF_LAST = 4 + len(INFRA)
put(ws_inf, "F%d" % (INF_LAST + 1), "Total", f_bold)
put(ws_inf, "G%d" % (INF_LAST + 1), "=SUM(G5:G%d)" % INF_LAST, f_total, USD, fill_tot)
ws_inf.freeze_panes = "C5"

# ---------------------------------------------------------------------------------------------- Directs
title(ws_dir, "Direct costs by WBS area (US$)",
      "Equipment from the Equipment sheet; installation & bulks factored (WBS Factors); concrete, steelwork and modelled piping from the MTO; "
      "buildings & civil from the Infrastructure sheet.")
DCOLS = ["WBS", "Description", "Equipment supply", "Freight & logistics", "Mechanical installation", "Platework", "Piping in-area (factored)",
         "Electrical bulks", "Instrumentation & control", "Concrete foundations (MTO)", "Steelwork, grating & handrail (MTO)",
         "Piping - modelled lines (MTO)", "Buildings & infrastructure", "Total direct cost"]
head(ws_dir, 4, DCOLS, [7, 44] + [15] * 12)
PY = {}   # python mirror
mto_by_w = {}
for w, vals in MTO_ROWS:
    acc = mto_by_w.setdefault(w, [0.0] * 8)
    for j in range(8):
        acc[j] += round(vals[j], 1)
for i, (w, name) in enumerate(WBS):
    rr = 5 + i
    fr = 5 + i   # same row on WBS Factors
    put(ws_dir, "A%d" % rr, w)
    put(ws_dir, "B%d" % rr, name)
    put(ws_dir, "C%d" % rr, "=SUMIFS(Equipment!$I$5:$I$%d,Equipment!$D$5:$D$%d,$A%d)" % (EQ_LAST, EQ_LAST, rr), f_link, USD)
    put(ws_dir, "D%d" % rr, "=C%d*%s" % (rr, CELL["freight"]), f_norm, USD)
    for j, col in enumerate("EFGHI"):
        put(ws_dir, "%s%d" % (col, rr), "=$C%d*'WBS Factors'!%s%d" % (rr, "CDEFG"[j], fr), f_norm, USD)
    mrange = lambda c: "MTO!$%s$5:$%s$%d" % (c, c, MTO_LAST)  # noqa: E731
    crit = "MTO!$C$5:$C$%d,$A%d" % (MTO_LAST, rr)
    put(ws_dir, "J%d" % rr, "=SUMIFS(%s,%s)*(1+%s)*%s" % (mrange("D"), crit, CELL["conc_unmod"], CELL["conc_rate"]), f_norm, USD)
    put(ws_dir, "K%d" % rr, "=SUMIFS(%s,%s)*(1+%s)*%s+SUMIFS(%s,%s)*%s+SUMIFS(%s,%s)*%s" % (
        mrange("E"), crit, CELL["steel_misc"], CELL["steel_rate"], mrange("F"), crit, CELL["grating_rate"], mrange("G"), crit, CELL["rail_rate"]),
        f_norm, USD)
    put(ws_dir, "L%d" % rr, "=SUMIFS(%s,%s)*%s+SUMIFS(%s,%s)*%s+SUMIFS(%s,%s)*%s+SUMIFS(%s,%s)*%s" % (
        mrange("H"), crit, CELL["p100"], mrange("I"), crit, CELL["p200"], mrange("J"), crit, CELL["p300"], mrange("K"), crit, CELL["p400"]),
        f_norm, USD)
    put(ws_dir, "M%d" % rr, "=SUMIFS(Infrastructure!$G$5:$G$%d,Infrastructure!$A$5:$A$%d,$A%d)" % (INF_LAST, INF_LAST, rr), f_link, USD)
    put(ws_dir, "N%d" % rr, "=SUM(C%d:M%d)" % (rr, rr), f_bold, USD)
    # python mirror
    eqv = sum(v for ww, v in EQ_ROWS if ww == w)
    fac = WBS_FACTORS[w]
    m = mto_by_w.get(w, [0.0] * 8)
    row = [eqv, eqv * VAL["freight"]] + [eqv * f_ for f_ in fac] + [
        m[0] * (1 + VAL["conc_unmod"]) * VAL["conc_rate"],
        m[1] * (1 + VAL["steel_misc"]) * VAL["steel_rate"] + m[2] * VAL["grating_rate"] + m[3] * VAL["rail_rate"],
        m[4] * VAL["p100"] + m[5] * VAL["p200"] + m[6] * VAL["p300"] + m[7] * VAL["p400"],
        sum(v for ww, v in INF_ROWS if ww == w)]
    PY[w] = row + [sum(row)]
D_LAST = 4 + len(WBS)
put(ws_dir, "B%d" % (D_LAST + 1), "TOTAL", f_total, fill=fill_tot)
for col in "CDEFGHIJKLMN":
    put(ws_dir, "%s%d" % (col, D_LAST + 1), "=SUM(%s5:%s%d)" % (col, col, D_LAST), f_total, USD, fill_tot)
ws_dir.freeze_panes = "C5"

# ---------------------------------------------------------------------------------------------- Summary
title(ws_sum, "Cu-Au CIP Concentrator (1.0 Mtpa) - Capital Cost Estimate (CAPEX)",
      "AACE Class 5 concept estimate, US$ Q4-2026, excl. escalation & taxes. Built from the 3D model quantities and the equipment list "
      "(cost/make_cost_estimate.py). Blue inputs on the Inputs, WBS Factors, Equipment and Infrastructure sheets drive every total.")
head(ws_sum, 4, ["WBS", "Area", "Direct cost (US$)", "% of direct"], [9, 50, 18, 12])
for i, (w, name) in enumerate(WBS):
    rr = 5 + i
    put(ws_sum, "A%d" % rr, w)
    put(ws_sum, "B%d" % rr, name)
    put(ws_sum, "C%d" % rr, "=Directs!N%d" % (5 + i), f_link, USD)
    put(ws_sum, "D%d" % rr, "=IF($C$21=0,0,C%d/$C$21)" % rr, f_norm, PCT)
put(ws_sum, "B21", "TOTAL DIRECT COST", f_total, fill=fill_tot)
put(ws_sum, "C21", "=SUM(C5:C20)", f_total, USD, fill_tot)
put(ws_sum, "D21", "=SUM(D5:D20)", f_bold, PCT, fill_tot)
lines = [
    (23, "Construction indirects", "=C21*%s" % CELL["constr_ind"], "% of direct", CELL["constr_ind"]),
    (24, "EPCM services", "=C21*%s" % CELL["epcm"], "% of direct", CELL["epcm"]),
    (25, "Vendor representatives & commissioning", "=C21*%s" % CELL["vendor"], "% of direct", CELL["vendor"]),
    (26, "Capital & commissioning spares", "=Directs!C21*%s" % CELL["spares"], "% of equipment", CELL["spares"]),
    (27, "First fills & initial consumables", "=%s" % CELL["first_fills"], "lump sum", None),
]
put(ws_sum, "A22", "Indirect costs", f_bold, border=False)
for rr, lab, fml, basis, ref in lines:
    put(ws_sum, "B%d" % rr, lab)
    put(ws_sum, "C%d" % rr, fml, f_norm, USD)
    put(ws_sum, "D%d" % rr, ("=" + ref) if ref else basis, f_link if ref else f_norm, PCT if ref else None)
put(ws_sum, "B28", "TOTAL INDIRECT COST", f_bold, fill=fill_tot)
put(ws_sum, "C28", "=SUM(C23:C27)", f_bold, USD, fill_tot)
put(ws_sum, "B29", "Owner's costs")
put(ws_sum, "C29", "=C21*%s" % CELL["owner"], f_norm, USD)
put(ws_sum, "D29", "=" + CELL["owner"], f_link, PCT)
put(ws_sum, "B30", "Subtotal before contingency", f_bold, fill=fill_tot)
put(ws_sum, "C30", "=C21+C28+C29", f_bold, USD, fill_tot)
put(ws_sum, "B31", "Contingency")
put(ws_sum, "C31", "=C30*%s" % CELL["contingency"], f_norm, USD)
put(ws_sum, "D31", "=" + CELL["contingency"], f_link, PCT)
put(ws_sum, "B32", "TOTAL CAPITAL COST ESTIMATE", Font(name=F, size=12, bold=True, color="FFFFFF"), fill=fill_head)
put(ws_sum, "C32", "=C30+C31", Font(name=F, size=12, bold=True, color="FFFFFF"), USD, fill_head)
put(ws_sum, "B34", "Accuracy range - low")
put(ws_sum, "C34", "=C32*(1+%s)" % CELL["acc_low"], f_norm, USD)
put(ws_sum, "D34", "=" + CELL["acc_low"], f_link, PCT)
put(ws_sum, "B35", "Accuracy range - high")
put(ws_sum, "C35", "=C32*(1+%s)" % CELL["acc_high"], f_norm, USD)
put(ws_sum, "D35", "=" + CELL["acc_high"], f_link, PCT)
put(ws_sum, "B36", "Capital intensity (US$ per annual tonne of plant feed)")
put(ws_sum, "C36", "=IF(%s=0,0,C32/%s)" % (CELL["throughput"], CELL["throughput"]), f_bold, '$#,##0.0')
put(ws_sum, "B37", "Process plant only - WBS 1100 to 1800 incl. share of indirects (US$)")
put(ws_sum, "C37", "=SUM(C6:C13)*IF(C21=0,0,C32/C21)", f_norm, USD)

# discipline breakdown
put(ws_sum, "F4", "Direct cost by discipline", f_head, fill=fill_head)
put(ws_sum, "G4", "US$", f_head, fill=fill_head)
put(ws_sum, "H4", "%", f_head, fill=fill_head)
ws_sum.column_dimensions["F"].width = 40
ws_sum.column_dimensions["G"].width = 16
ws_sum.column_dimensions["H"].width = 9
for k, col in enumerate("CDEFGHIJKLM"):
    rr = 5 + k
    put(ws_sum, "F%d" % rr, DCOLS[2 + k])
    put(ws_sum, "G%d" % rr, "=Directs!%s21" % col, f_link, USD)
    put(ws_sum, "H%d" % rr, "=IF($C$21=0,0,G%d/$C$21)" % rr, f_norm, PCT)
put(ws_sum, "F16", "Total direct cost", f_bold, fill=fill_tot)
put(ws_sum, "G16", "=SUM(G5:G15)", f_bold, USD, fill_tot)
put(ws_sum, "H16", "=SUM(H5:H15)", f_bold, PCT, fill_tot)
put(ws_sum, "F17", "Check: equals WBS total", f_sub, border=False)
put(ws_sum, "G17", '=IF(ABS(G16-C21)<1,"OK","CHECK")', f_bold, border=False)

ch = BarChart()
ch.type = "bar"
ch.style = 10
ch.title = "Direct cost by WBS area (US$)"
ch.y_axis.title = "US$"
ch.y_axis.numFmt = '$#,##0,,"M"'
data = Reference(ws_sum, min_col=3, min_row=4, max_row=20)
cats = Reference(ws_sum, min_col=2, min_row=5, max_row=20)
ch.add_data(data, titles_from_data=True)
ch.set_categories(cats)
ch.legend = None
ch.height, ch.width = 11.5, 22
ch.roundedCorners = False
ch.x_axis.delete = False
ch.y_axis.delete = False
ch.x_axis.scaling.orientation = "maxMin"
ws_sum.add_chart(ch, "F20")
ws_sum.freeze_panes = "A5"

# ---------------------------------------------------------------------------------------------- Basis
title(ws_bas, "Basis of estimate, methodology and exclusions", "Read with the README (section 'Capital cost estimate').")
ws_bas.column_dimensions["A"].width = 150
BASIS = [
    ("Scope", None),
    ("Complete 1.0 Mtpa Cu-Au concentrator as modelled in CIP_Au_Cu_Plant.FCStd: crushing, SABC grinding, gravity/ILR, Cu flotation, leach/CIP, "
     "elution & gold room, SART, oxide Cu acid leach/CCD/SX-EW, reagents, water, 132/11 kV power, TSF Stage 1, administration, workshop, "
     "warehouse, assay laboratory, 192-room camp and 2,000 m airstrip.", None),
    ("No open pit, mining fleet, pre-strip or mine development is included (out of scope, as instructed).", None),
    ("Estimate class & accuracy", None),
    ("AACE International Class 5 (concept screening), expected accuracy -30% / +50%. Base date Q4-2026, US$. No escalation, no foreign exchange "
     "allowance, no taxes / duties / VAT.", None),
    ("Methodology", None),
    ("1. Equipment: every item of the model's equipment list priced individually (Equipment sheet) - explicit budget prices for major items, "
     "parametric rules for tanks (plate mass), thickeners (diameter), conveyors (length x width), pumps (service), transformers (MVA).", None),
    ("2. Factored bulks: mechanical installation, platework, in-area piping, electrical bulks and instrumentation as fractions of WBS equipment "
     "cost (WBS Factors sheet), differentiated by circuit (comminution lower piping, hydrometallurgy higher).", None),
    ("3. Model quantities (MTO sheet): concrete, structural steel, grating, handrail and long pipelines measured from the 3D model and priced at "
     "installed unit rates, with allowances for unmodelled concrete (+30%) and minor steel (+25%).", None),
    ("4. Buildings, civil works, TSF, camp, airstrip and off-site items priced on the Infrastructure sheet from model / equipment-list "
     "quantities x unit rates.", None),
    ("5. Indirects, owner's costs and contingency as percentages (Inputs sheet); contingency applied to direct + indirect + owner's costs.", None),
    ("Key assumptions (yellow cells)", None),
    ("132 kV grid connection: 25 km single-circuit line assumed (route not studied); utility connection fees excluded.", None),
    ("TSF embankment from local borrow / mine rock at US$8.5/m3; HDPE liner US$16/m2 incl. GCL; Stage 1 only.", None),
    ("Camp: 192 modular ensuite rooms at US$85k/room installed; airstrip pavement US$110/m2.", None),
    ("Rates are estimator's concept-level benchmarks for remote-site mineral processing projects, not vendor quotations. "
     "Replace with vendor budget quotes at the next study phase (AACE Class 4).", None),
    ("Exclusions", None),
    ("Mining (open pit, fleet, pre-strip), land acquisition & compensation, resettlement, sustaining capital (TSF raises, camp expansion), "
     "closure & rehabilitation, working capital, financing costs, escalation, currency fluctuation, import duties & taxes, "
     "utility connection charges, exploration and feasibility study costs.", None),
    ("Operating cost estimate (OPEX)", None),
    ("Concept level (+/-30 %), steady-state year, US$ Q4-2026 real, plant-gate. Power from specific energy by area (kWh/t) plus fixed loads "
     "x grid tariff; grinding media, reagents and consumables from consumption per tonne x delivered price; owner-operated workforce of "
     "the OPEX Labour sheet; maintenance as % of the CAPEX equipment and other direct cost; camp and FIFO from headcount; G&A fixed; "
     "insurance as % of total capital.", None),
    ("Ore mix: 50 % of feed in mode B and 20 % in mode C (acid leach + SX-EW) are assumptions (yellow on OPEX Inputs) - update from the "
     "mine plan. Excludes mining, ore haulage, product transport, TC/RC and refining, royalties and sustaining capital.", None),
    ("Financial model (NPV / IRR)", None),
    ("Unlevered, 100 % equity, real US$ (Q4-2026), annual periods: 2 construction years, 12 production years, closure in year 13; "
     "end-of-year discounting to the start of construction. Revenue from blended grades by operating mode x recoveries x long-term "
     "prices, less refining, TC/RC and transport; royalty on NSR; contract mining cost (the open pit itself is outside the design scope); "
     "plant OPEX linked to the OPEX estimate; initial capital linked to the CAPEX estimate; straight-line tax depreciation with loss "
     "carry-forward. Grades, prices, mining cost, royalty and tax rate are ASSUMPTIONS (yellow) pending a resource model and fiscal review.", None),
    ("Project execution schedule", None),
    ("CPM network of studies, approvals, engineering, procurement, construction, commissioning and ramp-up (Schedule sheet, live "
     "forward/backward pass). Capital is spread by activity share with procurement paid 20 % at order / 70 % over fabrication & delivery / "
     "10 % retention; the resulting construction-year split drives the financial model's initial-capital phasing.", None),
    ("Risk register", None),
    ("38 risks scored 5 x 5 (likelihood x consequence) before and after mitigation, with owners and next actions. Discrete execution "
     "risks carry triangular cost and delay ranges; a Monte Carlo QRA (cost/risks.py) compares the P80 risk cost with the contingency. "
     "Market, grade and cost-estimate risks are shown as NPV impacts linked to the Sensitivity sheet.", None),
    ("Overlap note", None),
    ("Main inter-area process lines modelled on the pipe racks are priced from the MTO in WBS 1800 in addition to the in-area factored piping; "
     "the possible small overlap is within the Class 5 accuracy.", None),
]
rr = 4
for txt, _ in BASIS:
    hdr = len(txt) < 40
    c = ws_bas.cell(row=rr, column=1, value=txt)
    c.font = f_bold if hdr else f_norm
    c.alignment = Alignment(wrap_text=True, vertical="top")
    if not hdr:
        ws_bas.row_dimensions[rr].height = 15 * (1 + len(txt) // 150)
    rr += 1 if not hdr else 1

# ---------------------------------------------------------------------------------------------- python mirror totals
tdc = sum(v[-1] for v in PY.values())
eq_tot = sum(v[0] for v in PY.values())
ind = tdc * (VAL["constr_ind"] + VAL["epcm"] + VAL["vendor"]) + eq_tot * VAL["spares"] + VAL["first_fills"]
own = tdc * VAL["owner"]
sub = tdc + ind + own
cont = sub * VAL["contingency"]
total = sub + cont
check = {"directs_by_wbs": {w: round(v[-1]) for w, v in PY.items()}, "equipment": round(eq_tot), "total_direct": round(tdc),
         "indirects": round(ind), "owners": round(own), "contingency": round(cont), "total": round(total),
         "low": round(total * (1 + VAL["acc_low"])), "high": round(total * (1 + VAL["acc_high"])),
         "intensity": round(total / VAL["throughput"], 1),
         "by_discipline": [round(sum(v[k] for v in PY.values())) for k in range(11)]}
# ---------------------------------------------------------------------------------------------- OPEX sheets
HELP = dict(put=put, head=head, title=title, f_bold=f_bold, f_norm=f_norm, f_input=f_input, f_link=f_link, f_total=f_total, f_sub=f_sub,
            fill_key=fill_key, fill_tot=fill_tot, fill_head=fill_head, f_head=f_head, USD=USD, NUM=NUM, NUM1=NUM1, PCT=PCT,
            capex={"throughput": VAL["throughput"], "equipment": eq_tot, "total_direct": tdc, "total": total},
            throughput_cell=CELL["throughput"])
opex_res = add_opex(wb, HELP)
ocells, opy = opex_res.pop("_cells"), opex_res.pop("_py")
check["opex"] = opex_res
sched_res = add_schedule(wb, dict(HELP, py_capex=total))
check["schedule"] = {k: v for k, v in sched_res.items() if k != "c1_cell"}
mto_tot = {"concrete_m3": sum(round(v[0], 1) for _, v in MTO_ROWS), "steel_t": sum(round(v[1], 1) for _, v in MTO_ROWS)}
cl_links_py = CLO.py_links(mto_tot, eq_tot, OPX.LABOUR, slab_total)
cl_total_py = CLO.compute(CLO.input_values(CLO.model_quantities(), cl_links_py))["total"]
HELP2 = dict(HELP, opex_cells=ocells, py=dict(opy, capex=total, ph1=sched_res["split"][0], clos=cl_total_py),
             sched_c1_cell=sched_res["c1_cell"], closure_cell=CLO.TOTAL_CELL)
fin_res = add_finance(wb, HELP2)
fin_res.pop("rows")
fin_links, fin_py = fin_res.pop("_links"), fin_res.pop("_py")
risk_res = add_risks(wb, dict(HELP, mc=monte_carlo()))
check["risks"] = risk_res
wat_res = add_water(wb, dict(HELP, fin=fin_links, fin_py=fin_py, opex_py=opy))
check["water"] = wat_res
es_res = add_esia(wb, dict(HELP, fin=fin_links, fin_py=fin_py, opex_py=opy, opex_res=opex_res, water=wat_res))
check["esia"] = es_res
cl_res = CLO.add_closure(wb, dict(HELP, es_cells=es_res["_cells"], mto_total_row=MTO_LAST + 1, links_py=cl_links_py,
                                  first_gold_year=2027 + sched_res["first_gold"] // 12, fm_ore_row=fin_links["rows"]["ore"],
                                  fin_lom_years=sum(1 for x in fin_res["annual"]["ore"] if x > 0)))
assert abs(cl_res["total"] - cl_total_py) < 1e-6
check["closure"] = cl_res
check["finance"] = {k: (v if not isinstance(v, dict) else v) for k, v in fin_res.items()}
order = ["CAPEX Summary", "OPEX Summary", "Financial Model", "Sensitivity", "Schedule", "Risk Summary", "Risk Register", "E&S Summary", "E&S Impacts", "E&S Management", "Water Balance", "Water Management", "Closure Estimate", "Closure Plan", "Inputs", "WBS Factors", "Directs", "Equipment",
         "Infrastructure", "MTO", "OPEX Inputs", "OPEX Power", "OPEX Consumables", "OPEX Labour", "Financial Inputs", "Sensitivity Calc",
         "Schedule Cashflow", "Basis"]
wb._sheets = [wb[n] for n in order]
wb.active = 0

for ws in wb.worksheets:
    ws.sheet_properties.pageSetUpPr = None
    for row in ws.iter_rows():
        for c in row:
            if c.font is None or c.font.name != F:
                c.font = Font(name=F, size=c.font.size if c.font else 10, bold=c.font.bold if c.font else False,
                              italic=c.font.italic if c.font else False, color=c.font.color if c.font else None)
for ws in wb.worksheets:
    ws.oddHeader.left.text = "Client: " + CLIENT
    ws.oddHeader.center.text = "&A"
    ws.oddHeader.right.text = "Contractor: " + CONTRACTOR
    ws.oddFooter.left.text = "Cu-Au CIP Concentrator (1.0 Mtpa) - concept design, Rev %s (%s)" % (REV, REV_DATE)
    ws.oddFooter.right.text = "Page &P of &N"
wb.properties.title = "%s - Cu-Au CIP Concentrator (1.0 Mtpa) - cost estimate and project model, Rev %s" % (CLIENT, REV)
wb.properties.subject = "Client: %s; Contractor: %s" % (CLIENT, CONTRACTOR)
wb.properties.creator = "%s (contractor) - prepared with Claude (AI)" % CONTRACTOR
wb.properties.keywords = "CIP; gold; copper; CAPEX; OPEX; NPV; Zambia"
wb.calculation.fullCalcOnLoad = True
wb.save(OUT)

json.dump(check, open(os.path.join(HERE, "capex_check.json"), "w"), indent=1)
print("wrote", OUT)
print("TOTAL DIRECT  US$ %.1f M" % (tdc / 1e6))
print("INDIRECTS     US$ %.1f M" % (ind / 1e6))
print("OWNER'S       US$ %.1f M" % (own / 1e6))
print("CONTINGENCY   US$ %.1f M" % (cont / 1e6))
print("TOTAL CAPEX   US$ %.1f M  (%.0f - %.0f)" % (total / 1e6, total * 0.7 / 1e6, total * 1.5 / 1e6))
for w, name in WBS:
    print("  %s %-48s %7.1f" % (w, name, PY[w][-1] / 1e6))
