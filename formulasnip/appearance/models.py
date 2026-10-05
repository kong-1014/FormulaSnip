"""外观配置模型与容错归一化。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QColor


THEME_MODES = ("system", "light", "dark")
BACKGROUND_MODES = ("cover", "contain", "stretch", "center", "tile")
DEFAULT_ACCENT = "#4f46e5"
DEFAULT_CARD_OPACITY = 60


def _clamp(value: object, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    return max(minimum, min(maximum, parsed))


def normalize_color(value: object) -> str:
    color = QColor(str(value or ""))
    if not color.isValid():
        return DEFAULT_ACCENT
    return color.name(QColor.NameFormat.HexRgb).lower()


def normalize_managed_path(value: object) -> str:
    text = str(value or "").strip().replace("\\", "/")
    if not text:
        return ""
    path = Path(text)
    if path.is_absolute() or ".." in path.parts:
        return ""
    if not text.startswith("appearance/backgrounds/"):
        return ""
    return text


@dataclass(slots=True)
class AppearanceSettings:
    theme_mode: str = "system"
    accent_color: str = DEFAULT_ACCENT
    background_enabled: bool = False
    background_path: str = ""
    background_mode: str = "cover"
    background_opacity: int = 25
    background_overlay: int = 42
    background_blur_enabled: bool = False
    background_blur_radius: int = 8
    card_opacity: int = DEFAULT_CARD_OPACITY

    def normalized(self) -> "AppearanceSettings":
        return AppearanceSettings(
            theme_mode=(
                self.theme_mode if self.theme_mode in THEME_MODES else "system"
            ),
            accent_color=normalize_color(self.accent_color),
            background_enabled=bool(self.background_enabled),
            background_path=normalize_managed_path(self.background_path),
            background_mode=(
                self.background_mode
                if self.background_mode in BACKGROUND_MODES
                else "cover"
            ),
            background_opacity=_clamp(self.background_opacity, 25, 0, 100),
            background_overlay=_clamp(self.background_overlay, 42, 0, 100),
            background_blur_enabled=bool(self.background_blur_enabled),
            background_blur_radius=_clamp(self.background_blur_radius, 8, 0, 30),
            card_opacity=_clamp(
                self.card_opacity, DEFAULT_CARD_OPACITY, 30, 95
            ),
        )

    @classmethod
    def defaults_preserving_background(cls, background_path: str = "") -> "AppearanceSettings":
        value = cls()
        value.background_path = normalize_managed_path(background_path)
        return value
