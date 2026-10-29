"""Colors and stylesheets – modern and simple, with a dark and a light theme."""
from __future__ import annotations

from pathlib import Path

THEMES = {
    "dark": {
        "BG": "#14161a", "SURFACE": "#1c1f25", "SURFACE_2": "#252932", "BORDER": "#2f343e",
        "TEXT": "#e7e9ec", "MUTED": "#98a1ad", "ACCENT": "#22b8cf", "ACCENT_HOVER": "#45c9dc",
        "ACCENT_TEXT": "#22b8cf", "RED": "#e5484d",
        "HOVER_BG": "#2d323c", "HOVER_BORDER": "#3c4250", "PRESSED": "#22262e",
        "DISABLED_TEXT": "#5d6470", "DISABLED_BG": "#1f2228", "DISABLED_BORDER": "#272b33",
        "PRIMARY_TEXT": "#071417", "PRIMARY_DISABLED_BG": "#23464d", "PRIMARY_DISABLED_TEXT": "#6d8a90",
        "DASH": "#4a5160", "DROP_ACTIVE": "#1d2f35", "SELECTION": "#2f4f57",
        "SLIDER_OFF": "#3a3f4a", "HANDLE": "#e7e9ec", "HANDLE_HOVER": "#ffffff",
        "SCROLL": "#3a404b", "SCROLL_HOVER": "#4a5160", "CHEVRON": "chevron_down.png",
    },
    "light": {
        "BG": "#f3f4f6", "SURFACE": "#ffffff", "SURFACE_2": "#eef0f3", "BORDER": "#d9dde3",
        "TEXT": "#1b1f26", "MUTED": "#5d6775", "ACCENT": "#0e9cb2", "ACCENT_HOVER": "#12adc5",
        "ACCENT_TEXT": "#0b7f91", "RED": "#d1343b",
        "HOVER_BG": "#e4e7ec", "HOVER_BORDER": "#c5cbd3", "PRESSED": "#dadee4",
        "DISABLED_TEXT": "#a3abb6", "DISABLED_BG": "#f1f2f4", "DISABLED_BORDER": "#e3e6ea",
        "PRIMARY_TEXT": "#ffffff", "PRIMARY_DISABLED_BG": "#b6dfe6", "PRIMARY_DISABLED_TEXT": "#f4fbfc",
        "DASH": "#b3bac4", "DROP_ACTIVE": "#e1f5f8", "SELECTION": "#cbeef4",
        "SLIDER_OFF": "#cfd4db", "HANDLE": "#2a2f38", "HANDLE_HOVER": "#000000",
        "SCROLL": "#c3c9d1", "SCROLL_HOVER": "#a9b0ba", "CHEVRON": "chevron_down_dark.png",
    },
}

current = "dark"
# Current colors as module attributes (read by custom-painted widgets)
BG = SURFACE = SURFACE_2 = BORDER = TEXT = MUTED = ACCENT = ACCENT_TEXT = RED = ""


def _set_globals(name: str) -> dict:
    global current
    current = name if name in THEMES else "dark"
    c = THEMES[current]
    globals().update({k: v for k, v in c.items() if k != "CHEVRON"})
    return c


