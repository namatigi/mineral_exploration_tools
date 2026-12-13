# -*- coding: utf-8 -*-
"""
Drawing CIP-000-RR-001 - Project risk register summary on an A1 sheet: inherent and residual heat maps, top risks with
mitigations and owners, quantified exposure and Monte Carlo QRA vs the capital contingency, risks by category.

Reads cost/risks.py (data) and cost/capex_check.json (results reconciled with the Excel workbook).
Run with FreeCAD's python:  /Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_risks.py
"""
import os
import sys
import json

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "cost"))
from drawing_common import Sheet, pt, INK, GREY, ACCENT, LW_THIN, LW_MED, LW_THICK  # noqa: E402
import risks as R  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

plt.rcParams["text.parse_math"] = False
OUTD = os.path.join(ROOT, "drawings")
CHK = json.load(open(os.path.join(ROOT, "cost", "capex_check.json")))
RK = CHK["risks"]
COL = {"Low": "#c6efce", "Medium": "#ffeb9c", "High": "#f8cbad", "Extreme": "#ff7c80"}
DCOL = {"Low": "#2e7d32", "Medium": "#b8860b", "High": "#d9822b", "Extreme": "#c62828"}


def heat(ax, x0, y0, cell, rows, lkey, ckey, title):
    ax.text(x0, y0 + 5 * cell + 9, title, fontsize=pt(2.6), fontweight="bold", va="bottom")
    for li in range(1, 6):
        for ci in range(1, 6):
            x = x0 + (ci - 1) * cell
            y = y0 + (li - 1) * cell
            ids = [r["id"] for r in rows if r[lkey] == li and r[ckey] == ci]
            ax.add_patch(Rectangle((x, y), cell, cell, fc=COL[R.rating(li * ci)], ec="white", lw=LW_MED, zorder=5))
            if ids:
                ax.text(x + cell / 2, y + cell - 2.3, "%d" % len(ids), ha="center", va="center", fontsize=pt(2.8), fontweight="bold", zorder=6)
                lines = [", ".join(ids[k:k + 2]) for k in range(0, len(ids), 2)]
                ax.text(x + cell / 2, y + cell - 5.2, "\n".join(lines[:4]) + ("\n..." if len(lines) > 4 else ""), ha="center", va="top",
                        fontsize=pt(1.12), zorder=6, linespacing=1.05)
    for i in range(1, 6):
        ax.text(x0 - 2, y0 + (i - 0.5) * cell, "%d %s" % (i, R.LIKELIHOOD[i - 1][1]), ha="right", va="center", fontsize=pt(1.6))
        ax.text(x0 + (i - 0.5) * cell, y0 - 2, "%d\n%s" % (i, R.CONSEQUENCE[i - 1][1]), ha="center", va="top", fontsize=pt(1.55))
    ax.text(x0 - 2, y0 + 5 * cell + 2.5, "LIKELIHOOD", ha="right", fontsize=pt(1.7), fontweight="bold")
    ax.text(x0 + 2.5 * cell, y0 - 10.5, "CONSEQUENCE", ha="center", va="top", fontsize=pt(1.7), fontweight="bold")
    ax.add_patch(Rectangle((x0, y0), 5 * cell, 5 * cell, fill=False, ec=INK, lw=LW_MED, zorder=7))


