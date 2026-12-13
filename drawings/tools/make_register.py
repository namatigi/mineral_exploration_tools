# -*- coding: utf-8 -*-
"""
Cover sheet + drawing register (CIP-000-DR-001) and the combined drawing set PDF.

Run with FreeCAD's python after make_pfds.py and make_ga.py:
    /Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_register.py
Needs `pdfunite` (poppler) on PATH to merge the sheets into drawings/CIP_Au_Cu_Drawing_Set.pdf.
"""
import os
import sys
import glob
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from drawing_common import Sheet, pt, INK, GREY, ACCENT, LW_THIN, LW_MED, PROJECT, DATE, REV, history  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
import matplotlib.image as mpimg  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
OUTD = os.path.join(ROOT, "drawings")

REGISTER = [
    ("CIP-000-DR-001", "Cover sheet & drawing register", "A1", "-"),
    ("CIP-000-PF-001", "Overall block flow diagram", "A2", "NTS"),
    ("CIP-100-PF-001", "PFD - primary crushing & coarse ore stockpile", "A2", "NTS"),
    ("CIP-160-PF-001", "PFD - SABC grinding, classification & gravity", "A2", "NTS"),
    ("CIP-200-PF-001", "PFD - Cu flotation & concentrate handling", "A2", "NTS"),
    ("CIP-300-PF-001", "PFD - leach, CIP & carbon safety screen", "A2", "NTS"),
    ("CIP-400-PF-001", "PFD - acid wash, elution, regeneration & gold room", "A2", "NTS"),
    ("CIP-250-PF-001", "PFD - oxide Cu acid leach, CCD & SX-EW (mode C)", "A2", "NTS"),
    ("CIP-600-PF-001", "PFD - tails thickening, SART & cyanide detox", "A2", "NTS"),
    ("CIP-950-PF-001", "PFD - tailings storage & water management", "A2", "NTS"),
    ("CIP-720-PF-001", "PFD - reagent make-up & distribution", "A2", "NTS"),
    ("CIP-850-EL-001", "Electrical single line diagram 132/11 kV", "A2", "NTS"),
    ("CIP-000-GA-001", "GA - overall site plan", "A1", "1:5000"),
    ("CIP-000-GA-002", "GA - process plant & support facilities layout", "A0", "1:500"),
    ("CIP-100-GA-001", "GA - primary crushing & coarse ore stockpile", "A1", "as shown"),
    ("CIP-100-GA-002", "GA - primary crushing, dimensioned arrangement (plan, sections A-A / B-B)", "A1", "1:200 / 1:100"),
    ("CIP-160-GA-001", "GA - SABC grinding & gravity concentration", "A1", "as shown"),
    ("CIP-160-GA-002", "GA - SABC grinding, dimensioned arrangement (plan, sections A-A / B-B)", "A1", "1:200"),
    ("CIP-200-GA-001", "GA - Cu flotation & concentrate handling", "A1", "as shown"),
    ("CIP-200-GA-002", "GA - Cu flotation & concentrate, dimensioned arrangement (plan, sections A-A / B-B)", "A1", "1:200"),
    ("CIP-300-GA-001", "GA - leach, CIP, tails thickening & cyanide", "A1", "as shown"),
    ("CIP-300-GA-002", "GA - leach and CIP, dimensioned arrangement (plan, sections A-A / B-B / C-C)", "A1", "1:250"),
    ("CIP-400-GA-001", "GA - elution, regeneration & gold room", "A1", "as shown"),
    ("CIP-400-GA-002", "GA - elution, regeneration and gold room, dimensioned arrangement (plan, sections A-A / B-B / C-C)", "A1", "as shown"),
    ("CIP-600-GA-001", "GA - SART Cu recovery & cyanide regeneration", "A1", "as shown"),
    ("CIP-600-GA-002", "GA - SART, dimensioned arrangement (plan, sections A-A / B-B / C-C)", "A1", "as shown"),
    ("CIP-250-GA-001", "GA - oxide Cu acid leach, CCD & SX-EW", "A1", "as shown"),
    ("CIP-250-GA-002", "GA - oxide Cu acid leach, CCD and SX-EW, dimensioned arrangement (plan, sections A-A / B-B / C-C)", "A1", "1:250"),
    ("CIP-720-GA-001", "GA - reagents & water services", "A1", "as shown"),
    ("CIP-850-GA-001", "GA - main substation 132/11 kV", "A1", "as shown"),
    ("CIP-910-GA-001", "GA - administration, workshop & warehouse", "A1", "as shown"),
    ("CIP-940-GA-001", "GA - assay laboratory", "A1", "as shown"),
    ("CIP-950-GA-001", "GA - tailings storage facility & water management", "A1", "as shown"),
    ("CIP-960-GA-001", "GA - camp accommodation village", "A1", "as shown"),
    ("CIP-970-GA-001", "GA - airstrip 09/27", "A1", "as shown"),
    ("CIP-100-DE-001", "Primary crushing details 1 - ROM bin, grizzly, VGF, jaw crusher, concrete", "A1", "1:50 / 1:100"),
    ("CIP-100-DE-002", "Primary crushing details 2 - conveyor, building, dust collector, access, ROM pad", "A1", "as shown"),
    ("CIP-160-DE-001", "SABC grinding details 1 - SAG mill and ball mill, drives, bearings, foundations", "A1", "1:50 / 1:100"),
    ("CIP-160-DE-002", "SABC grinding details 2 - cyclones, pumpbox, pebble circuit, building, feed chute", "A1", "as shown"),
    ("CIP-200-DE-001", "Cu flotation details 1 - rougher-scavenger bank, tank cell, cleaners, column, conditioner", "A1", "1:50 / 1:100"),
    ("CIP-200-DE-002", "Cu flotation details 2 - oxide circuit, concentrate thickener, filter and shed", "A1", "as shown"),
    ("CIP-300-DE-001", "Leach details - leach tanks, leach feed thickener, trash screen, lime and leach air", "A1", "as shown"),
    ("CIP-300-DE-002", "CIP and tails details - CIP tank, interstage screen, cascade, stair tower, safety screen, tails thickener, detox", "A1", "as shown"),
    ("CIP-400-DE-001", "Elution details - elution tower and columns, strip solution circuit, reagent tanks and bund, carbon screen", "A1", "as shown"),
    ("CIP-400-DE-002", "Regeneration and gold room details - kiln, gold room plan and section, EW cell, smelting furnace, ILR EW cell", "A1", "as shown"),
    ("CIP-600-DE-001", "SART details 1 - reactor train, Cu2S thickener and filter press, neutralisation row, typical reactor", "A1", "as shown"),
    ("CIP-600-DE-002", "SART details 2 - filter press, HCN scrubber, reagent bund, regenerated NaCN tank, pump, lime slurry", "A1", "as shown"),
    ("CIP-250-DE-001", "Oxide Cu details 1 - acid leach tanks, CCD thickeners, residue neutralisation, sulphuric acid storage", "A1", "as shown"),
    ("CIP-250-DE-002", "Cu SX-EW details 2 - mixer-settlers, EW tankhouse, typical EW cell, electrolyte circuit", "A1", "as shown"),
    ("CIP-000-PS-001", "Project execution schedule - Level 2 Gantt, critical path, capital S-curve", "A1", "-"),
    ("CIP-000-EC-001", "Project economics - CAPEX, OPEX & financial model (NPV / IRR)", "A1", "-"),
    ("CIP-000-RR-001", "Project risk register - heat maps, top risks, QRA vs contingency", "A1", "-"),
    ("CIP-000-ES-001", "Environmental & social impact summary - aspects map, footprint, impacts, ESMP", "A1", "1:6000"),
    ("CIP-000-WM-001", "Site water balance & water management plan - flows, monthly balance, map, TARP", "A1", "1:7500"),
    ("CIP-000-CL-001", "Closure & rehabilitation plan - domains, cost, TSF cover, schedule, criteria", "A1", "1:6000"),
]


