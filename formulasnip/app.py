"""创建并启动 Qt 应用。"""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication

from formulasnip import __version__
from formulasnip.main_window import MainWindow
from formulasnip.styles import APP_STYLE


def create_app_icon() -> QIcon:
    """用 Qt 绘制简单图标，避免程序依赖外部图标文件。"""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#4f46e5"))
    painter.drawRoundedRect(2, 2, 60, 60, 15, 15)

    painter.setPen(QPen(QColor("#ffffff"), 4))
    font = painter.font()
    font.setFamily("Cambria Math")
    font.setPointSize(23)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "∑")
    painter.end()
    return QIcon(pixmap)


def main() -> int:
    """应用主函数。"""
    app = QApplication(sys.argv)
    app.setApplicationName("FormulaSnip")
    app.setOrganizationName("FormulaSnip")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    app.setWindowIcon(create_app_icon())
    app.setStyleSheet(APP_STYLE)

    window = MainWindow()
    window.show()
    return app.exec()
