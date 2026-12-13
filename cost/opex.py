# -*- coding: utf-8 -*-
"""
Operating cost estimate (OPEX) sheets for the CIP Au-Cu concentrator workbook - concept level (+/-30 %).

Built by make_cost_estimate.py: add_opex(wb, h) adds OPEX Summary / OPEX Inputs / OPEX Power / OPEX Consumables /
OPEX Labour with live formulas, linked to the CAPEX sheets (equipment value for maintenance, total capital for
insurance, throughput from Inputs). Returns a python mirror of the results for verification.
"""
from openpyxl.chart import BarChart, Reference

# ------------------------------------------------------------------------------------------------ data
OPEX_INPUTS = [
    ("sec", "Production basis"),
    ("ore", "Ore milled", "=Inputs!$B$6", "t/a", "Linked to CAPEX Inputs (design throughput 1.0 Mtpa)", "num", False),
    ("hours", "Plant operating hours", 8000, "h/a", "Design basis 91.3 % availability", "num", False),
    ("fracB", "Share of annual feed treated in mode B (mixed ore, oxide flotation on)", 0.50, "of feed",
     "Assumed ore mix - update from the mine plan", "pct", True),
    ("fracC", "Share of annual feed treated in mode C (oxide-rich, acid leach + SX-EW on)", 0.20, "of feed",
     "Assumed ore mix - update from the mine plan", "pct", True),
    ("cath", "Cu cathode capacity at 100 % mode C operation", 4000, "t/a Cu", "Design basis (SX-EW sizing)", "num", False),
    ("sec", "Prices"),
    ("power", "Grid power tariff", 0.10, "US$/kWh", "Assumed industrial tariff incl. demand charges", "usd2", True),
    ("diesel", "Diesel delivered to site", 1.10, "US$/L", "Assumed", "usd2", False),
    ("sec", "Site services"),
    ("camp", "Camp services & catering", 55, "US$/person-day", "Contracted camp management, catering, cleaning, laundry", "usd", False),
    ("onsite", "Average share of workforce on site (camp occupancy)", 0.55, "of headcount", "FIFO 2:2 roster + residential day staff", "pct", False),
    ("fifo_share", "Share of workforce on fly-in fly-out", 0.60, "of headcount", "Remainder recruited locally / bussed", "pct", False),
    ("fifo_trips", "FIFO return trips per person per year", 26, "trips/a", "2 weeks on / 2 weeks off roster", "num", False),
    ("fifo_cost", "Charter cost per return trip (per seat)", 650, "US$/trip", "Charter via the site airstrip", "usd", False),
    ("sec", "Maintenance, G&A, tailings"),
    ("maint_eq", "Maintenance materials & contracts - share of equipment supply cost", 0.05, "per year",
     "Typical 4-6 % p.a. for mineral processing equipment (liners & media costed separately)", "pct", False),
    ("maint_oth", "Maintenance - share of other direct capital (civil, buildings, infrastructure)", 0.0075, "per year",
     "Buildings, roads, TSF, camp, airstrip upkeep", "pct", False),
    ("insurance", "Insurance - share of total capital cost", 0.005, "per year", "Property damage & business interruption", "pct", False),
    ("ga", "General & administration (fixed)", 3000000, "US$/a",
     "Head-office support, IT & communications, licences, community relations, consultants, environmental monitoring", "usd", False),
    ("tsf", "Tailings storage & environmental management", 0.25, "US$/t", "Spigot relocation, decant operation, monitoring, dust control", "usd2", False),
]

