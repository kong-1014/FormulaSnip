"""Pix2Text 公式识别服务。

本模块不在导入阶段加载 Pix2Text。真正的模型导入、初始化和推理都由
``RecognitionWorker`` 所在的 QThread 执行，因此不会阻塞界面主线程。
"""

from __future__ import annotations

import io
import importlib
import importlib.machinery
import sys
import traceback
import types
from pathlib import Path
from typing import Any

from PIL import Image
from PySide6.QtCore import QObject, Signal, Slot

from formulasnip.runtime import configure_runtime_directories
from formulasnip.utils.latex import clean_latex


class FormulaRecognizer:
    """延迟加载、可重复使用的本地公式识别器。"""

    def __init__(self) -> None:
        self._engine: Any | None = None

    @property
    def is_loaded(self) -> bool:
        return self._engine is not None

    def _create_engine(self) -> Any:
        """按 Pix2Text 官方 LatexOCR API 初始化纯公式引擎。"""
        configure_runtime_directories()
        _install_frozen_runtime_packages()
        # 使用动态导入，让打包版可以跳过 Pix2Text 顶层包中与纯公式识别无关的
        # 版面、表格和普通文字 OCR 初始化。
        LatexOCR = importlib.import_module("pix2text.latex_ocr").LatexOCR

        # 第一阶段固定使用 CPU，兼容没有独立显卡的大多数 Windows 电脑。
        # 直接使用 Pix2Text 的纯公式组件，只加载 MFR 模型；不加载版面、表格、
        # 普通文字 OCR 和公式检测模型，首次启动更快、占用空间也更小。
        model_dir = _bundled_model_directory()
        engine_options: dict[str, Any] = {}
        if model_dir is not None:
            engine_options["model_dir"] = model_dir

        return LatexOCR(
            model_name="mfr-1.5",
            model_backend="onnx",
            device="cpu",
            **engine_options,
        )

    def recognize_bytes(self, image_bytes: bytes) -> str:
        """识别 PNG/JPEG 字节并返回清理后的 LaTeX。"""
        if not image_bytes:
            raise ValueError("图片数据为空，请重新选择或粘贴图片。")

        if self._engine is None:
            self._engine = self._create_engine()

        with Image.open(io.BytesIO(image_bytes)) as source:
            image = source.convert("RGB")
            # LatexOCR 官方接口返回 {"text": "...", "score": ...}。
            result = self._engine.recognize(image)

        if isinstance(result, dict):
            result = result.get("text", "")

        latex = clean_latex(result)
        if not latex:
            raise RuntimeError("没有识别到公式，请换一张更清晰、留白更充足的图片。")
        return latex


class RecognitionWorker(QObject):
    """运行在后台 QThread 中的识别工作对象。"""

    started = Signal(str)
    succeeded = Signal(str)
    failed = Signal(str)

    def __init__(self, recognizer: FormulaRecognizer | None = None) -> None:
        super().__init__()
        self._recognizer = recognizer or FormulaRecognizer()

    @Slot(bytes)
    def recognize(self, image_bytes: bytes) -> None:
        """执行一次识别，并把结果通过信号送回界面线程。"""
        loading_model = not self._recognizer.is_loaded
        if loading_model:
            self.started.emit("首次使用：正在加载本地模型，可能需要几分钟…")
        else:
            self.started.emit("正在识别公式…")

        try:
            latex = self._recognizer.recognize_bytes(image_bytes)
        except Exception as exc:  # 界面层必须兜住第三方模型的所有异常
            traceback.print_exc()
            self.failed.emit(_friendly_error(exc))
            return

        self.succeeded.emit(latex)


def _friendly_error(exc: Exception) -> str:
    """把常见技术异常转换成用户容易理解的中文信息。"""
    detail = str(exc).strip()
    lowered = detail.lower()

    if isinstance(exc, (OSError, UnidentifiedImageError)):
        return "无法读取这张图片，请确认文件没有损坏，并使用 PNG 或 JPG 格式。"
    if "download" in lowered or "connection" in lowered or "network" in lowered:
        return "本地模型尚未下载完成。首次使用请保持网络畅通，然后重新识别。"
    if "no module named" in lowered:
        return "识别组件安装不完整，请按 README 重新安装 requirements.txt。"
    if isinstance(exc, ValueError) and detail:
        return detail
    if detail:
        return f"识别失败：{detail}"
    return "识别失败，请换一张更清晰的公式图片后重试。"


# 仅用于类型判断，放在末尾可以保持上方逻辑更易读。
from PIL import UnidentifiedImageError  # noqa: E402


def _bundled_model_directory() -> Path | None:
    """返回 PyInstaller 成品内置的模型目录；源码运行时返回 ``None``。"""
    bundle_root = getattr(sys, "_MEIPASS", None)
    if not bundle_root:
        return None

    candidate = Path(bundle_root) / "models" / "mfr-1.5-onnx"
    required = (
        candidate / "config.json",
        candidate / "encoder_model.onnx",
        candidate / "decoder_model.onnx",
    )
    return candidate if all(path.is_file() for path in required) else None


def _install_frozen_runtime_packages() -> None:
    """为打包版注册轻量包入口，避免导入本阶段不需要的完整 OCR 链路。

    PyInstaller 会把 Pix2Text 和 CnOCR 的官方源码放进 ``runtime_sources``。
    这里只创建包对象，实际的 ``latex_ocr.py``、``utils.py`` 等仍由 Python
    从这些官方源码中按需导入。
    """
    bundle_root = getattr(sys, "_MEIPASS", None)
    if not bundle_root:
        return

    sources_root = Path(bundle_root) / "runtime_sources"
    for package_name in ("pix2text", "cnocr"):
        if package_name in sys.modules:
            continue

        package_dir = sources_root / package_name
        if not package_dir.is_dir():
            raise RuntimeError(f"打包文件不完整：缺少 {package_name} 运行源码。")

        package = types.ModuleType(package_name)
        package.__file__ = str(package_dir / "__init__.py")
        package.__package__ = package_name
        package.__path__ = [str(package_dir)]
        package_spec = importlib.machinery.ModuleSpec(
            package_name,
            loader=None,
            is_package=True,
        )
        package_spec.submodule_search_locations = [str(package_dir)]
        package.__spec__ = package_spec
        sys.modules[package_name] = package
