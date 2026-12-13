"""Open a QGIS project headlessly and report what QGIS actually loaded.

Run with QGIS's own Python (not the project venv), for example on macOS:

    /Applications/QGIS-final-4_4_0.app/Contents/MacOS/bin/python3 \\
        tools/qgis_check_project.py data/field/plan/qfield/zamex_field.qgs --out report_dir

Writes ``report.json`` (layers, per-field widgets/defaults/constraints, form
tabs, expression parse errors, value-relation entries), ``map.png`` (vector
layers only; the online basemap is skipped) and ``form.png`` (the attribute
form for one sample) to the output folder. Exit code 1 if anything is wrong.
Works with QGIS 3 (PyQt5) and QGIS 4 (PyQt6).
"""

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from qgis.core import (  # noqa: E402
    Qgis,
    QgsApplication,
    QgsFeature,
    QgsVectorLayerUtils,
    QgsExpression,
    QgsFieldConstraints,
    QgsMapRendererParallelJob,
    QgsMapSettings,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
)

try:  # Qt6 / Qt5
    from qgis.PyQt.QtCore import QSize
    from qgis.PyQt.QtGui import QColor
except ImportError:  # pragma: no cover
    raise


def enum_name(v):
    return getattr(v, "name", None) or str(v)


def constraint_strength(constraints):
    origin = getattr(QgsFieldConstraints, "Constraint", QgsFieldConstraints)
    expr_flag = getattr(origin, "ConstraintExpression", None)
    try:
        return enum_name(constraints.constraintStrength(expr_flag))
    except Exception as e:  # noqa: BLE001
        return f"? ({e})"


def main(project_path: str, out_dir: str) -> int:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    app = QgsApplication([], True)
    app.initQgis()
    problems = []
    try:
        from qgis.gui import QgsGui

        QgsGui.editorWidgetRegistry().initEditors()
        gui = True
    except Exception as e:  # noqa: BLE001
        gui = False
        problems.append(f"GUI editors unavailable: {e}")

    project = QgsProject.instance()
    ok = project.read(project_path)
    report = {"qgis_version": Qgis.version(), "read_ok": bool(ok),
              "project_error": project.error(), "layers": []}
    if not ok:
        problems.append(f"project did not load: {project.error()}")

    samples = None
    for layer in project.mapLayers().values():
        info = {"name": layer.name(), "valid": layer.isValid(), "provider": layer.providerType(),
                "crs": layer.crs().authid(), "source": layer.source()}
        if not layer.isValid() and layer.providerType() != "wms":
            problems.append(f"layer invalid: {layer.name()}")
        if isinstance(layer, QgsVectorLayer) and layer.isValid():
            info["features"] = layer.featureCount()
            fields = {}
            for i, field in enumerate(layer.fields()):
                setup = layer.editorWidgetSetup(i)
                default = layer.defaultValueDefinition(i)
                cons = field.constraints()
                entry = {
                    "widget": setup.type(),
                    "config": {k: (v if isinstance(v, (str, int, float, bool)) else str(v))
                               for k, v in (setup.config() or {}).items()},
                    "alias": layer.attributeAlias(i),
                    "default": default.expression(),
                    "default_on_update": default.applyOnUpdate(),
                    "constraint": cons.constraintExpression(),
                    "constraint_strength": constraint_strength(cons) if cons.constraintExpression() else "",
                    "read_only": layer.editFormConfig().readOnly(i),
                }
                for label, expr in (("default", entry["default"]), ("constraint", entry["constraint"])):
                    if expr:
                        e = QgsExpression(expr)
                        if e.hasParserError():
                            problems.append(f"{layer.name()}.{field.name()} {label} does not parse: {e.parserErrorString()}")
                if setup.type() == "ValueRelation":
                    try:
                        from qgis.core import QgsValueRelationFieldFormatter

                        cache = QgsValueRelationFieldFormatter.createCache(setup.config())
                        entry["value_relation_entries"] = len(cache)
                        if not cache:
                            problems.append(f"{field.name()}: value relation resolves to no entries")
                    except Exception as e:  # noqa: BLE001
                        entry["value_relation_entries"] = f"? ({e})"
                fields[field.name()] = entry
            info["fields"] = fields
            efc = layer.editFormConfig()
            info["form_layout"] = enum_name(efc.layout())
            info["tabs"] = [t.name() for t in efc.tabs()]
            renderer = layer.renderer()
            info["renderer"] = renderer.type() if renderer else None
            if renderer is not None and renderer.type() == "categorizedSymbol":
                info["categories"] = [(c.value(), c.label(), c.symbol().color().name()) for c in renderer.categories()]
            if layer.name() == "Soil samples":
                samples = layer
            if layer.labelsEnabled() and layer.labeling() is not None:
                info["labels_field"] = layer.labeling().settings().fieldName
        report["layers"].append(info)

    if samples is not None:
        report["behaviour"] = behaviour_checks(samples, problems)

    # Map image (vector layers only, so no network is needed).
    # Local layers only (vector + local rasters), so no network is needed.
    vectors = [lyr for lyr in project.layerTreeRoot().checkedLayers()
               if lyr.isValid() and lyr.providerType() != "wms"
               and (not isinstance(lyr, QgsVectorLayer) or lyr.isSpatial())]
    if vectors:
        ms = QgsMapSettings()
        ms.setLayers(vectors)
        ms.setDestinationCrs(project.crs())
        ext = QgsRectangle()
        for lyr in [v for v in vectors if v.name() in ("Soil samples", "Targets")] or vectors:
            from qgis.core import QgsCoordinateTransform

            ct = QgsCoordinateTransform(lyr.crs(), project.crs(), project)
            ext.combineExtentWith(ct.transformBoundingBox(lyr.extent()))
        ext.scale(1.05)
        ms.setExtent(ext)
        ms.setOutputSize(QSize(1400, 1000))
        ms.setBackgroundColor(QColor(255, 255, 255))
        render(ms, out / "map.png")
        report["map"] = str(out / "map.png")
        # Close-up of the first target, at the scale a crew works at.
        targets = next((lyr for lyr in vectors if lyr.name() == "Targets"), None)
        if targets is not None and targets.featureCount():
            from qgis.core import QgsCoordinateTransform

            box = next(targets.getFeatures()).geometry().boundingBox()
            box = QgsCoordinateTransform(targets.crs(), project.crs(), project).transformBoundingBox(box)
            box.scale(1.3)
            ms.setExtent(box)
            render(ms, out / "map_target.png")
            report["map_target"] = str(out / "map_target.png")

    # Attribute form for one sample, Soil tab.
    if gui and samples is not None:
        try:
            from qgis.gui import QgsAttributeEditorContext, QgsAttributeForm
            from qgis.PyQt.QtWidgets import QTabWidget

            feat = next(samples.getFeatures())
            form = QgsAttributeForm(samples, feat, QgsAttributeEditorContext())
            form.resize(640, 820)
            tabs = form.findChildren(QTabWidget)
            report["form_tabs_rendered"] = [tabs[0].tabText(i) for i in range(tabs[0].count())] if tabs else []
            if tabs:
                tabs[0].setCurrentIndex(1)
            form.show()
            app.processEvents()
            form.grab().save(str(out / "form.png"))
            report["form"] = str(out / "form.png")
        except Exception as e:  # noqa: BLE001
            problems.append(f"could not render the form: {e}")

    report["problems"] = problems
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps({"qgis": report["qgis_version"], "read_ok": report["read_ok"], "problems": problems,
                      "behaviour": report.get("behaviour"),
                      "layers": [(lay["name"], lay["valid"], lay.get("features")) for lay in report["layers"]]},
                     indent=2), flush=True)
    # PyQGIS can crash while tearing down widgets in a headless run; all output
    # is written, so leave without the teardown.
    os._exit(1 if problems or not ok else 0)


