"""使用真实 Pix2Text 模型验证“识别成功 → 入库 → 重启仍存在”。

脚本默认使用临时用户数据目录，不会读写真实用户的历史数据库。
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from formulasnip.main_window import MainWindow
from formulasnip.runtime import configure_runtime_directories


MODEL_HOME = PROJECT_ROOT / ".runtime" / "models" / "pix2text"
TEST_IMAGE = PROJECT_ROOT / "test_data" / "simple_formula.png"


def wait_until(app: QApplication, condition, timeout: float = 300.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return
        time.sleep(0.05)
    raise TimeoutError("等待历史记录验收条件超时。")


def main() -> int:
    os.environ["PIX2TEXT_HOME"] = str(MODEL_HOME)
    app = QApplication.instance() or QApplication([])

    with tempfile.TemporaryDirectory(prefix="FormulaSnip-history-acceptance-") as temp:
        data_root = Path(temp) / "FormulaSnip"
        os.environ["FORMULASNIP_DATA_DIR"] = str(data_root)
        configure_runtime_directories()
        image = QImage(str(TEST_IMAGE))
        if image.isNull():
            raise RuntimeError(f"无法读取测试图片：{TEST_IMAGE}")

        first = MainWindow(data_root=data_root)
        recognition_errors: list[str] = []
        first._recognition_worker.failed.connect(recognition_errors.append)
        first._accept_image(image, TEST_IMAGE.name, "上传图片")
        wait_until(
            app,
            lambda: (
                bool(recognition_errors)
                or (
                    not first._busy
                    and first._history_service is not None
                    and first._history_service.repository.count() == 1
                )
            ),
        )
        if recognition_errors:
            raise RuntimeError(recognition_errors[0])
        first_record = first._history_service.query().records[0]  # type: ignore[union-attr]
        latex = first.result_edit.toPlainText().strip()
        assert latex
        assert first_record.latex == latex
        assert first_record.source == "上传图片"
        assert first._history_service.read_original(first_record)  # type: ignore[union-attr]
        first.close()
        app.processEvents()

        # 用相同用户数据目录创建全新窗口，模拟关闭并重新打开应用。
        second = MainWindow(data_root=data_root)
        wait_until(
            app,
            lambda: (
                second._history_service is not None
                and second._history_service.repository.count() == 1
            ),
            timeout=10,
        )
        reopened = second._history_service.get(first_record.id)  # type: ignore[union-attr]
        assert reopened is not None
        image_bytes = second._history_service.read_original(reopened)  # type: ignore[union-attr]
        assert image_bytes
        history_page = second.history_page
        assert history_page is not None
        wait_until(app, lambda: history_page.list_widget.count() == 1, timeout=10)
        history_page.list_widget.setCurrentRow(0)
        wait_until(app, lambda: history_page._selected_image is not None, timeout=10)

        history_page.copy_selected()
        assert QApplication.clipboard().text() == latex

        history_page.toggle_favorite()
        wait_until(
            app,
            lambda: bool(second._history_service.get(first_record.id).is_favorite),  # type: ignore[union-attr]
            timeout=10,
        )
        wait_until(app, lambda: history_page.list_widget.currentItem() is not None)
        history_page.note_edit.setPlainText("勾股定理验收")
        history_page.save_note()
        wait_until(
            app,
            lambda: second._history_service.get(first_record.id).note  # type: ignore[union-attr]
            == "勾股定理验收",
            timeout=10,
        )
        history_page.search_edit.setText("勾股定理验收")
        wait_until(
            app,
            lambda: (
                history_page.list_widget.count() == 1
                and first_record.id in history_page._records
            ),
            timeout=10,
        )
        history_page.list_widget.setCurrentRow(0)
        wait_until(app, lambda: history_page._selected_image is not None, timeout=10)
        history_page._restore_selected(False)
        assert second.result_edit.toPlainText() == latex
        assert second._image_bytes == image_bytes
        second.close()
        app.processEvents()

        print(f"真实识别结果：{latex}")
        print("历史自动保存：通过")
        print("关闭并重新打开后仍存在：通过")
        print("详情原图、复制、恢复到主界面：通过")
        print("收藏、备注和搜索：通过")
        print(f"验收数据库（临时）：{data_root / 'data' / 'history.db'}")
    QTimer.singleShot(0, app.quit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
