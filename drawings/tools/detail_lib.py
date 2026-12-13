# -*- coding: utf-8 -*-
"""
Shared machinery for the dimensioned detail drawings (make_crusher.py, make_grinding.py): model access, true-section cuts,
hidden-line projection with automatic axis calibration, explicit clipping, and a View class with dimension strings, level
markers, centre lines, grid bubbles, section marks and leader notes. Every dimension is measured from the 3D model.
Run the sheet scripts with freecadcmd. DET_ONLY (or CR_ONLY) = comma-separated sheet numbers to build a subset.
"""
import os
import sys
import csv
import math
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import FreeCAD as App  # noqa: E402
import Part  # noqa: E402
import TechDraw  # noqa: E402
from drawing_common import Sheet, pt, INK, GREY, ACCENT, LW_THIN, LW_MED, LW_THICK  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection, PolyCollection  # noqa: E402
from matplotlib.patches import Rectangle, Circle, Polygon, PathPatch  # noqa: E402

plt.rcParams["text.parse_math"] = False
ROOT = os.path.dirname(os.path.dirname(HERE))
FCSTD = os.path.join(ROOT, "CIP_Au_Cu_Plant.FCStd")
CSVF = os.path.join(ROOT, "CIP_Au_Cu_equipment_list.csv")
OUTD = os.path.join(ROOT, "drawings")
ONLY = [s_.strip() for s_ in (os.environ.get("DET_ONLY") or os.environ.get("CR_ONLY", "")).split(",") if s_.strip()]
PERTURB = bool(os.environ.get("GA_PERTURB"))
LOG = None
V = App.Vector
DIM = "#1f3b73"        # dimension colour
CUTC = {"conc": "#cfcfcf", "steel": "#9fb3c8", "eq": "#e6d3a3"}


def init_log(name):
    global LOG
    LOG = open(os.path.join(OUTD, "tools", name), "w")
    

def log(*a):
    if LOG is None:
        return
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
EQ = {}
with open(CSVF) as f:
    for r in list(csv.reader(f))[1:]:
        EQ.setdefault(r[0], (r[1], r[3], r[4]))
log("objects", len(ITEMS))

# ------------------------------------------------------------------------------------------------ geometry access
def find(prefixes, skip=("handrails", "Haul truck tipping", "Haul truck tyres", "ROM in bin")):
    out = []
    for gname, o in ITEMS:
        lab = o.Label
        if lab == "Ground" or any(s in lab for s in skip):
            continue
        if any(lab.startswith(p) for p in prefixes):
            out.append((lab, o.Shape))
    return out


def trim(items, region, margin=0.3):
    """keep only the sub-solids of large compounds that touch the region (x0, y0, x1, y1) in metres"""
    x0, y0, x1, y1 = [v * 1000.0 for v in region]
    m = margin * 1000.0

    def touches(b):
        return not (b.XMax < x0 - m or b.XMin > x1 + m or b.YMax < y0 - m or b.YMin > y1 + m)
    out = []
    for lab, shp in items:
        b = shp.BoundBox
        if not touches(b):
            continue
        if len(shp.Solids) > 1 and (b.XMin < x0 - m or b.XMax > x1 + m or b.YMin < y0 - m or b.YMax > y1 + m):
            subs = [q for q in shp.Solids if touches(q.BoundBox)]
            if not subs:
                continue
            shp = Part.makeCompound(subs)
        out.append((lab, shp))
    return out


def BB(*prefixes, skip=("handrails", "Haul truck tipping", "Haul truck tyres", "ROM in bin")):
    """union bounding box in metres of all objects whose label starts with one of the prefixes"""
    bs = [s.BoundBox for _, s in find(prefixes, skip)]
    if not bs:
        raise KeyError(prefixes)
    return {"x0": min(b.XMin for b in bs) / 1000.0, "x1": max(b.XMax for b in bs) / 1000.0, "y0": min(b.YMin for b in bs) / 1000.0,
            "y1": max(b.YMax for b in bs) / 1000.0, "z0": min(b.ZMin for b in bs) / 1000.0, "z1": max(b.ZMax for b in bs) / 1000.0}


BIG = 1.0e7


def _vol(sh_):
    try:
        return abs(sh_.Volume)
    except Exception:
        return 0.0


