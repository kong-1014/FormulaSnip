"""第三方识别组件的运行目录配置。"""

from __future__ import annotations

import os
from pathlib import Path


def configure_runtime_directories() -> Path:
    """为模型、绘图库和 Ultralytics 准备统一的可写目录。

    正常安装后使用 ``%LOCALAPPDATA%\\FormulaSnip``。测试或便携场景可以通过
    ``FORMULASNIP_DATA_DIR`` 指定其他目录。
    """
    configured = os.getenv("FORMULASNIP_DATA_DIR")
    if configured:
        base_dir = Path(configured).expanduser()
    else:
        local_app_data = os.getenv("LOCALAPPDATA")
        if local_app_data:
            base_dir = Path(local_app_data) / "FormulaSnip"
        else:
            base_dir = Path.home() / "AppData" / "Local" / "FormulaSnip"

    directories = {
        "PIX2TEXT_HOME": base_dir / "models" / "pix2text",
        "CNOCR_HOME": base_dir / "models" / "cnocr",
        "CNSTD_HOME": base_dir / "models" / "cnstd",
        "HF_HOME": base_dir / "models" / "huggingface",
        "MPLCONFIGDIR": base_dir / "cache" / "matplotlib",
        "YOLO_CONFIG_DIR": base_dir / "cache" / "ultralytics",
    }
    base_dir.mkdir(parents=True, exist_ok=True)
    for variable, directory in directories.items():
        directory.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault(variable, str(directory))

    # 避免打包应用中 tokenizer 再创建额外线程并输出无关警告。
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    return base_dir

