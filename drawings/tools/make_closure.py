# -*- coding: utf-8 -*-
"""
Drawing CIP-000-CL-001 - Closure & rehabilitation plan on an A1 sheet: closure-domain / post-closure land-use map (site plan
from the GA DXF), closure cost tiles and cost by domain, TSF closure cover section (NTS), closure schedule from the conceptual
plan to relinquishment, objectives & completion criteria, largest cost items and notes.

Reads cost/closure.py (data) and cost/capex_check.json (results reconciled with the Excel workbook).
Run with FreeCAD's python:  /Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_closure.py
"""
import os
import sys
import json

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "cost"))
from drawing_common import Sheet, pt, INK, GREY, ACCENT, LW_THIN, LW_MED, LW_THICK  # noqa: E402
import closure as CL  # noqa: E402
import esia as E  # noqa: E402
from make_esia import read_dxf, tile, chart_axes, wrap2, DXF  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle, Patch, Polygon, Ellipse  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402

plt.rcParams["text.parse_math"] = False
OUTD = os.path.join(ROOT, "drawings")
CHK = json.load(open(os.path.join(ROOT, "cost", "capex_check.json")))
CLR = CHK["closure"]
FIN = CHK["finance"]
XL, YL, SCALE = (-965.0, 1165.0), (-598.0, 468.0), 6000.0
TREAT = {"demo": ("#c0703a", "Demolish, remove footings to 0.5 m, rip, topsoil and revegetate"),
         "tsf": ("#4f8f3a", "TSF: dewater, cover (0.3 m capillary break + 0.7 m growth medium), spillway, revegetate"),
         "air": ("#8e6bb0", "Airstrip: rip sealed surfaces, reshape and revegetate (or transfer)"),
         "pond": ("#2b7bb9", "Return water pond: remove liner, backfill and revegetate")}
CAT_TREAT = {"Process plant": "demo", "Infrastructure": "demo", "Camp": "demo", "TSF & water": "tsf", "Airstrip": "air"}
PHASE_COL = {"plan": "#5b8fd6", "prog": "#6aa84f", "close": "#e69138", "post": "#8e7cc3", "relinq": "#c62828"}
PHASE_KIND = ["plan", "prog", "prog", "plan", "plan", "close", "close", "close", "post", "post", "relinq"]


