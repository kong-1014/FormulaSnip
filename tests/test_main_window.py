"""主窗口最小交互测试。"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from formulasnip.main_window import MainWindow


def test_image_encoding() -> None:
    app = QApplication.instance() or QApplication([])
    image = QImage(80, 40, QImage.Format.Format_RGB32)
    image.fill("white")

    encoded = MainWindow._encode_png(image)

    assert app is not None
    assert encoded.startswith(b"\x89PNG")


def test_ctrl_v_clipboard_image_flow_is_preserved(
    tmp_path, monkeypatch
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(data_root=tmp_path / "FormulaSnip")
    image = QImage(80, 40, QImage.Format.Format_RGB32)
    image.fill("white")
    QApplication.clipboard().setImage(image)
    # 此测试只验证剪贴板到主界面的原有链路，真实识别由 smoke_history.py 覆盖。
    monkeypatch.setattr(window, "start_recognition", lambda: None)

    window.paste_image()

    assert window._image_bytes is not None
    assert window._image_source == "剪贴板粘贴"
    window.close()
    app.processEvents()


def test_copy_latex_flow_is_preserved(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(data_root=tmp_path / "FormulaSnip")
    window.result_edit.setPlainText(r"\frac{a}{b}")

    window.copy_latex()

    assert QApplication.clipboard().text() == r"\frac{a}{b}"
    window.close()
    app.processEvents()


def test_author_label_is_visible(tmp_path) -> None:
    """正式界面应显示作者署名，且不占用主操作按钮区域。"""
    app = QApplication.instance() or QApplication([])
    window = MainWindow(data_root=tmp_path / "FormulaSnip")

    assert window.author_label.text() == "作者：安易李"
    assert window.author_label.objectName() == "authorLabel"
    assert not window.author_label.isHidden()

    window.close()
    app.processEvents()
