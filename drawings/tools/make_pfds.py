# -*- coding: utf-8 -*-
"""
Process flow diagrams (PFD) and the electrical single line diagram for the Cu-Au CIP plant.

Run with FreeCAD's python (matplotlib):
    /Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_pfds.py
Outputs: drawings/pdf, drawings/svg, drawings/png  (one file per sheet)
Stream numbers and the indicative mass balance follow the design basis in cip_au_cu_plant.py.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from drawing_common import Sheet, pt, INK, GREY, ACCENT, LW_THIN, LW_MED, LW_THICK, LW_HEAVY  # noqa: E402
import pfd_lib as P  # noqa: E402
from pfd_lib import s, stream, reagent, offpage, product, dot  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
OUTD = os.path.join(ROOT, "drawings")
ONLY = sys.argv[1:]  # optional list of drawing numbers to (re)build

# ------------------------------------------------------------------ indicative mass balance (design basis)
SG = 2.7
MILL = 125.0            # t/h new feed, 8,000 h/a
CRUSH = 176.0           # t/h average while crushing (1.0 Mtpa at 65 % utilisation); design 220 t/h
PEB = 0.20 * MILL       # pebbles
CL = 2.5                # circulating load
CUF = CL * MILL
GRAV = 0.30 * CUF
CONC = 3.8              # Cu concentrate t/h (3 % mass pull)
TAILS = MILL - CONC


def slurry(t, pct):
    """slurry volumetric flow m3/h for t/h solids at % w/w solids"""
    return t / SG + t * (100.0 - pct) / pct


def row(n, desc, t, pct, note=""):
    if t is None:
        return (n, desc, "-", "-", "%.0f" % pct if isinstance(pct, float) else pct, note)
    return (n, desc, "%.1f" % t if t < 20 else "%.0f" % t, "%.0f" % pct, "%.0f" % slurry(t, pct), note)


def sol(n, desc, m3h, note=""):
    return (n, desc, "-", "-", "%.0f" % m3h, note)


LEGEND_ALL = P.STREAM_LEGEND
SHEETS = []


def sheet(dwg):
    def deco(fn):
        SHEETS.append((dwg, fn))
        return fn
    return deco


def frame(title, subtitle, dwg, legend_kinds, notes=None, size="A2", discipline="PROCESS", legend_xy=(410, 180), notes_xy=None):
    sh = Sheet(size)
    no = [d for d, _ in SHEETS].index(dwg) + 1
    sh.title_block(title, subtitle, dwg, "NTS", "%d of %d" % (no, len(SHEETS)), discipline=discipline)
    yy = legend_xy[1]
    if legend_kinds:
        items = []
        for lab, k in LEGEND_ALL:
            if k in legend_kinds:
                col, lw, dash = P.STREAMS[k]
                items.append((lab, col, "dash" if dash else "line"))
        yy = sh.legend(legend_xy[0], legend_xy[1], items, title="STREAM LEGEND")
    if notes:
        nx, ny = notes_xy or (legend_xy[0], yy - 2.0)
        sh.notes(nx, ny, notes, size=1.9)
    return sh


def zoom(sh, box=(20.0, 10.0, 584.0, 410.0), s=1.0, dx=0.0, dy=0.0):
    """axes for the process content: design coordinates in box are drawn at sheet (x*s+dx, y*s+dy), same mm grid"""
    x0, y0, x1, y1 = box
    W, H = sh.w, sh.h
    a = sh.fig.add_axes([(x0 * s + dx) / W, (y0 * s + dy) / H, (x1 - x0) * s / W, (y1 - y0) * s / H])
    a.set_xlim(x0, x1)
    a.set_ylim(y0, y1)
    a.axis("off")
    return a


def tables(ax, rows, x=26.0, y=86.0, split=13, title="STREAM TABLE - indicative, nominal 125 t/h dry ore to milling"):
    if len(rows) <= split:
        P.stream_table(ax, x, y, rows, title=title)
    else:
        P.stream_table(ax, x, y, rows[:split], title=title)
        P.stream_table(ax, x + 188, y, rows[split:], title="")


def save(sh, dwg, name):
    base = "%s_%s" % (dwg, name)
    for sub in ("pdf", "svg", "png"):
        d = os.path.join(OUTD, sub)
        if not os.path.isdir(d):
            os.makedirs(d)
    sh.fig.savefig(os.path.join(OUTD, "pdf", base + ".pdf"))
    sh.fig.savefig(os.path.join(OUTD, "svg", base + ".svg"))
    sh.fig.savefig(os.path.join(OUTD, "png", base + ".png"), dpi=120)
    sh.close()
    print("wrote", base)


def blk(ax, x, y, text, w=56, h=22, fc="#f3f6fa", ec=ACCENT, tsize=2.1):
    return P.box(ax, x, y, w, h, text=text, tsize=tsize, fc=fc, ec=ec, lw=LW_THICK, rounded=True, lab=False)


# ================================================================== 000 overall block flow diagram
@sheet("CIP-000-PF-001")
def bfd():
    sh = frame("OVERALL BLOCK FLOW DIAGRAM", "Cu-Au ore: crushing, SABC grinding, gravity, Cu flotation, leach/CIP, SART, oxide Cu SX-EW",
               "CIP-000-PF-001", ["ore", "slurry", "solution", "carbon", "conc", "acid", "water"], legend_xy=(498, 222))
    ax = sh.ax
    GOLD, CU, OX, SV = "#fff8e1", "#fdecea", "#f3e5f5", "#e8f4fd"
    rom = offpage(ax, 44, 365, "ROM ORE\n1.0 Mtpa", "haul trucks", w=30, h=12, direction="in")
    b100 = blk(ax, 105, 365, "100\nPRIMARY CRUSHING\njaw crusher, CSS 150 mm")
    b150 = blk(ax, 170, 365, "150\nCOARSE ORE STOCKPILE\n4,000 t / 1,500 t live")
    b160 = blk(ax, 235, 365, "160\nSABC GRINDING\nSAG + ball mill + pebble crusher\nP80 106 um", h=26)
    b170 = blk(ax, 235, 305, "170\nGRAVITY CONCENTRATION\n2 x centrifugal + ILR", fc=GOLD)
    b200 = blk(ax, 305, 365, "200\nCu FLOTATION\nrougher-scavenger-cleaner\n+ oxide (NaHS) cells", h=26, fc=CU)
    b210 = blk(ax, 375, 365, "210\nCu CONCENTRATE\nthickener + pressure filter", fc=CU)
    p1 = product(ax, 455, 365, "Cu CONCENTRATE\nPRODUCT 1", w=46, h=14)
    b250 = blk(ax, 375, 305, "250  (MODE C)\nACID LEACH + 3-STAGE CCD", fc=OX)
    b260 = blk(ax, 450, 305, "260  (MODE C)\nCu SX-EW\n2E + 1S, 28 cells", fc=OX)
    p3 = product(ax, 533, 305, "Cu CATHODE\nPRODUCT 3", w=42, h=14)
    b300 = blk(ax, 100, 235, "300\nLEACH FEED THICKENER\n+ 2 LEACH TANKS (NaCN)", fc=GOLD)
    b310 = blk(ax, 170, 235, "310\nCIP ADSORPTION\n6 stages", fc=GOLD)
    b320 = blk(ax, 240, 235, "320\nSAFETY SCREEN +\nTAILS THICKENER", fc=GOLD)
    b320d = blk(ax, 310, 235, "320\nCYANIDE DETOX\nSO2 / air", fc=GOLD)
    b950 = blk(ax, 380, 235, "950\nTAILINGS STORAGE\nFACILITY (lined)", fc="#efebe9")
    bpw = blk(ax, 460, 235, "950 / 810\nRETURN & PROCESS WATER\n450 m3 PW tank", fc=SV)
    b410 = blk(ax, 100, 165, "410\nCARBON REGENERATION\nrotary kiln", fc=GOLD)
    b400 = blk(ax, 170, 165, "400\nACID WASH + AARL ELUTION\n(cold-CN Cu pre-strip)", fc=GOLD)
    b420 = blk(ax, 240, 165, "420\nGOLD ROOM\nEW, calcine, smelt", fc=GOLD)
    p2a = product(ax, 240, 120, "GOLD DORE\nPRODUCT", w=40, h=13, col="#b8860b")
    b600 = blk(ax, 380, 165, "600\nSART\nacidify + NaHS, Cu2S ppt,\nneutralise, CN recovery", h=26, fc=CU)
    p2 = product(ax, 460, 165, "Cu2S\nPRODUCT 2", w=38, h=13)

    s(ax, rom["r"], b100["l"], "ore")
    s(ax, b100["r"], b150["l"], "ore")
    s(ax, b150["r"], b160["l"], "ore")
    s(ax, b160["r"], b200["l"], "slurry", label="cyclone O/F", label_side="above")
    s(ax, b200["r"], b210["l"], "conc")
    s(ax, b210["r"], p1["l"], "conc")
    s(ax, (b160.x - 8, b160.y - 13), (b170.x - 8, b170.y + 11), "slurry", mode="vh", label="U/F bleed 30%", label_side="left")
    s(ax, (b170.x + 8, b170.y + 11), (b160.x + 8, b160.y - 13), "slurry", mode="vh", label="gravity tails", label_side="right")
    # flotation tails split by mode
    s(ax, (b200.x + 10, b200.y - 13), (b250.x - 28, b250.y), "slurry", via=[(b200.x + 10, b250.y)], label="mode C", label_at=0.75)
    s(ax, b250["r"], b260["l"], "acid", label="PLS")
    s(ax, b260["r"], p3["l"], "conc")
    s(ax, (b200.x - 6, b200.y - 13), (b300.x + 10, b300.y + 11), "slurry",
      via=[(b200.x - 6, 270), (b300.x + 10, 270)], label="flotation tails (modes A / B)", label_at=0.55)
    s(ax, (b250.x, b250.y - 11), (b300.x + 20, b300.y + 11), "slurry", via=[(b250.x, 278), (b300.x + 20, 278)],
      label="mode C: washed, neutralised residue", label_at=0.3)
    s(ax, b300["r"], b310["l"], "slurry")
    s(ax, b310["r"], b320["l"], "slurry")
    s(ax, b320["r"], b320d["l"], "slurry", label="U/F")
    s(ax, b320d["r"], b950["l"], "slurry")
    s(ax, b950["r"], bpw["l"], "water", label="decant")
    s(ax, bpw["r"], (b160.x + 18, b160.y + 13), "water", via=[(568, bpw.y), (568, 392), (b160.x + 18, 392)],
      label="process water to grinding & flotation", label_at=0.55)
    # carbon circuit
    s(ax, (b310.x, b310.y - 11), (b400.x, b400.y + 11), "carbon", label="loaded carbon", label_side="right")
    s(ax, b400["r"], b420["l"], "solution", label="eluate")
    s(ax, b400["l"], b410["r"], "carbon")
    s(ax, (b410.x, b410.y + 11), (b310.x - 10, b310.y - 11), "carbon", via=[(b410.x, 200), (b310.x - 10, 200)], label="regenerated carbon",
      label_at=0.35)
    s(ax, (b420.x, b420.y - 11), p2a["t"], "conc")
    s(ax, (b170.x - 26, b170.y - 4), (b420.x - 10, b420.y + 11), "solution", via=[(205, b170.y - 4), (205, 206), (b420.x - 10, 206)],
      label="ILR pregnant\nsolution", label_at=0.35)
    # SART
    s(ax, (b320.x + 10, b320.y - 11), (b600.x - 10, b600.y + 13), "solution", via=[(b320.x + 10, 205), (b600.x - 10, 205)],
      label="thickener O/F (Cu-CN solution)", label_at=0.55)
    s(ax, b600["r"], p2["l"], "conc")
    s(ax, (b600.x, b600.y - 13), (b300.x - 28, b300.y - 5), "solution", via=[(b600.x, 132), (58, 132), (58, b300.y - 5)],
      label="regenerated NaCN solution to leach", label_at=0.35)

    # services strip
    ax.text(26, 104, "SERVICES & INFRASTRUCTURE (serve all areas)", fontsize=pt(2.6), fontweight="bold", color=INK)
    sv = [("700", "CYANIDE\nmake-up & dosing"), ("720", "REAGENTS\nfloc, PAX, MIBC,\nCuSO4, lime, antiscalant"),
          ("810", "WATER SERVICES\nraw, fire, gland,\npotable"), ("850", "POWER 132/11 kV\n2 x 20 MVA +\nemergency gensets"),
          ("900", "MCC & CONTROL\nROOM"), ("940", "ASSAY\nLABORATORY"), ("910-930", "ADMIN, WORKSHOP,\nWAREHOUSE"),
          ("960 / 970", "CAMP VILLAGE\n& AIRSTRIP")]
    for i, (a, t) in enumerate(sv):
        P.box(ax, 50 + i * 45, 85, 41, 24, text="%s\n%s" % (a, t), tsize=1.75, fc=SV, ec=GREY, rounded=True, lab=False)
    ops = [("Mode", "Ore type", "Circuits in operation"),
           ("A", "Sulphide", "Grinding + gravity, Cu flotation, leach/CIP, SART"),
           ("B", "Mixed sulphide/oxide", "Mode A + NaHS sulphidisation oxide flotation"),
           ("C", "Oxide-rich", "Mode B + acid leach/CCD/SX-EW on flotation tails")]
    x0, y0 = 26, 62
    ax.text(x0, y0 + 1.5, "COPPER OPERATING MODES", fontsize=pt(2.4), fontweight="bold", va="bottom")
    for k, r in enumerate(ops):
        yy = y0 - k * 5.0
        ax.add_patch(P.Rectangle((x0, yy - 5.0), 230, 5.0, fc="#e9eef5" if k == 0 else "white", ec=INK, lw=LW_THIN, zorder=20))
        for xx, txt in zip((x0 + 1.5, x0 + 16, x0 + 60), r):
            ax.text(xx, yy - 2.5, txt, fontsize=pt(1.9), va="center", fontweight="bold" if k == 0 else "normal", zorder=22)
    ax.plot([x0 + 14.5, x0 + 14.5], [y0, y0 - 20], color=INK, lw=LW_THIN, zorder=21)
    ax.plot([x0 + 58.5, x0 + 58.5], [y0, y0 - 20], color=INK, lw=LW_THIN, zorder=21)
    sh.notes(270, 62, ["Products: Cu concentrate (flotation), Cu2S (SART), Cu cathode (SX-EW, mode C), gold dore.",
                       "Gravity Au recovered ahead of flotation; ILR solution electrowon in a dedicated cell.",
                       "SART stays on line in all modes and returns free NaCN to leach.",
                       "Block colours: gold circuit (yellow), copper (red), oxide copper (violet), services (blue)."],
             size=1.9)
    return sh


# ================================================================== 100 crushing & stockpile
@sheet("CIP-100-PF-001")
def crushing():
    sh = frame("PRIMARY CRUSHING & COARSE ORE STOCKPILE", "Areas 100 / 150 - ROM bin, vibrating grizzly feeder, jaw crusher, stockpile and reclaim",
               "CIP-100-PF-001", ["ore", "water", "air"],
               notes=["Crushing ~65 % utilisation; design 220 t/h, average 176 t/h.",
                      "Rock breaker clears oversize on the 600 mm static grizzly.",
                      "Tramp magnet and metal detector protect the SAG mill feed.",
                      "Two of three apron feeders normally operating (VSD)."])
    ax = zoom(sh, (24.0, 240.0, 580.0, 404.0), 1.0, 0.0, -48.0)
    rom = offpage(ax, 48, 380, "ROM ORE\nhaul trucks", "from open pit (by others)", w=40, h=11, direction="in")
    bn = P.bin_hopper(ax, 112, 356, 30, 22, "100-BN-001", "ROM bin ~100 t", grizzly=True)
    ax.text(129, 369.5, "100-GZ-001 static grizzly 600 mm", fontsize=pt(1.6), va="bottom", zorder=14)
    rk = P.box(ax, 160, 384, 26, 8, text="ROCK BREAKER", tsize=1.7, lab=False)
    P.tag_text(ax, 160, 379, "100-RK-001", None, size=1.7)
    ax.plot([147, 127], [384, 369], color=INK, lw=LW_THIN, ls=(0, (2, 1.2)), zorder=9)
    fe = P.feeder(ax, 124, 333, 28, 5, "100-FE-001", "Vibrating grizzly feeder")
    cr = P.crusher_jaw(ax, 156, 318, 16, 16, None)
    P.tag_text(ax, 166, 322, "100-CR-001", "Jaw crusher 160 kW\nCSS 150 mm", ha="left", va="center")
    cv1 = P.conveyor(ax, (100, 292), (206, 304), "100-CV-001", "Crusher discharge conveyor", side=1)
    mg = P.box(ax, 197, 313, 13, 4.5, text="MAGNET", tsize=1.4, lab=False)
    P.tag_text(ax, 197, 316.5, "100-MG-001", None, size=1.6, va="bottom")
    cv2 = P.conveyor(ax, (216, 290), (330, 346), "150-CV-001", "Stockpile feed conveyor", side=1)
    P.instr(ax, 238, 309, "MD", "100-MD-001")
    ax.plot([238, 240], [306.4, 302.5], color=INK, lw=LW_THIN, zorder=9)
    stp = P.stockpile(ax, 330, 300, 84, 40, lab=False)
    P.tag_text(ax, 375, 306, "150-ST-001", "Coarse ore stockpile\n4,000 t total / 1,500 t live", ha="left")
    ax.add_patch(P.Rectangle((292, 258), 78, 18, fill=False, ec=GREY, lw=LW_MED, ls=(0, (4, 2)), zorder=8))
    ax.text(294, 256, "150-TN-001 reclaim tunnel", fontsize=pt(1.6), color=GREY, va="top")
    fes = []
    for k, fx in enumerate((310, 330, 350)):
        fes.append(P.feeder(ax, fx, 272, 13, 3.2, None, None, vib=False))
        s(ax, (fx, 280), (fx, 273.6), "ore", arrow=True)
    ax.text(330, 251, "150-FE-001/002/003 apron feeders (VSD)", fontsize=pt(1.6), ha="center", va="top", fontweight="bold")
    cv3 = P.conveyor_path(ax, [(298, 264), (372, 264), (470, 312)], "150-CV-002", "SAG mill feed conveyor", lab_seg=1, side=1)
    P.instr(ax, 425, 300, "WIT", "150-WT-001")
    ax.plot([425, 426], [297.4, 292.6], color=INK, lw=LW_THIN, zorder=9)
    dc = P.silo(ax, 214, 362, 12, 20, "100-DC-001", "Dust collector")
    bl = P.blower(ax, 236, 368, 3.0, None)
    P.tag_text(ax, 236, 363.5, "fan", None, size=1.6)
    to_sag = offpage(ax, 520, 312, "TO SAG MILL\n160-ML-001", "CIP-160-PF-001", w=40, h=11)
    # streams
    s(ax, rom["r"], (112, 367), "ore", via=[(112, 380)], num=1, num_at=0.35)
    s(ax, bn["out"], (113, 335.5), "ore")
    s(ax, fe["out"], (156, 326), "ore", via=[(156, 333)], num=2, num_at=0.4)
    s(ax, fe["us"], (124, 296.2), "ore", num=3, label="VGF U/S bypass", label_side="right")
    s(ax, cr["b"], (156, 299.1), "ore", num=4)
    s(ax, (207.4, 304), (216, 291.4), "ore", via=[(212, 304)])
    ax.text(197, 309.8, "tramp metal to bin", fontsize=pt(1.4), ha="center", va="top", color=GREY)
    s(ax, (330, 344.6), (330, 320.5), "ore", num=5, label="stockpile feed", label_side="right")
    s(ax, (471.4, 312), to_sag["l"], "ore", num=6)
    # dust extraction & water
    s(ax, (127, 367), (214, 372.8), "air", via=[(127, 394), (214, 394)])
    s(ax, (164, 322), (164, 394), "air", via=[(170, 322), (170, 394)], arrow=False)
    dot(ax, (170, 394), "air")
    s(ax, (214, 352), (207, 305.0), "ore", via=[(214, 340), (207, 340)], label="dust return", label_side="right", label_at=0.6)
    s(ax, (220, 368), bl["in"], "air")
    s(ax, bl["out"], (250, 396), "air", via=[(250, 368)], label="clean air to stack", label_side="right")
    w = reagent(ax, 92, 398, "RAW WATER (810)", "water")
    s(ax, w, (100, 367.5), "water", via=[(100, 398)], label="dust sprays", label_side="right", label_at=0.75)
    tables(sh.ax, [
        ("1", "ROM ore to ROM bin", "176", "97", "-", "design 220 t/h, top size ~800 mm"),
        ("2", "VGF oversize to jaw crusher", "~120", "97", "-", "+100 mm"),
        ("3", "VGF undersize (bypass)", "~56", "97", "-", "-100 mm fines"),
        ("4", "Crusher product", "176", "97", "-", "P80 ~120 mm, -150 mm"),
        ("5", "Stockpile feed (150-CV-001)", "176", "97", "-", "41 m, 15 deg"),
        ("6", "Reclaim to SAG mill (150-CV-002)", "125", "97", "-", "8,000 h/a milling"),
    ], title="STREAM TABLE - indicative (dry t/h; % solids = 100 - moisture)")
    return sh


# ================================================================== 160 grinding & gravity
@sheet("CIP-160-PF-001")
def grinding():
    sh = frame("SABC GRINDING, CLASSIFICATION & GRAVITY", "Areas 160 / 170 - SAG mill, pebble crusher, ball mill, cyclones, gravity concentrators, ILR",
               "CIP-160-PF-001", ["ore", "slurry", "solution", "water", "reagent", "conc"],
               notes=["Circulating load ~250 %; cyclone O/F P80 106 um.",
                      "~30 % of cyclone U/F bled to gravity via 170-SP-001.",
                      "ILR batch ~1 t/d; pregnant solution to dedicated EW cell.",
                      "Grinding media: 125 mm (SAG), 60 mm (ball mill)."])
    ax = sh.ax
    inn = offpage(ax, 44, 330, "FROM 150-CV-002", "CIP-100-PF-001", w=34, h=10, direction="in")
    sag = P.mill(ax, 117, 345, 52, 28, "160-ML-001", "SAG mill 6.1 x 3.2 m EGL, 1.6 MW", trommel=True)
    pc = P.crusher_cone(ax, 80, 386, 12, 12, None)
    P.tag_text(ax, 66, 390, "160-CR-001", "Pebble crusher\n250 kW", ha="right")
    P.conveyor_path(ax, [(160, 352), (98, 396)], "160-CV-003", "Pebble conveyor", side=1)
    bm = P.mill(ax, 337, 345, 46, 24, "160-ML-002", "Ball mill 4.3 x 6.4 m EGL, 1.8 MW")
    pb = P.tank(ax, 175, 280, 26, 18, "160-PB-001", "Cyclone feed pumpbox", agitated=False)
    pp = P.pump(ax, 212, 262, 3.5, "160-PP-001/002", "Cyclone feed pumps")
    cy = P.cyclone(ax, 255, 382, 10, 20, "160-CY-001", "Cyclone cluster 6 x 500 mm")
    sp = P.box(ax, 255, 360, 18, 7, text="SPLITTER", tsize=1.6, lab=False)
    P.tag_text(ax, 244, 361.5, "170-SP-001", None, size=1.7, ha="right", va="center")
    sc = P.screen(ax, 300, 245, 26, 8, "170-SC-001", "Gravity scalping screen 2 mm")
    cn1 = P.concentrator(ax, 345, 228, 14, 14, "170-CN-001", "Centrifugal conc.")
    cn2 = P.concentrator(ax, 380, 228, 14, 14, "170-CN-002", "Centrifugal conc.")
    gt = P.tank(ax, 422, 224, 12, 14, "170-TK-001", "Gravity conc tank", agitated=False)
    gp = P.pump(ax, 446, 212, 3.0, "170-PP-001")
    hp = P.bin_hopper(ax, 466, 266, 14, 12, None)
    P.tag_text(ax, 457, 266, "170-HP-001", "ILR feed\nhopper", ha="right", va="center")
    ilr = P.drum_reactor(ax, 502, 245, 24, 9, "170-IL-001", "Intensive leach reactor")
    lt = P.tank(ax, 502, 290, 14, 16, "170-TK-031", "ILR leach solution", agitated=True)
    pt_ = P.tank(ax, 556, 262, 14, 16, None, agitated=False)
    P.tag_text(ax, 548, 262, "170-TK-032", "Pregnant\nsolution", ha="right", va="center")
    pp2 = P.pump(ax, 556, 236, 3.0, None, out="r")
    P.tag_text(ax, 556, 231.5, "170-PP-031", None, size=1.7, va="top")
    ew = offpage(ax, 552, 204, "TO ILR EW CELL\n420-EW-003", "CIP-400-PF-001", w=40, h=11)
    flot = offpage(ax, 532, 398, "TO FLOTATION CONDITIONER 200-TK-001", "CIP-200-PF-001", w=72, h=9)
    # streams - mills
    s(ax, inn["r"], sag["feed"], "ore", via=[(72, 330), (72, 345)], num=1, num_at=0.2)
    s(ax, (80, 380), (80, 345.6), "ore", num=2, label="crushed pebbles\n160-CV-004/005/006", label_side="left", label_at=0.55)
    dot(ax, (80, 345), "ore")
    s(ax, sag["os"], (160, 350.6), "ore", via=[(160, 345)])
    s(ax, (98, 397.4), (80, 392), "ore", via=[(80, 397.4)])
    s(ax, sag["dis"], (166, 289.5), "slurry", via=[(150, 300), (166, 300)], num=3, num_at=0.3, label="trommel U/S", label_at=0.75)
    s(ax, bm["dis"], (184, 289.5), "slurry", via=[(370, 345), (370, 306), (184, 306)], num=4, num_at=0.35, label="ball mill discharge",
      label_at=0.6)
    s(ax, pb["dr"], pp["in"], "slurry", via=[(198, 273), (198, 262)])
    s(ax, pp["out"], cy["feed"], "slurry", via=[(212, 314), (238, 314), (238, cy["feed"][1])], num=5, num_at=0.45)
    s(ax, cy["of"], flot["l"], "slurry", via=[(255, 398)], num=6, num_at=0.5, label="cyclone O/F to flotation", label_at=0.25)
    s(ax, cy["uf"], (255, 363.5), "slurry", num=7, num_at=0.4)
    s(ax, (264, 360), bm["feed"], "slurry", via=[(292, 360), (292, 345)], num=8, num_at=0.35, label="70 % to ball mill", label_at=0.2)
    s(ax, (255, 356.5), sc["feed"], "slurry", via=[(255, 253), (287, 253)], num=9, num_at=0.18, label="30 % bleed to gravity",
      label_side="right", label_at=0.1)
    # gravity
    s(ax, sc["us"], cn1["feed"], "slurry", via=[(300, 239), (345, 239)], num=10, num_at=0.5)
    s(ax, (345, 239), cn2["feed"], "slurry", via=[(380, 239)])
    dot(ax, (345, 239))
    s(ax, cn1["tails"], (175, 271), "slurry", via=[(334, cn1["tails"][1]), (334, 200), (175, 200)], num=11, num_at=0.55,
      label="gravity tails + screen O/S return to pumpbox", label_at=0.75)
    s(ax, cn2["tails"], (334, 200), "slurry", via=[(367, cn2["tails"][1]), (367, 200)], arrow=False)
    dot(ax, (334, 200))
    s(ax, sc["os"], (322, 200), "slurry", via=[(322, sc["os"][1])], arrow=False)
    dot(ax, (322, 200))
    s(ax, cn1["conc"], gt["in"], "conc", via=[(359, cn1["conc"][1]), (359, 208), (408, 208), (408, gt["in"][1])], num=12, num_at=0.55)
    s(ax, cn2["conc"], (394, 208), "conc", via=[(394, cn2["conc"][1])], arrow=False)
    dot(ax, (394, 208), "conc")
    s(ax, gt["dr"], gp["in"], "conc", via=[(436, gt["dr"][1]), (436, 212)])
    s(ax, gp["out"], (466, 272), "conc", via=[(446, 280), (466, 280)])
    s(ax, (466, 260), ilr["l"], "conc", via=[(466, 245)])
    s(ax, (502, 282), ilr["t"], "solution")
    s(ax, ilr["r"], (556, 270), "solution", via=[(526, 245), (526, 280), (556, 280)], num=13, num_at=0.2)
    s(ax, pt_["b"], pp2["in"], "solution", via=[(556, 248), (546, 248), (546, 236)])
    s(ax, pp2["out"], (552, 209.5), "solution", via=[(566, pp2["out"][1]), (566, 216), (552, 216)])
    s(ax, ilr["b"], (367, 200), "slurry", via=[(502, 200)], label="ILR residue", label_at=0.25)
    dot(ax, (367, 200))
    r = reagent(ax, 490, 306, "NaCN / NaOH / LeachAid", "reagent")
    s(ax, r, lt["in"], "reagent", via=[(492, 306), (492, lt["in"][1])])
    w1 = reagent(ax, 66, 316, "PROCESS WATER", "water")
    s(ax, w1, (86, 343.5), "water", via=[(86, 316)])
    w2 = reagent(ax, 148, 258, "PROCESS WATER", "water")
    s(ax, w2, (162, 285), "water", via=[(152, 258), (152, 285)])
    w3 = reagent(ax, 328, 262, "SPRAY WATER", "water")
    s(ax, w3, (306, 249.0), "water", via=[(306, 262)])
    rows = [
        row(1, "SAG new feed (150-CV-002)", MILL, 97.0, "-150 mm"),
        row(2, "Crushed pebbles to SAG feed", PEB, 97.0, "~20 % of new feed"),
        row(3, "Trommel U/S to pumpbox", MILL, 70.0, ""),
        row(4, "Ball mill discharge", 0.7 * CUF, 72.0, ""),
        row(5, "Cyclone feed", MILL + CUF, 57.0, "4 of 6 cyclones operating"),
        row(6, "Cyclone O/F to flotation", MILL, 35.0, "P80 106 um"),
        row(7, "Cyclone U/F", CUF, 75.0, "CL 250 %"),
        row(8, "U/F to ball mill (70 %)", 0.7 * CUF, 75.0, ""),
        row(9, "U/F bleed to gravity (30 %)", GRAV, 75.0, "diluted to ~50 % on screen"),
        row(10, "Screen U/S to concentrators", GRAV * 0.9, 45.0, "2 x 48-inch units"),
        row(11, "Gravity tails + screen O/S", GRAV, 45.0, "return to pumpbox"),
        row(12, "Gravity concentrate", None, "batch", "~2.5 t/d to ILR"),
        sol(13, "ILR pregnant solution", 4.0, "m3 per batch, to 420-EW-003"),
    ]
    tables(sh.ax, rows)
    return sh


# ================================================================== 200 flotation & concentrate
@sheet("CIP-200-PF-001")
def flotation():
    sh = frame("Cu FLOTATION & CONCENTRATE HANDLING", "Areas 200 / 210 - rougher, scavenger, oxide (NaHS) flotation, cleaners, column, thickener, filter",
               "CIP-200-PF-001", ["slurry", "water", "reagent", "air", "conc"],
               notes=["Mode A: scavenger tails bypass the oxide cells to the tails box.",
                      "Modes B/C: 200-PP-002 feeds NaHS conditioner + oxide cells.",
                      "Mode C: oxide tails pumped to acid leach (CIP-250-PF-001).",
                      "All tank cells forced-air from 200-BL-001/002 (35 kPa)."])
    ax = zoom(sh, (20.0, 186.0, 584.0, 406.0), 1.0, 0.0, -6.0)
    inn = offpage(ax, 40, 362, "CYCLONE O/F", "CIP-160-PF-001", w=34, h=10, direction="in")
    cd = P.tank(ax, 80, 352, 16, 20, "200-TK-001", "Conditioning tank")
    ro = P.flot_cell(ax, 135, 350, 11, 14, None, n_cells=4)
    P.tag_text(ax, 135, 365.5, "200-FC-001 to 004", "Rougher tank cells 4 x 25 m3", va="bottom")
    sv = P.flot_cell(ax, 215, 350, 11, 14, None, n_cells=4)
    P.tag_text(ax, 215, 365.5, "200-FC-005 to 008", "Scavenger tank cells 4 x 25 m3", va="bottom")
    p2 = P.pump(ax, 256, 330, 3.0, "200-PP-002")
    cd2 = P.tank(ax, 285, 352, 16, 20, "200-TK-002", "NaHS conditioner")
    nh = P.tank(ax, 262, 380, 10, 12, None, agitated=False)
    P.tag_text(ax, 255, 380, "200-TK-003", "NaHS dosing", ha="right", va="center")
    ox = P.flot_cell(ax, 345, 350, 11, 14, None, n_cells=4)
    P.tag_text(ax, 345, 365.5, "200-FC-031 to 034", "Oxide Cu cells 4 x 25 m3 (modes B/C)", va="bottom")
    p3 = P.pump(ax, 392, 330, 3.0, "200-PP-003")
    tb = P.tank(ax, 444, 300, 20, 12, None, agitated=False)
    P.tag_text(ax, 444, 292, "Flotation tails box", None, size=1.8)
    p1 = P.pump(ax, 478, 290, 3.0, "200-PP-001", out="r")
    o_leach = offpage(ax, 538, 300, "TO LEACH FEED THICKENER\n300-TH-001 (modes A/B)", "CIP-300-PF-001", w=50, h=11)
    o_acid = offpage(ax, 538, 338, "TO ACID LEACH 250-TK-001\n(mode C)", "CIP-250-PF-001", w=50, h=11)
    bl = P.blower(ax, 470, 386, 3.4, "200-BL-001/002", "Flotation air blowers")
    p11 = P.pump(ax, 142, 312, 3.0, "200-PP-011", out="r")
    p12 = P.pump(ax, 222, 312, 3.0, "200-PP-012", out="r")
    p13 = P.pump(ax, 352, 318, 3.0, "200-PP-013", out="r")
    cl = P.flot_cell(ax, 175, 262, 10, 13, None, n_cells=3)
    P.tag_text(ax, 175, 253, "200-FC-011 to 013", "Cleaner cells 3 x 8 m3")
    col = P.column_cell(ax, 215, 268, 7, 30, None)
    P.tag_text(ax, 222, 266, "200-FC-021", "Column\nre-cleaner\nD2.4 x 10 m", ha="left", va="center")
    p21 = P.pump(ax, 252, 262, 3.0, "200-PP-021", out="top")
    th = P.thickener(ax, 292, 262, 34, 12, None)
    P.tag_text(ax, 292, 253.5, "210-TH-001", "Cu conc thickener D8 m")
    p10 = P.pump(ax, 300, 236, 3.0, "210-PP-001", out="r")
    fp = P.filter_press(ax, 372, 244, 26, 10, "210-FP-001", "Pressure filter")
    prod = product(ax, 412, 220, "Cu CONCENTRATE (PRODUCT 1)\n22-28 % Cu, ~9 % H2O\nshed 210-BD-001 > road trucks", w=62, h=15)
    o_pw = offpage(ax, 538, 267, "TO PROCESS WATER TANK\n950-TK-010", "CIP-950-PF-001", w=50, h=11)
    # main circuit
    s(ax, inn["r"], cd["in"], "slurry", via=[(66, 362), (66, cd["in"][1])], num=1, num_at=0.2)
    s(ax, cd["out"], ro["feed"], "slurry", via=[(100, cd["out"][1]), (100, ro["feed"][1])], num=2, num_at=0.5)
    s(ax, ro["tails"], sv["feed"], "slurry", mode="hvh", num=4)
    s(ax, sv["tails"], p2["in"], "slurry", via=[(248, sv["tails"][1]), (248, 330)], num=6, num_at=0.15)
    s(ax, p2["out"], cd2["in"], "slurry", via=[(256, cd2["in"][1])])
    s(ax, cd2["out"], ox["feed"], "slurry", via=[(306, cd2["out"][1]), (306, ox["feed"][1])])
    s(ax, ox["tails"], p3["in"], "slurry", via=[(382, ox["tails"][1]), (382, 330)])
    s(ax, p3["out"], o_acid["l"], "slurry", via=[(392, 338)], num=15, num_at=0.75, label="mode C", label_at=0.45)
    s(ax, (430, 338), (434, 306.5), "slurry", via=[(434, 338)], label="mode B", label_side="left", label_at=0.6)
    dot(ax, (434, 338))
    s(ax, (244, sv["tails"][1]), (440, 306.5), "slurry", via=[(244, 302), (430, 302)], label="mode A: scavenger tails direct to tails box",
      label_at=0.45, start_dot=True)
    s(ax, tb["dr"], p1["in"], "slurry", via=[(466, tb["dr"][1]), (466, 290)])
    s(ax, p1["out"], o_leach["l"], "slurry", via=[(500, p1["out"][1]), (500, 300)], num=8, num_at=0.6)
    # concentrates
    s(ax, ro["conc_b"], p11["in"], "conc", via=[(135, 312)], num=3, num_at=0.4)
    s(ax, sv["conc_b"], p12["in"], "conc", via=[(215, 312)], num=5, num_at=0.4)
    s(ax, ox["conc_b"], p13["in"], "conc", via=[(345, 318)], num=7, num_at=0.4)
    s(ax, p11["out"], cl["feed"], "conc", via=[(150, p11["out"][1]), (150, cl["feed"][1])], num=9, num_at=0.75)
    s(ax, p12["out"], (150, 290), "conc", via=[(230, p12["out"][1]), (230, 290)], arrow=False)
    s(ax, p13["out"], (230, 290), "conc", via=[(362, p13["out"][1]), (362, 290)], arrow=False)
    dot(ax, (150, 290), "conc")
    dot(ax, (230, 290), "conc")
    s(ax, cl["conc"], col["feed"], "conc", via=[(203, cl["conc"][1]), (203, col["feed"][1])])
    s(ax, cl["tails"], cd["dl"], "slurry", via=[(197, cl["tails"][1]), (197, 236), (58, 236), (58, cd["dl"][1])], num=10, num_at=0.3,
      label="cleaner tails recycle to conditioner", label_at=0.45)
    s(ax, col["tails"], (150, 272), "slurry", via=[(215, 243), (145, 243), (145, 272)], label="column tails", label_at=0.35, label_side="below")
    dot(ax, (150, 272))
    s(ax, col["conc"], p21["in"], "conc", via=[(245, col["conc"][1]), (245, 262)], num=11, num_at=0.3)
    s(ax, p21["out"], th["feed"], "conc", via=[(252, 274), (th["feed"][0], 274)])
    s(ax, th["uf"], p10["in"], "conc", via=[(292, 236)])
    s(ax, p10["out"], fp["feed"], "conc", via=[(340, p10["out"][1]), (340, 244)], num=12, num_at=0.5)
    s(ax, fp["cake"], prod["l"], "conc", via=[(372, 220)], num=13, num_at=0.5)
    s(ax, th["ovf"], o_pw["l"], "water", via=[(316, th["ovf"][1]), (316, 267)], num=14, num_at=0.8, label="O/F + filtrate", label_at=0.6)
    s(ax, fp["filt"], (392, 267), "water", via=[(392, 244)], arrow=False)
    dot(ax, (392, 267), "water")
    # air
    s(ax, bl["t"], (ro["air"][0], ro["air"][1] - 0.5), "air", via=[(470, 398), (ro["air"][0], 398)])
    for bank in (sv, ox):
        s(ax, (bank["air"][0], 398), (bank["air"][0], bank["air"][1] - 0.5), "air")
        dot(ax, (bank["air"][0], 398), "air")
    # reagents
    r1 = reagent(ax, 64, 386, "PAX (720)")
    s(ax, r1, (76, 362.5), "reagent", via=[(76, 386)])
    r2 = reagent(ax, 64, 378, "MIBC (720)")
    s(ax, r2, (73.5, 362.5), "reagent", via=[(73.5, 378)])
    s(ax, nh["dr"], (279, 362.5), "reagent", via=[(279, nh["dr"][1])])
    r3 = reagent(ax, 251, 390, "NaHS (600-TK-010)")
    s(ax, r3, (262, 386.5), "reagent", via=[(262, 390)])
    r4 = reagent(ax, 300, 388, "PAX", tip="l")
    s(ax, r4, (290, 362.5), "reagent", via=[(290, 388)])
    r5 = reagent(ax, 310, 286, "FLOCCULANT (720)", tip="l")
    s(ax, r5, th["floc"], "reagent", via=[(th["floc"][0], 286)])
    w1 = reagent(ax, 205, 294, "WASH WATER", "water")
    s(ax, w1, (212, 283.5), "water", via=[(212, 294)])
    rows = [
        row(1, "Cyclone O/F (fresh feed)", MILL, 35.0, "P80 106 um"),
        row(2, "Conditioned rougher feed", 132.2, 34.0, "incl. cleaner tails recycle"),
        row(3, "Rougher concentrate", 8.0, 30.0, ""),
        row(4, "Rougher tails to scavengers", 124.2, 34.0, ""),
        row(5, "Scavenger concentrate", 2.0, 25.0, ""),
        row(6, "Scavenger tails", 122.2, 34.0, "mode A: to tails box"),
        row(7, "Oxide flotation concentrate", 1.0, 25.0, "modes B/C"),
        row(8, "Final flotation tails", TAILS, 33.0, "to leach (A/B) or acid leach (C)"),
        row(9, "Cleaner feed", 11.0, 27.0, ""),
        row(10, "Cleaner tails recycle", 7.2, 20.0, "to 200-TK-001"),
        row(11, "Final Cu concentrate (column)", CONC, 30.0, "22-28 % Cu"),
        row(12, "Thickener U/F to pressure filter", CONC, 65.0, ""),
        row(13, "Filter cake (Cu concentrate)", CONC, 91.0, "9 % moisture"),
        sol(14, "Thickener O/F + filtrate", 9.0, "to process water"),
        row(15, "Oxide flotation tails (mode C)", TAILS, 33.0, "to acid leach 250-TK-001"),
    ]
    tables(sh.ax, rows, split=8)
    return sh


# ================================================================== 300 leach & CIP
@sheet("CIP-300-PF-001")
def leach_cip():
    sh = frame("LEACH, CIP & CARBON SAFETY SCREEN", "Areas 300 / 310 / 320 - leach feed thickener, trash screen, 2 leach tanks, 6-stage CIP",
               "CIP-300-PF-001", ["slurry", "solution", "water", "carbon", "reagent", "air"],
               notes=["Leach ~18 h, CIP 6 x 1.4 h at 193 m3/h, pH 10.5, 15 g/L carbon.",
                      "Carbon advanced counter-current; ~5 t/d loaded carbon to elution.",
                      "Interstage screens 310-SC-001 to 006: vertical swept, 0.8 mm.",
                      "Same circuit treats mode C residue (washed & neutralised)."])
    ax = zoom(sh, (20.0, 250.0, 584.0, 406.0), 1.0, 0.0, -38.0)
    i1 = offpage(ax, 44, 330, "FLOTATION TAILS\n(modes A/B)", "CIP-200-PF-001", w=40, h=11, direction="in")
    i2 = offpage(ax, 44, 312, "CCD RESIDUE\n(mode C)", "CIP-250-PF-001", w=40, h=11, direction="in")
    th = P.thickener(ax, 100, 330, 40, 14, None)
    P.tag_text(ax, 100, 321, "300-TH-001", "Leach feed thickener D20 m")
    pp = P.pump(ax, 112, 300, 3.0, "300-PP-001/002", out="r")
    sc = P.screen(ax, 152, 320, 24, 7, None)
    P.tag_text(ax, 152, 329.5, "300-SC-001", "Trash screen", va="bottom")
    tb = P.box(ax, 172, 300, 16, 6, text="TRASH BIN", tsize=1.5, lab=False)
    t1 = P.tank(ax, 205, 335, 28, 38, "300-TK-001", "Leach tank 1")
    t2 = P.tank(ax, 250, 335, 28, 38, "300-TK-002", "Leach tank 2")
    bl = P.blower(ax, 228, 296, 3.2, "300-BL-001", "Leach air blower")
    cips = []
    xs = [302, 340, 378, 416, 454, 492]
    for i, x in enumerate(xs):
        t = P.tank(ax, x, 338, 18, 26, "310-TK-%03d" % (i + 1), "CIP tank C%d" % (i + 1))
        ax.add_patch(P.Rectangle((x + 5.5, 340), 2.2, 8, fc="#e0e0e0", ec=INK, lw=LW_THIN, zorder=12))
        cips.append(t)
    sf = P.screen(ax, 546, 322, 22, 7, None)
    P.tag_text(ax, 546, 331.5, "320-SC-001", "Carbon safety screen", va="bottom")
    cb = P.box(ax, 566, 306, 18, 6, text="CARBON BAGS", tsize=1.4, lab=False)
    tp = P.pump(ax, 548, 286, 3.0, "320-PP-001/002", out="r")
    o_tt = offpage(ax, 542, 262, "TO TAILS THICKENER\n320-TH-001", "CIP-600-PF-001", w=46, h=11)
    o_pw = offpage(ax, 72, 398, "TO PROCESS WATER TANK 950-TK-010", "CIP-950-PF-001", w=60, h=9, direction="out_l")
    o_lc = offpage(ax, 538, 398, "LOADED CARBON TO 400-SC-001", "CIP-400-PF-001", w=58, h=9)
    i_rc = offpage(ax, 540, 378, "REGEN. CARBON 410-PP-001", "CIP-400-PF-001", w=50, h=9, direction="in")
    si = P.silo(ax, 146, 378, 10, 18, None)
    P.tag_text(ax, 146, 389.5, "300-SI-001", "Quicklime silo + slaker", va="bottom")
    lt = P.tank(ax, 166, 372, 10, 12, None)
    P.tag_text(ax, 166, 363.5, "300-TK-010", None, size=1.6)
    lp = P.pump(ax, 180, 360, 2.6, None, out="r")
    P.tag_text(ax, 180, 355.5, "300-PP-010", None, size=1.5)
    # slurry train
    s(ax, i1["r"], th["feed"], "slurry", via=[(72, 330), (72, 345), (th["feed"][0], 345)], num=1, num_at=0.15)
    s(ax, i2["r"], (72, 329.6), "slurry", via=[(72, 312)], arrow=False, num=2, num_at=0.4)
    dot(ax, (72, 330))
    s(ax, th["ovf"], o_pw["r"], "water", via=[(128, th["ovf"][1]), (128, 398)], num=4, num_at=0.4)
    s(ax, th["uf"], pp["in"], "slurry", via=[(100, 300)], num=3, num_at=0.5)
    s(ax, pp["out"], sc["feed"], "slurry", via=[(134, pp["out"][1]), (134, sc["feed"][1])])
    s(ax, sc["os"], (172, 303.2), "slurry", via=[(172, sc["os"][1])])
    s(ax, sc["us"], t1["in"], "slurry", via=[(152, 290), (186, 290), (186, t1["in"][1])], num=5, num_at=0.35)
    s(ax, t1["out"], (236, t1["out"][1]), "slurry")
    s(ax, t2["out"], (293, t2["out"][1]), "slurry", num=6, num_at=0.4)
    for a, b in zip(xs[:-1], xs[1:]):
        s(ax, (a + 9, 346), (b - 9, 346), "slurry")
    s(ax, (xs[-1] + 9, 346), sf["feed"], "slurry", via=[(524, 346), (524, sf["feed"][1])], num=7, num_at=0.3)
    s(ax, sf["os"], (566, 309.2), "carbon", via=[(566, sf["os"][1])])
    s(ax, sf["us"], tp["in"], "slurry", via=[(546, 286)])
    s(ax, tp["out"], (556, 267.5), "slurry", via=[(566, tp["out"][1]), (566, 274), (556, 274)], num=8, num_at=0.5)
    # carbon counter-current over the tank tops
    for i in range(5, 0, -1):
        xa, xb = xs[i] - 4, xs[i - 1] + 4
        s(ax, (xa, 351.5), (xb, 351.5), "carbon", via=[(xa, 360), (xb, 360)])
        P.pump(ax, xa, 356, 1.6, None, lab=False)
        ax.text(xs[i], 362, "310-PP-%03d" % (i + 1), fontsize=pt(1.4), ha="center", va="bottom", zorder=14)
    s(ax, (xs[0] - 4, 351.5), o_lc["l"], "carbon", via=[(xs[0] - 4, 398)], num=9, num_at=0.3)
    P.pump(ax, xs[0] - 4, 356, 1.6, None, lab=False)
    ax.text(xs[0] - 6.5, 362, "310-PP-001", fontsize=pt(1.4), ha="right", va="bottom", zorder=14)
    s(ax, i_rc["l"], (xs[-1] + 4, 351.5), "carbon", via=[(xs[-1] + 4, 378)], num=10, num_at=0.4)
    # reagents & air
    s(ax, bl["t"], t1["dr"], "air", via=[(228, t1["dr"][1])])
    s(ax, (228, t1["dr"][1]), t2["dl"], "air")
    r1 = reagent(ax, 186, 392, "NaCN (700-PP-001)")
    s(ax, r1, (196, 354.5), "reagent", via=[(196, 392)])
    s(ax, (151, 369), lt["dl"], "reagent", via=[(151, 362), (158, 362), (158, lt["dl"][1])])
    s(ax, lt["dr"], lp["in"], "reagent", via=[(174, lt["dr"][1]), (174, 360)])
    s(ax, lp["out"], (200, 354.5), "reagent", via=[(200, lp["out"][1])])
    r3 = reagent(ax, 214, 386, "REGENERATED NaCN (600-PP-020)", "solution", tip="l")
    s(ax, r3, (211, 354.5), "solution", via=[(211, 386)])
    rows = [
        row(1, "Flotation tails (modes A/B)", TAILS, 33.0, "from 200-PP-001"),
        row(2, "Neutralised CCD residue (mode C)", TAILS, 40.0, "from 250-PP-010"),
        row(3, "Leach feed thickener U/F", TAILS, 45.0, "to trash screen"),
        sol(4, "Thickener O/F to process water", 98.0, "clarified, recycled"),
        row(5, "Leach feed (trash screen U/S)", TAILS, 45.0, "NaCN, lime, air added"),
        row(6, "Leach discharge to CIP-1", TAILS, 45.0, "~18 h leach"),
        row(7, "CIP tails to safety screen", TAILS, 44.0, "barren of carbon"),
        row(8, "Tails to tails thickener", TAILS, 44.0, "to 320-TH-001"),
        ("9", "Loaded carbon to elution", "~5 t/d", "-", "-", "3,000-5,000 g/t Au"),
        ("10", "Regenerated carbon to CIP-6", "~5 t/d", "-", "-", "make-up ~40 g/t ore"),
    ]
    tables(sh.ax, rows)
    return sh


# ================================================================== 400 elution, regeneration & gold room
@sheet("CIP-400-PF-001")
def elution():
    sh = frame("ACID WASH, ELUTION, REGENERATION & GOLD ROOM", "Areas 400 / 410 / 420 - AARL elution with cold-cyanide Cu pre-strip, kiln, EW and smelting",
               "CIP-400-PF-001", ["slurry", "solution", "water", "carbon", "reagent", "conc", "acid"],
               notes=["Batch cycle ~20 h: acid wash, Cu pre-strip, AARL strip, rinse.",
                      "Cold-NaCN Cu pre-strip removes Cu before Au elution (to SART).",
                      "Eluate cooled in 400-HX-001 against incoming strip solution.",
                      "Eluate 110-120 C; EW cells on 1,500 A rectifiers.",
                      "Gold room: CCTV, dual access control, bullion safe."])
    ax = zoom(sh, (20.0, 186.0, 584.0, 406.0), 1.0, 0.0, -4.0)
    i_lc = offpage(ax, 44, 388, "LOADED CARBON\n310-PP-001", "CIP-300-PF-001", w=40, h=11, direction="in")
    lsc = P.screen(ax, 92, 378, 22, 7, None)
    P.tag_text(ax, 92, 387.5, "400-SC-001", "Loaded carbon screen", va="bottom")
    aw = P.vessel(ax, 132, 340, 10, 34, None)
    P.tag_text(ax, 132, 320.5, "400-CO-001", "Acid wash column\n5 t carbon")
    el = P.vessel(ax, 182, 340, 9, 40, None)
    P.tag_text(ax, 182, 317.5, "400-CO-002", "Elution column\n(AARL + Cu pre-strip)")
    hcl = P.tank(ax, 96, 336, 10, 12, "400-TK-003", "HCl 3 %", agitated=False, covered=True)
    cus = P.tank(ax, 150, 384, 10, 12, None, agitated=False, covered=True)
    P.tag_text(ax, 143, 384, "400-TK-005", "Cu strip\n(cold NaCN)", ha="right", va="center")
    bst = P.tank(ax, 232, 382, 14, 16, None, agitated=False, covered=True)
    P.tag_text(ax, 241, 382, "400-TK-001", "Barren strip\nsolution", ha="left", va="center")
    naoh = P.tank(ax, 268, 382, 10, 12, None, agitated=False, covered=True)
    P.tag_text(ax, 275, 382, "400-TK-004", "NaOH", ha="left", va="center")
    hx1 = P.hx(ax, 226, 334, 4.0, "400-HX-001", "Recovery HX")
    hx2 = P.hx(ax, 250, 334, 4.0, "400-HX-002", "Primary HX")
    ht = P.heater(ax, 280, 334, 10, 12, "400-HT-001", "Elution heater 1.2 MW")
    pe = P.tank(ax, 232, 280, 14, 16, "400-TK-002", "Pregnant eluate", agitated=False, covered=True)
    ew1 = P.ew_cell(ax, 290, 282, 22, 10, "420-EW-001/002", "EW cells 2 x 3 m3")
    rc = P.box(ax, 290, 304, 22, 7, text="RECTIFIERS\n420-RC-001/002", tsize=1.4, lab=False)
    i_ilr = offpage(ax, 340, 250, "ILR SOLUTION\n170-PP-031", "CIP-160-PF-001", w=36, h=11, direction="in")
    ew3 = P.ew_cell(ax, 392, 250, 16, 9, "420-EW-003", "ILR EW cell", plates=6)
    ov = P.furnace(ax, 352, 290, 12, 11, "420-OV-001", "Calcining oven")
    fn = P.furnace(ax, 392, 290, 12, 11, "420-FN-001", "Induction furnace")
    sf = P.box(ax, 432, 290, 12, 11, text="SAFE", tsize=1.6, lab=False)
    P.tag_text(ax, 432, 283, "420-SF-001", "Bullion safe")
    dore = product(ax, 482, 290, "GOLD DORE\nto refinery", w=36, h=12, col="#b8860b")
    o_sart = offpage(ax, 534, 376, "Cu STRIP SOLUTION TO\nSART FEED 600-TK-001", "CIP-600-PF-001", w=52, h=11)
    o_tails = offpage(ax, 534, 356, "SPENT ACID / RINSE TO\nTAILS (detox 320-TK-001)", "CIP-600-PF-001", w=52, h=11)
    o_be = offpage(ax, 534, 336, "BARREN ELECTROLYTE\nTO LEACH 300-TK-001", "CIP-300-PF-001", w=52, h=11)
    # regeneration
    ds = P.screen(ax, 222, 228, 20, 6, None)
    P.tag_text(ax, 222, 236.5, "410-SC-001", "Kiln feed dewatering screen", va="bottom")
    kn = P.kiln(ax, 284, 222, 42, 8, "410-KN-001", "Regeneration kiln 250 kg/h")
    qt = P.tank(ax, 336, 216, 10, 10, "410-TK-001", "Quench", agitated=False)
    ss = P.screen(ax, 372, 228, 18, 6, None)
    P.tag_text(ax, 372, 236.5, "410-SC-002", "Sizing screen", va="bottom")
    rh = P.tank(ax, 420, 214, 14, 16, "410-TK-002", "Regen. carbon holding", agitated=False)
    rp = P.pump(ax, 450, 204, 3.0, "410-PP-001", out="r")
    o_rc = offpage(ax, 534, 214, "REGENERATED CARBON\nTO CIP TANK C6", "CIP-300-PF-001", w=52, h=11)
    o_fines = offpage(ax, 534, 236, "CARBON FINES\nTO BAGS / SALE", None, w=52, h=10)
    # carbon path
    s(ax, i_lc["r"], lsc["feed"], "carbon", via=[(81, 388), (81, lsc["feed"][1])], num=1, num_at=0.3)
    o_c1 = offpage(ax, 50, 352, "TO CIP TANK C1", "CIP-300-PF-001", w=30, h=9, direction="out_l")
    s(ax, lsc["us"], o_c1["r"], "slurry", via=[(92, 362), (72, 362), (72, 352)], label="screen U/S", label_at=0.45, label_side="below")
    s(ax, lsc["os"], aw["t"], "carbon", via=[(132, lsc["os"][1])])
    s(ax, aw["b"], (182, 320), "carbon", via=[(132, 310), (160, 310), (160, 360), (175, 360)], arrow=False)
    s(ax, (175, 360), (177.5, 360), "carbon")
    s(ax, el["b"], ds["feed"], "carbon", via=[(182, 300), (206, 300), (206, ds["feed"][1])], num=2, num_at=0.2)
    s(ax, ds["os"], kn["feed"], "carbon", via=[(262, ds["os"][1])])
    s(ax, kn["dis"], qt["in"], "carbon", via=[(331, kn["dis"][1])])
    s(ax, qt["out"], ss["feed"], "carbon", via=[(352, qt["out"][1]), (352, ss["feed"][1]), (363, ss["feed"][1])])
    s(ax, ss["os"], rh["in"], "carbon", via=[(408, ss["os"][1]), (408, rh["in"][1])])
    s(ax, ss["us"], o_fines["l"], "slurry", via=[(372, 236), (508, 236)], label="fines")
    s(ax, rh["dr"], rp["in"], "carbon", via=[(438, rh["dr"][1]), (438, 204)])
    s(ax, rp["out"], o_rc["l"], "carbon", via=[(480, rp["out"][1]), (480, 214)], num=3, num_at=0.6)
    # solutions
    r1 = reagent(ax, 80, 322, "HCl (bulk)", "acid")
    s(ax, r1, hcl["dl"], "acid", via=[(86, 322), (86, hcl["dl"][1])])
    s(ax, hcl["dr"], (127, 326), "acid", via=[(110, hcl["dr"][1]), (110, 326)])
    s(ax, (137, 350), o_tails["l"], "acid", via=[(145, 350), (145, 356)], label="spent acid + rinse", label_at=0.7)
    s(ax, cus["dr"], (177.5, 348), "solution", via=[(162, cus["dr"][1]), (162, 348)], label="Cu pre-strip", label_side="left",
      label_at=0.35)
    s(ax, (186.5, 354), o_sart["l"], "solution", via=[(196, 354), (196, 376)], num=4, num_at=0.75, label="Cu-rich strip solution",
      label_at=0.85)
    s(ax, naoh["dl"], (239, 376), "reagent", via=[(258, naoh["dl"][1]), (258, 372), (239, 372)], arrow=False)
    s(ax, bst["b"], hx1["t"], "solution", via=[(232, 352), (226, 352)], label="strip", label_side="right", label_at=0.1)
    s(ax, hx1["r"], hx2["l"], "solution")
    s(ax, hx2["r"], ht["l"], "solution")
    s(ax, ht["t"], (186.5, 352), "solution", via=[(280, 362), (205, 362), (205, 352)], num=5, num_at=0.3, label="hot strip 120 C",
      label_at=0.55)
    s(ax, (186.5, 330), pe["in"], "solution", via=[(212, 330), (212, pe["in"][1])], num=6, num_at=0.3, label="eluate (via 400-HX-001)",
      label_side="right", label_at=0.55)
    s(ax, pe["out"], ew1["in"], "solution", via=[(266, pe["out"][1]), (266, ew1["in"][1])])
    s(ax, ew1["out"], o_be["l"], "solution", via=[(320, ew1["out"][1]), (320, 336)], num=7, num_at=0.75, label="barren electrolyte",
      label_at=0.85)
    s(ax, i_ilr["r"], ew3["in"], "solution", via=[(374, 250), (374, ew3["in"][1])])
    s(ax, ew3["out"], (505, 336), "solution", via=[(505, ew3["out"][1])], arrow=False, label="ILR barren", label_at=0.3)
    dot(ax, (505, 336), "solution")
    s(ax, (ew1.x, ew1.y + 6.2), (ew1.x, 300.5), "power", arrow=False)
    s(ax, ew1["b"], ov["l"], "conc", via=[(290, 270), (338, 270), (338, 290)], label="cathode sludge", label_at=0.45)
    s(ax, ew3["b"], (352, 284.5), "conc", via=[(392, 240), (360, 240), (360, 276), (352, 276)], arrow=True)
    s(ax, ov["r"], fn["l"], "conc", label="calcine")
    s(ax, fn["r"], sf["l"], "conc", num=8, num_at=0.5)
    s(ax, sf["r"], dore["l"], "conc")
    r2 = reagent(ax, 386, 306, "FLUXES", "reagent")
    s(ax, r2, (392, 295.5), "reagent", via=[(392, 306)])
    rows = [
        ("1", "Loaded carbon from CIP-1", "5 t/batch", "-", "-", "3,000-5,000 g/t Au, Cu loaded"),
        ("2", "Eluted carbon to regeneration", "5 t/batch", "-", "-", "< 100 g/t Au"),
        ("3", "Regenerated carbon to CIP-6", "5 t/batch", "-", "-", "650-750 C kiln, quenched"),
        sol(4, "Cu-rich pre-strip solution", 15.0, "m3/batch, to SART feed"),
        sol(5, "Hot strip solution to column", 10.0, "2 BV/h, 110-120 C"),
        sol(6, "Pregnant eluate", 10.0, "to 400-TK-002 / EW"),
        sol(7, "Barren electrolyte", 10.0, "recycled to leach"),
        ("8", "Gold dore", "weekly pour", "-", "-", "Au-Ag bullion to refinery"),
    ]
    tables(sh.ax, rows, title="STREAM TABLE - indicative, per elution batch (1 strip per day)")
    return sh


# ================================================================== 250 oxide copper: acid leach, CCD, SX-EW
@sheet("CIP-250-PF-001")
def oxide_cu():
    sh = frame("OXIDE Cu ACID LEACH, CCD & SX-EW (MODE C)", "Areas 250 / 260 - 3 acid leach tanks, 3-stage CCD, 2E + 1S solvent extraction, 28-cell tankhouse",
               "CIP-250-PF-001", ["slurry", "acid", "organic", "reagent", "conc", "power"],
               notes=["Operated in mode C only; bypassed on sulphide ore.",
                      "Leach pH 1.5-2.0 with H2SO4 + raffinate acid recycle.",
                      "Washed residue neutralised to pH 10.5 before gold leach.",
                      "SX: LIX-type extractant in kerosene diluent, O/A ~1.",
                      "Cathode ~4,000 t/a LME Grade A at 2 g/L Cu PLS."])
    ax = zoom(sh, (20.0, 186.0, 584.0, 406.0), 1.0, 0.0, -4.0)
    inn = offpage(ax, 44, 392, "OXIDE FLOT. TAILS\n200-PP-003 (mode C)", "CIP-200-PF-001", w=44, h=11, direction="in")
    ats = [P.tank(ax, x, 368, 26, 30, "250-TK-%03d" % (i + 1), "Acid leach tank %d" % (i + 1)) for i, x in enumerate((100, 140, 180))]
    acid = P.tank(ax, 50, 360, 12, 14, None, agitated=False, covered=True)
    P.tag_text(ax, 50, 351, "250-TK-030", "H2SO4 98 %")
    ccd = [P.thickener(ax, x, 330, 40, 12, None) for x in (240, 310, 380)]
    for k, x in enumerate((240, 310, 380)):
        P.tag_text(ax, x, 322, "250-TH-%03d" % (k + 1), "CCD thickener %d (D16 m)" % (k + 1))
    up = [P.pump(ax, x, 305, 3.0, "250-PP-%03d" % (k + 1), out="r") for k, x in enumerate((252, 322, 392))]
    nt = P.tank(ax, 450, 330, 18, 22, "250-TK-010", "Residue neutralisation")
    np_ = P.pump(ax, 478, 316, 3.0, "250-PP-010", out="r")
    o_res = offpage(ax, 536, 330, "NEUTRALISED RESIDUE TO\nLEACH FEED THICK. 300-TH-001", "CIP-300-PF-001", w=58, h=11)
    pls = P.tank(ax, 70, 255, 14, 16, "260-TK-001", "PLS tank 250 m3", agitated=False)
    pp1 = P.pump(ax, 92, 236, 3.0, "260-PP-001", out="r")
    e1 = P.mixer_settler(ax, 130, 262, 34, 9, "260-MS-001", "Extraction E1")
    e2 = P.mixer_settler(ax, 190, 262, 34, 9, "260-MS-002", "Extraction E2")
    s1 = P.mixer_settler(ax, 320, 262, 34, 9, "260-MS-003", "Strip S1")
    raf = P.tank(ax, 232, 228, 14, 16, None, agitated=False)
    P.tag_text(ax, 224, 228, "260-TK-002", "Raffinate\ntank", ha="right", va="center")
    rp = P.pump(ax, 258, 214, 3.0, "260-PP-002", out="r")
    lo = P.tank(ax, 360, 290, 12, 14, None, agitated=False, covered=True)
    P.tag_text(ax, 368, 292, "260-TK-010", "Loaded organic", ha="left", va="center")
    fl = P.vessel(ax, 362, 232, 7, 14, None)
    P.tag_text(ax, 362, 223, "260-FL-001", "Filters", size=1.7)
    hx = P.hx(ax, 386, 232, 4.0, "260-HX-001", "Heat exch.")
    ct = P.tank(ax, 414, 238, 14, 16, "260-TK-020", "Electrolyte circ.", agitated=False)
    ew = P.ew_cell(ax, 466, 250, 34, 12, None, plates=14, col="#c62828")
    P.tag_text(ax, 466, 242.5, "260-EW-001", "28 EW cells, SS blanks")
    tr = P.box(ax, 444, 272, 22, 8, text="RECTIFORMER\n260-TR-001", tsize=1.4, lab=False)
    sm = P.box(ax, 518, 274, 20, 8, text="STRIPPING\nMACHINE", tsize=1.4, lab=False)
    P.tag_text(ax, 518, 268.5, "260-SM-001", None, size=1.6)
    cat = product(ax, 548, 250, "Cu CATHODE\n(PRODUCT 3)", w=36, h=12)
    # leach & CCD (solids)
    s(ax, inn["r"], (92, 383.5), "slurry", via=[(92, 392)], num=1, num_at=0.3)
    s(ax, ats[0]["out"], (127, ats[0]["out"][1]), "slurry")
    s(ax, ats[1]["out"], (167, ats[1]["out"][1]), "slurry")
    s(ax, ats[2]["out"], ccd[0]["feed"], "slurry", via=[(200, ats[2]["out"][1]), (200, 345), (ccd[0]["feed"][0], 345)], num=2, num_at=0.4)
    s(ax, acid["dr"], ats[0]["dl"], "acid", via=[(70, acid["dr"][1]), (70, ats[0]["dl"][1])])
    for k in range(3):
        s(ax, ccd[k]["uf"], up[k]["in"], "slurry", via=[(ccd[k].x, 305)])
    s(ax, up[0]["out"], ccd[1]["feed"], "slurry", via=[(290, up[0]["out"][1]), (290, 345), (ccd[1]["feed"][0], 345)], num=3, num_at=0.2)
    s(ax, up[1]["out"], ccd[2]["feed"], "slurry", via=[(360, up[1]["out"][1]), (360, 345), (ccd[2]["feed"][0], 345)])
    s(ax, up[2]["out"], nt["in"], "slurry", via=[(430, up[2]["out"][1]), (430, nt["in"][1])], num=4, num_at=0.3)
    s(ax, nt["out"], np_["in"], "slurry", via=[(466, nt["out"][1]), (466, 316)])
    s(ax, np_["out"], o_res["l"], "slurry", via=[(498, np_["out"][1]), (498, 330)], num=5, num_at=0.6)
    r = reagent(ax, 446, 356, "MILK OF LIME (300-PP-010)")
    s(ax, r, (446, 341.5), "reagent")
    # counter-current wash solution (O/F) and PLS
    s(ax, ccd[2]["ovf"], ccd[1]["floc"], "acid", via=[(404, ccd[2]["ovf"][1]), (404, 350), (ccd[1]["floc"][0], 350)], label="wash",
      label_at=0.3)
    s(ax, ccd[1]["ovl"], ccd[0]["floc"], "acid", via=[(286, ccd[1]["ovl"][1]), (286, 353), (ccd[0]["floc"][0], 353)], label="wash",
      label_at=0.5)
    s(ax, ccd[0]["ovl"], pls["t"], "acid", via=[(212, ccd[0]["ovl"][1]), (212, 300), (70, 300)], num=6, num_at=0.45,
      label="PLS (CCD1 O/F) ~2 g/L Cu", label_at=0.65)
    r2 = reagent(ax, 414, 362, "RAFFINATE (260-PP-002)", "acid", tip="l")
    s(ax, r2, ccd[2]["floc"], "acid", via=[(ccd[2]["floc"][0], 362)])
    r3 = reagent(ax, 112, 397, "RAFFINATE (260-PP-002)", "acid", tip="l")
    s(ax, r3, (106, 383.5), "acid", via=[(106, 397)])
    # SX aqueous
    s(ax, pls["dr"], pp1["in"], "acid", via=[(84, pls["dr"][1]), (84, 236)])
    s(ax, pp1["out"], e1["aq_in"], "acid", via=[(104, pp1["out"][1]), (104, e1["aq_in"][1])])
    s(ax, e1["aq_out"], e2["aq_in"], "acid")
    s(ax, e2["aq_out"], (232, 236.5), "acid", via=[(232, e2["aq_out"][1])], num=7, num_at=0.3, label="raffinate", label_side="right",
      label_at=0.7)
    s(ax, raf["dr"], rp["in"], "acid", via=[(246, raf["dr"][1]), (246, 214)])
    r4 = reagent(ax, 270, 196, "RAFFINATE TO CCD3 WASH & ACID LEACH", "acid", tip="l")
    s(ax, rp["out"], r4, "acid", via=[(266, rp["out"][1]), (266, 196)])
    # organic
    s(ax, e2["org_out"], e1["org_in"], "organic")
    s(ax, e1["org_out"], lo["in"], "organic", via=[(108, e1["org_out"][1]), (108, 284), (348, 284), (348, lo["in"][1])], num=8, num_at=0.4,
      label="loaded organic", label_at=0.55)
    s(ax, lo["dr"], s1["org_in"], "organic", via=[(372, lo["dr"][1]), (372, s1["org_in"][1])])
    s(ax, s1["org_out"], e2["org_in"], "organic", label="stripped organic")
    # electrolyte
    s(ax, s1["aq_out"], fl["l"], "acid", via=[(342, s1["aq_out"][1]), (342, 232)], num=9, num_at=0.45, label="rich\nelectrolyte",
      label_side="right", label_at=0.75)
    s(ax, fl["r"], hx["l"], "acid")
    s(ax, hx["r"], ct["in"], "acid", via=[(398, 232), (398, ct["in"][1])])
    s(ax, ct["out"], ew["in"], "acid", via=[(432, ct["out"][1]), (432, ew["in"][1])])
    s(ax, ew["out"], s1["aq_in"], "acid", via=[(500, ew["out"][1]), (500, 205), (296, 205), (296, s1["aq_in"][1])], num=10, num_at=0.3,
      label="lean electrolyte", label_at=0.5)
    s(ax, tr["r"], (458, 256.5), "power", via=[(458, 272)], arrow=False)
    s(ax, ew["tr"], sm["b"], "conc", via=[(518, ew["tr"][1])], label="cathodes", label_side="right", label_at=0.2)
    s(ax, sm["r"], cat["t"], "conc", via=[(548, 274)], num=11, num_at=0.5)
    rows = [
        row(1, "Oxide flotation tails (mode C)", TAILS, 33.0, "from 200-PP-003"),
        row(2, "Acid leach discharge to CCD1", TAILS, 33.0, "pH 1.5-2.0, ~7 h"),
        row(3, "CCD1 U/F to CCD2", TAILS, 50.0, "counter-current wash"),
        row(4, "CCD3 U/F to neutralisation", TAILS, 50.0, ""),
        row(5, "Neutralised residue to gold leach", TAILS, 48.0, "pH 10.5"),
        sol(6, "PLS (CCD1 O/F) to PLS tank", 280.0, "~2 g/L Cu, pH 1.8"),
        sol(7, "Raffinate", 275.0, "~0.2 g/L Cu, to CCD3 & leach"),
        sol(8, "Loaded organic to strip", 260.0, "O/A ~1"),
        sol(9, "Rich electrolyte to EW", 60.0, "~50 g/L Cu"),
        sol(10, "Lean electrolyte to strip", 60.0, "~35 g/L Cu, 180 g/L H2SO4"),
        ("11", "Cu cathode", "~0.5", "-", "-", "~4,000 t/a LME Grade A"),
    ]
    tables(sh.ax, rows, title="STREAM TABLE - indicative, mode C design case")
    return sh


# ================================================================== 600 tails thickening, SART & detox
@sheet("CIP-600-PF-001")
def sart():
    sh = frame("TAILS THICKENING, SART & CYANIDE DETOX", "Areas 320 / 600 - tails thickener, SART Cu2S precipitation and CN recovery, SO2/air detox to TSF",
               "CIP-600-PF-001", ["slurry", "solution", "reagent", "air", "conc", "acid"],
               notes=["SART on line in all modes: Cu-CN complexes -> Cu2S + free NaCN.",
                      "Reactors covered and vented to the caustic HCN scrubber.",
                      "Detox target WAD CN < 50 mg/L at the TSF spigots.",
                      "Elution spent acid and rinse neutralised in the detox tank."])
    ax = zoom(sh, (20.0, 200.0, 584.0, 406.0), 1.0, 0.0, -14.0)
    inn = offpage(ax, 44, 360, "TAILS FROM\n320-PP-001/002", "CIP-300-PF-001", w=40, h=11, direction="in")
    tt = P.thickener(ax, 100, 345, 40, 14, None)
    P.tag_text(ax, 100, 336, "320-TH-001", "Tails thickener D18 m")
    ft = P.tank(ax, 155, 348, 14, 18, "600-TK-001", "SART feed tank", agitated=False)
    ins = offpage(ax, 128, 392, "Cu STRIP SOLN 400-CO-002", "CIP-400-PF-001", w=46, h=9, direction="in")
    r1 = P.tank(ax, 195, 348, 16, 20, "600-RX-001", "Acidification /\nsulphidisation", covered=True)
    r2 = P.tank(ax, 232, 348, 16, 20, "600-RX-002", "Cu2S precipitation", covered=True)
    ct = P.thickener(ax, 280, 345, 30, 12, None, covered=True)
    P.tag_text(ax, 280, 337, "600-TH-001", "Cu2S thickener (covered)")
    r3 = P.tank(ax, 322, 348, 16, 20, "600-RX-003", "Neutralisation", covered=True)
    gt = P.thickener(ax, 378, 345, 30, 12, None)
    P.tag_text(ax, 378, 337, "600-TH-002", "Gypsum thickener")
    rt = P.tank(ax, 430, 348, 16, 18, "600-TK-002", "Regen. NaCN soln", agitated=False)
    rpp = P.pump(ax, 456, 334, 3.0, "600-PP-020", out="r")
    o_cn = offpage(ax, 534, 360, "REGENERATED NaCN\nTO LEACH 300-TK-001", "CIP-300-PF-001", w=50, h=11)
    sb = P.vessel(ax, 372, 380, 8, 22, None)
    P.tag_text(ax, 378, 384, "600-SB-001", "HCN scrubber\n(caustic)", ha="left", va="center")
    cp = P.pump(ax, 290, 316, 3.0, "600-PP-010", out="r")
    fp = P.filter_press(ax, 336, 312, 22, 9, None)
    P.tag_text(ax, 336, 320.5, "600-FP-001", "Cu2S filter press", va="bottom")
    cu2s = product(ax, 362, 292, "Cu2S PRODUCT 2\n60-70 % Cu, bulk bags", w=48, h=12)
    up = P.pump(ax, 110, 300, 3.0, "320-PP-011/012", out="r")
    smbs = P.tank(ax, 178, 322, 10, 12, None, agitated=False)
    P.tag_text(ax, 171, 322, "320-TK-002", "SMBS", ha="right", va="center")
    dt = P.tank(ax, 200, 280, 22, 26, "320-TK-001", "Cyanide detox (SO2 / air)")
    tp = P.pump(ax, 240, 270, 3.0, "950-PP-001/002", out="r")
    o_tsf = offpage(ax, 294, 271, "TO TSF 950-TSF-001", "CIP-950-PF-001", w=40, h=10)
    i_sa = offpage(ax, 44, 269, "SPENT ACID / RINSE\n400-CO-001", "CIP-400-PF-001", w=40, h=11, direction="in")
    # tails thickener
    s(ax, inn["r"], tt["feed"], "slurry", via=[(tt["feed"][0], 360)], num=1, num_at=0.3)
    rf = reagent(ax, 110, 364, "FLOCCULANT (720)", tip="l")
    s(ax, rf, tt["floc"], "reagent", via=[(tt["floc"][0], 364)])
    s(ax, tt["ovf"], ft["in"], "solution", via=[(138, tt["ovf"][1]), (138, ft["in"][1])], num=2, num_at=0.5)
    s(ax, ins["r"], (152, 357.5), "solution", via=[(152, 392)], num=3, num_at=0.5)
    s(ax, ft["out"], (187, ft["out"][1]), "solution")
    s(ax, r1["out"], (224, r1["out"][1]), "solution")
    s(ax, r2["out"], ct["feed"], "solution", via=[(250, r2["out"][1]), (250, 358), (ct["feed"][0], 358)], num=4, num_at=0.3)
    ra = reagent(ax, 186, 376, "H2SO4 (600-TK-011)", "acid")
    s(ax, ra, (190, 358.5), "acid", via=[(190, 376)])
    rn = reagent(ax, 180, 368, "NaHS (600-TK-010)")
    s(ax, rn, (183, 352.4), "reagent", via=[(183, 368)], arrow=False)
    dot(ax, (183, 352), "reagent")
    # vents & scrubber
    for xv, yv in ((199.5, 358.5), (236.5, 358.5), (285.5, 354.5)):
        s(ax, (xv, yv), (xv, 386), "air", arrow=False)
        dot(ax, (xv, 386), "air")
    s(ax, (199.5, 386), (368, 386), "air", label="HCN vent", label_at=0.75)
    s(ax, sb["t"], (372, 400), "air", label="to atmosphere", label_side="right")
    rc = reagent(ax, 362, 372, "NaOH", tip="r")
    s(ax, rc, (368, 372), "reagent")
    # Cu2S
    s(ax, ct["uf"], cp["in"], "conc", via=[(280, 316)])
    s(ax, cp["out"], fp["feed"], "conc", via=[(318, cp["out"][1]), (318, fp["feed"][1])], num=5, num_at=0.5)
    s(ax, (305, cp["out"][1]), r2["dr"], "conc", via=[(305, 326), (246, 326), (246, r2["dr"][1])], label="seed recycle", label_at=0.45,
      start_dot=True)
    s(ax, fp["cake"], cu2s["l"], "conc", via=[(336, 292)], num=6, num_at=0.5)
    s(ax, fp["filt"], r3["dr"], "solution", via=[(352, fp["filt"][1]), (352, r3["dr"][1])], label="filtrate", label_side="right",
      label_at=0.3)
    s(ax, ct["ovf"], r3["in"], "solution", via=[(305, ct["ovf"][1]), (305, r3["in"][1])])
    rl = reagent(ax, 328, 368, "LIME (600-TK-012)", tip="l")
    s(ax, rl, (326, 358.5), "reagent", via=[(326, 368)])
    s(ax, r3["out"], gt["feed"], "slurry", via=[(348, r3["out"][1]), (348, 358), (gt["feed"][0], 358)])
    s(ax, gt["ovf"], rt["in"], "solution", via=[(408, gt["ovf"][1]), (408, rt["in"][1])])
    s(ax, rt["dr"], rpp["in"], "solution", via=[(446, rt["dr"][1]), (446, 334)])
    s(ax, rpp["out"], o_cn["l"], "solution", via=[(472, rpp["out"][1]), (472, 360)], num=7, num_at=0.7)
    rg = reagent(ax, 383, 318, "GYPSUM U/F TO DETOX 320-TK-001", "slurry", tip="l")
    s(ax, gt["uf"], rg, "slurry", via=[(378, 318)], num=8, num_at=0.5)
    # detox
    s(ax, tt["uf"], up["in"], "slurry", via=[(100, 300)], num=9, num_at=0.5)
    s(ax, up["out"], dt["in"], "slurry", via=[(150, up["out"][1]), (150, dt["in"][1])])
    s(ax, smbs["dr"], (194, 293.5), "reagent", via=[(194, smbs["dr"][1])])
    rcu = reagent(ax, 216, 310, "CuSO4 (720-PP-031)", tip="l")
    s(ax, rcu, (206, 293.5), "reagent", via=[(206, 310)])
    rli = reagent(ax, 222, 301, "LIME", tip="l")
    s(ax, rli, (209.5, 293.5), "reagent", via=[(209.5, 301)])
    rgy = reagent(ax, 186, 306, "GYPSUM U/F (600-TH-002)", "slurry")
    s(ax, rgy, (191, 293.5), "slurry", via=[(191, 306)])
    rair = reagent(ax, 196, 244, "AIR (blower)", "air")
    s(ax, rair, dt["b"], "air", via=[(200, 244)])
    s(ax, i_sa["r"], dt["dl"], "acid", via=[(150, 269), (150, dt["dl"][1])])
    s(ax, dt["out"], tp["in"], "slurry", via=[(226, dt["out"][1]), (226, 270)])
    s(ax, tp["out"], o_tsf["l"], "slurry", num=10, num_at=0.5)
    rows = [
        row(1, "CIP tails to tails thickener", TAILS, 44.0, "from 320-SC-001"),
        sol(2, "Tails thickener O/F to SART", 50.0, "Cu 300-800 mg/L as Cu-CN"),
        sol(3, "Cu pre-strip solution (elution)", 15.0, "m3 per batch"),
        sol(4, "Acidified slurry to Cu2S thickener", 55.0, "pH 4-5"),
        ("5", "Cu2S thickener U/F to filter", "~0.03", "15", "-", "seed recycle to 600-RX-002"),
        ("6", "Cu2S product", "~0.7 t/d", "75", "-", "60-70 % Cu"),
        sol(7, "Regenerated NaCN solution to leach", 52.0, "pH 10.5"),
        ("8", "Gypsum U/F to detox", "~0.2", "20", "-", ""),
        row(9, "Tails thickener U/F to detox", TAILS, 55.0, ""),
        row(10, "Detoxified tails to TSF", TAILS, 53.0, "WAD CN < 50 mg/L"),
    ]
    tables(sh.ax, rows)
    return sh


# ================================================================== 950 TSF & water
@sheet("CIP-950-PF-001")
def water():
    sh = frame("TAILINGS STORAGE & WATER MANAGEMENT", "Areas 950 / 810 - TSF, decant & return water, process water, raw, fire, gland seal and potable water",
               "CIP-950-PF-001", ["slurry", "water", "solution"],
               notes=["TSF Stage 1: HDPE-lined paddock, 600 x 450 m, 18 m embankment.",
                      "Bottom 300 m3 of 810-TK-001 reserved for fire water.",
                      "Fire: electric + diesel duty pumps, jockey; buried DN200 ring.",
                      "8 groundwater monitoring bores 950-MB-001 around the TSF.",
                      "Indicative water balance; dry-season make-up shown."])
    ax = zoom(sh, (20.0, 190.0, 584.0, 406.0), 1.0, 0.0, -6.0)
    inn = offpage(ax, 44, 392, "DETOXIFIED TAILS\n950-PP-001/002", "CIP-600-PF-001", w=40, h=11, direction="in")
    tsf = P.dam(ax, 150, 360, 90, 26, None)
    P.tag_text(ax, 150, 345, "950-TSF-001", "Tailings storage facility (Stage 1)")
    ax.text(150, 362, "tailings beach", fontsize=pt(1.5), ha="center", color=GREY, zorder=14)
    P.pump(ax, 180, 361, 1.8, None, lab=False)
    P.tag_text(ax, 180, 368.5, "950-BG-001", "decant barge", size=1.6, va="bottom")
    pd = P.pond(ax, 250, 352, 30, 10, "950-PD-001", "Return water pond")
    sp = P.tank(ax, 212, 330, 10, 10, None, agitated=False)
    P.tag_text(ax, 212, 323.5, "950-SP-001", "Seepage sump", size=1.7)
    rwp = P.pump(ax, 285, 336, 3.0, "950-PP-010/011", "Return water", out="r")
    pw = P.tank(ax, 330, 352, 18, 24, "950-TK-010", "Process water 450 m3", agitated=False)
    pwp = P.pump(ax, 370, 336, 3.0, "950-PP-020/021", "Process water", out="r")
    i_of = offpage(ax, 290, 392, "THICKENER O/F + FILTRATE", "CIP-200 / 300-PF-001", w=50, h=9, direction="in")
    o_pw = offpage(ax, 520, 370, "PROCESS WATER RING MAIN TO:\nSAG feed & pumpbox (160), gravity sprays (170),\nflotation sprays (200), reagent make-up (720)",
                   None, w=96, h=20)
    bore = offpage(ax, 44, 280, "BORE FIELD PUMPS\n(850-OHL-002)", "by others", w=40, h=11, direction="in")
    rw = P.tank(ax, 110, 265, 22, 26, None, agitated=False)
    P.tag_text(ax, 96, 266, "810-TK-001", "Raw water\n750 m3", ha="right", va="center")
    ax.plot([99.5, 120.5], [258.5, 258.5], color="#c62828", lw=LW_THIN, ls=(0, (3, 1.5)), zorder=12)
    ax.text(110, 256.5, "fire reserve", fontsize=pt(1.3), ha="center", va="top", color="#c62828", zorder=12)
    fps = []
    for k, (px, tg) in enumerate(((158, "810-PP-001\nelectric"), (182, "810-PP-002\ndiesel"), (206, "810-PP-003\njockey"))):
        fps.append(P.pump(ax, px, 232, 2.8, None, lab=False))
        P.tag_text(ax, px + 4, 228, tg.split("\n")[0], tg.split("\n")[1], size=1.5, ha="left", va="top")
    o_fire = offpage(ax, 268, 245, "FIRE RING MAIN 810-FM-001\n19 hydrants (buried DN200)", None, w=56, h=11)
    gs = P.tank(ax, 300, 270, 14, 16, "810-TK-002", "Gland seal water", agitated=False)
    gp = P.pump(ax, 330, 262, 3.0, "810-PP-010/011", out="r")
    o_gs = offpage(ax, 382, 262, "GLAND SEAL WATER\nTO SLURRY PUMPS", None, w=44, h=11)
    wtp = P.box(ax, 300, 215, 24, 10, text="UF / RO\nWTP", tsize=1.5, lab=False)
    P.tag_text(ax, 300, 208.5, "810-WT-001", None, size=1.6)
    pot = P.tank(ax, 345, 215, 12, 14, None, agitated=False, covered=True)
    P.tag_text(ax, 345, 206.5, "810-TK-003", "Potable", size=1.6)
    o_pot = offpage(ax, 404, 209, "POTABLE WATER: offices, lab,\nsafety showers 810-SS (8)", None, w=58, h=11)
    # tailings & return water
    s(ax, inn["r"], tsf["in"], "slurry", via=[(tsf["in"][0], 392)], num=1, num_at=0.3, label="950-PL-001 DN250 HDPE, spigots @ 40 m",
      label_at=0.6)
    s(ax, (183, 361), (240, 357.5), "water", via=[(240, 361)], num=2, num_at=0.4, label="decant", label_at=0.75)
    s(ax, tsf["seep"], sp["in"], "water", via=[(195, sp["in"][1])], num=3, num_at=0.5, label="underdrain", label_side="left",
      label_at=0.2)
    s(ax, sp["dr"], (244, 347), "water", via=[(244, sp["dr"][1])])
    s(ax, pd["r"], rwp["in"], "water", via=[(275, 352), (275, 336)])
    s(ax, rwp["out"], pw["in"], "water", via=[(310, rwp["out"][1]), (310, pw["in"][1])], num=4, num_at=0.3)
    s(ax, i_of["r"], (325, 364.5), "water", via=[(325, 392)], num=5, num_at=0.6)
    s(ax, pw["dr"], pwp["in"], "water", via=[(350, pw["dr"][1]), (350, 336)])
    s(ax, pwp["out"], o_pw["l"], "water", via=[(400, pwp["out"][1]), (400, 370)], num=7, num_at=0.4)
    # raw water
    s(ax, bore["r"], rw["in"], "water", via=[(90, 280), (90, rw["in"][1])], num=8, num_at=0.3)
    s(ax, rw["out"], pw["dl"], "water", via=[(135, rw["out"][1]), (135, 310), (316, 310), (316, pw["dl"][1])], num=6, num_at=0.5,
      label="raw water make-up", label_at=0.3)
    s(ax, rw["dr"], (152, 222), "water", via=[(140, rw["dr"][1]), (140, 222)], arrow=False)
    s(ax, (140, 222), (152, 222), "water", via=[(200, 222)], arrow=False)
    for p_ in fps:
        s(ax, (p_.x - 6, 222), p_["in"], "water", via=[(p_.x - 6, 232)])
        dot(ax, (p_.x - 6, 222), "water")
        s(ax, p_["out"], (p_.x, 245), "water", arrow=False)
        dot(ax, (p_.x, 245), "water")
    s(ax, (158, 245), o_fire["l"], "water")
    s(ax, rw["r"], gs["in"], "water", via=[(286, rw["r"][1]), (286, gs["in"][1])])
    s(ax, gs["dr"], gp["in"], "water", via=[(316, gs["dr"][1]), (316, 262)])
    s(ax, gp["out"], o_gs["l"], "water", num=9, num_at=0.5)
    s(ax, rw["b"], wtp["l"], "water", via=[(110, 205), (282, 205), (282, 215)])
    s(ax, wtp["r"], pot["in"], "water", via=[(330, 215), (330, pot["in"][1])])
    s(ax, pot["dr"], o_pot["l"], "water", via=[(360, pot["dr"][1]), (360, 209)], num=10, num_at=0.5)
    rows = [
        row(1, "Detoxified tails to TSF", TAILS, 53.0, "WAD CN < 50 mg/L"),
        sol(2, "Decant return (barge)", 70.0, "~65 % of tails water"),
        sol(3, "Underdrain / seepage recovery", 5.0, "lined facility"),
        sol(4, "Return water to PW tank", 75.0, ""),
        sol(5, "Thickener O/F + filtrate to PW", 107.0, "300-TH-001, 210-TH-001"),
        sol(6, "Raw water make-up to PW", 40.0, "dry season"),
        sol(7, "Process water to users", 220.0, "ring main"),
        sol(8, "Bore field to raw water tank", 55.0, ""),
        sol(9, "Gland seal water", 8.0, ""),
        sol(10, "Potable water", 3.0, "plant & offices"),
    ]
    tables(sh.ax, rows, title="WATER BALANCE - indicative, nominal 125 t/h dry ore")
    return sh


# ================================================================== 700/720 reagents
@sheet("CIP-720-PF-001")
def reagents():
    sh = frame("REAGENT MAKE-UP & DISTRIBUTION", "Areas 700 / 720 / 300 - cyanide, flocculant, collectors, frother, CuSO4, antiscalant, lime, acids, NaHS",
               "CIP-720-PF-001", ["reagent", "acid", "solution"],
               notes=["Central reagent shed 720-BD-001 (bunded); dosing via racks PR-05/PR-06.",
                      "NaCN area segregated from acids; HCN monitors and showers.",
                      "Flocculant diluted in-line with process water at each thickener.",
                      "Consumptions indicative, to be confirmed by testwork."])
    ax = zoom(sh, (20.0, 186.0, 584.0, 406.0), 1.0, 0.0, -2.0)
    X_D = [262, 314, 366, 418, 470, 522]

    def lane(y, name, form, chain, pump_tag, dests, kind="reagent", rate="", parallel=False):
        ax.text(26, y + 2.5, name, fontsize=pt(2.2), fontweight="bold", va="center", zorder=14)
        ax.text(26, y - 1.8, form, fontsize=pt(1.5), va="center", color=GREY, zorder=14)
        if rate:
            ax.text(26, y - 5.2, rate, fontsize=pt(1.45), va="center", color=STREAMC[kind], zorder=14)
        x = 92
        prev = None
        nodes = []
        for (sym, tag) in chain:
            if sym == "bag":
                n = P.box(ax, x, y, 12, 8, text="BAGS", tsize=1.3, lab=False, fc="#f4f4f4")
            elif sym == "silo":
                n = P.silo(ax, x, y + 1, 8, 12, None)
            elif sym == "ibc":
                n = P.box(ax, x, y, 10, 8, text="IBC", tsize=1.3, lab=False, fc="#f4f4f4")
            elif sym == "tank":
                n = P.tank(ax, x, y, 10, 11, None, agitated=True)
            else:
                n = P.tank(ax, x, y, 10, 11, None, agitated=False, covered=True)
            if tag:
                ax.text(x, y + 6.2 if parallel else y - 7.6, tag, fontsize=pt(1.45), ha="center", va="bottom" if parallel else "top",
                        fontweight="bold", zorder=14)
            if prev is not None and not parallel:
                s(ax, (prev.x + prev.w / 2.0, y - 2), (n.x - n.w / 2.0, y - 2), kind)
            prev = n
            nodes.append(n)
            x += 26
        if parallel:
            # each storage tank feeds its own consumer: tank k -> dests[n-1-k], deeper headers for earlier tanks
            m = len(nodes)
            for k, n in enumerate(nodes):
                j = m - 1 - k
                yy = y - 6.8 - 1.9 * j
                xd = X_D[j]
                s(ax, n["b"], (xd, yy), kind, via=[(n.x, yy)], arrow=False)
                s(ax, (xd, yy), (xd, y + 2.2), kind)
                ax.add_patch(P.FancyBboxPatch((xd - 24, y + 2.2), 48, 6.2, boxstyle="round,pad=0,rounding_size=1.0", fc="white",
                                              ec=STREAMC[kind], lw=LW_THIN * 1.5, zorder=13))
                ax.text(xd, y + 5.3, dests[j], fontsize=pt(1.42), ha="center", va="center", zorder=14, linespacing=1.0)
            return
        if pump_tag:
            pp = P.pump(ax, x - 4, y - 2, 2.4, None, lab=False, out="r")
            ax.text(x - 4, y - 7.6, pump_tag, fontsize=pt(1.45), ha="center", va="top", fontweight="bold", zorder=14)
            s(ax, (prev.x + prev.w / 2.0, y - 2), pp["in"], kind)
            start = pp["out"]
        else:
            start = (prev.x + prev.w / 2.0, y - 2)
        xe = X_D[len(dests) - 1]
        s(ax, start, (xe, start[1]), kind, arrow=False)
        for xd, d in zip(X_D, dests):
            dot(ax, (xd, start[1]), kind) if xd != xe else None
            s(ax, (xd, start[1]), (xd, start[1] + 4.2), kind)
            ax.add_patch(P.FancyBboxPatch((xd - 24, start[1] + 4.2), 48, 6.2, boxstyle="round,pad=0,rounding_size=1.0", fc="white",
                                          ec=STREAMC[kind], lw=LW_THIN * 1.5, zorder=13))
            ax.text(xd, start[1] + 7.3, d, fontsize=pt(1.42), ha="center", va="center", zorder=14, linespacing=1.0)

    STREAMC = {k: v[0] for k, v in P.STREAMS.items()}
    lane(390, "SODIUM CYANIDE", "NaCN briquettes, 1 t bulk boxes", [("bag", None), ("tank", "700-TK-001"), ("store", "700-TK-002")],
         "700-PP-001/002", ["Leach tank 1\n300-TK-001", "Barren strip tank\n400-TK-001", "Cu pre-strip\n400-TK-005", "ILR solution\n170-TK-031"],
         "reagent", "~0.5 kg/t ore")
    lane(370, "FLOCCULANT", "powder, 750 kg bags", [("bag", "720-HP-001"), ("tank", "720-TK-001"), ("store", "720-TK-002")],
         "720-PP-001/002", ["Cu conc thick.\n210-TH-001", "Leach feed thick.\n300-TH-001", "CCD 1/2/3\n250-TH-001/3", "Tails thick.\n320-TH-001",
                            "Cu2S / gypsum\n600-TH-001/2"], "reagent", "~40 g/t")
    lane(350, "PAX (xanthate)", "pellets, 850 kg bags", [("bag", "720-BB-011"), ("tank", "720-TK-011"), ("store", "720-TK-012")],
         "720-PP-011", ["Conditioner\n200-TK-001", "Scavenger cells\n200-FC-005/8", "Oxide conditioner\n200-TK-002"], "reagent", "~40 g/t")
    lane(330, "MIBC (frother)", "liquid, 1 m3 IBC", [("ibc", None), ("store", "720-TK-021")], "720-PP-021",
         ["Conditioner\n200-TK-001", "Rougher / scav.\nbanks", "Cleaners\n200-FC-011/3"], "reagent", "~20 g/t")
    lane(310, "COPPER SULPHATE", "CuSO4.5H2O, bags", [("bag", None), ("tank", "720-TK-031")], "720-PP-031", ["Cyanide detox\n320-TK-001"],
         "reagent", "detox catalyst")
    lane(290, "ANTISCALANT", "liquid, IBC", [("ibc", "720-IB-041")], "720-PP-041", ["Process water\n950-TK-010", "Elution strip\n400-TK-001"],
         "reagent", "~10 g/m3")
    lane(270, "LIME", "quicklime, bulk tanker", [("silo", "300-SI-001"), ("tank", "300-TK-010")], "300-PP-010",
         ["Leach tank 1\n300-TK-001", "Cyanide detox\n320-TK-001", "Residue neut.\n250-TK-010", "SART lime\n600-TK-012"], "reagent", "~1.5 kg/t")
    lane(250, "SULPHURIC ACID", "98 % H2SO4, bulk tanker", [("store", "250-TK-030"), ("store", "600-TK-011")], None,
         ["SART acidification\n600-RX-001", "Acid leach\n250-TK-001 (C)"], "acid", "mode C ~25 kg/t", parallel=True)
    lane(230, "SODIUM HYDROSULPHIDE", "NaHS 40 % solution", [("store", "600-TK-010"), ("store", "200-TK-003")], None,
         ["Sulphidisation\n200-TK-002 (B/C)", "SART\n600-RX-001"], "reagent", "", parallel=True)
    lane(210, "HCl / NaOH / SMBS", "acid wash, elution, detox", [("store", "400-TK-003"), ("store", "400-TK-004"), ("store", "320-TK-002")],
         None, ["Detox (SO2)\n320-TK-001", "Elution / scrubber\n400-CO-002, 600-SB-001", "Acid wash\n400-CO-001"], "acid", "",
         parallel=True)
    return sh


# ================================================================== 850 single line diagram
def _cb(ax, x, y, tag=None, horiz=False):
    ax.add_patch(P.Rectangle((x - 1.6, y - 1.6), 3.2, 3.2, fc="white", ec=INK, lw=LW_MED, zorder=12))
    if tag:
        ax.text(x + 2.4, y, tag, fontsize=pt(1.35), va="center", zorder=13)


def _ds(ax, x, y, tag=None):
    ax.plot([x, x], [y + 2.2, y + 1.0], color=INK, lw=LW_MED, zorder=12)
    ax.plot([x, x + 1.4], [y - 1.6, y + 1.1], color=INK, lw=LW_MED, zorder=12)
    ax.plot([x, x], [y - 1.6, y - 2.2], color=INK, lw=LW_MED, zorder=12)
    ax.plot([x - 0.8, x + 0.8], [y + 1.0, y + 1.0], color=INK, lw=LW_MED, zorder=12)
    if tag:
        ax.text(x + 2.4, y, tag, fontsize=pt(1.35), va="center", zorder=13)


def _tx(ax, x, y, r=3.4, tag=None, desc=None, three=False):
    from matplotlib.patches import Circle as C_
    ax.add_patch(C_((x, y + r * 0.6), r, fill=False, ec=INK, lw=LW_MED, zorder=12))
    ax.add_patch(C_((x, y - r * 0.6), r, fill=False, ec=INK, lw=LW_MED, zorder=12))
    if tag:
        ax.text(x + r + 1.2, y + 1.2, tag, fontsize=pt(1.45), va="center", fontweight="bold", zorder=13)
    if desc:
        ax.text(x + r + 1.2, y - 1.8, desc, fontsize=pt(1.3), va="center", zorder=13, linespacing=1.0)
    return (x, y + r * 1.6), (x, y - r * 1.6)


def _circ(ax, x, y, ch, r=3.0):
    from matplotlib.patches import Circle as C_
    ax.add_patch(C_((x, y), r, fc="white", ec=INK, lw=LW_MED, zorder=12))
    ax.text(x, y, ch, ha="center", va="center", fontsize=pt(2.0), fontweight="bold", zorder=13)


def _earth(ax, x, y):
    for k, w in enumerate((2.4, 1.6, 0.8)):
        ax.plot([x - w / 2, x + w / 2], [y - k * 0.7, y - k * 0.7], color=INK, lw=LW_MED, zorder=12)


def _w(ax, pts, lw=LW_MED, col=INK, ls="-"):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, lw=lw, zorder=10, ls=ls)


@sheet("CIP-850-EL-001")
def sld():
    sh = frame("ELECTRICAL SINGLE LINE DIAGRAM 132/11 kV", "Area 850 - incoming line, switchyard, 2 x 20 MVA transformers, 11 kV board and area substations",
               "CIP-850-EL-001", None, discipline="ELECTRICAL", legend_xy=(410, 180),
               notes=None)
    ax = zoom(sh, (20.0, 190.0, 584.0, 406.0), 1.0, 0.0, -4.0)
    # incoming 132 kV line
    ax.text(260, 405, "132 kV GRID LINE 850-TL-001 (single circuit, lattice towers)", ha="center", va="top", fontsize=pt(2.0),
            fontweight="bold", zorder=13)
    _w(ax, [(260, 400), (260, 372)])
    _w(ax, [(260, 396), (278, 396)])
    ax.add_patch(P.Rectangle((276.5, 391), 3, 5, fc="white", ec=INK, lw=LW_THIN, zorder=12))
    _earth(ax, 278, 390)
    ax.text(281, 394, "850-SA-001 surge arresters", fontsize=pt(1.3), va="center", zorder=13)
    _w(ax, [(260, 393), (242, 393)])
    _circ(ax, 242, 391, "", r=1.6)
    _earth(ax, 242, 388.6)
    ax.text(239, 393, "850-CVT-001", fontsize=pt(1.3), ha="right", va="center", zorder=13)
    ax.text(262, 400, "850-GY-001 gantry", fontsize=pt(1.3), va="center", zorder=13)
    _ds(ax, 260, 386, "850-DS-001")
    _cb(ax, 260, 379, "850-CB-001  SF6 1,250 A 31.5 kA")
    _w(ax, [(100, 372), (420, 372)], lw=LW_HEAVY * 1.4)
    ax.text(424, 372, "132 kV BUSBAR 850-BB-001", fontsize=pt(1.7), fontweight="bold", va="center", zorder=13)
    # transformer bays
    for k, x in enumerate((140, 380)):
        _w(ax, [(x, 372), (x, 338)])
        _ds(ax, x, 366, "850-DS-00%d" % (k + 2))
        _cb(ax, x, 359, "850-CB-00%d" % (k + 2))
        hi, lo = _tx(ax, x, 344, 4.0, "850-TX-00%d" % (k + 1), "20 MVA 132/11 kV\nDyn11, ONAN, OLTC")
        _w(ax, [(x, lo[1]), (x, 316)])
        _w(ax, [(x - 3.4, 341), (x - 14, 341), (x - 14, 336)])
        ax.add_patch(P.Rectangle((x - 15.2, 330), 2.4, 6, fc="white", ec=INK, lw=LW_THIN, zorder=12))
        _earth(ax, x - 14, 329)
        ax.text(x - 17, 333, "850-NER-00%d\n300 A, 10 s" % (k + 1), fontsize=pt(1.25), va="center", ha="right", zorder=13)
        _cb(ax, x, 322, "11 kV incomer")
    # 11 kV switchboard
    _w(ax, [(28, 310), (288, 310)], lw=LW_HEAVY * 1.4)
    _w(ax, [(298, 310), (576, 310)], lw=LW_HEAVY * 1.4)
    _w(ax, [(140, 316), (140, 310)])
    _w(ax, [(380, 316), (380, 310)])
    _cb(ax, 293, 310)
    ax.text(293, 314, "bus coupler", fontsize=pt(1.3), ha="center", va="bottom", zorder=13)
    ax.text(30, 314, "11 kV SWITCHBOARD 850-SR-001  -  SECTION A", fontsize=pt(1.7), fontweight="bold", zorder=13)
    ax.text(300, 314, "SECTION B (essential loads + gensets)", fontsize=pt(1.7), fontweight="bold", zorder=13)
    feeders_a = [
        ("160-TX-002", "4.5 MVA 11/3.3 kV\n12-pulse", "VSDs > SAG mill\n160-ML-001 1.6 MW\nBall mill\n160-ML-002 1.8 MW", "M"),
        ("160-TX-001", "2.5 MVA\n11/0.69 kV", "Grinding MCC\n160-EH-001", None),
        ("100-TX-001", "2.0 MVA\n11/0.69 kV", "Crushing MCC\n100-EH-001", None),
        ("200-TX-001", "2.0 MVA\n11/0.69 kV", "Flotation MCC\n200-EH-001", None),
        ("850-CAP-001", "3 MVAr\n5th harmonic", "Capacitor bank /\ntuned filter", "C"),
        ("850-OHL-002", "11 kV OHL\n8 poles", "Bore field\npumps", None),
        ("910-KS-001", "1.0 MVA\n11/0.415 kV", "Admin, workshop,\nwarehouse, lab 940", None),
    ]
    feeders_b = [
        ("900-TX-001", "2.5 MVA\n11/0.69 kV", "Leach / CIP / tails\nMCC 900-BD-001", None),
        ("400-TX-001", "2.0 MVA\n11/0.69 kV", "Elution, gold room,\nservices 400-EH-001", None),
        ("260-TX-001", "2.0 MVA\n11/0.69 kV", "Oxide Cu MCC\n260-EH-001", None),
        ("260-TR-001", "rectiformer\n30 kA, 70 V DC", "28 Cu EW cells\n260-EW-001", "R"),
        ("850-OHL-001", "11 kV OHL\n7 poles", "TSF kiosk 950-KS-001\n500 kVA", None),
        ("960-KS-001", "1.5 MVA\n11/0.415 kV", "Camp village 960\n+ airstrip 970", None),
    ]

    def feeder(x, tag, rating, load, special):
        _w(ax, [(x, 310), (x, 288)])
        _cb(ax, x, 302)
        if special == "C":
            _w(ax, [(x - 2.5, 286), (x + 2.5, 286)], lw=LW_THICK)
            _w(ax, [(x - 2.5, 284.4), (x + 2.5, 284.4)], lw=LW_THICK)
            _w(ax, [(x, 284.4), (x, 281)])
            _earth(ax, x, 281)
            ax.text(x, 278, tag, ha="center", va="top", fontsize=pt(1.4), fontweight="bold", zorder=13)
            ax.text(x, 275, rating, ha="center", va="top", fontsize=pt(1.25), zorder=13, linespacing=1.0)
            ax.text(x, 266, load, ha="center", va="top", fontsize=pt(1.3), zorder=13, linespacing=1.05)
            return
        if tag.startswith("850-OHL"):
            _w(ax, [(x, 288), (x, 268)], ls=(0, (4, 2)))
            ax.text(x + 1.5, 286, tag, fontsize=pt(1.4), fontweight="bold", va="top", zorder=13)
            ax.text(x + 1.5, 282.5, rating, fontsize=pt(1.25), va="top", zorder=13, linespacing=1.0)
        else:
            _tx(ax, x, 282, 3.0)
            ax.text(x, 275.5, tag, ha="center", va="top", fontsize=pt(1.4), fontweight="bold", zorder=13)
            ax.text(x, 272.6, rating, ha="center", va="top", fontsize=pt(1.25), zorder=13, linespacing=1.0)
            _w(ax, [(x, 277.2), (x, 276)])
        ax.add_patch(P.FancyBboxPatch((x - 14, 247), 28, 14, boxstyle="round,pad=0,rounding_size=1.2", fc="#f3f6fa", ec=ACCENT,
                                      lw=LW_MED, zorder=11))
        ax.text(x, 254, load, ha="center", va="center", fontsize=pt(1.3), zorder=13, linespacing=1.05)
        _w(ax, [(x, 266), (x, 261)])
        if special == "M":
            for dx in (-6, 6):
                _w(ax, [(x + dx, 247), (x + dx, 240)])
                _circ(ax, x + dx, 237, "M", r=2.6)
        if special == "R":
            _w(ax, [(x, 247), (x, 241)])
            ax.add_patch(P.Rectangle((x - 6, 236), 12, 5, fc="white", ec="#c62828", lw=LW_MED, zorder=12))
            ax.text(x, 238.5, "DC bus", ha="center", va="center", fontsize=pt(1.2), color="#c62828", zorder=13)

    for i, f in enumerate(feeders_a):
        feeder(42 + i * 36, *f)
    for i, f in enumerate(feeders_b):
        feeder(316 + i * 36, *f)
    # emergency gensets on section B
    for k, x in enumerate((540, 566)):
        _w(ax, [(x, 310), (x, 228)])
        _cb(ax, x, 302)
    _w(ax, [(540, 310), (540, 228)])
    for k, x in enumerate((540, 566)):
        _circ(ax, x, 225, "G", r=3.2)
        ax.text(x, 220.5, "850-GE-00%d" % (k + 1), ha="center", va="top", fontsize=pt(1.35), fontweight="bold", zorder=13)
    ax.text(553, 215, "1.6 MVA 11 kV diesel\nemergency gensets\n(27 m3 tank 850-FT-001)", ha="center", va="top", fontsize=pt(1.25), zorder=13,
            linespacing=1.05)
    # symbol legend + notes
    lx, ly = 410, 180
    ax2 = sh.ax
    ax2.text(lx, ly, "SYMBOL LEGEND", fontsize=pt(2.8), fontweight="bold", va="top", zorder=22)
    items = [("cb", "Circuit breaker (SF6 132 kV / vacuum 11 kV)"), ("ds", "Disconnector"), ("tx", "Two-winding transformer"),
             ("M", "Motor (VSD driven)"), ("G", "Diesel generator"), ("cap", "Capacitor bank / filter"), ("ohl", "11 kV overhead line")]
    yy = ly - 8
    for sym, txt in items:
        if sym == "cb":
            _cb(ax2, lx + 3, yy)
        elif sym == "ds":
            _ds(ax2, lx + 3, yy)
        elif sym == "tx":
            _tx(ax2, lx + 3, yy, 1.8)
        elif sym in ("M", "G"):
            _circ(ax2, lx + 3, yy, sym, r=2.0)
        elif sym == "cap":
            _w(ax2, [(lx + 1, yy + 0.7), (lx + 5, yy + 0.7)], lw=LW_THICK)
            _w(ax2, [(lx + 1, yy - 0.7), (lx + 5, yy - 0.7)], lw=LW_THICK)
        else:
            _w(ax2, [(lx, yy), (lx + 7, yy)], ls=(0, (4, 2)))
        ax2.text(lx + 10, yy, txt, fontsize=pt(1.9), va="center", zorder=22)
        yy -= 5.2
    sh.notes(lx, yy - 2, ["Maximum demand ~12 MW; transformers N+1 (each 20 MVA carries full load).",
                          "11 kV: 16-panel board, single bus with bus coupler; NER-earthed.",
                          "Mills on VSDs via 12-pulse 11/3.3 kV transformer; 3 MVAr filter.",
                          "Gensets back up agitators, rakes, gold room, lighting.",
                          "Protection, metering and LV distribution not shown."], size=1.75)
    return sh


# ================================================================== run
if __name__ == "__main__":
    for dwg, fn in SHEETS:
        if ONLY and dwg not in ONLY:
            continue
        sh = fn()
        save(sh, dwg, fn.__name__)
