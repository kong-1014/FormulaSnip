# -*- mode: python ; coding: utf-8 -*-
"""FormulaSnip 的 PyInstaller onedir 打包配置。"""

import os
import shutil
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules, get_package_paths


datas = []
binaries = []
hiddenimports = []

# 收集依赖时也使用工作区内的缓存目录，避免构建机用户目录权限问题。
build_runtime = Path(".build_runtime").resolve()
for variable, relative in {
    "MPLCONFIGDIR": "matplotlib",
    "YOLO_CONFIG_DIR": "ultralytics",
    "PIX2TEXT_HOME": "pix2text",
    "CNOCR_HOME": "cnocr",
    "CNSTD_HOME": "cnstd",
}.items():
    directory = build_runtime / relative
    directory.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault(variable, str(directory))

# Pix2Text 及其模型运行依赖包含动态导入和包内配置文件。
for package in ("pix2text", "cnocr", "cnstd", "rapidocr", "optimum", "transformers"):
    package_datas, package_binaries, package_hidden = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden

hiddenimports += collect_submodules("onnxruntime")

# 纯公式识别只需要 Pix2Text/CnOCR 的少量官方源码。运行时按需导入这些文件，
# 避免执行两个包的顶层 __init__，从而不加载无关的版面分析和文字 OCR 链路。
filtered_sources_root = build_runtime / "runtime_sources"
if filtered_sources_root.exists():
    shutil.rmtree(filtered_sources_root)

for package_name in ("pix2text", "cnocr"):
    _, package_root = get_package_paths(package_name)
    filtered_package_root = filtered_sources_root / package_name
    shutil.copytree(
        package_root,
        filtered_package_root,
        ignore=shutil.ignore_patterns(
            "__pycache__",
            "*.pyc",
            "*.pyo",
            ".git",
            ".github",
            "tests",
            "test",
            "docs",
            "examples",
        ),
    )
    datas.append(
        (str(filtered_package_root), f"runtime_sources/{package_name}")
    )

# 把已校验的开源 MFR 模型放入成品，最终用户无需首次联网下载。
model_dir = Path(".runtime/models/pix2text/1.1/mfr-1.5-onnx").resolve()
if not model_dir.is_dir():
    raise FileNotFoundError(f"Bundled MFR model was not found: {model_dir}")
datas.append((str(model_dir), "models/mfr-1.5-onnx"))

a = Analysis(
    ["run.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=["hooks"],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "IPython",
        "jupyter",
        "matplotlib.tests",
        "numpy.tests",
        "pandas.tests",
        "pytest",
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FormulaSnip",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/FormulaSnip.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="FormulaSnip",
)
