"""Projects for zamex Desktop: create, open, and add data without editing YAML.

A project is a folder::

    <project>/config/project.yaml   the configuration (same format as the CLI)
    <project>/data/raw/...          the user's input files, copied in
    <project>/data/...              everything zamex produces
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import yaml

from zamex.app.resources import template

CONFIG_NAME = "project.yaml"

#: Data types a user can add: label → (layer kind, data/raw subfolder, default layer name, extra settings)
DATA_KINDS: dict[str, tuple[str, str, str | None, dict]] = {
    "Magnetics grid (total magnetic intensity)": ("raster", "geophysics", "mag_tmi", {"derivatives": ["hgm", "tilt"]}),
    "Radiometrics grid: potassium": ("raster", "geophysics", "k_pct", {}),
    "Radiometrics grid: thorium": ("raster", "geophysics", "th_ppm", {}),
    "Radiometrics grid: uranium": ("raster", "geophysics", "u_ppm", {}),
    "Gravity grid (Bouguer)": ("raster", "geophysics", "gravity_bouguer", {}),
    "Satellite index grid (e.g. clay, iron oxide)": ("raster", "satellite", None, {}),
    "Other grid (raster)": ("raster", "other", None, {}),
    "Geological map (polygons)": ("lithology", "geology", None, {}),
    "Faults (lines)": ("faults", "geology", None, {}),
    "Mineral occurrences (points or CSV)": ("occurrences", "occurrences", None, {}),
}
SHAPEFILE_PARTS = (".shp", ".shx", ".dbf", ".prj", ".cpg", ".qix", ".sbn", ".sbx")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "project"


def read_config(cfg_path: Path) -> dict:
    return yaml.safe_load(Path(cfg_path).read_text()) or {}


def write_config(cfg_path: Path, raw: dict) -> None:
    from zamex.config import Config

    Config.from_dict(raw, source=Path(cfg_path).resolve())  # refuse to save an invalid configuration
    text = "# zamex project configuration (saved by zamex Desktop; also used by the `zamex` command line)\n"
    Path(cfg_path).write_text(text + yaml.safe_dump(raw, sort_keys=False, allow_unicode=True))


def project_root(cfg_path: Path) -> Path:
    raw = read_config(cfg_path)
    return (Path(cfg_path).parent / raw.get("root", "..")).resolve()


def create_demo_project(folder: Path) -> Path:
    """A synthetic Copperbelt-style project: `Run the demo` fills it with data."""
    cfg = Path(folder) / "config" / CONFIG_NAME
    cfg.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(template("demo.yaml"), cfg)
    return cfg


def create_project(folder: Path, name: str, bbox: tuple[float, float, float, float], crs: str = "EPSG:32735",
                   resolution_m: float = 100.0, commodity: str = "Cu") -> Path:
    """A new, empty project for real data (layers are added with ``add_data_file``)."""
    folder = Path(folder)
    cfg = folder / "config" / CONFIG_NAME
    if cfg.exists():
        raise FileExistsError(f"{cfg} already exists; open it instead")
    raw = read_config(template("project.yaml"))
    raw["root"] = ".."
    raw["project"] = {"name": slug(name), "description": name}
    raw["area"] = {"crs": crs, "bbox_wgs84": [float(v) for v in bbox], "resolution_m": float(resolution_m)}
    raw["layers"] = {"rasters": []}
    raw.setdefault("model", {})["commodity"] = commodity
    for sub in ("geology", "geophysics", "occurrences", "satellite", "other"):
        (folder / "data" / "raw" / sub).mkdir(parents=True, exist_ok=True)
    cfg.parent.mkdir(parents=True, exist_ok=True)
    write_config(cfg, raw)
    return cfg


def columns_of(path: Path, layer: str | None = None) -> list[str]:
    """Attribute columns of a vector file or CSV (to let the user pick)."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        import pandas as pd

        return list(pd.read_csv(path, nrows=0).columns)
    if path.suffix.lower() == ".xyz":  # Geosoft line data: its channels
        from zamex.geosoft import read_xyz

        return [c for c in read_xyz(path).columns if c != "line"]
    import pyogrio

    return list(pyogrio.read_info(path, layer=layer)["fields"])


def layers_of(path: Path) -> list[str]:
    path = Path(path)
    if path.suffix.lower() in (".gpkg", ".gdb"):
        import pyogrio

        return [str(n) for n in pyogrio.list_layers(path)[:, 0]]
    return []