def stylesheet(name: str, assets: Path) -> str:
    c = _set_globals(name)
    arrow = str(assets / c["CHEVRON"]).replace("\\", "/")
    return f"""
* {{ outline: none; }}
QMainWindow, QDialog {{ background: {c['BG']}; }}
QWidget {{ color: {c['TEXT']}; }}
QLabel {{ background: transparent; }}
QToolTip {{ background: {c['SURFACE_2']}; color: {c['TEXT']}; border: 1px solid {c['BORDER']}; padding: 6px; }}

#Header {{ background: {c['SURFACE']}; border-bottom: 1px solid {c['BORDER']}; }}
#AppTitle {{ font-size: 16px; font-weight: 600; }}
#AppSubtitle {{ color: {c['MUTED']}; font-size: 12px; }}
#AccentLine {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
               stop:0 {c['RED']}, stop:0.5 {c['RED']}, stop:0.5 {c['ACCENT']}, stop:1 {c['ACCENT']});
               min-height: 2px; max-height: 2px; }}

#Sidebar {{ background: {c['BG']}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}

#Card {{ background: {c['SURFACE']}; border: 1px solid {c['BORDER']}; border-radius: 10px; }}
#CardTitle {{ font-size: 13px; font-weight: 600; padding-bottom: 2px; }}
#FieldLabel {{ color: {c['MUTED']}; font-size: 12px; }}
#Hint {{ color: {c['MUTED']}; font-size: 11px; }}
#ValueLabel {{ color: {c['TEXT']}; font-size: 12px; font-weight: 600; }}
#FileName {{ font-size: 13px; font-weight: 600; }}
#InfoText {{ color: {c['MUTED']}; font-size: 12px; }}
#FreeLabel {{ color: {c['ACCENT_TEXT']}; font-weight: 600; font-size: 12px; }}
#Notice {{ background: {c['SURFACE_2']}; border: 1px solid {c['BORDER']}; border-radius: 8px; }}

#DropZone {{ background: {c['SURFACE_2']}; border: 1px dashed {c['DASH']}; border-radius: 10px; }}
#DropZone[active="true"] {{ border: 1px solid {c['ACCENT']}; background: {c['DROP_ACTIVE']}; }}
#DropTitle {{ font-size: 13px; font-weight: 600; }}

#PreviewPanel {{ background: {c['BG']}; }}
#PreviewTitle {{ font-size: 14px; font-weight: 600; }}
#BottomBar {{ background: {c['SURFACE']}; border-top: 1px solid {c['BORDER']}; }}
#Status {{ color: {c['MUTED']}; font-size: 12px; }}

QPushButton {{
    background: {c['SURFACE_2']}; border: 1px solid {c['BORDER']}; border-radius: 7px;
    padding: 7px 14px; font-size: 12px;
}}
QPushButton:hover {{ background: {c['HOVER_BG']}; border-color: {c['HOVER_BORDER']}; }}
QPushButton:pressed {{ background: {c['PRESSED']}; }}
QPushButton:disabled {{ color: {c['DISABLED_TEXT']}; background: {c['DISABLED_BG']}; border-color: {c['DISABLED_BORDER']}; }}
QPushButton#Primary {{
    background: {c['ACCENT']}; color: {c['PRIMARY_TEXT']}; border: none; font-weight: 600; padding: 8px 20px;
}}
QPushButton#Primary:hover {{ background: {c['ACCENT_HOVER']}; }}
QPushButton#Primary:disabled {{ background: {c['PRIMARY_DISABLED_BG']}; color: {c['PRIMARY_DISABLED_TEXT']}; }}
QPushButton#Segment {{
    background: transparent; border: 1px solid {c['BORDER']}; border-radius: 6px; padding: 5px 12px;
    color: {c['MUTED']};
}}
QPushButton#Segment:hover {{ color: {c['TEXT']}; }}
QPushButton#Segment:checked {{ background: {c['SURFACE_2']}; color: {c['TEXT']}; border-color: {c['ACCENT']}; }}
QPushButton#Flat {{ background: transparent; border: none; color: {c['MUTED']}; padding: 6px 10px; }}
QPushButton#Flat:hover {{ color: {c['TEXT']}; background: {c['SURFACE_2']}; }}
QPushButton#Flat:disabled {{ background: transparent; color: {c['DISABLED_TEXT']}; }}

QComboBox {{
    background: {c['SURFACE_2']}; border: 1px solid {c['BORDER']}; border-radius: 7px;
    padding: 5px 10px; min-height: 20px; font-size: 12px;
}}
QComboBox:hover {{ border-color: {c['HOVER_BORDER']}; }}
QComboBox:disabled {{ color: {c['DISABLED_TEXT']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox::down-arrow {{ image: url("{arrow}"); width: 10px; height: 6px; margin-right: 8px; }}
QComboBox::down-arrow:disabled {{ image: none; }}
QComboBox QAbstractItemView {{
    background: {c['SURFACE_2']}; border: 1px solid {c['BORDER']}; selection-background-color: {c['SELECTION']};
    selection-color: {c['TEXT']}; padding: 4px; outline: none;
}}

QPushButton::menu-indicator {{ image: none; width: 0; }}
QMenu {{ background: {c['SURFACE']}; border: 1px solid {c['BORDER']}; padding: 4px; }}
QMenu::item {{ padding: 6px 22px 6px 14px; border-radius: 5px; color: {c['TEXT']}; }}
QMenu::item:selected {{ background: {c['SELECTION']}; }}
QMenu::separator {{ height: 1px; background: {c['BORDER']}; margin: 4px 8px; }}

QAbstractSpinBox, QLineEdit {{
    background: {c['SURFACE_2']}; border: 1px solid {c['BORDER']}; border-radius: 7px;
    padding: 4px 8px; min-height: 20px; font-size: 12px; selection-background-color: {c['SELECTION']};
    selection-color: {c['TEXT']};
}}
QAbstractSpinBox:disabled, QLineEdit:disabled {{ color: {c['DISABLED_TEXT']}; background: {c['DISABLED_BG']}; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 0; border: none; }}

QListWidget {{
    background: {c['SURFACE']}; border: 1px solid {c['BORDER']}; border-radius: 8px; padding: 4px;
    font-size: 12px; outline: none;
}}
QListWidget::item {{ padding: 5px 6px; border-radius: 5px; }}
QListWidget::item:selected {{ background: {c['SELECTION']}; color: {c['TEXT']}; }}

QSlider::groove:horizontal {{ height: 4px; background: {c['BORDER']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {c['ACCENT']}; border-radius: 2px; }}
QSlider::sub-page:horizontal:disabled {{ background: {c['SLIDER_OFF']}; }}
QSlider::handle:horizontal {{
    background: {c['HANDLE']}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{ background: {c['HANDLE_HOVER']}; }}
QSlider::handle:horizontal:disabled {{ background: {c['DISABLED_TEXT']}; }}

QCheckBox {{ spacing: 8px; font-size: 12px; }}
QCheckBox::indicator {{
    width: 16px; height: 16px; border-radius: 4px; border: 1px solid {c['DASH']}; background: {c['SURFACE_2']};
}}
QCheckBox::indicator:checked {{ background: {c['ACCENT']}; border-color: {c['ACCENT']}; }}
QCheckBox:disabled {{ color: {c['DISABLED_TEXT']}; }}

QProgressBar {{
    background: {c['SURFACE_2']}; border: none; border-radius: 4px; height: 8px; max-height: 8px;
    text-align: center; color: transparent;
}}
QProgressBar::chunk {{ background: {c['ACCENT']}; border-radius: 4px; }}

QTabWidget::pane {{ border: 1px solid {c['BORDER']}; border-radius: 8px; background: {c['SURFACE']}; top: -1px; }}
QTabBar::tab {{
    background: transparent; color: {c['MUTED']}; padding: 8px 14px; border: none;
    border-bottom: 2px solid transparent; font-size: 12px;
}}
QTabBar::tab:selected {{ color: {c['TEXT']}; border-bottom: 2px solid {c['ACCENT']}; }}
QTabBar::tab:hover {{ color: {c['TEXT']}; }}
QTextBrowser {{ background: {c['SURFACE']}; border: none; padding: 10px; font-size: 13px;
                selection-background-color: {c['SELECTION']}; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['SCROLL']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {c['SCROLL_HOVER']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['SCROLL']}; border-radius: 4px; min-width: 30px; }}
QSplitter::handle {{ background: {c['BG']}; width: 1px; }}
QMessageBox {{ background: {c['SURFACE']}; }}
"""


