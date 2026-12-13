# -*- coding: utf-8 -*-
"""
General arrangement (GA) drawings generated from the FreeCAD 3D model CIP_Au_Cu_Plant.FCStd.

Hidden-line views are computed with TechDraw.projectEx (plan = view from +Z, elevation = front view looking north)
and drawn on ISO-style sheets with matplotlib: plant grid coordinates, scale bars, north arrow, equipment tags (from the
model's 3D labels), a key plan and the equipment list of the areas shown. Each sheet is written as PDF, SVG and PNG;
the projected edges are also written to DXF (millimetres, plan in plant coordinates, elevation below the plan).

Run from the project folder with FreeCAD's command-line interpreter:
    /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd drawings/tools/make_ga.py
Optional: GA_ONLY="CIP-100-GA-001,CIP-160-GA-001" to rebuild selected sheets.
"""
import os
import sys
import csv
import math
import time

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.path.join(os.getcwd(), "drawings", "tools")
if not os.path.isfile(os.path.join(HERE, "drawing_common.py")):
    HERE = "/Users/mangu/mining plants/drawings/tools"
sys.path.insert(0, HERE)

import FreeCAD as App  # noqa: E402
import Part  # noqa: E402
import TechDraw  # noqa: E402
import Import  # noqa: E402

from drawing_common import Sheet, pt, INK, GREY, ACCENT, LW_THIN, LW_MED, LW_THICK, LW_HEAVY  # noqa: E402
import matplotlib.patheffects as pe  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.patches import Rectangle, Polygon  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
FCSTD = os.path.join(ROOT, "CIP_Au_Cu_Plant.FCStd")
CSVF = os.path.join(ROOT, "CIP_Au_Cu_equipment_list.csv")
OUTD = os.path.join(ROOT, "drawings")
ONLY = [s_.strip() for s_ in os.environ.get("GA_ONLY", "").split(",") if s_.strip()]
LOG = open(os.path.join(OUTD, "tools", "make_ga.log"), "w")
V = App.Vector
SCALES = [100, 200, 250, 500, 1000, 1250, 2000, 2500, 5000, 10000]
HALO = [pe.withStroke(linewidth=2.2, foreground="white")]
PLAN_SKIP = ("roof", "Roof", "crane")      # plan views are cut below roof level
# thin liquid-surface discs inside vessels: invisible in elevation and a trigger for HLR crashes
LIQUIDS = ("slurry level", "clarified", "liquid", "water surface", "froth", "solution level", "electrolyte level", "pool water")


def log(*a):
    LOG.write(" ".join(str(x) for x in a) + "\n")
    LOG.flush()


doc = App.openDocument(FCSTD)
ITEMS = []
for g in doc.Objects:
    if g.TypeId != "App::DocumentObjectGroup" or g.Name in ("GLAB", "GDOC"):
        continue
    for o in g.Group:
        if o.TypeId == "Part::Feature" and not o.Shape.isNull():
            ITEMS.append((g.Name, o))
ANN = [(list(o.LabelText), o.Position, o.Label.startswith("Site label")) for o in doc.Objects if o.TypeId == "App::Annotation"]
EQ = []
with open(CSVF) as f:
    for r in list(csv.reader(f))[1:]:
        EQ.append((r[0], r[1], r[2].split()[0] if r[2] else r[0][:3], r[3]))
log("objects", len(ITEMS), "annotations", len(ANN), "equipment", len(EQ))

FILLS = [("Slab", "#e4e4e4"), ("Roads", "#c9c9c9"), ("Haul road", "#d8cbb5"), ("Site access road", "#c9c9c9"), ("Substation yard", "#ece6d8"),
         ("car park", "#d6d6d6"), ("Car park", "#d6d6d6"), ("laydown", "#ece6d8")]


# ------------------------------------------------------------------------------------------------ selection & projection
def select(region, skip=(), zmin_cut=-350.0, groups=None, margin=5.0):
    """objects intersecting the region as (group, label, shape, bbox); site-wide compounds are trimmed to the region
    (sub-solids near the region only), which keeps hidden-line removal fast and stable"""
    x0, y0, x1, y1 = [v * 1000.0 for v in region]
    m = margin * 1000.0

    def near(bb):
        return not (bb.XMax < x0 - m or bb.XMin > x1 + m or bb.YMax < y0 - m or bb.YMin > y1 + m)
    out = []
    for gname, o in ITEMS:
        if groups and gname not in groups:
            continue
        lab = o.Label
        if lab == "Ground" or "handrails" in lab or any(w in lab for w in skip):
            continue
        bb = o.Shape.BoundBox
        if bb.XMax < x0 or bb.XMin > x1 or bb.YMax < y0 or bb.YMin > y1:
            continue
        if bb.ZMax < zmin_cut:          # buried services (top below -0.35 m) are not shown on GA views
            continue
        shp = o.Shape
        if bb.XLength > (x1 - x0) * 1.5 + 2 * m or bb.YLength > (y1 - y0) * 1.5 + 2 * m:
            subs = shp.Solids or shp.Shells or shp.Faces or shp.Edges
            subs = [q for q in subs if near(q.BoundBox)]
            if not subs:
                continue
            shp = Part.makeCompound(subs)
            bb = shp.BoundBox
        out.append((gname, lab, shp, bb))
    return out


def _pts(e, scale):
    try:
        if e.Curve.TypeId == "Part::GeomLine" or len(e.Vertexes) == 2 and e.Curve.TypeId == "Part::GeomLineSegment":
            return [e.Vertexes[0].Point, e.Vertexes[-1].Point]
    except Exception:
        pass
    n = int(max(3, min(72, e.Length / max(1.0, scale * 0.6))))
    try:
        return e.discretize(Number=n)
    except Exception:
        return [v.Point for v in e.Vertexes]


