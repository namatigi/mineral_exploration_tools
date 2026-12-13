# -*- coding: utf-8 -*-
"""
Shared drawing-sheet framework for the CIP Au-Cu plant drawing set.

Every 2D deliverable (general arrangements, process flow diagrams, single line diagram) is drawn on the
same ISO-style sheet: trimmed border, binding margin, reference zones, title block, revision block and
notes, so the set reads as one coherent package. Units on the sheet are millimetres.
Python: FreeCAD's bundled interpreter (matplotlib 3.10, numpy).
"""
import os
import datetime

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle, Polygon, Circle  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402

SHEETS = {"A0": (1189.0, 841.0), "A1": (841.0, 594.0), "A2": (594.0, 420.0), "A3": (420.0, 297.0)}
CLIENT = "FAWAL ZAMBIA COMPANY LIMITED"
CONTRACTOR = "OXOAFRICA ZAMBIA COMPANY LIMITED"
PROJECT = "Cu-Au CIP CONCENTRATOR (1.0 Mtpa) - CONCEPT DESIGN"
PROJECT_SHORT = "CIP Au-Cu Plant"
ORG = "Concept study - generated with FreeCAD 1.1 + Python"
DATE = "2026-12-13"
REV = "B"
# revision history shown above every title block (oldest at the bottom)
REVS = [("A", "2026-12-08", "Issued for concept review", "AI"),
        ("B", "2026-12-13", "Client and contractor added; reissued for concept review", "AI")]
STATUS = "ISSUED FOR CONCEPT REVIEW - NOT FOR CONSTRUCTION"
# Post-Rev-B change sets, in order. Each listed sheet gets one more revision row per change set it belongs to, with the next
# letter of its OWN history (a sheet at B goes to C, a sheet already at C goes to D). Decide membership by regenerating and diffing.
ELUTION_FIX = {"CIP-000-DR-001", "CIP-000-GA-001", "CIP-000-GA-002", "CIP-400-GA-001", "CIP-400-GA-002", "CIP-400-DE-001", "CIP-000-EC-001",
               "CIP-000-CL-001"}
SART_FIX = {"CIP-000-DR-001", "CIP-600-GA-001", "CIP-600-GA-002", "CIP-600-DE-001", "CIP-600-DE-002", "CIP-000-EC-001", "CIP-000-RR-001",
            "CIP-000-CL-001", "CIP-000-PS-001", "CIP-300-GA-001", "CIP-000-GA-001", "CIP-000-GA-002",
            "CIP-000-ES-001"}
OXIDE_FIX = {"CIP-000-DR-001", "CIP-250-GA-001", "CIP-250-GA-002", "CIP-250-DE-001", "CIP-250-DE-002", "CIP-000-EC-001", "CIP-000-RR-001",
             "CIP-000-CL-001", "CIP-000-PS-001", "CIP-000-GA-001", "CIP-000-GA-002", "CIP-300-GA-001", "CIP-950-GA-001",
             "CIP-000-ES-001"}
CHANGES = [("Elution open points closed (bunds, stair, PET)", ELUTION_FIX),
           ("SART open points closed (bunds, cake chute, stair)", SART_FIX),
           ("Oxide Cu open points closed (acid bund, SX pond, foam, crane)", OXIDE_FIX)]
# sheets first issued after Rev B: their history starts at that revision
FIRST_C = [("C", "2026-12-13", "First issue for concept review", "AI")]
FIRST_D = [("D", "2026-12-13", "First issue for concept review", "AI")]
FIRST_ISSUE = {"CIP-600-GA-002": FIRST_C, "CIP-600-DE-001": FIRST_C, "CIP-600-DE-002": FIRST_C,
               "CIP-250-GA-002": FIRST_D, "CIP-250-DE-001": FIRST_D, "CIP-250-DE-002": FIRST_D}


def history(drawing_no, revs=None):
    """revision rows of a sheet, oldest first"""
    h = list(revs) if revs else list(FIRST_ISSUE.get(drawing_no, REVS))
    for desc, sheets in CHANGES:
        if drawing_no in sheets:
            h.append((chr(ord(h[-1][0]) + 1), DATE, desc, "AI"))
    return h