def _common(shp, hs, lab):
    """robust boolean common with the half space: whole shape first, then solid by solid; a shape that still fails is kept
    uncut (logged) rather than silently dropped"""
    if len(shp.Solids) <= 1:
        try:
            r = shp.common(hs)
            if not r.isNull() and r.Edges and (_vol(r) > 1e-9 or not shp.Solids):
                return r
        except Exception as ex:
            log("  common failed (whole)", lab, ex)
    # compounds of (possibly overlapping) solids: boolean each solid on its own - a compound-level common can silently
    # return only part of the volume when the solids overlap (e.g. mill shell + heads + flanges)
    parts = []
    for so in (shp.Solids or []):
        try:
            rr = so.common(hs)
            if not rr.isNull() and rr.Edges and _vol(rr) > 1e-9:
                parts.append(rr)
        except Exception:
            continue
    if parts:
        return Part.makeCompound(parts)
    b = shp.BoundBox
    log("  common empty - kept uncut", lab)
    return shp if shp.Solids and _vol(shp) > 0 and b.XLength > 0 else None


def cut(items, c):
    """true section: keep the part of each shape on the kept side of the plane; returns (items, cut faces)"""
    if not c:
        return items, []
    if c[0] == "yslab":                      # thin slice a <= y <= b, viewed from the south (cut face at y = a)
        a_, b_ = c[1] * 1000.0, c[2] * 1000.0
        hs = Part.makeBox(2 * BIG, b_ - a_, 2 * BIG, V(-BIG, a_, -BIG))
        out, faces = [], []
        for lab, shp in items:
            b = shp.BoundBox
            if b.YMax <= a_ or b.YMin >= b_:
                continue
            r = _common(shp, hs, lab)
            if r is None:
                continue
            out.append((lab, r))
            faces += [(lab, fc) for fc in r.Faces if abs(fc.BoundBox.YMin - a_) < 1.0 and abs(fc.BoundBox.YMax - a_) < 1.0]
        return out, faces
    axis, val, keep = c
    v = val * 1000.0
    if axis == "x":
        hs = Part.makeBox(BIG, 2 * BIG, 2 * BIG, V(v - BIG if keep == "<" else v, -BIG, -BIG))
    else:
        hs = Part.makeBox(2 * BIG, BIG, 2 * BIG, V(-BIG, v - BIG if keep == "<" else v, -BIG))
    out, faces = [], []
    for lab, shp in items:
        b = shp.BoundBox
        lo, hi = (b.XMin, b.XMax) if axis == "x" else (b.YMin, b.YMax)
        if (keep == "<" and hi <= v + 0.5) or (keep == ">" and lo >= v - 0.5):
            out.append((lab, shp))
            continue
        if (keep == "<" and lo >= v) or (keep == ">" and hi <= v):
            continue
        r = _common(shp, hs, lab)
        if r is None:
            continue
        out.append((lab, r))
        for fc in r.Faces:
            fb = fc.BoundBox
            if (axis == "x" and abs(fb.XMin - v) < 1.0 and abs(fb.XMax - v) < 1.0) or \
               (axis == "y" and abs(fb.YMin - v) < 1.0 and abs(fb.YMax - v) < 1.0):
                faces.append((lab, fc))
    return out, faces


DIRS = {"plan": V(0, 0, 1), "elev": V(0, -1, 0), "side": V(1, 0, 0)}
TILT = {"plan": V(0.0004, 0.0003, 1), "elev": V(0.0004, -1, 0.0003), "side": V(1, 0.0004, 0.0003)}
CANDS = [lambda x, y: (x, y), lambda x, y: (y, x), lambda x, y: (-x, y), lambda x, y: (x, -y), lambda x, y: (-x, -y),
         lambda x, y: (y, -x), lambda x, y: (-y, x), lambda x, y: (-y, -x)]


def uv3(p, view):
    """model point (mm) -> view coordinates (m): plan (x, y); elev looking north (x, z); side looking west (y, z)"""
    if view == "plan":
        return (p.x / 1000.0, p.y / 1000.0)
    if view == "elev":
        return (p.x / 1000.0, p.z / 1000.0)
    return (p.y / 1000.0, p.z / 1000.0)


