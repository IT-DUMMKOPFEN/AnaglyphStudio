"""Farben und Stylesheet – modern, schlicht, dunkel."""

BG = "#14161a"
SURFACE = "#1c1f25"
SURFACE_2 = "#252932"
BORDER = "#2f343e"
TEXT = "#e7e9ec"
MUTED = "#98a1ad"
ACCENT = "#22b8cf"        # Cyan
ACCENT_HOVER = "#45c9dc"
RED = "#e5484d"

STYLESHEET = f"""
* {{ outline: none; }}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget {{ color: {TEXT}; }}
QLabel {{ background: transparent; }}
QToolTip {{ background: {SURFACE_2}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px; }}

#Header {{ background: {SURFACE}; border-bottom: 1px solid {BORDER}; }}
#AppTitle {{ font-size: 16px; font-weight: 600; }}
#AppSubtitle {{ color: {MUTED}; font-size: 12px; }}
#AccentLine {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
               stop:0 {RED}, stop:0.5 {RED}, stop:0.5 {ACCENT}, stop:1 {ACCENT});
               min-height: 2px; max-height: 2px; }}

#Sidebar {{ background: {BG}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}

#Card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}
#CardTitle {{ font-size: 13px; font-weight: 600; padding-bottom: 2px; }}
#FieldLabel {{ color: {MUTED}; font-size: 12px; }}
#Hint {{ color: {MUTED}; font-size: 11px; }}
#ValueLabel {{ color: {TEXT}; font-size: 12px; font-weight: 600; }}
#FileName {{ font-size: 13px; font-weight: 600; }}
#InfoText {{ color: {MUTED}; font-size: 12px; }}
#Notice {{ background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 8px; }}

#DropZone {{ background: {SURFACE_2}; border: 1px dashed #4a5160; border-radius: 10px; }}
#DropZone[active="true"] {{ border: 1px solid {ACCENT}; background: #1d2f35; }}
#DropTitle {{ font-size: 13px; font-weight: 600; }}

#PreviewPanel {{ background: {BG}; }}
#PreviewTitle {{ font-size: 14px; font-weight: 600; }}
#BottomBar {{ background: {SURFACE}; border-top: 1px solid {BORDER}; }}
#Status {{ color: {MUTED}; font-size: 12px; }}

QPushButton {{
    background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 7px;
    padding: 7px 14px; font-size: 12px;
}}
QPushButton:hover {{ background: #2d323c; border-color: #3c4250; }}
QPushButton:pressed {{ background: #22262e; }}
QPushButton:disabled {{ color: #5d6470; background: #1f2228; border-color: #272b33; }}
QPushButton#Primary {{
    background: {ACCENT}; color: #071417; border: none; font-weight: 600; padding: 8px 20px;
}}
QPushButton#Primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#Primary:disabled {{ background: #23464d; color: #6d8a90; }}
QPushButton#Segment {{
    background: transparent; border: 1px solid {BORDER}; border-radius: 6px; padding: 5px 12px; color: {MUTED};
}}
QPushButton#Segment:hover {{ color: {TEXT}; }}
QPushButton#Segment:checked {{ background: {SURFACE_2}; color: {TEXT}; border-color: {ACCENT}; }}
QPushButton#Flat {{ background: transparent; border: none; color: {MUTED}; padding: 6px 10px; }}
QPushButton#Flat:hover {{ color: {TEXT}; background: {SURFACE_2}; }}

QComboBox {{
    background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 7px;
    padding: 5px 10px; min-height: 20px; font-size: 12px;
}}
QComboBox:hover {{ border-color: #444b59; }}
QComboBox:disabled {{ color: #5d6470; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE_2}; border: 1px solid {BORDER}; selection-background-color: #2f4f57;
    selection-color: {TEXT}; padding: 4px; outline: none;
}}

QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::sub-page:horizontal:disabled {{ background: #3a3f4a; }}
QSlider::handle:horizontal {{
    background: {TEXT}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{ background: #ffffff; }}
QSlider::handle:horizontal:disabled {{ background: #5d6470; }}

QCheckBox {{ spacing: 8px; font-size: 12px; }}
QCheckBox::indicator {{
    width: 16px; height: 16px; border-radius: 4px; border: 1px solid #4a5160; background: {SURFACE_2};
}}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QCheckBox:disabled {{ color: #5d6470; }}

QProgressBar {{
    background: {SURFACE_2}; border: none; border-radius: 4px; height: 8px; max-height: 8px;
    text-align: center; color: transparent;
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}

QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 8px; background: {SURFACE}; top: -1px; }}
QTabBar::tab {{
    background: transparent; color: {MUTED}; padding: 8px 14px; border: none;
    border-bottom: 2px solid transparent; font-size: 12px;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QTextBrowser {{ background: {SURFACE}; border: none; padding: 10px; font-size: 13px;
                selection-background-color: #2f4f57; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #3a404b; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #4a5160; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #3a404b; border-radius: 4px; min-width: 30px; }}
QSplitter::handle {{ background: {BG}; width: 1px; }}
QMessageBox {{ background: {SURFACE}; }}
"""

# CSS für die Hilfe-/Info-Texte (QTextBrowser kennt nur einen Teil von CSS)
HTML_CSS = f"""
<style>
 body {{ color: {TEXT}; font-size: 13px; line-height: 145%; }}
 h2 {{ font-size: 18px; margin: 4px 0 8px 0; }}
 h3 {{ font-size: 14px; color: {ACCENT}; margin: 16px 0 6px 0; }}
 p {{ margin: 4px 0 8px 0; }}
 li {{ margin-bottom: 4px; }}
 .muted {{ color: {MUTED}; }}
 .red {{ color: {RED}; font-weight: 600; }}
 .cyan {{ color: {ACCENT}; font-weight: 600; }}
 table {{ border-collapse: collapse; margin: 6px 0 10px 0; }}
 th {{ background: {SURFACE_2}; text-align: left; padding: 6px 10px; }}
 td {{ padding: 5px 10px; border-bottom: 1px solid {BORDER}; vertical-align: top; }}
 a {{ color: {ACCENT}; }}
 code {{ background: {SURFACE_2}; }}
</style>
"""


def arrow_css(path: str) -> str:
    """Pfeilsymbol der Auswahlfelder (Pfad wird zur Laufzeit eingesetzt)."""
    url = path.replace("\\", "/")
    return (f'QComboBox::down-arrow {{ image: url("{url}"); width: 10px; height: 6px; margin-right: 8px; }}\n'
            f'QComboBox::down-arrow:disabled {{ image: none; }}\n')