def project(objs, view, scale):
    """returns dict with 'hard', 'smooth' polylines in model metres of the view and the raw compounds for DXF"""
    d = {"plan": V(0, 0, 1), "elev": V(0, -1, 0), "side": V(1, 0, 0)}[view]
    if os.environ.get("GA_PERTURB"):
        # a tiny tilt (~0.03 deg) avoids exactly edge-on faces that can crash OCC hidden-line removal
        d = {"plan": V(0.0004, 0.0003, 1), "elev": V(0.0004, -1, 0.0003), "side": V(1, 0.0004, 0.0003)}[view]
    t = time.time()
    if os.environ.get("GA_SPLIT"):
        groups = {}
        for it in objs:
            groups.setdefault(it[0], []).append(it[2])
        results = [TechDraw.projectEx(Part.makeCompound(v), d) for v in groups.values()]
    else:
        results = [TechDraw.projectEx(Part.makeCompound([it[2] for it in objs]), d)]
    out = {"hard": [], "smooth": [], "raw": []}
    for key, idx, res in [(k, i, r) for r in results for (k, i) in (("hard", 0), ("hard", 3), ("smooth", 1))]:
        c = res[idx]
        if c is None or c.isNull():
            continue
        out["raw"].append(c)
        for e in c.Edges:
            ps = _pts(e, scale)
            if view == "plan":
                out[key].append([(p.x / 1000.0, p.y / 1000.0) for p in ps])
            elif view == "elev":
                out[key].append([(p.y / 1000.0, -p.x / 1000.0) for p in ps])
            else:   # side view from the east: horizontal = model y (north to the right), vertical = z
                out[key].append([(-p.y / 1000.0, p.x / 1000.0) for p in ps])
    log("  project", view, len(objs), "objs", "%.1fs" % (time.time() - t), len(out["hard"]), "edges")
    return out


# ------------------------------------------------------------------------------------------------ drawing helpers
def pick_scale(w_m, h_m, max_w, max_h):
    for s_ in SCALES:
        if w_m * 1000.0 / s_ <= max_w and h_m * 1000.0 / s_ <= max_h:
            return s_
    return SCALES[-1]


def grid_step(span_m):
    for st in (2, 5, 10, 20, 25, 50, 100, 200, 250, 500):
        if span_m / st <= 12:
            return st
    return 1000


def view_axes(sh, xr, yr, scale, ox, oy):
    W, H = sh.w, sh.h
    w = (xr[1] - xr[0]) * 1000.0 / scale
    h = (yr[1] - yr[0]) * 1000.0 / scale
    a = sh.fig.add_axes([ox / W, oy / H, w / W, h / H])
    a.set_xlim(*xr)
    a.set_ylim(*yr)
    a.axis("off")
    return a, w, h


def draw_lines(a, proj, scale, lw_hard=None, col="#1a1a1a"):
    lw_hard = lw_hard or (LW_MED if scale <= 250 else LW_THIN * 1.2)
    if proj["smooth"]:
        a.add_collection(LineCollection(proj["smooth"], colors="#9a9a9a", linewidths=LW_THIN * 0.8, zorder=3))
    if proj["hard"]:
        a.add_collection(LineCollection(proj["hard"], colors=col, linewidths=lw_hard, zorder=4))


def draw_fills(a, region):
    x0, y0, x1, y1 = region
    for gname, o in ITEMS:
        if gname != "G000" and not any(k in o.Label for k in ("Car park", "car park", "laydown", "yard gravel")):
            continue
        col = None
        for key, c in FILLS:
            if key in o.Label:
                col = c
                break
        if not col:
            continue
        for sd in (o.Shape.Solids or [o.Shape]):
            bb = sd.BoundBox
            if bb.XMax / 1000 < x0 or bb.XMin / 1000 > x1 or bb.YMax / 1000 < y0 or bb.YMin / 1000 > y1:
                continue
            a.add_patch(Rectangle((bb.XMin / 1000, bb.YMin / 1000), bb.XLength / 1000, bb.YLength / 1000, fc=col, ec="none", zorder=1))


def frame_and_grid(sh, a, xr, yr, scale, ox, oy, w, h, kind="plan", hpre="E"):
    ax = sh.ax
    ax.add_patch(Rectangle((ox, oy), w, h, fill=False, ec="#8a8a8a", lw=LW_THIN, zorder=30))
    st = grid_step(max(xr[1] - xr[0], 1))
    gx = math.ceil(xr[0] / st) * st
    while gx <= xr[1]:
        a.axvline(gx, color="#c8d3df", lw=LW_THIN * 0.7, zorder=0.5, ls=(0, (6, 3)))
        sx = ox + (gx - xr[0]) * 1000.0 / scale
        ax.plot([sx, sx], [oy - 1.6, oy], color=GREY, lw=LW_THIN, zorder=30)
        ax.text(sx, oy - 2.2, "%s%+.0f" % (hpre, gx), ha="center", va="top", fontsize=pt(1.6), color=GREY, zorder=30)
        gx += st
    if kind == "plan":
        st_y = grid_step(max(yr[1] - yr[0], 1)) if (yr[1] - yr[0]) > 2.5 * st else st
        gy = math.ceil(yr[0] / st_y) * st_y
        while gy <= yr[1]:
            a.axhline(gy, color="#c8d3df", lw=LW_THIN * 0.7, zorder=0.5, ls=(0, (6, 3)))
            sy = oy + (gy - yr[0]) * 1000.0 / scale
            ax.plot([ox - 1.6, ox], [sy, sy], color=GREY, lw=LW_THIN, zorder=30)
            ax.text(ox - 2.2, sy, "N%+.0f" % gy, ha="right", va="center", fontsize=pt(1.6), color=GREY, zorder=30)
            gy += st_y
    else:
        zs = 5 if (yr[1] - yr[0]) <= 40 else 10
        gz = math.ceil(yr[0] / zs) * zs
        while gz <= yr[1]:
            a.axhline(gz, color="#e2e2e2", lw=LW_THIN * 0.6, zorder=0.5, ls=(0, (2, 3)))
            sy = oy + (gz - yr[0]) * 1000.0 / scale
            ax.plot([ox - 1.6, ox], [sy, sy], color=GREY, lw=LW_THIN, zorder=30)
            ax.text(ox - 2.2, sy, "EL %+.1f" % gz, ha="right", va="center", fontsize=pt(1.6), color=GREY, zorder=30)
            gz += zs
        a.axhline(0.0, color="#5a3e1b", lw=LW_THICK, zorder=5)
        a.add_patch(Rectangle((xr[0], yr[0]), xr[1] - xr[0], -yr[0], fc="#efe8dc", ec="none", zorder=0.6))