def _pts(e):
    try:
        if e.Curve.TypeId in ("Part::GeomLine", "Part::GeomLineSegment") and len(e.Vertexes) == 2:
            return [e.Vertexes[0].Point, e.Vertexes[-1].Point]
    except Exception:
        pass
    n = int(max(4, min(90, e.Length / 40.0)))
    try:
        return e.discretize(Number=n)
    except Exception:
        return [v_.Point for v_ in e.Vertexes]


def project(items, view):
    comp = Part.makeCompound([s for _, s in items])
    t = time.time()
    res = TechDraw.projectEx(comp, TILT[view] if PERTURB else DIRS[view])
    raw = {"hard": [], "smooth": []}
    for key, idx in (("hard", 0), ("hard", 3), ("smooth", 1)):
        c = res[idx]
        if c is None or c.isNull():
            continue
        for e in c.Edges:
            raw[key].append([(p.x / 1000.0, p.y / 1000.0) for p in _pts(e)])
    # calibrate the 2-D axes of the projection against the model bounding box of the projected compound
    b = comp.BoundBox
    exp = {"plan": (b.XMin, b.XMax, b.YMin, b.YMax), "elev": (b.XMin, b.XMax, b.ZMin, b.ZMax),
           "side": (b.YMin, b.YMax, b.ZMin, b.ZMax)}[view]
    exp = [q / 1000.0 for q in exp]
    allp = [q for pl in raw["hard"] + raw["smooth"] for q in pl]
    best, berr = CANDS[0], 1e18
    for cf in CANDS:
        m = [cf(x, y) for x, y in allp]
        if not m:
            break
        us, vs = [q[0] for q in m], [q[1] for q in m]
        err = abs(min(us) - exp[0]) + abs(max(us) - exp[1]) + abs(min(vs) - exp[2]) + abs(max(vs) - exp[3])
        if err < berr:
            best, berr = cf, err
    log("  project", view, len(items), "objs %.1fs" % (time.time() - t), "edges", len(raw["hard"]), "calib err %.3f m" % berr)
    return {k: [[best(x, y) for x, y in pl] for pl in v] for k, v in raw.items()}


# ------------------------------------------------------------------------------------------------ clipping
def clip_seg(p, q, w):
    """Liang-Barsky: clip segment p-q to window w = (u0, u1, v0, v1); returns (p', q') or None"""
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, x0 - w[0]), (dx, w[1] - x0), (-dy, y0 - w[2]), (dy, w[3] - y0)):
        if abs(pp) < 1e-12:
            if qq < 0:
                return None
            continue
        r = qq / pp
        if pp < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


def clip_poly(poly, w):
    """Sutherland-Hodgman polygon clip to the window"""
    def inside(p, k):
        return (p[0] >= w[0], p[0] <= w[1], p[1] >= w[2], p[1] <= w[3])[k]

    def inter(a, b, k):
        (x0, y0), (x1, y1) = a, b
        if k < 2:
            xv = w[0] if k == 0 else w[1]
            t = (xv - x0) / (x1 - x0) if x1 != x0 else 0.0
        else:
            yv = w[2] if k == 2 else w[3]
            t = (yv - y0) / (y1 - y0) if y1 != y0 else 0.0
        return (x0 + t * (x1 - x0), y0 + t * (y1 - y0))
    out = list(poly)
    for k in range(4):
        if not out:
            break
        inp, out = out, []
        for i in range(len(inp)):
            a, b = inp[i - 1], inp[i]
            if inside(b, k):
                if not inside(a, k):
                    out.append(inter(a, b, k))
                out.append(b)
            elif inside(a, k):
                out.append(inter(a, b, k))
    return out


# ------------------------------------------------------------------------------------------------ views & dimensions
def mm(d):
    return "{:,}".format(int(round(d * 1000.0))).replace(",", " ")


def elt(z):
    return "EL %s%.3f" % ("+" if z > 0.0005 else ("±" if abs(z) < 0.0005 else ""), z)


def _ring_path(outer, holes):
    """matplotlib Path of a polygon with holes: outer ring counter-clockwise, holes clockwise (non-zero fill leaves them empty)"""
    from matplotlib.path import Path as MPath

    def area(r):
        return 0.5 * sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))
    verts, codes = [], []
    for ring_, sign in [(outer, 1)] + [(h, -1) for h in holes]:
        r = list(ring_)
        if (area(r) > 0) != (sign > 0):
            r.reverse()
        verts += r + [r[0]]
        codes += [MPath.MOVETO] + [MPath.LINETO] * (len(r) - 1) + [MPath.CLOSEPOLY]
    return MPath(verts, codes)


