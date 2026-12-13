# -*- coding: utf-8 -*-
"""
Leach and CIP plant (areas 300 / 310 / 320) - dimensioned detail drawings (A1), generated from the 3D model CIP_Au_Cu_Plant.FCStd:

  CIP-300-GA-002  dimensioned arrangement: plan 1:250, sections A-A (leach, looking north), B-B (CIP row 1, looking north)
                  and C-C (CIP C1 / C6 and tails thickener, looking west) 1:250, component schedule, 3D view
  CIP-300-DE-001  leach details: leach tanks, leach feed thickener, trash screen tower, lime silo / slurry / leach air
  CIP-300-DE-002  CIP and tails details: typical CIP tank + interstage screen, CIP cascade, platforms + stair tower,
                  carbon safety screen, tails thickener, cyanide detox

Every dimension is measured from the model (component bounding boxes) or taken from the generator constants that built it.
Run with freecadcmd (see run_leach.sh).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detail_lib import *  # noqa: E402,F401,F403
import detail_lib as DL  # noqa: E402

DL.init_log("make_leach.log")

# generator constants (cip_au_cu_plant.py, areas 300 / 310 / 320)
LT = [(0.0, 14.0, 0.9), (17.0, 14.0, 0.5)]            # leach tanks: x, y, base; D13 x H14
LT_D, LT_H, LEACH_DECK = 13.0, 14.0, 15.3
TH1 = (-29.0, 14.0, 20.0, 3.5, 3.0)                    # leach feed thickener: x, y, D, wall, base
TH2 = (10.0, -32.0, 18.0, 3.5, 3.0)                    # tails thickener
CIP = [("C1", 10, 0, 1.8), ("C2", 20, 0, 1.5), ("C3", 30, 0, 1.2), ("C4", 30, -11, 0.9), ("C5", 20, -11, 0.6), ("C6", 10, -11, 0.3)]
CIP_D, CIP_H, CIP_DECK = 7.0, 7.5, 9.8
STAIR = (-2.0, 4.0, -7.5, -3.5)
STAIR_LV = [0.0, 3.27, 6.53, CIP_DECK, 12.55, LEACH_DECK]
DETOX = (-6.0, -36.0, 0.3, 5.0, 6.0)
SILO = (-12.0, 5.0)
FIRST = [("B", "2026-12-13", "First issue for concept review", "AI")]
SKIP = ("handrails", "slurry level", "clarified", "froth", "Haul truck tipping", "Haul truck tyres", "ROM in bin")
BASE = ["300", "310", "320", "Slab A", "Slab E", "Slab F"]


def F(prefixes, region=None):
    its = find(prefixes, SKIP)
    return trim(its, region) if region else its


def drop(items, *words):
    return [it for it in items if not any(w in it[0] for w in words)]


def schedule(ax, rows, tx, ty, cw, title="COMPONENT SCHEDULE - from the 3D model", rh=6.0):
    hd = ["TAG", "COMPONENT", "DESIGN DATA", "E-W x N-S x H (mm)", "TOP EL"]
    ax.text(tx, ty + 2, title, fontsize=pt(2.3), fontweight="bold", va="bottom")
    ax.add_patch(Rectangle((tx, ty - 6), sum(cw), 6, fc="#1f4e79", ec=INK, lw=LW_THIN, zorder=5))
    cx = tx
    for h_, w_ in zip(hd, cw):
        ax.text(cx + 1.0, ty - 3, h_, fontsize=pt(1.5), color="white", fontweight="bold", va="center", zorder=6)
        cx += w_
    y = ty - 6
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
    return y


def render(ax, sh, name, x, y, w, caption):
    rpath = os.path.join(ROOT, "renders", name)
    if not os.path.exists(rpath):
        return
    img = plt.imread(rpath)
    h = w * img.shape[0] / img.shape[1]
    ax.imshow(img, extent=(x, x + w, y, y + h), zorder=1, interpolation="lanczos")
    ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=INK, lw=LW_THIN, zorder=2))
    ax.set_xlim(0, sh.w)
    ax.set_ylim(0, sh.h)
    ax.set_aspect("auto")
    ax.text(x, y + h + 2, caption, fontsize=pt(1.9), fontweight="bold", va="bottom")


# ================================================================================================ CIP-300-GA-002
def sheet_ga():
    no = "CIP-300-GA-002"
    sh = Sheet("A1")
    sh.title_block("LEACH AND CIP - DIMENSIONED ARRANGEMENT", "Plan, sections A-A, B-B and C-C, component schedule with dimensions and levels",
                   no, "1:250", "1 of 1", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "LEACH (300), CIP ADSORPTION (310) AND TAILS / DETOX (320) - DIMENSIONED ARRANGEMENT", fontsize=pt(4.2), fontweight="bold",
            color=ACCENT, va="top")
    ax.text(30, 572, "Flotation tails > leach feed thickener > trash screen > 2 leach tanks > 6 CIP tanks (carbon counter-current) > carbon safety "
                     "screen > tails thickener (O/F to SART) > SO2/air detox > TSF.  Dimensions in mm, levels in m.", fontsize=pt(1.9), color=GREY,
            va="top")
    allit = F(BASE)
    reg = (-41.0, -46.0, 37.0, 26.0)
    P = View(sh, drop(trim(allit, reg)), "plan", (reg[0], reg[2], reg[1], reg[3]), 250, (48, 256), title="PLAN")
    P.dim(LT[0][0], LT[1][0], 26.0, 4.0, ea=20.5, eb=20.5, text="%s LEACH CLs" % mm(LT[1][0] - LT[0][0]))
    P.dim(TH1[0], LT[0][0], 26.0, 10.0, ea=24.7, eb=20.5, text=mm(LT[0][0] - TH1[0]))
    P.chain([10.0, 20.0, 30.0], -46.0, -4.0, ext=[-14.5] * 2)
    P.dim(LT[0][1], 0.0, 36.5, 0.0, orient="v", ea=36.5, eb=33.5, text=mm(LT[0][1]))
    P.dim(-11.0, 0.0, 36.5, 0.0, orient="v", ea=33.5, eb=33.5, text="11 000 CIP ROWS")
    P.dim(TH2[1], -11.0, 36.5, 0.0, orient="v", ea=19.7, eb=33.5, text=mm(-11.0 - TH2[1]))
    P.dim(DETOX[0], TH2[0], -46.0, -4.0, ea=-38.5, eb=-41.7, text=mm(TH2[0] - DETOX[0]))
    P.dim(STAIR[0], STAIR[1], STAIR[2], -3.0, text="6 000")
    for y_, lab in ((LT[0][1], "CL LEACH  N 14.000"), (0.0, "CL CIP ROW 1  N 0.000"), (-11.0, "CL CIP ROW 2  N -11.000"), (TH2[1], "CL TAILS TH.  N -32.000")):
        P.cl(-40.0, 35.0, y_, "h", lab)
    for u, v, t, dx, dy in ((TH1[0], TH1[1], "LEACH FEED THICKENER Ø20 m", 0, 0), (LT[0][0], LT[0][1], "LEACH 1", 0, 0), (LT[1][0], LT[1][1], "LEACH 2", 0, 0),
                            (-11.0, 17.0, "TRASH SCREEN", -6, 10), (SILO[0], SILO[1], "LIME SILO", -8, -6), (20.0, 0.0, "CIP C1-C3", 0, 0),
                            (20.0, -11.0, "CIP C6-C4", 0, 0), (1.0, -5.5, "STAIR TOWER", -10, 6), (-1.5, -13.2, "SAFETY SCREEN", -10, -6),
                            (TH2[0], TH2[1], "TAILS THICKENER Ø18 m", 0, 0), (DETOX[0], DETOX[1], "DETOX", -8, -5)):
        if dx == 0 and dy == 0:
            x, y = P.T(u, v)
            ax.text(x, y, t, fontsize=pt(1.4), ha="center", va="center", zorder=33, fontweight="bold",
                    bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.8))
        else:
            P.note(u, v, t, dx, dy, size=1.35)
    P.section_mark("A", LT[0][1], "h", -40.5, 25.0, (0, 1))
    P.section_mark("B", 0.0, "h", -5.0, 36.0, (0, 1))
    P.section_mark("C", 10.0, "v", -45.0, 25.0, (-1, 0))
    sh.north_arrow(372, 530, r=6.0)

    A = View(sh, drop(trim(allit, (-42, 13.9, 27, 26))), "elev", (-41.0, 26.0, -1.0, 22.0), 250, (400, 452), cutc=("y", LT[0][1], ">"),
             title="SECTION A-A", sub="through the leach tanks, looking north")
    A.dim(LT[0][0] - LT_D / 2, LT[0][0] + LT_D / 2, 0.0, -5.0, text="Ø13 000")
    A.dim(TH1[0] - TH1[2] / 2, TH1[0] + TH1[2] / 2, 0.0, -5.0, text="Ø20 000")
    A.el(25.6, LEACH_DECK, "EL +15.300 LEACH DECK", side="left", size=1.25)
    A.el(-14.5, 16.5, "EL +16.500 SCREEN DECK", side="left", size=1.25)
    A.el(-40.6, 6.5, "EL +6.500", side="right", size=1.25)
    B = View(sh, drop(trim(allit, (-6, -0.1, 37, 26))), "elev", (-5.0, 37.0, -1.0, 22.0), 250, (400, 332), cutc=("y", 0.0, ">"),
             title="SECTION B-B", sub="through CIP row 1, looking north")
    B.chain([10.0, 20.0, 30.0], 0.0, -5.0)
    B.el(36.6, CIP_DECK, "EL +9.800 CIP DECK", side="left", size=1.25)
    C = View(sh, drop(trim(allit, (-42, -46, 10.1, 26))), "side", (-46.0, 26.0, -1.0, 22.0), 250, (400, 212), cutc=("x", 10.0, "<"),
             title="SECTION C-C", sub="through CIP C1 / C6 and the tails thickener, looking west")
    C.chain([TH2[1], -11.0, 0.0, LT[0][1]], 0.0, -5.0)
    C.el(25.6, CIP_DECK, "EL +9.800", side="left", size=1.25)
    C.el(25.6, LEACH_DECK, "EL +15.300", side="left", size=1.25)

    rows = [
        ("300-TH-001", "Leach feed thickener", "Ø20 m, 3.5 m wall", ["300-TH-001"]),
        ("300-SC-001", "Trash screen + feed box", "linear, 0.8 mm", ["300-SC-001"]),
        ("300-TK-001", "Leach tank 1 + agitator", "Ø13 x 14 m, ~9 h", ["300-TK-001"]),
        ("300-TK-002", "Leach tank 2 + agitator", "Ø13 x 14 m, ~9 h", ["300-TK-002"]),
        ("300-SI-001", "Quicklime silo", "Ø4 x 9 m, 150 t", ["300-SI-001"]),
        ("300-TK-010", "Lime slurry tank", "Ø2.6 x 2.8 m", ["300-TK-010"]),
        ("300-BL-001", "Leach air blower", "1 200 Nm³/h", ["300-BL-001"]),
        ("310-TK-001", "CIP tank C1 + agitator", "Ø7 x 7.5 m", ["310-TK-001"]),
        ("310-TK-006", "CIP tank C6 + agitator", "Ø7 x 7.5 m", ["310-TK-006"]),
        ("310-SC-001", "Interstage screen (typ. of 6)", "Ø0.9 x 1.8 m basket", ["310-SC-001"]),
        ("310-PP-001", "Carbon transfer pump (typ.)", "recessed impeller", ["310-PP-001"]),
        ("310", "Inter-tank slurry launders", "", ["310 inter-tank"]),
        ("320-SC-001", "Carbon safety screen", "3.6 x 1.8 m", ["320-SC-001"]),
        ("320-TH-001", "Tails thickener", "Ø18 m, 3.5 m wall", ["320-TH-001"]),
        ("320-TK-001", "Cyanide detox tank", "Ø5 x 6 m, SO2/air", ["320-TK-001"]),
        ("320-TK-002", "SMBS mixing tank", "Ø2.2 x 2.6 m", ["320-TK-002"]),
    ]
    y = schedule(ax, rows, 30.0, 236.0, [22, 58, 46, 52, 22])
    sh.notes(30, y - 6, [
        "Dimensions in millimetres; levels (EL) in metres above the leach-CIP slab (±0.000).",
        "Plant grid: E = model X, N = model Y. Measured from the 3D model - concept level.",
        "Sections are true cuts of the model: hatched = concrete, blue = steel, buff = equipment.",
        "Details: CIP-300-DE-001 (leach) and CIP-300-DE-002 (CIP and tails). GA: CIP-300-GA-001.",
    ], width=330, size=1.5)
    render(ax, sh, "02_gold_leach_CIP.png", 400, 30, 240, "3D VIEW - leach and CIP from the 3D model (renders/02_gold_leach_CIP.png)")
    textblock(ax, 698, 545, [
        "*Leach",
        "2 tanks Ø13 000 x 14 000, 17 000 c/c",
        "Bases EL +0.900 / +0.500; deck EL +15.300",
        "Leach feed thickener Ø20 000, 29 000 west",
        "Trash screen on a tower, deck EL +16.500",
        "*CIP",
        "6 tanks Ø7 000 x 7 500 at 10 000 c/c",
        "Rows N 0.000 / N -11.000 (11 000 apart)",
        "Bases step 300: EL +1.800 (C1) to +0.300 (C6)",
        "Tops EL +9.300 (C1) to +7.800 (C6)",
        "Ring walkway EL +9.800; stair tower 6 x 4 m",
        "*Tails",
        "Safety screen platform EL +5.500",
        "Tails thickener Ø18 000 at N -32.000",
        "Detox tank Ø5 000 x 6 000, 16 000 west",
    ], size=1.45, title="LAYOUT AND LEVELS")
    textblock(ax, 698, 432, [
        "Leach residence ~18 h at 45 % solids",
        "CIP ~1.3 h per stage, 15 g/L carbon",
        "~5 t/d loaded carbon to elution",
        "Interstage screens 0.8 mm wedge wire",
        "Detox SO2/air to WAD CN < 50 mg/L",
        "Lime to pH 10.5; NaCN from area 700",
    ], size=1.45, title="DESIGN DATA")
    save(sh, no, "leach_cip_dimensioned")


# ================================================================================================ CIP-300-DE-001
def sheet_de1():
    no = "CIP-300-DE-001"
    sh = Sheet("A1")
    sh.title_block("LEACH - COMPONENT DETAILS", "Leach tanks, leach feed thickener, trash screen, lime silo, lime slurry, leach air", no, "AS SHOWN", "1 of 2",
                   discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "LEACH (AREA 300) - COMPONENT DETAILS", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")

    # D1 leach tanks
    header(ax, 30, 562, 400, "D1   LEACH TANKS 300-TK-001 / 002 - Ø13 000 x 14 000")
    reg1 = (-8.0, 6.0, 25.0, 21.5)
    l_items = drop(F(["300-TK-001", "300-TK-002", "300 leach 1", "300 leach 2", "300 trash screen U/S"]) +
                   F(["300 - structural steel", "300 - grating", "300 - concrete"], reg1))
    t1 = BB("300-TK-001 Leach tank 1")
    S1 = View(sh, l_items, "elev", (-7.6, 7.6, -0.5, 17.4), 100, (52, 354), cutc=("y", LT[0][1], ">"), title="D1-A  SECTION LEACH 1 (LOOKING NORTH)")
    S1.dim(-6.5, 6.5, 0.0, -5.0, text="Ø13 000")
    S1.dim(t1["z0"], t1["z1"], 6.5, 4.0, orient="v", text="14 000")
    S1.dim(0.0, t1["z0"], -6.5, -4.0, orient="v", text="900")
    S1.el(-7.4, LEACH_DECK, "EL +15.300 DECK", side="right", size=1.3)
    S1.el(7.4, t1["z1"], "EL +%.3f" % t1["z1"], side="left", size=1.3)
    S1.el(-7.4, t1["z0"], "EL +%.3f" % t1["z0"], side="right", size=1.3)
    P1 = View(sh, l_items, "plan", (-8.0, 25.0, 6.0, 21.5), 250, (232, 420), title="D1-B  PLAN 1:250")
    P1.dim(0.0, 17.0, 21.5, 3.0, ea=20.5, eb=20.5, text="17 000")
    textblock(ax, 232, 404, [
        "*2 agitated tanks Ø13 000 x 14 000 (1 860 m³)",
        "Leach 1 base EL +0.900, top +14.900; leach 2",
        "   base +0.500, top +14.500 (gravity overflow)",
        "Launder 1>2 800 wide at N 17.800, EL +14.450",
        "Overflow box on leach 2 to CIP-1 (pipe)",
        "Deck EL +15.300 over both tanks + N-S walkway",
        "Air sparged from 300-BL-001; NaCN + lime",
    ], size=1.4, title="DATA")

    # D2 leach feed thickener
    header(ax, 440, 562, 386, "D2   LEACH FEED THICKENER 300-TH-001 - Ø20 m")
    reg2 = (-40.5, 2.5, -17.0, 25.5)
    t_items = drop(F(["300-TH-001", "300-PP-001", "300-PP-002"]) + F(["300 - concrete", "300 - structural steel", "300 - grating"], reg2))
    th = BB("300-TH-001 Leach feed thickener")
    S2 = View(sh, t_items, "elev", (-40.5, -17.5, -0.5, 9.6), 100, (450, 430), cutc=("y", TH1[1], ">"), title="D2-A  SECTION (LOOKING NORTH)")
    S2.dim(TH1[0] - 10, TH1[0] + 10, 6.5, 3.0, text="Ø20 000")
    S2.dim(th["x0"], th["x1"], 6.5, 8.0, text="%s OVER LAUNDER" % mm(th["x1"] - th["x0"]))
    S2.dim(3.0, 6.5, TH1[0] + 10.8, 3.0, orient="v", text="3 500")
    for z, t in ((3.0, "EL +3.000"), (6.5, "EL +6.500"), (9.0, "EL +9.000 DRIVE"), (th["z0"], "EL +%.3f UF" % th["z0"])):
        S2.el(-40.3, z, t, side="right", size=1.25)
    P2 = View(sh, t_items, "plan", (-40.5, -16.8, 2.8, 25.5), 250, (708, 330), title="D2-B  PLAN")
    P2.dim(TH1[0], -18.6, 22.8, 0.0, ea=22.8, eb=21.9, text="%s TO PUMPS" % mm(-18.6 - TH1[0]))
    textblock(ax, 450, 398, [
        "*Ø20 000 x 3 500 wall on a 3 000 ring wall",
        "Floor 9° to the underflow cone; launder 700",
        "North bridge with the rake drive (EL +9.000)",
        "Underflow ~50 % solids to the trash screen",
        "Pumps 300-PP-001/002 (duty / standby)",
    ], size=1.4)

    # D3 trash screen tower
    header(ax, 30, 292, 290, "D3   TRASH SCREEN 300-SC-001 AND TOWER")
    reg3 = (-14.2, 14.2, -3.5, 21.5)
    s_items = drop(F(["300-SC-001", "300 trash screen"]) + F(["300 - structural steel", "300 - grating"], reg3))
    E3 = View(sh, s_items, "elev", (-14.6, -3.4, -0.4, 19.4), 250, (40, 140), title="D3-A  TOWER")
    E3.dim(-13.5, -8.5, 0.0, -4.0, text="5 000")
    for z, t in ((5.5, "+5.500"), (11.0, "+11.000"), (16.5, "+16.500")):
        E3.el(-3.6, z, t, side="left", size=1.2)
    D3 = View(sh, s_items, "elev", (-14.0, -3.4, 14.0, 19.2), 50, (100, 140), title="D3-B  SCREEN (LOOKING NORTH) 1:50")
    D3.dim(-13.0, -9.0, 16.5, -4.0, text="4 000 SCREEN")
    D3.note(-7.0, 15.8, "U/S LAUNDER TO LEACH 1", 2, -6, size=1.3)
    D3.note(-9.0, 17.0, "O/S TRASH CHUTE", 4, 6, size=1.3)
    textblock(ax, 100, 122, [
        "*Linear screen 4 000 x 1 600 at EL +16.500",
        "Platforms EL +5.500 / +11.000 / +16.500 on a",
        "   5 000 x 5 000 tower; ladder access",
        "U/S launder 700 wide falls 350 to leach 1",
    ], size=1.4)

    # D4 lime + leach air
    header(ax, 330, 292, 316, "D4   LIME SILO 300-SI-001, LIME SLURRY 300-TK-010, LEACH AIR 300-BL-001")
    reg4 = (-18.5, -2.5, -5.0, 7.5)
    k_items = drop(F(["300-SI-001", "300-TK-010", "300-PP-010", "300-BL-001"]) + F(["300 - structural steel", "300 - concrete", "300 - grating"], reg4))
    si = BB("300-SI-001")
    E4 = View(sh, k_items, "elev", (-18.6, -4.8, -0.4, 19.0), 200, (340, 140), title="D4-A  ELEVATION (LOOKING NORTH) 1:200")
    E4.dim(SILO[0] - 2.0, SILO[0] + 2.0, 17.0, 3.0, text="Ø4 000")
    E4.dim(8.0, 17.0, SILO[0] + 2.0, 3.0, orient="v", text="9 000")
    E4.el(-4.9, si["z1"], "EL +%.2f" % si["z1"], side="left", size=1.2)
    textblock(ax, 420, 270, [
        "*Quicklime silo Ø4 000 x 9 000 + 3 000 cone (150 t)",
        "   on 4 legs from EL ±0.000 to +8.000; roof platform",
        "   EL +17.650; slaker feed to the lime slurry tank",
        "Lime slurry tank Ø2 600 x 2 800 (20 % w/w milk of lime)",
        "Lime slurry pump to the dosing ring main",
        "Leach air blower 2 400 x 1 600 skid, rotary lobe,",
        "   1 200 Nm³/h, air sparged into both leach tanks",
    ], size=1.4, title="DATA")
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, 286, [
        "Dimensions in mm; levels in m above the slab.",
        "Measured from the 3D model; concept level.",
        "Vendor drawings replace the outlines at detail design.",
        "Arrangement: CIP-300-GA-002; CIP: CIP-300-DE-002.",
    ], width=tb[2] - tb[0] - 4, size=1.4)
    save(sh, no, "leach_details")


# ================================================================================================ CIP-300-DE-002
def sheet_de2():
    no = "CIP-300-DE-002"
    sh = Sheet("A1")
    sh.title_block("CIP AND TAILS - COMPONENT DETAILS", "CIP tank, interstage screen, CIP cascade, stair tower, safety screen, tails thickener, detox",
                   no, "AS SHOWN", "2 of 2", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "CIP ADSORPTION (310) AND TAILS / DETOX (320) - COMPONENT DETAILS", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")

    # D5 typical CIP tank
    header(ax, 30, 562, 300, "D5   TYPICAL CIP TANK 310-TK-001 (C1) + INTERSTAGE SCREEN")
    reg5 = (5.5, -4.5, 14.5, 4.5)
    c_items = drop(F(["310-TK-001", "310-SC-001", "310-PP-001"]) + F(["310 - concrete", "310 - grating", "310 - structural steel"], reg5))
    c1 = BB("310-TK-001 CIP adsorption tank C1")
    S5 = View(sh, c_items, "elev", (5.6, 14.4, -0.4, 12.4), 100, (44, 380), cutc=("y", 0.0, ">"), title="D5-A  SECTION C1 (LOOKING NORTH)")
    S5.dim(6.5, 13.5, 0.0, -5.0, text="Ø7 000")
    S5.dim(c1["z0"], c1["z1"], 13.5, 4.0, orient="v", text="7 500")
    S5.dim(0.0, c1["z0"], 6.5, -4.0, orient="v", text="1 800")
    for z, t in ((CIP_DECK, "EL +9.800 DECK"), (c1["z1"], "EL +%.3f" % c1["z1"])):
        S5.el(5.8, z, t, side="right", size=1.25)
    isc = BB("310-SC-001")
    Iv = View(sh, drop(F(["310-SC-001"])), "elev", (10.7, 12.9, 7.4, 10.8), 50, (150, 380), title="D5-B  INTERSTAGE SCREEN 1:50")
    Iv.dim(11.57 - 0.45, 11.57 + 0.45, 7.6, -3.0, text="Ø900")
    Iv.dim(isc["z0"], isc["z0"] + 1.8, 12.6, 3.0, orient="v", text="1 800 BASKET")
    textblock(ax, 150, 364, [
        "*Ø7 000 x 7 500 agitated tank (~290 m³)",
        "Top-entry agitator; ~1.3 h, 15 g/L carbon",
        "Vertical swept interstage screen, 0.8 mm",
        "   wedge wire, Ø900 x 1 800 basket",
        "Recessed-impeller carbon pump on the deck",
    ], size=1.4)

    # D6 CIP cascade
    header(ax, 340, 562, 486, "D6   CIP CASCADE - 6 STAGES, CARBON COUNTER-CURRENT")
    r1 = drop(F(["310-TK-001", "310-TK-002", "310-TK-003", "310 inter-tank"]) + F(["310 - grating", "310 - structural steel"], (4.0, -1.5, 36.0, 4.0)))
    R1 = View(sh, r1, "elev", (4.0, 36.5, 0.0, 11.0), 100, (350, 432), cutc=("y", -0.2, ">"), title="D6-A  ROW 1: C1-C3 (LOOKING NORTH)")
    R1.chain([10.0, 20.0, 30.0], 10.7, 0.0)
    for i, (nm, x, y, b) in enumerate(CIP[:3]):
        R1.el(x + 3.6, b + CIP_H, "+%.3f" % (b + CIP_H), side="right", size=1.2)
    r2 = drop(F(["310-TK-004", "310-TK-005", "310-TK-006"]) + F(["310 - grating", "310 - structural steel"], (4.0, -12.5, 36.0, -9.5)))
    R2 = View(sh, r2, "elev", (4.0, 36.5, 0.0, 11.0), 100, (350, 306), cutc=("y", -11.2, ">"), title="D6-B  ROW 2: C6-C4 (LOOKING NORTH)")
    R2.chain([10.0, 20.0, 30.0], 10.7, 0.0)
    for i, (nm, x, y, b) in enumerate(CIP[3:]):
        R2.el(x + 3.6, b + CIP_H, "+%.3f" % (b + CIP_H), side="right", size=1.2)
    textblock(ax, 690, 540, [
        "*Slurry C1 > C6 by gravity",
        "Bases step 300: EL +1.800 (C1)",
        "   > +1.500 > +1.200 > +0.900",
        "   > +0.600 > +0.300 (C6)",
        "Tops EL +9.300 > +7.800",
        "Tanks Ø7 000 x 7 500 at 10 000 c/c",
        "Deck EL +9.800 (ring walkways)",
        "*Carbon C6 > C1 (counter-current)",
        "Recessed-impeller pumps on the deck",
        "Loaded carbon from C1 to elution,",
        "   ~5 t/d",
        "Launders 700 wide from each",
        "   interstage screen; rows 11 000",
        "   apart, joined at the east end",
    ], size=1.4, title="DATA")

    # D7 platforms + stair tower
    header(ax, 30, 292, 300, "D7   CIP DECK AND STAIR TOWER")
    p_items = drop(F(["310 - grating", "310 - structural steel"], (-2.5, -13.0, 36.5, 2.0)))
    P7 = View(sh, p_items, "plan", (-2.6, 36.6, -13.0, 2.0), 250, (40, 200), title="D7-A  DECK PLAN EL +9.800")
    P7.dim(4.0, 36.0, 2.0, 3.0, text="32 000 RING WALKWAY")
    P7.dim(-12.25, 1.25, 36.0, 3.0, orient="v", text="13 500")
    st_items = drop(F(["310 - grating", "310 - structural steel"], (STAIR[0] - 0.3, STAIR[2] - 0.3, STAIR[1] + 0.3, STAIR[3] + 0.3)))
    E7 = View(sh, st_items, "side", (STAIR[2] - 0.6, STAIR[3] + 0.6, -0.4, 16.8), 250, (220, 200), title="D7-B  STAIR TOWER")
    for z in STAIR_LV[1:]:
        E7.el(STAIR[3] + 0.5, z, "+%.2f" % z, side="right", size=1.15)
    textblock(ax, 40, 178, [
        "*Ring walkways 2 500 wide at EL +9.800 around both rows",
        "Stair tower 6 000 x 4 000, 5 flights 1 700 wide:",
        "   EL ±0.000 > +3.270 > +6.530 > +9.800 > +12.550 > +15.300",
        "Links grade, the CIP deck and the leach deck",
    ], size=1.4)

    # D8 tails: safety screen, tails thickener, detox
    header(ax, 340, 292, 300, "D8   SAFETY SCREEN 320-SC-001, TAILS THICKENER 320-TH-001, DETOX 320-TK-001")
    s8 = drop(F(["320-SC-001", "320 safety", "320-PP-001", "320-PP-002"]) + F(["320 - grating", "320 - structural steel"], (-4.5, -16.0, 1.5, -10.5)))
    E8 = View(sh, s8, "elev", (-6.4, 2.6, -0.4, 7.6), 100, (348, 186), title="D8-A  SAFETY SCREEN 1:100")
    E8.dim(-3.24, 0.42, 7.0, 3.0, text="3 600 SCREEN")
    E8.el(2.4, 5.5, "EL +5.500", side="left", size=1.2)
    t8 = drop(F(["320-TH-001"]) + F(["320 - concrete"], (0.0, -42.0, 20.0, -22.0)))
    th = BB("320-TH-001 Tails thickener")
    S8 = View(sh, t8, "elev", (-0.5, 20.5, -0.5, 9.6), 250, (448, 218), cutc=("y", TH2[1], ">"), title="D8-B  TAILS THICKENER 1:250")
    S8.dim(TH2[0] - 9, TH2[0] + 9, 6.5, 3.0, text="Ø18 000")
    d8 = drop(F(["320-TK-001", "320-TK-002"]) + F(["320 - concrete", "320 - grating", "320 - structural steel"], (-13.0, -43.5, -3.0, -33.0)))
    S8b = View(sh, d8, "elev", (-12.8, -3.2, -0.4, 7.6), 100, (548, 186), cutc=("y", DETOX[1] - 0.1, ">"), title="D8-C  DETOX 1:100")
    S8b.dim(DETOX[0] - 2.5, DETOX[0] + 2.5, 0.0, -4.0, text="Ø5 000")
    S8b.dim(0.3, 6.3, DETOX[0] + 2.5, 3.0, orient="v", text="6 000")
    textblock(ax, 448, 196, [
        "*Safety screen 3 600 x 1 800 at 6°, platform EL +5.500",
        "Tails thickener Ø18 000 x 3 500 wall, O/F to SART",
        "Detox Ø5 000 x 6 000, SO2/air + CuSO4, WAD CN < 50",
        "SMBS mixing tank Ø2 200 x 2 600",
    ], size=1.4)
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, 286, [
        "Dimensions in mm; levels in m above the slab.",
        "Measured from the 3D model; concept level.",
        "Vendor drawings replace the outlines at detail design.",
        "Arrangement: CIP-300-GA-002; leach: CIP-300-DE-001.",
    ], width=tb[2] - tb[0] - 4, size=1.4)
    save(sh, no, "cip_tails_details")


SHEETS = [("CIP-300-GA-002", sheet_ga), ("CIP-300-DE-001", sheet_de1), ("CIP-300-DE-002", sheet_de2)]
for no_, fn_ in SHEETS:
    if DL.ONLY and no_ not in DL.ONLY:
        continue
    try:
        fn_()
    except Exception:
        import traceback
        log("FAILED", no_, traceback.format_exc())
DL.LOG.close()
