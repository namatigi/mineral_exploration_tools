"""Where bundled things live, both in a source checkout and in the packaged app."""

from __future__ import annotations

import os
import shutil
import sys
from importlib import resources
from pathlib import Path

APP_NAME = "zamex Desktop"


def frozen() -> bool:
    """True inside the PyInstaller-built app."""
    return bool(getattr(sys, "frozen", False))


def template(name: str) -> Path:
    """A project template shipped in the zamex package (demo.yaml, project.yaml)."""
    return Path(str(resources.files("zamex") / "templates" / name))


def gcs_binary() -> Path | None:
    """The zamex-gcs drone ground-control binary, if available."""
    exe = "zamex-gcs.exe" if os.name == "nt" else "zamex-gcs"
    candidates = []
    if frozen():
        candidates.append(Path(getattr(sys, "_MEIPASS", "")) / "bin" / exe)
    repo = Path(__file__).resolve().parents[3]  # python/zamex/app → project root
    candidates += [repo / "target" / "release" / exe, repo / "target" / "debug" / exe]
    found = shutil.which("zamex-gcs")
    if found:
        candidates.append(Path(found))
    return next((c for c in candidates if c.exists()), None)


def default_projects_dir() -> Path:
    return Path.home() / "Documents" / "zamex projects"


def can_see(path: Path) -> bool:
    """Path.exists() that answers False, instead of raising, for a folder the app may not look into
    (macOS privacy protection of Documents/Desktop/Downloads, an unplugged or offline drive)."""
    try:
        return Path(path).exists()
    except OSError:
        return False


def access_hint() -> str:
    """What to tell the user when a folder can't be read."""
    if sys.platform == "darwin":
        return ("If macOS asked whether zamex Desktop may access this folder and it was refused, allow it in "
                "System Settings → Privacy & Security → Files and Folders → zamex Desktop, then try again.")
    return "Check that the folder exists and that you have permission to read and write it."
