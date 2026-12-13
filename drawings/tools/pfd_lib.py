# -*- coding: utf-8 -*-
"""
Process flow diagram toolkit: equipment symbols (simplified ISO 10628 style), orthogonal stream lines with
arrows and stream-number flags, utility/reagent call-outs and a stream table. All coordinates are sheet mm.
Each symbol function draws itself and returns a Node with named connection ports.
"""
import math

from matplotlib.patches import Rectangle, Polygon, Circle, Ellipse, FancyBboxPatch, Arc  # noqa: F401

from drawing_common import INK, GREY, pt, LW_THIN, LW_MED, LW_THICK

FILL = "white"
Z_SYM = 10
Z_LINE = 6

# stream classes: colour, line width (mm), dash
STREAMS = {
    "ore": ("#5a3e1b", 0.55, None),          # dry ore / solids on conveyors
    "slurry": ("#1a1a1a", 0.50, None),       # process slurry (main line)
    "solution": ("#1565c0", 0.40, None),     # process / pregnant / barren solutions
    "water": ("#4fa3e0", 0.35, None),        # raw / process / return water
    "carbon": ("#1a1a1a", 0.40, (5, 1.5, 1, 1.5)),  # activated carbon transfer
    "reagent": ("#2e7d32", 0.30, (3, 1.5)),  # reagents
    "air": ("#8a8a8a", 0.30, (1.5, 1.2)),    # air / gas / vent
    "conc": ("#c62828", 0.55, None),         # concentrate / product
    "organic": ("#ef6c00", 0.40, None),      # SX organic
    "acid": ("#8e24aa", 0.40, None),         # acid / PLS / electrolyte
    "power": ("#1a1a1a", 0.50, None),        # electrical (SLD)
}

STREAM_LEGEND = [
    ("Ore / solids", "ore"), ("Slurry", "slurry"), ("Process solution", "solution"), ("Water", "water"),
    ("Carbon", "carbon"), ("Reagent", "reagent"), ("Air / gas", "air"), ("Concentrate / product", "conc"),
    ("Acidic solution / PLS / electrolyte", "acid"), ("SX organic", "organic"),
]

MM2PT = 72.0 / 25.4


class Node(object):
    def __init__(self, tag, x, y, w, h, ports):
        self.tag, self.x, self.y, self.w, self.h = tag, x, y, w, h
        self.p = ports

    def __getitem__(self, k):
        return self.p[k]


def _base_ports(x, y, w, h):
    return {"l": (x - w / 2.0, y), "r": (x + w / 2.0, y), "t": (x, y + h / 2.0), "b": (x, y - h / 2.0),
            "tl": (x - w / 2.0, y + h / 2.0), "tr": (x + w / 2.0, y + h / 2.0),
            "bl": (x - w / 2.0, y - h / 2.0), "br": (x + w / 2.0, y - h / 2.0), "c": (x, y)}


def _poly(ax, pts, fc=FILL, lw=LW_MED, ec=INK, z=Z_SYM, closed=True):
    ax.add_patch(Polygon(pts, closed=closed, fc=fc if closed else "none", ec=ec, lw=lw, zorder=z, joinstyle="round"))


def _line(ax, pts, lw=LW_MED, col=INK, z=Z_SYM + 1, ls="-"):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, lw=lw, zorder=z, ls=ls, solid_capstyle="butt")


def tag_text(ax, x, y, tag, desc=None, size=2.0, ha="center", va="top", width=None):
    """equipment number (bold) and description underneath"""
    ax.text(x, y, tag, ha=ha, va=va, fontsize=pt(size), fontweight="bold", color=INK, zorder=Z_SYM + 3)
    if desc:
        ax.text(x, y - size * 1.45, desc, ha=ha, va=va, fontsize=pt(size * 0.85), color=INK, zorder=Z_SYM + 3,
                linespacing=1.05)


def label_under(ax, n, tag, desc, gap=2.0, size=2.0):
    tag_text(ax, n.x, n.y - n.h / 2.0 - gap, tag, desc, size)