def add_data_file(cfg_path: Path, src: Path, kind_label: str, name: str | None = None, layer: str | None = None,
                  field: str | None = None, lon_col: str | None = None, lat_col: str | None = None,
                  crs: str | None = None, x_col: str | None = None, y_col: str | None = None) -> str:
    """Copy a data file into the project and register it in the configuration.
    Returns the layer name used.

    Geosoft grids (.grd/.gxf) are used as they are, with their .grd.xml projection file; ``crs``
    supplies the projection when they have none (geosoft.CRSNeeded is raised to ask for it).
    Geosoft XYZ line data is gridded to a GeoTIFF: ``field`` is the channel, ``x_col``/``y_col``
    the coordinates (guessed when not given) and ``crs`` their projection."""
    from zamex import geosoft

    kind, sub, default_name, extra = DATA_KINDS[kind_label]
    cfg_path, src = Path(cfg_path), Path(src)
    suffix = src.suffix.lower()
    crs = geosoft.check_crs(crs) if crs else None
    if suffix == ".gdb":
        raise ValueError(f"{src.name} is a Geosoft database, a closed format. Add the XYZ export of the same data "
                         "instead (contractors usually deliver it too; Oasis montaj: Database → Export → XYZ).")
    if kind == "raster" and suffix in geosoft.LINE_SUFFIXES:
        return _add_line_data(cfg_path, src, sub, slug(name or default_name or f"{field}_{src.stem}"), extra,
                              field, crs, x_col, y_col)
    if kind == "raster" and (geosoft.is_geosoft_grid(src) or suffix == ".gxf"):
        if not geosoft.read_grid(src, crs).crs:  # check it reads, and that its projection is known
            raise geosoft.CRSNeeded(src, geosoft.crs_from_metadata(src)[1])
        if crs:
            extra = {**extra, "crs": crs}
    raw = read_config(cfg_path)
    root = (cfg_path.parent / raw.get("root", "..")).resolve()
    dest_dir = root / "data" / "raw" / sub
    dest_dir.mkdir(parents=True, exist_ok=True)
    parts = [src.with_suffix(s) for s in SHAPEFILE_PARTS if src.with_suffix(s).exists()] \
        if src.suffix.lower() == ".shp" else [src]
    if suffix == ".grd":  # Oasis montaj keeps the projection in <grid>.grd.xml
        parts += [p for p in src.parent.glob("*") if p.name.lower() in (src.name.lower() + ".xml", src.name.lower() + ".gi")]
    for part in parts:
        if part.resolve() != (dest_dir / part.name).resolve():
            shutil.copy2(part, dest_dir / part.name)
    rel = (dest_dir / src.name).relative_to(root).as_posix()

    layers = raw.setdefault("layers", {})
    source = f"added in zamex Desktop from {src.name}"
    if kind == "raster":
        layer_name = slug(name or default_name or src.stem)
        rasters = [r for r in layers.get("rasters", []) if r.get("name") != layer_name]
        rasters.append({"name": layer_name, "path": rel, **extra, "source": source})
        layers["rasters"] = rasters
    elif kind == "lithology":
        if not field:
            raise ValueError("choose the column holding the map-unit name")
        layer_name = "lithology"
        layers["lithology"] = {k: v for k, v in {"path": rel, "layer": layer, "field": field, "source": source}.items() if v}
    elif kind == "faults":
        layer_name = "faults"
        layers["faults"] = {k: v for k, v in {"path": rel, "layer": layer, "source": source}.items() if v}
    else:  # occurrences
        layer_name = "occurrences"
        spec = {"path": rel, "layer": layer, "field": field, "source": source}
        if src.suffix.lower() == ".csv":
            if not (lon_col and lat_col):
                raise ValueError("choose the longitude and latitude columns")
            spec.update({"lon_col": lon_col, "lat_col": lat_col, "crs": "EPSG:4326"})
        layers["occurrences"] = {k: v for k, v in spec.items() if v}
    write_config(cfg_path, raw)
    return layer_name


def register_rasters(cfg_path: Path, paths, source: str, licence: str = "") -> list[str]:
    """Add grids that are already inside the project (written by zamex, e.g. the Sentinel-2 indices)
    to the model's input layers, without copying them. A layer with the same name is replaced.
    Returns the layer names."""
    cfg_path = Path(cfg_path)
    raw = read_config(cfg_path)
    root = (cfg_path.parent / raw.get("root", "..")).resolve()
    layers = raw.get("layers") or {}
    rasters = list(layers.get("rasters") or [])
    names = []
    for path in paths:
        path = Path(path).resolve()
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            raise ValueError(f"{path} is not inside the project folder {root}") from None
        name = slug(path.stem)
        rasters = [r for r in rasters if r.get("name") != name]
        spec = {"name": name, "path": rel, "source": source, "licence": licence}
        rasters.append({k: v for k, v in spec.items() if v})
        names.append(name)
    layers["rasters"] = rasters
    raw["layers"] = layers
    write_config(cfg_path, raw)
    return names


