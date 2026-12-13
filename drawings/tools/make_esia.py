# -*- coding: utf-8 -*-
"""
Drawing CIP-000-ES-001 - Environmental & social impact summary on an A1 sheet: E&S aspects map (site plan from the GA DXF with
land-disturbance footprints and the monitoring network), quantified footprint tiles, water balance and GHG charts, the impact
assessment (significance before / after mitigation), management plans, permits and notes.

Reads cost/esia.py (data) and cost/capex_check.json (results reconciled with the Excel workbook).
Run with FreeCAD's python:  /Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_esia.py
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
import esia as E  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle, FancyBboxPatch, Patch  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402

plt.rcParams["text.parse_math"] = False
OUTD = os.path.join(ROOT, "drawings")
CHK = json.load(open(os.path.join(ROOT, "cost", "capex_check.json")))
ES = CHK["esia"]
SIGCOL = {"Major": "#ff7c80", "Moderate": "#f8cbad", "Minor": "#ffeb9c", "Negligible": "#e2efda", "Positive": "#c6e0b4"}
CATCOL = {"Process plant": "#4e79a7", "Infrastructure": "#9c755f", "Camp": "#f28e2b", "TSF & water": "#59a14f", "Airstrip": "#b07aa1",
          "Roads & corridors": "#bab0ac"}
DXF = os.path.join(ROOT, "drawings", "dxf", "CIP-000-GA-001_overall_site_plan.dxf")
XL, YL = (-965.0, 1165.0), (-598.0, 468.0)      # map window, plant grid metres
SCALE = 6000.0                                  # 1:6000 on A1


def read_dxf(path):
    """LINE / ARC / CIRCLE / SPLINE (control polygon) from the GA site plan DXF, in metres."""
    lines = open(path).read().split("\n")
    pairs = [(lines[i].strip(), lines[i + 1].strip()) for i in range(0, len(lines) - 1, 2)]
    segs = []
    i, n = 0, len(pairs)
    while i < n and pairs[i] != ("2", "ENTITIES"):
        i += 1
    cur, data = None, {}

    def flush():
        if cur == "LINE" and all(k in data for k in ("10", "20", "11", "21")):
            segs.append([(data["10"][0], data["20"][0]), (data["11"][0], data["21"][0])])
        elif cur in ("ARC", "CIRCLE") and all(k in data for k in ("10", "20", "40")):
            cx, cy, r = data["10"][0], data["20"][0], data["40"][0]
            a0, a1 = (data.get("50", [0.0])[0], data.get("51", [360.0])[0]) if cur == "ARC" else (0.0, 360.0)
            if a1 < a0:
                a1 += 360.0
            k = max(6, int((a1 - a0) / 10))
            segs.append([(cx + r * math.cos(math.radians(a0 + (a1 - a0) * j / k)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * j / k)))
                         for j in range(k + 1)])
        elif cur == "SPLINE" and "10" in data and "20" in data:
            segs.append(list(zip(data["10"], data["20"])))

    while i < n:
        code, val = pairs[i]
        if code == "0":
            flush()
            if val == "ENDSEC":
                break
            cur, data = val, {}
        elif code in ("10", "20", "11", "21", "40", "50", "51"):
            data.setdefault(code, []).append(float(val) / (1.0 if code in ("50", "51") else 1000.0))
        i += 1
    # radius is a length -> divided by 1000 above; angles kept in degrees
    return segs


def tile(ax, x, y, w, h, label, value, sub, col):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=2.5", fc="white", ec=col, lw=LW_THICK * 1.2, zorder=20))
    ax.add_patch(Rectangle((x, y + h - 7), w, 7, fc=col, ec="none", zorder=20.5))
    ax.text(x + w / 2, y + h - 3.5, label, ha="center", va="center", fontsize=pt(2.2), color="white", fontweight="bold", zorder=22)
    ax.text(x + w / 2, y + (h - 7) * 0.6, value, ha="center", va="center", fontsize=pt(5.2), color=col, fontweight="bold", zorder=22)
    ax.text(x + w / 2, y + 3.4, sub, ha="center", va="center", fontsize=pt(1.75), color=GREY, zorder=22)


def chart_axes(sh, x0, y0, w, h):
    a = sh.fig.add_axes([x0 / sh.w, y0 / sh.h, w / sh.w, h / sh.h])
    for s_ in ("top", "right"):
        a.spines[s_].set_visible(False)
    a.tick_params(labelsize=pt(1.8), length=2)
    return a


def wrap2(txt, lim):
    if len(txt) <= lim:
        return txt
    cut = txt.rfind(" ", 0, lim)
    cut = cut if cut > 0 else lim
    second = txt[cut:].strip()
    if len(second) > lim:
        second = second[:lim - 3].rstrip() + "..."
    return txt[:cut] + "\n" + second


def sigkey(s):
    return "Positive" if s.startswith("Positive") else s


def main():
    I = ES["inputs"]
    sh = Sheet("A1")
    sh.title_block("ENVIRONMENTAL & SOCIAL IMPACT SUMMARY", "E&S aspects map, quantified footprint, impact assessment, management plans and permits",
                   "CIP-000-ES-001", "1:6000", "1 of 1", discipline="ENVIRONMENT (E&S)")
    ax = sh.ax
    ax.text(30, 580, "ENVIRONMENTAL & SOCIAL IMPACT SUMMARY", fontsize=pt(5.0), fontweight="bold", color=ACCENT, va="top")
    cnt = ES["counts"]
    ax.text(30, 571.5, "Concept / ESIA-scoping level, structured on the IFC Performance Standards.  %d impacts assessed: %d major and %d moderate "
                       "negative impacts before mitigation, %d major and %d moderate after; %d positive.  Full assessment, plans, monitoring "
                       "and permits: workbook sheets 'E&S Summary', 'E&S Impacts', 'E&S Management'." % (
                           len(ES["impacts"]), cnt["pre"]["Major"], cnt["pre"]["Moderate"], cnt["post"]["Major"], cnt["post"]["Moderate"],
                           cnt["positive"]), fontsize=pt(2.1), color=GREY, va="top")

    # ------------------------------------------------------------ E&S aspects map (1:5000)
    mw, mh = (XL[1] - XL[0]) * 1000.0 / SCALE, (YL[1] - YL[0]) * 1000.0 / SCALE
    mx0, my0 = 30.0, 548.0 - mh
    ax.text(mx0, my0 + mh + 2, "E&S ASPECTS MAP - land disturbance and monitoring network (1:6000)", fontsize=pt(2.6), fontweight="bold",
            va="bottom")
    am = sh.fig.add_axes([mx0 / sh.w, my0 / sh.h, mw / sh.w, mh / sh.h])
    am.set_xlim(*XL)
    am.set_ylim(*YL)
    am.set_aspect("equal")
    am.axis("off")
    am.add_patch(Rectangle((XL[0], YL[0]), XL[1] - XL[0], YL[1] - YL[0], fill=False, ec=INK, lw=LW_MED, zorder=50))
    segs = read_dxf(DXF)
    am.add_collection(LineCollection(segs, colors="#8d969e", linewidths=0.18, zorder=2))
    for (name, e0, e1, n0, n1, lw, cat), a in zip(E.FOOTPRINT, ES["land_rows"]):
        if lw is not None:
            continue
        am.add_patch(Rectangle((e0, n0), e1 - e0, n1 - n0, fc=CATCOL[cat], alpha=0.22, ec=CATCOL[cat], lw=0.9, zorder=3))
    lc = ES["land_cat"]
    labs = [((-65, 175), "PROCESS PLANT\n%.1f ha" % lc["Process plant"], "Process plant", "bottom"),
            ((156, 97), "ADMIN, WORKSHOP,\nWAREHOUSE, LAB", "Infrastructure", "center"),
            ((128, -24), "SUBSTATION", "Infrastructure", "top"),
            ((261, 196), "CAMP %.1f ha" % lc["Camp"], "Camp", "bottom"),
            ((-14, -335), "TSF STAGE 1\n%.1f ha (incl. return water pond)\n%.1f Mm3 over the mine life" % (lc["TSF & water"], ES["lom_mm3"]),
             "TSF & water", "center"),
            ((-560, 380), "AIRSTRIP 09/27\n%.1f ha (graded strip, apron, terminal)" % lc["Airstrip"], "Airstrip", "center"),
            ]
    for (x, y), t, cat, va in labs:
        am.text(x, y, t, ha="center", va=va, fontsize=pt(1.6), color=CATCOL[cat], fontweight="bold", zorder=40, linespacing=1.1,
                bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.6))
    # off-site corridors
    for y, t in ((98, "Site access road from the public road"), (55, "11 kV line & raw water main to the bore field (off-site)"),
                 (24, "132 kV line to the grid (wayleave)")):
        x0 = 312 if y != 24 else 165
        am.annotate("", xy=(560, y), xytext=(x0, y), arrowprops=dict(arrowstyle="-|>", color=ACCENT, lw=0.9, mutation_scale=7), zorder=30)
        am.text(570, y, t, va="center", fontsize=pt(1.55), color=ACCENT, zorder=40)
    # monitoring network
    mk = {"GW": ("v", "#c62828", "MB-%d"), "DG": ("s", "#8d6e63", "DG-%d"), "NM": ("D", "#6a1b9a", "NM-%d"), "WS": ("*", "#1565c0", "WS-%d")}
    for k, pts in E.MAP_POINTS.items():
        m, col, fmtl = mk[k]
        for j, (x, y) in enumerate(pts):
            am.plot([x], [y], marker=m, ms=4.2 if k != "WS" else 6.5, mfc=col, mec="white", mew=0.4, zorder=45, ls="none")
            dx = -14 if x < -300 else 14
            am.text(x + dx, y, fmtl % (j + 1), fontsize=pt(1.35), color=col, va="center", ha="left" if dx > 0 else "right", zorder=46,
                    fontweight="bold")
    handles = [Patch(fc=CATCOL[c], alpha=0.35, ec=CATCOL[c], label="%s  %.1f ha" % (c, lc[c])) for c in E.LAND_CATS]
    handles += [Line2D([], [], ls="none", marker="v", ms=4.5, mfc="#c62828", mec="white", label="Groundwater monitoring bore (950-MB-001..008)"),
                Line2D([], [], ls="none", marker="s", ms=4.5, mfc="#8d6e63", mec="white", label="Dust deposition gauge / PM10"),
                Line2D([], [], ls="none", marker="D", ms=4.0, mfc="#6a1b9a", mec="white", label="Noise monitoring point"),
                Line2D([], [], ls="none", marker="*", ms=6.5, mfc="#1565c0", mec="white", label="Weather station")]
    leg = am.legend(handles=handles, loc="lower left", fontsize=pt(1.55), frameon=True, framealpha=0.95, edgecolor="#b0b7c0",
                    title="Total %.0f ha incl. %.0f %% construction allowance" % (ES["land"], 100 * I["allow"]), title_fontsize=pt(1.65),
                    borderpad=0.6, labelspacing=0.45)
    leg.set_zorder(60)
    am.text(XL[1] - 12, YL[0] + 12, "Surface-water sampling points: up- and downstream on the main drainage lines (sited in the baseline).\n"
                                    "Excluded (outside plant scope): open pit, waste dumps, haul road, bore field, line corridors.",
            ha="right", va="bottom", fontsize=pt(1.45), color=GREY, zorder=40)
    sh.north_arrow(mx0 + mw - 14, my0 + mh - 16, r=7.0)
    # simple scale bar 0-500 m
    seg = 100.0 * 1000.0 / SCALE
    sbx, sby = mx0 + mw - 30 - 5 * seg, my0 + mh - 10
    for k in range(5):
        ax.add_patch(Rectangle((sbx + k * seg, sby), seg, 1.6, fc=INK if k % 2 == 0 else "white", ec=INK, lw=LW_THIN, zorder=30))
        ax.text(sbx + k * seg, sby + 2.4, "%d" % (k * 100), fontsize=pt(1.5), ha="center", zorder=30)
    ax.text(sbx + 5 * seg, sby + 2.4, "500 m", fontsize=pt(1.5), ha="center", zorder=30)

    # ------------------------------------------------------------ footprint tiles
    hz = ES["hazmat"]
    tiles = [
        ("LAND DISTURBED", "%.0f ha" % ES["land"], "plant scope, incl. construction allowance", CATCOL["Infrastructure"]),
        ("RAW WATER", "%.2f Mm³/a" % (ES["raw"] / 1e6), "%.0f m³/h; %.2f m³/t; %.0f %% tailings water returned" % (
            ES["raw_h"], ES["raw_t"], 100 * ES["recyc"]), "#1565c0"),
        ("GHG (SCOPE 1 + 2)", "%.0f kt CO2e/a" % (ES["ghg"] / 1000), "%.2f t CO2e/oz AuEq; %.0f %% grid power" % (
            ES["ghg_oz"], 100 * ES["s2"] / ES["ghg"]), "#6d6d6d"),
        ("TAILINGS", "%.1f Mm³" % ES["lom_mm3"], "life of mine, lined TSF; Stage 1 ~%.0f years" % ES["stage1_yr"], CATCOL["TSF & water"]),
        ("SODIUM CYANIDE", "%.0f t/a" % hz["Sodium cyanide (NaCN)"], "ICMC; SART recycle; detox to WAD CN < 50 mg/L", "#c62828"),
        ("JOBS", "%s / %d" % (format(int(I["con_peak"]), ","), I["head"]), "construction peak / operations (%.0f %% local)" % (
            100 * (1 - I["fifo"])), CATCOL["Camp"]),
        ("GOVERNMENT REVENUE", "US$ %.0f M" % (ES["gov"] / 1e6), "life-of-mine royalty + income tax", ACCENT),
        ("CLOSURE PROVISION", "US$ %.0f M" % (I["clos"] / 1e6), "progressive rehabilitation, TSF closure", CATCOL["Airstrip"]),
    ]
    tx0, tw, th, gap = 400.0, 101.0, 30.0, 6.0
    for k, (lab, val, sub, col) in enumerate(tiles):
        row, colm = divmod(k, 4)
        tile(ax, tx0 + colm * (tw + gap), 518 - row * (th + gap), tw, th, lab, val, sub, col)

    # ------------------------------------------------------------ water balance + GHG charts
    ax.text(400, 466, "SITE WATER BALANCE (steady state, '000 m³/a)", fontsize=pt(2.4), fontweight="bold", va="bottom")
    wb_items = [("Locked in settled tailings", ES["voids"]), ("Evaporation (TSF, return pond)", ES["evap_v"]), ("Dust suppression", ES["dust_v"]),
                ("Potable, workshop & lab", ES["pot_v"]), ("Seepage (lined TSF, ponds)", ES["seep_v"]), ("Concentrate moisture", ES["conc_w"]),
                ("Rainfall on the TSF (credit)", -ES["rain_v"]), ("Ore moisture (credit)", -ES["ore_w"]), ("RAW WATER MAKE-UP", ES["raw"])]
    aw = chart_axes(sh, 462, 386, 150, 76)
    ys = list(range(len(wb_items)))
    aw.barh(ys, [v / 1000 for _, v in wb_items], height=0.62,
            color=["#90caf9"] * 6 + ["#c8e6c9", "#c8e6c9", "#1565c0"], edgecolor="none")
    aw.set_yticks(ys)
    aw.set_yticklabels([t for t, _ in wb_items], fontsize=pt(1.7))
    aw.invert_yaxis()
    aw.axvline(0, color=INK, lw=0.6)
    for y_, (_, v) in zip(ys, wb_items):
        aw.text(v / 1000 + (8 if v >= 0 else -8), y_, "%.0f" % (v / 1000), va="center", ha="left" if v >= 0 else "right", fontsize=pt(1.6))
    aw.set_xlim(-90, ES["raw"] / 1000 * 1.2)
    aw.get_yticklabels()[-1].set_fontweight("bold")
    ax.text(400, 377, "Tailings slurry water %.0f; %.0f returned from the TSF (decant + underdrain) = %.0f %%.\nRaw water %.2f m³/t milled "
                      "from the bore field (risk INF-02); detail on CIP-000-WM-001." % (ES["slurry_w"] / 1000, ES["ret"] / 1000, 100 * ES["recyc"], ES["raw_t"]),
            fontsize=pt(1.6), va="top", color=GREY)
    ax.text(632, 466, "GHG EMISSIONS (kt CO2e/a)", fontsize=pt(2.4), fontweight="bold", va="bottom")
    gh = [("Grid electricity (scope 2)", ES["s2"]), ("Mining fleet diesel (scope 1)", ES["s1_mine"]), ("Plant diesel (scope 1)", ES["s1_plant"])]
    ag = chart_axes(sh, 690, 416, 130, 46)
    ag.barh(range(3), [v / 1000 for _, v in gh], height=0.6, color=["#6d6d6d", "#a1887f", "#bcaaa4"])
    ag.set_yticks(range(3))
    ag.set_yticklabels([t for t, _ in gh], fontsize=pt(1.7))
    ag.invert_yaxis()
    for y_, (_, v) in enumerate(gh):
        ag.text(v / 1000 + 0.6, y_, "%.1f" % (v / 1000), va="center", fontsize=pt(1.6))
    ag.set_xlim(0, ES["s2"] / 1000 * 1.25)
    ax.text(632, 404, "Total %.1f kt CO2e/a = %.0f kg/t milled = %.2f t/oz AuEq.\nGrid factor %.2f t/MWh assumed (%s MWh/a). Above the IFC PS3\n"
                      "25 kt/a threshold: annual inventory and reporting. Scope 3 at PFS." % (
                          ES["ghg"] / 1000, ES["ghg_t"], ES["ghg_oz"], I["ef_grid"], format(int(round(I["mwh"])), ",")),
            fontsize=pt(1.6), va="top", color=GREY, linespacing=1.3)

    # ------------------------------------------------------------ impact assessment table
    rows = ES["impacts"]
    widths = [13, 52, 15, 14, 223, 27, 322, 27, 70, 27]
    hdr = ["ID", "Topic", "IFC PS", "Phase", "Potential impact", "Before", "Key mitigation / enhancement", "After", "Management plan",
           "Risks"]
    x0, ytop, rh, fs = 30.0, 356.0, 8.1, 1.7
    ax.text(x0, ytop + 2, "IMPACT ASSESSMENT (significance = magnitude 1-4 x receptor sensitivity 1-3; minor >= 3, moderate >= 6, major >= 8)",
            fontsize=pt(2.6), fontweight="bold", va="bottom")
    tw_ = sum(widths)
    ax.add_patch(Rectangle((x0, ytop - 6.5), tw_, 6.5, fc="#1f4e79", ec=INK, lw=LW_THIN, zorder=5))
    cx = x0
    for hname, w in zip(hdr, widths):
        ax.text(cx + 1.3, ytop - 3.25, hname, fontsize=pt(1.9), color="white", fontweight="bold", va="center", zorder=6)
        cx += w
    y = ytop - 6.5
    for k, r in enumerate(rows):
        band = "#eef5ea" if r["id"].startswith("S") else ("#f6f7f9" if k % 2 else "white")
        ax.add_patch(Rectangle((x0, y - rh), tw_, rh, fc=band, ec="#b0b7c0", lw=LW_THIN * 0.8, zorder=5))
        vals = [r["id"], r["topic"], r["ps"], r["phase"], r["impact"], r["sig"].replace("Positive - ", "+ "), r["mit"],
                r["rsig"].replace("Positive - ", "+ "), r["plan"], r["risks"].replace(", ", " ")]
        cx = x0
        for j, (v, w) in enumerate(zip(vals, widths)):
            if j in (5, 7):
                key = sigkey(r["sig"] if j == 5 else r["rsig"])
                ax.add_patch(Rectangle((cx + 0.6, y - rh + 1.1), w - 1.2, rh - 2.2, fc=SIGCOL[key], ec="none", zorder=5.5))
            lim = int((w - 2.4) / (0.66 * fs))
            ax.text(cx + 1.2, y - rh / 2, wrap2(v, lim), fontsize=pt(fs), va="center", zorder=6, linespacing=1.08,
                    fontweight="bold" if j in (0, 5, 7) else "normal")
            cx += w
        y -= rh
    ax.add_patch(Rectangle((x0, y), tw_, ytop - y, fill=False, ec=INK, lw=LW_MED, zorder=7))
    cx = x0
    for w in widths[:-1]:
        cx += w
        ax.plot([cx, cx], [y, ytop], color="#b0b7c0", lw=LW_THIN * 0.8, zorder=6)
    tb_y = y

    # ------------------------------------------------------------ bottom band
    by = tb_y - 8
    ax.text(30, by, "SIGNIFICANCE BEFORE / AFTER MITIGATION", fontsize=pt(2.4), fontweight="bold", va="top")
    asg = chart_axes(sh, 62, 52, 118, by - 68)
    order = ["Major", "Moderate", "Minor", "Negligible"]
    for yi, key in ((0, "pre"), (1, "post")):
        left = 0
        for lab in order:
            v = cnt[key][lab]
            if v:
                asg.barh(yi, v, left=left, color=SIGCOL[lab], edgecolor=GREY, lw=0.4, height=0.55)
                asg.text(left + v / 2, yi, "%d" % v, ha="center", va="center", fontsize=pt(1.8), fontweight="bold")
            left += v
    asg.barh(2, cnt["positive"], color=SIGCOL["Positive"], edgecolor=GREY, lw=0.4, height=0.55)
    asg.text(cnt["positive"] / 2, 2, "%d" % cnt["positive"], ha="center", va="center", fontsize=pt(1.8), fontweight="bold")
    asg.set_yticks([0, 1, 2])
    asg.set_yticklabels(["Negative -\nbefore", "Negative -\nafter", "Positive"], fontsize=pt(1.7))
    asg.invert_yaxis()
    asg.set_xlabel("number of impacts", fontsize=pt(1.7))
    asg.legend(handles=[Patch(fc=SIGCOL[l], ec=GREY, label=l) for l in order], fontsize=pt(1.5), loc="lower right", frameon=False, ncol=2)
    ax.text(30, 36, "Residual moderate impacts: %s." % ", ".join(r["id"] for r in rows if r["rsig"] == "Moderate"), fontsize=pt(1.6),
            color=GREY, va="top")
    ax.text(30, 31.5, "Linked risk register entries: ENV-01..05, HSE-01..03, INF-02, CLO-01 (sheet CIP-000-RR-001).", fontsize=pt(1.6),
            color=GREY, va="top")

    ax.text(205, by, "MANAGEMENT PLANS (ESMP)", fontsize=pt(2.4), fontweight="bold", va="top")
    half = (len(E.ESMP) + 1) // 2
    for k, (plan, scope, std, owner, timing) in enumerate(E.ESMP):
        colx = 205 + (k // half) * 118
        yy = by - 6 - (k % half) * 6.4
        ax.text(colx, yy, "%2d  %s" % (k + 1, plan), fontsize=pt(1.65), va="top")
        ax.text(colx + 5, yy - 2.5, std, fontsize=pt(1.35), va="top", color=GREY)

    ax.text(450, by, "KEY PERMITS & APPROVALS", fontsize=pt(2.4), fontweight="bold", va="top")
    for k, (perm, auth, before, lead, note) in enumerate(E.PERMITS):
        yy = by - 6 - k * 5.2
        ax.text(450, yy, perm, fontsize=pt(1.6), va="top")
        ax.text(590, yy, before, fontsize=pt(1.6), va="top", color=GREY)
    ax.text(590, by - 2.2, "needed before", fontsize=pt(1.4), va="top", color=GREY, style="italic")

    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, by, [
        "Concept / scoping level; the ESIA (Feb 2027 - Apr 2028) replaces this with baseline data.",
        "Standards: IFC PS1-8, WBG EHS General & Mining, ICMC, GISTM, Equator Principles.",
        "Footprint figures are live formulas in the workbook, linked to OPEX and the financial model.",
        "Key assumptions (yellow in the workbook): grid factor, net evaporation, construction peak.",
        "Site climate, hydrology, ecology and communities are not yet known; sensitivities are provisional.",
        "Regenerate: make_cost_estimate.py, make_esia.py, make_register.py.",
    ], width=tb[2] - tb[0] - 4, size=1.65)

    base = "CIP-000-ES-001_es_impact_summary"
    sh.fig.savefig(os.path.join(OUTD, "pdf", base + ".pdf"))
    sh.fig.savefig(os.path.join(OUTD, "svg", base + ".svg"))
    sh.fig.savefig(os.path.join(OUTD, "png", base + ".png"), dpi=110)
    sh.close()
    print("wrote", base, "| dxf segments", len(segs))


if __name__ == "__main__":
    main()
