"""历史记录设置的持久化。

使用用户数据目录中的 INI 文件，避免依赖 Windows 注册表，也方便备份和排错。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QSettings

from formulasnip.appearance.models import AppearanceSettings


@dataclass(slots=True)
class HistorySettings:
    auto_save: bool = True
    max_records: int = 500
    save_original: bool = True
    cleanup_on_exit: bool = True


class SettingsStore:
    """统一读取和保存历史、外观等应用设置。"""

    def __init__(self, data_root: Path) -> None:
        config_dir = Path(data_root) / "config"
        config_dir.mkdir(parents=True, exist_ok=True)
        self.path = config_dir / "settings.ini"

    def load_history(self) -> HistorySettings:
        settings = QSettings(str(self.path), QSettings.Format.IniFormat)
        return HistorySettings(
            auto_save=settings.value("history/auto_save", True, type=bool),
            max_records=max(
                1, min(10000, settings.value("history/max_records", 500, type=int))
            ),
            save_original=settings.value(
                "history/save_original", True, type=bool
            ),
            cleanup_on_exit=settings.value(
                "history/cleanup_on_exit", True, type=bool
            ),
        )

    def save_history(self, value: HistorySettings) -> None:
        settings = QSettings(str(self.path), QSettings.Format.IniFormat)
        settings.setValue("history/auto_save", value.auto_save)
        settings.setValue("history/max_records", max(1, min(10000, value.max_records)))
        settings.setValue("history/save_original", value.save_original)
        settings.setValue("history/cleanup_on_exit", value.cleanup_on_exit)
        settings.sync()

    def load_appearance(self) -> AppearanceSettings:
        settings = QSettings(str(self.path), QSettings.Format.IniFormat)
        value = AppearanceSettings(
            theme_mode=str(settings.value("appearance/theme_mode", "system")),
            accent_color=str(
                settings.value("appearance/accent_color", "#4f46e5")
            ),
            background_enabled=settings.value(
                "appearance/background_enabled", False, type=bool
            ),
            background_path=str(
                settings.value("appearance/background_path", "")
            ),
            background_mode=str(
                settings.value("appearance/background_mode", "cover")
            ),
            background_opacity=settings.value(
                "appearance/background_opacity", 25
            ),
            background_overlay=settings.value(
                "appearance/background_overlay", 42
            ),
            background_blur_enabled=settings.value(
                "appearance/background_blur_enabled", False, type=bool
            ),
            background_blur_radius=settings.value(
                "appearance/background_blur_radius", 8
            ),
            card_opacity=settings.value(
                "appearance/card_opacity", 60
            ),
        )
        return value.normalized()

    def save_appearance(self, value: AppearanceSettings) -> AppearanceSettings:
        normalized = value.normalized()
        settings = QSettings(str(self.path), QSettings.Format.IniFormat)
        settings.setValue("appearance/theme_mode", normalized.theme_mode)
        settings.setValue("appearance/accent_color", normalized.accent_color)
        settings.setValue(
            "appearance/background_enabled", normalized.background_enabled
        )
        settings.setValue("appearance/background_path", normalized.background_path)
        settings.setValue("appearance/background_mode", normalized.background_mode)
        settings.setValue(
            "appearance/background_opacity", normalized.background_opacity
        )
        settings.setValue(
            "appearance/background_overlay", normalized.background_overlay
        )
        settings.setValue(
            "appearance/background_blur_enabled",
            normalized.background_blur_enabled,
        )
        settings.setValue(
            "appearance/background_blur_radius",
            normalized.background_blur_radius,
        )
        settings.setValue("appearance/card_opacity", normalized.card_opacity)
        settings.sync()
        return normalized

    def reset_appearance(self) -> AppearanceSettings:
        current = self.load_appearance()
        defaults = AppearanceSettings.defaults_preserving_background(
            current.background_path
        )
        return self.save_appearance(defaults)
