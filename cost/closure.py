# -*- coding: utf-8 -*-
"""
Closure & rehabilitation plan for the CIP Au-Cu concentrator - conceptual closure plan (ICMM Integrated Mine Closure good
practice, IFC PS1 / EHS Mining, GISTM for the TSF).

  * bottom-up closure cost estimate (concept, -30 % / +50 %) with quantities from the 3D model (MTO, equipment list, TSF
    geometry), the E&S land-disturbance table and the OPEX labour sheet; the total feeds the financial model's closure cost;
  * closure objectives, completion criteria and post-closure land use by domain;
  * closure schedule (progressive rehabilitation -> decommissioning -> rehabilitation -> post-closure monitoring ->
    relinquishment) and the financial-assurance build-up.

Pure python data + mirror (also used by drawings/tools/make_closure.py on FreeCAD's python).
add_closure(wb, h) writes the 'Closure Estimate' and 'Closure Plan' sheets.
"""
import csv
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOTAL_CELL = "'Closure Estimate'!$F$8"          # fixed: linked from 'Financial Inputs' (closure & rehabilitation)

CN_AREAS = ("170", "300", "310", "320", "400", "410", "420", "600", "700")
ACID_AREAS = ("250", "260")
BLDG_TAGS = ("-BD-", "-EH-", "-CR-", "-SR-", "-GH-", "-GY-", "-MH-", "-AR-", "-TB-")
CAMP_ROOMS, ROOM_M2 = 192, 20.0


# ------------------------------------------------------------------------------------------------ model quantities
def model_quantities():
    """Tank / thickener inventory and building areas from the equipment list; TSF and airstrip geometry from the generator."""
    q = {"tank_cn": 0.0, "tank_acid": 0.0, "tank_area": 0.0, "bldg": CAMP_ROOMS * ROOM_M2, "n_tanks": 0}
    pat_t = re.compile(r"D\s?(\d+(?:\.\d+)?)\s?x\s?H\s?(\d+(?:\.\d+)?)")
    pat_th = re.compile(r"D(\d+(?:\.\d+)?) m x (\d+(?:\.\d+)?) m sidewall")
    pat_b = re.compile(r"(\d+(?:\.\d+)?)\s?x\s?(\d+(?:\.\d+)?) m")
    for r in csv.reader(open(os.path.join(ROOT, "CIP_Au_Cu_equipment_list.csv"))):
        if r[0] == "Tag":
            continue
        tag, size = r[0], r[3]
        m = pat_t.search(size) or pat_th.search(size)
        if m:
            D, H = float(m.group(1)), float(m.group(2))
            vol = math.pi / 4 * D * D * H
            q["tank_area"] += math.pi * D * H + 2 * math.pi / 4 * D * D
            q["n_tanks"] += 1
            pre = tag.split("-")[0]
            if pre in CN_AREAS:
                q["tank_cn"] += vol
            elif pre in ACID_AREAS:
                q["tank_acid"] += vol
            continue
        if any(t in tag for t in BLDG_TAGS) and tag != "960-AB-001":
            mb = pat_b.search(size)
            if mb:
                storeys = 2 if "2 storeys" in size else 1
                q["bldg"] += float(mb.group(1)) * float(mb.group(2)) * storeys
    src = open(os.path.join(ROOT, "cip_au_cu_plant.py")).read()
    toe = [float(x) for x in re.search(r"^TOE = \(([^)]*)\)", src, re.M).group(1).split(",")]
    ht, ds, cw, us = [float(x) for x in re.search(r"^H_T, DS, CW, US, T_LVL = ([^\n]*)", src, re.M).group(1).split(",")[:4]]
    L, W = toe[2] - toe[0], toe[3] - toe[1]
    crout = (L - 2 * ht * ds) * (W - 2 * ht * ds)
    crin = (L - 2 * (ht * ds + cw)) * (W - 2 * (ht * ds + cw))
    q["tsf_top"] = crin / 10000.0
    q["tsf_slope"] = (L * W - crout) / 10000.0
    rx0, rx1, ryc, rw = [float(x) for x in re.search(r"^RX0, RX1, RYC, RW = ([^\n]*)", src, re.M).group(1).split(",")]
    q["seal"] = (rx1 - rx0) * rw + 18.0 * (ryc - rw / 2 - 292.0) + 120.0 * 60.0       # runway + taxiway + apron (model)
    mto = os.path.join(HERE, "mto.json")
    import json
    items = json.load(open(mto))["items"]
    q["fill"] = sum(v["volume_m3"] for k, v in items.items() if k.startswith("100-PD-00"))
    return q


