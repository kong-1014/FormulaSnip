"""自动缩放的公式图片预览组件。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QResizeEvent
from PySide6.QtWidgets import QLabel


class ImagePreview(QLabel):
    """保留原图，并在控件尺寸变化时等比例缩放。"""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("imagePreview")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(320, 320)
        self._source_pixmap: QPixmap | None = None
        self.clear_image()

    def set_source_pixmap(self, pixmap: QPixmap) -> None:
        self._source_pixmap = QPixmap(pixmap)
        self.setText("")
        self._refresh_scaled_pixmap()

    def clear_image(self) -> None:
        self._source_pixmap = None
        self.setPixmap(QPixmap())
        self.setText("尚未选择图片\n\n点击“选择图片”，或按 Ctrl+V 粘贴截图")

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh_scaled_pixmap()

    def _refresh_scaled_pixmap(self) -> None:
        if self._source_pixmap is None or self._source_pixmap.isNull():
            return
        target = self.contentsRect().size()
        target.setWidth(max(1, target.width() - 28))
        target.setHeight(max(1, target.height() - 28))
        scaled = self._source_pixmap.scaled(
            target,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setPixmap(scaled)

