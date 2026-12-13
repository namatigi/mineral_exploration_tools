# -*- coding: utf-8 -*-
"""
Oxide copper acid leach, CCD washing (area 250) and Cu SX-EW (area 260) - dimensioned detail drawings (A1), generated from the
3D model CIP_Au_Cu_Plant.FCStd. First issued at Rev D (the current set revision):

  CIP-250-GA-002  dimensioned arrangement: plan 1:250, sections A-A (acid leach, looking north), B-B (CCD 1 / 2, looking
                  north) and C-C (SX E2 and EW tankhouse, looking north) 1:250, component schedule, 3D views, open points
  CIP-250-DE-001  acid leach tanks, CCD thickeners, residue neutralisation, sulphuric acid storage and bund
  CIP-250-DE-002  SX mixer-settlers, EW tankhouse (plan + cross-section), typical EW cell, electrolyte circuit

Every dimension is measured from the model (component bounding boxes) or taken from the generator constants that built it.
Run with freecadcmd (see run_oxide.sh).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detail_lib import *  # noqa: E402,F401,F403
import detail_lib as DL  # noqa: E402
from drawing_common import FIRST_D  # noqa: E402

DL.init_log("make_oxide.log")

# generator constants (cip_au_cu_plant.py, areas 250 / 260)
LEACH = [(-72.0, 1.1), (-61.0, 0.8), (-50.0, 0.5)]     # acid leach tanks at y 19: x, base; D9 x H10
LEACH_Y, LEACH_D, LEACH_H, ACID_DECK = 19.0, 9.0, 10.0, 11.5
STAIRT = (-45.7, -41.7, 12.0, 18.9, [0.0, 3.83, 7.67, 11.5])
ACID = (-83.0, 20.0, 5.0, 5.0, 0.3)                    # H2SO4 tank x, y, D, H, base
ABUND = (-87.9, -78.3, 15.3, 24.7, 1.5, 0.25)          # acid bund x0, x1, y0, y1, h, t (rev E: enlarged from 7.2 x 7.2 x 1.2)
SXBUND = (-89.0, -51.5, -57.5, -24.2, 0.9)             # existing site bund round the SX area
POND = (-94.0, -84.0, -66.0, -66.0)                    # SX emergency pond 260-PD-001 (rev E)
CCD = [(-53.0, 4.0), (-71.5, 4.0), (-71.5, -14.0)]     # CCD 1..3: D16, wall 3.5 from EL +2.500
CCD_D, CCD_WALL, CCD_BASE = 16.0, 3.5, 2.5
NEUT = (-53.0, -12.0, 0.3, 6.0, 6.5)
SXT = [(-77.0, -29.0), (-67.0, -29.0)]                 # PLS / raffinate tanks D8 x H5 on 0.3
MS = [("260-MS-001", "E1", -39.5), ("260-MS-002", "E2", -46.5), ("260-MS-003", "S1", -53.5)]
MS_X0, MS_L, MS_W = -78.0, 18.0, 6.0
TH = (-50.0, -22.0, -57.0, -41.0, 8.5, 10.0)           # tankhouse x0, x1, y0, y1, eaves, ridge
BANKS = [-45.6, -52.4]
CELL0, CELLP, NCELL = -46.35, 1.3, 14
FIRST = FIRST_D
SKIP = ("handrails", "slurry level", "clarified", "froth", "aqueous phase", "organic phase", "Haul truck tipping", "Haul truck tyres",
        "ROM in bin")
BASE = ["250", "260", "Slab G", "Slab H", "Site - concrete"]


def F(prefixes, region=None):
    its = find(prefixes, SKIP)
    return trim(its, region) if region else its


def drop(items, *words):
    return [it for it in items if not any(w in it[0] for w in words)]


def acid_bund():
    x0, x1, y0, y1, h, t = ABUND
    net = (x1 - x0 - 2 * t) * (y1 - y0 - 2 * t) * h - math.pi * 2.8 ** 2 * 0.3 - 0.9 * 0.9 * 0.2
    tank = math.pi * (ACID[2] / 2) ** 2 * ACID[3]
    return net, tank, 1.1 * tank


ANET, ATANK, ANEED = acid_bund()
AREA_IN = (ABUND[1] - ABUND[0] - 0.5) * (ABUND[3] - ABUND[2] - 0.5)
AH_REQ = (ANEED + math.pi * 2.8 ** 2 * 0.3) / AREA_IN
log("acid bund net %.1f m3, tank %.1f m3, need %.1f m3" % (ANET, ATANK, ANEED))
assert ANET >= ANEED
CELL_I = 30000.0 / (300.0 * 2.0)                       # cathodes per cell at 30 kA and 300 A/m2 (1 m2 blanks, both faces)

OPEN_POINTS = [
    "*1  Sulphuric acid storage bund enlarged",
    "Dedicated bund now 9 600 x 9 400 x 1 500: net %.1f m³ vs %.1f m³" % (ANET, ANEED),
    "   (110 %% of the %.0f m³ tank), acid-resistant sump 250-SP-001;" % ATANK,
    "   it sits inside the 1 000 slab G perimeter bund.",
    "*2  SX containment and fire protection",
    "The SX area is inside the existing 900 site bund (37 500 x 33 300,",
    "   omitted from the first issue). Added: sump pump 260-SP-001 to",
    "   the ~400 m³ lined emergency pond 260-PD-001 south of the road",
    "   (buried drain L-260-13), and AR-AFFF foam deluge 260-FF-001",
    "   with headers over the three settlers.",
    "*3  Tankhouse crane span",
    "Equipment list corrected: 10 t, 14.8 m span, 27 m runway.",
]


def schedule(ax, rows, tx, ty, cw, title="COMPONENT SCHEDULE - from the 3D model", rh=5.0):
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
            ax.text(cx + 1.0, y - rh / 2, v_, fontsize=pt(1.35), va="center", zorder=6, fontweight="bold" if j == 0 else "normal")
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
    ax.text(x, y + h + 2, caption, fontsize=pt(1.8), fontweight="bold", va="bottom")


def notes_tb(sh, other):
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, 286, [
        "Dimensions in mm; levels in m above slabs G / H.",
        "Measured from the 3D model; concept level.",
        "Vendor drawings replace the outlines at detail design.",
        "Arrangement: CIP-250-GA-002; %s." % other,
    ], width=tb[2] - tb[0] - 4, size=1.4)


# ================================================================================================ CIP-250-GA-002
def sheet_ga():
    no = "CIP-250-GA-002"
    sh = Sheet("A1")
    sh.title_block("OXIDE Cu AND SX-EW - DIMENSIONED GA", "Plan, sections A-A, B-B and C-C, component schedule with dimensions and levels",
                   no, "1:250", "1 of 1", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "OXIDE Cu ACID LEACH, CCD (250) AND Cu SX-EW (260) - DIMENSIONED ARRANGEMENT", fontsize=pt(4.2), fontweight="bold",
            color=ACCENT, va="top")
    ax.text(30, 572, "Mode C (oxide-rich ore): flotation tails > 3 acid leach tanks > 3-stage CCD > PLS > SX (2 extraction + 1 strip) > "
                     "electrolyte > 28-cell EW tankhouse > Cu cathode (COPPER PRODUCT 3);  washed residue > lime neutralisation > gold "
                     "circuit.  Dimensions in mm, levels in m.", fontsize=pt(1.75), color=GREY, va="top")
    secit = drop(trim(F(BASE), (-96.0, -60.0, -14.0, 27.0)), "Slab G", "Slab H")
    allit = drop(secit, "- roof")
    slab = F(["Slab G", "Slab H"])
    win = (-91.0, -16.0, -59.5, 26.0)
    P = View(sh, trim(allit, (win[0], win[2], win[1], win[3])), "plan", win, 250, (45, 216), title="PLAN")
    P.chain([x for x, _ in LEACH], 25.2, 0.0, ext=[23.5] * 2)
    P.dim(ACID[0], LEACH[0][0], 25.2, 0.0, ea=22.5, eb=23.5)
    P.dim(CCD[1][1], LEACH_Y, -88.5, 0.0, orient="v", ea=-80.2, eb=-85.5, text="15 000")
    P.dim(CCD[2][1], CCD[1][1], -88.5, 0.0, orient="v", ea=-80.2, eb=-80.2, text="18 000")
    P.dim(SXT[0][1], CCD[2][1], -88.5, 0.0, orient="v", ea=-81.0, eb=-80.2, text="15 000")
    P.chain([MS[2][2], MS[1][2], MS[0][2]], -88.5, 0.0, orient="v", ext=[-83.3] * 2)
    P.dim(MS_X0, MS_X0 + MS_L, -58.6, 0.0, ea=-56.5, eb=-56.5, text="18 000 SETTLERS")
    P.dim(TH[0], TH[1], -58.6, 0.0, ea=TH[2], eb=TH[2], text="28 000 TANKHOUSE")
    P.dim(TH[2], TH[3], -17.4, 0.0, orient="v", ea=TH[1], eb=TH[1], text="16 000")
    P.dim(SXT[0][0], SXT[1][0], -24.2, 0.0, ea=-25.0, eb=-25.0, text="10 000")
    P.dim(CCD[1][0], CCD[0][0], 13.4, 0.0, ea=12.7, eb=12.7, text="18 500")
    for u, v, t, dx, dy in ((LEACH[0][0], LEACH_Y, "LEACH 1", 0, 0), (LEACH[1][0], LEACH_Y, "LEACH 2", 0, 0), (LEACH[2][0], LEACH_Y, "LEACH 3", 0, 0),
                            (CCD[0][0], CCD[0][1], "CCD 1 Ø16 000", 0, 0), (CCD[1][0], CCD[1][1], "CCD 2", 0, 0), (CCD[2][0], CCD[2][1], "CCD 3", 0, 0),
                            (SXT[0][0], SXT[0][1], "PLS", 0, 0), (SXT[1][0], SXT[1][1], "RAFFINATE", 0, 0)):
        x, y = P.T(u, v)
        ax.text(x, y, t, fontsize=pt(1.3), ha="center", va="center", zorder=33, fontweight="bold", bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.8))
    for u, v, t, dx, dy in ((ACID[0], ACID[1], "H2SO4 TANK (BUNDED)", -3, 9), (-43.7, 15.5, "STAIR TOWER", 3, -6),
                            (NEUT[0], NEUT[1], "NEUTRALISATION", 6, -7), (-69.0, MS[0][2], "SX E1", 0, 6), (-69.0, MS[1][2], "SX E2", 0, 6),
                            (-69.0, MS[2][2], "SX S1", 0, 6), (-55.0, -38.5, "LOADED ORGANIC", 3, 7), (-55.0, -45.5, "FILTERS", 3, 4),
                            (-55.5, -53.5, "ELECTROLYTE", 3, -6), (-38.0, -49.0, "EW TANKHOUSE 28 CELLS", 0, 9),
                            (-29.0, -37.0, "RECTIFORMER", 3, 6), (-19.5, -50.5, "CATHODE", 2, -12), (-42.0, -33.5, "E-HOUSE", 0, 6),
                            (-24.0, -29.0, "FOAM SKID", 3, 5), (-88.9, -45.0, "SX BUND 900", -2, 8), (-89.9, 0.0, "SLAB G BUND 1 000", 3, 0)):
        P.note(u, v, t, dx, dy, size=1.2)
    P.section_mark("A", LEACH_Y, "h", -90.5, -38.5, (0, 1))
    P.section_mark("B", CCD[0][1], "h", -90.5, -38.5, (0, 1))
    P.section_mark("C", MS[1][2], "h", -90.5, -16.5, (0, 1))
    sh.north_arrow(372, 540, r=6.0)

    a_items = trim(secit, (-91.0, LEACH_Y - 0.1, -38.0, 26.0)) + slab
    A = View(sh, a_items, "elev", (-90.0, -39.0, -0.5, 14.5), 250, (402, 492), cutc=("y", LEACH_Y, ">"),
             title="SECTION A-A", sub="through the acid leach tanks, looking north")
    A.chain([x for x, _ in LEACH], 0.0, -5.0)
    A.el(-39.4, ACID_DECK, "EL +11.500", side="left", size=1.2)
    b_items = drop(trim(secit, (-91.0, CCD[0][1] - 0.1, -38.0, 13.0)), "250-TK-00", "250 acid leach", "250-TK-030") + slab
    B = View(sh, b_items, "elev", (-90.0, -39.0, -0.5, 9.0), 250, (402, 424), cutc=("y", CCD[0][1], ">"),
             title="SECTION B-B", sub="through CCD thickeners 1 and 2, looking north")
    B.dim(CCD[1][0], CCD[0][0], 0.0, -5.0, text="18 500")
    B.el(-44.2, 6.0, "EL +6.000", side="right", size=1.2)
    c_items = trim(secit, (-91.0, MS[1][2] - 0.1, -16.0, -40.0)) + slab
    C = View(sh, c_items, "elev", (-86.5, -16.5, -0.5, 10.5), 250, (402, 350), cutc=("y", MS[1][2], ">"),
             title="SECTION C-C", sub="through SX E2 and the EW tankhouse, looking north")
    C.dim(MS_X0, MS_X0 + MS_L, 0.0, -5.0, text="18 000")
    C.dim(TH[0], TH[1], 0.0, -5.0, text="28 000")
    C.el(-21.8, TH[4], "EL +8.500", side="right", size=1.2)
    C.el(-36.0, TH[5], "EL +10.000", side="right", size=1.2)

    rows = [
        ("250-TK-001", "Acid leach tank 1 (rubber lined)", "Ø9 x 10 m, agitated", ["250-TK-001"]),
        ("250-TK-003", "Acid leach tank 3 (typ. of 3)", "Ø9 x 10 m", ["250-TK-003"]),
        ("250-ST-001", "Acid leach stair tower", "4 x 6.9 m, 3 flights", ["250 - grating"]),
        ("250-TK-030", "Sulphuric acid storage", "Ø5 x 5 m, ~180 t", ["250-TK-030"]),
        ("250-TH-001", "CCD thickener 1 (PLS)", "Ø16 m, 3.5 m wall", ["250-TH-001"]),
        ("250-TH-003", "CCD thickener 3 (typ. of 3)", "Ø16 m", ["250-TH-003"]),
        ("250-TK-010", "Residue neutralisation tank", "Ø6 x 6.5 m, lime", ["250-TK-010"]),
        ("250-PP-001", "CCD underflow pump (typ.)", "slurry", ["250-PP-001"]),
        ("260-TK-001", "PLS tank", "Ø8 x 5 m, 250 m³", ["260-TK-001"]),
        ("260-TK-002", "Raffinate tank", "Ø8 x 5 m, 250 m³", ["260-TK-002"]),
        ("260-MS-001", "SX E1 mixer-settler (typ. of 3)", "18 x 6 m + 2 mixers", ["260-MS-001"]),
        ("260-TK-010", "Loaded organic tank", "Ø4 x 4.5 m", ["260-TK-010"]),
        ("260-FL-001", "Electrolyte filters (2)", "Ø1.8 x 3.5 m", ["260-FL-001"]),
        ("260-TK-020", "Electrolyte circulation tank", "Ø4 x 4.5 m", ["260-TK-020"]),
        ("260-BD-001", "EW tankhouse", "28 x 16 m, eaves 8.5 m", ["260-BD-001 EW tankhouse - walls"]),
        ("260-EW-001", "EW cells (2 banks x 14)", "1.15 x 5.0 x 1.5 m", ["260-EW-001"]),
        ("260-CR-001", "Tankhouse overhead crane", "10 t", ["260-CR-001"]),
        ("260-SM-001", "Cathode stripping machine", "", ["260-SM-001"]),
        ("260-TR-001", "EW rectiformer", "30 kA, 70 V DC", ["260-TR-001"]),
        ("260-EH-001", "E-house (MCC)", "", ["260-EH-001 Oxide"]),
        ("250-SP-001", "Acid bund sump (rev E)", "acid-resistant pump", ["250-SP-001"]),
        ("260-FF-001", "SX foam skid (rev E)", "AR-AFFF, 3 headers", ["260-FF-001 Foam concentrate"]),
        ("260-PD-001", "SX emergency pond (rev E)", "~400 m³, HDPE lined", ["260-PD-001"]),
    ]
    y = schedule(ax, rows, 30.0, 200.0, [22, 60, 46, 52, 22], rh=4.6)
    sh.notes(30, y - 5, [
        "Dimensions in mm; levels (EL) in m above slabs G / H (±0.000). Plant grid: E = model X, N = model Y.",
        "Sections are true cuts of the model: hatched = concrete, blue = steel, buff = equipment. Concept level.",
        "Details: CIP-250-DE-001 (leach, CCD, acid) and CIP-250-DE-002 (SX-EW). GA: CIP-250-GA-001.",
    ], width=330, size=1.4)
    render(ax, sh, "10_SX_EW_tankhouse.png", 400, 30, 240, "3D VIEW - SX-EW (renders/10_SX_EW_tankhouse.png)")
    render(ax, sh, "09_oxide_acid_leach_CCD.png", 400, 196, 150, "3D VIEW - acid leach and CCD (renders/09)")
    textblock(ax, 698, 548, [
        "*Acid leach (N 19.000)",
        "3 tanks Ø9 000 x 10 000 at 11 000 c/c",
        "Bases step 300: EL +1.100 > +0.800 > +0.500",
        "Deck EL +11.500; stair tower 4 000 x 6 900",
        "H2SO4 tank Ø5 000 x 5 000 at E -83.000 in a",
        "   9 600 x 9 400 x 1 500 bund (rev E)",
        "*CCD washing",
        "3 thickeners Ø16 000, wall EL +2.500 to +6.000",
        "CCD 1 / 2 at N 4.000 (18 500 apart),",
        "   CCD 3 at N -14.000 (18 000 south of CCD 2)",
        "Neutralisation tank Ø6 000 x 6 500",
        "*SX (N -39.500 / -46.500 / -53.500)",
        "Settlers 18 000 x 6 000 at 7 000 c/c, EL +0.600",
        "PLS / raffinate tanks Ø8 000 at 10 000 c/c",
        "*EW tankhouse",
        "28 000 x 16 000, eaves EL +8.500, ridge +10.000",
        "2 banks of 14 cells at 1 300 pitch",
        "Crane runway EL +7.000, span 14 800",
        "*Containment",
        "Slab G perimeter bund 1 000, SX site bund 900",
        "SX sump > emergency pond 28 x 18 m south",
        "   of the road; foam skid at E -24.000",
    ], size=1.35, title="LAYOUT AND LEVELS")
    textblock(ax, 698, 424, [
        "Leach pH 1.5-2.0 (H2SO4), ~6 h",
        "PLS ~5 g/L Cu to SX (LIX-type extractant)",
        "Raffinate recycled to leach and CCD wash",
        "Electrolyte 35-50 g/L Cu, 180 g/L H2SO4",
        "EW: 28 cells in series, 30 kA, 70 V DC",
        "~4 000 t/a LME grade A cathode",
        "Residue to pH 10.5, then to the gold circuit",
    ], size=1.35, title="DESIGN DATA")
    textblock(ax, 698, 372, OPEN_POINTS, size=1.3, title="REV E - OPEN POINTS CLOSED")
    save(sh, no, "oxide_sxew_dimensioned")


# ================================================================================================ CIP-250-DE-001
def sheet_de1():
    no = "CIP-250-DE-001"
    sh = Sheet("A1")
    sh.title_block("OXIDE Cu - LEACH AND CCD DETAILS", "Acid leach tanks, CCD thickeners, residue neutralisation, sulphuric acid storage",
                   no, "AS SHOWN", "1 of 2", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "OXIDE Cu ACID LEACH AND CCD (AREA 250) - COMPONENT DETAILS", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")
    slab = F(["Slab G"])
    steel = ["250 - concrete", "250 - grating", "250 - structural steel"]

    # D1 leach tanks
    header(ax, 30, 562, 400, "D1   ACID LEACH TANKS 250-TK-001 / 002 / 003 - Ø9 000 x 10 000")
    l_items = drop(F(["250-TK-001", "250-TK-002", "250-TK-003", "250 acid leach"]) + F(steel, (-77.5, 12.0, -41.5, 24.0))) + slab
    S1 = View(sh, l_items, "elev", (-77.5, -40.5, -0.5, 14.5), 200, (40, 466), cutc=("y", LEACH_Y, ">"), title="D1-A  SECTION (LOOKING NORTH)")
    S1.chain([x for x, _ in LEACH], 0.0, -5.0)
    S1.dim(-76.5, -67.5, 5.0, 0.0, text="Ø9 000")
    S1.dim(LEACH[0][1], LEACH[0][1] + LEACH_H, -76.5, -3.0, orient="v", text="10 000")
    S1.el(-77.3, ACID_DECK, "EL +11.500", side="right", size=1.2)
    for x, b in LEACH:
        S1.el(x + 2.0, b, "+%.3f" % b, side="right", size=1.1)
    P1 = View(sh, drop(F(["250-TK-001", "250-TK-002", "250-TK-003", "250 acid leach"]) + F(steel, (-77.5, 12.0, -41.5, 24.0))), "plan",
              (-77.5, -40.5, 11.5, 24.5), 250, (40, 404), title="D1-B  PLAN 1:250")
    P1.dim(STAIRT[0], STAIRT[1], STAIRT[2], -3.0, text="4 000")
    P1.dim(STAIRT[2], STAIRT[3], STAIRT[1], 3.0, orient="v", text="6 900")
    textblock(ax, 240, 540, [
        "*3 rubber-lined agitated tanks Ø9 000 x 10 000",
        "   (636 m³ each) at 11 000 c/c on N 19.000",
        "Bases EL +1.100 / +0.800 / +0.500 (300 cascade);",
        "   U-launders 1>2>3 at EL +10.750 to +10.350",
        "Overflow box on tank 3 (EL +9.300) to CCD 1",
        "Deck EL +11.500, 2 500 walkway on the tank CL",
        "Stair tower 4 000 x 6 900: flights of 3 830",
        "   (EL +3.830 / +7.670 / +11.500), ~40°",
        "Acid and raffinate dosed to tank 1",
    ], size=1.35, title="DATA")

    # D2 CCD
    header(ax, 440, 562, 386, "D2   CCD THICKENERS 250-TH-001 / 002 / 003 - Ø16 000")
    c_items = drop(F(["250-TH-001", "250-PP-001"]) + F(["250 - concrete", "250 - grating", "250 - structural steel"], (-62.5, -5.5, -43.5, 13.5))) + slab
    S2 = View(sh, c_items, "elev", (-62.5, -43.5, -0.5, 9.0), 200, (450, 482), cutc=("y", CCD[0][1], ">"), title="D2-A  CCD 1 SECTION")
    S2.dim(-61.0, -45.0, 0.6, 0.0, ea=CCD_BASE, eb=CCD_BASE, text="Ø16 000")
    S2.dim(CCD_BASE, CCD_BASE + CCD_WALL, -45.0, 3.0, orient="v", text="3 500")
    S2.el(-62.3, CCD_BASE, "EL +2.500", side="right", size=1.15)
    S2.el(-52.0, 8.5, "EL +8.500", side="right", size=1.15)
    P2 = View(sh, drop(F(["250-TH-", "250-TK-010", "250-PP-"]) + F(["250 - grating", "250 - structural steel"], (-82.0, -23.5, -42.0, 13.5))),
              "plan", (-85.0, -42.0, -23.5, 13.5), 500, (580, 452), title="D2-B  CCD PLAN 1:500")
    P2.dim(CCD[1][0], CCD[0][0], 13.0, 2.0, ea=12.0, eb=12.0, text="18 500")
    P2.dim(CCD[2][1], CCD[1][1], -81.0, -2.0, orient="v", ea=-80.0, eb=-80.0, text="18 000")
    textblock(ax, 450, 462, [
        "*Ø16 000 x 3 500 wall on a ring of columns,",
        "   floor 9° to the U/F cone; launder 700",
        "Rake drives EL +8.500 on bridges N / S / W",
        "Counter-current wash: raffinate to CCD 3,",
        "   O/F 3 > 2 > 1, CCD 1 O/F = PLS to SX",
        "U/F pumps 250-PP-001 / 002 / 003",
    ], size=1.35)

    # D3 neutralisation
    header(ax, 30, 292, 300, "D3   RESIDUE NEUTRALISATION TANK 250-TK-010")
    n_items = drop(F(["250-TK-010", "250-PP-010"]) + F(steel, (-57.5, -17.0, -45.5, -8.5))) + slab
    S3 = View(sh, n_items, "elev", (-57.2, -46.5, -0.5, 9.6), 100, (40, 160), cutc=("y", NEUT[1], ">"), title="D3-A  SECTION 1:100")
    S3.dim(-56.0, -50.0, 2.0, 0.0, text="Ø6 000")
    S3.dim(NEUT[2], NEUT[2] + NEUT[4], -50.0, 4.0, orient="v", text="6 500")
    S3.el(-56.9, 7.25, "EL +7.250", side="right", size=1.15)
    textblock(ax, 160, 255, [
        "*Ø6 000 x 6 500 open agitated tank",
        "   on a 300 plinth",
        "CCD 3 underflow neutralised with lime",
        "   to pH 10.5 before cyanidation",
        "Bridge deck EL +7.250 with ladder",
        "Residue pump 250-PP-010 to the",
        "   leach feed thickener (gold circuit)",
    ], size=1.35)

    # D4 acid storage
    header(ax, 340, 292, 300, "D4   SULPHURIC ACID STORAGE 250-TK-030 AND BUND")
    a_items = drop(F(["250-TK-030", "250-SP-001"]) + F(["250 - concrete"], (-88.2, 15.0, -78.0, 25.0))) + trim(slab, (-90.0, 14.5, -77.5, 25.0))
    S4 = View(sh, a_items, "elev", (-88.4, -77.8, -1.6, 6.4), 100, (350, 178), cutc=("y", ACID[1], ">"), title="D4-A  SECTION 1:100")
    S4.dim(-85.5, -80.5, 3.0, 0.0, text="Ø5 000")
    S4.dim(ACID[4], ACID[4] + ACID[3], -80.5, 3.0, orient="v", text="5 000")
    S4.dim(ABUND[0], ABUND[1], 0.0, -10.0, ea=ABUND[4], eb=ABUND[4], text="9 600 BUND")
    S4.dim(0.0, ABUND[4], ABUND[0], -3.0, orient="v", text="1 500")
    P4 = View(sh, a_items, "plan", (-88.2, -78.0, 15.0, 25.0), 200, (466, 196), title="D4-B  PLAN 1:200")
    P4.dim(ABUND[2], ABUND[3], ABUND[1], 3.0, orient="v", text="9 400")
    textblock(ax, 530, 262, [
        "*Ø5 000 x 5 000, %.0f m³ (~180 t 98 %%)" % ATANK,
        "Rev E bund 9 600 x 9 400 x 1 500:",
        "   net %.1f m³ vs %.1f m³ needed" % (ANET, ANEED),
        "   (110 %% of the tank)",
        "Acid-resistant sump 250-SP-001",
    ], size=1.35, title="DATA")
    notes_tb(sh, "SX-EW: CIP-250-DE-002")
    save(sh, no, "oxide_leach_ccd_details")


# ================================================================================================ CIP-250-DE-002
def sheet_de2():
    no = "CIP-250-DE-002"
    sh = Sheet("A1")
    sh.title_block("Cu SX-EW - COMPONENT DETAILS", "SX mixer-settlers, EW tankhouse, typical EW cell, electrolyte circuit",
                   no, "AS SHOWN", "2 of 2", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "Cu SOLVENT EXTRACTION AND ELECTROWINNING (AREA 260) - COMPONENT DETAILS", fontsize=pt(4.6), fontweight="bold",
            color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")
    slab = F(["Slab H"])

    # D5 SX
    header(ax, 30, 562, 400, "D5   SX MIXER-SETTLERS 260-MS-001 / 002 / 003 AND TANKS")
    sx = drop(F(["260-TK-001", "260-TK-002", "260-MS-", "260-TK-010", "260-PP-001", "260-PP-002", "260-SP-001"])
              + F(["260 - concrete", "Site - concrete"], (-89.5, -58.0, -51.0, -24.0)))
    P5 = View(sh, sx, "plan", (-89.5, -51.0, -58.0, -24.0), 200, (40, 374), title="D5-A  PLAN 1:200 (IN THE 900 SX BUND)")
    P5.chain([m[2] for m in MS][::-1], -84.5, 0.0, orient="v", ext=[-83.3] * 2)
    P5.dim(SXBUND[0], SXBUND[1], SXBUND[3], 2.0, ea=SXBUND[3], eb=SXBUND[3], text="37 500 BUND")
    P5.dim(MS_X0, MS_X0 + MS_L, -57.0, 0.0, ea=-56.5, eb=-56.5, text="18 000")
    P5.dim(SXT[0][0], SXT[1][0], -25.0, 0.0, ea=-25.0, eb=-25.0, text="10 000")
    for tg, nm, yy in MS:
        x, y = P5.T(-69.0, yy)
        ax.text(x, y, "%s  %s" % (tg, nm), fontsize=pt(1.25), ha="center", va="center", zorder=33, bbox=dict(fc="white", ec="none", pad=0.2, alpha=0.8))
    e1 = drop(F(["260-MS-001"]) + F(["260 - concrete"], (-84.0, -42.8, -58.0, -36.2))) + slab
    S5 = View(sh, e1, "elev", (-84.0, -57.5, -0.4, 4.4), 100, (220, 486), cutc=("y", MS[0][2], ">"), title="D5-B  E1 SECTION 1:100")
    S5.dim(MS_X0, MS_X0 + MS_L, 0.0, -5.0, text="18 000 SETTLER")
    S5.dim(-83.3, -78.3, 2.9, 3.0, text="5 000 MIXERS")
    S5.chain([0.0, 0.6, 2.1], -59.9, 3.0, orient="v", texts=["600", "1 500"])
    xs = drop(F(["260-MS-", "260-FF-001 Foam deluge"]) + F(["260 - concrete", "Site - concrete"], (-71.0, -58.0, -69.0, -36.0))) + slab
    S5c = View(sh, xs, "side", (-57.8, -36.2, -0.4, 4.6), 100, (220, 412), cutc=("x", -70.0, "<"), title="D5-C  SECTION ACROSS SETTLERS 1:100")
    S5c.chain([m[2] for m in MS][::-1], 0.0, -4.0)
    S5c.dim(-42.5, -36.5, 2.2, 3.0, text="6 000")
    textblock(ax, 40, 360, [
        "*2 extraction (E1, E2) + 1 strip (S1) mixer-settlers",
        "Settlers 18 000 x 6 000 x 1 500 deep on sleepers",
        "   (floor EL +0.600), covered; weir 1 200 at the",
        "   east end; primary + secondary mixers 2 400 sq.",
        "PLS / raffinate tanks Ø8 000 x 5 000 (250 m³)",
        "Loaded organic tank Ø4 000 x 4 500",
        "Inside the existing 900 site bund; rev E adds",
        "   sump 260-SP-001 > emergency pond 260-PD-001",
        "   and foam deluge 260-FF-001 over the settlers",
    ], size=1.35, title="DATA")

    # D6 tankhouse
    header(ax, 440, 562, 386, "D6   EW TANKHOUSE 260-BD-001 - 28 000 x 16 000")
    t_items = drop(F(["260-BD-001", "260-EW-", "260 copper", "260-CR-001", "260-SM-001", "260-TR-001", "260 DC", "260 - structural steel"])
                   + F(["260 - concrete"], (-51.0, -58.0, -17.0, -35.0)), "- roof")
    P6 = View(sh, t_items, "plan", (-51.0, -17.0, -58.0, -34.5), 200, (450, 414), title="D6-A  PLAN 1:200")
    P6.dim(TH[0], TH[1], TH[3], 3.0, ea=TH[3], eb=TH[3], text="28 000")
    P6.dim(TH[2], TH[3], TH[0], -3.0, orient="v", ea=TH[0], eb=TH[0], text="16 000")
    P6.dim(BANKS[1], BANKS[0], -29.0, 3.0, orient="v", ea=-28.9, eb=-28.9, text="6 800")
    P6.dim(CELL0 - 0.575, CELL0 + (NCELL - 1) * CELLP + 0.575, -57.0, -2.0, ea=-54.9, eb=-54.9, text="14 x 1 300")
    x_items = drop(F(["260-BD-001", "260-EW-", "260 copper cathodes", "260-CR-001"]) + F(["260 - concrete", "260 - structural steel"], (-39.0, -58.0, -37.0, -40.0)))
    x_items = trim(x_items, (-38.6, -58.0, -37.4, -40.0)) + trim(slab, (-40.0, -59.0, -36.0, -39.0))
    S6 = View(sh, x_items, "side", (-58.0, -40.0, -0.5, 10.6), 200, (650, 470), cutc=("x", -38.0, "<"), title="D6-B  CROSS-SECTION")
    S6.dim(-56.4, -41.6, 7.0, 3.0, text="14 800 CRANE")
    S6.el(-56.8, TH[4], "EL +8.500", side="right", size=1.1)
    S6.el(-49.0, TH[5], "EL +10.000", side="right", size=1.1)
    S6.el(-40.4, 7.0, "EL +7.000", side="left", size=1.1)
    textblock(ax, 650, 452, [
        "*Portal frame 28 000 x 16 000, 5 bays",
        "Eaves EL +8.500, ridge EL +10.000",
        "Crane runway EL +7.000, span 14 800",
        "   (equipment list corrected, rev E)",
        "Rectiformer 30 kA outside the north wall,",
        "   DC busbars to the cell banks",
        "Stripping machine at the east end;",
        "   cathode bundles on the apron",
    ], size=1.3)

    # D7 EW cell
    header(ax, 30, 292, 380, "D7   TYPICAL EW CELL 260-EW-001..028 (POLYMER CONCRETE)")
    cx_ = CELL0 + 6 * CELLP
    e_items = trim(F(["260-EW-", "260 copper cathodes"]) + F(["260 - concrete"], (-47.5, -48.6, -36.0, -42.6)), (cx_ - 0.8, -48.6, cx_ + 0.8, -42.6)) \
        + trim(slab, (cx_ - 1.0, -49.0, cx_ + 1.0, -42.0))
    S7 = View(sh, e_items, "side", (-48.5, -42.7, -0.6, 3.0), 50, (40, 124), cutc=("x", cx_, "<"), title="D7-A  SECTION ACROSS A CELL 1:50")
    S7.dim(BANKS[0] - 2.5, BANKS[0] + 2.5, 2.4, 3.0, text="5 000")
    S7.chain([0.0, 0.9, 2.4], BANKS[0] + 2.5, 4.0, orient="v", texts=["900", "1 500"])
    S7.dim(-48.3, -42.9, -0.3, -3.0, ea=0.0, eb=0.0, text="5 400 PLINTH")
    l_items = trim(F(["260-EW-", "260 copper cathodes"]) + F(["260 - concrete"], (-47.5, -48.6, -36.0, -42.6)), (-47.6, -46.0, -42.5, -45.2)) \
        + trim(slab, (-48.0, -46.5, -42.0, -44.5))
    S7b = View(sh, l_items, "elev", (-47.4, -42.6, -0.6, 3.0), 50, (190, 124), cutc=("y", BANKS[0], ">"), title="D7-B  ALONG A BANK 1:50")
    S7b.chain([CELL0, CELL0 + CELLP, CELL0 + 2 * CELLP, CELL0 + 3 * CELLP], 2.75, 9.0, ext=[2.4] * 3)
    S7b.dim(CELL0 - 0.575, CELL0 + 0.575, 2.4, 3.0, text="1 150")
    textblock(ax, 40, 104, [
        "*Cell 1 150 x 5 000 x 1 500 at 1 300 pitch on a 900 plinth; 1 m² stainless-steel blanks",
        "The model shows 8 cathodes per cell for clarity; at 30 kA and ~300 A/m² each cell needs",
        "   ~%.0f cathodes at ~100 pitch, which a 5 000 cell holds (detail design to confirm)" % CELL_I,
    ], size=1.3)

    # D8 electrolyte circuit
    header(ax, 420, 292, 220, "D8   ELECTROLYTE CIRCUIT")
    el_items = drop(F(["260-FL-", "260-HX-001", "260-TK-020"]) + F(["260 - structural steel", "260 - concrete"], (-58.0, -56.0, -52.0, -44.0))) \
        + trim(slab, (-58.5, -56.5, -51.5, -43.5))
    S8 = View(sh, el_items, "side", (-56.0, -43.8, -0.3, 5.6), 100, (430, 190), title="D8-A  ELEVATION FROM EAST 1:100")
    S8.dim(-55.5, -51.5, 0.0, -4.0, text="Ø4 000 TK-020")
    S8.dim(-46.4, -44.6, 4.4, 3.0, text="Ø1 800")
    textblock(ax, 430, 172, [
        "*Dual-media filters Ø1 800 x 3 500 (2)",
        "Plate HX, circulation tank Ø4 000 x 4 500",
        "Rich electrolyte S1 > filters > HX > tank",
        "   > cell feed header (L-260-11)",
    ], size=1.3)
    # D9 emergency pond (rev E)
    header(ax, 650, 252, 176, "D9   SX EMERGENCY POND 260-PD-001 (REV E)")
    pd = F(["260-PD-001", "L-260-13"])
    P9 = View(sh, pd, "plan", (POND[0] - 1.0, POND[2] + 3.0, POND[1] - 1.0, POND[3] + 1.0), 500, (660, 178), title="D9-A  PLAN 1:500")
    P9.dim(POND[0], POND[2], POND[3], 2.0, ea=POND[3], eb=POND[3], text="28 000")
    P9.dim(POND[1], POND[3], POND[0], -2.0, orient="v", ea=POND[0], eb=POND[0], text="18 000")
    S9 = View(sh, pd, "side", (POND[1] - 1.0, POND[3] + 1.0, -1.6, 2.6), 250, (660, 120), cutc=("x", -80.0, "<"), title="D9-B  SECTION 1:250")
    S9.el(POND[3] + 0.5, 1.8, "EL +1.800 CREST", side="left", size=1.1)
    textblock(ax, 728, 240, [
        "*Lined pond 28 000 x 18 000,",
        "   floor EL -1.000, crest EL +1.800",
        "~400 m³ to 0.5 m freeboard: largest",
        "   SX tank (250 m³) + fire water",
        "Fed by sump pump 260-SP-001 via",
        "   L-260-13, buried under the road",
    ], size=1.25)
    notes_tb(sh, "leach and CCD: CIP-250-DE-001")
    save(sh, no, "sxew_details")


SHEETS = [("CIP-250-GA-002", sheet_ga), ("CIP-250-DE-001", sheet_de1), ("CIP-250-DE-002", sheet_de2)]
for no_, fn_ in SHEETS:
    if DL.ONLY and no_ not in DL.ONLY:
        continue
    try:
        fn_()
    except Exception:
        import traceback
        log("FAILED", no_, traceback.format_exc())
DL.LOG.close()
