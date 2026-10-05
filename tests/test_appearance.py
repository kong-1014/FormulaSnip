"""外观配置、主题和背景生命周期测试；全部使用 pytest 临时目录。"""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PIL import Image
from PySide6.QtCore import QSettings, QSize
from PySide6.QtWidgets import QApplication

from formulasnip.appearance.background_manager import (
    BackgroundImageError,
    BackgroundManager,
)
from formulasnip.appearance.background_widget import scaled_background_rect
from formulasnip.appearance.models import AppearanceSettings, DEFAULT_ACCENT
from formulasnip.appearance.palette import build_palette
from formulasnip.appearance.theme_manager import ThemeManager
from formulasnip.main_window import MainWindow
from formulasnip.settings import HistorySettings, SettingsStore


@pytest.fixture(scope="module")
def application() -> QApplication:
    return QApplication.instance() or QApplication([])


def make_image(path: Path, image_format: str, size: tuple[int, int] = (640, 360)) -> None:
    image = Image.new("RGB", size, (72, 118, 168))
    image.save(path, image_format)


def test_default_appearance_configuration(tmp_path: Path) -> None:
    value = SettingsStore(tmp_path / "FormulaSnip").load_appearance()

    assert value == AppearanceSettings()
    assert value.background_enabled is False


def test_accent_color_is_saved_and_reloaded(tmp_path: Path) -> None:
    root = tmp_path / "FormulaSnip"
    store = SettingsStore(root)
    store.save_appearance(AppearanceSettings(accent_color="#2583c9"))

    assert SettingsStore(root).load_appearance().accent_color == "#2583c9"


def test_all_appearance_fields_survive_restart(tmp_path: Path) -> None:
    root = tmp_path / "FormulaSnip"
    expected = AppearanceSettings(
        theme_mode="dark",
        accent_color="#c45b8f",
        background_enabled=True,
        background_path="appearance/backgrounds/background.png",
        background_mode="contain",
        background_opacity=68,
        background_overlay=31,
        background_blur_enabled=True,
        background_blur_radius=17,
        card_opacity=73,
    )
    SettingsStore(root).save_appearance(expected)

    assert SettingsStore(root).load_appearance() == expected


def test_light_and_dark_palettes_use_selected_accent() -> None:
    light = build_palette("light", "#168f88", 60)
    dark = build_palette("dark", "#168f88", 60)

    assert light.mode == "light"
    assert dark.mode == "dark"
    assert light.accent == dark.accent == "#168f88"
    assert light.window_background != dark.window_background
    assert light.glass_panel == "rgba(255, 255, 255, 153)"
    assert dark.glass_panel == "rgba(20, 25, 35, 153)"
    assert light.glass_editor != light.glass_panel


def test_theme_manager_switches_without_recreating_application(
    application: QApplication,
) -> None:
    manager = ThemeManager(application)

    manager.apply(AppearanceSettings(theme_mode="light", accent_color="#c8792a"))
    assert manager.resolved_mode == "light"
    manager.apply(AppearanceSettings(theme_mode="dark", accent_color="#c8792a"))
    assert manager.resolved_mode == "dark"
    assert manager.palette.accent == "#c8792a"


def test_valid_custom_color_is_normalized() -> None:
    assert AppearanceSettings(accent_color="#ABCDEF").normalized().accent_color == "#abcdef"


def test_invalid_color_and_modes_fall_back_to_defaults() -> None:
    value = AppearanceSettings(
        theme_mode="broken",
        accent_color="not-a-color",
        background_mode="unknown",
    ).normalized()

    assert value.theme_mode == "system"
    assert value.accent_color == DEFAULT_ACCENT
    assert value.background_mode == "cover"


@pytest.mark.parametrize(
    ("suffix", "image_format"),
    [(".png", "PNG"), (".jpg", "JPEG"), (".webp", "WEBP")],
)
def test_supported_background_images_are_imported(
    tmp_path: Path, suffix: str, image_format: str
) -> None:
    source = tmp_path / f"source{suffix}"
    make_image(source, image_format)
    manager = BackgroundManager(tmp_path / "data")

    relative = manager.import_background(source)
    managed = manager.resolve(relative)

    assert managed is not None and managed.is_file()
    assert managed.parent == manager.backgrounds_dir
    assert not manager.render_image(relative).isNull()


def test_corrupt_background_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "broken.png"
    source.write_bytes(b"not an image")
    manager = BackgroundManager(tmp_path / "data")

    with pytest.raises(BackgroundImageError, match="损坏|格式无效"):
        manager.import_background(source)


def test_missing_background_source_is_rejected(tmp_path: Path) -> None:
    manager = BackgroundManager(tmp_path / "data")

    with pytest.raises(BackgroundImageError, match="不存在"):
        manager.import_background(tmp_path / "missing.jpg")


def test_managed_background_survives_original_deletion(tmp_path: Path) -> None:
    source = tmp_path / "wallpaper.png"
    make_image(source, "PNG")
    manager = BackgroundManager(tmp_path / "data")
    relative = manager.import_background(source)
    source.unlink()

    assert manager.resolve(relative).is_file()  # type: ignore[union-attr]
    assert not manager.render_image(relative).isNull()


