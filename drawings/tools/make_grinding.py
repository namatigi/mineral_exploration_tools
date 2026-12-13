# -*- coding: utf-8 -*-
"""
SABC grinding plant (area 160) - dimensioned detail drawings (A1), generated from the 3D model CIP_Au_Cu_Plant.FCStd:

  CIP-160-GA-002  dimensioned arrangement: plan 1:200, section A-A (through the SAG mill, looking north) 1:200,
                  section B-B (across both mills, looking west) 1:200, component schedule, 3D view
  CIP-160-DE-001  component details I: SAG mill 160-ML-001 and ball mill 160-ML-002 with drives and foundations
  CIP-160-DE-002  component details II: hydrocyclone cluster + platform, cyclone feed pumpbox + pit + pumps, pebble circuit,
                  mill building + EOT crane, SAG feed chute

Every dimension is measured from the model (component bounding boxes) or taken from the generator constants that built it.
Run with freecadcmd (see run_grinding.sh).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detail_lib import *  # noqa: E402,F401,F403
import detail_lib as DL  # noqa: E402

DL.init_log("make_grinding.log")

# generator constants (cip_au_cu_plant.py, area 160): mills along +x from the feed trunnion inlet x0
SAG = dict(tag="160-ML-001", y=81.0, cz=5.0, x0=-49.0, R=3.05, egl=3.2, head=1.6, tr_r=0.9, tr_len=1.2, trom_r=1.1, trom_len=3.0, side=1,
           mr=0.85, mlen=2.4)
BALL = dict(tag="160-ML-002", y=71.0, cz=4.0, x0=-49.0, R=2.15, egl=6.4, head=0.7, tr_r=0.7, tr_len=1.3, trom_r=0.85, trom_len=1.6, side=-1,
            mr=0.75, mlen=2.2)
for m in (SAG, BALL):
    m["xa"] = m["x0"] + m["tr_len"]
    m["xb"] = m["xa"] + m["head"]
    m["xc"] = m["xb"] + m["egl"]
    m["xd"] = m["xc"] + m["head"]
    m["xe"] = m["xd"] + m["tr_len"]
    m["xf"] = m["xe"] + m["trom_len"]
    m["gx"] = m["xc"] - 0.35
    pr = 0.42 if m["R"] > 2.5 else 0.35
    pd = m["R"] + 0.5 + pr
    m["pz"] = m["cz"] - pd * math.sin(math.radians(15))
    m["yd"] = m["y"] + m["side"] * (m["R"] + 1.6)
    m["brg"] = ((m["x0"] + m["xa"]) / 2.0, (m["xd"] + m["xe"]) / 2.0)
    m["mid"] = (m["xb"] + m["xc"]) / 2.0
BX0, BX1, BY0, BY1, EAVES, RIDGE = -58.0, -22.0, 62.5, 93.0, 20.0, 22.5
GRID_X = [BX0 + 0.15 + (BX1 - BX0 - 0.3) * i / 6.0 for i in range(7)]
GRID_Y = {"A": BY0 + 0.15, "B": BY1 - 0.15}
CRANE_Y, CRANE_Z = (63.0, 92.5), 17.5
CYX, CYY = -53.25, 72.0
BASE = ["160", "150-CV-002", "Slab I", "170"]
FIRST = [("B", "2026-12-13", "First issue for concept review", "AI")]   # new sheets: first issued at Rev B
SKIP = ("handrails", "Haul truck tipping", "Haul truck tyres", "ROM in bin")


def mill_items(m, extra_region):
    its = find([m["tag"]])
    its += trim(find(["160 - concrete"]), extra_region)
    return its


# ================================================================================================ CIP-160-GA-002
def sheet_ga():
    no = "CIP-160-GA-002"
    sh = Sheet("A1")
    sh.title_block("SABC GRINDING - DIMENSIONED ARRANGEMENT", "Plan, sections A-A and B-B, component schedule with dimensions and levels",
                   no, "1:200", "1 of 1", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "SABC GRINDING (AREA 160) - DIMENSIONED ARRANGEMENT", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "SAG feed conveyor 150-CV-002 > SAG mill 6.1 x 3.2 m > trommel > cyclone feed pumpbox > hydrocyclones > ball mill 4.3 x 6.4 m; "
                     "pebbles > cone crusher > back to SAG feed.  Dimensions in mm, levels in m; measured from the 3D model.", fontsize=pt(2.0),
            color=GREY, va="top")
    allit = find(BASE, SKIP)

    # ---------------- plan 1:200
    reg = (-76.0, 60.0, -8.0, 101.0)
    plan_items = [it for it in trim(allit, reg) if not any(k in it[0] for k in ("roof", "EOT crane"))]
    P = View(sh, plan_items, "plan", (reg[0], reg[2], reg[1], reg[3]), 200, (54, 330), title="PLAN", sub="cut below the crane runway")
    for i, gx in enumerate(GRID_X):
        P.grid(str(i + 1), gx, "v", 61.0, 100.0, "start")
    for name, gy in GRID_Y.items():
        P.grid(name, gy, "h", -75.0, -9.0, "start")
    P.chain(GRID_X, 60.0, -12.0)
    P.dim(BX0, BX1, 60.0, -18.0, text="%s BUILDING" % mm(BX1 - BX0))
    P.dim(GRID_Y["A"], GRID_Y["B"], -76.0, -10.0, orient="v")
    P.dim(BY0, BY1, -76.0, -16.0, orient="v", text="%s BUILDING" % mm(BY1 - BY0))
    P.cl(BX0 - 1, BX1 + 1, SAG["y"], "h", "CL SAG  N %.3f" % SAG["y"])
    P.cl(BX0 - 1, BX1 + 1, BALL["y"], "h", "CL BALL MILL  N %.3f" % BALL["y"])
    P.dim(BALL["y"], SAG["y"], -30.0, 0.0, orient="v", ea=-30.0, eb=-30.0)
    P.dim(GRID_X[1], SAG["x0"], 96.0, 0.0, ea=96.0, eb=SAG["y"] + SAG["tr_r"], text=mm(SAG["x0"] - GRID_X[1]))
    P.dim(SAG["x0"], SAG["xf"], 88.8, 0.0, ea=88.8, eb=82.1, text="%s SAG OVERALL" % mm(SAG["xf"] - SAG["x0"]))
    P.dim(BALL["x0"], BALL["xf"], 64.6, 0.0, ea=64.6, eb=69.9, text="%s BALL MILL OVERALL" % mm(BALL["xf"] - BALL["x0"]))
    P.dim(GRID_X[0], CYX, 77.5, 0.0, ea=77.5, eb=73.9, text="%s" % mm(CYX - GRID_X[0]))
    P.dim(GRID_Y["A"], CYY, -59.5, 0.0, orient="v", ea=-59.5, eb=-55.3)
    pb = BB("160-PB-001")
    P.dim(pb["x0"], pb["x1"], pb["y0"], -4.0)
    P.dim(pb["y0"], pb["y1"], pb["x1"], 3.0, orient="v")
    pc = BB("160-CR-001 Pebble")
    P.dim(BX1, (pc["x0"] + pc["x1"]) / 2, 89.0, 0.0, ea=89.0, eb=pc["y1"], text=mm((pc["x0"] + pc["x1"]) / 2 - BX1))
    for u, v, t, dx, dy in ((SAG["mid"], SAG["y"] + 2.0, "SAG MILL 160-ML-001", 0, 0), (BALL["mid"] + 1, BALL["y"] + 1.0, "BALL MILL 160-ML-002", 0, 0),
                            (CYX, CYY, "CYCLONES 160-CY-001", -10, -12), (-36.3, 76.2, "PUMPBOX 160-PB-001", 8, -6),
                            (-33.0, 75.0, "PUMPS 160-PP-001/002", 12, -12), ((pc["x0"] + pc["x1"]) / 2, 83.2, "PEBBLE CRUSHER 160-CR-001", 2, 14),
                            (-25.0, 83.2, "160-CV-003", 0, 7), (-15.0, 91.0, "160-CV-004", 6, 0), (-45.0, 97.5, "160-CV-005 PEBBLE RETURN", 0, 6),
                            (-72.0, 90.0, "160-CV-006", -8, 4), (-62.0, 81.0, "150-CV-002 SAG FEED", -4, 9),
                            (-33.5, 66.6, "GRAVITY TOWER (AREA 170)", 6, -12), (-47.0, 86.2, "SAG DRIVE", -6, 6), (-44.0, 67.2, "BALL MILL DRIVE", 4, -10)):
        if dx == 0 and dy == 0:
            x, y = P.T(u, v)
            ax.text(x, y, t, fontsize=pt(1.5), ha="center", va="center", zorder=33, fontweight="bold",
                    bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.8))
        else:
            P.note(u, v, t, dx, dy, size=1.45)
    P.section_mark("A", SAG["y"], "h", -74.0, -10.0, (0, 1))
    P.section_mark("B", SAG["mid"], "v", 61.5, 99.5, (-1, 0))
    sh.north_arrow(398, 525, r=6.5)

    # ---------------- section A-A 1:200 (through the SAG mill axis, looking north)
    roof = BB("160-BD-001 Grinding mill building - roof")
    A = View(sh, trim(allit, (-77.0, 80.9, -7.0, 101.0)), "elev", (-76.0, -8.0, -2.0, 24.0), 200, (432, 404), cutc=("y", SAG["y"], ">"),
             title="SECTION A-A", sub="through the SAG mill axis, looking north")
    A.dim(SAG["xb"], SAG["xc"], 0.0, -6.0, text="%s EGL" % mm(SAG["egl"]))
    A.dim(SAG["x0"], SAG["xf"], 0.0, -12.0, text="%s SAG MILL OVERALL" % mm(SAG["xf"] - SAG["x0"]))
    A.dim(SAG["cz"] - SAG["R"], SAG["cz"] + SAG["R"], SAG["mid"], 0.0, orient="v", ea=SAG["mid"], eb=SAG["mid"],
          text="Ø%s" % mm(2 * SAG["R"]))
    A.chain([BX0, BX1], EAVES, 6.0, texts=[mm(BX1 - BX0)])
    for z, f, t in ((0.0, -60.0, "EL ±0.000"), (SAG["cz"], SAG["x0"], "EL +%.3f SAG AXIS" % SAG["cz"]), (9.4, -51.9, "EL +9.400 FEED CHUTE"),
                    (CRANE_Z, BX0, "EL +%.3f CRANE RAIL" % CRANE_Z), (EAVES, BX0, "EL +%.3f EAVES" % EAVES), (RIDGE, BX0 + 1, "EL +%.3f RIDGE" % RIDGE)):
        A.el(-75.6, z, t, side="right", lead_to=f, size=1.35)
    A.note(-15.0, 3.0, "PEBBLE CRUSHER", 4, 8, size=1.35)
    A.note(-60.0, 7.5, "150-CV-002", -4, 8, size=1.35)
    A.note(-25.0, 4.5, "160-CV-003", 0, 10, size=1.35, ha="center")

    # ---------------- section B-B 1:200 (across both mills, looking west)
    B = View(sh, trim(allit, (-77.0, 60.0, SAG["mid"] + 0.1, 101.0)), "side", (60.0, 101.0, -2.0, 24.0), 200, (432, 226),
             cutc=("x", SAG["mid"], "<"), title="SECTION B-B", sub="across both mills, looking west")
    B.grid("A", GRID_Y["A"], "v", -1.0, 23.0, "end")
    B.grid("B", GRID_Y["B"], "v", -1.0, 23.0, "end")
    B.dim(GRID_Y["A"], GRID_Y["B"], 0.0, -6.0)
    B.dim(BALL["y"], SAG["y"], 0.0, -12.0, text="%s MILL CLs" % mm(SAG["y"] - BALL["y"]))
    B.dim(CRANE_Y[0], CRANE_Y[1], CRANE_Z, 4.0, text="%s CRANE SPAN" % mm(CRANE_Y[1] - CRANE_Y[0]))
    B.dim(SAG["cz"] - SAG["R"], SAG["cz"] + SAG["R"], SAG["y"] + SAG["R"], 3.0, orient="v", text="Ø%s" % mm(2 * SAG["R"]))
    B.dim(BALL["cz"] - BALL["R"], BALL["cz"] + BALL["R"], BALL["y"] - BALL["R"], -3.0, orient="v", text="Ø%s" % mm(2 * BALL["R"]))
    for z, t in ((SAG["cz"], "EL +5.000"), (BALL["cz"], "EL +4.000"), (11.5, "EL +11.500 CYCLONE PLATFORM"), (CRANE_Z, "EL +17.500"),
                 (EAVES, "EL +20.000"), (RIDGE, "EL +22.500")):
        B.el(100.6, z, t, side="left", size=1.3)

    # ---------------- component schedule
    rows = [
        ("160-BD-001", "Mill building (clad portal frame)", "36 x 30.5 m, 20 m eaves", ["160-BD-001 Grinding mill building - walls"]),
        ("160-CN-001", "EOT crane + runway", "50/10 t", ["160-CN-001"]),
        ("160-ML-001", "SAG mill shell + heads + trunnions", "6.1 x 3.2 m EGL, 1.6 MW", ["160-ML-001 SAG"]),
        ("160-ML-001", "SAG discharge trommel", "Ø2.2 x 3.0 m", ["160-ML-001 discharge"]),
        ("160-ML-001", "SAG girth gear + pinion", "", ["160-ML-001 girth"]),
        ("160-ML-001", "SAG gearbox + motor", "1.6 MW", ["160-ML-001 gearbox", "160-ML-001 mill motor"]),
        ("160-ML-001", "SAG trunnion bearings (2)", "", ["160-ML-001 trunnion"]),
        ("160-ML-002", "Ball mill shell + heads + trunnions", "4.3 x 6.4 m EGL, 1.8 MW", ["160-ML-002 Ball"]),
        ("160-ML-002", "Ball mill trommel", "Ø1.7 x 1.6 m", ["160-ML-002 discharge"]),
        ("160-ML-002", "Ball mill girth gear + pinion", "", ["160-ML-002 girth"]),
        ("160-ML-002", "Ball mill gearbox + motor", "1.8 MW", ["160-ML-002 gearbox", "160-ML-002 mill motor"]),
        ("160-ML-002", "Ball mill trunnion bearings (2)", "", ["160-ML-002 trunnion"]),
        ("160", "SAG feed chute", "from 150-CV-002", ["160 SAG feed chute"]),
        ("160-PB-001", "Cyclone feed pumpbox", "in pit, EL -1.000", ["160-PB-001"]),
        ("160-PP-001/2", "Cyclone feed pumps + motors", "900 m³/h each", ["160-PP-00"]),
        ("160-CY-001", "Hydrocyclone cluster + launders", "6 x 500 mm", ["160-CY-001"]),
        ("160-CV-003", "Pebble conveyor", "800 belt, ~25 t/h", ["160-CV-003"]),
        ("160-CR-001", "Pebble crusher (cone) + motor", "250 kW, CSS 12 mm", ["160-CR-001"]),
        ("160-CV-004", "Crushed pebble conveyor", "800 belt", ["160-CV-004"]),
        ("160-CV-005", "Pebble return conveyor", "800 belt", ["160-CV-005"]),
        ("160-CV-006", "Pebble return transfer conveyor", "800 belt", ["160-CV-006"]),
    ]
    tx, ty = 646.0, 378.0
    cw = [22, 50, 38, 48, 22]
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
        "Building grid 6 x %s = %s (1-7) x %s (A-B)" % (mm(GRID_X[1] - GRID_X[0]), mm(GRID_X[-1] - GRID_X[0]), mm(GRID_Y["B"] - GRID_Y["A"])),
        "Crane runway EL +17.500, rails at N 63.000 / 92.500 (span 29 500)",
        "Mill CLs N 81.000 (SAG) and N 71.000 (ball), feed trunnions at E -49.000",
        "Cyclone platform EL +11.500: 7 500 x 8 000; mill walkway EL +4.200",
        "Pumpbox pit 5 000 x 11 200, floor EL -1.250; slab EL ±0.000",
    ], size=1.45, title="STRUCTURE AND LEVELS")

    # ---------------- 3D view + design data + notes
    rpath = os.path.join(ROOT, "renders", "11_grinding_SABC.png")
    if os.path.exists(rpath):
        img = plt.imread(rpath)
        w3 = 200.0
        h3 = w3 * img.shape[0] / img.shape[1]
        ax.imshow(img, extent=(432, 432 + w3, 32, 32 + h3), zorder=1, interpolation="lanczos")
        ax.add_patch(Rectangle((432, 32), w3, h3, fill=False, ec=INK, lw=LW_THIN, zorder=2))
        ax.set_xlim(0, sh.w)
        ax.set_ylim(0, sh.h)
        ax.set_aspect("auto")
        ax.text(432, 32 + h3 + 2, "3D VIEW - grinding from the 3D model (renders/11_grinding_SABC.png)", fontsize=pt(1.9), fontweight="bold",
                va="bottom")
    textblock(ax, 30, 300, [
        "Feed  125 t/h (1.0 Mtpa, 8 000 h/a), F80 ~150 mm from the coarse ore stockpile via 150-CV-002",
        "SAG mill  Ø6.1 m x 3.2 m EGL, 1.6 MW, 12 % ball charge; trommel Ø2.2 x 3.0 m",
        "Ball mill  Ø4.3 m x 6.4 m EGL, 1.8 MW, 35 % balls, overflow discharge",
        "Specific energy ~27 kWh/t; product P80 106 um (cyclone overflow)",
        "Cyclones  6 x 500 mm (4 operating, 2 standby); circulating load ~250 %",
        "Cyclone feed pumps  900 m³/h each (duty / standby)",
        "Pebble crusher  cone, 250 kW, CSS 12 mm, ~20 % of new feed (~25 t/h)",
    ], size=1.6, title="DESIGN DATA")
    sh.notes(30, 236, [
        "Dimensions in millimetres; levels (EL) in metres above the mill building slab (±0.000).",
        "Plant grid: E = model X, N = model Y. Building grid 1-7 / A-B as shown.",
        "All dimensions measured from the 3D model CIP_Au_Cu_Plant.FCStd - concept level;",
        "   mill and crusher outlines to be replaced by vendor certified drawings.",
        "EOT crane: the model runway gives a 29 500 span (rails N 63.000 / 92.500);",
        "   the equipment list says 34 m - set to 29.5 m at detail design.",
        "Sections are true cuts of the model: hatched = concrete, blue = steel, buff = equipment.",
        "Component details: CIP-160-DE-001 and CIP-160-DE-002. General arrangement: CIP-160-GA-001.",
    ], width=380, size=1.55)
    save(sh, no, "grinding_dimensioned")


# ================================================================================================ CIP-160-DE-001
def mill_detail(sh, m, top, name, ttl):
    ax = sh.ax
    header(ax, 30, top, 796, ttl)
    y, cz, R = m["y"], m["cz"], m["R"]
    side = m["side"]
    reg = (m["x0"] - 2.5, min(y, m["yd"]) - 3.0, m["xf"] + 0.5, max(y, m["yd"]) + 3.0)
    its = mill_items(m, reg)
    shell = BB(m["tag"] + " " + name)
    gear = BB(m["tag"] + " girth")
    mot = BB(m["tag"] + " mill motor")
    gb = BB(m["tag"] + " gearbox")
    # elevation looking north
    xl, xr = m["x0"] - 1.6 if side > 0 else m["x0"] - 1.4, m["xf"] + 0.6
    k_e = 1000.0 / 50
    E = View(sh, its, "elev", (xl, xr, -0.6, cz + R + 1.0), 50, (52, top - 30 - (cz + R + 1.6) * k_e), title="ELEVATION (LOOKING NORTH)")
    E.chain([m["x0"], m["xa"], m["xb"], m["xc"], m["xd"], m["xe"], m["xf"]], cz + R + 0.6, 4.0,
            texts=[mm(m["tr_len"]), mm(m["head"]), "%s EGL" % mm(m["egl"]), mm(m["head"]), mm(m["tr_len"]), mm(m["trom_len"])])
    E.dim(m["x0"], m["xf"], cz + R + 0.6, 10.0, text="%s OVERALL" % mm(m["xf"] - m["x0"]))
    E.dim(cz - R, cz + R, m["mid"], 0.0, orient="v", ea=m["mid"], eb=m["mid"], text="Ø%s SHELL" % mm(2 * R))
    E.chain([m["brg"][0], m["brg"][1]], 0.0, -5.0, texts=["%s BEARING CLs" % mm(m["brg"][1] - m["brg"][0])])
    E.el(xr - 0.3, cz, "EL +%.3f AXIS" % cz, side="left", size=1.35)
    E.el(xl + 0.3, 0.0, "EL ±0.000", side="right", size=1.35)
    E.note(m["gx"] + 0.15, cz + R + 0.5, "GIRTH GEAR Ø%s" % mm(2 * (R + 0.5)), 3, 5, size=1.35)
    E.note((m["xe"] + m["xf"]) / 2, cz + m["trom_r"], "TROMMEL Ø%s" % mm(2 * m["trom_r"]), 2, 6, size=1.35)
    E.note((m["x0"] + m["xa"]) / 2, cz + m["tr_r"], "TRUNNION Ø%s" % mm(2 * m["tr_r"]), -4, 7, size=1.35, ha="right")
    E.note(m["brg"][1], 1.5, "PEDESTAL 1 600 x %s, TOP EL +%.3f" % (mm(2 * m["tr_r"] + 3.0), cz - m["tr_r"] - 0.45), 6, -3, size=1.3)
    # end section looking west through the shell
    yl, yr = min(y - R - 1.2, m["yd"] - 2.0), max(y + R + 1.2, m["yd"] + 2.0)
    S = View(sh, its, "side", (yl, yr, -0.6, cz + R + 1.0), 50, (52 + (xr - xl) * k_e + 22, E.oy), cutc=("x", m["mid"], "<"),
             title="SECTION THROUGH THE SHELL (LOOKING WEST)")
    S.dim(cz - R, cz + R, y - R, -4.0, orient="v", text="Ø%s" % mm(2 * R))
    S.dim(y, m["yd"], 0.0, -5.0, text="%s CL MILL - CL DRIVE" % mm(abs(m["yd"] - y)))
    S.dim(mot["z0"], mot["z1"], m["yd"] + side * 0.85, 4.0 * side if side > 0 else -4.0, orient="v", text="Ø%s MOTOR" % mm(mot["z1"] - mot["z0"]))
    S.el(yr - 0.2, m["pz"], "EL +%.3f DRIVE CL" % m["pz"], side="left", size=1.3)
    # plan
    P = View(sh, its, "plan", (xl, xr, yl, yr), 100, (S.ox + S.w + 26, E.oy + E.h - (yr - yl) * 10), title="PLAN", sub="")
    P.dim(mot["x0"], mot["x1"], m["yd"], 4.0 * side, text="%s MOTOR" % mm(mot["x1"] - mot["x0"]))
    P.dim(gb["x0"], gb["x1"], m["yd"], -4.0 * side, text="%s GEARBOX" % mm(gb["x1"] - gb["x0"]))
    P.dim(y, m["yd"], xr - 0.4, 3.0, orient="v")
    P.cl(m["x0"] - 0.5, m["xf"] + 0.3, y, "h", "CL MILL")
    return E, S, P, shell, gear, mot, gb


def sheet_de1():
    no = "CIP-160-DE-001"
    sh = Sheet("A1")
    sh.title_block("SABC GRINDING - COMPONENT DETAILS (1 OF 2)", "SAG mill and ball mill with drives, bearings and foundations", no,
                   "1:50 / 1:100", "1 of 2", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "SABC GRINDING - COMPONENT DETAILS (1 OF 2): MILLS", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")
    E, S, P, shell, gear, mot, gb = mill_detail(sh, SAG, 562, "SAG", "D1   SAG MILL 160-ML-001 - Ø6.1 m x 3.2 m EGL, 1.6 MW, DRIVE ON THE NORTH SIDE")
    textblock(ax, P.ox, P.oy - 16, [
        "*Shell Ø%s, EGL %s, conical heads %s" % (mm(2 * SAG["R"]), mm(SAG["egl"]), mm(SAG["head"])),
        "Trunnions Ø%s x %s; trommel Ø%s x %s" % (mm(2 * SAG["tr_r"]), mm(SAG["tr_len"]), mm(2 * SAG["trom_r"]), mm(SAG["trom_len"])),
        "Axis EL +%.3f; bearing CLs %s apart" % (SAG["cz"], mm(SAG["brg"][1] - SAG["brg"][0])),
        "Girth gear Ø%s; pinion 15° below the axis" % mm(2 * (SAG["R"] + 0.5)),
        "Gearbox %s x %s x %s; motor Ø%s x %s" % (mm(gb["x1"] - gb["x0"]), mm(gb["y1"] - gb["y0"]), mm(gb["z1"] - gb["z0"]),
                                                 mm(2 * SAG["mr"]), mm(SAG["mlen"])),
        "Drive CL %s north of the mill CL, EL +%.3f" % (mm(SAG["yd"] - SAG["y"]), SAG["pz"]),
        "Pedestals 1 600 x %s to EL +%.3f; drive plinth 2 800 wide" % (mm(2 * SAG["tr_r"] + 3.0), SAG["cz"] - SAG["tr_r"] - 0.45),
        "1.6 MW, 12 % ball charge, F80 ~150 mm",
    ], size=1.5, title="DATA")
    E2, S2, P2, shell2, gear2, mot2, gb2 = mill_detail(sh, BALL, 292, "Ball",
                                                         "D2   BALL MILL 160-ML-002 - Ø4.3 m x 6.4 m EGL, 1.8 MW, OVERFLOW, DRIVE ON THE SOUTH SIDE")
    textblock(ax, P2.ox, P2.oy - 16, [
        "*Shell Ø%s, EGL %s, heads %s" % (mm(2 * BALL["R"]), mm(BALL["egl"]), mm(BALL["head"])),
        "Trunnions Ø%s x %s; trommel Ø%s x %s" % (mm(2 * BALL["tr_r"]), mm(BALL["tr_len"]), mm(2 * BALL["trom_r"]), mm(BALL["trom_len"])),
        "Axis EL +%.3f; bearing CLs %s apart" % (BALL["cz"], mm(BALL["brg"][1] - BALL["brg"][0])),
        "Girth gear Ø%s; drive CL %s south of the mill CL" % (mm(2 * (BALL["R"] + 0.5)), mm(BALL["y"] - BALL["yd"])),
        "Gearbox %s x %s x %s; motor Ø%s x %s" % (mm(gb2["x1"] - gb2["x0"]), mm(gb2["y1"] - gb2["y0"]), mm(gb2["z1"] - gb2["z0"]),
                                                 mm(2 * BALL["mr"]), mm(BALL["mlen"])),
        "1.8 MW, 35 % balls, P80 106 um with the cyclones",
        "Mill CLs 10 000 apart (SAG N 81.000, ball N 71.000)",
        "Foundations: dynamic analysis at detail design",
    ], size=1.5, title="DATA")
    save(sh, no, "grinding_details_1")


# ================================================================================================ CIP-160-DE-002
def sheet_de2():
    no = "CIP-160-DE-002"
    sh = Sheet("A1")
    sh.title_block("SABC GRINDING - COMPONENT DETAILS (2 OF 2)", "Cyclones, pumpbox and pumps, pebble circuit, mill building and crane, feed chute",
                   no, "AS SHOWN", "2 of 2", discipline="MECHANICAL", revs=FIRST)
    ax = sh.ax
    ax.text(30, 580, "SABC GRINDING - COMPONENT DETAILS (2 OF 2)", fontsize=pt(4.6), fontweight="bold", color=ACCENT, va="top")
    ax.text(30, 572, "Dimensions in mm, levels in m, measured from the 3D model. Sections are true cuts (hatched = concrete).", fontsize=pt(2.0),
            color=GREY, va="top")

    # ---------------- D3 cyclone cluster + platform
    header(ax, 30, 562, 390, "D3   HYDROCYCLONE CLUSTER 160-CY-001 AND PLATFORM EL +11.500")
    cy_items = find(["160-CY-001", "170-SP-001"]) + trim(find(["160 - grating", "160 - structural steel"]), (-57.6, 67.6, -49.0, 76.4))
    cyc, lau = BB("160-CY-001 Hydro"), BB("160-CY-001 U/F")
    Pp = View(sh, cy_items, "plan", (-57.8, -48.8, 67.4, 76.6), 100, (52, 432), title="D3-A  PLATFORM PLAN")
    Pp.dim(-57.0, -49.5, 76.0, 4.0)
    Pp.dim(68.0, 76.0, -49.5, 4.0, orient="v")
    Pp.dim(-57.0, CYX, 68.0, -4.0, text=mm(CYX + 57.0))
    Pc = View(sh, find(["160-CY-001"]), "plan", (-55.6, -50.9, 69.6, 74.4), 50, (168, 422), title="D3-B  CLUSTER PLAN")
    Pc.dim(CYX - 1.6, CYX + 1.6, CYY, 0.0, ea=CYY, eb=CYY, text="Ø3 200 PITCH")
    Pc.dim(lau["x0"], lau["x1"], lau["y1"], 4.0, text="Ø%s LAUNDER" % mm(lau["x1"] - lau["x0"]))
    Pc.note(CYX + 1.6 * math.cos(math.radians(30)), CYY + 1.6 * math.sin(math.radians(30)), "6 x Ø500 (540 OD)", 6, 8, size=1.35)
    Ec = View(sh, find(["160-CY-001"]), "elev", (-55.6, -50.9, 11.2, 15.9), 50, (290, 432), cutc=("y", CYY, ">"),
              title="D3-C  SECTION (LOOKING NORTH)")
    for z, t in ((11.55, "EL +11.550 U/F LAUNDER"), (cyc["z0"], "EL +%.3f APEX" % cyc["z0"]), (13.6, "EL +13.600 DISTRIBUTOR"),
                 (15.35, "EL +15.350 O/F LAUNDER")):
        Ec.el(-50.95, z, t, side="right", size=1.25)
    Ec.dim(CYX - 0.7, CYX + 0.7, 15.1, 3.0, text="Ø1 400")
    textblock(ax, 52, 404, [
        "*6 x 500 mm cyclones (4 operating, 2 standby) on a Ø3 200 pitch circle",
        "Central distributor Ø1 400; U/F and O/F ring launders Ø%s" % mm(lau["x1"] - lau["x0"]),
        "Platform 7 500 x 8 000 at EL +11.500, ladder on the west side",
        "U/F splitter 170-SP-001 bleeds ~30 % to gravity",
    ], size=1.45)

    # ---------------- D4 pumpbox + pit + pumps
    header(ax, 430, 562, 396, "D4   CYCLONE FEED PUMPBOX 160-PB-001, PIT AND PUMPS 160-PP-001/002")
    pb_items = find(["160-PB-001", "160-PP-00"]) + trim(find(["160 - concrete"]), (-39.2, 70.4, -33.4, 82.0))
    pb = BB("160-PB-001")
    Pb = View(sh, pb_items, "plan", (-39.5, -30.2, 69.8, 82.6), 100, (452, 396), title="D4-A  PLAN")
    Pb.dim(-38.4, -34.2, 71.0, -4.0, text="4 200 BOX")
    Pb.dim(-38.8, -33.8, 70.6, -10.0, text="5 000 PIT")
    Pb.dim(71.0, 81.4, -38.4, -4.0, orient="v", text="10 400 BOX")
    Pb.dim(75.0, 77.6, -31.0, 4.0, orient="v", text="2 600 PUMP CLs")
    Sb = View(sh, pb_items, "side", (69.8, 82.6, -1.6, 4.4), 100, (580, 470), cutc=("x", -36.3, "<"), title="D4-B  SECTION (LOOKING WEST)")
    Sb.dim(70.6, 81.8, -1.25, -4.0, text="11 200 PIT")
    Sb.dim(-1.0, 2.6, 81.4, 4.0, orient="v", text="3 600")
    Sb.el(70.0, -1.25, "EL -1.250 PIT FLOOR", side="right", size=1.25)
    Sb.el(70.0, 0.0, "EL ±0.000", side="right", size=1.25)
    textblock(ax, 580, 440, [
        "*Pumpbox 4 200 x 10 400 x 3 600, EL -1.000 to +2.600",
        "Receives SAG trommel undersize (N 81) and ball mill",
        "   discharge (N 71); pit 5 000 x 11 200, 300 walls",
        "Pumps: 2 x 900 m³/h (duty / standby) at E -33.000",
    ], size=1.45)

    # ---------------- D5 pebble circuit
    header(ax, 30, 352, 600, "D5   PEBBLE CONVEYOR 160-CV-003 AND PEBBLE CRUSHER 160-CR-001")
    pe_items = find(["160-CV-003", "160-CR-001", "160 trommel oversize", "160 pebble crusher discharge", "160-CV-004", "160-ML-001 discharge"])
    pe_items += trim(find(["160 - structural steel", "160 - concrete"]), (-38.0, 81.5, -11.0, 86.0))
    belt = BB("160-CV-003 Pebble conveyor (trommel O/S to crusher) - belt")
    pc, pcm = BB("160-CR-001 Pebble"), BB("160-CR-001 motor")
    Ep = View(sh, pe_items, "elev", (-38.5, -11.0, -0.5, 7.2), 100, (52, 240), title="D5-A  ELEVATION (LOOKING NORTH)")
    Ep.dim(belt["x0"], belt["x1"], 0.0, -5.0, text="%s BELT (HORIZONTAL)" % mm(belt["x1"] - belt["x0"]))
    Ep.dim(belt["z0"], belt["z1"], belt["x0"], -5.0, orient="v", text="%s LIFT" % mm(belt["z1"] - belt["z0"]))
    ang = math.degrees(math.atan((belt["z1"] - belt["z0"]) / (belt["x1"] - belt["x0"])))
    Ep.note(-25.0, belt["z0"] + (belt["z1"] - belt["z0"]) * (-25.0 - belt["x0"]) / (belt["x1"] - belt["x0"]), "800 BELT, %.0f°" % ang, -3, 9,
            size=1.35)
    Ep.dim(pc["x0"], pc["x1"], 0.0, -5.0, text="3 000 BASE")
    Ep.dim(0.0, pc["z1"], pc["x1"], 4.0, orient="v")
    Ep.note(-15.0, 2.5, "CONE CRUSHER Ø2 200, 250 kW", 7, 8, size=1.35)
    Ep.note(-36.0, 3.0, "TROMMEL O/S CHUTE", -2, 9, size=1.35)
    textblock(ax, 380, 330, [
        "*Pebble conveyor %s horizontal, %.0f°" % (mm(belt["x1"] - belt["x0"]), ang),
        "Cone crusher base 3 000 x 3 000 x 1 800,",
        "   body Ø2 200, top EL +%.3f; motor east" % pc["z1"],
        "Discharge to 160-CV-004 (north), 160-CV-005 (west),",
        "   160-CV-006 onto 150-CV-002 (SAG feed)",
        "~25 t/h pebbles (~20 % of new feed), CSS 12 mm",
    ], size=1.45)

    # ---------------- D6 mill building + crane
    header(ax, 640, 352, 186, "D6   MILL BUILDING + EOT CRANE")
    b_items = trim(find(["160 - structural steel"]), (BX0 - 0.2, BY0 - 0.2, BX1 + 0.2, BY1 + 0.2)) + find(["160-BD-001 Grinding mill building - roof",
                                                                                                               "160-CN-001"])
    Fb = View(sh, b_items, "elev", (BX0 - 1, BX1 + 1, -0.5, RIDGE + 0.8), 250, (650, 232), title="D6-A  FRONT")
    Fb.dim(GRID_X[0], GRID_X[-1], 0.0, -4.0, text="6 x %s = %s" % (mm(GRID_X[1] - GRID_X[0]), mm(GRID_X[-1] - GRID_X[0])))
    Fb.dim(0.0, EAVES, BX0, -4.0, orient="v")
    Sb2 = View(sh, b_items, "side", (BY0 - 1, BY1 + 1, -0.5, RIDGE + 0.8), 250, (650, 120), title="D6-B  SIDE (LOOKING WEST)")
    Sb2.dim(GRID_Y["A"], GRID_Y["B"], 0.0, -4.0)
    Sb2.dim(CRANE_Y[0], CRANE_Y[1], CRANE_Z, 3.0, text="29 500 SPAN")
    Sb2.dim(0.0, RIDGE, BY1 + 0.5, 3.0, orient="v")

    # ---------------- D7 SAG feed chute
    header(ax, 30, 200, 600, "D7   SAG FEED: 150-CV-002 HEAD, FEED CHUTE AND FEED TRUNNION")
    f_items = find(["160 SAG feed chute", "150-CV-002", "160-ML-001 SAG"])
    ch = BB("160 SAG feed chute")
    Ef = View(sh, f_items, "elev", (-56.0, -45.0, 1.5, 10.2), 100, (52, 92), title="D7-A  ELEVATION (LOOKING NORTH)")
    Ef.dim(-51.9, -50.1, 9.4, 4.0, text="1 800 x 1 800")
    Ef.dim(7.8, 9.4, -50.1, 4.0, orient="v", text="1 600")
    Ef.el(-55.7, 9.4, "EL +9.400 CHUTE TOP", side="right", size=1.3)
    Ef.el(-55.7, SAG["cz"], "EL +5.000 MILL AXIS", side="right", size=1.3)
    Ef.note(-51.0, 7.8, "TRANSITION 900 x 900 AT EL +7.800", 8, -6, size=1.3)
    textblock(ax, 230, 182, [
        "*150-CV-002 SAG feed conveyor discharges at EL +9.2 into a",
        "1 800 x 1 800 hopper (EL +9.400 to +7.800, outlet 900 x 900);",
        "a Ø1 000 spout feeds the Ø1 800 feed trunnion at the mill axis.",
        "Pebbles return onto 150-CV-002 via 160-CV-006.",
    ], size=1.45)
    sh.notes(400, 150, [
        "Dimensions in mm; levels in m above the mill building slab.",
        "Measured from the 3D model (bounding boxes); concept level.",
        "Vendor drawings replace the outlines at detail design.",
        "Arrangement and sections: CIP-160-GA-002; mills: CIP-160-DE-001.",
    ], width=240, size=1.45)
    save(sh, no, "grinding_details_2")


SHEETS = [("CIP-160-GA-002", sheet_ga), ("CIP-160-DE-001", sheet_de1), ("CIP-160-DE-002", sheet_de2)]
for no_, fn_ in SHEETS:
    if DL.ONLY and no_ not in DL.ONLY:
        continue
    try:
        fn_()
    except Exception:
        import traceback
        log("FAILED", no_, traceback.format_exc())
DL.LOG.close()