def render(ms, path):
    job = QgsMapRendererParallelJob(ms)
    job.start()
    job.waitForFinished()
    job.renderedImage().save(str(path))


def behaviour_checks(layer, problems):
    """Exercise the project's defaults and rules on a real feature (in memory only)."""
    hard = getattr(getattr(QgsFieldConstraints, "ConstraintStrength", QgsFieldConstraints), "ConstraintStrengthHard")
    idx = layer.fields().indexOf
    f = QgsFeature(next(layer.getFeatures()))
    results = {}

    def valid(field):
        ok, errors = QgsVectorLayerUtils.validateAttribute(layer, f, idx(field), hard)
        return bool(ok)

    def expect(name, got, want):
        results[name] = got
        if got != want:
            problems.append(f"behaviour '{name}': got {got!r}, expected {want!r}")

    f["status"] = "planned"
    f["horizon"] = None
    expect("planned site, horizon empty -> passes rules", valid("horizon"), True)
    f["status"] = "collected"
    expect("collected site, horizon empty -> passes rules", valid("horizon"), False)
    f["horizon"] = "B"
    expect("collected site, horizon B -> passes rules", valid("horizon"), True)
    f["depth_cm"] = 500
    expect("collected site, depth 500 cm -> passes rules", valid("depth_cm"), False)
    f["contamination"] = "{none,road}"
    expect("contamination none + road -> passes rules", valid("contamination"), False)
    f["contamination"] = "{road,village}"
    expect("contamination road + village -> passes rules", valid("contamination"), True)
    f["collected_at"] = None
    stamp = layer.defaultValue(idx("collected_at"), f)
    expect("collected_at filled on collection", bool(stamp), True)
    f["sample_type"] = None
    expect("sample_type defaults to soil", layer.defaultValue(idx("sample_type"), f), "soil")
    f["status"] = "planned"
    f["collected_at"] = None
    expect("collected_at stays empty while planned", bool(layer.defaultValue(idx("collected_at"), f)), False)
    # gps_* defaults use QField's @position_* variables; desktop QGIS has no position, so they stay empty.
    results["gps_lat default without a GNSS fix"] = str(layer.defaultValue(idx("gps_lat"), f))
    return results


if __name__ == "__main__":
    args = sys.argv[1:]
    out_dir = args[args.index("--out") + 1] if "--out" in args else "qgis_check"
    sys.exit(main(args[0], out_dir))