def _add_line_data(cfg_path: Path, src: Path, sub: str, layer_name: str, extra: dict, channel: str | None,
                   crs: str | None, x_col: str | None, y_col: str | None) -> str:
    """Grid one channel of Geosoft XYZ line data into the project and add the grid as a raster layer."""
    import numpy as np

    from zamex import geosoft
    from zamex.config import Config
    from zamex.drone import quicklook
    from zamex.rasters import write_raster

    cfg = Config.load(cfg_path)
    df = geosoft.read_xyz(src)
    channels = [c for c in df.columns if c != "line"]
    gx, gy = geosoft.guess_xy(channels)
    x_col, y_col = x_col or gx, y_col or gy
    if not (x_col and y_col):
        raise ValueError(f"choose the coordinate channels; {src.name} has {channels}")
    if not channel:
        raise ValueError(f"choose the channel to grid; {src.name} has {channels}")
    if crs is None:
        xs, ys = (df[c].to_numpy(dtype=float, na_value=np.nan) for c in (x_col, y_col))
        if not geosoft.looks_geographic(xs, ys):
            raise geosoft.CRSNeeded(src)
        crs = "EPSG:4326"
    grid, arr, info = geosoft.grid_lines(df, x_col, y_col, channel, crs, target_crs=cfg.crs)
    root = cfg.root
    dest_dir = root / "data" / "raw" / sub
    dest_dir.mkdir(parents=True, exist_ok=True)
    if src.resolve() != (dest_dir / src.name).resolve():
        shutil.copy2(src, dest_dir / src.name)  # keep the original line data with the project
    out = write_raster(dest_dir / f"{layer_name}.tif", grid, arr, [channel])
    quicklook(out.with_suffix(".png"), grid, arr, info["x"], info["y"], f"{layer_name} ({channel})")
    print(f"{src.name}: {info['readings']:,} readings on {info['lines']} lines → {grid.height} x {grid.width} cells "
          f"at {info['cell_m']:g} m (search radius {info['radius_m']:g} m) → {out.name}")

    raw = read_config(cfg_path)
    layers = raw.setdefault("layers", {})
    rasters = [r for r in layers.get("rasters", []) if r.get("name") != layer_name]
    rasters.append({"name": layer_name, "path": out.relative_to(root).as_posix(), **extra,
                    "source": f"gridded in zamex Desktop from {src.name} (channel {channel}, {info['cell_m']:g} m IDW)"})
    layers["rasters"] = rasters
    write_config(cfg_path, raw)
    return layer_name


def display_name(cfg_path) -> str:
    """A project's name as the user wrote it, else its folder's name."""
    try:
        return (read_config(cfg_path).get("project") or {}).get("description") or project_root(cfg_path).name
    except Exception:  # noqa: BLE001
        return Path(cfg_path).parents[1].name


def display_names(cfg_paths) -> list[str]:
    """Names for a list of projects; two with the same name are told apart by as much of the path to their
    folders as it takes (``Solwezi pilot (shots6/work)``)."""
    names = [display_name(p) for p in cfg_paths]
    parents = [project_root(p).parent.parts for p in cfg_paths]
    out = []
    for name, parts in zip(names, parents):
        same = [q for m, q in zip(names, parents) if m == name]
        if len(same) == 1:
            out.append(name)
            continue
        depth = 1
        while depth < 4 and len({q[-depth:] for q in same}) < len(same):
            depth += 1
        out.append(f"{name} ({'/'.join(parts[-depth:])})")
    return out


def layer_rows(cfg_path: Path) -> list[dict]:
    """The configured layers with whether their file exists (for the Project page)."""
    raw = read_config(cfg_path)
    root = (Path(cfg_path).parent / raw.get("root", "..")).resolve()
    layers = raw.get("layers", {}) or {}
    rows = []
    for r in layers.get("rasters", []) or []:
        rows.append({"type": "grid", "name": r.get("name", ""), "file": r.get("path", "")})
    for key, label in (("lithology", "geological map"), ("faults", "faults"), ("occurrences", "occurrences")):
        if layers.get(key):
            rows.append({"type": label, "name": key, "file": layers[key].get("path", "")})
    for row in rows:
        row["status"] = "found" if (root / row["file"]).exists() else "missing"
    return rows
