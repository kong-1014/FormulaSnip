"""由语义调色板动态生成的全局 Qt Style Sheet。"""

from __future__ import annotations

from formulasnip.appearance.palette import ThemePalette, build_palette


def build_stylesheet(p: ThemePalette) -> str:
    """单一入口生成全部控件样式，避免业务 QWidget 散落颜色常量。"""
    return f"""
QMainWindow, QDialog {{
    background: {p.window_background};
    color: {p.text_primary};
}}

QWidget {{
    color: {p.text_primary};
    font-family: "Microsoft YaHei UI", "Segoe UI";
    font-size: 14px;
}}

QWidget#root, QScrollArea#appearanceScroll,
QScrollArea#appearanceScroll > QWidget > QWidget,
QTabWidget#mainTabs > QWidget, QTabWidget#settingsTabs > QWidget,
QStackedWidget {{
    background: transparent;
}}

QFrame#header {{ background: transparent; }}

QLabel#title {{
    color: {p.text_primary};
    font-size: 25px;
    font-weight: 700;
}}

QLabel#authorLabel {{
    color: {p.accent};
    background: {p.accent_soft};
    border: 1px solid {p.accent_border};
    border-radius: 9px;
    padding: 2px 9px;
    font-size: 12px;
    font-weight: 600;
}}

QLabel#subtitle, QLabel#hintLabel, QLabel#valueLabel {{ color: {p.text_secondary}; }}

QFrame#card, QFrame#settingsSection, QFrame#previewCard {{
    background: {p.glass_panel};
    border: 1px solid {p.glass_border};
    border-radius: 12px;
}}

QLabel#cardTitle, QLabel#sectionTitle {{
    color: {p.text_primary};
    font-size: 15px;
    font-weight: 600;
}}

QLabel#imagePreview {{
    background: {p.image_surface};
    border: 1px dashed {p.glass_border};
    border-radius: 9px;
    color: {p.text_disabled};
    padding: 16px;
}}

QPlainTextEdit, QTextEdit {{
    background: transparent;
    border: 1px solid {p.border};
    border-radius: 9px;
    color: {p.text_primary};
    padding: 12px;
    selection-background-color: {p.selection};
    font-family: "Cascadia Mono", "Consolas";
    font-size: 15px;
}}

QWidget[glassRole="editor"] {{
    background: {p.glass_editor};
}}

QWidget[glassRole="list"] {{
    background: {p.glass_panel_hover};
}}

QWidget[glassRole="transparent"] {{
    background: transparent;
}}

QLineEdit, QComboBox, QSpinBox {{
    min-height: 36px;
    padding: 0 10px;
    border: 1px solid {p.border};
    border-radius: 8px;
    background: {p.glass_editor};
    color: {p.text_primary};
    selection-background-color: {p.selection};
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{
    border-color: {p.accent};
}}

QComboBox QAbstractItemView {{
    background: {p.card_background};
    color: {p.text_primary};
    border: 1px solid {p.border};
    selection-background-color: {p.selection};
}}

QTabWidget#mainTabs::pane, QTabWidget#settingsTabs::pane {{
    border: 0;
    background: transparent;
    top: -1px;
}}

QTabBar::tab {{
    min-width: 92px;
    min-height: 34px;
    padding: 2px 16px;
    margin-right: 6px;
    border: 1px solid {p.divider};
    border-bottom: 0;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    background: {p.tab_background};
    color: {p.text_secondary};
    font-weight: 600;
}}

QTabBar::tab:selected {{
    background: {p.glass_overlay};
    color: {p.accent};
    border-color: {p.accent_border};
    border-top: 2px solid {p.accent};
}}

QTabBar::tab:hover:!selected {{
    background: {p.glass_panel_hover};
    color: {p.text_primary};
}}

QListWidget#historyList {{
    background: transparent;
    border: 1px solid {p.glass_border};
    border-radius: 8px;
    outline: 0;
    padding: 4px;
}}

QListWidget#historyList::item {{
    border-bottom: 1px solid {p.divider};
    border-radius: 6px;
    padding: 7px;
}}

QListWidget#historyList::item:selected {{
    background: {p.selection};
    color: {p.text_primary};
}}

QPushButton {{
    min-height: 36px;
    padding: 0 16px;
    border: 1px solid {p.border};
    border-radius: 8px;
    background: {p.glass_panel_hover};
    color: {p.text_primary};
    font-weight: 600;
}}

QPushButton:hover {{ background: {p.button_hover}; border-color: {p.accent_border}; }}
QPushButton:pressed {{ background: {p.button_pressed}; }}
QPushButton:disabled {{ color: {p.text_disabled}; border-color: {p.divider}; }}

QPushButton#primaryButton {{
    color: #ffffff;
    background: {p.accent};
    border-color: {p.accent};
}}
QPushButton#primaryButton:hover {{ background: {p.accent_hover}; border-color: {p.accent_hover}; }}
QPushButton#primaryButton:pressed {{ background: {p.accent_pressed}; border-color: {p.accent_pressed}; }}

QPushButton#copyButton, QPushButton#favoriteButton[favorite="true"] {{
    color: {p.accent};
    background: {p.accent_soft};
    border-color: {p.accent_border};
}}

QPushButton#dangerButton {{
    color: {p.error};
    background: transparent;
    border-color: {p.error};
}}

QLabel#statusLabel {{ min-height: 22px; color: {p.text_secondary}; }}
QLabel#statusLabel[statusKind="error"] {{ color: {p.error}; }}
QLabel#statusLabel[statusKind="success"] {{ color: {p.success}; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 17px; height: 17px;
    border: 1px solid {p.border};
    border-radius: 4px;
    background: {p.input_background};
}}
QCheckBox::indicator:checked {{ background: {p.accent}; border-color: {p.accent}; }}
QCheckBox::indicator:disabled {{ background: {p.divider}; border-color: {p.divider}; }}

QSlider::groove:horizontal {{ height: 5px; border-radius: 2px; background: {p.divider}; }}
QSlider::sub-page:horizontal {{ background: {p.accent}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    width: 17px; height: 17px; margin: -6px 0;
    border-radius: 8px; background: {p.accent}; border: 2px solid {p.glass_overlay};
}}

QProgressBar {{
    border: 1px solid {p.border}; border-radius: 7px;
    background: {p.glass_editor}; text-align: center;
}}
QProgressBar::chunk {{ background: {p.accent}; border-radius: 6px; }}

QMenu {{
    background: {p.card_background}; color: {p.text_primary};
    border: 1px solid {p.border}; padding: 5px;
}}
QMenu::item:selected {{ background: {p.selection}; }}
QToolTip {{
    background: {p.card_background}; color: {p.text_primary};
    border: 1px solid {p.border}; padding: 5px;
}}

QSplitter::handle {{ background: transparent; width: 10px; }}
"""


APP_STYLE = build_stylesheet(build_palette("light", "#4f46e5"))
