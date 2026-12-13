"""Entry point of zamex Desktop.

    zamex-desktop                 open the window
    zamex-desktop --selftest      check the installed scientific stack, print SELFTEST OK
    zamex-desktop --screenshots DIR [--project PATH]
                                  render every page to PNG (headless check)
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import sys
import tempfile
from pathlib import Path

#: Where output goes when the app has no console (the windowed Windows build).
LOG_FILE = Path(tempfile.gettempdir()) / "zamex-desktop.log"


def _ensure_streams() -> None:
    """A windowed app on Windows starts with sys.stdout/stderr = None, and any
    print() would crash. Send output to a log file instead."""
    if sys.stdout is None or sys.stderr is None:
        stream = open(LOG_FILE, "a", encoding="utf-8", buffering=1)  # noqa: SIM115 - lives as long as the app
        sys.stdout = sys.stdout or stream
        sys.stderr = sys.stderr or stream


def main(argv: list[str] | None = None) -> int:
    multiprocessing.freeze_support()  # scikit-learn/joblib workers in the packaged app
    _ensure_streams()
    p = argparse.ArgumentParser(prog="zamex-desktop")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--screenshots", metavar="DIR")
    p.add_argument("--project", metavar="PATH", help="project config (.yaml) to open")
    args, _ = p.parse_known_args(argv)

    if args.selftest:
        os.environ.setdefault("MPLBACKEND", "Agg")
        from zamex.app.selftest import run

        return run()
    if args.screenshots:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtWidgets import QApplication

    from zamex.app.window import MainWindow

    app = QApplication(sys.argv[:1])
    app.setApplicationName("zamex Desktop")
    app.setOrganizationName("zamex")
    win = MainWindow(project=args.project)
    if args.screenshots:
        return win.save_screenshots(args.screenshots)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
