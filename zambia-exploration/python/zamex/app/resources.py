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
