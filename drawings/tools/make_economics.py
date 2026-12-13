# -*- coding: utf-8 -*-
"""
Drawing CIP-000-EC-001 - Project economics: CAPEX, OPEX and financial model (NPV / IRR) on an A1 sheet in the drawing-set style.

Reads cost/capex_check.json (written by cost/make_cost_estimate.py and reconciled with the Excel workbook) and the input
assumptions in cost/finance.py and cost/opex.py, so the sheet always shows the same numbers as
CIP_Au_Cu_Capital_Cost_Estimate.xlsx. Run with FreeCAD's python (matplotlib):
    /Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_economics.py
"""
import os
import sys
import ast
import json

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from drawing_common import Sheet, pt, INK, GREY, ACCENT, LW_THIN, LW_MED, LW_THICK  # noqa: E402
from matplotlib.patches import Rectangle, FancyBboxPatch  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["text.parse_math"] = False      # "US$ ... US$" must not be read as mathtext

ROOT = os.path.dirname(os.path.dirname(HERE))
OUTD = os.path.join(ROOT, "drawings")
CHK = json.load(open(os.path.join(ROOT, "cost", "capex_check.json")))
FIN = CHK["finance"]
OPX = CHK["opex"]


def literal(path, name):
    tree = ast.parse(open(path).read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


FI = {it[0]: it[2] for it in literal(os.path.join(ROOT, "cost", "finance.py"), "FIN_INPUTS") if it[0] != "sec"}
OI = {it[0]: it[2] for it in literal(os.path.join(ROOT, "cost", "opex.py"), "OPEX_INPUTS") if it[0] != "sec"}
WBS = literal(os.path.join(ROOT, "cost", "pricing.py"), "WBS")

GREEN, RED, BLUE, GOLD = "#2e7d32", "#c62828", "#1f4e79", "#b8860b"
M = 1e6


def table(ax, x, y, widths, header, rows, size=1.9, rh=4.4, bold_last=False, aligns=None, title=None, zebra=True):
    """simple bordered table; y = top edge. aligns: list of 'l'/'r' per column"""
    tw = sum(widths)
    aligns = aligns or (["l"] + ["r"] * (len(widths) - 1))
    if title:
        ax.text(x, y + 2.0, title, fontsize=pt(2.8), fontweight="bold", va="bottom", color=INK, zorder=22)
    yy = y
    if header:
        ax.add_patch(Rectangle((x, yy - rh), tw, rh, fc="#1f4e79", ec=INK, lw=LW_THIN, zorder=20))
        cx = x
        for h, w, al in zip(header, widths, aligns):
            ax.text(cx + (1.2 if al == "l" else w - 1.2), yy - rh / 2, h, fontsize=pt(size), color="white", fontweight="bold",
                    va="center", ha="left" if al == "l" else "right", zorder=22)
            cx += w
        yy -= rh
    for i, r in enumerate(rows):
        last = bold_last and i == len(rows) - 1
        fc = "#dde8f3" if last else ("#f4f6f9" if (zebra and i % 2) else "white")
        ax.add_patch(Rectangle((x, yy - rh), tw, rh, fc=fc, ec="#9aa5b1", lw=LW_THIN * 0.8, zorder=20))
        cx = x
        for v, w, al in zip(r, widths, aligns):
            ax.text(cx + (1.2 if al == "l" else w - 1.2), yy - rh / 2, v, fontsize=pt(size), va="center", ha="left" if al == "l" else "right",
                    fontweight="bold" if last else "normal", zorder=22, color=INK)
            cx += w
        yy -= rh
    ax.add_patch(Rectangle((x, yy), tw, y - yy, fill=False, ec=INK, lw=LW_MED, zorder=21))
    return yy


def tile(ax, x, y, w, h, label, value, sub, col):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=2.5", fc="white", ec=col, lw=LW_THICK * 1.2, zorder=20))
    ax.add_patch(Rectangle((x, y + h - 8), w, 8, fc=col, ec="none", zorder=20.5))
    ax.text(x + w / 2, y + h - 4, label, ha="center", va="center", fontsize=pt(2.4), color="white", fontweight="bold", zorder=22)
    ax.text(x + w / 2, y + (h - 8) * 0.58, value, ha="center", va="center", fontsize=pt(7.0), color=col, fontweight="bold", zorder=22)
    ax.text(x + w / 2, y + 3.2, sub, ha="center", va="center", fontsize=pt(1.9), color=GREY, zorder=22)


def chart_axes(sh, x0, y0, w, h):
    a = sh.fig.add_axes([x0 / sh.w, y0 / sh.h, w / sh.w, h / sh.h])
    for s_ in ("top", "right"):
        a.spines[s_].set_visible(False)
    a.tick_params(labelsize=pt(2.0), length=2)
    return a


def main():
    sh = Sheet("A1")
    sh.title_block("PROJECT ECONOMICS & FINANCIAL MODEL", "CAPEX, OPEX, after-tax NPV / IRR, payback and sensitivities (concept stage)",
                   "CIP-000-EC-001", "-", "1 of 1", discipline="ECONOMICS")
    ax = sh.ax
    ax.text(30, 578, "PROJECT ECONOMICS - BASE CASE", fontsize=pt(5.0), fontweight="bold", color=BLUE, va="top")
    ax.text(30, 569.5, "Unlevered, 100 % equity, real US$ Q4-2026. Source: CIP_Au_Cu_Capital_Cost_Estimate.xlsx (sheets Financial Model, "
                       "Sensitivity, CAPEX Summary, OPEX Summary) - all figures reconciled with the workbook.", fontsize=pt(2.2), color=GREY, va="top")

    # ---------------------------------------------------------------- KPI tiles
    tiles = [
        ("AFTER-TAX NPV (8 %)", "US$ %.0f M" % (FIN["npv"] / M), "real, discounted to start of construction", GREEN),
        ("AFTER-TAX IRR", "%.1f %%" % (FIN["irr"] * 100), "pre-tax %.1f %%" % (FIN["irr_pre"] * 100), GREEN),
        ("PAYBACK", "%.1f yr" % FIN["payback"], "from first production", BLUE),
        ("INITIAL CAPITAL", "US$ %.0f M" % (FIN["capex_init"] / M), "CAPEX %.0f M + pre-strip %.0f M" % (CHK["total"] / M, FI["pre"] / M), RED),
        ("OPERATING COST", "US$ %.1f/t" % OPX["per_t"], "plant & site, %d employees" % OPX["headcount"], RED),
        ("AISC (net of Cu)", "US$ %.0f/oz" % FIN["aisc"], "per oz payable gold", GOLD),
    ]
    tw, gap = 128.0, 4.6
    for i, (lab, val, sub, col) in enumerate(tiles):
        tile(ax, 30 + i * (tw + gap), 527, tw, 33, lab, val, sub, col)

    # ---------------------------------------------------------------- annual cash flow chart
    years = ["C1", "C2"] + ["Y%d" % k for k in range(1, 14)]
    fcf = [v / M for v in FIN["annual"]["fcf"]]
    cum, run = [], 0.0
    for v in fcf:
        run += v
        cum.append(run)
    ax.text(30, 517, "ANNUAL AFTER-TAX FREE CASH FLOW (US$ M)", fontsize=pt(2.8), fontweight="bold", va="bottom")
    a1 = chart_axes(sh, 48, 318, 372, 190)
    cols = [RED if v < 0 else GREEN for v in fcf]
    a1.bar(range(len(fcf)), fcf, color=cols, width=0.66, zorder=3)
    a1.axhline(0, color=INK, lw=0.6)
    a1.set_xticks(range(len(years)))
    a1.set_xticklabels(years)
    a1.yaxis.set_major_formatter(FuncFormatter(lambda v, p: "%.0f" % v))
    a1.grid(axis="y", color="#dddddd", lw=0.5, zorder=0)
    for k, v in enumerate(fcf):
        a1.text(k, v + (6 if v >= 0 else -6), "%.0f" % v, ha="center", va="bottom" if v >= 0 else "top", fontsize=pt(1.6), color=INK)
    a2 = a1.twinx()
    a2.plot(range(len(cum)), cum, color=BLUE, lw=1.6, marker="o", ms=2.5, zorder=4)
    a2.axhline(0, color=BLUE, lw=0.4, ls=":")
    a2.tick_params(labelsize=pt(2.0), length=2, colors=BLUE)
    a2.spines["top"].set_visible(False)
    a2.set_ylabel("cumulative (US$ M)", fontsize=pt(2.0), color=BLUE)
    a1.set_ylabel("annual (US$ M)", fontsize=pt(2.0))
    lo = min(min(fcf), min(cum)) * 1.15
    hi = max(max(fcf), max(cum)) * 1.1
    a1.set_ylim(lo, hi)
    a2.set_ylim(lo, hi)
    pb = FIN["payback"]
    a2.axvline(1.5 + pb, color=GREY, lw=0.8, ls="--")       # Y1 bar starts at index 1.5
    a2.text(1.5 + pb, hi * 0.92, "  payback %.1f yr" % pb, fontsize=pt(1.9), color=GREY, va="top")
    c1s = CHK["schedule"]["split"][0]
    ax.text(48, 309, "Construction C1-C2 (initial capital %.0f/%.0f %% from the schedule S-curve, CIP-000-PS-001), production Y1-Y12 "
                     "(Y1 at %d %% throughput), closure Y13. Bars: annual after-tax FCF; line: cumulative." % (
                         c1s * 100, 100 - c1s * 100, FI["ramp"] * 100),
            fontsize=pt(1.8), color=GREY, va="top")

    # ---------------------------------------------------------------- tornado
    sens = FIN["sens"]
    base = sens["None|0"][0] / M
    VARS = [("Head grade (Au & Cu)", "fG"), ("Gold price", "fAu"), ("Capital cost", "fCap"), ("Copper price", "fCu"), ("Operating cost", "fOp")]
    ax.text(455, 517, "AFTER-TAX NPV SENSITIVITY (US$ M, +/-20 %)", fontsize=pt(2.8), fontweight="bold", va="bottom")
    a3 = chart_axes(sh, 540, 400, 270, 108)
    for j, (nm, key) in enumerate(VARS):
        lo_v, hi_v = sens["%s|0" % key][0] / M, sens["%s|3" % key][0] / M
        yj = len(VARS) - 1 - j
        for v, lab in ((lo_v, "-20 %"), (hi_v, "+20 %")):
            col = GREEN if v >= base else RED
            a3.barh(yj, v - base, left=base, color=col, height=0.6, zorder=3)
            a3.text(v + (4 if v >= base else -4), yj, "%.0f" % v, va="center", ha="left" if v >= base else "right", fontsize=pt(1.8))
    a3.axvline(base, color=INK, lw=0.8)
    a3.axvline(0, color=RED, lw=0.6, ls=":")
    a3.set_yticks(range(len(VARS)))
    a3.set_yticklabels([v[0] for v in VARS][::-1])
    a3.set_xlim(min(-20, min(sens[k][0] / M for k in sens) - 40), max(sens[k][0] / M for k in sens) + 40)
    a3.grid(axis="x", color="#dddddd", lw=0.5, zorder=0)
    a3.text(base, len(VARS) - 0.35, "base %.0f" % base, ha="center", fontsize=pt(1.9), fontweight="bold")
    a3.tick_params(axis="y", length=0)
    # sensitivity table (NPV + IRR)
    rows = []
    for nm, key in VARS:
        r = [nm]
        for k in range(4):
            n, i = sens["%s|%d" % (key, k)]
            r.append("%.0f / %.1f%%" % (n / M, i * 100))
            if k == 1:
                r.append("%.0f / %.1f%%" % (base, sens["None|0"][1] * 100))
        rows.append(r)
    table(ax, 455, 388, [62, 38, 38, 38, 38, 38], ["NPV (US$ M) / IRR", "-20 %", "-10 %", "Base", "+10 %", "+20 %"], rows, size=1.75, rh=4.2)
    be_au = FI["pAu"] * (1 - 0.1 * base / (base - sens["fAu|1"][0] / M))
    be_cu = FI["pCu"] * (1 - 0.1 * base / (base - sens["fCu|1"][0] / M))
    ax.text(455, 359, "Approx. break-even (NPV = 0, linear): gold US$ %s/oz, copper US$ %s/t (other price at base)." % (
        format(int(round(be_au, -1)), ","), format(int(round(be_cu, -1)), ",")), fontsize=pt(2.0), color=INK, va="top")
    ax.text(455, 353, "Each case recomputes the full after-tax cash flow (royalty, depreciation, loss carry-forward, tax).",
            fontsize=pt(1.8), color=GREY, va="top")

    # ---------------------------------------------------------------- key results table
    kr = [
        ("After-tax NPV @ 8 % real", "US$ %.1f M" % (FIN["npv"] / M)),
        ("After-tax IRR", "%.1f %%" % (FIN["irr"] * 100)),
        ("Payback from first production", "%.1f years" % FIN["payback"]),
        ("Pre-tax NPV @ 8 % / IRR", "US$ %.0f M / %.1f %%" % (FIN["npv_pre"] / M, FIN["irr_pre"] * 100)),
        ("After-tax NPV @ 5 % / 10 %", "US$ %.0f M / %.0f M" % (FIN["npv5"] / M, FIN["npv10"] / M)),
        ("Initial capital incl. pre-strip", "US$ %.1f M" % (FIN["capex_init"] / M)),
        ("Life of mine (production)", "12 years, %.1f Mt milled" % (sum(FIN["annual"]["ore"]) / 1e6)),
        ("LOM payable gold", "%.0f koz" % FIN["lom_au"]),
        ("LOM payable copper", "%s t" % format(int(round(FIN["lom_cu"], -2)), ",")),
        ("LOM net smelter return", "US$ %.0f M" % (FIN["lom_nsr"] / M)),
        ("LOM EBITDA", "US$ %.0f M" % (FIN["lom_ebitda"] / M)),
        ("LOM income tax", "US$ %.0f M" % (FIN["lom_tax"] / M)),
        ("LOM after-tax free cash flow (undiscounted)", "US$ %.0f M" % (sum(FIN["annual"]["fcf"]) / M)),
        ("AISC per oz Au, net of Cu credits", "US$ %.0f /oz" % FIN["aisc"]),
    ]
    table(ax, 30, 284, [122, 76], ["Key results (base case)", ""], kr, size=2.25, rh=7.0, aligns=["l", "r"],
          title="FINANCIAL MODEL RESULTS")

    # ---------------------------------------------------------------- CAPEX table
    cap_rows = []
    for w, name in WBS:
        v = CHK["directs_by_wbs"][w] / M
        cap_rows.append((w, name[:52], "%.1f" % v))
    cap_rows += [("", "Total direct cost", "%.1f" % (CHK["total_direct"] / M)), ("", "Indirects", "%.1f" % (CHK["indirects"] / M)),
                 ("", "Owner's costs", "%.1f" % (CHK["owners"] / M)), ("", "Contingency (25 %)", "%.1f" % (CHK["contingency"] / M)),
                 ("", "TOTAL CAPITAL COST (AACE Class 5)", "%.1f" % (CHK["total"] / M))]
    table(ax, 243, 284, [14, 102, 24], ["WBS", "Capital cost", "US$ M"], cap_rows, size=2.0, rh=6.4, aligns=["l", "l", "r"], bold_last=True,
          title="CAPEX (-30 % / +50 %)")

    # ---------------------------------------------------------------- OPEX table
    op_rows = [(k[:46], "%.2f" % (v / M), "%.0f %%" % (100.0 * v / OPX["total"])) for k, v in OPX["elements"].items()]
    op_rows.append(("TOTAL (US$/t milled = US$ M/a)", "%.2f" % OPX["per_t"], "100 %"))
    table(ax, 396, 284, [74, 22, 18], ["Operating cost element", "US$/t", "share"], op_rows, size=2.0, rh=6.4, bold_last=True,
          title="OPEX (+/-30 %)")
    ax.text(396, 195, "Power %s MWh/a (%.1f MW avg); variable cost ~US$ %.1f/t;" % (format(OPX["mwh"], ","), OPX["avg_mw"],
                                                                                    sum(v for k, v in OPX["elements"].items() if k in (
                                                                                        "Power", "Grinding media & wear parts", "Reagents",
                                                                                        "Fuels & other consumables",
                                                                                        "Tailings storage & environmental management")) / 1e6),
            fontsize=pt(1.7), color=GREY, va="top")
    ax.text(396, 190, "excludes mining, product transport, TC/RC, royalties (these are in the financial model).", fontsize=pt(1.7), color=GREY,
            va="top")

    # ---------------------------------------------------------------- assumptions
    fracB, fracC = OI["fracB"], OI["fracC"]
    ass = [
        ("Gold / copper price", "US$ %s/oz, US$ %s/t" % (format(FI["pAu"], ","), format(FI["pCu"], ","))),
        ("Ore mix, modes A / B / C", "%.0f / %.0f / %.0f %%" % ((1 - fracB - fracC) * 100, fracB * 100, fracC * 100)),
        ("Au grade A / B / C", "%.1f / %.1f / %.1f g/t" % (FI["auA"], FI["auB"], FI["auC"])),
        ("Total Cu grade A / B / C", "%.2f / %.2f / %.2f %%" % ((FI["csA"] + FI["coA"]) * 100, (FI["csB"] + FI["coB"]) * 100,
                                                               (FI["csC"] + FI["coC"]) * 100)),
        ("Au recovery dore / to Cu conc", "%.0f %% / %.0f %%" % (FI["rAuD"] * 100, FI["rAuC"] * 100)),
        ("Cu recovery sulphide / oxide", "%.0f %% / %.0f %% flot. + SX-EW" % (FI["rCuS"] * 100, FI["rCuO"] * 100)),
        ("Contract mining", "US$ %.2f/t moved, strip %.1f" % (FI["mineC"], FI["strip"])),
        ("TC / RC / conc transport", "US$ %d/dmt, %d c/lb, US$ %d/wmt" % (FI["tc"], FI["rc"] * 100, FI["trC"])),
        ("Royalty / income tax", "%.0f %% NSR / %.0f %%" % (FI["roy"] * 100, FI["tax"] * 100)),
        ("Discount rate", "%.0f %% real" % (FI["disc"] * 100)),
        ("Sustaining / TSF raises", "%.1f %% capex p.a.; US$ %.0f M Y4, Y8" % (FI["sus"] * 100, FI["tsfR"] / M)),
        ("Closure (Y13, CL-001) / pre-strip", "US$ %.1f M / US$ %.0f M" % (CHK["closure"]["total"] / M, FI["pre"] / M)),
    ]
    table(ax, 524, 284, [50, 74], ["Key assumption", "Value"], ass, size=1.9, rh=6.4, aligns=["l", "l"], title="KEY ASSUMPTIONS")
    sh.notes(655, 284, [
        "Concept stage: CAPEX AACE Class 5 (-30/+50 %), OPEX +/-30 %.",
        "Grades, prices, ore mix, mining & fiscal terms are assumptions.",
        "No resource model yet - replace inputs in the workbook.",
        "Contract open-pit mining is costed (pit outside plant scope).",
        "Unlevered, real terms, end-of-year discounting.",
        "Regenerate with cost/make_cost_estimate.py, then",
        "make_economics.py and make_register.py (drawings/tools).",
    ], size=1.75)
    base_p = os.path.join(OUTD, "pdf", "CIP-000-EC-001_project_economics")
    sh.fig.savefig(base_p + ".pdf")
    sh.fig.savefig(os.path.join(OUTD, "svg", "CIP-000-EC-001_project_economics.svg"))
    sh.fig.savefig(os.path.join(OUTD, "png", "CIP-000-EC-001_project_economics.png"), dpi=110)
    sh.close()
    print("wrote CIP-000-EC-001_project_economics")


if __name__ == "__main__":
    main()
