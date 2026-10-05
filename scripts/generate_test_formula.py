"""生成一张无需联网的简单公式测试图。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "test_data" / "simple_formula.png"


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """优先使用 Windows 数学字体，找不到时使用 Pillow 默认字体。"""
    candidates = (
        Path("C:/Windows/Fonts/cambria.ttc"),
        Path("C:/Windows/Fonts/times.ttf"),
        Path("C:/Windows/Fonts/seguisym.ttf"),
    )
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (760, 220), "white")
    draw = ImageDraw.Draw(image)
    formula = "x² + y² = z²"
    font = load_font(76)
    box = draw.textbbox((0, 0), formula, font=font)
    width = box[2] - box[0]
    height = box[3] - box[1]
    position = ((image.width - width) // 2, (image.height - height) // 2 - box[1])
    draw.text(position, formula, font=font, fill="#111827")
    image.save(OUTPUT, format="PNG")
    print(f"已生成测试图：{OUTPUT}")


if __name__ == "__main__":
    main()