# key, label, value (number | 'L:<link>' | 'M:<model key>'), unit, basis, format, key assumption
CL_INPUTS = [
    ("sec", "Quantities"),
    ("tank_cn", "Cyanide-circuit tank & thickener volume", "M:tank_cn", "m3", "Equipment list (areas 170, 300-420, 600, 700)", "num", False),
    ("tank_acid", "Acid leach, CCD & SX-EW tank & thickener volume", "M:tank_acid", "m3", "Equipment list (areas 250, 260)", "num", False),
    ("tank_area", "Tank & thickener steel surface (shell + floor + roof)", "M:tank_area", "m2", "Equipment list sizes", "num", False),
    ("equip", "Mechanical equipment supply cost", "L:equip", "US$", "CAPEX Directs", "usd", False),
    ("steel", "Structural steel", "L:steel", "t", "MTO from the 3D model", "num1", False),
    ("conc", "Concrete - foundations, plinths, walls", "L:conc", "m3", "MTO from the 3D model", "num1", False),
    ("slab", "Concrete - slabs on grade", "P:slab", "m3", "3D model (priced on the Infrastructure sheet)", "num1", False),
    ("conc_rm", "Share of foundation concrete broken out (above 0.5 m below grade)", 0.60, "of total", "Deeper footings left in place; slabs all removed",
     "pct", False),
    ("bldg", "Building floor area (incl. camp rooms)", "M:bldg", "m2", "Equipment list + 192 rooms x 20 m2", "num", False),
    ("fill", "ROM pad and ramp engineered fill to reshape", "M:fill", "m3", "Model items 100-PD-001/002", "num", False),
    ("soil", "Contaminated soil to excavate and treat", 3000, "m3", "Allowance (workshop, fuel farms, reagent areas)", "num", False),
    ("tsf_top", "TSF top surface to cover", "M:tsf_top", "ha", "Model TSF inner crest (final TSF on the Stage 1 footprint)", "num1", False),
    ("cap_t", "Cover: capillary break thickness", 0.3, "m", "Store-and-release cover concept", "num2", False),
    ("grow_t", "Cover: growth medium + topsoil thickness", 0.7, "m", "Store-and-release cover concept", "num2", True),
    ("tsf_slope", "TSF outer embankment slopes", "M:tsf_slope", "ha", "Model TSF toe to outer crest", "num1", False),
    ("seal", "Airstrip sealed surfaces (runway, taxiway, apron)", "M:seal", "m2", "Model airstrip geometry", "num", False),
    ("land_plant", "Plant, infrastructure & camp footprint", "L:land_plant", "ha", "E&S land table", "num1", False),
    ("land_air", "Airstrip footprint", "L:land_air", "ha", "E&S land table", "num1", False),
    ("land_road", "Roads & corridors", "L:land_road", "ha", "E&S land table", "num1", False),
    ("land_all", "All facility areas (revegetation maintenance)", "L:land_all", "ha", "E&S land table subtotal", "num1", False),
    ("landfill", "Site landfill to cap", 1.0, "ha", "Allowance", "num1", False),
    ("head", "Operations workforce at closure", "L:head", "people", "OPEX Labour", "num", False),
    ("payroll", "Annual payroll", "L:payroll", "US$/a", "OPEX Labour", "usd", False),
    ("sec", "Assumptions"),
    ("sev_m", "Severance", 3, "months of pay", "Assumed; confirm against labour law", "num1", False),
    ("seep_y", "Seepage collection & passive treatment after closure", 5, "years", "Until seepage meets criteria", "num", False),
    ("pc1", "Post-closure monitoring - active period", 5, "years", "Monitoring + care & maintenance", "num", True),
    ("pc2", "Post-closure monitoring - passive period", 5, "years", "Reduced frequency", "num", False),
    ("ind", "Owner's closure team, engineering & EPCM", 0.12, "of direct cost", "Typical 10-15 %", "pct", False),
    ("cont", "Contingency", 0.30, "of direct + indirect", "Conceptual closure estimate", "pct", True),
    ("salv", "Salvage value of equipment (memo, not credited)", 0.05, "of supply cost", "Regulators rarely accept salvage credit", "pct", False),
    ("prog_rate", "Progressive rehabilitation rate (memo)", 18000, "US$/ha", "Construction-disturbed areas; paid from OPEX", "usd", False),
    ("allow_ha", "Construction-disturbed area rehabilitated progressively", "L:allow_ha", "ha", "E&S construction allowance", "num1", False),
]