def main():
    rows = RK["rows"]
    by = {r[0]: r for r in R.RISKS}
    sh = Sheet("A1")
    sh.title_block("PROJECT RISK REGISTER - SUMMARY", "Heat maps, top risks & mitigations, quantified exposure and Monte Carlo QRA vs contingency",
                   "CIP-000-RR-001", "-", "1 of 1", discipline="PROJECT CONTROLS")
    ax = sh.ax
    ax.text(30, 580, "PROJECT RISK REGISTER", fontsize=pt(5.0), fontweight="bold", color=ACCENT, va="top")
    ni, nr = RK["n_inh"], RK["n_res"]
    ax.text(30, 571.5, "%d risks in 12 categories, scored 5 x 5 (likelihood x consequence) before and after mitigation.  Inherent: %d extreme, "
                       "%d high, %d medium.  Residual: %d extreme, %d high, %d medium, %d low.  Full register with owners and actions: workbook "
                       "sheet 'Risk Register'." % (len(rows), ni["Extreme"], ni["High"], ni["Medium"], nr["Extreme"], nr["High"], nr["Medium"],
                                                   nr["Low"]), fontsize=pt(2.2), color=GREY, va="top")
    cell = 19.0
    heat(ax, 62, 448, cell, rows, "L", "C", "INHERENT RISK (before mitigation)")
    heat(ax, 205, 448, cell, rows, "rL", "rC", "RESIDUAL RISK (after mitigation)")
    lx = 62
    for k, lab in enumerate(("Low", "Medium", "High", "Extreme")):
        ax.add_patch(Rectangle((lx + k * 36, 418), 6, 4, fc=COL[lab], ec=INK, lw=LW_THIN))
        ax.text(lx + k * 36 + 8, 420, "%s (score %s)" % (lab, {"Low": "1-4", "Medium": "5-9", "High": "10-15", "Extreme": "16-25"}[lab]),
                fontsize=pt(1.7), va="center")

    # ------------------------------------------------------------ QRA panel
    mc = RK["mc"]
    cont = CHK["contingency"] / 1e6
    costs = sorted(mc["hist"])
    delays = sorted(mc["hist_delay"])
    ax.text(345, 548, "QUANTITATIVE RISK ANALYSIS (Monte Carlo, %s iterations)" % format(mc["n"], ","), fontsize=pt(2.6), fontweight="bold",
            va="bottom")
    a1 = sh.fig.add_axes([350 / sh.w, 442 / sh.h, 225 / sh.w, 98 / sh.h])
    a1.plot(costs, [100.0 * (i + 1) / len(costs) for i in range(len(costs))], color=ACCENT, lw=1.8)
    a1.axvline(cont, color="#c62828", lw=1.2, ls="--")
    a1.text(cont, 8, " contingency\n US$ %.0f M" % cont, color="#c62828", fontsize=pt(1.8), va="bottom")
    for p, ls in (("50", ":"), ("80", "-."), ("90", ":")):
        v = mc["cost"][p]
        a1.axvline(v, color=GREY, lw=0.8, ls=ls)
        a1.text(v, 102, "P%s %.0f" % (p, v), fontsize=pt(1.7), ha="center", va="bottom", color=INK)
    a1.set_xlabel("risk cost incl. delay cost (US$ M)", fontsize=pt(1.9))
    a1.set_ylabel("cumulative probability (%)", fontsize=pt(1.9))
    a1.set_ylim(0, 112)
    a1.set_xlim(0, max(cont * 1.1, costs[-1]))
    a1.tick_params(labelsize=pt(1.8), length=2)
    a1.grid(color="#e0e0e0", lw=0.4)
    for s_ in ("top", "right"):
        a1.spines[s_].set_visible(False)
    a2 = sh.fig.add_axes([610 / sh.w, 442 / sh.h, 205 / sh.w, 98 / sh.h])
    a2.plot(delays, [100.0 * (i + 1) / len(delays) for i in range(len(delays))], color="#d9822b", lw=1.8)
    for p, ls in (("50", ":"), ("80", "-."), ("90", ":")):
        v = mc["delay"][p]
        a2.axvline(v, color=GREY, lw=0.8, ls=ls)
        a2.text(v, 102, "P%s %.1f" % (p, v), fontsize=pt(1.7), ha="center", va="bottom")
    a2.set_xlabel("delay to first gold (months)", fontsize=pt(1.9))
    a2.set_ylim(0, 112)
    a2.tick_params(labelsize=pt(1.8), length=2)
    a2.grid(color="#e0e0e0", lw=0.4)
    for s_ in ("top", "right"):
        a2.spines[s_].set_visible(False)
    ax.text(350, 428, "Expected (P x mean) exposure: risk events US$ %.1f M + delay %.1f months x US$ %.1f M/month = US$ %.1f M.   "
                      "P80 risk cost US$ %.0f M = %.0f %% of the US$ %.0f M contingency; the balance covers estimate uncertainty (Class 5)." % (
                          RK["exp_cost"], RK["exp_delay"], R.DELAY_COST, RK["exp_cost"] + RK["exp_delay_cost"], mc["cost"]["80"],
                          100 * mc["cost"]["80"] / cont, cont), fontsize=pt(1.85), va="top")
    ax.text(350, 423, "QRA covers discrete execution risks with cost / delay ranges (residual probability, triangular impacts, additive delays). "
                      "First-gold delay P50 %.1f / P80 %.1f months (vs schedule Jan 2031)." % (mc["delay"]["50"], mc["delay"]["80"]),
            fontsize=pt(1.75), va="top", color=GREY)

    # ------------------------------------------------------------ top risks table
    sens = CHK["finance"]["sens"]
    npv0 = sens["None|0"][0]

    def npv_hit(link):
        return (sens["%s|%d" % (link[0], link[1])][0] - npv0) / 1e6

    top = sorted(rows, key=lambda r: (-r["s"], -r["rs"]))[:18]
    widths = [18, 168, 28, 19, 19, 292, 50, 19, 19, 62, 100]
    hdr = ["ID", "Risk", "Phase", "Inh. LxC", "Inh.", "Key mitigation / controls", "Owner", "Res. LxC", "Res.", "Exposure",
           "Next action"]
    x0, ytop, rh, fs = 30.0, 404.0, 10.2, 1.95
    ax.text(x0, ytop + 2, "TOP %d RISKS (ranked by inherent score; all %d in workbook sheet 'Risk Register')" % (len(top), len(rows)),
            fontsize=pt(2.8), fontweight="bold", va="bottom")
    tw = sum(widths)
    ax.add_patch(Rectangle((x0, ytop - 7), tw, 7, fc="#1f4e79", ec=INK, lw=LW_THIN, zorder=5))
    cx = x0
    for hname, w in zip(hdr, widths):
        ax.text(cx + 1.4, ytop - 3.5, hname, fontsize=pt(2.0), color="white", fontweight="bold", va="center", zorder=6)
        cx += w
    y = ytop - 7
    for k, r in enumerate(top):
        src = by[r["id"]]
        ax.add_patch(Rectangle((x0, y - rh), tw, rh, fc="#f6f7f9" if k % 2 else "white", ec="#b0b7c0", lw=LW_THIN * 0.8, zorder=5))
        parts = []
        if src[10]:
            parts.append("US$ %.1f M" % r["ecost"])
        if src[11]:
            parts.append("%.1f mo" % r["edelay"])
        if src[12]:
            parts.append("NPV %+.0f M" % npv_hit(src[12]))
        exp = " + ".join(parts) if parts else "qualitative"
        vals = [r["id"], src[1], src[3], "%dx%d=%d" % (r["L"], r["C"], r["s"]), r["rating"], src[6], src[7],
                "%dx%d=%d" % (r["rL"], r["rC"], r["rs"]), r["rrating"], exp, src[13]]
        cx = x0
        for j, (v, w) in enumerate(zip(vals, widths)):
            if j in (4, 8):
                ax.add_patch(Rectangle((cx + 0.7, y - rh + 1.4), w - 1.4, rh - 2.8, fc=COL[v], ec="none", zorder=5.5))
            txt = v
            lim = int((w - 2.4) / (0.56 * fs))
            if len(txt) > lim:
                cut = txt.rfind(" ", 0, lim)
                cut = cut if cut > 0 else lim
                second = txt[cut:].strip()
                if len(second) > lim:
                    second = second[:lim - 3] + "..."
                txt = txt[:cut] + "\n" + second
            ax.text(cx + 1.4, y - rh / 2, txt, fontsize=pt(fs), va="center", zorder=6, linespacing=1.1,
                    fontweight="bold" if j in (0, 4, 8) else "normal", color=DCOL[v] if j in (4, 8) else INK)
            cx += w
        y -= rh
    ax.add_patch(Rectangle((x0, y), tw, ytop - y, fill=False, ec=INK, lw=LW_MED, zorder=7))
    cx = x0
    for w in widths[:-1]:
        cx += w
        ax.plot([cx, cx], [y, ytop], color="#b0b7c0", lw=LW_THIN * 0.8, zorder=6)
    table_bottom = y
    band_top = table_bottom - 9

    # ------------------------------------------------------------ risks by category (residual rating)
    cats = list(R.CATEGORIES.values())
    ax.text(30, band_top, "RISKS BY CATEGORY (coloured by residual rating)", fontsize=pt(2.6), fontweight="bold", va="top")
    a3 = sh.fig.add_axes([92 / sh.w, 30 / sh.h, 190 / sh.w, (band_top - 42) / sh.h])
    left = [0] * len(cats)
    for lab in ("Low", "Medium", "High", "Extreme"):
        vals = [sum(1 for r in rows if R.CATEGORIES[r["id"][:3]] == c and r["rrating"] == lab) for c in cats]
        a3.barh(range(len(cats)), vals, left=left, height=0.7, color=COL[lab], edgecolor=GREY, lw=0.4, label=lab)
        left = [a_ + b_ for a_, b_ in zip(left, vals)]
    for i, tot in enumerate(left):
        a3.text(tot + 0.08, i, "%d" % tot, va="center", fontsize=pt(1.7))
    a3.set_yticks(range(len(cats)))
    a3.set_yticklabels(cats, fontsize=pt(1.8))
    a3.invert_yaxis()
    a3.set_xlim(0, max(left) + 1)
    a3.tick_params(labelsize=pt(1.7), length=2)
    a3.set_xlabel("number of risks", fontsize=pt(1.8))
    a3.legend(fontsize=pt(1.6), loc="lower right", frameon=False)
    for s_ in ("top", "right"):
        a3.spines[s_].set_visible(False)

    # ------------------------------------------------------------ NPV-linked risks
    links = sorted([(npv_hit(by[r["id"]][12]), r["id"], by[r["id"]][1]) for r in rows if by[r["id"]][12]])
    ax.text(335, band_top, "NPV-LINKED RISKS (impact on post-tax NPV8, US$ M)", fontsize=pt(2.6), fontweight="bold", va="top")
    a4 = sh.fig.add_axes([425 / sh.w, 52 / sh.h, 200 / sh.w, (band_top - 64) / sh.h])
    a4.barh(range(len(links)), [v for v, _, _ in links], height=0.6, color="#c62828", alpha=0.8)
    a4.set_yticks(range(len(links)))
    a4.set_yticklabels(["%s  %s" % (i, t[:40] + ("..." if len(t) > 40 else "")) for _, i, t in links], fontsize=pt(1.7))
    a4.invert_yaxis()
    for i, (v, _, _) in enumerate(links):
        a4.text(v - 2, i, "%.0f" % v, ha="right", va="center", fontsize=pt(1.7))
    a4.set_xlim(min(v for v, _, _ in links) * 1.22, 0)
    a4.axvline(0, color=INK, lw=0.8)
    a4.tick_params(labelsize=pt(1.7), length=2)
    a4.set_xlabel("change in NPV vs base US$ %.0f M" % (npv0 / 1e6), fontsize=pt(1.8))
    for s_ in ("top", "right"):
        a4.spines[s_].set_visible(False)
    a4.tick_params(axis="y", length=0, pad=3)
    ax.text(335, 40, "Each bar is the Sensitivity-sheet case that the risk describes (e.g. MKT-01 = gold price -20 %, GEO-01 = head grade "
                     "-10 %).\nThese act on value, not on capital, so they are reported against NPV and are not in the contingency QRA.",
            fontsize=pt(1.7), va="top", color=GREY, linespacing=1.3)

    # ------------------------------------------------------------ notes
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, band_top, [
        "Likelihood 1 rare (<5 %) .. 5 almost certain (>80 %).",
        "Consequence 1 insignificant (<US$ 1 M, <2 weeks) .. 5 catastrophic (>US$ 50 M, >6 months, fatality, licence loss).",
        "Score = L x C: low 1-4, medium 5-9, high 10-15, extreme 16-25. Residual = after the listed mitigation.",
        "Exposure = residual probability x mean triangular impact; delay valued at US$ %.1f M/month." % R.DELAY_COST,
        "Owners review monthly; re-baseline the register at PFS and DFS with the owner's team.",
        "QRA seed fixed; regenerate with make_cost_estimate.py, make_risks.py, make_register.py.",
    ], width=tb[2] - tb[0] - 4, size=1.8)
    base = "CIP-000-RR-001_risk_register"
    sh.fig.savefig(os.path.join(OUTD, "pdf", base + ".pdf"))
    sh.fig.savefig(os.path.join(OUTD, "svg", base + ".svg"))
    sh.fig.savefig(os.path.join(OUTD, "png", base + ".png"), dpi=110)
    sh.close()
    print("wrote", base)


if __name__ == "__main__":
    main()
