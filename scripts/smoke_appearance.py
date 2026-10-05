"""使用临时用户目录离屏渲染外观页面，避免修改真实设置。"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PIL import Image, ImageDraw
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication

from formulasnip.appearance.models import AppearanceSettings
from formulasnip.main_window import MainWindow


def create_background(path: Path) -> None:
    image = Image.new("RGB", (1600, 900), "#16253f")
    draw = ImageDraw.Draw(image)
    for index in range(0, 1600, 80):
        color = (45 + index // 30, 70, 125)
        draw.ellipse((index - 260, 120, index + 380, 760), fill=color)
    image.save(path, "PNG")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".runtime/appearance-smoke.png"),
    )
    parser.add_argument("--mode", choices=("light", "dark"), default="dark")
    parser.add_argument("--background-opacity", type=int, default=34)
    parser.add_argument("--overlay", type=int, default=38)
    parser.add_argument("--card-opacity", type=int, default=60)
    parser.add_argument(
        "--page",
        choices=("recognition", "history", "settings"),
        default="settings",
    )
    args = parser.parse_args()
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory(prefix="FormulaSnip-appearance-") as temp:
        data_root = Path(temp) / "FormulaSnip"
        source = Path(temp) / "background.png"
        create_background(source)
        formula = Path(temp) / "formula.png"
        formula_image = Image.new("RGB", (1000, 440), "white")
        formula_draw = ImageDraw.Draw(formula_image)
        formula_draw.text((245, 190), "x^2 + y^2 = z^2", fill="#111827")
        formula_image.save(formula, "PNG")
        window = MainWindow(data_root=data_root)
        managed = window._background_manager.import_background(source)
        window._apply_appearance(
            AppearanceSettings(
                theme_mode=args.mode,
                accent_color="#7c5cc4",
                background_enabled=True,
                background_path=managed,
                background_mode="cover",
                background_opacity=args.background_opacity,
                background_overlay=args.overlay,
                background_blur_enabled=True,
                background_blur_radius=6,
                card_opacity=args.card_opacity,
            )
        )
        window.appearance_page.set_settings(window._appearance_settings)
        if args.page == "recognition":
            window.tabs.setCurrentIndex(0)
            window.image_preview.set_source_pixmap(QPixmap(str(formula)))
            window.result_edit.setPlainText(r"x^2 + y^2 = z^2")
        elif args.page == "history" and window.history_page is not None:
            window.tabs.setCurrentIndex(1)
        else:
            window.tabs.setCurrentIndex(window.tabs.count() - 1)
        window.resize(1200, 850)
        window.show()
        for _index in range(8):
            app.processEvents()

        target_index = window.tabs.currentIndex()
        for width, height in ((980, 660), (1440, 900), (1200, 850)):
            window.resize(width, height)
            for _index in range(3):
                app.processEvents()
        for index in range(window.tabs.count()):
            window.tabs.setCurrentIndex(index)
            app.processEvents()
        window.tabs.setCurrentIndex(target_index)
        app.processEvents()

        assert window.settings_tabs.tabText(0) == "外观"
        assert window._image_bytes is None
        assert window._recognition_thread.isRunning()
        if not window.grab().save(str(output), "PNG"):
            raise RuntimeError(f"无法保存外观冒烟截图：{output}")
        window.close()
        app.processEvents()

    print(f"外观离屏渲染、resize 与 Tab 切换通过：{output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