DOMAINS = [("A", "Decommissioning & demolition"), ("B", "Tailings storage facility & water"), ("C", "Land rehabilitation"),
           ("D", "Post-closure monitoring & maintenance"), ("E", "Social transition")]

# domain, item, quantity expression (input keys), unit, rate (number or expression), rate unit, basis
LINES = [
    ("A", "Flush, neutralise and test cyanide-circuit tanks and thickeners", "tank_cn", "m3", 15, "US$/m3",
     "Leach, CIP, detox, elution, SART, cyanide make-up; residues to the TSF"),
    ("A", "Flush and neutralise acid leach, CCD and SX-EW tanks", "tank_acid", "m3", 15, "US$/m3", "Organic recovered for sale or incineration"),
    ("A", "Wash down and test pipework, sumps, bunds and pipe racks", "1", "lot", 350000, "US$", "Allowance"),
    ("A", "Remove residual reagents, fuels and hydrocarbons", "1", "lot", 400000, "US$", "Return to suppliers / licensed disposal"),
    ("A", "Remove mechanical equipment (mills, crushers, cells, pumps, filters)", "equip", "US$", 0.025, "of supply cost",
     "Cranage and transport; salvage shown as a memo"),
    ("A", "Demolish tanks, thickeners and platework", "tank_area", "m2", 35, "US$/m2", "Cut and load; scrap credit not taken"),
    ("A", "Demolish structural steel, grating and handrail", "steel", "t", 220, "US$/t", "Model MTO"),
    ("A", "Demolish buildings (cladding, services, modules)", "bldg", "m2", 70, "US$/m2", "Frames counted in structural steel"),
    ("A", "Break out concrete to 0.5 m below grade and bury on site", "conc*conc_rm+slab", "m3", 90, "US$/m3", "Inert rubble buried in the plant footprint"),
    ("A", "Electrical: transformers, switchgear, e-houses, cables, 11 kV lines", "1", "lot", 750000, "US$",
     "132 kV line handed back to the utility"),
    ("A", "Contaminated-soil assessment", "1", "lot", 150000, "US$", "Phase 1 / 2 site assessment"),
    ("A", "Excavate and treat contaminated soil", "soil", "m3", 120, "US$/m3", "Bioremediation pad or licensed landfill"),
    ("B", "Dewater the decant pond and manage pore water", "1", "lot", 400000, "US$", "Pump to evaporation / treatment, 12 months"),
    ("B", "TSF cover - capillary break (rock / gravel)", "tsf_top*10000*cap_t", "m3", 12, "US$/m3", "Waste rock or borrow, load-haul-place"),
    ("B", "TSF cover - growth medium and topsoil", "tsf_top*10000*grow_t", "m3", 6, "US$/m3", "Topsoil stockpiles and borrow"),
    ("B", "Embankment outer slopes - rock mulch, erosion control, seeding", "tsf_slope*10000", "m2", 5, "US$/m2", ""),
    ("B", "Closure spillway (rock-lined, PMF capacity)", "1", "lot", 1200000, "US$", "No ponding or overtopping after closure"),
    ("B", "Remove tailings and return water pipelines and decant barge; remove pond liner and backfill", "1", "lot", 350000, "US$", ""),
    ("B", "Seepage collection and passive treatment wetland", "seep_y", "years", 350000, "US$/a", "Underdrain and seepage sump to a wetland"),
    ("C", "Plant, infrastructure and camp - rip, reshape, topsoil, seed", "land_plant", "ha", 18000, "US$/ha", "E&S land table"),
    ("C", "Reshape the ROM pad, ramp and terraces to a free-draining landform", "fill", "m3", 4, "US$/m3", "Model items 100-PD-001/002"),
    ("C", "Airstrip - rip sealed surfaces", "seal", "m2", 4, "US$/m2", "Credit if transferred to the local authority"),
    ("C", "Airstrip graded strip and apron - reshape, topsoil, seed", "land_air", "ha", 8000, "US$/ha", ""),
    ("C", "Roads and corridors - rip and seed", "land_road", "ha", 10000, "US$/ha", "Public access road retained"),
    ("C", "Cap and close the site landfill", "landfill", "ha", 150000, "US$/ha", "Allowance"),
    ("C", "Revegetation maintenance and weed control (3 years)", "land_all*3", "ha-years", 1500, "US$/ha/a", "All facility areas"),
    ("D", "Monitoring - active period (groundwater, surface water, TSF instruments, vegetation)", "pc1", "years", 450000, "US$/a", ""),
    ("D", "Monitoring - passive period", "pc2", "years", 150000, "US$/a", ""),
    ("D", "Care and maintenance: security, erosion repair, spillway upkeep", "pc1+pc2", "years", 150000, "US$/a", ""),
    ("D", "Decommission monitoring bores and bore field wells", "1", "lot", 80000, "US$", "Grout and cap at relinquishment"),
    ("E", "Workforce severance", "payroll", "US$/a", "sev_m/12", "of annual payroll", "Months of pay per employee"),
    ("E", "Retraining, redeployment and small-business support", "head", "people", 3000, "US$/person", "Workers and local suppliers"),
    ("E", "Community transition programme and handover of social infrastructure", "1", "lot", 1000000, "US$", "Two years"),
]

