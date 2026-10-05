"""应用级主题模式、QPalette 与动态 QSS 管理。"""

from __future__ import annotations

import os

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from formulasnip.appearance.models import AppearanceSettings
from formulasnip.appearance.palette import ThemePalette, build_palette
from formulasnip.styles import build_stylesheet


def detect_system_theme() -> str:
    """读取 Windows 应用主题；失败或非 Windows 时安全回退为浅色。"""
    if os.name != "nt":
        return "light"
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            value, _kind = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return "light" if int(value) else "dark"
    except (OSError, ValueError, TypeError):
        return "light"


class ThemeManager(QObject):
    """集中应用语义调色板，所有 QWidget 自动同步刷新。"""

    theme_changed = Signal(object, str)

    def __init__(self, application: QApplication) -> None:
        super().__init__()
        self.application = application
        self.palette = build_palette("light", "#4f46e5", 60)
        self.resolved_mode = "light"

    def apply(self, settings: AppearanceSettings) -> ThemePalette:
        value = settings.normalized()
        mode = detect_system_theme() if value.theme_mode == "system" else value.theme_mode
        self.resolved_mode = mode
        self.palette = build_palette(mode, value.accent_color, value.card_opacity)
        self.application.setPalette(self._qt_palette(self.palette))
        self.application.setStyleSheet(build_stylesheet(self.palette))
        self.theme_changed.emit(self.palette, mode)
        return self.palette

    @staticmethod
    def _qt_palette(value: ThemePalette) -> QPalette:
        palette = QPalette()
        roles = {
            QPalette.ColorRole.Window: value.window_background,
            QPalette.ColorRole.WindowText: value.text_primary,
            QPalette.ColorRole.Base: value.input_background,
            QPalette.ColorRole.AlternateBase: value.panel_background,
            QPalette.ColorRole.ToolTipBase: value.card_background,
            QPalette.ColorRole.ToolTipText: value.text_primary,
            QPalette.ColorRole.Text: value.text_primary,
            QPalette.ColorRole.Button: value.card_background,
            QPalette.ColorRole.ButtonText: value.text_primary,
            QPalette.ColorRole.Highlight: value.accent,
            QPalette.ColorRole.HighlightedText: "#ffffff",
            QPalette.ColorRole.Link: value.accent,
        }
        for role, color in roles.items():
            palette.setColor(role, QColor(color))
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.Text,
            QColor(value.text_disabled),
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.ButtonText,
            QColor(value.text_disabled),
        )
        return palette
