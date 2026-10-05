"""识别服务测试：使用假引擎，避免单元测试下载大模型。"""

from __future__ import annotations

import io
import sys
from pathlib import Path

from PIL import Image

from formulasnip.services.recognizer import (
    FormulaRecognizer,
    _bundled_model_directory,
)


class FakeEngine:
    def __init__(self, result: str) -> None:
        self.result = result
        self.calls = 0

    def recognize(self, image: Image.Image) -> dict[str, object]:
        assert image.mode == "RGB"
        self.calls += 1
        return {"text": self.result, "score": 0.99}


def make_png_bytes() -> bytes:
    image = Image.new("RGBA", (40, 20), "white")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_recognize_bytes_uses_formula_api_and_cleans_result() -> None:
    recognizer = FormulaRecognizer()
    fake = FakeEngine("```latex\nx^2\n```")
    recognizer._engine = fake

    assert recognizer.recognize_bytes(make_png_bytes()) == "x^2"
    assert fake.calls == 1


def test_empty_image_data_has_clear_error() -> None:
    recognizer = FormulaRecognizer()

    try:
        recognizer.recognize_bytes(b"")
    except ValueError as exc:
        assert "图片数据为空" in str(exc)
    else:
        raise AssertionError("空图片数据应该抛出 ValueError")


def test_bundled_model_directory(monkeypatch, tmp_path: Path) -> None:
    model_dir = tmp_path / "models" / "mfr-1.5-onnx"
    model_dir.mkdir(parents=True)
    for name in ("config.json", "encoder_model.onnx", "decoder_model.onnx"):
        (model_dir / name).touch()
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)

    assert _bundled_model_directory() == model_dir
