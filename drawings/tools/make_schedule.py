# -*- coding: utf-8 -*-
"""
Drawing CIP-000-PS-001 - Project execution schedule (Gantt, critical path, milestones, capital S-curve) on an A1 sheet.

Uses the activity network and CPM in cost/schedule.py and the reconciled results in cost/capex_check.json, so the
sheet always matches the 'Schedule' and 'Schedule Cashflow' sheets of CIP_Au_Cu_Capital_Cost_Estimate.xlsx.
Run with FreeCAD's python:  /Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_schedule.py
"""
import os
import sys
import json

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "cost"))
from drawing_common import Sheet, pt, INK, GREY, ACCENT, LW_THIN, LW_MED, LW_THICK  # noqa: E402
import schedule as S  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle, Polygon  # noqa: E402

plt.rcParams["text.parse_math"] = False
OUTD = os.path.join(ROOT, "drawings")
CHK = json.load(open(os.path.join(ROOT, "cost", "capex_check.json")))
SCH = CHK["schedule"]
RED, BLUE, GOLD, GREEN = "#c62828", "#2f6db5", "#b8860b", "#2e7d32"

# grid geometry (sheet mm)
X_ID, X_ACT, X_DUR, X_ST, X_FN, X_TF = 30, 41, 176, 190, 210, 230
GX0, GX1 = 244.0, 822.0
NM = S.HORIZON
MW = (GX1 - GX0) / NM
TOP, BOT = 548.0, 232.0


def mx(m):
    return GX0 + m * MW