def overlay(sh):
    """full-sheet transparent axes drawn above every view (tags, north arrows), same mm coordinates as sh.ax"""
    ov = getattr(sh, "_overlay", None)
    if ov is None:
        ov = sh.fig.add_axes([0, 0, 1, 1])
        ov.set_xlim(0, sh.w)
        ov.set_ylim(0, sh.h)
        ov.axis("off")
        ov.set_zorder(100)
        ov.patch.set_alpha(0.0)
        sh._overlay = ov
    return ov


def north(sh, x, y, r):
    old = sh.ax
    sh.ax = overlay(sh)
    sh.north_arrow(x, y, r=r)
    sh.ax = old


class Placer(object):
    """greedy label placement avoiding overlaps (sheet mm boxes)"""

    def __init__(self):
        self.boxes = []

    def free(self, b):
        for c in self.boxes:
            if not (b[2] < c[0] or b[0] > c[2] or b[3] < c[1] or b[1] > c[3]):
                return False
        return True

    def place(self, x, y, w, h):
        for dy in (0, 1.0, -1.0, 2.0, -2.0, 3.0, -3.0, 4.2, -4.2):
            for dx in (0, w * 0.4, -w * 0.4):
                b = (x + dx - w / 2, y + dy * h - h / 2, x + dx + w / 2, y + dy * h + h / 2)
                if self.free(b):
                    self.boxes.append(b)
                    return x + dx, y + dy * h
        return None


def is_area_label(txt):
    return any(c.islower() for c in txt) is False and (" " in txt) and not txt[:3].isdigit()


SITE_KEEP = ("TAILINGS", "AIRSTRIP", "RWY", "CAMP ACCOMMODATION", "RETURN WATER POND")


def tags(sh, a, xr, yr, scale, ox, oy, kind="plan", size=1.7, area_size=2.6, only_tags=False, yclip=None, site=False, mode="all"):
    pl = Placer()
    ax = overlay(sh)
    items = []
    for lines, p, is_site in ANN:
        if is_site and not site:
            continue
        if kind == "side":
            x, y = p.y / 1000.0, p.z / 1000.0
            if yclip and not (yclip[0] <= p.x / 1000.0 <= yclip[1]):
                continue
        else:
            x = p.x / 1000.0
            y = (p.y if kind == "plan" else p.z) / 1000.0
            if kind != "plan" and yclip and not (yclip[0] <= p.y / 1000.0 <= yclip[1]):
                continue
        if not (xr[0] + 0.5 <= x <= xr[1] - 0.5 and yr[0] + 0.5 <= y <= yr[1] - 0.5):
            continue
        txt = lines[0].strip()
        area = is_area_label(txt) or is_site
        if area and only_tags:
            continue
        if mode == "site" and not (is_site or any(k in txt for k in SITE_KEEP)):
            continue
        if mode == "areas" and (not area or is_site):
            continue
        items.append((0 if area else 1, txt, x, y, area, lines))
    items.sort(key=lambda t: t[0])
    for _, txt, x, y, area, lines in items:
        sx = ox + (x - xr[0]) * 1000.0 / scale
        sy = oy + (y - yr[0]) * 1000.0 / scale
        s_ = area_size if area else size
        label = txt if not area else "\n".join(lines[:1])
        w = len(label) * s_ * 0.62 + 1.0
        h = s_ * 1.35
        q = pl.place(sx, sy, w, h)
        if q is None:
            continue
        ax.text(q[0], q[1], label, ha="center", va="center", fontsize=pt(s_), fontweight="bold", zorder=40,
                color=ACCENT if area else "#7a1f1f", path_effects=HALO)


def view_title(sh, x, y, text, scale):
    ax = sh.ax
    t = "%s   SCALE 1:%d" % (text, scale)
    ax.text(x, y, t, ha="left", va="top", fontsize=pt(3.0), fontweight="bold", zorder=30)
    tw = len(t) * 3.0 * 0.84
    ax.plot([x, x + tw], [y - 4.4, y - 4.4], color=INK, lw=LW_THICK, zorder=30)
    # scale bar to the right of the title
    sbx = x + tw + 10
    L_m = None
    for cand in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000):
        if cand * 1000.0 / scale >= 40.0:
            L_m = cand
            break
    L = L_m * 1000.0 / scale
    for i in range(5):
        ax.add_patch(Rectangle((sbx + L * i / 5, y - 4.6), L / 5, 1.6, fc=INK if i % 2 == 0 else "white", ec=INK, lw=LW_THIN, zorder=30))
    ax.text(sbx, y - 1.2, "0", ha="center", fontsize=pt(1.6), zorder=30)
    ax.text(sbx + L, y - 1.2, "%d m" % L_m, ha="center", fontsize=pt(1.6), zorder=30)


