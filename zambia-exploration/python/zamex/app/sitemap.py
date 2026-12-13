"""The Field sampling page's site map: every routine sample site of the plan, coloured by what the crews did
(planned grey, collected green, skipped red), with a ring where the latest import found a problem (amber:
flagged but kept, red: rejected). Each target's sites sit inside a dashed outline; the offline basemap
(Sentinel-2 image, OpenStreetMap roads and rivers) is drawn underneath when it has been downloaded.

Status comes from the files zamex writes: ``planned_samples.csv``, the hub's ``soil_samples`` layer and
``skipped_sites`` table, and the latest ``*_issues.csv``. Nothing is changed."""

from __future__ import annotations

import numpy as np
import pandas as pd
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QPen, QPixmap, QTransform
from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsItem, QGraphicsPathItem, QGraphicsPixmapItem

from zamex.app.mapview import BaseMap, _cosmetic, _path, line_path, map_label

STATUS_COLOURS = {"planned": "#a8a29e", "collected": "#16a34a", "skipped": "#dc2626"}
PROBLEM_COLOURS = {"flagged": "#d97706", "rejected": "#b91c1c"}
MAX_BASEMAP_PX = 1600


# ---- reading the project (no drawing) ----------------------------------------------------------
def site_data(cfg) -> dict | None:
    """Every routine site with its status and any problem; None until there is a sampling plan."""
    plan_csv = cfg.path("field") / "plan" / "planned_samples.csv"
    if not plan_csv.exists():
        return None
    plan = pd.read_csv(plan_csv, dtype={"sample_id": str, "target_id": str})
    sites = plan[(plan["qc_type"] == "routine") & plan["x"].notna() & plan["y"].notna()].copy()
    from zamex.hub import Hub

    hub = Hub(cfg)
    collected = pd.DataFrame(columns=["sample_id", "cx", "cy", "collected_at", "distance_from_plan_m"])
    if hub.has_vector("soil_samples"):
        s = hub.read_vector("soil_samples").to_crs(cfg.crs)
        collected = pd.DataFrame({"sample_id": s["sample_id"].astype(str), "cx": s.geometry.x, "cy": s.geometry.y,
                                  "collected_at": s.get("collected_at"),
                                  "distance_from_plan_m": s.get("distance_from_plan_m")})
    skipped = set(hub.read_table("skipped_sites")["sample_id"].astype(str)) if hub.has_table("skipped_sites") else set()
    sites = sites.merge(collected.drop_duplicates("sample_id", keep="last"), on="sample_id", how="left")
    sites["status"] = np.where(sites["cx"].notna(), "collected",
                               np.where(sites["sample_id"].isin(skipped), "skipped", "planned"))

    issues = sorted((cfg.path("field") / "qa").glob("*_issues.csv"), key=lambda p: p.stat().st_mtime)
    problems: dict[str, tuple[str, str]] = {}
    if issues:  # the latest import, the same one the page's problem table shows
        df = pd.read_csv(issues[-1], dtype={"sample_id": str})
        for sid, rows in df.dropna(subset=["sample_id"]).groupby("sample_id"):
            worst = "rejected" if (rows["severity"] == "error").any() else "flagged"
            problems[sid] = (worst, "; ".join(rows["detail"].astype(str)))
    sites["problem"] = sites["sample_id"].map(lambda s: problems.get(s, (None, ""))[0])
    sites["detail"] = sites["sample_id"].map(lambda s: problems.get(s, (None, ""))[1])

    from shapely.geometry import MultiPoint

    areas = {}
    for tid, g in sites[sites["target_id"].str.lower() != "background"].groupby("target_id"):
        areas[tid] = MultiPoint(list(zip(g["x"], g["y"]))).convex_hull.buffer(cfg.field.line_spacing_m / 2)
    return {"crs": cfg.crs, "sites": sites.reset_index(drop=True), "areas": areas,
            "issues_file": issues[-1].name if issues else None, **_basemap(cfg)}


