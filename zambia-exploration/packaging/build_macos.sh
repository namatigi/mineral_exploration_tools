#!/usr/bin/env bash
# Build "zamex Desktop.app" and a DMG on macOS. One command, from anywhere:
#
#     packaging/build_macos.sh
#
# Steps: rebuild the Rust extension (maturin, release) and zamex-gcs (cargo, release), both without
# local home-folder paths -> PyInstaller (packaging/zamex_desktop.spec)
# -> ad-hoc code signature -> frozen --selftest must print SELFTEST OK -> compressed DMG.
#
# Outputs (packaging/dist/):
#     zamex Desktop.app
#     zamex-Desktop-<version>-macOS-<arch>.dmg
# Intermediate files go to packaging/build/ (safe to delete).
#
# Environment overrides:
#     PYTHON=/path/to/python   interpreter with PyInstaller + the app's dependencies (default: .venv/bin/python)
#     DMG_FORMAT=UDZO          hdiutil image format (default ULMO = LZMA, needs macOS 10.15+ to open)
#     SKIP_DMG=1               stop after the selftest
#     SELFTEST_TIMEOUT=600     seconds
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
PY="${PYTHON:-$ROOT/.venv/bin/python}"
WORK="$HERE/build"
DIST="$HERE/dist"
APP_NAME="zamex Desktop"
APP="$DIST/$APP_NAME.app"
EXE="$APP/Contents/MacOS/zamex-desktop"
DMG_FORMAT="${DMG_FORMAT:-ULMO}"
SELFTEST_TIMEOUT="${SELFTEST_TIMEOUT:-600}"

T0=$SECONDS
step() { printf '\n==> [%3ds] %s\n' "$((SECONDS - T0))" "$*"; }
die() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
# run a command with a time limit (macOS has no coreutils `timeout`)
with_timeout() { local secs="$1"; shift; perl -e 'alarm shift; exec @ARGV or die "exec: $!"' "$secs" "$@"; }

# A clean, reproducible build environment: no conda/pyenv/PYTHONPATH leaking into PyInstaller's analysis.
unset CONDA_PREFIX CONDA_DEFAULT_ENV CONDA_SHLVL CONDA_PYTHON_EXE PYTHONPATH PYTHONHOME PYTHONSTARTUP \
      GDAL_DATA PROJ_DATA PROJ_LIB VIRTUAL_ENV || true
export PYTHONNOUSERSITE=1
command -v cargo >/dev/null 2>&1 || export PATH="$HOME/.cargo/bin:$PATH"

# ---------------------------------------------------------------------------------------------- checks
step "Checking tools"
[[ "$(uname -s)" == "Darwin" ]] || die "this script builds the macOS app; use build_windows.ps1 on Windows"
[[ -x "$PY" ]] || die "Python not found at $PY (create the venv first, see packaging/README.md)"
command -v cargo >/dev/null 2>&1 || die "cargo not found (install Rust: https://rustup.rs)"
for tool in codesign hdiutil ditto perl; do command -v "$tool" >/dev/null || die "$tool not found"; done
ARCH="$("$PY" -c 'import platform; print(platform.machine())')"
VERSION="$("$PY" -c 'import sys, tomllib; print(tomllib.load(open(sys.argv[1], "rb"))["project"]["version"])' "$ROOT/pyproject.toml")"
PYI_VERSION="$("$PY" -m PyInstaller --version 2>/dev/null)" || die "PyInstaller is not installed in $PY (pip install -e '.[package]')"
"$PY" -c 'import zamex._core, PySide6' 2>/dev/null \
    || die "zamex._core (Rust extension) or PySide6 does not import; run: .venv/bin/maturin develop --release (and install .[package])"
DMG="$DIST/zamex-Desktop-$VERSION-macOS-$ARCH.dmg"
echo "zamex $VERSION | $("$PY" -c 'import sys; print(sys.version.split()[0])') ($ARCH) | PyInstaller $PYI_VERSION | $(cargo --version)"
echo "project: $ROOT"

# ---------------------------------------------------------------------------------------------- Rust parts
# Rust writes the source paths of its dependencies (~/.cargo/registry/...) into release binaries for
# panic messages. Rewrite this machine's home folder to "~" so a published build does not carry it.
export CARGO_ENCODED_RUSTFLAGS="--remap-path-prefix=$HOME=~"

step "Building the Rust extension zamex._core (maturin develop --release)"
MATURIN="$(dirname "$PY")/maturin"
[[ -x "$MATURIN" ]] || die "maturin not found next to $PY (pip install -e '.[dev]')"
command -v uv >/dev/null 2>&1 || export PATH="$HOME/.local/bin:$PATH"
UV_FLAG=(); command -v uv >/dev/null 2>&1 && UV_FLAG=(--uv)
(cd "$ROOT" && VIRTUAL_ENV="$(cd "$(dirname "$PY")/.." && pwd)" "$MATURIN" develop "${UV_FLAG[@]}" --release)
"$PY" -c 'import zamex._core' || die "zamex._core does not import after rebuilding it"

step "Building zamex-gcs (cargo build --release -p zamex-gcs)"
cargo build --release -p zamex-gcs --manifest-path "$ROOT/Cargo.toml"
GCS="$ROOT/target/release/zamex-gcs"
[[ -x "$GCS" ]] || die "cargo did not produce $GCS"
export ZAMEX_GCS_BINARY="$GCS"