def palette(name: str):
    """QPalette for the theme (used by native parts such as message boxes)."""
    from PySide6.QtGui import QColor, QPalette
    c = THEMES.get(name, THEMES["dark"])
    p = QPalette()
    roles = QPalette.ColorRole
    for role, key in ((roles.Window, "BG"), (roles.WindowText, "TEXT"), (roles.Base, "SURFACE"),
                      (roles.AlternateBase, "SURFACE_2"), (roles.ToolTipBase, "SURFACE_2"),
                      (roles.ToolTipText, "TEXT"), (roles.Text, "TEXT"), (roles.Button, "SURFACE_2"),
                      (roles.ButtonText, "TEXT"), (roles.Highlight, "ACCENT"),
                      (roles.HighlightedText, "PRIMARY_TEXT"), (roles.Link, "ACCENT_TEXT"),
                      (roles.PlaceholderText, "MUTED")):
        p.setColor(role, QColor(c[key]))
    for role in (roles.WindowText, roles.Text, roles.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor(c["DISABLED_TEXT"]))
    return p


def apply_theme(app, name: str, assets: Path) -> None:
    app.setPalette(palette(name))
    app.setStyleSheet(stylesheet(name, assets))


def html_css() -> str:
    """CSS for the Help/Info texts (QTextBrowser only supports part of CSS)."""
    return f"""
<style>
 body {{ color: {TEXT}; font-size: 13px; line-height: 145%; }}
 h2 {{ font-size: 18px; margin: 4px 0 8px 0; }}
 h3 {{ font-size: 14px; color: {ACCENT_TEXT}; margin: 16px 0 6px 0; }}
 p {{ margin: 4px 0 8px 0; }}
 li {{ margin-bottom: 4px; }}
 .muted {{ color: {MUTED}; }}
 .red {{ color: {RED}; font-weight: 600; }}
 .cyan {{ color: {ACCENT_TEXT}; font-weight: 600; }}
 table {{ border-collapse: collapse; margin: 6px 0 10px 0; }}
 th {{ background: {SURFACE_2}; text-align: left; padding: 6px 10px; }}
 td {{ padding: 5px 10px; border-bottom: 1px solid {BORDER}; vertical-align: top; }}
 a {{ color: {ACCENT_TEXT}; }}
 code {{ background: {SURFACE_2}; }}
</style>
"""


_set_globals("dark")