def main():
    I = CLR["inputs"]
    sh = Sheet("A1")
    sh.title_block("CLOSURE & REHABILITATION PLAN", "Closure domains, cost estimate, TSF cover, schedule, objectives and completion criteria",
                   "CIP-000-CL-001", "1:6000", "1 of 1", discipline="ENVIRONMENT (E&S)")
    ax = sh.ax
    npv_prev = 150.9e6
    ax.text(30, 580, "CLOSURE & REHABILITATION PLAN", fontsize=pt(5.0), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 571.5, "Conceptual closure plan (ICMM good practice, IFC PS1, GISTM).  Vision: a safe, stable, non-polluting site supporting native "
                       "vegetation and grazing, with no long-term active care.  Bottom-up closure cost US$ %.1f M (-30 / +50 %%) replaces the US$ 20 M "
                       "placeholder in the financial model: after-tax NPV8 US$ %.1f M, IRR %.1f %%." % (
                           CLR["total"] / 1e6, FIN["npv"] / 1e6, 100 * FIN["irr"]), fontsize=pt(2.1), color=GREY, va="top")

    # ------------------------------------------------------------ closure domain map
    mw, mh = (XL[1] - XL[0]) * 1000.0 / SCALE, (YL[1] - YL[0]) * 1000.0 / SCALE
    mx0, my0 = 30.0, 548.0 - mh
    ax.text(mx0, my0 + mh + 2, "CLOSURE DOMAINS AND POST-CLOSURE LAND USE (1:6000)", fontsize=pt(2.6), fontweight="bold", va="bottom")
    am = sh.fig.add_axes([mx0 / sh.w, my0 / sh.h, mw / sh.w, mh / sh.h])
    am.set_xlim(*XL)
    am.set_ylim(*YL)
    am.set_aspect("equal")
    am.axis("off")
    am.add_patch(Rectangle((XL[0], YL[0]), XL[1] - XL[0], YL[1] - YL[0], fill=False, ec=INK, lw=LW_MED, zorder=50))
    am.add_collection(LineCollection(read_dxf(DXF), colors="#9aa2a9", linewidths=0.16, zorder=2))
    for name, e0, e1, n0, n1, lw, cat in E.FOOTPRINT:
        if lw is not None:
            continue
        key = "pond" if "Return water pond" in name else CAT_TREAT[cat]
        col = TREAT[key][0]
        am.add_patch(Rectangle((e0, n0), e1 - e0, n1 - n0, fc=col, alpha=0.25, ec=col, lw=0.9, zorder=3))
    # TSF cover (inner crest) hatched
    src = open(os.path.join(ROOT, "cip_au_cu_plant.py")).read()
    import re
    toe = [float(x) for x in re.search(r"^TOE = \(([^)]*)\)", src, re.M).group(1).split(",")]
    d = 18.0 * 3.0 + 8.0
    am.add_patch(Rectangle((toe[0] + d, toe[1] + d), toe[2] - toe[0] - 2 * d, toe[3] - toe[1] - 2 * d, fill=False, hatch="////",
                           ec=TREAT["tsf"][0], lw=0.0, alpha=0.55, zorder=4))
    labs = [((-65, 178), "PLANT, INFRASTRUCTURE & CAMP\n%.1f ha - demolish & revegetate" % I["land_plant"], "demo", "bottom"),
            ((-14, -335), "TSF COVER %.1f ha + SLOPES %.1f ha\nfenced native vegetation" % (I["tsf_top"], I["tsf_slope"]), "tsf", "center"),
            ((-560, 380), "AIRSTRIP %.1f ha\nrip & revegetate, or transfer" % I["land_air"], "air", "center")]
    for (x, y), t, k, va in labs:
        am.text(x, y, t, ha="center", va=va, fontsize=pt(1.6), color=TREAT[k][0], fontweight="bold", zorder=40, linespacing=1.1,
                bbox=dict(fc="white", ec="none", alpha=0.8, pad=0.6))
    # closure spillway, passive wetland, retained bores, corridors
    am.annotate("", xy=(350, -250), xytext=(245, -250), arrowprops=dict(arrowstyle="-|>", color="#1565c0", lw=1.6, mutation_scale=9), zorder=35)
    am.text(360, -250, "Closure spillway\n(rock-lined, PMF)", va="center", fontsize=pt(1.55), color="#1565c0", fontweight="bold", zorder=40)
    am.add_patch(Ellipse((22, -96), 60, 22, fc="#80cbc4", ec="#00796b", lw=0.8, zorder=36))
    am.annotate("Passive treatment wetland\n(underdrain & seepage, 5 years)", xy=(22, -96), xytext=(-330, -40), fontsize=pt(1.55), color="#00796b",
                fontweight="bold", zorder=40, arrowprops=dict(arrowstyle="-", color="#00796b", lw=0.6), va="center", ha="right")
    for j, (x, y) in enumerate(E.MAP_POINTS["GW"]):
        am.plot([x], [y], marker="v", ms=4.2, mfc="#c62828", mec="white", mew=0.4, zorder=45, ls="none")
    for y, x0, t in ((98, 312, "Public access road - retained / handed over"), (24, 165, "132 kV line - returned to the utility")):
        am.annotate("", xy=(560, y), xytext=(x0, y), arrowprops=dict(arrowstyle="-|>", color=ACCENT, lw=0.9, mutation_scale=7), zorder=30)
        am.text(570, y, t, va="center", fontsize=pt(1.55), color=ACCENT, zorder=40)
    handles = [Patch(fc=TREAT[k][0], alpha=0.4, ec=TREAT[k][0], label=TREAT[k][1]) for k in ("demo", "tsf", "air", "pond")]
    handles += [Patch(fc="none", ec=TREAT["tsf"][0], hatch="////", label="TSF cover over the tailings surface"),
                Line2D([], [], ls="none", marker="v", ms=4.5, mfc="#c62828", mec="white", label="Monitoring bores kept for post-closure monitoring"),
                Line2D([], [], color="#1565c0", lw=1.6, label="Closure spillway")]
    leg = am.legend(handles=handles, loc="lower left", fontsize=pt(1.5), frameon=True, framealpha=0.95, edgecolor="#b0b7c0",
                    title="Closure treatment", title_fontsize=pt(1.65), borderpad=0.6, labelspacing=0.45)
    leg.set_zorder(60)
    sh.north_arrow(mx0 + mw - 14, my0 + mh - 16, r=7.0)
    seg = 100.0 * 1000.0 / SCALE
    sbx, sby = mx0 + mw - 30 - 5 * seg, my0 + mh - 10
    for k in range(5):
        ax.add_patch(Rectangle((sbx + k * seg, sby), seg, 1.6, fc=INK if k % 2 == 0 else "white", ec=INK, lw=LW_THIN, zorder=30))
        ax.text(sbx + k * seg, sby + 2.4, "%d" % (k * 100), fontsize=pt(1.5), ha="center", zorder=30)
    ax.text(sbx + 5 * seg, sby + 2.4, "500 m", fontsize=pt(1.5), ha="center", zorder=30)

    # ------------------------------------------------------------ tiles
    ph = {p[0]: p for p in CLR["phases"]}
    relinq = ph["Relinquishment"][1]
    clyear = ph["Decommissioning & demolition"][1]
    tiles = [("TOTAL CLOSURE COST", "US$ %.1f M" % (CLR["total"] / 1e6), "range US$ %.0f-%.0f M; was US$ 20 M" % (CLR["low"] / 1e6, CLR["high"] / 1e6),
              "#4f8f3a"),
             ("DIRECT COST", "US$ %.1f M" % (CLR["direct"] / 1e6), "+ indirects %.1f + contingency %.1f" % (CLR["indirect"] / 1e6,
                                                                                                    CLR["contingency"] / 1e6), "#c0703a"),
             ("NPV EFFECT", "US$ %+.1f M" % ((FIN["npv"] - npv_prev) / 1e6), "NPV8 US$ %.1f M; IRR %.1f %%" % (FIN["npv"] / 1e6, 100 * FIN["irr"]),
              ACCENT),
             ("RELINQUISHMENT", "%d" % relinq, "closure %d; %d years of monitoring" % (clyear, I["pc1"] + I["pc2"]), "#8e7cc3")]
    for k, (lab, val, sub, col) in enumerate(tiles):
        tile(ax, 400 + k * 107, 518, 101, 30, lab, val, sub, col)

    # ------------------------------------------------------------ cost by domain
    ax.text(400, 504, "CLOSURE COST BUILD-UP (US$ M, undiscounted)", fontsize=pt(2.4), fontweight="bold", va="bottom")
    items = [("%s  %s" % (d, n), CLR["sub"][d]) for d, n in CL.DOMAINS]
    items += [("Owner's team, engineering, EPCM (%.0f %%)" % (100 * I["ind"]), CLR["indirect"]),
              ("Contingency (%.0f %%)" % (100 * I["cont"]), CLR["contingency"]), ("TOTAL", CLR["total"])]
    ac = chart_axes(sh, 488, 392, 118, 106)
    ys = list(range(len(items)))
    cols = ["#c0703a", "#4f8f3a", "#93c47d", "#8e7cc3", "#e69138", "#b7b7b7", "#d9d9d9", "#274e13"]
    ac.barh(ys, [v / 1e6 for _, v in items], color=cols, height=0.62)
    ac.set_yticks(ys)
    ac.set_yticklabels([t for t, _ in items], fontsize=pt(1.65))
    ac.get_yticklabels()[-1].set_fontweight("bold")
    ac.invert_yaxis()
    for y_, (_, v) in zip(ys, items):
        ac.text(v / 1e6 + 0.4, y_, "%.1f" % (v / 1e6), va="center", fontsize=pt(1.6))
    ac.set_xlim(0, CLR["total"] / 1e6 * 1.18)
    ac.axvline(20.0, color="#c62828", lw=0.9, ls="--")
    ac.text(20.0, -0.9, "previous\nplaceholder 20", color="#c62828", fontsize=pt(1.45), ha="center", va="bottom")
    ax.text(400, 386, "Memo (not in the total): salvage US$ %.1f M not credited; progressive rehabilitation of %.0f ha of construction areas\n"
                      "(US$ %.2f M) is paid from the operating budget in production years 1-3." % (
                          CLR["salvage"] / 1e6, I["allow_ha"], CLR["progressive"] / 1e6), fontsize=pt(1.55), color=GREY, va="top", linespacing=1.3)

    # ------------------------------------------------------------ TSF closure cover section (NTS)
    sx0, base, Ws = 630.0, 404.0, 118.0
    ax.text(sx0, 504, "TSF CLOSURE COVER - TYPICAL SECTION (NTS)", fontsize=pt(2.4), fontweight="bold", va="bottom")
    crest, cw, us_end = 34.0, 10.0, 64.0
    H = 40.0
    ax.add_patch(Polygon([(sx0, base), (sx0 + crest, base + H), (sx0 + crest + cw, base + H), (sx0 + us_end, base)], closed=True,
                         fc="#d7c4a3", ec=INK, lw=LW_THIN, zorder=5))
    ax.add_patch(Polygon([(sx0 + crest + cw + 1.0, base + H - 2), (sx0 + Ws, base + H - 2), (sx0 + Ws, base), (sx0 + us_end, base)],
                         closed=True, fc="#c4c4c4", ec=INK, lw=LW_THIN, zorder=5, hatch="...."))
    ax.plot([sx0 + us_end, sx0 + Ws], [base - 0.6, base - 0.6], color="#212121", lw=1.6, zorder=6)
    ax.plot([sx0 + crest + cw, sx0 + us_end], [base + H, base], color="#212121", lw=1.2, zorder=6)
    ax.add_patch(Polygon([(sx0 + crest, base + H), (sx0 + Ws, base + H), (sx0 + Ws, base + H - 2), (sx0 + crest + cw + 1, base + H - 2),
                          (sx0 + crest + cw, base + H)], closed=True, fc="#9e9e9e", ec=INK, lw=LW_THIN, zorder=6, hatch="oo"))
    ax.add_patch(Rectangle((sx0 + crest, base + H), Ws - crest, 6.0, fc="#8d6e63", ec=INK, lw=LW_THIN, zorder=6))
    ax.add_patch(Polygon([(sx0 - 1.5, base), (sx0 + crest - 1.0, base + H + 1.0), (sx0 + crest, base + H), (sx0, base)], closed=True,
                         fc="#6d6d6d", ec="none", zorder=6))
    for k in range(11):
        x = sx0 + crest + 5 + k * 7.6
        for dx_, top_ in ((-1.1, 3.6), (0, 4.6), (1.1, 3.6)):
            ax.plot([x, x + dx_], [base + H + 6, base + H + 6 + top_], color="#2e7d32", lw=0.8, zorder=7)
    for xx in (sx0 + 4, sx0 + 12, sx0 + 20, sx0 + 28):
        yy_ = base + (xx - sx0) * H / crest
        ax.plot([xx, xx - 0.8], [yy_ + 0.8, yy_ + 3.2], color="#2e7d32", lw=0.7, zorder=7)
    ax.plot([sx0 - 3, sx0 + Ws], [base, base], color=INK, lw=LW_MED, zorder=7)
    lx = sx0 + Ws + 3
    for (tx, ty_), ly, t in [((sx0 + 95, base + H + 9), base + H + 12, "Native grasses and shrubs (baseline seed mix)"),
                             ((sx0 + 105, base + H + 3), base + H + 4, "Growth medium + topsoil %.1f m" % I["grow_t"]),
                             ((sx0 + 105, base + H - 1), base + H - 4, "Capillary break %.1f m (rock / gravel)" % I["cap_t"]),
                             ((sx0 + 100, base + 20), base + 20, "Consolidated, detoxified tailings"),
                             ((sx0 + 100, base - 0.6), base + 6, "HDPE liner + underdrain to seepage sump")]:
        ax.annotate(t, xy=(tx, ty_), xytext=(lx, ly), fontsize=pt(1.5), va="center", ha="left",
                    arrowprops=dict(arrowstyle="-", color=GREY, lw=0.5), zorder=8)
    ax.annotate("Rock-mulched, revegetated embankment (1V:3H)", xy=(sx0 + 14, base + 17), xytext=(sx0, base + H + 18), fontsize=pt(1.5),
                va="center", ha="left", arrowprops=dict(arrowstyle="-", color=GREY, lw=0.5), zorder=8)
    ax.text(sx0, base - 4, "Final surface graded 0.5-1 %% to the rock-lined closure spillway; no ponded water.\n"
                           "Cover %.1f ha over the tailings; %.1f ha of embankment slopes." % (I["tsf_top"], I["tsf_slope"]),
            fontsize=pt(1.5), color=GREY, va="top", linespacing=1.3)

    # ------------------------------------------------------------ closure schedule (Gantt)
    gx0, gx1, gtop = 200.0, 820.0, 352.0
    y0_, y1_ = 2027, 2054
    yr = (gx1 - gx0) / (y1_ - y0_ + 1)
    phases = CLR["phases"]
    rows_n = len(phases) + 1
    rh = 9.6
    ax.text(30, gtop + 8, "CLOSURE SCHEDULE - from the conceptual plan to relinquishment", fontsize=pt(2.6), fontweight="bold", va="bottom")
    for y in range(y0_, y1_ + 1):
        x = gx0 + (y - y0_) * yr
        ax.add_patch(Rectangle((x, gtop - rows_n * rh), yr, rows_n * rh, fc="#f6f7f9" if y % 2 else "white", ec="#e0e0e0", lw=0.3, zorder=2))
        ax.text(x + yr / 2, gtop + 1.5, "%d" % y if True else "", fontsize=pt(1.45), ha="center", va="bottom", rotation=0, color=INK)
    fg = CLR["first_gold_year"]
    for k, (name, ys_, ye_, act) in enumerate(phases):
        yy = gtop - (k + 0.5) * rh
        kind = PHASE_KIND[k]
        ax.text(30, yy, name, fontsize=pt(1.75), va="center", fontweight="bold")
        ax.text(30, yy - 2.6, act, fontsize=pt(1.35), va="center", color=GREY)
        xs = gx0 + (ys_ - y0_) * yr
        xe = gx0 + (ye_ - y0_ + 1) * yr
        if kind == "relinq":
            xm = gx0 + (ys_ - y0_ + 1) * yr
            ax.add_patch(Polygon([(xm, yy + 3), (xm + 3, yy), (xm, yy - 3), (xm - 3, yy)], closed=True, fc=PHASE_COL[kind], ec=INK, lw=LW_THIN,
                                 zorder=6))
            ax.text(xm + 4.5, yy, "end %d" % ys_, fontsize=pt(1.55), va="center", fontweight="bold", color=PHASE_COL[kind])
        else:
            ax.add_patch(Rectangle((xs, yy - 2.6), xe - xs, 5.2, fc=PHASE_COL[kind], ec=INK, lw=LW_THIN, zorder=6))
            ax.text(xe + 1.5, yy, "%d-%d" % (ys_, ye_) if ye_ != ys_ else "%d" % ys_, fontsize=pt(1.45), va="center", color=INK, zorder=7)
        ax.plot([30, gx1], [gtop - (k + 1) * rh] * 2, color="#e0e0e0", lw=0.3, zorder=3)
    # financial assurance row
    k = len(phases)
    yy = gtop - (k + 0.5) * rh
    ax.text(30, yy, "Financial assurance (share of closure cost)", fontsize=pt(1.75), va="center", fontweight="bold")
    ax.text(30, yy - 2.6, "Bond / bank guarantee, built up from first gold", fontsize=pt(1.35), va="center", color=GREY)
    for (py_, share, amt) in CLR["assurance"]:
        y = fg + py_ - 1
        x = gx0 + (y - y0_) * yr
        hgt = 5.2 * share
        ax.add_patch(Rectangle((x + 1, yy - 2.6), yr - 2, hgt, fc="#274e13", alpha=0.75, ec="none", zorder=6))
        ax.text(x + yr / 2, yy + 3.4, "%.0f%%" % (100 * share), fontsize=pt(1.3), ha="center", va="bottom")
    xl_ = gx0 + (fg + 6 - y0_) * yr
    ax.add_patch(Rectangle((xl_ + 1, yy - 2.6), gx0 + (clyear + 1 - y0_) * yr - xl_ - 2, 5.2, fc="#274e13", alpha=0.35, ec="none", zorder=6))
    ax.text(xl_ + 3, yy, "100 %% = US$ %.1f M until relinquishment" % (CLR["total"] / 1e6), fontsize=pt(1.4), va="center", zorder=7)
    for y, lab in ((fg, "First gold"), (clyear, "Last production + 1: closure"), (relinq, "Relinquishment")):
        x = gx0 + (y - y0_) * yr
        ax.plot([x, x], [gtop - rows_n * rh, gtop], color="#c62828", lw=0.8, ls="--", zorder=8)
        ax.text(x + 0.8, gtop - rows_n * rh - 1.5, lab, fontsize=pt(1.45), color="#c62828", va="top")
    ax.add_patch(Rectangle((30, gtop - rows_n * rh), gx1 - 30, rows_n * rh, fill=False, ec=INK, lw=LW_MED, zorder=9))
    gant_bottom = gtop - rows_n * rh

    # ------------------------------------------------------------ objectives & completion criteria
    ty = gant_bottom - 10
    ax.text(30, ty, "CLOSURE OBJECTIVES AND COMPLETION CRITERIA", fontsize=pt(2.6), fontweight="bold", va="bottom")
    widths = [44, 120, 200, 62, 184]
    hdr = ["Domain", "Objective", "Completion criteria", "Post-closure use", "Verification"]
    x0, rh2, fs = 30.0, 10.0, 1.75
    ax.add_patch(Rectangle((x0, ty - 6.5), sum(widths), 6.5, fc="#1f4e79", ec=INK, lw=LW_THIN, zorder=5))
    cx = x0
    for hname, w in zip(hdr, widths):
        ax.text(cx + 1.3, ty - 3.25, hname, fontsize=pt(1.9), color="white", fontweight="bold", va="center", zorder=6)
        cx += w
    y = ty - 6.5
    for k, row in enumerate(CL.OBJECTIVES):
        ax.add_patch(Rectangle((x0, y - rh2), sum(widths), rh2, fc="#f6f7f9" if k % 2 else "white", ec="#b0b7c0", lw=LW_THIN * 0.8, zorder=5))
        cx = x0
        for j, (v, w) in enumerate(zip(row, widths)):
            ax.text(cx + 1.2, y - rh2 / 2, wrap2(v, int((w - 2.4) / (0.62 * fs))), fontsize=pt(fs), va="center", zorder=6, linespacing=1.08,
                    fontweight="bold" if j == 0 else "normal")
            cx += w
        y -= rh2
    ax.add_patch(Rectangle((x0, y), sum(widths), ty - 6.5 - y + 6.5, fill=False, ec=INK, lw=LW_MED, zorder=7))
    cx = x0
    for w in widths[:-1]:
        cx += w
        ax.plot([cx, cx], [y, ty], color="#b0b7c0", lw=LW_THIN * 0.8, zorder=6)
    obj_bottom = y

    # ------------------------------------------------------------ largest cost items + notes
    by = obj_bottom - 8
    ax.text(30, by, "LARGEST CLOSURE COST ITEMS (direct, US$ M)", fontsize=pt(2.4), fontweight="bold", va="top")
    top = sorted(CLR["lines"], key=lambda x: -x["cost"])[:10]
    for k, x in enumerate(top):
        yy = by - 6.5 - k * 5.2
        ax.text(30, yy, "%s  %s" % (x["dom"], x["item"]), fontsize=pt(1.65), va="top")
        qty = "" if x["unit"].startswith("US$") else "%s %s" % (format(round(x["qty"]), ","), x["unit"])
        ax.text(330, yy, qty, fontsize=pt(1.55), va="top", color=GREY, ha="right")
        ax.text(352, yy, "%.2f" % (x["cost"] / 1e6), fontsize=pt(1.7), va="top", ha="right", fontweight="bold")
    ax.text(375, by, "KEY CLOSURE MEASURES", fontsize=pt(2.4), fontweight="bold", va="top")
    meas = ["Decontaminate cyanide and acid circuits (%s m3 of tanks) before demolition; residues to the TSF." % format(round(I["tank_cn"] + I["tank_acid"]), ","),
            "Remove all equipment and structures; break out concrete to 0.5 m below grade; remediate contaminated soil.",
            "TSF: dewater, cover %.1f ha with a store-and-release cover, rock-lined PMF spillway, revegetate; GISTM closure review." % I["tsf_top"],
            "Underdrain and seepage to a passive treatment wetland for %d years; 8 monitoring bores retained." % I["seep_y"],
            "Rip, reshape, topsoil and seed %.0f ha; 3 years of weed control and maintenance." % I["land_all"],
            "Severance, retraining and a 2-year community transition programme (%d employees)." % I["head"],
            "Offer the airstrip, camp and access road to government / communities before demolition (cost saving)."]
    for k, t in enumerate(meas):
        ax.text(375, by - 6.5 - k * 7.0, "%d  %s" % (k + 1, wrap2(t, 125)), fontsize=pt(1.65), va="top", linespacing=1.15)
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, ty, [
        "Conceptual closure plan; updated every 3 years and in detail 5 years before closure.",
        "Costs: undiscounted, US$ Q4-2026 real, -30 / +50 %; quantities from the 3D model,",
        "   E&S land table and OPEX labour (workbook sheets 'Closure Estimate', 'Closure Plan').",
        "Salvage not credited; progressive rehabilitation paid from the operating budget.",
        "Final TSF assumed on the Stage 1 footprint (raises in years 4 and 8); confirm in the PFS.",
        "Linked risks: CLO-01 (closure cost), ENV-01 (TSF), ENV-04 (seepage).",
        "Regenerate: make_cost_estimate.py, make_closure.py, make_register.py.",
    ], width=tb[2] - tb[0] - 4, size=1.6)

    base = "CIP-000-CL-001_closure_plan"
    sh.fig.savefig(os.path.join(OUTD, "pdf", base + ".pdf"))
    sh.fig.savefig(os.path.join(OUTD, "svg", base + ".svg"))
    sh.fig.savefig(os.path.join(OUTD, "png", base + ".png"), dpi=110)
    sh.close()
    print("wrote", base)


if __name__ == "__main__":
    main()