# ---------------------------------------------------------------------------------------------- icon
if [[ ! -f "$HERE/icon/zamex.icns" || ! -f "$HERE/icon/zamex.ico" ]]; then
    step "Generating the app icon"
    "$PY" "$HERE/icon/make_icon.py"
fi

# ---------------------------------------------------------------------------------------------- PyInstaller
step "Running PyInstaller (log: packaging/build/pyinstaller.log)"
rm -rf "$WORK" "$APP" "$DIST/zamex-desktop" "$DMG"
mkdir -p "$WORK" "$DIST"
if ! (cd "$ROOT" && "$PY" -m PyInstaller --noconfirm --clean --log-level INFO \
        --distpath "$DIST" --workpath "$WORK" "$HERE/zamex_desktop.spec") >"$WORK/pyinstaller.log" 2>&1; then
    tail -n 40 "$WORK/pyinstaller.log" >&2
    die "PyInstaller failed (full log: $WORK/pyinstaller.log)"
fi
# the spec's own summary lines, and PyInstaller's warnings (a handful, normally harmless; see README)
grep -E "^zamex spec:|WARNING:" "$WORK/pyinstaller.log" | sed -E 's/^[0-9]+ //' | cut -c1-200 || true
[[ -x "$EXE" ]] || die "PyInstaller did not produce $EXE"
rm -rf "$DIST/zamex-desktop"   # the plain onedir copy; everything is inside the .app

GCS_IN_APP="$APP/Contents/Frameworks/bin/zamex-gcs"
[[ -x "$GCS_IN_APP" ]] || die "zamex-gcs missing or not executable in the bundle ($GCS_IN_APP)"
"$GCS_IN_APP" --version

# ---------------------------------------------------------------------------------------------- signing
step "Ad-hoc code signing"
xattr -cr "$APP" 2>/dev/null || true   # Finder info / quarantine attributes break codesign
codesign --force --deep -s - "$APP"
codesign --verify --deep --strict "$APP" || die "code signature does not verify"
echo "signature ok (ad-hoc; not notarized)"

# ---------------------------------------------------------------------------------------------- selftest
step "Running the frozen app's --selftest"
# Hostile, minimal environment: no build venv on PATH, and bogus GDAL/PROJ variables that the app's
# runtime hook must discard. With sandbox-exec (present on macOS, though deprecated) the build venv,
# the source tree, cargo's target/ and the build Python installation are made unreadable, so the test
# proves the app only uses what is bundled.
PY_BASE="$("$PY" -c 'import sys; print(sys.base_prefix)')"
SELFTEST_ENV=(env -i "HOME=$HOME" "PATH=/usr/bin:/bin:/usr/sbin:/sbin" "TMPDIR=${TMPDIR:-/tmp}" "LANG=en_US.UTF-8"
              "GDAL_DATA=/nonexistent/gdal" "PROJ_DATA=/nonexistent/proj" "PROJ_LIB=/nonexistent/proj")
SANDBOX=()
if command -v sandbox-exec >/dev/null 2>&1 && sandbox-exec -p '(version 1)(allow default)' /usr/bin/true 2>/dev/null; then
    PROFILE="(version 1)(allow default)(deny file-read* (subpath \"$ROOT/.venv\") (subpath \"$ROOT/python\") (subpath \"$ROOT/target\") (subpath \"$PY_BASE\"))"
    SANDBOX=(sandbox-exec -p "$PROFILE")
    echo "isolation: build venv, source tree, target/ and $PY_BASE hidden from the app"
else
    echo "isolation: sandbox-exec unavailable, running the selftest without it"
fi
SELFTEST_LOG="$WORK/selftest.log"
set +e
# (${SANDBOX[@]+...}: an empty array is an "unbound variable" under set -u in macOS's bash 3.2)
(cd / && with_timeout "$SELFTEST_TIMEOUT" ${SANDBOX[@]+"${SANDBOX[@]}"} "${SELFTEST_ENV[@]}" "$EXE" --selftest) 2>&1 \
    | tee "$SELFTEST_LOG"
rc=${PIPESTATUS[0]}
set -e
[[ $rc -eq 0 ]] || die "selftest exited with code $rc (log: $SELFTEST_LOG)"
grep -q "^SELFTEST OK" "$SELFTEST_LOG" || die "selftest did not print SELFTEST OK (log: $SELFTEST_LOG)"
grep -qF "zamex-gcs: $APP/Contents/" "$SELFTEST_LOG" || die "selftest did not find the bundled zamex-gcs"

# ---------------------------------------------------------------------------------------------- DMG
if [[ -z "${SKIP_DMG:-}" ]]; then
    step "Creating $(basename "$DMG") ($DMG_FORMAT)"
    STAGE="$WORK/dmg"
    rm -rf "$STAGE" && mkdir -p "$STAGE"
    ditto "$APP" "$STAGE/$APP_NAME.app"
    ln -s /Applications "$STAGE/Applications"
    hdiutil create -quiet -ov -volname "$APP_NAME $VERSION" -srcfolder "$STAGE" -fs HFS+ -format "$DMG_FORMAT" "$DMG"
    rm -rf "$STAGE"
    hdiutil verify -quiet "$DMG" || die "hdiutil verify failed for $DMG"
fi

# ---------------------------------------------------------------------------------------------- summary
step "Done in $((SECONDS - T0)) s"
echo "app: $APP ($(du -sh "$APP" | cut -f1))"
[[ -f "$DMG" ]] && echo "dmg: $DMG ($(du -sh "$DMG" | cut -f1))"
echo "intermediate files: $WORK (safe to delete)"