def main():
    res = {k: tuple(v) for k, v in SCH["cpm"].items()}
    sh = Sheet("A1")
    sh.title_block("PROJECT EXECUTION SCHEDULE", "Studies, FID, EPCM, construction, commissioning & ramp-up - critical path and capital S-curve",
                   "CIP-000-PS-001", "-", "1 of 1", discipline="PROJECT CONTROLS")
    ax = sh.ax
    ax.text(30, 580, "PROJECT EXECUTION SCHEDULE - LEVEL 2", fontsize=pt(5.0), fontweight="bold", color=ACCENT, va="top")
    fid, fg, npm = SCH["fid"], SCH["first_gold"], SCH["nameplate"]
    d = S.month_date
    ax.text(30, 571.5, "Month 0 = %s.  FID %s  |  first gold %s (%d months after FID)  |  nameplate %s.  Critical path in red; grey line = "
                       "total float.  Logic and live dates: workbook sheet 'Schedule'." % (
                           d(0).strftime("%b %Y"), d(fid).strftime("%b %Y"), d(fg).strftime("%b %Y"), fg - fid, d(npm).strftime("%b %Y")),
            fontsize=pt(2.2), color=GREY, va="top")

    acts = S.ACTIVITIES
    rows = []
    for ph, name in S.PHASES:
        rows.append(("phase", ph, name))
        for a in acts:
            if a[0][0] == ph:
                rows.append(("act", a))
    rh = (TOP - BOT) / len(rows)

    # ------------------------------------------------------------ timeline header
    hy = TOP + 1
    ax.add_patch(Rectangle((GX0, hy), GX1 - GX0, 18, fc="#f2f2f2", ec=INK, lw=LW_THIN, zorder=5))
    for yr in range(S.START.year, S.START.year + NM // 12 + 1):
        m0 = (yr - S.START.year) * 12
        if m0 >= NM:
            break
        m1 = min(NM, m0 + 12)
        ax.add_patch(Rectangle((mx(m0), hy + 12), mx(m1) - mx(m0), 6, fc="#1f4e79", ec="white", lw=LW_THIN, zorder=6))
        ax.text((mx(m0) + mx(m1)) / 2, hy + 15, str(yr), ha="center", va="center", fontsize=pt(2.4), color="white", fontweight="bold", zorder=7)
        for q in range(4):
            qm0 = m0 + q * 3
            if qm0 >= NM:
                break
            ax.add_patch(Rectangle((mx(qm0), hy + 6), 3 * MW, 6, fc="#dde8f3", ec="white", lw=LW_THIN, zorder=6))
            ax.text(mx(qm0) + 1.5 * MW, hy + 9, "Q%d" % (q + 1), ha="center", va="center", fontsize=pt(1.7), zorder=7)
    # financial model year band
    bands = [(0, fg - 24, "pre-FID studies & approvals", "#eeeeee"), (fg - 24, fg - 12, "C1", "#fde9d9"), (fg - 12, fg, "C2", "#fbd4b4"),
             (fg, min(NM, fg + 12), "Y1 (85 %)", "#d8ead3")]
    for b0, b1, lab, col in bands:
        b0, b1 = max(0, b0), min(NM, b1)
        if b1 <= b0:
            continue
        ax.add_patch(Rectangle((mx(b0), hy), mx(b1) - mx(b0), 6, fc=col, ec="white", lw=LW_THIN, zorder=6))
        ax.text((mx(b0) + mx(b1)) / 2, hy + 3, lab, ha="center", va="center", fontsize=pt(1.6), zorder=7)
    ax.text(GX0 - 2, hy + 3, "financial model year", ha="right", va="center", fontsize=pt(1.6), color=GREY)
    # table header
    for x, lab, al in ((X_ID, "ID", "left"), (X_ACT, "ACTIVITY", "left"), (X_DUR + 9, "DUR", "right"), (X_ST, "START", "left"),
                       (X_FN, "FINISH", "left"), (X_TF + 10, "FLOAT", "right")):
        ax.text(x, hy + 9, lab, fontsize=pt(1.9), fontweight="bold", ha=al, va="center")
    ax.plot([28, GX1], [TOP, TOP], color=INK, lw=LW_MED)

    # month grid
    for m in range(0, NM + 1):
        ax.plot([mx(m), mx(m)], [BOT, TOP], color="#e6e6e6" if m % 3 else "#c8c8c8", lw=LW_THIN * (0.6 if m % 3 else 0.9), zorder=1)
    for m in range(0, NM + 1, 12):
        ax.plot([mx(m), mx(m)], [BOT, TOP], color="#9a9a9a", lw=LW_THIN * 1.2, zorder=1)

    # ------------------------------------------------------------ rows
    y = TOP
    for i, r in enumerate(rows):
        yc = y - rh / 2
        if r[0] == "phase":
            ax.add_patch(Rectangle((28, y - rh), GX1 - 28, rh, fc="#e7e6e6", ec="none", zorder=0.5))
            ax.text(X_ID, yc, r[2], fontsize=pt(2.1), fontweight="bold", va="center", color=ACCENT, zorder=8)
            members = [a for a in acts if a[0][0] == r[1]]
            s0 = min(res[a[0]][0] for a in members)
            s1 = max(res[a[0]][1] for a in members)
            ax.add_patch(Rectangle((mx(s0), yc - rh * 0.12), mx(s1) - mx(s0), rh * 0.24, fc=INK, ec=INK, zorder=8))
            for xx in (mx(s0), mx(s1)):
                ax.add_patch(Polygon([(xx - 1.2, yc + rh * 0.12), (xx + 1.2, yc + rh * 0.12), (xx, yc - rh * 0.32)], closed=True, fc=INK,
                                     ec=INK, zorder=8))
        else:
            a = r[1]
            es, ef, ls, lf, tf = res[a[0]]
            crit = tf == 0
            if i % 2 == 0:
                ax.add_patch(Rectangle((28, y - rh), GX1 - 28, rh, fc="#fafafa", ec="none", zorder=0.4))
            col = RED if crit else BLUE
            ax.text(X_ID, yc, a[0], fontsize=pt(1.8), va="center", color=col if crit else INK, fontweight="bold" if crit else "normal", zorder=8)
            ax.text(X_ACT, yc, a[1][:72], fontsize=pt(1.8), va="center", zorder=8, fontweight="bold" if a[6] == "M" else "normal")
            dur = ef - es
            ax.text(X_DUR + 9, yc, "%d" % dur if a[6] != "M" else "-", fontsize=pt(1.8), va="center", ha="right", zorder=8)
            ax.text(X_ST, yc, d(es).strftime("%b %y"), fontsize=pt(1.8), va="center", zorder=8)
            ax.text(X_FN, yc, d(ef).strftime("%b %y") if a[6] != "M" else "", fontsize=pt(1.8), va="center", zorder=8)
            ax.text(X_TF + 10, yc, "%d" % tf, fontsize=pt(1.8), va="center", ha="right", zorder=8, color=col if crit else INK)
            if a[6] == "M":
                s_ = rh * 0.36
                xx = mx(es)
                ax.add_patch(Polygon([(xx, yc + s_), (xx + s_, yc), (xx, yc - s_), (xx - s_, yc)], closed=True, fc=RED if crit else INK,
                                     ec=INK, lw=LW_THIN, zorder=9))
                ax.text(xx + s_ + 1.2, yc, d(es).strftime("%b %Y"), fontsize=pt(1.7), va="center", fontweight="bold", zorder=9)
            else:
                if a[6] == "L":
                    ax.add_patch(Rectangle((mx(es), yc - rh * 0.18), mx(ef) - mx(es), rh * 0.36, fc="white", ec=GREY, lw=LW_MED,
                                           hatch="////", zorder=8))
                else:
                    ax.add_patch(Rectangle((mx(es), yc - rh * 0.26), mx(ef) - mx(es), rh * 0.52, fc=col, ec=INK, lw=LW_THIN * 0.7, zorder=8))
                if tf > 0:
                    ax.plot([mx(ef), mx(lf)], [yc, yc], color="#8a8a8a", lw=LW_MED, zorder=7)
                    ax.plot([mx(lf), mx(lf)], [yc - rh * 0.18, yc + rh * 0.18], color="#8a8a8a", lw=LW_MED, zorder=7)
        y -= rh
    ax.plot([28, GX1], [BOT, BOT], color=INK, lw=LW_MED)
    ax.add_patch(Rectangle((28, BOT), GX1 - 28, TOP - BOT, fill=False, ec=INK, lw=LW_MED, zorder=10))
    for xx in (X_ACT - 1.5, X_DUR - 2, X_ST - 1.5, X_FN - 1.5, X_TF - 1, GX0):
        ax.plot([xx, xx], [BOT, TOP + 19], color="#b0b0b0", lw=LW_THIN, zorder=2)
    # key date lines
    for m, lab, col in ((fid, "FID", INK), (fg, "FIRST GOLD", GOLD), (npm, "NAMEPLATE", GREEN)):
        ax.plot([mx(m), mx(m)], [BOT - 2, TOP], color=col, lw=LW_THICK, ls=(0, (5, 2)), zorder=11)
        ax.text(mx(m), BOT - 2.5, lab, ha="center", va="top", fontsize=pt(1.9), fontweight="bold", color=col, zorder=11)

    # ------------------------------------------------------------ S-curve aligned with the Gantt
    prof = [v / 1e6 for v in SCH["profile"]]
    cum, run = [], 0.0
    for v in prof:
        run += v
        cum.append(run)
    tot = cum[-1]
    a1 = sh.fig.add_axes([GX0 / sh.w, 112 / sh.h, (GX1 - GX0) / sh.w, 100 / sh.h])
    a1.bar([m + 0.5 for m in range(NM)], prof, width=0.8, color="#9ec5e8", edgecolor="#2f6db5", lw=0.3, zorder=3)
    a1.set_xlim(0, NM)
    a1.set_ylabel("monthly capital (US$ M)", fontsize=pt(1.9))
    a1.tick_params(labelsize=pt(1.8), length=2)
    a1.set_xticks(range(0, NM + 1, 6))
    a1.set_xticklabels([d(m).strftime("%b %y") for m in range(0, NM + 1, 6)])
    a1.spines["top"].set_visible(False)
    a1.grid(axis="y", color="#e0e0e0", lw=0.4)
    a2 = a1.twinx()
    a2.plot([m + 1 for m in range(NM)], [c / tot * 100 for c in cum], color=RED, lw=1.6, zorder=4)
    a2.set_ylim(0, 105)
    a2.text(0.01, 0.60, "Red line (right axis): cumulative %% of total capital US$ %.0f M" % tot, transform=a2.transAxes, fontsize=pt(1.8),
            va="top", color=RED)
    a2.tick_params(labelsize=pt(1.8), length=2, colors=RED)
    a2.spines["top"].set_visible(False)
    for m, col in ((fid, INK), (fg, GOLD), (npm, GREEN)):
        a1.axvline(m, color=col, lw=0.8, ls="--")
    c1, c2, y1 = SCH["split"]
    a1.text(0.01, 0.93, "CAPITAL SPEND S-CURVE (schedule-derived)", transform=a1.transAxes, fontsize=pt(2.3), fontweight="bold", va="top")
    a1.text(0.01, 0.80, "Construction-year split C1 / C2 = %.0f %% / %.0f %%  -> drives the financial model capital phasing" % (
        c1 * 100, c2 * 100), transform=a1.transAxes, fontsize=pt(1.9), va="top", color=INK)
    a1.text(0.01, 0.70, "Procurement paid 20 %% at order, 70 %% over fabrication & delivery, 10 %% retention; peak month US$ %.0f M" % max(prof),
            transform=a1.transAxes, fontsize=pt(1.8), va="top", color=GREY)

    # ------------------------------------------------------------ key milestones + legend + notes (bottom left)
    ax.text(30, 214, "KEY MILESTONES", fontsize=pt(2.6), fontweight="bold", va="top")
    ms = [("Concept study & drawing set", 0), ("DFS complete", res["A6"][1]), ("Permits granted", res["A7"][1]),
          ("Final investment decision", fid), ("Mills delivered to site", res["B2"][1]), ("Mechanical completion (E&I)", res["C12"][1]),
          ("First gold pour", fg), ("Nameplate 1.0 Mtpa", npm)]
    yy = 207
    for lab, m in ms:
        ax.text(32, yy, lab, fontsize=pt(1.9), va="center")
        ax.text(130, yy, d(m).strftime("%b %Y"), fontsize=pt(1.9), va="center", fontweight="bold")
        ax.text(160, yy, "month %d" % m, fontsize=pt(1.7), va="center", color=GREY)
        yy -= 5.2
    ax.text(30, 162, "LEGEND", fontsize=pt(2.6), fontweight="bold", va="top")
    lg = [("crit", "Critical activity (zero float)"), ("task", "Non-critical activity"), ("float", "Total float"),
          ("loe", "Level of effort"), ("ms", "Milestone"), ("phase", "Phase summary")]
    yy = 155
    for k, lab in lg:
        if k in ("crit", "task"):
            ax.add_patch(Rectangle((32, yy - 1.4), 12, 2.8, fc=RED if k == "crit" else BLUE, ec=INK, lw=LW_THIN))
        elif k == "float":
            ax.plot([32, 44], [yy, yy], color="#8a8a8a", lw=LW_MED)
        elif k == "loe":
            ax.add_patch(Rectangle((32, yy - 1.0), 12, 2.0, fc="white", ec=GREY, hatch="////", lw=LW_MED))
        elif k == "ms":
            ax.add_patch(Polygon([(38, yy + 1.8), (39.8, yy), (38, yy - 1.8), (36.2, yy)], closed=True, fc=INK))
        else:
            ax.add_patch(Rectangle((32, yy - 0.6), 12, 1.2, fc=INK))
        ax.text(48, yy, lab, fontsize=pt(1.9), va="center")
        yy -= 5.0
    sh.notes(30, 122, [
        "Level 2 schedule; durations typical for a 1 Mtpa remote-site Cu-Au plant.",
        "Long-lead mills (14 months) and transformers ordered at FID.",
        "Camp and airstrip built first to support construction and FIFO.",
        "Studies, permits and financing are not part of the capital cost.",
    ], size=1.75)
    base = "CIP-000-PS-001_project_schedule"
    sh.fig.savefig(os.path.join(OUTD, "pdf", base + ".pdf"))
    sh.fig.savefig(os.path.join(OUTD, "svg", base + ".svg"))
    sh.fig.savefig(os.path.join(OUTD, "png", base + ".png"), dpi=110)
    sh.close()
    print("wrote", base)


if __name__ == "__main__":
    main()
