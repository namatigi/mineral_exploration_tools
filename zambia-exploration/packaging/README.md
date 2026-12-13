# Packaging zamex Desktop

This folder builds zamex Desktop as a standalone application that needs no Python,
Rust, GDAL or terminal on the user's machine:

| Platform | What users get | Built by | Status |
|---|---|---|---|
| macOS (Intel) | `zamex Desktop.app` in a DMG | `build_macos.sh` | built and tested (macOS 15.8, x86_64) |
| Windows (x64) | a `zamex-desktop` folder in a zip | `build_windows.ps1` | **untested**: written to mirror the macOS build, never run |

Everything is bundled: Python 3.12, PySide6/Qt, numpy/scipy/pandas, geopandas,
shapely, pyogrio, rasterio and pyproj with their own GDAL and PROJ data, scikit-learn,
matplotlib, openpyxl, the Rust extension `zamex._core`, the project templates, certifi's
CA bundle, and the drone ground-control program `zamex-gcs`.

## Files

| File | Purpose |
|---|---|
| `zamex_desktop.spec` | PyInstaller spec (both platforms): onedir build, `.app` bundle on macOS |
| `launch.py` | entry script; calls `zamex.app.main.main()` |
| `rthooks/pyi_rth_zamex_env.py` | runtime hook: ignores GDAL_DATA/PROJ_DATA/PROJ_LIB from the user's shell, points SSL/curl at certifi |
| `build_macos.sh` | macOS build: cargo, PyInstaller, ad-hoc signing, selftest, DMG |
| `build_windows.ps1` | Windows build: cargo, PyInstaller, selftest, zip (untested) |
| `icon/make_icon.py` | draws the icon (original artwork, Pillow) and writes `zamex.png`, `zamex.ico`, `zamex.icns` |

## Build on macOS

Prerequisites: the project venv set up as in the main README (Python 3.12 from
python.org or uv, `pip install -e ".[package,dev]"`, Rust extension built with
`maturin develop --release`), Rust/cargo, and the Xcode command-line tools
(`codesign`, `hdiutil`, `iconutil`).

One command, from anywhere:

```bash
packaging/build_macos.sh
```

It

1. rebuilds the Rust extension (`maturin develop --release`) and builds `target/release/zamex-gcs`
   (`cargo build --release -p zamex-gcs`), both with `--remap-path-prefix=$HOME=~`, so the published
   binaries don't contain your home-folder path (Rust keeps dependency source paths for panic messages);
2. runs PyInstaller with `zamex_desktop.spec` into `packaging/build` (intermediate) and `packaging/dist`;
3. ad-hoc signs the app (`codesign --force --deep -s -`) and verifies the signature;
4. runs the frozen app's `--selftest` and stops unless it prints `SELFTEST OK` and finds the bundled
   `zamex-gcs`. The test runs with an empty environment, bogus `GDAL_DATA`/`PROJ_DATA`, and (through
   `sandbox-exec`) with the build venv, the source tree, `target/` and the build Python made unreadable,
   so it proves the app uses only what is inside it;
5. makes `packaging/dist/zamex-Desktop-<version>-macOS-x86_64.dmg` (LZMA-compressed, with an
   Applications link for drag-and-drop install). The version comes from `pyproject.toml`.

Options (environment variables): `PYTHON=…` (another interpreter), `DMG_FORMAT=UDZO` (zlib DMG instead of
LZMA), `SKIP_DMG=1`, `SELFTEST_TIMEOUT=…`. A full log is in `packaging/build/pyinstaller.log`;
`packaging/build` can be deleted after a build.

The app is built for the architecture of the Python that runs PyInstaller: an Intel Mac gives an x86_64
app, which also runs on Apple Silicon under Rosetta 2. For a native Apple Silicon app, run the same
script on an Apple Silicon Mac (the DMG name follows the architecture).

Measured on the Intel Mac it was developed on (macOS 15.8, x86_64): `zamex Desktop.app` **382 MB**,
DMG **115 MB** (LZMA; zlib/UDZO is larger but faster to make). A full build takes about **7 minutes**:
~3 min PyInstaller, ~0.5 min selftest, ~3 min DMG compression (cargo is a no-op when nothing changed).
The largest parts are the two GDAL builds (pyogrio ~75 MB and rasterio ~70 MB including data), Qt/PySide6
(~55 MB), scipy (~35 MB) and the Python runtime with all pure-Python modules (~20 MB).
The app needs **macOS 15.0** or later (see "How the bundle is laid out").

## Build on Windows (untested)

Prerequisites, in PowerShell from the project root: Python 3.12 (python.org), Rust with the MSVC
toolchain (Visual Studio Build Tools), then

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[package,dev]"
.venv\Scripts\maturin develop --release
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
```

The script builds `zamex-gcs.exe`, runs PyInstaller with the same spec, runs `--selftest` (with a
minimal PATH and bogus GDAL/PROJ variables) and zips `packaging\dist\zamex-desktop` to
`packaging\dist\zamex-Desktop-<version>-Windows-x86_64.zip`.

On Windows the folder holds two programs sharing one `_internal` folder: `zamex-desktop.exe` (the app,
no console window) and `zamex-desktop-console.exe` (the same app with a console, so `--selftest` and
error messages are visible).

This script has **not been run**. Things most likely to need attention on the first real run:
DLL collection from the delvewheel `*.libs` folders of rasterio/pyogrio (handled in the spec, unverified),
very long paths under `_internal\PySide6` if the project lives deep in a folder tree (enable long paths
or build from a short path such as `C:\src\zamex`), and Windows PowerShell 5.1 vs PowerShell 7 quirks.

### Windows installer (Inno Setup)

The zip is enough to run the app (unzip anywhere, start `zamex-desktop.exe`). For a proper installer
with a Start-menu entry, install Inno Setup 6 and compile a script along these lines:

```ini
[Setup]
AppName=zamex Desktop
AppVersion=0.1.0
DefaultDirName={autopf}\zamex Desktop
DefaultGroupName=zamex Desktop
OutputBaseFilename=zamex-Desktop-0.1.0-Windows-x86_64-setup
SetupIconFile=icon\zamex.ico
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2
SolidCompression=yes

