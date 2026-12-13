# -*- coding: utf-8 -*-
"""
Project execution schedule for the CIP Au-Cu concentrator: activity network, critical path method (CPM) and the capital
spend S-curve.

Data + a pure-python CPM (used by drawings/tools/make_schedule.py, which runs on FreeCAD's python without openpyxl) and
add_schedule(wb, h), which writes the 'Schedule' and 'Schedule Cashflow' sheets with live formulas (forward pass, backward
pass, total float, dates, monthly capital spend linked to the CAPEX total).

Time unit: months from project month 0 = 1 January 2027 (the concept study and drawing set were issued December 2026).
Logic: finish-to-start links with lags in months (a negative lag = overlap / start before the predecessor finishes).
"""
import datetime

START = datetime.date(2027, 1, 1)
HORIZON = 60          # months shown in the cash-flow grid and on the Gantt

PHASES = [
    ("A", "STUDIES, APPROVALS & FINANCING"),
    ("B", "ENGINEERING & PROCUREMENT"),
    ("C", "CONSTRUCTION"),
    ("D", "COMMISSIONING, OPERATIONAL READINESS & RAMP-UP"),
]

# id, activity, duration (months), predecessors [(id, lag)], share of capital cost (for the S-curve), note, kind
# kind: S study, M milestone, P procurement (payment profile), W work (spend spread evenly), L level of effort (FID -> first gold)
PAY_ORDER, PAY_DELIVERY, PAY_RETENTION = 0.20, 0.70, 0.10     # procurement payment profile
ACTIVITIES = [
    ("A1", "Concept study, 3D model & drawing set issued", 0, [], 0.0, "Milestone - this package (Dec 2026)", "M"),
    ("A2", "Resource drilling & resource model", 10, [("A1", 0)], 0.0, "Infill + metallurgical drilling", "S"),
    ("A3", "Metallurgical testwork (comminution, flotation, leach, SART, SX)", 8, [("A1", 1)], 0.0, "Variability by ore type A/B/C", "S"),
    ("A4", "Pre-feasibility study (PFS)", 6, [("A3", -3)], 0.0, "Starts on early testwork results", "S"),
    ("A5", "Environmental & social baseline and ESIA", 14, [("A1", 1)], 0.0, "Wet & dry season baselines", "S"),
    ("A6", "Definitive feasibility study (DFS) incl. FEED", 8, [("A4", 0), ("A2", -2)], 0.0, "AACE Class 3 estimate", "S"),
    ("A7", "Permitting: ESIA approval & mining licence", 6, [("A5", 0)], 0.0, "Jurisdiction dependent", "S"),
    ("A8", "Project financing & offtake agreements", 6, [("A6", -3)], 0.0, "Debt/equity, concentrate offtake", "S"),
    ("A9", "Final investment decision (FID)", 0, [("A6", 0), ("A7", 0), ("A8", 0)], 0.0, "Milestone", "M"),
    ("B1", "Detailed engineering", 12, [("A9", -2)], 0.04, "Limited notice to proceed 2 months before FID", "W"),
    ("B2", "Long-lead: SAG & ball mills (fabricate & deliver)", 14, [("A9", 0)], 0.06, "Ordered at FID", "P"),
    ("B3", "Long-lead: 20 MVA transformers & 11 kV switchgear", 12, [("A9", 0)], 0.05, "Ordered at FID", "P"),
    ("B4", "Process packages: crushers, cells, thickeners, filters, pumps, tanks", 11, [("B1", -9)], 0.14, "Ordered on 30 % design", "P"),
    ("B5", "SX-EW, elution & gold room packages", 11, [("B1", -8)], 0.07, "", "P"),
    ("B6", "Bulk materials: steel, piping, cable (procure & fabricate)", 9, [("B1", -7)], 0.06, "", "P"),
    ("C1", "Mobilisation, site establishment & construction camp", 2, [("A9", 0)], 0.03, "", "W"),
    ("C2", "Camp village - 192 rooms (modular)", 7, [("C1", 0)], 0.04, "Needed for the construction peak", "W"),
    ("C3", "Airstrip 09/27, terminal & fuel facility", 9, [("C1", 1)], 0.03, "FIFO access during construction", "W"),
    ("C4", "Bulk earthworks, roads & drainage", 5, [("C1", 0)], 0.02, "", "W"),
    ("C5", "TSF Stage 1: embankment, liner, underdrain, decant", 12, [("C4", -3)], 0.06, "Must hold water before wet commissioning", "W"),
    ("C6", "Concrete: foundations, slabs & bunds", 8, [("C4", -3), ("B1", -9)], 0.05, "", "W"),
    ("C7", "Structural steel, mechanical & platework (SMP)", 10, [("C6", -5), ("B6", -6)], 0.07, "", "W"),
    ("C8", "SAG & ball mill installation", 3, [("B2", 0), ("C6", 0)], 0.01, "", "W"),
    ("C9", "Piping installation", 8, [("C7", -6)], 0.03, "", "W"),
    ("C10", "132 kV transmission line (25 km)", 10, [("C1", 1)], 0.03, "Grid connection", "W"),
    ("C11", "Main substation, switchroom & 11 kV reticulation", 5, [("B3", 0), ("C6", -4)], 0.02, "", "W"),
    ("C12", "Electrical & instrumentation installation", 8, [("C7", -5), ("B3", -2)], 0.06, "", "W"),
    ("C13", "Buildings: admin, workshop, warehouse, laboratory", 9, [("C4", 0)], 0.04, "", "W"),
    ("C14", "Construction management, site services & owner's costs (level of effort)", 0, [("A9", 0)], 0.06,
     "Duration = FID to first gold (linked)", "L"),
    ("D1", "Owner's team recruitment & operator training", 12, [("A9", 9)], 0.01, "", "W"),
    ("D2", "Mining contractor mobilisation & pre-strip", 6, [("A9", 15)], 0.0, "Pre-strip costed in the financial model", "W"),
    ("D3", "Pre-commissioning & dry commissioning", 3, [("C12", -1), ("C11", 0), ("C8", 0), ("C9", -1)], 0.012, "", "W"),
    ("D4", "Wet commissioning (water)", 2, [("D3", 0), ("C5", 0), ("C10", 0)], 0.005, "", "W"),
    ("D5", "Ore commissioning (hot)", 1, [("D4", 0), ("D2", 0)], 0.003, "", "W"),
    ("D6", "First gold pour - start of production (financial model Y1)", 0, [("D5", 0)], 0.0, "Milestone", "M"),
    ("D7", "Ramp-up to nameplate 1.0 Mtpa", 9, [("D6", 0)], 0.0, "Year-1 at 85 % throughput", "W"),
    ("D8", "Nameplate throughput achieved", 0, [("D7", 0)], 0.0, "Milestone", "M"),
]


