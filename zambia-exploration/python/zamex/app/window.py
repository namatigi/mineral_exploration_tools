"""The main window: sidebar of steps, the current page, and a live log."""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QFontDatabase, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from zamex.app import project as proj
from zamex.app import theme
from zamex.app.pages import (
    DroneDataPage,
    DronePage,
    FieldPage,
    GeochemPage,
    ProjectPage,
    ProspectivityPage,
    StartPage,
)
from zamex.app.resources import APP_NAME, access_hint, can_see, default_projects_dir, gcs_binary
from zamex.app.status import project_status
from zamex.app.widgets import Job, open_path

PAGES = [("Start", StartPage), ("Project & data", ProjectPage), ("Prospectivity", ProspectivityPage),
         ("Drone survey", DronePage), ("Drone data", DroneDataPage), ("Field sampling", FieldPage),
         ("Geochemistry", GeochemPage)]


GROUPS = [("Desk study", ("Start", "Project & data", "Prospectivity")), ("Drone", ("Drone survey", "Drone data")),
          ("Field & lab", ("Field sampling", "Geochemistry"))]


class Sidebar(QFrame):
    """The steps in groups, each with its status: ✓ when done, or the number of problems to look at."""

    currentRowChanged = Signal(int)  # noqa: N815  (the QListWidget signal the window used before)

    def __init__(self, names: list[str]):
        super().__init__()
        self.setObjectName("sidebar")
        self.setFixedWidth(212)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(2)
        self.group = QButtonGroup(self)
        self.items: dict[str, tuple[QPushButton, QLabel, QLabel]] = {}
        index = {n: i for i, n in enumerate(names)}
        for title, members in GROUPS:
            g = QLabel(title.upper())
            g.setObjectName("navGroup")
            lay.addWidget(g)
            for name in members:
                b = QPushButton()
                b.setObjectName("navItem")
                b.setCheckable(True)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                row = QHBoxLayout(b)
                row.setContentsMargins(12, 0, 10, 0)
                label, badge = QLabel(name), QLabel()
                for w in (label, badge):
                    w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                badge.setFixedHeight(18)
                badge.setMinimumWidth(18)
                badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
                row.addWidget(label)
                row.addStretch(1)
                row.addWidget(badge)
                self.group.addButton(b, index[name])
                lay.addWidget(b)
                self.items[name] = (b, label, badge)
        lay.addStretch(1)
        foot = QFrame()
        foot.setObjectName("sidebarFoot")
        fl = QVBoxLayout(foot)
        fl.setContentsMargins(14, 10, 12, 12)
        self.tools = QLabel()
        self.tools.setWordWrap(True)
        self.tools.setTextFormat(Qt.TextFormat.RichText)
        self.tools.setStyleSheet("font-size: 11px;")
        fl.addWidget(self.tools)
        lay.addWidget(foot)
        self._row = -1
        self.group.idClicked.connect(self.setCurrentRow)
        self._style_labels()

    def _style_labels(self):
        for b, label, _ in self.items.values():
            weight = 600 if b.isChecked() else 400
            label.setStyleSheet(f"background: transparent; font-size: 13px; font-weight: {weight};")

    def setCurrentRow(self, row: int) -> None:  # noqa: N802
        self.group.button(row).setChecked(True)
        self._style_labels()
        if row != self._row:
            self._row = row
            self.currentRowChanged.emit(row)

    def currentRow(self) -> int:  # noqa: N802
        return self._row

    def set_status(self, name: str, state: str, count: int = 0) -> None:
        badge = self.items[name][2]
        if state == "done":
            badge.setText("✓")
            badge.setStyleSheet(f"background: transparent; color: {theme.OK}; font-weight: 700;")
        elif state == "attention":
            badge.setText(str(count))
            badge.setStyleSheet(f"background: {theme.WARN_FILL}; color: #ffffff; border-radius: 8px; padding: 0 6px; "
                                "font-size: 11px; font-weight: 700;")
        else:
            badge.setText("")
            badge.setStyleSheet("background: transparent;")


