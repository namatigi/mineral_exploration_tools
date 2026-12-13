# -*- coding: utf-8 -*-
"""
Financial model (NPV / IRR) for the CIP Au-Cu concentrator workbook - concept level, real terms, unlevered.

add_finance(wb, h) adds: Financial Inputs, Financial Model (annual cash flow + key results), Sensitivity (NPV/IRR table +
tornado chart) and Sensitivity Calc (one full after-tax cash flow per scenario, all formulas). Linked live to CAPEX Summary
(initial capital), OPEX Summary (fixed + variable plant operating cost) and OPEX Inputs (ore mix by operating mode).
A python mirror of every number is returned for verification after Excel recalculates.
"""
from openpyxl.chart import BarChart, Reference
from openpyxl.utils import get_column_letter

YEARS = list(range(-1, 14))          # -1, 0 construction; 1..12 production; 13 closure
LOM = 12
COLS = [get_column_letter(3 + i) for i in range(len(YEARS))]   # C .. Q
OZ = 31.1035
LB = 2204.62

FIN_INPUTS = [
    ("sec", "Schedule"),
    ("ramp", "Year-1 throughput (ramp-up)", 0.85, "of design", "Typical first-year ramp-up", "pct", False),
    ("ph1", "Initial capital spent in construction year 1", "=SCHEDC1", "of total",
     "Linked: schedule-derived S-curve (Schedule Cashflow); remainder in construction year 2", "pct", False),
    ("sec", "Ore grades by operating mode (mode shares linked to OPEX Inputs)"),
    ("shB", "Share of feed - mode B (mixed)", "=FRACB", "of feed", "Linked to OPEX Inputs", "pct", False),
    ("shC", "Share of feed - mode C (oxide-rich)", "=FRACC", "of feed", "Linked to OPEX Inputs", "pct", False),
    ("shA", "Share of feed - mode A (sulphide)", "=1-SHB-SHC", "of feed", "Remainder", "pct", False),
    ("auA", "Au grade - mode A ore", 1.6, "g/t", "ASSUMED - no resource model yet", "num2", True),
    ("auB", "Au grade - mode B ore", 1.6, "g/t", "ASSUMED", "num2", True),
    ("auC", "Au grade - mode C ore", 1.3, "g/t", "ASSUMED", "num2", True),
    ("csA", "Sulphide Cu grade - mode A ore", 0.0075, "Cu", "ASSUMED; consistent with ~3 % mass pull at 25 % Cu (design basis)", "pct2", True),
    ("csB", "Sulphide Cu grade - mode B ore", 0.0055, "Cu", "ASSUMED", "pct2", True),
    ("csC", "Sulphide Cu grade - mode C ore", 0.0020, "Cu", "ASSUMED", "pct2", True),
    ("coA", "Oxide Cu grade - mode A ore", 0.0005, "Cu", "ASSUMED", "pct2", True),
    ("coB", "Oxide Cu grade - mode B ore", 0.0025, "Cu", "ASSUMED", "pct2", True),
    ("coC", "Oxide Cu grade - mode C ore", 0.0090, "Cu", "ASSUMED; ~4,000 t/a cathode at 100 % mode C (SX-EW design)", "pct2", True),
    ("sec", "Metallurgical recoveries"),
    ("rAuD", "Au recovered to dore (gravity + CIP)", 0.65, "of head Au", "Gold not reporting to the Cu concentrate", "pct", False),
    ("rAuC", "Au reporting to Cu concentrate", 0.25, "of head Au", "Sulphide-associated gold", "pct", False),
    ("rCuS", "Sulphide Cu to concentrate", 0.88, "of sulphide Cu", "Rougher-scavenger-cleaner-column", "pct", False),
    ("rCuO", "Oxide Cu to concentrate (NaHS sulphidisation, modes B & C)", 0.45, "of oxide Cu", "Typical for malachite/azurite", "pct", False),
    ("rSX", "Oxide Cu in flotation tails to cathode (acid leach + SX-EW, mode C)", 0.75, "of oxide Cu in tails", "Acid leach + CCD + SX", "pct", False),
    ("rSART", "Cu recovered as Cu2S in SART", 0.02, "of head Cu", "CN-soluble Cu", "pct", False),
    ("cg", "Cu concentrate grade", 0.25, "Cu", "Design basis 22-28 % Cu", "pct", False),
    ("moist", "Concentrate moisture", 0.09, "w/w", "Pressure filter cake", "pct", False),
    ("sec", "Metal prices (long-term, real)"),
    ("pAu", "Gold price", 2800, "US$/oz", "ASSUMED long-term price - set to your price deck", "usd", True),
    ("pCu", "Copper price", 9500, "US$/t", "ASSUMED long-term price (~US$4.31/lb)", "usd", True),
    ("sec", "Payables, treatment & transport"),
    ("payD", "Dore gold payable", 0.999, "", "Refinery terms", "pct", False),
    ("chgD", "Dore refining, transport & insurance", 8, "US$/oz", "", "usd", False),
    ("payAuC", "Gold in concentrate payable", 0.92, "", "Smelter terms", "pct", False),
    ("payCu", "Copper in concentrate payable", 0.965, "", "Typical (1 unit deduction at 25 % Cu)", "pct", False),
    ("tc", "Concentrate treatment charge (TC)", 80, "US$/dmt", "Benchmark-type terms", "usd", False),
    ("rc", "Copper refining charge (RC)", 0.08, "US$/lb payable Cu", "Benchmark-type terms", "usd2", False),
    ("trC", "Concentrate transport (road, port, ocean freight)", 140, "US$/wmt", "ASSUMED remote site", "usd", False),
    ("trK", "Cathode transport & marketing", 120, "US$/t", "", "usd", False),
    ("payS", "Cu2S product payable (net of charges)", 0.80, "of Cu value", "Sold to smelter", "pct", False),
    ("sec", "Operating costs"),
    ("roy", "Government royalty", 0.05, "of NSR", "ASSUMED - jurisdiction dependent", "pct", True),
    ("mineC", "Contract mining cost per tonne of material moved", 3.20, "US$/t", "ASSUMED - open pit not in the design scope", "usd2", True),
    ("strip", "Strip ratio (waste : ore)", 3.5, "t/t", "ASSUMED", "num1", True),
    ("procF", "Plant & site operating cost - fixed part", "=OPEXFIX", "US$/a", "Linked: OPEX total less variable cost x design throughput", "usd", False),
    ("procV", "Plant & site operating cost - variable part", "=OPEXVAR", "US$/t", "Linked: OPEX Summary variable cost per tonne", "usd2", False),
    ("sec", "Capital"),
    ("capex", "Initial capital (CAPEX estimate incl. contingency)", "=CAPEXTOT", "US$", "Linked: CAPEX Summary", "usd", False),
    ("pre", "Mine pre-strip & contractor mobilisation", 15000000, "US$", "ASSUMED - mining outside the plant design scope", "usd", True),
    ("sus", "Sustaining capital (excl. TSF raises)", 0.015, "of initial capital p.a.", "Equipment replacements, minor works", "pct", False),
    ("tsfR", "TSF embankment raise (years 4 and 8)", 10000000, "US$ each", "Downstream raises (design basis)", "usd", False),
    ("clos", "Closure & rehabilitation (year after last production)", "=CLOSTOT", "US$",
     "Closure Estimate sheet (bottom-up, undiscounted, salvage not credited)", "usd", False),
    ("wc", "Working capital", 0.08, "of annual NSR", "~30 days receivables + stores, less payables", "pct", False),
    ("sec", "Tax & valuation"),
    ("tax", "Corporate income tax rate", 0.30, "", "ASSUMED - jurisdiction dependent", "pct", True),
    ("dep", "Tax depreciation life - initial capital & pre-strip (straight line)", 8, "years", "Sustaining capital expensed in year", "num", False),
    ("disc", "Discount rate (real, after tax)", 0.08, "", "Typical for a concept-stage Cu-Au project", "pct", True),
]