def key_plan(sh, box, region, extent=(-130, -75, 315, 195), title="KEY PLAN"):
    x0, y0, x1, y1 = box
    ax = sh.ax
    ax.text(x0, y1, title, fontsize=pt(2.6), fontweight="bold", va="top", zorder=30)
    bw, bh = x1 - x0, y1 - y0 - 7
    ex = extent
    s_ = max((ex[2] - ex[0]) / bw, (ex[3] - ex[1]) / bh)
    w, h = (ex[2] - ex[0]) / s_, (ex[3] - ex[1]) / s_
    a = sh.fig.add_axes([x0 / sh.w, (y1 - 7 - h) / sh.h, w / sh.w, h / sh.h])
    a.set_xlim(ex[0], ex[2])
    a.set_ylim(ex[1], ex[3])
    a.axis("off")
    a.add_patch(Rectangle((ex[0], ex[1]), ex[2] - ex[0], ex[3] - ex[1], fc="#f7f7f2", ec="#999999", lw=LW_THIN))
    draw_fills(a, ex)
    for gname, o in ITEMS:
        if gname in ("G000", "G800", "G820", "G810") or "handrails" in o.Label:
            continue
        bb = o.Shape.BoundBox
        if bb.XLength > 160000 or bb.YLength > 160000 or bb.ZMax < 0.5:
            continue
        a.add_patch(Rectangle((bb.XMin / 1000, bb.YMin / 1000), bb.XLength / 1000, bb.YLength / 1000, fill=False, ec="#8a8a8a",
                              lw=0.25, zorder=2))
    rx0, ry0, rx1, ry1 = region
    a.add_patch(Rectangle((rx0, ry0), rx1 - rx0, ry1 - ry0, fc="#d32f2f", alpha=0.18, ec="#d32f2f", lw=LW_THICK, zorder=5))
    a.add_patch(Rectangle((rx0, ry0), rx1 - rx0, ry1 - ry0, fill=False, ec="#d32f2f", lw=LW_THICK, zorder=6))
    return y1 - 7 - h


def equipment_table(sh, x, y_top, y_min, areas, width=185.0, size=1.45):
    ax = sh.ax
    rows = [r for r in EQ if r[2] in areas or r[0].split("-")[0] in areas]
    seen = set()
    rows2 = []
    for r in rows:
        if r[0] in seen:
            continue
        seen.add(r[0])
        rows2.append(r)
    ax.text(x, y_top, "EQUIPMENT IN THIS DRAWING (%d)" % len(rows2), fontsize=pt(2.4), fontweight="bold", va="top", zorder=30)
    y = y_top - 5.5
    rh = size * 1.75
    ax.add_patch(Rectangle((x, y - rh), width, rh, fc="#e9eef5", ec=INK, lw=LW_THIN, zorder=29))
    ax.text(x + 1, y - rh / 2, "TAG", fontsize=pt(size), fontweight="bold", va="center", zorder=30)
    ax.text(x + 24, y - rh / 2, "DESCRIPTION", fontsize=pt(size), fontweight="bold", va="center", zorder=30)
    ax.text(x + 120, y - rh / 2, "SIZE / RATING", fontsize=pt(size), fontweight="bold", va="center", zorder=30)
    y -= rh
    n_max = int((y - y_min) / rh) - 1
    for i, r in enumerate(rows2):
        if i >= n_max:
            ax.text(x + 1, y - rh / 2, "... %d more - see CIP_Au_Cu_equipment_list.csv" % (len(rows2) - i), fontsize=pt(size),
                    va="center", zorder=30, style="italic")
            y -= rh
            break
        if i % 2 == 0:
            ax.add_patch(Rectangle((x, y - rh), width, rh, fc="#f6f6f6", ec="none", zorder=28))
        ax.text(x + 1, y - rh / 2, r[0], fontsize=pt(size), va="center", zorder=30, fontweight="bold")
        ax.text(x + 24, y - rh / 2, r[1][:52], fontsize=pt(size), va="center", zorder=30)
        ax.text(x + 120, y - rh / 2, r[3][:36], fontsize=pt(size), va="center", zorder=30)
        y -= rh
    ax.add_patch(Rectangle((x, y), width, y_top - 5.5 - y, fill=False, ec=INK, lw=LW_THIN, zorder=30))
    return y


def to_dxf(path, parts):
    shapes = []
    for c, kind, off in parts:
        c2 = c.copy()
        if kind == "elev":
            c2.rotate(V(0, 0, 0), V(0, 0, 1), -90)
            c2.translate(V(0, off, 0))
        elif kind == "side":
            c2.rotate(V(0, 0, 0), V(0, 0, 1), 90)
            c2.translate(V(off[0], off[1], 0))
        shapes.append(c2)
    try:
        Import.writeDXFShape(shapes, path)
    except Exception as ex:
        log("dxf failed", path, ex)


def save(sh, no, name):
    base = "%s_%s" % (no, name)
    for sub in ("pdf", "svg", "png", "dxf"):
        d = os.path.join(OUTD, sub)
        if not os.path.isdir(d):
            os.makedirs(d)
    sh.fig.savefig(os.path.join(OUTD, "pdf", base + ".pdf"))
    sh.fig.savefig(os.path.join(OUTD, "svg", base + ".svg"))
    sh.fig.savefig(os.path.join(OUTD, "png", base + ".png"), dpi=110)
    sh.close()
    log("wrote", base)
    return base


