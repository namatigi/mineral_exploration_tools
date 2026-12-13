# -*- coding: utf-8 -*-
"""
SART copper recovery and cyanide regeneration (area 600) - dimensioned detail drawings (A1), generated from the 3D model
CIP_Au_Cu_Plant.FCStd. First issued at Rev C (the current set revision):

  CIP-600-GA-002  dimensioned arrangement: plan 1:100, sections A-A (reactor row N -28, looking north), B-B (row N -38, looking
                  north) and C-C (reactors, looking west) 1:200, component schedule, 3D view, design data and open points
  CIP-600-DE-001  reactor and thickener details: reactor train, Cu2S thickener + filter press, neutralisation / gypsum /
                  regenerated cyanide row, typical covered reactor 1:50
  CIP-600-DE-002  Cu2S filter press, HCN scrubber, reagent tanks + bund, regenerated cyanide tank, pump, lime slurry tank

Every dimension is measured from the model (component bounding boxes) or taken from the generator constants that built it.
Run with freecadcmd (see run_sart.sh).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detail_lib import *  # noqa: E402,F401,F403
import detail_lib as DL  # noqa: E402
from drawing_common import FIRST_C  # noqa: E402

DL.init_log("make_sart.log")

# generator constants (cip_au_cu_plant.py, area 600)
ROW1, ROW2 = -28.0, -38.0
R1 = [("600-TK-001", 27.0, 4.0, False), ("600-RX-001", 32.0, 4.5, True), ("600-RX-002", 37.0, 4.5, True)]   # tag, x, H, covered; D3.5 on 0.3
TH1 = (47.0, -27.5, 7.0, 3.0, 2.0)                     # Cu2S thickener (covered): x, y, D, wall, wall base
TH2 = (47.0, -38.0, 7.0, 3.0, 2.0)                     # gypsum thickener (open, bridge east)
TK2 = (54.0, -38.0, 0.3, 4.0, 4.5)                     # regenerated cyanide tank: x, y, base, D, H
RX3 = (37.0, -38.0)
# rev D: separate bunds (x0, x1, y0, y1, wall h, wall t, sump side)
BUNDS = {"NaHS": (23.2, 28.4, -39.4, -35.0, 1.0, 0.25, 0.9), "H2SO4": (23.2, 28.4, -44.2, -39.7, 1.0, 0.25, 0.9)}
RTK = [("600-TK-010", "NaHS", -37.0), ("600-TK-011", "H2SO4", -41.5)]          # at x 26.5, D2.4 x H3.0 on 0.25 plinths
LIME = (31.0, -42.8, 0.3, 2.4, 2.8)
SCR = (31.0, -37.0)                                    # scrubber column D1.4, EL 0.5-7.5, cone to 8.0, stack to 14.0
FPP = (51.5, 56.5, -29.5, -25.5, 3.2)                  # filter press platform
FP = (51.9, 56.1, -28.4, -26.6, 3.2, 5.0)              # filter press frame
BAGS = (52.4, 55.6, -28.0, -27.0)                      # rev D: under the press
HOLE = (52.3, -28.2, 55.7, -26.8)                      # rev D: deck opening under the plate pack
STAIR = (55.6, -33.75, -29.5, 3.2, 17)                 # rev D: x, y foot, y top, rise, risers (37 deg)
SKIP = ("handrails", "slurry level", "clarified", "froth", "Haul truck tipping", "Haul truck tyres", "ROM in bin")
BASE = ["600", "Slab E"]


def F(prefixes, region=None):
    its = find(prefixes, SKIP)
    return trim(its, region) if region else its


def drop(items, *words):
    return [it for it in items if not any(w in it[0] for w in words)]


def bund_net(k):
    x0, x1, y0, y1, h, t, sp = BUNDS[k]
    return (x1 - x0 - 2 * t) * (y1 - y0 - 2 * t) * h - math.pi * 1.5 ** 2 * 0.25 - sp * sp * 0.2


RTANK = math.pi * 1.2 ** 2 * 3.0
NEED = 1.1 * RTANK
NET = {k: bund_net(k) for k in BUNDS}
for k_ in BUNDS:
    log("SART bund %s net %.1f m3, need %.1f m3" % (k_, NET[k_], NEED))
    assert NET[k_] >= NEED

OPEN_POINTS = [
    "*1  Reagent bunds segregated",
    "NaHS and H2SO4 now in separate 1 000 high bunds (no H2S on",
    "   a spill): net %.1f / %.1f m³ vs %.1f m³ (110 %% of one tank)," % (NET["NaHS"], NET["H2SO4"], NEED),
    "   each with its own sump and pump (600-SP-001 / -002).",
    "*2  Cu2S filter cake discharge",
    "Deck opening 3 400 x 1 400 under the plate pack and cake chute",
    "   600-CH-001 to three bulk bags under the press (collected",
    "   from the north side by forklift).",
    "*3  Filter press access",
    "Stair of 17 risers (188 / 250, 37°) from the south to the",
    "   EL +3.200 platform; the ladder stays as a second escape.",
]


def schedule(ax, rows, tx, ty, cw, title="COMPONENT SCHEDULE - from the 3D model", rh=5.4):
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


def notes_tb(sh, other):
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, 286, [
        "Dimensions in mm; levels in m above slab E.",
        "Measured from the 3D model; concept level.",
        "Vendor drawings replace the outlines at detail design.",
        "Arrangement: CIP-600-GA-002; %s." % other,
    ], width=tb[2] - tb[0] - 4, size=1.4)


# ================================================================================================ CIP-600-GA-002
def sheet_ga():
    no = "CIP-600-GA-002"
    sh = Sheet("A1")
    sh.title_block("SART - DIMENSIONED ARRANGEMENT", "Plan, sections A-A, B-B and C-C, component schedule with dimensions and levels",
                   no, "AS SHOWN", "1 of 1", discipline="MECHANICAL", revs=FIRST_C)
    ax = sh.ax
    ax.text(30, 580, "SART Cu RECOVERY AND CYANIDE REGENERATION (600) - DIMENSIONED ARRANGEMENT", fontsize=pt(4.2), fontweight="bold",
            color=ACCENT, va="top")
    ax.text(30, 572, "Tails thickener O/F > feed tank > acidification + NaHS (pH 4.5) > Cu2S precipitation > Cu2S thickener > filter press "
                     "(COPPER PRODUCT 2);  O/F > lime neutralisation > gypsum thickener > regenerated NaCN to leach.  HCN vents to the "
                     "scrubber.  Dimensions in mm, levels in m.", fontsize=pt(1.8), color=GREY, va="top")
    allit = drop(F(BASE), "Slab E")
    slab = F(["Slab E"])
    win = (22.6, 57.2, -46.0, -21.5)
    P = View(sh, trim(allit, (win[0], win[2], win[1], win[3])), "plan", win, 100, (42, 312), title="PLAN")
    P.chain([R1[0][1], R1[1][1], R1[2][1]], -21.9, 0.0, ext=[-26.2] * 2)
    P.dim(R1[2][1], TH1[0], -21.9, 0.0, ea=-26.2, eb=-23.5)
    P.dim(RX3[0], TH2[0], -45.6, 0.0, ea=-39.8, eb=-41.5)
    P.dim(TH2[0], TK2[0], -45.6, 0.0, ea=-41.5, eb=-40.05)
    bn, ba = BUNDS["NaHS"], BUNDS["H2SO4"]
    P.dim(ba[0], ba[1], -45.6, 0.0, ea=ba[2], eb=ba[2], text="5 200")
    P.dim(ba[2], ba[3], ba[0], -3.0, orient="v", ea=ba[0], eb=ba[0], text="4 500")
    P.dim(bn[2], bn[3], bn[0], -3.0, orient="v", ea=bn[0], eb=bn[0], text="4 400")
    P.dim(STAIR[1], STAIR[2], STAIR[0] + 0.5, 3.0, orient="v", ea=STAIR[0] + 0.5, eb=STAIR[0] + 0.5, text="4 250")
    P.dim(ROW2, ROW1, 57.0, 2.0, orient="v", ea=56.1, eb=56.6, text="10 000 ROW CLs")
    P.dim(FPP[0], FPP[1], FPP[3], 3.0, ea=FPP[3], eb=FPP[3], text="5 000")
    P.dim(FPP[2], FPP[3], FPP[1], 3.0, orient="v", ea=FPP[1], eb=FPP[1], text="4 000")
    for y_, lab in ((ROW1, "CL ROW 1  N -28.000"), (ROW2, "CL ROW 2  N -38.000")):
        P.cl(22.8, 39.0, y_, "h", lab, ext=0.5)
    for u, v, t, dx, dy in ((27.0, ROW1, "FEED TANK", 0, -8), (32.0, ROW1, "ACIDIFICATION", 0, -8), (37.0, ROW1, "PRECIPITATION", 0, -8),
                            (47.0, -27.5, "Cu2S THICKENER Ø7 000 (COVERED)", 3, 9), (54.0, -27.5, "FILTER PRESS", 2, 7),
                            (54.0, -27.5, "CHUTE + BAGS BELOW", 3, -16), (55.6, -32.0, "STAIR", 4, -3), (50.9, -23.4, "U/F PUMP", -12, 4), (37.0, ROW2, "NEUTRALISATION", 0, 8),
                            (47.0, ROW2, "GYPSUM THICKENER Ø7 000", 0, -11), (54.0, ROW2, "REGEN. NaCN Ø4 000", 1, 9),
                            (26.5, -37.0, "NaHS BUND", 4, 4), (26.5, -41.5, "H2SO4 BUND", 4, -3), (31.0, -42.8, "LIME", 4, -5),
                            (31.0, -37.0, "HCN SCRUBBER", 6, 7), (51.4, -41.8, "NaCN PUMP", 3, -5)):
        P.note(u, v, t, dx, dy, size=1.3)
    P.section_mark("A", ROW1, "h", 22.7, 57.1, (0, 1))
    P.section_mark("B", ROW2, "h", 22.7, 57.1, (0, 1))
    P.section_mark("C", RX3[0], "v", -45.8, -21.7, (-1, 0))
    sh.north_arrow(372, 540, r=6.0)

    a_items = trim(allit, (22.5, ROW1 - 0.1, 58.5, -21.0)) + slab
    A = View(sh, a_items, "elev", (22.6, 57.2, -0.5, 8.0), 200, (402, 500), cutc=("y", ROW1, ">"),
             title="SECTION A-A", sub="through the reactor row and the Cu2S thickener, looking north")
    A.chain([R1[0][1], R1[1][1], R1[2][1], TH1[0]], 0.0, -5.0)
    A.el(57.0, FPP[4], "EL +3.200", side="left", size=1.2)
    A.el(48.0, 7.13, "EL +7.130", side="right", size=1.2)
    b_items = drop(trim(allit, (22.5, ROW2 - 0.1, 58.5, -31.0)), "600-TH-001", "bulk bags") + slab
    B = View(sh, b_items, "elev", (22.6, 57.2, -0.5, 14.6), 200, (402, 395), cutc=("y", ROW2, ">"),
             title="SECTION B-B", sub="through neutralisation, gypsum thickener and regenerated NaCN, looking north")
    B.chain([RX3[0], TH2[0], TK2[0]], 0.0, -5.0)
    B.el(31.4, 14.0, "EL +14.000 STACK", side="right", size=1.2)
    B.el(51.4, 5.8, "EL +5.800", side="right", size=1.2)
    c_items = trim(allit, (22.5, -46.5, RX3[0] + 0.1, -21.0)) + slab
    C = View(sh, c_items, "side", (-46.0, -21.5, -0.5, 14.6), 200, (402, 290), cutc=("x", RX3[0], "<"),
             title="SECTION C-C", sub="through the precipitation and neutralisation reactors, looking west")
    C.chain([ROW2, ROW1], 0.0, -5.0)
    C.el(-36.0, 14.0, "EL +14.000", side="right", size=1.2)

    rows = [
        ("600-TK-001", "SART feed tank (agitated)", "Ø3.5 x 4.0 m, open", ["600-TK-001"]),
        ("600-RX-001", "Acidification / sulphidisation", "Ø3.5 x 4.5 m, covered", ["600-RX-001"]),
        ("600-RX-002", "Cu2S precipitation reactor", "Ø3.5 x 4.5 m, covered", ["600-RX-002"]),
        ("600-TH-001", "Cu2S thickener (covered)", "Ø7 m, 3 m wall", ["600-TH-001"]),
        ("600-PP-010", "Cu2S thickener U/F pump", "filter feed / seed", ["600-PP-010"]),
        ("600-FP-001", "Cu2S filter press", "1.0 m plates, 24 ch.", ["600-FP-001"]),
        ("600-RX-003", "Neutralisation reactor (lime)", "Ø3.5 x 4.5 m, covered", ["600-RX-003"]),
        ("600-TH-002", "Gypsum thickener", "Ø7 m, 3 m wall", ["600-TH-002"]),
        ("600-TK-002", "Regenerated cyanide tank", "Ø4.0 x 4.5 m, covered", ["600-TK-002"]),
        ("600-PP-020", "Regenerated NaCN pump", "recycle to leach", ["600-PP-020"]),
        ("600-TK-010", "NaHS storage tank", "Ø2.4 x 3.0 m", ["600-TK-010"]),
        ("600-TK-011", "Sulphuric acid tank", "Ø2.4 x 3.0 m", ["600-TK-011"]),
        ("600-TK-012", "Lime slurry tank (agitated)", "Ø2.4 x 2.8 m", ["600-TK-012"]),
        ("600-SB-001", "HCN vent gas scrubber + stack", "Ø1.4 x 7 m, caustic", ["600-SB-001"]),
        ("600-CH-001", "Cu2S cake chute (rev D)", "3 bag spouts", ["600-CH-001"]),
        ("600-SP-001", "Reagent bund sump (typ. of 2)", "0.9 m pit", ["600-SP-001"]),
    ]
    y = schedule(ax, rows, 30.0, 284.0, [22, 58, 46, 52, 22])
    sh.notes(30, y - 6, [
        "Dimensions in millimetres; levels (EL) in metres above slab E (±0.000).",
        "Plant grid: E = model X, N = model Y. Measured from the 3D model - concept level.",
        "Sections are true cuts of the model: hatched = concrete, blue = steel, buff = equipment.",
        "Details: CIP-600-DE-001 (reactors, thickeners) and CIP-600-DE-002 (filter press, scrubber, reagents). GA: CIP-600-GA-001.",
    ], width=330, size=1.5)
    textblock(ax, 30, y - 40, OPEN_POINTS, size=1.4, title="REV D - OPEN POINTS CLOSED")
    render(ax, sh, "04_SART_tails.png", 400, 30, 240, "3D VIEW - SART and tails area (renders/04_SART_tails.png)")
    textblock(ax, 698, 545, [
        "*Row 1 (N -28.000)",
        "Feed tank, acidification and precipitation",
        "   reactors Ø3 500 at 5 000 c/c (E 27 / 32 / 37)",
        "   on 300 plinths; reactor tops EL +4.800",
        "Cu2S thickener Ø7 000 at E 47.000, N -27.500,",
        "   wall EL +2.000 to +5.000, drive EL +7.130",
        "Filter press platform 5 000 x 4 000, EL +3.200,",
        "   stair from the south, cake chute to bags below",
        "*Row 2 (N -38.000)",
        "Neutralisation reactor at E 37.000",
        "Gypsum thickener Ø7 000 at E 47.000, bridge",
        "   EL +5.800 to the east",
        "Regenerated NaCN tank Ø4 000 at E 54.000",
        "*Reagents and scrubber",
        "NaHS / H2SO4 Ø2 400 at E 26.500 in separate",
        "   5 200 x 4 400 / 4 500 x 1 000 bunds",
        "Lime slurry tank Ø2 400 at E 31.000",
        "HCN scrubber Ø1 400 at E 31.000, N -37.000,",
        "   stack EL +14.000",
    ], size=1.4, title="LAYOUT AND LEVELS")
    textblock(ax, 698, 420, [
        "Feed: tails thickener O/F ~50 m³/h",
        "Acidify to pH 4.5 (H2SO4), NaHS dose",
        "   -> Cu2S + HCN in solution",
        "Cu2S seed recycle from the thickener U/F",
        "Cu2S cake 60-70 % Cu (copper product 2)",
        "Lime to pH 10.5: CN- regenerated, gypsum",
        "Regenerated NaCN solution to leach",
        "Reactors and Cu2S thickener covered and",
        "   vented to the caustic scrubber",
        "HCN at the stack < 4.7 ppm",
    ], size=1.4, title="DESIGN DATA")
    save(sh, no, "sart_dimensioned")


# ================================================================================================ CIP-600-DE-001
def sheet_de1():
    no = "CIP-600-DE-001"
    sh = Sheet("A1")
    sh.title_block("SART - REACTOR AND THICKENER DETAILS", "Reactor train, Cu2S thickener and filter press, neutralisation row, typical reactor",
                   no, "AS SHOWN", "1 of 2", discipline="MECHANICAL", revs=FIRST_C)
    ax = sh.ax
    ax.text(30, 580, "SART (AREA 600) - REACTOR AND THICKENER DETAILS", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")
    slab = F(["Slab E"])
    steel = ["600 - concrete", "600 - grating", "600 - structural steel"]

    # D1 reactor train
    header(ax, 30, 562, 300, "D1   SART REACTOR TRAIN (ROW N -28.000)")
    r_items = drop(F(["600-TK-001", "600-RX-001", "600-RX-002", "L-600-02"]) + F(steel, (24.5, -30.2, 39.5, -25.8))) + slab
    S1 = View(sh, r_items, "elev", (24.6, 39.4, -0.5, 7.4), 100, (40, 448), cutc=("y", ROW1, ">"), title="D1-A  SECTION (LOOKING NORTH)")
    S1.chain([x for _, x, _, _ in R1], 0.0, -5.0)
    S1.dim(35.25, 38.75, 2.0, 0.0, text="Ø3 500")
    S1.chain([0.0, 0.3, 4.8], 38.75, 4.0, orient="v", texts=["300", "4 500"])
    S1.dim(0.3, 4.3, 25.25, -4.0, orient="v", text="4 000")
    S1.el(24.8, 4.3, "EL +4.300", side="right", size=1.2)
    S1.note(34.5, 3.7, "GRAVITY TRANSFER", 0, 9, size=1.2)
    P1 = View(sh, drop(F(["600-TK-001", "600-RX-001", "600-RX-002"]) + F(steel, (24.5, -30.2, 39.5, -25.8))), "plan",
              (24.6, 39.4, -30.4, -25.6), 100, (40, 384), title="D1-B  PLAN")
    textblock(ax, 200, 525, [
        "*Feed tank Ø3 500 x 4 000, open, agitated",
        "Reactors Ø3 500 x 4 500, covered (HCN), on",
        "   300 plinths, tops EL +4.800, 5 000 c/c",
        "RX-001: H2SO4 to pH 4.5 + NaHS",
        "RX-002: Cu2S growth with seed recycle",
        "Overflow cascade by gravity; vents to",
        "   the scrubber (L-600-14)",
        "Roof access by ladder to a platform at",
        "   EL +4.900 on each reactor",
    ], size=1.4, title="DATA")

    # D2 Cu2S thickener + filter press
    header(ax, 340, 562, 486, "D2   Cu2S THICKENER 600-TH-001 (COVERED) AND FILTER PRESS 600-FP-001")
    t_items = drop(F(["600-TH-001", "600-FP-001", "600-PP-010", "600 Cu2S", "600-CH-001"]) + F(steel, (42.3, -32.0, 57.0, -22.8))) + slab
    S2 = View(sh, t_items, "elev", (42.4, 57.0, -0.5, 7.6), 100, (352, 446), cutc=("y", TH1[1], ">"), title="D2-A  SECTION (LOOKING NORTH)")
    S2.dim(43.5, 50.5, 0.6, 0.0, ea=2.0, eb=2.0, text="Ø7 000")
    S2.dim(2.0, 5.0, 43.5, -4.0, orient="v", text="3 000")
    S2.el(42.6, 2.0, "EL +2.000", side="right", size=1.2)
    S2.el(48.0, 7.13, "EL +7.130 DRIVE", side="right", size=1.2)
    S2.dim(FP[0], FP[1], FP[5], 3.0, text="4 200 PRESS")
    S2.dim(FPP[0], FPP[1], 0.0, -5.0, text="5 000 PLATFORM")
    S2.el(56.8, FPP[4], "EL +3.200", side="left", size=1.2)
    P2 = View(sh, t_items, "plan", (42.4, 57.0, -32.0, -22.8), 100, (520, 438), title="D2-B  PLAN")
    textblock(ax, 352, 428, [
        "*Covered thickener Ø7 000 x 3 000 wall from EL +2.000, 9° floor, roof to EL +5.630, rake drive EL +7.130",
        "Underflow pump 600-PP-010: Cu2S seed recycle to RX-002 and filter feed; overflow to neutralisation (L-600-04)",
        "Filter press 4 200 x 1 800, 24 chambers of 1 000 plates at 130 pitch, on a 5 000 x 4 000 platform at EL +3.200",
        "Cake (60-70 % Cu) drops through a 3 400 x 1 400 deck opening and chute 600-CH-001 into bulk bags under the press (rev D)",
    ], size=1.4)

    # D3 row 2
    header(ax, 30, 292, 360, "D3   NEUTRALISATION, GYPSUM THICKENER AND REGENERATED NaCN (ROW N -38.000)")
    n_items = drop(F(["600-RX-003", "600-TH-002", "600-TK-002", "L-600-07", "L-600-08"]) + F(steel, (34.8, -42.5, 56.5, -33.5))) + slab
    S3 = View(sh, n_items, "elev", (34.8, 56.6, -0.5, 7.8), 100, (40, 186), cutc=("y", ROW2, ">"), title="D3-A  SECTION (LOOKING NORTH)")
    S3.chain([RX3[0], TH2[0], TK2[0]], 0.0, -5.0)
    S3.dim(52.0, 56.0, 2.5, 0.0, text="Ø4 000")
    S3.dim(43.5, 50.5, 0.6, 0.0, ea=2.0, eb=2.0, text="Ø7 000")
    S3.el(51.2, 5.8, "EL +5.800 BRIDGE", side="right", size=1.2)
    S3.dim(0.3, 4.8, 56.0, 4.0, orient="v", text="4 500")
    textblock(ax, 40, 168, [
        "*Neutralisation reactor Ø3 500 x 4 500, covered; lime to pH 10.5",
        "Gypsum thickener Ø7 000 x 3 000 wall, open, bridge to the east at EL +5.800",
        "Regenerated NaCN tank Ø4 000 x 4 500, covered; pump 600-PP-020 to leach",
    ], size=1.4)

    # D4 typical covered reactor
    header(ax, 400, 292, 240, "D4   TYPICAL COVERED REACTOR 600-RX-001")
    x_items = drop(F(["600-RX-001"]) + F(steel, (29.2, -29.9, 34.4, -26.1))) + trim(slab, (29.0, -30.0, 34.5, -26.0))
    S4 = View(sh, x_items, "elev", (29.0, 34.2, -0.4, 6.9), 50, (410, 118), cutc=("y", ROW1, ">"), title="D4-A  SECTION 1:50")
    S4.dim(30.25, 33.75, 2.5, 0.0, text="Ø3 500")
    S4.chain([0.0, 0.3, 4.8, 5.08], 33.75, 4.0, orient="v", texts=["300", "4 500", "280"])
    S4.el(29.3, 4.9, "EL +4.900", side="right", size=1.2)
    S4.el(32.3, 6.78, "EL +6.780", side="right", size=1.2)
    textblock(ax, 520, 262, [
        "*Shell Ø3 500 x 4 500, conical",
        "   roof 280, on a 300 plinth",
        "Top-entry agitator and gearbox",
        "Vent to the HCN scrubber",
        "Ladder and roof platform",
        "   EL +4.900 on the west side",
    ], size=1.35)
    notes_tb(sh, "filter press, scrubber, reagents: CIP-600-DE-002")
    save(sh, no, "sart_details_1")


# ================================================================================================ CIP-600-DE-002
def sheet_de2():
    no = "CIP-600-DE-002"
    sh = Sheet("A1")
    sh.title_block("SART - FILTER, SCRUBBER, REAGENT DETAILS", "Cu2S filter press, HCN scrubber, reagent bund, regenerated NaCN tank, pump, lime",
                   no, "AS SHOWN", "2 of 2", discipline="MECHANICAL", revs=FIRST_C)
    ax = sh.ax
    ax.text(30, 580, "SART (AREA 600) - FILTER PRESS, SCRUBBER AND REAGENT DETAILS", fontsize=pt(4.6), fontweight="bold", color=ACCENT,
            va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")
    slab = F(["Slab E"])
    steel = ["600 - concrete", "600 - grating", "600 - structural steel"]

    # D5 filter press
    header(ax, 30, 562, 300, "D5   Cu2S FILTER PRESS 600-FP-001 AND PLATFORM")
    f_items = drop(F(["600-FP-001", "600 Cu2S", "600-CH-001"]) + F(steel, (50.8, -34.2, 57.0, -25.2))) + trim(slab, (50.5, -34.5, 57.5, -25.0))
    S5 = View(sh, f_items, "elev", (50.8, 57.0, -0.3, 5.6), 50, (40, 418), cutc=("y", -27.5, ">"), title="D5-A  SECTION (LOOKING NORTH)")
    S5.dim(FPP[0], FPP[1], 0.0, -5.0, text="5 000")
    S5.dim(FP[0], FP[1], FP[5], 3.0, text="4 200")
    S5.dim(52.57, 55.62, 4.75, 0.0, ea=4.75, eb=4.75, text="24 x 130")
    S5.el(56.8, FPP[4], "EL +3.200", side="left", size=1.2)
    S5.el(56.3, FP[5], "EL +5.000", side="left", size=1.2)
    S5.dim(HOLE[0], HOLE[2], 1.6, 0.0, ea=1.6, eb=1.6, text="3 400 CHUTE")
    S5.el(51.0, 1.6, "EL +1.600", side="right", size=1.2)
    P5 = View(sh, f_items, "plan", (50.8, 57.0, -31.8, -25.2), 50, (182, 400), title="D5-B  PLAN")
    P5.dim(FPP[2], FPP[3], FPP[1], 4.0, orient="v", text="4 000")
    P5.dim(HOLE[0], HOLE[2], FPP[2], -3.0, ea=HOLE[1], eb=HOLE[1], text="3 400 OPENING")
    E5 = View(sh, f_items, "side", (-34.2, -25.0, -0.3, 5.3), 100, (182, 322), title="D5-C  STAIR (LOOKING WEST)")
    E5.dim(STAIR[1], STAIR[2], 0.0, -4.0, text="4 250")
    E5.el(-25.2, FPP[4], "EL +3.200", side="left", size=1.15)
    textblock(ax, 40, 398, [
        "*Press frame 4 200 x 1 800 x 1 800",
        "24 chambers, 1 000 plates at 130 pitch",
        "Platform 5 000 x 4 000 at EL +3.200",
        "   on 4 columns; ladder on the west side",
        "Rev D: deck opening 3 400 x 1 400 and cake",
        "   chute to 3 bulk bags under the press",
        "Stair 17 risers 188 / 250 (37°) from the south;",
        "   ladder kept as the second escape",
    ], size=1.35, title="DATA")

    # D6 scrubber
    header(ax, 340, 562, 240, "D6   HCN VENT GAS SCRUBBER 600-SB-001")
    s_items = drop(F(["600-SB-001", "L-600-14"]) + F(steel, (29.8, -38.0, 33.4, -36.0))) + trim(slab, (29.0, -38.5, 34.5, -35.5))
    S6 = View(sh, s_items, "elev", (29.4, 34.2, -0.3, 14.4), 100, (352, 385), cutc=("y", SCR[1], ">"), title="D6-A  SECTION")
    S6.dim(30.3, 31.7, 4.0, 0.0, text="Ø1 400")
    S6.chain([0.5, 7.5, 8.0, 14.0], 31.7, 5.0, orient="v", texts=["7 000", "500", "6 000"])
    S6.el(31.4, 14.0, "EL +14.000", side="right", size=1.2)
    textblock(ax, 412, 525, [
        "*Packed column Ø1 400 x 7 000",
        "Caustic (NaOH) scrubbing liquor",
        "Stack Ø600 to EL +14.000",
        "HCN < 4.7 ppm at the stack",
        "Vents from RX-001 / 002 / 003",
        "   and the Cu2S thickener (L-600-14)",
        "Fan and sump box 1 200 x 1 000",
        "Caged ladder to EL +7.400",
    ], size=1.35, title="DATA")

    # D7 reagent bund
    header(ax, 590, 562, 236, "D7   SART REAGENT TANKS - SEGREGATED BUNDS")
    g_items = drop(F(["600-TK-010", "600-TK-011", "600-SP-00"]) + F(["600 - concrete"], (23.0, -44.4, 28.6, -34.8))) + trim(slab, (22.5, -44.8, 29.0, -34.5))
    bn, ba = BUNDS["NaHS"], BUNDS["H2SO4"]
    S7 = View(sh, g_items, "side", (-44.5, -34.7, -1.6, 3.9), 100, (600, 470), cutc=("x", 26.5, "<"), title="D7-A  SECTION (LOOKING WEST)")
    S7.chain([RTK[1][2], RTK[0][2]], 0.0, -5.0)
    S7.dim(ba[2], ba[3], 0.0, -10.0, ea=1.0, eb=1.0, text="4 500")
    S7.dim(bn[2], bn[3], 0.0, -10.0, ea=1.0, eb=1.0, text="4 400")
    S7.dim(-42.7, -40.3, 3.55, 3.0, text="Ø2 400")
    S7.dim(0.25, 3.25, -35.8, 3.0, orient="v", text="3 000")
    S7.dim(0.0, 1.0, ba[2], -3.0, orient="v", text="1 000")
    for tg, nm, y_ in RTK:
        S7.note(y_, 2.0, nm, 0, 0, size=1.2, ha="center")
    P7 = View(sh, g_items, "plan", (23.0, 28.6, -44.5, -34.7), 100, (760, 434), title="D7-B  PLAN")
    P7.dim(bn[0], bn[1], bn[3], 3.0, text="5 200")
    textblock(ax, 600, 452, [
        "*NaHS and H2SO4 Ø2 400 x 3 000",
        "   (%.1f m³) on 250 plinths" % RTANK,
        "Rev D: separate bunds (no H2S on a spill)",
        "NaHS 5 200 x 4 400 x 1 000: net %.1f m³" % NET["NaHS"],
        "H2SO4 5 200 x 4 500 x 1 000: net %.1f m³" % NET["H2SO4"],
        "Each >= %.1f m³ (110 %% of one tank);" % NEED,
        "   own sump and pump (600-SP-001 / -002)",
    ], size=1.35, title="DATA")

    # D8 regenerated cyanide tank, pump, lime slurry
    header(ax, 30, 292, 420, "D8   REGENERATED NaCN TANK 600-TK-002, PUMP 600-PP-020, LIME SLURRY TANK 600-TK-012")
    k_items = drop(F(["600-TK-002"]) + F(steel, (51.5, -40.5, 56.6, -35.5))) + trim(slab, (51.0, -41.0, 57.0, -35.0))
    S8 = View(sh, k_items, "elev", (51.6, 56.4, -0.3, 7.0), 50, (40, 120), cutc=("y", ROW2, ">"), title="D8-A  NaCN TANK 1:50")
    S8.dim(52.0, 56.0, 2.5, 0.0, text="Ø4 000")
    S8.chain([0.0, 0.3, 4.8], 56.0, 4.0, orient="v", texts=["300", "4 500"])
    S8.el(52.2, 6.86, "EL +6.860", side="right", size=1.2)
    p_items = F(["600-PP-020"]) + trim(F(["600 - concrete"]), (50.3, -42.4, 52.7, -41.2)) + trim(slab, (50.0, -43.0, 53.0, -41.0))
    S8b = View(sh, p_items, "elev", (50.3, 52.7, -0.4, 1.6), 25, (150, 160), cutc=("y", -41.8, ">"), title="D8-B  NaCN PUMP 1:25")
    S8b.dim(50.59, 52.42, 0.0, -5.0, text="1 830")
    S8b.dim(0.25, 1.31, 52.42, 4.0, orient="v", text="1 060")
    l_items = drop(F(["600-TK-012"]) + F(steel, (29.5, -43.9, 32.5, -41.6))) + trim(slab, (29.0, -44.5, 33.0, -41.0))
    S8c = View(sh, l_items, "elev", (29.3, 32.7, -0.3, 5.4), 50, (270, 140), cutc=("y", LIME[1], ">"), title="D8-C  LIME SLURRY 1:50")
    S8c.dim(29.8, 32.2, 1.5, 0.0, text="Ø2 400")
    S8c.dim(0.3, 3.1, 32.2, 4.0, orient="v", text="2 800")
    S8c.el(29.5, 3.55, "EL +3.550", side="right", size=1.2)
    textblock(ax, 150, 140, [
        "*Regenerated NaCN Ø4 000 x 4 500 (56.5 m³), covered",
        "Pump 600-PP-020: NaCN recycle to leach (L-600-09)",
        "Lime slurry Ø2 400 x 2 800, agitated, to RX-003",
    ], size=1.35)
    notes_tb(sh, "reactors, thickeners: CIP-600-DE-001")
    save(sh, no, "sart_details_2")


SHEETS = [("CIP-600-GA-002", sheet_ga), ("CIP-600-DE-001", sheet_de1), ("CIP-600-DE-002", sheet_de2)]
for no_, fn_ in SHEETS:
    if DL.ONLY and no_ not in DL.ONLY:
        continue
    try:
        fn_()
    except Exception:
        import traceback
        log("FAILED", no_, traceback.format_exc())
DL.LOG.close()