def _basemap(cfg) -> dict:
    from zamex.field.qfield_project import BASEMAP_DIR, OSM_GPKG, SATELLITE

    folder = cfg.path("field") / "plan" / "qfield" / BASEMAP_DIR
    out = {"image": None, "osm": {}}
    if (folder / SATELLITE).exists():
        try:
            import rasterio
            from rasterio.enums import Resampling

            with rasterio.open(folder / SATELLITE) as src:
                f = max(1, int(np.ceil(max(src.width, src.height) / MAX_BASEMAP_PX)))
                h, w = src.height // f, src.width // f
                rgb = src.read([1, 2, 3], out_shape=(3, h, w), resampling=Resampling.average)
                t = src.transform * src.transform.scale(src.width / w, src.height / h)
                if src.crs and str(src.crs) != str(cfg.crs):
                    rgb = t = None  # the QField basemap is written in the project CRS; skip anything else
            if rgb is not None:
                out["image"] = (np.ascontiguousarray(np.moveaxis(rgb, 0, -1).astype(np.uint8)), t)
        except Exception:  # noqa: BLE001  (the sites matter more than the picture under them)
            pass
    if (folder / OSM_GPKG).exists():
        try:
            import geopandas as gpd
            import pyogrio

            layers = set(pyogrio.list_layers(folder / OSM_GPKG)[:, 0])
            for name in ("roads", "waterways"):
                if name in layers:
                    out["osm"][name] = gpd.read_file(folder / OSM_GPKG, layer=name).to_crs(cfg.crs)
        except Exception:  # noqa: BLE001
            pass
    return out


