"""The main window: sidebar of steps, the current page, and a live log."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from zamex.app import project as proj
from zamex.app.pages import (
    DroneDataPage,
    DronePage,
    FieldPage,
    GeochemPage,
    ProjectPage,
    ProspectivityPage,
    StartPage,
)
from zamex.app.resources import APP_NAME, access_hint, can_see, default_projects_dir
from zamex.app.widgets import Job

PAGES = [("Start", StartPage), ("Project & data", ProjectPage), ("Prospectivity", ProspectivityPage),
         ("Drone survey", DronePage), ("Drone data", DroneDataPage), ("Field sampling", FieldPage),
         ("Geochemistry", GeochemPage)]


class MainWindow(QMainWindow):
    def __init__(self, project=None):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1320, 860)
        self.settings = QSettings()
        self.cfg_path: Path | None = None
        self._job: Job | None = None
        self._buttons: list[tuple[QPushButton, bool]] = []

        central = QWidget()
        outer = QVBoxLayout(central)
        header = QHBoxLayout()
        self.project_label = QLabel()
        self.project_label.setTextFormat(Qt.TextFormat.RichText)
        header.addWidget(self.project_label, 1)
        outer.addLayout(header)

        body = QHBoxLayout()
        self.nav = QListWidget()
        self.nav.setFixedWidth(190)
        f = QFont()
        f.setPointSize(13)
        self.nav.setFont(f)
        self.nav.setStyleSheet("QListWidget::item { padding: 9px 6px; }")
        self.stack = QStackedWidget()
        self.pages = {}
        for name, cls in PAGES:
            page = cls(self)
            self.pages[name] = page
            self.nav.addItem(name)
            self.stack.addWidget(page)
        self.nav.currentRowChanged.connect(self._show_row)
        body.addWidget(self.nav)
        body.addWidget(self.stack, 1)
        outer.addLayout(body, 1)
        self.setCentralWidget(central)

        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.console.setMaximumBlockCount(5000)
        dock = QDockWidget("Activity log", self)
        dock.setWidget(self.console)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
        self.resizeDocks([dock], [140], Qt.Orientation.Vertical)

        self.busy = QProgressBar()
        self.busy.setRange(0, 0)
        self.busy.setMaximumWidth(160)
        self.busy.hide()
        self.status = QLabel("Ready")
        self.statusBar().addWidget(self.status, 1)
        self.statusBar().addPermanentWidget(self.busy)

        start = Path(project) if project else self._last_project()
        if start and can_see(start):
            self.set_project(start)
        else:
            self._update_project_label()
            self.refresh_all()
        self.nav.setCurrentRow(0)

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
        if self.cfg_path:
            cfg = self.config()
            name = cfg.name if cfg else "?"
            self.project_label.setText(f"<b>Project:</b> {name} &nbsp; <span style='color:#777'>"
                                       f"{self.project_root()}</span>")
            self.setWindowTitle(f"{APP_NAME} · {name}")
        else:
            self.project_label.setText("<b>No project open</b>: run the demo, or create or open a project.")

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
        self.status.setText(f"{label} …")
        self.busy.show()
        job = Job(fn, *args)
        job.output.connect(self.log)

        def done(result, error):
            self._job = None
            self.busy.hide()
            self._set_enabled()
            if error:
                self.status.setText(f"{label}: failed")
                self.log(f"✖ {label} failed: {error.strip().splitlines()[0] if error.strip() else error}\n")
                if not QApplication.platformName() == "offscreen":
                    QMessageBox.warning(self, label, f"{label} did not finish:\n\n{error[-1500:]}")
            else:
                self.status.setText(f"{label}: done")
                self.log(f"✔ {label}: done\n")
            self._update_project_label()
            self.refresh_all()
            if after and not error:
                after(result)

        job.finished_with.connect(done)
        self._job = job
        self._set_enabled()
        job.start()

    def wait(self) -> None:
        """Block until the running job finishes (for scripted use)."""
        while self._job is not None:
            QApplication.processEvents()
            self._job.wait(50)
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
