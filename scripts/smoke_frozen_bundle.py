"""使用最终 PyInstaller 目录中的源码与模型执行真实识别验收。"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# 冒烟测试会直接导入 dist 内的运行时源码；禁止写入 __pycache__，保持发布目录干净。
sys.dont_write_bytecode = True


ROOT = Path(__file__).resolve().parents[1]
BUNDLE_ROOT = ROOT / "dist" / "FormulaSnip" / "_internal"
TEST_IMAGE = ROOT / "test_data" / "simple_formula.png"

# 直接从 scripts 目录运行时，显式加入项目根目录以导入应用模块。
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    required = (
        BUNDLE_ROOT / "runtime_sources" / "pix2text" / "latex_ocr.py",
        BUNDLE_ROOT / "runtime_sources" / "cnocr",
        BUNDLE_ROOT / "models" / "mfr-1.5-onnx" / "encoder_model.onnx",
        BUNDLE_ROOT / "models" / "mfr-1.5-onnx" / "decoder_model.onnx",
        TEST_IMAGE,
    )
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise FileNotFoundError("最终 onedir 缺少必要文件：\n" + "\n".join(missing))

    with tempfile.TemporaryDirectory(prefix="FormulaSnip-frozen-acceptance-") as temp:
        os.environ["FORMULASNIP_DATA_DIR"] = str(Path(temp) / "FormulaSnip")
        # 模拟 PyInstaller 的运行目录，使识别器只使用最终成品内的运行源码和模型。
        sys._MEIPASS = str(BUNDLE_ROOT)  # type: ignore[attr-defined]

        from formulasnip.services.recognizer import FormulaRecognizer

        latex = FormulaRecognizer().recognize_bytes(TEST_IMAGE.read_bytes())
        if not latex.strip():
            raise RuntimeError("最终 onedir 真实识别返回了空结果。")
        print(f"最终 onedir 真实识别结果：{latex}")
        print("过滤后运行源码与内置模型：通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
