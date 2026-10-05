"""生成 FormulaSnip 的 Windows ICO 图标。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets" / "FormulaSnip.ico"


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        Path("C:/Windows/Fonts/cambria.ttc"),
        Path("C:/Windows/Fonts/seguisym.ttf"),
    ):
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((8, 8, 248, 248), radius=58, fill="#4f46e5")
    draw.rounded_rectangle((22, 22, 234, 234), radius=46, outline="#7770ef", width=3)

    symbol = "∑"
    font = load_font(150)
    box = draw.textbbox((0, 0), symbol, font=font)
    width = box[2] - box[0]
    height = box[3] - box[1]
    x = (256 - width) // 2
    y = (256 - height) // 2 - box[1] - 2
    draw.text((x, y), symbol, font=font, fill="white")

    canvas.save(
        OUTPUT,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"已生成应用图标：{OUTPUT}")


if __name__ == "__main__":
    main()

