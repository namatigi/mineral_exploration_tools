<#
.SYNOPSIS
    Build zamex Desktop for Windows: a self-contained folder plus a zip.

.DESCRIPTION
    UNTESTED: written alongside the macOS build (packaging/build_macos.sh), which is the
    one that has actually been run. The steps mirror it one for one; expect to fix small
    details on the first real Windows run.

    Steps: cargo build --release -p zamex-gcs -> PyInstaller (packaging/zamex_desktop.spec)
    -> run the frozen app's --selftest (must print SELFTEST OK) -> zip.

    Outputs (packaging\dist\):
        zamex-desktop\                            the app folder
            zamex-desktop.exe                     the app (windowed)
            zamex-desktop-console.exe             same app with a console (--selftest, diagnostics)
            _internal\                            Python, Qt, GDAL/PROJ, ... (sys._MEIPASS)
        zamex-Desktop-<version>-Windows-<arch>.zip

    Prerequisites (from the project root, in PowerShell):
        py -3.12 -m venv .venv
        .venv\Scripts\python -m pip install -e ".[package,dev]"   # PySide6, PyInstaller, maturin
        .venv\Scripts\maturin develop --release                   # builds zamex._core (.pyd)
        Rust (https://rustup.rs) with the MSVC toolchain, i.e. Visual Studio Build Tools.

.PARAMETER Python
    Interpreter with PyInstaller and the app's dependencies (default: .venv\Scripts\python.exe).

.PARAMETER SkipZip
    Stop after the selftest.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
#>
[CmdletBinding()]
param(
    [string]$Python = "",
    [switch]$SkipZip
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version 3.0
$Stopwatch = [System.Diagnostics.Stopwatch]::StartNew()

$Here = $PSScriptRoot
$Root = (Resolve-Path (Join-Path $Here "..")).Path
if (-not $Python) { $Python = Join-Path $Root ".venv\Scripts\python.exe" }
$Work = Join-Path $Here "build"
$Dist = Join-Path $Here "dist"
$AppDir = Join-Path $Dist "zamex-desktop"
$GuiExe = Join-Path $AppDir "zamex-desktop.exe"
$ConsoleExe = Join-Path $AppDir "zamex-desktop-console.exe"

function Step([string]$Message) {
    Write-Host ("`n==> [{0,4:N0}s] {1}" -f $Stopwatch.Elapsed.TotalSeconds, $Message) -ForegroundColor Cyan
}

# Run a native program; stderr is merged into the output as plain text (Windows PowerShell 5.1 would
# otherwise turn every stderr line into an error record and, with ErrorActionPreference=Stop, abort).
# Output goes to the console, or only to -LogFile when given. Throws on a non-zero exit code.
function Invoke-Native {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$ArgumentList = @(),
        [string]$LogFile = "",
        [switch]$Tee
    )
    $saved = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        if ($LogFile -and $Tee) {
            & $FilePath @ArgumentList 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $LogFile
        } elseif ($LogFile) {
            & $FilePath @ArgumentList 2>&1 | ForEach-Object { "$_" } | Out-File -FilePath $LogFile -Encoding utf8
        } else {
            & $FilePath @ArgumentList 2>&1 | ForEach-Object { "$_" }
        }
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $saved
    }
    if ($code -ne 0) {
        if ($LogFile -and -not $Tee -and (Test-Path $LogFile)) { Get-Content $LogFile -Tail 40 | Write-Host }
        throw "$([System.IO.Path]::GetFileName($FilePath)) $($ArgumentList -join ' ') failed with exit code $code"
    }
}

# A clean, reproducible build environment: no conda/PYTHONPATH/GDAL settings leaking into the analysis.
foreach ($var in "CONDA_PREFIX", "CONDA_DEFAULT_ENV", "CONDA_SHLVL", "CONDA_PYTHON_EXE", "PYTHONPATH", "PYTHONHOME",
                 "PYTHONSTARTUP", "GDAL_DATA", "PROJ_DATA", "PROJ_LIB", "VIRTUAL_ENV") {
    Remove-Item "Env:$var" -ErrorAction SilentlyContinue
}
$env:PYTHONNOUSERSITE = "1"
if (-not (Get-Command cargo -ErrorAction SilentlyContinue)) {
    $env:PATH = (Join-Path $env:USERPROFILE ".cargo\bin") + ";" + $env:PATH
}