# domain, closure objective, completion criteria, post-closure land use, verification
OBJECTIVES = [
    ("Process plant & infrastructure", "Safe, stable, free-draining site with no buildings or contamination left",
     "Structures removed to 0.5 m below grade; soils meet agreed criteria; no hazardous materials on site", "Native vegetation / grazing",
     "Demolition records, soil sampling, disposal certificates"),
    ("Tailings storage facility", "Physically, chemically and ecologically stable landform that needs no active care",
     "Static FoS >= 1.5; closure spillway passes the PMF; cover in place; no ponded water; GISTM closure review", "Fenced native vegetation",
     "Dam safety review, piezometers, survey, inspections"),
    ("Water", "No adverse effect on downstream surface water or groundwater users",
     "Seepage and groundwater meet agreed criteria at compliance points for 3 consecutive years", "Unchanged downstream uses",
     "Monitoring bores, surface water sampling"),
    ("Land & vegetation", "Self-sustaining vegetation similar to local analogue sites",
     "Cover and species within agreed ranges of analogue sites; erosion stable after two wet seasons", "Native vegetation / grazing",
     "Vegetation surveys against analogue sites"),
    ("Airstrip, roads & services", "Removed and rehabilitated, or formally transferred to a new owner",
     "Signed transfer agreements, or surfaces ripped and revegetated", "Community use if transferred", "Transfer deeds or rehab records"),
    ("Social", "Workers, suppliers and communities transition without lasting hardship",
     "Severance paid; retraining delivered; community programmes run by local institutions; grievances closed", "-",
     "Social closure audit, grievance register"),
    ("Monitoring & relinquishment", "Lease relinquished with no residual liability",
     "All criteria met and signed off by the regulator; bores decommissioned", "As above", "Regulator sign-off"),
]

# phase, start offset key, start add, end offset key, end add, activities
#   offsets: 'abs' (absolute year), 'fg' (first-gold year), 'cl' (closure year = fg + production years)
PHASES = [
    ("Conceptual closure plan (in the ESIA)", "abs", 2027, "abs", 2028, "Closure vision, objectives, conceptual cost; stakeholder input"),
    ("Progressive rehabilitation - construction areas", "fg", 0, "fg", 2, "Laydown, borrow pits and construction camp rehabilitated"),
    ("Progressive revegetation - TSF outer slopes", "fg", 3, "cl", -1, "After each raise (years 4 and 8)"),
    ("Closure plan updates (every 3 years)", "fg", 0, "cl", -6, "Cost and criteria refined; trials of cover and revegetation"),
    ("Detailed closure plan & engineering", "cl", -5, "cl", -2, "Final landform, cover design, demolition plan; regulator approval"),
    ("Workforce & community transition", "cl", -2, "cl", 0, "Retrenchment plan, retraining, supplier and community programmes"),
    ("Decommissioning & demolition", "cl", 0, "cl", 0, "Decontaminate, remove equipment, demolish, remediate soils"),
    ("TSF closure & site rehabilitation", "cl", 0, "cl", 1, "Dewater, cover, spillway; rip, topsoil and revegetate"),
    ("Active post-closure monitoring & care", "cl", 1, "pc1", 0, "Monitoring, maintenance, seepage treatment"),
    ("Passive post-closure monitoring", "pc1", 1, "pc2", 0, "Reduced monitoring until criteria are met"),
    ("Relinquishment", "pc2", 0, "pc2", 0, "Regulator sign-off; lease surrendered"),
]

# financial assurance: required share of the undiscounted closure cost by production year (straight build-up)
ASSURANCE = [(1, 0.25), (2, 0.40), (3, 0.55), (4, 0.70), (5, 0.85), (6, 1.00)]