# area / load, basis, value, unit, notes
POWER = [
    ("1100 Primary crushing & stockpile reclaim", "all", 1.6, "kWh/t", "Jaw crusher 160 kW, feeders, conveyors, dust collector"),
    ("1200 SABC grinding & classification", "all", 30.5, "kWh/t", "SAG 1.6 MW + ball mill 1.8 MW at 125 t/h = 27.2 kWh/t; pebble crusher, cyclone pumps"),
    ("1200 Gravity concentration & ILR", "all", 0.6, "kWh/t", "Centrifugal concentrators, screen, ILR"),
    ("1300 Cu flotation & concentrate handling", "all", 4.2, "kWh/t", "Cell mechanisms, blowers, pumps, pressure filter"),
    ("1400 Leach, CIP, tails thickening & detox", "all", 5.0, "kWh/t", "Agitators, leach blower, thickeners, slurry pumps"),
    ("1500 Elution, regeneration & gold room", "all", 0.9, "kWh/t", "Pumps, kiln drive, EW rectifiers, furnaces (heater on diesel)"),
    ("1600 SART", "all", 0.8, "kWh/t", "Reactors, thickeners, filter press, scrubber"),
    ("1700 Acid leach & CCD (mode C feed only)", "modeC", 4.0, "kWh/t", "Agitators, CCD thickeners & pumps"),
    ("1700 Solvent extraction & electrolyte circuit (mode C)", "modeC", 1.5, "kWh/t", "Mixers, PLS/raffinate pumps, filters"),
    ("1700 Cu electrowinning (per t Cu cathode)", "cathode", 2100, "kWh/t Cu", "Rectiformer DC load ~2.0 MWh/t Cu + tankhouse"),
    ("1800 Reagents, water services & bore field", "all", 2.2, "kWh/t", "Reagent make-up, raw/process water, bore pumps"),
    ("2000 Tailings delivery & return water", "all", 1.3, "kWh/t", "Tailings pumps, decant barge, return water"),
    ("Plant lighting, HVAC, workshop, warehouse, admin", "fixed", 450, "kW avg", "Continuous average load"),
    ("Assay laboratory", "fixed", 250, "kW avg", "Furnaces, dust & fume extraction, HVAC"),
    ("Camp village", "fixed", 650, "kW avg", "192 rooms, kitchen, laundry, STP"),
    ("Airstrip (AGL, terminal, fuel facility)", "fixed", 40, "kW avg", "Pilot-activated lighting"),
]

# category, item, basis, consumption, unit, price, price unit, notes
CONS = [
    ("Grinding media & wear parts", "SAG mill grinding balls (125 mm)", "all", 0.35, "kg/t", 1250, "US$/t", "Forged steel"),
    ("Grinding media & wear parts", "Ball mill grinding balls (60 mm)", "all", 0.55, "kg/t", 1300, "US$/t", "Forged steel"),
    ("Grinding media & wear parts", "Mill liners (SAG + ball mill)", "all", 0.95, "US$/t", None, "", "Annualised relines"),
    ("Grinding media & wear parts", "Crusher liners & wear parts", "all", 0.12, "US$/t", None, "", "Jaw & pebble crusher"),
    ("Reagents", "Sodium cyanide (net of SART recycle)", "all", 0.45, "kg/t", 2600, "US$/t", "Leach, ILR, elution"),
    ("Reagents", "Quicklime (CaO)", "all", 1.6, "kg/t", 280, "US$/t", "pH control, detox, neutralisation"),
    ("Reagents", "PAX collector", "all", 0.045, "kg/t", 2300, "US$/t", "Flotation"),
    ("Reagents", "MIBC frother", "all", 0.025, "kg/t", 2800, "US$/t", "Flotation"),
    ("Reagents", "NaHS - sulphidisation (modes B & C)", "modeBC", 0.25, "kg/t", 900, "US$/t", "Oxide flotation"),
    ("Reagents", "NaHS - SART precipitation", "all", 0.06, "kg/t", 900, "US$/t", "SART"),
    ("Reagents", "Flocculant", "all", 0.045, "kg/t", 3200, "US$/t", "8 thickeners"),
    ("Reagents", "Copper sulphate (detox catalyst)", "all", 0.03, "kg/t", 2000, "US$/t", "SO2/air detox"),
    ("Reagents", "Sodium metabisulphite (SO2 source)", "all", 0.65, "kg/t", 550, "US$/t", "SO2/air detox"),
    ("Reagents", "Activated carbon make-up", "all", 0.035, "kg/t", 3500, "US$/t", "Attrition losses ~40 g/t"),
    ("Reagents", "Hydrochloric acid (acid wash)", "all", 0.12, "kg/t", 350, "US$/t", "Elution"),
    ("Reagents", "Caustic soda", "all", 0.10, "kg/t", 650, "US$/t", "Elution, HCN scrubber"),
    ("Reagents", "Sulphuric acid - SART acidification", "all", 0.25, "kg/t", 180, "US$/t", "SART"),
    ("Reagents", "Sulphuric acid - acid leach (mode C)", "modeC", 25.0, "kg/t", 180, "US$/t", "Oxide Cu leach pH 1.5-2.0"),
    ("Reagents", "Antiscalant", "all", 0.01, "kg/t", 3000, "US$/t", "Process water"),
    ("Reagents", "SX extractant & diluent make-up (per t Cu cathode)", "cathode", 45, "US$/t Cu", None, "", "Entrainment & degradation losses"),
    ("Reagents", "EW consumables - cobalt sulphate, guar, anodes (per t Cu)", "cathode", 60, "US$/t Cu", None, "", "Tankhouse"),
    ("Fuels & other consumables", "Diesel - elution heater, kiln, plant mobile equipment", "all", 0.45, "L/t", 1.10, "US$/L", "Price linked to OPEX Inputs"),
    ("Fuels & other consumables", "Gold room fluxes, crucibles, LPG", "all", 0.05, "US$/t", None, "", ""),
    ("Fuels & other consumables", "Laboratory consumables", "all", 0.30, "US$/t", None, "", "Fire assay fluxes, crucibles, wet-chem reagents"),
    ("Fuels & other consumables", "Screen panels, filter cloths, cyclone & pump wear parts", "all", 0.40, "US$/t", None, "", ""),
    ("Fuels & other consumables", "Water treatment chemicals & PPE", "all", 0.08, "US$/t", None, "", ""),
]

