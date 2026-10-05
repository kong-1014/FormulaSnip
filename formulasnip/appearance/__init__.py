"""FormulaSnip 外观系统。"""

from formulasnip.appearance.background_manager import (
    BackgroundImageError,
    BackgroundManager,
)
from formulasnip.appearance.models import AppearanceSettings
from formulasnip.appearance.palette import ACCENT_PRESETS, ThemePalette
from formulasnip.appearance.theme_manager import ThemeManager

__all__ = [
    "ACCENT_PRESETS",
    "AppearanceSettings",
    "BackgroundImageError",
    "BackgroundManager",
    "ThemeManager",
    "ThemePalette",
]
