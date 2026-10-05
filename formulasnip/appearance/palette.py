"""由明暗模式和主题色生成语义化颜色。"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QColor

from formulasnip.appearance.models import normalize_color


ACCENT_PRESETS: dict[str, str] = {
    "默认蓝": "#4f46e5",
    "天蓝": "#2583c9",
    "紫色": "#7c5cc4",
    "粉色": "#c45b8f",
    "青绿色": "#168f88",
    "绿色": "#3b8f55",
    "橙色": "#c8792a",
    "红色": "#c34f4f",
}


def _mix(first: str, second: str, amount: float) -> str:
    a = QColor(first)
    b = QColor(second)
    ratio = max(0.0, min(1.0, amount))
    color = QColor(
        round(a.red() * (1 - ratio) + b.red() * ratio),
        round(a.green() * (1 - ratio) + b.green() * ratio),
        round(a.blue() * (1 - ratio) + b.blue() * ratio),
    )
    return color.name(QColor.NameFormat.HexRgb)


def rgba(value: str, alpha: int) -> str:
    color = QColor(value)
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {max(0, min(255, alpha))})"


@dataclass(frozen=True, slots=True)
class ThemePalette:
    mode: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    accent_border: str
    window_background: str
    panel_background: str
    card_background: str
    input_background: str
    text_primary: str
    text_secondary: str
    text_disabled: str
    border: str
    divider: str
    success: str
    warning: str
    error: str
    selection: str
    image_surface: str
    tab_background: str
    button_hover: str
    button_pressed: str
    glass_panel: str
    glass_panel_hover: str
    glass_editor: str
    glass_border: str
    glass_overlay: str

    @property
    def is_dark(self) -> bool:
        return self.mode == "dark"


def build_palette(
    mode: str, accent_color: str, card_opacity: int = 60
) -> ThemePalette:
    dark = mode == "dark"
    accent = normalize_color(accent_color)
    opacity = max(30, min(95, int(card_opacity)))
    panel_alpha = round(255 * opacity / 100)
    hover_alpha = round(255 * min(100, opacity + 8) / 100)
    editor_alpha = round(255 * min(98, max(72, opacity + 15)) / 100)
    if dark:
        accent_hover = _mix(accent, "#ffffff", 0.18)
        accent_pressed = _mix(accent, "#000000", 0.12)
        return ThemePalette(
            mode="dark",
            accent=accent,
            accent_hover=accent_hover,
            accent_pressed=accent_pressed,
            accent_soft=rgba(accent, 46),
            accent_border=rgba(accent, 118),
            window_background="#111827",
            panel_background=rgba("#182233", 242),
            card_background=rgba("#1f2937", 238),
            input_background=rgba("#111827", 230),
            text_primary="#f3f4f6",
            text_secondary="#aeb8c8",
            text_disabled="#6b7280",
            border="#3b4658",
            divider="#303b4c",
            success="#45b97c",
            warning="#e4a84e",
            error="#ef7772",
            selection=rgba(accent, 92),
            image_surface=rgba(
                "#0f141e", round(255 * max(35, opacity - 15) / 100)
            ),
            tab_background=rgba("#141923", round(255 * max(30, opacity - 14) / 100)),
            button_hover=rgba("#283548", hover_alpha),
            button_pressed=rgba("#354257", min(255, hover_alpha + 18)),
            glass_panel=rgba("#141923", panel_alpha),
            glass_panel_hover=rgba("#1d2736", hover_alpha),
            glass_editor=rgba("#0f141e", editor_alpha),
            glass_border=rgba("#e7edf7", 48),
            glass_overlay=rgba("#0f172a", min(230, panel_alpha + 28)),
        )

    accent_hover = _mix(accent, "#000000", 0.12)
    accent_pressed = _mix(accent, "#000000", 0.22)
    return ThemePalette(
        mode="light",
        accent=accent,
        accent_hover=accent_hover,
        accent_pressed=accent_pressed,
        accent_soft=rgba(accent, 24),
        accent_border=rgba(accent, 72),
        window_background="#f5f7fb",
        panel_background=rgba("#f8fafc", 244),
        card_background=rgba("#ffffff", 242),
        input_background=rgba("#ffffff", 248),
        text_primary="#172033",
        text_secondary="#667085",
        text_disabled="#98a2b3",
        border="#d0d5dd",
        divider="#e4e7ec",
        success="#067647",
        warning="#b56a10",
        error="#b42318",
        selection=rgba(accent, 48),
        image_surface=rgba(
            "#ffffff", round(255 * max(35, opacity - 15) / 100)
        ),
        tab_background=rgba(
            "#ffffff", round(255 * max(30, opacity - 14) / 100)
        ),
        button_hover=rgba("#ffffff", hover_alpha),
        button_pressed=rgba("#eef2f6", min(255, hover_alpha + 18)),
        glass_panel=rgba("#ffffff", panel_alpha),
        glass_panel_hover=rgba("#ffffff", hover_alpha),
        glass_editor=rgba("#ffffff", editor_alpha),
        glass_border=rgba("#ffffff", 156),
        glass_overlay=rgba("#ffffff", min(242, panel_alpha + 30)),
    )