# department, role, headcount, annual cost per person (fully loaded US$), notes
LABOUR = [
    ("Management & administration", "General manager", 1, 320000, "Expatriate"),
    ("Management & administration", "Processing plant manager", 1, 260000, "Expatriate"),
    ("Management & administration", "Finance, HR, supply & administration staff", 14, 45000, "National"),
    ("Management & administration", "HSE manager", 1, 180000, "Expatriate"),
    ("Management & administration", "HSE officers & medics", 6, 45000, "National"),
    ("Operations", "Shift superintendents (4 panels)", 4, 150000, "Expatriate / senior national"),
    ("Operations", "Control room operators", 8, 42000, "4 panels x 2"),
    ("Operations", "Crushing operators", 8, 32000, "4 panels x 2"),
    ("Operations", "Grinding & gravity operators", 8, 32000, "4 panels x 2"),
    ("Operations", "Flotation & concentrate operators", 8, 32000, "4 panels x 2"),
    ("Operations", "Leach, CIP, SART & detox operators", 12, 32000, "4 panels x 3"),
    ("Operations", "Elution & gold room operators (secure)", 8, 45000, "Day shift + security vetting"),
    ("Operations", "SX-EW & acid leach operators", 8, 32000, "4 panels x 2"),
    ("Operations", "Reagents, water & TSF operators", 8, 30000, "4 panels x 2"),
    ("Operations", "Utility operators & labourers", 16, 18000, "4 panels x 4"),
    ("Maintenance", "Maintenance manager", 1, 220000, "Expatriate"),
    ("Maintenance", "Maintenance planners & reliability engineers", 4, 110000, ""),
    ("Maintenance", "Mechanical fitters & boilermakers", 24, 40000, ""),
    ("Maintenance", "Electricians & instrument technicians", 16, 45000, ""),
    ("Maintenance", "Crane & mobile equipment operators", 6, 30000, ""),
    ("Metallurgy & laboratory", "Chief metallurgist", 1, 220000, "Expatriate"),
    ("Metallurgy & laboratory", "Plant metallurgists", 3, 110000, ""),
    ("Metallurgy & laboratory", "Laboratory manager", 1, 140000, ""),
    ("Metallurgy & laboratory", "Laboratory technicians & samplers", 16, 28000, "Shift + day"),
    ("Site services", "Security officers (incl. gold room)", 16, 18000, ""),
    ("Site services", "Airstrip & ARFF crew", 6, 35000, ""),
]

SUM_ROWS = [
    ("Power", "power", "Variable"),
    ("Grinding media & wear parts", "cons:Grinding media & wear parts", "Variable"),
    ("Reagents", "cons:Reagents", "Variable"),
    ("Fuels & other consumables", "cons:Fuels & other consumables", "Variable"),
    ("Labour (%d employees)", "labour", "Fixed"),
    ("Maintenance materials & contracts", "maint", "Semi-fixed"),
    ("Camp services & catering", "camp", "Fixed"),
    ("FIFO travel", "fifo", "Fixed"),
    ("Tailings storage & environmental management", "tsf", "Variable"),
    ("General & administration", "ga", "Fixed"),
    ("Insurance", "ins", "Fixed"),
]