[Files]
Source: "dist\zamex-desktop\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\zamex Desktop"; Filename: "{app}\zamex-desktop.exe"
```

## Installing (what to tell users)

**macOS.** Open the DMG and drag *zamex Desktop* onto *Applications*. The app is only ad-hoc signed,
not signed with an Apple Developer ID or notarized, so Gatekeeper blocks the first launch of a
downloaded copy:

- macOS 14 and earlier: right-click (Control-click) the app → **Open** → **Open**. Only needed once.
- macOS 15 (Sequoia) and later: double-click the app, close the warning, then open
  **System Settings → Privacy & Security**, scroll down and click **Open Anyway** next to the message
  about zamex Desktop, and confirm.
- Or, in Terminal: `xattr -dr com.apple.quarantine "/Applications/zamex Desktop.app"`.

The proper fix is to sign with a Developer ID Application certificate (hardened runtime) and notarize:
`codesign --deep --force --options runtime --timestamp -s "Developer ID Application: …"`, then
`xcrun notarytool submit … --wait` and `xcrun stapler staple` on the app and the DMG. That needs a paid
Apple Developer account; nothing else in the build changes.

**Windows.** Unzip anywhere (for example `C:\Program Files\zamex Desktop` or your user folder) and start
`zamex-desktop.exe`. The exe is not code-signed, so SmartScreen shows "Windows protected your PC":
click **More info → Run anyway**. Signing with an Authenticode certificate (`signtool sign`) removes this.

**Checking an installation.** Run the selftest (about 10–20 s):

```bash
"/Applications/zamex Desktop.app/Contents/MacOS/zamex-desktop" --selftest      # macOS
zamex-desktop-console.exe --selftest                                           # Windows
```

## How the bundle is laid out

- macOS: PyInstaller 6 puts code in `Contents/Frameworks` (this is `sys._MEIPASS`), data in
  `Contents/Resources`, and cross-links them with symlinks. `zamex-gcs` is at
  `Contents/Frameworks/bin/zamex-gcs`, which is where `zamex.app.resources.gcs_binary()` looks.
- Windows: `sys._MEIPASS` is `zamex-desktop\_internal`; `zamex-gcs.exe` is at `_internal\bin\`.
- GDAL/PROJ data: rasterio, pyogrio and pyproj each keep their own copy (`rasterio/gdal_data`,
  `rasterio/proj_data`, `pyogrio/gdal_data`, `pyogrio/proj_data`, `pyproj/proj_dir/share/proj`) next to
  their own GDAL/PROJ libraries, which are different builds. The runtime hook removes inherited
  `GDAL_DATA`/`PROJ_DATA`/`PROJ_LIB` so each library finds its own copy; set `ZAMEX_KEEP_GEO_ENV=1` to keep them.
- Same-named libraries (macOS): the rasterio, pyproj and Pillow wheels each carry private copies of
  libraries with identical file names but different builds (`libproj.25.9.8.1.dylib`, `libtiff.6.dylib`,
  `libjpeg`, `liblzma`, `libzstd`, `libwebp`, `libpng16`, `libopenjp2`, `libsharpyuv`). PyInstaller links
  them all through one top-level name, so rasterio's GDAL ended up with pyproj's PROJ and failed to load
  (`Symbol not found: _internal_geod_init`). The spec's `isolate_delocated_libraries()` step re-points
  each package at its own copies (`@loader_path`, as in the original wheels) and re-signs what it changed.
  Windows wheels (delvewheel) give such DLLs unique names, so the step is macOS-only.
- matplotlib backends bundled: Agg, QtAgg, PDF and SVG.
- `LSMinimumSystemVersion` is the highest `macosx_X_Y` wheel tag among the bundled packages (currently
  15.0, from rasterio and pyproj). The libraries' own build metadata is not used because some PySide6 6.12
  libraries claim macOS 26 yet run on macOS 15.

## Known limitations

- The macOS app is not notarized (see above); the Windows build is untested and unsigned.
- x86_64 only from this machine; Apple Silicon Macs run it through Rosetta 2. A universal2 build would need
  universal2 wheels for every package and is not attempted.
- Minimum macOS 15.0, inherited from the rasterio and pyproj wheels (`macosx_15_0`); older pinned wheels
  would lower it.
- The first start after installing takes longer (matplotlib builds its font cache in `~/.matplotlib`).
- macOS asks once for permission to access Documents (where projects live), and for Desktop, Downloads or
  USB drives when data is added from there. The purpose strings for these prompts are in the spec's
  `info_plist`; without them macOS refuses access silently and the app cannot open its projects.
- For notarization, PyInstaller warns that scikit-learn's bundled `libomp.dylib` has no SDK version
  ("will likely cause issues with code-signing and hardened runtime"); check this first if notarization
  fails. Ad-hoc signing is unaffected.
- The build bundles whatever `python/zamex` contains at build time (including the current `app/window.py`)
  and the Rust extension already built in the venv; rebuild it (`maturin develop --release`) after changing
  `crates/`. The script does not do this because it would modify files outside `packaging/`.
- Code that starts Python subprocesses with `sys.executable -m …` will not work in the frozen app (there
  `sys.executable` is the app itself); run work in threads or `multiprocessing` (which is supported) instead.
- Optional extras (Earth Engine, XGBoost, PostGIS) are excluded from the bundle.
