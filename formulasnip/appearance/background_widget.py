"""只绘制应用背景的轻量 QWidget；不会参与 OCR 图像数据。"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPaintEvent, QPixmap, QResizeEvent
from PySide6.QtWidgets import QWidget

from formulasnip.appearance.background_manager import BackgroundManager
from formulasnip.appearance.models import AppearanceSettings
from formulasnip.appearance.palette import ThemePalette


def scaled_background_rect(image: QSize, viewport: QSize, mode: str) -> QRectF:
    if image.width() <= 0 or image.height() <= 0:
        return QRectF()
    width = max(1, viewport.width())
    height = max(1, viewport.height())
    if mode == "stretch":
        return QRectF(0, 0, width, height)
    if mode == "center" or mode == "tile":
        return QRectF(
            (width - image.width()) / 2,
            (height - image.height()) / 2,
            image.width(),
            image.height(),
        )
    x_scale = width / image.width()
    y_scale = height / image.height()
    scale = max(x_scale, y_scale) if mode == "cover" else min(x_scale, y_scale)
    target_width = image.width() * scale
    target_height = image.height() * scale
    return QRectF(
        (width - target_width) / 2,
        (height - target_height) / 2,
        target_width,
        target_height,
    )


class BackgroundWidget(QWidget):
    """缓存解码/模糊结果，仅在尺寸或配置变化时重建缩放像素图。"""

    def __init__(self, manager: BackgroundManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.settings = AppearanceSettings()
        self.palette: ThemePalette | None = None
        self._image = QImage()
        self._scaled_pixmap = QPixmap()
        self._scaled_key: tuple[object, ...] | None = None
        self.setAutoFillBackground(False)

    def apply_appearance(
        self, settings: AppearanceSettings, palette: ThemePalette
    ) -> None:
        self.settings = settings.normalized()
        self.palette = palette
        radius = (
            self.settings.background_blur_radius
            if self.settings.background_blur_enabled
            else 0
        )
        if self.settings.background_enabled and self.settings.background_path:
            self._image = self.manager.render_image(
                self.settings.background_path, radius
            )
        else:
            self._image = QImage()
        self._invalidate_scaled()
        self.update()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        self._invalidate_scaled()
        super().resizeEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        palette = self.palette
        base = palette.window_background if palette else "#f5f7fb"
        painter.fillRect(self.rect(), QColor(base))
        if self._image.isNull() or self.settings.background_opacity <= 0:
            return

        painter.save()
        painter.setClipRect(event.rect())
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(self.settings.background_opacity / 100.0)
        pixmap = self._background_pixmap()
        if self.settings.background_mode == "tile":
            painter.drawTiledPixmap(self.rect(), pixmap)
        else:
            target = scaled_background_rect(
                pixmap.size(), self.size(), self.settings.background_mode
            )
            painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
        painter.restore()

        if self.settings.background_overlay > 0:
            overlay = QColor("#0f172a" if palette and palette.is_dark else "#ffffff")
            overlay.setAlpha(round(255 * self.settings.background_overlay / 100))
            painter.fillRect(self.rect(), overlay)

    def _background_pixmap(self) -> QPixmap:
        key = (
            self.size().width(),
            self.size().height(),
            self.settings.background_mode,
            self._image.cacheKey(),
        )
        if key == self._scaled_key and not self._scaled_pixmap.isNull():
            return self._scaled_pixmap
        source = QPixmap.fromImage(self._image)
        mode = self.settings.background_mode
        if mode in {"cover", "contain", "stretch"}:
            rect = scaled_background_rect(source.size(), self.size(), mode)
            source = source.scaled(
                max(1, round(rect.width())),
                max(1, round(rect.height())),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        self._scaled_pixmap = source
        self._scaled_key = key
        return self._scaled_pixmap

    def _invalidate_scaled(self) -> None:
        self._scaled_key = None
        self._scaled_pixmap = QPixmap()
