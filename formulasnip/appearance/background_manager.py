"""用户背景文件的验证、私有复制、优化与模糊缓存。"""

from __future__ import annotations

import io
import shutil
import uuid
import warnings
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError
from PySide6.QtGui import QImage

from formulasnip.appearance.models import normalize_managed_path


class BackgroundImageError(ValueError):
    """用户背景无法安全导入。"""


class BackgroundManager:
    SUPPORTED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    MAX_FILE_BYTES = 50 * 1024 * 1024
    MAX_PIXELS = 100_000_000
    # 对桌面窗口而言 2560px 已足够清晰，可显著降低 4K/8K 图片模糊时的内存和 CPU 峰值。
    MAX_DISPLAY_EDGE = 2560

    def __init__(self, data_root: Path) -> None:
        self.data_root = Path(data_root).resolve()
        self.backgrounds_dir = self.data_root / "appearance" / "backgrounds"
        self.cache_dir = self.data_root / "appearance" / "cache"
        self.backgrounds_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._cache_key: tuple[str, int, int] | None = None
        self._cached_image = QImage()

    def import_background(self, source: Path | str, previous: str = "") -> str:
        path = Path(source)
        if not path.is_file():
            raise BackgroundImageError("所选背景图片不存在或已被移动。")
        suffix = path.suffix.lower()
        if suffix not in self.SUPPORTED_SUFFIXES:
            raise BackgroundImageError("仅支持 JPG、JPEG、PNG、WEBP 和 BMP 图片。")
        try:
            size = path.stat().st_size
        except OSError as exc:
            raise BackgroundImageError("无法读取所选图片的文件信息。") from exc
        if size <= 0 or size > self.MAX_FILE_BYTES:
            raise BackgroundImageError("背景图片为空或文件过大（最大支持 50 MB）。")

        image = self._open_validated(path)
        token = uuid.uuid4().hex
        managed = self.backgrounds_dir / f"background-{token}{suffix}"
        display = self.cache_dir / f"background-{token}.display.png"
        try:
            shutil.copy2(path, managed)
            self._save_optimized(image, display)
        except OSError as exc:
            managed.unlink(missing_ok=True)
            display.unlink(missing_ok=True)
            raise BackgroundImageError("无法把背景图片保存到 FormulaSnip 用户目录。") from exc

        relative = managed.relative_to(self.data_root).as_posix()
        if previous and previous != relative:
            try:
                self.remove_background(previous)
            except BackgroundImageError:
                # 新背景已经安全导入；旧副本被占用时宁可暂时保留，也不能破坏新设置。
                pass
        self.clear_cache()
        return relative

    def remove_background(self, relative_path: str) -> None:
        managed = self.resolve(relative_path)
        if managed is None:
            return
        display = self._display_path(managed)
        try:
            managed.unlink(missing_ok=True)
            display.unlink(missing_ok=True)
        except OSError as exc:
            raise BackgroundImageError(
                "背景副本正被其他程序占用，暂时无法移除，请稍后重试。"
            ) from exc
        self.clear_cache()

    def resolve(self, relative_path: str) -> Path | None:
        normalized = normalize_managed_path(relative_path)
        if not normalized:
            return None
        candidate = (self.data_root / normalized).resolve()
        try:
            candidate.relative_to(self.backgrounds_dir.resolve())
        except ValueError:
            return None
        return candidate

    def render_image(self, relative_path: str, blur_radius: int = 0) -> QImage:
        managed = self.resolve(relative_path)
        if managed is None or not managed.is_file():
            self.clear_cache()
            return QImage()
        radius = max(0, min(30, int(blur_radius)))
        try:
            stamp = managed.stat().st_mtime_ns
        except OSError:
            return QImage()
        key = (str(managed), stamp, radius)
        if key == self._cache_key and not self._cached_image.isNull():
            return QImage(self._cached_image)

        display = self._display_path(managed)
        try:
            if not display.is_file():
                self._save_optimized(self._open_validated(managed), display)
            with Image.open(display) as source:
                image = source.convert("RGBA")
                if radius:
                    image = image.filter(ImageFilter.GaussianBlur(radius=radius))
                buffer = io.BytesIO()
                image.save(buffer, "PNG", optimize=False)
            rendered = QImage.fromData(buffer.getvalue(), "PNG")
        except (OSError, UnidentifiedImageError, ValueError):
            self.clear_cache()
            return QImage()
        self._cache_key = key
        self._cached_image = rendered.copy()
        return QImage(self._cached_image)

    def clear_cache(self) -> None:
        self._cache_key = None
        self._cached_image = QImage()

    def _display_path(self, managed: Path) -> Path:
        return self.cache_dir / f"{managed.stem}.display.png"

    def _open_validated(self, path: Path) -> Image.Image:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(path) as probe:
                    probe.verify()
                with Image.open(path) as source:
                    image = ImageOps.exif_transpose(source)
                    image.load()
                    image = image.copy()
        except (OSError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
            raise BackgroundImageError("图片已损坏、格式无效或尺寸异常，无法作为背景。") from exc
        width, height = image.size
        if width < 1 or height < 1 or width * height > self.MAX_PIXELS:
            raise BackgroundImageError("背景图片尺寸异常或像素总量过大。")
        return image

    def _save_optimized(self, image: Image.Image, target: Path) -> None:
        value = image.convert("RGBA")
        value.thumbnail(
            (self.MAX_DISPLAY_EDGE, self.MAX_DISPLAY_EDGE),
            Image.Resampling.LANCZOS,
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        value.save(target, "PNG", optimize=True)
