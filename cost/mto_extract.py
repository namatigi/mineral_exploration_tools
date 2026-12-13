# -*- coding: utf-8 -*-
"""
Material take-off (MTO) from the 3D model for the capital cost estimate.

Run with FreeCAD's command-line interpreter from the project folder:
    /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd cost/mto_extract.py
Writes cost/mto.json: quantities per model area group and per named item.

Conversions (documented in the estimate workbook):
  concrete m3   = solid volume of "concrete foundations & plinths", slabs and bund walls
  steel t       = solid volume of "structural steel" x 7.85 t/m3 (members are modelled as real I-sections)
  grating m2    = volume of "grating & decks" / 0.05 m (decks are modelled 50 mm thick)
  handrail m    = volume of "handrails & ladders" / 0.0048 m3 per metre (solid rails + posts per metre run)
  pipe m        = per cylindrical segment of "L-..." line objects: length = volume / (pi r^2), DN = 2r
"""
import os
import json
import math

import FreeCAD as App

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.path.join(os.getcwd(), "cost")
ROOT = os.path.dirname(HERE)
doc = App.openDocument(os.path.join(ROOT, "CIP_Au_Cu_Plant.FCStd"))

out = {"groups": {}, "items": {}}


def g(gname):
    return out["groups"].setdefault(gname, {"label": "", "concrete_m3": 0.0, "steel_t": 0.0, "grating_m2": 0.0, "handrail_m": 0.0,
                                            "pipe_m": {}, "objects": 0})


def pipe_runs(shape):
    runs = []
    for sd in shape.Solids:
        r = None
        for f in sd.Faces:
            if f.Surface.TypeId == "Part::GeomCylinder":
                r = f.Surface.Radius
                break
        if r is None or r <= 0:
            continue
        L = sd.Volume / (math.pi * r * r)
        runs.append((2.0 * r, L))
    return runs


def dn_band(d_mm):
    for lim, name in ((65, "DN50"), (130, "DN100"), (220, "DN150-200"), (320, "DN250-300"), (10000, "DN350+")):
        if d_mm <= lim:
            return name


for grp in doc.Objects:
    if grp.TypeId != "App::DocumentObjectGroup" or grp.Name in ("GLAB", "GDOC"):
        continue
    q = g(grp.Name)
    q["label"] = grp.Label
    for o in grp.Group:
        if o.TypeId != "Part::Feature" or o.Shape.isNull():
            continue
        q["objects"] += 1
        lab = o.Label
        vol = o.Shape.Volume / 1e9      # m3
        if "concrete foundations" in lab or lab.startswith("Slab"):
            q["concrete_m3"] += vol
        elif "structural steel" in lab:
            q["steel_t"] += vol * 7.85
        elif "grating & decks" in lab:
            q["grating_m2"] += vol / 0.05
        elif "handrails & ladders" in lab:
            q["handrail_m"] += vol / 0.0048
        if lab.startswith("L-") or "pipeline" in lab or "ring main" in lab.lower() or "branches" in lab:
            for d_mm, L in pipe_runs(o.Shape):
                band = dn_band(d_mm)         # FreeCAD radius is in mm, so 2r is the bore in mm
                q["pipe_m"][band] = q["pipe_m"].get(band, 0.0) + L / 1000.0
        # named items used by the infrastructure sheet
        bb = o.Shape.BoundBox
        rec = {"group": grp.Name, "volume_m3": round(vol, 2), "plan_area_m2": round(bb.XLength * bb.YLength / 1e6, 1),
               "x_m": round(bb.XLength / 1000.0, 1), "y_m": round(bb.YLength / 1000.0, 1), "z_m": round(bb.ZLength / 1000.0, 1),
               "surface_m2": round(o.Shape.Area / 1e6, 1)}
        if any(k in lab for k in ("- walls", "embankment", "HDPE liner", "Runway", "runway", "Taxiway", "Apron", "Roads", "road",
                                  "Slab", "Car park", "car park", "laydown", "pond", "Return water", "Haul", "MSE", "ROM pad",
                                  "Deposited tailings", "Crest road", "yard gravel", "fence", "Fence", "sports court", "pool")):
            # sum solids' plan areas for multi-box compounds (roads)
            if o.Shape.Solids and len(o.Shape.Solids) > 1:
                rec["plan_area_m2"] = round(sum(s.BoundBox.XLength * s.BoundBox.YLength for s in o.Shape.Solids) / 1e6, 1)
            out["items"][lab] = rec

for q in out["groups"].values():
    for k in ("concrete_m3", "steel_t", "grating_m2", "handrail_m"):
        q[k] = round(q[k], 1)
    q["pipe_m"] = {k: round(v, 1) for k, v in sorted(q["pipe_m"].items())}

with open(os.path.join(HERE, "mto.json"), "w") as f:
    json.dump(out, f, indent=1, sort_keys=True)
