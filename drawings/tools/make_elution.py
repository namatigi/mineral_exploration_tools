# -*- coding: utf-8 -*-
"""
Elution (400), carbon regeneration (410) and gold room (420) - dimensioned detail drawings (A1), generated from the 3D model
CIP_Au_Cu_Plant.FCStd:

  CIP-400-GA-002  dimensioned arrangement: plan 1:200, sections A-A (elution tower + gold room, looking north) 1:200,
                  B-B (regeneration kiln, looking north) 1:100, C-C (elution column + kiln, looking west) 1:200,
                  component schedule, 3D view, design data and open points
  CIP-400-DE-001  elution details: elution tower + columns, strip solution circuit (heater, HXs, BST, PET),
                  reagent tanks + bund, loaded carbon screen
  CIP-400-DE-002  regeneration and gold room details: kiln + carbon handling, gold room plan + section, EW cell,
                  smelting furnace + fume stack, ILR EW cell

Every dimension is measured from the model (component bounding boxes) or taken from the generator constants that built it.
Run with freecadcmd (see run_elution.sh).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detail_lib import *  # noqa: E402,F401,F403
import detail_lib as DL  # noqa: E402

DL.init_log("make_elution.log")

# generator constants (cip_au_cu_plant.py, areas 400 / 410 / 420)
TOWER = (46.0, 56.0, -9.0, -1.0)                     # elution tower platform x0, x1, y0, y1
TOWER_LV = [4.5, 9.0, 13.5]
TCOL_X, TCOL_Y = [46.1, 51.0, 55.9], [-8.9, -1.1]
AW = (48.5, -5.0, 5.0, 1.8, 6.5, 1.6)                # acid wash column: x, y, shell bottom, D, shell H, cone H
EC = (53.5, -5.0, 4.0, 1.4, 9.0, 1.2)                # elution column
STAIR = (46.4, 52.4, -9.75, 4.5, 24)                 # flight x0, x1, y (flights 1 and 3), rise, risers (rev C: 3 flights)
STAIR_Y2 = -11.0                                     # flight 2 (westward) centre line
KILN = (47.0, 59.0, 6.0, 4.2, 3.8, 1.1)              # x0, x1, y, axis EL feed / discharge, D
GR = (64.0, 78.0, -6.0, 6.0, 6.0, 7.5)               # gold room x0, x1, y0, y1, eaves, ridge
GR_FRAMES = [64.0 + 0.15 + (14.0 - 0.3) * i / 3 for i in range(4)]
SLAB = (43.0, 82.0, -18.0, 14.0)
# rev C bunds: x0, x1, y0, y1, wall h, wall t, [(plinth r, tank r)], sump side
BUNDS = {"A": (57.2, 63.0, -8.0, 0.2, 0.6, 0.25, [(1.5, 1.2)] * 2, 0.9),     # cold-cyanide Cu strip + caustic
         "B": (57.2, 63.0, 0.5, 4.3, 1.0, 0.25, [(1.5, 1.2)], 0.9),          # hydrochloric acid on its own
         "C": (59.0, 70.5, -17.5, -9.0, 1.0, 0.25, [(2.05, 1.75)] * 2, 1.2)}  # BST + PET
RTK = [("400-TK-005", -6.0), ("400-TK-004", -2.0), ("400-TK-003", 2.4)]   # reagent tanks at x 60, D2.4 x H3.0 on 0.25 plinths
SOL_H = 6.5                                          # BST / PET height (rev C, was 4.0)
FIRST = [("B", "2026-12-13", "First issue for concept review", "AI")]
SKIP = ("handrails", "slurry level", "clarified", "froth", "Haul truck tipping", "Haul truck tyres", "ROM in bin")
BASE = ["400", "410", "420", "Slab D"]


def F(prefixes, region=None):
    its = find(prefixes, SKIP)
    return trim(its, region) if region else its


def drop(items, *words):
    return [it for it in items if not any(w in it[0] for w in words)]


def zcut(items, z):
    """keep the part of each shape below level z (m): plan sections"""
    zz = z * 1000.0
    hs = Part.makeBox(2 * DL.BIG, 2 * DL.BIG, DL.BIG, V(-DL.BIG, -DL.BIG, zz - DL.BIG))
    out = []
    for lab, shp in items:
        b = shp.BoundBox
        if b.ZMin >= zz:
            continue
        if b.ZMax <= zz:
            out.append((lab, shp))
            continue
        r = DL._common(shp, hs, lab)
        if r is not None:
            out.append((lab, r))
    return out


def bund_net(key):
    """net bund capacity (m3): interior x wall height, less plinths, sump kerb and the other tanks below the wall top"""
    x0, x1, y0, y1, h, t, tanks, sp = BUNDS[key]
    gross = (x1 - x0 - 2 * t) * (y1 - y0 - 2 * t) * h
    plinths = sum(math.pi * rp ** 2 * 0.25 for rp, _ in tanks)
    others = sum(math.pi * rt ** 2 * (h - 0.25) for _, rt in tanks[1:])
    return gross - plinths - others - sp * sp * 0.2


RTANK = math.pi * 1.2 ** 2 * 3.0
BST_V = math.pi * 1.75 ** 2 * SOL_H
NET = {k: bund_net(k) for k in BUNDS}
NEED = {"A": 1.1 * RTANK, "B": 1.1 * RTANK, "C": 1.1 * BST_V}
for k_ in BUNDS:
    log("bund %s net %.1f m3, need %.1f m3" % (k_, NET[k_], NEED[k_]))
    assert NET[k_] >= NEED[k_], k_


def schedule(ax, rows, tx, ty, cw, title="COMPONENT SCHEDULE - from the 3D model", rh=5.2):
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


OPEN_POINTS = [
    "*1  Reagent bunds segregated",
    "HCl 400-TK-003 now has its own 1 000 high bund (net %.1f m³);" % NET["B"],
    "   cyanide Cu strip + caustic share a 600 high bund (net %.1f m³)." % NET["A"],
    "   Both exceed %.1f m³ (110 %% of one %.1f m³ tank); own sumps." % (NEED["A"], RTANK),
    "*2  Strip solution tanks bunded",
    "BST / PET in an 11 500 x 8 500 x 1 000 bund (net %.0f m³ vs" % NET["C"],
    "   %.1f m³ required) with sump pump 400-SP-001." % NEED["C"],
    "*3  Elution tower stair to EL +13.500",
    "Three flights of 24 risers 187.5 / going 250 (36.9°) with",
    "   landings; the caged ladder stays as a second escape route.",
    "*4  Pregnant eluate tank enlarged",
    "PET and BST now Ø3 500 x 6 500 = %.1f m³, ~6 bed volumes" % BST_V,
    "   of the 5 t column: each holds a full AARL strip.",
]


# ================================================================================================ CIP-400-GA-002
def sheet_ga():
    no = "CIP-400-GA-002"
    sh = Sheet("A1")
    sh.title_block("ELUTION AND GOLD ROOM - DIMENSIONED GA",
                   "Plan, sections A-A, B-B and C-C, component schedule with dimensions and levels", no, "AS SHOWN", "1 of 1",
                   discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "ELUTION (400), CARBON REGENERATION (410) AND GOLD ROOM (420) - DIMENSIONED ARRANGEMENT", fontsize=pt(4.2),
            fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Loaded carbon from CIP-1 > carbon screen > acid wash > cold-cyanide Cu pre-strip > AARL elution (120 °C) > "
                     "kiln regeneration (750 °C) > sizing > CIP-6.  Eluate > gold room EW > calcine > smelt > doré.  "
                     "Dimensions in mm, levels in m.", fontsize=pt(1.9), color=GREY, va="top")
    allit = F(BASE)
    reg = (42.0, -21.0, 83.0, 23.5)
    P = View(sh, drop(trim(allit, reg), "roof"), "plan", (reg[0], reg[2], reg[1], reg[3]), 200, (46, 306), title="PLAN")
    P.dim(SLAB[0], SLAB[1], 23.0, 2.0, ea=SLAB[3], eb=SLAB[3], text="39 000 SLAB D")
    P.chain([SLAB[0], TOWER[0], TOWER[1], GR[0], GR[1], SLAB[1]], SLAB[2], -4.0, ext=[SLAB[2]] * 5)
    P.dim(SLAB[2], SLAB[3], SLAB[1], 4.0, orient="v", ea=SLAB[1], eb=SLAB[1], text="32 000 SLAB D")
    P.chain(TCOL_X, TOWER[3], 3.0, ext=[TOWER[3]] * 2)
    P.dim(TOWER[2], TOWER[3], TOWER[0], -3.0, orient="v", ea=TOWER[0], eb=TOWER[0], text="8 000")
    P.dim(GR[0], GR[1], GR[3], 3.0, ea=GR[3], eb=GR[3], text="14 000 GOLD ROOM")
    P.dim(GR[2], GR[3], GR[1], 3.0, orient="v", ea=GR[1], eb=GR[1], text="12 000")
    P.dim(KILN[0], KILN[1], 7.1, 4.0, ea=6.6, eb=6.6, text="12 000 KILN")
    P.dim(62.0, 67.0, -13.75, -3.0, text="5 000")
    bc = BUNDS["C"]
    P.dim(bc[0], bc[1], bc[2], 2.0, ea=bc[2], eb=bc[2], text="11 500 BUND")
    P.dim(bc[2], bc[3], bc[1], 3.0, orient="v", ea=bc[1], eb=bc[1], text="8 500")
    for u, v, t, dx, dy in ((47.4, -8.0, "ELUTION TOWER", -4, -14), (AW[0], AW[1], "ACID WASH", -10, 8), (EC[0], EC[1], "ELUTION COL.", 4, 9),
                            (49.6, -13.0, "ELUTION HEATER", -6, -8), (56.0, -13.0, "HXs", 2, -8), (62.0, -12.0, "BST", 0, -12),
                            (67.0, -12.0, "PET", 4, -10), (60.0, -4.0, "CN / NaOH BUND", 3, -3), (60.0, 2.4, "HCl BUND", 4, 3),
                            (49.4, -11.0, "STAIR TO EL +13.500", -8, -12), (53.0, 6.0, "REGENERATION KILN", -6, -9),
                            (45.9, 6.0, "FEED SCREEN", -2, 9), (62.5, 9.0, "SIZING SCREEN", 3, 3), (62.5, 11.5, "REGEN. C TANK", 4, 4),
                            (68.5, -2.5, "EW CELLS", 3, -5), (74.5, 2.5, "SMELTING", 2, 7), (77.0, -5.0, "SAFE", 3, 2),
                            (57.0, 20.0, "E-HOUSE 400-EH-001", 0, 9), (66.0, 20.0, "TRANSFORMER", 4, 6)):
        P.note(u, v, t, dx, dy, size=1.3)
    P.section_mark("A", -5.0, "h", 42.6, 82.6, (0, 1))
    P.section_mark("B", 6.0, "h", 42.6, 65.0, (0, 1))
    P.section_mark("C", EC[0], "v", -20.5, 15.5, (-1, 0))
    sh.north_arrow(372, 530, r=6.0)
    textblock(ax, 262, 506, [
        "*Elution (400)",
        "Tower 10 000 x 8 000, decks EL +4.500 / +9.000 / +13.500",
        "Columns at E 48.500 / 53.500, N -5.000 (5 000 c/c)",
        "Stair to EL +13.500: 3 flights of 24 risers (36.9°)",
        "Heater and HXs on N -13.000",
        "BST / PET Ø3 500 x 6 500 at E 62.000 / 67.000, N -12.000",
        "   in an 11 500 x 8 500 x 1 000 bund with sump",
        "Reagents at E 60.000 in two bunds: CN / NaOH 5 800 x",
        "   8 200 x 600 and HCl 5 800 x 3 800 x 1 000",
        "*Regeneration (410)",
        "Kiln 12 000 long on N 6.000, axis EL +4.200 > +3.800",
        "Feed screen platform EL +7.200",
        "Sizing screen platform EL +3.600",
        "*Gold room (420)",
        "14 000 x 12 000, eaves EL +6.000, ridge EL +7.500",
        "Fume stack EL +9.500; 8 000 east of the tower",
        "*Slab D",
        "39 000 x 32 000 (E 43 to 82, N -18 to 14)",
    ], size=1.4, title="LAYOUT AND LEVELS")

    a_items = drop(trim(F(["400", "420", "Slab D"]), (42.0, -5.2, 83.0, 6.5)), "400-EH", "400-TX")
    A = View(sh, a_items, "elev", (43.0, 82.5, -0.5, 15.5), 200, (402, 470), cutc=("y", -5.0, ">"),
             title="SECTION A-A", sub="through the elution columns and the gold room, looking north")
    A.chain([TOWER[0], TOWER[1], GR[0], GR[1]], 0.0, -5.0)
    for z in TOWER_LV:
        A.el(TOWER[1] + 0.2, z, None, side="right", size=1.25)
    A.el(GR[1] + 0.3, GR[4], "EL +6.000 EAVES", side="right", size=1.25)
    A.el(GR[1] + 0.3, GR[5], "EL +7.500 RIDGE", side="right", size=1.25)
    c_items = drop(trim(F(["400", "410", "Slab D"]), (42.0, -18.5, EC[0] + 0.1, 14.5)), "400-EH", "400-TX")
    C = View(sh, c_items, "side", (-18.5, 14.5, -0.5, 15.5), 200, (402, 368), cutc=("x", EC[0], "<"),
             title="SECTION C-C", sub="through the elution column and the kiln, looking west")
    C.chain([-13.0, EC[1], KILN[2]], 0.0, -5.0)
    C.dim(TOWER[2], TOWER[3], 13.5, 4.0, text="8 000 TOWER")
    for z in TOWER_LV:
        C.el(-0.6, z, None, side="right", size=1.2)
    b_items = trim(F(["410", "Slab D"]), (42.0, 5.9, 65.0, 14.0))
    B = View(sh, b_items, "elev", (43.6, 64.4, -0.5, 9.3), 100, (402, 226), cutc=("y", KILN[2], ">"),
             title="SECTION B-B", sub="through the regeneration kiln, looking north")
    B.dim(KILN[0], KILN[1], 0.0, -5.0, ea=3.2, eb=2.8, text="12 000 KILN")
    B.el(44.4, 7.2, "EL +7.200 FEED SCREEN", side="right", size=1.25)
    B.el(63.8, 3.6, "EL +3.600", side="right", size=1.25)

    rows = [
        ("400-SC-001", "Loaded carbon screen", "1.2 x 2.4 m, 4°", ["400-SC-001"]),
        ("400-CO-001", "Acid wash column (FRP)", "Ø1.8 x 6.5 m, 5 t C", ["400-CO-001"]),
        ("400-CO-002", "Elution column (AARL)", "Ø1.4 x 9 m, 120 °C", ["400-CO-002"]),
        ("400", "Elution tower steel (3 decks)", "10 x 8 m", ["400 - structural steel"]),
        ("400-HT-001", "Elution heater (thermal oil)", "1.2 MW, diesel", ["400-HT-001"]),
        ("400-HX-001", "Recovery heat exchanger", "gasketed plate", ["400-HX-001"]),
        ("400-HX-002", "Primary heat exchanger", "gasketed plate", ["400-HX-002"]),
        ("400-TK-001", "Barren strip solution tank", "Ø3.5 x 6.5 m, 62.5 m³", ["400-TK-001"]),
        ("400-TK-002", "Pregnant eluate tank", "Ø3.5 x 6.5 m, 62.5 m³", ["400-TK-002"]),
        ("400-TK-003", "Hydrochloric acid tank", "Ø2.4 x 3.0 m", ["400-TK-003"]),
        ("400-TK-004", "Caustic soda tank", "Ø2.4 x 3.0 m", ["400-TK-004"]),
        ("400-TK-005", "Cold-cyanide Cu strip tank", "Ø2.4 x 3.0 m", ["400-TK-005"]),
        ("400-SP-001", "Strip bund sump + pump (typ. of 3)", "1.2 m pit", ["400-SP-001"]),
        ("410-KN-001", "Rotary regeneration kiln", "Ø1.1 x 12 m, 750 °C", ["410-KN-001"]),
        ("410-SC-001", "Kiln feed dewatering screen", "0.9 x 1.8 m", ["410-SC-001"]),
        ("410-TK-001", "Carbon quench tank", "1.6 m cube", ["410-TK-001"]),
        ("410-SC-002", "Regen. carbon sizing screen", "0.9 x 1.8 m, 1.2 mm", ["410-SC-002"]),
        ("410-TK-002", "Regenerated carbon tank", "Ø2.2 x 2.6 m", ["410-TK-002"]),
        ("410-PP-001", "Regenerated carbon pump", "to CIP-6", ["410-PP-001"]),
        ("420-BD-001", "Gold room (secure)", "14 x 12 m, eaves 6 m", ["420-BD-001 Gold room (secure) - walls"]),
        ("420-EW-001", "EW cell (typ. of 2)", "3.0 m³, 9 cathodes", ["420-EW-001"]),
        ("420-EW-003", "ILR EW cell", "1.5 m³, 6 cathodes", ["420-EW-003"]),
        ("420-RC-001", "EW rectifier (typ.)", "1 500 A", ["420-RC-001"]),
        ("420-OV-001", "Calcining oven", "EW sludge", ["420-OV-001"]),
        ("420-FN-001", "Induction furnace + fume stack", "100 kW, 60 L", ["420-FN-001", "420 furnace"]),
        ("420-SF-001", "Bullion safe", "", ["420-SF-001"]),
        ("400-EH-001", "E-house (MCC)", "10 x 4 m", ["400-EH-001"]),
    ]
    y = schedule(ax, rows, 30.0, 282.0, [22, 58, 46, 52, 22])
    sh.notes(30, y - 6, [
        "Dimensions in millimetres; levels (EL) in metres above slab D (±0.000).",
        "Plant grid: E = model X, N = model Y. Measured from the 3D model - concept level.",
        "Sections are true cuts of the model: hatched = concrete, blue = steel, buff = equipment.",
        "Details: CIP-400-DE-001 (elution) and CIP-400-DE-002 (regeneration, gold room). GA: CIP-400-GA-001.",
    ], width=330, size=1.5)
    render(ax, sh, "05_elution_regen_goldroom.png", 400, 30, 240, "3D VIEW - elution, regeneration and gold room (renders/05_elution_regen_goldroom.png)")
    textblock(ax, 698, 545, [
        "Carbon batch 5 t per day from CIP-1",
        "Acid wash 3 % HCl (Ca / Mg scale)",
        "Cold-cyanide Cu pre-strip, then AARL",
        "   elution at 120 °C",
        "Elution heater 1.2 MW (thermal oil)",
        "Kiln 250 kg/h at 750 °C, ~20 h/d",
        "Regenerated carbon screened at 1.2 mm,",
        "   pumped to CIP-6",
        "Gold room: EW > calcine > smelt > doré",
        "Induction furnace 100 kW, 60 L crucible",
        "ILR eluate to its own EW cell 420-EW-003",
        "BST / PET %.1f m³ each (~6 bed volumes)" % BST_V,
    ], size=1.45, title="DESIGN DATA")
    textblock(ax, 698, 462, OPEN_POINTS, size=1.35, title="REV C - OPEN POINTS CLOSED")
    save(sh, no, "elution_goldroom_dimensioned")


# ================================================================================================ CIP-400-DE-001
def sheet_de1():
    no = "CIP-400-DE-001"
    sh = Sheet("A1")
    sh.title_block("ELUTION - COMPONENT DETAILS", "Elution tower and columns, strip solution circuit, reagent tanks and bund, carbon screen",
                   no, "AS SHOWN", "1 of 2", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "ELUTION (AREA 400) - COMPONENT DETAILS", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")

    # D1 elution tower
    header(ax, 30, 562, 300, "D1   ELUTION TOWER - ACID WASH AND ELUTION COLUMNS")
    reg1 = (44.8, -11.8, 57.6, -0.4)
    t_items = drop(F(["400-SC-001", "400-CO-001", "400-CO-002"]) + F(["400 - structural steel", "400 - grating", "400 - concrete"], reg1)
                   + F(["Slab D"]))
    S1 = View(sh, t_items, "elev", (45.3, 57.7, -0.6, 15.6), 100, (40, 372), cutc=("y", AW[1], ">"), title="D1-A  SECTION (LOOKING NORTH)")
    S1.chain([AW[2] - AW[5], AW[2], AW[2] + AW[4]], AW[0] - AW[3] / 2, -4.0, orient="v", texts=["1 600", "6 500 SHELL"])
    S1.chain([EC[2] - EC[5], EC[2], EC[2] + EC[4]], EC[0] + EC[3] / 2, 4.0, orient="v", texts=["1 200", "9 000 SHELL"])
    S1.dim(AW[0] - AW[3] / 2, AW[0] + AW[3] / 2, 8.0, 0.0, text="Ø1 800")
    S1.dim(EC[0] - EC[3] / 2, EC[0] + EC[3] / 2, 7.0, 0.0, text="Ø1 400")
    S1.chain(TCOL_X, 0.0, -5.0)
    S1.dim(AW[0], EC[0], 15.3, 2.0, ea=15.05, eb=13.42, text="5 000 COLUMN CLs")
    for z in TOWER_LV:
        S1.el(56.2, z, None, side="right", size=1.25)
    P1 = View(sh, zcut(t_items, 5.2), "plan", (44.8, 57.7, -11.8, -0.4), 100, (180, 420), title="D1-B  PLAN AT EL +4.500")
    P1.chain(TCOL_X, TOWER[3], 4.0, ext=[TOWER[3]] * 2)
    P1.dim(TCOL_Y[0], TCOL_Y[1], 55.9, 4.0, orient="v", text="7 800")
    P1.dim(STAIR[0], STAIR[1], STAIR_Y2 - 0.5, -3.0, text="6 000 FLIGHT")
    P1.dim(STAIR[1], 53.6, -11.5, -3.0, text="1 200")
    P1.note(AW[0], AW[1], "ACID WASH Ø1 800", -2, 9, size=1.25)
    P1.note(EC[0], EC[1], "ELUTION Ø1 400", 2, 9, size=1.25)
    textblock(ax, 180, 398, [
        "*Tower 10 000 x 8 000, columns 4 900 x 7 800",
        "Decks EL +4.500 / +9.000 / +13.500",
        "Acid wash Ø1 800 x 6 500 shell + 1 600 cone,",
        "   FRP, shell from EL +5.000 (5 t carbon)",
        "Elution Ø1 400 x 9 000 shell + 1 200 cone,",
        "   insulated, shell from EL +4.000, 120 °C",
        "Carbon screen on the EL +13.500 deck",
        "Stair (rev C): 3 flights of 24 risers 187.5 /",
        "   going 250 (36.9°) to EL +13.500, landings",
        "   1 200 wide; caged ladder kept as 2nd escape",
    ], size=1.4, title="DATA")

    # D2 strip solution circuit
    header(ax, 340, 562, 486, "D2   STRIP SOLUTION CIRCUIT - ELUTION HEATER, HEAT EXCHANGERS, BST AND PET")
    s_items = drop(F(["400-HT-001", "400-HX-", "400-TK-001", "400-TK-002", "400-SP-001"]) + F(["400 - concrete"], (46.0, -14.5, 71.0, -9.5))
                   + F(["Slab D"]))
    S2 = View(sh, s_items, "elev", (46.2, 70.8, -0.6, 8.0), 100, (352, 448), cutc=("y", -14.2, ">"), title="D2-A  SECTION (LOOKING NORTH)")
    S2.dim(46.7, 52.5, 0.0, -5.0, text="5 800 HEATER")
    S2.chain([55.0, 57.0, 62.0, 67.0], 0.0, -5.0)
    S2.dim(65.25, 68.75, 0.25 + SOL_H + 0.2, 3.0, text="Ø3 500")
    S2.dim(0.25, 0.25 + SOL_H, 68.75, 4.0, orient="v", text="6 500")
    S2.dim(0.0, 1.0, BUNDS["C"][1], 3.0, orient="v", text="1 000 BUND")
    S2.dim(0.7, 2.5, 46.7, -3.0, orient="v", text="Ø1 800")
    S2.el(52.3, 7.5, "EL +7.500 STACK", side="right", size=1.3)
    S2.note(55.0, 1.5, "HX-001", -3, 9, size=1.25)
    S2.note(57.0, 1.5, "HX-002", 3, 9, size=1.25)
    S2.note(62.0, 3.0, "BST 400-TK-001", -2, 12, size=1.25)
    S2.note(67.0, 3.0, "PET 400-TK-002", -2, 12, size=1.25)
    p_items = drop(F(["400"]), "400-EH", "400-TX")
    P2 = View(sh, p_items, "plan", (44.6, 71.0, -18.0, 4.6), 200, (690, 425), title="D2-B  KEY PLAN, AREA 400")
    textblock(ax, 352, 428, [
        "*Barren strip solution (BST) > recovery HX > primary HX (thermal oil from the heater) > elution column at 120 °C",
        "Pregnant eluate > recovery HX (heats the incoming strip solution) > pregnant eluate tank (PET) > gold room EW",
        "BST and PET Ø3 500 x 6 500 (%.1f m³ each, ~6 bed volumes) on 250 plinths, 5 000 c/c; plate HXs 700 x 1 200 x 2 200" % BST_V,
        "Bund 11 500 x 8 500 x 1 000: net %.0f m³ vs %.1f m³ required (110 %% of one tank); sump pump 400-SP-001" % (NET["C"], NEED["C"]),
        "Heater 1.2 MW thermal oil, shell Ø1 800 x 5 000 with burner box; stack to EL +7.500",
    ], size=1.4)

    # D1-C / D1-D stair (rev C)
    header(ax, 340, 402, 486, "D1-C   ELUTION TOWER STAIR TO EL +13.500 (REV C)")
    st_items = drop(F(["400 - structural steel", "400 - grating", "400-CO-", "400-SC-001"], (44.8, -11.8, 57.0, -0.6)))
    E1 = View(sh, st_items, "elev", (44.6, 57.6, -0.5, 15.6), 250, (352, 318), title="D1-C  ELEVATION FROM SOUTH")
    for z in TOWER_LV:
        E1.el(57.0, z, None, side="right", size=1.15)
    E1.dim(STAIR[0], STAIR[1], 0.0, -4.0, text="6 000")
    P1s = View(sh, zcut(st_items, 9.4), "plan", (44.6, 57.6, -12.0, -0.6), 250, (450, 318), title="D1-D  PLAN AT EL +9.000")
    P1s.dim(45.0, 46.4, -11.5, -3.0, text="1 400")
    P1s.dim(-11.5, -7.0, 45.0, -3.0, orient="v", ea=45.0, eb=45.0, text="4 500")
    textblock(ax, 530, 384, [
        "*Switchback stair, 3 flights of 24 risers",
        "Rise 187.5, going 250 (36.9°), 2R + G = 625",
        "Flight 1: grade > EL +4.500 eastward (N -9.750)",
        "Flight 2: EL +4.500 > +9.000 westward (N -11.000)",
        "Flight 3: EL +9.000 > +13.500 eastward (N -9.750)",
        "Landings 1 200 x 2 500 (EL +4.500), 1 400 x 4 500",
        "   (EL +9.000, joins the deck west edge) and",
        "   1 200 x 1 300 (EL +13.500)",
        "Caged ladder on the east face kept as the second",
        "   means of escape from every deck",
    ], size=1.35, title="DATA")

    # D3 reagent tanks + bund
    header(ax, 30, 292, 300, "D3   ELUTION REAGENT TANKS - SEGREGATED BUNDS (REV C)")
    r_items = drop(F(["400-TK-003", "400-TK-004", "400-TK-005", "400-SP-002", "400-SP-003"]) + F(["400 - concrete"], (56.9, -8.5, 63.3, 4.6))
                   + F(["Slab D"]))
    S3 = View(sh, r_items, "side", (-8.6, 4.9, -1.5, 4.3), 100, (40, 212), cutc=("x", 60.0, "<"), title="D3-A  SECTION (LOOKING WEST)")
    S3.chain([y_ for _, y_ in RTK], 0.0, -5.0)
    ba, bb = BUNDS["A"], BUNDS["B"]
    S3.dim(ba[2], ba[3], 0.0, -10.0, ea=0.6, eb=0.6, text="8 200 CN / NaOH")
    S3.dim(bb[2], bb[3], 0.0, -10.0, ea=1.0, eb=1.0, text="3 800 HCl")
    S3.dim(-7.2, -4.8, 3.55, 3.0, text="Ø2 400")
    S3.dim(0.25, 3.25, 3.6, 3.0, orient="v", text="3 000")
    S3.dim(0.0, ba[4], ba[2], -3.0, orient="v", text="600")
    S3.dim(0.0, bb[4], bb[3], 3.0, orient="v", text="1 000")
    for tg, y_ in RTK:
        S3.note(y_, 2.0, tg, 0, 0, size=1.2, ha="center")
    P3 = View(sh, r_items, "plan", (56.9, 63.3, -8.6, 4.9), 100, (205, 140), title="D3-B  PLAN")
    P3.dim(ba[0], ba[1], bb[3], 3.0, text="5 800")
    P3.dim(ba[2], ba[3], ba[1], 4.0, orient="v", text="8 200")
    P3.dim(bb[2], bb[3], bb[1], 4.0, orient="v", text="3 800")
    textblock(ax, 40, 196, [
        "*Tanks Ø2 400 x 3 000 (%.1f m³) on 250 plinths" % RTANK,
        "Acid kept apart from cyanide (no HCN on a spill):",
        "CN / NaOH bund 5 800 x 8 200 x 600: net %.1f m³" % NET["A"],
        "HCl bund 5 800 x 3 800 x 1 000: net %.1f m³" % NET["B"],
        "Each >= %.1f m³ (110 %% of one tank); own sump" % NEED["A"],
        "   and pump (400-SP-002 / 400-SP-003)",
    ], size=1.4, title="DATA")

    # D4 loaded carbon screen
    header(ax, 340, 292, 300, "D4   LOADED CARBON SCREEN 400-SC-001")
    k_items = drop(F(["400-SC-001"]) + F(["400 - grating", "400 - structural steel"], (46.8, -6.2, 50.5, -3.8)))
    E4 = View(sh, k_items, "elev", (46.9, 50.4, 13.1, 15.4), 50, (352, 200), title="D4-A  ELEVATION 1:50")
    E4.dim(47.4, 49.8, 15.05, 3.0, text="2 400 (4°)")
    E4.el(50.2, 13.5, "EL +13.500", side="left", size=1.2)
    P4 = View(sh, k_items, "plan", (46.9, 50.4, -6.4, -3.2), 50, (450, 200), title="D4-B  PLAN 1:50")
    P4.dim(-5.6, -4.4, 49.85, 4.0, orient="v", text="1 200")
    textblock(ax, 352, 182, [
        "*Vibrating screen 1 200 x 2 400 at 4°, deck EL +13.500",
        "Dewaters loaded carbon from CIP-1; undersize returns",
        "   to CIP-1 (line L-400-01); oversize to the acid wash",
    ], size=1.4)
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, 286, [
        "Dimensions in mm; levels in m above slab D.",
        "Measured from the 3D model; concept level.",
        "Vendor drawings replace the outlines at detail design.",
        "Arrangement: CIP-400-GA-002; gold room: CIP-400-DE-002.",
    ], width=tb[2] - tb[0] - 4, size=1.4)
    save(sh, no, "elution_details")


# ================================================================================================ CIP-400-DE-002
def sheet_de2():
    no = "CIP-400-DE-002"
    sh = Sheet("A1")
    sh.title_block("KILN AND GOLD ROOM - COMPONENT DETAILS", "Kiln and carbon handling, gold room, EW cell, smelting furnace, ILR EW cell",
                   no, "AS SHOWN", "2 of 2", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "CARBON REGENERATION (410) AND GOLD ROOM (420) - COMPONENT DETAILS", fontsize=pt(4.6), fontweight="bold", color=ACCENT,
            va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")

    # D5 kiln
    header(ax, 30, 562, 420, "D5   CARBON REGENERATION KILN 410-KN-001 AND CARBON HANDLING")
    k_items = trim(F(["410", "Slab D"]), (42.0, 5.9, 65.0, 14.0))
    S5 = View(sh, k_items, "elev", (43.6, 64.4, -0.5, 9.2), 100, (40, 436), cutc=("y", KILN[2], ">"), title="D5-A  SECTION ON KILN AXIS (LOOKING NORTH)")
    S5.dim(KILN[0], KILN[1], 0.0, -5.0, ea=3.2, eb=2.8, text="12 000 KILN")
    S5.dim(50.1, 57.1, 5.23, 3.0, text="7 000 FURNACE")
    S5.dim(KILN[3] - 0.55, KILN[3] + 0.55, KILN[0], -3.0, orient="v", text="Ø1 100")
    S5.dim(59.7, 61.3, 1.6, 3.0, text="1 600")
    S5.el(44.4, 7.2, "EL +7.200", side="right", size=1.25)
    S5.el(63.8, 3.6, "EL +3.600", side="left", size=1.25)
    S5.note(53.0, 4.0, "FALL 400 (1.9°)", 0, 8, size=1.3)
    P5 = View(sh, trim(F(["410"]), (42.0, 4.0, 65.0, 14.0)), "plan", (43.2, 64.2, 4.3, 13.4), 200, (290, 482), title="D5-B  PLAN 1:200")
    P5.dim(KILN[0], KILN[1], 4.9, -3.0, text="12 000")
    P5.dim(KILN[2], 11.5, 63.6, 3.0, orient="v", ea=61.3, eb=63.6, text="5 500")
    textblock(ax, 290, 466, [
        "*Horizontal rotary kiln Ø1 100 x 12 000",
        "Electric furnace box 7 000 long, 750 °C",
        "250 kg/h (5 t/d in ~20 h); axis falls 400",
        "   from EL +4.200 (feed) to +3.800",
        "Feed: dewatering screen 0.9 x 1.8 on the",
        "   EL +7.200 platform > hopper > screw",
        "Discharge: quench tank 1.6 m cube > sizing",
        "   screen 1.2 mm (EL +3.600) > regenerated",
        "   carbon tank Ø2 200 x 2 600 > CIP-6",
    ], size=1.4, title="DATA")

    # D6 gold room
    header(ax, 460, 562, 366, "D6   GOLD ROOM 420-BD-001 (SECURE) - 14 000 x 12 000")
    g_items = F(["420"])
    P6 = View(sh, drop(g_items, "roof"), "plan", (63.4, 78.6, -6.6, 6.6), 100, (470, 400), title="D6-A  PLAN")
    P6.dim(GR[0], GR[1], GR[3], 4.0, ea=GR[3], eb=GR[3], text="14 000")
    P6.dim(GR[2], GR[3], GR[1], 4.0, orient="v", ea=GR[1], eb=GR[1], text="12 000")
    P6.chain(GR_FRAMES, GR[2], -4.0, texts=["4 567"] * 3, ext=[GR[2]] * 3)
    P6.dim(-2.5, 2.5, 66.9, -3.0, orient="v", ea=66.9, eb=66.9, text="5 000")
    for u, v, t, dx, dy in ((68.5, -2.5, "EW-001", 0, -9), (68.5, 2.5, "EW-002", 0, 9), (73.0, 0.0, "EW-003 (ILR)", 0, -7),
                            (65.2, -4.5, "RC-001", 4, 5), (65.2, 4.5, "RC-002", 4, -5), (75.8, 0.0, "RC-003", 3, 5),
                            (73.5, -3.5, "OVEN", -2, 6), (74.5, 2.5, "FURNACE", 4, 9), (77.0, -5.0, "SAFE", 3, 4),
                            (76.8, -3.4, "DORÉ", 3, 5), (71.5, -4.8, "FILTER", -4, -4)):
        P6.note(u, v, t, dx, dy, size=1.2)
    s6 = trim(F(["420", "Slab D"]), (63.0, -0.2, 79.0, 6.5))
    S6 = View(sh, s6, "elev", (63.4, 78.6, -0.5, 9.9), 100, (648, 420), cutc=("y", 0.0, ">"), title="D6-B  SECTION (LOOKING NORTH)")
    S6.dim(0.0, GR[4], GR[0], -4.0, orient="v", text="6 000")
    S6.dim(GR[4], GR[5], GR[0], -4.0, orient="v", text="1 500")
    S6.el(GR[1] - 0.2, GR[4], "EL +6.000", side="left", size=1.2)
    S6.el(71.0, GR[5], "EL +7.500", side="right", size=1.2)
    S6.el(74.9, 9.5, "EL +9.500 STACK", side="right", size=1.2)
    textblock(ax, 470, 386, [
        "*Portal frame 3 bays of 4 567, eaves EL +6.000, ridge EL +7.500",
        "EW cells 1 and 2 on N ±2.500 with rectifiers on the west wall",
        "Calcining oven, sludge filter, induction furnace and safe in the east bay",
        "Single secure building: access control, CCTV and a man-trap at detail design",
    ], size=1.4)

    # D7 EW cell
    header(ax, 30, 292, 300, "D7   ELECTROWINNING CELL 420-EW-001 (TYP. OF 2)")
    e_items = F(["420-EW-001"]) + trim(F(["Slab D"]), (66.0, -4.0, 71.0, -1.0))
    S7 = View(sh, e_items, "elev", (66.6, 70.4, -0.45, 2.6), 25, (40, 152), cutc=("y", -2.5, ">"), title="D7-A  SECTION (LOOKING NORTH) 1:25")
    S7.dim(66.9, 70.1, -0.3, -3.0, ea=0.0, eb=0.0, text="3 200 PLINTH")
    S7.dim(67.0, 70.0, 2.1, 7.0, ea=2.1, eb=2.1, text="3 000 CELL")
    S7.dim(67.3, 69.46, 2.4, 3.0, text="8 x 270 = 2 160")
    S7.chain([0.0, 0.9, 2.1], 70.1, 4.0, orient="v", texts=["900", "1 200"])
    S7.el(66.7, 2.4, "EL +2.400", side="right", size=1.2)
    S7b = View(sh, e_items, "side", (-3.5, -1.5, -0.45, 2.6), 25, (210, 152), cutc=("x", 68.5, "<"), title="D7-B  SECTION (LOOKING WEST)")
    S7b.dim(-3.25, -1.75, -0.3, -3.0, ea=0.0, eb=0.0, text="1 500")
    S7b.dim(-3.15, -1.85, 2.1, 7.0, text="1 300")
    S7b.dim(-3.05, -1.95, 2.4, 3.0, text="1 100")
    textblock(ax, 40, 134, [
        "*Cell 3 000 x 1 300 x 1 200 (3.0 m³) on a 900 plinth",
        "9 stainless-steel mesh cathodes 1 100 x 1 000 at 270 pitch",
        "Rectifier 1 500 A; eluate recirculated from the PET",
    ], size=1.4)

    # D8 smelting + ILR EW
    header(ax, 340, 292, 300, "D8   SMELTING FURNACE 420-FN-001 AND ILR EW CELL 420-EW-003")
    f_items = trim(F(["420"]), (70.4, 2.3, 79.0, 6.5))
    S8 = View(sh, f_items, "elev", (70.4, 78.4, -0.3, 9.9), 100, (350, 150), cutc=("y", 2.5, ">"), title="D8-A  SECTION ON FURNACE 1:100")
    S8.dim(73.7, 75.3, 0.0, -5.0, text="1 600")
    S8.dim(73.6, 75.4, 4.4, 3.0, ea=4.4, eb=4.4, text="1 800 HOOD")
    S8.el(75.2, 9.5, "EL +9.500", side="right", size=1.2)
    S8.el(75.4, 2.0, "EL +2.000", side="right", size=1.2)
    i_items = trim(F(["420"]), (71.6, -0.7, 76.5, 0.7))
    S8b = View(sh, i_items, "elev", (71.6, 76.5, -0.3, 2.5), 50, (450, 190), cutc=("y", 0.0, ">"), title="D8-B  ILR EW CELL 1:50")
    S8b.dim(71.9, 74.1, 0.0, -5.0, text="2 200")
    S8b.dim(75.4, 76.2, 0.0, -5.0, text="800")
    S8b.chain([0.0, 0.9, 1.9], 71.9, -4.0, orient="v", texts=["900", "1 000"])
    textblock(ax, 450, 172, [
        "*Induction furnace 100 kW, 60 L crucible",
        "Fume hood 1 800 square, stack to EL +9.500",
        "   (2 000 above the ridge)",
        "ILR EW cell 2 000 x 1 000 (1.5 m³), 6 cathodes,",
        "   own rectifier 420-RC-003",
    ], size=1.4)
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, 286, [
        "Dimensions in mm; levels in m above slab D.",
        "Measured from the 3D model; concept level.",
        "Vendor drawings replace the outlines at detail design.",
        "Arrangement: CIP-400-GA-002; elution: CIP-400-DE-001.",
    ], width=tb[2] - tb[0] - 4, size=1.4)
    save(sh, no, "regen_goldroom_details")


SHEETS = [("CIP-400-GA-002", sheet_ga), ("CIP-400-DE-001", sheet_de1), ("CIP-400-DE-002", sheet_de2)]
for no_, fn_ in SHEETS:
    if DL.ONLY and no_ not in DL.ONLY:
        continue
    try:
        fn_()
    except Exception:
        import traceback
        log("FAILED", no_, traceback.format_exc())
DL.LOG.close()
