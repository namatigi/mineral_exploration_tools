"""The interactive prospectivity map: drag to pan, scroll to zoom, switch between the score, uncertainty and
percentile bands of ``prospectivity.tif``, show or hide targets, known occurrences, faults, soil anomalies and
the project's mining licences, and click a target. It draws what the model already wrote; it changes nothing.

Scene coordinates are the project's map coordinates with the y axis flipped (x = easting, y = -northing), so
north is up. Lines and markers keep their size on screen at any zoom."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QTransform,
)
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsItemGroup,
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QGraphicsPolygonItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

#: band → (colour map, value range or None for the 2–98 % range of the data, label)
BANDS = {"score": ("magma", (0.0, 1.0), "Score"), "uncertainty": ("viridis", None, "Uncertainty"),
         "percentile": ("magma", (0.0, 100.0), "Percentile"), "sample_next": ("cividis", (0.0, 1.0), "Sample next")}
LAYERS = ("targets", "occurrences", "faults", "soil_anomalies", "sample_next", "licences")
POINT_COLOURS = {"occurrences": "#22d3ee", "soil_anomalies": "#f97316", "sample_next": "#facc15"}
LICENCE_COLOUR = "#fbbf24"


# ---- reading the project (no Qt) ---------------------------------------------------------------
def map_data(cfg) -> dict | None:
    """Everything the map shows, read from the project; None until a model has been trained."""
    import geopandas as gpd
    import rasterio

    out = cfg.path("outputs")
    tif = out / "prospectivity.tif"
    if not tif.exists():
        return None
    with rasterio.open(tif) as src:
        arr = src.read().astype(float)
        if src.nodata is not None:
            arr[arr == src.nodata] = np.nan
        transform, crs = src.transform, str(src.crs or cfg.crs)
    bands = dict(zip(("score", "uncertainty", "percentile", "sample_next"), arr))  # sample_next: models since 2026-12
    data = {"bands": bands, "transform": transform, "crs": crs, "targets": None, "points": {}, "lines": {},
            "licences": None}

    from zamex import licences

    try:
        lic = licences.load(cfg)
        data["licences"] = lic.to_crs(crs) if lic is not None else None
    except Exception:  # noqa: BLE001  (an unreadable licence file: the map is still worth showing)
        lic = None
    tpath = out / "targets.gpkg"
    if tpath.exists():
        targets = licences.annotate(gpd.read_file(tpath, layer="targets").to_crs(crs), lic)
        if len(targets):
            targets["mean_uncertainty"] = [_mean_inside(bands["uncertainty"], transform, g) for g in targets.geometry]
        data["targets"] = targets
    from zamex.hub import Hub

    try:
        hub = Hub(cfg)
        for name, kind in (("occurrences", "points"), ("soil_anomalies", "points"), ("faults", "lines")):
            if hub.has_vector(name):
                layer = hub.read_vector(name)
                data[kind][name] = layer.to_crs(crs) if layer.crs is not None else layer
    except Exception:  # noqa: BLE001  (the score map is still worth showing without the hub's layers)
        pass
    nxt = out / "sample_next.gpkg"
    if nxt.exists():
        try:
            data["points"]["sample_next"] = gpd.read_file(nxt, layer="sample_next").to_crs(crs)
        except Exception:  # noqa: BLE001
            pass
    return data


def _mean_inside(band: np.ndarray, transform, geom) -> float:
    from rasterio.features import geometry_mask

    inside = geometry_mask([geom], out_shape=band.shape, transform=transform, invert=True)
    vals = band[inside & np.isfinite(band)]
    return float(vals.mean()) if vals.size else float("nan")


def colour_image(band: np.ndarray, name: str) -> tuple[QImage, tuple[float, float]]:
    """The band as an RGBA image in its colour map; cells without a value are transparent."""
    from matplotlib import colormaps

    cmap, vrange, _ = BANDS[name]
    finite = band[np.isfinite(band)]
    lo, hi = vrange or ((float(np.percentile(finite, 2)), float(np.percentile(finite, 98))) if finite.size else (0, 1))
    hi = hi if hi > lo else lo + 1e-9
    rgba = (colormaps[cmap](np.clip((band - lo) / (hi - lo), 0, 1)) * 255).astype(np.uint8)
    rgba[~np.isfinite(band)] = 0
    rgba = np.ascontiguousarray(rgba)
    h, w = band.shape
    return QImage(rgba.data, w, h, 4 * w, QImage.Format.Format_RGBA8888).copy(), (lo, hi)


def _path(geom) -> QPainterPath:
    path = QPainterPath()
    polys = getattr(geom, "geoms", [geom])
    for poly in polys:
        for ring in [poly.exterior, *poly.interiors]:
            pts = [QPointF(x, -y) for x, y, *_ in ring.coords]
            path.addPolygon(QPolygonF(pts))
            path.closeSubpath()
    return path


def line_path(geom) -> QPainterPath:
    """A line or multi-line as a path in scene coordinates."""
    path = QPainterPath()
    for line in getattr(geom, "geoms", [geom]):
        pts = list(line.coords)
        path.moveTo(pts[0][0], -pts[0][1])
        for x, y in pts[1:]:
            path.lineTo(x, -y)
    return path


def map_label(text: str, x: float, y: float, colour: str) -> QGraphicsSimpleTextItem:
    """A bold label at map coordinates (x, y) that keeps its size at any zoom."""
    label = QGraphicsSimpleTextItem(text)
    label.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
    label.setBrush(QColor(colour))
    font = label.font()
    font.setBold(True)
    font.setPixelSize(11)
    label.setFont(font)
    label.setPos(x, -y)
    return label


def _cosmetic(colour: str, width: float, style=Qt.PenStyle.SolidLine) -> QPen:
    pen = QPen(QColor(colour), width, style)
    pen.setCosmetic(True)  # width in screen pixels at any zoom
    return pen


# ---- the shared map behaviour -----------------------------------------------------------------
class BaseMap(QGraphicsView):
    """Drag to pan, scroll or +/− to zoom, a whole-view button, a scale bar, widgets kept in the top corners,
    and layer groups that can be shown or hidden. A subclass says what the whole view is (``extent``) and what
    clicks and hovering do (``on_click``, ``on_hover``); ``draw_extra`` adds to the foreground."""

    def __init__(self, placeholder: str, background: str, ink: str):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setBackgroundBrush(QColor(background))
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setMouseTracking(True)
        self.placeholder, self.ink = placeholder, QColor(ink)
        self.groups: dict[str, QGraphicsItemGroup] = {}
        self._press = None
        self._overlays: list[tuple[QWidget, str]] = []
        self._zoom_buttons()

    # -- what a subclass provides
    def extent(self) -> QRectF | None:
        return None

    def on_click(self, p: QPointF) -> None:
        pass

    def on_hover(self, p: QPointF, dragging: bool) -> None:
        pass

    def draw_extra(self, painter: QPainter, vw: int, vh: int, x: float, y: float) -> None:
        """Called after the scale bar, which ends at (x, y)."""

    # -- layers and the view
    def _group(self, name: str, z: float) -> QGraphicsItemGroup:
        g = QGraphicsItemGroup()
        g.setZValue(z)
        self.scene().addItem(g)
        self.groups[name] = g
        return g

    def set_layer_visible(self, name: str, on: bool) -> None:
        if name in self.groups:
            self.groups[name].setVisible(on)

    def fit(self) -> None:
        if (r := self.extent()) is not None:
            self.fitInView(r, Qt.AspectRatioMode.KeepAspectRatio)
            self.viewport().update()

    def fit_rect(self, r: QRectF, pad: float) -> None:
        """Show ``r`` with ``pad`` times its larger side around it."""
        p = max(r.width(), r.height()) * pad
        self.fitInView(r.adjusted(-p, -p, p, p), Qt.AspectRatioMode.KeepAspectRatio)
        self.viewport().update()

    def zoom(self, factor: float) -> None:
        scale = self.transform().m11() * factor
        if (r := self.extent()) is not None:
            fit = min(self.viewport().width() / max(r.width(), 1e-9), self.viewport().height() / max(r.height(), 1e-9))
            if scale < fit * 0.5 or scale > 50.0:  # not past half the whole view, nor closer than 2 cm a pixel
                return
        self.scale(factor, factor)
        self.viewport().update()

    def add_overlay(self, widget: QWidget, corner: str) -> None:
        """Keep ``widget`` (a child of this view) in a top corner: "tl" or "tr"."""
        widget.setParent(self)
        self._overlays.append((widget, corner))
        self.place_overlays()

    def place_overlays(self):
        for w, corner in self._overlays:
            w.adjustSize()
            lay = w.layout()
            if lay is not None and lay.hasHeightForWidth():  # wrapped text: adjustSize() alone leaves it short
                w.resize(w.width(), max(w.height(), lay.totalHeightForWidth(w.width())))
            x = 12 if corner.endswith("l") else self.width() - w.width() - 12
            w.move(x, 12)

    def _zoom_buttons(self):
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(1)
        for text, tip, fn in (("+", "Zoom in", lambda: self.zoom(1.4)), ("−", "Zoom out", lambda: self.zoom(1 / 1.4)),
                              ("⤢", "Whole map", self.fit)):
            b = QToolButton()
            b.setText(text)
            b.setToolTip(tip)
            b.setFixedSize(28, 26)
            b.setStyleSheet("QToolButton { background: #ffffff; border: none; font-size: 15px; color: #1c1917; }"
                            "QToolButton:hover { background: #f0efed; }")
            b.clicked.connect(fn)
            lay.addWidget(b)
        self.add_overlay(box, "tl")

    # -- events and painting
    def resizeEvent(self, e):  # noqa: N802
        super().resizeEvent(e)
        self.place_overlays()

    def wheelEvent(self, e):  # noqa: N802
        self.zoom(1.0015 ** e.angleDelta().y())

    def mousePressEvent(self, e):  # noqa: N802
        self._press = e.position()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):  # noqa: N802
        super().mouseReleaseEvent(e)
        if self._press is not None and (e.position() - self._press).manhattanLength() < 4 \
                and self.extent() is not None:
            self.on_click(self.mapToScene(e.position().toPoint()))
        self._press = None

    def mouseMoveEvent(self, e):  # noqa: N802
        super().mouseMoveEvent(e)
        if self.extent() is not None:
            self.on_hover(self.mapToScene(e.position().toPoint()), e.buttons() != Qt.MouseButton.NoButton)

    def drawForeground(self, painter: QPainter, rect):  # noqa: N802
        painter.save()
        painter.resetTransform()
        vw, vh = self.viewport().width(), self.viewport().height()
        if self.extent() is None:
            painter.setPen(QColor("#a8a29e"))
            painter.drawText(QRectF(0, 0, vw, vh), Qt.AlignmentFlag.AlignCenter, self.placeholder)
            painter.restore()
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # scale bar: a round length near 110 px
        metres_per_px = 1 / max(self.transform().m11(), 1e-12)
        target = 110 * metres_per_px
        nice = 10 ** math.floor(math.log10(target))
        length = next(m * nice for m in (5, 2, 1) if m * nice <= target)
        px = length / metres_per_px
        x0, y0 = 14, vh - 18
        painter.fillRect(QRectF(x0, y0, px, 5), self.ink)
        painter.setPen(self.ink)
        painter.drawText(QRectF(x0, y0 - 18, px + 60, 16), Qt.AlignmentFlag.AlignLeft,
                         f"{length / 1000:g} km" if length >= 1000 else f"{length:g} m")
        self.draw_extra(painter, vw, vh, x0 + px, y0)
        painter.restore()


# ---- the prospectivity map ---------------------------------------------------------------------
class MapView(BaseMap):
    target_clicked = Signal(str)  # a target's id, or "" for a click on the map outside every target
    hovered = Signal(str)  # "26.412 E, 12.318 S · score 0.84"

    def __init__(self, placeholder: str = "The prospectivity map appears here after training."):
        super().__init__(placeholder, "#1b1330", "#ffffff")
        self.data: dict | None = None
        self.band = "score"
        self.range = (0.0, 1.0)
        self.raster: QGraphicsPixmapItem | None = None
        self.target_items: dict[str, QGraphicsPathItem] = {}
        self.selected: str | None = None
        self._to_lonlat = None
        self._readout = ""  # drawn in the bottom-right corner
        self._hover: tuple[float, float] | None = None

    def extent(self) -> QRectF | None:
        return self.raster.sceneBoundingRect() if self.raster is not None else None

    # -- data
    def set_data(self, data: dict | None) -> None:
        keep_view = self.data is not None and data is not None and self.transform().m11() != 1.0
        old_transform, old_center = self.transform(), self.mapToScene(self.viewport().rect().center())
        self.scene().clear()
        self.raster, self.groups, self.target_items, self.data = None, {}, {}, data
        self._readout, self._hover = "", None
        self.selected = None
        if data is None:
            self.viewport().update()
            return
        from pyproj import Transformer

        self._to_lonlat = Transformer.from_crs(data["crs"], "EPSG:4326", always_xy=True)
        self.raster = QGraphicsPixmapItem()
        self.raster.setZValue(0)
        self.scene().addItem(self.raster)
        self.show_band(self.band)
        for name, gdf in data["lines"].items():
            self._add_lines(name, gdf)
        for name, gdf in data["points"].items():
            self._add_points(name, gdf, POINT_COLOURS.get(name, "#f97316"))
        if data.get("licences") is not None and len(data["licences"]):
            self._add_licences(data["licences"])
        if data["targets"] is not None:
            self._add_targets(data["targets"])
        t = data["transform"]
        h, w = next(iter(data["bands"].values())).shape
        self.scene().setSceneRect(QRectF(t.c, -t.f, w * t.a, h * -t.e).adjusted(-5 * t.a, -5 * t.a, 5 * t.a, 5 * t.a))
        if keep_view:
            self.setTransform(old_transform)
            self.centerOn(old_center)
        else:
            self.fit()

    def show_band(self, name: str) -> None:
        self.band = name
        if self.data is None or self.raster is None:
            return
        image, self.range = colour_image(self.data["bands"][name], name)
        t = self.data["transform"]
        self.raster.setPixmap(QPixmap.fromImage(image))
        self.raster.setTransform(QTransform.fromScale(t.a, -t.e))
        self.raster.setPos(t.c, -t.f)
        if self._hover is not None:
            self._readout = self.readout(*self._hover)
        self.viewport().update()

    def _add_lines(self, name, gdf):
        g = self._group(name, 1)
        for geom in gdf.geometry:
            if geom is not None and not geom.is_empty:
                item = QGraphicsPathItem(line_path(geom))
                item.setPen(_cosmetic("#e2e8f0", 1.2))
                g.addToGroup(item)
        g.setOpacity(0.55)

    def _add_licences(self, lic):
        g = self._group("licences", 1.5)
        for row in lic.itertuples():
            if row.geometry is None or row.geometry.is_empty:
                continue
            item = QGraphicsPathItem(_path(row.geometry))
            item.setPen(_cosmetic(LICENCE_COLOUR, 1.8, Qt.PenStyle.DashDotLine))
            g.addToGroup(item)
            b = row.geometry.bounds
            g.addToGroup(map_label(row.licence, b[0], b[3], LICENCE_COLOUR))

    def _add_points(self, name, gdf, colour):
        g = self._group(name, 3)
        marker = QPolygonF([QPointF(0, -5), QPointF(5, 4), QPointF(-5, 4)]) if name == "occurrences" else \
            QPolygonF([QPointF(0, -6), QPointF(6, 0), QPointF(0, 6), QPointF(-6, 0)]) if name == "sample_next" else \
            QPolygonF([QPointF(-4, -4), QPointF(4, -4), QPointF(4, 4), QPointF(-4, 4)])
        for geom in gdf.geometry:
            if geom is None or geom.is_empty:
                continue
            p = geom.centroid if geom.geom_type != "Point" else geom
            item = QGraphicsPolygonItem(marker)
            item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            item.setPos(p.x, -p.y)
            item.setBrush(QColor(colour))
            item.setPen(QPen(QColor("#0e1726"), 0.8))
            g.addToGroup(item)

    def _add_targets(self, targets):
        g = self._group("targets", 2)
        for row in targets.itertuples():
            item = QGraphicsPathItem(_path(row.geometry))
            item.setData(0, row.target_id)
            g.addToGroup(item)
            self.target_items[row.target_id] = item
            b = row.geometry.bounds
            g.addToGroup(map_label(row.target_id, b[2], b[3], "#ffffff"))
        self._style_targets()

    def _style_targets(self):
        for tid, item in self.target_items.items():
            on = tid == self.selected
            item.setPen(_cosmetic("#ffffff", 2.6 if on else 1.4,
                                  Qt.PenStyle.SolidLine if on else Qt.PenStyle.DashLine))
            item.setBrush(QBrush(QColor(255, 255, 255, 40 if on else 0)))
            item.setZValue(1 if on else 0)

    # -- what the page asks for
    def select_target(self, tid: str | None) -> None:
        self.selected = tid if tid in self.target_items else None
        self._style_targets()

    def zoom_to_target(self, tid: str) -> None:
        if tid in self.target_items:
            self.fit_rect(self.target_items[tid].path().boundingRect(), 1.5)  # the target with its surroundings

    def target_at(self, scene_point: QPointF) -> str:
        if "targets" in self.groups and not self.groups["targets"].isVisible():
            return ""
        for tid, item in self.target_items.items():
            if item.path().contains(scene_point):
                return tid
        return ""

    def value_at(self, x: float, y: float) -> float | None:
        """The current band's value at map coordinates (x, y), or None outside the map."""
        if self.data is None:
            return None
        t = self.data["transform"]
        band = self.data["bands"][self.band]
        col, row = ~t @ (x, y)
        r, c = int(math.floor(row)), int(math.floor(col))
        if 0 <= r < band.shape[0] and 0 <= c < band.shape[1] and np.isfinite(band[r, c]):
            return float(band[r, c])
        return None

    def readout(self, x: float, y: float) -> str:
        lon, lat = self._to_lonlat.transform(x, y)
        v = self.value_at(x, y)
        where = f"{abs(lon):.3f} {'E' if lon >= 0 else 'W'}, {abs(lat):.3f} {'S' if lat < 0 else 'N'}"
        if v is None:
            return where
        value = f"{v:.0f}" if self.band == "percentile" else f"{v:.2f}"
        return f"{where} · {BANDS[self.band][2].lower()} {value}"

    # -- mouse and painting
    def on_click(self, p: QPointF) -> None:
        tid = self.target_at(p)
        self.select_target(tid or None)
        self.target_clicked.emit(tid)

    def on_hover(self, p: QPointF, dragging: bool) -> None:
        self._hover = (p.x(), -p.y())
        self._readout = self.readout(*self._hover)
        self.hovered.emit(self._readout)
        self.viewport().update()
        if not dragging:  # leave the closed hand alone while dragging
            over = self.target_at(p)
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if over else Qt.CursorShape.OpenHandCursor)

    def draw_extra(self, painter: QPainter, vw: int, vh: int, x: float, y0: float) -> None:
        from matplotlib import colormaps

        cmap = colormaps[BANDS[self.band][0]]  # the current band's colour bar
        grad = QLinearGradient(0, 0, 120, 0)
        for i in range(6):
            r, g, b, _ = cmap(i / 5)
            grad.setColorAt(i / 5, QColor.fromRgbF(r, g, b))
        lx = x + 40
        lo, hi = self.range
        fmt = (lambda v: f"{v:.0f}") if self.band == "percentile" else (lambda v: f"{v:.2f}")
        painter.drawText(QRectF(lx, y0 - 6, 40, 16), Qt.AlignmentFlag.AlignRight, fmt(lo))
        painter.translate(lx + 46, y0 - 2)
        painter.fillRect(QRectF(0, 0, 120, 8), grad)
        painter.drawText(QRectF(126, -4, 60, 16), Qt.AlignmentFlag.AlignLeft, fmt(hi))
        painter.resetTransform()
        if self._readout:  # where the mouse is, and the value there
            font = painter.font()
            font.setFamily("Menlo")
            font.setPixelSize(11)
            painter.setFont(font)
            painter.drawText(QRectF(vw - 330, vh - 26, 316, 16), Qt.AlignmentFlag.AlignRight, self._readout)