def _ids(expr):
    return re.findall(r"[A-Za-z_][A-Za-z_0-9]*", expr) if isinstance(expr, str) else []


def compute(v):
    """v: input values (links resolved). Returns line costs, domain subtotals and totals."""
    lines = []
    for dom, item, qx, unit, rate, runit, basis in LINES:
        qty = eval(str(qx), {}, dict(v))
        rt = eval(rate, {}, dict(v)) if isinstance(rate, str) else rate
        lines.append({"dom": dom, "item": item, "qty": qty, "unit": unit, "rate": rt, "runit": runit, "cost": qty * rt, "basis": basis})
    sub = {d: sum(x["cost"] for x in lines if x["dom"] == d) for d, _ in DOMAINS}
    direct = sum(sub.values())
    ind = direct * v["ind"]
    cont = (direct + ind) * v["cont"]
    total = direct + ind + cont
    return {"lines": lines, "sub": sub, "direct": direct, "indirect": ind, "contingency": cont, "total": total,
            "low": total * 0.7, "high": total * 1.5, "salvage": v["equip"] * v["salv"], "progressive": v["allow_ha"] * v["prog_rate"]}


def phase_years(fg, prod_years, pc1, pc2):
    cl = fg + prod_years
    base = {"abs": 0, "fg": fg, "cl": cl, "pc1": cl + pc1, "pc2": cl + pc1 + pc2}
    return [(name, base[sk] + sa, base[ek] + ea, act) for name, sk, sa, ek, ea, act in PHASES]


# ------------------------------------------------------------------------------------------------ inputs (python values)
def input_values(mq, links_py):
    v = {}
    for it in CL_INPUTS:
        if it[0] == "sec":
            continue
        key, val = it[0], it[2]
        if isinstance(val, str) and val.startswith("M:"):
            v[key] = round(mq[val[2:]], 1)
        elif isinstance(val, str) and val[:2] in ("L:", "P:"):
            v[key] = links_py[val[2:]]
        else:
            v[key] = val
    return v


def py_links(mto_tot, eq_tot, opex_labour, slab):
    """python values of the linked inputs (mirror of the Excel links)."""
    import esia as E
    land_rows = []
    for name, e0, e1, n0, n1, lw, cat in E.FOOTPRINT:
        L, W = (e1 - e0, n1 - n0) if lw is None else lw
        land_rows.append((cat, L * W / 10000.0))
    cat = {c: sum(a for k, a in land_rows if k == c) for c in E.LAND_CATS}
    allow = [it[2] for it in E.ES_INPUTS if it[0] == "allow"][0]
    sub = sum(a for _, a in land_rows)
    return {"equip": eq_tot, "steel": mto_tot["steel_t"], "conc": mto_tot["concrete_m3"], "slab": round(slab, 1),
            "land_plant": cat["Process plant"] + cat["Infrastructure"] + cat["Camp"], "land_air": cat["Airstrip"],
            "land_road": cat["Roads & corridors"], "land_all": sub, "allow_ha": sub * allow,
            "head": sum(x[2] for x in opex_labour), "payroll": sum(x[2] * x[3] for x in opex_labour)}


def py_total(mto_tot, eq_tot, opex_labour, slab):
    v = input_values(model_quantities(), py_links(mto_tot, eq_tot, opex_labour, slab))
    return compute(v)["total"]