# ------------------------------------------------------------------------------------------------ sheet types
def area_sheet(spec, idx, total):
    no, name, title, sub, region, areas = spec["no"], spec["name"], spec["title"], spec["sub"], spec["region"], spec["areas"]
    sh = Sheet("A1")
    sh.title_block(title, sub, no, "AS SHOWN", "%d of %d" % (idx, total), discipline="GENERAL ARRANGEMENT")
    x0, y0, x1, y1 = region
    objs = select(region, skip=tuple(spec.get("skip", ())) + PLAN_SKIP, zmin_cut=-350.0)
    eall = select(region, skip=tuple(spec.get("skip", ())) + tuple(spec.get("elev_skip", ("- walls", "cladding"))) + LIQUIDS,
                  zmin_cut=-350.0)
    zmax = max([it[3].ZMax for it in objs if it[3].XLength < 160000] + [5000]) / 1000.0
    zmax = min(zmax, spec.get("zcap", 40.0))
    zr = (-2.0, zmax + 2.0)
    elev = spec.get("elev", True)
    max_w, max_h = 584.0, 520.0
    hz = (zr[1] - zr[0]) if elev else 0
    scale = spec.get("scale") or pick_scale(x1 - x0, (y1 - y0) + hz, max_w, max_h - (45 if elev else 22))
    W = (x1 - x0) * 1000.0 / scale
    Hp = (y1 - y0) * 1000.0 / scale
    He = hz * 1000.0 / scale
    ox = 36.0 + (590.0 - W) / 2.0
    top = 572.0
    oy_p = top - 12 - Hp
    pp = project(objs, "plan", scale)
    a, w, h = view_axes(sh, (x0, x1), (y0, y1), scale, ox, oy_p)
    draw_fills(a, region)
    draw_lines(a, pp, scale)
    frame_and_grid(sh, a, (x0, x1), (y0, y1), scale, ox, oy_p, w, h, "plan")
    tags(sh, a, (x0, x1), (y0, y1), scale, ox, oy_p, "plan")
    view_title(sh, ox, top, "PLAN", scale)
    north(sh, ox + w - 10, oy_p + h - 12, 7)
    parts = [(c, "plan", 0) for c in pp["raw"]]
    if elev:
        oy_e = oy_p - 30 - He
        eobjs = [it for it in eall if it[3].ZMax > 50.0 and it[3].YLength < 160000]
        pe_ = project(eobjs, "elev", scale)
        ae, we, he = view_axes(sh, (x0, x1), zr, scale, ox, oy_e)
        frame_and_grid(sh, ae, (x0, x1), zr, scale, ox, oy_e, we, he, "elev")
        draw_lines(ae, pe_, scale)
        tags(sh, ae, (x0, x1), zr, scale, ox, oy_e, "elev", only_tags=True, size=1.5, yclip=(y0, y1))
        view_title(sh, ox, oy_e + He + 14, "ELEVATION A - LOOKING NORTH", scale)
        parts += [(c, "elev", (y0 - 20 - zr[1]) * 1000.0) for c in pe_["raw"]]
        Wb = (y1 - y0) * 1000.0 / scale
        oy_b = oy_e - 34 - He
        if spec.get("elev_b", True) and oy_b > 22 and Wb < 590:
            sobjs = [it for it in eobjs if it[3].XLength < 160000]
            ps_ = project(sobjs, "side", scale)
            ab, wb, hb = view_axes(sh, (y0, y1), zr, scale, ox, oy_b)
            frame_and_grid(sh, ab, (y0, y1), zr, scale, ox, oy_b, wb, hb, "elev", hpre="N")
            draw_lines(ab, ps_, scale)
            tags(sh, ab, (y0, y1), zr, scale, ox, oy_b, "side", only_tags=True, size=1.5, yclip=(x0, x1))
            view_title(sh, ox, oy_b + He + 14, "ELEVATION B - LOOKING WEST", scale)
            parts += [(c, "side", ((x1 + 20) * 1000.0, (y0 - 20 - zr[1]) * 1000.0)) for c in ps_["raw"]]
    # right column: key plan, equipment, notes
    kb = key_plan(sh, (640, 470, 825, 578), region, spec.get("extent", (-130, -75, 315, 195)))
    ybot = equipment_table(sh, 640, min(kb, 468) - 4, 150, areas)
    sh.notes(640, 146, spec.get("notes", []) + ["Plant grid: E = model X, N = model Y (m); EL = height above finished ground (m).",
                                                  "Generated from CIP_Au_Cu_Plant.FCStd by hidden-line projection."], size=1.6)
    base = save(sh, no, name)
    to_dxf(os.path.join(OUTD, "dxf", base + ".dxf"), parts)
    return base