def add_opex(wb, h):
    put, head, title = h["put"], h["head"], h["title"]
    fb, fn, fi, fl, ft, fs = h["f_bold"], h["f_norm"], h["f_input"], h["f_link"], h["f_total"], h["f_sub"]
    fill_key, fill_tot, fill_head, fhead = h["fill_key"], h["fill_tot"], h["fill_head"], h["f_head"]
    USD, NUM, NUM1, PCT = h["USD"], h["NUM"], h["NUM1"], h["PCT"]
    USD2 = '$#,##0.00;($#,##0.00);"-"'
    fmts = {"num": NUM, "pct": PCT, "usd": USD, "usd2": USD2}
    cap = h["capex"]      # python values from the CAPEX build
    V = {}

    ws_s = wb.create_sheet("OPEX Summary")
    ws_i = wb.create_sheet("OPEX Inputs")
    ws_p = wb.create_sheet("OPEX Power")
    ws_c = wb.create_sheet("OPEX Consumables")
    ws_l = wb.create_sheet("OPEX Labour")

    # ---------------------------------------------------------------- inputs
    title(ws_i, "OPEX inputs - production basis, prices, site services, maintenance and G&A",
          "Blue = input; green = linked to another sheet; yellow = key assumption. US$, Q4-2026 real terms.")
    head(ws_i, 4, ["Parameter", "Value", "Unit", "Basis / source"], [66, 15, 16, 86])
    C = {}
    r = 5
    for it in OPEX_INPUTS:
        if it[0] == "sec":
            put(ws_i, "A%d" % r, it[1], fb, border=False)
            r += 1
            continue
        key, lab, val, unit, basis, fmt, keyfill = it
        put(ws_i, "A%d" % r, lab)
        isf = isinstance(val, str)
        if isf:
            val = "=" + h["throughput_cell"]
        put(ws_i, "B%d" % r, val, fl if isf else fi, fmts[fmt], fill_key if keyfill else None)
        put(ws_i, "C%d" % r, unit)
        put(ws_i, "D%d" % r, basis)
        C[key] = "'OPEX Inputs'!$B$%d" % r
        V[key] = cap["throughput"] if isf else val
        r += 1

    def basis_qty(b):
        """formula + python value for the tonnage the consumption applies to"""
        if b == "all":
            return C["ore"], V["ore"]
        if b == "modeC":
            return "%s*%s" % (C["ore"], C["fracC"]), V["ore"] * V["fracC"]
        if b == "modeBC":
            return "%s*(%s+%s)" % (C["ore"], C["fracB"], C["fracC"]), V["ore"] * (V["fracB"] + V["fracC"])
        if b == "cathode":
            return "%s*%s" % (C["cath"], C["fracC"]), V["cath"] * V["fracC"]
        raise ValueError(b)

    # ---------------------------------------------------------------- power
    title(ws_p, "OPEX - power", "Specific energy by area (kWh per tonne of the stated basis) or continuous average load for fixed consumers.")
    head(ws_p, 4, ["Area / load", "Applies to", "Specific energy / load", "Unit", "Annual energy (MWh/a)", "Annual cost (US$/a)",
                   "US$/t milled", "Basis"], [52, 18, 14, 10, 16, 16, 12, 70])
    labels = {"all": "all ore milled", "modeC": "mode C feed", "cathode": "Cu cathode (t)", "fixed": "8,760 h/a"}
    py_mwh = 0.0
    for i, (lab, b, val, unit, note) in enumerate(POWER):
        rr = 5 + i
        put(ws_p, "A%d" % rr, lab)
        put(ws_p, "B%d" % rr, labels[b])
        put(ws_p, "C%d" % rr, val, fi, NUM1)
        put(ws_p, "D%d" % rr, unit)
        if b == "fixed":
            put(ws_p, "E%d" % rr, "=C%d*8760/1000" % rr, fn, NUM)
            mwh = val * 8760 / 1000.0
        else:
            fq, vq = basis_qty(b)
            put(ws_p, "E%d" % rr, "=C%d*%s/1000" % (rr, fq), fn, NUM)
            mwh = val * vq / 1000.0
        py_mwh += mwh
        put(ws_p, "F%d" % rr, "=E%d*1000*%s" % (rr, C["power"]), fn, USD)
        put(ws_p, "G%d" % rr, "=IF(%s=0,0,F%d/%s)" % (C["ore"], rr, C["ore"]), fn, USD2)
        put(ws_p, "H%d" % rr, note)
    pl = 4 + len(POWER)
    put(ws_p, "A%d" % (pl + 1), "TOTAL POWER", ft, fill=fill_tot)
    for col, fmt in (("E", NUM), ("F", USD), ("G", USD2)):
        put(ws_p, "%s%d" % (col, pl + 1), "=SUM(%s5:%s%d)" % (col, col, pl), ft, fmt, fill_tot)
    put(ws_p, "A%d" % (pl + 2), "Average electrical demand (MW)")
    put(ws_p, "E%d" % (pl + 2), "=E%d/8760" % (pl + 1), fb, '0.0')
    put(ws_p, "A%d" % (pl + 3), "Specific energy, whole site (kWh per t milled)")
    put(ws_p, "E%d" % (pl + 3), "=IF(%s=0,0,E%d*1000/%s)" % (C["ore"], pl + 1, C["ore"]), fb, '0.0')
    POWER_TOT = "'OPEX Power'!$F$%d" % (pl + 1)
    V["power_cost"] = py_mwh * 1000 * V["power"]
    V["mwh"] = py_mwh

    # ---------------------------------------------------------------- consumables
    title(ws_c, "OPEX - grinding media, reagents and consumables",
          "Consumption per tonne of the stated basis x delivered price. Modes B/C shares and prices on OPEX Inputs.")
    head(ws_c, 4, ["Category", "Item", "Applies to", "Consumption", "Unit", "Delivered price", "Price unit", "Annual quantity",
                   "Annual cost (US$/a)", "US$/t milled", "Notes"], [26, 50, 16, 12, 10, 13, 9, 14, 16, 12, 40])
    labels_c = {"all": "all ore milled", "modeC": "mode C feed", "modeBC": "mode B + C feed", "cathode": "Cu cathode (t)"}
    py_cat = {}
    for i, (cat, item, b, cons, unit, price, punit, note) in enumerate(CONS):
        rr = 5 + i
        fq, vq = basis_qty(b)
        put(ws_c, "A%d" % rr, cat)
        put(ws_c, "B%d" % rr, item)
        put(ws_c, "C%d" % rr, labels_c[b])
        put(ws_c, "D%d" % rr, cons, fi, '0.000' if cons < 1 else '#,##0.00')
        put(ws_c, "E%d" % rr, unit)
        if unit == "kg/t":
            put(ws_c, "F%d" % rr, price, fi, USD)
            put(ws_c, "G%d" % rr, punit)
            put(ws_c, "H%d" % rr, "=D%d*%s/1000" % (rr, fq), fn, NUM1)
            put(ws_c, "I%d" % rr, "=H%d*F%d" % (rr, rr), fn, USD)
            cost = cons * vq / 1000.0 * price
        elif unit == "L/t":
            put(ws_c, "F%d" % rr, "=" + C["diesel"], fl, USD2)
            put(ws_c, "G%d" % rr, punit)
            put(ws_c, "H%d" % rr, "=D%d*%s" % (rr, fq), fn, NUM)
            put(ws_c, "I%d" % rr, "=H%d*F%d" % (rr, rr), fn, USD)
            cost = cons * vq * V["diesel"]
        else:   # US$ per tonne of basis
            put(ws_c, "F%d" % rr, None)
            put(ws_c, "G%d" % rr, "")
            put(ws_c, "H%d" % rr, "=%s" % fq, fn, NUM)
            put(ws_c, "I%d" % rr, "=D%d*H%d" % (rr, rr), fn, USD)
            cost = cons * vq
        put(ws_c, "J%d" % rr, "=IF(%s=0,0,I%d/%s)" % (C["ore"], rr, C["ore"]), fn, USD2)
        put(ws_c, "K%d" % rr, note)
        py_cat[cat] = py_cat.get(cat, 0.0) + cost
    cl = 4 + len(CONS)
    put(ws_c, "B%d" % (cl + 1), "TOTAL CONSUMABLES", ft, fill=fill_tot)
    put(ws_c, "I%d" % (cl + 1), "=SUM(I5:I%d)" % cl, ft, USD, fill_tot)
    put(ws_c, "J%d" % (cl + 1), "=SUM(J5:J%d)" % cl, ft, USD2, fill_tot)
    ws_c.freeze_panes = "C5"

    # ---------------------------------------------------------------- labour
    title(ws_l, "OPEX - labour (owner-operated plant, 24/7 on a 4-panel roster)",
          "Annual cost per person is fully loaded: salary, allowances, on-costs, leave cover, training. Camp & flights are costed separately.")
    head(ws_l, 4, ["Department", "Role", "Headcount", "Annual cost per person (US$)", "Annual cost (US$/a)", "Notes"], [28, 48, 11, 16, 16, 30])
    py_lab, py_head = 0.0, 0
    for i, (dep, role, n, rate, note) in enumerate(LABOUR):
        rr = 5 + i
        put(ws_l, "A%d" % rr, dep)
        put(ws_l, "B%d" % rr, role)
        put(ws_l, "C%d" % rr, n, fi, NUM)
        put(ws_l, "D%d" % rr, rate, fi, USD)
        put(ws_l, "E%d" % rr, "=C%d*D%d" % (rr, rr), fn, USD)
        put(ws_l, "F%d" % rr, note)
        py_lab += n * rate
        py_head += n
    ll = 4 + len(LABOUR)
    put(ws_l, "B%d" % (ll + 1), "TOTAL LABOUR", ft, fill=fill_tot)
    put(ws_l, "C%d" % (ll + 1), "=SUM(C5:C%d)" % ll, ft, NUM, fill_tot)
    put(ws_l, "E%d" % (ll + 1), "=SUM(E5:E%d)" % ll, ft, USD, fill_tot)
    HEAD = "'OPEX Labour'!$C$%d" % (ll + 1)
    LAB = "'OPEX Labour'!$E$%d" % (ll + 1)

    # ---------------------------------------------------------------- summary
    title(ws_s, "Cu-Au CIP Concentrator (1.0 Mtpa) - Operating Cost Estimate (OPEX)",
          "Concept level (+/-30 %), US$ Q4-2026 real, steady-state year. Plant gate: excludes mining, concentrate & cathode transport and "
          "treatment/refining charges, royalties, taxes and sustaining capital.")
    head(ws_s, 4, ["Cost element", "Annual cost (US$/a)", "US$/t milled", "% of total", "Behaviour"], [52, 18, 14, 11, 13])
    maint_f = "=%s*'Directs'!$C$21+%s*('Directs'!$N$21-'Directs'!$C$21)" % (C["maint_eq"], C["maint_oth"])
    forms = {
        "power": "=" + POWER_TOT,
        "labour": "=" + LAB,
        "maint": maint_f,
        "camp": "=%s*%s*365*%s" % (HEAD, C["onsite"], C["camp"]),
        "fifo": "=%s*%s*%s*%s" % (HEAD, C["fifo_share"], C["fifo_trips"], C["fifo_cost"]),
        "tsf": "=%s*%s" % (C["tsf"], C["ore"]),
        "ga": "=" + C["ga"],
        "ins": "=%s*'CAPEX Summary'!$C$32" % C["insurance"],
    }
    pyv = {
        "power": V["power_cost"], "labour": py_lab,
        "maint": V["maint_eq"] * cap["equipment"] + V["maint_oth"] * (cap["total_direct"] - cap["equipment"]),
        "camp": py_head * V["onsite"] * 365 * V["camp"], "fifo": py_head * V["fifo_share"] * V["fifo_trips"] * V["fifo_cost"],
        "tsf": V["tsf"] * V["ore"], "ga": V["ga"], "ins": V["insurance"] * cap["total"],
    }
    out = {}
    for i, (lab, key, beh) in enumerate(SUM_ROWS):
        rr = 5 + i
        put(ws_s, "A%d" % rr, lab % py_head if "%d" in lab else lab)
        if key.startswith("cons:"):
            cat = key[5:]
            put(ws_s, "B%d" % rr, "=SUMIFS('OPEX Consumables'!$I$5:$I$%d,'OPEX Consumables'!$A$5:$A$%d,\"%s\")" % (cl, cl, cat), fl, USD)
            out[lab] = py_cat.get(cat, 0.0)
        else:
            put(ws_s, "B%d" % rr, forms[key], fl if key in ("power", "labour") else fn, USD)
            out[lab % py_head if "%d" in lab else lab] = pyv[key]
        put(ws_s, "C%d" % rr, "=IF(%s=0,0,B%d/%s)" % (C["ore"], rr, C["ore"]), fn, USD2)
        put(ws_s, "D%d" % rr, "=IF($B$16=0,0,B%d/$B$16)" % rr, fn, PCT)
        put(ws_s, "E%d" % rr, beh)
    put(ws_s, "A16", "TOTAL OPERATING COST", h["f_total"], fill=fill_tot)
    put(ws_s, "B16", "=SUM(B5:B15)", ft, USD, fill_tot)
    put(ws_s, "C16", "=SUM(C5:C15)", ft, USD2, fill_tot)
    put(ws_s, "D16", "=SUM(D5:D15)", fb, PCT, fill_tot)
    put(ws_s, "A18", "Accuracy range - low (-30 %)")
    put(ws_s, "B18", "=B16*0.7", fn, USD)
    put(ws_s, "C18", "=C16*0.7", fn, USD2)
    put(ws_s, "A19", "Accuracy range - high (+30 %)")
    put(ws_s, "B19", "=B16*1.3", fn, USD)
    put(ws_s, "C19", "=C16*1.3", fn, USD2)
    put(ws_s, "A21", "Key indicators", fb, border=False)
    put(ws_s, "A22", "Annual electricity (MWh/a)")
    put(ws_s, "B22", "='OPEX Power'!$E$%d" % (pl + 1), fl, NUM)
    put(ws_s, "A23", "Average electrical demand (MW)")
    put(ws_s, "B23", "='OPEX Power'!$E$%d" % (pl + 2), fl, '0.0')
    put(ws_s, "A24", "Employees (owner's workforce)")
    put(ws_s, "B24", "=" + HEAD, fl, NUM)
    put(ws_s, "A25", "Fixed + semi-fixed share of operating cost")
    put(ws_s, "B25", '=IF(B16=0,0,SUMIFS(B5:B15,E5:E15,"Fixed")/B16+SUMIFS(B5:B15,E5:E15,"Semi-fixed")/B16)', fn, PCT)
    put(ws_s, "A26", "Variable cost (US$/t milled)")
    put(ws_s, "B26", '=IF(%s=0,0,SUMIFS(B5:B15,E5:E15,"Variable")/%s)' % (C["ore"], C["ore"]), fn, USD2)
    put(ws_s, "A28", "Not included: mining, ore haulage to the ROM pad, concentrate / cathode / dore transport, smelter TC/RC, refining, "
                     "royalties, corporate overheads, sustaining capital (TSF raises), closure provisions.", fs, border=False)
    ch = BarChart()
    ch.type = "bar"
    ch.style = 10
    ch.title = "Operating cost by element (US$ per t milled)"
    ch.y_axis.numFmt = '$#,##0.00'
    ch.add_data(Reference(ws_s, min_col=3, min_row=4, max_row=15), titles_from_data=True)
    ch.set_categories(Reference(ws_s, min_col=1, min_row=5, max_row=15))
    ch.legend = None
    ch.height, ch.width = 10, 20
    ch.roundedCorners = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.x_axis.scaling.orientation = "maxMin"
    ws_s.add_chart(ch, "G4")
    ws_s.freeze_panes = "A5"

    total = sum(out.values())
    variable = sum(v for (lab, key, beh), v in zip(SUM_ROWS, out.values()) if beh == "Variable")
    return {"elements": {k: round(v) for k, v in out.items()}, "total": round(total), "per_t": round(total / V["ore"], 2),
            "mwh": round(V["mwh"]), "headcount": py_head, "avg_mw": round(V["mwh"] / 8760.0, 2),
            "_cells": {"fracB": C["fracB"], "fracC": C["fracC"], "ore": C["ore"]},
            "_py": {"fracB": V["fracB"], "fracC": V["fracC"], "ore": V["ore"], "opex_total": total, "opex_var": variable / V["ore"]}}
