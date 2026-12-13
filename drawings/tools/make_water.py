# -*- coding: utf-8 -*-
"""
Drawing CIP-000-WM-001 - Site water balance and water management plan on an A1 sheet: annual-average water balance flow
diagram, key figures, monthly raw-water / TSF-return chart with climate, water management map (site plan from the GA DXF:
dirty catchments, proposed diversion drains, event pond and sediment ponds, pipelines, monitoring), design checks, water
classes, trigger action response plan (TARP), objectives and infrastructure.

Reads cost/water.py (data) and cost/capex_check.json (results reconciled with the Excel workbook).
Run with FreeCAD's python:  /Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_water.py
"""
import os
import sys
import json
import math

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "cost"))
from drawing_common import Sheet, pt, INK, GREY, ACCENT, LW_THIN, LW_MED, LW_THICK  # noqa: E402
import water as WT  # noqa: E402
import esia as E  # noqa: E402
from make_esia import read_dxf, tile, chart_axes, wrap2, DXF  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle, FancyBboxPatch, Patch  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402

plt.rcParams["text.parse_math"] = False
OUTD = os.path.join(ROOT, "drawings")
CHK = json.load(open(os.path.join(ROOT, "cost", "capex_check.json")))
W = CHK["water"]
XL, YL, SCALE = (-965.0, 1165.0), (-598.0, 468.0), 7500.0
COL = {"raw": "#1565c0", "proc": "#e67e22", "tails": "#8d6e63", "ret": "#2e7d32", "loss": "#7a7a7a", "rain": "#4fc3f7"}


def box(ax, x, y, w, h, t, sub, ec, fc="white"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.8", fc=fc, ec=ec, lw=LW_THICK, zorder=10))
    ax.text(x + w / 2, y + h * 0.64, t, ha="center", va="center", fontsize=pt(1.75), fontweight="bold", color=INK, zorder=11)
    ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=pt(1.4), color=GREY, zorder=11)


def flow(ax, pts, col, lab=None, at=0, dx=0.0, dy=1.6, ha="center", lw=1.6, size=1.5):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    ax.plot(xs[:-1] + [xs[-1]], ys[:-1] + [ys[-1]], color=col, lw=lw, zorder=8, solid_capstyle="butt")
    ax.annotate("", xy=pts[-1], xytext=pts[-2], arrowprops=dict(arrowstyle="-|>", color=col, lw=lw, mutation_scale=8, shrinkA=0, shrinkB=0),
                zorder=9)
    if lab:
        (x0, y0), (x1, y1) = pts[at], pts[at + 1]
        ax.text((x0 + x1) / 2 + dx, (y0 + y1) / 2 + dy, lab, ha=ha, va="bottom" if dy >= 0 else "top", fontsize=pt(size), color=col,
                fontweight="bold", zorder=12)