def site_sheet(spec, idx, total):
    """large-format layout sheets (whole site, plant layout, TSF, airstrip) - plan + optional detail"""
    no, name, title, sub, region = spec["no"], spec["name"], spec["title"], spec["sub"], spec["region"]
    sh = Sheet(spec.get("size", "A1"))
    sh.title_block(title, sub, no, "AS SHOWN", "%d of %d" % (idx, total), discipline="GENERAL ARRANGEMENT")
    x0, y0, x1, y1 = region
    objs = select(region, skip=tuple(spec.get("skip", ())) + PLAN_SKIP, zmin_cut=-350.0)
    max_w = sh.fx1 - sh.fx0 - 40
    max_h = spec.get("max_h", sh.fy1 - sh.fy0 - 150)
    scale = spec.get("scale") or pick_scale(x1 - x0, y1 - y0, max_w, max_h)
    W = (x1 - x0) * 1000.0 / scale
    Hp = (y1 - y0) * 1000.0 / scale
    ox = sh.fx0 + 20 + (max_w - W) / 2.0
    top = sh.fy1 - 10
    oy = top - 12 - Hp
    pp = project(objs, "plan", scale)
    a, w, h = view_axes(sh, (x0, x1), (y0, y1), scale, ox, oy)
    if spec.get("ground"):
        a.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#f3efe4", ec="none", zorder=0.2))
    draw_fills(a, region)
    draw_lines(a, pp, scale, lw_hard=LW_THIN * (1.0 if scale >= 1000 else 1.5))
    frame_and_grid(sh, a, (x0, x1), (y0, y1), scale, ox, oy, w, h, "plan")
    tags(sh, a, (x0, x1), (y0, y1), scale, ox, oy, "plan", size=spec.get("tag_size", 1.5), area_size=spec.get("area_size", 2.2),
         only_tags=spec.get("only_tags", False), site=spec.get("site_labels", False), mode=spec.get("label_mode", "all"))
    for (tx, ty, tt) in spec.get("texts", []):
        overlay(sh).text(ox + (tx - x0) * 1000.0 / scale, oy + (ty - y0) * 1000.0 / scale, tt, ha="center", va="center", fontsize=pt(2.6),
                   fontweight="bold", color=ACCENT, zorder=40, path_effects=HALO)
    view_title(sh, ox, top, spec.get("view", "PLAN"), scale)
    north(sh, ox + w - 12, oy + h - 14, 8)
    parts = [(c, "plan", 0) for c in pp["raw"]]
    # optional detail / section below
    if spec.get("detail"):
        d = spec["detail"]
        dx0, dy0, dx1, dy1 = d["region"]
        dobjs = select(d["region"], skip=PLAN_SKIP, zmin_cut=-350.0)
        dscale = d["scale"]
        dp = project(dobjs, "plan", dscale)
        dw = (dx1 - dx0) * 1000.0 / dscale
        dh = (dy1 - dy0) * 1000.0 / dscale
        dox, doy = sh.fx0 + 20 + (max_w - dw) / 2.0, oy - 34 - dh
        da, ww, hh = view_axes(sh, (dx0, dx1), (dy0, dy1), dscale, dox, doy)
        draw_fills(da, d["region"])
        draw_lines(da, dp, dscale)
        frame_and_grid(sh, da, (dx0, dx1), (dy0, dy1), dscale, dox, doy, ww, hh, "plan")
        tags(sh, da, (dx0, dx1), (dy0, dy1), dscale, dox, doy, "plan", size=1.6, area_size=d.get("area_size", 2.6),
             mode=d.get("label_mode", "all"))
        view_title(sh, dox, oy - 20, d["title"], dscale)
        a.add_patch(Rectangle((dx0, dy0), dx1 - dx0, dy1 - dy0, fill=False, ec="#d32f2f", lw=LW_THICK, ls=(0, (4, 2)), zorder=8))
        a.text(dx0, dy1, " DETAIL", color="#d32f2f", fontsize=pt(2.0), fontweight="bold", va="bottom", zorder=9)
    if spec.get("section"):
        sec = spec["section"]
        section_view(sh, a, sec, oy, scale)
    if spec.get("legend"):
        ly = spec.get("legend_y", oy - 14)
        lx = spec.get("legend_x", sh.fx0 + 22)
        sh.ax.text(lx, ly, "AREA INDEX", fontsize=pt(2.6), fontweight="bold", va="top", zorder=30)
        cols = spec.get("legend_cols", 3)
        per = int(math.ceil(len(spec["legend"]) / float(cols)))
        for i, (code, desc) in enumerate(spec["legend"]):
            c = i // per
            r = i % per
            sh.ax.text(lx + c * 118, ly - 6 - r * 3.6, code, fontsize=pt(1.8), fontweight="bold", va="top", zorder=30)
            sh.ax.text(lx + c * 118 + 16, ly - 6 - r * 3.6, desc, fontsize=pt(1.8), va="top", zorder=30)
    if spec.get("notes"):
        nx, ny = spec.get("notes_xy", (sh.fx1 - 182, sh.fy0 + 64 + 2 + 14 + 6 + 42))
        sh.notes(nx, ny, spec["notes"], size=1.7)
    base = save(sh, no, name)
    to_dxf(os.path.join(OUTD, "dxf", base + ".dxf"), parts)
    return base


