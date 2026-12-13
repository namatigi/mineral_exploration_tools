"""zamex Desktop's look: the colours and widget styles of the interface design (warm greys, a copper accent).

``apply`` sets them on the application; the window calls it, so scripted runs and tests look the same.
Pages mark their main button with ``primary`` and build panels with ``widgets.Card``."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

ACCENT = "#b4532a"  # copper
ACCENT_DARK = "#9a4422"
ACCENT_TINT = "#fdf1ea"
INK = "#1c1917"
TEXT = "#44403c"
MUTED = "#78716c"
FAINT = "#a8a29e"
LINE = "#e7e5e4"
LINE_SOFT = "#f0efed"
WINDOW = "#f7f6f4"
SIDEBAR = "#efeeec"
OK = "#15803d"
WARN = "#b45309"
WARN_FILL = "#d97706"
BAD = "#b91c1c"

STYLE = f"""
QMainWindow, QWidget#central, QStackedWidget > QWidget {{ background: {WINDOW}; }}
QToolTip {{ background: {INK}; color: #ffffff; border: none; padding: 4px 6px; }}

QFrame#projectBar {{ background: #ffffff; border-bottom: 1px solid {LINE}; }}
QToolButton#switcher {{ border: none; border-radius: 6px; padding: 3px 6px; font-size: 14px; font-weight: 600;
                       color: {INK}; background: transparent; }}
QToolButton#switcher:hover {{ background: {LINE_SOFT}; }}
QToolButton#switcher::menu-indicator {{ image: none; width: 0; }}
QLabel#chip {{ background: {LINE_SOFT}; color: {TEXT}; border-radius: 9px; padding: 2px 9px; font-size: 11px;
              font-weight: 600; }}
QLabel#chipAccent {{ background: #fde7d6; color: #7c2d12; border-radius: 9px; padding: 2px 9px; font-size: 11px;
                    font-weight: 600; }}

QFrame#sidebar {{ background: {SIDEBAR}; border-right: 1px solid #e2e0dc; }}
QLabel#navGroup {{ color: {FAINT}; font-size: 10px; font-weight: 700; padding: 14px 14px 4px 14px; }}
QPushButton#navItem {{ background: transparent; border: none; border-radius: 6px; padding: 0; margin: 0 6px;
                      min-height: 32px; text-align: left; }}
QPushButton#navItem:hover {{ background: #e7e5e2; }}
QPushButton#navItem:checked {{ background: #ffffff; border-left: 3px solid {ACCENT}; }}
QFrame#sidebarFoot {{ border-top: 1px solid #e2e0dc; }}

QLabel#pageTitle {{ font-size: 22px; font-weight: 700; color: {INK}; }}
QLabel#pageIntro {{ color: {MUTED}; }}
QLabel#muted {{ color: {MUTED}; }}

QPushButton {{ background: #ffffff; color: {INK}; border: 1px solid #d6d3d1; border-radius: 6px; padding: 5px 12px; }}
QPushButton:hover {{ background: #fafaf9; border-color: {FAINT}; }}
QPushButton:pressed {{ background: {LINE_SOFT}; }}
QPushButton:disabled {{ color: {FAINT}; background: #f5f5f4; border-color: {LINE}; }}
QPushButton[primary="true"] {{ background: {ACCENT}; border-color: {ACCENT_DARK}; color: #ffffff; font-weight: 600; }}
QPushButton[primary="true"]:hover {{ background: {ACCENT_DARK}; }}
QPushButton[primary="true"]:disabled {{ background: #e7c3b1; border-color: #e7c3b1; color: #ffffff; }}
QPushButton[flat="true"] {{ background: transparent; border: none; color: {MUTED}; padding: 2px 6px; }}
QPushButton[flat="true"]:hover {{ color: {INK}; }}

QFrame#card {{ background: #ffffff; border: 1px solid {LINE}; border-radius: 8px; }}
QFrame#cardHead {{ background: transparent; border: none; border-bottom: 1px solid {LINE_SOFT}; }}
QLabel#cardTitle {{ color: #57534e; font-size: 11px; font-weight: 700; }}
QLabel#cardNote {{ color: {MUTED}; font-size: 11px; }}
QPushButton#segment {{ border-radius: 0; padding: 3px 10px; margin: 0 -1px 0 0; }}
QPushButton#segment:checked {{ background: {ACCENT}; border-color: {ACCENT_DARK}; color: #ffffff; font-weight: 600; }}
QFrame#mapPopup {{ background: #ffffff; border: 1px solid {LINE}; border-radius: 8px; }}
QFrame#alertBad {{ background: #fef2f2; border: 1px solid #fecaca; border-radius: 8px; }}
QFrame#alertGood {{ background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; }}
QFrame#callout {{ background: #fdf6f1; border: 1px solid #f3d6c4; border-radius: 8px; }}
QFrame#stepCard {{ background: #ffffff; border: 1px solid {LINE}; border-radius: 8px; }}
QFrame#stepCard:hover {{ border-color: {FAINT}; }}

QTableView {{ background: #ffffff; border: none; gridline-color: {LINE_SOFT}; selection-background-color: {ACCENT_TINT};
             selection-color: {INK}; alternate-background-color: #fbfaf9; }}
QHeaderView::section {{ background: #fafaf9; color: #57534e; font-weight: 600; border: none;
                       border-bottom: 1px solid {LINE}; padding: 5px 8px; }}
QListWidget {{ background: #ffffff; border: none; }}
QListWidget::item {{ padding: 7px 10px; border-bottom: 1px solid {LINE_SOFT}; }}
QListWidget::item:selected {{ background: {ACCENT_TINT}; color: {INK}; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {LINE_SOFT}; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 7px 2px; margin: 0 16px 0 10px;
               border: none; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {INK}; font-weight: 700; border-bottom: 2px solid {ACCENT}; }}

QDockWidget {{ color: {INK}; }}
QFrame#dockBar {{ background: #f5f5f4; border-top: 1px solid #d6d3d1; border-bottom: 1px solid {LINE}; }}
QPlainTextEdit#console {{ background: #ffffff; border: none; color: {INK}; }}
QStatusBar {{ background: #f5f5f4; border-top: 1px solid {LINE}; }}
QStatusBar QLabel {{ padding: 0 6px; }}
QProgressBar {{ background: {LINE}; border: none; border-radius: 3px; max-height: 7px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QSplitter::handle {{ background: transparent; }}
"""


def apply(app) -> None:
    """Fusion plus the stylesheet looks the same on macOS, Windows and Linux; the palette tints the rest."""
    if app is None or app.property("zamexTheme"):
        return
    app.setStyle("Fusion")
    pal = app.palette()
    for role, colour in ((QPalette.ColorRole.Window, WINDOW), (QPalette.ColorRole.Base, "#ffffff"),
                         (QPalette.ColorRole.AlternateBase, "#fbfaf9"), (QPalette.ColorRole.Button, "#ffffff"),
                         (QPalette.ColorRole.Text, INK), (QPalette.ColorRole.WindowText, INK),
                         (QPalette.ColorRole.ButtonText, INK), (QPalette.ColorRole.Highlight, ACCENT),
                         (QPalette.ColorRole.HighlightedText, "#ffffff"), (QPalette.ColorRole.PlaceholderText, FAINT),
                         (QPalette.ColorRole.Mid, "#d6d3d1")):
        pal.setColor(role, QColor(colour))
    app.setPalette(pal)
    app.setStyleSheet(STYLE)
    app.setProperty("zamexTheme", True)
