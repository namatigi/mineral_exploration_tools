# -*- coding: utf-8 -*-
"""
Site water balance and water management plan for the CIP Au-Cu concentrator (concept level).

  * process water balance by stream (per operating hour) from the design-basis slurry densities: flotation feed, leach feed
    thickener, tails thickener / SART, concentrate cake, raw-water additions (gland seal, reagents, elution);
  * monthly site balance driven by rainfall and pan evaporation: TSF decant pond and beach, return water pond, seepage,
    water locked in tailings, dust suppression, potable and other uses -> monthly raw water make-up and TSF return;
  * design checks: bore field capacity, TSF storm storage and freeboard, plant stormwater event pond, tank residence times,
    TSF rate of rise;
  * water management plan: objectives, infrastructure register, water classes and routing, design criteria, trigger action
    response plan (TARP), monitoring and reporting.

The annual results feed the E&S summary (raw water, TSF return). Pure python data + mirror (also used by
drawings/tools/make_water.py). add_water(wb, h) writes the 'Water Balance' and 'Water Management' sheets.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
# assumed semi-arid savanna climate, summer rainfall (Nov-Mar) - replace with site data
RAIN = [135, 120, 95, 40, 10, 3, 2, 3, 10, 35, 80, 117]
PAN = [210, 180, 185, 170, 165, 145, 155, 190, 230, 260, 240, 220]
MCOL = [chr(ord("B") + i) for i in range(12)]          # B..M; annual in N


def model_values():
    """TSF basin, return water pond surface and plant terrace areas from the generator / E&S footprint."""
    import closure as CL
    import esia as E
    src = open(os.path.join(ROOT, "cip_au_cu_plant.py")).read()
    r = [float(x) for x in re.search(r"^RWP_T = \(([^)]*)\)", src, re.M).group(1).split(",")]
    rwp = ((r[2] - r[0]) - 10.0) * ((r[3] - r[1]) - 10.0) / 10000.0        # water surface inside the 5 m berm crest
    plant = 0.0
    for name, e0, e1, n0, n1, lw, cat in E.FOOTPRINT:
        if cat == "Process plant":
            plant += (e1 - e0) * (n1 - n0) / 10000.0
    return {"tsf_area": round(CL.model_quantities()["tsf_top"], 2), "rwp_area": round(rwp, 3), "plant_c": round(plant, 2)}


# key, label, value (number | 'L:<link>' | 'M:<model>'), unit, basis, format, key assumption
W_INPUTS = [
    ("sec", "Production (linked)"),
    ("ore", "Ore milled", "L:ore", "t/a", "OPEX Inputs", "num", False),
    ("hours", "Plant operating hours", "L:hours", "h/a", "OPEX Inputs", "num", False),
    ("dmt", "Cu concentrate produced (steady state)", "L:dmt", "dmt/a", "Financial Model, production year 2", "num", False),
    ("cake", "Concentrate filter-cake moisture", "L:moist", "w/w", "Financial Inputs", "pct", False),
    ("head", "Operations workforce", "L:head", "people", "OPEX Labour", "num", False),
    ("onsite", "Share of the workforce on site", "L:onsite", "of headcount", "OPEX Inputs", "pct", False),
    ("sec", "Process water (design basis)"),
    ("m_ore", "Ore moisture", 0.04, "w/w", "Assumed", "pct", False),
    ("fl_sol", "Flotation feed density (cyclone overflow, P80 106 um)", 0.33, "w/w solids", "Typical for SABC + flotation", "pct", False),
    ("lf_sol", "Leach feed thickener underflow (leach and CIP)", 0.45, "w/w solids", "Design basis", "pct", False),
    ("tt_sol", "Tails thickener underflow to detox and the TSF", 0.50, "w/w solids", "Overflow ~50 m3/h to SART (design basis)", "pct", False),
    ("gland", "Gland seal water to slurry pumps", 18.0, "m3/h", "~36 slurry pumps x 0.5 m3/h; raw water", "num1", False),
    ("reag_w", "Reagent make-up water (lime, NaCN, flocculant, PAX, SMBS, CuSO4)", 6.0, "m3/h", "Raw water", "num1", False),
    ("elu_w", "Elution, acid wash and carbon regeneration water", 2.0, "m3/h", "Raw water", "num1", False),
    ("sec", "Site uses"),
    ("potable", "Potable water per person on site", 0.20, "m3/person-day", "Camp, offices, ablutions, laundry", "num2", False),
    ("other_d", "Workshop wash-down, laboratory, vehicle wash", 40.0, "m3/d", "Assumed", "num", False),
    ("dust", "Dust suppression - dry-season rate", 180.0, "m3/d", "Water carts + stockpile sprays", "num", False),
    ("dust_wet", "Dust suppression in wet months (share of dry rate)", 0.4, "of dry rate", "Wet month: rainfall above the threshold below",
     "pct", False),
    ("wet_mm", "Wet-month rainfall threshold", 50.0, "mm/month", "", "num", False),
    ("sec", "Tailings storage facility"),
    ("rho_d", "Tailings settled dry density", 1.35, "t/m3", "TSF design basis (model 950-TSF-001)", "num2", False),
    ("sg", "Tailings solids specific gravity", 2.8, "t/m3", "Assumed, sulphide-bearing ore", "num2", False),
    ("tsf_area", "TSF basin area (inside the crest)", "M:tsf_area", "ha", "Model TSF geometry", "num2", False),
    ("pond", "Decant pond area (operating)", 1.0, "ha", "Kept small (model ~0.7 ha) to limit evaporation and seepage", "num2", True),
    ("wet_beach", "Active (wet) beach area", 6.0, "ha", "Deposition rotated between spigot sections", "num2", False),
    ("pan_f", "Open-water evaporation factor (of pan)", 0.75, "", "Typical lake / pan ratio", "num2", False),
    ("beach_f", "Wet-beach evaporation factor (of pan)", 0.5, "", "Assumed", "num2", False),
    ("c_wet", "Runoff to the pond from the wet beach", 0.6, "", "Assumed", "num2", False),
    ("c_dry", "Runoff to the pond from the dry beach", 0.3, "", "Assumed", "num2", False),
    ("seep", "Seepage loss (lined TSF, net of underdrain recovery)", 1.0, "m3/h", "HDPE liner + underdrain + seepage sump", "num1", False),
    ("rwp_area", "Return water pond water surface", "M:rwp_area", "ha", "Model 950-PD-001", "num2", False),
    ("barge", "Decant barge pumping capacity", 300.0, "m3/h", "2 x 75 kW submersible (model 950-BG-001)", "num", False),
    ("sec", "Design storms, storages and margins"),
    ("r100_24", "1-in-100-year 24-hour rainfall", 150.0, "mm", "Assumed; replace with site IFD data", "num", True),
    ("r100_72", "1-in-100-year 72-hour rainfall", 230.0, "mm", "Assumed; replace with site IFD data", "num", False),
    ("wave", "Wave run-up and minimum freeboard allowance", 0.5, "m", "ANCOLD / GISTM practice", "num2", False),
    ("plant_c", "Plant terrace (dirty-water catchment)", "M:plant_c", "ha", "E&S land table - process plant", "num2", False),
    ("c_plant", "Runoff coefficient, plant terrace", 0.85, "", "Slabs, roads, compacted fill", "num2", False),
    ("bf_margin", "Bore field design margin over the peak month", 1.25, "", "Allows for bore downtime and decline", "num2", False),
    ("raw_tank", "Raw water tank operating volume (excl. 300 m3 fire reserve)", 450.0, "m3", "Model 810-TK-001", "num", False),
    ("pw_tank", "Process water tank", 450.0, "m3", "Model 950-TK-010", "num", False),
    ("rwp_vol", "Return water pond", 3000.0, "m3", "Model 950-PD-001", "num", False),
]


# ------------------------------------------------------------------------------------------------ python mirror
def compute(v):
    P = {}
    ore_h = v["ore"] / v["hours"]
    conc_h = v["dmt"] / v["hours"]
    tails_h = ore_h - conc_h
    P.update(ore_h=ore_h, conc_h=conc_h, tails_h=tails_h)
    P["w_ore"] = ore_h * v["m_ore"] / (1 - v["m_ore"])
    P["w_flot"] = ore_h * (1 - v["fl_sol"]) / v["fl_sol"]
    P["w_grind"] = P["w_flot"] - P["w_ore"]
    P["w_cake"] = conc_h * v["cake"] / (1 - v["cake"])
    P["w_lf"] = tails_h * (1 - v["lf_sol"]) / v["lf_sol"]
    P["w_lf_of"] = P["w_flot"] - P["w_cake"] - P["w_lf"]
    P["w_add"] = v["gland"] + v["reag_w"] + v["elu_w"]
    P["w_tt"] = tails_h * (1 - v["tt_sol"]) / v["tt_sol"]
    P["w_sart"] = P["w_lf"] + P["w_add"] - P["w_tt"]
    P["internal"] = P["w_lf_of"] + P["w_sart"]
    P["topup_h"] = P["w_tt"] + P["w_cake"] - P["w_ore"] - P["w_add"]
    dry = v["tsf_area"] - v["pond"] - v["wet_beach"]
    m = {k: [] for k in ("op_h", "tails", "slurry", "voids", "rain_tsf", "evap_pond", "evap_beach", "rwp_net", "seep", "ret", "topup", "raw_proc",
                         "surplus", "add", "dust", "pot", "oth", "raw", "raw_rate", "ret_rate", "cake", "ore", "check")}
    for i in range(12):
        d, R, E = DAYS[i], RAIN[i], PAN[i]
        op = d * 24 * v["hours"] / 8760.0
        tails = tails_h * op
        slurry = P["w_tt"] * op
        voids = tails * (1 / v["rho_d"] - 1 / v["sg"])
        rain = R / 1000.0 * (v["pond"] + v["c_wet"] * v["wet_beach"] + v["c_dry"] * dry) * 10000.0
        ep = E / 1000.0 * v["pan_f"] * v["pond"] * 10000.0
        eb = E / 1000.0 * v["beach_f"] * v["wet_beach"] * 10000.0
        rwp = (R - E * v["pan_f"]) / 1000.0 * v["rwp_area"] * 10000.0
        seep = v["seep"] * d * 24
        ret = max(0.0, slurry - voids - ep - eb + rain + rwp - seep)
        topup = P["topup_h"] * op
        rawp = max(0.0, topup - ret)
        sur = max(0.0, ret - topup)
        add = P["w_add"] * op
        dust = v["dust"] * d * (v["dust_wet"] if R > v["wet_mm"] else 1.0)
        pot = v["head"] * v["onsite"] * v["potable"] * d
        oth = v["other_d"] * d
        raw = rawp + add + dust + pot + oth
        cake, orew = P["w_cake"] * op, P["w_ore"] * op
        chk = raw - sur - (voids + ep + eb - rain - rwp + seep + cake - orew + dust + pot + oth)
        for k, val in (("op_h", op), ("tails", tails), ("slurry", slurry), ("voids", voids), ("rain_tsf", rain), ("evap_pond", ep),
                       ("evap_beach", eb), ("rwp_net", rwp), ("seep", seep), ("ret", ret), ("topup", topup), ("raw_proc", rawp),
                       ("surplus", sur), ("add", add), ("dust", dust), ("pot", pot), ("oth", oth), ("raw", raw), ("raw_rate", raw / (d * 24)),
                       ("ret_rate", ret / (d * 24)), ("cake", cake), ("ore", orew), ("check", chk)):
            m[k].append(val)
    P["monthly"] = m
    A = {k: sum(vv) for k, vv in m.items() if k not in ("raw_rate", "ret_rate")}
    P["annual"] = A
    P["evap_tot"] = A["evap_pond"] + A["evap_beach"] - A["rwp_net"]
    P["raw_avg"] = A["raw"] / 8760.0
    P["raw_peak"] = max(m["raw_rate"])
    P["peak_month"] = MONTHS[m["raw_rate"].index(P["raw_peak"])]
    P["bore"] = P["raw_peak"] * v["bf_margin"]
    P["raw_t"] = A["raw"] / v["ore"]
    P["ret_share"] = A["ret"] / A["slurry"]
    P["ret_h"] = A["ret"] / v["hours"]
    P["raw_proc_h"] = P["w_grind"] - P["internal"] - P["ret_h"]
    P["recycle"] = (P["internal"] + P["ret_h"]) / (P["w_grind"] + P["w_add"])
    P["ret_peak"] = max(m["ret_rate"])
    P["max_surplus"] = max(m["surplus"])
    P["tsf_storm"] = v["r100_72"] / 1000.0 * v["tsf_area"] * 10000.0
    P["freeboard"] = v["r100_72"] / 1000.0 + v["wave"]
    P["event_pond"] = v["r100_24"] / 1000.0 * v["plant_c"] * v["c_plant"] * 10000.0
    P["rise"] = tails_h * v["hours"] / v["rho_d"] / (v["tsf_area"] * 10000.0)
    P["raw_tank_h"] = v["raw_tank"] / P["raw_peak"]
    P["pw_tank_min"] = v["pw_tank"] / P["w_grind"] * 60.0
    P["rwp_h"] = v["rwp_vol"] / P["ret_peak"]
    P["barge_use"] = P["ret_peak"] / v["barge"]
    P["tt_of_check"] = P["w_sart"]
    return P


# ------------------------------------------------------------------------------------------------ management plan data
OBJECTIVES = [
    ("Secure supply", "Reliable raw water from the bore field within the licensed abstraction limit", "Bore field sized for the peak month x %s"),
    ("Maximise recycling", "Recover thickener overflows, SART solution and TSF decant / underdrain water", "Process water recycled >= 80 %"),
    ("Zero process discharge", "No release of process (cyanide-bearing) water to the environment", "No uncontrolled releases"),
    ("Separate clean and dirty water", "Divert clean runoff around the plant and TSF; capture all contact water", "Diversions and event pond in place"),
    ("Store storm events safely", "TSF and event pond hold the design storm without spilling", "Freeboard and storage checks met"),
    ("Protect groundwater", "Lined TSF and ponds, underdrain and seepage recovery, monitoring bores", "Bore results within trigger levels"),
    ("Safe drinking water and sewage", "Potable water to WHO guidelines; sewage treated before reuse", "Monthly compliance sampling"),
]

# item, status, capacity / size, function
INFRA = [
    ("Bore field (off-site) + 11 kV line", "Model (route)", "Peak-month demand x margin", "Raw water supply; abstraction licence"),
    ("Raw water tank 810-TK-001", "Model", "750 m3 (300 m3 fire reserve)", "Raw water storage; fire water"),
    ("Process water tank 950-TK-010", "Model", "450 m3", "Recycled + top-up water to grinding and flotation"),
    ("Return water pond 950-PD-001", "Model", "3,000 m3, HDPE lined", "Decant + underdrain buffer before the process water tank"),
    ("TSF decant pond + barge 950-BG-001", "Model", "2 x 75 kW pumps", "Returns supernatant water"),
    ("Underdrain & seepage sump 950-SP-001", "Model", "Pumped to the return water pond", "Seepage recovery"),
    ("Groundwater monitoring bores 950-MB-001..008", "Model", "8 bores", "Seepage detection"),
    ("Potable water treatment & STP (camp)", "Model", "Camp + plant demand", "Drinking water; sewage treatment, effluent to the TSF"),
    ("Fire water ring and hydrants", "Model", "DN200, 19 hydrants", "Fire protection (not a consumptive use)"),
    ("Plant stormwater event pond", "Proposed", "1-in-100-yr 24-h runoff of the plant terrace", "Captures contact runoff; pumped to process water"),
    ("Clean-water diversion drains", "Proposed", "1-in-100-yr peak flow", "Divert clean runoff around the plant and TSF"),
    ("Sediment ponds at drain outlets", "Proposed", "Settle 1-in-10-yr runoff", "Remove sediment before release"),
]

# water class, sources, routing / use, release
CLASSES = [
    ("Raw (fresh) water", "Bore field", "Gland seal, reagents, elution, dust suppression, potable treatment, fire reserve", "Not released"),
    ("Potable water", "Treated raw water", "Camp, offices, safety showers, laboratory", "Sewage to the STP"),
    ("Process water", "Thickener overflows, SART, TSF return, raw top-up", "Grinding, flotation, sprays; contains cyanide and reagents", "Never released"),
    ("Contact (dirty) runoff", "Plant terrace, reagent areas, TSF", "Event pond / TSF, then the process water circuit", "Never released"),
    ("Clean runoff", "Undisturbed catchments", "Diversion drains and sediment ponds", "Released to natural drainage"),
    ("Treated sewage effluent", "Camp STP", "To the TSF (or dust suppression if quality allows)", "Not released"),
]

# trigger, green (normal), amber (alert), red (action)
TARP = [
    ("TSF pond volume / freeboard", "Freeboard above the design minimum; pond <= 1 ha",
     "Freeboard within 0.3 m of the minimum or pond > 2 ha: maximise decant return, cut raw water top-up",
     "Freeboard below the minimum: stop deposition in the affected section, pump to the return pond, notify the Engineer of Record"),
    ("Raw water supply", "Bore field yield >= demand; raw tank > 50 %",
     "Bore water levels fall below the trigger or raw tank < 30 %: cut dust suppression, check bores",
     "Supply < 80 % of demand: reduce throughput, emergency water plan, regulator notification"),
    ("Extreme rainfall forecast", "Normal operations",
     "> 1-in-10-yr event forecast: lower pond and event pond, inspect drains",
     "Storm under way: full return pumping, standby pumps, 24-h TSF surveillance"),
    ("Seepage / groundwater quality", "Monitoring bores within baseline trigger levels",
     "WAD CN or EC above the trigger in one bore: resample, increase frequency, inspect the underdrain",
     "Confirmed exceedance in two rounds: seepage interception, investigation, regulator notification"),
    ("Cyanide in TSF water", "WAD CN < 50 mg/L at the spigot and pond",
     "WAD CN 40-50 mg/L: increase detox reagent dose, daily sampling",
     "WAD CN > 50 mg/L: stop or divert tailings, haze the pond for wildlife, notify (ICMC)"),
]

MONITOR = [
    ("Flow meters", "Bore field, raw water, gland seal, process water, decant return, underdrain, potable", "Continuous; monthly balance reconciliation"),
    ("Storage levels", "Raw and process water tanks, return water pond, TSF pond (survey / bathymetry)", "Continuous / monthly survey"),
    ("Climate", "Weather station: rainfall, pan evaporation, wind", "Daily"),
    ("Water quality", "Process water, TSF pond, bores, potable, STP effluent, sediment ponds", "Weekly to quarterly (see E&S monitoring)"),
    ("Reporting", "Monthly water balance report; annual update of the model with measured data", "Monthly / annual"),
]


# ------------------------------------------------------------------------------------------------ workbook
def add_water(wb, h):
    from openpyxl.styles import Alignment
    from openpyxl.chart import BarChart, LineChart, Reference
    import opex as O

    put, head, title = h["put"], h["head"], h["title"]
    fb, fn, fi, fl, ft, fs = h["f_bold"], h["f_norm"], h["f_input"], h["f_link"], h["f_total"], h["f_sub"]
    fill_key, fill_tot = h["fill_key"], h["fill_tot"]
    NUM, NUM1, PCT = h["NUM"], h["NUM1"], h["PCT"]
    NUM2 = '0.00'
    fmts = {"num": NUM, "num1": NUM1, "num2": NUM2, "pct": PCT}
    wrap = Alignment(wrap_text=True, vertical="top")
    fin, fpy, opy = h["fin"], h["fin_py"], h["opex_py"]
    FC, FR, Y2 = fin["C"], fin["rows"], fin["y2"]
    oin, ov = {}, {}
    r = 5
    for it in O.OPEX_INPUTS:
        if it[0] == "sec":
            r += 1
            continue
        oin[it[0]] = "'OPEX Inputs'!$B$%d" % r
        ov[it[0]] = it[2]
        r += 1
    link = {"ore": ("=" + oin["ore"], opy["ore"]), "hours": ("=" + oin["hours"], ov["hours"]),
            "dmt": ("='Financial Model'!$%s$%d" % (Y2, FR["dmt"]), fpy["y2"]["dmt"]), "moist": ("=" + FC["moist"], fpy["V"]["moist"]),
            "head": ("='OPEX Summary'!$B$24", sum(x[2] for x in O.LABOUR)), "onsite": ("=" + oin["onsite"], ov["onsite"])}
    mv = model_values()

    ws = wb.create_sheet("Water Balance")
    wm = wb.create_sheet("Water Management")
    title(ws, "Site water balance - process streams (per operating hour) and monthly site balance (m3)",
          "Blue = input; green = linked (OPEX, financial model, 3D model); yellow = key assumption. Climate is assumed (semi-arid, summer "
          "rainfall) until site data exist. Annual results feed the E&S summary.")
    ws.column_dimensions["A"].width = 60
    for col in MCOL:
        ws.column_dimensions[col].width = 10.5
    ws.column_dimensions["N"].width = 13
    ws.column_dimensions["O"].width = 40
    head(ws, 4, ["Input", "Value", "Unit", "Basis / source"])
    C, V = {}, {}
    r = 5
    for it in W_INPUTS:
        if it[0] == "sec":
            put(ws, "A%d" % r, it[1], fb, border=False)
            r += 1
            continue
        key, lab, val, unit, basis, fmt, keyf = it
        put(ws, "A%d" % r, lab)
        if isinstance(val, str) and val.startswith("L:"):
            f, pv = link[val[2:]]
            put(ws, "B%d" % r, f, fl, fmts[fmt])
            V[key] = pv
        elif isinstance(val, str) and val.startswith("M:"):
            V[key] = mv[val[2:]]
            put(ws, "B%d" % r, V[key], fi, fmts[fmt])
        else:
            V[key] = val
            put(ws, "B%d" % r, val, fi, fmts[fmt], fill_key if keyf else None)
        put(ws, "C%d" % r, unit)
        put(ws, "D%d" % r, basis, border=False)
        C[key] = "$B$%d" % r
        r += 1
    P = compute(V)
    c = C

    # ---- climate table
    r += 1
    put(ws, "A%d" % r, "Climate (assumed - replace with site rainfall / evaporation records)", fb, border=False)
    r += 1
    head(ws, r, ["Month"] + MONTHS + ["Annual"])
    r += 1
    rowk = {}
    for key, lab, data, fmt in (("days", "Days", DAYS, NUM), ("rain", "Rainfall (mm)", RAIN, NUM), ("pan", "Pan evaporation (mm)", PAN, NUM)):
        put(ws, "A%d" % r, lab)
        for i, col in enumerate(MCOL):
            put(ws, "%s%d" % (col, r), data[i], fi, fmt, fill_key if key == "rain" else None)
        put(ws, "N%d" % r, "=SUM(B%d:M%d)" % (r, r), fb, fmt)
        rowk[key] = r
        r += 1

    # ---- process stream table (per operating hour)
    r += 1
    put(ws, "A%d" % r, "Process water balance - steady state, per operating hour", fb, border=False)
    r += 1
    head(ws, r, ["Stream", "Solids (t/h)", "Water (m3/h)", "% solids", "Destination"])
    ws.column_dimensions["E"].width = 10.5
    r += 1
    S = {}

    def srow(key, lab, solids, water, dest, bold=False):
        nonlocal r
        put(ws, "A%d" % r, lab, fb if bold else fn)
        put(ws, "B%d" % r, solids, fn, NUM1) if solids is not None else put(ws, "B%d" % r, None)
        put(ws, "C%d" % r, water, fb if bold else fn, NUM1)
        if solids is not None:
            put(ws, "D%d" % r, "=IF(B{0}+C{0}=0,0,B{0}/(B{0}+C{0}))".format(r), fn, PCT)
        else:
            put(ws, "D%d" % r, None)
        put(ws, "E%d" % r, dest, fs, border=False)
        S[key] = r
        r += 1

    srow("ore", "Ore to the grinding circuit (moisture)", "=%s/%s" % (c["ore"], c["hours"]), "=B{r}*{m}/(1-{m})".format(r=r, m=c["m_ore"]),
         "with ROM ore")
    srow("flot", "Flotation feed (cyclone overflow)", "=B%d" % S["ore"], "=B{r}*(1-{s})/{s}".format(r=r, s=c["fl_sol"]), "flotation")
    srow("grind", "Process water added in grinding, classification and flotation", None, "=C%d-C%d" % (S["flot"], S["ore"]),
         "from the process water tank", True)
    srow("cake", "Cu concentrate filter cake", "=%s/%s" % (c["dmt"], c["hours"]), "=B{r}*{m}/(1-{m})".format(r=r, m=c["cake"]),
         "leaves site in concentrate")
    srow("lf", "Leach feed thickener underflow (to leach and CIP)", "=B%d-B%d" % (S["ore"], S["cake"]),
         "=B{r}*(1-{s})/{s}".format(r=r, s=c["lf_sol"]), "leach / CIP")
    srow("lf_of", "Flotation-area thickener overflows and filtrate", None, "=C%d-C%d-C%d" % (S["flot"], S["cake"], S["lf"]),
         "recycled to process water")
    srow("add", "Raw-water additions (gland seal, reagents, elution)", None, "=%s+%s+%s" % (c["gland"], c["reag_w"], c["elu_w"]),
         "from the raw water tank")
    srow("tt", "Tailings to detox and the TSF (tails thickener underflow)", "=B%d" % S["lf"], "=B{r}*(1-{s})/{s}".format(r=r, s=c["tt_sol"]),
         "TSF")
    srow("sart", "Tails thickener overflow via SART", None, "=C%d+C%d-C%d" % (S["lf"], S["add"], S["tt"]), "recycled to leach / process water")
    srow("internal", "Internal recycle (thickener overflows + SART)", None, "=C%d+C%d" % (S["lf_of"], S["sart"]), "", True)
    srow("ret_h", "TSF return water (annual average per operating hour)", None, "=N{ret}/%s" % c["hours"], "decant + underdrain via the RWP")
    srow("raw_proc", "Raw water top-up to the process water tank", None, "=C%d-C%d-C%d" % (S["grind"], S["internal"], S["ret_h"]),
         "from the raw water tank")
    put(ws, "A%d" % r, "Process water recycled (internal + TSF return) / (process water + raw additions)", fb)
    put(ws, "C%d" % r, "=IF(C{g}+C{a}=0,0,(C{i}+C{t})/(C{g}+C{a}))".format(g=S["grind"], a=S["add"], i=S["internal"], t=S["ret_h"]), fb, PCT,
        fill_tot)
    S["recycle"] = r
    r += 2

    # ---- monthly balance
    put(ws, "A%d" % r, "Monthly site water balance (m3 per month; rates in m3/h)", fb, border=False)
    r += 1
    head(ws, r, ["Component"] + MONTHS + ["Annual"])
    r += 1
    M = {}
    dry = "(%s-%s-%s)" % (c["tsf_area"], c["pond"], c["wet_beach"])
    defs = [
        ("op_h", "Plant operating hours", lambda k: "=%s%d*24*%s/8760" % (k, rowk["days"], c["hours"]), NUM, "sum"),
        ("tails", "Tailings solids to the TSF (t)", lambda k: "=$B$%d*%s%d" % (S["tt"], k, M["op_h"]), NUM, "sum"),
        ("slurry", "Water in tailings slurry", lambda k: "=$C$%d*%s%d" % (S["tt"], k, M["op_h"]), NUM, "sum"),
        ("voids", "Loss - locked in settled tailings", lambda k: "=%s%d*(1/%s-1/%s)" % (k, M["tails"], c["rho_d"], c["sg"]), NUM, "sum"),
        ("rain_tsf", "Gain - rainfall and runoff to the decant pond", lambda k: "=%s%d/1000*(%s+%s*%s+%s*%s)*10000" % (
            k, rowk["rain"], c["pond"], c["c_wet"], c["wet_beach"], c["c_dry"], dry), NUM, "sum"),
        ("evap_pond", "Loss - evaporation from the decant pond", lambda k: "=%s%d/1000*%s*%s*10000" % (k, rowk["pan"], c["pan_f"], c["pond"]),
         NUM, "sum"),
        ("evap_beach", "Loss - evaporation from the wet beach", lambda k: "=%s%d/1000*%s*%s*10000" % (k, rowk["pan"], c["beach_f"],
                                                                                                      c["wet_beach"]), NUM, "sum"),
        ("rwp_net", "Return water pond - rainfall less evaporation", lambda k: "=(%s%d-%s%d*%s)/1000*%s*10000" % (
            k, rowk["rain"], k, rowk["pan"], c["pan_f"], c["rwp_area"]), NUM, "sum"),
        ("seep", "Loss - seepage", lambda k: "=%s*%s%d*24" % (c["seep"], k, rowk["days"]), NUM, "sum"),
        ("ret", "TSF return water (decant + underdrain)", lambda k: "=MAX(0,{k}{s}-{k}{v}-{k}{ep}-{k}{eb}+{k}{rn}+{k}{rw}-{k}{sp})".format(
            k=k, s=M["slurry"], v=M["voids"], ep=M["evap_pond"], eb=M["evap_beach"], rn=M["rain_tsf"], rw=M["rwp_net"], sp=M["seep"]), NUM, "sum"),
        ("topup", "Process top-up needed beyond internal recycle", lambda k: "=($C$%d+$C$%d-$C$%d-$C$%d)*%s%d" % (
            S["tt"], S["cake"], S["ore"], S["add"], k, M["op_h"]), NUM, "sum"),
        ("raw_proc", "Raw water to the process water tank", lambda k: "=MAX(0,%s%d-%s%d)" % (k, M["topup"], k, M["ret"]), NUM, "sum"),
        ("surplus", "Surplus water stored on the TSF", lambda k: "=MAX(0,%s%d-%s%d)" % (k, M["ret"], k, M["topup"]), NUM, "sum"),
        ("add", "Raw water - gland seal, reagents, elution", lambda k: "=$C$%d*%s%d" % (S["add"], k, M["op_h"]), NUM, "sum"),
        ("dust", "Raw water - dust suppression", lambda k: "=%s*%s%d*IF(%s%d>%s,%s,1)" % (
            c["dust"], k, rowk["days"], k, rowk["rain"], c["wet_mm"], c["dust_wet"]), NUM, "sum"),
        ("pot", "Raw water - potable", lambda k: "=%s*%s*%s*%s%d" % (c["head"], c["onsite"], c["potable"], k, rowk["days"]), NUM, "sum"),
        ("oth", "Raw water - workshop, laboratory, wash-down", lambda k: "=%s*%s%d" % (c["other_d"], k, rowk["days"]), NUM, "sum"),
        ("raw", "RAW WATER MAKE-UP FROM THE BORE FIELD", lambda k: "=%s%d+%s%d+%s%d+%s%d+%s%d" % (
            k, M["raw_proc"], k, M["add"], k, M["dust"], k, M["pot"], k, M["oth"]), NUM, "sum"),
        ("raw_rate", "Raw water make-up rate (m3/h)", lambda k: "=%s%d/(%s%d*24)" % (k, M["raw"], k, rowk["days"]), NUM1, "avg"),
        ("ret_rate", "TSF return rate (m3/h)", lambda k: "=%s%d/(%s%d*24)" % (k, M["ret"], k, rowk["days"]), NUM1, "avg"),
        ("cake", "Memo - moisture in concentrate", lambda k: "=$C$%d*%s%d" % (S["cake"], k, M["op_h"]), NUM, "sum"),
        ("ore", "Memo - moisture in ore", lambda k: "=$C$%d*%s%d" % (S["ore"], k, M["op_h"]), NUM, "sum"),
        ("check", "Balance check (should be 0)", lambda k: "=%s%d-%s%d-(%s%d+%s%d+%s%d-%s%d-%s%d+%s%d+%s%d-%s%d+%s%d+%s%d+%s%d)" % (
            k, M["raw"], k, M["surplus"], k, M["voids"], k, M["evap_pond"], k, M["evap_beach"], k, M["rain_tsf"], k, M["rwp_net"],
            k, M["seep"], k, M["cake"], k, M["ore"], k, M["dust"], k, M["pot"], k, M["oth"]), NUM1, "sum"),
    ]
    for key, lab, fx, fmt, agg in defs:
        M[key] = r
        bold = key in ("raw", "ret")
        put(ws, "A%d" % r, lab, fb if bold else fn, fill=fill_tot if key == "raw" else None)
        for col in MCOL:
            put(ws, "%s%d" % (col, r), fx(col), fb if bold else fn, fmt, fill_tot if key == "raw" else None)
        if agg == "sum":
            put(ws, "N%d" % r, "=SUM(B%d:M%d)" % (r, r), fb, fmt, fill_tot if key == "raw" else None)
        else:
            src = M["raw"] if key == "raw_rate" else M["ret"]
            put(ws, "N%d" % r, "=N%d/8760" % src, fb, fmt)
        r += 1
    # the stream table's TSF-return row refers to the annual return cell
    ws["C%d" % S["ret_h"]].value = "=N%d/%s" % (M["ret"], c["hours"])
    r += 1

    # ---- results & design checks
    head(ws, r, ["Result / design check", "Value", "Unit", "Basis"])
    r += 1
    RS = {}

    def res(key, lab, f, unit, fmt, note="", bold=False):
        nonlocal r
        put(ws, "A%d" % r, lab, fb if bold else fn)
        put(ws, "B%d" % r, f, fb if bold else fn, fmt, fill_tot if bold else None)
        put(ws, "C%d" % r, unit)
        put(ws, "D%d" % r, note, fs, border=False)
        RS[key] = "$B$%d" % r
        r += 1

    res("raw_a", "Raw water make-up", "=N%d" % M["raw"], "m3/a", NUM, "", True)
    res("raw_avg", "Raw water make-up, annual average", "=N%d" % M["raw_rate"], "m3/h", NUM1)
    res("raw_peak", "Raw water make-up, peak month", "=MAX(B%d:M%d)" % (M["raw_rate"], M["raw_rate"]), "m3/h", NUM1,
        "INDEX/MATCH month below")
    res("peak_month", "Peak month", "=INDEX($B$%d:$M$%d,MATCH(%s,B%d:M%d,0))" % (rowk["days"] - 1, rowk["days"] - 1, "$B$%d" % (r - 1),
                                                                               M["raw_rate"], M["raw_rate"]), "", None)
    res("bore", "Bore field design capacity", "=%s*%s" % (RS["raw_peak"], c["bf_margin"]), "m3/h", NUM1, "peak month x margin", True)
    res("raw_t", "Raw water intensity", "=IF(%s=0,0,%s/%s)" % (c["ore"], RS["raw_a"], c["ore"]), "m3/t milled", NUM2)
    res("recycle", "Process water recycled", "=C%d" % S["recycle"], "", PCT, "internal recycle + TSF return", True)
    res("ret_share", "Tailings water returned from the TSF", "=IF(N{s}=0,0,N{r}/N{s})".format(s=M["slurry"], r=M["ret"]), "", PCT)
    res("evap_tot", "TSF evaporation (pond + beach + net return water pond)", "=N%d+N%d-N%d" % (M["evap_pond"], M["evap_beach"], M["rwp_net"]),
        "m3/a", NUM)
    res("max_surplus", "Largest monthly surplus stored on the TSF", "=MAX(B%d:M%d)" % (M["surplus"], M["surplus"]), "m3", NUM,
        "0 = water deficit every month")
    res("tsf_storm", "TSF storm storage (1-in-100-yr 72-h on the basin)", "=%s/1000*%s*10000" % (c["r100_72"], c["tsf_area"]), "m3", NUM)
    res("freeboard", "Minimum operating freeboard below the spillway", "=%s/1000+%s" % (c["r100_72"], c["wave"]), "m", NUM2,
        "storm storage depth + wave allowance", True)
    res("event_pond", "Plant stormwater event pond (proposed)", "=%s/1000*%s*%s*10000" % (c["r100_24"], c["plant_c"], c["c_plant"]), "m3", NUM,
        "1-in-100-yr 24-h runoff of the plant terrace", True)
    res("rise", "TSF rate of rise (Stage 1 footprint)", "=$B$%d*%s/%s/(%s*10000)" % (S["tt"], c["hours"], c["rho_d"], c["tsf_area"]), "m/a",
        NUM2, "> 2-3 m/a: enlarge the footprint at PFS")
    res("raw_tank_h", "Raw water tank residence at peak demand", "=%s/%s" % (c["raw_tank"], RS["raw_peak"]), "h", NUM1)
    res("pw_tank_min", "Process water tank residence", "=%s/C%d*60" % (c["pw_tank"], S["grind"]), "min", NUM1)
    res("rwp_h", "Return water pond residence at peak return", "=%s/MAX(B%d:M%d)" % (c["rwp_vol"], M["ret_rate"], M["ret_rate"]), "h", NUM1)
    res("barge_use", "Decant barge utilisation at peak return", "=MAX(B%d:M%d)/%s" % (M["ret_rate"], M["ret_rate"], c["barge"]), "", PCT)
    ws.freeze_panes = "B5"

    # ---- chart
    ch = BarChart()
    ch.type = "col"
    ch.style = 10
    ch.title = "Monthly raw water make-up and TSF return (m3/h)"
    ch.y_axis.title = "m3/h"
    ch.add_data(Reference(ws, min_col=1, max_col=13, min_row=M["raw_rate"], max_row=M["ret_rate"]), from_rows=True, titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=2, max_col=13, min_row=rowk["days"] - 1))
    ch.height, ch.width = 8, 18
    ch.roundedCorners = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.legend.overlay = False
    ch.y_axis.title.overlay = False
    ch.title.overlay = False
    ws.add_chart(ch, "P4")

    # ================================================================ Water Management sheet
    title(wm, "Water management plan - objectives, infrastructure, water classes, design criteria, TARP, monitoring",
          "Concept level; to be detailed with site climate, hydrology and hydrogeology data in the ESIA and DFS. Proposed items are not yet "
          "in the 3D model or the CAPEX estimate.")
    for col, w in zip("ABCDE", (40, 60, 52, 52, 30)):
        wm.column_dimensions[col].width = w
    r3 = 4

    def table(t, hdrs, data, height=28):
        nonlocal r3
        put(wm, "A%d" % r3, t, fb, border=False)
        r3 += 1
        head(wm, r3, hdrs)
        r3 += 1
        for row in data:
            for k, v_ in enumerate(row):
                put(wm, "%s%d" % ("ABCDE"[k], r3), v_, fb if k == 0 else fn)
                wm["%s%d" % ("ABCDE"[k], r3)].alignment = wrap
            wm.row_dimensions[r3].height = height
            r3 += 1
        r3 += 1

    objs = [(a, b, c_ % ("%.2f" % V["bf_margin"]) if "%s" in c_ else c_) for a, b, c_ in OBJECTIVES]
    table("1. Objectives and targets", ["Objective", "Description", "Target"], objs, 22)
    table("2. Water management infrastructure", ["Item", "Status", "Capacity / size", "Function"], INFRA, 22)
    table("3. Water classes and routing", ["Water class", "Sources", "Routing / use", "Release"], CLASSES, 28)
    put(wm, "A%d" % r3, "4. Design criteria and checks (linked to 'Water Balance')", fb, border=False)
    r3 += 1
    head(wm, r3, ["Criterion", "Basis", "Result", "Unit"])
    r3 += 1
    WB = "'Water Balance'!"
    crit = [("Bore field capacity", "Peak-month raw water x %.2f margin" % V["bf_margin"], RS["bore"], "m3/h", NUM1),
            ("TSF minimum operating freeboard", "1-in-100-yr 72-h storm stored on the basin + wave allowance", RS["freeboard"], "m", NUM2),
            ("TSF storm storage", "1-in-100-yr 72-h rainfall on the TSF basin", RS["tsf_storm"], "m3", NUM),
            ("Plant stormwater event pond", "1-in-100-yr 24-h runoff of the plant terrace", RS["event_pond"], "m3", NUM),
            ("Process water recycled", "Internal recycle + TSF return", RS["recycle"], "", PCT),
            ("Raw water tank residence", "At peak demand", RS["raw_tank_h"], "h", NUM1),
            ("TSF rate of rise", "Stage 1 footprint", RS["rise"], "m/a", NUM2)]
    for lab, basis, ref, unit, fmt in crit:
        put(wm, "A%d" % r3, lab, fb)
        put(wm, "B%d" % r3, basis)
        put(wm, "C%d" % r3, "=" + WB + ref, fl, fmt)
        put(wm, "D%d" % r3, unit)
        r3 += 1
    r3 += 1
    table("5. Trigger action response plan (TARP)", ["Trigger", "Green - normal", "Amber - alert", "Red - action"], TARP, 44)
    table("6. Monitoring and reporting", ["Item", "Scope", "Frequency"], MONITOR, 22)
    put(wm, "A%d" % r3, "Roles: process manager owns the water balance; environment manager owns monitoring and licences; TSF Engineer of "
                        "Record reviews freeboard and pond management.", fs, border=False)
    wm.freeze_panes = "A4"

    out = {k: P[k] for k in ("w_ore", "w_flot", "w_grind", "w_cake", "w_lf", "w_lf_of", "w_add", "w_tt", "w_sart", "internal", "topup_h",
                             "evap_tot", "raw_avg", "raw_peak", "peak_month", "bore", "raw_t", "ret_share", "ret_h", "raw_proc_h", "recycle",
                             "ret_peak", "max_surplus", "tsf_storm", "freeboard", "event_pond", "rise", "raw_tank_h", "pw_tank_min", "rwp_h",
                             "barge_use", "ore_h", "conc_h", "tails_h")}
    out["monthly"] = P["monthly"]
    out["annual"] = P["annual"]
    out["inputs"] = V
    out["climate"] = {"rain": RAIN, "pan": PAN, "days": DAYS}
    ann = {k: "'Water Balance'!$N$%d" % M[k] for k in M}
    out["_cells"] = {"C": C, "S": S, "M": M, "RS": RS, "annual": ann, "rho_d": "'Water Balance'!" + C["rho_d"],
                     "evap_tot": "'Water Balance'!" + RS["evap_tot"], "raw_a": "'Water Balance'!" + RS["raw_a"]}
    return out