# ---- the view ----------------------------------------------------------------------------------
class SiteMap(BaseMap):
    site_clicked = Signal(str)  # a sample ID, or "" for a click away from every site

    def __init__(self):
        super().__init__("The sample sites appear here once there is a sampling plan.", "#e6e9df", "#1c1917")
        self.data: dict | None = None
        self.items: dict[str, QGraphicsEllipseItem] = {}
        self.selected: str | None = None
        self._halo: QGraphicsEllipseItem | None = None
        self._xy = np.empty((0, 2))
        self._ids: list[str] = []
        self._extent: QRectF | None = None

    def extent(self) -> QRectF | None:
        return self._extent

    def set_data(self, data: dict | None) -> None:
        self.scene().clear()
        self.groups, self.items, self.data, self.selected, self._halo = {}, {}, data, None, None
        self._extent = None
        if data is None or not len(data["sites"]):
            self.viewport().update()
            return
        sites = data["sites"]
        if data["image"] is not None:
            rgb, t = data["image"]
            h, w = rgb.shape[:2]
            img = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
            pix = QGraphicsPixmapItem(QPixmap.fromImage(img))
            pix.setTransform(QTransform.fromScale(t.a, -t.e))
            pix.setPos(t.c, -t.f)
            pix.setOpacity(0.85)
            g = self._group("basemap", 0)
            g.addToGroup(pix)
        for name, gdf in data["osm"].items():
            g = self._group(name, 1)
            colour, width = ("#3b82f6", 1.4) if name == "waterways" else ("#ffffff", 1.6)
            for geom in gdf.geometry:
                if geom is not None and not geom.is_empty:
                    item = QGraphicsPathItem(line_path(geom))
                    item.setPen(_cosmetic(colour, width))
                    g.addToGroup(item)
        areas = self._group("areas", 2)
        for tid, poly in data["areas"].items():
            item = QGraphicsPathItem(_path(poly))
            item.setPen(_cosmetic("#44403c", 1.3, Qt.PenStyle.DashLine))
            item.setBrush(QBrush(QColor(255, 255, 255, 60)))
            areas.addToGroup(item)
            b = poly.bounds
            areas.addToGroup(map_label(tid, b[0], b[3], "#1c1917"))
        offsets = self._group("offsets", 3)  # planned site → where the crew took the sample
        for r in sites[sites["status"] == "collected"].itertuples():
            if np.hypot(r.cx - r.x, r.cy - r.y) > 2:
                item = QGraphicsPathItem(line_path(_line(r.x, r.y, r.cx, r.cy)))
                item.setPen(_cosmetic("#15803d", 1.0))
                offsets.addToGroup(item)
        marks = self._group("sites", 4)
        for r in sites.itertuples():
            dot = _dot(r.x, r.y, 4.0, QColor(STATUS_COLOURS[r.status]), QPen(QColor("#ffffff"), 0.8))
            dot.setData(0, r.sample_id)
            marks.addToGroup(dot)
            self.items[r.sample_id] = dot
            if r.problem in PROBLEM_COLOURS:
                ring = QPen(QColor(PROBLEM_COLOURS[r.problem]), 2)
                marks.addToGroup(_dot(r.x, r.y, 7.5, Qt.BrushStyle.NoBrush, ring))
        self._xy = sites[["x", "y"]].to_numpy(float)
        self._ids = sites["sample_id"].tolist()
        x0, y0 = self._xy.min(axis=0)
        x1, y1 = self._xy.max(axis=0)
        pad = max(x1 - x0, y1 - y0, 200) * 0.06
        self._extent = QRectF(x0 - pad, -y1 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad)
        self.scene().setSceneRect(self._extent.adjusted(-5 * pad, -5 * pad, 5 * pad, 5 * pad))
        self.fit()

    # -- what the page asks for
    def site(self, sid: str) -> pd.Series | None:
        if self.data is None or sid not in self.items:
            return None
        s = self.data["sites"]
        return s[s["sample_id"] == sid].iloc[0]

    def select_site(self, sid: str | None) -> None:
        if self._halo is not None:
            self.scene().removeItem(self._halo)
            self._halo = None
        self.selected = sid if sid in self.items else None
        if self.selected:
            r = self.site(self.selected)
            self._halo = _dot(r["x"], r["y"], 10, Qt.BrushStyle.NoBrush, QPen(QColor("#1c1917"), 2.2))
            self._halo.setZValue(10)
            self.scene().addItem(self._halo)

    def zoom_to_target(self, tid: str | None) -> None:
        if self.data is not None and tid in self.data["areas"]:
            b = self.data["areas"][tid].bounds
            self.fit_rect(QRectF(b[0], -b[3], b[2] - b[0], b[3] - b[1]), 0.08)
        else:
            self.fit()

    def zoom_to_site(self, sid: str) -> None:
        r = self.site(sid)
        if r is not None:
            self.fit_rect(QRectF(r["x"] - 150, -r["y"] - 150, 300, 300), 0.0)

    def site_at(self, p: QPointF, radius_px: float = 8) -> str:
        if not len(self._xy) or ("sites" in self.groups and not self.groups["sites"].isVisible()):
            return ""
        d = np.hypot(self._xy[:, 0] - p.x(), self._xy[:, 1] + p.y())
        i = int(np.argmin(d))
        return self._ids[i] if d[i] * self.transform().m11() <= radius_px else ""

    # -- mouse
    def on_click(self, p: QPointF) -> None:
        sid = self.site_at(p)
        self.select_site(sid or None)
        self.site_clicked.emit(sid)

    def on_hover(self, p: QPointF, dragging: bool) -> None:
        if not dragging:
            over = self.site_at(p)
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if over else Qt.CursorShape.OpenHandCursor)


def _dot(x, y, r, brush, pen) -> QGraphicsEllipseItem:
    item = QGraphicsEllipseItem(-r, -r, 2 * r, 2 * r)
    item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
    item.setPos(float(x), -float(y))
    item.setBrush(brush if isinstance(brush, (QColor, QBrush)) else QBrush(brush))
    item.setPen(pen)
    return item


def _line(x0, y0, x1, y1):
    from shapely.geometry import LineString

    return LineString([(x0, y0), (x1, y1)])