class MainWindow(QMainWindow):
    def __init__(self, project=None):
        super().__init__()
        theme.apply(QApplication.instance())
        self.setWindowTitle(APP_NAME)
        self.resize(1320, 860)
        self.settings = QSettings()
        self.cfg_path: Path | None = None
        self._job: Job | None = None
        self._buttons: list[tuple[QPushButton, bool]] = []
        self.step_status: dict = {}

        central = QWidget()
        central.setObjectName("central")
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._project_bar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.nav = Sidebar([n for n, _ in PAGES])
        self.stack = QStackedWidget()
        self.pages = {}
        for name, cls in PAGES:
            page = cls(self)
            self.pages[name] = page
            self.stack.addWidget(page)
        self.nav.currentRowChanged.connect(self._show_row)
        body.addWidget(self.nav)
        body.addWidget(self.stack, 1)
        outer.addLayout(body, 1)
        self.setCentralWidget(central)

        self.console = QPlainTextEdit()
        self.console.setObjectName("console")
        self.console.setReadOnly(True)
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        mono.setPixelSize(12)
        self.console.setFont(mono)
        self.console.setMaximumBlockCount(5000)
        dock = QDockWidget("Activity log", self)
        dock.setWidget(self.console)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable)
        dock.setTitleBarWidget(self._log_bar())
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
        self.resizeDocks([dock], [130], Qt.Orientation.Vertical)

        self.busy = QProgressBar()
        self.busy.setRange(0, 0)
        self.busy.setMaximumWidth(150)
        self.busy.setTextVisible(False)
        self.busy.hide()
        self.cancel_button = QPushButton("Cancel")  # not tracked: it is the one thing to press while a task runs
        self.cancel_button.setToolTip("Stop the running task at its next step")
        self.cancel_button.setStyleSheet("padding: 1px 10px;")
        self.cancel_button.clicked.connect(self.cancel_job)
        self.cancel_button.hide()
        self._ticker = QTimer(self)
        self._ticker.setInterval(1000)
        self._ticker.timeout.connect(self._show_running)
        self._running: tuple[str, str, float] | None = None  # label, where it is, started (monotonic)
        self.status = QLabel("Ready")
        self.last_run = QLabel()
        self.last_run.setObjectName("muted")
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(self.status, 1)
        self.statusBar().addPermanentWidget(self.last_run)
        self.statusBar().addPermanentWidget(self.busy)
        self.statusBar().addPermanentWidget(self.cancel_button)

        start = Path(project) if project else self._last_project()
        if start and can_see(start):
            self.set_project(start)
        else:
            self._update_project_label()
            self.refresh_all()
        self.nav.setCurrentRow(0)

    def _project_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("projectBar")
        hl = QHBoxLayout(bar)
        hl.setContentsMargins(16, 8, 12, 8)
        hl.setSpacing(8)
        title = QLabel("Project:")
        title.setStyleSheet("font-size: 14px; font-weight: 700;")
        hl.addWidget(title)
        hl.addWidget(self._switcher())
        self.project_path = QLabel()
        self.project_path.setObjectName("muted")
        self.project_path.setMinimumWidth(0)  # shrinks (cut off) rather than widening the window
        self.project_path.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        hl.addWidget(self.project_path, 1)
        self.chips = [QLabel() for _ in range(3)]
        for i, chip in enumerate(self.chips):
            chip.setObjectName("chipAccent" if i == 0 else "chip")
            hl.addWidget(chip)
        hl.addSpacing(6)
        hl.addWidget(self.button("Configuration…", lambda: self.pages["Project & data"].edit_config()))
        hl.addWidget(self.button("Open project folder", lambda: open_path(self.project_root())))
        return bar

    def _switcher(self) -> QToolButton:
        """The project name in the bar opens a menu: recent projects (the open one ticked), Open, New, the demo.
        Like the buttons, it is locked while a task runs."""
        self.open_action = QAction("Open project…", self)
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)
        self.open_action.triggered.connect(self.open_project)
        self.new_action = QAction("New project…", self)
        self.new_action.setShortcut(QKeySequence.StandardKey.New)
        self.new_action.triggered.connect(self.new_project)
        for action in (self.open_action, self.new_action):
            self.addAction(action)  # the shortcuts work anywhere in the window
            self.track(action, needs_project=False)
        self.switcher = QToolButton()
        self.switcher.setObjectName("switcher")
        self.switcher.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.switcher.setToolTip("Switch to another project, or open or create one")
        self.switcher_menu = QMenu(self.switcher)
        self.switcher_menu.setToolTipsVisible(True)
        self.switcher_menu.aboutToShow.connect(self._fill_switcher)
        self.switcher.setMenu(self.switcher_menu)
        return self.track(self.switcher, needs_project=False)

    def _fill_switcher(self) -> None:
        m = self.switcher_menu
        m.clear()
        recent = self.recent_projects()
        if recent:
            m.addSection("Recent projects")
        for p, name in zip(recent, proj.display_names(recent)):
            action = m.addAction(name)
            action.setCheckable(True)
            action.setChecked(self.cfg_path is not None and p.resolve() == self.cfg_path)
            action.setToolTip(str(proj.project_root(p)))
            action.triggered.connect(lambda _=False, p=p: self.switch_to(p))
        m.addSeparator()
        m.addAction(self.open_action)
        m.addAction(self.new_action)
        m.addAction("Run the demo (synthetic data)", lambda: self.pages["Start"].run_demo())

    def switch_to(self, cfg_path) -> None:
        if self.cfg_path is None or Path(cfg_path).resolve() != self.cfg_path:
            self.set_project(Path(cfg_path))

    def _log_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("dockBar")
        hl = QHBoxLayout(bar)
        hl.setContentsMargins(12, 2, 8, 2)
        title = QLabel("Activity log")
        title.setStyleSheet("font-weight: 600;")
        hl.addWidget(title)
        hl.addStretch(1)
        for text, slot in (("Save log…", self._save_log), ("Clear", self.console.clear)):
            b = QPushButton(text)
            b.setFlat(True)
            b.clicked.connect(slot)
            hl.addWidget(b)
        return bar

    def _save_log(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save the activity log",
                                              str(self.project_root() / "activity_log.txt"), "Text (*.txt)")
        if path:
            Path(path).write_text(self.console.toPlainText(), encoding="utf-8")

    # ---- project -----------------------------------------------------------------------------
    def config(self):
        if self.cfg_path is None:
            return None
        from zamex.config import Config

        try:
            return Config.load(self.cfg_path)
        except Exception as e:  # noqa: BLE001
            self.log(f"Configuration problem: {e}\n")
            return None

    def project_root(self) -> Path:
        return proj.project_root(self.cfg_path) if self.cfg_path else default_projects_dir()

    def set_project(self, cfg_path: Path) -> bool:
        cfg_path = Path(cfg_path)
        try:
            if cfg_path.is_dir():
                cfg_path = cfg_path / "config" / proj.CONFIG_NAME
            cfg_path.read_bytes()  # readable, not just present: macOS can hide a folder's contents from the app
        except FileNotFoundError:
            QMessageBox.warning(self, "Open project", f"No project configuration at {cfg_path}")
            return False
        except OSError as e:
            QMessageBox.warning(self, "Open project", f"zamex Desktop can't read {cfg_path}:\n\n{e}\n\n{access_hint()}")
            return False
        self.cfg_path = cfg_path.resolve()
        recent = [str(self.cfg_path)] + [p for p in self.recent_projects(as_str=True) if p != str(self.cfg_path)]
        self.settings.setValue("recent", recent[:8])
        self._update_project_label()
        self.refresh_all()
        return True

    def recent_projects(self, as_str=False):
        items = self.settings.value("recent", []) or []
        items = [items] if isinstance(items, str) else list(items)
        items = [p for p in items if can_see(Path(p))]
        return items if as_str else [Path(p) for p in items]

    def _last_project(self):
        recent = self.recent_projects()
        return recent[0] if recent else None

    def _update_project_label(self):
        cfg = self.config() if self.cfg_path else None
        if cfg is not None:
            name = proj.display_name(self.cfg_path)
            short = name if len(name) <= 44 else name[:42].rstrip() + "…"  # a long name must not widen the window
            self.switcher.setText(f"{short}  ▾")
            self.switcher.setToolTip(f"{name}\nSwitch to another project, or open or create one")
            self.project_path.setText(str(self.project_root()))
            self.project_path.setToolTip(str(self.project_root()))
            self.setWindowTitle(f"{APP_NAME} · {name}")
            texts = [cfg.model.commodity, cfg.crs, f"{cfg.resolution_m:g} m cells"]
        else:
            self.switcher.setText("No project open  ▾")
            self.project_path.setText("run the demo, or create or open a project")
            self.setWindowTitle(APP_NAME)
            texts = ["", "", ""]
        for chip, text in zip(self.chips, texts):
            chip.setText(text)
            chip.setVisible(bool(text))

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open project (choose its config/project.yaml)",
                                              str(default_projects_dir()), "Project configuration (*.yaml *.yml)")
        if path:
            self.set_project(Path(path))

    def new_project(self):
        dlg = NewProjectDialog(self)
        if dlg.exec():
            try:
                cfg = proj.create_project(dlg.folder(), dlg.name.text(), dlg.bbox(), resolution_m=dlg.resolution.value())
            except OSError as e:
                QMessageBox.warning(self, "New project", f"{e}\n\n{access_hint()}")
                return
            except Exception as e:  # noqa: BLE001
                QMessageBox.warning(self, "New project", str(e))
                return
            self.set_project(cfg)
            self.show_page("Project & data")
            self.log(f"Created project at {cfg.parents[1]}. Next: 'Add data file…'.\n")

    # ---- running work ------------------------------------------------------------------------
    def button(self, text, slot, needs_project=True) -> QPushButton:
        b = QPushButton(text)
        b.clicked.connect(slot)
        return self.track(b, needs_project)

    def track(self, widget, needs_project=True):
        """Enable ``widget`` only while no task runs (and a project is open, if it needs one)."""
        self._buttons.append((widget, needs_project))
        return widget

    def _set_enabled(self):
        idle = self._job is None
        for b, needs in self._buttons:
            b.setEnabled(idle and (self.cfg_path is not None or not needs))

    def run(self, label: str, fn, *args, after=None) -> None:
        if self._job is not None:
            QMessageBox.information(self, APP_NAME, "Please wait: another task is still running.")
            return
        self.log(f"\n▶ {label}\n")
        self.busy.setRange(0, 0)  # moving until the step reports how far it is
        self.busy.show()
        self.cancel_button.setText("Cancel")
        self.cancel_button.setEnabled(True)
        self.cancel_button.show()
        self._running = (label, "", time.monotonic())
        self._show_running()
        self._ticker.start()
        job = Job(fn, *args)
        job.output.connect(self.log)
        job.progressed.connect(self._progressed)

        def done(result, error):
            self._job = None
            self._ticker.stop()
            self._running = None
            self.busy.hide()
            self.cancel_button.hide()
            self._set_enabled()
            cancelled = error == Job.CANCELLED
            mark = "■" if cancelled else "✖" if error else "✓"
            self.last_run.setText(f"Last run: {label} {mark} {datetime.now():%H:%M}")
            if cancelled:
                self.status.setText(f"{label}: cancelled")
                self.log(f"■ {label}: cancelled\n")
            elif error:
                self.status.setText(f"{label}: failed")
                self.log(f"✖ {label} failed: {error.strip().splitlines()[0] if error.strip() else error}\n")
                if not QApplication.platformName() == "offscreen":
                    QMessageBox.warning(self, label, f"{label} did not finish:\n\n{error[-1500:]}")
            else:
                self.status.setText(f"{label}: done")
                self.log(f"✔ {label}: done\n")
            self._update_project_label()
            self.refresh_all()
            if after and not error:  # not after a failure or a cancel
                after(result)

        job.finished_with.connect(done)
        self._job = job
        self._set_enabled()
        job.start()

    def _progressed(self, fraction: float, where: str) -> None:
        if self._running is None:
            return
        self.busy.setRange(0, 1000)
        self.busy.setValue(int(fraction * 1000))
        self._running = (self._running[0], where, self._running[2])
        self._show_running()

    def _show_running(self) -> None:
        if self._running is None:
            return
        label, where, started = self._running
        s = int(time.monotonic() - started)
        stopping = self._job is not None and self._job.progress.cancelled.is_set()
        self.status.setText(f"{label}" + (f" · {where}" if where else "") + f" · {s // 60}:{s % 60:02d}"
                            + (" · stopping at the next step…" if stopping else ""))

    def cancel_job(self) -> None:
        """Ask the running task to stop at its next step (a step that reports no progress runs to its end)."""
        if self._job is None or self._job.progress.cancelled.is_set():
            return
        self._job.cancel()
        self.cancel_button.setText("Stopping…")
        self.cancel_button.setEnabled(False)
        self.log("■ Cancel: stopping at the next step…\n")
        self._show_running()

    def wait(self) -> None:
        """Block until the running job finishes (for scripted use)."""
        while (job := self._job) is not None:  # the job can finish (and _job become None) inside processEvents
            QApplication.processEvents()
            job.wait(50)
            QApplication.processEvents()

    def log(self, text: str) -> None:
        self.console.moveCursor(self.console.textCursor().MoveOperation.End)
        self.console.insertPlainText(text)
        self.console.ensureCursorVisible()

    # ---- pages -------------------------------------------------------------------------------
    def _show_row(self, row: int):
        self.stack.setCurrentIndex(row)
        self.stack.currentWidget().refresh()

    def show_page(self, name: str):
        self.nav.setCurrentRow([n for n, _ in PAGES].index(name))

    def refresh_all(self):
        self._set_enabled()
        cfg = self.config() if self.cfg_path else None
        self.step_status = project_status(cfg, self.cfg_path) if cfg is not None else {}
        for name in self.nav.items:
            s = self.step_status.get(name)
            self.nav.set_status(name, s.state if s else "", s.count if s else 0)
        gcs = gcs_binary()
        self.nav.tools.setText(f"<span style='color:{theme.OK if gcs else theme.FAINT}'>●</span> zamex-gcs "
                               f"{'available' if gcs else 'not found'}<br><span style='color:{theme.MUTED}'>"
                               f"Projects: {default_projects_dir()}</span>")
        for page in self.pages.values():
            try:
                page.refresh()
            except Exception as e:  # noqa: BLE001
                self.log(f"Could not show {page.title}: {e}\n")

    def save_screenshots(self, out_dir) -> int:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        self.show()
        for i, (name, _) in enumerate(PAGES):
            self.nav.setCurrentRow(i)
            for _ in range(5):
                QApplication.processEvents()
            self.grab().save(str(out / f"{i + 1}_{proj.slug(name)}.png"))
        return 0


class NewProjectDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("New project")
        form = QFormLayout(self)
        self.name = QLineEdit("Copperbelt pilot")
        self.location = QLineEdit(str(default_projects_dir()))
        browse = QPushButton("Choose…")
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.location, 1)
        row.addWidget(browse)
        self.edges = []
        defaults = (27.60, -12.70, 28.00, -12.30)
        for label, (lo, hi), v in zip(("West (longitude)", "South (latitude)", "East (longitude)", "North (latitude)"),
                                      ((21.0, 34.5), (-18.5, -8.0), (21.0, 34.5), (-18.5, -8.0)), defaults):
            sb = QDoubleSpinBox()
            sb.setRange(lo, hi)
            sb.setDecimals(4)
            sb.setValue(v)
            self.edges.append((label, sb))
        self.resolution = QSpinBox()
        self.resolution.setRange(10, 5000)
        self.resolution.setValue(100)
        self.resolution.setSuffix(" m")
        form.addRow("Project name", self.name)
        form.addRow("Save in", row)
        for label, sb in self.edges:
            form.addRow(label, sb)
        form.addRow("Grid cell size", self.resolution)
        note = QLabel("The project starts empty: add your data on the 'Project & data' page.")
        note.setWordWrap(True)
        form.addRow(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Where to save the project", self.location.text())
        if d:
            self.location.setText(d)

    def folder(self) -> Path:
        return Path(self.location.text()) / self.name.text().strip()

    def bbox(self):
        w, s, e, n = (sb.value() for _, sb in self.edges)
        if not (w < e and s < n):
            raise ValueError("west must be less than east, and south less than north")
        return (w, s, e, n)


class ConfigEditor(QDialog):
    """Edit the YAML configuration; it is checked before it is saved."""

    def __init__(self, cfg_path: Path, parent=None):
        super().__init__(parent)
        self.cfg_path = Path(cfg_path)
        self.setWindowTitle(f"Configuration · {self.cfg_path.name}")
        self.resize(760, 680)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("All settings of the project. The same file is used by the `zamex` command line. "
                             "It is checked before saving."))
        self.text = QPlainTextEdit(self.cfg_path.read_text())
        self.text.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        lay.addWidget(self.text, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def _save(self):
        import yaml

        from zamex.config import Config

        try:
            raw = yaml.safe_load(self.text.toPlainText()) or {}
            Config.from_dict(raw, source=self.cfg_path.resolve())
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Not saved", f"The configuration has a problem:\n\n{e}")
            return
        self.cfg_path.write_text(self.text.toPlainText())
        self.accept()