def main():
    I = W["inputs"]
    A = W["annual"]
    k = I["hours"] / 8760.0
    F = {"raw": A["raw"] / 8760, "top": A["raw_proc"] / 8760, "add": A["add"] / 8760, "dust": A["dust"] / 8760,
         "serv": (A["pot"] + A["oth"]) / 8760, "pw": W["w_grind"] * k, "int": W["internal"] * k, "slurry": A["slurry"] / 8760,
         "ret": A["ret"] / 8760, "voids": A["voids"] / 8760, "evap": W["evap_tot"] / 8760, "seep": A["seep"] / 8760,
         "rain": A["rain_tsf"] / 8760, "ore": A["ore"] / 8760, "cake": A["cake"] / 8760}
    sh = Sheet("A1")
    sh.title_block("SITE WATER BALANCE & WATER MANAGEMENT PLAN", "Water balance, monthly climate balance, water management map, design checks and TARP",
                   "CIP-000-WM-001", "1:7500", "1 of 1", discipline="PROCESS / ENV.")
    ax = sh.ax
    ax.text(30, 580, "SITE WATER BALANCE & WATER MANAGEMENT PLAN", fontsize=pt(5.0), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 571.5, "Steady-state process water balance from the design-basis slurry densities, and a monthly site balance driven by rainfall and "
                       "pan evaporation (assumed semi-arid climate, %d mm rain / %d mm pan evaporation a year).  Zero process discharge; clean and "
                       "dirty water separated.  Workbook sheets 'Water Balance' and 'Water Management'." % (sum(WT.RAIN), sum(WT.PAN)),
            fontsize=pt(2.1), color=GREY, va="top")

    # ------------------------------------------------------------ flow diagram (annual average m3/h)
    ax.text(30, 553, "SITE WATER BALANCE - annual average (m³/h)", fontsize=pt(2.6), fontweight="bold", va="bottom")
    box(ax, 32, 518, 60, 22, "BORE FIELD", "off-site; 11 kV line", COL["raw"])
    box(ax, 140, 518, 76, 22, "RAW WATER TANK", "810-TK-001  750 m³ (300 m³ fire)", COL["raw"])
    box(ax, 262, 520, 64, 18, "DUST SUPPRESSION", "water carts, sprays (consumed)", COL["loss"])
    box(ax, 340, 520, 118, 18, "POTABLE & SERVICES", "camp, offices, workshop, laboratory (consumed)", COL["loss"])
    box(ax, 140, 450, 76, 24, "PROCESS WATER TANK", "950-TK-010  450 m³", COL["proc"])
    box(ax, 262, 440, 136, 50, "PROCESS PLANT", "grinding · flotation · leach / CIP · SART · detox", COL["proc"], fc="#fff7ef")
    box(ax, 262, 370, 136, 42, "TAILINGS STORAGE FACILITY", "decant pond %.1f ha + beach; HDPE lined" % I["pond"], COL["tails"], fc="#f7f1ec")
    box(ax, 140, 378, 76, 24, "RETURN WATER POND", "950-PD-001  3,000 m³", COL["ret"])
    flow(ax, [(92, 529), (140, 529)], COL["raw"], "%.1f" % F["raw"])
    flow(ax, [(216, 532), (262, 532)], COL["raw"], "%.1f" % F["dust"])
    flow(ax, [(178, 540), (178, 546), (399, 546), (399, 538)], COL["raw"], "%.1f" % F["serv"], at=1)
    flow(ax, [(216, 523), (300, 523), (300, 490)], COL["raw"], "gland seal, reagents,\nelution %.1f" % F["add"], at=1, dx=2, dy=0, ha="left")
    flow(ax, [(178, 518), (178, 474)], COL["raw"], "top-up %.1f" % F["top"], dx=-2, dy=0, ha="right")
    flow(ax, [(216, 468), (262, 468)], COL["proc"], "%.1f" % F["pw"])
    flow(ax, [(262, 456), (216, 456)], COL["proc"], "overflows + SART %.1f" % F["int"], dy=-1.6)
    flow(ax, [(345, 512), (345, 490)], COL["loss"], "ore moisture %.1f" % F["ore"], dx=2, dy=0, ha="left")
    flow(ax, [(398, 470), (445, 470)], COL["loss"], "concentrate %.1f" % F["cake"])
    flow(ax, [(330, 440), (330, 412)], COL["tails"], "tailings slurry %.1f" % F["slurry"], dx=2, dy=0, ha="left")
    flow(ax, [(262, 391), (216, 391)], COL["ret"], "decant + underdrain %.1f" % F["ret"])
    flow(ax, [(178, 402), (178, 450)], COL["ret"], "return %.1f" % F["ret"], dx=-2, dy=0, ha="right")
    flow(ax, [(282, 432), (282, 412)], COL["rain"], "rain %.1f" % F["rain"], dx=-2, dy=0, ha="right")
    flow(ax, [(385, 412), (385, 430)], COL["loss"], "evaporation %.1f" % F["evap"], dx=2, dy=0, ha="left")
    flow(ax, [(300, 370), (300, 358)], COL["loss"], "locked in tailings %.1f" % F["voids"], dx=2, dy=0, ha="left")
    flow(ax, [(372, 370), (372, 358)], COL["loss"], "seepage %.1f" % F["seep"], dx=2, dy=0, ha="left")
    tin = F["raw"] + F["ore"] + F["rain"]
    tout = F["voids"] + F["evap"] + F["dust"] + F["serv"] + F["seep"] + F["cake"]
    ax.text(32, 368, "Site check (m³/h):\nin = raw %.1f + ore %.1f + rain %.1f = %.1f\nout = tailings %.1f + evaporation %.1f + dust %.1f\n"
                     "      + services %.1f + seepage %.1f + concentrate %.1f = %.1f" % (
                         F["raw"], F["ore"], F["rain"], tin, F["voids"], F["evap"], F["dust"], F["serv"], F["seep"], F["cake"], tout),
            fontsize=pt(1.45), va="top", color=GREY, family="DejaVu Sans Mono", linespacing=1.25)
    for (x, y, c, t) in ((410, 395, COL["raw"], "raw water"), (410, 389, COL["proc"], "process water (cyanide)"),
                         (410, 383, COL["tails"], "tailings slurry"), (410, 377, COL["ret"], "return water"), (410, 371, COL["loss"], "losses / uses"),
                         (410, 365, COL["rain"], "rainfall")):
        ax.plot([x, x + 8], [y, y], color=c, lw=1.8)
        ax.text(x + 10, y, t, fontsize=pt(1.4), va="center")

    # ------------------------------------------------------------ tiles + monthly chart
    tiles = [("RAW WATER", "%.2f Mm³/a" % (A["raw"] / 1e6), "%.0f m³/h average; %.2f m³/t milled" % (W["raw_avg"], W["raw_t"]), COL["raw"]),
             ("WATER RECYCLED", "%.0f %%" % (100 * W["recycle"]), "of process water; %.0f %% of tailings water returned" % (100 * W["ret_share"]),
              COL["ret"]),
             ("BORE FIELD DESIGN", "%.0f m³/h" % W["bore"], "peak month %s %.0f m³/h x %.2f" % (W["peak_month"], W["raw_peak"], I["bf_margin"]),
              "#0d47a1"),
             ("TSF FREEBOARD", "%.2f m" % W["freeboard"], "1-in-100-yr 72-h storm + %.1f m wave allowance" % I["wave"], COL["tails"])]
    for i, (lab, val, sub, col) in enumerate(tiles):
        tile(ax, 478 + i * 88, 522, 83, 28, lab, val, sub, col)
    ax.text(478, 508, "MONTHLY BALANCE - raw water make-up and TSF return (m³/h); rainfall and pan evaporation (mm)", fontsize=pt(2.3),
            fontweight="bold", va="bottom")
    am = chart_axes(sh, 500, 380, 318, 120)
    x = list(range(12))
    am2 = am.twinx()
    am2.bar([i - 0.2 for i in x], WT.RAIN, width=0.4, color=COL["rain"], alpha=0.55, label="rainfall (mm)")
    am2.bar([i + 0.2 for i in x], WT.PAN, width=0.4, color="#ffcc80", alpha=0.55, label="pan evaporation (mm)")
    am2.set_ylim(0, max(WT.PAN) * 2.2)
    am2.tick_params(labelsize=pt(1.6), length=2)
    am2.set_ylabel("mm per month", fontsize=pt(1.7))
    am.set_zorder(am2.get_zorder() + 1)
    am.patch.set_visible(False)
    am.plot(x, W["monthly"]["raw_rate"], color=COL["raw"], lw=1.8, marker="o", ms=2.5, label="raw water make-up")
    am.plot(x, W["monthly"]["ret_rate"], color=COL["ret"], lw=1.8, marker="s", ms=2.5, label="TSF return")
    am.axhline(W["bore"], color="#0d47a1", lw=0.9, ls="--")
    am.text(11.4, W["bore"] + 1, "bore field design %.0f m³/h" % W["bore"], fontsize=pt(1.5), color="#0d47a1", ha="right", va="bottom")
    am.set_xticks(x)
    am.set_xticklabels(WT.MONTHS, fontsize=pt(1.6))
    am.set_ylim(0, max(W["bore"], max(W["monthly"]["ret_rate"])) * 1.35)
    am.set_ylabel("m³/h", fontsize=pt(1.7))
    am.grid(axis="y", color="#e0e0e0", lw=0.4)
    h1, l1 = am.get_legend_handles_labels()
    h2, l2 = am2.get_legend_handles_labels()
    am.legend(h1 + h2, l1 + l2, fontsize=pt(1.5), ncol=4, loc="upper left", frameon=False)
    ax.text(478, 370, "No month has a surplus: the site is in water deficit all year, so the TSF stores storm water only. Raw water peaks in "
                      "%s (dry, high evaporation); the TSF return peaks in the wet season." % W["peak_month"], fontsize=pt(1.55), color=GREY, va="top")

    # ------------------------------------------------------------ water management map (1:7500)
    mw, mh = (XL[1] - XL[0]) * 1000.0 / SCALE, (YL[1] - YL[0]) * 1000.0 / SCALE
    mx0, my0 = 30.0, 347.0 - mh
    ax.text(mx0, my0 + mh + 2, "WATER MANAGEMENT MAP (1:7500)", fontsize=pt(2.6), fontweight="bold", va="bottom")
    a = sh.fig.add_axes([mx0 / sh.w, my0 / sh.h, mw / sh.w, mh / sh.h])
    a.set_xlim(*XL)
    a.set_ylim(*YL)
    a.set_aspect("equal")
    a.axis("off")
    a.add_patch(Rectangle((XL[0], YL[0]), XL[1] - XL[0], YL[1] - YL[0], fill=False, ec=INK, lw=LW_MED, zorder=50))
    a.add_collection(LineCollection(read_dxf(DXF), colors="#a3aab0", linewidths=0.14, zorder=2))
    for name, e0, e1, n0, n1, lw, cat in E.FOOTPRINT:
        if cat == "Process plant":
            a.add_patch(Rectangle((e0, n0), e1 - e0, n1 - n0, fc=COL["proc"], alpha=0.25, ec=COL["proc"], lw=0.7, zorder=3))
        elif name.startswith("TSF"):
            a.add_patch(Rectangle((e0, n0), e1 - e0, n1 - n0, fc=COL["tails"], alpha=0.22, ec=COL["tails"], lw=0.7, zorder=3))
        elif name.startswith("Return water pond"):
            a.add_patch(Rectangle((e0, n0), e1 - e0, n1 - n0, fc=COL["ret"], alpha=0.35, ec=COL["ret"], lw=0.7, zorder=3))
    ev = math.ceil(W["event_pond"] / 1000.0) * 1000
    a.add_patch(Rectangle((180, -66), 60, 32, fill=False, ec=COL["raw"], lw=1.0, ls="--", zorder=20))
    a.text(250, -50, "Event pond (proposed)\n~%s m³" % format(ev, ","), fontsize=pt(1.35), color=COL["raw"], va="center", zorder=40,
           fontweight="bold")
    drains = [[(110, 195), (-150, 195), (-150, -82), (100, -82)], [(-336, -95), (-336, -582), (308, -582), (308, -95)]]
    for d in drains:
        a.plot([p[0] for p in d], [p[1] for p in d], color=COL["raw"], lw=1.0, ls=(0, (4, 2)), zorder=20)
    for (x_, y_) in ((-336, -590), (308, -590)):
        a.add_patch(Rectangle((x_ - 22, y_ - 6), 44, 12, fc="#bbdefb", ec=COL["raw"], lw=0.7, zorder=21))
    a.text(330, -575, "Sediment ponds (proposed)", fontsize=pt(1.3), color=COL["raw"], va="center", zorder=40)
    a.text(-160, 205, "Clean-water diversion drains (proposed)", fontsize=pt(1.3), color=COL["raw"], va="bottom", zorder=40)
    for pts, col in (([(-14.6, -36), (-14.6, -170)], COL["tails"]), ([(130, -238), (130, -96)], COL["ret"]),
                     ([(130, -69), (73, -52), (73, -43)], COL["ret"]), ([(420, 49), (89.5, 49)], COL["raw"])):
        a.plot([p[0] for p in pts], [p[1] for p in pts], color=col, lw=1.4, zorder=25)
        a.annotate("", xy=pts[-1], xytext=pts[-2], arrowprops=dict(arrowstyle="-|>", color=col, lw=1.2, mutation_scale=6), zorder=26)
    a.text(430, 49, "Raw water main from the bore field", fontsize=pt(1.3), color=COL["raw"], va="center", zorder=40)
    for (x_, y_) in E.MAP_POINTS["GW"]:
        a.plot([x_], [y_], marker="v", ms=3.5, mfc="#c62828", mec="white", mew=0.3, zorder=45, ls="none")
    a.plot([E.MAP_POINTS["WS"][0][0]], [E.MAP_POINTS["WS"][0][1]], marker="*", ms=6, mfc="#1565c0", mec="white", zorder=45, ls="none")
    handles = [Patch(fc=COL["proc"], alpha=0.35, ec=COL["proc"], label="Plant terrace - contact water to the event pond / process"),
               Patch(fc=COL["tails"], alpha=0.35, ec=COL["tails"], label="TSF - contact water retained"),
               Patch(fc=COL["ret"], alpha=0.45, ec=COL["ret"], label="Return water pond"),
               Line2D([], [], color=COL["raw"], lw=1.0, ls=(0, (4, 2)), label="Clean-water diversion (proposed)"),
               Line2D([], [], color=COL["tails"], lw=1.4, label="Tailings line"),
               Line2D([], [], color=COL["ret"], lw=1.4, label="Return water line"),
               Line2D([], [], ls="none", marker="v", ms=4, mfc="#c62828", mec="white", label="Monitoring bore"),
               Line2D([], [], ls="none", marker="*", ms=6, mfc="#1565c0", mec="white", label="Weather station (rain, evaporation)")]
    leg = a.legend(handles=handles, loc="lower left", fontsize=pt(1.3), frameon=True, framealpha=0.95, edgecolor="#b0b7c0", labelspacing=0.35,
                   borderpad=0.5)
    leg.set_zorder(60)
    sh.north_arrow(mx0 + mw - 11, my0 + mh - 12, r=5.5)
    seg = 100.0 * 1000.0 / SCALE
    sbx, sby = mx0 + mw - 24 - 5 * seg, my0 + mh - 8
    for kk in range(5):
        ax.add_patch(Rectangle((sbx + kk * seg, sby), seg, 1.4, fc=INK if kk % 2 == 0 else "white", ec=INK, lw=LW_THIN, zorder=30))
    ax.text(sbx, sby + 2.2, "0", fontsize=pt(1.4), ha="center")
    ax.text(sbx + 5 * seg, sby + 2.2, "500 m", fontsize=pt(1.4), ha="center")

    # ------------------------------------------------------------ design checks
    ax.text(330, 350, "DESIGN CRITERIA & STORAGE CHECKS", fontsize=pt(2.4), fontweight="bold", va="bottom")
    checks = [("Bore field capacity", "Peak month x %.2f" % I["bf_margin"], "%.0f m³/h" % W["bore"], "OK - pump test at PFS", "#2e7d32"),
              ("TSF operating freeboard", "100-yr 72-h storm + wave allowance", "%.2f m" % W["freeboard"], "Set the pond operating level", "#2e7d32"),
              ("TSF storm storage", "%d mm on the %.1f ha basin" % (I["r100_72"], I["tsf_area"]), "%s m³" % format(round(W["tsf_storm"]), ","),
               "Held above the pond", "#2e7d32"),
              ("Plant event pond", "100-yr 24-h runoff, %.1f ha terrace" % I["plant_c"], "%s m³" % format(round(W["event_pond"]), ","),
               "Add to model + CAPEX (~%s m³)" % format(ev, ","), "#e65100"),
              ("Process water recycled", "Internal recycle + TSF return", "%.0f %%" % (100 * W["recycle"]), "Target >= 80 % met", "#2e7d32"),
              ("Wet-season surplus", "Largest monthly surplus on the TSF", "%s m³" % format(round(W["max_surplus"]), ","),
               "Water deficit all year", "#2e7d32"),
              ("Raw water tank", "Residence at peak demand", "%.1f h" % W["raw_tank_h"], "OK (> 6 h)", "#2e7d32"),
              ("Process water tank", "Residence at process demand", "%.0f min" % W["pw_tank_min"], "OK", "#2e7d32"),
              ("Return water pond", "Residence at peak return", "%.0f h" % W["rwp_h"], "OK", "#2e7d32"),
              ("Decant barge", "Utilisation at peak return", "%.0f %%" % (100 * W["barge_use"]), "Spare for storm recovery", "#2e7d32"),
              ("TSF rate of rise", "Stage 1 footprint, %.2f t/m³" % I["rho_d"], "%.1f m/a" % W["rise"], "HIGH - enlarge the TSF at PFS", "#c62828")]
    cw = [62, 86, 34, 120]
    y = 346
    ax.add_patch(Rectangle((330, y - 6), sum(cw), 6, fc="#1f4e79", ec=INK, lw=LW_THIN, zorder=5))
    cx = 330
    for hname, w_ in zip(["Check", "Basis", "Result", "Status"], cw):
        ax.text(cx + 1.2, y - 3, hname, fontsize=pt(1.8), color="white", fontweight="bold", va="center", zorder=6)
        cx += w_
    y -= 6
    for i, (lab, basis, val, status, col) in enumerate(checks):
        ax.add_patch(Rectangle((330, y - 7.6), sum(cw), 7.6, fc="#f6f7f9" if i % 2 else "white", ec="#b0b7c0", lw=LW_THIN * 0.8, zorder=5))
        cx = 330
        for j, (v, w_) in enumerate(zip([lab, basis, val, status], cw)):
            ax.text(cx + 1.2, y - 3.8, v, fontsize=pt(1.6), va="center", zorder=6, fontweight="bold" if j in (0, 2) else "normal",
                    color=col if j == 3 else INK)
            cx += w_
        y -= 7.6
    ax.add_patch(Rectangle((330, y), sum(cw), 346 - y, fill=False, ec=INK, lw=LW_MED, zorder=7))

    # ------------------------------------------------------------ water classes
    ax.text(655, 350, "WATER CLASSES & ROUTING", fontsize=pt(2.4), fontweight="bold", va="bottom")
    for i, (cls, src, route, rel) in enumerate(WT.CLASSES):
        yy = 344 - i * 15.5
        ax.text(655, yy, cls, fontsize=pt(1.75), fontweight="bold", va="top", color=ACCENT)
        ax.text(655, yy - 3.4, wrap2("From: %s. To: %s." % (src, route), 92), fontsize=pt(1.45), va="top", linespacing=1.15)
        ax.text(655, yy - 10.2, "Release: " + rel, fontsize=pt(1.45), va="top", color="#c62828" if rel.startswith("Never") else GREY,
                fontweight="bold" if rel.startswith("Never") else "normal")

    # ------------------------------------------------------------ TARP
    ty = 242
    ax.text(330, ty + 2, "TRIGGER ACTION RESPONSE PLAN (TARP)", fontsize=pt(2.4), fontweight="bold", va="bottom") if False else None
    ty = my0 - 10
    ax.text(30, ty + 2, "TRIGGER ACTION RESPONSE PLAN (TARP)", fontsize=pt(2.6), fontweight="bold", va="bottom")
    tw = [62, 140, 200, 208]
    hdr = ["Trigger", "GREEN - normal operation", "AMBER - alert", "RED - action"]
    hc = ["#1f4e79", "#2e7d32", "#ef6c00", "#c62828"]
    cx = 30
    for hname, w_, c_ in zip(hdr, tw, hc):
        ax.add_patch(Rectangle((cx, ty - 6.5), w_, 6.5, fc=c_, ec=INK, lw=LW_THIN, zorder=5))
        ax.text(cx + 1.3, ty - 3.25, hname, fontsize=pt(1.85), color="white", fontweight="bold", va="center", zorder=6)
        cx += w_
    y = ty - 6.5
    rh = 11.0
    for i, row in enumerate(WT.TARP):
        ax.add_patch(Rectangle((30, y - rh), sum(tw), rh, fc="#f6f7f9" if i % 2 else "white", ec="#b0b7c0", lw=LW_THIN * 0.8, zorder=5))
        cx = 30
        for j, (v, w_) in enumerate(zip(row, tw)):
            lim = int((w_ - 2.4) / (0.62 * 1.5))
            ax.text(cx + 1.2, y - rh / 2, wrap2(v, lim), fontsize=pt(1.5), va="center", zorder=6, linespacing=1.1,
                    fontweight="bold" if j == 0 else "normal")
            cx += w_
        y -= rh
    ax.add_patch(Rectangle((30, y), sum(tw), ty - y, fill=False, ec=INK, lw=LW_MED, zorder=7))
    cx = 30
    for w_ in tw[:-1]:
        cx += w_
        ax.plot([cx, cx], [y, ty], color="#b0b7c0", lw=LW_THIN * 0.8, zorder=6)
    tarp_bottom = y

    # ------------------------------------------------------------ objectives + infrastructure
    by = tarp_bottom - 8
    ax.text(30, by, "OBJECTIVES & TARGETS", fontsize=pt(2.4), fontweight="bold", va="top")
    for i, (o, d, t) in enumerate(WT.OBJECTIVES):
        t = t % ("%.2f" % I["bf_margin"]) if "%s" in t else t
        yy = by - 6 - i * 6.6
        ax.text(30, yy, "%d  %s" % (i + 1, o), fontsize=pt(1.65), fontweight="bold", va="top")
        ax.text(34, yy - 2.8, "%s - %s" % (d, t), fontsize=pt(1.4), va="top", color=GREY)
    ax.text(345, by, "WATER INFRASTRUCTURE", fontsize=pt(2.4), fontweight="bold", va="top")
    for i, (item, status, cap, fn_) in enumerate(WT.INFRA):
        yy = by - 6 - i * 4.4
        ax.text(345, yy, item, fontsize=pt(1.5), va="top", fontweight="bold" if status == "Proposed" else "normal",
                color=COL["raw"] if status == "Proposed" else INK)
        ax.text(500, yy, "%s - %s" % (status, cap), fontsize=pt(1.4), va="top", color=COL["raw"] if status == "Proposed" else GREY)
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, ty + 2, [
        "Climate assumed (semi-arid, summer rainfall); replace with site records and IFD data.",
        "Flows in the diagram are annual averages over 8,760 h; plant flows per operating hour",
        "   are on the 'Water Balance' sheet. Balance closes to zero every month.",
        "Potable and service water treated as consumed (conservative; STP effluent not credited).",
        "Proposed event pond, diversion drains and sediment ponds are not yet in the model / CAPEX.",
        "TSF rate of rise %.1f m/a on the Stage 1 footprint: enlarge the TSF at PFS." % W["rise"],
        "Linked risks: INF-02 (bore field), ENV-01 (TSF), ENV-04 (seepage), SCH-04 (wet season).",
        "Regenerate: make_cost_estimate.py, make_water.py, make_register.py.",
    ], width=tb[2] - tb[0] - 4, size=1.55)

    base = "CIP-000-WM-001_water_balance"
    sh.fig.savefig(os.path.join(OUTD, "pdf", base + ".pdf"))
    sh.fig.savefig(os.path.join(OUTD, "svg", base + ".svg"))
    sh.fig.savefig(os.path.join(OUTD, "png", base + ".png"), dpi=110)
    sh.close()
    print("wrote", base)


if __name__ == "__main__":
    main()