# ------------------------------------------------------------------------------------------------- checks
Step "Checking tools"
if (-not (Test-Path $Python)) { throw "Python not found at $Python (create the venv first, see packaging\README.md)" }
if (-not (Get-Command cargo -ErrorAction SilentlyContinue)) { throw "cargo not found (install Rust: https://rustup.rs)" }
$Version = (& $Python -c "import sys, tomllib; print(tomllib.load(open(sys.argv[1], 'rb'))['project']['version'])" `
            (Join-Path $Root "pyproject.toml")).Trim()
if ($LASTEXITCODE -ne 0 -or -not $Version) { throw "could not read the version from pyproject.toml" }
$Machine = (& $Python -c "import platform; print(platform.machine())").Trim()
$Arch = @{ "AMD64" = "x86_64"; "ARM64" = "arm64" }[$Machine]
if (-not $Arch) { $Arch = $Machine }
Invoke-Native $Python @("-m", "PyInstaller", "--version")
Invoke-Native $Python @("-c", "import zamex._core, PySide6")  # Rust extension built (maturin develop --release)?
$Zip = Join-Path $Dist "zamex-Desktop-$Version-Windows-$Arch.zip"
Write-Host "zamex $Version ($Arch), project: $Root"

# ------------------------------------------------------------------------------------------------- zamex-gcs
Step "Building zamex-gcs (cargo build --release -p zamex-gcs)"
Invoke-Native cargo @("build", "--release", "-p", "zamex-gcs", "--manifest-path", (Join-Path $Root "Cargo.toml"))
$Gcs = Join-Path $Root "target\release\zamex-gcs.exe"
if (-not (Test-Path $Gcs)) { throw "cargo did not produce $Gcs" }
$env:ZAMEX_GCS_BINARY = $Gcs

# ------------------------------------------------------------------------------------------------- icon
if (-not (Test-Path (Join-Path $Here "icon\zamex.ico"))) {
    Step "Generating the app icon"
    Invoke-Native $Python @((Join-Path $Here "icon\make_icon.py"))
}

# ------------------------------------------------------------------------------------------------- PyInstaller
Step "Running PyInstaller (log: packaging\build\pyinstaller.log)"
foreach ($p in $Work, $AppDir, $Zip) { if (Test-Path $p) { Remove-Item $p -Recurse -Force } }
New-Item -ItemType Directory -Force -Path $Work, $Dist | Out-Null
Push-Location $Root
try {
    Invoke-Native $Python @("-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "INFO",
                            "--distpath", $Dist, "--workpath", $Work, (Join-Path $Here "zamex_desktop.spec")) `
                  -LogFile (Join-Path $Work "pyinstaller.log")
} finally {
    Pop-Location
}
foreach ($exe in $GuiExe, $ConsoleExe) { if (-not (Test-Path $exe)) { throw "PyInstaller did not produce $exe" } }
$GcsInApp = Join-Path $AppDir "_internal\bin\zamex-gcs.exe"
if (-not (Test-Path $GcsInApp)) { throw "zamex-gcs.exe missing from the bundle ($GcsInApp)" }
Invoke-Native $GcsInApp @("--version")

# ------------------------------------------------------------------------------------------------- selftest
Step "Running the frozen app's --selftest (console twin of zamex-desktop.exe)"
# Minimal PATH (no venv, no OSGeo4W/conda DLLs) and bogus GDAL/PROJ variables that the app's runtime hook
# must discard, so the test shows the app only relies on what is bundled.
$SavedEnv = @{}
$TestEnv = @{
    "PATH"      = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\Wbem"
    "GDAL_DATA" = "C:\nonexistent\gdal"
    "PROJ_DATA" = "C:\nonexistent\proj"
    "PROJ_LIB"  = "C:\nonexistent\proj"
}
foreach ($k in $TestEnv.Keys) { $SavedEnv[$k] = [Environment]::GetEnvironmentVariable($k); Set-Item "Env:$k" $TestEnv[$k] }
$SelftestLog = Join-Path $Work "selftest.log"
try {
    Push-Location $env:TEMP
    Invoke-Native $ConsoleExe @("--selftest") -LogFile $SelftestLog -Tee
} finally {
    Pop-Location
    foreach ($k in $SavedEnv.Keys) {
        if ($null -eq $SavedEnv[$k]) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue } else { Set-Item "Env:$k" $SavedEnv[$k] }
    }
}
if (-not (Select-String -Path $SelftestLog -Pattern "^SELFTEST OK" -Quiet)) { throw "selftest did not print SELFTEST OK (log: $SelftestLog)" }
if (-not (Select-String -Path $SelftestLog -Pattern "zamex-gcs: .*\\_internal\\bin\\zamex-gcs\.exe" -Quiet)) {
    throw "selftest did not find the bundled zamex-gcs.exe (log: $SelftestLog)"
}

# ------------------------------------------------------------------------------------------------- zip
if (-not $SkipZip) {
    Step "Creating $([System.IO.Path]::GetFileName($Zip))"
    Compress-Archive -Path $AppDir -DestinationPath $Zip -CompressionLevel Optimal -Force
}

# ------------------------------------------------------------------------------------------------- summary
Step ("Done in {0:N0} s" -f $Stopwatch.Elapsed.TotalSeconds)
$size = (Get-ChildItem $AppDir -Recurse -File | Measure-Object -Property Length -Sum).Sum / 1MB
Write-Host ("app: {0} ({1:N0} MB)" -f $AppDir, $size)
if (Test-Path $Zip) { Write-Host ("zip: {0} ({1:N0} MB)" -f $Zip, ((Get-Item $Zip).Length / 1MB)) }
Write-Host "installer: optional, see 'Windows installer (Inno Setup)' in packaging\README.md"
Write-Host "intermediate files: $Work (safe to delete)"
