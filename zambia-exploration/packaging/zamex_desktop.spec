# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for zamex Desktop: a onedir build, wrapped as a .app on macOS.

Normally run by packaging/build_macos.sh or packaging/build_windows.ps1. By hand,
from the project root (the zamex-gcs binary must already be built):

    .venv/bin/python -m PyInstaller --noconfirm --clean \
        --distpath packaging/dist --workpath packaging/build packaging/zamex_desktop.spec

Outputs
    macOS:   packaging/dist/zamex Desktop.app   (plus the plain onedir folder
             packaging/dist/zamex-desktop, which build_macos.sh deletes)
    Windows: packaging/dist/zamex-desktop/      zamex-desktop.exe (windowed) and
             zamex-desktop-console.exe (same app with a console: --selftest output)

Environment overrides
    ZAMEX_GCS_BINARY   path of the zamex-gcs executable to bundle
                       (default: target/release/zamex-gcs[.exe])
"""

import importlib.metadata
import os
import re
import subprocess
import tomllib
from collections import defaultdict
from pathlib import Path

from PyInstaller.compat import is_darwin, is_win
from PyInstaller.utils.hooks import collect_data_files, collect_delvewheel_libs_directory, collect_submodules

HERE = Path(SPECPATH).resolve()  # noqa: F821 - SPECPATH is provided by PyInstaller
ROOT = HERE.parent
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]

APP_NAME = "zamex Desktop"
EXE_NAME = "zamex-desktop"
BUNDLE_ID = "org.zamex.desktop"
ICON_ICNS = HERE / "icon" / "zamex.icns"
ICON_ICO = HERE / "icon" / "zamex.ico"

# --- the drone ground-control binary -> <_MEIPASS>/bin/zamex-gcs[.exe] ---------------------------
gcs_name = "zamex-gcs.exe" if is_win else "zamex-gcs"
gcs = Path(os.environ.get("ZAMEX_GCS_BINARY") or ROOT / "target" / "release" / gcs_name)
if not gcs.is_file():
    raise SystemExit(f"zamex-gcs not found at {gcs}; build it first: cargo build --release -p zamex-gcs")
binaries = [(str(gcs), "bin")]  # BINARY entries land in Contents/Frameworks/bin on macOS (= sys._MEIPASS/bin)

# --- data files ----------------------------------------------------------------------------------
datas = []
# project templates, read through importlib.resources.files("zamex") / "templates"
datas += collect_data_files("zamex", includes=["templates/**/*"])
# GDAL and PROJ data shipped inside the rasterio and pyogrio wheels; each library looks for its own copy
# next to its modules (<pkg>/gdal_data, <pkg>/proj_data). pyproj's proj_dir is collected by its contrib hook,
# matplotlib's mpl-data and certifi's cacert.pem by theirs.
for pkg in ("rasterio", "pyogrio"):
    datas += collect_data_files(pkg, includes=["gdal_data/**/*", "proj_data/**/*"])
# Windows wheels keep their DLLs in <pkg>.libs (delvewheel); no-op elsewhere. (pyproj/shapely/scipy hooks
# already do this for their packages.)
for pkg in ("rasterio", "pyogrio"):
    datas, binaries = collect_delvewheel_libs_directory(pkg, datas=datas, binaries=binaries)

# --- modules PyInstaller cannot see statically ---------------------------------------------------
hiddenimports = []
# zamex: everything, so pages/modules loaded lazily (importlib) by the GUI are always present
hiddenimports += collect_submodules("zamex")
# Cython extensions import each other at C level, invisible to the import scanner
hiddenimports += collect_submodules("rasterio", filter=lambda n: not n.startswith("rasterio.rio"))
hiddenimports += collect_submodules("pyogrio", filter=lambda n: ".tests" not in n)
hiddenimports += collect_submodules("pyproj")

# --- things we never need in the app (size) ------------------------------------------------------
excludes = [
    # GUI toolkits / bindings other than PySide6
    "tkinter", "_tkinter", "turtle", "turtledemo", "idlelib",
    "PyQt5", "PyQt6", "PySide2", "wx", "gi",
    # interactive / notebook / docs tooling
    "IPython", "ipykernel", "ipywidgets", "jupyter", "jupyter_client", "jupyter_core", "notebook", "nbformat",
    "sphinx", "docutils", "pydoc_data",
    # test and build tooling. (Not "distutils": the pyproj contrib hook hidden-imports distutils.util, and
    # excluding distutils then crashes PyInstaller's distutils alias hook; with setuptools excluded that
    # hidden import just resolves to nothing. pyproj 3.x does not use distutils at runtime.)
    "pytest", "_pytest", "pluggy", "iniconfig", "maturin", "pyxform", "lark", "setuptools", "pkg_resources",
    "lib2to3",
    # optional zamex extras that are not part of the desktop app
    "ee", "xgboost", "sqlalchemy", "geoalchemy2", "psycopg2",
    # heavy optional dependencies of the scientific stack
    "torch", "tensorflow", "dask", "distributed", "numba", "llvmlite", "pyarrow", "sympy", "cupy",
    "matplotlib.tests", "numpy.tests", "pandas.tests", "scipy.tests", "sklearn.tests", "shapely.tests",
    "pyproj.tests", "pyogrio.tests", "geopandas.tests",
]

a = Analysis(  # noqa: F821
    [str(HERE / "launch.py")],
    pathex=[str(ROOT / "python")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    # Agg for files and headless runs, QtAgg for plots embedded in the window, pdf/svg for "save figure as"
    hooksconfig={"matplotlib": {"backends": ["Agg", "QtAgg", "pdf", "svg"]}},
    runtime_hooks=[str(HERE / "rthooks" / "pyi_rth_zamex_env.py")],
    excludes=excludes,
    noarchive=False,
    optimize=0,  # keep docstrings/asserts: the selftest relies on assert
)
pyz = PYZ(a.pure)  # noqa: F821

exe_common = dict(
    exclude_binaries=True,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX breaks Qt and macOS code signatures
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,  # the architecture of the Python running PyInstaller (x86_64 or arm64)
    codesign_identity=None,  # ad-hoc; build_macos.sh re-signs the finished .app
    entitlements_file=None,
    icon=str(ICON_ICO if is_win else ICON_ICNS),
)
exes = [EXE(pyz, a.scripts, [], name=EXE_NAME, console=False, **exe_common)]  # noqa: F821
if is_win:
    # A windowed .exe has no stdout; this console twin shares everything else and shows --selftest output.
    exes.append(EXE(pyz, a.scripts, [], name=f"{EXE_NAME}-console", console=True, **exe_common))  # noqa: F821

coll = COLLECT(*exes, a.binaries, a.datas, strip=False, upx=False, upx_exclude=[], name=EXE_NAME)  # noqa: F821


def macos_min_version(toc, fallback="11.0"):
    """Oldest macOS the app supports: the highest macosx_X_Y wheel tag among the distributions whose binaries
    were collected (what pip itself would require). The binaries' own LC_BUILD_VERSION is not usable: some
    PySide6 6.12 libraries claim minos 26.0 yet run fine on macOS 15."""
    collected = {os.path.realpath(src) for _dest, src, _typecode in toc}
    best, who = (0, 0), None
    for dist in importlib.metadata.distributions():
        tags = re.findall(r"macosx_(\d+)_(\d+)_", dist.read_text("WHEEL") or "")
        if not tags or not any(os.path.realpath(dist.locate_file(f)) in collected for f in dist.files or []):
            continue
        version = max((int(x), int(y)) for x, y in tags)
        if version > best:
            best, who = version, dist.metadata["Name"]
    return (f"{best[0]}.{best[1]}", who) if who else (fallback, "default")


def isolate_delocated_libraries(top):
    """Make each package use its *own* copies of libraries it shares a file name with another package.

    macOS wheels made with delocate keep private copies of their libraries in <pkg>/.dylibs and link them as
    @loader_path/<name>. rasterio, pyproj and Pillow ship different builds under the same names (libproj,
    libtiff, libjpeg, liblzma, libzstd, libwebp, ...). PyInstaller rewrites every such reference to
    @rpath/<name>, which resolves through a single top-level symlink, so e.g. rasterio's GDAL ends up linked
    to pyproj's PROJ ("Symbol not found: _internal_geod_init"). Here the references to colliding names are
    pointed back at the package's own copy with @loader_path (as in the wheel), the copies get unique
    install names, and every changed file is re-signed (ad-hoc). Returns the number of files changed.
    """
    from macholib.MachO import MachO  # a PyInstaller dependency on macOS

    top = Path(top)
    copies = defaultdict(list)  # library file name -> real files in <pkg>/.dylibs dirs
    for dirpath, _dirnames, filenames in os.walk(top):  # does not follow symlinked dirs
        if Path(dirpath).name in (".dylibs", "__dot__dylibs"):  # .app bundles rename .dylibs (dot dirs)
            for name in filenames:
                p = Path(dirpath, name)
                if not p.is_symlink():
                    copies[name].append(p)
    shared = {name for name, paths in copies.items() if len(paths) > 1}
    libdirs = sorted({p.parent for name in shared for p in copies[name]})
    changed = 0
    for libdir in libdirs:
        own = {name: libdir / name for name in shared if (libdir / name).is_file()}
        for dirpath, _dirnames, filenames in os.walk(libdir.parent):  # the package owning this .dylibs dir
            for fname in filenames:
                f = Path(dirpath, fname)
                if f.is_symlink() or not fname.endswith((".so", ".dylib")):
                    continue
                try:
                    deps = {dep for h in MachO(str(f)).headers for _i, _c, dep in h.walkRelocatables()}
                except Exception:  # noqa: BLE001 - not a Mach-O file
                    continue
                args = []
                for dep in sorted(deps):
                    name = dep[len("@rpath/"):] if dep.startswith("@rpath/") else None
                    if name in own:
                        args += ["-change", dep, "@loader_path/" + os.path.relpath(own[name], f.parent)]
                if f.parent == libdir and fname in shared:
                    args += ["-id", "@rpath/" + f.relative_to(top).as_posix()]
                if args:
                    subprocess.run(["install_name_tool", *args, str(f)], check=True, capture_output=True)
                    subprocess.run(["codesign", "--force", "-s", "-", str(f)], check=True, capture_output=True)
                    changed += 1
    return changed


if is_darwin:
    n = isolate_delocated_libraries(Path(coll.name) / "_internal")
    print(f"zamex spec: re-linked {n} binaries in {coll.name} to their own package's libraries")

    min_macos, min_macos_from = macos_min_version(a.binaries)
    print(f"zamex spec: LSMinimumSystemVersion = {min_macos} (wheel tag of {min_macos_from})")
    app = BUNDLE(  # noqa: F821
        coll,
        name=f"{APP_NAME}.app",
        icon=str(ICON_ICNS),
        bundle_identifier=BUNDLE_ID,
        version=VERSION,
        info_plist={
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "LSMinimumSystemVersion": min_macos,
            "LSApplicationCategoryType": "public.app-category.productivity",
            "NSHighResolutionCapable": True,
            "NSRequiresAquaSystemAppearance": False,  # follow the system dark/light mode
            "NSHumanReadableCopyright": "zamex project",
            # macOS privacy (TCC): without these purpose strings a double-clicked app is silently refused
            # access to these folders (PermissionError, no prompt). Projects live in ~/Documents/zamex projects,
            # and GDAL opens sidecar files (.dbf/.shx/.prj) next to whatever file the user picks.
            "NSDocumentsFolderUsageDescription": "zamex Desktop keeps your projects in Documents/zamex projects.",
            "NSDesktopFolderUsageDescription": "zamex Desktop reads the data files you add from the Desktop.",
            "NSDownloadsFolderUsageDescription": "zamex Desktop reads the data files you add from Downloads.",
            "NSRemovableVolumesUsageDescription": "zamex Desktop reads and writes field data on USB drives and phones.",
            "NSNetworkVolumesUsageDescription": "zamex Desktop reads and writes project data on network drives.",
        },
    )
    n = isolate_delocated_libraries(Path(app.name) / "Contents" / "Frameworks")
    print(f"zamex spec: re-linked {n} binaries in {app.name} to their own package's libraries")
    # the changes above invalidate the bundle's signature: re-seal it (ad-hoc; build_macos.sh signs again)
    subprocess.run(["codesign", "--force", "--deep", "-s", "-", app.name], check=True, capture_output=True)
