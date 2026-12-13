# -*- coding: utf-8 -*-
"""
Primary crushing plant - dimensioned detail drawings (A1), generated from the 3D model CIP_Au_Cu_Plant.FCStd:

  CIP-100-GA-002  dimensioned arrangement: plan 1:200, section A-A (looking west) 1:200, section B-B (looking north) 1:100,
                  component schedule with overall dimensions and levels
  CIP-100-DE-001  component details I: ROM bin + static grizzly, vibrating grizzly feeder + bypass chute, jaw crusher + drive,
                  concrete dump pocket / crusher support
  CIP-100-DE-002  component details II: discharge conveyor + magnet + metal detector, crusher building + hoist, dust collector,
                  platforms + stair, rock breaker + operator cabin, ROM pad + MSE wall + ramp

Views are hidden-line projections (TechDraw.projectEx); sections are true cuts of the model (Part common with a half space),
with the cut faces filled. Every dimension is measured from the model geometry (component bounding boxes) or taken from the
generator constants that built it. Run with freecadcmd; CR_ONLY=<sheet no.> builds one sheet (see run_crusher.sh).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detail_lib import *  # noqa: E402,F401,F403
import detail_lib as DL  # noqa: E402

DL.init_log("make_crusher.log")

# generator constants (cip_au_cu_plant.py, area 100)
CX0, PAD, JY = -97.0, 9.0, 138.0
GRID_X = {"A": CX0 - 6.4, "B": CX0 + 6.4}
GRID_Y = {"1": 132.1, "2": 140.5, "3": 148.8}


# ------------------------------------------------------------------------------------------------ derived design values
BIN_IN_TOP, BIN_IN_BOT, BIN_Z = (6.4, 5.8), (1.4, 1.8), (9.01, 6.31)
_h = BIN_Z[0] - BIN_Z[1]
_a1, _a2 = BIN_IN_TOP[0] * BIN_IN_TOP[1], BIN_IN_BOT[0] * BIN_IN_BOT[1]
BIN_VOL = _h / 3.0 * (_a1 + _a2 + math.sqrt(_a1 * _a2))
BIN_SLOPE_EW = math.degrees(math.atan(_h / ((BIN_IN_TOP[0] - BIN_IN_BOT[0]) / 2.0)))
BIN_SLOPE_NS = math.degrees(math.atan(_h / ((BIN_IN_TOP[1] - BIN_IN_BOT[1]) / 2.0)))
STAIR_N = max(2, int(round(5.2 / 0.19)))
STAIR_RISE, STAIR_GOING, STAIR_ANG = 5.2 / STAIR_N, 7.0 / STAIR_N, math.degrees(math.atan2(5.2, 7.0))
RB_PED, RB_TIP = (CX0 + 5.5, 151.2), (CX0 + 1.0, 145.8)
RB_REACH = math.hypot(RB_PED[0] - RB_TIP[0], RB_PED[1] - RB_TIP[1])

BASE = ["100-", "100 ", "Slab K", "150-CV-001", "150 - structural steel", "150 - concrete"]


# ================================================================================================ CIP-100-GA-002
def sheet_ga():
    no = "CIP-100-GA-002"
    sh = Sheet("A1")
    sh.title_block("PRIMARY CRUSHING - DIMENSIONED ARRANGEMENT", "Plan, sections A-A and B-B, component schedule with dimensions and levels",
                   no, "AS SHOWN", "1 of 1", discipline="MECHANICAL")
    ax = sh.ax
    ax.text(30, 580, "PRIMARY CRUSHING (AREA 100) - DIMENSIONED ARRANGEMENT", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "ROM pad +9.000 > static grizzly > ROM bin > vibrating grizzly feeder > 1,100 x 1,400 jaw crusher > discharge conveyor > "
                     "stockpile feed conveyor 150-CV-001.  Dimensions in mm, levels in m; measured from the 3D model.", fontsize=pt(2.0),
            color=GREY, va="top")
    allit = find(BASE + ["100-EH-001", "100-TX-001"])

    # ---------------- plan 1:200
    reg = (-124.0, 106.0, -70.0, 172.0)
    plan_items = [it for it in trim(allit, reg) if not any(k in it[0] for k in ("roof", "Roof", "hoist"))]
    P = View(sh, plan_items, "plan", (reg[0], reg[2], reg[1], reg[3]), 200, (56, 216), title="PLAN", sub="cut below roof level")
    for gname, gx in GRID_X.items():
        P.grid(gname, gx, "v", 108.0, 170.5, "start")
    for gname, gy in GRID_Y.items():
        P.grid(gname, gy, "h", -123.0, -71.0, "start")
    P.chain([GRID_X["A"], CX0, GRID_X["B"]], 106.0, -12.0)
    P.dim(GRID_X["A"], GRID_X["B"], 106.0, -18.0)
    P.chain([GRID_Y["1"], GRID_Y["2"], GRID_Y["3"]], -124.0, -10.0, orient="v")
    P.dim(GRID_Y["1"], GRID_Y["3"], -124.0, -16.0, orient="v")
    pad, ramp = BB("100-PD-001"), BB("100-PD-002")
    P.dim(pad["x0"], pad["x1"], pad["y1"], 5.0, text="%s ROM PAD 100-PD-001" % mm(pad["x1"] - pad["x0"]))
    P.dim(pad["y0"], pad["y1"], pad["x1"], 4.0, orient="v")
    P.dim(ramp["y0"], ramp["y1"], -70.0, 4.0, orient="v", text="%s RAMP" % mm(ramp["y1"] - ramp["y0"]))
    P.cl(108.0, 170.0, CX0, "v", "CL CRUSHING LINE  E %.3f" % CX0)
    P.cl(-104.5, -89.5, JY, "h", "CL JAW  N %.3f" % JY)
    cv = BB("100-CV-001 Crusher discharge (sacrificial) conveyor - belt")
    P.dim(cv["y0"], cv["y1"], -95.4, 6.0, orient="v", text="%s 100-CV-001" % mm(cv["y1"] - cv["y0"]), ea=cv["x1"], eb=cv["x1"])
    mg, md = BB("100-MG-001"), BB("100-MD-001")
    ymg, ymd = (mg["y0"] + mg["y1"]) / 2, (md["y0"] + md["y1"]) / 2
    P.chain([ymd, ymg, cv["y0"]], -95.4, 6.0, orient="v")
    dc = BB("100-DC-001")
    P.dim(CX0, (dc["x0"] + dc["x1"]) / 2, 127.0, 0.0, ea=127.0, eb=dc["y0"])
    P.dim(CX0, RB_PED[0], 156.0, 0.0, ea=156.0, eb=RB_PED[1])
    cab = BB("100-CB-001")
    P.dim(CX0, (cab["x0"] + cab["x1"]) / 2, 160.0, 0.0, ea=160.0, eb=cab["y1"])
    eh = BB("100-EH-001 Crushing")
    P.dim(eh["x0"], eh["x1"], eh["y0"], -4.0)
    P.dim(eh["y0"], eh["y1"], eh["x1"], 4.0, orient="v")
    for u, v, t, dx, dy in ((CX0, 145.8, "ROM BIN 100-BN-001 + GRIZZLY 100-GZ-001", -24, 9), (CX0, 142.0, "VGF 100-FE-001", -22, -3),
                            (CX0, JY, "JAW CRUSHER 100-CR-001", -24, -6), (RB_PED[0], RB_PED[1], "ROCK BREAKER 100-RK-001", 6, 5),
                            ((cab["x0"] + cab["x1"]) / 2, cab["y0"], "OPERATOR CABIN 100-CB-001", 6, -4),
                            ((dc["x0"] + dc["x1"]) / 2, dc["y1"], "DUST COLLECTOR 100-DC-001", 6, 6),
                            (CX0, ymg, "TRAMP MAGNET 100-MG-001", -24, 0), (CX0, ymd, "METAL DETECTOR 100-MD-001", -24, -3),
                            (-89.0, 117.8, "E-HOUSE 100-EH-001", 4, -9), (CX0 - 5.3, 129.5, "STAIR TO EL +5.200", -12, -6),
                            (-80.0, 167.5, "HAUL RAMP 1:8 (12.5 %) TO THE EAST", 0, 0)):
        if dx == 0 and dy == 0:
            x, y = P.T(u, v)
            ax.text(x, y, t, fontsize=pt(1.5), ha="center", va="center", zorder=33, bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.8))
        else:
            P.note(u, v, t, dx, dy)
    P.section_mark("A", CX0, "v", 109.0, 169.5, (-1, 0))
    P.section_mark("B", JY, "h", -106.0, -83.0, (0, 1))
    sh.north_arrow(340, 528, r=6.5)

    # ---------------- section A-A 1:200 (looking west)
    sec_items = find(BASE)
    A = View(sh, trim(sec_items, (-125.0, 105.0, -96.5, 173.0)), "side", (106.0, 172.0, -1.5, 20.0), 200, (378, 436), cutc=("x", CX0, "<"), title="SECTION A-A",
             sub="looking west, cut on the crushing line")
    for gname, gy in GRID_Y.items():
        A.grid(gname, gy, "v", -0.5, 18.5, "end")
    roof = BB("100-BD-001")
    A.chain([GRID_Y["1"], GRID_Y["2"], GRID_Y["3"]], roof["z1"], 4.0)
    A.dim(pad["y0"], pad["y1"], PAD, 6.0, text="%s ROM PAD" % mm(pad["y1"] - pad["y0"]))
    bn = BB("100-BN-001 ROM bin")
    A.dim(bn["y0"], bn["y1"], PAD, 3.0)
    A.dim(cv["y0"], cv["y1"], 0.0, -6.0, text="%s 100-CV-001" % mm(cv["y1"] - cv["y0"]))
    A.chain([ymd, ymg, cv["y0"]], 0.0, -6.0)
    A.dim(0.0, roof["z1"], roof["y0"], -6.0, orient="v")
    A.dim(0.0, PAD, pad["y1"], 4.0, orient="v")
    for z, f, t in ((0.0, 108.0, "EL ±0.000 GROUND"), (2.2, 134.5, "EL +2.200 CRUSHER DECK"), (5.2, 133.0, "EL +5.200 PLATFORMS"),
                    (6.3, 144.7, "EL +6.300 BIN OUTLET"), (9.0, 149.4, "EL +9.000 ROM PAD / BIN TOP"), (13.6, 132.4, "EL +13.600 MONORAIL"),
                    (roof["z1"], roof["y0"], "EL +%.3f ROOF" % roof["z1"])):
        A.el(106.3, z, t, side="right", lead_to=f, size=1.35)
    for u, v, t, dx, dy in ((146.0, 6.0, "VGF 100-FE-001 (5° decline)", 4, -9), (JY, 4.0, "JAW 100-CR-001", -3, -10),
                            (118.0, 4.0, "100-MG-001", 0, 7), (114.0, 4.2, "100-MD-001", -3, 9), (100.0, 0, "", 0, 0)):
        if t:
            A.note(u, v, t, dx, dy, size=1.4)
    A.note(115.0, 3.3, "150-CV-001 TO STOCKPILE", -2, -8, size=1.4, ha="right")

    # ---------------- section B-B 1:100 (looking north)
    B = View(sh, trim(sec_items, (-108.0, 137.5, -82.0, 172.0)), "elev", (-107.5, -82.5, -1.5, 16.0), 100, (378, 222), cutc=("y", JY, ">"), title="SECTION B-B",
             sub="looking north, cut through the jaw crusher CL")
    for gname, gx in GRID_X.items():
        B.grid(gname, gx, "v", -0.5, 15.5, "end")
    B.chain([GRID_X["A"], CX0, GRID_X["B"]], roof["z1"], 4.0)
    B.dim(GRID_X["A"], GRID_X["B"], roof["z1"], 9.0)
    B.chain([CX0 - 4.6, CX0 - 4.0, CX0 + 4.0, CX0 + 4.6], 0.0, -6.0)
    B.chain([CX0 - 3.0, CX0 - 2.0, CX0 + 2.0, CX0 + 3.0], 0.0, -12.0)
    B.dim(bn["x0"], bn["x1"], PAD, 4.0)
    cr = BB("100-CR-001 flywheels")
    B.dim(cr["x0"], cr["x1"], cr["z1"], 3.0, text="%s FLYWHEELS" % mm(cr["x1"] - cr["x0"]))
    B.dim(dc["x0"], dc["x1"], 7.0, 3.0)
    for z, f, t in ((0.0, -106.0, "EL ±0.000"), (2.2, CX0 - 3.5, "EL +2.200"), (5.2, CX0 - 5.8, "EL +5.200"), (6.3, CX0 - 0.9, "EL +6.300"),
                    (9.0, CX0 - 3.5, "EL +9.000"), (13.6, CX0 - 0.2, "EL +13.600"), (roof["z1"], roof["x0"], "EL +%.3f" % roof["z1"])):
        B.el(-107.2, z, t, side="right", lead_to=f, size=1.4)
    for z, t in ((3.0, "EL +3.000"), (7.0, "EL +7.000"), (dc["z1"], "EL +%.3f STACK" % dc["z1"])):
        B.el(-83.0, z, t, side="left", lead_to=dc["x1"], size=1.4)
    for u, v, t, dx, dy in ((CX0, 9.1, "ROM BIN + GRIZZLY", 10, 8), (CX0 - 4.3, 4.5, "DUMP POCKET WALL 600", -4, 10),
                            (CX0 + 2.5, 1.0, "CRUSHER SUPPORT WALL 1 000", 14, 3), (CX0, 3.6, "JAW CRUSHER (CUT)", 12, -2),
                            (CX0 + 4.2, 2.8, "DRIVE MOTOR 160 kW", 10, -4), (CX0, 13.0, "HOIST 25 t", 10, 2),
                            ((dc["x0"] + dc["x1"]) / 2, 5.0, "DUST COLLECTOR", 0, 0)):
        if dx or dy:
            B.note(u, v, t, dx, dy, size=1.4)

    # ---------------- component schedule
    rows = [
        ("100-PD-001", "ROM pad (engineered fill)", "tipping level", ["100-PD-001"]),
        ("100-PD-002", "Haul truck ramp", "1:8 (12.5 %)", ["100-PD-002"]),
        ("100-WL-001", "MSE tipping wall + parapet", "+9 m face", ["100-WL-001"]),
        ("100-BN-001", "ROM bin (wear-lined)", "%.0f m³ (~%.0f t)" % (BIN_VOL, BIN_VOL * 2.0), ["100-BN-001 ROM bin"]),
        ("100-GZ-001", "Static grizzly, 11 bars", "600 c/c, 460 clear", ["100-GZ-001"]),
        ("100-RK-001", "Pedestal rock breaker", "reach %.1f m (model)" % RB_REACH, ["100-RK-001"]),
        ("100-FE-001", "Vibrating grizzly feeder", "1.5 x 6.2 m, 5°", ["100-FE-001 Vibrating", "100-FE-001 screen", "100-FE-001 springs"]),
        ("100-FE-001", "Undersize bypass chute", "-125 mm fines", ["100-FE-001 grizzly undersize"]),
        ("100-CR-001", "Jaw crusher + flywheels", "1,100x1,400, CSS 150", ["100-CR-001 Primary", "100-CR-001 flywheels"]),
        ("100-CR-001", "Crusher drive + V-belts", "160 kW", ["100-CR-001 drive"]),
        ("100-CR-001", "Crusher discharge chute", "to 100-CV-001", ["100-CR-001 discharge"]),
        ("100-CV-001", "Crusher discharge conveyor", "1,200 belt, %.1f°" % math.degrees(math.atan((cv["z1"] - cv["z0"]) / (cv["y1"] - cv["y0"]))),
         ["100-CV-001"]),
        ("100-MG-001", "Self-cleaning tramp magnet", "cross-belt", ["100-MG-001"]),
        ("100-MD-001", "Metal detector", "on 150-CV-001", ["100-MD-001"]),
        ("100-BD-001", "Crusher building roof", "open sided", ["100-BD-001"]),
        ("100-HO-001", "Monorail hoist", "25 t", ["100-HO-001"]),
        ("100-DC-001", "Dust collector + stack", "25,000 m³/h", ["100-DC-001"]),
        ("100-CB-001", "Crusher operator cabin", "on ROM pad", ["100-CB-001"]),
        ("100-EH-001", "Crushing e-house (MCC)", "", ["100-EH-001 Crushing"]),
        ("100-TX-001", "Area transformer", "", ["100-TX-001"]),
    ]
    tx, ty = 632.0, 410.0
    cw = [21, 45, 40, 52, 34]
    hd = ["TAG", "COMPONENT", "DESIGN DATA", "E-W x N-S x H (mm)", "EL BASE / TOP"]
    ax.text(tx, ty + 2, "COMPONENT SCHEDULE - overall dimensions from the 3D model", fontsize=pt(2.3), fontweight="bold", va="bottom")
    ax.add_patch(Rectangle((tx, ty - 6), sum(cw), 6, fc="#1f4e79", ec=INK, lw=LW_THIN, zorder=5))
    cx = tx
    for h_, w_ in zip(hd, cw):
        ax.text(cx + 1.0, ty - 3, h_, fontsize=pt(1.55), color="white", fontweight="bold", va="center", zorder=6)
        cx += w_
    y = ty - 6
    rh = 6.4
    sched = []
    for i, (tag, comp, data, pref) in enumerate(rows):
        b = BB(*pref)
        size = "%s x %s x %s" % (mm(b["x1"] - b["x0"]), mm(b["y1"] - b["y0"]), mm(b["z1"] - b["z0"]))
        lev = "%+.2f / %+.2f" % (b["z0"], b["z1"])
        sched.append((tag, comp, size, lev))
        ax.add_patch(Rectangle((tx, y - rh), sum(cw), rh, fc="#f6f7f9" if i % 2 else "white", ec="#b0b7c0", lw=LW_THIN * 0.7, zorder=5))
        cx = tx
        for j, (v_, w_) in enumerate(zip((tag, comp, data, size, lev), cw)):
            ax.text(cx + 1.0, y - rh / 2, v_, fontsize=pt(1.45), va="center", zorder=6, fontweight="bold" if j == 0 else "normal")
            cx += w_
        y -= rh
    ax.add_patch(Rectangle((tx, y), sum(cw), ty - y, fill=False, ec=INK, lw=LW_MED, zorder=7))
    log("schedule", sched)
    y = textblock(ax, tx, y - 5, [
        "Dump pocket walls (2 no.)  600 x 9 000 long x 9 000 high, 8 000 clear",
        "Crusher support walls (2 no.)  1 000 x 7 000 x 2 000 high, 4 000 clear",
        "Crusher deck  7 000 x 7 000 x 200 at EL +2.000/+2.200, opening 3 200 x 3 000",
        "Platforms EL +5.200  3 600 x 7 000 (W), 3 400 x 7 000 (E), 4 600 x 2 600 (S)",
        "Stair  1 000 wide, %d risers x %.0f mm, going %.0f mm, %.1f°" % (STAIR_N, STAIR_RISE * 1000, STAIR_GOING * 1000, STAIR_ANG),
        "Building grid  12 800 (A-B) x 16 700 (1-3), eaves EL +14.500",
    ], size=1.5, title="CONCRETE, STRUCTURE AND ACCESS")

    # ---------------- 3D view (model render)
    rpath = os.path.join(ROOT, "renders", "14_primary_crusher.png")
    if os.path.exists(rpath):
        img = plt.imread(rpath)
        ih, iw = img.shape[0], img.shape[1]
        w3 = 255.0
        h3 = w3 * ih / iw
        ax.imshow(img, extent=(372, 372 + w3, 32, 32 + h3), zorder=1, interpolation="lanczos")
        ax.add_patch(Rectangle((372, 32), w3, h3, fill=False, ec=INK, lw=LW_THIN, zorder=2))
        ax.set_xlim(0, sh.w)
        ax.set_ylim(0, sh.h)
        ax.set_aspect("auto")
        ax.text(372, 32 + h3 + 2, "3D VIEW - primary crushing from the 3D model (renders/14_primary_crusher.png)", fontsize=pt(2.0),
                fontweight="bold", va="bottom")

    # ---------------- design data + notes
    textblock(ax, 30, 196, [
        "Feed  1.0 Mtpa ROM ore by 90 t haul trucks; crushing 176 t/h average, 220 t/h design (65 % utilisation)",
        "ROM bin  %.0f m³ live (~%.0f t at 2.0 t/m³); static grizzly bars 140 mm at 600 mm c/c; pedestal rock breaker" % (BIN_VOL, BIN_VOL * 2.0),
        "Vibrating grizzly feeder  1.5 m x 6.2 m, 5° decline, -125 mm fines bypass to the discharge conveyor",
        "Jaw crusher  single toggle 1,100 x 1,400 mm, 160 kW, CSS 150 mm",
        "Discharge conveyor 100-CV-001  1,200 mm belt, %s mm between pulleys (horizontal), lift %s mm" % (mm(cv["y1"] - cv["y0"]),
                                                                                                  mm(cv["z1"] - cv["z0"])),
        "Dust collector  pulse-jet, 25,000 m³/h, hoods at the VGF, crusher feed and discharge",
    ], size=1.6, title="DESIGN DATA")
    sh.notes(30, 150, [
        "Dimensions in millimetres; levels (EL) in metres above finished ground at the crusher (±0.000).",
        "Plant grid: E = model X, N = model Y. Building grid A-B / 1-3 as shown.",
        "All dimensions measured from the 3D model CIP_Au_Cu_Plant.FCStd (component bounding boxes) - concept level;",
        "   equipment outlines to be replaced by vendor certified drawings at detail design.",
        "Static grizzly: modelled bars at 600 mm centres give 460 mm clear vs 600 mm aperture in the design basis -",
        "   set bar centres to 740 mm (or reduce bar count) at detail design.",
        "Sections are true cuts of the model: hatched = concrete, blue = steel, buff = equipment cut faces.",
        "Component details: CIP-100-DE-001 and CIP-100-DE-002. General arrangement: CIP-100-GA-001.",
    ], width=320, size=1.6)
    save(sh, no, "crushing_dimensioned")


# ================================================================================================ CIP-100-DE-001
def sheet_de1():
    no = "CIP-100-DE-001"
    sh = Sheet("A1")
    sh.title_block("PRIMARY CRUSHING - COMPONENT DETAILS (1 OF 2)", "ROM bin, grizzly, vibrating grizzly feeder, jaw crusher, concrete",
                   no, "AS SHOWN", "1 of 2", discipline="MECHANICAL")
    ax = sh.ax
    ax.text(30, 580, "PRIMARY CRUSHING - COMPONENT DETAILS (1 OF 2)", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")

    # ---------------- D1 ROM bin + static grizzly
    header(ax, 30, 562, 400, "D1   ROM BIN 100-BN-001 AND STATIC GRIZZLY 100-GZ-001")
    bin_items = find(["100-BN-001 ROM bin", "100-GZ-001"])
    bn, gz = BB("100-BN-001 ROM bin"), BB("100-GZ-001")
    P = View(sh, bin_items, "plan", (-101.3, -92.7, 142.0, 149.6), 50, (54, 378), title="D1-A  PLAN")
    P.dim(bn["x0"], bn["x1"], bn["y1"], 5.0)
    P.dim(bn["y0"], bn["y1"], bn["x0"], -6.0, orient="v")
    P.dim(CX0 - 3.0, CX0 - 2.4, bn["y0"], -5.0, text="600 c/c", ea=bn["y0"], eb=bn["y0"])
    P.dim(gz["x0"], gz["x1"], bn["y0"], -11.0, text="%s (11 BARS 140 WIDE)" % mm(gz["x1"] - gz["x0"]))
    P.cl(bn["y0"], bn["y1"], CX0, "v", "CL E %.3f" % CX0)
    P.cl(bn["x0"], bn["x1"], 145.8, "h", "CL N 145.800")
    S = View(sh, bin_items, "side", (142.0, 149.6, 5.9, 9.7), 50, (250, 454), cutc=("x", CX0, "<"), title="D1-B  SECTION (LOOKING WEST)")
    S.dim(bn["y0"], bn["y1"], PAD, 5.0)
    S.dim(144.7, 146.9, 6.3, -4.0, text="2 200 OUTLET")
    S.dim(6.3, PAD, bn["y1"], 6.0, orient="v")
    S.el(bn["y1"] + 0.3, PAD, "EL +9.000", side="right", size=1.4)
    S.el(146.9 + 0.3, 6.3, "EL +6.300", side="right", size=1.4)
    S.note(143.0, 8.0, "300 WALL (PLATE + WEAR LINERS)", -3, 6, size=1.4)
    F = View(sh, bin_items, "elev", (-101.3, -92.7, 5.9, 9.7), 50, (250, 365), cutc=("y", 145.8, ">"), title="D1-C  SECTION (LOOKING NORTH)")
    F.dim(bn["x0"], bn["x1"], PAD, 5.0)
    F.dim(CX0 - 0.9, CX0 + 0.9, 6.3, -4.0, text="1 800 OUTLET")
    textblock(ax, 54, 352, [
        "*Live volume %.1f m³ (~%.0f t at 2.0 t/m³)" % (BIN_VOL, BIN_VOL * 2.0),
        "Inside top %s x %s, outlet %s x %s, depth %s" % (mm(BIN_IN_TOP[0]), mm(BIN_IN_TOP[1]), mm(BIN_IN_BOT[0]), mm(BIN_IN_BOT[1]),
                                                       mm(BIN_Z[0] - BIN_Z[1])),
        "Wall slopes %.0f° (E-W) and %.0f° (N-S) from horizontal" % (BIN_SLOPE_EW, BIN_SLOPE_NS),
        "Grizzly: 11 bars 140 x 250 at 600 c/c = 460 clear",
        "  (design basis 600 aperture: 740 c/c at detail design)",
        "Pedestal rock breaker breaks oversize on the grizzly",
    ], size=1.5, title="DATA")

    # ---------------- D2 vibrating grizzly feeder
    header(ax, 440, 562, 386, "D2   VIBRATING GRIZZLY FEEDER 100-FE-001 AND UNDERSIZE BYPASS CHUTE")
    fe_items = find(["100-FE-001"])
    fe, bp = BB("100-FE-001 Vibrating", "100-FE-001 screen", "100-FE-001 springs"), BB("100-FE-001 grizzly undersize")
    deck = BB("100-FE-001 screen")
    E2 = View(sh, fe_items, "side", (139.2, 147.2, 1.2, 7.2), 50, (466, 404), title="D2-A  ELEVATION (LOOKING WEST)")
    E2.dim(fe["y0"], fe["y1"], fe["z1"], 5.0, text="%s OVERALL" % mm(fe["y1"] - fe["y0"]))
    E2.dim(bp["y0"], bp["y1"], 1.5, -4.0, ea=5.0, eb=5.0, text="%s CHUTE TOP" % mm(bp["y1"] - bp["y0"]))
    E2.dim(1.5, 5.0, bp["y1"], 5.0, orient="v")
    E2.el(fe["y1"] + 0.2, fe["z0"], "EL +%.3f SUPPORT" % fe["z0"], side="right", size=1.35)
    E2.el(bp["y1"] + 0.2, 1.5, "EL +1.500", side="right", size=1.35)
    E2.note(144.0, deck["z1"] - 0.1, "DECK 5° DECLINE TO CRUSHER", 0, 9, size=1.4)
    E2.note(141.0, 5.9, "DISCHARGE TO JAW", -4, 5, size=1.4)
    P2 = View(sh, fe_items, "plan", (-98.7, -94.9, 139.2, 147.2), 50, (690, 372), title="D2-B  PLAN")
    P2.dim(CX0 - 0.75, CX0 + 0.75, fe["y0"], -5.0, text="1 500 DECK")
    P2.dim(fe["x0"], fe["x1"], fe["y1"], 5.0)
    P2.dim(fe["y0"], fe["y1"], fe["x1"], 5.0, orient="v")
    textblock(ax, 466, 352, [
        "*1.5 m x 6.2 m vibrating grizzly feeder, 5° decline",
        "Grizzly section removes -125 mm fines to the bypass chute",
        "Bypass chute top %s x %s at EL +5.000, outlet 900 x 1 000 at EL +1.500" % (mm(1.5), mm(2.0)),
        "Spring-mounted on 4 coil-spring sets; twin exciter drive",
        "Feed: ROM bin outlet 1 800 x 2 200 at EL +6.300",
    ], size=1.5, title="DATA")

    # ---------------- D3 jaw crusher
    header(ax, 30, 294, 400, "D3   PRIMARY JAW CRUSHER 100-CR-001, DRIVE AND DISCHARGE CHUTE")
    cr_items = find(["100-CR-001"])
    body, fly, drv, ch = BB("100-CR-001 Primary"), BB("100-CR-001 flywheels"), BB("100-CR-001 drive"), BB("100-CR-001 discharge")
    F3 = View(sh, cr_items, "elev", (-99.8, -91.4, 1.2, 6.5), 50, (54, 164), title="D3-A  FRONT ELEVATION (LOOKING NORTH)")
    F3.dim(fly["x0"], fly["x1"], fly["z1"], 4.0, text="%s OVER FLYWHEELS" % mm(fly["x1"] - fly["x0"]))
    F3.dim(CX0 - 1.6, CX0 + 1.6, 2.2, -4.0, text="3 200 BODY")
    F3.dim(CX0, CX0 + 4.2, 2.2, -10.0, text="4 200 CL TO CL MOTOR")
    F3.dim(body["z0"], body["z1"], fly["x0"], -5.0, orient="v")
    F3.el(-91.6, 2.2, "EL +2.200 DECK", side="left", size=1.35)
    F3.el(-91.6, body["z1"], "EL +%.3f" % body["z1"], side="left", size=1.35)
    F3.note(CX0 - 1.9, 4.3, "FLYWHEELS Ø2 100", -6, 8, size=1.4)
    F3.note(ch["x0"] + 0.3, ch["z0"], "DISCHARGE CHUTE TO EL +1.550", -3, -6, size=1.4)
    S3 = View(sh, cr_items, "side", (135.4, 140.8, 1.2, 6.5), 50, (256, 164), title="D3-B  SIDE (LOOKING WEST)")
    S3.dim(body["y0"], body["y1"], 2.2, -4.0, text="%s OVERALL" % mm(body["y1"] - body["y0"]))
    S3.dim(JY - 1.7, JY + 1.7, body["z1"] - 1.0, 9.0, text="3 400 BODY")
    S3.note(JY + 1.3, 5.9, "FEED OPENING 1 100 x 1 400", 2, 6, size=1.4)
    S3.note(JY + 0.6, 4.3, "ECCENTRIC SHAFT CL EL +4.300", 6, -2, size=1.4)
    P3 = View(sh, cr_items, "plan", (-99.8, -91.4, 135.4, 140.8), 50, (54, 44), title="D3-C  PLAN")
    P3.dim(body["x0"], body["x1"], body["y0"], -4.0, text="%s BASE FRAME" % mm(body["x1"] - body["x0"]))
    P3.dim(body["y0"], body["y1"], body["x0"], -5.0, orient="v")
    P3.dim(drv["x0"], drv["x1"], drv["y1"], 4.0, text="%s DRIVE" % mm(drv["x1"] - drv["x0"]))
    textblock(ax, 256, 142, [
        "*Single-toggle jaw crusher 1 100 x 1 400 (gape x width)",
        "160 kW, CSS 150 mm, ~220 t/h design",
        "Body %s x %s x %s; base on 1 000 thick walls" % (mm(3.2), mm(3.4), mm(2.8)),
        "Flywheels Ø2 100, shaft CL EL +4.300",
        "Motor CL 4 200 east of crusher CL; V-belt drive",
        "Discharge chute %s x %s to EL +1.550" % (mm(ch["x1"] - ch["x0"]), mm(ch["y1"] - ch["y0"])),
        "Monorail hoist 25 t above (CIP-100-DE-002, D6)",
    ], size=1.5, title="DATA")

    # ---------------- D4 concrete
    header(ax, 440, 294, 386, "D4   CONCRETE: DUMP POCKET WALLS, CRUSHER SUPPORT WALLS AND DECK")
    conc = trim(find(["100 - concrete"]), (-102.2, 127.0, -91.8, 150.0))
    S4 = View(sh, conc, "side", (127.6, 150.2, -0.8, 9.8), 100, (466, 168), cutc=("x", CX0, "<"), title="D4-A  SECTION (LOOKING WEST)")
    S4.dim(140.0, 149.0, PAD, 4.0, text="9 000 POCKET WALLS")
    S4.dim(0.0, PAD, 149.0, 5.0, orient="v")
    S4.dim(134.5, 141.5, 0.0, -5.0, text="7 000 SUPPORT WALLS / DECK")
    S4.dim(136.5, 139.5, 2.2, 3.0, text="3 000 OPENING")
    S4.dim(0.0, 2.0, 134.5, -5.0, orient="v")
    S4.el(129.0, 2.2, "EL +2.200", side="right", size=1.35, lead_to=134.5)
    P4 = View(sh, conc, "plan", (-102.4, -91.6, 133.6, 149.8), 100, (716, 112), title="D4-B  PLAN")
    P4.chain([CX0 - 4.6, CX0 - 4.0, CX0 + 4.0, CX0 + 4.6], 149.0, 4.0)
    P4.chain([CX0 - 3.0, CX0 - 2.0, CX0 + 2.0, CX0 + 3.0], 134.5, -4.0)
    P4.dim(CX0 - 3.5, CX0 + 3.5, 134.5, -10.0)
    P4.dim(134.5, 141.5, CX0 + 4.6, 4.0, orient="v")
    P4.dim(140.0, 149.0, CX0 - 4.6, -4.0, orient="v")
    textblock(ax, 466, 146, [
        "Dump pocket walls 600 thick, 9 000 high, retain the ROM pad",
        "Crusher support walls 1 000 x 7 000 x 2 000 high; deck 200 thick",
        "Crusher bolted to the deck; opening 3 200 x 3 000 for the discharge chute",
        "Concrete grades, reinforcement and dynamic (crusher) design by the",
        "   structural detail design; vendor load data required",
    ], size=1.45, title="NOTES")
    save(sh, no, "crushing_details_1")


# ================================================================================================ CIP-100-DE-002
def sheet_de2():
    no = "CIP-100-DE-002"
    sh = Sheet("A1")
    sh.title_block("PRIMARY CRUSHING - COMPONENT DETAILS (2 OF 2)", "Conveyor, building, dust collector, access, rock breaker, ROM pad",
                   no, "AS SHOWN", "2 of 2", discipline="MECHANICAL")
    ax = sh.ax
    ax.text(30, 580, "PRIMARY CRUSHING - COMPONENT DETAILS (2 OF 2)", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")

    # ---------------- D5 discharge conveyor
    header(ax, 30, 562, 540, "D5   CRUSHER DISCHARGE CONVEYOR 100-CV-001, TRAMP MAGNET 100-MG-001, METAL DETECTOR 100-MD-001")
    reg5 = (-99.8, 110.5, -94.2, 145.0)
    cv_items = find(["100-CV-001", "100-MG-001", "100-MD-001", "150-CV-001", "100-CR-001 discharge", "100-FE-001 grizzly undersize"])
    cv_items += trim(find(["100 - structural steel", "100 - grating"]), reg5)
    cv, mg, md = BB("100-CV-001 Crusher discharge (sacrificial) conveyor - belt"), BB("100-MG-001"), BB("100-MD-001")
    E5 = View(sh, cv_items, "side", (110.5, 145.0, -0.8, 6.4), 100, (48, 470), title="D5-A  ELEVATION (LOOKING WEST)")
    E5.dim(cv["y0"], cv["y1"], 0.0, -6.0, text="%s BETWEEN PULLEYS (HORIZONTAL)" % mm(cv["y1"] - cv["y0"]))
    E5.chain([(md["y0"] + md["y1"]) / 2, (mg["y0"] + mg["y1"]) / 2, cv["y0"]], 0.0, -12.0)
    E5.dim(cv["z0"], cv["z1"], cv["y0"], -6.0, orient="v", text="%s LIFT" % mm(cv["z1"] - cv["z0"]))
    ang = math.degrees(math.atan((cv["z1"] - cv["z0"]) / (cv["y1"] - cv["y0"])))
    E5.note(133.0, cv["z0"] + (cv["y1"] - 133.0) / (cv["y1"] - cv["y0"]) * (cv["z1"] - cv["z0"]), "BELT 1 200, %.1f° INCLINE" % ang, 4, 10,
            size=1.4)
    E5.el(cv["y1"] + 0.4, cv["z0"], "EL +%.3f TAIL" % cv["z0"], side="right", size=1.35)
    E5.el(cv["y0"] - 0.4, cv["z1"], "EL +%.3f HEAD" % cv["z1"], side="left", size=1.35)
    E5.el(mg["y0"] - 0.3, mg["z0"], "EL +%.3f" % mg["z0"], side="left", size=1.35)
    E5.note((mg["y0"] + mg["y1"]) / 2, mg["z1"], "TRAMP MAGNET %s x %s" % (mm(mg["x1"] - mg["x0"]), mm(mg["y1"] - mg["y0"])), 0, 7, size=1.4,
            ha="center")
    E5.note((md["y0"] + md["y1"]) / 2, md["z1"], "METAL DETECTOR", -2, 6, size=1.4)
    E5.note(116.0, 3.0, "150-CV-001 TO STOCKPILE", -4, -6, size=1.4)
    E5.note(142.0, 2.0, "CRUSHER + BYPASS FEED", 3, 8, size=1.4)
    xs_items = find(["100-CV-001 Crusher discharge (sacrificial) conveyor"]) + trim(find(["100 - grating"]), (-99.6, 132.0, -94.4, 135.0))
    zc = cv["z0"] + (cv["y1"] - 133.0) / (cv["y1"] - cv["y0"]) * (cv["z1"] - cv["z0"])
    idl = BB("100-CV-001 Crusher discharge (sacrificial) conveyor - idlers")
    X5 = View(sh, xs_items, "elev", (-98.6, -95.4, zc - 1.0, zc + 0.7), 25, (430, 462), cutc=("yslab", 133.0, 134.5),
              title="D5-B  SECTION AT N 133.000 (LOOKING NORTH)", sub="slice 133.000 - 134.500")
    X5.dim(cv["x0"], cv["x1"], zc + 0.1, 5.0, text="%s BELT" % mm(cv["x1"] - cv["x0"]))
    X5.dim(idl["x0"], idl["x1"], zc - 0.4, -6.0, text="%s IDLER FRAME" % mm(idl["x1"] - idl["x0"]))

    # ---------------- D6 building
    header(ax, 600, 562, 226, "D6   CRUSHER BUILDING 100-BD-001 + HOIST")
    reg6 = (-104.0, 131.5, -90.0, 149.5)
    b_items = trim(find(["100 - structural steel"]), reg6) + find(["100-BD-001", "100-HO-001"])
    roof = BB("100-BD-001")
    F6 = View(sh, b_items, "elev", (-105.0, -89.0, -0.5, 15.5), 200, (604, 462), title="D6-A  FRONT")
    F6.dim(GRID_X["A"], GRID_X["B"], 0.0, -4.0)
    F6.dim(roof["x0"], roof["x1"], roof["z1"], 3.0)
    F6.dim(0.0, roof["z1"], GRID_X["A"], -4.0, orient="v")
    F6.el(-89.5, 13.6, "MONORAIL +13.600", side="left", size=1.3, lead_to=CX0)
    S6 = View(sh, b_items, "side", (131.0, 150.0, -0.5, 15.5), 200, (712, 462), title="D6-B  SIDE")
    S6.chain([GRID_Y["1"], GRID_Y["2"], GRID_Y["3"]], 0.0, -4.0)
    S6.dim(roof["y0"], roof["y1"], roof["z1"], 3.0)

    # ---------------- D7 dust collector
    header(ax, 30, 424, 250, "D7   DUST COLLECTOR 100-DC-001 AND DUCTS")
    dc = BB("100-DC-001")
    reg7 = (-87.7, 138.4, -84.3, 142.9)
    d_items = find(["100-DC-001", "100 dust extraction ducts"]) + trim(find(["100 - structural steel"]), reg7)
    F7 = View(sh, d_items, "elev", (-96.0, -83.4, -0.4, 12.6), 100, (40, 272), title="D7-A  FRONT (LOOKING NORTH)")
    F7.dim(dc["x0"], dc["x1"], 7.0, 3.0)
    F7.dim(3.0, 7.0, dc["x1"], 4.0, orient="v", text="4 000 BAG HOUSE")
    F7.dim(1.4, 3.0, dc["x1"], 4.0, orient="v", text="1 600 HOPPER")
    F7.el(dc["x1"] + 0.6, dc["z1"], "EL +%.3f STACK" % dc["z1"], side="right", size=1.3)
    F7.note(-91.5, 6.6, "DUCTS Ø600 / Ø500 TO CRUSHER AND VGF HOODS", 0, 12, size=1.35, ha="center")
    F7.note(dc["x0"] + 0.2, 1.5, "4 LEGS AT 2 300 c/c", -6, -4, size=1.35)
    S7 = View(sh, d_items, "side", (137.4, 144.6, -0.4, 12.6), 100, (190, 272), title="D7-B  SIDE")
    S7.dim(140.0 - 1.25, 140.0 + 1.25, 7.0, 3.0)

    # ---------------- D8 platforms + stair
    header(ax, 290, 424, 160, "D8   PLATFORMS EL +5.200 AND STAIR")
    reg8 = (-103.4, 125.6, -90.6, 140.4)
    p_items = trim(find(["100 - grating", "100 - structural steel"]), reg8)
    P8 = View(sh, p_items, "plan", (-103.6, -90.4, 125.4, 140.6), 100, (300, 254), title="D8-A  PLAN")
    P8.dim(CX0 - 5.8, CX0 - 2.2, 140.0, 4.0)
    P8.dim(CX0 + 2.4, CX0 + 5.8, 140.0, 4.0)
    P8.dim(133.0, 140.0, CX0 + 5.8, 4.0, orient="v")
    P8.dim(133.0, 135.6, CX0 + 2.4, -4.0, orient="v", ea=CX0 + 2.0, eb=CX0 + 2.0)
    P8.dim(126.0, 133.0, CX0 - 5.8, -4.0, orient="v", text="7 000 STAIR GOING")
    P8.dim(CX0 - 5.8, CX0 - 4.8, 126.0, -4.0, text="1 000")
    textblock(ax, 300, 236, [
        "Stair %d risers x %.0f, going %.0f, %.1f°" % (STAIR_N, STAIR_RISE * 1000, STAIR_GOING * 1000, STAIR_ANG),
        "Grating decks with toe plates and handrails",
    ], size=1.35)

    # ---------------- D9 rock breaker + cabin
    header(ax, 460, 424, 366, "D9   PEDESTAL ROCK BREAKER 100-RK-001 AND OPERATOR CABIN 100-CB-001")
    r_items = find(["100-RK-001", "100-CB-001", "100-BN-001 ROM bin", "100-GZ-001", "100-WL-001"])
    cab = BB("100-CB-001")
    P9 = View(sh, r_items, "plan", (-101.0, -85.2, 142.0, 153.6), 100, (466, 290), title="D9-A  PLAN")
    P9.dim(CX0, RB_PED[0], 153.0, 0.0, ea=153.0, eb=RB_PED[1], text="5 500")
    P9.dim(CX0, (cab["x0"] + cab["x1"]) / 2, 153.6, 4.0, ea=153.6, eb=cab["y1"], text="9 500 CL BIN - CL CABIN")
    P9.dim(cab["x0"], cab["x1"], cab["y0"], -4.0)
    P9.dim(cab["y0"], cab["y1"], cab["x1"], 4.0, orient="v")
    xa, ya = P9.T(*RB_PED)
    xb, yb = P9.T(*RB_TIP)
    ax.plot([xa, xb], [ya, yb], color=DIM, lw=0.4, zorder=30)
    ax.text((xa + xb) / 2 + 1, (ya + yb) / 2 + 1, "REACH %s" % mm(RB_REACH), fontsize=pt(1.4), color=DIM, rotation=math.degrees(
        math.atan2(yb - ya, xb - xa)) + 180, rotation_mode="anchor", zorder=31)
    ax.add_patch(matplotlib.patches.Arc((xa, ya), 2 * RB_REACH * P9.k, 2 * RB_REACH * P9.k, theta1=205, theta2=255, color=DIM, lw=0.3,
                                        ls="--", zorder=30))
    E9 = View(sh, r_items, "elev", (-101.0, -85.2, 8.4, 13.2), 100, (640, 330), title="D9-B  ELEVATION (LOOKING NORTH)")
    rk = BB("100-RK-001")
    E9.dim(PAD, rk["z1"], rk["x1"], 4.0, orient="v")
    E9.dim(PAD, cab["z1"], cab["x1"], 4.0, orient="v")
    E9.el(-100.6, PAD, "EL +9.000", side="right", size=1.3)
    textblock(ax, 640, 316, [
        "Pedestal Ø1 400 x 1 600 on the ROM pad, boom reach %s (model);" % mm(RB_REACH),
        "   rated ~8 m reach, 1 500 kg hammer",
        "Cabin %s x %s x %s, window over the bin" % (mm(cab["x1"] - cab["x0"]), mm(cab["y1"] - cab["y0"]), mm(cab["z1"] - cab["z0"])),
    ], size=1.4)

    # ---------------- D10 ROM pad, wall, ramp
    header(ax, 30, 222, 610, "D10   ROM PAD 100-PD-001, MSE TIPPING WALL 100-WL-001 AND HAUL RAMP 100-PD-002")
    pd_items = find(["100-PD-001", "100-PD-002", "100-WL-001"])
    pad, ramp, wall = BB("100-PD-001"), BB("100-PD-002"), BB("100-WL-001")
    L10 = View(sh, pd_items, "elev", (-124.0, 2.0, -1.0, 11.0), 500, (48, 172), cutc=("y", 159.0, ">"),
               title="D10-A  LONGITUDINAL SECTION AT N 159.000 (LOOKING NORTH)")
    L10.dim(pad["x0"], pad["x1"], PAD, 4.0, text="%s ROM PAD" % mm(pad["x1"] - pad["x0"]))
    L10.dim(ramp["x0"], ramp["x1"], PAD, 4.0, text="%s RAMP 1:8 (12.5 %%)" % mm(ramp["x1"] - ramp["x0"]))
    L10.dim(0.0, PAD, pad["x0"], -4.0, orient="v")
    L10.el(pad["x1"] - 8, PAD, "EL +9.000", side="right", size=1.35)
    X10 = View(sh, pd_items, "side", (146.0, 172.0, -0.6, 10.6), 200, (340, 120), cutc=("x", -110.0, "<"),
               title="D10-B  CROSS-SECTION AT E -110.000 (LOOKING WEST)")
    X10.dim(pad["y0"], pad["y1"], PAD, 4.0)
    X10.dim(0.0, wall["z1"], wall["y0"], -4.0, orient="v")
    X10.note(wall["y0"] + 0.2, wall["z1"] - 0.4, "%s PARAPET (WHEEL STOP)" % mm(wall["z1"] - PAD), 4, 6, size=1.35)
    X10.note(wall["y0"] + 0.2, 4.0, "MSE WALL 400 FACE", -3, 0, size=1.35)
    textblock(ax, 48, 140, [
        "ROM pad %s x %s at EL +9.000, engineered fill" % (mm(pad["x1"] - pad["x0"]), mm(pad["y1"] - pad["y0"])),
        "Haul ramp %s long x %s wide at 1:8, from EL ±0.000 (E 0.000) to EL +9.000" % (mm(ramp["x1"] - ramp["x0"]), mm(ramp["y1"] - ramp["y0"])),
        "MSE (reinforced-earth) tipping wall %s long, face to EL +9.000, %s parapet" % (mm(wall["x1"] - wall["x0"]), mm(wall["z1"] - PAD)),
        "Tipping notch 7 000 wide at the bin; 90 t haul trucks reverse-tip",
    ], size=1.5, title="DATA")
    tb = sh.title_block_box()
    sh.notes(tb[0] + 2, 222, [
        "Dimensions in mm; levels in m above finished ground at the crusher.",
        "Measured from the 3D model (component bounding boxes); concept level.",
        "Equipment outlines to be replaced by vendor drawings at detail design.",
        "Arrangement and sections: CIP-100-GA-002; details 1 of 2: CIP-100-DE-001.",
    ], width=tb[2] - tb[0] - 4, size=1.5)
    save(sh, no, "crushing_details_2")


SHEETS = [("CIP-100-GA-002", sheet_ga), ("CIP-100-DE-001", sheet_de1), ("CIP-100-DE-002", sheet_de2)]
for no_, fn_ in SHEETS:
    if DL.ONLY and no_ not in DL.ONLY:
        continue
    try:
        fn_()
    except Exception:
        import traceback
        log("FAILED", no_, traceback.format_exc())
DL.LOG.close()