def pdf_of(no):
    if no == "CIP-000-DR-001":
        return os.path.join(OUTD, "pdf", "CIP-000-DR-001_cover_register.pdf")
    f = sorted(glob.glob(os.path.join(OUTD, "pdf", no + "_*.pdf")))
    return f[0] if f else None


def cover():
    sh = Sheet("A1")
    sh.title_block("COVER SHEET & DRAWING REGISTER", "Concept design drawing set - process, electrical and general arrangement",
                   "CIP-000-DR-001", "-", "1 of 1", discipline="GENERAL")
    ax = sh.ax
    ax.text(40, 560, "Cu-Au CIP CONCENTRATOR", fontsize=pt(16), fontweight="bold", color=ACCENT, va="top")
    ax.text(40, 538, "1.0 Mtpa carbon-in-pulp gold plant with copper recovery from sulphide / mixed oxide ore", fontsize=pt(6),
            va="top", color=INK)
    ax.text(40, 527, "CONCEPT DESIGN - DRAWING SET  |  Rev %s  |  %s" % (max(history(r[0])[-1][0] for r in REGISTER), DATE), fontsize=pt(4.5),
            va="top", color=GREY)
    hero = os.path.join(ROOT, "renders", "01_overall_SE.png")
    if os.path.isfile(hero):
        img = mpimg.imread(hero)
        h, w = img.shape[0], img.shape[1]
        W = 430.0
        H = W * h / float(w)
        a = sh.fig.add_axes([40 / sh.w, (515 - H) / sh.h, W / sh.w, H / sh.h])
        a.imshow(img)
        a.axis("off")
        ax.add_patch(Rectangle((40, 515 - H), W, H, fill=False, ec=GREY, lw=LW_THIN, zorder=30))
        ax.text(40, 512 - H, "3D model CIP_Au_Cu_Plant.FCStd - view from south-east", fontsize=pt(2.2), color=GREY, va="top")
    # register table
    x0, y = 490.0, 515.0
    ax.text(x0, y + 8, "DRAWING REGISTER", fontsize=pt(4.2), fontweight="bold", va="bottom")
    cols = [("DRAWING No.", 0), ("TITLE", 33), ("SIZE", 247), ("SCALE", 260), ("REV", 284)]
    rh = 6.2
    ax.add_patch(Rectangle((x0, y - rh), 296, rh, fc="#e9eef5", ec=INK, lw=LW_THIN, zorder=20))
    for c, dx in cols:
        ax.text(x0 + dx + 1.2, y - rh / 2, c, fontsize=pt(2.0), fontweight="bold", va="center", zorder=22)
    y -= rh
    section = None
    for no, title, size, scale in REGISTER:
        sec = ("PROCESS & ELECTRICAL" if ("-PF-" in no or "-EL-" in no) else ("GENERAL ARRANGEMENTS" if "-GA-" in no else ("DETAIL DESIGN" if "-DE-" in no else
               ("PROJECT EXECUTION, ECONOMICS & RISK" if ("-EC-" in no or "-PS-" in no or "-RR-" in no) else
                ("ENVIRONMENT, WATER & CLOSURE" if ("-ES-" in no or "-CL-" in no or "-WM-" in no) else "GENERAL")))))
        if sec != section:
            ax.add_patch(Rectangle((x0, y - rh), 296, rh, fc="#f4f4f4", ec=INK, lw=LW_THIN, zorder=20))
            ax.text(x0 + 1.2, y - rh / 2, sec, fontsize=pt(2.0), fontweight="bold", va="center", color=ACCENT, zorder=22)
            y -= rh
            section = sec
        ax.add_patch(Rectangle((x0, y - rh), 296, rh, fc="white", ec=INK, lw=LW_THIN, zorder=20))
        ok = pdf_of(no) is not None or no == "CIP-000-DR-001"
        for (c, dx), v in zip(cols, (no, title, size, scale, history(no)[-1][0])):
            ax.text(x0 + dx + 1.2, y - rh / 2, v, fontsize=pt(2.0), va="center", zorder=22, color=INK if ok else "#b00000",
                    fontweight="bold" if c == "DRAWING No." else "normal")
        y -= rh
    for c, dx in cols[1:]:
        ax.plot([x0 + dx, x0 + dx], [515.0, y], color=INK, lw=LW_THIN, zorder=21)
    sh.notes(40, 150, [
        "Drawings generated from the parametric FreeCAD model (cip_au_cu_plant.py) - regenerate after any model change.",
        "PFD stream tables are an indicative mass balance at the design basis (125 t/h dry ore to milling).",
        "GA views are hidden-line projections of the 3D model; DXF copies (mm, plant grid) are in drawings/dxf.",
        "Plant grid: E = model X, N = model Y (metres); EL = metres above finished ground level.",
        "Concept level only - not for construction. No open pit is included in the scope (ROM ore by haul truck).",
    ], size=2.4)
    ax.text(40, 105, "DRAWING NUMBER FORMAT:  CIP - <area> - <type> - <sequence>     PF = process flow   EL = electrical   "
                     "GA = general arrangement   DE = detail   PS = schedule   EC = economics   RR = risk register   ES = environmental & social   WM = water management   CL = closure   DR = register", fontsize=pt(2.3), color=GREY)
    base = os.path.join(OUTD, "pdf", "CIP-000-DR-001_cover_register")
    sh.fig.savefig(base + ".pdf")
    sh.fig.savefig(os.path.join(OUTD, "svg", "CIP-000-DR-001_cover_register.svg"))
    sh.fig.savefig(os.path.join(OUTD, "png", "CIP-000-DR-001_cover_register.png"), dpi=110)
    sh.close()


def merge():
    files = [pdf_of(no) for no, _, _, _ in REGISTER]
    files = [f for f in files if f and os.path.isfile(f)]
    out = os.path.join(OUTD, "CIP_Au_Cu_Drawing_Set.pdf")
    exe = None
    for cand in ("pdfunite", "/usr/local/bin/pdfunite", "/opt/homebrew/bin/pdfunite"):
        try:
            subprocess.check_call([cand, "-v"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            exe = cand
            break
        except Exception:
            continue
    if exe is None:
        print("pdfunite not found - combined PDF not written")
        return
    subprocess.check_call([exe] + files + [out])
    print("combined", len(files), "sheets ->", out)


if __name__ == "__main__":
    cover()
    merge()