class View(object):
    def __init__(self, sh, items, view, win, scale, origin, cutc=None, title="", sub="", conc=("concrete", "ROM pad", "ramp", "MSE",
                                                                                                    "Slab")):
        self.sh, self.ax = sh, sh.ax
        self.view, self.scale = view, scale
        self.u0, self.u1, self.v0, self.v1 = win
        self.ox, self.oy = origin
        self.k = 1000.0 / scale
        self.w, self.h = (self.u1 - self.u0) * self.k, (self.v1 - self.v0) * self.k
        its, faces = cut(items, cutc)
        proj = project(its, view)
        win_ = (self.u0, self.u1, self.v0, self.v1)
        polys, cols, hatch_polys = [], [], []
        for lab, fc in faces:
            try:
                pts = clip_poly([uv3(p, view) for p in fc.OuterWire.discretize(Number=80)], win_)
            except Exception:
                continue
            if len(pts) < 3:
                continue
            pts = [self.T(u, v) for u, v in pts]
            holes = []                     # inner wires (e.g. a covered, hollow tank cut through its middle) stay unfilled
            for w_ in fc.Wires:
                if w_.isSame(fc.OuterWire):
                    continue
                try:
                    hp = clip_poly([uv3(p, view) for p in w_.discretize(Number=80)], win_)
                except Exception:
                    continue
                if len(hp) >= 3:
                    holes.append([self.T(u, v) for u, v in hp])
            is_conc = any(cw in lab for cw in conc)
            if holes:
                fcol = CUTC["conc"] if is_conc else (CUTC["steel"] if ("steel" in lab or "grating" in lab) else CUTC["eq"])
                self.ax.add_patch(PathPatch(_ring_path(pts, holes), fc=fcol, ec="#555555" if is_conc else "none", lw=0.2,
                                            hatch="////" if is_conc else None, zorder=2))
            elif is_conc:
                hatch_polys.append(pts)
            else:
                polys.append(pts)
                cols.append(CUTC["steel"] if ("steel" in lab or "grating" in lab) else CUTC["eq"])
        if polys:
            self.ax.add_collection(PolyCollection(polys, facecolors=cols, edgecolors="none", zorder=2))
        if hatch_polys:
            self.ax.add_collection(PolyCollection(hatch_polys, facecolors=CUTC["conc"], edgecolors="#555555", linewidths=0.2, hatch="////",
                                                  zorder=2))
        lw = LW_MED if scale <= 100 else LW_THIN * 1.3
        for key, col, lw_ in (("smooth", "#a8a8a8", LW_THIN * 0.7), ("hard", INK, lw)):
            segs = []
            for pl in proj[key]:
                for i in range(len(pl) - 1):
                    c_ = clip_seg(pl[i], pl[i + 1], win_)
                    if c_:
                        segs.append([self.T(*c_[0]), self.T(*c_[1])])
            if segs:
                self.ax.add_collection(LineCollection(segs, colors=col, linewidths=lw_, zorder=4 if key == "hard" else 3, capstyle="round"))
        if title:
            self.ax.text(self.ox, self.oy - 4.0, title, fontsize=pt(2.4), fontweight="bold", va="top", color=INK)
            self.ax.text(self.ox, self.oy - 8.4, "%s   SCALE 1:%d" % (sub, scale) if sub else "SCALE 1:%d" % scale, fontsize=pt(1.6),
                         va="top", color=GREY)

    def T(self, u, v):
        return (self.ox + (u - self.u0) * self.k, self.oy + (v - self.v0) * self.k)

    # ---- dimensions (model metres in, sheet mm offsets)
    def dim(self, a, b, at, off, orient="h", text=None, ea=None, eb=None, size=1.65, col=DIM):
        ax = self.ax
        txt = mm(abs(b - a)) if text is None else text
        if orient == "h":
            (xa, ya), (xb, yb) = self.T(a, at if ea is None else ea), self.T(b, at if eb is None else eb)
            yl = self.T(a, at)[1] + off
            for x, y in ((xa, ya), (xb, yb)):
                s_ = 1 if yl > y else -1
                ax.plot([x, x], [y + s_ * 0.8, yl + s_ * 1.4], color=col, lw=0.22, zorder=30)
            self._line((xa, yl), (xb, yl), col)
            span = abs(xb - xa)
            tw = len(txt) * 0.62 * size
            if tw + 1.0 < span:
                ax.text((xa + xb) / 2, yl + 0.45, txt, ha="center", va="bottom", fontsize=pt(size), color=col, zorder=31)
            else:
                ax.text(max(xa, xb) + 1.2, yl + 0.45, txt, ha="left", va="bottom", fontsize=pt(size), color=col, zorder=31)
        else:
            (xa, ya), (xb, yb) = self.T(at if ea is None else ea, a), self.T(at if eb is None else eb, b)
            xl = self.T(at, a)[0] + off
            for x, y in ((xa, ya), (xb, yb)):
                s_ = 1 if xl > x else -1
                ax.plot([x + s_ * 0.8, xl + s_ * 1.4], [y, y], color=col, lw=0.22, zorder=30)
            self._line((xl, ya), (xl, yb), col)
            span = abs(yb - ya)
            tw = len(txt) * 0.62 * size
            if tw + 1.0 < span:
                ax.text(xl - 0.45, (ya + yb) / 2, txt, ha="right", va="center", rotation=90, fontsize=pt(size), color=col, zorder=31)
            else:
                ax.text(xl - 0.45, max(ya, yb) + 1.0, txt, ha="right", va="bottom", rotation=90, fontsize=pt(size), color=col, zorder=31)

    def _line(self, p, q, col):
        span = math.hypot(q[0] - p[0], q[1] - p[1])
        if span >= 5.0:
            self.ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="<|-|>", color=col, lw=0.3, mutation_scale=4.2, shrinkA=0,
                                                                  shrinkB=0), zorder=30)
        else:
            self.ax.plot([p[0], q[0]], [p[1], q[1]], color=col, lw=0.3, zorder=30)
            for c_ in (p, q):
                self.ax.plot([c_[0] - 0.7, c_[0] + 0.7], [c_[1] - 0.7, c_[1] + 0.7], color=col, lw=0.45, zorder=30)

    def chain(self, us, at, off, orient="h", texts=None, ext=None):
        for i in range(len(us) - 1):
            e = ext[i] if ext else None
            self.dim(us[i], us[i + 1], at, off, orient, None if not texts else texts[i], ea=e, eb=e)

    def el(self, u, v, text=None, side="right", lead_to=None, size=1.6):
        """level marker at (u, v); optional dotted leader from the marker to the feature at u=lead_to"""
        ax = self.ax
        x, y = self.T(u, v)
        if lead_to is not None:
            xf, _ = self.T(lead_to, v)
            ax.plot([x, xf], [y, y], color=DIM, lw=0.25, ls=(0, (1.5, 1.5)), zorder=29)
        ax.add_patch(Polygon([(x - 1.3, y + 2.0), (x + 1.3, y + 2.0), (x, y)], closed=True, fc=DIM, ec=DIM, lw=0.2, zorder=31))
        txt = elt(v) if text is None else text
        if side == "right":
            ax.plot([x, x + 2.5 + len(txt) * 0.55 * size], [y + 2.0, y + 2.0], color=DIM, lw=0.25, zorder=31)
            ax.text(x + 1.8, y + 2.3, txt, fontsize=pt(size), color=DIM, va="bottom", ha="left", zorder=31)
        else:
            ax.plot([x - 2.5 - len(txt) * 0.55 * size, x], [y + 2.0, y + 2.0], color=DIM, lw=0.25, zorder=31)
            ax.text(x - 1.8, y + 2.3, txt, fontsize=pt(size), color=DIM, va="bottom", ha="right", zorder=31)

    def cl(self, a, b, at, orient="v", label="CL", ext=3.0):
        """centre line (dash-dot) through u=at (orient v) or v=at (orient h)"""
        if orient == "v":
            (x, ya), (_, yb) = self.T(at, a), self.T(at, b)
            self.ax.plot([x, x], [ya - ext, yb + ext], color="#7a1f1f", lw=0.25, ls=(0, (8, 2, 1.5, 2)), zorder=28)
            self.ax.text(x + 0.8, yb + ext, label, fontsize=pt(1.5), color="#7a1f1f", va="bottom", zorder=31)
        else:
            (xa, y), (xb, _) = self.T(a, at), self.T(b, at)
            self.ax.plot([xa - ext, xb + ext], [y, y], color="#7a1f1f", lw=0.25, ls=(0, (8, 2, 1.5, 2)), zorder=28)
            self.ax.text(xb + ext + 0.8, y, label, fontsize=pt(1.5), color="#7a1f1f", va="center", zorder=31)

    def note(self, u, v, text, dx, dy, size=1.55, bold=False, ha=None):
        x, y = self.T(u, v)
        ha = ha or ("left" if dx >= 0 else "right")
        self.ax.annotate(text, xy=(x, y), xytext=(x + dx, y + dy), fontsize=pt(size), ha=ha, va="center", color=INK, zorder=33,
                         fontweight="bold" if bold else "normal", arrowprops=dict(arrowstyle="-", color=GREY, lw=0.3, shrinkA=0, shrinkB=0.5),
                         bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.85))

    def grid(self, name, at, orient, a, b, bubble_at="start", r=2.6):
        """grid line through u=at (orient v, from v=a to v=b) or v=at (orient h); bubble at one end"""
        if orient == "v":
            (x, ya), (_, yb) = self.T(at, a), self.T(at, b)
            self.ax.plot([x, x], [ya, yb], color="#6a6a6a", lw=0.25, ls=(0, (10, 2, 2, 2)), zorder=27)
            cy = ya - r - 0.5 if bubble_at == "start" else yb + r + 0.5
            self.ax.add_patch(Circle((x, cy), r, fill=False, ec=INK, lw=0.4, zorder=31))
            self.ax.text(x, cy, name, ha="center", va="center", fontsize=pt(2.0), fontweight="bold", zorder=32)
        else:
            (xa, y), (xb, _) = self.T(a, at), self.T(b, at)
            self.ax.plot([xa, xb], [y, y], color="#6a6a6a", lw=0.25, ls=(0, (10, 2, 2, 2)), zorder=27)
            cx = xa - r - 0.5 if bubble_at == "start" else xb + r + 0.5
            self.ax.add_patch(Circle((cx, y), r, fill=False, ec=INK, lw=0.4, zorder=31))
            self.ax.text(cx, y, name, ha="center", va="center", fontsize=pt(2.0), fontweight="bold", zorder=32)

    def section_mark(self, name, at, orient, a, b, look):
        """section line on a plan: orient 'v' (u=at) or 'h' (v=at); look = arrow direction (dx, dy) in view axes"""
        if orient == "v":
            p1, p2 = self.T(at, a), self.T(at, b)
        else:
            p1, p2 = self.T(a, at), self.T(b, at)
        self.ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="#7a1f1f", lw=0.35, ls=(0, (12, 2, 2, 2)), zorder=29)
        for p in (p1, p2):
            q = (p[0] + look[0] * 5.0, p[1] + look[1] * 5.0)
            self.ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", color="#7a1f1f", lw=0.8, mutation_scale=7), zorder=32)
            self.ax.text(q[0] + look[0] * 2.5, q[1] + look[1] * 2.5, name, fontsize=pt(2.6), fontweight="bold", color="#7a1f1f",
                         ha="center", va="center", zorder=32)


def header(ax, x, y, w, text):
    ax.add_patch(Rectangle((x, y - 6.0), w, 6.0, fc="#1f4e79", ec="none", zorder=20))
    ax.text(x + 1.5, y - 3.0, text, fontsize=pt(2.3), color="white", fontweight="bold", va="center", zorder=21)


def textblock(ax, x, y, lines, size=1.6, lh=None, title=None):
    lh = lh or size * 1.75
    if title:
        ax.text(x, y, title, fontsize=pt(2.0), fontweight="bold", va="top", color=ACCENT)
        y -= 4.2
    for ln in lines:
        bold = ln.startswith("*")
        ax.text(x, y, ln.lstrip("*"), fontsize=pt(size), va="top", fontweight="bold" if bold else "normal", color=INK)
        y -= lh
    return y


def save(sh, no, name):
    base = "%s_%s" % (no, name)
    sh.fig.savefig(os.path.join(OUTD, "pdf", base + ".pdf"))
    sh.fig.savefig(os.path.join(OUTD, "svg", base + ".svg"))
    sh.fig.savefig(os.path.join(OUTD, "png", base + ".png"), dpi=110)
    sh.close()
    log("wrote", no)
    print("wrote", no)