def section_view(sh, a_plan, sec, oy_plan, plan_scale):
    """vertical section through selected objects (x = const), drawn with vertical exaggeration"""
    xcut = sec["x"]
    ex = sec.get("exag", 5.0)
    yr = sec["yr"]
    zr = sec["zr"]
    scale = sec["scale"]
    objs = [o for g, o in ITEMS if any(k in o.Label for k in sec["labels"])]
    wires = []
    for o in objs:
        try:
            for w_ in o.Shape.slice(V(1, 0, 0), xcut * 1000.0):
                pts = [(p.y / 1000.0, p.z / 1000.0) for p in w_.discretize(Number=max(8, int(w_.Length / 2000.0)))]
                wires.append((o.Label, pts, w_.isClosed()))
        except Exception as e_:
            log("slice fail", o.Label, e_)
    W = (yr[1] - yr[0]) * 1000.0 / scale
    H = (zr[1] - zr[0]) * ex * 1000.0 / scale
    ox = sh.fx0 + 30
    oy = oy_plan - 40 - H
    a = sh.fig.add_axes([ox / sh.w, oy / sh.h, W / sh.w, H / sh.h])
    a.set_xlim(*yr)
    a.set_ylim(zr[0] * ex, zr[1] * ex)
    a.axis("off")
    cols = {"embankment": "#c8b48a", "beach": "#e6dcc3", "liner": "#222222", "Crest": "#9a9a9a"}
    for lab, pts, closed in wires:
        c = "#bbbbbb"
        for k, v in cols.items():
            if k in lab:
                c = v
        xs = [p[0] for p in pts]
        zs = [p[1] * ex for p in pts]
        if closed and "liner" not in lab:
            a.add_patch(Polygon(list(zip(xs, zs)), closed=True, fc=c, ec="#444444", lw=LW_THIN, zorder=3))
        else:
            a.plot(xs, zs, color="#111111" if "liner" in lab else "#444444", lw=LW_THICK if "liner" in lab else LW_THIN, zorder=4)
    a.axhline(0, color="#5a3e1b", lw=LW_MED, zorder=2)
    sh.ax.add_patch(Rectangle((ox, oy), W, H, fill=False, ec="#8a8a8a", lw=LW_THIN, zorder=30))
    for z in range(int(zr[0]), int(zr[1]) + 1, 5):
        sy = oy + (z - zr[0]) * ex * 1000.0 / scale
        sh.ax.text(ox - 2, sy, "EL %+d" % z, ha="right", va="center", fontsize=pt(1.6), color=GREY, zorder=30)
        sh.ax.plot([ox - 1.5, ox], [sy, sy], color=GREY, lw=LW_THIN, zorder=30)
    for yv in range(int(math.ceil(yr[0] / 50.0) * 50), int(yr[1]) + 1, 50):
        sx = ox + (yv - yr[0]) * 1000.0 / scale
        sh.ax.text(sx, oy - 2, "N%+d" % yv, ha="center", va="top", fontsize=pt(1.6), color=GREY, zorder=30)
    sh.ax.text(ox, oy + H + 12, "%s   SCALE 1:%d (H), VERTICAL x%.0f" % (sec["title"], scale, ex), fontsize=pt(3.0), fontweight="bold",
               va="top", zorder=30)
    a_plan.axvline(xcut, color="#d32f2f", lw=LW_THICK, ls=(0, (8, 3, 2, 3)), zorder=9)
    a_plan.text(xcut, sec["yr"][1], " A", color="#d32f2f", fontsize=pt(3.0), fontweight="bold", va="top", zorder=9)
    a_plan.text(xcut, sec["yr"][0], " A", color="#d32f2f", fontsize=pt(3.0), fontweight="bold", va="bottom", zorder=9)


# ------------------------------------------------------------------------------------------------ drawing register
AREAS = [("000", "Site, slabs, roads"), ("100", "Primary crushing"), ("150", "Coarse ore stockpile"), ("160", "SABC grinding"),
         ("170", "Gravity & ILR"), ("200", "Cu flotation"), ("210", "Cu concentrate"), ("250", "Oxide Cu leach & CCD"),
         ("260", "Cu SX-EW"), ("300", "Leach"), ("310", "CIP adsorption"), ("320", "Tails & detox"), ("400", "Elution"),
         ("410", "Carbon regeneration"), ("420", "Gold room"), ("600", "SART"), ("700", "Cyanide"), ("720", "Reagents"),
         ("800/820", "Pipe racks"), ("810", "Water services"), ("850", "Power 132/11 kV"), ("900", "MCC / control room"),
         ("910-930", "Admin, workshop, warehouse"), ("940", "Assay laboratory"), ("950", "TSF & water"), ("960", "Camp village"),
         ("970", "Airstrip")]