def cpm(acts=ACTIVITIES):
    """forward / backward pass. returns dict id -> (ES, EF, LS, LF, TF)"""
    acts = [a for a in acts if a[6] != "L"] + [a for a in acts if a[6] == "L"]   # LOE evaluated last
    ids = [a[0] for a in acts]
    by = {a[0]: a for a in acts}
    es, ef = {}, {}
    dur = {}
    for a in acts:                       # list is in topological order
        s = 0
        for p, lag in a[3]:
            s = max(s, ef[p] + lag)
        es[a[0]] = s
        dur[a[0]] = (ef["D6"] - ef["A9"]) if a[6] == "L" else a[2]
        ef[a[0]] = s + dur[a[0]]
    end = max(ef.values())
    succ = {i: [] for i in ids}
    for a in acts:
        for p, lag in a[3]:
            succ[p].append((a[0], lag))
    ls, lf = {}, {}
    for a in reversed(acts):
        i = a[0]
        f = end
        for s_, lag in succ[i]:
            f = min(f, ls[s_] - lag)
        lf[i] = f
        ls[i] = f - dur[i]
    order = [a[0] for a in ACTIVITIES]
    return {i: (es[i], ef[i], ls[i], lf[i], ls[i] - es[i]) for i in order}, end, succ


def month_date(m):
    y = START.year + (START.month - 1 + int(m)) // 12
    mo = (START.month - 1 + int(m)) % 12 + 1
    return datetime.date(y, mo, 1)


