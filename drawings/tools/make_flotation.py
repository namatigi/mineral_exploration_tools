# -*- coding: utf-8 -*-
"""
Copper flotation plant (area 200) and Cu concentrate handling (area 210) - dimensioned detail drawings (A1), generated from
the 3D model CIP_Au_Cu_Plant.FCStd:

  CIP-200-GA-002  dimensioned arrangement: plan 1:200, section A-A (through the rougher-scavenger bank, looking north) 1:200,
                  section B-B (across the three banks, looking west) 1:200, component schedule, 3D view
  CIP-200-DE-001  component details I: rougher-scavenger bank, typical 25 m3 tank cell, cleaners + column re-cleaner,
                  conditioner + air blowers
  CIP-200-DE-002  component details II: oxide Cu flotation bank + sulphidisation, Cu concentrate thickener, filter & storage shed
                  + pressure filter

Every dimension is measured from the model (component bounding boxes) or taken from the generator constants that built it.
Run with freecadcmd (see run_flotation.sh).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detail_lib import *  # noqa: E402,F401,F403
import detail_lib as DL  # noqa: E402

DL.init_log("make_flotation.log")

# generator constants (cip_au_cu_plant.py, areas 200 / 210)
RX = [-37 + 4.5 * i for i in range(8)]                 # rougher (1-4) + scavenger (5-8) cell CLs, N 42.000
RB = [2.05 - 0.25 * i for i in range(8)]               # cell bases (250 mm cascade)
CXC = [-37.0, -33.6, -30.2]                            # cleaner CLs, N 34.000
CB = [1.3 - 0.25 * i for i in range(3)]
OX = [-8.0, -12.5, -17.0, -21.5]                       # oxide cells, N 52.000
OB = [1.55 - 0.25 * i for i in range(4)]
COL = (-24.0, 34.0)
Y_R, Y_C, Y_O = 42.0, 34.0, 52.0
D_R, H_R, D_C, H_C = 3.2, 3.2, 2.2, 2.4
LW = 0.42                                              # launder width
FLOT_DECK, CLN_DECK, OX_DECK, COL_DECK = 6.0, 4.3, 5.4, 11.3
TH = (12.0, 40.0)
SHED = (22.0, 33.0, 42.0, 47.0)
FIRST = [("B", "2026-12-13", "First issue for concept review", "AI")]
SKIP = ("handrails", "froth", "slurry level", "clarified", "Haul truck tipping", "Haul truck tyres", "ROM in bin")
BASE = ["200", "210", "Slab B"]


def F(prefixes, region=None):
    its = find(prefixes, SKIP)
    return trim(its, region) if region else its


# ================================================================================================ CIP-200-GA-002
def sheet_ga():
    no = "CIP-200-GA-002"
    sh = Sheet("A1")
    sh.title_block("Cu FLOTATION - DIMENSIONED ARRANGEMENT", "Plan, sections A-A and B-B, component schedule with dimensions and levels",
                   no, "1:200", "1 of 1", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "Cu FLOTATION (AREA 200) AND CONCENTRATE HANDLING (AREA 210) - DIMENSIONED ARRANGEMENT", fontsize=pt(4.3), fontweight="bold",
            color=ACCENT, va="top")
    ax.text(30, 572, "Cyclone overflow > conditioner > 4 roughers + 4 scavengers > 3 cleaners > column re-cleaner > Cu concentrate thickener > "
                     "pressure filter > concentrate shed; mixed / oxide ore: scavenger tails > NaHS sulphidisation > 4 oxide cells.  "
                     "Dimensions in mm, levels in m.", fontsize=pt(1.9), color=GREY, va="top")
    allit = F(BASE)
    reg = (-50.0, 28.0, 44.0, 58.0)
    plan_items = [it for it in trim(allit, reg) if "roof" not in it[0]]
    P = View(sh, plan_items, "plan", (reg[0], reg[2], reg[1], reg[3]), 200, (52, 388), title="PLAN")
    P.chain(OX[::-1], 58.0, 4.0, ext=[54.0] * 3)
    P.chain(CXC + [COL[0]], 28.0, -4.0, ext=[32.9] * 3)
    P.chain(RX, 28.0, -10.0, ext=[40.0] * 7)
    P.dim(RX[0], RX[-1], 28.0, -16.0, text="%s ROUGHER-SCAVENGER BANK (CELL CLs)" % mm(RX[-1] - RX[0]))
    P.dim(-43.0, RX[0], 58.0, 4.0, ea=43.8, eb=44.0, text=mm(RX[0] + 43.0))
    P.dim(RX[-1], TH[0], 58.0, 10.0, ea=44.0, eb=44.5, text=mm(TH[0] - RX[-1]))
    P.dim(SHED[0], SHED[2], SHED[3], 4.0, text="%s SHED" % mm(SHED[2] - SHED[0]))
    P.dim(SHED[1], SHED[3], SHED[2], 4.0, orient="v")
    for y_, lab in ((Y_O, "CL OXIDE BANK  N 52.000"), (Y_R, "CL ROUGHER-SCAVENGER  N 42.000"), (Y_C, "CL CLEANERS  N 34.000")):
        P.cl(-47.0, 4.0, y_, "h", lab)
    P.chain([Y_C, Y_R, Y_O], -48.5, -4.0, orient="v")
    for u, v, t, dx, dy in ((-43.0, 42.0, "CONDITIONER 200-TK-001", -2, 12), (-28.0, 42.0, "ROUGHERS 200-FC-001..004", 0, 0),
                            (-10.0, 42.0, "SCAVENGERS 200-FC-005..008", 0, 0), (-33.6, 34.0, "CLEANERS 200-FC-011..013", -4, -8),
                            (COL[0], COL[1], "COLUMN 200-FC-021", 6, -8), (-46.0, 35.0, "BLOWERS 200-BL-001/002", -2, -12),
                            (-14.75, 52.0, "OXIDE CELLS 200-FC-031..034", 0, 0), (-0.5, 52.0, "NaHS CONDITIONER 200-TK-002", 4, 8),
                            (TH[0], TH[1], "THICKENER 210-TH-001", 0, 0), (32.0, 40.0, "FILTER + SHED 210-FP-001 / 210-BD-001", 0, 0)):
        if dx == 0 and dy == 0:
            x, y = P.T(u, v)
            ax.text(x, y, t, fontsize=pt(1.45), ha="center", va="center", zorder=33, fontweight="bold",
                    bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.8))
        else:
            P.note(u, v, t, dx, dy, size=1.4)
    P.section_mark("A", Y_R, "h", -49.0, 43.0, (0, 1))
    P.section_mark("B", -23.0, "v", 29.0, 57.0, (-1, 0))
    sh.north_arrow(540, 528, r=6.5)

    # ---------------- section A-A (rougher-scavenger bank, looking north)
    A = View(sh, trim(allit, (-51.0, 41.9, 45.0, 58.0)), "elev", (-50.0, 44.0, -1.0, 13.0), 200, (52, 258), cutc=("y", Y_R, ">"),
             title="SECTION A-A", sub="through the rougher-scavenger bank, looking north")
    A.chain(RX, 0.0, -6.0)
    A.dim(RB[0], RB[-1], RX[-1] + 2.2, 4.0, orient="v", text="%s CASCADE" % mm(RB[0] - RB[-1]))
    for z, f, t in ((0.0, -48.0, "EL ±0.000"), (FLOT_DECK, RX[0] - 2.2, "EL +6.000 FLOTATION DECK"),
                    (RB[0] + H_R, RX[0] - 1.6, "EL +%.3f CELL 1 TOP" % (RB[0] + H_R)), (RB[-1] + H_R, RX[-1] - 1.6, "EL +%.3f CELL 8 TOP" % (RB[-1] + H_R)),
                    (9.0, SHED[0], "EL +9.000 SHED EAVES")):
        A.el(-49.6, z, t, side="right", lead_to=f, size=1.3)
    A.note(TH[0], 4.0, "THICKENER (CUT)", 0, 9, size=1.3, ha="center")
    A.note(28.0, 5.5, "PRESSURE FILTER", 0, 10, size=1.3, ha="center")

    # ---------------- section B-B (across the banks, looking west)
    B = View(sh, trim(allit, (-51.0, 28.0, -22.9, 58.0)), "side", (28.0, 58.0, -1.0, 13.0), 200, (566, 456), cutc=("x", -23.0, "<"),
             title="SECTION B-B", sub="across the three banks, looking west")
    B.chain([Y_C, Y_R, Y_O], 0.0, -6.0)
    for z, t in ((COL_DECK, "EL +11.300 COLUMN DECK"), (FLOT_DECK, "EL +6.000"), (OX_DECK, "EL +5.400"), (CLN_DECK, "EL +4.300")):
        B.el(57.6, z, t, side="left", size=1.25)
    B.note(COL[1], 6.0, "COLUMN Ø2 400", -3, 10, size=1.3)

    # ---------------- schedule
    rows = [
        ("200-TK-001", "Conditioning tank + agitator", "Ø3.5 x 4.0 m", ["200-TK-001"]),
        ("200-FC-001..4", "Rougher tank cells (4)", "25 m³ forced air", ["200-FC-001", "200-FC-002", "200-FC-003", "200-FC-004"]),
        ("200-FC-005..8", "Scavenger tank cells (4)", "25 m³ forced air", ["200-FC-005", "200-FC-006", "200-FC-007", "200-FC-008"]),
        ("200-FC-011..3", "Cleaner tank cells (3)", "8 m³", ["200-FC-011", "200-FC-012", "200-FC-013"]),
        ("200-FC-021", "Column re-cleaner", "Ø2.4 x 10 m", ["200-FC-021"]),
        ("200-BL-001/2", "Flotation air blowers", "35 kPa", ["200-BL-"]),
        ("200", "Concentrate launders", "to pump boxes", ["200 concentrate collection"]),
        ("200-PP-001", "Flotation tails pump (typ. of 7)", "horizontal slurry", ["200-PP-001"]),
        ("200-TK-002", "Sulphidisation tank (NaHS)", "Ø3.5 x 4.0 m", ["200-TK-002"]),
        ("200-TK-003", "NaHS dosing tank", "Ø2.0 x 2.5 m", ["200-TK-003"]),
        ("200-FC-031..4", "Oxide Cu tank cells (4)", "25 m³, NaHS", ["200-FC-031", "200-FC-032", "200-FC-033", "200-FC-034"]),
        ("210-TH-001", "Cu concentrate thickener", "Ø8 m, 3 m wall", ["210-TH-001"]),
        ("210-PP-001", "Thickener underflow pump", "filter feed", ["210-PP-001"]),
        ("210-BD-001", "Filter & storage shed", "20 x 14 m, open E", ["210-BD-001"]),
        ("210-FP-001", "Pressure filter", "28 chambers", ["210-FP-001"]),
        ("210", "Concentrate stockpiles", "~2 000 t live", ["210 Cu concentrate stockpiles"]),
    ]
    tx, ty = 566.0, 420.0
    cw = [24, 50, 34, 48, 22]
    hd = ["TAG", "COMPONENT", "DESIGN DATA", "E-W x N-S x H (mm)", "TOP EL"]
    ax.text(tx, ty + 2, "COMPONENT SCHEDULE - from the 3D model", fontsize=pt(2.3), fontweight="bold", va="bottom")
    ax.add_patch(Rectangle((tx, ty - 6), sum(cw), 6, fc="#1f4e79", ec=INK, lw=LW_THIN, zorder=5))
    cx = tx
    for h_, w_ in zip(hd, cw):
        ax.text(cx + 1.0, ty - 3, h_, fontsize=pt(1.5), color="white", fontweight="bold", va="center", zorder=6)
        cx += w_
    y = ty - 6
    rh = 6.2
    for i, (tag, comp, data, pref) in enumerate(rows):
        b = BB(*pref, skip=SKIP)
        size = "%s x %s x %s" % (mm(b["x1"] - b["x0"]), mm(b["y1"] - b["y0"]), mm(b["z1"] - b["z0"]))
        ax.add_patch(Rectangle((tx, y - rh), sum(cw), rh, fc="#f6f7f9" if i % 2 else "white", ec="#b0b7c0", lw=LW_THIN * 0.7, zorder=5))
        cx = tx
        for j, (v_, w_) in enumerate(zip((tag, comp, data, size, "%+.2f" % b["z1"]), cw)):
            ax.text(cx + 1.0, y - rh / 2, v_, fontsize=pt(1.4), va="center", zorder=6, fontweight="bold" if j == 0 else "normal")
            cx += w_
        y -= rh
    ax.add_patch(Rectangle((tx, y), sum(cw), ty - y, fill=False, ec=INK, lw=LW_MED, zorder=7))
    textblock(ax, tx, y - 5, [
        "Rougher-scavenger cells at 4 500 c/c, bases step 250 mm (EL +2.050 to +0.300)",
        "Cleaners at 3 400 c/c, column 6 200 east of cleaner 3; banks 8 000 / 10 000 apart",
        "Decks: rougher-scavenger EL +6.000, cleaners +4.300, oxide +5.400, column +11.300",
        "Thickener CL E 12.000 / N 40.000; shed 20 000 x 14 000, eaves EL +9.000",
    ], size=1.45, title="LAYOUT AND LEVELS")

    rpath = os.path.join(ROOT, "renders", "03_copper_flotation.png")
    if os.path.exists(rpath):
        img = plt.imread(rpath)
        w3 = 220.0
        h3 = w3 * img.shape[0] / img.shape[1]
        ax.imshow(img, extent=(370, 370 + w3, 30, 30 + h3), zorder=1, interpolation="lanczos")
        ax.add_patch(Rectangle((370, 30), w3, h3, fill=False, ec=INK, lw=LW_THIN, zorder=2))
        ax.set_xlim(0, sh.w)
        ax.set_ylim(0, sh.h)
        ax.set_aspect("auto")
        ax.text(370, 30 + h3 + 2, "3D VIEW - Cu flotation from the 3D model (renders/03_copper_flotation.png)", fontsize=pt(1.9), fontweight="bold",
                va="bottom")
    textblock(ax, 30, 196, [
        "Feed  cyclone overflow ~125 t/h solids at P80 106 um; conditioner Ø3.5 x 4.0 m",
        "Roughers + scavengers  8 x 25 m³ forced-air tank cells, PAX + MIBC",
        "Cleaners  3 x 8 m³ tank cells; column re-cleaner Ø2.4 x 10 m with wash water",
        "Oxide circuit (modes B / C)  NaHS sulphidisation Ø3.5 x 4.0 m + 4 x 25 m³ cells",
        "Concentrate  ~3 % mass pull, 22-28 % Cu; Ø8 m thickener, pressure filter, ~9 % moisture",
        "Blowers  2 x multistage centrifugal, 35 kPa (duty / standby)",
    ], size=1.55, title="DESIGN DATA")
    sh.notes(30, 150, [
        "Dimensions in millimetres; levels (EL) in metres above the flotation slab (±0.000).",
        "Plant grid: E = model X, N = model Y.",
        "All dimensions measured from the 3D model CIP_Au_Cu_Plant.FCStd - concept level;",
        "   cell and filter outlines to be replaced by vendor certified drawings.",
        "Pressure filter: the model plates are 1 900 square; the equipment list says 1.5 m plates -",
        "   confirm the plate size with the filter vendor.",
        "Sections are true cuts of the model: hatched = concrete, blue = steel, buff = equipment.",
        "Details: CIP-200-DE-001 and CIP-200-DE-002. General arrangement: CIP-200-GA-001.",
    ], width=330, size=1.5)
    save(sh, no, "flotation_dimensioned")


# ================================================================================================ CIP-200-DE-001
def sheet_de1():
    no = "CIP-200-DE-001"
    sh = Sheet("A1")
    sh.title_block("Cu FLOTATION - COMPONENT DETAILS (1 OF 2)", "Rougher-scavenger bank, tank cell, cleaners, column, conditioner, blowers",
                   no, "1:50 / 1:100", "1 of 2", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "Cu FLOTATION - COMPONENT DETAILS (1 OF 2): SULPHIDE CIRCUIT", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")

    # ---------------- D1 rougher-scavenger bank
    header(ax, 30, 562, 796, "D1   ROUGHER-SCAVENGER BANK 200-FC-001..008 (8 x 25 m³) AND CONDITIONER 200-TK-001 - ELEVATION")
    reg1 = (-45.5, 39.8, -2.5, 44.8)
    b_items = F(["200-FC-00", "200-TK-001"]) + F(["200 - structural steel", "200 - grating", "200 - concrete"], reg1)
    E1 = View(sh, b_items, "elev", (-45.5, -2.5, -0.6, 7.8), 100, (52, 444), title="D1-A  ELEVATION (LOOKING NORTH)")
    E1.chain([-43.0] + RX, 0.0, -5.0)
    E1.dim(-43.0, RX[-1], 0.0, -11.0, text="%s CONDITIONER CL TO CELL 8 CL" % mm(RX[-1] + 43.0))
    for i in (0, 3, 4, 7):
        E1.el(RX[i] + 1.65, RB[i] + H_R, "+%.3f" % (RB[i] + H_R), side="right", size=1.25)
    E1.el(-45.2, FLOT_DECK, "EL +6.000 DECK", side="right", size=1.3, lead_to=RX[0] - 2.2)
    E1.el(-45.2, 0.0, "EL ±0.000", side="right", size=1.3)
    E1.dim(0.0, RB[0], RX[0] - 1.9, -3.0, orient="v", text="%s PLINTH" % mm(RB[0]))
    E1.dim(0.0, RB[-1], RX[-1] + 1.9, 3.0, orient="v")
    E1.note(RX[2], 3.6, "ROUGHERS 1-4", 0, 14, size=1.35, ha="center")
    E1.note(RX[5], 3.2, "SCAVENGERS 5-8", 0, 14, size=1.35, ha="center")
    textblock(ax, 500, 540, [
        "*8 forced-air tank cells Ø3 200 x 3 200 (25.7 m³ gross) at 4 500 c/c",
        "Each cell 250 mm lower than the one before: bases EL +2.050 to +0.300,",
        "   tops EL +5.250 to +3.500; gravity flow between cells",
        "Common deck EL +6.000 (2 000 wide) carries the mechanisms; stair at the east end",
        "Conditioner 200-TK-001 Ø3 500 x 4 000 on a 500 plinth, 6 000 west of cell 1",
        "Concentrate launders discharge to channels at N 44.650 falling to the pump boxes",
    ], size=1.45, title="DATA")

    # ---------------- D2 typical tank cell
    header(ax, 30, 404, 360, "D2   TYPICAL 25 m³ TANK CELL 200-FC-001")
    reg2 = (-39.6, 39.4, -34.4, 45.2)
    c_items = F(["200-FC-001"]) + F(["200 - concrete", "200 - grating", "200 - structural steel"], reg2)
    drv = BB("200-FC-001 drive")
    S2 = View(sh, c_items, "elev", (-39.8, -34.2, -0.3, 7.5), 50, (52, 232), cutc=("y", Y_R, ">"), title="D2-A  SECTION (LOOKING NORTH)")
    S2.dim(RX[0] - D_R / 2, RX[0] + D_R / 2, RB[0] + H_R, 4.0, text="Ø%s SHELL" % mm(D_R))
    S2.dim(RX[0] - D_R / 2 - LW, RX[0] + D_R / 2 + LW, RB[0] + H_R, 10.0, text="%s OVER LAUNDER" % mm(D_R + 2 * LW))
    S2.dim(RB[0], RB[0] + H_R, RX[0] + D_R / 2 + LW, 4.0, orient="v")
    S2.dim(RB[0] + H_R - 0.45, RB[0] + H_R, RX[0] - D_R / 2 - LW, -4.0, orient="v", text="450")
    S2.dim(0.0, RB[0], RX[0] - D_R / 2 - 0.3, -4.0, orient="v")
    for z, t in ((RB[0], "EL +2.050 BASE"), (RB[0] + H_R, "EL +5.250 LIP"), (FLOT_DECK, "EL +6.000 DECK"), (drv["z1"], "EL +%.3f DRIVE" % drv["z1"])):
        S2.el(-34.3, z, t, side="left", size=1.25)
    P2 = View(sh, c_items, "plan", (-39.8, -34.2, 39.4, 45.4), 50, (200, 232), title="D2-B  PLAN")
    P2.dim(RX[0] - D_R / 2 - 0.3, RX[0] + D_R / 2 + 0.3, Y_R - 2.1, -4.0, text="Ø%s PLINTH" % mm(D_R + 0.6))
    P2.dim(Y_R, 44.65, RX[0] + 2.4, 4.0, orient="v", text="%s TO CONC CHANNEL" % mm(44.65 - Y_R))
    textblock(ax, 52, 214, [
        "*Shell Ø3 200 x 3 200 x 5 plate; peripheral launder 420 x 450",
        "Concrete plinth Ø3 800 (cell 1: 2 050 high); mechanism on the deck",
        "Forced air from the blowers; froth to the launder, nozzle to the channel",
    ], size=1.45)

    # ---------------- D3 cleaners + column
    header(ax, 400, 404, 220, "D3   CLEANERS 200-FC-011..013 AND COLUMN 200-FC-021")
    reg3 = (-39.2, 31.4, -21.5, 36.4)
    cl_items = F(["200-FC-01", "200-FC-021"]) + F(["200 - structural steel", "200 - grating", "200 - concrete"], reg3)
    E3 = View(sh, cl_items, "elev", (-39.4, -21.6, -0.4, 12.2), 100, (410, 240), title="D3-A  ELEVATION (LOOKING NORTH)")
    E3.chain(CXC + [COL[0]], 0.0, -5.0)
    E3.dim(COL[0] - 1.2, COL[0] + 1.2, 10.8, 3.0, text="Ø2 400")
    E3.dim(1.6, 10.8, COL[0] + 1.7, 3.0, orient="v", text="9 200 SHELL")
    for z, t in ((COL_DECK, "EL +11.300"), (CLN_DECK, "EL +4.300"), (CB[0] + H_C, "EL +%.3f" % (CB[0] + H_C))):
        E3.el(-39.0, z, t, side="right", size=1.25)
    textblock(ax, 410, 214, [
        "*Cleaners Ø2 200 x 2 400 (9.1 m³) at 3 400 c/c,",
        "   bases EL +1.300 / +1.050 / +0.800; deck EL +4.300",
        "Column Ø2 400, shell EL +1.600 to +10.800 + 900 cone;",
        "   wash-water ring, top deck 3 800 square at EL +11.300",
    ], size=1.45)

    # ---------------- D4 conditioner + blowers
    header(ax, 630, 404, 196, "D4   CONDITIONER + AIR BLOWERS")
    reg4 = (-47.2, 32.4, -40.8, 44.0)
    k_items = F(["200-TK-001", "200-BL-"]) + F(["200 - concrete"], reg4)
    P4 = View(sh, k_items, "plan", (-47.6, -40.6, 32.2, 44.2), 100, (640, 266), title="D4-A  PLAN")
    P4.dim(-44.75, -41.25, 43.75, 3.0, text="Ø3 500")
    P4.dim(33.4, 36.6, -46.9, -3.0, orient="v", text="3 200")
    E4 = View(sh, k_items, "elev", (-47.6, -40.6, -0.3, 7.0), 100, (730, 266), title="D4-B  ELEVATION")
    E4.dim(0.5, 4.5, -41.25, 3.0, orient="v", text="4 000")
    E4.el(-40.9, 0.5, "+0.500", side="left", size=1.2)
    textblock(ax, 640, 240, [
        "Conditioner Ø3 500 x 4 000, 1 agitator, top-entry drive",
        "Blowers 1 800 x 1 200 x 2 000, 3 200 c/c (duty / standby)",
    ], size=1.4)
    save(sh, no, "flotation_details_1")


# ================================================================================================ CIP-200-DE-002
def sheet_de2():
    no = "CIP-200-DE-002"
    sh = Sheet("A1")
    sh.title_block("Cu FLOTATION - COMPONENT DETAILS (2 OF 2)", "Oxide Cu flotation, Cu concentrate thickener, filter and storage shed",
                   no, "AS SHOWN", "2 of 2", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "Cu FLOTATION - COMPONENT DETAILS (2 OF 2): OXIDE CIRCUIT AND CONCENTRATE", fontsize=pt(4.6), fontweight="bold", color=ACCENT,
            va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")

    # ---------------- D5 oxide bank
    header(ax, 30, 562, 420, "D5   OXIDE Cu FLOTATION 200-FC-031..034, SULPHIDISATION 200-TK-002, NaHS 200-TK-003")
    reg5 = (-27.0, 49.8, 5.0, 55.2)
    o_items = F(["200-FC-03", "200-TK-002", "200-TK-003", "200 oxide"]) + F(["200 - structural steel", "200 - grating", "200 - concrete"], reg5)
    E5 = View(sh, o_items, "elev", (-27.2, 5.2, -0.5, 7.2), 100, (52, 452), title="D5-A  ELEVATION (LOOKING NORTH)")
    E5.chain(OX[::-1] + [-0.5, 3.5], 0.0, -5.0)
    for i in (0, 3):
        E5.el(OX[i] + 1.65, OB[i] + H_R, "+%.3f" % (OB[i] + H_R), side="right", size=1.25)
    E5.el(-26.9, OX_DECK, "EL +5.400 DECK", side="right", size=1.3)
    E5.dim(0.5, 4.5, 1.25, 3.0, orient="v", text="4 000")
    textblock(ax, 52, 428, [
        "*4 x 25 m³ tank cells Ø3 200 x 3 200 at 4 500 c/c, bases EL +1.550 to +0.800 (250 steps)",
        "Sulphidisation tank Ø3 500 x 4 000 (NaHS, controlled potential) 7 500 east of cell 1",
        "NaHS dosing tank Ø2 000 x 2 500; deck EL +5.400; on line in modes B and C",
    ], size=1.45)

    # ---------------- D6 thickener
    header(ax, 460, 562, 366, "D6   Cu CONCENTRATE THICKENER 210-TH-001 - Ø8 m")
    reg6 = (7.0, 32.5, 17.2, 45.0)
    t_items = F(["210-TH-001", "210-PP-001"]) + F(["210 - concrete", "210 - structural steel", "210 - grating"], reg6)
    th = BB("210-TH-001 Cu concentrate thickener")
    S6 = View(sh, t_items, "elev", (7.0, 17.2, -0.5, 8.0), 100, (470, 444), cutc=("y", TH[1], ">"), title="D6-A  SECTION (LOOKING NORTH)")
    S6.dim(TH[0] - 4.0, TH[0] + 4.0, 5.0, 3.0, text="Ø8 000")
    S6.dim(th["x0"], th["x1"], 5.0, 9.0, text="%s OVER LAUNDER" % mm(th["x1"] - th["x0"]))
    S6.dim(2.0, 5.0, TH[0] + 4.5, 4.0, orient="v", text="3 000 WALL")
    for z, t in ((2.0, "EL +2.000"), (th["z0"], "EL +%.3f UF" % th["z0"]), (5.0, "EL +5.000"), (7.5, "EL +7.500 DRIVE")):
        S6.el(7.2, z, t, side="right", size=1.25)
    P6 = View(sh, t_items, "plan", (7.0, 17.2, 32.5, 45.0), 100, (600, 420), title="D6-B  PLAN")
    P6.dim(33.2, TH[1], 16.0, 4.0, orient="v", text="%s CL TO PUMP" % mm(TH[1] - 33.2))
    textblock(ax, 470, 410, [
        "*Ø8 000 x 3 000 wall, floor 9° to the underflow cone",
        "Bridge-mounted rake drive (south bridge), EL +7.500",
        "Underflow pump 210-PP-001 to the filter",
    ], size=1.45)

    # ---------------- D7 shed + filter
    header(ax, 30, 352, 610, "D7   FILTER AND CONCENTRATE STORAGE SHED 210-BD-001, PRESSURE FILTER 210-FP-001")
    reg7 = (21.5, 32.5, 42.5, 47.5)
    s_items = F(["210-BD-001", "210-FP-001", "210 Cu concentrate"]) + F(["210 - structural steel", "210 - grating", "210 - concrete"], reg7)
    s_items = [it for it in s_items if "walls" not in it[0]]
    S7 = View(sh, s_items, "elev", (21.4, 42.6, -0.5, 11.8), 100, (52, 200), cutc=("y", 40.0, ">"), title="D7-A  SECTION AT N 40.000 (LOOKING NORTH)")
    S7.dim(SHED[0], SHED[2], 0.0, -5.0, text="%s SHED" % mm(SHED[2] - SHED[0]))
    for z, t in ((4.2, "EL +4.200 FILTER FLOOR"), (9.0, "EL +9.000 EAVES"), (11.2, "EL +11.200 RIDGE")):
        S7.el(21.6, z, t, side="right", size=1.3)
    S7.note(37.0, 2.0, "STOCKPILE Ø9 200 x 3 600", 4, 8, size=1.35)
    S7.note(27.5, 1.2, "FILTER CAKE DROP", -4, 6, size=1.35)
    P7 = View(sh, [it for it in s_items if "roof" not in it[0]], "plan", (21.4, 42.6, 32.4, 47.6), 200, (290, 200), title="D7-B  PLAN")
    P7.dim(SHED[1], SHED[3], SHED[2], 3.0, orient="v")
    fp = BB("210-FP-001 Cu concentrate pressure filter")
    pk = BB("210-FP-001 filter plate pack")
    E7 = View(sh, F(["210-FP-001"]), "elev", (24.0, 32.0, 4.0, 7.1), 50, (420, 220), title="D7-C  PRESSURE FILTER (LOOKING NORTH)")
    E7.dim(fp["x0"], fp["x1"], 4.2, -4.0, text="%s OVERALL" % mm(fp["x1"] - fp["x0"]))
    E7.dim(pk["x0"], pk["x1"], pk["z1"], 4.0, text="%s PLATE PACK (28)" % mm(pk["x1"] - pk["x0"]))
    E7.dim(pk["z0"], pk["z1"], pk["x0"], -4.0, orient="v", text="1 900 PLATE")
    textblock(ax, 420, 196, [
        "*Pressure filter on a platform at EL +4.200; 28 plates",
        "   1 900 square at 160 pitch (equipment list: 1.5 m)",
        "Cake drops to the shed floor stockpiles (~2 000 t live)",
        "Shed 20 000 x 14 000, open east side for loading",
    ], size=1.45)
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, 330, [
        "Dimensions in mm; levels in m above the flotation slab.",
        "Measured from the 3D model; concept level.",
        "Vendor drawings replace the outlines at detail design.",
        "Arrangement: CIP-200-GA-002; details 1 of 2: CIP-200-DE-001.",
    ], width=tb[2] - tb[0] - 4, size=1.45)
    save(sh, no, "flotation_details_2")


SHEETS = [("CIP-200-GA-002", sheet_ga), ("CIP-200-DE-001", sheet_de1), ("CIP-200-DE-002", sheet_de2)]
for no_, fn_ in SHEETS:
    if DL.ONLY and no_ not in DL.ONLY:
        continue
    try:
        fn_()
    except Exception:
        import traceback
        log("FAILED", no_, traceback.format_exc())
DL.LOG.close()