SPECS = [
    dict(kind="site", no="CIP-000-GA-001", name="overall_site_plan", title="OVERALL SITE PLAN",
         sub="Process plant, TSF, support facilities, camp village and airstrip", region=(-1000, -600, 1200, 480), ground=True,
         tag_size=1.3, area_size=2.4, only_tags=False, site_labels=True, label_mode="site", legend=AREAS, legend_cols=3, legend_y=78,
         legend_x=40, max_h=230, detail=dict(region=(-130, -75, 315, 200), scale=2000, title="DETAIL - PROCESS PLANT & SUPPORT AREA",
                                               label_mode="areas", area_size=1.9),
         notes=["Indicative concept layout; TSF drawn close to the plant for compactness.",
                "No open pit in scope - ROM ore delivered by haul trucks to the ROM pad.",
                "Coordinates in metres on the plant grid (E = X, N = Y)."]),
    dict(kind="site", no="CIP-000-GA-002", name="plant_layout", size="A0", title="PROCESS PLANT & SUPPORT FACILITIES LAYOUT",
         sub="All process areas, services, power, administration, laboratory and camp", region=(-128, -70, 312, 195),
         tag_size=1.6, area_size=2.4, legend=AREAS, legend_cols=3, legend_y=190, max_h=600,
         notes=["Pipe racks PR-01 to PR-06 and buried services shown in plan only where above ground.",
                "Process slabs bunded; drains to area sumps (not shown).",
                "See area GA drawings CIP-xxx-GA-001 for plans and elevations."]),
    dict(no="CIP-100-GA-001", name="primary_crushing", title="PRIMARY CRUSHING & COARSE ORE STOCKPILE",
         sub="Areas 100 / 150 - ROM pad, ROM bin, jaw crusher, conveyors, stockpile & reclaim tunnel", region=(-126, 60, 6, 172),
         areas=["100", "150"]),
    dict(no="CIP-160-GA-001", name="grinding_gravity", title="SABC GRINDING & GRAVITY CONCENTRATION",
         sub="Areas 160 / 170 - mill building, SAG & ball mills, cyclones, pebble crusher, gravity & ILR", region=(-64, 58, -6, 103),
         areas=["160", "170"]),
    dict(no="CIP-200-GA-001", name="flotation", title="Cu FLOTATION & CONCENTRATE HANDLING",
         sub="Areas 200 / 210 - flotation cells, column, blowers, Cu concentrate thickener, filter & shed", region=(-52, 27, 46, 60), elev_b=False,
         areas=["200", "210"]),
    dict(no="CIP-300-GA-001", name="leach_cip_tails", title="LEACH, CIP, TAILS THICKENING & CYANIDE",
         sub="Areas 300 / 310 / 320 / 700 / 900 - leach feed thickener, leach & CIP tanks, tails, detox, NaCN, MCC",
         region=(-46, -49, 42, 28), areas=["300", "310", "320", "700", "900"]),
    dict(no="CIP-400-GA-001", name="elution_goldroom", title="ELUTION, REGENERATION & GOLD ROOM",
         sub="Areas 400 / 410 / 420 - acid wash & elution columns, kiln, EW cells, smelting, gold room", region=(40, -19, 83, 17),
         areas=["400", "410", "420"]),
    dict(no="CIP-600-GA-001", name="sart", title="SART COPPER RECOVERY & CYANIDE REGENERATION",
         sub="Area 600 - SART reactors, Cu2S & gypsum thickeners, filter press, HCN scrubber", region=(19, -49, 61, -19),
         areas=["600"]),
    dict(no="CIP-250-GA-001", name="oxide_cu_sxew", title="OXIDE Cu ACID LEACH, CCD & SX-EW",
         sub="Areas 250 / 260 - acid leach tanks, CCD thickeners, SX mixer-settlers, EW tankhouse", region=(-93, -60, -14, 28),
         areas=["250", "260"]),
    dict(no="CIP-720-GA-001", name="reagents_water", title="REAGENTS & WATER SERVICES",
         sub="Areas 720 / 810 / 820 - reagent shed & tanks, raw / fire / gland / potable water, services racks", region=(44, 24, 88, 62),
         areas=["720", "810", "820", "800"]),
    dict(no="CIP-850-GA-001", name="main_substation", title="MAIN SUBSTATION 132/11 kV",
         sub="Area 850 - switchyard, 2 x 20 MVA transformers, 11 kV switchroom, gensets, capacitor bank", region=(94, -24, 166, 50),
         areas=["850"], zcap=30.0),
    dict(no="CIP-910-GA-001", name="admin_workshop_warehouse", title="ADMINISTRATION, WORKSHOP & WAREHOUSE",
         sub="Areas 910 / 920 / 930 - offices, car park, gatehouse, workshop, washdown, warehouse, laydown", region=(94, 54, 218, 141),
         elev_skip=(), areas=["910", "920", "930"]),
    dict(no="CIP-940-GA-001", name="assay_laboratory", title="ASSAY LABORATORY",
         sub="Area 940 - sample preparation, fire assay, wet chemistry, dust collection & fume scrubbing", region=(154, 99, 198, 131),
         elev_skip=(), areas=["940"]),
    dict(kind="site", no="CIP-950-GA-001", name="tsf_water", title="TAILINGS STORAGE FACILITY & WATER MANAGEMENT",
         sub="Area 950 - Stage 1 lined TSF, decant, return water pond, monitoring bores", region=(-340, -590, 310, -40), ground=True,
         max_h=330, tag_size=1.5, area_size=2.0,
         section=dict(x=-40.0, yr=(-590, -40), zr=(-2, 22), exag=5.0, scale=2000, title="SECTION A-A (TSF, N-S)",
                      labels=("950-TSF-001",)),
         notes=["Stage 1: 600 x 450 m toe, 18 m embankment, 1V:3H d/s, 1V:2H u/s.",
                "HDPE liner on floor and upstream face; underdrain to seepage sump.",
                "Sub-aerial spigotting from west and south; decant pond NE corner."]),
    dict(no="CIP-960-GA-001", name="camp_village", title="CAMP ACCOMMODATION VILLAGE",
         sub="Area 960 - 192-room FIFO camp: accommodation blocks, mess, recreation, STP, potable water", region=(212, 97, 310, 194),
         elev_skip=(), areas=["960"]),
    dict(kind="site", no="CIP-970-GA-001", name="airstrip", title="AIRSTRIP 09/27",
         sub="Area 970 - 2,000 x 30 m sealed runway, taxiway, apron, terminal, fuel facility, ARFF", region=(-990, 200, 1190, 470),
         ground=True, max_h=140, tag_size=1.4, area_size=1.8,
         detail=dict(region=(232, 205, 412, 372), scale=500, title="DETAIL - APRON, TERMINAL & FUEL FACILITY"),
         notes=["Code 3C (Dash 8-400 / F100); runway strip 150 m, RESA at both ends.",
                "Pilot-activated AGL with PAPI; airside fence ~4.7 km.",
                "Jet A-1: 2 x 55 kL horizontal tanks, filtration and loading."]),
]


def main():
    done = []
    total = len(SPECS)
    for i, spec in enumerate(SPECS):
        if ONLY and spec["no"] not in ONLY:
            continue
        t = time.time()
        log("sheet", spec["no"])
        try:
            if spec.get("kind") == "site":
                b = site_sheet(spec, i + 1, total)
            else:
                b = area_sheet(spec, i + 1, total)
            done.append(b)
        except Exception as ex:
            import traceback
            log("FAILED", spec["no"], ex, traceback.format_exc())
        log("  %.0fs" % (time.time() - t))
    log("DONE", len(done))


main()