def spend_profile(capex_total, res):
    """monthly capital spend (US$): work activities spread evenly over their duration; procurement paid 20 % at order,
    70 % evenly over the second half of fabrication & delivery and 10 % retention in the month before first gold;
    level-of-effort spread evenly from FID to first gold"""
    prof = [0.0] * HORIZON
    fg = res["D6"][0]
    for a in ACTIVITIES:
        es, ef = res[a[0]][0], res[a[0]][1]
        dur = ef - es
        if dur <= 0 or a[4] <= 0:
            continue
        cost = a[4] * capex_total
        if a[6] == "P":
            half = -(-dur // 2)
            prof[es] += PAY_ORDER * cost
            for m in range(ef - half, ef):
                prof[m] += PAY_DELIVERY * cost / half
            prof[fg - 1] += PAY_RETENTION * cost
        else:
            for m in range(es, ef):
                if 0 <= m < HORIZON:
                    prof[m] += cost / dur
    return prof


def add_schedule(wb, h):
    """writes 'Schedule' (live CPM) and 'Schedule Cashflow' (monthly spend + S-curve); returns python mirror"""
    from openpyxl.chart import LineChart, BarChart, Reference
    from openpyxl.utils import get_column_letter
    put, head, title = h["put"], h["head"], h["title"]
    fb, fn, fi, fl, ft, fs = h["f_bold"], h["f_norm"], h["f_input"], h["f_link"], h["f_total"], h["f_sub"]
    fill_key, fill_tot, fill_head, fhead = h["fill_key"], h["fill_tot"], h["fill_head"], h["f_head"]
    USD, NUM, PCT = h["USD"], h["NUM"], h["PCT"]
    from openpyxl.styles import PatternFill, Font
    crit_fill = PatternFill("solid", fgColor="F8CBAD")
    ws = wb.create_sheet("Schedule")
    wc = wb.create_sheet("Schedule Cashflow")
    title(ws, "Project execution schedule - critical path method (CPM), live formulas",
          "Durations in months (blue, editable). Logic = finish-to-start links with lags (negative = overlap). Forward pass gives early "
          "dates, backward pass gives late dates and total float; float 0 = critical path (red). Month 0 = start date below.")
    put(ws, "A3", "Project month 0 (start date)", fb, border=False)
    put(ws, "D3", START, fi, "mmm yyyy", fill_key)
    head(ws, 5, ["ID", "Activity", "Duration (months)", "Predecessors (FS + lag)", "Early start (month)", "Early finish (month)",
                 "Late start (month)", "Late finish (month)", "Total float (months)", "Critical", "Start", "Finish",
                 "Share of capital", "Capital (US$)", "Note"],
         [6, 58, 11, 22, 11, 11, 11, 11, 11, 9, 11, 11, 11, 15, 40])
    res, end, succ = cpm()
    row = {}
    r = 6
    for ph, phname in PHASES:
        put(ws, "B%d" % r, phname, fb, fill=PatternFill("solid", fgColor="E7E6E6"))
        r += 1
        for a in ACTIVITIES:
            if a[0][0] != ph:
                continue
            row[a[0]] = r
            r += 1
    last = r - 1
    END_CELL = "$F$%d" % (last + 2)
    for a in ACTIVITIES:
        i, name, dur, preds, share, note, kind = a
        rr = row[i]
        put(ws, "A%d" % rr, i, fb if dur == 0 else fn)
        put(ws, "B%d" % rr, name, fb if dur == 0 else fn)
        if a[6] == "L":
            put(ws, "C%d" % rr, "=E%d-E%d" % (row["D6"], row["A9"]), fn, NUM)
        else:
            put(ws, "C%d" % rr, dur, fi, NUM)
        put(ws, "D%d" % rr, "; ".join("%s%+d" % (p, lag) if lag else p for p, lag in preds) or "-")
        if preds:
            terms = ",".join("F%d+%d" % (row[p], lag) if lag else "F%d" % row[p] for p, lag in preds)
            put(ws, "E%d" % rr, "=MAX(0,%s)" % terms, fn, NUM)
        else:
            put(ws, "E%d" % rr, 0, fn, NUM)
        put(ws, "F%d" % rr, "=E%d+C%d" % (rr, rr), fn, NUM)
        sterms = ",".join("G%d-%d" % (row[s_], lag) if lag > 0 else ("G%d+%d" % (row[s_], -lag) if lag < 0 else "G%d" % row[s_])
                          for s_, lag in succ[i])
        put(ws, "H%d" % rr, ("=MIN(%s,%s)" % (END_CELL, sterms)) if sterms else "=" + END_CELL, fn, NUM)
        put(ws, "G%d" % rr, "=H%d-C%d" % (rr, rr), fn, NUM)
        put(ws, "I%d" % rr, "=G%d-E%d" % (rr, rr), fn, NUM)
        put(ws, "J%d" % rr, '=IF(I%d=0,"CRITICAL","")' % rr, fb)
        put(ws, "K%d" % rr, "=EDATE($D$3,E%d)" % rr, fn, "mmm yyyy")
        put(ws, "L%d" % rr, "=EDATE($D$3,F%d)" % rr, fn, "mmm yyyy")
        put(ws, "M%d" % rr, share, fi, PCT)
        put(ws, "N%d" % rr, "=M%d*'CAPEX Summary'!$C$32" % rr, fn, USD)
        put(ws, "O%d" % rr, note)
    put(ws, "B%d" % (last + 2), "Project finish (nameplate) - month", fb)
    put(ws, "F%d" % (last + 2), "=MAX(F6:F%d)" % last, fb, NUM, fill_tot)
    put(ws, "M%d" % (last + 2), "=SUM(M6:M%d)" % last, fb, PCT, fill_tot)
    put(ws, "N%d" % (last + 2), "=SUM(N6:N%d)" % last, fb, USD, fill_tot)
    put(ws, "B%d" % (last + 3), "Check: capital shares sum to 100 %", fs, border=False)
    put(ws, "M%d" % (last + 3), '=IF(ABS(M%d-1)<0.0001,"OK","CHECK")' % (last + 2), fb, border=False)
    # key dates
    k0 = last + 5
    put(ws, "B%d" % k0, "KEY DATES", fhead, fill=fill_head)
    put(ws, "C%d" % k0, "Month", fhead, fill=fill_head)
    put(ws, "D%d" % k0, "Date", fhead, fill=fill_head)
    keys = [("Final investment decision (FID)", "A9"), ("First gold pour (start of production)", "D6"), ("Nameplate throughput", "D8")]
    for j, (lab, i) in enumerate(keys):
        rr = k0 + 1 + j
        put(ws, "B%d" % rr, lab)
        put(ws, "C%d" % rr, "=E%d" % row[i], fl, NUM)
        put(ws, "D%d" % rr, "=EDATE($D$3,C%d)" % rr, fn, "mmm yyyy")
    put(ws, "B%d" % (k0 + 4), "FID to first gold (execution duration, months)")
    put(ws, "C%d" % (k0 + 4), "=C%d-C%d" % (k0 + 2, k0 + 1), fb, NUM)
    put(ws, "B%d" % (k0 + 5), "Concept to first gold (months)")
    put(ws, "C%d" % (k0 + 5), "=C%d" % (k0 + 2), fb, NUM)
    ws.freeze_panes = "C6"
    # conditional highlight of critical rows (static fill based on python CPM; the J column flag is live)
    for a in ACTIVITIES:
        if res[a[0]][4] == 0:
            for col in "ABJ":
                ws["%s%d" % (col, row[a[0]])].fill = crit_fill
            ws["J%d" % row[a[0]]].font = Font(name="Arial", size=10, bold=True, color="C00000")

    # ------------------------------------------------------------- monthly capital spend
    title(wc, "Capital spend profile (S-curve) from the schedule",
          "Each activity's share of total capital (Schedule col. M x CAPEX Summary) is spread evenly over its scheduled months. "
          "Compares the schedule-derived construction-year split with the financial model phasing.")
    MC = [get_column_letter(4 + m) for m in range(HORIZON)]
    put(wc, "A4", "ID", fhead, fill=fill_head)
    put(wc, "B4", "Activity", fhead, fill=fill_head)
    put(wc, "C4", "Month ->", fhead, fill=fill_head)
    wc.column_dimensions["A"].width = 6
    wc.column_dimensions["B"].width = 50
    wc.column_dimensions["C"].width = 14
    for m in range(HORIZON):
        put(wc, "%s4" % MC[m], m, fhead, NUM, fill_head)
        wc.column_dimensions[MC[m]].width = 10
    put(wc, "C5", "Date", fb)
    for m in range(HORIZON):
        put(wc, "%s5" % MC[m], "=EDATE(Schedule!$D$3,%s$4)" % MC[m], fn, "mmm yy")
    put(wc, "B3", "Procurement payment profile: at order / over 2nd half of fabrication & delivery / retention before first gold", fb,
        border=False)
    for col, v in (("D", PAY_ORDER), ("E", PAY_DELIVERY), ("F", PAY_RETENTION)):
        put(wc, "%s3" % col, v, fi, PCT)
    put(wc, "G3", '=IF(ABS(D3+E3+F3-1)<0.0001,"OK","CHECK")', fb, border=False)
    FGR = row["D6"]
    srows = [a for a in ACTIVITIES if a[4] > 0 and (a[2] > 0 or a[6] == "L")]
    for j, a in enumerate(srows):
        rr = 6 + j
        sr = row[a[0]]
        put(wc, "A%d" % rr, a[0])
        put(wc, "B%d" % rr, a[1] + ("  [payment profile]" if a[6] == "P" else ""))
        put(wc, "C%d" % rr, "=Schedule!N%d" % sr, fl, USD)
        for m in range(HORIZON):
            mm = "%s$4" % MC[m]
            if a[6] == "P":
                half = "ROUNDUP(Schedule!$C$%d/2,0)" % sr
                f = ("=IF(%s=Schedule!$E$%d,$D$3*$C%d,0)+IF(AND(%s>=Schedule!$F$%d-%s,%s<Schedule!$F$%d),$E$3*$C%d/%s,0)"
                     "+IF(%s=Schedule!$E$%d-1,$F$3*$C%d,0)") % (mm, sr, rr, mm, sr, half, mm, sr, rr, half, mm, FGR, rr)
            else:
                f = "=IF(AND(%s>=Schedule!$E$%d,%s<Schedule!$F$%d),$C%d/Schedule!$C$%d,0)" % (mm, sr, mm, sr, rr, sr)
            put(wc, "%s%d" % (MC[m], rr), f, fn, '#,##0,;(#,##0,);"-"')
    tl = 6 + len(srows)
    put(wc, "B%d" % tl, "Monthly capital spend (US$)", fb, fill=fill_tot)
    put(wc, "B%d" % (tl + 1), "Cumulative capital spend (US$)", fb, fill=fill_tot)
    put(wc, "B%d" % (tl + 2), "Cumulative (% of total capital)", fb, fill=fill_tot)
    put(wc, "C%d" % tl, "=SUM(C6:C%d)" % (tl - 1), fb, USD, fill_tot)
    for m in range(HORIZON):
        col = MC[m]
        put(wc, "%s%d" % (col, tl), "=SUM(%s6:%s%d)" % (col, col, tl - 1), fb, '#,##0,;(#,##0,);"-"', fill_tot)
        put(wc, "%s%d" % (col, tl + 1), ("=%s%d+%s%d" % (MC[m - 1], tl + 1, col, tl)) if m else "=%s%d" % (col, tl), fn,
            '#,##0,;(#,##0,);"-"')
        put(wc, "%s%d" % (col, tl + 2), "=IF($C$%d=0,0,%s%d/$C$%d)" % (tl, col, tl + 1, tl), fn, '0%')
    # construction-year split vs financial model
    fg = "Schedule!$C$%d" % (k0 + 2)       # first gold month
    s0 = tl + 4
    put(wc, "B%d" % s0, "Construction-year split (financial model years C1 / C2)", fhead, fill=fill_head)
    put(wc, "C%d" % s0, "US$", fhead, fill=fill_head)
    put(wc, "D%d" % s0, "share", fhead, fill=fill_head)
    rng_m = "$%s$4:$%s$4" % (MC[0], MC[-1])
    rng_v = "$%s$%d:$%s$%d" % (MC[0], tl, MC[-1], tl)
    put(wc, "B%d" % (s0 + 1), "Spent before the last 12 months of construction (model C1)")
    put(wc, "C%d" % (s0 + 1), '=SUMIFS(%s,%s,"<"&(%s-12))' % (rng_v, rng_m, fg), fn, USD)
    put(wc, "B%d" % (s0 + 2), "Spent in the 12 months before first gold (model C2)")
    put(wc, "C%d" % (s0 + 2), '=SUMIFS(%s,%s,">="&(%s-12),%s,"<"&%s)' % (rng_v, rng_m, fg, rng_m, fg), fn, USD)
    put(wc, "B%d" % (s0 + 3), "Spent after first gold (commissioning tail, model Y1)")
    put(wc, "C%d" % (s0 + 3), '=SUMIFS(%s,%s,">="&%s)' % (rng_v, rng_m, fg), fn, USD)
    for q in range(3):
        put(wc, "D%d" % (s0 + 1 + q), "=IF($C$%d=0,0,C%d/$C$%d)" % (tl, s0 + 1 + q, tl), fn, PCT)
    put(wc, "B%d" % (s0 + 4), "The C1 share above drives the initial-capital phasing of the financial model (Financial Inputs).", fs,
        border=False)
    wc.freeze_panes = "D6"
    ch = LineChart()
    ch.title = "Cumulative capital spend (S-curve)"
    ch.y_axis.title = "% of total capital"
    ch.y_axis.numFmt = '0%'
    ch.add_data(Reference(wc, min_col=4, max_col=3 + HORIZON, min_row=tl + 2), from_rows=True, titles_from_data=False)
    ch.set_categories(Reference(wc, min_col=4, max_col=3 + HORIZON, min_row=4))
    ch.legend = None
    ch.height, ch.width = 9, 22
    ch.roundedCorners = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.x_axis.title = "project month"
    wc.add_chart(ch, "B%d" % (s0 + 7))

    # python mirror
    capex_total = h["py_capex"]
    prof = spend_profile(capex_total, res)
    fgm = res["D6"][0]
    c1 = sum(v for m, v in enumerate(prof) if m < fgm - 12)
    c2 = sum(v for m, v in enumerate(prof) if fgm - 12 <= m < fgm)
    y1 = sum(v for m, v in enumerate(prof) if m >= fgm)
    tot = sum(prof)
    return {"c1_cell": "'Schedule Cashflow'!$D$%d" % (s0 + 1),
            "cpm": {k: list(v) for k, v in res.items()}, "end": end, "fid": res["A9"][0], "first_gold": fgm, "nameplate": res["D8"][0],
            "split": [c1 / tot, c2 / tot, y1 / tot], "profile": [round(v, 2) for v in prof], "capex": capex_total,
            "critical": [a[0] for a in ACTIVITIES if res[a[0]][4] == 0]}