# ============================================================================ equipment symbols
def tank(ax, x, y, w=14, h=18, tag=None, desc=None, agitated=True, covered=False, lab=True, fc=FILL, liquid=True):
    _poly(ax, [(x - w / 2, y + h / 2), (x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2)],
          fc=fc, closed=not False)
    if covered:
        _line(ax, [(x - w / 2, y + h / 2), (x + w / 2, y + h / 2)], LW_THICK)
    else:
        # open top: redraw top edge white to show open tank, then a thin rim
        _line(ax, [(x - w / 2, y + h / 2), (x + w / 2, y + h / 2)], LW_THICK, "white", Z_SYM + 0.5)
    if liquid:
        _line(ax, [(x - w / 2 + 0.6, y + h / 2 - 2.5), (x + w / 2 - 0.6, y + h / 2 - 2.5)], LW_THIN, GREY)
    if agitated:
        top = y + h / 2 + 3.0
        _line(ax, [(x, top), (x, y - h / 2 + h * 0.28)], LW_MED)
        ax.add_patch(Rectangle((x - 2.5, top), 5.0, 2.4, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM + 1))
        yi = y - h / 2 + h * 0.28
        _line(ax, [(x - w * 0.24, yi), (x + w * 0.24, yi)], LW_THICK)
        for sx in (-1, 1):
            _line(ax, [(x + sx * w * 0.24, yi - 1.1), (x + sx * w * 0.24, yi + 1.1)], LW_THICK)
    pts = _base_ports(x, y, w, h)
    pts["in"] = (x - w / 2, y + h / 2 - 3.5)
    pts["out"] = (x + w / 2, y + h / 2 - 5.0)
    pts["ovf"] = (x + w / 2, y + h / 2 - 3.5)
    pts["dr"] = (x + w / 2, y - h / 2 + 2.0)
    pts["dl"] = (x - w / 2, y - h / 2 + 2.0)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def vessel(ax, x, y, w=8, h=22, tag=None, desc=None, lab=True, fc=FILL):
    """vertical pressure vessel / column with dished heads"""
    r = w / 2.0
    ax.add_patch(Rectangle((x - r, y - h / 2 + r * 0.6), w, h - 1.2 * r, fc=fc, ec=INK, lw=LW_MED, zorder=Z_SYM))
    ax.add_patch(Ellipse((x, y + h / 2 - r * 0.6), w, r * 1.2, fc=fc, ec=INK, lw=LW_MED, zorder=Z_SYM - 0.5))
    ax.add_patch(Ellipse((x, y - h / 2 + r * 0.6), w, r * 1.2, fc=fc, ec=INK, lw=LW_MED, zorder=Z_SYM - 0.5))
    pts = _base_ports(x, y, w, h)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def silo(ax, x, y, w=10, h=20, tag=None, desc=None, lab=True):
    c = h * 0.25
    _poly(ax, [(x - w / 2, y + h / 2), (x - w / 2, y - h / 2 + c), (x - 1.2, y - h / 2), (x + 1.2, y - h / 2),
               (x + w / 2, y - h / 2 + c), (x + w / 2, y + h / 2)])
    _poly(ax, [(x - w / 2, y + h / 2), (x, y + h / 2 + 2.5), (x + w / 2, y + h / 2)])
    pts = _base_ports(x, y, w, h)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def thickener(ax, x, y, w=30, h=10, tag=None, desc=None, lab=True, covered=False):
    wall = h * 0.45
    _poly(ax, [(x - w / 2, y + h / 2), (x - w / 2, y + h / 2 - wall), (x - 1.5, y - h / 2), (x + 1.5, y - h / 2),
               (x + w / 2, y + h / 2 - wall), (x + w / 2, y + h / 2)])
    if covered:
        _line(ax, [(x - w / 2, y + h / 2), (x + w / 2, y + h / 2)], LW_THICK)
    else:
        _line(ax, [(x - w / 2, y + h / 2), (x + w / 2, y + h / 2)], LW_THICK, "white", Z_SYM + 0.5)
    # rake drive + rakes
    ax.add_patch(Rectangle((x - 2.5, y + h / 2 + 1.0), 5, 2.2, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM + 1))
    _line(ax, [(x, y + h / 2 + 1.0), (x, y - h / 2 + 1.5)], LW_MED)
    _line(ax, [(x - w * 0.38, y + h / 2 - wall - 0.6), (x, y - h / 2 + 1.8), (x + w * 0.38, y + h / 2 - wall - 0.6)], LW_THIN)
    # bridge
    _line(ax, [(x - w / 2 - 1, y + h / 2 + 1.0), (x + w / 2 + 1, y + h / 2 + 1.0)], LW_THIN)
    # feedwell
    ax.add_patch(Rectangle((x - 3.5, y + h / 2 - 3.5), 7, 3.5, fill=False, ec=INK, lw=LW_THIN, zorder=Z_SYM + 1))
    pts = _base_ports(x, y, w, h)
    pts["feed"] = (x - 3.5, y + h / 2 - 1.0)
    pts["ovf"] = (x + w / 2, y + h / 2 - 1.2)
    pts["ovl"] = (x - w / 2, y + h / 2 - 1.2)
    pts["uf"] = (x, y - h / 2)
    pts["floc"] = (x + 3.5, y + h / 2 - 1.0)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def flot_cell(ax, x, y, w=12, h=14, tag=None, desc=None, lab=True, n_cells=1, gap=2.0):
    """bank of tank cells drawn side by side; ports for the bank"""
    tot = n_cells * w + (n_cells - 1) * gap
    x0 = x - tot / 2.0
    for i in range(n_cells):
        cx = x0 + w / 2 + i * (w + gap)
        _poly(ax, [(cx - w / 2, y + h / 2), (cx - w / 2, y - h / 2 + 3), (cx - w / 2 + 3, y - h / 2), (cx + w / 2 - 3, y - h / 2),
                   (cx + w / 2 - 3 + 3, y - h / 2 + 3), (cx + w / 2, y + h / 2)])
        # froth layer + launder lip
        ax.add_patch(Rectangle((cx - w / 2 + 0.4, y + h / 2 - 2.6), w - 0.8, 2.2, fc="#f2e6c9", ec="none", zorder=Z_SYM + 0.5))
        for k in range(4):
            ax.add_patch(Circle((cx - w / 2 + 1.8 + k * (w - 3.6) / 3.0, y + h / 2 - 1.5), 0.55, fc="white", ec=GREY,
                                lw=LW_THIN * 0.7, zorder=Z_SYM + 0.6))
        _line(ax, [(cx + w / 2, y + h / 2), (cx + w / 2 + 1.5, y + h / 2), (cx + w / 2 + 1.5, y + h / 2 - 3)], LW_MED)
        # rotor / air
        _line(ax, [(cx, y + h / 2 + 2.5), (cx, y - h / 2 + 4)], LW_MED)
        ax.add_patch(Rectangle((cx - 2.0, y + h / 2 + 2.5), 4, 2.0, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM + 1))
        ax.add_patch(Rectangle((cx - 2.0, y - h / 2 + 3.2), 4, 1.6, fc=INK, ec=INK, lw=LW_THIN, zorder=Z_SYM + 1))
        if i < n_cells - 1:
            _line(ax, [(cx + w / 2 + 1.5, y - h / 2 + 4), (cx + w / 2 + gap, y - h / 2 + 4)], LW_THIN)
    xr = x0 + tot
    pts = _base_ports(x, y, tot, h)
    pts["feed"] = (x0, y - h / 2 + 5)
    pts["tails"] = (xr, y - h / 2 + 4)
    pts["conc"] = (xr - w / 2 + w / 2 + 1.5, y + h / 2 - 3)
    pts["conc_b"] = (x, y - h / 2)
    pts["air"] = (x0 + w / 2, y + h / 2 + 4.5)
    n = Node(tag, x, y, tot, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def column_cell(ax, x, y, w=7, h=30, tag=None, desc=None, lab=True):
    _poly(ax, [(x - w / 2, y + h / 2), (x - w / 2, y - h / 2 + 2), (x, y - h / 2), (x + w / 2, y - h / 2 + 2), (x + w / 2, y + h / 2)])
    ax.add_patch(Rectangle((x - w / 2 + 0.4, y + h / 2 - 5), w - 0.8, 4.6, fc="#f2e6c9", ec="none", zorder=Z_SYM + 0.5))
    _line(ax, [(x + w / 2, y + h / 2), (x + w / 2 + 1.5, y + h / 2), (x + w / 2 + 1.5, y + h / 2 - 3)], LW_MED)
    for k in range(3):  # wash water / spargers
        _line(ax, [(x - w / 2 + 1, y - h / 2 + 4 + k * 1.2), (x + w / 2 - 1, y - h / 2 + 4 + k * 1.2)], LW_THIN, GREY)
    pts = _base_ports(x, y, w, h)
    pts["feed"] = (x - w / 2, y + h * 0.15)
    pts["conc"] = (x + w / 2 + 1.5, y + h / 2 - 3)
    pts["tails"] = (x, y - h / 2)
    pts["air"] = (x - w / 2, y - h / 2 + 4)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def mill(ax, x, y, w=34, h=18, tag=None, desc=None, lab=True, trommel=False):
    r = h / 2.0
    e = h * 0.22
    ax.add_patch(Rectangle((x - w / 2 + e, y - r), w - 2 * e, h, fc=FILL, ec="none", zorder=Z_SYM))
    _line(ax, [(x - w / 2 + e, y + r), (x + w / 2 - e, y + r)], LW_THICK)
    _line(ax, [(x - w / 2 + e, y - r), (x + w / 2 - e, y - r)], LW_THICK)
    for s in (-1, 1):
        cx = x + s * (w / 2 - e)
        ax.add_patch(Arc((cx, y), 2 * e, h, theta1=-90 if s > 0 else 90, theta2=90 if s > 0 else 270, ec=INK, lw=LW_THICK, zorder=Z_SYM + 1))
        ax.add_patch(Rectangle((cx + s * e - (3.0 if s < 0 else 0), y - 1.5), 3.0, 3.0, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM + 1))
    # charge
    _poly(ax, [(x - w / 2 + e + 2, y - r + 1.2), (x + w / 2 - e - 2, y - r + 1.2), (x + w / 2 - e - 5, y - r * 0.2), (x - w / 2 + e + 2, y - r * 0.55)],
          fc="#cfcfcf", lw=LW_THIN, z=Z_SYM + 0.5)
    # girth gear + motor
    gx = x + w * 0.30
    _line(ax, [(gx, y + r + 1.0), (gx, y - r - 1.0)], LW_THICK)
    ax.add_patch(Rectangle((gx - 3, y - r - 7.5), 6, 4.5, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM + 1))
    ax.text(gx, y - r - 5.25, "M", ha="center", va="center", fontsize=pt(2.0), zorder=Z_SYM + 2)
    _line(ax, [(gx, y - r - 3.0), (gx, y - r - 1.0)], LW_MED)
    pts = _base_ports(x, y, w, h)
    pts["feed"] = (x - w / 2 - 3.0, y)
    pts["dis"] = (x + w / 2 + 3.0, y)
    if trommel:
        tx0 = x + w / 2 + 3.0
        ax.add_patch(Rectangle((tx0, y - 3.0), 10, 6.0, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM + 1))
        for k in range(1, 5):
            _line(ax, [(tx0 + k * 2, y - 3.0), (tx0 + k * 2, y + 3.0)], LW_THIN, GREY)
        pts["dis"] = (tx0 + 5, y - 3.0)
        pts["os"] = (tx0 + 10, y)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        tag_text(ax, x - w * 0.24, y - r - 2.0, tag, desc)
    return n


def cyclone(ax, x, y, w=8, h=16, tag=None, desc=None, lab=True):
    cyl_h = h * 0.25
    ax.add_patch(Rectangle((x - w / 2, y + h / 2 - cyl_h), w, cyl_h, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    _poly(ax, [(x - w / 2, y + h / 2 - cyl_h), (x - 0.8, y - h / 2), (x + 0.8, y - h / 2), (x + w / 2, y + h / 2 - cyl_h)])
    ax.add_patch(Rectangle((x - 1.2, y + h / 2), 2.4, 2.5, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    pts = _base_ports(x, y, w, h)
    pts["feed"] = (x - w / 2, y + h / 2 - cyl_h / 2)
    pts["of"] = (x, y + h / 2 + 2.5)
    pts["uf"] = (x, y - h / 2)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        tag_text(ax, x + w / 2 + 2, y, tag, desc, ha="left", va="center")
    return n


def screen(ax, x, y, w=22, h=7, tag=None, desc=None, lab=True, decks=1):
    dy = h * 0.6
    for k in range(decks):
        o = -k * 2.2
        _poly(ax, [(x - w / 2, y + dy / 2 + o), (x + w / 2, y - dy / 2 + o), (x + w / 2, y - dy / 2 - 1.0 + o), (x - w / 2, y + dy / 2 - 1.0 + o)],
              fc=FILL)
        for i in range(1, 8):
            xx = x - w / 2 + i * w / 8.0
            yy = y + dy / 2 - dy * i / 8.0 + o
            _line(ax, [(xx, yy), (xx, yy - 1.0)], LW_THIN, GREY)
    # under pan
    _poly(ax, [(x - w / 2 + 1, y - h / 2), (x - 1.5, y - h / 2 - 3), (x + 1.5, y - h / 2 - 3), (x + w / 2 - 1, y - h / 2 - 1.5)],
          fc="none", closed=False, lw=LW_THIN)
    # springs
    for xx in (x - w / 2 + 2, x + w / 2 - 2):
        _line(ax, [(xx, y - h / 2 - 1.5), (xx, y - h / 2 - 4.0)], LW_THIN, GREY)
    pts = _base_ports(x, y, w, h)
    pts["feed"] = (x - w / 2, y + dy / 2 + 1.0)
    pts["os"] = (x + w / 2, y - dy / 2 - 0.5)
    pts["us"] = (x, y - h / 2 - 3)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        tag_text(ax, x, y + h / 2 + 5.5, tag, desc, va="bottom")
    return n


def pump(ax, x, y, r=3.0, tag=None, desc=None, lab=True, ang=90, sz=1.8, dir="r", out="top"):
    ax.add_patch(Circle((x, y), r, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    s = 1 if dir == "r" else -1
    _poly(ax, [(x - s * r * 0.55, y + r * 0.75), (x + s * r * 0.95, y), (x - s * r * 0.55, y - r * 0.75)], fc=FILL, lw=LW_THIN, z=Z_SYM + 1)
    _poly(ax, [(x - r * 0.9, y - r), (x - r * 1.2, y - r - 1.2), (x + r * 1.2, y - r - 1.2), (x + r * 0.9, y - r)], fc=FILL, lw=LW_THIN)
    pts = {"in": (x - s * r, y), "out": (x, y + r), "c": (x, y), "r": (x + r, y), "l": (x - r, y), "b": (x, y - r)}
    if out == "r":
        pts["out"] = (x + r, y + r * 0.35)
    elif out == "l":
        pts["out"] = (x - r, y + r * 0.35)
    n = Node(tag, x, y, 2 * r, 2 * r, pts)
    if lab and tag:
        tag_text(ax, x, y - r - 1.8, tag, desc, size=sz)
    return n


def crusher_jaw(ax, x, y, w=14, h=14, tag=None, desc=None, lab=True):
    _poly(ax, [(x - w / 2, y + h / 2), (x + w / 2, y + h / 2), (x + w / 2, y - h / 2), (x - w / 2, y - h / 2)])
    _poly(ax, [(x - w / 2 + 1.5, y + h / 2 - 1), (x - 1.0, y - h / 2 + 2), (x - 3, y - h / 2 + 2)], fc="#cfcfcf", lw=LW_THIN)
    _poly(ax, [(x + w / 2 - 1.5, y + h / 2 - 1), (x + 1.0, y - h / 2 + 2), (x + 3, y - h / 2 + 2)], fc="#cfcfcf", lw=LW_THIN)
    _line(ax, [(x - 2.2, y + h / 2 - 1), (x - 0.4, y - h / 2 + 3)], LW_MED)
    _line(ax, [(x + 2.2, y + h / 2 - 1), (x + 0.4, y - h / 2 + 3)], LW_MED)
    pts = _base_ports(x, y, w, h)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def crusher_cone(ax, x, y, w=12, h=12, tag=None, desc=None, lab=True):
    _poly(ax, [(x - w / 2, y + h / 2), (x + w / 2, y + h / 2), (x + w / 2, y - h / 4), (x + 2, y - h / 2), (x - 2, y - h / 2), (x - w / 2, y - h / 4)])
    _poly(ax, [(x - w / 2 + 2, y - h / 4), (x, y + h / 2 - 2), (x + w / 2 - 2, y - h / 4)], fc="#cfcfcf", lw=LW_THIN)
    pts = _base_ports(x, y, w, h)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def bin_hopper(ax, x, y, w=18, h=14, tag=None, desc=None, lab=True, grizzly=False):
    _poly(ax, [(x - w / 2, y + h / 2), (x - w / 2, y + h / 2 - h * 0.35), (x - w * 0.18, y - h / 2), (x + w * 0.18, y - h / 2),
               (x + w / 2, y + h / 2 - h * 0.35), (x + w / 2, y + h / 2)])
    _line(ax, [(x - w / 2, y + h / 2), (x + w / 2, y + h / 2)], LW_THICK, "white", Z_SYM + 0.5)
    if grizzly:
        for i in range(9):
            xx = x - w / 2 + 1 + i * (w - 2) / 8.0
            _line(ax, [(xx, y + h / 2 + 0.6), (xx, y + h / 2 - 0.6)], LW_MED)
        _line(ax, [(x - w / 2, y + h / 2), (x + w / 2, y + h / 2)], LW_THIN)
    pts = _base_ports(x, y, w, h)
    pts["out"] = (x, y - h / 2)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        tag_text(ax, x - w / 2 - 2, y, tag, desc, ha="right", va="center")
    return n


def feeder(ax, x, y, w=16, h=4, tag=None, desc=None, lab=True, vib=True):
    _poly(ax, [(x - w / 2, y + h / 2), (x + w / 2, y + h / 2), (x + w / 2, y - h / 2), (x - w / 2, y - h / 2)])
    for i in range(1, 6):
        xx = x - w / 2 + i * w / 6.0
        _line(ax, [(xx - 0.8, y + h / 2), (xx + 0.8, y - h / 2)] if vib else [(xx, y + h / 2), (xx, y - h / 2)], LW_THIN, GREY)
    pts = _base_ports(x, y, w, h)
    pts["out"] = (x + w / 2, y)
    pts["us"] = (x, y - h / 2)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        tag_text(ax, x, y - h / 2 - 1.5, tag, desc)
    return n


def conveyor(ax, p0, p1, tag=None, desc=None, lab=True, r=1.4, side=1):
    (x0, y0), (x1, y1) = p0, p1
    L = math.hypot(x1 - x0, y1 - y0)
    nx, ny = -(y1 - y0) / L * r, (x1 - x0) / L * r
    ax.add_patch(Circle((x0, y0), r, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    ax.add_patch(Circle((x1, y1), r, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    _line(ax, [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny)], LW_MED)
    _line(ax, [(x0 - nx, y0 - ny), (x1 - nx, y1 - ny)], LW_MED)
    # idler marks
    for k in range(1, int(L / 8)):
        t = k * 8.0 / L
        xx, yy = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        ax.add_patch(Circle((xx - nx * 1.6, yy - ny * 1.6), 0.45, fc=FILL, ec=INK, lw=LW_THIN, zorder=Z_SYM))
    pts = {"head": (x1, y1 + r), "tail": (x0, y0 + r), "c": ((x0 + x1) / 2, (y0 + y1) / 2), "dis": (x1 + r, y1)}
    n = Node(tag, (x0 + x1) / 2, (y0 + y1) / 2, abs(x1 - x0), abs(y1 - y0), pts)
    if lab and tag:
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
        mx, my = (x0 + x1) / 2 + side * (-ny / r) * 3.2 * 0, (y0 + y1) / 2
        ax.text(mx, my - side * 4.5, tag + ("\n" + desc if desc else ""), ha="center", va="top" if side > 0 else "bottom",
                fontsize=pt(1.8), rotation=ang, rotation_mode="anchor", zorder=Z_SYM + 3, fontweight="bold")
    return n


def stockpile(ax, x, y, w=36, h=14, tag=None, desc=None, lab=True):
    _poly(ax, [(x - w / 2, y - h / 2), (x, y + h / 2), (x + w / 2, y - h / 2)], fc="#e3d6c0")
    for k in range(3):
        _line(ax, [(x - w / 2 + 6 + k * 4, y - h / 2 + 1 + k * 0.5), (x - w / 2 + 9 + k * 4, y - h / 2 + 2.6 + k * 0.6)], LW_THIN, GREY)
    pts = _base_ports(x, y, w, h)
    pts["top"] = (x, y + h / 2)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        tag_text(ax, x - w / 2 - 2, y + 2, tag, desc, ha="right", va="center")
    return n


def filter_press(ax, x, y, w=22, h=10, tag=None, desc=None, lab=True):
    ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    for i in range(1, 12):
        xx = x - w / 2 + 2 + i * (w - 4) / 12.0
        _line(ax, [(xx, y - h / 2 + 1), (xx, y + h / 2 - 1)], LW_THIN)
    ax.add_patch(Rectangle((x - w / 2 - 2, y - h / 2 - 1), 2, h + 2, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    ax.add_patch(Rectangle((x + w / 2, y - h / 2 - 1), 2, h + 2, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    pts = _base_ports(x, y, w, h)
    pts["feed"] = (x - w / 2 - 2, y)
    pts["cake"] = (x, y - h / 2)
    pts["filt"] = (x + w / 2 + 2, y)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        tag_text(ax, x, y + h / 2 + 5.0, tag, desc, va="bottom")
    return n


def kiln(ax, x, y, w=36, h=7, tag=None, desc=None, lab=True):
    ang = math.radians(-4)
    c, s = math.cos(ang), math.sin(ang)

    def T(px, py):
        return (x + px * c - py * s, y + px * s + py * c)
    _poly(ax, [T(-w / 2, h / 2), T(w / 2, h / 2), T(w / 2, -h / 2), T(-w / 2, -h / 2)])
    for k in range(1, 6):
        _line(ax, [T(-w / 2 + k * w / 6, h / 2 + 1.2), T(-w / 2 + k * w / 6, -h / 2 - 1.2)], LW_THIN, "#c62828")
    pts = _base_ports(x, y, w, h)
    pts["feed"] = T(-w / 2, 0)
    pts["dis"] = T(w / 2, 0)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc, gap=3.5)
    return n


def hx(ax, x, y, r=4.0, tag=None, desc=None, lab=True):
    ax.add_patch(Circle((x, y), r, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    _line(ax, [(x - r, y), (x - r * 0.5, y + r * 0.5), (x, y - r * 0.5), (x + r * 0.5, y + r * 0.5), (x + r, y)], LW_MED)
    pts = {"l": (x - r, y), "r": (x + r, y), "t": (x, y + r), "b": (x, y - r), "c": (x, y)}
    n = Node(tag, x, y, 2 * r, 2 * r, pts)
    if lab and tag:
        tag_text(ax, x, y - r - 1.8, tag, desc, size=1.8)
    return n


def heater(ax, x, y, w=10, h=12, tag=None, desc=None, lab=True):
    ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    _line(ax, [(x - w / 2 + 1.5, y - h / 2 + 2), (x - w / 2 + 3, y + h / 2 - 2), (x, y - h / 2 + 2), (x + w / 2 - 3, y + h / 2 - 2),
               (x + w / 2 - 1.5, y - h / 2 + 2)], LW_MED, "#c62828")
    pts = _base_ports(x, y, w, h)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def ew_cell(ax, x, y, w=18, h=9, tag=None, desc=None, lab=True, plates=8, col="#c62828"):
    _poly(ax, [(x - w / 2, y + h / 2), (x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2)])
    for i in range(plates):
        xx = x - w / 2 + (i + 1) * w / (plates + 1.0)
        _line(ax, [(xx, y + h / 2 + 1.2), (xx, y - h / 2 + 1.5)], LW_MED, col if i % 2 else INK)
    _line(ax, [(x - w / 2 + 0.5, y + h / 2 - 1.5), (x + w / 2 - 0.5, y + h / 2 - 1.5)], LW_THIN, GREY)
    pts = _base_ports(x, y, w, h)
    pts["in"] = (x - w / 2, y + h / 2 - 2)
    pts["out"] = (x + w / 2, y - h / 2 + 2)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def mixer_settler(ax, x, y, w=30, h=8, tag=None, desc=None, lab=True):
    m = 7.0
    ax.add_patch(Rectangle((x - w / 2, y - h / 2), m, h, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    _line(ax, [(x - w / 2 + m / 2, y + h / 2 + 2.5), (x - w / 2 + m / 2, y - h / 2 + 2)], LW_MED)
    ax.add_patch(Rectangle((x - w / 2 + m / 2 - 1.6, y + h / 2 + 2.5), 3.2, 1.8, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM + 1))
    ax.add_patch(Rectangle((x - w / 2 + m, y - h / 2), w - m, h, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    ax.add_patch(Rectangle((x - w / 2 + m + 0.3, y + 0.3), w - m - 0.6, h / 2 - 0.6, fc="#ffe0b2", ec="none", zorder=Z_SYM + 0.4))
    _line(ax, [(x - w / 2 + m, y), (x + w / 2, y)], LW_THIN, GREY)
    pts = _base_ports(x, y, w, h)
    # counter-current block convention: aqueous left -> right (lower), organic right -> left (upper)
    pts["aq_in"] = (x - w / 2, y - h / 4)
    pts["aq_out"] = (x + w / 2, y - h / 4)
    pts["org_in"] = (x + w / 2, y + h / 4)
    pts["org_out"] = (x - w / 2, y + h / 4)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def blower(ax, x, y, r=3.2, tag=None, desc=None, lab=True):
    ax.add_patch(Circle((x, y), r, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    _poly(ax, [(x - r * 0.7, y + r * 0.7), (x + r * 0.7, y + r * 0.35), (x + r * 0.7, y - r * 0.35), (x - r * 0.7, y - r * 0.7)], fc="none",
          lw=LW_THIN, closed=True)
    pts = {"out": (x + r, y), "in": (x - r, y), "t": (x, y + r), "b": (x, y - r), "c": (x, y)}
    n = Node(tag, x, y, 2 * r, 2 * r, pts)
    if lab and tag:
        tag_text(ax, x, y - r - 1.8, tag, desc, size=1.8)
    return n


def box(ax, x, y, w, h, tag=None, desc=None, lab=True, fc=FILL, text=None, tsize=2.2, bold=False, ec=INK, lw=None, rounded=False,
        ls="-"):
    if rounded:
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=2", fc=fc, ec=ec,
                                    lw=lw or LW_MED, zorder=Z_SYM, ls=ls))
    else:
        ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc=fc, ec=ec, lw=lw or LW_MED, zorder=Z_SYM, ls=ls))
    if text:
        ax.text(x, y, text, ha="center", va="center", fontsize=pt(tsize), zorder=Z_SYM + 2, fontweight="bold" if bold else "normal",
                linespacing=1.15, color=INK)
    pts = _base_ports(x, y, w, h)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def furnace(ax, x, y, w=10, h=10, tag=None, desc=None, lab=True):
    ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    _poly(ax, [(x - 2, y - h / 2 + 1.5), (x - 1.2, y + 1), (x - 0.4, y - 0.5), (x + 0.6, y + 2.5), (x + 2, y - h / 2 + 1.5)], fc="#ff8f00", lw=LW_THIN)
    pts = _base_ports(x, y, w, h)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def drum_reactor(ax, x, y, w=16, h=7, tag=None, desc=None, lab=True):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=3", fc=FILL, ec=INK, lw=LW_MED,
                                zorder=Z_SYM))
    _line(ax, [(x - w / 2 + 3, y - h / 2 - 1.2), (x + w / 2 - 3, y - h / 2 - 1.2)], LW_THIN)
    for xx in (x - w / 2 + 3, x + w / 2 - 3):
        ax.add_patch(Circle((xx, y - h / 2 - 1.2), 1.0, fc=FILL, ec=INK, lw=LW_THIN, zorder=Z_SYM))
    pts = _base_ports(x, y, w, h)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc, gap=3.5)
    return n


def dam(ax, x, y, w=60, h=16, tag=None, desc=None, lab=True):
    _poly(ax, [(x - w / 2, y - h / 2), (x - w / 2 + 6, y + h / 2), (x - w / 2 + 10, y + h / 2), (x - w / 2 + 14, y - h / 2 + 3),
               (x + w / 2 - 14, y - h / 2 + 3), (x + w / 2 - 10, y + h / 2), (x + w / 2 - 6, y + h / 2), (x + w / 2, y - h / 2)], fc="#e8dcc0")
    _poly(ax, [(x - w / 2 + 12.6, y - h / 2 + 7), (x + w / 2 - 12.6, y - h / 2 + 7), (x + w / 2 - 14, y - h / 2 + 3), (x - w / 2 + 14, y - h / 2 + 3)],
          fc="#b9a37a", lw=LW_THIN)
    _poly(ax, [(x + w / 2 - 22, y - h / 2 + 10.5), (x + w / 2 - 11.4, y - h / 2 + 10.5), (x + w / 2 - 12.6, y - h / 2 + 7), (x + w / 2 - 22, y - h / 2 + 7)],
          fc="#9ecbe8", lw=LW_THIN)
    pts = _base_ports(x, y, w, h)
    pts["in"] = (x - w / 2 + 8, y + h / 2)
    pts["decant"] = (x + w / 2 - 16, y - h / 2 + 10.5)
    pts["seep"] = (x + w / 2, y - h / 2)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def pond(ax, x, y, w=24, h=8, tag=None, desc=None, lab=True, col="#9ecbe8"):
    _poly(ax, [(x - w / 2, y + h / 2), (x - w / 2 + 3, y - h / 2), (x + w / 2 - 3, y - h / 2), (x + w / 2, y + h / 2)], fc="#e8dcc0")
    _poly(ax, [(x - w / 2 + 1.2, y + h / 2 - 1.5), (x - w / 2 + 3.3, y - h / 2 + 0.4), (x + w / 2 - 3.3, y - h / 2 + 0.4), (x + w / 2 - 1.2, y + h / 2 - 1.5)],
          fc=col, lw=LW_THIN)
    pts = _base_ports(x, y, w, h)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc)
    return n


def product(ax, x, y, text, w=30, h=10, col="#c62828"):
    """product / terminal flag (pentagon arrow)"""
    _poly(ax, [(x - w / 2, y + h / 2), (x + w / 2 - 4, y + h / 2), (x + w / 2, y), (x + w / 2 - 4, y - h / 2), (x - w / 2, y - h / 2)],
          fc="white", ec=col, lw=LW_THICK)
    ax.text(x - 2, y, text, ha="center", va="center", fontsize=pt(2.1), fontweight="bold", color=col, zorder=Z_SYM + 2, linespacing=1.1)
    return Node(None, x, y, w, h, {"l": (x - w / 2, y), "r": (x + w / 2, y), "t": (x, y + h / 2), "b": (x, y - h / 2)})


def offpage(ax, x, y, text, ref=None, w=34, h=8, direction="out", col=INK):
    """off-sheet connector: arrow-shaped box with destination/source drawing reference"""
    if direction == "out":
        pts = [(x - w / 2, y + h / 2), (x + w / 2 - 4, y + h / 2), (x + w / 2, y), (x + w / 2 - 4, y - h / 2), (x - w / 2, y - h / 2)]
    elif direction == "out_l":
        pts = [(x + w / 2, y + h / 2), (x - w / 2 + 4, y + h / 2), (x - w / 2, y), (x - w / 2 + 4, y - h / 2), (x + w / 2, y - h / 2)]
    else:
        pts = [(x - w / 2, y + h / 2), (x + w / 2, y + h / 2), (x + w / 2, y - h / 2), (x - w / 2, y - h / 2), (x - w / 2 + 4, y)]
    _poly(ax, pts, fc="#f4f4f4", ec=col, lw=LW_MED)
    ax.text(x + (-1.5 if direction == "out" else 1.5), y + (1.2 if ref else 0), text, ha="center", va="center", fontsize=pt(1.8),
            fontweight="bold", zorder=Z_SYM + 2, color=INK, linespacing=1.05)
    if ref:
        ax.text(x + (-1.5 if direction == "out" else 1.5), y - 2.2, ref, ha="center", va="center", fontsize=pt(1.5), zorder=Z_SYM + 2,
                color=GREY)
    return Node(None, x, y, w, h, {"l": (x - w / 2 + (4 if direction == "in" else 0), y), "r": (x + w / 2, y), "t": (x, y + h / 2),
                                   "b": (x, y - h / 2)})


def reagent(ax, x, y, text, kind="reagent", tip="r"):
    """small reagent / utility flag; (x, y) is its connection point: right-hand edge (tip='r') or left-hand edge (tip='l')"""
    col = STREAMS[kind][0]
    w = max(10.0, len(text) * 1.42 + 4)
    x0 = x - w if tip == "r" else x
    ax.add_patch(FancyBboxPatch((x0, y - 1.8), w, 3.6, boxstyle="round,pad=0,rounding_size=1.0", fc="white", ec=col,
                                lw=LW_THIN * 1.6, zorder=Z_SYM + 2))
    ax.text(x0 + w / 2, y, text, ha="center", va="center", fontsize=pt(1.6), color=col, fontweight="bold", zorder=Z_SYM + 3)
    return (x, y)


# ============================================================================ streams
def _arrow_head(ax, p_from, p_to, col, size=2.0, z=Z_LINE + 1):
    dx, dy = p_to[0] - p_from[0], p_to[1] - p_from[1]
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    bx, by = p_to[0] - ux * size, p_to[1] - uy * size
    ax.add_patch(Polygon([p_to, (bx - uy * size * 0.38, by + ux * size * 0.38), (bx + uy * size * 0.38, by - ux * size * 0.38)],
                         closed=True, fc=col, ec=col, lw=0.2, zorder=z))


def route(p0, p1, mode="hv", via=None):
    """orthogonal route between two points. mode: 'hv' (horizontal then vertical), 'vh', 'hvh' (mid x), 'vhv' (mid y)
    or explicit list of intermediate points via (x or y coordinates are taken from them)."""
    if via:
        return [p0] + list(via) + [p1]
    (x0, y0), (x1, y1) = p0, p1
    if mode == "hv":
        return [p0, (x1, y0), p1]
    if mode == "vh":
        return [p0, (x0, y1), p1]
    if mode == "hvh":
        xm = (x0 + x1) / 2.0
        return [p0, (xm, y0), (xm, y1), p1]
    if mode == "vhv":
        ym = (y0 + y1) / 2.0
        return [p0, (x0, ym), (x1, ym), p1]
    return [p0, p1]


def _clean(pts):
    out = [pts[0]]
    for q in pts[1:]:
        if abs(q[0] - out[-1][0]) > 1e-6 or abs(q[1] - out[-1][1]) > 1e-6:
            out.append(q)
    # drop collinear middle points
    res = [out[0]]
    for i in range(1, len(out) - 1):
        a, b, c = res[-1], out[i], out[i + 1]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) < 1e-9:
            continue
        res.append(b)
    if len(out) > 1:
        res.append(out[-1])
    return res


def stream(ax, pts, kind="slurry", num=None, num_at=0.5, arrow=True, mid_arrow=False, label=None, label_at=None, lsize=1.6,
           label_side="above", start_dot=False):
    pts = _clean(list(pts))
    col, lw, dash = STREAMS[kind]
    lwp = lw * MM2PT
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    line, = ax.plot(xs, ys, color=col, lw=lwp, zorder=Z_LINE, solid_joinstyle="miter", solid_capstyle="butt")
    if dash:
        line.set_dashes(dash)
    if start_dot:
        ax.add_patch(Circle(pts[0], 0.7, fc=col, ec=col, zorder=Z_LINE + 1))
    if arrow:
        _arrow_head(ax, pts[-2], pts[-1], col, 2.2, z=Z_SYM + 4)
    # segment lengths
    segs = [math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)]
    tot = sum(segs) or 1.0

    def at(frac):
        d = frac * tot
        for i, s in enumerate(segs):
            if d <= s or i == len(segs) - 1:
                t = d / s if s else 0
                return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t), i
            d -= s
        return pts[-1], len(segs) - 1

    if mid_arrow:
        (mx, my), i = at(0.5)
        dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        L = math.hypot(dx, dy) or 1
        _arrow_head(ax, (mx - dx / L, my - dy / L), (mx + dx / L * 1.1, my + dy / L * 1.1), col, 2.0)
    if num is not None:
        (sx, sy), i = at(num_at)
        d = 2.1
        ax.add_patch(Polygon([(sx - d, sy), (sx, sy + d), (sx + d, sy), (sx, sy - d)], closed=True, fc="white", ec=INK, lw=LW_THIN,
                             zorder=Z_LINE + 2))
        ax.text(sx, sy, str(num), ha="center", va="center", fontsize=pt(1.55), zorder=Z_LINE + 3, fontweight="bold")
    if label:
        if label_at is None:
            (lx, ly), i = at(0.5 if num is None else (num_at + 0.22 if num_at < 0.7 else num_at - 0.22))
        else:
            (lx, ly), i = at(label_at)
        horiz = abs(pts[i + 1][1] - pts[i][1]) < 1e-6
        if horiz:
            off = 1.2 if label_side == "above" else -1.2
            ax.text(lx, ly + off, label, ha="center", va="bottom" if off > 0 else "top", fontsize=pt(lsize), color=col if kind not in
                    ("slurry", "power") else INK, zorder=Z_LINE + 3, linespacing=1.05,
                    bbox=dict(fc="white", ec="none", pad=0.15, alpha=0.85))
        else:
            off = 1.2 if label_side in ("above", "right") else -1.2
            ax.text(lx + off, ly, label, ha="left" if off > 0 else "right", va="center", fontsize=pt(lsize),
                    color=col if kind not in ("slurry", "power") else INK, zorder=Z_LINE + 3, linespacing=1.05,
                    bbox=dict(fc="white", ec="none", pad=0.15, alpha=0.85))
    return pts


def s(ax, p0, p1, kind="slurry", mode="hv", via=None, **kw):
    """shortcut: route + stream"""
    return stream(ax, route(p0, p1, mode, via), kind, **kw)


def dot(ax, p, kind="slurry"):
    ax.add_patch(Circle(p, 0.75, fc=STREAMS[kind][0], ec=STREAMS[kind][0], zorder=Z_LINE + 1))


# ============================================================================ stream table
def stream_table(ax, x, y, rows, cols=("Stream", "Description", "Solids t/h", "Solids % w/w", "Slurry m3/h", "Notes"),
                 widths=(13, 62, 18, 20, 19, 50), row_h=4.2, size=1.75, title="STREAM TABLE (indicative, design nominal 125 t/h milling)"):
    tw = sum(widths)
    ax.text(x, y + 1.5, title, fontsize=pt(2.3), fontweight="bold", va="bottom", zorder=22)
    yy = y
    ax.add_patch(Rectangle((x, yy - row_h), tw, row_h, fc="#e9eef5", ec=INK, lw=LW_THIN, zorder=20))
    cx = x
    for c, wdt in zip(cols, widths):
        ax.text(cx + 1.0, yy - row_h / 2, c, fontsize=pt(size), fontweight="bold", va="center", zorder=22)
        cx += wdt
    yy -= row_h
    for r in rows:
        ax.add_patch(Rectangle((x, yy - row_h), tw, row_h, fc="white", ec=INK, lw=LW_THIN, zorder=20))
        cx = x
        for k, (v, wdt) in enumerate(zip(r, widths)):
            ax.text(cx + 1.0 if k != 0 else cx + wdt / 2, yy - row_h / 2, str(v), fontsize=pt(size), va="center",
                    ha="left" if k != 0 else "center", zorder=22, fontweight="bold" if k == 0 else "normal")
            cx += wdt
        yy -= row_h
    cx = x
    for wdt in widths[:-1]:
        cx += wdt
        ax.plot([cx, cx], [y, yy], color=INK, lw=LW_THIN, zorder=21)
    return yy


def area_box(ax, x0, y0, x1, y1, text, col="#9e9e9e"):
    """dash-dot area boundary with area name"""
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec=col, lw=LW_MED, ls=(0, (8, 2, 1.5, 2)), zorder=2))
    ax.text(x0 + 2, y1 - 1.5, text, fontsize=pt(2.2), fontweight="bold", color=col, va="top", zorder=3)


def concentrator(ax, x, y, w=14, h=14, tag=None, desc=None, lab=True):
    """centrifugal gravity concentrator: casing with spinning ribbed bowl and drive"""
    ax.add_patch(Rectangle((x - w / 2, y - h / 2 + 3), w, h - 3, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM))
    _poly(ax, [(x - w / 2 + 1.5, y + h / 2 - 1), (x - 1.2, y - h / 2 + 4.5), (x + 1.2, y - h / 2 + 4.5), (x + w / 2 - 1.5, y + h / 2 - 1)],
          fc="#fff3c4", lw=LW_THIN, z=Z_SYM + 0.5)
    for k in range(1, 4):
        yy = y - h / 2 + 4.5 + k * (h - 5.5) / 4.0
        f = (yy - (y - h / 2 + 4.5)) / (h - 5.5)
        hw = 1.2 + f * (w / 2 - 2.7)
        _line(ax, [(x - hw, yy), (x + hw, yy)], LW_THIN, GREY)
    _line(ax, [(x, y - h / 2 + 4.5), (x, y - h / 2 + 1.5)], LW_MED)
    ax.add_patch(Rectangle((x - 2.5, y - h / 2 - 1.5), 5, 3, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM + 1))
    pts = _base_ports(x, y, w, h)
    pts["feed"] = (x, y + h / 2)
    pts["tails"] = (x - w / 2, y - h / 2 + 4)
    pts["conc"] = (x + w / 2, y - h / 2 + 4)
    n = Node(tag, x, y, w, h, pts)
    if lab and tag:
        label_under(ax, n, tag, desc, gap=3.0)
    return n


def conveyor_path(ax, pts, tag=None, desc=None, r=1.4, lab_seg=0, side=1):
    """belt conveyor along a polyline (tail = first point, head = last point)"""
    import numpy as np
    P_ = np.array(pts, dtype=float)
    for i in range(len(P_) - 1):
        a, b = P_[i], P_[i + 1]
        d = b - a
        L = float(np.hypot(*d))
        nrm = np.array([-d[1], d[0]]) / L * r
        _line(ax, [tuple(a + nrm), tuple(b + nrm)], LW_MED)
        _line(ax, [tuple(a - nrm), tuple(b - nrm)], LW_MED)
        for k in range(1, int(L / 8)):
            q = a + d * (k * 8.0 / L) - nrm * 1.6
            ax.add_patch(Circle(tuple(q), 0.45, fc=FILL, ec=INK, lw=LW_THIN, zorder=Z_SYM))
    for q in (P_[0], P_[-1]):
        ax.add_patch(Circle(tuple(q), r, fc=FILL, ec=INK, lw=LW_MED, zorder=Z_SYM + 1))
    if tag:
        a, b = P_[lab_seg], P_[lab_seg + 1]
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        if ang > 90 or ang < -90:
            ang += 180
        m = (a + b) / 2.0
        ax.text(m[0], m[1] - side * 3.2, tag + ("\n" + desc if desc else ""), ha="center", va="top" if side > 0 else "bottom",
                fontsize=pt(1.8), rotation=ang, rotation_mode="anchor", zorder=Z_SYM + 3, fontweight="bold", linespacing=1.05)
    x1, y1 = P_[-1]
    x0, y0 = P_[0]
    return Node(tag, (x0 + x1) / 2, (y0 + y1) / 2, abs(x1 - x0), abs(y1 - y0),
                {"head": (x1, y1 + r), "tail": (x0, y0 + r), "dis": (x1 + r, y1), "headb": (x1, y1 - r)})


def instr(ax, x, y, text, tag=None, r=2.6):
    """instrument bubble (e.g. WIT weightometer, DT density) attached to a line"""
    ax.add_patch(Circle((x, y), r, fc="white", ec=INK, lw=LW_THIN, zorder=Z_SYM + 2))
    ax.text(x, y, text, ha="center", va="center", fontsize=pt(1.45), zorder=Z_SYM + 3, fontweight="bold")
    if tag:
        ax.text(x + r + 0.8, y, tag, ha="left", va="center", fontsize=pt(1.5), zorder=Z_SYM + 3)
    return (x, y - r)


def note_box(ax, x, y, text, size=1.7, col=GREY, ha="left"):
    ax.text(x, y, text, ha=ha, va="top", fontsize=pt(size), color=col, zorder=Z_SYM + 3, linespacing=1.15, style="italic")