MM2PT = 72.0 / 25.4
LW_THIN, LW_MED, LW_THICK, LW_HEAVY = 0.13 * MM2PT, 0.25 * MM2PT, 0.5 * MM2PT, 0.7 * MM2PT
INK = "#1a1a1a"
GREY = "#7a7a7a"
LIGHT = "#d9d9d9"
ACCENT = "#1f4e79"

plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none", "pdf.fonttype": 42})


def pt(mm):
    """text size helper: sheet millimetres -> points (cap height approx 0.7 of size)"""
    return mm * MM2PT / 0.72


class Sheet(object):
    """One drawing sheet. Coordinates are sheet mm with origin at the bottom-left trim corner."""

    def __init__(self, size="A1"):
        self.size = size
        self.w, self.h = SHEETS[size]
        self.fig = plt.figure(figsize=(self.w / 25.4, self.h / 25.4))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, self.w)
        self.ax.set_ylim(0, self.h)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        # frame (ISO 5457: 20 mm binding margin left, 10 mm elsewhere)
        self.fx0, self.fy0, self.fx1, self.fy1 = 20.0, 10.0, self.w - 10.0, self.h - 10.0
        self.tb_w, self.tb_h = 180.0, 64.0
        self._frame()

    # ---------------------------------------------------------------- frame & zones
    def _frame(self):
        ax = self.ax
        ax.add_patch(Rectangle((0, 0), self.w, self.h, fill=False, lw=LW_THIN, ec=GREY))
        ax.add_patch(Rectangle((self.fx0, self.fy0), self.fx1 - self.fx0, self.fy1 - self.fy0, fill=False, lw=LW_HEAVY, ec=INK))
        nx = max(4, int(round((self.fx1 - self.fx0) / 100.0)))
        ny = max(3, int(round((self.fy1 - self.fy0) / 100.0)))
        for i in range(nx + 1):
            x = self.fx0 + (self.fx1 - self.fx0) * i / nx
            for (y0, y1) in ((self.fy0 - 5, self.fy0), (self.fy1, self.fy1 + 5)):
                ax.plot([x, x], [y0, y1], color=INK, lw=LW_THIN)
            if i < nx:
                xc = x + (self.fx1 - self.fx0) / nx / 2.0
                for yy in (self.fy0 - 2.5, self.fy1 + 2.5):
                    ax.text(xc, yy, str(i + 1), ha="center", va="center", fontsize=pt(2.5), color=INK)
        letters = "ABCDEFGHJKLMNPQRSTUV"
        for j in range(ny + 1):
            y = self.fy0 + (self.fy1 - self.fy0) * j / ny
            for (x0, x1) in ((self.fx0 - 5, self.fx0), (self.fx1, self.fx1 + 5)):
                ax.plot([x0, x1], [y, y], color=INK, lw=LW_THIN)
            if j < ny:
                yc = y + (self.fy1 - self.fy0) / ny / 2.0
                for xx in (self.fx0 - 2.5, self.fx1 + 2.5):
                    ax.text(xx, yc, letters[ny - 1 - j], ha="center", va="center", fontsize=pt(2.5), color=INK)
        # centring marks
        for (x, y0, y1) in ((self.w / 2.0, 0, self.fy0), (self.w / 2.0, self.fy1, self.h)):
            ax.plot([x, x], [y0, y1], color=INK, lw=LW_MED)
        for (y, x0, x1) in ((self.h / 2.0, 0, self.fx0), (self.h / 2.0, self.fx1, self.w)):
            ax.plot([x0, x1], [y, y], color=INK, lw=LW_MED)

    # ---------------------------------------------------------------- usable drawing area
    def drawing_area(self, margin=6.0):
        """(x0, y0, x1, y1) inside the frame, above the title-block band on the right"""
        return (self.fx0 + margin, self.fy0 + margin, self.fx1 - margin, self.fy1 - margin)

    def title_block_box(self):
        return (self.fx1 - self.tb_w, self.fy0, self.fx1, self.fy0 + self.tb_h)

    # ---------------------------------------------------------------- title block
    def title_block(self, title, subtitle, drawing_no, scale="NTS", sheet_no="1 of 1", rev=REV, discipline="PROCESS", revs=None):
        revs = history(drawing_no, revs)
        rev = revs[-1][0]
        ax = self.ax
        x0, y0, x1, y1 = self.title_block_box()
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="white", ec=INK, lw=LW_THICK, zorder=20))

        def cell(cx0, cy0, cx1, cy1, label, value, vsize=3.0, bold=False, color=INK):
            ax.add_patch(Rectangle((cx0, cy0), cx1 - cx0, cy1 - cy0, fill=False, ec=INK, lw=LW_THIN, zorder=21))
            ax.text(cx0 + 1.2, cy1 - 1.2, label, ha="left", va="top", fontsize=pt(1.6), color=GREY, zorder=22)
            ax.text(cx0 + 1.6, (cy0 + cy1) / 2.0 - 1.0, value, ha="left", va="center", fontsize=pt(vsize), color=color,
                    fontweight="bold" if bold else "normal", zorder=22)

        # client / contractor band, project, title, drawing data, discipline row, status (64 mm in all)
        xm = (x0 + x1) / 2.0
        for (bx0, bx1, lab, name, fc) in ((x0, xm, "CLIENT", CLIENT, ACCENT), (xm, x1, "CONTRACTOR", CONTRACTOR, "#2f6496")):
            ax.add_patch(Rectangle((bx0, y1 - 10), bx1 - bx0, 10, fc=fc, ec=INK, lw=LW_THIN, zorder=21))
            ax.text(bx0 + 1.2, y1 - 1.0, lab, ha="left", va="top", fontsize=pt(1.5), color="#d6e2ee", zorder=22)
            ax.text((bx0 + bx1) / 2.0, y1 - 6.0, name, ha="center", va="center", fontsize=pt(2.35), color="white", fontweight="bold",
                    zorder=22)
        cell(x0, y1 - 19, x1, y1 - 10, "PROJECT", PROJECT, 2.7, True, ACCENT)
        cell(x0, y1 - 36, x1, y1 - 19, "TITLE", title, 4.2, True)
        ax.text(x0 + 1.6, y1 - 33.6, subtitle, ha="left", va="center", fontsize=pt(2.6), color=INK, zorder=22)
        cell(x0, y1 - 46, x0 + 70, y1 - 36, "DRAWING No.", drawing_no, 3.4, True)
        cell(x0 + 70, y1 - 46, x0 + 105, y1 - 36, "SCALE", scale, 3.0)
        cell(x0 + 105, y1 - 46, x0 + 125, y1 - 36, "SIZE", self.size, 3.0)
        cell(x0 + 125, y1 - 46, x0 + 150, y1 - 36, "SHEET", sheet_no, 2.6)
        cell(x0 + 150, y1 - 46, x1, y1 - 36, "REV", rev, 3.4, True)
        cell(x0, y1 - 55, x0 + 45, y1 - 46, "DISCIPLINE", discipline, 2.4)
        cell(x0 + 45, y1 - 55, x0 + 80, y1 - 46, "DATE", DATE, 2.4)
        cell(x0 + 80, y1 - 55, x0 + 115, y1 - 46, "DRAWN", "Claude (AI)", 2.4)
        cell(x0 + 115, y1 - 55, x1, y1 - 46, "MODEL", "CIP_Au_Cu_Plant.FCStd", 2.2)
        cell(x0, y0, x1, y1 - 55, "STATUS", STATUS, 2.5, True, "#b00000")
        # revision block above the title block
        rx0, ry0 = x0, y1 + 2.0
        ax.add_patch(Rectangle((rx0, ry0), x1 - rx0, 12.0, fc="white", ec=INK, lw=LW_MED, zorder=20))
        for xx, txt in ((rx0 + 1.5, "REV"), (rx0 + 12, "DATE"), (rx0 + 34, "DESCRIPTION"), (rx0 + 162, "BY")):
            ax.text(xx, ry0 + 10.3, txt, fontsize=pt(1.5), color=GREY, va="center", zorder=22)
        ax.plot([rx0, x1], [ry0 + 8.6, ry0 + 8.6], color=INK, lw=LW_THIN, zorder=21)
        ax.plot([rx0, x1], [ry0 + 4.3, ry0 + 4.3], color=INK, lw=LW_THIN * 0.6, zorder=21)
        for k, (r_, d_, desc_, by_) in enumerate(reversed((revs or REVS)[-2:])):
            yy = ry0 + 6.45 - k * 4.3
            for xx, txt in ((rx0 + 1.5, r_), (rx0 + 12, d_), (rx0 + 34, desc_), (rx0 + 162, by_)):
                ax.text(xx, yy, txt, fontsize=pt(1.85), color=INK, va="center", zorder=22, fontweight="bold" if r_ == rev else "normal")

    # ---------------------------------------------------------------- notes, legend, north arrow, scale bar
    def notes(self, x, y, lines, title="NOTES", width=170.0, size=2.2):
        ax = self.ax
        ax.text(x, y, title, fontsize=pt(2.8), fontweight="bold", color=INK, va="top", zorder=22)
        yy = y - 5.0
        for i, ln in enumerate(lines):
            ax.text(x, yy, "%d. %s" % (i + 1, ln), fontsize=pt(size), color=INK, va="top", wrap=True, zorder=22)
            yy -= size * 1.75
        return yy

    def legend(self, x, y, items, title="LEGEND", size=2.2, swatch=8.0):
        """items: list of (label, color, style) where style in ('line', 'fill', 'dash')"""
        ax = self.ax
        ax.text(x, y, title, fontsize=pt(2.8), fontweight="bold", color=INK, va="top", zorder=22)
        yy = y - 6.0
        for (lab, col, sty) in items:
            if sty == "fill":
                ax.add_patch(Rectangle((x, yy - 1.6), swatch, 3.2, fc=col, ec=INK, lw=LW_THIN, zorder=22))
            else:
                ax.plot([x, x + swatch], [yy, yy], color=col, lw=LW_THICK * 1.4, ls="--" if sty == "dash" else "-", zorder=22)
            ax.text(x + swatch + 2.0, yy, lab, fontsize=pt(size), va="center", color=INK, zorder=22)
            yy -= size * 1.9
        return yy

    def north_arrow(self, x, y, r=9.0):
        ax = self.ax
        ax.add_patch(Circle((x, y), r, fill=False, ec=INK, lw=LW_MED, zorder=22))
        ax.add_patch(Polygon([(x, y + r * 0.95), (x - r * 0.35, y - r * 0.55), (x, y - r * 0.25)], closed=True, fc=INK, ec=INK, lw=LW_THIN,
                             zorder=23))
        ax.add_patch(Polygon([(x, y + r * 0.95), (x + r * 0.35, y - r * 0.55), (x, y - r * 0.25)], closed=True, fc="white", ec=INK,
                             lw=LW_THIN, zorder=23))
        ax.text(x, y + r + 2.5, "N", ha="center", va="bottom", fontsize=pt(3.5), fontweight="bold", color=INK, zorder=23)

    def scale_bar(self, x, y, scale_den, length_m=None):
        """scale_den: e.g. 500 for 1:500; bar length chosen as a round number of metres ~60-90 mm on paper"""
        ax = self.ax
        if length_m is None:
            for cand in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000):
                if cand * 1000.0 / scale_den >= 50.0:
                    length_m = cand
                    break
        L = length_m * 1000.0 / scale_den
        n = 5
        for i in range(n):
            ax.add_patch(Rectangle((x + L * i / n, y), L / n, 2.0, fc=INK if i % 2 == 0 else "white", ec=INK, lw=LW_THIN, zorder=22))
        for i in (0, n):
            ax.text(x + L * i / n, y - 1.5, "%g" % (length_m * i / n), ha="center", va="top", fontsize=pt(2.0), zorder=22)
        ax.text(x + L + 3, y + 1.0, "m", va="center", fontsize=pt(2.0), zorder=22)
        ax.text(x, y + 4.0, "SCALE 1:%d" % scale_den, fontsize=pt(2.4), fontweight="bold", zorder=22)

    def view_title(self, x, y, text, scale_den=None, size=3.6):
        ax = self.ax
        t = text if scale_den is None else "%s   1:%d" % (text, scale_den)
        ax.text(x, y, t, ha="center", va="top", fontsize=pt(size), fontweight="bold", color=INK, zorder=22)
        w = len(t) * size * 0.62
        ax.plot([x - w / 2, x + w / 2], [y - size * 1.45, y - size * 1.45], color=INK, lw=LW_THICK, zorder=22)

    def save(self, path_base, png_dpi=110):
        d = os.path.dirname(path_base)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        self.fig.savefig(path_base + ".pdf")
        self.fig.savefig(path_base + ".svg")
        self.fig.savefig(path_base + ".png", dpi=png_dpi)
        return self.fig

    def close(self):
        plt.close(self.fig)