def add_finance(wb, h):
    put, head, title = h["put"], h["head"], h["title"]
    fb, fn, fi, fl, ft, fs = h["f_bold"], h["f_norm"], h["f_input"], h["f_link"], h["f_total"], h["f_sub"]
    fill_key, fill_tot, fill_head, fhead = h["fill_key"], h["fill_tot"], h["fill_head"], h["f_head"]
    USD, NUM, NUM1, PCT = h["USD"], h["NUM"], h["NUM1"], h["PCT"]
    USD2 = '$#,##0.00;($#,##0.00);"-"'
    PCT2 = '0.00%;(0.00%);"-"'
    MUSD = '$#,##0.0,,"M";($#,##0.0,,"M");"-"'
    fmts = {"num": NUM, "num1": NUM1, "num2": '0.00', "pct": PCT, "pct2": PCT2, "usd": USD, "usd2": USD2}
    oc = h["opex_cells"]

    ws_i = wb.create_sheet("Financial Inputs")
    ws_m = wb.create_sheet("Financial Model")
    ws_s = wb.create_sheet("Sensitivity")
    ws_c = wb.create_sheet("Sensitivity Calc")

    # ------------------------------------------------------------------ inputs
    title(ws_i, "Financial model inputs - grades, recoveries, prices, terms, costs, capital, tax",
          "Blue = input; green = linked to the CAPEX / OPEX sheets; yellow = key assumption. Real terms (US$ Q4-2026), unlevered, 100 % equity.")
    head(ws_i, 4, ["Parameter", "Value", "Unit", "Basis / source"], [70, 16, 20, 80])
    C, V = {}, {}
    links = {"=FRACB": "=" + oc["fracB"], "=FRACC": "=" + oc["fracC"], "=CAPEXTOT": "='CAPEX Summary'!$C$32",
             "=OPEXFIX": "='OPEX Summary'!$B$16-'OPEX Summary'!$B$26*" + oc["ore"], "=OPEXVAR": "='OPEX Summary'!$B$26",
             "=SCHEDC1": "=" + h["sched_c1_cell"], "=CLOSTOT": "=" + h["closure_cell"]}
    r = 5
    for it in FIN_INPUTS:
        if it[0] == "sec":
            put(ws_i, "A%d" % r, it[1], fb, border=False)
            r += 1
            continue
        key, lab, val, unit, basis, fmt, keyf = it
        C[key] = "'Financial Inputs'!$B$%d" % r
        put(ws_i, "A%d" % r, lab)
        if isinstance(val, str):
            if val in links:
                f = links[val]
            else:   # share A
                f = "=1-%s-%s" % (C["shB"], C["shC"])
            put(ws_i, "B%d" % r, f, fl if val in links else fn, fmts[fmt])
        else:
            put(ws_i, "B%d" % r, val, fi, fmts[fmt], fill_key if keyf else None)
            V[key] = val
        put(ws_i, "C%d" % r, unit)
        put(ws_i, "D%d" % r, basis)
        r += 1
    # python values of linked inputs
    V["shB"], V["shC"] = h["py"]["fracB"], h["py"]["fracC"]
    V["shA"] = 1 - V["shB"] - V["shC"]
    V["capex"] = h["py"]["capex"]
    V["procV"] = h["py"]["opex_var"]
    V["procF"] = h["py"]["opex_total"] - h["py"]["opex_var"] * h["py"]["ore"]
    V["ore"] = h["py"]["ore"]
    V["ph1"] = h["py"]["ph1"]
    V["clos"] = h["py"]["clos"]
    # derived production factors
    r += 1
    put(ws_i, "A%d" % r, "Derived (blended by mode share)", fb, border=False)
    r += 1
    D = {}
    derived = [
        ("gAu", "Blended Au head grade", "=%s*%s+%s*%s+%s*%s" % (C["shA"], C["auA"], C["shB"], C["auB"], C["shC"], C["auC"]), "g/t", '0.000'),
        ("fCuC", "Cu to concentrate per tonne ore", "=%s*%s*%s+%s*(%s*%s+%s*%s)+%s*(%s*%s+%s*%s)" % (
            C["shA"], C["csA"], C["rCuS"], C["shB"], C["csB"], C["rCuS"], C["coB"], C["rCuO"], C["shC"], C["csC"], C["rCuS"], C["coC"], C["rCuO"]),
         "t/t", '0.00000'),
        ("fCath", "Cu cathode per tonne ore", "=%s*%s*(1-%s)*%s" % (C["shC"], C["coC"], C["rCuO"], C["rSX"]), "t/t", '0.00000'),
        ("gCu", "Blended total Cu head grade", "=%s*(%s+%s)+%s*(%s+%s)+%s*(%s+%s)" % (
            C["shA"], C["csA"], C["coA"], C["shB"], C["csB"], C["coB"], C["shC"], C["csC"], C["coC"]), "Cu", PCT2),
        ("mine", "Mining cost per tonne ore", "=%s*(1+%s)" % (C["mineC"], C["strip"]), "US$/t ore", USD2),
    ]
    for key, lab, f, unit, fmt in derived:
        put(ws_i, "A%d" % r, lab)
        put(ws_i, "B%d" % r, f, fn, fmt)
        put(ws_i, "C%d" % r, unit)
        put(ws_i, "D%d" % r, "Formula")
        D[key] = "'Financial Inputs'!$B$%d" % r
        r += 1
    V["gAu"] = V["shA"] * V["auA"] + V["shB"] * V["auB"] + V["shC"] * V["auC"]
    V["fCuC"] = V["shA"] * V["csA"] * V["rCuS"] + V["shB"] * (V["csB"] * V["rCuS"] + V["coB"] * V["rCuO"]) + V["shC"] * (
        V["csC"] * V["rCuS"] + V["coC"] * V["rCuO"])
    V["fCath"] = V["shC"] * V["coC"] * (1 - V["rCuO"]) * V["rSX"]
    V["gCu"] = V["shA"] * (V["csA"] + V["coA"]) + V["shB"] * (V["csB"] + V["coB"]) + V["shC"] * (V["csC"] + V["coC"])
    V["mine"] = V["mineC"] * (1 + V["strip"])
    C.update(D)

    # ------------------------------------------------------------------ cash flow model
    title(ws_m, "Financial model - annual cash flow, NPV and IRR (real US$, unlevered, after tax)",
          "Construction years C1-C2, production years 1-12, closure in year 13. End-of-year discounting to the start of construction. "
          "All rows are formulas driven by Financial Inputs, CAPEX Summary and OPEX Summary.")
    ws_m.column_dimensions["A"].width = 52
    ws_m.column_dimensions["B"].width = 12
    for col in COLS:
        ws_m.column_dimensions[col].width = 13
    ws_m.column_dimensions["R"].width = 16
    HR = 22   # header row of the annual table
    put(ws_m, "A%d" % HR, "US$ unless stated", fhead, fill=fill_head)
    put(ws_m, "B%d" % HR, "Unit", fhead, fill=fill_head)
    for i, y in enumerate(YEARS):
        lab = ("C%d" % (y + 2)) if y <= 0 else ("Y%d" % y)
        put(ws_m, "%s%d" % (COLS[i], HR), lab, fhead, fill=fill_head)
    put(ws_m, "R%d" % HR, "Total / LOM", fhead, fill=fill_head)
    put(ws_m, "A%d" % (HR + 1), "Year index (0 = last construction year)")
    for i, y in enumerate(YEARS):
        put(ws_m, "%s%d" % (COLS[i], HR + 1), y, fi, NUM)
    IDX = HR + 1

    rows = {}
    order = [
        ("sec", "PRODUCTION"),
        ("ore", "Ore milled", "t", NUM, True),
        ("auD", "Gold recovered to dore", "oz", NUM, True),
        ("auC", "Gold in Cu concentrate (payable)", "oz", NUM, True),
        ("cuC", "Copper in concentrate", "t", NUM, True),
        ("dmt", "Cu concentrate produced", "dmt", NUM, True),
        ("cath", "Copper cathode (SX-EW)", "t", NUM, True),
        ("cu2s", "Copper in Cu2S (SART)", "t", NUM, True),
        ("sec", "REVENUE"),
        ("auRev", "Gold gross revenue (payable)", "US$", USD, True),
        ("auChg", "Gold refining, transport & insurance", "US$", USD, True),
        ("cuRev", "Copper gross revenue (payable)", "US$", USD, True),
        ("cuChg", "Copper TC/RC, concentrate & cathode transport", "US$", USD, True),
        ("nsr", "Net smelter return (NSR)", "US$", USD, True),
        ("sec", "OPERATING COSTS"),
        ("roy", "Royalty", "US$", USD, True),
        ("mineC", "Mining (contract)", "US$", USD, True),
        ("proc", "Processing plant & site (OPEX estimate)", "US$", USD, True),
        ("opex", "Total operating cost", "US$", USD, True),
        ("ebitda", "EBITDA", "US$", USD, True),
        ("sec", "CAPITAL & WORKING CAPITAL"),
        ("capI", "Initial capital (CAPEX estimate)", "US$", USD, True),
        ("pre", "Mine pre-strip & mobilisation", "US$", USD, True),
        ("sus", "Sustaining capital incl. TSF raises", "US$", USD, True),
        ("clos", "Closure & rehabilitation", "US$", USD, True),
        ("wcB", "Working capital balance", "US$", USD, False),
        ("wcD", "Change in working capital", "US$", USD, True),
        ("sec", "TAX"),
        ("dep", "Tax depreciation (incl. sustaining expensed)", "US$", USD, True),
        ("ti", "Taxable income before loss carry-forward", "US$", USD, True),
        ("pool", "Tax loss pool (end of year)", "US$", USD, False),
        ("tib", "Taxable income after losses", "US$", USD, True),
        ("taxP", "Income tax", "US$", USD, True),
        ("sec", "CASH FLOW"),
        ("pfcf", "Pre-tax free cash flow", "US$", USD, True),
        ("fcf", "After-tax free cash flow", "US$", USD, True),
        ("cum", "Cumulative after-tax cash flow", "US$", USD, False),
        ("df", "Discount factor", "", '0.0000', False),
        ("dcf", "Discounted after-tax cash flow", "US$", USD, True),
        ("pb", "Payback helper (years from first production)", "yr", '0.00', True),
    ]
    rr = HR + 3
    for it in order:
        if it[0] == "sec":
            put(ws_m, "A%d" % rr, it[1], fb, border=False)
            rr += 1
            continue
        rows[it[0]] = rr
        rr += 1

    def R(key, col):
        return "%s%d" % (col, rows[key])

    py = {k: [0.0] * len(YEARS) for k in rows}
    pool_prev = 0.0
    wc_prev = 0.0
    cum = 0.0
    for i, y in enumerate(YEARS):
        c = COLS[i]
        pc = COLS[i - 1] if i > 0 else None
        prod = 1 <= y <= LOM
        idx = "%s$%d" % (c, IDX)
        F = {}
        F["ore"] = "=IF(AND(%s>=1,%s<=%d),%s*IF(%s=1,%s,1),0)" % (idx, idx, LOM, h["throughput_cell"], idx, C["ramp"])
        F["auD"] = "=%s*%s*%s/%s" % (R("ore", c), C["gAu"], C["rAuD"], OZ)
        F["auC"] = "=%s*%s*%s/%s*%s" % (R("ore", c), C["gAu"], C["rAuC"], OZ, C["payAuC"])
        F["cuC"] = "=%s*%s" % (R("ore", c), C["fCuC"])
        F["dmt"] = "=%s/%s" % (R("cuC", c), C["cg"])
        F["cath"] = "=%s*%s" % (R("ore", c), C["fCath"])
        F["cu2s"] = "=%s*%s*%s" % (R("ore", c), C["gCu"], C["rSART"])
        F["auRev"] = "=(%s*%s+%s)*%s" % (R("auD", c), C["payD"], R("auC", c), C["pAu"])
        F["auChg"] = "=%s*%s" % (R("auD", c), C["chgD"])
        F["cuRev"] = "=(%s*%s+%s+%s*%s)*%s" % (R("cuC", c), C["payCu"], R("cath", c), R("cu2s", c), C["payS"], C["pCu"])
        F["cuChg"] = "=%s*%s+%s*%s*%s*%s+%s/(1-%s)*%s+%s*%s" % (
            R("dmt", c), C["tc"], R("cuC", c), C["payCu"], LB, C["rc"], R("dmt", c), C["moist"], C["trC"], R("cath", c), C["trK"])
        F["nsr"] = "=%s-%s+%s-%s" % (R("auRev", c), R("auChg", c), R("cuRev", c), R("cuChg", c))
        F["roy"] = "=%s*%s" % (R("nsr", c), C["roy"])
        F["mineC"] = "=%s*%s" % (R("ore", c), C["mine"])
        F["proc"] = "=IF(%s>0,%s+%s*%s,0)" % (R("ore", c), C["procF"], C["procV"], R("ore", c))
        F["opex"] = "=%s+%s+%s" % (R("roy", c), R("mineC", c), R("proc", c))
        F["ebitda"] = "=%s-%s" % (R("nsr", c), R("opex", c))
        F["capI"] = "=IF(%s=-1,%s*%s,IF(%s=0,%s*(1-%s),0))" % (idx, C["capex"], C["ph1"], idx, C["capex"], C["ph1"])
        F["pre"] = "=IF(%s=0,%s,0)" % (idx, C["pre"])
        F["sus"] = "=IF(AND(%s>=1,%s<=%d),%s*%s+IF(OR(%s=4,%s=8),%s,0),0)" % (idx, idx, LOM, C["capex"], C["sus"], idx, idx, C["tsfR"])
        F["clos"] = "=IF(%s=%d,%s,0)" % (idx, LOM + 1, C["clos"])
        F["wcB"] = "=%s*%s" % (R("nsr", c), C["wc"])
        F["wcD"] = ("=%s-%s" % (R("wcB", c), R("wcB", pc))) if pc else ("=%s" % R("wcB", c))
        F["dep"] = "=IF(AND(%s>=1,%s<=%s),(SUM($%s$%d:$%s$%d)+SUM($%s$%d:$%s$%d))/%s,0)+%s" % (
            idx, idx, C["dep"], COLS[0], rows["capI"], COLS[-1], rows["capI"], COLS[0], rows["pre"], COLS[-1], rows["pre"], C["dep"], R("sus", c))
        F["ti"] = "=%s-%s-%s" % (R("ebitda", c), R("dep", c), R("clos", c))
        F["pool"] = ("=MAX(0,%s-%s)" % (R("pool", pc), R("ti", c))) if pc else ("=MAX(0,-%s)" % R("ti", c))
        F["tib"] = ("=MAX(0,%s-%s)" % (R("ti", c), R("pool", pc))) if pc else ("=MAX(0,%s)" % R("ti", c))
        F["taxP"] = "=%s*%s" % (R("tib", c), C["tax"])
        F["pfcf"] = "=%s-%s-%s-%s-%s-%s" % (R("ebitda", c), R("capI", c), R("pre", c), R("sus", c), R("clos", c), R("wcD", c))
        F["fcf"] = "=%s-%s" % (R("pfcf", c), R("taxP", c))
        F["cum"] = ("=%s+%s" % (R("cum", pc), R("fcf", c))) if pc else ("=%s" % R("fcf", c))
        F["df"] = "=1/(1+%s)^%d" % (C["disc"], i + 1)
        F["dcf"] = "=%s*%s" % (R("fcf", c), R("df", c))
        F["pb"] = ("=IF(AND(%s>=1,%s>=0,%s<0,%s>0),(%s-1)+(-%s)/%s,0)" % (idx, R("cum", c), R("cum", pc), R("fcf", c), idx, R("cum", pc), R("fcf", c))
                   if pc else "=0")
        for k, f in F.items():
            fmt = [o for o in order if o[0] == k][0][3]
            put(ws_m, R(k, c), f, fn, fmt)
        # python mirror
        P = py
        ore = V["ore"] * (V["ramp"] if y == 1 else 1.0) if prod else 0.0
        P["ore"][i] = ore
        P["auD"][i] = ore * V["gAu"] * V["rAuD"] / OZ
        P["auC"][i] = ore * V["gAu"] * V["rAuC"] / OZ * V["payAuC"]
        P["cuC"][i] = ore * V["fCuC"]
        P["dmt"][i] = P["cuC"][i] / V["cg"]
        P["cath"][i] = ore * V["fCath"]
        P["cu2s"][i] = ore * V["gCu"] * V["rSART"]
        P["auRev"][i] = (P["auD"][i] * V["payD"] + P["auC"][i]) * V["pAu"]
        P["auChg"][i] = P["auD"][i] * V["chgD"]
        P["cuRev"][i] = (P["cuC"][i] * V["payCu"] + P["cath"][i] + P["cu2s"][i] * V["payS"]) * V["pCu"]
        P["cuChg"][i] = P["dmt"][i] * V["tc"] + P["cuC"][i] * V["payCu"] * LB * V["rc"] + P["dmt"][i] / (1 - V["moist"]) * V["trC"] + P["cath"][i] * V["trK"]
        P["nsr"][i] = P["auRev"][i] - P["auChg"][i] + P["cuRev"][i] - P["cuChg"][i]
        P["roy"][i] = P["nsr"][i] * V["roy"]
        P["mineC"][i] = ore * V["mine"]
        P["proc"][i] = V["procF"] + V["procV"] * ore if ore > 0 else 0.0
        P["opex"][i] = P["roy"][i] + P["mineC"][i] + P["proc"][i]
        P["ebitda"][i] = P["nsr"][i] - P["opex"][i]
        P["capI"][i] = V["capex"] * V["ph1"] if y == -1 else (V["capex"] * (1 - V["ph1"]) if y == 0 else 0.0)
        P["pre"][i] = V["pre"] if y == 0 else 0.0
        P["sus"][i] = (V["capex"] * V["sus"] + (V["tsfR"] if y in (4, 8) else 0.0)) if prod else 0.0
        P["clos"][i] = V["clos"] if y == LOM + 1 else 0.0
        P["wcB"][i] = P["nsr"][i] * V["wc"]
        P["wcD"][i] = P["wcB"][i] - wc_prev
        wc_prev = P["wcB"][i]
        P["dep"][i] = ((V["capex"] + V["pre"]) / V["dep"] if 1 <= y <= V["dep"] else 0.0) + P["sus"][i]
        P["ti"][i] = P["ebitda"][i] - P["dep"][i] - P["clos"][i]
        P["pool"][i] = max(0.0, pool_prev - P["ti"][i])
        P["tib"][i] = max(0.0, P["ti"][i] - pool_prev)
        pool_prev = P["pool"][i]
        P["taxP"][i] = P["tib"][i] * V["tax"]
        P["pfcf"][i] = P["ebitda"][i] - P["capI"][i] - P["pre"][i] - P["sus"][i] - P["clos"][i] - P["wcD"][i]
        P["fcf"][i] = P["pfcf"][i] - P["taxP"][i]
        prev_cum = cum
        cum += P["fcf"][i]
        P["cum"][i] = cum
        P["df"][i] = 1.0 / (1 + V["disc"]) ** (i + 1)
        P["dcf"][i] = P["fcf"][i] * P["df"][i]
        P["pb"][i] = ((y - 1) + (-prev_cum) / P["fcf"][i]) if (i > 0 and y >= 1 and cum >= 0 and prev_cum < 0 and P["fcf"][i] > 0) else 0.0
    for it in order:
        if it[0] == "sec":
            continue
        k, lab, unit, fmt, tot = it
        put(ws_m, "A%d" % rows[k], lab, fb if k in ("nsr", "ebitda", "fcf") else fn)
        put(ws_m, "B%d" % rows[k], unit)
        if tot:
            put(ws_m, "R%d" % rows[k], "=SUM(%s%d:%s%d)" % (COLS[0], rows[k], COLS[-1], rows[k]), fb, fmt, fill_tot)
    for k in ("nsr", "ebitda", "fcf"):
        for col in COLS:
            ws_m["%s%d" % (col, rows[k])].font = fb
    ws_m.freeze_panes = "C%d" % (HR + 1)

    # key results block
    FCF = "%s%d:%s%d" % (COLS[0], rows["fcf"], COLS[-1], rows["fcf"])
    PFCF = "%s%d:%s%d" % (COLS[0], rows["pfcf"], COLS[-1], rows["pfcf"])
    put(ws_m, "A4", "KEY RESULTS", fhead, fill=fill_head)
    put(ws_m, "B4", "Value", fhead, fill=fill_head)
    put(ws_m, "C4", "Unit", fhead, fill=fill_head)
    lom_oz = "(R%d*%s+R%d)" % (rows["auD"], C["payD"], rows["auC"])
    lom_cu = "(R%d*%s+R%d+R%d*%s)" % (rows["cuC"], C["payCu"], rows["cath"], rows["cu2s"], C["payS"])
    KR = [
        ("npv", "After-tax NPV at the discount rate", "=NPV(%s,%s)" % (C["disc"], FCF), MUSD, "US$"),
        ("irr", "After-tax IRR", "=IRR(%s)" % FCF, PCT, ""),
        ("payback", "Payback from first production", "=R%d" % rows["pb"], '0.0', "years"),
        ("npv_pre", "Pre-tax NPV at the discount rate", "=NPV(%s,%s)" % (C["disc"], PFCF), MUSD, "US$"),
        ("irr_pre", "Pre-tax IRR", "=IRR(%s)" % PFCF, PCT, ""),
        ("npv5", "After-tax NPV at 5 %", "=NPV(0.05,%s)" % FCF, MUSD, "US$"),
        ("npv10", "After-tax NPV at 10 %", "=NPV(0.1,%s)" % FCF, MUSD, "US$"),
        ("capex_init", "Initial capital incl. pre-strip", "=R%d+R%d" % (rows["capI"], rows["pre"]), MUSD, "US$"),
        ("lom_au", "LOM payable gold", "=%s/1000" % lom_oz, NUM1, "koz"),
        ("lom_cu", "LOM payable copper", "=%s" % lom_cu, NUM, "t"),
        ("avg_au", "Average annual payable gold (steady state)", "=(%s*%s+%s)/1000" % (R("auD", COLS[3]), C["payD"], R("auC", COLS[3])), NUM1, "koz/a"),
        ("avg_cu", "Average annual payable copper (steady state)", "=%s*%s+%s+%s*%s" % (R("cuC", COLS[3]), C["payCu"], R("cath", COLS[3]),
                                                                                          R("cu2s", COLS[3]), C["payS"]), NUM, "t/a"),
        ("lom_nsr", "LOM net smelter return", "=R%d" % rows["nsr"], MUSD, "US$"),
        ("lom_ebitda", "LOM EBITDA", "=R%d" % rows["ebitda"], MUSD, "US$"),
        ("lom_tax", "LOM income tax", "=R%d" % rows["taxP"], MUSD, "US$"),
        ("aisc", "All-in sustaining cost per oz Au, net of Cu credits", "=IF(%s=0,0,(R%d+R%d-(R%d-R%d))/%s)" % (
            lom_oz, rows["opex"], rows["sus"], rows["cuRev"], rows["cuChg"], lom_oz), USD, "US$/oz"),
    ]
    KRC = {}
    for j, (key, lab, f, fmt, unit) in enumerate(KR):
        rr = 5 + j
        put(ws_m, "A%d" % rr, lab, fb if key in ("npv", "irr") else fn)
        put(ws_m, "B%d" % rr, f, fb if key in ("npv", "irr") else fn, fmt, fill_key if key in ("npv", "irr") else None)
        put(ws_m, "C%d" % rr, unit)
        KRC[key] = "'Financial Model'!$B$%d" % rr

    def npv(rate, cf):
        return sum(v / (1 + rate) ** (k + 1) for k, v in enumerate(cf))

    def irr(cf):
        # bracket from 0 % when the undiscounted cash flow is positive: a negative closure flow at the end makes the
        # NPV at very negative rates meaningless (multiple sign changes)
        lo, hi = (0.0 if sum(cf) > 0 else -0.9), 1.0
        if npv_raw(lo, cf) * npv_raw(hi, cf) > 0:
            return None
        for _ in range(200):
            m = (lo + hi) / 2
            if npv_raw(m, cf) > 0:
                lo = m
            else:
                hi = m
        return m

    def npv_raw(rate, cf):
        return sum(v / (1 + rate) ** k for k, v in enumerate(cf))

    lomoz = sum(py["auD"]) * V["payD"] + sum(py["auC"])
    res = {"npv": npv(V["disc"], py["fcf"]), "irr": irr(py["fcf"]), "payback": sum(py["pb"]), "npv_pre": npv(V["disc"], py["pfcf"]),
           "irr_pre": irr(py["pfcf"]), "npv5": npv(0.05, py["fcf"]), "npv10": npv(0.10, py["fcf"]),
           "capex_init": sum(py["capI"]) + sum(py["pre"]), "lom_au": lomoz / 1000.0,
           "lom_cu": sum(py["cuC"]) * V["payCu"] + sum(py["cath"]) + sum(py["cu2s"]) * V["payS"],
           "lom_nsr": sum(py["nsr"]), "lom_ebitda": sum(py["ebitda"]), "lom_tax": sum(py["taxP"]),
           "aisc": (sum(py["opex"]) + sum(py["sus"]) - (sum(py["cuRev"]) - sum(py["cuChg"]))) / lomoz}

    # ------------------------------------------------------------------ sensitivity calc (one full cash flow per scenario)
    title(ws_c, "Sensitivity calculation - full after-tax cash flow per scenario (formulas)",
          "Each block rescales the base-case rows of the Financial Model by the scenario factors and recomputes royalty, depreciation, "
          "loss carry-forward and tax. Factors are set on the Sensitivity sheet.")
    VARS = [("Gold price", "fAu"), ("Copper price", "fCu"), ("Head grade (Au & Cu)", "fG"), ("Capital cost (initial + sustaining)", "fCap"),
            ("Operating cost (mining + plant)", "fOp")]
    STEPS = [-0.20, -0.10, 0.10, 0.20]
    # sensitivity sheet with factor inputs
    title(ws_s, "Sensitivity - after-tax NPV and IRR", "Each variable is flexed alone; all others at base case. Change the flex steps (blue) to test other ranges.")
    put(ws_s, "A4", "Flex steps", fb, border=False)
    for k, st in enumerate(STEPS):
        put(ws_s, "%s4" % "BCEF"[k], st, fi, '+0%;-0%;0%')
    put(ws_s, "D4", "base", fb)
    scen = [("Base case", None, 0)]
    for vname, vkey in VARS:
        for k in range(4):
            scen.append((vname, vkey, k))
    blk = 14
    ws_c.column_dimensions["A"].width = 44
    ws_c.column_dimensions["B"].width = 10
    for col in COLS:
        ws_c.column_dimensions[col].width = 13
    SC = {}
    py_s = {}
    base_rows = rows
    for sidx, (vname, vkey, k) in enumerate(scen):
        top = 5 + sidx * blk
        stepref = ("Sensitivity!$%s$4" % "BCEF"[k]) if vkey else None
        lab = vname if not vkey else "%s %+d %%" % (vname, int(round(STEPS[k] * 100)))
        put(ws_c, "A%d" % top, lab, fhead, fill=fill_head)
        put(ws_c, "B%d" % top, "factor", fhead, fill=fill_head)
        facs = {}
        for j, (nm, kk) in enumerate(VARS):
            pass
        # factor cells (B top+1..)
        put(ws_c, "A%d" % (top + 1), "Factors: Au price | Cu price | grade | capex | opex")
        fcells = {}
        for j, (_, kk) in enumerate(VARS):
            col = COLS[j]
            f = ("=1+%s" % stepref) if kk == vkey else 1
            put(ws_c, "%s%d" % (col, top + 1), f, fn, '0.00')
            fcells[kk] = "$%s$%d" % (col, top + 1)
        names = ["NSR", "Royalty", "Operating cost (mining + plant)", "Capital (initial + pre-strip + sustaining)", "Closure",
                 "Change in working capital", "Depreciation", "Taxable income", "Loss pool", "Taxable after losses", "Tax", "After-tax FCF"]
        rr = {n: top + 2 + q for q, n in enumerate(names)}
        for n in names:
            put(ws_c, "A%d" % rr[n], n, fb if n == "After-tax FCF" else fn)
        fac = {kk: (1 + STEPS[k] if kk == vkey else 1.0) for _, kk in VARS}
        pool_prev = 0.0
        cf = []
        for i, y in enumerate(YEARS):
            c = COLS[i]
            pc = COLS[i - 1] if i > 0 else None
            fm = lambda key: "'Financial Model'!%s%d" % (c, base_rows[key])  # noqa: E731
            put(ws_c, "%s%d" % (c, rr["NSR"]), "=%s*%s*%s-%s*%s+%s*%s*%s-%s*%s" % (
                fm("auRev"), fcells["fAu"], fcells["fG"], fm("auChg"), fcells["fG"], fm("cuRev"), fcells["fCu"], fcells["fG"], fm("cuChg"),
                fcells["fG"]), fn, USD)
            put(ws_c, "%s%d" % (c, rr["Royalty"]), "=%s%d*%s" % (c, rr["NSR"], C["roy"]), fn, USD)
            put(ws_c, "%s%d" % (c, rr["Operating cost (mining + plant)"]), "=(%s+%s)*%s" % (fm("mineC"), fm("proc"), fcells["fOp"]), fn, USD)
            put(ws_c, "%s%d" % (c, rr["Capital (initial + pre-strip + sustaining)"]), "=(%s+%s+%s)*%s" % (fm("capI"), fm("pre"), fm("sus"), fcells["fCap"]),
                fn, USD)
            put(ws_c, "%s%d" % (c, rr["Closure"]), "=%s" % fm("clos"), fn, USD)
            put(ws_c, "%s%d" % (c, rr["Change in working capital"]), "=%s" % fm("wcD"), fn, USD)
            put(ws_c, "%s%d" % (c, rr["Depreciation"]), "=%s*%s" % (fm("dep"), fcells["fCap"]), fn, USD)
            put(ws_c, "%s%d" % (c, rr["Taxable income"]), "=%s%d-%s%d-%s%d-%s%d-%s%d" % (
                c, rr["NSR"], c, rr["Royalty"], c, rr["Operating cost (mining + plant)"], c, rr["Depreciation"], c, rr["Closure"]), fn, USD)
            if pc:
                put(ws_c, "%s%d" % (c, rr["Loss pool"]), "=MAX(0,%s%d-%s%d)" % (pc, rr["Loss pool"], c, rr["Taxable income"]), fn, USD)
                put(ws_c, "%s%d" % (c, rr["Taxable after losses"]), "=MAX(0,%s%d-%s%d)" % (c, rr["Taxable income"], pc, rr["Loss pool"]), fn, USD)
            else:
                put(ws_c, "%s%d" % (c, rr["Loss pool"]), "=MAX(0,-%s%d)" % (c, rr["Taxable income"]), fn, USD)
                put(ws_c, "%s%d" % (c, rr["Taxable after losses"]), "=MAX(0,%s%d)" % (c, rr["Taxable income"]), fn, USD)
            put(ws_c, "%s%d" % (c, rr["Tax"]), "=%s%d*%s" % (c, rr["Taxable after losses"], C["tax"]), fn, USD)
            put(ws_c, "%s%d" % (c, rr["After-tax FCF"]), "=%s%d-%s%d-%s%d-%s%d-%s%d-%s%d-%s%d" % (
                c, rr["NSR"], c, rr["Royalty"], c, rr["Operating cost (mining + plant)"], c, rr["Capital (initial + pre-strip + sustaining)"],
                c, rr["Closure"], c, rr["Change in working capital"], c, rr["Tax"]), fb, USD)
            # python
            nsr = (py["auRev"][i] * fac["fAu"] * fac["fG"] - py["auChg"][i] * fac["fG"] + py["cuRev"][i] * fac["fCu"] * fac["fG"]
                   - py["cuChg"][i] * fac["fG"])
            roy = nsr * V["roy"]
            op = (py["mineC"][i] + py["proc"][i]) * fac["fOp"]
            capx = (py["capI"][i] + py["pre"][i] + py["sus"][i]) * fac["fCap"]
            dep = py["dep"][i] * fac["fCap"]
            ti = nsr - roy - op - dep - py["clos"][i]
            pool = max(0.0, pool_prev - ti)
            tib = max(0.0, ti - pool_prev)
            pool_prev = pool
            cf.append(nsr - roy - op - capx - py["clos"][i] - py["wcD"][i] - tib * V["tax"])
        fcfr = "%s%d:%s%d" % (COLS[0], rr["After-tax FCF"], COLS[-1], rr["After-tax FCF"])
        put(ws_c, "R%d" % top, "NPV / IRR", fhead, fill=fill_head)
        put(ws_c, "R%d" % (top + 1), "=NPV(%s,%s)" % (C["disc"], fcfr), fb, MUSD)
        put(ws_c, "R%d" % (top + 2), "=IRR(%s)" % fcfr, fb, PCT)
        SC[(vkey, k)] = ("'Sensitivity Calc'!$R$%d" % (top + 1), "'Sensitivity Calc'!$R$%d" % (top + 2))
        py_s[(vkey, k)] = (npv(V["disc"], cf), irr(cf))
    ws_c.freeze_panes = "C5"

    # sensitivity summary tables
    put(ws_s, "A6", "After-tax NPV (US$ M)", fhead, fill=fill_head)
    put(ws_s, "A16", "After-tax IRR", fhead, fill=fill_head)
    for tbl, (r0, kind, fmt) in enumerate(((6, 0, MUSD), (16, 1, PCT))):
        for k, st in enumerate(STEPS):
            put(ws_s, "%s%d" % ("BCEF"[k], r0), "=TEXT(%s,\"+0%%;-0%%\")" % ("$%s$4" % "BCEF"[k]), fhead, fill=fill_head)
        put(ws_s, "D%d" % r0, "Base", fhead, fill=fill_head)
        for j, (vname, vkey) in enumerate(VARS):
            rrr = r0 + 1 + j
            put(ws_s, "A%d" % rrr, vname)
            for k in range(4):
                put(ws_s, "%s%d" % ("BCEF"[k], rrr), "=" + SC[(vkey, k)][kind], fn, fmt)
            put(ws_s, "D%d" % rrr, "=" + SC[(None, 0)][kind], fb, fmt)
    ws_s.column_dimensions["A"].width = 40
    for col in "BCDEF":
        ws_s.column_dimensions[col].width = 14
    put(ws_s, "A23", "Approximate break-even gold price (after-tax NPV = 0, linear from the -10 % case)")
    put(ws_s, "B23", "=IF(D7-C7=0,0,%s*(1+$C$4*D7/(D7-C7)))" % C["pAu"], fb, USD)
    put(ws_s, "C23", "US$/oz")
    put(ws_s, "A24", "Approximate break-even copper price (after-tax NPV = 0, linear from the -10 % case)")
    put(ws_s, "B24", "=IF(D8-C8=0,0,%s*(1+$C$4*D8/(D8-C8)))" % C["pCu"], fb, USD)
    put(ws_s, "C24", "US$/t")
    put(ws_s, "A25", "Note: break-evens are linear extrapolations - results can be outside the tested range; check by changing the price input.",
        fs, border=False)
    ch = BarChart()
    ch.type = "bar"
    ch.style = 10
    ch.title = "After-tax NPV sensitivity (+/-20 %)"
    ch.y_axis.numFmt = '$#,##0,,"M"'
    ch.add_data(Reference(ws_s, min_col=2, min_row=6, max_row=11), titles_from_data=True)
    ch.add_data(Reference(ws_s, min_col=6, min_row=6, max_row=11), titles_from_data=True)
    ch.set_categories(Reference(ws_s, min_col=1, min_row=7, max_row=11))
    ch.height, ch.width = 9, 18
    ch.roundedCorners = False
    ch.legend.overlay = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.x_axis.scaling.orientation = "maxMin"
    ws_s.add_chart(ch, "H4")

    res["sens"] = {("%s|%d" % (vk, k)): (round(v[0]), None if v[1] is None else round(v[1], 6)) for (vk, k), v in py_s.items()}
    res["annual"] = {k: [round(x, 2) for x in v] for k, v in py.items() if k in ("ore", "nsr", "ebitda", "fcf", "taxP")}
    res["rows"] = {"npv": KRC["npv"], "irr": KRC["irr"]}
    # cell map + python values for sheets that link to the financial model (E&S summary)
    res["_links"] = {"C": dict(C), "rows": dict(rows), "y2": COLS[YEARS.index(2)], "tot": "R"}
    res["_py"] = {"lom": {k: sum(py[k]) for k in ("ore", "dmt", "roy", "taxP")},
                  "y2": {k: py[k][YEARS.index(2)] for k in ("ore", "dmt", "auRev", "cuRev")},
                  "V": {k: V[k] for k in ("strip", "moist", "pAu", "clos")}}
    return res
