"""使用真实 Pix2Text 模型验证完整识别流程。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IMAGE = ROOT / "test_data" / "simple_formula.png"

# 允许按 README 直接执行 ``python scripts\smoke_recognizer.py``。
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    # 验证期间把模型缓存留在项目内，便于检查且不污染其他用户目录。
    os.environ.setdefault("FORMULASNIP_DATA_DIR", str(ROOT / ".runtime"))
    from formulasnip.services.recognizer import FormulaRecognizer

    image_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_IMAGE
    if not image_path.exists():
        print(f"测试图不存在：{image_path}")
        return 2

    print("正在加载 Pix2Text 模型并识别，首次运行会下载模型…")
    recognizer = FormulaRecognizer()
    latex = recognizer.recognize_bytes(image_path.read_bytes())
    print(f"识别结果：{latex}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