# ------------------------------------------------------------------------------------------------ workbook
def add_closure(wb, h):
    from openpyxl.styles import Alignment
    from openpyxl.chart import BarChart, Reference
    import opex as O

    put, head, title = h["put"], h["head"], h["title"]
    fb, fn, fi, fl, ft, fs = h["f_bold"], h["f_norm"], h["f_input"], h["f_link"], h["f_total"], h["f_sub"]
    fill_key, fill_tot = h["fill_key"], h["fill_tot"]
    USD, NUM, NUM1, PCT = h["USD"], h["NUM"], h["NUM1"], h["PCT"]
    NUM2 = '0.00'
    fmts = {"num": NUM, "num1": NUM1, "num2": NUM2, "pct": PCT, "usd": USD}
    wrap = Alignment(wrap_text=True, vertical="top")
    esc = h["es_cells"]
    ES = "'E&S Summary'!"
    ll = 4 + len(O.LABOUR)
    mrow = h["mto_total_row"]
    xl_links = {
        "equip": "='Directs'!$C$21",
        "steel": "='MTO'!$E$%d" % mrow,
        "conc": "='MTO'!$D$%d" % mrow,
        "land_plant": "=%s%s+%s%s+%s%s" % (ES, esc["land_cat"]["Process plant"], ES, esc["land_cat"]["Infrastructure"], ES,
                                           esc["land_cat"]["Camp"]),
        "land_air": "=" + ES + esc["land_cat"]["Airstrip"],
        "land_road": "=" + ES + esc["land_cat"]["Roads & corridors"],
        "land_all": "=" + ES + esc["R"]["land_sub"],
        "allow_ha": "=%s%s*%s%s" % (ES, esc["R"]["land_sub"], ES, esc["C"]["allow"]),
        "head": "='OPEX Summary'!$B$24",
        "payroll": "='OPEX Labour'!$E$%d" % (ll + 1),
    }
    mq = model_quantities()
    V = input_values(mq, h["links_py"])

    ws = wb.create_sheet("Closure Estimate")
    wp = wb.create_sheet("Closure Plan")
    title(ws, "Closure & rehabilitation cost estimate - conceptual (-30 % / +50 %), undiscounted, US$ Q4-2026 real",
          "Blue = input; green = linked (model MTO, CAPEX, E&S land table, OPEX labour). The total feeds 'Financial Inputs' (closure & "
          "rehabilitation, year after last production). Salvage is not credited.")
    for col, w in zip("ABCDEFG", (62, 15, 12, 14, 16, 16, 52)):
        ws.column_dimensions[col].width = w

    # ---- inputs (rows from 30 down; summary block at the top is fixed)
    C = {}
    r = 30
    head(ws, r - 1, ["Quantity / assumption", "Value", "Unit", "", "", "", "Basis / source"])
    for it in CL_INPUTS:
        if it[0] == "sec":
            put(ws, "A%d" % r, it[1], fb, border=False)
            r += 1
            continue
        key, lab, val, unit, basis, fmt, keyf = it
        put(ws, "A%d" % r, lab)
        if isinstance(val, str) and val.startswith("L:"):
            put(ws, "B%d" % r, xl_links[val[2:]], fl, fmts[fmt])
        else:
            put(ws, "B%d" % r, V[key], fi, fmts[fmt], fill_key if keyf else None)
        put(ws, "C%d" % r, unit)
        put(ws, "G%d" % r, basis, border=False)
        C[key] = "$B$%d" % r
        r += 1
    inp_last = r

    # ---- line items
    r += 1
    head(ws, r, ["Closure item", "Quantity", "Unit", "Rate", "Rate unit", "Cost (US$)", "Basis"])
    r += 1
    P = compute(V)
    sub_cells = {}
    li = 0
    for dom, dname in DOMAINS:
        put(ws, "A%d" % r, "%s  %s" % (dom, dname.upper()), fb, border=False)
        r += 1
        r0 = r
        for (d_, item, qx, unit, rate, runit, basis) in [x for x in LINES if x[0] == dom]:
            put(ws, "A%d" % r, item)
            qf = re.sub(r"[A-Za-z_][A-Za-z_0-9]*", lambda m: C[m.group(0)], str(qx))
            put(ws, "B%d" % r, ("=" + qf) if _ids(qx) else float(qx), fn if _ids(qx) else fi, NUM1)
            put(ws, "C%d" % r, unit)
            if isinstance(rate, str):
                put(ws, "D%d" % r, "=" + re.sub(r"[A-Za-z_][A-Za-z_0-9]*", lambda m: C[m.group(0)], rate), fn, '0.000')
            else:
                put(ws, "D%d" % r, rate, fi, '0.000' if rate < 1 else USD)
            put(ws, "E%d" % r, runit)
            put(ws, "F%d" % r, "=B%d*D%d" % (r, r), fn, USD)
            put(ws, "G%d" % r, basis, border=False)
            P["lines"][li]["row"] = r
            li += 1
            r += 1
        put(ws, "A%d" % r, "Subtotal %s - %s" % (dom, dname), fb)
        put(ws, "F%d" % r, "=SUM(F%d:F%d)" % (r0, r - 1), fb, USD, fill_tot)
        sub_cells[dom] = "$F$%d" % r
        r += 2
    # memo lines
    put(ws, "A%d" % r, "Memo items (not in the total)", fb, border=False)
    r += 1
    put(ws, "A%d" % r, "Salvage value of equipment and scrap (credit not taken)")
    put(ws, "F%d" % r, "=-%s*%s" % (C["equip"], C["salv"]), fn, USD)
    memo_salv = "$F$%d" % r
    r += 1
    put(ws, "A%d" % r, "Progressive rehabilitation of construction-disturbed areas (paid from OPEX, production years 1-3)")
    put(ws, "F%d" % r, "=%s*%s" % (C["allow_ha"], C["prog_rate"]), fn, USD)
    memo_prog = "$F$%d" % r
    r += 1
    put(ws, "A%d" % r, "Opportunities: transfer the airstrip, camp, access road and power line to the community / government "
                       "(would reduce domain A and C costs)", fs, border=False)

    # ---- summary block (fixed rows 4-12; total in F8 = TOTAL_CELL)
    put(ws, "A4", "SUMMARY", fb, border=False)
    put(ws, "A5", "Direct closure costs (domains A-E)")
    put(ws, "F5", "=" + "+".join(sub_cells[d] for d, _ in DOMAINS), fb, USD)
    put(ws, "A6", "Owner's closure team, engineering & EPCM")
    put(ws, "F6", "=F5*%s" % C["ind"], fn, USD)
    put(ws, "A7", "Contingency")
    put(ws, "F7", "=(F5+F6)*%s" % C["cont"], fn, USD)
    put(ws, "A8", "TOTAL CLOSURE COST (to the financial model)", ft, fill=fill_tot)
    put(ws, "F8", "=SUM(F5:F7)", ft, USD, fill_tot)
    put(ws, "A9", "Accuracy range - low (-30 %)")
    put(ws, "F9", "=F8*0.7", fn, USD)
    put(ws, "A10", "Accuracy range - high (+50 %)")
    put(ws, "F10", "=F8*1.5", fn, USD)
    for k, (d, dn) in enumerate(DOMAINS):
        rr = 13 + k
        put(ws, "A%d" % rr, "%s  %s" % (d, dn))
        put(ws, "F%d" % rr, "=" + sub_cells[d], fn, USD)
        put(ws, "G%d" % rr, "=IF($F$5=0,0,F%d/$F$5)" % rr, fn, PCT)
    head(ws, 12, ["Direct cost by domain", "", "", "", "", "US$", "Share"])
    put(ws, "A19", "Previous placeholder in the financial model: US$ 20,000,000.", fs, border=False)
    ch = BarChart()
    ch.type = "bar"
    ch.style = 10
    ch.title = "Closure direct cost by domain (US$)"
    ch.y_axis.numFmt = '$#,##0,,"M"'
    ch.add_data(Reference(ws, min_col=6, min_row=12, max_row=17), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=13, max_row=17))
    ch.legend = None
    ch.height, ch.width = 7, 16
    ch.roundedCorners = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.x_axis.scaling.orientation = "maxMin"
    ws.add_chart(ch, "H4")
    ws.freeze_panes = "A4"

    # ================================================================ Closure Plan sheet
    title(wp, "Closure & rehabilitation plan - vision, objectives, completion criteria, schedule and financial assurance",
          "Conceptual plan (ICMM Integrated Mine Closure good practice; IFC PS1 and EHS Mining; GISTM for the TSF). Updated every 3 years "
          "in operations; detailed plan 5 years before closure.")
    for col, w in zip("ABCDEFG", (40, 56, 62, 30, 44, 14, 14)):
        wp.column_dimensions[col].width = w
    put(wp, "A4", "Closure vision", fb, border=False)
    put(wp, "A5", "Leave a safe, stable, non-polluting site that supports native vegetation and grazing, agreed with the community and "
                  "regulator, with no need for long-term active care; transfer useful infrastructure where a new owner accepts it.",
        fn, border=False)
    r = 7
    put(wp, "A%d" % r, "1. Closure objectives, completion criteria and post-closure land use", fb, border=False)
    r += 1
    head(wp, r, ["Domain", "Objective", "Completion criteria", "Post-closure land use", "Verification"])
    r += 1
    for row in OBJECTIVES:
        for k, v_ in enumerate(row):
            put(wp, "%s%d" % ("ABCDE"[k], r), v_, fb if k == 0 else fn)
            wp["%s%d" % ("ABCDE"[k], r)].alignment = wrap
        wp.row_dimensions[r].height = 32
        r += 1
    r += 1
    put(wp, "A%d" % r, "2. Closure schedule", fb, border=False)
    r += 1
    put(wp, "A%d" % r, "First gold (production year 1)")
    put(wp, "B%d" % r, h["first_gold_year"], fi, '0')
    put(wp, "C%d" % r, "Schedule sheet: first gold January %d" % h["first_gold_year"], fs, border=False)
    FG = "$B$%d" % r
    r += 1
    put(wp, "A%d" % r, "Production years")
    put(wp, "B%d" % r, "=COUNTIF('Financial Model'!$C$%d:$Q$%d,\">0\")" % (h["fm_ore_row"], h["fm_ore_row"]), fl, '0')
    PY_ = "$B$%d" % r
    r += 1
    put(wp, "A%d" % r, "Closure year (year after last production)")
    put(wp, "B%d" % r, "=%s+%s" % (FG, PY_), fn, '0')
    CLY = "$B$%d" % r
    r += 1
    PC1 = "'Closure Estimate'!" + C["pc1"]
    PC2 = "'Closure Estimate'!" + C["pc2"]
    head(wp, r, ["Phase", "Activities", "", "Start", "End"])
    r += 1
    base_f = {"abs": "0", "fg": FG, "cl": CLY, "pc1": "(%s+%s)" % (CLY, PC1), "pc2": "(%s+%s+%s)" % (CLY, PC1, PC2)}
    fm_rows = h["fin_lom_years"]
    ph_py = phase_years(h["first_gold_year"], fm_rows, V["pc1"], V["pc2"])
    ph_cells = []
    for (name, sk, sa, ek, ea, act), (_, ys, ye, _) in zip(PHASES, ph_py):
        put(wp, "A%d" % r, name, fb)
        put(wp, "B%d" % r, act)
        wp["B%d" % r].alignment = wrap
        put(wp, "D%d" % r, "=%s%+d" % (base_f[sk], sa) if sk != "abs" else sa, fn if sk != "abs" else fi, '0')
        put(wp, "E%d" % r, "=%s%+d" % (base_f[ek], ea) if ek != "abs" else ea, fn if ek != "abs" else fi, '0')
        ph_cells.append(("$D$%d" % r, "$E$%d" % r))
        r += 1
    r += 1
    put(wp, "A%d" % r, "3. Financial assurance (bank guarantee / bond for the undiscounted closure cost)", fb, border=False)
    r += 1
    head(wp, r, ["Production year", "Calendar year", "Required share", "Assurance (US$)"])
    r += 1
    fa_cells = []
    for y, share in ASSURANCE:
        put(wp, "A%d" % r, "Year %d%s" % (y, " onward" if y == ASSURANCE[-1][0] else ""))
        put(wp, "B%d" % r, "=%s+%d" % (FG, y - 1), fn, '0')
        put(wp, "C%d" % r, share, fi, PCT)
        put(wp, "D%d" % r, "=C%d*%s" % (r, TOTAL_CELL), fn, USD)
        fa_cells.append("$D$%d" % r)
        r += 1
    put(wp, "A%d" % r, "Progressive rehabilitation completed and signed off can be deducted from the required assurance.", fs, border=False)
    r += 2
    put(wp, "A%d" % r, "4. Engagement, reviews and relinquishment", fb, border=False)
    r += 1
    for t in ("Closure is discussed in the stakeholder engagement plan from the ESIA onwards; land-use options agreed with communities "
              "and government.",
              "Closure plan and cost reviewed every 3 years and after major changes (TSF raises, ore mix, mine plan); independent review "
              "5 years before closure.",
              "Cover and revegetation trials on the TSF outer slopes from production year 4 reduce closure risk (risk CLO-01).",
              "Relinquishment only after completion criteria are met for 3 consecutive years and the regulator signs off."):
        put(wp, "A%d" % r, "- " + t, fn, border=False)
        r += 1
    wp.freeze_panes = "A4"

    out = {k: P[k] for k in ("direct", "indirect", "contingency", "total", "low", "high", "salvage", "progressive")}
    out["sub"] = P["sub"]
    out["lines"] = [{k: x[k] for k in ("dom", "item", "qty", "unit", "rate", "runit", "cost")} for x in P["lines"]]
    out["inputs"] = V
    out["phases"] = [list(p) for p in ph_py]
    out["assurance"] = [(y, s, s * P["total"]) for y, s in ASSURANCE]
    out["first_gold_year"] = h["first_gold_year"]
    out["_cells"] = {"total": TOTAL_CELL, "sub": sub_cells, "C": C, "lines": {x["item"]: "$F$%d" % x["row"] for x in P["lines"]},
                     "memo_salv": memo_salv, "memo_prog": memo_prog, "phases": ph_cells, "fa": fa_cells}
    return out
