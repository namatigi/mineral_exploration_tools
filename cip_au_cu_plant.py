# -*- coding: utf-8 -*-
"""
CIP (Carbon-in-Pulp) GOLD PLANT WITH COPPER RECOVERY - 3D layout model for FreeCAD 1.x

Process (Cu-Au ore, sulphide with variable oxide copper, indicative 1.0 Mtpa):
  ROM ore (haul trucks) -> 100 primary crushing: ROM bin + static grizzly/rock breaker -> vibrating grizzly feeder
                           -> jaw crusher (CSS ~150 mm) -> discharge conveyor, tramp magnet, metal detector
   -> 150 coarse ore stockpile -> reclaim feeders -> SAG feed conveyor
   -> 160 SABC grinding: SAG mill -> trommel (O/S pebbles -> cone pebble crusher -> back to SAG feed)
                         trommel U/S + ball mill discharge -> cyclone feed pumpbox -> cyclones
                         cyclone U/F -> ball mill;  ~30% U/F bleed -> 170 gravity: scalping screen -> 2 centrifugal
                         concentrators (tails to pumpbox) -> gravity conc -> intensive leach reactor -> gold room EW
                         cyclone O/F (P80 ~106 um) ->
   -> 200 Cu flotation (conditioning, rougher/scavenger tank cells, cleaners, column re-cleaner)
        -> 210 Cu concentrate thickener -> pressure filter -> concentrate shed   (COPPER PRODUCT #1)
   -> flotation tails -> 300 leach feed thickener -> trash screen -> 2 x leach tanks (NaCN, lime, air)
   -> 310 CIP adsorption, 6 stages (interstage screens, counter-current carbon transfer)
   -> 320 carbon safety screen -> tails thickener
        -> thickener O/F (Cu-cyanide solution) -> 600 SART: acidify + NaHS -> Cu2S precipitate
           -> Cu2S thickener -> filter press -> bulk bags                       (COPPER PRODUCT #2)
           -> neutralise (lime, gypsum) -> regenerated NaCN solution recycled to leach
        -> thickener U/F -> SO2/air cyanide detox -> tailings pumps -> 950 lined TSF (spigot ring main)
           TSF decant barge + underdrain -> return water pond -> process water tank -> grinding/flotation
  Services: 720 central reagents (flocculant, PAX, MIBC, CuSO4, antiscalant) dosed via racks PR-05/PR-06;
            810 raw water (bore field), fire water (pumps + buried hydrant ring), gland seal, potable, safety showers
  Power:    850 132 kV line -> switchyard -> 2 x 20 MVA 132/11 kV transformers -> 11 kV switchroom -> buried duct banks
            to area e-houses (crushing, grinding, flotation, leach/CIP MCC, SX-EW, elution/services) + 11 kV OHL to TSF
            and bore field; emergency diesel gensets; capacitor bank / harmonic filter
  Support:  910 administration building + car park + gatehouse, 920 maintenance workshop (20 t crane) + washdown bay,
            930 warehouse (pallet racking) + fenced laydown yard
            940 assay laboratory: sample prep, fire assay, wet chemistry (AAS/ICP), dust collector, fume scrubber
            960 camp accommodation village (192 rooms) outside the mine gate: mess, gym, pool, court, STP
            970 airstrip: runway 09/27 2,000 x 30 m sealed, taxiway, apron, terminal, Jet A-1, ARFF, AGL, fence
  Loaded carbon (CIP-1) -> 400 loaded carbon screen -> acid wash -> AARL elution
        (cold-cyanide pre-strip removes Cu from carbon before Au elution)
   -> 420 gold room: electrowinning -> calcine -> smelt -> dore               (GOLD PRODUCT)
   -> eluted carbon -> 410 regeneration kiln -> quench -> sizing screen -> back to CIP-6

Copper operating modes (set by ore type):
  A  sulphide ore   : xanthate flotation -> Cu concentrate; tails straight to leach/CIP; SART on CN-soluble Cu
  B  mixed ore      : + 200 oxide flotation (NaHS sulphidisation of malachite/azurite) into the same Cu concentrate
  C  oxide-rich ore : flotation tails -> 250 acid leach -> 3-stage CCD -> PLS -> 260 SX-EW -> Cu CATHODE (product 3);
                      washed residue neutralised with lime -> leach feed thickener -> leach/CIP (gold)
  Oxide flotation, acid leach and SX-EW are bypassed when not needed; SART stays on line in all modes.

Run:  FreeCAD GUI -> Macro -> Execute this file (gives colours + renders), or
      CIP_OUT=<dir> CIP_BATCH=1 FreeCAD cip_au_cu_plant.py   (renders, saves and quits)
All dimensions in the code are metres; FreeCAD stores millimetres.
"""
import math
import os
import re
import csv

import FreeCAD as App
import Part

GUI = bool(getattr(App, "GuiUp", 0))
if GUI:
    import FreeCADGui as Gui

OUT = os.environ.get("CIP_OUT", "")
if not OUT:
    try:
        OUT = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        OUT = os.getcwd()
DOC_NAME = "CIP_Au_Cu_Plant"

M = 1000.0
V = App.Vector


def P(x, y, z):
    return V(x * M, y * M, z * M)


# --------------------------------------------------------------------------------------
# colours
# --------------------------------------------------------------------------------------
class C:
    ground = (0.80, 0.74, 0.60)
    concrete = (0.74, 0.74, 0.72)
    bund = (0.66, 0.66, 0.64)
    road = (0.28, 0.28, 0.30)
    tank_au = (0.86, 0.87, 0.85)      # gold circuit vessels
    tank_cu = (0.76, 0.47, 0.26)      # copper circuit vessels
    tank_rg = (0.80, 0.86, 0.92)      # reagent tanks
    tank_el = (0.62, 0.66, 0.70)      # elution vessels
    slurry = (0.42, 0.36, 0.29)
    froth = (0.62, 0.58, 0.30)
    water = (0.35, 0.55, 0.72)
    steel = (0.30, 0.40, 0.55)
    grating = (0.55, 0.56, 0.56)
    rail = (0.98, 0.80, 0.10)
    motor = (0.13, 0.30, 0.62)
    gearbox = (0.24, 0.27, 0.30)
    pump = (0.62, 0.16, 0.13)
    shaft = (0.38, 0.38, 0.42)
    screen = (0.16, 0.45, 0.30)
    mesh = (0.45, 0.47, 0.50)
    insul = (0.80, 0.80, 0.84)
    heater = (0.78, 0.30, 0.12)
    kiln = (0.36, 0.36, 0.38)
    furnace = (0.70, 0.36, 0.20)
    bldg = (0.88, 0.90, 0.92)
    roof = (0.52, 0.58, 0.64)
    mcc = (0.92, 0.88, 0.78)
    gold = (0.90, 0.72, 0.15)
    cu_conc = (0.28, 0.27, 0.22)
    cu2s = (0.12, 0.12, 0.13)
    bag = (0.85, 0.80, 0.62)
    pvc = (0.40, 0.52, 0.62)
    # pipe services
    p_slurry = (0.50, 0.36, 0.22)
    p_carbon = (0.08, 0.08, 0.08)
    p_cn = (0.55, 0.25, 0.72)
    p_sol = (0.18, 0.40, 0.82)
    p_preg = (0.92, 0.72, 0.10)
    p_air = (0.55, 0.82, 0.96)
    p_lime = (0.97, 0.97, 0.97)
    p_cuconc = (0.88, 0.45, 0.14)
    p_tails = (0.33, 0.25, 0.17)
    p_acid = (0.85, 0.12, 0.12)
    p_nahs = (0.66, 0.76, 0.10)
    p_rcn = (0.08, 0.66, 0.62)
    p_vent = (0.72, 0.72, 0.72)
    p_water = (0.20, 0.62, 0.30)
    tank_ox = (0.30, 0.50, 0.44)      # rubber-lined acid leach / CCD
    tank_sx = (0.58, 0.68, 0.62)      # SX mixer-settlers (FRP)
    pls = (0.22, 0.58, 0.62)
    organic = (0.82, 0.56, 0.12)
    electrolyte = (0.18, 0.38, 0.78)
    cathode = (0.80, 0.46, 0.27)
    crane = (0.96, 0.62, 0.08)
    acid_slurry = (0.36, 0.42, 0.32)
    p_pls = (0.10, 0.75, 0.85)
    p_raff = (0.45, 0.80, 0.30)
    p_org = (0.85, 0.60, 0.05)
    p_elec = (0.10, 0.30, 0.60)
    busbar = (0.85, 0.50, 0.25)
    mill = (0.86, 0.70, 0.22)         # SAG / ball mill shells
    gear = (0.22, 0.22, 0.25)
    belt = (0.10, 0.10, 0.11)
    ore = (0.50, 0.44, 0.37)
    cyclone = (0.95, 0.52, 0.12)
    earth = (0.62, 0.53, 0.41)
    gravel = (0.56, 0.50, 0.42)
    truck = (0.96, 0.76, 0.10)
    tyre = (0.11, 0.11, 0.12)
    jaw = (0.33, 0.40, 0.48)
    breaker = (0.96, 0.58, 0.10)
    embank = (0.66, 0.58, 0.47)
    liner = (0.08, 0.08, 0.09)
    tailings = (0.75, 0.71, 0.63)
    pond = (0.30, 0.50, 0.62)
    grav = (0.80, 0.82, 0.86)
    fence = (0.55, 0.58, 0.60)
    p_floc = (0.95, 0.55, 0.75)
    p_pax = (0.60, 0.40, 0.20)
    p_mibc = (0.30, 0.75, 0.95)
    p_cuso4 = (0.10, 0.45, 0.85)
    p_gland = (0.45, 0.65, 0.95)
    p_fire = (0.85, 0.10, 0.10)
    p_raw = (0.20, 0.55, 0.45)
    shower = (0.10, 0.70, 0.30)
    galv = (0.66, 0.68, 0.71)
    porcelain = (0.55, 0.32, 0.22)
    conductor = (0.82, 0.82, 0.84)
    txf = (0.50, 0.58, 0.52)
    ehouse = (0.86, 0.88, 0.84)
    duct = (0.95, 0.55, 0.10)
    genset = (0.95, 0.80, 0.20)
    pole = (0.62, 0.60, 0.56)
    admin = (0.93, 0.91, 0.86)
    glass = (0.35, 0.55, 0.75)
    door = (0.40, 0.42, 0.46)
    container = ((0.75, 0.20, 0.15), (0.15, 0.35, 0.60), (0.85, 0.60, 0.15), (0.25, 0.50, 0.30))
    car = ((0.95, 0.95, 0.95), (0.75, 0.76, 0.78), (0.95, 0.95, 0.95), (0.70, 0.15, 0.15), (0.20, 0.30, 0.55))
    marking = (0.97, 0.97, 0.97)
    block = (0.90, 0.88, 0.80)
    block_roof = (0.45, 0.52, 0.58)
    lawn = (0.45, 0.62, 0.30)
    crown = (0.22, 0.48, 0.22)
    trunk = (0.45, 0.32, 0.20)
    court = (0.25, 0.45, 0.35)
    pool_w = (0.30, 0.65, 0.85)
    asphalt = (0.23, 0.23, 0.25)
    strip = (0.72, 0.66, 0.54)
    shoulder = (0.60, 0.56, 0.48)
    rw_white = (0.97, 0.97, 0.97)
    taxi_yel = (0.96, 0.80, 0.10)
    agl = (0.98, 0.95, 0.70)
    agl_green = (0.20, 0.85, 0.30)
    agl_blue = (0.20, 0.45, 0.95)
    aircraft = (0.96, 0.96, 0.97)
    livery = (0.15, 0.35, 0.60)
    windsock = (0.98, 0.45, 0.10)
    barge = (0.90, 0.90, 0.92)


OBJS = []      # (obj, colour, transparency, display mode)
EQUIP = []     # (tag, description, area, size, service)
LABELS = []    # (text lines, (x,y,z), kind)

doc = App.newDocument(DOC_NAME)


# --------------------------------------------------------------------------------------
# generic helpers (all inputs in metres)
# --------------------------------------------------------------------------------------
def ident(s):
    s = re.sub(r"[^A-Za-z0-9_]", "_", s)
    if not s or s[0].isdigit():
        s = "X" + s
    return s[:60]


def flat(items):
    out = []
    if items is None:
        return out
    if not isinstance(items, (list, tuple)):
        return [items]
    for it in items:
        if it is None:
            continue
        if isinstance(it, (list, tuple)):
            out.extend(flat(it))
        else:
            out.append(it)
    return out


def group(name, label, parent=None):
    g = doc.addObject("App::DocumentObjectGroup", ident(name))
    g.Label = label
    if parent is not None:
        parent.addObject(g)
    return g


def add(grp, label, shapes, color, transp=0, mode=None):
    sl = flat(shapes)
    if not sl:
        return None
    shp = sl[0] if len(sl) == 1 else Part.makeCompound(sl)
    o = doc.addObject("Part::Feature", ident(label))
    o.Label = label
    o.Shape = shp
    grp.addObject(o)
    OBJS.append((o, color, transp, mode))
    return o


def equip(tag, desc, area, size, service=""):
    EQUIP.append((tag, desc, area, size, service))


def label(text, pos, kind="tag"):
    LABELS.append((text if isinstance(text, list) else [text], pos, kind))


def cyl(r, h, base, d=(0, 0, 1)):
    return Part.makeCylinder(r * M, h * M, P(*base), V(*d))


def cone(r1, r2, h, base, d=(0, 0, 1)):
    return Part.makeCone(r1 * M, r2 * M, h * M, P(*base), V(*d))


def ring(r_in, r_out, h, base):
    return cyl(r_out, h, base).cut(cyl(r_in, h, base))


def box(lx, ly, lz, corner):
    return Part.makeBox(lx * M, ly * M, lz * M, P(*corner))


def cbox(lx, ly, lz, c):
    """box centred on (cx, cy) with its bottom at z"""
    return box(lx, ly, lz, (c[0] - lx / 2.0, c[1] - ly / 2.0, c[2]))


def obox(lx, ly, lz, c, ang):
    b = cbox(lx, ly, lz, (0, 0, 0))
    b.rotate(V(0, 0, 0), V(0, 0, 1), ang)
    b.translate(P(*c))
    return b


def sph(r, c):
    return Part.makeSphere(r * M, P(*c))


def rod(p1, p2, r):
    a, b = P(*p1), P(*p2)
    d = b - a
    if d.Length < 1.0:
        return None
    return Part.makeCylinder(r * M, d.Length, a, d)


def polyline(pts, r):
    segs = [rod(a, b, r) for a, b in zip(pts[:-1], pts[1:])]
    segs += [sph(r * 1.08, p) for p in pts[1:-1]]
    return flat(segs)


def poly_face(pts3):
    pts = [P(*p) for p in pts3]
    pts.append(pts[0])
    return Part.Face(Part.makePolygon(pts))


def ibeam(p1, p2, h=0.3, b=0.15, tw=0.010, tf=0.016):
    a, e = P(*p1), P(*p2)
    d = e - a
    L = d.Length
    if L < 1.0:
        return None
    hh, bb, t, f = h * M / 2, b * M / 2, tw * M / 2, tf * M
    pts = [(-bb, -hh), (bb, -hh), (bb, -hh + f), (t, -hh + f), (t, hh - f), (bb, hh - f), (bb, hh),
           (-bb, hh), (-bb, hh - f), (-t, hh - f), (-t, -hh + f), (-bb, -hh + f), (-bb, -hh)]
    w = Part.makePolygon([V(0, y, z) for y, z in pts])
    s = Part.Face(w).extrude(V(L, 0, 0))
    s.Placement = App.Placement(a, App.Rotation(V(1, 0, 0), d))
    return s


def place(shapes, x, y, z, ang):
    out = []
    for s in flat(shapes):
        s.rotate(V(0, 0, 0), V(0, 0, 1), ang)
        s.translate(P(x, y, z))
        out.append(s)
    return out


def lpt(lx, ly, lz, x, y, z, ang):
    a = math.radians(ang)
    return (x + lx * math.cos(a) - ly * math.sin(a), y + lx * math.sin(a) + ly * math.cos(a), z + lz)


def hopper(cx, cy, z_top, tx, ty, z_bot, bx, by):
    def rect(z, lx, ly):
        pts = [P(cx - lx / 2, cy - ly / 2, z), P(cx + lx / 2, cy - ly / 2, z),
               P(cx + lx / 2, cy + ly / 2, z), P(cx - lx / 2, cy + ly / 2, z)]
        pts.append(pts[0])
        return Part.makePolygon(pts)
    return Part.makeLoft([rect(z_top, tx, ty), rect(z_bot, bx, by)], True)


class Bag:
    """collects many small parts of one kind per area -> one compound object each"""
    KINDS = {
        "deck": ("grating & decks", C.grating, 0, "Shaded"),
        "steel": ("structural steel", C.steel, 0, "Shaded"),
        "rail": ("handrails & ladders", C.rail, 0, "Shaded"),
        "conc": ("concrete foundations & plinths", C.concrete, 0, None),
    }

    def __init__(self):
        self.d = {}

    def put(self, kind, shapes):
        self.d.setdefault(kind, []).extend(flat(shapes))

    def flush(self, grp, prefix):
        for k, items in self.d.items():
            lab, col, tr, md = self.KINDS[k]
            add(grp, "%s - %s" % (prefix, lab), items, col, tr, md)
        self.d = {}


# ----- access steel ---------------------------------------------------------------------
def rail(p1, p2, h=1.1, spacing=1.8):
    x1, y1, z1 = p1
    x2, y2, z2 = p2
    L = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2 + (z2 - z1) ** 2)
    n = max(1, int(math.ceil(L / spacing)))
    parts = []
    for i in range(n + 1):
        t = float(i) / n
        x, y, z = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, z1 + (z2 - z1) * t
        parts.append(rod((x, y, z), (x, y, z + h), 0.024))
    parts.append(rod((x1, y1, z1 + h), (x2, y2, z2 + h), 0.026))
    parts.append(rod((x1, y1, z1 + h * 0.5), (x2, y2, z2 + h * 0.5), 0.02))
    parts.append(rod((x1, y1, z1 + 0.05), (x2, y2, z2 + 0.05), 0.012))
    return parts


def platform(bag, x0, y0, x1, y1, z, rails="", segs=(), cols=(), col_base=0.0, beam_h=0.25):
    bag.put("deck", box(x1 - x0, y1 - y0, 0.05, (x0, y0, z - 0.05)))
    zb = z - 0.05 - beam_h / 2
    bag.put("steel", [ibeam((x0, y0, zb), (x1, y0, zb), beam_h, 0.12), ibeam((x0, y1, zb), (x1, y1, zb), beam_h, 0.12),
                      ibeam((x0, y0, zb), (x0, y1, zb), beam_h, 0.12), ibeam((x1, y0, zb), (x1, y1, zb), beam_h, 0.12)])
    for (cx, cy) in cols:
        bag.put("steel", ibeam((cx, cy, col_base), (cx, cy, z - 0.05 - beam_h), 0.25, 0.25))
    edges = {"S": ((x0, y0, z), (x1, y0, z)), "N": ((x0, y1, z), (x1, y1, z)),
             "W": ((x0, y0, z), (x0, y1, z)), "E": ((x1, y0, z), (x1, y1, z))}
    for k in rails:
        bag.put("rail", rail(*edges[k]))
    for s in segs:
        bag.put("rail", rail((s[0], s[1], z), (s[2], s[3], z)))


def platform_hole(bag, x0, y0, x1, y1, z, hole, rails="", segs=(), cols=(), beam_h=0.25):
    """platform() with a rectangular opening (hx0, hy0, hx1, hy1) in the deck and trimmer beams along its long edges"""
    hx0, hy0, hx1, hy1 = hole
    bag.put("deck", box(x1 - x0, y1 - y0, 0.05, (x0, y0, z - 0.05)).cut(box(hx1 - hx0, hy1 - hy0, 0.05, (hx0, hy0, z - 0.05))))
    zb = z - 0.05 - beam_h / 2
    bag.put("steel", [ibeam((x0, y0, zb), (x1, y0, zb), beam_h, 0.12), ibeam((x0, y1, zb), (x1, y1, zb), beam_h, 0.12),
                      ibeam((x0, y0, zb), (x0, y1, zb), beam_h, 0.12), ibeam((x1, y0, zb), (x1, y1, zb), beam_h, 0.12),
                      ibeam((x0, hy0 - 0.06, zb), (x1, hy0 - 0.06, zb), beam_h, 0.12), ibeam((x0, hy1 + 0.06, zb), (x1, hy1 + 0.06, zb), beam_h, 0.12)])
    for (cx, cy) in cols:
        bag.put("steel", ibeam((cx, cy, 0.0), (cx, cy, z - 0.05 - beam_h), 0.25, 0.25))
    edges = {"S": ((x0, y0, z), (x1, y0, z)), "N": ((x0, y1, z), (x1, y1, z)),
             "W": ((x0, y0, z), (x0, y1, z)), "E": ((x1, y0, z), (x1, y1, z))}
    for k in rails:
        bag.put("rail", rail(*edges[k]))
    for sg in segs:
        bag.put("rail", rail((sg[0], sg[1], z), (sg[2], sg[3], z)))


def stair(bag, p0, p1, width=1.0):
    x0, y0, z0 = p0
    x1, y1, z1 = p1
    run = math.hypot(x1 - x0, y1 - y0)
    rise = z1 - z0
    ux, uy = (x1 - x0) / run, (y1 - y0) / run
    nx, ny = -uy, ux
    ang = math.degrees(math.atan2(uy, ux))
    n = max(2, int(round(rise / 0.19)))
    g, rs = run / n, rise / n
    for k in range(1, n):
        s = (k - 0.5) * g
        bag.put("deck", obox(g + 0.05, width, 0.04, (x0 + ux * s, y0 + uy * s, z0 + k * rs - 0.04), ang))
    for sd in (-1, 1):
        ox, oy = nx * sd * (width / 2 + 0.04), ny * sd * (width / 2 + 0.04)
        bag.put("steel", ibeam((x0 + ox, y0 + oy, z0 - 0.05), (x1 + ox, y1 + oy, z1 - 0.12), 0.22, 0.08))
        bag.put("rail", rail((x0 + ox, y0 + oy, z0), (x1 + ox, y1 + oy, z1), h=1.0, spacing=1.6))


def ladder(bag, x, y, z0, z1, ang):
    """caged ladder, ang = outward direction (deg) from the wall the ladder is fixed to"""
    a = math.radians(ang)
    tx, ty = -math.sin(a), math.cos(a)
    parts = []
    for sd in (-1, 1):
        parts.append(rod((x + tx * 0.23 * sd, y + ty * 0.23 * sd, z0), (x + tx * 0.23 * sd, y + ty * 0.23 * sd, z1 + 1.1), 0.03))
    z = z0 + 0.3
    while z < z1:
        parts.append(rod((x - tx * 0.23, y - ty * 0.23, z), (x + tx * 0.23, y + ty * 0.23, z), 0.012))
        z += 0.3
    z = z0 + 2.4
    while z < z1 + 1.0:
        parts.append(Part.makeTorus(0.36 * M, 0.018 * M, P(x + math.cos(a) * 0.3, y + math.sin(a) * 0.3, z), V(0, 0, 1)))
        z += 0.9
    bag.put("rail", parts)


def stair_tower_y(bag, x0, x1, y0, y1, levels):
    """switchback stair tower, flights run along y (first flight south -> north)"""
    land = 1.2
    fy0, fy1 = y0 + land, y1 - land
    xm = (x0 + x1) / 2.0
    n = len(levels) - 1
    for i in range(n):
        za, zb = levels[i], levels[i + 1]
        last = i == n - 1
        if i % 2 == 0:
            stair(bag, ((x0 + xm) / 2, fy0, za), ((x0 + xm) / 2, fy1, zb), xm - x0 - 0.2)
            platform(bag, x0, fy1, x1, y1, zb, rails="NE" if last else "NEW")
        else:
            stair(bag, ((xm + x1) / 2, fy1, za), ((xm + x1) / 2, fy0, zb), x1 - xm - 0.2)
            platform(bag, x0, y0, x1, fy0, zb, rails="SEW")
    for (cx, cy) in ((x0 + 0.1, y0 + 0.1), (x1 - 0.1, y0 + 0.1), (x0 + 0.1, y1 - 0.1), (x1 - 0.1, y1 - 0.1)):
        bag.put("steel", ibeam((cx, cy, 0), (cx, cy, levels[-1] + 1.2), 0.25, 0.25))
        bag.put("conc", cbox(0.7, 0.7, 0.3, (cx, cy, -0.05)))


def rack(bag, a, b, width, tiers=(5.5, 6.6), spacing=6.0, z0=0.0, footings=True):
    (xa, ya), (xb, yb) = a, b
    L = math.hypot(xb - xa, yb - ya)
    ux, uy = (xb - xa) / L, (yb - ya) / L
    nx, ny = -uy, ux
    n = max(1, int(math.ceil(L / spacing)))
    for i in range(n + 1):
        cx, cy = xa + ux * L * i / n, ya + uy * L * i / n
        for sd in (-1, 1):
            px, py = cx + nx * sd * width / 2, cy + ny * sd * width / 2
            bag.put("steel", ibeam((px, py, z0), (px, py, max(tiers)), 0.2, 0.2))
            if footings:
                bag.put("conc", cbox(0.6, 0.6, 0.3, (px, py, -0.1)))
        for z in tiers:
            bag.put("steel", ibeam((cx - nx * width / 2, cy - ny * width / 2, z - 0.1), (cx + nx * width / 2, cy + ny * width / 2, z - 0.1), 0.2, 0.12))
    for z in tiers:
        for sd in (-1, 1):
            bag.put("steel", ibeam((xa + nx * sd * width / 2, ya + ny * sd * width / 2, z - 0.1),
                                   (xb + nx * sd * width / 2, yb + ny * sd * width / 2, z - 0.1), 0.15, 0.08))


def line(grp, label_, pts, r, col):
    return add(grp, label_, polyline(pts, r), col, 0, "Shaded")


# ----- equipment ------------------------------------------------------------------------
def impeller(cx, cy, z, dia, nb=3, pitch=28):
    L = dia / 2.0
    w = max(0.15, dia * 0.12)
    out = [cyl(max(0.1, dia * 0.05), 0.35, (cx, cy, z - 0.175))]
    for k in range(nb):
        b = Part.makeBox(L * M, w * M, 0.03 * M, V(0, -w * M / 2, -0.015 * M))
        b.rotate(V(0, 0, 0), V(1, 0, 0), pitch)
        b.rotate(V(0, 0, 0), V(0, 0, 1), k * 360.0 / nb + 15)
        b.translate(P(cx, cy, z))
        out.append(b)
    return out


def agitated_tank(grp, bag, tag, desc, cx, cy, base, D, H, shell_col, liquid_col=None, deck=None,
                  covered=False, own_access=False, n_imp=2, baffles=True, baffle_off=45, area="", service="",
                  liquid_transp=35, size_note=None):
    r = D / 2.0
    t = 0.08 if D > 5 else 0.05
    top = base + H
    lvl = top - min(0.6, 0.12 * H)
    if base > 0.05:
        bag.put("conc", cyl(r + 0.35, base, (cx, cy, 0)))
    if covered:
        shell = cyl(r, H, (cx, cy, base)).cut(cyl(r - t, H - 2 * t, (cx, cy, base + t)))
        roof_h = max(0.25, 0.08 * D)
        roof = cone(r + 0.05, 0.3, roof_h, (cx, cy, top))
        add(grp, "%s %s" % (tag, desc), [shell, roof], shell_col)
        drive_z = top + roof_h
        if own_access:
            ladder(bag, cx - r - 0.45, cy, 0.0, top, 180)
            platform(bag, cx - r - 0.9, cy - 0.8, cx - r + 0.6, cy + 0.8, top + 0.1,
                     rails="NSW", cols=[(cx - r - 0.8, cy - 0.7), (cx - r - 0.8, cy + 0.7)])
    else:
        shell = cyl(r, H, (cx, cy, base)).cut(cyl(r - t, H, (cx, cy, base + t)))
        add(grp, "%s %s" % (tag, desc), shell, shell_col)
        if liquid_col:
            add(grp, "%s slurry level" % tag, cyl(r - t - 0.01, 0.04, (cx, cy, lvl)), liquid_col, liquid_transp, "Shaded")
        if deck is None:
            deck = top + 0.45
        drive_z = deck
        span = r + 0.35
        gap = (deck - 0.35) - top
        for off in (-0.55, 0.55):
            bag.put("steel", ibeam((cx - span, cy + off, deck - 0.2), (cx + span, cy + off, deck - 0.2), 0.3, 0.15))
            if gap > 0.05:
                xx = math.sqrt(max(r * r - off * off, 0)) * 0.995
                for sgn in (-1, 1):
                    bag.put("steel", ibeam((cx + sgn * xx, cy + off, top), (cx + sgn * xx, cy + off, deck - 0.35), 0.2, 0.2))
        if own_access:
            x0, x1 = cx - r - 1.1, cx + r + 0.3
            platform(bag, x0, cy - 0.8, x1, cy + 0.8, deck, rails="NSE",
                     segs=[(x0, cy - 0.8, x0, cy - 0.35), (x0, cy + 0.35, x0, cy + 0.8)],
                     cols=[(x0 + 0.1, cy - 0.7), (x0 + 0.1, cy + 0.7)])
            ladder(bag, x0 + 0.35, cy, 0.0, deck, 180)
        # agitator internals
        z_low = base + max(0.5, 0.33 * min(D, H))
        parts = [rod((cx, cy, z_low - 0.2), (cx, cy, deck), 0.06 + 0.008 * D)]
        parts += impeller(cx, cy, z_low, 0.38 * D)
        if n_imp >= 2:
            z_up = z_low + 0.45 * H
            if z_up < lvl - 0.8:
                parts += impeller(cx, cy, z_up, 0.34 * D)
        add(grp, "%s agitator shaft & impellers" % tag, parts, C.shaft, 0, "Shaded")
        if baffles:
            bw = 0.08 * D
            bp = []
            for k in range(4):
                a = math.radians(baffle_off + 90 * k)
                rr = r - t - 0.05 - bw / 2
                bp.append(obox(bw, 0.03, lvl - base - 0.3, (cx + rr * math.cos(a), cy + rr * math.sin(a), base + 0.3), math.degrees(a)))
            add(grp, "%s baffles" % tag, bp, C.shaft, 0, "Shaded")
    gs = 0.55 + 0.045 * D
    add(grp, "%s agitator gearbox" % tag, [cbox(gs, gs, 0.7 * gs, (cx, cy, drive_z)), cyl(gs * 0.45, 0.15, (cx, cy, drive_z + 0.7 * gs))], C.gearbox)
    rm = 0.2 + 0.018 * D
    lm = 0.7 + 0.05 * D
    add(grp, "%s agitator motor" % tag, [cyl(rm, lm, (cx, cy, drive_z + 0.7 * gs + 0.15)),
                                          cyl(rm * 0.92, 0.18, (cx, cy, drive_z + 0.7 * gs + 0.15 + lm))], C.motor)
    equip(tag, desc, area, size_note or ("D%.1f x H%.1f m" % (D, H)), service)
    return top, drive_z


def thickener(grp, bag, tag, desc, cx, cy, D, wall_h, base, shell_col, liquid_col, bridge="N", covered=False,
              area="", service=""):
    r = D / 2.0
    t = 0.08
    drop = (r - 0.9) * math.tan(math.radians(9))
    apex = base - drop
    top = base + wall_h
    shell = ring(r - t, r, wall_h, (cx, cy, base))
    floor = cone(r, 0.9, drop, (cx, cy, base), (0, 0, -1))
    uf = cyl(0.25, 0.5, (cx, cy, apex - 0.5))
    lw, ld = 0.7 if D > 10 else 0.5, 0.55
    launder = ring(r, r + lw, ld, (cx, cy, top - ld)).cut(ring(r + 0.06, r + lw - 0.06, ld, (cx, cy, top - ld + 0.06)))
    vessel = [shell, floor, uf, launder]
    if covered:
        roof_h = 0.09 * D
        vessel.append(cone(r + 0.05, 0.5, roof_h, (cx, cy, top)))
        drive_z = top + roof_h
    add(grp, "%s %s" % (tag, desc), vessel, shell_col)
    if not covered:
        add(grp, "%s clarified solution" % tag, cyl(r - t - 0.01, 0.04, (cx, cy, top - 0.2)), liquid_col, 40, "Shaded")
    # supports: concrete columns under the cone floor
    rings_ = [(r - 0.45, max(8, int(2 * math.pi * (r - 0.45) / 4.0)))]
    if r > 5:
        rings_.append((0.5 * r, 6))
    cols = []
    for rho, n in rings_:
        zf = base - drop * (r - rho) / (r - 0.9)
        for k in range(n):
            a = 2 * math.pi * k / n + 0.2
            cols.append(cyl(0.28 if D > 10 else 0.2, zf, (cx + rho * math.cos(a), cy + rho * math.sin(a), 0)))
    bag.put("conc", cols)
    # rake mechanism
    fw = max(0.7, 0.09 * D)
    mech = [rod((cx, cy, apex + 0.3), (cx, cy, top + 0.8), 0.14 + 0.01 * D)]
    for a in (0, 180):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        if bridge in ("E", "W"):
            ca, sa = -sa, ca
        mech.append(ibeam((cx, cy, apex + 0.6), (cx + ca * (r - 0.4), cy + sa * (r - 0.4), base + 0.35), 0.35, 0.22))
        for k in range(1, 6):
            f = k / 6.0
            px, py = cx + ca * (r - 0.4) * f, cy + sa * (r - 0.4) * f
            pz = apex + 0.6 + (base + 0.35 - apex - 0.6) * f - 0.3
            mech.append(obox(0.6, 0.05, 0.3, (px, py, pz), a + 45))
    if not covered:
        mech.append(ring(fw - 0.05, fw, 2.0, (cx, cy, top - 1.7)))
    add(grp, "%s rake mechanism & feedwell" % tag, mech, C.shaft, 0, "Shaded")
    if covered:
        add(grp, "%s rake drive" % tag, [cbox(1.4, 1.4, 0.8, (cx, cy, drive_z)), cyl(0.25, 0.7, (cx + 0.5, cy, drive_z + 0.8))], C.gearbox)
    else:
        deck = top + 0.8
        L = r + lw + 0.4
        if bridge == "N":
            platform(bag, cx - 0.8, cy + 1.6, cx + 0.8, cy + L, deck, rails="EW")
        elif bridge == "S":
            platform(bag, cx - 0.8, cy - L, cx + 0.8, cy - 1.6, deck, rails="EW")
        elif bridge == "E":
            platform(bag, cx + 1.6, cy - 0.8, cx + L, cy + 0.8, deck, rails="NS")
        else:
            platform(bag, cx - L, cy - 0.8, cx - 1.6, cy + 0.8, deck, rails="NS")
        platform(bag, cx - 1.6, cy - 1.6, cx + 1.6, cy + 1.6, deck, rails="")
        rs = []
        for e in ("N", "S", "E", "W"):
            if e == bridge:
                continue
            if e == "N":
                rs.append(((cx - 1.6, cy + 1.6), (cx + 1.6, cy + 1.6)))
            if e == "S":
                rs.append(((cx - 1.6, cy - 1.6), (cx + 1.6, cy - 1.6)))
            if e == "E":
                rs.append(((cx + 1.6, cy - 1.6), (cx + 1.6, cy + 1.6)))
            if e == "W":
                rs.append(((cx - 1.6, cy - 1.6), (cx - 1.6, cy + 1.6)))
        for a_, b_ in rs:
            bag.put("rail", rail((a_[0], a_[1], deck), (b_[0], b_[1], deck)))
        add(grp, "%s rake drive" % tag, [cbox(1.8, 1.8, 0.9, (cx, cy, deck)), cyl(0.22, 0.8, (cx + 0.6, cy + 0.6, deck + 0.9)),
                                          cyl(0.22, 0.8, (cx - 0.6, cy - 0.6, deck + 0.9))], C.gearbox)
    equip(tag, desc, area, "D%.0f m x %.1f m sidewall" % (D, wall_h), service)
    return top


def flot_cell(grp, bag, tag, desc, cx, cy, base, D, H, deck, shell_col, area="", conc_side=1, size_note=""):
    r = D / 2.0
    t = 0.05
    top = base + H
    shell = cyl(r, H, (cx, cy, base)).cut(cyl(r - t, H, (cx, cy, base + t)))
    lw, ld = 0.42, 0.45
    launder = ring(r, r + lw, ld, (cx, cy, top - ld)).cut(ring(r + 0.04, r + lw - 0.04, ld, (cx, cy, top - ld + 0.04)))
    yn = cy + conc_side * (r + lw / 2)
    yc2 = cy + conc_side * (r + lw + 0.63)
    nozzle = polyline([(cx, yn, top - ld + 0.02), (cx, yn, 2.5), (cx, yc2, 2.05)], 0.1)
    if base > 0.05:
        bag.put("conc", cyl(r + 0.3, base, (cx, cy, 0)))
    add(grp, "%s %s" % (tag, desc), [shell, launder, nozzle], shell_col)
    add(grp, "%s froth" % tag, cyl(r - t - 0.01, 0.04, (cx, cy, top - 0.08)), C.froth, 0, "Shaded")
    mech = [rod((cx, cy, base + 0.25 * D), (cx, cy, deck), 0.16),
            cyl(0.16 * D, 0.2 * D, (cx, cy, base + 0.1 * D)),
            ring(0.21 * D, 0.26 * D, 0.24 * D, (cx, cy, base + 0.08 * D)),
            cone(0.5 * r, 0.22 * r, 0.6, (cx, cy, top - 0.65)).cut(cone(0.5 * r - 0.04, 0.22 * r - 0.04, 0.6, (cx, cy, top - 0.65)))]
    add(grp, "%s mechanism (rotor/stator/crowder)" % tag, mech, C.shaft, 0, "Shaded")
    for off in (-0.55, 0.55):
        if deck - 0.35 - top > 0.05:
            xx = math.sqrt(max(r * r - off * off, 0)) * 0.99
            for sgn in (-1, 1):
                bag.put("steel", ibeam((cx + sgn * xx, cy + off, top), (cx + sgn * xx, cy + off, deck - 0.35), 0.16, 0.16))
    add(grp, "%s drive" % tag, [cbox(0.9, 0.9, 0.25, (cx, cy, deck)), cyl(0.26, 0.9, (cx + 0.15, cy - 0.15, deck + 0.25)),
                                 cbox(0.25, 0.7, 0.6, (cx - 0.25, cy, deck + 0.25))], C.motor)
    equip(tag, desc, area, size_note or ("D%.1f x H%.1f m tank cell" % (D, H)), "Cu flotation")
    return top


def hpump(grp, bag, tag, desc, x, y, ang, s=1.0, area="", service=""):
    zc = 0.4 + 0.45 * s
    bag.put("conc", place([cbox(2.3 * s, 0.95 * s, 0.3, (0.45 * s, 0, -0.05))], x, y, 0, ang))
    pump = [cbox(2.1 * s, 0.75 * s, 0.15, (0.45 * s, 0, 0.25)),
            cyl(0.42 * s, 0.32 * s, (-0.32 * s, 0, zc), (1, 0, 0)),
            cyl(0.14 * s, 0.55 * s, (-0.32 * s, 0, zc), (-1, 0, 0)),
            cyl(0.11 * s, 0.55 * s, (-0.16 * s, 0, zc + 0.3 * s)),
            cyl(0.16 * s, 0.55 * s, (0, 0, zc), (1, 0, 0)),
            cbox(0.35 * s, 0.5 * s, zc - 0.4, (0.25 * s, 0, 0.4)),
            cbox(0.3 * s, 0.4 * s, 0.4 * s, (0.7 * s, 0, zc - 0.2 * s))]
    motor = [cyl(0.3 * s, 0.75 * s, (0.85 * s, 0, zc), (1, 0, 0)),
             cyl(0.27 * s, 0.15 * s, (1.6 * s, 0, zc), (1, 0, 0)),
             cbox(0.6 * s, 0.55 * s, max(0.05, zc - 0.3 * s - 0.4), (1.22 * s, 0, 0.4))]
    add(grp, "%s %s" % (tag, desc), place(pump, x, y, 0, ang), C.pump)
    add(grp, "%s motor" % tag, place(motor, x, y, 0, ang), C.motor)
    equip(tag, desc, area, "centrifugal slurry pump", service)
    return lpt(-0.16 * s, 0, zc + 0.85 * s, x, y, 0, ang)


def vpump(grp, bag, tag, desc, x, y, z, depth, out_dir, area=""):
    parts = [cyl(0.3, 0.25, (x, y, z)), rod((x, y, z), (x, y, z - depth), 0.11), cyl(0.33, 0.4, (x, y, z - depth - 0.4))]
    add(grp, "%s %s" % (tag, desc), parts, C.pump)
    add(grp, "%s motor" % tag, [cyl(0.24, 0.75, (x, y, z + 0.25)), cyl(0.22, 0.15, (x, y, z + 1.0))], C.motor)
    bag.put("steel", [cbox(0.9, 0.9, 0.06, (x, y, z - 0.06))])
    equip(tag, desc, area, "vertical recessed-impeller pump", "carbon transfer")
    return (x + out_dir[0] * 0.45, y + out_dir[1] * 0.45, z + 0.15)


def vib_screen(grp, bag, tag, desc, x, y, z, L, W, incline, ang, area="", service="", col=C.screen):
    """feed end at (x,y,z) (top of support), discharge along local +x"""
    parts = [cbox(L, W, 0.12, (L / 2, 0, 0.0)),
             cbox(L, 0.06, 0.8, (L / 2, W / 2, -0.2)), cbox(L, 0.06, 0.8, (L / 2, -W / 2, -0.2)),
             cbox(0.06, W, 0.9, (0.03, 0, -0.2)),
             cyl(0.18, W + 0.3, (L * 0.45, -W / 2 - 0.15, 0.75), (0, 1, 0))]
    deckpart = [cbox(L - 0.1, W - 0.12, 0.02, (L / 2, 0, 0.13))]
    for s in parts + deckpart:
        s.rotate(V(0, 0, 0), V(0, 1, 0), incline)
    springs = [cyl(0.12, 0.35, (px, py, -0.65)) for px in (0.3, L - 0.3) for py in (-W / 2 - 0.1, W / 2 + 0.1)]
    mot = [cyl(0.2, 0.5, (L * 0.45, W / 2 + 0.35, 0.3), (0, 1, 0))]
    add(grp, "%s %s" % (tag, desc), place(parts, x, y, z + 0.7, ang), col)
    add(grp, "%s screen deck" % tag, place(deckpart, x, y, z + 0.7, ang), C.mesh, 0, "Shaded")
    add(grp, "%s springs & exciter motor" % tag, place(springs + mot, x, y, z + 0.7, ang), C.motor)
    equip(tag, desc, area, "%.1f m x %.1f m" % (W, L), service)


def column_vessel(grp, bag, tag, desc, cx, cy, z_bot, D, Hc, cone_h, col, legs=True, area="", service="", size=None):
    r = D / 2.0
    body = [cyl(r, Hc, (cx, cy, z_bot)), cone(r, 0.12, cone_h, (cx, cy, z_bot), (0, 0, -1)),
            cone(r, 0.15, max(0.3, 0.3 * D), (cx, cy, z_bot + Hc)), rod((cx, cy, z_bot - cone_h), (cx, cy, z_bot - cone_h - 0.4), 0.08)]
    for zz in (z_bot + Hc * 0.25, z_bot + Hc * 0.75):
        body.append(ring(r, r + 0.05, 0.08, (cx, cy, zz)))
    add(grp, "%s %s" % (tag, desc), body, col)
    if legs:
        lg = []
        for k in range(4):
            a = math.radians(45 + 90 * k)
            px, py = cx + (r + 0.08) * math.cos(a), cy + (r + 0.08) * math.sin(a)
            lg.append(ibeam((px, py, 0), (px, py, z_bot + 0.5), 0.16, 0.16))
            bag.put("conc", cbox(0.5, 0.5, 0.25, (px, py, -0.05)))
        bag.put("steel", lg)
    equip(tag, desc, area, size or ("D%.1f x %.1f m" % (D, Hc)), service)


def building(grp, bag, name, x0, y0, x1, y1, h, rise, wall_col, roof_col, wall_tr=0, roof_tr=0, open_side="", pitched=True):
    t = 0.15
    walls = []
    if "S" not in open_side:
        walls.append(box(x1 - x0, t, h, (x0, y0, 0)))
    if "N" not in open_side:
        walls.append(box(x1 - x0, t, h, (x0, y1 - t, 0)))
    if "W" not in open_side:
        walls.append(box(t, y1 - y0, h, (x0, y0, 0)))
    if "E" not in open_side:
        walls.append(box(t, y1 - y0, h, (x1 - t, y0, 0)))
    ym = (y0 + y1) / 2.0
    if pitched:
        for xx in (x0, x1 - t):
            if ("W" in open_side and xx == x0) or ("E" in open_side and xx != x0):
                continue
            tri = poly_face([(xx, y0, h), (xx, ym, h + rise), (xx, y1, h)]).extrude(V(t * M, 0, 0))
            walls.append(tri)
    add(grp, "%s - walls" % name, walls, wall_col, wall_tr, "Shaded" if wall_tr else None)
    ovh, th = 0.4, 0.12
    if pitched:
        s = rise / ((y1 - y0) / 2.0)
        ze = h - s * ovh
        prof = [(x0 - ovh, y0 - ovh, ze), (x0 - ovh, ym, h + rise), (x0 - ovh, y1 + ovh, ze),
                (x0 - ovh, y1 + ovh, ze + th), (x0 - ovh, ym, h + rise + th), (x0 - ovh, y0 - ovh, ze + th)]
        roof = poly_face(prof).extrude(V((x1 - x0 + 2 * ovh) * M, 0, 0))
    else:
        roof = box(x1 - x0 + 2 * ovh, y1 - y0 + 2 * ovh, th, (x0 - ovh, y0 - ovh, h))
    add(grp, "%s - roof" % name, roof, roof_col, roof_tr, "Shaded" if roof_tr else None)
    # portal frame columns
    cols = []
    nx_ = max(1, int(math.ceil((x1 - x0) / 6.0)))
    for i in range(nx_ + 1):
        xx = x0 + 0.15 + (x1 - x0 - 0.3) * i / nx_
        for yy in (y0 + 0.15, y1 - 0.15):
            cols.append(ibeam((xx, yy, 0), (xx, yy, h), 0.3, 0.2))
    bag.put("steel", cols)


def bund(bag, x0, y0, x1, y1, h=1.0, t=0.25, gaps=()):
    bag.put("conc", [box(x1 - x0, t, h, (x0, y0, 0)), box(x1 - x0, t, h, (x0, y1 - t, 0)),
                     box(t, y1 - y0, h, (x0, y0, 0)), box(t, y1 - y0, h, (x1 - t, y0, 0))])


# ======================================================================================
# SITE
# ======================================================================================
g_site = group("G000", "000 Site - ground, slabs, bunds, roads")
b_site = Bag()
add(g_site, "Ground", box(2200, 1070, 0.4, (-1000, -590, -0.56)), C.ground, 0, "Shaded")
SLAB_OBJ = {}
slabs = [("A leach-CIP bunded slab", -9, -20, 42, 24.5), ("B flotation & Cu concentrate slab", -50, 29, 47, 58),
         ("D elution-regeneration-gold room slab", 43, -18, 82, 14), ("E tails-SART-detox slab", -16, -47, 58, -21),
         ("F leach feed thickener-lime-MCC slab", -42, -14, -9, 24.9),
         ("G oxide Cu acid leach & CCD slab", -90, -23.5, -40.9, 25.0), ("H Cu SX-EW slab", -90, -58, -17, -23.5),
         ("I grinding / mill building slab", -60, 62.0, -10, 100), ("J coarse ore stockpile pad", -114, 64, -80, 98),
         ("K primary crusher slab", -106, 108, -84, 149)]
for nm, x0, y0, x1, y1 in slabs:
    SLAB_OBJ[nm[0]] = add(g_site, "Slab %s" % nm, box(x1 - x0, y1 - y0, 0.3, (x0, y0, -0.3)), C.concrete, 0, None)
add(g_site, "Haul road (ROM ramp to site road)", box(84.0, 10.0, 0.2, (0.0, 154.0, -0.32)), C.gravel, 0, "Shaded")
add(g_site, "Roads", [box(218, 3.5, 0.18, (-123, 25, -0.3)), box(4, 242, 0.18, (84, -67, -0.3)), box(183, 3.5, 0.18, (-99, -63.5, -0.3)),
                      box(199, 3.2, 0.18, (-115, 58.6, -0.3))],
    C.road, 0, "Shaded")
bund(b_site, -9, -20, 42, 24.5, 1.0)
bund(b_site, 26.5, 9.0, 40.5, 23.0, 0.9)
bund(b_site, -16, -47, 58, -21, 0.8)
bund(b_site, -90, -23.5, -40.9, 25.0, 1.0)
bund(b_site, -89, -57.5, -51.5, -24.2, 0.9)
b_site.flush(g_site, "Site")

# ======================================================================================
# 200 / 210  COPPER FLOTATION & CONCENTRATE
# ======================================================================================
# ======================================================================================
# 150 / 160  COARSE ORE STOCKPILE & SABC GRINDING (SAG mill + pebble crusher + ball mill + cyclones)
# ======================================================================================
def cyl_x(r, x0, x1, y, z):
    return Part.makeCylinder(r * M, (x1 - x0) * M, P(x0, y, z), V(1, 0, 0))


def cone_x(r0, r1, x0, x1, y, z):
    return Part.makeCone(r0 * M, r1 * M, (x1 - x0) * M, P(x0, y, z), V(1, 0, 0))


def conveyor(grp, bag, tag, desc, p0, p1, W=1.0, area="", service="", walk=1, drive=True, listed=True):
    a, b = P(*p0), P(*p1)
    d = b - a
    L = d.Length
    u = V(d)
    u.normalize()
    n = V(-u.y, u.x, 0)
    n.normalize()
    w = u.cross(n)
    rot = App.Placement(App.Matrix(u.x, n.x, w.x, 0, u.y, n.y, w.y, 0, u.z, n.z, w.z, 0, 0, 0, 0, 1)).Rotation
    pl = App.Placement(a, rot)
    Wm = W * M
    belt = [Part.makeBox(L, Wm, 0.03 * M, V(0, -Wm / 2, 0.55 * M))]
    frame = [Part.makeBox(L, 0.1 * M, 0.3 * M, V(0, sd * (Wm / 2 + 0.15 * M) - 0.05 * M, 0.2 * M)) for sd in (-1, 1)]
    idl = []
    k = 0.75 * M
    while k < L - 0.3 * M:
        idl.append(Part.makeCylinder(0.065 * M, Wm + 0.2 * M, V(k, -(Wm + 0.2 * M) / 2, 0.475 * M), V(0, 1, 0)))
        k += 1.5 * M
    pul = [Part.makeCylinder(0.3 * M, Wm + 0.1 * M, V(xx, -(Wm + 0.1 * M) / 2, 0.28 * M), V(0, 1, 0)) for xx in (0.0, L)]
    yw0, yw1 = walk * (Wm / 2 + 0.3 * M), walk * (Wm / 2 + 1.1 * M)
    deck = [Part.makeBox(L, 0.8 * M, 0.04 * M, V(0, min(yw0, yw1), 0.15 * M))]
    rails = []
    k = 0.0
    while k <= L:
        rails.append(Part.makeCylinder(0.024 * M, 1.0 * M, V(k, yw1, 0.19 * M), V(0, 0, 1)))
        k += 1.8 * M
    rails += [Part.makeCylinder(0.026 * M, L, V(0, yw1, 1.19 * M), V(1, 0, 0)), Part.makeCylinder(0.02 * M, L, V(0, yw1, 0.69 * M), V(1, 0, 0))]

    def placed(lst):
        c = Part.makeCompound(lst)
        c.Placement = pl
        return c

    add(grp, "%s %s - belt" % (tag, desc), placed(belt), C.belt, 0, "Shaded")
    add(grp, "%s %s - idlers & pulleys" % (tag, desc), placed(idl + pul), C.shaft, 0, "Shaded")
    bag.put("steel", placed(frame))
    bag.put("deck", placed(deck))
    bag.put("rail", placed(rails))
    Lm = L / M
    st = 3.0
    while st < Lm - 1.0:
        px, py, pz = p0[0] + u.x * st, p0[1] + u.y * st, p0[2] + u.z * st
        if pz > 1.2:
            for sd in (-1, 1):
                cx_, cy_ = px + n.x * sd * (W / 2 + 0.2), py + n.y * sd * (W / 2 + 0.2)
                bag.put("steel", ibeam((cx_, cy_, 0), (cx_, cy_, pz + 0.15), 0.2, 0.2))
                bag.put("conc", cbox(0.6, 0.6, 0.3, (cx_, cy_, -0.1)))
            bag.put("steel", ibeam((px - n.x * (W / 2 + 0.3), py - n.y * (W / 2 + 0.3), pz + 0.1),
                                   (px + n.x * (W / 2 + 0.3), py + n.y * (W / 2 + 0.3), pz + 0.1), 0.15, 0.1))
        st += 6.0
    if drive:
        sd = -walk
        dx, dy, dz = p1[0] + n.x * sd * (W / 2 + 0.75), p1[1] + n.y * sd * (W / 2 + 0.75), p1[2] - 0.2
        add(grp, "%s drive" % tag, [cbox(0.8, 0.8, 0.7, (dx, dy, dz)),
                                    Part.makeCylinder(0.28 * M, 0.9 * M, P(dx + n.x * sd * 0.4, dy + n.y * sd * 0.4, dz + 0.35), V(n.x * sd, n.y * sd, 0))],
            C.motor)
    if listed:
        equip(tag, desc, area, "%d mm belt, %.0f m, %.0f deg" % (W * 1000 + 50, Lm, math.degrees(math.asin(max(-1, min(1, u.z))))), service)


def tumbling_mill(grp, bag, tag, desc, y, cz, x0, R, egl, head, tr_r, tr_len, trom_r, trom_len, side, mr, mlen, size, service):
    """horizontal mill along +x, x0 = feed trunnion inlet; side = +1 drive on +y side, -1 on -y side"""
    xa = x0 + tr_len
    xb = xa + head
    xc = xb + egl
    xd = xc + head
    xe = xd + tr_len
    xf = xe + trom_len
    shell = [cyl_x(tr_r, x0, xa, y, cz), cone_x(tr_r + 0.1, R, xa, xb, y, cz), cyl_x(R, xb, xc, y, cz), cone_x(R, tr_r + 0.1, xc, xd, y, cz),
             cyl_x(tr_r, xd, xe, y, cz), cyl_x(R + 0.12, xb - 0.05, xb + 0.15, y, cz), cyl_x(R + 0.12, xc - 0.15, xc + 0.05, y, cz)]
    for k in range(3):
        shell.append(cbox(0.7, 0.5, 0.25, (xb + egl * (k + 1) / 4.0, y, cz + R - 0.05)))
    add(grp, "%s %s" % (tag, desc), shell, C.mill)
    add(grp, "%s discharge trommel" % tag, cyl_x(trom_r, xe, xf, y, cz).cut(cyl_x(trom_r - 0.06, xe, xf, y, cz)), C.mesh, 0, "Shaded")
    gx = xc - 0.35
    gear = cyl_x(R + 0.5, gx, gx + 0.3, y, cz).cut(cyl_x(R + 0.02, gx, gx + 0.3, y, cz))
    pr = 0.42 if R > 2.5 else 0.35
    pd = R + 0.5 + pr
    py, pz = y + side * pd * math.cos(math.radians(15)), cz - pd * math.sin(math.radians(15))
    yd = y + side * (R + 1.6)
    gb_x = gx - 3.0
    m_x1 = gx - 4.2
    parts_g = [gear, cyl_x(pr, gx - 0.1, gx + 0.4, py, pz), rod((gx - 0.1, py, pz), (gb_x + 1.0, yd, pz), 0.18),
               rod((gb_x - 1.0, yd, pz), (m_x1, yd, pz), 0.16)]
    add(grp, "%s girth gear, pinion & shafts" % tag, parts_g, C.gear)
    add(grp, "%s gearbox" % tag, cbox(2.0, 1.8, 1.8, (gb_x, yd, pz - 0.9)), C.gearbox)
    add(grp, "%s mill motor" % tag, [cyl_x(mr, m_x1 - mlen, m_x1, yd, pz), cyl_x(mr * 0.9, m_x1 - mlen - 0.3, m_x1 - mlen, yd, pz)], C.motor)
    bag.put("conc", box((gx + 0.6) - (m_x1 - mlen - 0.6), 2.8, max(0.3, pz - max(mr, 0.9)),
                        (m_x1 - mlen - 0.6, yd - 1.4, 0)))
    for bx in ((x0 + xa) / 2.0, (xd + xe) / 2.0):
        add(grp, "%s trunnion bearing" % tag, cbox(1.1, 2 * tr_r + 1.0, tr_r + 0.75, (bx, y, cz - tr_r - 0.45)), C.gearbox)
        bag.put("conc", cbox(1.6, 2 * tr_r + 3.0, cz - tr_r - 0.45, (bx, y, 0)))
    equip(tag, desc, "160 Grinding", size, service)
    return dict(xa=xa, xb=xb, xc=xc, xd=xd, xe=xe, xf=xf)


# ======================================================================================
# 100 PRIMARY CRUSHING (ROM pad, ROM bin, vibrating grizzly feeder, jaw crusher)
# ======================================================================================
g100 = group("G100", "100 Primary crushing (ROM bin, grizzly feeder, jaw crusher)")
b100 = Bag()
A100 = "100 Primary crushing"
PAD = 9.0                                   # ROM pad / tipping level
CX0 = -97.0                                 # crushing line centre (x)
# ROM pad, MSE retaining wall and truck ramp
add(g100, "100-PD-001 ROM pad (engineered fill)", box(50.0, 21.0, PAD + 0.3, (-122.0, 149.4, -0.3)), C.earth, 0, "Shaded")
ramp = poly_face([(-72.0, 152.0, PAD), (0.0, 152.0, 0.0), (0.0, 152.0, -0.3), (-72.0, 152.0, -0.3)]).extrude(V(0, 14.0 * M, 0))
add(g100, "100-PD-002 Haul truck ramp (12.5%)", ramp, C.earth, 0, "Shaded")
wall = box(50.0, 0.4, PAD + 0.8, (-122.0, 149.0, 0.0)).cut(box(7.0, 0.6, 1.0, (CX0 - 3.5, 148.9, PAD)))
add(g100, "100-WL-001 MSE retaining wall (tipping face)", [wall, box(7.0, 0.6, 0.6, (CX0 - 3.5, 150.0, PAD))], C.concrete)
equip("100-WL-001", "Reinforced-earth (MSE) tipping wall + ROM pad", A100, "50 m face, +9 m, 12.5% ramp", "direct tipping by haul trucks")
# ROM bin with static grizzly
outer = Part.makeLoft([Part.makePolygon([P(CX0 - 3.5, 142.6, PAD), P(CX0 + 3.5, 142.6, PAD), P(CX0 + 3.5, 149.0, PAD), P(CX0 - 3.5, 149.0, PAD),
                                         P(CX0 - 3.5, 142.6, PAD)]),
                       Part.makePolygon([P(CX0 - 0.9, 144.7, 6.3), P(CX0 + 0.9, 144.7, 6.3), P(CX0 + 0.9, 146.9, 6.3), P(CX0 - 0.9, 146.9, 6.3),
                                         P(CX0 - 0.9, 144.7, 6.3)])], True)
inner = Part.makeLoft([Part.makePolygon([P(CX0 - 3.2, 142.9, PAD + 0.01), P(CX0 + 3.2, 142.9, PAD + 0.01), P(CX0 + 3.2, 148.7, PAD + 0.01),
                                         P(CX0 - 3.2, 148.7, PAD + 0.01), P(CX0 - 3.2, 142.9, PAD + 0.01)]),
                       Part.makePolygon([P(CX0 - 0.7, 144.9, 6.31), P(CX0 + 0.7, 144.9, 6.31), P(CX0 + 0.7, 146.7, 6.31), P(CX0 - 0.7, 146.7, 6.31),
                                         P(CX0 - 0.7, 144.9, 6.31)])], True)
add(g100, "100-BN-001 ROM bin (wear-lined)", outer.cut(inner), C.steel)
add(g100, "100-BN-001 ROM in bin", cbox(5.0, 4.4, 0.05, (CX0, 145.8, 7.8)), C.ore, 0, "Shaded")
add(g100, "100-GZ-001 Static grizzly (scalping bars)", [cbox(0.14, 6.4, 0.25, (CX0 - 3.0 + 0.6 * i, 145.8, PAD)) for i in range(11)], C.gear)
equip("100-BN-001", "ROM bin", A100, "~100 t live, 7.0 x 6.4 m top", "truck dump pocket")
equip("100-GZ-001", "Static grizzly over ROM bin", A100, "600 mm aperture", "scalp oversize for rock breaker")
# concrete dump-pocket side walls and crusher support walls / deck
b100.put("conc", [box(0.6, 9.0, PAD, (CX0 - 4.6, 140.0, 0)), box(0.6, 9.0, PAD, (CX0 + 4.0, 140.0, 0)),
                  box(1.0, 7.0, 2.0, (CX0 - 3.0, 134.5, 0)), box(1.0, 7.0, 2.0, (CX0 + 2.0, 134.5, 0)),
                  box(7.0, 7.0, 0.2, (CX0 - 3.5, 134.5, 2.0)).cut(box(3.2, 3.0, 0.4, (CX0 - 1.6, 136.5, 1.9)))])
# vibrating grizzly feeder (feed end north, discharging south into the crusher)
vib_screen(g100, b100, "100-FE-001", "Vibrating grizzly feeder", CX0, 146.0, 5.25, 6.2, 1.5, 5.0, -90, A100, "feed crusher, bypass -125 mm fines",
           col=C.screen)
b100.put("steel", [ibeam((x_, y_, 0), (x_, y_, 5.1), 0.25, 0.25) for x_ in (CX0 - 1.4, CX0 + 1.4) for y_ in (140.6, 146.2)])
add(g100, "100-FE-001 grizzly undersize bypass chute", hopper(CX0, 142.2, 5.0, 1.5, 2.0, 1.5, 0.9, 1.0), C.steel)
# jaw crusher
JY = 138.0
jaw = [cbox(3.2, 3.4, 2.8, (CX0, JY, 2.2)), cbox(2.4, 0.6, 1.0, (CX0, JY + 1.4, 5.0)), hopper(CX0, JY + 1.3, 5.6, 2.6, 1.6, 5.0, 1.6, 0.8),
       cbox(3.6, 0.8, 0.6, (CX0, JY - 1.7, 2.2))]
add(g100, "100-CR-001 Primary jaw crusher", jaw, C.jaw)
fly = [cyl_x(1.05, CX0 - 2.05, CX0 - 1.7, JY + 0.6, 4.3), cyl_x(1.05, CX0 + 1.7, CX0 + 2.05, JY + 0.6, 4.3), cyl_x(0.3, CX0 - 1.7, CX0 + 1.7, JY + 0.6, 4.3)]
add(g100, "100-CR-001 flywheels & eccentric shaft", fly, C.gear)
add(g100, "100-CR-001 drive motor & V-belt guard", [cbox(1.4, 1.2, 1.0, (CX0 + 4.2, JY + 0.6, 2.2)), cyl_x(0.45, CX0 + 3.5, CX0 + 4.9, JY + 0.6, 3.2),
                                                    obox(2.2, 0.35, 0.5, (CX0 + 2.9, JY + 0.6, 3.5), 0)], C.motor)
add(g100, "100-CR-001 discharge chute", hopper(CX0, JY, 2.2, 2.6, 2.6, 1.55, 1.0, 1.6), C.steel)
equip("100-CR-001", "Primary jaw crusher (single toggle)", A100, "1,100 x 1,400 mm, 160 kW, CSS 150 mm", "~220 t/h at 65% utilisation")
label(["100-CR-001", "Jaw crusher"], (CX0, JY, 8.0))
# access platforms + stair at crusher level
platform(b100, CX0 - 5.8, 133.0, CX0 - 2.2, 140.0, 5.2, rails="SW", cols=[(CX0 - 5.7, 133.1), (CX0 - 2.3, 133.1)])
platform(b100, CX0 + 2.4, 133.0, CX0 + 5.8, 140.0, 5.2, rails="SE", cols=[(CX0 + 2.5, 133.1), (CX0 + 5.7, 133.1)])
platform(b100, CX0 - 2.2, 133.0, CX0 + 2.4, 135.6, 5.2, rails="S", cols=[])
stair(b100, (CX0 - 5.3, 126.0, 0.0), (CX0 - 5.3, 133.0, 5.2), 1.0)
# crusher building (open sided) + monorail hoist
cb = []
for xx in (CX0 - 6.4, CX0 + 6.4):
    for yy in (132.1, 140.5, 148.8):
        cb.append(ibeam((xx, yy, 0), (xx, yy, 14.5), 0.35, 0.3))
    cb.append(ibeam((xx, 132.1, 14.3), (xx, 148.8, 14.3), 0.35, 0.2))
for yy in (132.1, 140.5, 148.8):
    cb.append(ibeam((CX0 - 6.4, yy, 14.3), (CX0 + 6.4, yy, 14.3), 0.35, 0.2))
cb.append(ibeam((CX0, 132.4, 13.6), (CX0, 148.5, 13.6), 0.4, 0.2))
b100.put("steel", cb)
add(g100, "100-BD-001 Crusher building roof", box(13.6, 17.5, 0.12, (CX0 - 6.8, 131.7, 14.5)), C.roof, 55, "Shaded")
add(g100, "100-HO-001 Crusher maintenance hoist", cbox(1.2, 1.6, 1.0, (CX0, 137.0, 12.4)), C.crane)
equip("100-BD-001", "Crusher building (open sided)", A100, "13 x 17 m, 14.5 m", "")
equip("100-HO-001", "Crusher monorail hoist", A100, "25 t", "jaw / VGF maintenance")
# rock breaker + operator cabin on the ROM pad
rk = [cyl(0.7, 1.6, (CX0 + 5.5, 151.2, PAD)), rod((CX0 + 5.5, 151.2, PAD + 1.6), (CX0 + 3.0, 147.8, PAD + 3.6), 0.22),
      rod((CX0 + 3.0, 147.8, PAD + 3.6), (CX0 + 1.0, 145.8, PAD + 1.4), 0.17), rod((CX0 + 1.0, 145.8, PAD + 1.4), (CX0 + 1.0, 145.8, PAD - 0.2), 0.25)]
add(g100, "100-RK-001 Pedestal rock breaker", rk, C.breaker)
equip("100-RK-001", "Pedestal rock breaker", A100, "boom reach ~8 m, 1,500 kg hammer", "break oversize on static grizzly")
add(g100, "100-CB-001 Crusher operator cabin", [cbox(2.6, 2.6, 2.7, (CX0 + 9.5, 151.6, PAD)), cbox(2.0, 0.05, 1.0, (CX0 + 9.5, 150.28, PAD + 1.3))],
    C.mcc)
label("100-RK-001 Rock breaker", (CX0 + 5.5, 151.2, PAD + 5.0))
# haul truck tipping (illustrative 90 t class)
TX, TY = CX0, 156.4
tk, tyres = [], []
tk += [cbox(4.4, 9.0, 1.0, (0, 0, 1.5)), cbox(1.8, 2.2, 1.9, (-1.4, 3.6, 2.5)), cbox(5.6, 1.0, 1.4, (0, 4.6, 1.2))]
for (wx, wy) in ((-2.45, 3.2), (2.45, 3.2), (-1.85, -2.4), (-2.75, -2.4), (1.85, -2.4), (2.75, -2.4)):
    tyres.append(Part.makeCylinder(1.35 * M, 0.85 * M, V((wx - 0.425) * M, wy * M, 1.35 * M), V(1, 0, 0)))
dump = box(5.6, 7.6, 2.3, (-2.8, 0, 0)).cut(box(5.2, 7.2, 2.3, (-2.6, 0.2, 0.2)))
canopy = box(5.6, 2.2, 0.2, (-2.8, 7.6, 2.1))
for sh in (dump, canopy):
    sh.rotate(V(0, 0, 0), V(1, 0, 0), 40)
    sh.translate(P(0, -4.4, 2.7))
tk += [dump, canopy]
add(g100, "Haul truck tipping into ROM bin (90 t class, illustrative)", place(tk, TX, TY, PAD, 0), C.truck)
add(g100, "Haul truck tyres", place(tyres, TX, TY, PAD, 0), C.tyre, 0, "Shaded")
# crusher discharge conveyor, tramp magnet, metal detector
conveyor(g100, b100, "100-CV-001", "Crusher discharge (sacrificial) conveyor", (CX0, 143.5, 0.0), (CX0, 123.2, 3.0), 1.2, A100,
         "jaw + grizzly U/S to stockpile conveyor", walk=1)
mag_y = 118.0
zb = 1.6 + (121.5 - mag_y) * 10.6 / 39.7
add(g100, "100-MG-001 Self-cleaning tramp magnet", cbox(1.4, 1.8, 0.7, (CX0, mag_y, zb + 1.15)), (0.35, 0.36, 0.40))
b100.put("steel", [ibeam((CX0 - 2.0, mag_y, 0), (CX0 - 2.0, mag_y, zb + 2.2), 0.2, 0.2), ibeam((CX0 + 2.0, mag_y, 0), (CX0 + 2.0, mag_y, zb + 2.2), 0.2, 0.2),
                   ibeam((CX0 - 2.1, mag_y, zb + 2.0), (CX0 + 2.1, mag_y, zb + 2.0), 0.2, 0.12)])
md_y = 114.0
zm = 1.6 + (121.5 - md_y) * 10.6 / 39.7
add(g100, "100-MD-001 Metal detector", box(1.6, 0.35, 1.7, (CX0 - 0.8, md_y - 0.175, zm - 0.3)).cut(box(1.3, 0.6, 1.0, (CX0 - 0.65, md_y - 0.3, zm))),
    (0.20, 0.45, 0.70))
equip("100-MG-001", "Self-cleaning tramp magnet", A100, "1.2 m belt, cross-belt", "remove tramp steel")
equip("100-MD-001", "Metal detector", A100, "on 150-CV-001", "protect SAG / stockpile")
# dust collector
dc = [cbox(2.5, 2.5, 4.0, (-86.0, 140.0, 3.0)), hopper(-86.0, 140.0, 3.0, 2.5, 2.5, 1.6, 0.4, 0.4), cbox(1.0, 1.2, 1.0, (-86.0, 142.0, 0.2)),
      rod((-86.0, 142.0, 1.2), (-86.0, 142.0, 12.0), 0.35)]
add(g100, "100-DC-001 Dust collector (pulse-jet bag filter)", dc, C.pvc)
b100.put("steel", [ibeam((-86.0 + sx * 1.15, 140.0 + sy * 1.15, 0), (-86.0 + sx * 1.15, 140.0 + sy * 1.15, 3.0), 0.15, 0.15)
                   for sx in (-1, 1) for sy in (-1, 1)])
add(g100, "100 dust extraction ducts", [polyline([(-87.3, 140.0, 6.0), (-92.0, 140.0, 6.0), (-92.0, 138.0, 6.6), (CX0 + 1.5, 138.0, 6.6)], 0.3),
                                        polyline([(-92.0, 140.0, 6.0), (-92.0, 144.0, 6.0), (CX0 + 2.2, 144.0, 6.0)], 0.25)], C.p_vent, 0, "Shaded")
equip("100-DC-001", "Crusher dust collector", A100, "pulse-jet, 25,000 m3/h", "crusher, VGF and transfer dust")
label(["PRIMARY CRUSHING (100)", "ROM bin > grizzly feeder > jaw crusher"], (CX0, 140.0, 19.0), "area")
label(["ROM PAD +9 m", "haul truck tipping"], (CX0 - 12.0, 160.0, 12.5), "area")
label("100-DC-001 Dust collector", (-86.0, 140.0, 13.0))
label("100-CV-001 Crusher discharge conveyor", (CX0, 128.0, 5.5))
b100.flush(g100, "100")

g150 = group("G150", "150 Coarse ore stockpile & SAG mill feed")
b150 = Bag()
A150 = "150 Stockpile & reclaim"
# at-grade reclaim tunnel (hollow concrete box culvert) under the pile; the pile is modelled around the tunnel
TUN = (-108.0, 79.0, -82.3, 83.0, 3.0)   # x0, y0, x1, y1, roof top
add(g150, "150-ST-001 Coarse ore stockpile", cone(14.0, 0.5, 10.5, (-97, 81, 0)).cut(box(TUN[2] - TUN[0], TUN[3] - TUN[1], 3.4,
                                                                                         (TUN[0], TUN[1], -0.4))), C.ore, 0, "Shaded")
equip("150-ST-001", "Coarse ore stockpile (conical)", A150, "~4,000 t total, ~1,500 t live", "primary-crushed ore, -150 mm")
b150.put("conc", [box(TUN[2] - TUN[0], TUN[3] - TUN[1], 0.3, (TUN[0], TUN[1], -0.3)),                      # floor
                  box(TUN[2] - TUN[0], TUN[3] - TUN[1], 0.3, (TUN[0], TUN[1], TUN[4] - 0.3)),              # roof
                  box(TUN[2] - TUN[0], 0.3, TUN[4], (TUN[0], TUN[1], 0.0)), box(TUN[2] - TUN[0], 0.3, TUN[4], (TUN[0], TUN[3] - 0.3, 0.0)),
                  box(0.3, TUN[3] - TUN[1] - 0.6, TUN[4], (TUN[0], TUN[1] + 0.3, 0.0)),                    # west end wall
                  box(2.0, 2.0, 3.6, (-110.3, 80.0, -0.3))])                                               # escape shaft
for k, fx in enumerate((-103.0, -97.0, -91.0)):
    # apron feeder in the tunnel roof slot, discharging onto the SAG feed belt
    add(g150, "150-FE-%03d Reclaim apron feeder %d" % (k + 1, k + 1),
        [cbox(3.6, 1.3, 0.5, (fx, 81.0, 1.95)), hopper(fx, 81.0, 2.7, 1.6, 1.6, 2.45, 1.1, 1.1)], C.steel)
    equip("150-FE-%03d" % (k + 1), "Reclaim apron feeder %d (in tunnel)" % (k + 1), A150, "1.2 m x 4 m, VSD", "stockpile reclaim to SAG feed")
equip("150-TN-001", "Reclaim tunnel (concrete) with escape shaft", A150, "26 m x 3.2 m", "")
conveyor(g150, b150, "150-CV-001", "Stockpile feed conveyor", (-97, 121.5, 1.6), (-97, 81.8, 12.2), 1.0, A150, "crushed ore to stockpile",
         walk=1)
conveyor(g150, b150, "150-CV-002", "SAG mill feed conveyor (tunnel section)", (-106, 81, 1.0), (-82, 81, 1.0), 1.0, A150, "", walk=-1,
         drive=False, listed=False)
conveyor(g150, b150, "150-CV-002", "SAG mill feed conveyor", (-82, 81, 1.0), (-50.8, 81, 8.6), 1.0, A150, "reclaim to SAG, weightometer", walk=-1)
add(g150, "150-WT-001 Belt weightometer", cbox(1.6, 1.6, 0.25, (-72.5 + 0.0, 81, 3.15 - 0.6)), C.pvc)
equip("150-WT-001", "SAG feed belt weightometer", A150, "", "mill feed rate control")
label(["150-ST-001", "COARSE ORE STOCKPILE"], (-97, 81, 15.0), "area")
label("150-CV-002 SAG feed conveyor", (-66, 81, 8.5))
b150.flush(g150, "150")

g160 = group("G160", "160 SABC grinding (SAG mill, ball mill, cyclones, pebble crusher)")
b160 = Bag()
A160 = "160 Grinding"
building(g160, b160, "160-BD-001 Grinding mill building", -58, 62.5, -22, 93, 20.0, 2.5, C.bldg, C.roof, 78, 68, pitched=True)
equip("160-BD-001", "Grinding mill building (portal frame, clad)", A160, "36 x 30.5 m, 20 m eaves", "")
sag = tumbling_mill(g160, b160, "160-ML-001", "SAG mill", 81.0, 5.0, -49.0, 3.05, 3.2, 1.6, 0.9, 1.2, 1.1, 3.0, +1, 0.85, 2.4,
                    "6.1 m dia x 3.2 m EGL, 1.6 MW, 12% balls", "primary grinding, F80 ~150 mm")
ball = tumbling_mill(g160, b160, "160-ML-002", "Ball mill (overflow)", 71.0, 4.0, -49.0, 2.15, 6.4, 0.7, 0.7, 1.3, 0.85, 1.6, -1, 0.75, 2.2,
                     "4.3 m dia x 6.4 m EGL, 1.8 MW, 35% balls", "secondary grinding to P80 106 um")
label(["160-ML-001", "SAG MILL 6.1 x 3.2 m"], (-44.6, 81, 10.5))
label(["160-ML-002", "BALL MILL 4.3 x 6.4 m"], (-43.8, 71, 8.0))
# feed chutes
add(g160, "160 SAG feed chute", [hopper(-51.0, 81, 9.4, 1.8, 1.8, 7.8, 0.9, 0.9), rod((-51.0, 81, 7.9), (-48.7, 81, 5.4), 0.5)], C.steel)
add(g160, "160 ball mill feed spout", [cbox(1.0, 1.2, 2.2, (-49.5, 71, 3.8)), rod((-49.5, 71, 4.0), (-48.6, 71, 4.0), 0.4)], C.steel)
# cyclone feed pumpbox, discharge hoppers
add(g160, "160-PB-001 Cyclone feed pumpbox", [cbox(4.2, 10.4, 3.6, (-36.3, 76.2, -1.0)),
                                              hopper(-37.8, 81.0, 3.8, 1.4, 2.2, 2.6, 0.9, 0.9), hopper(-37.9, 71.0, 3.1, 1.2, 1.7, 2.6, 0.8, 0.8)],
    C.tank_au)
equip("160-PB-001", "Cyclone feed pumpbox", A160, "4.2 x 10.4 x 3.6 m", "SAG trommel U/S + ball mill discharge")
# pumpbox sits 1.0 m below floor level in a concrete pit cut into the mill building slab
SLAB_OBJ["I"].Shape = SLAB_OBJ["I"].Shape.cut(cbox(5.0, 11.2, 0.6, (-36.3, 76.2, -0.45)))
b160.put("conc", [cbox(5.0, 11.2, 0.2, (-36.3, 76.2, -1.25)), cbox(5.0, 0.3, 1.05, (-36.3, 70.75, -1.05)), cbox(5.0, 0.3, 1.05, (-36.3, 81.65, -1.05)),
                  cbox(0.3, 10.6, 1.05, (-38.65, 76.2, -1.05)), cbox(0.3, 10.6, 1.05, (-33.95, 76.2, -1.05))])
p_cf = hpump(g160, b160, "160-PP-001", "Cyclone feed pump (duty)", -33.0, 75.0, 0, 1.3, A160, "to cyclone cluster, 900 m3/h")
hpump(g160, b160, "160-PP-002", "Cyclone feed pump (standby)", -33.0, 77.6, 0, 1.3, A160, "standby")
# cyclone cluster
CYX, CYY = -53.25, 72.0
platform(b160, -57.0, 68.0, -49.5, 76.0, 11.5, rails="NSEW", cols=[(-56.9, 68.1), (-49.6, 68.1), (-56.9, 75.9), (-49.6, 75.9)])
ladder(b160, -57.3, 70.0, 0.0, 11.5, 180)
cyc = [cyl(0.7, 1.5, (CYX, CYY, 13.6)), cone(0.7, 0.3, 0.4, (CYX, CYY, 15.1))]
for k in range(6):
    a = math.radians(30 + 60 * k)
    x_, y_ = CYX + 1.6 * math.cos(a), CYY + 1.6 * math.sin(a)
    cyc += [cyl(0.27, 0.9, (x_, y_, 14.1)), cone(0.27, 0.06, 1.9, (x_, y_, 14.1), (0, 0, -1)),
            rod((CYX + 0.6 * math.cos(a), CYY + 0.6 * math.sin(a), 14.4), (x_ - 0.2 * math.cos(a), y_ - 0.2 * math.sin(a), 14.4), 0.11),
            rod((x_, y_, 15.0), (x_, y_, 15.45), 0.1)]
add(g160, "160-CY-001 Hydrocyclone cluster (6 x 500 mm)", cyc, C.cyclone)
lau = [ring(1.25, 2.05, 0.5, (CYX, CYY, 11.55)).cut(ring(1.31, 1.99, 0.5, (CYX, CYY, 11.61))),
       ring(1.25, 2.05, 0.4, (CYX, CYY, 15.35)).cut(ring(1.31, 1.99, 0.4, (CYX, CYY, 15.41)))]
add(g160, "160-CY-001 U/F and O/F collection launders", lau, C.steel)
equip("160-CY-001", "Hydrocyclone cluster", A160, "6 x 500 mm (4 operating, 2 standby)", "classification, O/F P80 106 um")
label(["160-CY-001", "CYCLONES"], (CYX, CYY, 18.5))
# mill walkway
platform(b160, -47.5, 75.2, -40.5, 76.8, 4.2, rails="NSE", cols=[(-47.4, 75.3), (-40.6, 75.3), (-47.4, 76.7), (-40.6, 76.7)])
ladder(b160, -47.8, 76.0, 0.0, 4.2, 180)
# overhead crane
crane = [ibeam((-57.6, 63.0, 17.5), (-22.4, 63.0, 17.5), 0.45, 0.25), ibeam((-57.6, 92.5, 17.5), (-22.4, 92.5, 17.5), 0.45, 0.25),
         cbox(1.2, 29.5, 1.0, (-36.0, 77.75, 17.8)), cbox(1.8, 2.0, 1.2, (-36.0, 79.0, 16.7))]
add(g160, "160-CN-001 Mill building EOT crane", crane, C.crane)
equip("160-CN-001", "Mill building overhead crane", A160, "50/10 t, 34 m span", "liner & mill maintenance")
# pebble circuit
add(g160, "160 trommel oversize chute", rod((-37.0, 81.8, 4.3), (-33.6, 83.2, 1.8), 0.4), C.steel)
conveyor(g160, b160, "160-CV-003", "Pebble conveyor (trommel O/S to crusher)", (-33.4, 83.2, 1.0), (-16.5, 83.2, 5.5), 0.8, A160,
         "SAG pebbles ~25 t/h", walk=-1)
crusher = [cbox(3.0, 3.0, 1.8, (-15.0, 83.2, 0)), cyl(1.1, 1.4, (-15.0, 83.2, 1.8)), cone(1.1, 0.5, 0.8, (-15.0, 83.2, 3.2)),
           cone(0.5, 1.2, 1.0, (-15.0, 83.2, 4.0))]
add(g160, "160-CR-001 Pebble crusher (cone)", crusher, (0.30, 0.48, 0.40))
add(g160, "160-CR-001 motor", [cbox(0.9, 0.9, 0.9, (-12.6, 83.2, 0.4)), cyl_x(0.4, -14.0, -13.1, 83.2, 1.6)], C.motor)
add(g160, "160 pebble crusher discharge chute", rod((-15.0, 84.0, 1.9), (-15.0, 85.6, 1.45), 0.35), C.steel)
equip("160-CR-001", "Pebble crusher (cone)", A160, "250 kW, CSS 12 mm", "crush critical-size pebbles")
label(["160-CR-001", "Pebble crusher"], (-15, 83.2, 8.0))
conveyor(g160, b160, "160-CV-004", "Crushed pebble conveyor", (-15.0, 85.6, 0.8), (-15.0, 97.0, 3.6), 0.8, A160, "crushed pebbles north", walk=1)
conveyor(g160, b160, "160-CV-005", "Pebble return conveyor", (-14.2, 97.5, 2.8), (-71.0, 97.5, 7.2), 0.8, A160, "crushed pebbles west", walk=1)
conveyor(g160, b160, "160-CV-006", "Pebble return transfer conveyor", (-72.0, 98.3, 6.0), (-72.0, 82.2, 6.6), 0.8, A160,
         "crushed pebbles onto SAG feed conveyor", walk=-1)
label(["GRINDING (160) - SABC", "SAG + pebble crusher + ball mill"], (-40, 77.75, 25.0), "area")
b160.flush(g160, "160")

# ======================================================================================
# 170 GRAVITY CONCENTRATION & INTENSIVE LEACH (cyclone U/F bleed)
# ======================================================================================
g170 = group("G170", "170 Gravity concentration & intensive leach reactor (ILR)")
b170 = Bag()
A170 = "170 Gravity"
# cyclone underflow splitter on the cyclone platform
add(g170, "170-SP-001 Cyclone underflow splitter box", [cbox(1.0, 1.0, 0.8, (-50.4, 69.0, 11.5)),
                                                         rod((-52.1, 70.8, 11.8), (-50.6, 69.3, 12.0), 0.15)], C.steel)
equip("170-SP-001", "Cyclone underflow splitter (actuated gate)", A170, "", "~30% U/F bleed to gravity")
line(g170, "L-170-01 Gravity feed (splitter to scalping screen)",
     [(-50.0, 69.0, 11.9), (-49.0, 69.0, 11.8), (-49.0, 64.6, 11.5), (-36.4, 64.6, 10.6), (-36.4, 66.4, 10.5), (-36.2, 66.6, 10.2)], 0.15, C.p_slurry)
# two-level gravity tower (level 1: concentrators, level 2: scalping screen)
GX0, GX1, GY0, GY1 = -39.6, -27.4, 63.6, 69.6
platform(b170, GX0, GY0, GX1, GY1, 3.6, rails="NSW", segs=[(GX1, 64.7, GX1, GY1)], cols=[])
platform(b170, GX0, GY0, GX1, GY1, 8.0, rails="NSEW",
         cols=[(GX0 + 0.1, GY0 + 0.1), (GX1 - 0.1, GY0 + 0.1), (GX0 + 0.1, GY1 - 0.1), (GX1 - 0.1, GY1 - 0.1), (-33.5, GY0 + 0.1), (-33.5, GY1 - 0.1)])
stair(b170, (-23.2, 64.2, 0.0), (GX1, 64.2, 3.6), 1.0)
ladder(b170, GX1 + 0.4, 68.5, 3.6, 8.0, 0)
b170.put("steel", [cbox(4.2, 0.25, 0.8, (-34.2, 66.6 + sd * 0.75, 8.0)) for sd in (-1, 1)])
equip("170-ST-001", "Gravity tower (2 levels)", A170, "12.2 x 6 m, decks +3.6 / +8.0 m", "inside mill building")
vib_screen(g170, b170, "170-SC-001", "Gravity scalping screen", -36.0, 66.6, 8.8, 3.6, 1.2, 15.0, 0, A170, "scalp +2 mm, O/S to pumpbox")
add(g170, "170-SC-001 undersize hopper & distributor", [hopper(-34.25, 66.6, 8.6, 3.0, 1.2, 7.2, 0.8, 0.8), cbox(1.2, 1.0, 0.8, (-34.25, 66.6, 6.4))],
    C.steel)
line(g170, "L-170-02 Scalping screen oversize to cyclone feed pumpbox", [(-32.2, 66.6, 8.3), (-34.8, 71.6, 3.0)], 0.25, C.p_slurry)
add(g170, "170 concentrator feed pipes", [polyline([(-34.85, 66.6, 6.7), (-37.0, 66.6, 6.7), (-37.0, 66.6, 6.3)], 0.12),
                                          polyline([(-33.65, 66.6, 6.7), (-31.5, 66.6, 6.7), (-31.5, 66.6, 6.3)], 0.12)], C.p_slurry, 0, "Shaded")


def grav_conc(tag, x, y):
    parts = [cbox(2.2, 2.2, 0.8, (x, y, 3.6)), cyl(1.0, 1.2, (x, y, 4.4)), cone(1.0, 0.35, 0.5, (x, y, 5.6)), cyl(0.15, 0.6, (x, y, 6.0)),
             rod((x, y + 1.0, 4.6), (x, y + 1.2, 3.5), 0.15), rod((x, y - 1.0, 4.0), (x, y - 1.2, 3.5), 0.08)]
    add(g170, "%s Centrifugal gravity concentrator" % tag, parts, C.grav)
    add(g170, "%s drive motor & belt guard" % tag, [cbox(0.7, 0.7, 0.8, (x + 1.45, y, 3.6)), cbox(0.25, 0.9, 1.3, (x + 1.15, y, 4.4))], C.motor)
    equip(tag, "Centrifugal gravity concentrator (semi-continuous)", A170, "48-inch class, ~60 t/h, 37 kW", "recover free gold from U/F bleed")


grav_conc("170-CN-001", -37.0, 66.6)
grav_conc("170-CN-002", -31.5, 66.6)
line(g170, "L-170-03 Concentrator 1 tails to pumpbox", [(-37.0, 67.8, 3.5), (-36.6, 71.6, 2.9)], 0.15, C.p_slurry)
line(g170, "L-170-04 Concentrator 2 tails to pumpbox", [(-31.5, 67.8, 3.5), (-31.5, 70.2, 3.3), (-35.0, 70.2, 3.1), (-35.0, 71.6, 2.9)], 0.15, C.p_slurry)
# concentrate collection tank + transfer pump (under level 1)
add(g170, "170-TK-001 Gravity concentrate collection tank", cyl(0.8, 1.4, (-34.25, 64.4, 0.0)), C.grav)
add(g170, "170-PP-001 Gravity concentrate transfer pump (vertical)", [cyl(0.25, 0.15, (-34.25, 64.4, 1.4)), rod((-34.25, 64.4, 1.4), (-34.25, 64.4, 0.3), 0.08)],
    C.pump)
add(g170, "170-PP-001 motor", cyl(0.2, 0.6, (-34.25, 64.4, 1.55)), C.motor)
equip("170-TK-001", "Gravity concentrate collection tank", A170, "D1.6 x 1.4 m", "batch concentrate flushes")
equip("170-PP-001", "Gravity concentrate transfer pump", A170, "vertical spindle", "conc to ILR feed hopper")
add(g170, "170 concentrate flush lines", [polyline([(-37.0, 65.4, 3.5), (-34.9, 64.6, 1.5)], 0.08), polyline([(-31.5, 65.4, 3.5), (-33.6, 64.6, 1.5)], 0.08)],
    C.gold, 0, "Shaded")
line(g170, "L-170-05 Gravity concentrate to ILR feed hopper",
     [(-33.9, 64.6, 1.7), (-33.9, 65.3, 2.8), (-19.6, 65.3, 2.8), (-19.6, 65.3, 6.6), (-18.3, 65.8, 6.6), (-18.3, 65.8, 6.1)], 0.08, C.gold)
# intensive leach reactor package in a security cage (outside the mill building east wall)
add(g170, "170-HP-001 ILR concentrate feed hopper", [cyl(1.0, 2.0, (-18.0, 66.0, 4.0)), cone(1.0, 0.2, 1.2, (-18.0, 66.0, 4.0), (0, 0, -1)),
                                                      cone(1.0, 0.3, 0.3, (-18.0, 66.0, 6.0))], C.grav)
b170.put("steel", [ibeam((-18.0 + sx * 0.75, 66.0 + sy * 0.75, 0), (-18.0 + sx * 0.75, 66.0 + sy * 0.75, 4.5), 0.15, 0.15) for sx in (-1, 1) for sy in (-1, 1)])
ilr = [cyl_x(0.8, -17.6, -13.4, 70.2, 2.0), cone_x(0.45, 0.8, -18.1, -17.6, 70.2, 2.0), cone_x(0.8, 0.45, -13.4, -12.9, 70.2, 2.0)]
for xx in (-16.9, -14.1):
    ilr.append(cyl_x(0.95, xx - 0.15, xx + 0.15, 70.2, 2.0))
add(g170, "170-IL-001 Intensive leach reactor (rotating drum)", ilr, C.grav)
add(g170, "170-IL-001 rollers & base frame", [cyl_x(0.2, xx - 0.2, xx + 0.2, 70.2 + sd * 0.7, 1.05) for xx in (-16.9, -14.1) for sd in (-1, 1)]
    + [cbox(4.6, 1.8, 0.5, (-15.5, 70.2, 0.0))], C.steel)
add(g170, "170-IL-001 drum drive", [cbox(0.7, 0.6, 0.6, (-15.5, 71.6, 0.5)), cyl_x(0.22, -15.2, -14.5, 71.6, 0.8)], C.motor)
for tag, desc, x, y, D, H, col in (("170-TK-031", "ILR leach solution tank (NaCN/NaOH/accelerant)", -13.0, 65.2, 2.2, 2.4, C.tank_rg),
                                   ("170-TK-032", "ILR pregnant solution tank", -12.8, 73.0, 2.0, 2.4, C.gold)):
    add(g170, "%s %s" % (tag, desc), [cyl(D / 2, H, (x, y, 0.2)), cone(D / 2, 0.15, 0.25, (x, y, H + 0.2))], col)
    b170.put("conc", cyl(D / 2 + 0.2, 0.2, (x, y, 0)))
    equip(tag, desc, A170, "D%.1f x H%.1f m" % (D, H), "intensive cyanidation of gravity concentrate")
equip("170-HP-001", "ILR concentrate feed hopper", A170, "D2.0 m, cone bottom", "batch ILR feed")
equip("170-IL-001", "Intensive leach reactor (rotating drum, batch)", A170, "D1.6 x 4.2 m, ~1 t/batch", "leach free gold, 24 h cycle")
line(g170, "L-170-06 ILR hopper to drum", [(-18.0, 66.0, 2.8), (-18.0, 66.0, 2.7), (-17.9, 69.4, 2.5), (-17.8, 70.2, 2.4)], 0.1, C.gold)
line(g170, "L-170-07 Leach solution to ILR drum", [(-13.0, 66.3, 1.0), (-13.0, 68.8, 1.0), (-13.0, 68.8, 2.0), (-13.6, 69.6, 2.2)], 0.06, C.p_cn)
line(g170, "L-170-08 ILR drum to pregnant solution tank", [(-13.2, 70.8, 1.6), (-13.2, 72.0, 1.6)], 0.06, C.p_preg)
line(g170, "L-170-09 ILR residue to cyclone feed pumpbox",
     [(-12.95, 70.2, 1.45), (-12.4, 70.2, 1.45), (-12.4, 68.6, 1.45), (-21.0, 68.6, 1.6), (-30.0, 68.6, 2.0), (-30.0, 70.9, 2.5),
      (-34.8, 70.9, 3.0), (-34.8, 71.6, 2.9)], 0.08, C.p_slurry)
p_ilr = hpump(g170, b170, "170-PP-031", "ILR pregnant solution pump", -15.6, 73.0, 0, 0.5, A170, "to gold room EW cell 420-EW-003")
line(g170, "L-170-10 ILR pregnant solution to gold room EW cell",
     [p_ilr, (p_ilr[0], p_ilr[1], 3.0), (-11.0, p_ilr[1], 3.0), (-11.0, 57.0, 3.0), (82.4, 57.0, 3.0), (82.4, 0.5, 3.0), (74.0, 0.5, 3.0),
      (74.0, 0.5, 2.2)], 0.06, C.p_preg)
# security cage
fx0, fx1, fy0, fy1 = -21.6, -10.6, 63.0, 74.4
posts, mesh = [], []
for (ax, ay, bx, by) in ((fx0, fy0, fx1, fy0), (fx1, fy0, fx1, fy1), (fx1, fy1, fx0, fy1), (fx0, fy1, fx0, fy0)):
    L = math.hypot(bx - ax, by - ay)
    n = int(math.ceil(L / 2.5))
    for i in range(n + 1):
        t = float(i) / n
        posts.append(cyl(0.04, 2.5, (ax + (bx - ax) * t, ay + (by - ay) * t, 0)))
    if ax == bx:
        mesh.append(box(0.02, abs(by - ay), 2.4, (ax - 0.01, min(ay, by), 0.05)))
    else:
        mesh.append(box(abs(bx - ax), 0.02, 2.4, (min(ax, bx), ay - 0.01, 0.05)))
add(g170, "170-FN-001 Security cage posts", posts, C.fence, 0, "Shaded")
add(g170, "170-FN-001 Security cage mesh", mesh, C.fence, 75, "Shaded")
equip("170-FN-001", "ILR security cage (CCTV, restricted access)", A170, "11 x 11.4 m", "gold security")
label(["GRAVITY CONCENTRATION (170)", "screen + 2 centrifugal concentrators"], (-33.5, 66.6, 13.0), "area")
label(["170-IL-001", "Intensive leach reactor"], (-15.5, 68.5, 7.0))
b170.flush(g170, "170")

g200 = group("G200", "200 Cu flotation (rougher-scavenger-cleaner-column)")
b200 = Bag()
A200 = "200 Cu flotation"

# conditioning tank
agitated_tank(g200, b200, "200-TK-001", "Flotation conditioning tank", -43, 42, 0.5, 3.5, 4.0, C.tank_cu, C.slurry,
              own_access=True, n_imp=1, area=A200, service="collector/frother conditioning")
label("200-TK-001 Conditioner", (-43, 42, 8.5))

# rougher + scavenger bank (8 tank cells)
RX = [-37 + 4.5 * i for i in range(8)]
FLOT_DECK = 6.0
for i, x in enumerate(RX):
    base = 2.05 - 0.25 * i
    kind = "Rougher" if i < 4 else "Scavenger"
    flot_cell(g200, b200, "200-FC-%03d" % (i + 1), "%s flotation tank cell %d" % (kind, (i % 4) + 1), x, 42, base, 3.2, 3.2,
              FLOT_DECK, C.tank_cu, area=A200, size_note="25 m3 forced-air tank cell")
platform(b200, -39.2, 41.0, -1.5, 43.0, FLOT_DECK, rails="NSW",
         cols=[(x + 2.25, yy) for x in RX[:-1] for yy in (41.1, 42.9)] + [(-39.1, 41.1), (-39.1, 42.9), (-1.6, 41.1), (-1.6, 42.9)])
stair(b200, (5.6, 42.0, 0.0), (-1.5, 42.0, FLOT_DECK), 1.0)
label(["ROUGHER / SCAVENGER", "8 x 25 m3 tank cells"], (-21, 42, 10.5), "tag")

# concentrate channels under the launder nozzles
b200.put("steel", [])
conc_ch = []
for xa, xb, za, zb in ((-36.6, -41.2, 1.85, 1.55), (-19.4, -2.6, 1.85, 1.5)):
    a, b = P(xa, 44.65, za), P(xb, 44.65, zb)
    d = b - a
    outer = Part.makeBox(d.Length, 0.6 * M, 0.45 * M, V(0, -0.3 * M, 0))
    inner = Part.makeBox(d.Length, 0.5 * M, 0.45 * M, V(0, -0.25 * M, 0.05 * M))
    ch = outer.cut(inner)
    ch.Placement = App.Placement(a, App.Rotation(V(1, 0, 0), d))
    conc_ch.append(ch)
    for xx in (xa, (xa + xb) / 2, xb):
        b200.put("steel", ibeam((xx, 44.65, 0), (xx, 44.65, min(za, zb) - 0.05), 0.15, 0.15))
add(g200, "200 concentrate collection launders", conc_ch, C.tank_cu)
add(g200, "200 pump boxes (rougher conc, scav conc, tails)", [cbox(1.3, 1.3, 1.6, (-41.9, 44.65, 0)), cbox(1.3, 1.3, 1.6, (-1.9, 44.65, 0)),
                                                             cbox(1.4, 1.4, 1.8, (-2.6, 39.6, 0))], C.tank_cu)

# cleaner bank
CX = [-37.0, -33.6, -30.2]
for i, x in enumerate(CX):
    flot_cell(g200, b200, "200-FC-%03d" % (11 + i), "Cleaner flotation tank cell %d" % (i + 1), x, 34, 1.3 - 0.25 * i, 2.2, 2.4, 4.3,
              C.tank_cu, area=A200, conc_side=-1, size_note="8 m3 tank cell")
platform(b200, -38.8, 33.3, -28.6, 34.7, 4.3, rails="NSE", cols=[(-35.3, 33.4), (-35.3, 34.6), (-31.9, 33.4), (-31.9, 34.6), (-38.7, 33.4), (-38.7, 34.6), (-28.7, 33.4), (-28.7, 34.6)])
ladder(b200, -39.1, 34.0, 0.0, 4.3, 180)
label("Cleaners 200-FC-011..013", (-33.6, 34, 7.8))

# column re-cleaner
r = 1.2
col_parts = [ring(1.05, r, 9.2, (-24, 34, 1.6)), cone(r, 0.2, 0.9, (-24, 34, 1.6), (0, 0, -1)), ring(r - 0.05, r, 1.6, (-24, 34, 0.0)),
             ring(r, r + 0.45, 0.45, (-24, 34, 10.35)).cut(ring(r + 0.04, r + 0.41, 0.45, (-24, 34, 10.39)))]
for k in range(8):
    a = math.radians(22.5 + 45 * k)
    col_parts.append(rod((-24 + 1.25 * math.cos(a), 34 + 1.25 * math.sin(a), 2.2), (-24 + 1.8 * math.cos(a), 34 + 1.8 * math.sin(a), 2.2), 0.04))
add(g200, "200-FC-021 Column flotation re-cleaner", col_parts, C.tank_cu)
add(g200, "200-FC-021 froth", cyl(1.04, 0.04, (-24, 34, 10.7)), C.froth, 0, "Shaded")
add(g200, "200-FC-021 wash water ring", Part.makeTorus(0.75 * M, 0.04 * M, P(-24, 34, 11.1), V(0, 0, 1)), C.p_water, 0, "Shaded")
deck_c = box(3.8, 3.8, 0.05, (-25.9, 32.1, 11.25)).cut(cyl(1.7, 0.1, (-24, 34, 11.2)))
b200.put("deck", deck_c)
platform(b200, -25.9, 32.1, -22.1, 35.9, 11.3, rails="NEW", segs=[(-25.9, 32.1, -24.4, 32.1), (-23.6, 32.1, -22.1, 32.1)],
         cols=[(-25.8, 32.2), (-22.2, 32.2), (-25.8, 35.8), (-22.2, 35.8)])
ladder(b200, -24.0, 31.85, 0.0, 11.3, 270)
equip("200-FC-021", "Column flotation re-cleaner", A200, "D2.4 x H10 m", "final Cu concentrate")
label("200-FC-021 Column cell", (-24, 34, 14.5))

# blowers
for k, yy in enumerate((36.6, 33.4)):
    add(g200, "200-BL-%03d Flotation air blower" % (k + 1), [cbox(1.8, 1.2, 1.4, (-46.0, yy, 0.25)), cyl(0.35, 0.6, (-46.0, yy, 1.65))], C.pvc)
    add(g200, "200-BL-%03d motor" % (k + 1), cyl(0.32, 0.9, (-45.1, yy, 0.9), (1, 0, 0)), C.motor)
    b200.put("conc", cbox(2.2, 1.6, 0.25, (-46.0, yy, 0)))
    equip("200-BL-%03d" % (k + 1), "Flotation air blower", A200, "multistage centrifugal, 35 kPa", "low pressure air")

# pumps
p_tails = hpump(g200, b200, "200-PP-001", "Flotation tails pump", -2.6, 37.4, 90, 1.0, A200, "flotation tails to leach feed thickener")
p_rc = hpump(g200, b200, "200-PP-011", "Rougher concentrate pump", -41.9, 46.8, 90, 0.7, A200, "rougher conc to cleaners")
p_sc = hpump(g200, b200, "200-PP-012", "Scavenger concentrate pump", -1.9, 46.8, 90, 0.7, A200, "scavenger conc recycle")
p_cc = hpump(g200, b200, "200-PP-021", "Final Cu concentrate pump", -21.6, 31.4, 0, 0.7, A200, "column conc to Cu conc thickener")
add(g200, "200 final concentrate pump box", cbox(1.0, 1.0, 1.4, (-22.5, 34.0 - 1.9, 0)), C.tank_cu)
# ---- oxide copper flotation (NaHS sulphidisation) - on line for mixed sulphide/oxide ore ----
agitated_tank(g200, b200, "200-TK-002", "Sulphidisation conditioning tank (NaHS)", -0.5, 52, 0.5, 3.5, 4.0, C.tank_cu, C.slurry,
              own_access=True, n_imp=1, area=A200, service="controlled-potential sulphidisation of oxide Cu")
label("200-TK-002 Sulphidisation", (-0.5, 52, 9.0))
add(g200, "200-TK-003 NaHS dosing tank", [cyl(1.0, 2.5, (3.5, 52, 0.25)), cone(1.0, 0.15, 0.25, (3.5, 52, 2.75))], C.tank_rg)
b200.put("conc", cyl(1.25, 0.25, (3.5, 52, 0)))
equip("200-TK-003", "NaHS dosing tank (sulphidisation)", A200, "D2.0 x H2.5 m", "sulphidising reagent")
OX = [-8.0, -12.5, -17.0, -21.5]
OX_DECK = 5.4
for i, x in enumerate(OX):
    flot_cell(g200, b200, "200-FC-%03d" % (31 + i), "Oxide Cu flotation tank cell %d (sulphidised)" % (i + 1), x, 52, 1.55 - 0.25 * i,
              3.2, 3.2, OX_DECK, C.tank_cu, area=A200, size_note="25 m3 tank cell, NaHS + xanthate")
platform(b200, -26.2, 51.0, -5.9, 53.0, OX_DECK, rails="NSE",
         cols=[(-10.25, 51.1), (-10.25, 52.9), (-14.75, 51.1), (-14.75, 52.9), (-19.25, 51.1), (-19.25, 52.9),
               (-26.1, 51.1), (-26.1, 52.9), (-6.0, 51.1), (-6.0, 52.9)])
stair(b200, (-33.4, 52.0, 0.0), (-26.2, 52.0, OX_DECK), 1.0)
label(["OXIDE Cu FLOTATION", "4 x 25 m3 cells (NaHS)"], (-14.75, 52, 9.5))
oc = []
a_, b_ = P(-6.6, 54.65, 1.85), P(-23.6, 54.65, 1.5)
d_ = b_ - a_
ch_ = Part.makeBox(d_.Length, 0.6 * M, 0.45 * M, V(0, -0.3 * M, 0)).cut(Part.makeBox(d_.Length, 0.5 * M, 0.45 * M, V(0, -0.25 * M, 0.05 * M)))
ch_.Placement = App.Placement(a_, App.Rotation(V(1, 0, 0), d_))
oc.append(ch_)
for xx in (-6.6, -15.1, -23.6):
    b200.put("steel", ibeam((xx, 54.65, 0), (xx, 54.65, 1.45), 0.15, 0.15))
add(g200, "200 oxide concentrate launder", oc, C.tank_cu)
add(g200, "200 oxide flotation pump boxes (tails, conc)", [cbox(1.2, 1.2, 1.6, (-24.8, 52.0, 0)), cbox(1.0, 1.0, 1.4, (-24.2, 54.65, 0))], C.tank_cu)
p_sx2 = hpump(g200, b200, "200-PP-002", "Scavenger tails to oxide flotation pump", -0.8, 37.6, 270, 0.9, A200, "mode B/C: scav tails to NaHS conditioner")
p_ot = hpump(g200, b200, "200-PP-003", "Oxide flotation tails pump", -24.8, 49.4, 270, 0.8, A200, "mode C: oxide tails to acid leach")
p_oc = hpump(g200, b200, "200-PP-013", "Oxide concentrate pump", -26.4, 54.65, 180, 0.6, A200, "oxide conc to cleaner circuit")
b200.flush(g200, "200")

g210 = group("G210", "210 Cu concentrate thickening, filtration & storage")
b210 = Bag()
A210 = "210 Cu concentrate"
thickener(g210, b210, "210-TH-001", "Cu concentrate thickener", 12, 40, 8, 3.0, 2.0, C.tank_cu, C.water, bridge="S", area=A210,
          service="Cu concentrate")
label("210-TH-001 Cu conc thickener", (12, 40, 10.5))
p_ctu = hpump(g210, b210, "210-PP-001", "Cu conc thickener underflow pump", 16.0, 33.2, 0, 0.7, A210, "filter feed")
building(g210, b210, "210-BD-001 Cu concentrate filter & storage shed", 22, 33, 42, 47, 9.0, 2.2, C.bldg, C.roof, 70, 55, open_side="E")
platform(b210, 23.6, 37.0, 31.4, 43.0, 4.2, rails="NSW", cols=[(23.7, 37.1), (31.3, 37.1), (23.7, 42.9), (31.3, 42.9), (27.5, 37.1), (27.5, 42.9)])
stair(b210, (36.6, 36.3, 0.0), (31.4, 36.3, 4.2), 1.0)
fp = [cbox(5.4, 0.25, 2.2, (27.5, 38.9, 4.2)), cbox(5.4, 0.25, 2.2, (27.5, 41.1, 4.2)),
      cbox(0.5, 2.6, 2.6, (24.6, 40, 4.2)), cbox(0.5, 2.6, 2.6, (30.4, 40, 4.2))]
plates = [cbox(0.07, 1.9, 1.9, (25.2 + i * 0.16, 40, 4.5)) for i in range(28)]
add(g210, "210-FP-001 Cu concentrate pressure filter (frame)", fp + [cyl(0.2, 1.0, (30.6, 40, 5.5), (1, 0, 0))], C.steel)
add(g210, "210-FP-001 filter plate pack", plates, (0.82, 0.82, 0.78), 0, "Shaded")
equip("210-FP-001", "Cu concentrate pressure filter", A210, "1.5 m plates, 28 chambers", "conc moisture ~9%")
add(g210, "210 Cu concentrate stockpiles", [cone(2.6, 0.2, 2.2, (27.5, 40, 0)), cone(4.6, 0.3, 3.6, (37.0, 40.0, 0))], C.cu_conc, 0, "Shaded")
equip("210-BD-001", "Cu concentrate filter & storage shed", A210, "20 x 14 m", "~ 2,000 t live storage")
label(["COPPER CONCENTRATE", "(Cu product 1)"], (36, 40, 13.5), "area")
b210.flush(g210, "210")

# ======================================================================================
# 300 LEACH
# ======================================================================================
g300 = group("G300", "300 Leach feed thickening, trash screening & leach")
b300 = Bag()
A300 = "300 Leach"
thickener(g300, b300, "300-TH-001", "Leach feed thickener (flotation tails)", -29, 14, 20, 3.5, 3.0, C.tank_au, C.water, bridge="N",
          area=A300, service="thicken flotation tails to ~50% solids")
label(["300-TH-001", "Leach feed thickener"], (-29, 14, 11.5))
p_lft1 = hpump(g300, b300, "300-PP-001", "Leach feed thickener underflow pump (duty)", -18.6, 21.0, 0, 0.9, A300, "thickener U/F to trash screen")
hpump(g300, b300, "300-PP-002", "Leach feed thickener underflow pump (standby)", -18.6, 22.8, 0, 0.9, A300, "standby")

# trash screen structure
platform(b300, -13.5, 14.5, -8.5, 19.5, 16.5, rails="NSW", segs=[(-8.5, 14.5, -8.5, 16.6), (-8.5, 17.8, -8.5, 19.5)],
         cols=[(-13.4, 14.6), (-8.6, 14.6), (-13.4, 19.4), (-8.6, 19.4)])
for zz in (5.5, 11.0):
    platform(b300, -13.5, 14.5, -8.5, 15.7, zz, rails="SW")
ladder(b300, -13.8, 15.1, 0.0, 16.5, 180)
vib_screen(g300, b300, "300-SC-001", "Leach feed trash screen (linear)", -13.0, 17.0, 16.5, 4.0, 1.6, 0.0, 0, A300, "remove wood fibre/plastics >0.8 mm")
add(g300, "300-SC-001 feed box & underpan", [cbox(0.9, 1.6, 0.9, (-13.15, 17.0, 17.9)), hopper(-11.0, 17.0, 16.85, 3.8, 1.6, 15.95, 0.9, 0.8)], C.screen)
add(g300, "300 trash screen O/S chute & trash bin", [rod((-8.9, 17.0, 17.0), (-7.5, 20.5, 1.6), 0.25), cbox(2.0, 1.5, 1.3, (-7.5, 20.5, 0))], C.steel)
ch_a, ch_b = P(-10.6, 17.2, 15.95), P(-4.0, 17.2, 15.6)
d = ch_b - ch_a
ch = Part.makeBox(d.Length, 0.7 * M, 0.5 * M, V(0, -0.35 * M, 0)).cut(Part.makeBox(d.Length, 0.58 * M, 0.5 * M, V(0, -0.29 * M, 0.06 * M)))
ch.Placement = App.Placement(ch_a, App.Rotation(V(1, 0, 0), d))
add(g300, "300 trash screen U/S launder to leach tank 1", [ch, rod((-4.0, 17.2, 15.65), (-4.0, 17.2, 14.2), 0.25)], C.tank_au)
label("300-SC-001 Trash screen", (-11, 17, 20.5))

# leach tanks
LEACH_DECK = 15.3
agitated_tank(g300, b300, "300-TK-001", "Leach tank 1", 0, 14, 0.9, 13.0, 14.0, C.tank_au, C.slurry, deck=LEACH_DECK, area=A300,
              service="NaCN leach, air sparged, ~9 h")
agitated_tank(g300, b300, "300-TK-002", "Leach tank 2", 17, 14, 0.5, 13.0, 14.0, C.tank_au, C.slurry, deck=LEACH_DECK, area=A300,
              service="NaCN leach, air sparged, ~9 h")
label(["300-TK-001", "Leach 1"], (0, 14, 20.5))
label(["300-TK-002", "Leach 2"], (17, 14, 20.5))
platform(b300, -7.3, 12.75, 24.3, 15.25, LEACH_DECK, rails="NEW", segs=[(-7.3, 12.75, 2.0, 12.75), (4.0, 12.75, 24.3, 12.75)],
         cols=[(-7.1, 12.9), (-7.1, 15.1), (8.5, 12.9), (8.5, 15.1), (24.1, 12.9), (24.1, 15.1)])
platform(b300, 2.0, -3.5, 4.0, 12.75, LEACH_DECK, rails="EW", cols=[(2.2, 5.5), (3.8, 5.5), (2.2, -3.3), (3.8, -3.3)])
# leach 1 -> 2 launder
ch_a, ch_b = P(4.9, 17.8, 14.45), P(12.1, 17.8, 14.2)
d = ch_b - ch_a
ch = Part.makeBox(d.Length, 0.8 * M, 0.6 * M, V(0, -0.4 * M, 0)).cut(Part.makeBox(d.Length, 0.68 * M, 0.6 * M, V(0, -0.34 * M, 0.06 * M)))
ch.Placement = App.Placement(ch_a, App.Rotation(V(1, 0, 0), d))
add(g300, "300 leach 1 to leach 2 overflow launder", ch, C.tank_au)
add(g300, "300 leach 2 overflow box", cbox(1.0, 1.0, 1.0, (12.2, 8.8, 13.5)), C.tank_au)
# lime
lime = [cyl(2.0, 9.0, (-12, 5, 8.0)), cone(2.0, 0.25, 3.0, (-12, 5, 8.0), (0, 0, -1)), cone(2.0, 0.6, 0.6, (-12, 5, 17.0)),
        cbox(1.0, 1.0, 1.0, (-12, 5, 17.5)), rod((-12, 5, 4.9), (-14.6, 2.0, 3.4), 0.15)]
add(g300, "300-SI-001 Quicklime silo", lime, C.tank_rg)
lg = []
for k in range(4):
    a = math.radians(45 + 90 * k)
    lg.append(ibeam((-12 + 1.5 * math.cos(a), 5 + 1.5 * math.sin(a), 0), (-12 + 1.5 * math.cos(a), 5 + 1.5 * math.sin(a), 8.2), 0.3, 0.3))
b300.put("steel", lg)
ladder(b300, -12, 7.25, 0.0, 17.6, 90)
platform(b300, -13.4, 3.6, -10.6, 6.4, 17.65, rails="NSEW")
equip("300-SI-001", "Quicklime silo with slaker feed", A300, "D4 x H9 m, 150 t", "lime for pH 10.5")
label("300-SI-001 Lime silo", (-12, 5, 21))
agitated_tank(g300, b300, "300-TK-010", "Lime slurry tank", -16.5, 0.5, 0.3, 2.6, 2.8, C.tank_rg, (0.9, 0.9, 0.88), own_access=True,
              n_imp=1, area=A300, service="milk of lime 20% w/w")
p_lime = hpump(g300, b300, "300-PP-010", "Lime slurry pump", -14.0, -1.6, 90, 0.6, A300, "lime dosing ring main")
# leach air
add(g300, "300-BL-001 Leach air blower skid", [cbox(2.4, 1.6, 1.6, (-6.6, 0.5, 0.25)), cyl(0.4, 0.8, (-6.6, 0.5, 1.85))], C.pvc)
add(g300, "300-BL-001 motor", cyl(0.35, 1.0, (-5.4, 0.5, 1.0), (1, 0, 0)), C.motor)
b300.put("conc", cbox(2.8, 2.0, 0.25, (-6.6, 0.5, 0)))
equip("300-BL-001", "Leach air blower", A300, "rotary lobe, 1,200 Nm3/h", "air sparging / DO control")
b300.flush(g300, "300")

# ======================================================================================
# 310 CIP ADSORPTION
# ======================================================================================
g310 = group("G310", "310 CIP adsorption (6 stages)")
b310 = Bag()
A310 = "310 CIP"
CIP = [("C1", 10, 0, 1.8), ("C2", 20, 0, 1.5), ("C3", 30, 0, 1.2), ("C4", 30, -11, 0.9), ("C5", 20, -11, 0.6), ("C6", 10, -11, 0.3)]
CIP_D, CIP_H, CIP_DECK = 7.0, 7.5, 9.8
TOPS = {}
for i, (nm, x, y, base) in enumerate(CIP):
    tag = "310-TK-%03d" % (i + 1)
    top, _ = agitated_tank(g310, b310, tag, "CIP adsorption tank %s" % nm, x, y, base, CIP_D, CIP_H, C.tank_au, C.slurry, deck=CIP_DECK,
                           baffle_off=0, area=A310, service="carbon 15 g/L, ~1.3 h")
    TOPS[nm] = top
    label(["%s" % tag, "CIP-%d" % (i + 1)], (x, y, 14.0))

# ring walkway
platform(b310, 4, -1.25, 36, 1.25, CIP_DECK, rails="NE", segs=[(4, -0.0 - 1.25, 4, 1.25), (6, -1.25, 34, -1.25)],
         cols=[(4.2, 1.05), (4.2, -1.05), (15, 1.05), (15, -1.05), (25, 1.05), (25, -1.05), (35.8, 1.05), (35.8, -1.05)])
platform(b310, 4, -12.25, 36, -9.75, CIP_DECK, rails="SE", segs=[(4, -12.25, 4, -9.75), (6, -9.75, 34, -9.75)],
         cols=[(4.2, -9.95), (4.2, -12.05), (15, -9.95), (15, -12.05), (25, -9.95), (25, -12.05), (35.8, -9.95), (35.8, -12.05)])
platform(b310, 4, -9.75, 6, -1.25, CIP_DECK, rails="", segs=[(6, -9.75, 6, -1.25), (4, -9.75, 4, -7.5), (4, -3.5, 4, -1.25)],
         cols=[(5.8, -3.4), (5.8, -7.6)])
platform(b310, 34, -9.75, 36, -1.25, CIP_DECK, rails="E", segs=[(34, -9.75, 34, -1.25)],
         cols=[(34.2, -3.4), (35.8, -3.4), (34.2, -7.6), (35.8, -7.6)])

# stair tower (ground -> CIP deck 9.8 -> leach deck 15.3)
TX0, TX1, TY0, TY1 = -2.0, 4.0, -7.5, -3.5
levels = [0.0, 3.27, 6.53, CIP_DECK, 12.55, LEACH_DECK]
fx0, fx1 = TX0 + 1.2, TX1 - 1.2
ym = (TY0 + TY1) / 2
for i in range(len(levels) - 1):
    za, zb = levels[i], levels[i + 1]
    if i % 2 == 0:
        stair(b310, (fx0, (TY0 + ym) / 2, za), (fx1, (TY0 + ym) / 2, zb), 1.7)
        rl = "S" if zb in (CIP_DECK, LEACH_DECK) else "NSE"
        if zb == CIP_DECK:
            rl = "NS"
        if zb == LEACH_DECK:
            rl = "SE"
        platform(b310, fx1, TY0, TX1, TY1, zb, rails=rl)
    else:
        stair(b310, (fx1, (ym + TY1) / 2, za), (fx0, (ym + TY1) / 2, zb), 1.7)
        platform(b310, TX0, TY0, fx0, TY1, zb, rails="NSW")
for (cx, cy) in ((TX0 + 0.1, TY0 + 0.1), (TX1 - 0.1, TY0 + 0.1), (TX0 + 0.1, TY1 - 0.1), (TX1 - 0.1, TY1 - 0.1)):
    b310.put("steel", ibeam((cx, cy, 0), (cx, cy, LEACH_DECK + 1.2), 0.3, 0.3))
    b310.put("conc", cbox(0.8, 0.8, 0.3, (cx, cy, -0.05)))
equip("310-ST-001", "Access stair tower (ground / CIP deck / leach deck)", A310, "6 x 4 m, 5 flights", "access")

# interstage screens and launders
def u_launder(p0, p1, w=0.7, dpt=0.5, t=0.06):
    a, b = P(*p0), P(*p1)
    d = b - a
    s = Part.makeBox(d.Length, w * M, dpt * M, V(0, -w * M / 2, 0)).cut(
        Part.makeBox(d.Length, (w - 2 * t) * M, dpt * M, V(0, -(w - 2 * t) * M / 2, t * M)))
    s.Placement = App.Placement(a, App.Rotation(V(1, 0, 0), d))
    return s


def interstage(tag, x, y, z_top, to_dir):
    basket = cyl(0.45, 1.8, (x, y, z_top - 1.8))
    head = [cyl(0.55, 0.3, (x, y, z_top)), cbox(0.7, 0.7, 0.45, (x + to_dir[0] * 0.55, y + to_dir[1] * 0.55, z_top - 0.2))]
    add(g310, "%s interstage screen basket" % tag, basket, C.mesh, 0, "Shaded")
    add(g310, "%s interstage screen head & discharge box" % tag, head, C.screen)
    add(g310, "%s interstage screen drive" % tag, [cyl(0.2, 0.55, (x, y, z_top + 0.3))], C.motor)
    equip(tag, "Interstage screen (vertical swept, 0.8 mm wedge wire)", A310, "D0.9 x 1.8 m basket", "retain carbon")


ISC = [("C1", (11.57, 2.2), (1, 0), (12.1, 2.2), (18.3, 2.2), "C2"),
       ("C2", (21.57, 2.2), (1, 0), (22.1, 2.2), (28.3, 2.2), "C3"),
       ("C3", (32.2, -1.57), (0, -1), (32.2, -2.2), (32.2, -9.4), "C4"),
       ("C4", (28.43, -13.2), (-1, 0), (27.9, -13.2), (21.7, -13.2), "C5"),
       ("C5", (18.43, -13.2), (-1, 0), (17.9, -13.2), (11.7, -13.2), "C6"),
       ("C6", (8.43, -13.2), (-1, 0), (7.9, -13.2), (0.9, -13.2), None)]
launders = []
for i, (nm, (sx, sy), dd, la, lb, nxt) in enumerate(ISC):
    t_i = TOPS[nm]
    interstage("310-SC-%03d" % (i + 1), sx, sy, t_i + 0.4, dd)
    z0 = t_i - 0.35
    z1 = (TOPS[nxt] - 0.15) if nxt else 7.0
    launders.append(u_launder((la[0], la[1], z0), (lb[0], lb[1], z1)))
    if nxt:
        launders.append(rod((lb[0], lb[1], z1 + 0.05), (lb[0], lb[1], z1 - 0.9), 0.2))
add(g310, "310 inter-tank slurry launders", launders, C.tank_au)
line(g310, "310 leach 2 to CIP-1 overflow pipe", [(12.2, 8.8, 13.6), (8.5, 6.0, 11.2), (8.5, 2.4, 10.2), (8.5, 2.4, 8.6)], 0.2, C.p_slurry)

# carbon transfer pumps (counter-current: C6 -> C5 -> ... -> C1 -> loaded carbon screen)
VP = {}
for i, (nm, x, y, base) in enumerate(CIP):
    tag = "310-PP-%03d" % (i + 1)
    if nm in ("C1",):
        px, py, od = x - 1.6, -2.2, (0, -1)
    elif nm in ("C2", "C3"):
        px, py, od = x - 1.6, -2.2, (-1, 0)
    elif nm == "C4":
        px, py, od = x + 1.6, -8.8, (0, 1)
    else:
        px, py, od = x + 1.6, -8.8, (1, 0)
    desc = "Loaded carbon transfer pump (CIP-1)" if nm == "C1" else "Carbon transfer pump %s" % nm
    VP[nm] = vpump(g310, b310, tag, desc, px, py, CIP_DECK - 0.1, 2.6, od, A310)
cl = []
for nm, dest in (("C2", (12.0, -2.2)), ("C3", (21.6, -2.2)), ("C5", (29.0, -8.8)), ("C6", (19.0, -8.8))):
    s = VP[nm]
    cl.append(polyline([s, (s[0], s[1], 11.5), (dest[0], s[1], 11.5), (dest[0], dest[1], 11.5), (dest[0], dest[1], 9.0)], 0.1))
s = VP["C4"]
cl.append(polyline([s, (s[0], s[1], 11.5), (s[0], -2.6, 11.5), (s[0], -2.6, 9.0)], 0.1))
add(g310, "310 carbon transfer lines (C6>C5>C4>C3>C2>C1)", cl, C.p_carbon, 0, "Shaded")
b310.flush(g310, "310")

# ======================================================================================
# 320 CARBON SAFETY SCREEN, TAILS THICKENER, DETOX
# ======================================================================================
g320 = group("G320", "320 Carbon safety screen, tails thickening & cyanide detox")
b320 = Bag()
A320 = "320 Tails"
platform(b320, -4.0, -15.5, 1.0, -11.0, 5.5, rails="NSE", segs=[(-4.0, -15.5, -4.0, -13.8), (-4.0, -12.6, -4.0, -11.0)],
         cols=[(-3.9, -15.4), (0.9, -15.4), (-3.9, -11.1), (0.9, -11.1)])
ladder(b320, 1.3, -14.0, 0.0, 5.5, 0)
vib_screen(g320, b320, "320-SC-001", "Carbon safety screen", 0.4, -13.2, 5.5, 3.6, 1.8, 6.0, 180, A320, "recover fugitive carbon from tails")
add(g320, "320-SC-001 underpan & tails hopper", [hopper(-1.5, -13.2, 5.45, 3.4, 1.8, 3.6, 0.8, 0.8), rod((-1.5, -13.2, 3.6), (-1.5, -13.2, 1.7), 0.3),
                                                 cbox(1.6, 1.6, 1.8, (-1.5, -13.2, 0))], C.screen)
add(g320, "320 safety screen O/S carbon bin", [rod((-3.6, -13.2, 5.6), (-5.2, -13.2, 1.5), 0.2), cbox(1.4, 1.4, 1.4, (-5.2, -13.2, 0))], C.steel)
label("320-SC-001 Carbon safety screen", (-1.5, -13.2, 9.5))
p_t1 = hpump(g320, b320, "320-PP-001", "Tails pump (duty)", -2.2, -17.6, 0, 0.9, A320, "tails to tails thickener")
hpump(g320, b320, "320-PP-002", "Tails pump (standby)", 0.8, -17.6, 0, 0.9, A320, "standby")

thickener(g320, b320, "320-TH-001", "Tails thickener", 10, -32, 18, 3.5, 3.0, C.tank_au, C.water, bridge="N", area=A320,
          service="recover Cu-CN solution for SART, U/F to detox")
label(["320-TH-001", "Tails thickener"], (10, -32, 11.5))
p_tu = hpump(g320, b320, "320-PP-011", "Tails thickener underflow pump (duty)", 8.0, -44.0, 90, 0.9, A320, "U/F to detox")
hpump(g320, b320, "320-PP-012", "Tails thickener underflow pump (standby)", 11.0, -44.0, 90, 0.9, A320, "standby")
agitated_tank(g320, b320, "320-TK-001", "Cyanide detox tank (SO2/air)", -6, -36, 0.3, 5.0, 6.0, C.tank_au, C.slurry, own_access=True,
              area=A320, service="WAD CN < 50 ppm to TSF")
label(["320-TK-001", "CN detox"], (-6, -36, 10.5))
agitated_tank(g320, b320, "320-TK-002", "SMBS mixing tank", -11.5, -42.0, 0.3, 2.2, 2.6, C.tank_rg, (0.9, 0.9, 0.9), own_access=True,
              n_imp=1, area=A320, service="sodium metabisulphite (SO2 source)")
b320.flush(g320, "320")

# ======================================================================================
# 400 ELUTION / 410 REGENERATION / 420 GOLD ROOM
# ======================================================================================
g400 = group("G400", "400 Acid wash, Cu pre-strip & AARL elution")
b400 = Bag()
A400 = "400 Elution"
# elution structure
# decks EL +4.500 / +9.000 / +13.500; rail gaps where the stair landings join (rev C: stair to the top deck)
platform(b400, 46, -9, 56, -1, 4.5, rails="W", segs=[(46, -9, 52.4, -9), (53.6, -9, 56, -9)], cols=[])
platform(b400, 46, -9, 56, -1, 9.0, rails="S", segs=[(46, -7.0, 46, -1)], cols=[])
platform(b400, 46, -9, 56, -1, 13.5, rails="NEW", segs=[(46, -9, 52.4, -9), (53.6, -9, 56, -9)], cols=[])
for cx in (46.1, 51.0, 55.9):
    for cy in (-8.9, -1.1):
        b400.put("steel", ibeam((cx, cy, 0), (cx, cy, 13.5 - 0.3), 0.3, 0.3))
        b400.put("conc", cbox(0.8, 0.8, 0.3, (cx, cy, -0.05)))
# switchback stair, 3 flights of 24 risers (187.5 rise / 250 going, 36.9 deg) with landings at EL +4.500 / +9.000 / +13.500
stair(b400, (46.4, -9.75, 0.0), (52.4, -9.75, 4.5), 1.0)
platform(b400, 52.4, -11.5, 53.6, -9.0, 4.5, rails="SE", cols=[(52.6, -11.4), (53.5, -11.4)])
stair(b400, (52.4, -11.0, 4.5), (46.4, -11.0, 9.0), 1.0)
platform(b400, 45.0, -11.5, 46.4, -7.0, 9.0, rails="SW", segs=[(45.0, -7.0, 46.0, -7.0)], cols=[(45.1, -11.4), (45.1, -7.1), (46.3, -11.4)])
stair(b400, (46.4, -9.75, 9.0), (52.4, -9.75, 13.5), 1.0)
platform(b400, 52.4, -10.3, 53.6, -9.0, 13.5, rails="SE", cols=[(53.5, -10.2), (53.5, -9.1)], col_base=4.5)
ladder(b400, 56.3, -2.0, 4.5, 13.5, 0)
vib_screen(g400, b400, "400-SC-001", "Loaded carbon screen", 47.4, -5.0, 13.5, 2.4, 1.2, 4.0, 0, A400, "dewater loaded carbon")
column_vessel(g400, b400, "400-CO-001", "Acid wash column", 48.5, -5.0, 5.0, 1.8, 6.5, 1.6, C.pvc, legs=False, area=A400,
              service="3% HCl wash (Ca/Mg scale)", size="D1.8 x 6.5 m FRP, 5 t carbon")
column_vessel(g400, b400, "400-CO-002", "Elution column (AARL, with cold-cyanide Cu pre-strip)", 53.5, -5.0, 4.0, 1.4, 9.0, 1.2, C.insul,
              legs=False, area=A400, service="Cu pre-strip then Au elution 120 C", size="D1.4 x 9 m, 5 t carbon")
label(["400-CO-001", "Acid wash"], (48.5, -5, 17.2))
label(["400-CO-002", "Elution"], (53.5, -5, 17.2))
heater = [cyl(0.9, 5.0, (47.5, -13.0, 1.6), (1, 0, 0)), cbox(0.8, 1.4, 1.4, (47.1, -13.0, 0.9)), rod((52.0, -13.0, 2.4), (52.0, -13.0, 7.5), 0.25),
          cbox(0.5, 1.6, 0.8, (48.4, -13.0, 0)), cbox(0.5, 1.6, 0.8, (51.6, -13.0, 0))]
add(g400, "400-HT-001 Elution heater (diesel, thermal oil)", heater, C.heater)
equip("400-HT-001", "Elution heater", A400, "1.2 MW", "strip solution heating")
for k, xx in enumerate((55.0, 57.0)):
    add(g400, "400-HX-%03d Plate heat exchanger" % (k + 1), [cbox(0.5, 1.0, 2.0, (xx, -13.0, 0.2)), cbox(0.7, 1.2, 0.2, (xx, -13.0, 0))], C.insul)
    equip("400-HX-%03d" % (k + 1), "Plate heat exchanger (%s)" % ("recovery" if k == 0 else "primary"), A400, "gasketed plate", "elution")
for tag, desc, x, y, D, H, col in (("400-TK-001", "Barren strip solution tank", 62, -12, 3.5, 6.5, C.tank_el),
                                   ("400-TK-002", "Pregnant eluate tank", 67, -12, 3.5, 6.5, C.gold),
                                   ("400-TK-003", "Hydrochloric acid tank", 60, 2.4, 2.4, 3.0, C.tank_rg),
                                   ("400-TK-004", "Caustic soda tank", 60, -2.0, 2.4, 3.0, C.tank_rg),
                                   ("400-TK-005", "Cold-cyanide Cu strip solution tank", 60, -6.0, 2.4, 3.0, C.tank_cu)):
    add(g400, "%s %s" % (tag, desc), [cyl(D / 2, H, (x, y, 0.25)), cone(D / 2, 0.2, 0.3, (x, y, H + 0.25))], col)
    b400.put("conc", cyl(D / 2 + 0.3, 0.25, (x, y, 0)))
    equip(tag, desc, A400, "D%.1f x H%.1f m" % (D, H), "elution solutions")
# rev C: segregated bunds, each >= 110 % of its largest tank net of plinths and other tanks
bund(b400, 57.2, -8.0, 63.0, 0.2, 0.6)        # cyanide Cu strip + caustic (alkaline, compatible): net 19.4 m3 vs 14.9 m3
bund(b400, 57.2, 0.5, 63.0, 4.3, 1.0)         # hydrochloric acid on its own: net 15.7 m3 vs 14.9 m3
bund(b400, 59.0, -17.5, 70.5, -9.0, 1.0)      # BST + PET (cyanide-bearing): net 74.2 m3 vs 68.8 m3
for tag, desc, x, y, a in (("400-SP-001", "Strip solution bund sump & pump", 69.5, -16.5, 1.2),
                           ("400-SP-002", "Cyanide / caustic bund sump & pump", 62.1, -4.0, 0.9),
                           ("400-SP-003", "Acid bund sump & pump (acid-resistant)", 62.2, 1.3, 0.9)):
    add(g400, "%s %s" % (tag, desc), [cbox(a, a, 0.6, (x, y, -0.4)), cyl(0.15, 0.9, (x, y, 0.2))], C.concrete)
    equip(tag, desc, A400, "%.1f x %.1f m pit" % (a, a), "bund drainage, returned to its own circuit")
label(["400-TK-005", "Cu pre-strip"], (60, -6, 5.5))
b400.flush(g400, "400")

g410 = group("G410", "410 Carbon regeneration")
b410 = Bag()
A410 = "410 Regeneration"
kx0, kx1, ky, kz0, kz1, kr = 47.0, 59.0, 6.0, 4.2, 3.8, 0.55
a, e = P(kx0, ky, kz0), P(kx1, ky, kz1)
dvec = e - a
dn = V(dvec)
dn.normalize()
kil = [Part.makeCylinder(kr * M, dvec.Length, a, dvec)]
for tpos in (0.1, 0.9):
    c = a + dvec * tpos
    kil.append(Part.makeCylinder((kr + 0.12) * M, 0.35 * M, c - dn * (0.175 * M), dn))
gg = a + dvec * 0.2
kil.append(Part.makeCylinder((kr + 0.3) * M, 0.22 * M, gg, dn))
add(g410, "410-KN-001 Carbon regeneration kiln (rotary, 750 C)", kil, C.kiln)
fb_c = a + dvec * 0.55
add(g410, "410-KN-001 furnace box (electric elements)", cbox(7.0, 2.2, 2.4, (fb_c.x / M, ky, fb_c.z / M - 1.15)), C.furnace)
rollers = []
for tpos in (0.1, 0.9):
    c = a + dvec * tpos
    cx_, cz_ = c.x / M, c.z / M
    for sd in (-1, 1):
        rollers.append(cyl(0.22, 0.4, (cx_ - 0.2, ky + sd * 0.55, cz_ - 0.68), (1, 0, 0)))
        b410.put("conc", cbox(0.9, 0.6, cz_ - 0.9, (cx_, ky + sd * 0.55, 0)))
add(g410, "410-KN-001 support rollers", rollers, C.shaft)
add(g410, "410-KN-001 drive", [cbox(0.9, 0.7, 0.7, (gg.x / M, ky + 1.3, 1.2)), cyl(0.25, 0.8, (gg.x / M + 0.45, ky + 1.3, 1.55), (1, 0, 0))], C.motor)
b410.put("conc", cbox(1.6, 1.2, 1.2, (gg.x / M + 0.3, ky + 1.3, 0)))
kf = [hopper(46.0, 6.0, 7.2, 1.6, 1.6, 5.2, 0.4, 0.4), rod((46.0, 6.0, 5.2), (47.2, 6.0, 4.4), 0.2), cbox(1.0, 1.4, 1.4, (59.4, 6.0, 3.0)),
      rod((59.6, 6.0, 3.0), (60.5, 6.0, 1.7), 0.25)]
add(g410, "410 kiln feed hopper, screw & discharge hood", kf, C.steel)
vib_screen(g410, b410, "410-SC-001", "Kiln feed dewatering screen", 45.0, 6.0, 7.2, 1.8, 0.9, 0.0, 0, A410, "dewater eluted carbon")
platform(b410, 44.4, 4.6, 47.4, 7.4, 7.2, rails="NSW", cols=[(44.5, 4.7), (47.3, 4.7), (44.5, 7.3), (47.3, 7.3)])
ladder(b410, 44.1, 6.0, 0.0, 7.2, 180)
add(g410, "410-TK-001 Carbon quench tank", cbox(1.6, 1.6, 1.6, (60.5, 6.0, 0)), C.tank_au)
equip("410-KN-001", "Horizontal rotary carbon regeneration kiln", A410, "D1.1 x 12 m, 250 kg/h", "reactivate eluted carbon")
equip("410-TK-001", "Carbon quench tank", A410, "1.6 m cube", "quench regenerated carbon")
vib_screen(g410, b410, "410-SC-002", "Regenerated carbon sizing screen", 61.6, 9.0, 3.6, 1.8, 0.9, 3.0, 0, A410, "remove carbon fines < 1.2 mm")
platform(b410, 61.2, 8.2, 63.8, 9.8, 3.6, rails="NSEW", cols=[(61.3, 8.3), (63.7, 8.3), (61.3, 9.7), (63.7, 9.7)])
add(g410, "410-TK-002 Regenerated carbon tank", [cyl(1.1, 2.6, (62.5, 11.5, 0.25)), cone(1.1, 0.2, 0.3, (62.5, 11.5, 2.85))], C.tank_au)
equip("410-TK-002", "Regenerated carbon holding tank", A410, "D2.2 x H2.6 m", "carbon return to CIP-6")
p_rc2 = hpump(g410, b410, "410-PP-001", "Regenerated carbon pump", 60.0, 12.8, 180, 0.6, A410, "carbon return to CIP-6")
label(["410-KN-001", "Regeneration kiln"], (53, 6, 9.0))
b410.flush(g410, "410")

g420 = group("G420", "420 Gold room")
b420 = Bag()
A420 = "420 Gold room"
building(g420, b420, "420-BD-001 Gold room (secure)", 64, -6, 78, 6, 6.0, 1.5, C.bldg, C.roof, 72, 60, pitched=True)
for k, yy in enumerate((-2.5, 2.5)):
    cell = [cbox(3.0, 1.3, 1.2, (68.5, yy, 0.9)), cbox(3.2, 1.5, 0.9, (68.5, yy, 0.0))]
    cath = [cbox(0.03, 1.1, 1.0, (67.3 + i * 0.27, yy, 1.4)) for i in range(9)]
    add(g420, "420-EW-%03d Electrowinning cell" % (k + 1), cell, C.pvc)
    add(g420, "420-EW-%03d cathodes (stainless mesh)" % (k + 1), cath, C.gold, 0, "Shaded")
    add(g420, "420-RC-%03d Rectifier" % (k + 1), cbox(0.8, 0.8, 1.8, (65.2, yy * 1.8, 0)), C.mcc)
    equip("420-EW-%03d" % (k + 1), "Electrowinning cell", A420, "3.0 m3, 9 cathodes", "Au from eluate")
    equip("420-RC-%03d" % (k + 1), "EW rectifier", A420, "1,500 A", "")
add(g420, "420-OV-001 Calcining oven", cbox(1.4, 1.2, 1.6, (73.5, -3.5, 0)), C.heater)
add(g420, "420-FN-001 Induction smelting furnace", [cbox(1.6, 1.4, 1.1, (74.5, 2.5, 0)), cyl(0.5, 0.9, (74.5, 2.5, 1.1))], C.furnace)
add(g420, "420 furnace fume hood & stack", [hopper(74.5, 2.5, 4.4, 0.5, 0.5, 3.4, 1.8, 1.8),
                                             rod((74.5, 2.5, 4.4), (74.5, 2.5, 9.5), 0.25)], C.insul)
add(g420, "420-SF-001 Bullion safe", cbox(0.9, 0.9, 1.6, (77.0, -5.0, 0)), (0.20, 0.22, 0.25))
add(g420, "420 dore bars", [cbox(0.28, 0.12, 0.08, (76.6 + 0.0, -3.6 + 0.16 * i, 0.9)) for i in range(4)] + [cbox(1.6, 0.8, 0.9, (76.8, -3.4, 0))], C.gold)
add(g420, "420-FP-001 EW sludge filter", cbox(1.2, 0.8, 1.4, (71.5, -4.8, 0)), C.pvc)
equip("420-OV-001", "Calcining oven", A420, "", "dry/calcine EW sludge")
equip("420-FN-001", "Induction smelting furnace", A420, "100 kW, 60 L crucible", "dore bullion (GOLD PRODUCT)")
equip("420-SF-001", "Bullion safe", A420, "", "")
add(g420, "420-EW-003 ILR electrowinning cell", [cbox(2.0, 1.0, 1.0, (73.0, 0.0, 0.9)), cbox(2.2, 1.2, 0.9, (73.0, 0.0, 0.0))], C.pvc)
add(g420, "420-EW-003 cathodes", [cbox(0.03, 0.8, 0.9, (72.3 + i * 0.28, 0.0, 1.3)) for i in range(6)], C.gold, 0, "Shaded")
add(g420, "420-RC-003 ILR EW rectifier", cbox(0.8, 0.8, 1.4, (75.8, 0.0, 0)), C.mcc)
equip("420-EW-003", "ILR electrowinning cell (dedicated)", A420, "1.5 m3, 6 cathodes", "Au from ILR pregnant solution")
label(["GOLD ROOM (420)", "EW > calcine > smelt > dore"], (72, -3, 9.0), "area")
b420.flush(g420, "420")

# ======================================================================================
# 600 SART - COPPER RECOVERY & CYANIDE REGENERATION
# ======================================================================================
g600 = group("G600", "600 SART copper recovery & cyanide regeneration")
b600 = Bag()
A600 = "600 SART"
agitated_tank(g600, b600, "600-TK-001", "SART feed tank", 27, -28, 0.3, 3.5, 4.0, C.tank_cu, C.water, own_access=True, n_imp=1,
              area=A600, service="tails thickener O/F, Cu-CN solution")
agitated_tank(g600, b600, "600-RX-001", "SART acidification / sulphidisation reactor", 32, -28, 0.3, 3.5, 4.5, C.tank_cu, covered=True,
              own_access=True, area=A600, service="H2SO4 to pH 4.5 + NaHS")
agitated_tank(g600, b600, "600-RX-002", "SART Cu2S precipitation reactor (seed recycle)", 37, -28, 0.3, 3.5, 4.5, C.tank_cu, covered=True,
              own_access=True, area=A600, service="Cu2S growth, HCN in solution")
thickener(g600, b600, "600-TH-001", "Cu2S precipitate thickener (covered)", 47, -27.5, 7, 3.0, 2.0, C.tank_cu, C.water, covered=True,
          area=A600, service="Cu2S thickening, U/F recycle as seed")
agitated_tank(g600, b600, "600-RX-003", "SART neutralisation reactor (lime)", 37, -38, 0.3, 3.5, 4.5, C.tank_cu, covered=True,
              own_access=True, area=A600, service="pH 10.5, CN- regenerated, gypsum formed")
thickener(g600, b600, "600-TH-002", "Gypsum thickener", 47, -38, 7, 3.0, 2.0, C.tank_cu, C.water, bridge="E", area=A600,
          service="gypsum removal, O/F = regenerated NaCN solution")
agitated_tank(g600, b600, "600-TK-002", "Regenerated cyanide solution tank", 54, -38, 0.3, 4.0, 4.5, C.tank_rg, covered=True,
              own_access=True, area=A600, service="recycled NaCN to leach")
for tag, desc, x, y in (("600-TK-010", "NaHS storage tank", 26.5, -37.0), ("600-TK-011", "Sulphuric acid tank", 26.5, -41.5)):
    add(g600, "%s %s" % (tag, desc), [cyl(1.2, 3.0, (x, y, 0.25)), cone(1.2, 0.2, 0.3, (x, y, 3.25))], C.tank_rg)
    b600.put("conc", cyl(1.5, 0.25, (x, y, 0)))
    equip(tag, desc, A600, "D2.4 x H3.0 m", "SART reagent")
# rev D: NaHS and sulphuric acid in separate bunds (mixed spill -> H2S); each >= 110 % of one 13.6 m3 tank, with its own sump
bund(b600, 23.2, -39.4, 28.4, -35.0, 1.0)     # NaHS: net 16.4 m3 vs 14.9 m3
bund(b600, 23.2, -44.2, 28.4, -39.7, 1.0)     # H2SO4: net 16.9 m3 vs 14.9 m3
for tag, desc, x, y in (("600-SP-001", "NaHS bund sump & pump", 24.1, -38.5), ("600-SP-002", "Acid bund sump & pump (acid-resistant)", 24.1, -43.4)):
    add(g600, "%s %s" % (tag, desc), [cbox(0.9, 0.9, 0.6, (x, y, -0.4)), cyl(0.15, 0.9, (x, y, 0.2))], C.concrete)
    equip(tag, desc, A600, "0.9 x 0.9 m pit", "bund drainage, returned to its own circuit")
agitated_tank(g600, b600, "600-TK-012", "SART lime slurry tank", 31.0, -42.8, 0.3, 2.4, 2.8, C.tank_rg, (0.9, 0.9, 0.88), own_access=True,
              n_imp=1, area=A600, service="neutralisation lime")
scr = [cyl(0.7, 7.0, (31.0, -37.0, 0.5)), cone(0.7, 0.3, 0.5, (31.0, -37.0, 7.5)), rod((31.0, -37.0, 8.0), (31.0, -37.0, 14.0), 0.3),
       cbox(1.2, 1.0, 1.0, (32.4, -37.0, 0.25))]
add(g600, "600-SB-001 HCN gas scrubber & stack", scr, C.pvc)
equip("600-SB-001", "HCN vent gas scrubber (caustic)", A600, "D1.4 x 7 m packed column", "HCN < 4.7 ppm at stack")
ladder(b600, 31.0, -36.2, 0.0, 7.4, 90)
# Cu2S filter press
# rev D: deck opening under the plate pack, cake chute to bulk bags below the press, stair (17 risers, 37 deg) to the platform
platform_hole(b600, 51.5, -29.5, 56.5, -25.5, 3.2, (52.3, -28.2, 55.7, -26.8), rails="NE", segs=[(51.5, -29.5, 55.1, -29.5), (56.1, -29.5, 56.5, -29.5)],
              cols=[(51.6, -29.4), (56.4, -29.4), (51.6, -25.6), (56.4, -25.6)])
stair(b600, (55.6, -33.75, 0.0), (55.6, -29.5, 3.2), 1.0)
ladder(b600, 51.2, -27.5, 0.0, 3.2, 180)                  # kept as the second means of escape
add(g600, "600-CH-001 Cu2S cake chute to bulk bags", hopper(54.0, -27.5, 3.1, 3.4, 1.4, 1.6, 3.2, 0.6), C.steel)
equip("600-CH-001", "Cu2S cake chute to bulk bags", A600, "3.4 x 1.4 m top, 3 bag spouts", "filter cake discharge")
fp = [cbox(4.2, 0.2, 1.4, (54.0, -28.3, 3.2)), cbox(4.2, 0.2, 1.4, (54.0, -26.7, 3.2)), cbox(0.4, 1.8, 1.8, (52.1, -27.5, 3.2)),
      cbox(0.4, 1.8, 1.8, (55.9, -27.5, 3.2))]
add(g600, "600-FP-001 Cu2S filter press (frame)", fp, C.steel)
add(g600, "600-FP-001 filter plates", [cbox(0.06, 1.3, 1.3, (52.6 + 0.13 * i, -27.5, 3.45)) for i in range(24)], (0.82, 0.82, 0.78), 0, "Shaded")
add(g600, "600 Cu2S product bulk bags", [cbox(1.0, 1.0, 1.0, (52.9 + 1.1 * i, -27.5, 0)) for i in range(3)], C.cu2s)
equip("600-FP-001", "Cu2S filter press", A600, "1.0 m plates, 24 chambers", "Cu2S cake ~ 60-70% Cu (COPPER PRODUCT 2)")
label(["SART  Cu2S PRODUCT", "(Cu product 2)"], (54.0, -29.0, 9.0), "area")
p_rcn = hpump(g600, b600, "600-PP-020", "Regenerated cyanide solution pump", 51.2, -41.8, 0, 0.7, A600, "NaCN recycle to leach")
p_cus = hpump(g600, b600, "600-PP-010", "Cu2S thickener underflow pump", 50.6, -23.4, 0, 0.6, A600, "filter feed / seed recycle")
for i, x in enumerate((27, 32, 37)):
    label(["600-%s" % ("TK-001" if i == 0 else "RX-%03d" % i)], (x, -28, 8.5))
label("600-RX-003 Neutralisation", (37, -38, 8.5))
label("600-TH-002 Gypsum thickener", (47, -38, 8.0))
label("600-TH-001 Cu2S thickener", (47, -27.5, 8.0))
b600.flush(g600, "600")

# ======================================================================================
# 700 CYANIDE REAGENT
# ======================================================================================
g700 = group("G700", "700 Cyanide make-up & dosing")
b700 = Bag()
A700 = "700 Reagents"
agitated_tank(g700, b700, "700-TK-001", "Cyanide mixing tank (solid NaCN)", 30, 17, 0.3, 3.5, 4.0, C.tank_rg, (0.85, 0.90, 0.95),
              own_access=True, n_imp=1, area=A700, service="20% NaCN make-up")
add(g700, "700-TK-002 Cyanide storage tank", [cyl(2.25, 6.0, (36, 17, 0.3)), cone(2.25, 0.3, 0.4, (36, 17, 6.3))], C.tank_rg)
b700.put("conc", cyl(2.6, 0.3, (36, 17, 0)))
ladder(b700, 36, 19.45, 0.0, 6.4, 90)
equip("700-TK-002", "Cyanide storage tank", A700, "D4.5 x H6 m", "NaCN 20% w/v")
add(g700, "700 bulk bag NaCN breaker & hoist frame", [cbox(1.6, 1.6, 1.2, (30, 21.3, 0)), ibeam((28.8, 21.3, 0), (28.8, 21.3, 6.5), 0.3, 0.2),
                                                       ibeam((31.2, 21.3, 0), (31.2, 21.3, 6.5), 0.3, 0.2), ibeam((28.8, 21.3, 6.5), (31.2, 21.3, 6.5), 0.3, 0.2)],
    C.steel)
p_cn1 = hpump(g700, b700, "700-PP-001", "Cyanide dosing pump (duty)", 33.0, 11.3, 90, 0.5, A700, "NaCN to leach")
hpump(g700, b700, "700-PP-002", "Cyanide dosing pump (standby)", 34.6, 11.3, 90, 0.5, A700, "standby")
label(["CYANIDE MAKE-UP (700)"], (33, 17, 11.0), "area")
b700.flush(g700, "700")

# ======================================================================================
# 250 OXIDE COPPER - ACID LEACH & CCD WASHING (mode C, oxide-rich ore)
# ======================================================================================
g250 = group("G250", "250 Oxide Cu acid leach & CCD washing (bypassed on sulphide ore)")
b250 = Bag()
A250 = "250 Oxide Cu leach"
ACID_DECK = 11.5
for i, (x, base) in enumerate(((-72, 1.1), (-61, 0.8), (-50, 0.5))):
    agitated_tank(g250, b250, "250-TK-%03d" % (i + 1), "Acid leach tank %d (rubber lined)" % (i + 1), x, 19, base, 9.0, 10.0, C.tank_ox,
                  C.acid_slurry, deck=ACID_DECK, area=A250, service="H2SO4 leach of oxide Cu, pH 1.5-2.0")
    label(["250-TK-%03d" % (i + 1), "Acid leach %d" % (i + 1)], (x, 19, 15.5))
platform(b250, -77.0, 17.75, -45.7, 20.25, ACID_DECK, rails="NSW",
         cols=[(-76.8, 17.9), (-76.8, 20.1), (-66.5, 17.9), (-66.5, 20.1), (-55.5, 17.9), (-55.5, 20.1)])
stair_tower_y(b250, -45.7, -41.7, 12.0, 18.9, [0.0, 3.83, 7.67, ACID_DECK])
equip("250-ST-001", "Acid leach access stair tower", A250, "4 x 7 m, 3 flights", "access")
add(g250, "250 acid leach inter-tank launders & overflow box",
    [u_launder((-69.0, 22.0, 10.75), (-64.0, 22.0, 10.65)), u_launder((-58.0, 22.0, 10.45), (-53.0, 22.0, 10.35)),
     cbox(1.0, 1.0, 1.0, (-50.0, 13.95, 9.3))], C.tank_ox)
add(g250, "250-TK-030 Sulphuric acid storage tank", [cyl(2.5, 5.0, (-83, 20, 0.3)), cone(2.5, 0.3, 0.4, (-83, 20, 5.3))], C.tank_rg)
b250.put("conc", cyl(2.8, 0.3, (-83, 20, 0)))
# rev: acid bund enlarged to 9 600 x 9 400 x 1 500 (net 113.9 m3 vs 108.0 m3 = 110 % of the 98 m3 tank), with an acid-resistant sump
bund(b250, -87.9, 15.3, -78.3, 24.7, 1.5)
add(g250, "250-SP-001 Acid bund sump & pump (acid-resistant)", [cbox(0.9, 0.9, 0.6, (-86.9, 16.3, -0.4)), cyl(0.15, 0.9, (-86.9, 16.3, 0.2))], C.concrete)
equip("250-SP-001", "Acid bund sump & pump (acid-resistant)", A250, "0.9 x 0.9 m pit", "bund drainage")
equip("250-TK-030", "Sulphuric acid storage tank (98%)", A250, "D5 x H5 m, ~180 t", "acid make-up to leach")
label("250-TK-030 H2SO4", (-83, 20, 8.0))
for k, (cx, cy, br, desc, svc) in enumerate(((-53, 4, "N", "CCD thickener 1 (PLS)", "O/F = PLS to SX"),
                                              (-71.5, 4, "S", "CCD thickener 2", "counter-current wash"),
                                              (-71.5, -14, "W", "CCD thickener 3", "raffinate wash, U/F to neutralisation"))):
    thickener(g250, b250, "250-TH-%03d" % (k + 1), desc, cx, cy, 16, 3.5, 2.5, C.tank_ox, C.pls, bridge=br, area=A250, service=svc)
    label(["250-TH-%03d" % (k + 1), "CCD %d" % (k + 1)], (cx, cy, 10.0))
agitated_tank(g250, b250, "250-TK-010", "Leach residue neutralisation tank (lime)", -53, -12, 0.3, 6.0, 6.5, C.tank_ox, C.slurry,
              own_access=True, area=A250, service="washed residue to pH 10.5 before cyanidation")
label(["250-TK-010", "Neutralisation"], (-53, -12, 11.0))
p_u1 = hpump(g250, b250, "250-PP-001", "CCD1 underflow pump", -56.5, -6.8, 180, 0.8, A250, "U/F to CCD2")
p_u2 = hpump(g250, b250, "250-PP-002", "CCD2 underflow pump", -83.0, 4.0, 180, 0.8, A250, "U/F to CCD3")
p_u3 = hpump(g250, b250, "250-PP-003", "CCD3 underflow pump", -60.5, -14.0, 0, 0.8, A250, "U/F to neutralisation")
p_nt = hpump(g250, b250, "250-PP-010", "Neutralised residue pump", -49.2, -16.2, 0, 0.9, A250, "to leach feed thickener -> CIP")
b250.flush(g250, "250")

# ======================================================================================
# 260 COPPER SX-EW (mode C)
# ======================================================================================
g260 = group("G260", "260 Cu solvent extraction & electrowinning (SX-EW)")
b260 = Bag()
A260 = "260 SX-EW"
for tag, desc, x in (("260-TK-001", "PLS tank", -77), ("260-TK-002", "Raffinate tank", -67)):
    add(g260, "%s %s" % (tag, desc), [cyl(4.0, 5.0, (x, -29, 0.3)), cone(4.0, 0.4, 0.5, (x, -29, 5.3))], C.tank_ox)
    b260.put("conc", cyl(4.3, 0.3, (x, -29, 0)))
    equip(tag, desc, A260, "D8 x H5 m, 250 m3", "SX aqueous feed / return")
    label("%s %s" % (tag, desc), (x, -29, 8.0))


def mixer_settler(tag, desc, yc, aq_col, x0=-78.0, L=18.0, W=6.0):
    zb = 0.6
    body = box(L, W, 1.5, (x0, yc - W / 2, zb)).cut(box(L - 0.2, W - 0.2, 1.5, (x0 + 0.1, yc - W / 2 + 0.1, zb + 0.1)))
    weir = box(1.2, W, 1.7, (x0 + L, yc - W / 2, zb - 0.1))
    add(g260, "%s %s settler" % (tag, desc), [body, weir], C.tank_sx)
    add(g260, "%s mixers (primary/secondary)" % tag, [cbox(2.4, 2.4, 2.6, (x0 - 1.5, yc, 0.3)), cbox(2.4, 2.4, 2.6, (x0 - 4.1, yc, 0.3))],
        C.tank_sx)
    add(g260, "%s mixer drives" % tag, [cyl(0.3, 0.9, (x0 - 1.5, yc, 2.9)), cyl(0.3, 0.9, (x0 - 4.1, yc, 2.9))], C.motor)
    add(g260, "%s aqueous phase" % tag, box(L - 0.2, W - 0.2, 0.75, (x0 + 0.1, yc - W / 2 + 0.1, zb + 0.1)), aq_col, 30, "Shaded")
    add(g260, "%s organic phase" % tag, box(L - 0.2, W - 0.2, 0.4, (x0 + 0.1, yc - W / 2 + 0.1, zb + 0.85)), C.organic, 25, "Shaded")
    add(g260, "%s settler cover" % tag, box(L + 0.2, W + 0.2, 0.08, (x0 - 0.1, yc - W / 2 - 0.1, zb + 1.5)), C.tank_sx, 70, "Shaded")
    b260.put("conc", [box(0.5, W, zb, (x0 + 0.6 + i * 4.1, yc - W / 2, 0)) for i in range(5)])
    equip(tag, desc + " mixer-settler", A260, "%.0f x %.0f m settler + 2 mixers" % (L, W), "Cu SX (LIX-type extractant)")
    label("%s %s" % (tag, desc), (x0 + L / 2, yc, 4.2))


mixer_settler("260-MS-001", "Extraction E1", -39.5, C.pls)
mixer_settler("260-MS-002", "Extraction E2", -46.5, C.pls)
mixer_settler("260-MS-003", "Strip S1", -53.5, C.electrolyte)
add(g260, "260-TK-010 Loaded organic tank", [cyl(2.0, 4.5, (-55, -38.5, 0.3)), cone(2.0, 0.3, 0.4, (-55, -38.5, 4.8))], C.organic)
equip("260-TK-010", "Loaded organic tank", A260, "D4 x H4.5 m", "loaded organic surge")
label("260-TK-010 Loaded organic", (-55, -38.5, 7.5))
fl = []
for fx in (-56.6, -53.6):
    fl += [cyl(0.9, 3.5, (fx, -45.5, 0.6)), cone(0.9, 0.15, 0.4, (fx, -45.5, 0.6), (0, 0, -1)), cone(0.9, 0.15, 0.3, (fx, -45.5, 4.1))]
    b260.put("steel", [ibeam((fx + 0.6, -45.5 + sd * 0.6, 0), (fx + 0.6, -45.5 + sd * 0.6, 1.0), 0.12, 0.12) for sd in (-1, 1)])
add(g260, "260-FL-001/002 Electrolyte filters (dual media)", fl, C.pvc)
add(g260, "260-HX-001 Electrolyte heat exchanger", [cbox(0.6, 1.2, 2.0, (-53.0, -49.5, 0.2)), cbox(0.8, 1.4, 0.2, (-53.0, -49.5, 0))], C.insul)
add(g260, "260-TK-020 Electrolyte circulation tank", [cyl(2.0, 4.5, (-55.5, -53.5, 0.3)), cone(2.0, 0.3, 0.4, (-55.5, -53.5, 4.8))], C.electrolyte)
equip("260-FL-001", "Electrolyte filters (2)", A260, "D1.8 x 3.5 m", "remove entrained organic")
equip("260-HX-001", "Electrolyte heat exchanger", A260, "plate type", "rich/lean electrolyte")
equip("260-TK-020", "Electrolyte circulation tank", A260, "D4 x H4.5 m", "EW cell feed")
label("260-TK-020 Electrolyte", (-55.5, -53.5, 7.5))
# tankhouse
building(g260, b260, "260-BD-001 EW tankhouse", -50, -57, -22, -41, 8.5, 1.5, C.bldg, C.roof, 72, 60, pitched=True)
cells, cath = [], []
for bank_y in (-45.6, -52.4):
    b260.put("conc", box(18.4, 5.4, 0.9, (-47.1, bank_y - 2.7, 0)))
    for i in range(14):
        x = -46.35 + i * 1.3
        cells.append(cbox(1.15, 5.0, 1.5, (x, bank_y, 0.9)))
        for k in range(8):
            cath.append(cbox(0.95, 0.03, 1.25, (x, bank_y - 2.0 + k * 0.57, 1.5)))
add(g260, "260-EW-001..028 EW cells (polymer concrete)", cells, (0.42, 0.44, 0.46))
add(g260, "260 copper cathodes plating in cells", cath, C.cathode, 0, "Shaded")
equip("260-EW-001", "Copper electrowinning cells (28)", A260, "polymer concrete, 1 m2 SS blanks", "LME Grade A cathode")
crane = [ibeam((-49.6, -41.6, 7.0), (-22.4, -41.6, 7.0), 0.4, 0.2), ibeam((-49.6, -56.4, 7.0), (-22.4, -56.4, 7.0), 0.4, 0.2),
         cbox(1.0, 15.0, 0.8, (-38.0, -49.0, 7.2)), cbox(1.4, 1.6, 0.9, (-38.0, -47.0, 6.3))]
add(g260, "260-CR-001 Tankhouse overhead crane", crane, C.crane)
add(g260, "260-SM-001 Cathode stripping machine", cbox(3.0, 5.0, 2.5, (-25.0, -49.0, 0)), (0.55, 0.60, 0.66))
equip("260-CR-001", "Tankhouse overhead crane", A260, "10 t, 14.8 m span, 27 m runway", "cathode harvest")
equip("260-SM-001", "Cathode stripping machine", A260, "", "strip Cu from SS blanks")
add(g260, "260-TR-001 Rectiformer (transformer + rectifier)", [cbox(3.0, 2.4, 3.0, (-31.0, -37.0, 0.3)), cbox(2.6, 2.0, 2.4, (-26.5, -37.0, 0.3))]
    + [cbox(0.12, 2.0, 2.2, (-32.7 - 0.0, -37.0, 0.6 + 0 * i)) for i in range(1)], (0.45, 0.52, 0.48))
b260.put("conc", [cbox(3.4, 2.8, 0.3, (-31.0, -37.0, 0)), cbox(3.0, 2.4, 0.3, (-26.5, -37.0, 0))])
add(g260, "260 DC busbars", polyline([(-26.5, -38.0, 2.2), (-26.5, -42.5, 2.2), (-28.6, -42.5, 2.2)], 0.12), C.busbar, 0, "Shaded")
equip("260-TR-001", "EW rectiformer", A260, "30 kA, 70 V DC", "tankhouse DC supply")
stacks = []
for i, (bx, by) in enumerate([(-20.2, -52.0), (-18.8, -52.0), (-20.2, -50.5), (-18.8, -50.5), (-20.2, -49.0), (-18.8, -49.0)]):
    stacks.append(cbox(1.15, 1.15, 0.12, (bx, by, 0.0)))
    stacks += [cbox(1.05, 1.05, 0.5, (bx, by, 0.12 + 0.52 * k)) for k in range(2)]
add(g260, "260 copper cathode bundles (product)", stacks, C.cathode)
# rev: the SX area already sits in the 900 site bund (x -89..-51.5, y -57.5..-24.2, net >> 276 m3 = 110 % of one 250 m3 tank);
# added: sump pump to the emergency pond 260-PD-001, and a foam deluge over the settlers from a skid east of the SX area
add(g260, "260-SP-001 SX bund sump & pump (to emergency pond)", [cbox(1.2, 1.2, 0.6, (-52.5, -56.5, -0.4)), cyl(0.15, 0.9, (-52.5, -56.5, 0.2))],
    C.concrete)
equip("260-SP-001", "SX bund sump & pump", A260, "1.2 x 1.2 m pit", "spills to emergency pond 260-PD-001")
add(g260, "260-FF-001 Foam concentrate tank & proportioner skid", [cbox(2.6, 1.6, 0.3, (-24.0, -29.0, 0.0)), cyl(0.7, 2.0, (-24.6, -29.0, 0.3)),
                                                                    cbox(0.9, 1.0, 1.4, (-23.2, -29.0, 0.3))], C.p_fire)
deluge = [polyline([(-23.2, -29.0, 1.7), (-23.2, -29.0, 6.6), (-60.0, -29.0, 6.6), (-60.0, -35.2, 6.6), (-80.0, -35.2, 6.6), (-80.0, -35.2, 4.2),
                    (-80.0, -53.5, 4.2)], 0.1)]
deluge += [polyline([(-80.0, yc, 4.2), (-60.0, yc, 4.2)], 0.075) for yc in (-39.5, -46.5, -53.5)]
add(g260, "260-FF-001 Foam deluge main & settler headers", deluge, C.p_fire, 0, "Shaded")
equip("260-FF-001", "SX foam deluge system", A260, "AR-AFFF, concentrate tank + proportioner, 3 settler headers", "SX fire protection")
label(["Cu SX-EW (260)", "2 extraction + 1 strip"], (-69, -59.0, 3.0), "area")
label(["EW TANKHOUSE", "28 cells"], (-36, -49, 12.5), "area")
label(["COPPER CATHODE", "(Cu product 3)"], (-19.5, -50.5, 5.0), "area")
b260.flush(g260, "260")

# ======================================================================================
# 800 PIPE RACKS & INTER-AREA PIPING
# ======================================================================================
g800 = group("G800", "800 Pipe racks & inter-area piping")
b800 = Bag()
T1, T2 = 5.5, 6.6
rack(b800, (7.0, -5.5), (46.0, -5.5), 2.0, (T1, T2), 6.5)        # PR-01 CIP -> elution
rack(b800, (42.5, -33.0), (42.5, 10.8), 2.0, (T1, T2), 6.3)      # PR-02 SART -> north
rack(b800, (42.5, 10.8), (61.0, 10.8), 1.6, (T2,), 6.2)          # PR-03 regen carbon
rack(b800, (24.0, -32.5), (57.0, -32.5), 2.0, (T1, T2), 5.5)     # PR-04 SART
for x in (10.0, 16.0, 22.0, 28.0):                                   # reagent pipe sleepers north of CIP
    b800.put("steel", [ibeam((x, 6.4, 0), (x, 6.4, 2.75), 0.15, 0.15), ibeam((x, 5.8, 2.8), (x, 7.0, 2.8), 0.12, 0.08)])
equip("800-PR-001", "Pipe rack CIP - elution", "800 Piping", "2-tier, 39 m", "")
equip("800-PR-002", "Pipe rack SART - north", "800 Piping", "2-tier, 44 m", "")
equip("800-PR-003", "Pipe rack regeneration", "800 Piping", "1-tier, 19 m", "")
equip("800-PR-004", "Pipe rack SART", "800 Piping", "2-tier, 33 m", "")
b800.flush(g800, "800")

pr = 0.1
# copper flotation piping
line(g800, "L-200-01 Cyclone O/F (flotation feed) to conditioner",
     [(-55.0, 72.0, 15.45), (-60.0, 72.0, 15.0), (-60.0, 72.0, 6.2), (-60.0, 42.6, 5.4), (-43.4, 42.6, 5.2), (-43.4, 42.6, 4.0)], 0.22, C.p_slurry)
line(g800, "L-160-01 Cyclone feed (pump to cyclone distributor)",
     [p_cf, (p_cf[0], p_cf[1], 17.0), (CYX, p_cf[1], 17.0), (CYX, CYY, 17.0), (CYX, CYY, 15.5)], 0.22, C.p_slurry)
line(g800, "L-160-02 Cyclone U/F to ball mill feed", [(CYX + 1.3, CYY - 1.1, 11.6), (-50.6, 71.3, 7.4), (-49.6, 71.0, 6.0)], 0.3, C.p_slurry)
gsup = []
for yy in (66.0, 55.0, 47.0):
    gsup += [ibeam((-60.0, yy, 0), (-60.0, yy, 5.85 + (yy - 42.6) * 0.8 / 29.4 - 0.4), 0.2, 0.2)]
b800.put("steel", gsup)
line(g800, "L-200-02 Conditioner to rougher cell 1", [(-41.25, 42.0, 1.0), (-39.6, 42.0, 1.0), (-39.6, 42.0, 2.6), (-38.6, 42.0, 2.6)], 0.18, C.p_slurry)
line(g800, "L-200-03 Flotation tails to leach feed thickener",
     [p_tails, (p_tails[0], p_tails[1], 1.6), (p_tails[0], 29.5, 1.6), (-27.6, 29.5, 1.6), (-27.6, 29.5, 8.1), (-27.6, 14.4, 8.1),
      (-27.6, 14.4, 6.6)], 0.18, C.p_slurry)
line(g800, "L-200-04 Rougher concentrate to cleaners",
     [p_rc, (p_rc[0], p_rc[1], 5.5), (-39.5, p_rc[1], 5.5), (-39.5, 35.1, 5.5), (-37.2, 35.1, 5.5), (-37.2, 35.1, 3.4)], 0.08, C.p_cuconc)
line(g800, "L-200-05 Scavenger concentrate recycle to conditioner",
     [p_sc, (p_sc[0], p_sc[1], 7.2), (p_sc[0], 46.0, 7.2), (-43.2, 46.0, 7.2), (-43.2, 43.2, 7.2), (-43.2, 43.2, 4.2)], 0.08, C.p_cuconc)
line(g800, "L-200-06 Cleaner concentrate to column cell",
     [(-37.0, 32.4, 2.6), (-37.0, 31.6, 2.6), (-25.4, 31.6, 2.6), (-25.4, 33.0, 7.5), (-25.0, 33.3, 7.5)], 0.08, C.p_cuconc)
line(g800, "L-200-07 Column concentrate to final conc pump box", [(-23.2, 32.8, 10.5), (-22.6, 32.4, 9.8), (-22.6, 32.4, 1.5)], 0.1, C.p_cuconc)
line(g800, "L-200-08 Final Cu concentrate to Cu conc thickener",
     [p_cc, (p_cc[0], p_cc[1], 2.4), (10.6, p_cc[1], 2.4), (10.6, 33.0, 2.4), (10.6, 33.0, 6.4), (10.6, 39.4, 6.4), (11.4, 39.6, 5.0)],
     0.08, C.p_cuconc)
line(g800, "L-210-01 Cu conc thickener U/F to pressure filter",
     [p_ctu, (p_ctu[0], p_ctu[1], 7.5), (21.0, p_ctu[1], 7.5), (21.0, 40.0, 7.5), (24.4, 40.0, 7.5), (24.4, 40.0, 6.8)], 0.08, C.p_cuconc)
line(g800, "L-200-09 Cleaner tails recycle to conditioner",
     [(-29.1, 34.0, 0.9), (-27.6, 34.0, 0.9), (-27.6, 38.2, 0.9), (-44.8, 38.2, 0.9), (-44.8, 41.0, 0.9), (-44.6, 41.2, 3.8)], 0.1, C.p_slurry)
air = [(-45.0, 36.6, 1.6), (-44.4, 36.6, 1.6), (-44.4, 39.6, 1.6), (-44.4, 39.6, 7.0), (-5.5, 39.6, 7.0)]
drops = [polyline([(x, 39.6, 7.0), (x, 41.5, 7.0), (x, 41.5, 6.6)], 0.06) for x in RX]
add(g800, "L-200-10 Flotation air header & cell drops", [polyline(air, 0.15), drops], C.p_air, 0, "Shaded")

# leach & CIP piping
line(g800, "L-300-01 Leach feed thickener U/F to trash screen",
     [(-29, 14, 1.3), (-29, 14, 0.9), (-29, 21.0, 0.9), (-19.0, 21.0, 0.9)], 0.15, C.p_slurry)
line(g800, "L-300-02 Trash screen feed", [p_lft1, (p_lft1[0], p_lft1[1], 2.0), (-15.0, p_lft1[1], 2.0), (-15.0, 21.0, 18.2), (-15.0, 17.0, 18.2),
                                         (-13.4, 17.0, 18.2)], 0.15, C.p_slurry)
line(g800, "L-300-03 Milk of lime to leach feed launder",
     [p_lime, (p_lime[0], p_lime[1], 2.0), (-15.2, p_lime[1], 2.0), (-15.2, 13.0, 2.0), (-15.2, 13.0, 17.8), (-7.6, 13.0, 17.8),
      (-7.6, 17.2, 17.8), (-7.6, 17.2, 16.6)], 0.05, C.p_lime)
add(g800, "L-300-04 Leach air headers & spargers",
    [polyline([(-5.4, 0.5, 1.4), (-5.0, 0.5, 1.4), (-5.0, 6.8, 1.4), (-5.0, 6.8, 17.5), (-5.0, 11.6, 17.5), (-5.0, 11.6, 2.0)], 0.1),
     polyline([(-5.0, 11.6, 17.5), (13.0, 11.6, 17.5), (13.0, 11.6, 2.0)], 0.1)], C.p_air, 0, "Shaded")
line(g800, "L-700-01 NaCN dosing to leach tank 1",
     [p_cn1, (p_cn1[0], p_cn1[1], 1.2), (p_cn1[0], 6.4, 1.2), (p_cn1[0], 6.4, 3.0), (5.4, 6.4, 3.0), (5.4, 6.4, 16.4), (5.4, 11.0, 16.4),
      (5.4, 11.0, 14.3)], 0.05, C.p_cn)
line(g800, "L-310-01 Loaded carbon CIP-1 to loaded carbon screen",
     [VP["C1"], (VP["C1"][0], VP["C1"][1], 11.5), (VP["C1"][0], -5.8, 11.5), (VP["C1"][0], -5.8, T1 + 0.1), (46.6, -5.8, T1 + 0.1),
      (46.6, -5.8, 14.6), (47.3, -5.0, 14.6)], 0.1, C.p_carbon)
line(g800, "L-400-01 Loaded carbon screen U/S return to CIP-1",
     [(47.9, -6.2, 13.2), (47.0, -6.2, 13.2), (47.0, -6.2, T1 + 0.1), (47.0, -5.4, T1 + 0.1), (11.0, -5.4, T1 + 0.1), (11.0, -5.4, 10.9),
      (11.0, -2.9, 10.9), (11.0, -2.9, 9.0)], 0.1, C.p_slurry)
line(g800, "L-410-01 Regenerated carbon return to CIP-6",
     [p_rc2, (p_rc2[0], p_rc2[1], T2 + 0.1), (p_rc2[0], 10.8, T2 + 0.1), (42.1, 10.8, T2 + 0.1), (42.1, -5.0, T2 + 0.1), (9.6, -5.0, T2 + 0.1),
      (9.6, -5.0, 11.0), (9.6, -8.0, 11.0), (9.6, -8.0, 8.3)], 0.1, C.p_carbon)
line(g800, "L-320-01 CIP-6 tails to carbon safety screen", [(0.9, -13.2, 7.0), (0.6, -13.2, 6.8)], 0.15, C.p_tails)
line(g800, "L-320-02 Tails to tails thickener",
     [p_t1, (p_t1[0], p_t1[1], 1.6), (p_t1[0], -20.0, 1.6), (9.0, -20.0, 1.6), (9.0, -20.0, 7.6), (9.0, -31.2, 7.6), (9.6, -31.6, 6.0)],
     0.15, C.p_tails)
line(g800, "L-320-03 Tails thickener U/F to detox",
     [(10, -32, 1.3), (10, -32, 0.8), (10, -42.8, 0.8), (8.9, -42.8, 0.8)], 0.15, C.p_tails)
line(g800, "L-320-04 Tails thickener U/F pump to detox tank",
     [p_tu, (p_tu[0], p_tu[1], 7.4), (p_tu[0], -44.6, 7.4), (-5.4, -44.6, 7.4), (-5.4, -37.6, 7.4), (-5.4, -37.6, 5.5)], 0.15, C.p_tails)

# oxide copper piping (modes B/C)
line(g800, "L-200-11 Scavenger tails to sulphidisation conditioner (mode B/C)",
     [p_sx2, (p_sx2[0], p_sx2[1], 1.9), (p_sx2[0], 49.8, 1.9), (p_sx2[0], 49.8, 5.4), (p_sx2[0], 50.7, 5.4), (p_sx2[0], 50.7, 4.0)],
     0.15, C.p_slurry)
line(g800, "L-200-12 Conditioner to oxide cell 1", [(-1.9, 53.2, 1.0), (-4.0, 53.2, 1.0), (-4.0, 53.2, 2.9), (-6.5, 52.8, 2.9)], 0.15, C.p_slurry)
line(g800, "L-200-13 NaHS to sulphidisation conditioner", [(2.5, 52.0, 0.8), (1.25, 52.0, 0.8)], 0.05, C.p_nahs)
line(g800, "L-200-14 Oxide cell 4 to tails box", [(-23.1, 52.0, 0.9), (-24.2, 52.0, 0.9)], 0.15, C.p_slurry)
line(g800, "L-200-15 Oxide flotation tails to acid leach (mode C)",
     [p_ot, (p_ot[0], p_ot[1], 1.9), (-74.0, p_ot[1], 1.9), (-74.0, p_ot[1], 12.0), (-74.0, 22.0, 12.0), (-74.0, 22.0, 10.4)], 0.15, C.p_slurry)
line(g800, "L-200-16 Oxide concentrate to cleaner feed box",
     [p_oc, (p_oc[0], p_oc[1], 3.0), (p_oc[0], 55.6, 3.0), (-43.0, 55.6, 3.0), (-43.0, 45.3, 3.0), (-42.2, 44.9, 1.8)], 0.08, C.p_cuconc)
add(g800, "L-200-17 Oxide flotation air branch",
    [polyline([(-21.25, 39.6, 7.0), (-21.25, 39.6, 7.6), (-21.25, 49.9, 7.6)], 0.12), polyline([(-22.2, 49.9, 7.6), (-7.2, 49.9, 7.6)], 0.12),
     [polyline([(x, 49.9, 7.6), (x, 51.5, 7.6), (x, 51.5, 5.9)], 0.06) for x in OX]], C.p_air, 0, "Shaded")
line(g800, "L-250-01 Tank 3 overflow to CCD1", [(-50.0, 13.6, 9.5), (-51.8, 12.0, 8.4), (-51.8, 5.0, 7.4), (-51.8, 4.6, 6.0)], 0.2, C.p_slurry)
line(g800, "L-250-02 CCD1 U/F to CCD2", [(-53, 4, 1.2), (-53, 4, 0.7), (-53, -6.8, 0.7), (-55.8, -6.8, 0.7)], 0.12, C.p_slurry)
line(g800, "L-250-03 CCD1 U/F pump to CCD2 feedwell",
     [p_u1, (p_u1[0], p_u1[1], 7.8), (-62.0, p_u1[1], 7.8), (-62.0, -5.0, 7.8), (-70.4, -5.0, 7.8), (-70.4, 3.4, 7.8), (-70.3, 3.4, 6.2)], 0.12,
     C.p_slurry)
line(g800, "L-250-04 CCD2 U/F to pump", [(-71.5, 4, 1.2), (-71.5, 4, 0.7), (-82.3, 4.0, 0.7)], 0.12, C.p_slurry)
line(g800, "L-250-05 CCD2 U/F pump to CCD3 feedwell",
     [p_u2, (p_u2[0], p_u2[1], 7.6), (p_u2[0], -12.0, 7.6), (-71.9, -12.0, 7.6), (-71.9, -12.8, 6.0)], 0.12, C.p_slurry)
line(g800, "L-250-06 CCD3 U/F to pump", [(-71.5, -14, 1.2), (-71.5, -14, 0.7), (-61.2, -14.0, 0.7)], 0.12, C.p_slurry)
line(g800, "L-250-07 CCD3 U/F to neutralisation tank",
     [p_u3, (p_u3[0], p_u3[1], 7.6), (-54.0, p_u3[1], 7.6), (-54.0, -13.4, 7.6), (-54.0, -13.4, 6.2)], 0.12, C.p_slurry)
line(g800, "L-250-08 CCD3 O/F to CCD2 (wash)",
     [(-67.3, -6.77, 5.5), (-67.3, -6.77, 7.0), (-67.3, -5.0, 7.0), (-69.8, -5.0, 7.0), (-69.8, 4.6, 7.0), (-70.3, 4.6, 6.0)], 0.12, C.p_pls)
line(g800, "L-250-09 CCD2 O/F to CCD1 (wash)",
     [(-63.15, 4.6, 5.5), (-62.25, 4.6, 5.5), (-62.25, 4.6, 7.6), (-62.25, 13.6, 7.6), (-54.6, 13.6, 7.6), (-54.6, 4.6, 7.6), (-54.2, 4.6, 6.0)],
     0.12, C.p_pls)
line(g800, "L-250-10 CCD1 O/F PLS to PLS tank",
     [(-58.9, -1.9, 5.3), (-62.0, -1.9, 5.3), (-62.0, -24.0, 5.3), (-76.0, -24.0, 5.3), (-76.0, -26.5, 5.3), (-76.0, -26.5, 4.8)], 0.15, C.p_pls)
line(g800, "L-250-11 Neutralisation tank to residue pump", [(-51.0, -14.4, 0.8), (-50.0, -16.2, 0.8)], 0.15, C.p_slurry)
line(g800, "L-250-12 Neutralised residue to leach feed thickener (gold circuit)",
     [p_nt, (p_nt[0], p_nt[1], 1.6), (-40.6, p_nt[1], 1.6), (-40.6, 23.5, 1.6), (-40.6, 23.5, 8.6), (-30.4, 23.5, 8.6), (-30.4, 14.4, 8.6),
      (-30.4, 14.4, 6.6)], 0.15, C.p_slurry)
line(g800, "L-250-13 Milk of lime to neutralisation",
     [p_lime, (p_lime[0], p_lime[1], 2.4), (p_lime[0], -3.0, 2.4), (-43.5, -3.0, 2.4), (-43.5, -6.0, 2.4), (-50.5, -6.0, 2.4), (-50.5, -10.4, 2.4),
      (-50.5, -10.4, 7.7), (-51.6, -10.4, 7.7), (-51.6, -10.4, 6.4)], 0.06, C.p_lime)
line(g800, "L-250-14 Sulphuric acid to acid leach tank 1",
     [(-81.5, 17.9, 0.6), (-79.7, 17.0, 0.6), (-79.7, 17.0, 12.4), (-74.6, 17.0, 12.4), (-74.6, 17.0, 10.4)], 0.05, C.p_acid)
p_pls = hpump(g260, b800, "260-PP-001", "PLS feed pump", -80.0, -34.3, 180, 0.7, "260 SX-EW", "PLS to E1")
p_raf = hpump(g260, b800, "260-PP-002", "Raffinate pump", -64.0, -34.6, 0, 0.7, "260 SX-EW", "raffinate to CCD wash & acid leach")
line(g800, "L-260-01 PLS to E1 mixer",
     [(-78.2, -32.8, 0.6), (-79.3, -34.3, 0.6), (-79.3, -34.3, 0.75)], 0.12, C.p_pls)
line(g800, "L-260-02 PLS pump to E1 primary mixer",
     [p_pls, (p_pls[0], p_pls[1], 3.4), (-82.1, p_pls[1], 3.4), (-82.1, -38.8, 3.4), (-82.1, -38.8, 2.8)], 0.12, C.p_pls)
line(g800, "L-260-03 Raffinate tank to pump", [(-65.0, -32.9, 0.6), (-64.7, -34.6, 0.6)], 0.12, C.p_raff)
line(g800, "L-260-04 Raffinate to CCD3 wash",
     [p_raf, (p_raf[0], p_raf[1], 7.4), (-86.0, p_raf[1], 7.4), (-86.0, -15.0, 7.4), (-72.6, -15.0, 7.4), (-72.7, -14.6, 6.0)], 0.12, C.p_raff)
line(g800, "L-260-05 Raffinate to acid leach tank 1 (acid recycle)",
     [(-86.0, -15.0, 7.4), (-86.0, 17.5, 7.4), (-86.0, 17.5, 12.0), (-75.0, 17.5, 12.0), (-75.0, 17.5, 10.4)], 0.12, C.p_raff)
line(g800, "L-260-06 E2 raffinate to raffinate tank",
     [(-58.85, -44.6, 1.2), (-57.8, -44.6, 1.2), (-57.8, -31.0, 1.2), (-57.8, -31.0, 5.8), (-64.2, -31.0, 5.8), (-64.2, -31.0, 4.8)], 0.12, C.p_raff)
line(g800, "L-260-07 E1 loaded organic to LO tank", [(-58.85, -39.0, 2.0), (-57.0, -39.0, 2.0)], 0.1, C.p_org)
line(g800, "L-260-08 Loaded organic to strip S1",
     [(-55.0, -40.5, 0.5), (-55.0, -43.0, 0.5), (-86.0, -43.0, 0.5), (-86.0, -53.5, 0.5), (-83.4, -53.5, 0.5)], 0.1, C.p_org)
line(g800, "L-260-09 Rich electrolyte S1 to filters",
     [(-58.85, -52.2, 1.2), (-58.3, -52.2, 1.2), (-58.3, -46.8, 1.2), (-57.5, -46.0, 1.2)], 0.08, C.p_elec)
line(g800, "L-260-10 Filtered electrolyte via HX to circulation tank",
     [(-53.6, -46.4, 0.8), (-53.6, -48.8, 0.8), (-53.6, -50.2, 0.8), (-54.4, -51.6, 0.8)], 0.08, C.p_elec)
line(g800, "L-260-11 Electrolyte feed header to EW cells",
     [(-53.5, -52.8, 2.8), (-51.5, -52.8, 2.8), (-51.5, -49.0, 2.8), (-28.8, -49.0, 2.8)], 0.1, C.p_elec)
line(g800, "L-260-12 Lean electrolyte return to strip S1",
     [(-29.0, -55.9, 1.0), (-58.0, -55.9, 1.0), (-58.9, -55.4, 1.0)], 0.1, C.p_elec)
sup = []
for yy in (45.0, 37.0, 30.0):
    sup += [ibeam((-74.0, yy, 0), (-74.0, yy, 11.75), 0.2, 0.2), ibeam((-74.6, yy, 11.8), (-73.4, yy, 11.8), 0.12, 0.08)]
for yy in (-28.0, -20.0, -8.0, 0.0, 10.0):
    sup += [ibeam((-86.0, yy, 0), (-86.0, yy, 7.15), 0.2, 0.2), ibeam((-86.6, yy, 7.2), (-85.4, yy, 7.2), 0.12, 0.08)]
for (xx, yy) in ((-62.0, -10.0), (-62.0, -18.0), (-68.0, -24.0)):
    sup += [ibeam((xx, yy, 0), (xx, yy, 5.05), 0.2, 0.2), ibeam((xx - 0.6, yy, 5.1), (xx + 0.6, yy, 5.1), 0.12, 0.08)]
b800.put("steel", sup)
b800.flush(g800, "800 oxide Cu pipe supports & pumps")

# elution piping
line(g800, "L-400-02 Acid wash to elution column carbon transfer",
     [(48.5, -5.0, 3.3), (48.5, -5.0, 2.4), (51.0, -5.0, 2.4), (51.0, -2.2, 2.4), (51.0, -2.2, 14.0), (53.5, -2.2, 14.0), (53.5, -4.2, 14.0),
      (53.5, -4.2, 13.4)], 0.08, C.p_carbon)
line(g800, "L-400-03 Eluted carbon to kiln dewatering screen",
     [(53.5, -5.0, 2.7), (53.5, -5.0, 1.9), (53.5, -0.4, 1.9), (44.6, -0.4, 1.9), (44.6, -0.4, 7.9), (44.6, 6.0, 7.9), (45.2, 6.0, 7.9)],
     0.08, C.p_carbon)
line(g800, "L-400-04 Strip solution BST to heat exchangers", [(60.3, -12.4, 1.3), (57.3, -12.4, 1.3), (57.3, -12.6, 1.8)], 0.08, C.p_sol)
line(g800, "L-400-05 HX to elution heater", [(54.7, -13.6, 1.0), (52.6, -13.6, 1.0)], 0.08, C.p_sol)
line(g800, "L-400-06 Hot strip solution to elution column",
     [(50.0, -13.0, 2.5), (50.0, -13.0, 3.2), (52.3, -13.0, 3.2), (52.3, -6.0, 3.2), (53.0, -5.4, 2.8)], 0.08, C.p_sol)
line(g800, "L-400-07 Pregnant eluate column to HX to PET",
     [(53.9, -5.4, 13.3), (56.6, -5.4, 13.3), (56.6, -5.4, 3.0), (56.6, -12.6, 3.0), (57.0, -12.6, 2.2)], 0.08, C.p_preg)
line(g800, "L-400-08 HX to pregnant eluate tank", [(57.3, -13.6, 1.3), (57.3, -14.4, 1.3), (67.0, -14.4, 1.3), (67.0, -13.75, 1.3)], 0.08,
     C.p_preg)
line(g800, "L-420-01 Pregnant eluate to EW cells",
     [(67.0, -10.3, 2.8), (67.0, -8.0, 2.8), (68.5, -8.0, 2.8), (68.5, -3.4, 2.8), (68.5, -3.4, 2.2)], 0.06, C.p_preg)
line(g800, "L-420-02 EW barren return to BST",
     [(70.2, -3.4, 1.0), (70.2, -3.4, 3.2), (70.2, -8.6, 3.2), (62.0, -8.6, 3.2), (62.0, -10.3, 3.2)], 0.06, C.p_sol)
line(g800, "L-400-09 Cold-cyanide Cu pre-strip to elution column",
     [(58.8, -6.0, 0.9), (57.7, -6.0, 0.9), (57.7, -6.0, 2.6), (54.4, -6.0, 2.6), (54.0, -5.3, 3.0)], 0.06, C.p_cn)
line(g800, "L-400-10 HCl to acid wash column",
     [(58.8, 2.4, 1.2), (57.8, 2.4, 1.2), (57.8, 2.4, 2.6), (49.4, 2.4, 2.6), (49.4, -1.5, 2.6), (49.4, -4.4, 3.4)], 0.05, C.p_acid)
line(g800, "L-410-02 Quench to sizing screen", [(60.5, 6.0, 1.6), (60.5, 6.0, 4.6), (61.6, 8.6, 4.6)], 0.08, C.p_carbon)
line(g800, "L-410-03 Sizing screen O/S to regen carbon tank", [(63.4, 9.0, 3.6), (63.0, 10.6, 3.2)], 0.12, C.p_carbon)

# SART piping
line(g800, "L-600-01 Tails thickener O/F to SART feed tank",
     [(19.7, -29.8, 5.9), (26.4, -29.8, 5.9), (26.4, -28.4, 5.9), (26.4, -28.4, 4.0)], 0.15, C.p_cn)
add(g800, "L-600-02 SART reactor transfer pipes",
    [rod((28.75, -28.0, 3.5), (30.25, -28.0, 3.5), 0.15), rod((33.75, -28.0, 3.8), (35.25, -28.0, 3.8), 0.15)], C.p_cn, 0, "Shaded")
line(g800, "L-600-03 Precipitation reactor to Cu2S thickener",
     [(38.75, -28.0, 3.8), (40.0, -28.0, 3.8), (40.0, -28.0, 6.2), (46.4, -28.0, 6.2), (46.4, -28.0, 5.2)], 0.12, C.p_cuconc)
line(g800, "L-600-04 Cu2S thickener O/F to neutralisation",
     [(44.1, -30.4, 4.2), (41.0, -30.4, 4.2), (41.0, -38.0, 4.2), (38.75, -38.0, 4.2)], 0.12, C.p_cn)
line(g800, "L-600-05 Cu2S thickener U/F to filter press",
     [(47.0, -27.5, 1.3), (47.0, -27.5, 0.7), (49.0, -27.5, 0.7), (49.0, -23.4, 0.7), (50.0, -23.4, 0.7)], 0.08, C.p_cuconc)
line(g800, "L-600-06 Cu2S filter feed", [p_cus, (p_cus[0], p_cus[1], 5.2), (52.3, p_cus[1], 5.2), (52.3, -27.5, 5.2), (52.3, -27.5, 4.6)], 0.08,
     C.p_cuconc)
line(g800, "L-600-07 Neutralised slurry to gypsum thickener",
     [(38.75, -38.6, 3.6), (40.2, -38.6, 3.6), (40.2, -38.6, 6.0), (45.0, -38.6, 6.0), (46.4, -38.4, 4.6)], 0.12, C.p_cn)
line(g800, "L-600-08 Gypsum thickener O/F to regenerated CN tank", [(51.1, -38.0, 4.2), (52.0, -38.0, 4.2)], 0.12, C.p_rcn)
line(g800, "L-600-09 Regenerated NaCN solution recycle to leach",
     [p_rcn, (p_rcn[0], p_rcn[1], T2 + 0.1), (p_rcn[0], -32.9, T2 + 0.1), (42.9, -32.9, T2 + 0.1), (42.9, -6.2, T2 + 0.1), (5.0, -6.2, T2 + 0.1),
      (5.0, 6.0, T2 + 0.1), (5.0, 6.0, 16.0), (5.0, 10.5, 16.0), (5.0, 10.5, 14.0)], 0.12, C.p_rcn)
line(g800, "L-600-10 Gypsum thickener U/F to detox",
     [(47.0, -38.0, 1.3), (47.0, -38.0, 0.6), (47.0, -45.6, 0.6), (-4.4, -45.6, 0.6), (-4.4, -37.6, 0.6), (-4.4, -37.6, 6.9), (-4.6, -37.0, 6.3)],
     0.1, C.p_tails)
line(g800, "L-600-11 NaHS to sulphidisation reactor",
     [(27.7, -36.6, 0.6), (27.9, -36.6, 0.6), (27.9, -36.6, 1.3), (29.0, -36.6, 1.3), (29.0, -36.6, T1 + 0.1), (29.0, -32.1, T1 + 0.1), (31.4, -32.1, T1 + 0.1), (31.4, -28.6, T1 + 0.1),
      (31.4, -28.6, 5.0)], 0.05, C.p_nahs)
line(g800, "L-600-12 Sulphuric acid to acidification reactor",
     [(27.7, -41.5, 0.6), (27.9, -41.5, 0.6), (27.9, -41.5, 1.3), (29.2, -41.5, 1.3), (29.2, -41.5, T1 + 0.1), (29.2, -32.5, T1 + 0.1), (32.6, -32.5, T1 + 0.1), (32.6, -28.6, T1 + 0.1),
      (32.6, -28.6, 5.0)], 0.05, C.p_acid)
line(g800, "L-600-13 Lime to neutralisation reactor", [(32.2, -42.8, 0.6), (36.0, -42.8, 0.6), (36.0, -42.8, 3.0), (36.4, -39.6, 3.0)], 0.06, C.p_lime)
add(g800, "L-600-14 HCN vent ducts to scrubber",
    [polyline([(32, -29.2, 5.0), (32, -29.2, 7.3), (32, -30.8, 7.3)], 0.15), polyline([(37, -29.2, 5.0), (37, -29.2, 7.3), (37, -30.8, 7.3)], 0.15),
     polyline([(37, -36.8, 5.0), (37, -36.8, 7.3), (37, -34.6, 7.3), (31.2, -34.6, 7.3)], 0.15),
     polyline([(45.5, -29.0, 5.0), (45.5, -29.0, 7.3), (45.5, -30.8, 7.3), (31.0, -30.8, 7.3), (31.0, -36.3, 7.3)], 0.18)], C.p_vent, 0, "Shaded")

# ======================================================================================
# 900 BUILDINGS
# ======================================================================================
g900 = group("G900", "900 MCC / control room")
b900 = Bag()
building(g900, b900, "900-BD-001 MCC & control room", -22, -12, -12, -5, 4.5, 0.0, C.mcc, C.roof, pitched=False)
add(g900, "900-BD-001 windows", [cbox(1.6, 0.05, 1.0, (-20 + 3.2 * i, -12.03, 1.6)) for i in range(4)], (0.35, 0.55, 0.75), 0, "Shaded")
add(g900, "900-BD-001 rooftop HVAC", [cbox(1.6, 1.2, 0.9, (-19, -8.5, 4.62)), cbox(1.6, 1.2, 0.9, (-15, -8.5, 4.62))], (0.7, 0.72, 0.75))
equip("900-BD-001", "MCC & control room", "900 Buildings", "10 x 7 m", "")
label(["MCC / CONTROL ROOM"], (-17, -8.5, 8.5), "area")
b900.flush(g900, "900")

# ======================================================================================
# 950 TAILINGS STORAGE FACILITY & WATER MANAGEMENT
# ======================================================================================
g950 = group("G950", "950 Tailings storage facility (TSF) & water management")
b950 = Bag()
A950 = "950 TSF & water"


def rect_wire(r, z):
    pts = [P(r[0], r[1], z), P(r[2], r[1], z), P(r[2], r[3], z), P(r[0], r[3], z)]
    pts.append(pts[0])
    return Part.makePolygon(pts)


def frustum(r_bot, z_bot, r_top, z_top):
    return Part.makeLoft([rect_wire(r_bot, z_bot), rect_wire(r_top, z_top)], True)


def inset(r, d):
    return (r[0] + d, r[1] + d, r[2] - d, r[3] - d)


def rbox(r, z0, z1):
    return box(r[2] - r[0], r[3] - r[1], z1 - z0, (r[0], r[1], z0))


# --- Stage 1 paddock TSF: 600 x 450 m toe, 18 m embankment, 1V:3H downstream, 8 m crest, 1V:2H upstream (HDPE lined)
TOE = (-314.0, -560.0, 286.0, -110.0)
H_T, DS, CW, US, T_LVL = 18.0, 3.0, 8.0, 2.0, 10.0
CR_OUT = inset(TOE, H_T * DS)
CR_IN = inset(TOE, H_T * DS + CW)
FLOOR = inset(TOE, H_T * DS + CW + H_T * US)
outer = frustum(TOE, 0.0, CR_OUT, H_T)
inner = frustum(FLOOR, 0.0, inset(CR_IN, -1.0), H_T + 0.5)
inner_l = frustum(inset(FLOOR, -0.4), -0.4, inset(CR_IN, -1.4), H_T + 0.5)
add(g950, "950-TSF-001 Perimeter embankment (Stage 1, rockfill/earthfill)", outer.cut(inner_l), C.embank)
add(g950, "950-TSF-001 HDPE liner (floor + upstream face)", inner_l.cut(inner).common(rbox(inset(TOE, -5), -1.0, H_T)), C.liner, 0, "Shaded")
add(g950, "950-TSF-001 Crest road", rbox(CR_OUT, H_T, H_T + 0.06).cut(rbox(CR_IN, H_T - 0.1, H_T + 0.2)), C.gravel, 0, "Shaded")
add(g950, "950-TSF-001 Deposited tailings (beach)", inner.common(rbox(inset(TOE, -5), 0.0, T_LVL)), C.tailings, 0, "Shaded")
pond = Part.Face(Part.Wire(Part.Ellipse(P(130.0, -250.0, T_LVL), 60.0 * M, 38.0 * M).toShape())).extrude(V(0, 0, 0.08 * M))
add(g950, "950-TSF-001 Decant (supernatant) pond", pond, C.pond, 15, "Shaded")
cap = (H_T / 3.0) * ((CR_IN[2] - CR_IN[0]) * (CR_IN[3] - CR_IN[1]) + (FLOOR[2] - FLOOR[0]) * (FLOOR[3] - FLOOR[1]) +
                     math.sqrt((CR_IN[2] - CR_IN[0]) * (CR_IN[3] - CR_IN[1]) * (FLOOR[2] - FLOOR[0]) * (FLOOR[3] - FLOOR[1])))
equip("950-TSF-001", "Tailings storage facility, Stage 1 paddock (HDPE lined, underdrained)", A950,
      "600 x 450 m toe, 18 m high, ~%.1f Mm3" % (cap / 1e6), "~%.0f years at 0.97 Mtpa, 1.35 t/m3" % (cap * 1.35 / 0.97e6))

# --- tailings disposal pumps (at detox) and delivery pipeline up the north face
td1 = hpump(g950, b950, "950-PP-001", "Tailings disposal pump (duty)", -11.2, -36.0, 180, 0.9, A950, "detoxified tails to TSF")
hpump(g950, b950, "950-PP-002", "Tailings disposal pump (standby)", -11.2, -38.0, 180, 0.9, A950, "standby")
line(g950, "L-950-01 Detox tank to tailings pumps", [(-8.6, -36.0, 0.8), (-10.6, -36.0, 0.8)], 0.2, C.p_tails)
line(g950, "L-950-02 Tailings delivery pipeline to TSF", [td1, (td1[0], td1[1], 1.8), (-14.6, td1[1], 1.8), (-14.6, -109.5, 1.0),
                                                          (-14.6, -164.0, 18.6), (-14.6, -170.0, 18.6)], 0.2, C.p_tails)
RM = inset(TOE, H_T * DS + 6.0)          # ring main line on the crest, 2 m in from the inner crest edge
line(g950, "L-950-03 Spigot ring main (north, west and south crest)",
     [(-14.6, RM[3], 18.6), (RM[0], RM[3], 18.6), (RM[0], RM[1], 18.6), (150.0, RM[1], 18.6)], 0.2, C.p_tails)
sp = []
for yy in range(-200, -481, -40):
    sp.append(polyline([(RM[0] + 0.3, yy, 18.4), (FLOOR[0] - (T_LVL - 0.3) * US + 0.5, yy, T_LVL + 0.3)], 0.08))
for xx in range(-230, 131, 40):
    sp.append(polyline([(xx, RM[1] + 0.3, 18.4), (xx, FLOOR[1] - (T_LVL - 0.3) * US + 0.5, T_LVL + 0.3)], 0.08))
add(g950, "950 tailings spigots (west & south)", sp, C.p_tails, 0, "Shaded")
equip("950-PL-001", "Tailings pipeline, crest ring main and spigots", A950, "DN250 HDPE, spigots @ 40 m", "sub-aerial deposition")
# --- decant barge, floating return line, return water pond
add(g950, "950-BG-001 Decant pump barge", [cbox(6.0, 4.0, 1.0, (130.0, -240.0, T_LVL)), cbox(2.0, 1.6, 1.2, (130.0, -240.0, T_LVL + 1.0))], C.barge)
add(g950, "950-BG-001 barge pump motor", cyl(0.35, 1.0, (130.0, -239.0, T_LVL + 2.2)), C.motor)
equip("950-BG-001", "Decant pump barge", A950, "2 x 75 kW submersible", "supernatant return water")
crest_n_in = CR_IN[3]
line(g950, "L-950-04 Decant return line (floating, then over north embankment)",
     [(130.0, -238.0, T_LVL + 0.6), (130.0, crest_n_in - (H_T - T_LVL) * US, T_LVL + 0.6), (130.0, crest_n_in, H_T + 0.6), (130.0, CR_OUT[3], H_T + 0.6),
      (130.0, TOE[3], 0.6), (130.0, -106.0, 0.6), (130.0, -106.0, 3.8), (130.0, -96.0, 3.8), (130.0, -96.0, 2.4)], 0.18, C.p_sol)
RWP_T = (106.0, -104.0, 174.0, -71.0)
rw_out = frustum(RWP_T, 0.0, inset(RWP_T, 3.0), 3.0)
rw_in = frustum(inset(RWP_T, 12.0), -1.0, inset(RWP_T, 5.0), 3.2)
rw_inl = frustum(inset(RWP_T, 11.7), -1.3, inset(RWP_T, 4.7), 3.2)
add(g950, "950-PD-001 Return water pond berm", rw_out.cut(rw_inl), C.embank)
add(g950, "950-PD-001 Return water pond HDPE liner", rw_inl.cut(rw_in).common(rbox(RWP_T, -2.0, 3.0)), C.liner, 0, "Shaded")
add(g950, "950-PD-001 Return water", rw_in.common(rbox(RWP_T, -1.0, 2.2)), C.pond, 15, "Shaded")
equip("950-PD-001", "Return water pond (HDPE lined)", A950, "68 x 33 m, ~3,000 m3", "TSF decant + underdrain water")
# SX emergency spill pond south of the SX slab and road (rev: SX containment)
SXP_T = (-94.0, -84.0, -66.0, -66.0)
sx_out = frustum(SXP_T, 0.0, inset(SXP_T, 2.0), 1.8)
sx_in = frustum(inset(SXP_T, 6.0), -1.0, inset(SXP_T, 3.0), 2.0)
sx_inl = frustum(inset(SXP_T, 5.7), -1.3, inset(SXP_T, 2.7), 2.0)
add(g260, "260-PD-001 SX emergency pond berm", sx_out.cut(sx_inl), C.embank)
add(g260, "260-PD-001 SX emergency pond HDPE liner", sx_inl.cut(sx_in).common(rbox(SXP_T, -1.5, 1.8)), C.liner, 0, "Shaded")
equip("260-PD-001", "SX emergency spill pond (HDPE lined)", "260 SX-EW", "28 x 18 m, ~400 m3 to 0.5 m freeboard", "SX bund spills + fire water")
line(g800, "L-260-13 SX bund sump to emergency pond (buried under the road)",
     [(-52.5, -56.5, 1.1), (-52.5, -58.4, 1.1), (-52.5, -58.4, -0.8), (-52.5, -70.0, -0.8), (-64.0, -70.0, -0.8), (-64.0, -70.0, 2.4),
      (-70.5, -70.0, 2.4), (-70.5, -70.0, 1.6)], 0.1, C.p_org)
rw1 = hpump(g950, b950, "950-PP-010", "Return water pump (duty)", 130.0, -69.0, 90, 0.9, A950, "return water to process water tank")
hpump(g950, b950, "950-PP-011", "Return water pump (standby)", 134.0, -69.0, 90, 0.9, A950, "standby")
line(g950, "L-950-05 Return water to process water tank",
     [rw1, (rw1[0], rw1[1], 1.6), (rw1[0], -52.0, 1.6), (73.0, -52.0, 1.6), (73.0, -52.0, 6.6), (73.0, -43.0, 6.6), (73.0, -43.0, 6.0)], 0.15, C.p_sol)
# --- underdrain / seepage collection sump
add(g950, "950-SP-001 Underdrain & seepage collection sump", [cbox(3.0, 3.0, 2.0, (60.0, -104.0, -0.5)), cyl(0.3, 0.9, (60.0, -104.0, 1.5))], C.concrete)
line(g950, "L-950-06 Underdrain water to return water pond",
     [(61.6, -104.0, 1.0), (61.6, -106.5, 1.0), (114.0, -106.5, 1.0), (114.0, -106.5, 3.8), (118.0, -92.0, 3.8), (118.0, -92.0, 2.4)], 0.1, C.p_sol)
equip("950-SP-001", "Underdrain / seepage collection sump + pump", A950, "", "toe drain & underdrain recovery")
# --- monitoring bores
mb = []
for i, (bx, by) in enumerate(((-150, -100), (40, -100), (-150, -572), (150, -572), (-328, -250), (-328, -420), (298, -250), (298, -420))):
    mb += [cyl(0.15, 1.0, (bx, by, 0)), cbox(0.6, 0.6, 0.15, (bx, by, -0.05))]
add(g950, "950-MB-001..008 Groundwater monitoring bores", mb, (0.85, 0.20, 0.15))
equip("950-MB-001", "Groundwater monitoring bores (8)", A950, "", "seepage monitoring")
# --- process water tank and supply to grinding / flotation
add(g950, "950-TK-010 Process water tank", [cyl(5.0, 6.0, (71.0, -40.0, 0.3)), cone(5.0, 0.4, 0.6, (71.0, -40.0, 6.3))], C.tank_rg)
b950.put("conc", cyl(5.3, 0.3, (71.0, -40.0, 0)))
ladder(b950, 71.0, -34.75, 0.0, 6.3, 90)
equip("950-TK-010", "Process water tank", A950, "D10 x H6 m, ~450 m3", "return + raw make-up water")
pw = hpump(g950, b950, "950-PP-020", "Process water pump (duty)", 68.0, -47.5, 0, 0.8, A950, "process water to grinding & flotation")
hpump(g950, b950, "950-PP-021", "Process water pump (standby)", 72.5, -47.5, 0, 0.8, A950, "standby")
line(g950, "L-950-07 Process water to grinding & flotation",
     [pw, (pw[0], pw[1], 2.2), (83.0, pw[1], 2.2), (83.0, 57.6, 2.2), (-25.0, 57.6, 2.2), (-25.0, 63.1, 2.2)], 0.15, C.p_water)
label(["TAILINGS STORAGE FACILITY (950)", "Stage 1: 18 m embankment, HDPE lined"], (-14.0, -335.0, 30.0), "area")
label(["Decant pond", "+ pump barge"], (130.0, -250.0, 16.0))
label(["Spigot ring main", "(west & south crest)"], (RM[0], -330.0, 24.0))
label(["RETURN WATER POND", "950-PD-001"], (140.0, -87.5, 7.0), "area")
label(["950-TK-010", "Process water tank"], (71.0, -40.0, 10.0))
b950.flush(g950, "950")

# ======================================================================================
# 720 CENTRAL REAGENT PREPARATION & DOSING  /  810 WATER SERVICES  (NE services zone)
# ======================================================================================
g720 = group("G720", "720 Reagent preparation & distribution (flocculant, PAX, MIBC, CuSO4, antiscalant)")
b720 = Bag()
A720 = "720 Reagents"
add(g_site, "Slab L reagents & water services", box(34.7, 27.0, 0.3, (47.5, 29.0, -0.3)), C.concrete, 0, None)
building(g720, b720, "720-BD-001 Reagent shed", 48.5, 42.5, 69.5, 55.5, 9.0, 1.5, C.bldg, C.roof, 75, 55, open_side="S")
bund(b720, 48.8, 42.8, 69.2, 55.2, 0.6)
equip("720-BD-001", "Reagent shed (open south side, bunded floor)", A720, "21 x 13 m", "reagent make-up & dosing")


def plain_tank(grp, bag, tag, desc, x, y, D, H, col, area, size=None, service=""):
    add(grp, "%s %s" % (tag, desc), [cyl(D / 2.0, H, (x, y, 0.3)), cone(D / 2.0, 0.2, 0.3, (x, y, H + 0.3))], col)
    bag.put("conc", cyl(D / 2.0 + 0.25, 0.3, (x, y, 0)))
    equip(tag, desc, area, size or ("D%.1f x H%.1f m" % (D, H)), service)


# flocculant
agitated_tank(g720, b720, "720-TK-001", "Flocculant mixing tank", 51.5, 52.0, 0.3, 3.0, 3.2, C.tank_rg, (0.92, 0.88, 0.90), n_imp=1,
              area=A720, service="0.5% flocculant make-up")
plain_tank(g720, b720, "720-TK-002", "Flocculant storage / dosing tank", 51.5, 46.0, 3.4, 3.8, C.tank_rg, A720, service="aged flocculant 0.25-0.5%")
fh = [hopper(55.0, 53.8, 4.0, 1.4, 1.4, 2.8, 0.3, 0.3), rod((55.0, 53.8, 2.8), (52.4, 52.4, 3.9), 0.1)]
add(g720, "720-HP-001 Flocculant powder hopper, screw feeder & wetting head", fh, C.steel)
add(g720, "720-HP-001 flocculant bulk bag", cbox(1.0, 1.0, 1.0, (55.0, 53.8, 4.1)), C.bag)
b720.put("steel", [ibeam((55.0 + sx * 0.75, 53.8 + sy * 0.75, 0), (55.0 + sx * 0.75, 53.8 + sy * 0.75, 4.05), 0.12, 0.12) for sx in (-1, 1) for sy in (-1, 1)])
equip("720-HP-001", "Flocculant powder make-up (bulk bag, screw feeder, wetting head)", A720, "", "powder flocculant")
# PAX collector
agitated_tank(g720, b720, "720-TK-011", "PAX collector mixing tank", 59.5, 52.0, 0.3, 2.8, 3.0, C.tank_rg, (0.90, 0.85, 0.55), n_imp=1,
              area=A720, service="10% PAX solution make-up")
plain_tank(g720, b720, "720-TK-012", "PAX collector storage tank", 59.5, 46.0, 3.0, 3.5, C.tank_rg, A720, service="xanthate collector")
add(g720, "720-BB-011 PAX bulk bag breaker & hoist frame", [cbox(1.4, 1.4, 1.0, (63.6, 53.8, 0)), ibeam((62.6, 53.8, 0), (62.6, 53.8, 5.5), 0.25, 0.2),
                                                            ibeam((64.6, 53.8, 0), (64.6, 53.8, 5.5), 0.25, 0.2), ibeam((62.6, 53.8, 5.5), (64.6, 53.8, 5.5), 0.25, 0.2),
                                                            cbox(1.0, 1.0, 1.0, (63.6, 53.8, 2.8))], C.steel)
equip("720-BB-011", "PAX bulk bag breaker", A720, "", "")
# MIBC frother, CuSO4, antiscalant
plain_tank(g720, b720, "720-TK-021", "MIBC frother storage tank", 64.0, 46.0, 2.2, 2.6, C.tank_rg, A720, service="frother (neat)")
agitated_tank(g720, b720, "720-TK-031", "Copper sulphate mixing tank", 67.2, 51.6, 0.3, 2.2, 2.6, C.tank_rg, (0.35, 0.60, 0.90), n_imp=1,
              area=A720, service="CuSO4 catalyst for SO2/air detox")
add(g720, "720-IB-041 Antiscalant IBCs", [cbox(1.1, 1.1, 1.2, (67.6, 46.6, 0)), cbox(1.1, 1.1, 1.2, (67.6, 45.0, 0))], (0.92, 0.92, 0.92))
equip("720-IB-041", "Antiscalant IBCs (2 x 1 m3)", A720, "", "scale control in process / return water")
# dosing pump skid
add(g720, "720-SK-001 Dosing pump skid base", cbox(18.6, 1.0, 0.25, (59.1, 49.0, 0)), C.steel)
dp = {}
for key, tag, desc, x in (("cuso4", "720-PP-031", "CuSO4 dosing pump", 50.8), ("flocS", "720-PP-002", "Flocculant dosing pump (tails/SART thickeners)", 52.6),
                          ("flocN", "720-PP-001", "Flocculant dosing pump (conc, leach feed, CCD thickeners)", 53.6),
                          ("pax", "720-PP-011", "PAX collector dosing pump", 57.0), ("mibc", "720-PP-021", "MIBC frother dosing pump", 61.6),
                          ("anti", "720-PP-041", "Antiscalant dosing pump", 66.6)):
    dp[key] = hpump(g720, b720, tag, desc, x, 49.0, 90, 0.35, A720, "metering / progressive cavity")
add(g720, "720-SP-001 Reagent area sump & pump", [cbox(1.2, 1.2, 0.6, (49.6, 43.6, -0.4)), cyl(0.15, 0.9, (49.6, 43.6, 0.2))], C.concrete)
label(["REAGENTS (720)", "floc, PAX, MIBC, CuSO4"], (59.0, 49.0, 13.0), "area")
b720.flush(g720, "720")

# ---------------------------------------------------------------- 810 water services
g810 = group("G810", "810 Water services (raw, fire, gland seal, potable, process water ring)")
b810 = Bag()
A810 = "810 Water services"
add(g810, "810-TK-001 Raw water tank (incl. fire water reserve)", [cyl(5.5, 8.0, (76.0, 50.0, 0.3)), cone(5.5, 0.4, 0.6, (76.0, 50.0, 8.3))], C.tank_rg)
b810.put("conc", cyl(5.8, 0.3, (76.0, 50.0, 0)))
ladder(b810, 76.0, 55.75, 0.0, 8.3, 90)
equip("810-TK-001", "Raw water tank (bottom 300 m3 reserved for fire water)", A810, "D11 x H8 m, ~750 m3", "bore field raw water")
building(g810, b810, "810-BD-001 Fire pump house", 71.0, 37.0, 81.5, 42.5, 4.0, 0.0, C.mcc, C.roof, 55, 0, pitched=False)
fp1 = hpump(g810, b810, "810-PP-001", "Electric fire pump", 73.0, 39.75, 0, 1.0, A810, "fire water, 250 m3/h @ 100 m")
fp2 = hpump(g810, b810, "810-PP-002", "Diesel fire pump", 76.4, 39.75, 0, 1.0, A810, "fire water, 250 m3/h @ 100 m (standby)")
add(g810, "810-EN-002 Diesel engine for fire pump", cbox(2.0, 1.1, 1.3, (79.2, 39.75, 0.3)), (0.85, 0.15, 0.10))
hpump(g810, b810, "810-PP-003", "Fire jockey pump", 80.4, 38.0, 0, 0.45, A810, "keeps fire main pressurised")
line(g810, "L-810-01 Fire pump suction header (from raw water tank)", [(76.0, 44.4, 0.8), (76.0, 42.0, 0.8), (72.6, 42.0, 0.8), (72.6, 39.75, 0.85)], 0.2,
     C.p_raw)
line(g810, "L-810-02 Fire pump discharge to buried ring main",
     [(fp1[0], fp1[1], fp1[2]), (fp1[0], 41.6, fp1[2]), (82.0, 41.6, fp1[2]), (82.0, 41.6, -1.2), (89.5, 41.6, -1.2)], 0.2, C.p_fire)
plain_tank(g810, b810, "810-TK-002", "Gland seal water tank", 73.5, 32.5, 3.5, 4.0, C.tank_rg, A810, service="filtered raw water for pump glands")
gs = hpump(g810, b810, "810-PP-010", "Gland seal water pump (duty)", 76.8, 31.2, 0, 0.6, A810, "gland water to slurry pumps")
hpump(g810, b810, "810-PP-011", "Gland seal water pump (standby)", 76.8, 33.6, 0, 0.6, A810, "standby")
add(g810, "810-WT-001 Potable water treatment plant (containerised)", [cbox(6.1, 2.4, 2.6, (57.0, 35.0, 0.15)), cbox(2.0, 0.05, 0.9, (57.0, 33.78, 1.3))],
    (0.85, 0.90, 0.95))
equip("810-WT-001", "Potable water treatment plant (containerised UF/RO + chlorination)", A810, "20 ft container", "potable water")
plain_tank(g810, b810, "810-TK-003", "Potable water tank", 63.5, 35.0, 3.0, 3.2, (0.75, 0.88, 0.95), A810, service="safety showers, buildings")
# raw water supply and make-up to the process water tank
line(g810, "L-810-03 Raw water from bore field", [(300.0, 49.0, 0.6), (89.5, 49.0, 0.6), (89.5, 49.0, -0.9), (83.6, 49.0, -0.9), (83.6, 49.0, 0.6),
                                                   (81.3, 49.0, 0.6)], 0.2, C.p_raw)
label("FROM BORE FIELD (raw water)", (292.0, 49.0, 3.0), "area")
line(g810, "L-810-04 Raw water make-up to process water tank (buried)",
     [(76.0, 44.6, 0.5), (76.0, 43.8, -1.2), (79.0, 43.8, -1.2), (79.0, -40.0, -1.2), (76.4, -40.0, -1.2), (76.4, -40.0, 6.6), (75.0, -40.0, 6.6),
      (75.0, -40.0, 6.0)], 0.15, C.p_raw)
# gland seal water distribution (on PR-05)
line(g810, "L-810-05 Gland seal water to grinding pumps",
     [gs, (gs[0], gs[1], 4.7), (70.0, gs[1], 4.7), (70.0, 57.7, 4.7), (-23.0, 57.7, 4.7), (-23.0, 57.7, 6.0), (-23.0, 74.0, 6.0), (-31.6, 74.0, 6.0),
      (-31.6, 74.0, 1.8)], 0.05, C.p_gland)
line(g810, "L-810-06 Gland seal water to flotation tails pumps",
     [(-4.4, 57.7, 4.7), (-4.4, 57.7, 8.0), (-4.4, 38.4, 8.0), (-4.4, 38.4, 1.4), (-3.1, 37.6, 1.0)], 0.05, C.p_gland)
# process water ring extensions (SAG feed, cyclone pumpbox, flotation launder sprays)
line(g810, "L-810-07 Process water header in mill building (SAG feed chute)",
     [(-25.0, 63.1, 2.2), (-25.0, 63.1, 14.0), (-48.0, 63.1, 14.0), (-48.0, 80.0, 14.0), (-50.6, 81.0, 10.0)], 0.12, C.p_water)
line(g810, "L-810-08 Process water to cyclone feed pumpbox", [(-36.3, 63.1, 14.0), (-36.3, 76.0, 14.0), (-36.3, 76.0, 2.8)], 0.1, C.p_water)
sprays = [polyline([(-20.0, 57.6, 2.2), (-20.0, 56.0, 2.2), (-20.0, 56.0, 8.8), (-20.0, 45.6, 8.8)], 0.08), polyline([(-37.0, 45.6, 8.8), (-5.5, 45.6, 8.8)], 0.08)]
for i, x in enumerate(RX):
    sprays.append(polyline([(x, 45.6, 8.8), (x, 44.2, 2.05 - 0.25 * i + 3.2 + 0.4)], 0.04))
add(g810, "L-810-09 Process water to flotation launder sprays", sprays, C.p_water, 0, "Shaded")
# buried fire water ring main + hydrants
ring = [(-100.0, -58.8, -1.2), (89.5, -58.8, -1.2), (89.5, 100.0, -1.2), (-100.0, 100.0, -1.2), (-100.0, -58.8, -1.2)]
lats = [[(-100.0, 76.0, -1.2), (-62.0, 76.0, -1.2)], [(38.0, -58.8, -1.2), (38.0, -15.0, -1.2)], [(8.0, 100.0, -1.2), (8.0, 36.0, -1.2)],
        [(89.5, -16.0, -1.2), (60.0, -16.0, -1.2)], [(-100.0, -36.0, -1.2), (-48.0, -36.0, -1.2)]]
add(g810, "810-FM-001 Fire water ring main & laterals (buried, HDPE)", [polyline(ring, 0.15)] + [polyline(l_, 0.1) for l_ in lats], C.p_fire, 0, "Shaded")
hyd_pts = [(-90, 100), (-45, 100), (0, 100), (45, 100), (89.5, 60), (89.5, 20), (89.5, -20), (60, -58.8), (20, -58.8), (-20, -58.8), (-60, -58.8),
           (-100, -40), (-100, 0), (-100, 40), (-62, 76), (38, -15), (8, 36), (60, -16), (-48, -36)]
hyd = []
for (hx, hy) in hyd_pts:
    hyd += [rod((hx, hy, -1.2), (hx, hy, 0.0), 0.1), cyl(0.16, 0.9, (hx, hy, 0.0)), cyl(0.2, 0.12, (hx, hy, 0.9)),
            rod((hx - 0.28, hy, 0.6), (hx + 0.28, hy, 0.6), 0.06)]
add(g810, "810-HY Fire hydrants (%d)" % len(hyd_pts), hyd, C.p_fire)
equip("810-FM-001", "Fire water ring main (buried) with %d hydrants" % len(hyd_pts), A810, "DN200 HDPE", "site fire protection")
# safety showers / eyewash stations
sh = []
for (sx_, sy_) in ((68.6, 43.4), (27.6, 10.2), (-78.8, 15.0), (29.6, -39.8), (57.4, -9.2), (-57.0, -33.0), (-11.0, -4.2), (-18.6, 62.4)):
    sh += [cbox(0.6, 0.6, 0.05, (sx_, sy_, 0)), cyl(0.04, 2.4, (sx_, sy_, 0)), rod((sx_, sy_, 2.4), (sx_ + 0.4, sy_, 2.4), 0.03),
           cyl(0.16, 0.06, (sx_ + 0.4, sy_, 2.3)), rod((sx_, sy_, 1.0), (sx_ + 0.3, sy_, 1.0), 0.03), cyl(0.18, 0.08, (sx_ + 0.35, sy_, 1.0))]
add(g810, "810-SS Safety showers & eyewash stations (8)", sh, C.shower)
equip("810-SS", "Safety showers & eyewash stations (8)", A810, "tempered potable water", "reagent, acid, cyanide & SX areas")
label(["WATER SERVICES (810)", "raw / fire / gland / potable"], (76.0, 44.0, 14.0), "area")
label("810-TK-001 Raw water", (76.0, 50.0, 10.5))
b810.flush(g810, "810")

# ---------------------------------------------------------------- reagent distribution racks & dosing lines
g820 = group("G820", "820 Services racks PR-05 / PR-06 & reagent dosing lines")
b820 = Bag()
rack(b820, (-82.0, 57.3), (81.0, 57.3), 1.5, (4.5,), 6.04)          # PR-05 services rack along the north road
rack(b820, (50.0, 30.5), (50.0, 10.8), 1.6, (6.6,), 6.6)            # PR-06 link to PR-03
rack(b820, (42.5, -33.0), (42.5, 10.8), 2.0, (7.7,), 6.3, z0=T2, footings=False)  # PR-02 reagent tier (column extensions)
equip("800-PR-005", "Services pipe rack (reagents, gland water)", "800 Piping", "1-tier, 163 m", "")
equip("800-PR-006", "Reagent link rack (services zone to PR-03)", "800 Piping", "1-tier, 20 m", "")
for (xx, yy) in ((-81.0, 50.0), (-81.0, 38.0), (-81.0, 30.0), (-81.0, 10.0), (-81.0, -5.0)):
    b820.put("steel", [ibeam((xx, yy, 0), (xx, yy, 8.25), 0.2, 0.2), ibeam((xx - 0.6, yy, 8.3), (xx + 0.6, yy, 8.3), 0.12, 0.08)])
b820.flush(g820, "820")
fN, fS, cu, px, mb = dp["flocN"], dp["flocS"], dp["cuso4"], dp["pax"], dp["mibc"]
line(g820, "L-720-01 Flocculant main north (PR-05) to CCD thickeners",
     [fN, (fN[0], fN[1], 4.7), (fN[0], 56.8, 4.7), (-81.0, 56.8, 4.7), (-81.0, 56.8, 8.4), (-81.0, -13.6, 8.4), (-72.4, -13.6, 8.4), (-72.7, -13.6, 6.2)],
     0.05, C.p_floc)
add(g820, "L-720-02 Flocculant branches (Cu conc, leach feed, CCD1, CCD2 thickeners)",
    [polyline([(13.4, 56.8, 4.7), (13.4, 56.8, 6.6), (13.4, 40.8, 6.6), (12.6, 40.4, 5.2)], 0.05),
     polyline([(-27.0, 56.8, 4.7), (-27.0, 56.8, 8.6), (-27.0, 13.6, 8.6), (-27.5, 13.6, 7.0)], 0.05),
     polyline([(-81.0, 12.8, 8.4), (-54.0, 12.8, 8.4), (-54.0, 3.4, 8.4), (-54.2, 3.4, 6.2)], 0.05),
     polyline([(-81.0, 4.0, 8.4), (-72.7, 4.0, 8.4), (-72.7, 4.0, 6.2)], 0.05)], C.p_floc, 0, "Shaded")
line(g820, "L-720-03 Flocculant main south (PR-06/03/02/04) to gypsum thickener",
     [fS, (fS[0], fS[1], 7.6), (fS[0], 31.0, 7.6), (50.4, 31.0, 7.6), (50.4, 31.0, 6.7), (50.4, 10.4, 6.7), (42.9, 10.4, 6.7), (42.9, 10.4, 7.8),
      (42.9, -33.3, 7.8), (42.9, -33.3, 6.7), (49.0, -33.3, 6.7), (49.0, -37.0, 6.7), (47.6, -37.4, 5.6)], 0.05, C.p_floc)
add(g820, "L-720-04 Flocculant branches (Cu2S and tails thickeners)",
    [polyline([(47.6, -33.3, 6.7), (47.6, -33.3, 7.6), (47.6, -28.4, 7.6), (47.6, -28.4, 5.2)], 0.05),
     polyline([(42.9, -33.3, 6.7), (25.4, -33.3, 6.7), (25.4, -33.3, 7.6), (25.4, -30.6, 7.6), (11.4, -30.6, 7.6), (11.4, -31.4, 7.0)], 0.05)],
    C.p_floc, 0, "Shaded")
line(g820, "L-720-05 PAX collector to flotation conditioners",
     [px, (px[0], px[1], 4.7), (px[0], 57.1, 4.7), (-44.0, 57.1, 4.7), (-44.0, 57.1, 6.2), (-44.0, 43.2, 6.2), (-43.7, 43.3, 4.6)], 0.04, C.p_pax)
line(g820, "L-720-06 PAX collector to sulphidisation conditioner", [(-0.2, 57.1, 4.7), (-0.2, 57.1, 4.0), (-0.2, 53.3, 4.0)], 0.04, C.p_pax)
line(g820, "L-720-07 MIBC frother to rougher cell 1",
     [mb, (mb[0], mb[1], 4.7), (mb[0], 57.4, 4.7), (-37.6, 57.4, 4.7), (-37.6, 57.4, 6.8), (-37.6, 43.3, 6.8), (-37.6, 43.3, 5.0)], 0.04, C.p_mibc)
line(g820, "L-720-08 CuSO4 to cyanide detox tank",
     [cu, (cu[0], cu[1], 7.2), (cu[0], 31.0, 7.2), (49.6, 31.0, 7.2), (49.6, 31.0, 6.7), (49.6, 11.2, 6.7), (42.1, 11.2, 6.7), (42.1, 11.2, 7.8),
      (42.1, -32.1, 7.8), (42.1, -32.1, 6.7), (24.8, -32.1, 6.7), (24.8, -45.2, 6.7), (24.8, -45.2, 7.0), (-7.4, -45.2, 7.0), (-7.4, -37.8, 7.0),
      (-7.4, -37.8, 6.0)], 0.04, C.p_cuso4)
label("PR-05 services rack", (20.0, 57.3, 7.0))

# ======================================================================================
# 850 MAIN SUBSTATION (132/11 kV) & POWER DISTRIBUTION
# ======================================================================================
g850 = group("G850", "850 Main substation 132/11 kV & power distribution")
b850 = Bag()
A850 = "850 Power"
add(g_site, "Substation yard gravel", box(41.0, 41.0, 0.3, (119.5, 3.5, -0.3)), C.gravel, 0, "Shaded")
add(g_site, "Substation access road", box(32.0, 3.0, 0.18, (88.0, 13.0, -0.3)), C.road, 0, "Shaded")
HVS, INS, CND = [], [], []                  # galvanised steel, porcelain insulators, conductors


def insulator(x, y, z0, h, r):
    parts = [cyl(r, h, (x, y, z0))]
    zz = z0 + 0.15
    while zz < z0 + h - 0.1:
        parts.append(cyl(r + 0.11, 0.04, (x, y, zz)))
        zz += 0.28
    return parts


def post(x, y, h_struct=2.5, h_ins=2.0, r=0.14):
    HVS.append(ibeam((x, y, 0), (x, y, h_struct), 0.25, 0.25))
    b850.put("conc", cbox(0.7, 0.7, 0.3, (x, y, -0.1)))
    INS.extend(insulator(x, y, h_struct, h_ins, r))
    return h_struct + h_ins


def disconnector(x, y):
    t = post(x - 0.6, y)
    post(x + 0.6, y)
    CND.append(rod((x - 0.6, y, t + 0.05), (x + 0.6, y, t + 0.05), 0.05))
    HVS.append(cbox(0.4, 0.3, 0.5, (x - 0.6, y + 0.35, 1.0)))
    return t + 0.05


def breaker(x, y):
    HVS.append(ibeam((x, y, 0), (x, y, 2.2), 0.3, 0.3))
    b850.put("conc", cbox(0.9, 0.9, 0.3, (x, y, -0.1)))
    HVS.append(cbox(0.7, 0.55, 0.8, (x, y + 0.45, 1.0)))
    INS.extend(insulator(x, y, 2.2, 3.2, 0.28))
    HVS.append(cyl(0.34, 0.3, (x, y, 5.4)))
    return 5.7


def instr(x, y, h_body, r_body):
    HVS.append(ibeam((x, y, 0), (x, y, 2.5), 0.25, 0.25))
    b850.put("conc", cbox(0.7, 0.7, 0.3, (x, y, -0.1)))
    INS.extend(insulator(x, y, 2.5, h_body, r_body))
    HVS.append(cyl(r_body + 0.05, 0.25, (x, y, 2.5 + h_body)))
    return 2.75 + h_body


DY = (-2.5, 0.0, 2.5)
# --- line gantry (east side) with earth peaks
for yy in (18.0, 30.0):
    HVS.append(cbox(0.6, 0.6, 15.0, (157.0, yy, 0)))
    HVS.append(cyl(0.08, 2.5, (157.0, yy, 15.0)))
    b850.put("conc", cbox(1.4, 1.4, 0.4, (157.0, yy, -0.2)))
HVS.append(cbox(0.6, 12.6, 0.8, (157.0, 24.0, 14.6)))
equip("850-GY-001", "132 kV line termination gantry", A850, "15 m portal, 12 m span", "")
# --- incoming bay: CVT, surge arrester, line disconnector, line breaker
for dy in DY:
    y = 24.0 + dy
    CND.append(rod((157.0, y, 14.55), (156.0, y, 14.55), 0.05))
    INS.append(cyl(0.12, 1.4, (156.7, y, 13.15)))
    t_cvt = instr(154.0, y, 3.0, 0.3)
    t_sa = instr(152.5, y, 2.0, 0.18)
    t_ds = disconnector(150.0, y)
    t_cb = breaker(146.5, y)
    CND.extend(polyline([(156.0, y, 13.2), (154.0, y, t_cvt), (152.5, y, t_sa), (150.6, y, t_ds), (149.4, y, t_ds), (146.5, y, t_cb)], 0.05))
equip("850-CVT-001", "132 kV capacitive voltage transformers (3)", A850, "", "metering / protection")
equip("850-SA-001", "132 kV surge arresters (3 per bay)", A850, "", "")
equip("850-DS-001", "132 kV motorised disconnectors (line + 2 transformer bays)", A850, "1,250 A", "")
equip("850-CB-001", "132 kV SF6 circuit breakers (line + 2 transformer bays)", A850, "1,250 A, 31.5 kA", "")
# --- 132 kV tubular busbar along y (phases separated in x)
BBX = (142.0, 143.25, 144.5)
for k, bx in enumerate(BBX):
    for yy in (10.0, 17.0, 24.0, 31.0, 38.0):
        HVS.append(ibeam((bx, yy, 0), (bx, yy, 4.6), 0.25, 0.25))
        b850.put("conc", cbox(0.6, 0.6, 0.3, (bx, yy, -0.1)))
        INS.extend(insulator(bx, yy, 4.6, 2.5, 0.13))
    CND.append(rod((bx, 9.6, 7.25), (bx, 38.4, 7.25), 0.07))
    CND.append(rod((146.5, 24.0 + DY[k], 5.7), (bx, 24.0 + DY[k], 7.25), 0.04))
equip("850-BB-001", "132 kV single busbar (tubular aluminium)", A850, "28 m", "")


def main_tx(tag, yc):
    b850.put("conc", [box(8.0, 7.0, 0.3, (123.5, yc - 3.5, -0.1)),
                      box(8.0, 0.25, 0.6, (123.5, yc - 3.5, 0)), box(8.0, 0.25, 0.6, (123.5, yc + 3.25, 0)),
                      box(0.25, 7.0, 0.6, (123.5, yc - 3.5, 0)), box(0.25, 7.0, 0.6, (131.25, yc - 3.5, 0))])
    tank = [cbox(5.0, 3.6, 4.0, (127.5, yc, 0.6)), cbox(0.8, 2.4, 1.2, (124.6, yc, 2.6))]
    for i in range(8):
        for sd in (-1, 1):
            tank.append(cbox(0.08, 1.0, 3.0, (125.4 + i * 0.6, yc + sd * 2.3, 1.0)))
    tank.append(Part.makeCylinder(0.55 * M, 3.0 * M, P(126.0, yc - 1.5, 5.6), V(0, 1, 0)))
    tank += [ibeam((126.0, yc + sd * 1.2, 4.6), (126.0, yc + sd * 1.2, 5.1), 0.12, 0.12) for sd in (-1, 1)]
    add(g850, "%s Main power transformer 132/11 kV 20 MVA ONAN" % tag, tank, C.txf)
    bus = []
    for k, dy in enumerate(DY):
        y = yc + dy * 0.48
        bus.append(rod((129.6, y, 4.6), (130.4, y, 7.0), 0.14))
        for j in range(5):
            bus.append(cyl(0.24, 0.04, (129.6 + 0.13 * (j + 1), y, 4.9 + 0.4 * j)))
    INS.extend(bus)
    for dy in DY:
        y = yc + dy
        t_ds = disconnector(139.0, y)
        t_cb = breaker(135.5, y)
        t_ct = instr(133.0, y, 2.0, 0.35)
        CND.extend(polyline([(BBX[DY.index(dy)], y, 7.25), (139.6, y, t_ds), (138.4, y, t_ds), (135.5, y, t_cb),
                             (133.0, y, t_ct), (130.4, yc + dy * 0.48, 7.0)], 0.04))
    add(g850, "%s neutral earthing resistor" % tag, [cbox(1.2, 1.0, 1.4, (122.4, yc + 2.6, 0.6))] , C.galv)
    b850.put("steel", [ibeam((122.4 + sx * 0.5, yc + 2.6 + sy * 0.4, 0), (122.4 + sx * 0.5, yc + 2.6 + sy * 0.4, 0.6), 0.1, 0.1)
                       for sx in (-1, 1) for sy in (-1, 1)])
    equip(tag, "Main power transformer 132/11 kV ONAN (OLTC)", A850, "20 MVA, Dyn11", "N+1 supply to 11 kV switchboard")
    equip(tag.replace("TX", "NER"), "Neutral earthing resistor", A850, "11 kV, 300 A, 10 s", "")


main_tx("850-TX-001", 14.0)
main_tx("850-TX-002", 34.0)
b850.put("conc", box(9.0, 0.3, 7.0, (123.0, 23.85, 0)))           # firewall between transformers
label(["850-TX-001", "20 MVA"], (127.5, 14.0, 9.0))
label(["850-TX-002", "20 MVA"], (127.5, 34.0, 9.0))
# lightning masts
lm = []
for (mx, my) in ((121.0, 5.0), (159.0, 5.0), (121.0, 43.0), (159.0, 43.0)):
    lm += [cone(0.35, 0.08, 22.0, (mx, my, 0)), cyl(0.03, 2.0, (mx, my, 22.0))]
    b850.put("conc", cbox(1.4, 1.4, 0.4, (mx, my, -0.2)))
add(g850, "850-LM-001..004 Lightning masts", lm, C.galv, 0, "Shaded")
equip("850-LM-001", "Lightning masts (4)", A850, "22 m", "direct-stroke protection")
# substation fence with gate (west side)
fsegs = [((119.5, 3.5), (160.5, 3.5)), ((160.5, 3.5), (160.5, 44.5)), ((160.5, 44.5), (119.5, 44.5)), ((119.5, 44.5), (119.5, 16.2)),
         ((119.5, 12.8), (119.5, 3.5))]
fposts, fmesh = [], []
for (a_, b_) in fsegs:
    L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
    n = int(math.ceil(L / 3.0))
    for i in range(n + 1):
        t = float(i) / n
        fposts.append(cyl(0.05, 2.8, (a_[0] + (b_[0] - a_[0]) * t, a_[1] + (b_[1] - a_[1]) * t, 0)))
    if a_[0] == b_[0]:
        fmesh.append(box(0.02, abs(b_[1] - a_[1]), 2.6, (a_[0] - 0.01, min(a_[1], b_[1]), 0.1)))
    else:
        fmesh.append(box(abs(b_[0] - a_[0]), 0.02, 2.6, (min(a_[0], b_[0]), a_[1] - 0.01, 0.1)))
add(g850, "850-FN-001 Substation security fence posts", fposts, C.fence, 0, "Shaded")
add(g850, "850-FN-001 Substation security fence mesh", fmesh, C.fence, 75, "Shaded")
equip("850-FN-001", "Substation security fence (2.8 m, earthed)", A850, "41 x 41 m", "")
# 11 kV cable ladders from transformer LV boxes to the switchroom
cl = []
for yc in (14.0, 34.0):
    for (a_, b_) in (((124.2, yc), (121.0, yc)), ((121.0, yc), (121.0, 21.5)), ((121.0, 21.5), (118.0, 21.5))):
        if a_[1] == b_[1]:
            cl.append(box(abs(b_[0] - a_[0]) + 0.6, 0.6, 0.12, (min(a_[0], b_[0]) - 0.3, a_[1] - 0.3, 3.0)))
        else:
            cl.append(box(0.6, abs(b_[1] - a_[1]) + 0.6, 0.12, (a_[0] - 0.3, min(a_[1], b_[1]) - 0.3, 3.0)))
    cl.append(ibeam((121.0, yc, 0), (121.0, yc, 2.95), 0.15, 0.15))
cl.append(ibeam((121.0, 21.5, 0), (121.0, 21.5, 2.95), 0.15, 0.15))
add(g850, "850-CL-001 11 kV cable ladders (transformers to switchroom)", cl, C.galv, 0, "Shaded")
# 132 kV incoming transmission line (2 lattice towers shown)
TW = []


def lattice_tower(x, y, h=28.0, base=6.0, top=1.6):
    def hw(z):
        return base / 2.0 + (top / 2.0 - base / 2.0) * z / h
    levels = [0.0, 7.0, 14.0, 20.0, 24.0, h]
    for sx in (-1, 1):
        for sy in (-1, 1):
            TW.append(rod((x + sx * base / 2, y + sy * base / 2, 0), (x + sx * top / 2, y + sy * top / 2, h), 0.12))
            b850.put("conc", cbox(1.2, 1.2, 0.5, (x + sx * base / 2, y + sy * base / 2, -0.3)))
    for z0, z1 in zip(levels[:-1], levels[1:]):
        a0, a1 = hw(z0), hw(z1)
        for (p, q) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            TW.append(rod((x + p[0] * a1, y + p[1] * a1, z1), (x + q[0] * a1, y + q[1] * a1, z1), 0.06))
            TW.append(rod((x + p[0] * a0, y + p[1] * a0, z0), (x + q[0] * a1, y + q[1] * a1, z1), 0.05))
            TW.append(rod((x + q[0] * a0, y + q[1] * a0, z0), (x + p[0] * a1, y + p[1] * a1, z1), 0.05))
    TW.append(cbox(1.0, 12.0, 0.6, (x, y, 19.7)))
    TW.append(cbox(1.0, 8.0, 0.5, (x, y, 23.7)))
    for (py, pz) in ((y - 5.5, 19.7), (y + 5.5, 19.7), (y + 3.5, 23.7)):
        INS.append(cyl(0.12, 2.0, (x, py, pz - 2.0)))


for tx_ in (205.0, 255.0):
    lattice_tower(tx_, 24.0)
add(g850, "850-TL-001 132 kV transmission towers", TW, C.galv, 0, "Shaded")
line_c = []
gant_y = (21.5, 24.0, 26.5)
for k, (py, pz) in enumerate(((18.5, 17.7), (27.5, 21.7), (29.5, 17.7))):
    line_c.append(polyline([(310.0, py, pz + 0.5), (255.0, py, pz), (205.0, py, pz), (157.3, gant_y[k], 14.5)], 0.03))
line_c.append(polyline([(310.0, 24.0, 28.5), (255.0, 24.0, 28.0), (205.0, 24.0, 28.0), (157.0, 30.0, 17.5)], 0.02))
add(g850, "850-TL-001 132 kV conductors & earth wire", line_c, C.conductor, 0, "Shaded")
equip("850-TL-001", "132 kV incoming transmission line (single circuit)", A850, "lattice towers, ACSR conductor", "grid connection")
label(["132 kV INCOMING LINE", "from grid"], (250.0, 24.0, 34.0), "area")


def ehouse(grp, bag, tag, desc, x0, y0, x1, y1, area, size, service, h=3.6):
    bag.put("steel", [ibeam((xx, yy, 0), (xx, yy, 0.8), 0.2, 0.2) for xx in (x0 + 0.2, (x0 + x1) / 2.0, x1 - 0.2) for yy in (y0 + 0.2, y1 - 0.2)])
    body = [box(x1 - x0, y1 - y0, h, (x0, y0, 0.8)), box(x1 - x0 + 0.6, y1 - y0 + 0.6, 0.2, (x0 - 0.3, y0 - 0.3, 0.8 + h))]
    add(grp, "%s %s" % (tag, desc), body, C.ehouse)
    add(grp, "%s doors & HVAC" % tag, [cbox(1.0, 0.06, 2.1, (x0 + 1.2, y0 - 0.03, 0.9)), cbox(1.0, 0.06, 2.1, (x1 - 1.2, y0 - 0.03, 0.9)),
                                        cbox(1.2, 1.0, 0.8, (x0 + 1.5, (y0 + y1) / 2.0, 1.0 + h)), cbox(1.2, 1.0, 0.8, (x1 - 1.5, (y0 + y1) / 2.0, 1.0 + h))],
        (0.45, 0.50, 0.55))
    platform(bag, x0 + 0.4, y0 - 1.4, x0 + 2.0, y0, 0.8, rails="SW", cols=[])
    equip(tag, desc, area, size, service)


def dist_tx(grp, bag, tag, desc, x, y, area, size, service):
    bag.put("conc", cbox(3.2, 2.6, 0.25, (x, y, -0.05)))
    t = [cbox(2.2, 1.4, 1.9, (x, y, 0.2)), cbox(0.6, 0.6, 0.5, (x - 0.6, y, 2.1)), cbox(0.6, 0.6, 0.5, (x + 0.6, y, 2.1))]
    t += [cbox(0.05, 0.45, 1.5, (x - 0.9 + i * 0.36, y + sd * 0.92, 0.4)) for i in range(6) for sd in (-1, 1)]
    add(grp, "%s %s" % (tag, desc), t, C.txf)
    equip(tag, desc, area, size, service)


# --- main 11 kV switchroom, control room, capacitor bank, emergency generators
ehouse(g850, b850, "850-SR-001", "Main 11 kV switchroom (e-house)", 100.0, 17.5, 118.0, 25.5, A850, "18 x 8 m, 16-panel 11 kV board",
       "incomers, bus section, feeders, genset incomers", h=4.0)
ehouse(g850, b850, "850-CR-001", "Substation control & relay room", 102.0, 27.5, 112.0, 32.5, A850, "10 x 5 m", "protection, SCADA, batteries")
capb = []
for i in range(3):
    capb += [cbox(2.0, 1.2, 2.4, (104.0 + i * 2.8, 38.0, 0.3)), cyl(0.6, 1.2, (104.0 + i * 2.8, 41.5, 1.6))]
add(g850, "850-CAP-001 Capacitor bank / harmonic filter", capb, (0.75, 0.78, 0.80))
b850.put("conc", cbox(10.0, 7.0, 0.25, (106.8, 39.5, -0.05)))
b850.put("rail", rail((101.6, 35.8, 0.0), (112.0, 35.8, 0.0), h=2.2) + rail((112.0, 35.8, 0.0), (112.0, 43.2, 0.0), h=2.2) +
         rail((112.0, 43.2, 0.0), (101.6, 43.2, 0.0), h=2.2) + rail((101.6, 43.2, 0.0), (101.6, 35.8, 0.0), h=2.2))
equip("850-CAP-001", "11 kV capacitor bank / tuned harmonic filter", A850, "3 MVAr, 5th harmonic", "PF correction for VSDs & rectifier")
gens = []
for i, gy in enumerate((-8.0, -13.0)):
    gens += [cbox(12.2, 2.45, 2.9, (110.0, gy, 0.3)), cyl(0.25, 3.5, (113.5, gy, 3.2)), cbox(2.0, 2.2, 1.2, (105.4, gy, 3.2))]
    b850.put("conc", cbox(13.0, 3.2, 0.3, (110.0, gy, 0)))
    equip("850-GE-%03d" % (i + 1), "Emergency diesel generator (containerised)", A850, "1.6 MVA, 11 kV", "critical loads on grid failure")
add(g850, "850-GE-001/002 Emergency diesel generators", gens, C.genset)
add(g850, "850-FT-001 Genset diesel tank", [Part.makeCylinder(1.2 * M, 6.0 * M, P(107.0, -18.5, 1.6), V(1, 0, 0)),
                                             cbox(0.5, 2.0, 0.6, (108.0, -18.5, 0.25)), cbox(0.5, 2.0, 0.6, (112.0, -18.5, 0.25))], C.tank_rg)
bund(b850, 106.0, -20.6, 114.0, -16.4, 0.8)
equip("850-FT-001", "Genset diesel tank (bunded)", A850, "27 m3", "~24 h at full load")
label(["MAIN SUBSTATION 132/11 kV (850)", "2 x 20 MVA"], (140.0, 24.0, 22.0), "area")
label(["850-SR-001", "11 kV switchroom"], (109.0, 21.5, 8.0))
label(["EMERGENCY GENSETS", "2 x 1.6 MVA"], (110.0, -10.5, 7.5))

# --- area e-houses (MCC rooms) and their 11/0.69 kV transformers
ehouse(g850, b850, "100-EH-001", "Crushing e-house (MCC)", -93.0, 115.8, -85.0, 119.8, "100 Primary crushing", "8 x 4 m", "jaw, VGF, conveyors")
dist_tx(g850, b850, "100-TX-001", "Crushing area transformer", -89.0, 123.2, "100 Primary crushing", "2.0 MVA 11/0.69 kV", "")
ehouse(g850, b850, "160-EH-001", "Grinding e-house (11 kV VSDs + MCC)", -8.0, 70.0, 4.0, 75.0, "160 Grinding", "12 x 5 m", "SAG & ball mill VSDs")
dist_tx(g850, b850, "160-TX-001", "Grinding auxiliaries transformer", -5.0, 79.5, "160 Grinding", "2.5 MVA 11/0.69 kV", "")
dist_tx(g850, b850, "160-TX-002", "Mill VSD supply transformer", 1.0, 79.5, "160 Grinding", "4.5 MVA 11/3.3 kV, 12-pulse", "SAG & ball mill drives")
ehouse(g850, b850, "200-EH-001", "Flotation e-house (MCC)", 14.5, 50.0, 21.5, 54.0, "200 Cu flotation", "7 x 4 m", "flotation, Cu conc")
dist_tx(g850, b850, "200-TX-001", "Flotation area transformer", 25.0, 52.0, "200 Cu flotation", "2.0 MVA 11/0.69 kV", "")
dist_tx(g850, b850, "900-TX-001", "Leach/CIP/tails area transformer (feeds MCC 900-BD-001)", -17.0, -16.2, "900 Buildings", "2.5 MVA 11/0.69 kV", "")
ehouse(g850, b850, "260-EH-001", "Oxide Cu leach / SX-EW e-house (MCC)", -47.0, -35.5, -37.0, -31.5, "260 SX-EW", "10 x 4 m", "acid leach, CCD, SX")
dist_tx(g850, b850, "260-TX-001", "Oxide Cu area transformer", -42.0, -28.6, "260 SX-EW", "2.0 MVA 11/0.69 kV", "")
ehouse(g850, b850, "400-EH-001", "Elution / gold room / services e-house (MCC)", 52.0, 18.0, 62.0, 22.0, "400 Elution", "10 x 4 m",
       "elution, kiln, gold room, reagents, water")
dist_tx(g850, b850, "400-TX-001", "Elution & services area transformer", 66.0, 20.0, "400 Elution", "2.0 MVA 11/0.69 kV", "")
add(g850, "950-KS-001 TSF return water kiosk substation", [cbox(3.0, 2.0, 2.2, (139.5, -64.5, 0.2))], C.ehouse)
equip("950-KS-001", "TSF return water kiosk substation", A950, "500 kVA 11/0.69 kV", "return water pumps")
for (tx_, ty_, tg) in ((-89.0, 117.8, "100-EH-001"), (-2.0, 72.5, "160-EH-001"), (18.0, 52.0, "200-EH-001"), (-42.0, -33.5, "260-EH-001"),
                       (57.0, 20.0, "400-EH-001")):
    label(tg, (tx_, ty_, 6.5))
# --- buried 11 kV duct banks (shown below ground; hide the 000 Site group to see them)
DZ = -0.9
duct_routes = [[(100.0, 21.5), (66.0, 21.5), (66.0, 20.0), (62.0, 20.0)],
               [(100.0, 24.0), (91.0, 24.0), (91.0, 52.0), (25.0, 52.0), (21.5, 52.0)],
               [(25.0, 52.0), (10.0, 52.0), (10.0, 79.5), (-5.0, 79.5), (-5.0, 75.0)],
               [(-5.0, 79.5), (-5.0, 110.0), (-89.0, 110.0), (-89.0, 123.2), (-89.0, 119.8)],
               [(100.0, 19.0), (92.0, 19.0), (92.0, -20.5), (-17.0, -20.5), (-17.0, -12.0)],
               [(-17.0, -20.5), (-42.0, -20.5), (-42.0, -31.5)],
               [(-31.0, -20.5), (-31.0, -35.8)],
               [(110.0, -6.8), (110.0, 17.5)]]
dbk = [polyline([(x_, y_, DZ) for (x_, y_) in r_], 0.25) for r_ in duct_routes]
add(g850, "850-DB 11 kV buried duct banks (to e-houses, rectiformer, gensets)", dbk, C.duct, 0, "Shaded")
equip("850-DB-001", "11 kV underground duct banks (concrete encased)", A850, "~620 m route", "switchroom to area e-houses")
# --- 11 kV overhead lines on poles (TSF return water kiosk; bore field)


def ohl(tag, desc, pts, end_label=None):
    parts, wires = [], []
    for i, (px_, py_) in enumerate(pts):
        if i < len(pts) - 1:
            dx, dy_ = pts[i + 1][0] - px_, pts[i + 1][1] - py_
        else:
            dx, dy_ = px_ - pts[i - 1][0], py_ - pts[i - 1][1]
        L = math.hypot(dx, dy_)
        nx_, ny_ = -dy_ / L, dx / L
        parts += [cone(0.2, 0.13, 12.0, (px_, py_, 0)),
                  rod((px_ - nx_ * 1.2, py_ - ny_ * 1.2, 11.2), (px_ + nx_ * 1.2, py_ + ny_ * 1.2, 11.2), 0.06)]
        for o in (-1.0, 0.0, 1.0):
            INS.append(cyl(0.06, 0.35, (px_ + nx_ * o, py_ + ny_ * o, 11.26)))
    for o in (-1.0, 0.0, 1.0):
        pp = []
        for i, (px_, py_) in enumerate(pts):
            if i < len(pts) - 1:
                dx, dy_ = pts[i + 1][0] - px_, pts[i + 1][1] - py_
            else:
                dx, dy_ = px_ - pts[i - 1][0], py_ - pts[i - 1][1]
            L = math.hypot(dx, dy_)
            pp.append((px_ - dy_ / L * o, py_ + dx / L * o, 11.6))
        wires.append(polyline(pp, 0.02))
    add(g850, "%s %s - poles & crossarms" % (tag, desc), parts, C.pole, 0, "Shaded")
    add(g850, "%s %s - conductors" % (tag, desc), wires, C.conductor, 0, "Shaded")
    equip(tag, desc, A850, "11 kV, %d poles" % len(pts), "")


ohl("850-OHL-001", "11 kV overhead line to TSF return water kiosk", [(97.0, 10.0), (97.0, -8.0), (97.0, -30.0), (97.0, -56.0), (116.0, -60.0),
                                                                     (134.0, -60.0), (139.5, -61.0)])
ohl("850-OHL-002", "11 kV overhead line to bore field pumps", [(97.0, 27.0), (97.0, 41.0), (97.0, 55.0), (140.0, 55.0), (180.0, 55.0), (220.0, 55.0),
                                                               (260.0, 55.0), (300.0, 55.0)])
label("11 kV OHL to bore field", (290.0, 55.0, 15.0), "area")
label("11 kV OHL to TSF return water", (97.0, -30.0, 15.0))
add(g850, "850 HV switchyard steel structures", HVS, C.galv, 0, "Shaded")
add(g850, "850 HV insulators (switchyard, towers, poles)", INS, C.porcelain, 0, "Shaded")
add(g850, "850 HV conductors & droppers", CND, C.conductor, 0, "Shaded")
b850.flush(g850, "850")

# ======================================================================================
# 910 ADMINISTRATION / 920 WORKSHOP / 930 WAREHOUSE  (support precinct east of the site road)
# ======================================================================================
g910 = group("G910", "910-930 Administration, workshop, warehouse & laydown")
b910 = Bag()
A910 = "910 Support buildings"
add(g_site, "Site access road (from public road, east)", box(222.0, 4.0, 0.18, (88.0, 96.0, -0.3)), C.road, 0, "Shaded")
add(g_site, "Slab M workshop & warehouse aprons",
    [box(36.0, 6.0, 0.3, (100.0, 90.0, -0.3)), box(30.0, 10.0, 0.3, (145.0, 86.0, -0.3)), box(13.0, 6.5, 0.3, (100.0, 57.5, -0.3)),
     box(4.0, 3.0, 0.3, (128.0, 118.0, -0.3))], C.concrete, 0, None)
add(g_site, "Laydown yard (gravel)", box(37.0, 28.0, 0.25, (178.0, 62.0, -0.3)), C.gravel, 0, "Shaded")


def car(x, y, ang, col_i):
    body = [cbox(4.6, 1.9, 0.75, (0, 0, 0.35)), cbox(2.2, 1.75, 0.65, (-0.3, 0, 1.1))]
    wheels = [Part.makeCylinder(0.35 * M, 0.25 * M, V(wx * M, (wy - 0.125) * M, 0.35 * M), V(0, 1, 0))
              for wx in (-1.4, 1.4) for wy in (-0.85, 0.85)]
    return place(body, x, y, 0, ang), place(wheels, x, y, 0, ang), C.car[col_i % len(C.car)]


# --- administration building (2 storeys)
AX0, AY0, AX1, AY1 = 110.0, 104.0, 150.0, 118.0
add(g910, "910-BD-001 Administration building (2-storey offices)", [box(AX1 - AX0, AY1 - AY0, 7.6, (AX0, AY0, 0)),
    box(AX1 - AX0 + 0.4, AY1 - AY0 + 0.4, 0.6, (AX0 - 0.2, AY0 - 0.2, 7.6)).cut(box(AX1 - AX0 - 0.4, AY1 - AY0 - 0.4, 0.7, (AX0 + 0.2, AY0 + 0.2, 7.55))),
    box(AX1 - AX0 + 0.2, AY1 - AY0 + 0.2, 0.25, (AX0 - 0.1, AY0 - 0.1, 3.7))], C.admin)
win = []
for zz in (1.0, 4.7):
    xx = AX0 + 1.0
    while xx + 1.8 <= AX1 - 1.0:
        if not (zz < 3 and 127.5 < xx + 0.9 < 132.5):
            win += [cbox(1.8, 0.1, 1.7, (xx + 0.9, AY1 + 0.03, zz)), cbox(1.8, 0.1, 1.7, (xx + 0.9, AY0 - 0.03, zz))]
        xx += 2.6
    for yy in (AY0 + 2.0, AY0 + 5.0, AY0 + 8.0, AY0 + 11.0):
        win += [cbox(0.1, 1.8, 1.7, (AX0 - 0.03, yy + 0.9, zz)), cbox(0.1, 1.8, 1.7, (AX1 + 0.03, yy + 0.9, zz))]
win.append(cbox(4.0, 0.1, 2.6, (130.0, AY1 + 0.03, 0.0)))
add(g910, "910-BD-001 glazing", win, C.glass, 25, "Shaded")
add(g910, "910-BD-001 entrance canopy & roof HVAC", [cbox(8.0, 3.0, 0.25, (130.0, AY1 + 1.5, 3.4)), cyl(0.12, 3.4, (126.4, AY1 + 2.8, 0)),
                                                       cyl(0.12, 3.4, (133.6, AY1 + 2.8, 0))]
    + [cbox(2.0, 1.4, 1.0, (AX0 + 6.0 + 9.0 * i, (AY0 + AY1) / 2.0, 8.2)) for i in range(4)], (0.55, 0.58, 0.62))
flags = []
for i, fx in enumerate((137.0, 138.6, 140.2)):
    flags += [cyl(0.05, 9.0, (fx, 119.8, 0)), box(0.04, 1.4, 0.9, (fx, 119.8, 7.9))]
add(g910, "910 flagpoles", flags, (0.85, 0.85, 0.88), 0, "Shaded")
equip("910-BD-001", "Administration building (offices, meeting, first aid, control of works)", A910, "40 x 14 m, 2 storeys", "~60 staff")
label(["ADMINISTRATION (910)", "2-storey offices"], ((AX0 + AX1) / 2.0, (AY0 + AY1) / 2.0, 12.0), "area")
# --- car park with light vehicles
add(g910, "910-CP-001 Car park (asphalt)", box(48.0, 17.0, 0.2, (106.0, 121.0, -0.32)), C.road, 0, "Shaded")
mk = []
for i in range(20):
    x_ = 106.0 + 2.5 * i
    mk += [box(0.12, 5.0, 0.03, (x_, 121.5, -0.12)), box(0.12, 5.0, 0.03, (x_, 132.5, -0.12))]
add(g910, "910-CP-001 bay markings", mk, C.marking, 0, "Shaded")
for k, (bi, row) in enumerate(((1, 0), (2, 0), (4, 0), (5, 0), (8, 0), (9, 0), (12, 0), (15, 0), (2, 1), (3, 1), (6, 1), (10, 1), (11, 1), (14, 1),
                               (17, 1))):
    yy = 124.0 if row == 0 else 135.0
    b_, w_, col = car(106.0 + 2.5 * bi + 1.25, yy, 90, k)
    add(g910, "910 light vehicle %02d" % (k + 1), b_, col)
    add(g910, "910 light vehicle %02d wheels" % (k + 1), w_, C.tyre, 0, "Shaded")
equip("910-CP-001", "Car park", A910, "40 bays, LED lighting", "staff & visitors")
# --- gatehouse & boom gate at the site entrance
add(g910, "910-GH-001 Gatehouse (security)", [cbox(6.0, 4.0, 3.2, (203.0, 103.0, 0)), cbox(7.0, 5.0, 0.2, (203.0, 103.0, 3.2))], C.admin)
add(g910, "910-GH-001 gatehouse windows", [cbox(4.0, 0.08, 1.2, (203.0, 100.98, 1.2)), cbox(0.08, 2.5, 1.2, (199.98, 103.0, 1.2))], C.glass, 25, "Shaded")
add(g910, "910-BG-001 Boom gate", [cbox(0.5, 0.5, 1.1, (198.5, 100.6, 0)), rod((198.5, 100.6, 1.0), (198.5, 96.3, 1.0), 0.06)], (0.85, 0.15, 0.12))
equip("910-GH-001", "Gatehouse with boom gate & weighbridge provision", A910, "6 x 4 m", "site access control")
label(["SITE ENTRANCE", "gatehouse"], (203.0, 103.0, 7.0), "area")
# --- maintenance workshop
WX0, WY0, WX1, WY1 = 100.0, 66.0, 136.0, 90.0
building(g910, b910, "920-BD-001 Maintenance workshop", WX0, WY0, WX1, WY1, 12.0, 2.0, C.bldg, C.roof, 72, 60, pitched=True)
add(g910, "920-BD-001 roller doors", [cbox(6.0, 0.12, 7.0, (x_, WY1 + 0.06, 0)) for x_ in (106.0, 118.0, 130.0)], C.door)
crane = [ibeam((WX0 + 0.4, WY0 + 0.8, 9.5), (WX1 - 0.4, WY0 + 0.8, 9.5), 0.4, 0.22), ibeam((WX0 + 0.4, WY1 - 0.8, 9.5), (WX1 - 0.4, WY1 - 0.8, 9.5), 0.4, 0.22),
         cbox(1.0, WY1 - WY0 - 1.6, 0.9, (121.0, (WY0 + WY1) / 2.0, 9.75)), cbox(1.4, 1.6, 1.0, (121.0, 80.0, 8.8))]
add(g910, "920-CN-001 Workshop overhead crane", crane, C.crane)
add(g910, "920 workshop mezzanine offices / stores", [box(6.0, 8.0, 6.0, (WX0 + 0.3, WY0 + 0.3, 0))], (0.80, 0.82, 0.78))
wk = [cbox(3.0, 0.9, 0.9, (x_, WY0 + 0.75, 0)) for x_ in (112.0, 118.0, 124.0, 130.0)]
wk += [cbox(2.2, 1.2, 1.4, (133.5, 70.0, 0)), cbox(1.4, 1.0, 1.8, (133.5, 73.0, 0))]
add(g910, "920 workbenches, lathe & press", wk, (0.30, 0.45, 0.60))
rep_pump = [cbox(3.0, 1.6, 0.6, (114.0, 80.0, 0)), cyl_x(0.8, 112.6, 113.4, 80.0, 1.6), cyl_x(0.4, 113.4, 115.2, 80.0, 1.6), cbox(1.0, 0.8, 0.8, (115.6, 80.0, 0.6))]
add(g910, "920 slurry pump under repair", rep_pump, C.pump)
add(g910, "920 SAG mill liner segments (re-lining spares)", [cbox(2.4, 1.2, 0.45, (126.0, 84.0, 0.45 * k)) for k in range(4)], (0.25, 0.25, 0.27))
b_, w_, col = car(127.0, 76.0, 0, 0)
add(g910, "920 light vehicle in service bay", b_, col)
add(g910, "920 light vehicle wheels", w_, C.tyre, 0, "Shaded")
add(g910, "920-WB-001 Vehicle washdown bay & oil separator", [box(13.0, 0.3, 0.6, (100.0, 57.5, 0)), box(13.0, 0.3, 0.6, (100.0, 63.7, 0)),
                                                             box(0.3, 6.5, 0.6, (112.7, 57.5, 0)), cbox(2.0, 1.4, 1.2, (114.8, 60.5, 0))], C.concrete)
equip("920-BD-001", "Maintenance workshop (mechanical, electrical, boilermaker bays)", "920 Workshop", "36 x 24 m, 12 m eaves", "")
equip("920-CN-001", "Workshop overhead crane", "920 Workshop", "20 t, 23 m span", "")
equip("920-WB-001", "Vehicle washdown bay with oil separator", "920 Workshop", "13 x 6.5 m", "")
label(["WORKSHOP (920)", "20 t crane"], (118.0, 78.0, 17.0), "area")
# --- warehouse with pallet racking
HX0, HY0, HX1, HY1 = 145.0, 66.0, 175.0, 86.0
building(g910, b910, "930-BD-001 Warehouse", HX0, HY0, HX1, HY1, 9.0, 1.5, C.bldg, C.roof, 72, 60, pitched=True)
add(g910, "930-BD-001 roller doors", [cbox(5.0, 0.12, 5.0, (x_, HY1 + 0.06, 0)) for x_ in (152.0, 168.0)], C.door)
rk_s, rk_b = [], []
for ry in (69.0, 73.5, 78.0):
    xx = 147.0
    while xx <= 165.5:
        for sd in (-0.55, 0.55):
            rk_s.append(cbox(0.1, 0.1, 6.0, (xx, ry + sd, 0)))
        xx += 2.7
    for zb in (0.15, 1.9, 3.65, 5.4):
        for sd in (-0.55, 0.55):
            rk_s.append(box(18.9, 0.08, 0.12, (147.0, ry + sd - 0.04, zb)))
    for i in range(7):
        for lv, zb in enumerate((0.27, 2.02, 3.77)):
            if (i + lv) % 4 != 3:
                rk_b.append(cbox(1.2, 1.0, 1.1, (148.35 + 2.7 * i, ry, zb)))
add(g910, "930 pallet racking", rk_s, (0.20, 0.40, 0.75), 0, "Shaded")
add(g910, "930 palletised stock", rk_b, (0.80, 0.65, 0.40), 0, "Shaded")
fork = [cbox(2.4, 1.2, 1.1, (160.0, 83.0, 0.3)), cbox(0.15, 1.0, 3.6, (161.3, 83.0, 0.1)), cbox(1.2, 0.12, 0.08, (162.0, 82.7, 0.2)),
        cbox(1.2, 0.12, 0.08, (162.0, 83.3, 0.2)), cbox(1.0, 1.1, 1.2, (159.6, 83.0, 1.4))]
add(g910, "930 forklift", fork, C.truck)
equip("930-BD-001", "Warehouse (stores, pallet racking, issue counter)", "930 Warehouse", "30 x 20 m, 9 m eaves", "")
equip("930-FL-001", "Forklift", "930 Warehouse", "3 t", "")
label(["WAREHOUSE (930)", "pallet racking"], (160.0, 76.0, 13.0), "area")
# --- fenced laydown yard
LX0, LY0, LX1, LY1 = 178.0, 62.0, 215.0, 90.0
lp, lm = [], []
for (a_, b_) in (((LX0, LY0), (LX1, LY0)), ((LX1, LY0), (LX1, LY1)), ((LX1, LY1), (200.0, LY1)), ((194.0, LY1), (LX0, LY1)), ((LX0, LY1), (LX0, LY0))):
    L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
    n = int(math.ceil(L / 3.0))
    for i in range(n + 1):
        t = float(i) / n
        lp.append(cyl(0.05, 2.4, (a_[0] + (b_[0] - a_[0]) * t, a_[1] + (b_[1] - a_[1]) * t, 0)))
    if a_[0] == b_[0]:
        lm.append(box(0.02, abs(b_[1] - a_[1]), 2.2, (a_[0] - 0.01, min(a_[1], b_[1]), 0.1)))
    else:
        lm.append(box(abs(b_[0] - a_[0]), 0.02, 2.2, (min(a_[0], b_[0]), a_[1] - 0.01, 0.1)))
add(g910, "930-LY-001 Laydown yard fence posts", lp, C.fence, 0, "Shaded")
add(g910, "930-LY-001 Laydown yard fence mesh", lm, C.fence, 75, "Shaded")
for i, (cx_, cy_, ang) in enumerate(((184.0, 66.0, 0), (184.0, 69.5, 0), (192.0, 66.0, 0), (209.0, 70.0, 90))):
    add(g910, "930 shipping container %d" % (i + 1), place([cbox(6.06, 2.44, 2.59, (0, 0, 0))], cx_, cy_, 0, ang), C.container[i % 4])
pipes = []
for k, (pz, n) in enumerate(((0.35, 4), (0.95, 3), (1.55, 2))):
    for j in range(n):
        pipes.append(cyl_x(0.3, 182.0, 194.0, 80.0 + j * 0.62 + k * 0.31, pz))
add(g910, "930 pipe spools & HDPE pipe stack", pipes, (0.15, 0.15, 0.16), 0, "Shaded")
drums = []
for j in range(4):
    drums += [Part.makeCylinder(1.0 * M, 0.15 * M, P(199.0 + j * 2.6, 75.0, 1.0), V(0, 1, 0)),
              Part.makeCylinder(1.0 * M, 0.15 * M, P(199.0 + j * 2.6, 76.05, 1.0), V(0, 1, 0)),
              Part.makeCylinder(0.55 * M, 0.9 * M, P(199.0 + j * 2.6, 75.15, 1.0), V(0, 1, 0))]
add(g910, "930 cable drums", drums, (0.62, 0.45, 0.25))
add(g910, "930 spare mill liners & grinding media pallets", [cbox(2.4, 1.2, 0.45, (205.0 + (k % 2) * 3.0, 84.0, 0.45 * (k // 2))) for k in range(6)]
    + [cbox(1.2, 1.2, 0.9, (190.0 + 1.6 * k, 86.0, 0)) for k in range(4)], (0.25, 0.25, 0.27))
equip("930-LY-001", "Fenced laydown yard (gravel)", "930 Warehouse", "37 x 28 m", "bulk spares, liners, pipe, cable")
label(["LAYDOWN YARD (930)"], (196.5, 76.0, 8.0), "area")
# --- services: kiosk transformer + buried duct from the main switchroom; hydrants
add(g910, "910-KS-001 Support buildings kiosk substation", cbox(3.0, 2.0, 2.2, (140.5, 92.6, 0.1)), C.ehouse)
equip("910-KS-001", "Support buildings kiosk substation", A910, "1 MVA 11/0.415 kV", "admin, workshop, warehouse")
add(g910, "910 11 kV buried duct to kiosk", polyline([(104.0, 25.5, -0.9), (104.0, 92.6, -0.9), (140.5, 92.6, -0.9)], 0.2), C.duct, 0, "Shaded")
hy2 = []
for (hx, hy) in ((98.0, 94.2), (143.5, 94.5), (177.0, 94.5), (214.0, 94.5)):
    hy2 += [rod((hx, hy, -1.2), (hx, hy, 0.0), 0.1), cyl(0.16, 0.9, (hx, hy, 0.0)), cyl(0.2, 0.12, (hx, hy, 0.9)),
            rod((hx - 0.28, hy, 0.6), (hx + 0.28, hy, 0.6), 0.06)]
hy2.append(polyline([(89.5, 94.0, -1.2), (214.0, 94.0, -1.2)], 0.1))
add(g910, "910 fire hydrants & buried lateral", hy2, C.p_fire)
b910.flush(g910, "910-930")

# ======================================================================================
# 940 ASSAY LABORATORY
# ======================================================================================
g940 = group("G940", "940 Assay laboratory (sample prep, fire assay, wet chemistry)")
b940 = Bag()
A940 = "940 Assay laboratory"
LBX0, LBY0, LBX1, LBY1 = 160.0, 106.0, 192.0, 124.0
add(g_site, "Slab N assay laboratory & sample receipt apron", [box(LBX1 - LBX0 + 4.0, LBY1 - LBY0 + 12.0, 0.3, (LBX0 - 1.0, LBY0 - 1.0, -0.3)),
                                                               box(12.0, 6.0, 0.3, (158.0, 100.0, -0.3))], C.concrete, 0, None)
building(g940, b940, "940-BD-001 Assay laboratory", LBX0, LBY0, LBX1, LBY1, 5.5, 0.0, C.admin, C.roof, 70, 65, pitched=False)
equip("940-BD-001", "Assay laboratory building", A940, "32 x 18 m, single storey", "~400 samples/day: plant, grade control, carbon, solutions")
part = []
for px_ in (167.0, 176.0, 186.0):
    part += [box(0.12, 8.0, 3.2, (px_ - 0.06, LBY0, 0)), box(0.12, LBY1 - 115.2, 3.2, (px_ - 0.06, 115.2, 0))]
part.append(box(LBX1 - 186.0, 0.12, 3.2, (186.0, 115.94, 0)))
add(g940, "940 internal partitions", part, (0.90, 0.90, 0.88), 35, "Shaded")
add(g940, "940 sample receipt roller door & canopy", [cbox(4.0, 0.12, 3.5, (163.0, LBY0 - 0.06, 0)), cbox(6.0, 3.0, 0.2, (163.0, LBY0 - 1.5, 4.0)),
                                                      cyl(0.08, 4.0, (160.3, 103.2, 0)), cyl(0.08, 4.0, (165.7, 103.2, 0))], C.door)
# room A: sample receipt & drying
ovens = [cbox(1.4, 1.0, 2.0, (x_, LBY1 - 1.1, 0)) for x_ in (161.2, 162.8, 164.4, 166.0)]
racks = [cbox(1.2, 0.6, 1.6, (x_, 110.0, 0)) for x_ in (162.0, 164.2)] + [cbox(4.5, 0.8, 0.9, (163.3, LBY0 + 0.8, 0))]
add(g940, "940-OV-001..004 Sample drying ovens", ovens, (0.82, 0.84, 0.86))
add(g940, "940 sample receipt bench & tray racks", racks, (0.30, 0.45, 0.60))
equip("940-OV-001", "Sample drying ovens (4)", A940, "105 C, 1,000 L", "sample drying")
# room B: sample preparation (crushing, splitting, pulverising) with dust extraction
prep = []
for x_ in (168.6, 170.4):
    prep += [cbox(0.8, 1.2, 1.4, (x_, LBY1 - 1.0, 0)), hopper(x_, LBY1 - 1.0, 1.9, 0.6, 0.6, 1.4, 0.3, 0.3)]
prep += [cbox(0.8, 0.8, 0.8, (172.3, LBY1 - 1.0, 0)), cyl(0.4, 1.0, (172.3, LBY1 - 1.0, 0.8))]
for x_ in (168.4, 170.0, 171.6, 173.2):
    prep += [cbox(0.9, 0.9, 1.3, (x_, LBY0 + 1.2, 0)), cyl(0.3, 0.15, (x_, LBY0 + 1.2, 1.3))]
add(g940, "940 sample preparation equipment", prep, (0.25, 0.50, 0.40))
equip("940-CR-001", "Laboratory jaw crushers (2)", A940, "P90 -2 mm", "sample crushing")
equip("940-SP-001", "Rotary sample divider", A940, "", "sample splitting")
equip("940-PU-001", "Ring mill pulverisers (4)", A940, "LM2 class, P90 75 um", "sample pulverising")
dh = [hopper(x_, LBY1 - 1.0, 3.0, 0.3, 0.3, 2.4, 1.0, 1.0) for x_ in (168.6, 170.4, 172.3)]
dh += [hopper(x_, LBY0 + 1.2, 3.0, 0.3, 0.3, 2.4, 1.0, 1.0) for x_ in (168.4, 170.0, 171.6, 173.2)]
dh += [polyline([(x_, LBY1 - 1.0, 3.0), (x_, LBY1 - 1.0, 4.4)], 0.12) for x_ in (168.6, 170.4, 172.3)]
dh += [polyline([(x_, LBY0 + 1.2, 3.0), (x_, LBY0 + 1.2, 4.4)], 0.12) for x_ in (168.4, 170.0, 171.6, 173.2)]
dh += [polyline([(168.0, LBY0 + 1.2, 4.4), (175.0, LBY0 + 1.2, 4.4), (175.0, LBY1 - 1.0, 4.4), (168.0, LBY1 - 1.0, 4.4)], 0.2),
       polyline([(171.0, LBY1 - 1.0, 4.4), (171.0, 127.0, 4.4)], 0.25)]
add(g940, "940 sample prep dust extraction hoods & ducts", dh, C.p_vent, 0, "Shaded")
# room C: fire assay
fa = [cbox(1.6, 1.4, 1.8, (x_, LBY1 - 1.0, 0)) for x_ in (178.0, 180.5)]
fa += [cbox(1.4, 1.2, 1.6, (x_, LBY1 - 1.0, 0)) for x_ in (183.0, 185.0)]
fa += [cyl(0.45, 1.0, (178.0, 110.5, 0.4)), cbox(1.2, 1.2, 0.4, (178.0, 110.5, 0))]
fa += [cbox(2.5, 0.9, 0.9, (x_, LBY0 + 0.7, 0)) for x_ in (180.0, 183.5)]
add(g940, "940 fire assay furnaces, flux mixer & pouring benches", fa, C.furnace)
fh = [hopper(x_, LBY1 - 1.0, 3.2, 0.4, 0.4, 2.5, 1.6, 1.4) for x_ in (178.0, 180.5, 183.0, 185.0)]
fh += [polyline([(x_, LBY1 - 1.0, 3.2), (x_, LBY1 - 1.0, 4.6)], 0.15) for x_ in (178.0, 180.5, 183.0, 185.0)]
fh += [polyline([(177.5, LBY1 - 1.0, 4.6), (185.5, LBY1 - 1.0, 4.6)], 0.25), polyline([(181.0, LBY1 - 1.0, 4.6), (181.0, 127.7, 4.6)], 0.3)]
add(g940, "940 fire assay fume hoods & ducts", fh, C.p_vent, 0, "Shaded")
equip("940-FF-001", "Fire assay fusion furnaces (2)", A940, "electric, 1,100 C, 84-pot", "lead fusion")
equip("940-CF-001", "Cupellation furnaces (2)", A940, "electric, 960 C", "cupellation")
equip("940-FM-001", "Flux mixer", A940, "", "")
# room D: wet chemistry (fume cupboards, AAS), room E: balance room & ICP
wc = [cbox(0.9, 1.5, 2.3, (LBX1 - 0.6, y_, 0)) for y_ in (107.6, 109.4, 111.2)]
wc += [cbox(3.0, 0.8, 0.9, (188.5, 114.6, 0)), cbox(0.8, 0.6, 0.6, (187.6, 114.6, 0.9)), cbox(0.8, 0.6, 0.6, (189.4, 114.6, 0.9))]
wc += [cbox(1.6, 1.0, 1.5, (188.0, LBY1 - 1.0, 0)), cbox(2.6, 0.7, 0.9, (189.2, 118.0, 0)),
       cbox(0.35, 0.35, 0.35, (188.4, 118.0, 0.9)), cbox(0.35, 0.35, 0.35, (189.6, 118.0, 0.9))]
add(g940, "940 wet chemistry: fume cupboards, AAS, ICP, balances", wc, (0.85, 0.86, 0.88))
add(g940, "940 fume cupboard sashes", [cbox(0.04, 1.3, 1.0, (LBX1 - 1.07, y_, 1.0)) for y_ in (107.6, 109.4, 111.2)], C.glass, 30, "Shaded")
add(g940, "940 roof exhaust fans & stacks", [cbox(0.9, 0.9, 0.7, (190.5, y_, 5.62)) for y_ in (107.6, 109.4, 111.2)]
    + [cyl(0.15, 2.5, (190.5, y_, 6.3)) for y_ in (107.6, 109.4, 111.2)], (0.62, 0.64, 0.68))
equip("940-FC-001", "Fume cupboards (3) with roof exhaust fans", A940, "1.5 m", "acid digests")
equip("940-AAS-001", "Atomic absorption spectrometers (2)", A940, "", "Au, Cu, Ag in solutions & digests")
equip("940-ICP-001", "ICP-OES", A940, "", "multi-element, Cu/As/Fe")
equip("940-BL-001", "Balance room (micro & analytical balances)", A940, "", "bead weighing")
# outside: dust collector, fume scrubber, gas cylinder store, waste neutralisation
add(g940, "940-DC-001 Sample prep dust collector", [cbox(2.0, 2.0, 3.0, (171.0, 128.0, 2.2)), hopper(171.0, 128.0, 2.2, 2.0, 2.0, 1.0, 0.4, 0.4),
                                                     cbox(0.8, 1.0, 0.9, (172.7, 128.0, 0.2)), cyl(0.2, 4.0, (172.7, 128.0, 1.1))], C.pvc)
b940.put("steel", [ibeam((171.0 + sx * 0.85, 128.0 + sy * 0.85, 0), (171.0 + sx * 0.85, 128.0 + sy * 0.85, 2.2), 0.12, 0.12)
                   for sx in (-1, 1) for sy in (-1, 1)])
equip("940-DC-001", "Sample preparation dust collector", A940, "pulse-jet, 8,000 m3/h", "")
add(g940, "940-SB-001 Fire assay fume scrubber, fan & stack", [cyl(0.8, 5.0, (181.0, 128.5, 0.3)), cone(0.8, 0.3, 0.5, (181.0, 128.5, 5.3)),
                                                               cyl(0.3, 6.2, (181.0, 128.5, 5.8)), cbox(1.2, 1.0, 1.0, (182.7, 128.5, 0.3))], C.pvc)
equip("940-SB-001", "Fire assay fume scrubber & stack", A940, "wet scrubber, 12 m stack", "lead fume / litharge capture")
gc_ = [cbox(6.0, 4.0, 0.2, (191.0, 128.0, 0)), box(6.4, 4.4, 0.08, (187.8, 125.8, 2.6))]
gcyl = []
for i in range(12):
    gcyl.append(cyl(0.12, 1.5, (188.6 + (i % 6) * 0.9, 127.0 + (i // 6) * 1.6, 0.2)))
add(g940, "940-GC-001 Gas cylinder store (cage & roof)", gc_, C.fence, 40, "Shaded")
add(g940, "940-GC-001 gas cylinders (Ar, C2H2, N2O, LPG)", gcyl, (0.30, 0.45, 0.75))
gpost = [cyl(0.04, 2.6, (x_, y_, 0)) for x_ in (188.0, 191.0, 194.0) for y_ in (126.0, 130.0)]
add(g940, "940-GC-001 cage posts", gpost, C.fence, 0, "Shaded")
equip("940-GC-001", "Gas cylinder store (ventilated cage)", A940, "6 x 4 m", "AAS / ICP gases")
add(g940, "940-TK-001 Lab waste neutralisation tank", [cyl(1.0, 2.2, (195.0, 118.0, 0.2)), cone(1.0, 0.15, 0.2, (195.0, 118.0, 2.4)),
                                                         cbox(0.8, 0.6, 0.6, (195.0, 115.9, 0.2))], C.tank_rg)
equip("940-TK-001", "Laboratory waste neutralisation tank", A940, "D2 x H2.2 m", "acid / cyanide waste to tails")
# services: power from the support kiosk, hydrant
add(g940, "940 11 kV/LV buried duct from kiosk", polyline([(140.5, 92.6, -0.9), (158.0, 92.6, -0.9), (158.0, 110.0, -0.9), (160.0, 110.0, -0.9)], 0.15),
    C.duct, 0, "Shaded")
add(g940, "940 fire hydrant & buried lateral", [polyline([(157.0, 94.0, -1.2), (157.0, 116.0, -1.2)], 0.1), rod((157.0, 116.0, -1.2), (157.0, 116.0, 0), 0.1),
                                                cyl(0.16, 0.9, (157.0, 116.0, 0)), cyl(0.2, 0.12, (157.0, 116.0, 0.9)),
                                                rod((156.72, 116.0, 0.6), (157.28, 116.0, 0.6), 0.06)], C.p_fire)
label(["ASSAY LABORATORY (940)", "prep / fire assay / wet chem"], (176.0, 115.0, 11.0), "area")
for txt, x_, y_ in (("Sample receipt", 163.5, 115.0), ("Sample prep", 171.5, 115.0), ("Fire assay", 181.0, 115.0), ("Wet chem / AAS", 189.0, 111.0)):
    label(txt, (x_, y_, 6.2))
b940.flush(g940, "940")

# ======================================================================================
# 960 CAMP ACCOMMODATION VILLAGE (outside the mine gate, off the site access road)
# ======================================================================================
g960 = group("G960", "960 Camp accommodation village (192 rooms)")
b960 = Bag()
A960 = "960 Camp"
add(g_site, "Slab O camp pads & paths", [box(88.0, 74.0, 0.2, (217.0, 115.0, -0.32))], (0.80, 0.78, 0.72), 0, "Shaded")
add(g_site, "Camp car park & bus bay (asphalt)", [box(68.0, 11.0, 0.2, (228.0, 101.5, -0.31)), box(8.0, 1.6, 0.2, (258.0, 100.0, -0.31))], C.road, 0, "Shaded")
# --- accommodation blocks: 2 columns x 6 rows, 2-storey, 8 ensuite rooms per floor
COLS = ((220.0, 244.0), (250.0, 274.0))
ROWS = (134.0, 143.4, 150.8, 160.2, 167.6, 177.0)
bodies, roofs, doors, wins, acs, bal, paths = [], [], [], [], [], [], []
for (bx0, bx1) in COLS:
    for r, y0 in enumerate(ROWS):
        y1 = y0 + 3.4
        gap_side_y = y1 if r % 2 == 0 else y0
        back_y = y0 if r % 2 == 0 else y1
        sgn = 1 if r % 2 == 0 else -1
        bodies += [box(bx1 - bx0, 3.4, 6.6, (bx0, y0, 0.6)), box(bx1 - bx0 + 0.1, 3.5, 0.12, (bx0 - 0.05, y0 - 0.05, 3.85))]
        roofs.append(box(bx1 - bx0 + 0.4, 3.8, 0.3, (bx0 - 0.2, y0 - 0.2, 7.2)))
        b960.put("steel", [cbox(0.3, 0.3, 0.6, (xx, yy, 0)) for xx in (bx0 + 0.3, (bx0 + bx1) / 2, bx1 - 0.3) for yy in (y0 + 0.3, y1 - 0.3)])
        for i in range(8):
            xc = bx0 + 1.5 + 3.0 * i
            for zf in (0.6, 3.9):
                doors.append(cbox(0.9, 0.08, 2.1, (xc, gap_side_y + sgn * 0.04, zf)))
                wins.append(cbox(1.2, 0.08, 1.0, (xc, back_y - sgn * 0.04, zf + 1.1)))
            acs.append(cbox(0.8, 0.4, 0.6, (xc, back_y - sgn * 0.3, 0.0)))
        by0 = y1 if sgn > 0 else y0 - 1.5
        bal.append(box(bx1 - bx0, 1.5, 0.15, (bx0, by0, 3.75)))
        edge_y = by0 + 1.5 if sgn > 0 else by0
        b960.put("rail", rail((bx0, edge_y, 3.9), (bx1, edge_y, 3.9)))
        b960.put("steel", [cyl(0.06, 3.75, (xx, edge_y - sgn * 0.1, 0)) for xx in (bx0 + 0.5, bx0 + 8.0, bx0 + 16.0, bx1 - 0.5)])
for (bx0, bx1) in COLS:
    for k in range(3):
        gy0, gy1 = ROWS[2 * k] + 3.4, ROWS[2 * k + 1]
        gy = (gy0 + gy1) / 2.0
        paths.append(box(bx1 - bx0, gy1 - gy0, 0.06, (bx0, gy0, 0.0)))
        if bx0 < 240:
            stair(b960, (bx1 - 6.0, gy, 0.0), (bx1 - 0.5, gy, 3.9), 1.2)
            platform(b960, bx1 - 0.5, gy0 + 1.5, bx1 + 0.5, gy1 - 1.5, 3.9, rails="E", cols=[(bx1 + 0.4, gy0 + 1.6), (bx1 + 0.4, gy1 - 1.6)])
        else:
            stair(b960, (bx0 + 6.0, gy, 0.0), (bx0 + 0.5, gy, 3.9), 1.2)
            platform(b960, bx0 - 0.5, gy0 + 1.5, bx0 + 0.5, gy1 - 1.5, 3.9, rails="W", cols=[(bx0 - 0.4, gy0 + 1.6), (bx0 - 0.4, gy1 - 1.6)])
add(g960, "960-AB-001..012 Accommodation blocks (2-storey ensuite modules)", bodies, C.block)
add(g960, "960 accommodation block roofs", roofs, C.block_roof)
add(g960, "960 room doors", doors, C.door, 0, "Shaded")
add(g960, "960 room windows", wins, C.glass, 20, "Shaded")
add(g960, "960 room A/C condensers", acs, (0.85, 0.86, 0.88), 0, "Shaded")
add(g960, "960 upper balconies", bal, C.grating, 0, "Shaded")
add(g960, "960 block paths", paths, C.concrete, 0, "Shaded")
equip("960-AB-001", "Accommodation blocks (12 x 2-storey, 16 ensuite rooms each)", A960, "24 x 3.4 m modules", "192 rooms")
label(["CAMP ACCOMMODATION VILLAGE (960)", "192 ensuite rooms"], (247.0, 158.0, 15.0), "area")
# --- covered walkways (spine + north-south connector)
cw = [box(54.0, 2.0, 0.1, (220.0, 131.0, 3.0)), box(4.0, 49.0, 0.1, (245.0, 133.0, 3.0))]
cwp = [cyl(0.06, 3.0, (x_, y_, 0)) for x_ in range(220, 275, 3) for y_ in (131.1, 132.9)]
cwp += [cyl(0.06, 3.0, (x_, y_, 0)) for x_ in (245.1, 248.9) for y_ in range(134, 183, 3)]
add(g960, "960 covered walkways - roofs", cw, C.block_roof, 30, "Shaded")
add(g960, "960 covered walkways - posts", cwp, C.galv, 0, "Shaded")
add(g960, "960 walkway slabs", [box(54.0, 2.0, 0.06, (220.0, 131.0, 0.0)), box(4.0, 49.0, 0.06, (245.0, 133.0, 0.0))], C.concrete, 0, "Shaded")
# --- shared facilities
building(g960, b960, "960-MH-001 Wet mess, kitchen & dining hall", 220.0, 116.0, 246.0, 130.0, 5.0, 1.5, C.admin, C.roof, 0, 0, pitched=True)
add(g960, "960-MH-001 windows, kitchen exhaust & coolrooms", [cbox(1.6, 0.08, 1.4, (222.0 + 2.4 * i, 130.04, 1.2)) for i in range(10)]
    + [cbox(1.2, 1.2, 0.8, (224.0 + 4.0 * i, 119.0, 6.3)) for i in range(3)] + [cbox(4.0, 3.0, 2.8, (248.5, 119.0, 0))], (0.62, 0.66, 0.70))
equip("960-MH-001", "Wet mess, commercial kitchen & dining hall", A960, "26 x 14 m, 200 seats", "")
building(g960, b960, "960-RC-001 Camp reception & administration", 252.0, 116.0, 264.0, 123.0, 3.6, 0.0, C.admin, C.roof, 0, 0, pitched=False)
add(g960, "960-RC-001 entrance canopy", [cbox(5.0, 2.5, 0.2, (258.0, 114.75, 3.2)), cyl(0.08, 3.2, (255.7, 113.8, 0)), cyl(0.08, 3.2, (260.3, 113.8, 0))],
    C.block_roof)
building(g960, b960, "960-LD-001 Laundry", 252.0, 125.0, 264.0, 130.5, 3.6, 0.0, C.admin, C.roof, 0, 0, pitched=False)
building(g960, b960, "960-GY-001 Gym & recreation room", 268.0, 116.0, 282.0, 127.0, 5.0, 1.2, C.admin, C.roof, 0, 0, pitched=True)
equip("960-RC-001", "Camp reception & administration", A960, "12 x 7 m", "")
equip("960-LD-001", "Camp laundry", A960, "12 x 5.5 m", "")
equip("960-GY-001", "Gym & recreation room", A960, "14 x 11 m", "")
# pool, sports court, BBQ shelter
add(g960, "960-PL-001 Pool deck", box(18.0, 10.0, 0.25, (286.0, 116.0, 0.0)).cut(box(12.0, 5.0, 0.4, (289.0, 118.5, -0.05))), (0.88, 0.85, 0.78), 0, "Shaded")
add(g960, "960-PL-001 Pool water", box(12.0, 5.0, 0.05, (289.0, 118.5, 0.1)), C.pool_w, 10, "Shaded")
add(g960, "960-PL-001 Pool fence (glass)", [box(18.0, 0.04, 1.2, (286.0, 116.0, 0.25)), box(18.0, 0.04, 1.2, (286.0, 125.96, 0.25)),
                                             box(0.04, 10.0, 1.2, (286.0, 116.0, 0.25)), box(0.04, 10.0, 1.2, (303.96, 116.0, 0.25))], C.glass, 60, "Shaded")
add(g960, "960-PL-001 shade sail", [poly_face([(287.0, 117.0, 3.6), (295.0, 117.0, 3.0), (291.0, 125.0, 3.8)]).extrude(V(0, 0, 30)),
                                    cyl(0.08, 3.8, (287.0, 117.0, 0)), cyl(0.08, 3.8, (295.0, 117.0, 0)), cyl(0.08, 3.8, (291.0, 125.0, 0))], (0.95, 0.95, 0.90))
equip("960-PL-001", "Swimming pool with shade sail", A960, "12 x 5 m", "")
add(g960, "960-SC-001 Multi-sports court surface", box(26.0, 16.0, 0.1, (278.0, 136.0, 0.0)), C.court, 0, "Shaded")
lines_ = [box(26.0, 0.1, 0.02, (278.0, 136.0 + d, 0.1)) for d in (0.5, 8.0, 15.4)] + [box(0.1, 16.0, 0.02, (278.0 + d, 136.0, 0.1)) for d in (0.5, 13.0, 25.4)]
add(g960, "960-SC-001 court markings", lines_, C.marking, 0, "Shaded")
cf = []
for (a_, b_) in (((278.0, 136.0), (304.0, 136.0)), ((304.0, 136.0), (304.0, 152.0)), ((304.0, 152.0), (278.0, 152.0)), ((278.0, 152.0), (278.0, 136.0))):
    L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
    n = int(math.ceil(L / 3.0))
    for i in range(n + 1):
        t = float(i) / n
        cf.append(cyl(0.05, 3.6, (a_[0] + (b_[0] - a_[0]) * t, a_[1] + (b_[1] - a_[1]) * t, 0)))
add(g960, "960-SC-001 court fence posts", cf, C.fence, 0, "Shaded")
add(g960, "960-SC-001 court fence mesh", [box(26.0, 0.02, 3.4, (278.0, 136.0, 0.1)), box(26.0, 0.02, 3.4, (278.0, 152.0, 0.1)),
                                          box(0.02, 16.0, 3.4, (278.0, 136.0, 0.1)), box(0.02, 16.0, 3.4, (304.0, 136.0, 0.1))], C.fence, 80, "Shaded")
equip("960-SC-001", "Multi-sports court (tennis / basketball)", A960, "26 x 16 m", "")
add(g960, "960-BB-001 BBQ & recreation shelter", [box(16.0, 9.0, 0.2, (283.0, 156.0, 3.2)), box(16.0, 9.0, 0.1, (283.0, 156.0, 0.0))]
    + [cyl(0.1, 3.2, (x_, y_, 0)) for x_ in (283.3, 290.9, 298.7) for y_ in (156.3, 164.7)]
    + [cbox(2.4, 0.9, 0.75, (287.0 + 4.0 * (i % 3), 158.5 + 4.0 * (i // 3), 0)) for i in range(6)], (0.55, 0.42, 0.30))
equip("960-BB-001", "BBQ & recreation shelter", A960, "16 x 9 m", "")
# --- services: potable water, sewage treatment, power, hydrants
add(g960, "960-TK-001 Camp potable water tank", [cyl(3.0, 5.0, (299.0, 170.0, 0.2)), cone(3.0, 0.3, 0.4, (299.0, 170.0, 5.2))], (0.75, 0.88, 0.95))
equip("960-TK-001", "Camp potable water tank", A960, "D6 x H5 m, 140 m3", "from 810-WT-001")
stp = [cyl(2.0, 3.0, (288.0, 182.0, 0.2)), cyl(2.0, 3.0, (293.5, 182.0, 0.2)), cbox(6.1, 2.4, 2.6, (300.0, 182.0, 0.2)), cbox(3.0, 2.0, 1.2, (300.0, 178.0, 0.2))]
add(g960, "960-STP-001 Packaged sewage treatment plant", stp, (0.60, 0.66, 0.62))
equip("960-STP-001", "Packaged sewage treatment plant (MBR)", A960, "75 m3/d", "treated effluent to dust suppression")
add(g960, "960-KS-001 Camp kiosk substation", cbox(3.0, 2.0, 2.2, (212.5, 112.0, 0.1)), C.ehouse)
equip("960-KS-001", "Camp kiosk substation", A960, "1.5 MVA 11/0.415 kV", "camp power")
add(g960, "960 buried power duct & fire main",
    [polyline([(140.5, 91.8, -0.9), (212.5, 91.8, -0.9), (212.5, 112.0, -0.9)], 0.15)], C.duct, 0, "Shaded")
hyd = [polyline([(214.0, 94.0, -1.2), (214.0, 186.0, -1.2), (276.0, 186.0, -1.2), (276.0, 132.0, -1.2)], 0.1)]
for (hx, hy) in ((215.0, 112.0), (215.0, 150.0), (215.0, 186.0), (276.0, 184.0), (276.0, 150.0), (276.0, 133.2)):
    hyd += [rod((hx, hy, -1.2), (hx, hy, 0.0), 0.1), cyl(0.16, 0.9, (hx, hy, 0.0)), cyl(0.2, 0.12, (hx, hy, 0.9)),
            rod((hx - 0.28, hy, 0.6), (hx + 0.28, hy, 0.6), 0.06)]
add(g960, "960 camp fire hydrants & buried main", hyd, C.p_fire)
# --- perimeter fence with gate, car park, bus, vehicles
fp, fm = [], []
for (a_, b_) in (((216.0, 114.0), (255.0, 114.0)), ((269.0, 114.0), (306.0, 114.0)), ((306.0, 114.0), (306.0, 190.0)), ((306.0, 190.0), (216.0, 190.0)),
                 ((216.0, 190.0), (216.0, 114.0))):
    L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
    n = int(math.ceil(L / 3.0))
    for i in range(n + 1):
        t = float(i) / n
        fp.append(cyl(0.05, 2.1, (a_[0] + (b_[0] - a_[0]) * t, a_[1] + (b_[1] - a_[1]) * t, 0)))
    if a_[0] == b_[0]:
        fm.append(box(0.02, abs(b_[1] - a_[1]), 1.9, (a_[0] - 0.01, min(a_[1], b_[1]), 0.1)))
    else:
        fm.append(box(abs(b_[0] - a_[0]), 0.02, 1.9, (min(a_[0], b_[0]), a_[1] - 0.01, 0.1)))
add(g960, "960-FN-001 Camp perimeter fence posts", fp, C.fence, 0, "Shaded")
add(g960, "960-FN-001 Camp perimeter fence mesh", fm, C.fence, 75, "Shaded")
equip("960-FN-001", "Camp perimeter fence & pedestrian gate", A960, "~330 m", "")
cpm = [box(0.12, 5.0, 0.03, (230.0 + 2.5 * i, 107.0, -0.1)) for i in range(26)]
add(g960, "960-CP-001 car park markings", cpm, C.marking, 0, "Shaded")
equip("960-CP-001", "Camp car park & bus bay", A960, "25 bays + 2 coach bays", "FIFO bus transfers")
bus = [cbox(12.0, 2.55, 3.0, (0, 0, 0.45)), cbox(11.0, 2.6, 0.9, (0.2, 0, 1.9))]
bw = [Part.makeCylinder(0.5 * M, 0.3 * M, V(wx * M, (wy - 0.15) * M, 0.5 * M), V(0, 1, 0)) for wx in (-4.0, 3.8) for wy in (-1.2, 1.2)]
add(g960, "960 FIFO coach", place([bus[0]], 240.0, 104.0, 0, 0), (0.95, 0.95, 0.95))
add(g960, "960 FIFO coach windows", place([bus[1]], 240.0, 104.0, 0, 0), C.glass, 20, "Shaded")
add(g960, "960 FIFO coach wheels", place(bw, 240.0, 104.0, 0, 0), C.tyre, 0, "Shaded")
for k, bi in enumerate((3, 4, 7, 10, 11, 15, 18, 21)):
    b_, w_, col = car(230.0 + 2.5 * bi + 1.25, 109.5, 90, k + 1)
    add(g960, "960 camp vehicle %02d" % (k + 1), b_, col)
    add(g960, "960 camp vehicle %02d wheels" % (k + 1), w_, C.tyre, 0, "Shaded")
# --- landscaping: lawns and shade trees
lawns = [box(24.0, 4.0, 0.06, (bx0, ROWS[2 * k + 1] + 3.4, 0.0)) for (bx0, bx1) in COLS for k in range(2)]
lawns += [box(1.5, 46.0, 0.06, (217.2, 134.0, 0.0))]
add(g960, "960 lawns", lawns, C.lawn, 0, "Shaded")
trees_c, trees_t = [], []
for (tx_, ty_) in ((223.0, 148.8), (232.0, 148.8), (241.0, 148.8), (253.0, 148.8), (262.0, 148.8), (271.0, 148.8),
                   (223.0, 165.6), (232.0, 165.6), (241.0, 165.6), (253.0, 165.6), (262.0, 165.6), (271.0, 165.6),
                   (217.9, 124.0), (281.0, 132.0), (300.0, 132.0), (281.0, 172.0), (300.0, 154.0), (230.0, 186.0), (260.0, 186.0)):
    trees_t.append(cyl(0.15, 2.6, (tx_, ty_, 0)))
    trees_c.append(sph(1.8, (tx_, ty_, 3.8)))
add(g960, "960 shade trees - trunks", trees_t, C.trunk, 0, "Shaded")
add(g960, "960 shade trees - crowns", trees_c, C.crown, 0, "Shaded")
for txt, x_, y_ in (("Wet mess & kitchen", 233.0, 123.0), ("Reception", 258.0, 119.5), ("Laundry", 258.0, 127.8), ("Gym", 275.0, 121.5),
                    ("Pool", 295.0, 121.0), ("Sports court", 291.0, 144.0), ("BBQ shelter", 291.0, 160.5), ("STP", 293.0, 182.0)):
    label(txt, (x_, y_, 8.0))
label(["CAMP CAR PARK", "& bus bay"], (262.0, 107.0, 6.0), "area")
b960.flush(g960, "960")

# ======================================================================================
# 970 AIRSTRIP (runway 09/27, 2,000 x 30 m sealed, Code 3C - Dash 8-400 / F100 class FIFO)
# ======================================================================================
g970 = group("G970", "970 Airstrip 09/27 (runway, taxiway, apron, terminal, fuel, ARFF)")
b970 = Bag()
A970 = "970 Airstrip"
RX0, RX1, RYC, RW = -900.0, 1100.0, 380.0, 30.0
add(g970, "970 graded runway strip & end safety areas", box(RX1 - RX0 + 120.0, 150.0, 0.12, (RX0 - 60.0, RYC - 75.0, -0.28)), C.strip, 0, "Shaded")
add(g970, "970 runway shoulders", box(RX1 - RX0, RW + 6.0, 0.15, (RX0, RYC - RW / 2 - 3.0, -0.25)), C.shoulder, 0, "Shaded")
add(g970, "970-RW-001 Runway 09/27 (sealed)", box(RX1 - RX0, RW, 0.18, (RX0, RYC - RW / 2, -0.2)), C.asphalt, 0, "Shaded")
equip("970-RW-001", "Runway 09/27 (sealed, Code 3C)", A970, "2,000 x 30 m + 3 m shoulders", "Dash 8-400 / F100 FIFO charter")
mk = []
x_ = RX0 + 60.0
while x_ + 30.0 <= RX1 - 60.0:
    mk.append(box(30.0, 0.9, 0.02, (x_, RYC - 0.45, -0.02)))
    x_ += 50.0
for ey in (RYC - RW / 2 + 0.6, RYC + RW / 2 - 1.5):
    mk.append(box(RX1 - RX0, 0.9, 0.02, (RX0, ey, -0.02)))
for xs in (RX0 + 6.0, RX1 - 36.0):
    for off in (1.8, 5.4, 9.0, 12.6):
        for sg in (-1, 1):
            mk.append(box(30.0, 1.8, 0.02, (xs, RYC + sg * off - 0.9, -0.02)))
for xs in (RX0 + 300.0, RX1 - 345.0):
    for sg in (-1, 1):
        mk.append(box(45.0, 4.0, 0.02, (xs, RYC + sg * 6.0 - 2.0, -0.02)))
SEG7 = {"0": "abcdef", "2": "abged", "7": "abc", "9": "abcdfg"}


def digit_marks(ch, O, R, U, Wd=5.0, Hd=9.0, t=1.0):
    segs = {"a": (0, Hd - t, Wd, Hd), "d": (0, 0, Wd, t), "g": (0, Hd / 2 - t / 2, Wd, Hd / 2 + t / 2), "b": (Wd - t, Hd / 2, Wd, Hd),
            "c": (Wd - t, 0, Wd, Hd / 2), "e": (0, 0, t, Hd / 2), "f": (0, Hd / 2, t, Hd)}
    out = []
    for sn in SEG7[ch]:
        u0, v0, u1, v1 = segs[sn]
        p1 = (O[0] + R[0] * u0 + U[0] * v0, O[1] + R[1] * u0 + U[1] * v0)
        p2 = (O[0] + R[0] * u1 + U[0] * v1, O[1] + R[1] * u1 + U[1] * v1)
        xa, xb = sorted((p1[0], p2[0]))
        ya, yb = sorted((p1[1], p2[1]))
        out.append(box(xb - xa, yb - ya, 0.02, (xa, ya, -0.02)))
    return out


# RWY 09 (west threshold, landing eastbound): up = +x, right = south
mk += digit_marks("0", (RX0 + 45.0, RYC + 6.5), (0, -1), (1, 0)) + digit_marks("9", (RX0 + 45.0, RYC - 1.5), (0, -1), (1, 0))
# RWY 27 (east threshold, landing westbound): up = -x, right = north
mk += digit_marks("2", (RX1 - 45.0, RYC - 6.5), (0, 1), (-1, 0)) + digit_marks("7", (RX1 - 45.0, RYC + 1.5), (0, 1), (-1, 0))
add(g970, "970 runway markings (threshold, designators 09/27, centreline, aiming points, edges)", mk, C.rw_white, 0, "Shaded")
# airfield ground lighting
lt_post, lt_w, lt_g, lt_b = [], [], [], []
x_ = RX0
while x_ <= RX1 + 0.1:
    for ly in (RYC - RW / 2 - 1.0, RYC + RW / 2 + 1.0):
        lt_post.append(cyl(0.06, 0.35, (x_, ly, -0.1)))
        lt_w.append(sph(0.13, (x_, ly, 0.3)))
    x_ += 60.0
for lx in (RX0 - 0.6, RX1 + 0.6):
    yy = RYC - RW / 2 - 1.0
    while yy <= RYC + RW / 2 + 1.01:
        lt_post.append(cyl(0.06, 0.35, (lx, yy, -0.1)))
        lt_g.append(sph(0.13, (lx, yy, 0.3)))
        yy += 4.0
yy = 294.0
while yy <= RYC - RW / 2 - 4.0:
    for lx in (290.5, 309.5):
        lt_post.append(cyl(0.05, 0.3, (lx, yy, -0.1)))
        lt_b.append(sph(0.1, (lx, yy, 0.25)))
    yy += 12.0
add(g970, "970-AGL light fittings (posts)", lt_post, C.galv, 0, "Shaded")
add(g970, "970-AGL runway edge lights", lt_w, C.agl, 0, "Shaded")
add(g970, "970-AGL threshold lights (green)", lt_g, C.agl_green, 0, "Shaded")
add(g970, "970-AGL taxiway edge lights (blue)", lt_b, C.agl_blue, 0, "Shaded")
papi = [cbox(1.2, 0.8, 0.7, (RX0 + 300.0, y_, 0.0)) for y_ in (RYC + 30.0, RYC + 39.0, RYC + 48.0, RYC + 57.0)]
papi += [cbox(1.2, 0.8, 0.7, (RX1 - 300.0, y_, 0.0)) for y_ in (RYC - 30.0, RYC - 39.0, RYC - 48.0, RYC - 57.0)]
add(g970, "970-AGL PAPI units (RWY 09 & 27)", papi, (0.85, 0.85, 0.20))
equip("970-AGL-001", "Airfield ground lighting (edge, threshold, taxiway, PAPI, beacon)", A970, "pilot-activated", "night FIFO operations")
ws = []
for (wx, wy) in ((RX0 + 80.0, RYC + 40.0), (RX1 - 80.0, RYC - 40.0)):
    ws += [cyl(0.08, 6.5, (wx, wy, 0)), cone_x(0.45, 0.18, wx, wx + 3.6, wy, 6.2)]
add(g970, "970-WS-001/002 Windsocks", ws, C.windsock)
equip("970-WS-001", "Illuminated windsocks (2)", A970, "", "")
# taxiway and apron
add(g970, "970-TW-001 Taxiway (sealed)", box(18.0, RYC - RW / 2 - 292.0, 0.18, (291.0, 292.0, -0.2)), C.asphalt, 0, "Shaded")
add(g970, "970-AP-001 Apron (concrete)", box(120.0, 60.0, 0.2, (240.0, 232.0, -0.22)), C.concrete, 0, "Shaded")
ym = [box(0.15, RYC - RW / 2 - 292.0, 0.02, (299.925, 292.0, -0.02))]
for sx in (270.0, 300.0, 330.0):
    ym += [box(0.15, 42.0, 0.02, (sx - 0.075, 250.0, -0.02)), box(4.0, 0.3, 0.02, (sx - 2.0, 249.85, -0.02))]
add(g970, "970 taxiway & apron markings", ym, C.taxi_yel, 0, "Shaded")
equip("970-TW-001", "Taxiway", A970, "18 x 73 m", "")
equip("970-AP-001", "Apron (3 aircraft stands)", A970, "120 x 60 m", "")
# generic twin-turboprop airliner parked on stand 2 (nose to the terminal)
afb = [cyl_x(1.35, -14.0, 12.0, 0, 3.0), cone_x(1.35, 0.3, 12.0, 15.0, 0, 3.0), Part.makeCone(1.35 * M, 0.35 * M, 4.0 * M, P(-14.0, 0, 3.0), V(-1, 0, 0.12))]
afb += [box(3.0, 28.0, 0.35, (-0.5, -14.0, 4.3)), box(4.0, 0.3, 5.0, (-17.5, -0.15, 4.0)), box(3.0, 10.0, 0.25, (-18.0, -5.0, 9.0))]
afl = [cyl_x(0.6, -1.5, 3.0, -4.2, 3.9), cyl_x(0.6, -1.5, 3.0, 4.2, 3.9)]
afp = [cyl_x(2.0, 3.0, 3.08, -4.2, 3.9), cyl_x(2.0, 3.0, 3.08, 4.2, 3.9)]
afg = [rod((9.5, 0, 1.9), (9.5, 0, 0.5), 0.1), rod((0.5, -4.2, 3.3), (0.5, -4.2, 0.5), 0.15), rod((0.5, 4.2, 3.3), (0.5, 4.2, 0.5), 0.15)]
afw = [Part.makeCylinder(0.45 * M, 0.35 * M, P(wx, wy - 0.175, 0.45), V(0, 1, 0)) for (wx, wy) in ((9.5, 0.0), (0.5, -4.2), (0.5, 4.2))]
afwin = [box(18.0, 0.05, 0.35, (-9.0, sg * 1.33 - 0.025, 3.4)) for sg in (-1, 1)]
add(g970, "970 parked aircraft - fuselage, wing & tail (generic twin turboprop)", place(afb, 300.0, 268.0, 0, -90), C.aircraft)
add(g970, "970 parked aircraft - nacelles & livery", place(afl, 300.0, 268.0, 0, -90), C.livery)
add(g970, "970 parked aircraft - propellers & gear", place(afp + afg + afw, 300.0, 268.0, 0, -90), (0.15, 0.15, 0.16), 0, "Shaded")
add(g970, "970 parked aircraft - cabin windows", place(afwin, 300.0, 268.0, 0, -90), (0.20, 0.25, 0.30), 0, "Shaded")
rf = [cbox(8.0, 2.5, 1.0, (0, 0, 0.5)), cbox(2.0, 2.4, 2.2, (3.2, 0, 1.0)), cyl_x(1.1, -3.8, 1.8, 0, 2.6)]
rfw = [Part.makeCylinder(0.5 * M, 0.3 * M, V(wx * M, (wy - 0.15) * M, 0.5 * M), V(0, 1, 0)) for wx in (-2.5, 2.8) for wy in (-1.15, 1.15)]
add(g970, "970 aviation refueller truck", place(rf, 330.0, 262.0, 0, 90), (0.85, 0.85, 0.20))
add(g970, "970 refueller wheels", place(rfw, 330.0, 262.0, 0, 90), C.tyre, 0, "Shaded")
# terminal (landside) + airside path, car park, road
building(g970, b970, "970-TB-001 Air terminal", 250.0, 216.0, 280.0, 228.0, 4.5, 0.0, C.admin, C.roof, 0, 0, pitched=False)
add(g970, "970-TB-001 glazing & entrance canopy", [box(26.0, 0.08, 2.6, (252.0, 228.0, 0.3)), box(6.0, 0.08, 2.6, (262.0, 215.92, 0.0))], C.glass, 25,
    "Shaded")
add(g970, "970-TB-001 canopy", [cbox(10.0, 3.0, 0.2, (265.0, 214.5, 3.5)), cyl(0.08, 3.5, (260.5, 213.3, 0)), cyl(0.08, 3.5, (269.5, 213.3, 0))],
    C.block_roof)
equip("970-TB-001", "Air terminal (check-in, security screening, departure lounge)", A970, "30 x 12 m", "~100 pax per flight")
add(g970, "970 airside path & landside car park", [box(6.0, 4.2, 0.2, (262.0, 228.0, -0.22)), box(22.0, 26.0, 0.2, (284.0, 200.0, -0.3)),
                                                   box(4.0, 114.0, 0.18, (307.0, 100.0, -0.3))], C.asphalt, 0, "Shaded")
add(g970, "970 car park markings", [box(0.12, 5.0, 0.03, (285.0 + 2.5 * i, 220.0, -0.1)) for i in range(9)], C.marking, 0, "Shaded")
for k, bi in enumerate((1, 2, 5, 7)):
    b_, w_, col = car(285.0 + 2.5 * bi + 1.25, 222.5, 90, k + 2)
    add(g970, "970 terminal car park vehicle %d" % (k + 1), b_, col)
    add(g970, "970 terminal car park vehicle %d wheels" % (k + 1), w_, C.tyre, 0, "Shaded")
# ARFF / airport equipment shed + fire tender
building(g970, b970, "970-AR-001 ARFF & airport equipment shed", 370.0, 214.0, 392.0, 228.0, 6.5, 1.0, C.bldg, C.roof, 0, 0, pitched=True)
add(g970, "970-AR-001 roller doors", [cbox(5.0, 0.12, 5.0, (x_, 228.06, 0)) for x_ in (375.0, 381.0, 387.0)], (0.75, 0.15, 0.12))
add(g970, "970 ARFF pad", box(14.0, 10.0, 0.2, (374.0, 230.0, -0.22)), C.concrete, 0, "Shaded")
ft = [cbox(9.0, 2.6, 1.4, (0, 0, 0.6)), cbox(2.6, 2.5, 2.4, (3.3, 0, 1.0)), cbox(5.5, 2.5, 1.6, (-1.5, 0, 2.0))]
ftw = [Part.makeCylinder(0.55 * M, 0.35 * M, V(wx * M, (wy - 0.175) * M, 0.55 * M), V(0, 1, 0)) for wx in (-3.0, -1.4, 3.0) for wy in (-1.2, 1.2)]
add(g970, "970 ARFF fire tender", place(ft, 381.0, 236.0, 0, 90), (0.85, 0.12, 0.10))
add(g970, "970 ARFF fire tender wheels", place(ftw, 381.0, 236.0, 0, 90), C.tyre, 0, "Shaded")
equip("970-AR-001", "ARFF / airport equipment shed with fire tender", A970, "22 x 14 m", "aerodrome emergency response")
# Jet A-1 fuel facility
add(g970, "970-FF-001 Jet A-1 storage tanks (self-bunded)", [cyl_x(1.6, 375.0, 389.0, y_, 2.0) for y_ in (252.0, 260.0)]
    + [cbox(0.6, 2.6, 0.6, (x_, y_, 0.0)) for x_ in (377.0, 387.0) for y_ in (252.0, 260.0)], (0.92, 0.92, 0.90))
add(g970, "970-FF-001 pump, filter & loading skid", [cbox(3.0, 2.0, 1.8, (393.5, 256.0, 0.0)), cbox(1.0, 4.0, 3.5, (397.5, 256.0, 0.0))], (0.85, 0.20, 0.15))
add(g970, "970-FF-001 fuel facility pad", box(30.0, 28.0, 0.2, (370.0, 240.0, -0.22)), C.concrete, 0, "Shaded")
bund(b970, 372.0, 248.0, 398.0, 266.0, 1.0)
equip("970-FF-001", "Jet A-1 fuel facility (2 x 55 kL, filtration, loading)", A970, "2 x D3.2 x 14 m", "aircraft refuelling")
add(g970, "970 aerodrome beacon", [cyl(0.2, 14.0, (402.0, 226.0, 0)), cbox(0.8, 0.8, 0.8, (402.0, 226.0, 14.0))], (0.85, 0.85, 0.20))
# airside perimeter fence with gates
af_p, af_m = [], []
FX0, FX1, FY0, FY1 = -965.0, 1165.0, 230.0, 460.0
segs_ = [((FX0, FY0), (262.0, FY0)), ((268.0, FY0), (375.0, FY0)), ((387.0, FY0), (FX1, FY0)), ((FX1, FY0), (FX1, FY1)), ((FX1, FY1), (FX0, FY1)),
         ((FX0, FY1), (FX0, FY0))]
for (a_, b_) in segs_:
    L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
    n = max(1, int(math.ceil(L / 15.0)))
    for i in range(n + 1):
        t = float(i) / n
        af_p.append(cyl(0.05, 2.4, (a_[0] + (b_[0] - a_[0]) * t, a_[1] + (b_[1] - a_[1]) * t, 0)))
    if a_[0] == b_[0]:
        af_m.append(box(0.02, abs(b_[1] - a_[1]), 2.2, (a_[0] - 0.01, min(a_[1], b_[1]), 0.1)))
    else:
        af_m.append(box(abs(b_[0] - a_[0]), 0.02, 2.2, (min(a_[0], b_[0]), a_[1] - 0.01, 0.1)))
add(g970, "970-FN-001 Airside perimeter fence posts", af_p, C.fence, 0, "Shaded")
add(g970, "970-FN-001 Airside perimeter fence mesh", af_m, C.fence, 80, "Shaded")
equip("970-FN-001", "Airside security / fauna fence", A970, "~4.7 km, 2.4 m", "")
label(["AIRSTRIP 09/27 (970)", "2,000 m x 30 m sealed"], (100.0, RYC, 40.0), "area")
label("RWY 09", (RX0 + 50.0, RYC - 30.0, 10.0), "area")
label("RWY 27", (RX1 - 50.0, RYC + 30.0, 10.0), "area")
# site-scale names, shown only in the wide site renders (individual area names would pile up there)
label(["PROCESS PLANT", "1.0 Mtpa Cu-Au CIP"], (-20.0, 30.0, 45.0), "site")
label(["SUPPORT FACILITIES", "admin, workshop, warehouse, lab"], (150.0, 95.0, 30.0), "site")
label(["MAIN SUBSTATION 132/11 kV"], (130.0, 12.0, 30.0), "site")
for txt, x_, y_, z_ in (("Air terminal", 265.0, 222.0, 8.0), ("Apron", 300.0, 262.0, 14.0), ("Jet A-1 fuel", 385.0, 256.0, 7.0),
                        ("ARFF shed", 381.0, 221.0, 10.0)):
    label(txt, (x_, y_, z_))
b970.flush(g970, "970")

# area captions
label(["COPPER FLOTATION (200)", "rougher-scavenger-cleaner-column"], (-22, 46.5, 8.5), "area")
label(["LEACH (300)"], (8.5, 7.0, 17.5), "area")
label(["CIP ADSORPTION (310)", "6 stages, counter-current carbon"], (20, -5.5, 10.5), "area")
label(["TAILS THICKENER & DETOX (320)"], (2, -26, 13.0), "area")
label(["ELUTION & REGENERATION (400/410)"], (52, 9.5, 16.0), "area")
label(["SART - Cu RECOVERY & CN RECYCLE (600)"], (39, -44, 9.0), "area")

doc.recompute()

# ======================================================================================
# equipment list + design basis (spreadsheets + CSV)
# ======================================================================================
solids_th = 125.0
flot_flow = solids_th / 2.7 + solids_th * 0.65 / 0.35
leach_solids = solids_th * 0.97
leach_flow = leach_solids / 2.7 + leach_solids * 0.55 / 0.45
v_cell = math.pi * 1.6 ** 2 * (3.2 - 0.3)
v_leach = math.pi * 6.5 ** 2 * (14.0 - 0.6)
v_cip = math.pi * 3.5 ** 2 * (7.5 - 0.6)
v_acid = math.pi * 4.5 ** 2 * (10.0 - 0.6)
BASIS = [
    ("Plant feed", "1.0 Mtpa Cu-Au ore (125 t/h, 8,000 h/a), primary crushed to -150 mm"),
    ("Primary crushing", "direct truck tipping (+9 m MSE wall) into ~100 t ROM bin, static grizzly + rock breaker,"
                         " 1.5 x 6.2 m vibrating grizzly feeder, 1,100 x 1,400 mm jaw crusher (160 kW), ~220 t/h at 65% utilisation"),
    ("Coarse ore stockpile", "conical, ~4,000 t total / ~1,500 t live; 3 apron feeders in reclaim tunnel"),
    ("Grinding (SABC)", "SAG 6.1 m x 3.2 m EGL (1.6 MW) + ball mill 4.3 m x 6.4 m EGL (1.8 MW), ~27 kWh/t total"),
    ("Pebble circuit", "SAG trommel O/S (~20% of new feed) -> 250 kW cone crusher -> back to SAG feed conveyor"),
    ("Classification", "6 x 500 mm hydrocyclones (4 operating), ~250% circulating load, O/F P80 106 um to flotation"),
    ("Gravity concentration", "~30% cyclone U/F bleed -> 2 mm scalping screen -> 2 x 48-inch centrifugal concentrators;"
                              " concentrate -> intensive leach reactor -> dedicated EW cell (gravity Au typically 20-50%, ore dependent)"),
    ("Flotation feed", "35%% solids, %.0f m3/h slurry" % flot_flow),
    ("Rougher + scavenger", "8 x 25 m3 tank cells, %.0f min total" % (8 * v_cell / flot_flow * 60)),
    ("Cleaning", "3 x 8 m3 cleaner cells + D2.4 m column re-cleaner"),
    ("Cu concentrate (product 1)", "~3% mass pull, ~3.8 t/h, 22-28% Cu (indicative); includes sulphidised oxide Cu in mode B"),
    ("Mode A - sulphide ore", "xanthate flotation; tails direct to leach/CIP; SART on CN-soluble Cu; oxide circuits bypassed"),
    ("Mode B - mixed ore", "+ oxide flotation: NaHS sulphidisation conditioner + 4 x 25 m3 cells (malachite/azurite)"),
    ("Mode C - oxide-rich ore", "flotation tails -> acid leach -> CCD -> PLS to SX-EW; washed residue neutralised -> leach/CIP"),
    ("Acid leach (mode C)", "3 x %.0f m3 live, %.1f h at %.0f m3/h, pH 1.5-2.0, rubber lined" % (v_acid, 3 * v_acid / flot_flow, flot_flow)),
    ("CCD washing (mode C)", "3 x D16 m high-rate thickeners, raffinate wash; residue neutralised to pH 10.5 with lime"),
    ("SX-EW (Cu product 3)", "2 extraction + 1 strip mixer-settlers; 28-cell tankhouse; ~4,000 t/a LME Grade A cathode at 2 g/L Cu PLS"),
    ("Leach feed", "flotation tails thickened to 45%% solids, %.0f m3/h" % leach_flow),
    ("Leach", "2 x %.0f m3 live, %.1f h total residence" % (v_leach, 2 * v_leach / leach_flow)),
    ("CIP adsorption", "6 x %.0f m3 live, %.1f h per stage, %.1f h total" % (v_cip, v_cip / leach_flow, 6 * v_cip / leach_flow)),
    ("Carbon", "15 g/L in CIP (~%.1f t per tank), 5 t elution batch per day" % (v_cip * 0.015)),
    ("Elution", "AARL with cold-cyanide Cu pre-strip; acid wash; rotary kiln regeneration"),
    ("Gold (product)", "electrowinning -> calcine -> induction smelt -> dore"),
    ("Cu recovery from solution (product 2)", "SART on tails thickener O/F: Cu2S 60-70% Cu, NaCN regenerated"),
    ("Cyanide balance", "SART returns most CN bound to Cu as free NaCN to leach"),
    ("Tails", "tails thickener U/F -> SO2/air detox (WAD CN < 50 mg/L) -> TSF"),
    ("Tailings storage", "Stage 1 HDPE-lined paddock TSF, 600 x 450 m toe, 18 m embankment (1V:3H d/s, 1V:2H u/s, 8 m crest),"
                         " ~%.1f Mm3 (~%.0f years); later downstream raises" % (cap / 1e6, cap * 1.35 / 0.97e6)),
    ("Tailings deposition", "sub-aerial spigotting from west & south crest ring main; decant pond in NE corner with pump barge"),
    ("Water management", "decant + underdrain -> return water pond -> 450 m3 process water tank -> grinding & flotation"),
    ("Note (TSF location)", "TSF drawn ~40 m south of the plant for compactness; normally 1-5 km away"),
    ("Process water", "450 m3 PW tank (TSF return + raw make-up) -> SAG feed chute, cyclone pumpbox, flotation launder sprays"),
    ("Raw & fire water", "~750 m3 raw water tank from bore field (300 m3 fire reserve); electric + diesel + jockey fire pumps; buried hydrant ring"),
    ("Gland seal & potable", "gland seal water tank + pumps to slurry pump glands; containerised potable WTP; 8 safety showers / eyewash"),
    ("Reagents (central)", "flocculant to 8 thickeners, PAX + MIBC to flotation, CuSO4 to detox, antiscalant; dosing skid; racks PR-05/PR-06"),
    ("Power supply", "132 kV grid line, switchyard, 2 x 20 MVA 132/11 kV ONAN transformers (N+1); maximum demand ~12 MW"),
    ("Power distribution", "16-panel 11 kV switchroom -> buried duct banks to 6 area e-houses (11/0.69 kV) + 11 kV OHL to TSF & bore field"),
    ("Large loads", "SAG 1.6 MW + ball 1.8 MW on VSDs (11/3.3 kV 12-pulse), EW rectiformer ~2.1 MW; 3 MVAr capacitor bank / filter"),
    ("Emergency power", "2 x 1.6 MVA diesel gensets for agitators, thickener rakes, carbon screens, gold room, lighting"),
    ("Airstrip", "runway 09/27 2,000 x 30 m sealed (Code 3C: Dash 8-400 / F100 FIFO), taxiway, 3-stand apron, terminal,"
                 " Jet A-1 (2 x 55 kL), ARFF shed, AGL + PAPI, airside fence; ~120 m north of the camp"),
    ("Camp village", "192-room FIFO camp (12 two-storey ensuite blocks), wet mess & kitchen, reception, laundry, gym, pool, court,"
                     " BBQ shelter; STP + potable water; fenced, outside the mine gate"),
    ("Assay laboratory", "32 x 18 m: receipt & drying, crushing/splitting/pulverising, fire assay (fusion + cupellation),"
                         " wet chemistry (AAS, ICP), balance room; ~400 samples/day; dust collector, fume scrubber, gas store"),
    ("Support buildings", "2-storey admin (40 x 14 m) + 40-bay car park + gatehouse; 36 x 24 m workshop (20 t crane) + washdown;"
                          " 30 x 20 m warehouse + 37 x 28 m fenced laydown"),
    ("Note", "Indicative concept layout for visualisation, not an engineered design"),
]


def fill_sheet(name, header, rows, widths):
    sh = doc.addObject("Spreadsheet::Sheet", name)
    cols = "ABCDEFGH"
    for j, h in enumerate(header):
        sh.set("%s1" % cols[j], "'" + h)
        sh.setColumnWidth(cols[j], widths[j])
    for i, r_ in enumerate(rows):
        for j, v in enumerate(r_):
            sh.set("%s%d" % (cols[j], i + 2), "'" + str(v))
    sh.setStyle("A1:%s1" % cols[len(header) - 1], "bold")
    return sh


g_doc = group("GDOC", "Design basis & equipment list")
EQUIP.sort(key=lambda e: e[0])
g_doc.addObject(fill_sheet("Design_Basis", ["Item", "Basis"], BASIS, [220, 620]))
g_doc.addObject(fill_sheet("Equipment_List", ["Tag", "Description", "Area", "Size / rating", "Service"], EQUIP, [110, 360, 150, 230, 300]))
with open(os.path.join(OUT, "CIP_Au_Cu_equipment_list.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Tag", "Description", "Area", "Size / rating", "Service"])
    w.writerows(EQUIP)

doc.recompute()
print("Built %d shape objects, %d equipment items" % (len(OBJS), len(EQUIP)))

# ======================================================================================
# GUI: colours, labels, renders, exports
# ======================================================================================
FC_PATH = os.path.join(OUT, DOC_NAME + ".FCStd")
LOG = os.environ.get("CIP_LOG", "")


def log(msg):
    print(msg)
    if LOG:
        with open(LOG, "a") as fh:
            fh.write(msg + "\n")
            fh.flush()
            os.fsync(fh.fileno())


log("build done: %d objects" % len(OBJS))
if GUI:
    pass
    from pivy import coin

    Gui.updateGui()
    for o, col, tr, mode in OBJS:
        vo = o.ViewObject
        if vo is None:
            continue
        vo.ShapeColor = col
        if tr:
            vo.Transparency = tr
        vo.LineColor = (0.18, 0.18, 0.18)
        vo.LineWidth = 1.0
        vo.DisplayMode = mode or "Flat Lines"
        try:
            vo.Deviation = 0.25          # finer tessellation: smoother tanks, mills and thickeners
            vo.AngularDeflection = 14.0
        except Exception:
            pass
    log("colours applied")
    g_lab = group("GLAB", "Labels (3D text)")
    made = []
    for i, (lines_, pos, kind) in enumerate(LABELS):
        a = doc.addObject("App::Annotation", "Lbl%03d" % i)
        a.LabelText = lines_
        a.Position = P(*pos)
        a.Label = ("Site label - " if kind == "site" else "Label - ") + " ".join(lines_)
        g_lab.addObject(a)
        made.append((a, kind))
    doc.recompute()
    Gui.updateGui()
    for a, kind in made:
        vo = a.ViewObject
        if vo is None:
            continue
        vo.FontSize = 22 if kind == "site" else (17 if kind == "area" else 11)
        vo.Justification = "Center"
        vo.DisplayMode = "Screen"
        vo.TextColor = (0.45, 0.05, 0.05) if kind == "site" else ((0.05, 0.08, 0.35) if kind == "area" else (0.08, 0.08, 0.08))
    Gui.updateGui()

    log("labels done")
    view = Gui.ActiveDocument.ActiveView
    try:
        view.setAxisCross(False)
    except Exception:
        pass
    Gui.SendMsgToActiveView("ViewFit")

    def set_dir(d, up=(0, 0, 1)):
        dz = V(*d)
        dz.normalize()
        zc = dz * -1
        u = V(*up)
        xc = u.cross(zc)
        xc.normalize()
        yc = zc.cross(xc)
        m = App.Matrix(xc.x, yc.x, zc.x, 0, xc.y, yc.y, zc.y, 0, xc.z, yc.z, zc.z, 0, 0, 0, 0, 1)
        q = App.Placement(m).Rotation.Q
        view.getCameraNode().orientation.setValue(q[0], q[1], q[2], q[3])
        Gui.updateGui()

    # ---- render appearance: 2x supersampling (anti-aliasing), sky gradient or paper background, tags hidden in wide shots
    from PIL import Image
    SS = 2

    def set_render_style(on):
        for o_, col_, tr_, mode_ in OBJS:
            vo_ = o_.ViewObject
            if vo_ is not None:
                vo_.LineWidth = 1.6 if on else 1.0
        for a_, kind_ in made:
            if a_.ViewObject is not None:
                a_.ViewObject.FontSize = (22 if kind_ == "site" else (17 if kind_ == "area" else 11)) * (SS if on else 1)

    SITE_KEEP = ("TAILINGS", "AIRSTRIP", "RWY", "CAMP ACCOMMODATION")

    def show_labels(height, tags=None):
        """<=150 m: all tags + area names; <=400 m: area names; wider: site-scale names only"""
        for a_, kind_ in made:
            if a_.ViewObject is None:
                continue
            if height > 1000:      # whole-site view: plant, TSF and airstrip names only
                t_ = a_.LabelText[0]
                vis = t_.startswith("PROCESS PLANT") or any(k in t_ for k in ("TAILINGS", "AIRSTRIP", "RWY"))
            elif height > 400:
                vis = kind_ == "site" or (kind_ == "area" and any(k in a_.LabelText[0] for k in SITE_KEEP))
            elif kind_ == "site":
                vis = False
            elif kind_ == "area":
                vis = True
            else:
                vis = (height <= 150) if tags is None else tags
            a_.ViewObject.Visibility = vis

    def finish(raw, final, w, h, plan):
        im = Image.open(raw).convert("RGBA").resize((w, h), Image.LANCZOS)
        if plan:
            bg = Image.new("RGBA", (w, h), (247, 246, 242, 255))
        else:
            top, hor = Image.new("RGBA", (w, h), (150, 186, 222, 255)), Image.new("RGBA", (w, h), (238, 242, 246, 255))
            mask = Image.linear_gradient("L").resize((w, h))
            bg = Image.composite(hor, top, mask)
        bg.alpha_composite(im)
        bg.convert("RGB").save(final, optimize=True)
        os.remove(raw)

    def shoot(fname, center, height, d, up=(0, 0, 1), w=1920, h=1200, tags=None):
        show_labels(height, tags)
        set_dir(d, up)
        view.fitAll()
        cam = view.getCameraNode()
        vd = V(view.getViewDirection())
        vd.normalize()
        log("  view dir requested %s actual %s" % (str(d), str(tuple(round(c_, 3) for c_ in vd))))
        c = P(*center)
        dist = max(400000.0, height * M * 2.0)
        pos = c - vd * dist
        cam.position.setValue(pos.x, pos.y, pos.z)
        cam.focalDistance.setValue(dist)
        cam.nearDistance.setValue(1000.0)
        cam.farDistance.setValue(dist * 3.0)
        if hasattr(cam, "height"):
            cam.height.setValue(height * M)
        Gui.updateGui()
        rd = os.path.join(OUT, "renders")
        if not os.path.isdir(rd):
            os.makedirs(rd)
        log("saving " + fname)
        raw = os.path.join(rd, "_raw_" + fname)
        view.saveImage(raw, w * SS, h * SS, "Transparent")
        finish(raw, os.path.join(rd, fname), w, h, abs(d[2]) > 0.99)
        log("saved " + fname)

    set_render_style(True)

    SE = (-1.0, 1.15, -0.82)
    shoot("01_overall_SE.png", (-14, 52, 4), 205, SE)
    shoot("02_gold_leach_CIP.png", (17, 2, 6), 46, SE)
    shoot("03_copper_flotation.png", (-16, 45, 3), 42, (-0.8, -1.0, -0.72))
    shoot("04_SART_tails.png", (32, -32, 3), 34, (-0.55, 1.0, -0.75))
    shoot("05_elution_regen_goldroom.png", (60, -2, 5), 36, (-1.0, 1.25, -0.8))
    shoot("06_CIP_tank_closeup.png", (21, -4, 8.5), 22, (-0.9, 0.75, -1.05))
    shoot("07_overall_NW.png", (-14, 52, 4), 205, (1.0, -1.1, -0.85))
    shoot("08_plan_view.png", (-14, 54, 0), 248, (0, 0, -1), up=(0, 1, 0))
    shoot("09_oxide_acid_leach_CCD.png", (-62, 2, 5), 54, SE)
    shoot("10_SX_EW_tankhouse.png", (-54, -44, 3), 44, SE)
    shoot("11_grinding_SABC.png", (-52, 80, 7), 58, SE)
    shoot("12_grinding_from_NE.png", (-50, 84, 6), 64, (-0.8, -1.0, -0.72))
    shoot("13_mill_building_interior.png", (-41, 77, 6), 30, (-0.9, 0.55, -0.75))
    shoot("14_primary_crusher.png", (-97, 138, 6), 44, SE)
    shoot("15_ROM_tipping_from_N.png", (-97, 146, 7), 40, (0.45, -1.0, -0.7))
    shoot("16_site_with_TSF.png", (-14, -190, 5), 560, SE)
    shoot("17_TSF_decant_return_water.png", (115, -170, 8), 150, SE)
    shoot("18_TSF_spigots_SW.png", (-225, -450, 10), 140, (-1.0, -1.0, -0.75))
    shoot("19_gravity_concentration_ILR.png", (-27, 67.5, 5), 30, SE)
    shoot("20_reagents_water_services.png", (64, 44, 4), 46, SE)
    shoot("21_reagent_distribution_PR05.png", (10, 50, 4), 80, (-0.6, -1.0, -0.8))
    shoot("23_main_substation.png", (138, 24, 6), 58, SE)
    shoot("24_switchroom_gensets_OHL.png", (106, 6, 4), 60, SE)
    shoot("25_substation_and_132kV_line.png", (200, 26, 10), 120, (-1.0, 0.8, -0.55))
    shoot("26_admin_workshop_warehouse.png", (158, 98, 5), 96, SE)
    shoot("27_workshop_warehouse_interior.png", (138, 78, 4), 42, (-0.8, 1.0, -0.95))
    shoot("28_assay_laboratory.png", (178, 117, 3), 40, (-0.8, 1.0, -1.0))
    shoot("29_camp_village.png", (262, 146, 4), 96, SE)
    shoot("30_camp_blocks_closeup.png", (248, 156, 4), 40, (-0.8, 1.0, -0.9))
    shoot("31_site_and_airstrip_overview.png", (130, -30, 0), 1420, SE)
    shoot("32_airstrip_apron_terminal.png", (318, 258, 3), 130, SE)
    shoot("33_runway_09_threshold.png", (-845, 380, 0), 75, (1.0, 0.0, -0.45))
    hidden = [o for o in g_site.Group if o.ViewObject is not None]
    for o in hidden:
        o.ViewObject.Visibility = False
    shoot("22_buried_services_plan.png", (25, 20, 0), 240, (0, 0, -1), up=(0, 1, 0))
    for o in hidden:
        o.ViewObject.Visibility = True
    set_render_style(False)
    show_labels(100, True)
    for a_, kind_ in made:
        if kind_ == "site" and a_.ViewObject is not None:
            a_.ViewObject.Visibility = False
    set_dir(SE)
    view.fitAll()

    log("exporting STEP")
    try:
        import ImportGui
        parts = [o for (o, _, _, _) in OBJS]
        ImportGui.export(parts, os.path.join(OUT, DOC_NAME + ".step"))
    except Exception as ex:
        print("STEP export failed:", ex)

log("saving FCStd")
doc.saveAs(FC_PATH)
log("Saved " + FC_PATH)

if os.environ.get("CIP_BATCH") == "1":
    os._exit(0)