def test_replacing_background_removes_only_old_managed_copy(tmp_path: Path) -> None:
    first_source = tmp_path / "first.png"
    second_source = tmp_path / "second.png"
    make_image(first_source, "PNG")
    make_image(second_source, "PNG")
    manager = BackgroundManager(tmp_path / "data")
    first = manager.import_background(first_source)
    first_managed = manager.resolve(first)

    second = manager.import_background(second_source, first)

    assert first_source.is_file() and second_source.is_file()
    assert first_managed is not None and not first_managed.exists()
    assert manager.resolve(second).is_file()  # type: ignore[union-attr]


def test_remove_background_preserves_user_original(tmp_path: Path) -> None:
    source = tmp_path / "original.png"
    make_image(source, "PNG")
    manager = BackgroundManager(tmp_path / "data")
    relative = manager.import_background(source)
    managed = manager.resolve(relative)

    manager.remove_background(relative)

    assert source.is_file()
    assert managed is not None and not managed.exists()


def test_missing_managed_background_returns_null_image(tmp_path: Path) -> None:
    manager = BackgroundManager(tmp_path / "data")

    assert manager.render_image("appearance/backgrounds/missing.png").isNull()


def test_cover_scaling_preserves_ratio_and_crops() -> None:
    rect = scaled_background_rect(QSize(1600, 900), QSize(800, 800), "cover")

    assert rect.height() == pytest.approx(800)
    assert rect.width() == pytest.approx(1422.222, rel=1e-3)
    assert rect.left() < 0


def test_contain_scaling_preserves_ratio_and_fits() -> None:
    rect = scaled_background_rect(QSize(1600, 900), QSize(800, 800), "contain")

    assert rect.width() == pytest.approx(800)
    assert rect.height() == pytest.approx(450)
    assert rect.top() == pytest.approx(175)


def test_numeric_boundaries_are_clamped() -> None:
    value = AppearanceSettings(
        background_opacity=999,
        background_overlay=-4,
        background_blur_radius=100,
        card_opacity=3,
    ).normalized()

    assert value.background_opacity == 100
    assert value.background_overlay == 0
    assert value.background_blur_radius == 30
    assert value.card_opacity == 30


def test_card_opacity_upper_boundary_is_clamped() -> None:
    assert AppearanceSettings(card_opacity=1000).normalized().card_opacity == 95


def test_blurred_image_is_cached_and_readable(tmp_path: Path) -> None:
    source = tmp_path / "blur.png"
    make_image(source, "PNG", (900, 600))
    manager = BackgroundManager(tmp_path / "data")
    relative = manager.import_background(source)

    first = manager.render_image(relative, 12)
    second = manager.render_image(relative, 12)

    assert not first.isNull()
    assert first.size() == second.size()


def test_reset_defaults_preserves_background_copy_reference(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "FormulaSnip")
    store.save_appearance(
        AppearanceSettings(
            theme_mode="dark",
            accent_color="#c34f4f",
            background_enabled=True,
            background_path="appearance/backgrounds/keep.png",
            background_blur_enabled=True,
        )
    )

    value = store.reset_appearance()

    assert value.theme_mode == "system"
    assert value.accent_color == DEFAULT_ACCENT
    assert value.background_enabled is False
    assert value.background_path == "appearance/backgrounds/keep.png"


def test_old_settings_without_appearance_are_compatible(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "FormulaSnip")
    store.save_history(HistorySettings(auto_save=False, max_records=42))

    assert store.load_appearance() == AppearanceSettings()
    assert store.load_history().max_records == 42


def test_corrupt_ini_values_fall_back_safely(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "FormulaSnip")
    ini = QSettings(str(store.path), QSettings.Format.IniFormat)
    ini.setValue("appearance/accent_color", "definitely-invalid")
    ini.setValue("appearance/background_opacity", "not-a-number")
    ini.setValue("appearance/background_path", r"C:\Users\someone\wallpaper.jpg")
    ini.sync()

    value = store.load_appearance()

    assert value.accent_color == DEFAULT_ACCENT
    assert value.background_opacity == 25
    assert value.background_path == ""


def test_missing_user_data_directory_is_created(tmp_path: Path) -> None:
    root = tmp_path / "missing" / "nested" / "FormulaSnip"

    manager = BackgroundManager(root)
    store = SettingsStore(root)

    assert manager.backgrounds_dir.is_dir()
    assert manager.cache_dir.is_dir()
    assert store.path.parent.is_dir()


def test_main_window_has_settings_appearance_page_and_keeps_ocr_state(
    tmp_path: Path, application: QApplication
) -> None:
    window = MainWindow(data_root=tmp_path / "FormulaSnip")
    window._busy = True
    thread = window._recognition_thread

    window._apply_appearance(
        AppearanceSettings(theme_mode="dark", accent_color="#7c5cc4")
    )

    assert window.tabs.tabText(window.tabs.count() - 1) == "设置"
    assert window.settings_tabs.tabText(0) == "外观"
    assert window._image_bytes is None
    assert window._busy is True
    assert thread.isRunning()
    assert window.appearance_page.card_opacity_slider.minimum() == 30
    assert window.appearance_page.card_opacity_slider.maximum() == 95
    assert window.result_edit.viewport().property("glassRole") == "editor"
    assert window.history_page is not None
    assert window.history_page.list_widget.viewport().property("glassRole") == "list"
    window._busy = False
    window.close()
    application.processEvents()
