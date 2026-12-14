"""Structural sites from the fault map: where faults cross, and where they bend.

Copperbelt and many other hydrothermal deposits sit at fault intersections and bends, where fluids were focused,
more than along straight fault segments. These points feed distance features (zamex.features.stack)."""

from __future__ import annotations

import numpy as np
from shapely import STRtree, get_parts, intersection
from shapely.geometry import LineString, MultiLineString, Point


def _lines(geoms) -> list[LineString]:
    out = []
    for g in geoms:
        if g is None or g.is_empty:
            continue
        if isinstance(g, (LineString, MultiLineString)):
            out += [ln for ln in get_parts(g) if ln.length > 0]
        elif hasattr(g, "boundary"):  # fault polygons (shear zones mapped as areas): use their outlines
            out += [ln for ln in get_parts(g.boundary) if ln.length > 0]
    return out


def fault_intersections(geoms) -> list[Point]:
    """Points where two different faults cross or meet (a fault touching another one's end counts)."""
    lines = _lines(geoms)
    if len(lines) < 2:
        return []
    tree = STRtree(lines)
    left, right = tree.query(lines, predicate="intersects")
    keep = left < right  # each pair once, never a line with itself
    points: list[Point] = []
    for g in intersection(np.asarray(lines, dtype=object)[left[keep]], np.asarray(lines, dtype=object)[right[keep]]):
        for part in get_parts(g):
            if part.is_empty:
                continue
            points.append(part if isinstance(part, Point) else part.representative_point())  # overlaps: one point
    return points


def fault_bends(geoms, min_deg: float, simplify_m: float) -> list[Point]:
    """Vertices where a fault turns by more than ``min_deg`` degrees, after simplifying it to ``simplify_m`` so
    that digitising wiggles don't count."""
    if min_deg <= 0:
        return []
    points: list[Point] = []
    for line in _lines(geoms):
        coords = np.asarray(line.simplify(simplify_m, preserve_topology=False).coords)
        if len(coords) < 3:
            continue
        d1, d2 = coords[1:-1] - coords[:-2], coords[2:] - coords[1:-1]
        cos = (d1 * d2).sum(axis=1) / np.maximum(np.linalg.norm(d1, axis=1) * np.linalg.norm(d2, axis=1), 1e-12)
        turn = np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))
        points += [Point(*coords[i + 1]) for i in np.flatnonzero(turn > min_deg)]
    return points
