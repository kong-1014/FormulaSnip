"""FormulaSnip 主窗口。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import (
    QByteArray,
    QBuffer,
    QIODevice,
    Qt,
    QThread,
    QThreadPool,
    QTimer,
    Signal,
)
from PySide6.QtGui import QAction, QCloseEvent, QImage, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from formulasnip.appearance import BackgroundManager, ThemeManager
from formulasnip.appearance.background_widget import BackgroundWidget
from formulasnip.appearance.models import AppearanceSettings
from formulasnip.history.history_service import HistoryService, HistoryStorageError
from formulasnip.history.history_workers import HistoryTask
from formulasnip.runtime import configure_runtime_directories
from formulasnip.services.recognizer import RecognitionWorker
from formulasnip.settings import SettingsStore
from formulasnip.widgets.appearance_page import AppearanceSettingsPage
from formulasnip.widgets.history_page import HistoryPage
from formulasnip.widgets.image_preview import ImagePreview


class MainWindow(QMainWindow):
    """图片选择、后台识别和 LaTeX 复制的主界面。"""

    recognition_requested = Signal(bytes)

    def __init__(self, data_root: Path | None = None) -> None:
        super().__init__()
        self.setWindowTitle("FormulaSnip · 图片公式转 LaTeX")
        self.resize(1200, 760)
        self.setMinimumSize(940, 620)

        self._image_bytes: bytes | None = None
        self._image_source = "上传图片"
        self._busy = False
        self._history_tasks: set[HistoryTask] = set()
        self._history_error: str | None = None
        self._data_root = Path(data_root) if data_root else configure_runtime_directories()
        self._settings_store = SettingsStore(self._data_root)
        application = QApplication.instance()
        if application is None:
            raise RuntimeError("MainWindow 必须在 QApplication 创建后初始化。")
        self._theme_manager = ThemeManager(application)
        self._background_manager = BackgroundManager(self._data_root)
        self._appearance_settings = self._settings_store.load_appearance()
        self._theme_manager.apply(self._appearance_settings)
        try:
            self._history_service: HistoryService | None = HistoryService.open(
                self._data_root
            )
        except HistoryStorageError as exc:
            self._history_service = None
            self._history_error = str(exc)

        self._build_ui()
        self._background_root.apply_appearance(
            self._appearance_settings, self._theme_manager.palette
        )
        self._setup_shortcuts()
        self._setup_recognition_thread()
        self._refresh_actions()
        self._show_history_startup_notice()

    def _build_ui(self) -> None:
        root = BackgroundWidget(self._background_manager)
        root.setObjectName("root")
        self._background_root = root
        self.setCentralWidget(root)
        page = QVBoxLayout(root)
        page.setContentsMargins(28, 24, 28, 22)
        page.setSpacing(18)

        header = QFrame()
        header.setObjectName("header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)

        heading = QVBoxLayout()
        heading.setSpacing(3)
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title = QLabel("FormulaSnip")
        title.setObjectName("title")
        self.author_label = QLabel("作者：安易李")
        self.author_label.setObjectName("authorLabel")
        self.author_label.setToolTip("FormulaSnip 作者")
        subtitle = QLabel("本地识别公式图片，快速获得可复制的 LaTeX")
        subtitle.setObjectName("subtitle")
        title_row.addWidget(title)
        title_row.addWidget(self.author_label, 0, Qt.AlignmentFlag.AlignVCenter)
        title_row.addStretch()
        heading.addLayout(title_row)
        heading.addWidget(subtitle)
        header_layout.addLayout(heading)
        header_layout.addStretch()

        self.select_button = QPushButton("选择图片")
        self.select_button.setObjectName("primaryButton")
        self.select_button.setToolTip("支持 PNG、JPG、JPEG")
        self.select_button.clicked.connect(self.choose_image)

        self.paste_button = QPushButton("粘贴截图  Ctrl+V")
        self.paste_button.clicked.connect(self.paste_image)
        header_layout.addWidget(self.select_button)
        header_layout.addWidget(self.paste_button)
        page.addWidget(header)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("mainTabs")
        self.tabs.addTab(self._build_recognition_page(), "公式识别")
        if self._history_service is not None:
            self.history_page: HistoryPage | None = HistoryPage(
                self._history_service, self._settings_store
            )
            self.history_page.restore_requested.connect(self._restore_from_history)
            self.history_page.status_message.connect(self._set_status)
            self.tabs.addTab(self.history_page, "历史记录")
        else:
            self.history_page = None
            unavailable = QLabel("历史记录暂时不可用，请检查用户数据目录权限后重启。")
            unavailable.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabs.addTab(unavailable, "历史记录")
        self.tabs.addTab(self._build_settings_page(), "设置")
        page.addWidget(self.tabs, 1)

        footer = QHBoxLayout()
        self.status_label = QLabel("请选择图片，或按 Ctrl+V 粘贴截图。")
        self.status_label.setObjectName("statusLabel")
        footer.addWidget(self.status_label, 1)

        self.retry_button = QPushButton("重新识别")
        self.retry_button.clicked.connect(self.start_recognition)
        self.clear_button = QPushButton("清空")
        self.clear_button.clicked.connect(self.clear_all)
        footer.addWidget(self.retry_button)
        footer.addWidget(self.clear_button)
        page.addLayout(footer)

    def _build_settings_page(self) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 2, 0, 2)
        self.settings_tabs = QTabWidget()
        self.settings_tabs.setObjectName("settingsTabs")
        self.appearance_page = AppearanceSettingsPage(
            self._appearance_settings,
            self._theme_manager,
            self._background_manager,
        )
        self.appearance_page.appearance_changed.connect(self._apply_appearance)
        self.settings_tabs.addTab(self.appearance_page, "外观")
        layout.addWidget(self.settings_tabs)
        return container

    def _apply_appearance(self, settings: AppearanceSettings) -> None:
        """保存并立即刷新所有页面；不接触 OCR 工作线程或输入图像。"""
        self._appearance_settings = self._settings_store.save_appearance(settings)
        palette = self._theme_manager.apply(self._appearance_settings)
        self._background_root.apply_appearance(self._appearance_settings, palette)

    def _build_recognition_page(self) -> QWidget:
        """构建原有识别界面；用标签页包裹但不改变原交互。"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(0)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_image_card())
        splitter.addWidget(self._build_result_card())
        splitter.setSizes([520, 520])
        layout.addWidget(splitter)
        return widget

    def _build_image_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(12)

        title = QLabel("原始公式图片")
        title.setObjectName("cardTitle")
        layout.addWidget(title)
        self.image_preview = ImagePreview()
        self.image_preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self.image_preview, 1)
        return card

    def _build_result_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(12)

        top = QHBoxLayout()
        title = QLabel("识别得到的 LaTeX")
        title.setObjectName("cardTitle")
        top.addWidget(title)
        top.addStretch()
        self.copy_button = QPushButton("一键复制 LaTeX")
        self.copy_button.setObjectName("copyButton")
        self.copy_button.clicked.connect(self.copy_latex)
        top.addWidget(self.copy_button)
        layout.addLayout(top)

        self.result_edit = QPlainTextEdit()
        self.result_edit.viewport().setProperty("glassRole", "editor")
        self.result_edit.setPlaceholderText("识别结果会显示在这里，也可以手动修改…")
        self.result_edit.textChanged.connect(self._refresh_actions)
        layout.addWidget(self.result_edit, 1)

        hint = QLabel("提示：首次识别需要加载本地模型，通常耗时十几秒；之后会更快。")
        hint.setObjectName("hintLabel")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        return card

    def _setup_shortcuts(self) -> None:
        paste_action = QAction(self)
        paste_action.setShortcut(QKeySequence.StandardKey.Paste)
        paste_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        paste_action.triggered.connect(self.paste_image)
        self.addAction(paste_action)

    def _setup_recognition_thread(self) -> None:
        # 线程在窗口生命周期内常驻，使模型只加载一次。
        self._recognition_thread = QThread(self)
        self._recognition_worker = RecognitionWorker()
        self._recognition_worker.moveToThread(self._recognition_thread)
        self.recognition_requested.connect(self._recognition_worker.recognize)
        self._recognition_worker.started.connect(self._on_recognition_started)
        self._recognition_worker.succeeded.connect(self._on_recognition_succeeded)
        self._recognition_worker.failed.connect(self._on_recognition_failed)
        self._recognition_thread.start()

    def choose_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择公式图片",
            str(Path.home()),
            "图片文件 (*.png *.jpg *.jpeg)",
        )
        if not path:
            return
        image = QImage(path)
        if image.isNull():
            self._set_status("无法读取所选图片，请确认文件未损坏。", "error")
            return
        self._accept_image(image, Path(path).name, "上传图片")

    def paste_image(self) -> None:
        clipboard = QApplication.clipboard()
        image = clipboard.image()
        if image.isNull():
            self._set_status("剪贴板中没有图片，请先复制一张截图。", "error")
            return
        self._accept_image(image, "剪贴板截图", "剪贴板粘贴")

    def _accept_image(
        self, image: QImage, source_name: str, history_source: str = "上传图片"
    ) -> None:
        encoded = self._encode_png(image)
        if not encoded:
            self._set_status("图片转换失败，请尝试使用 PNG 或 JPG 文件。", "error")
            return

        self._image_bytes = encoded
        self._image_source = history_source
        self.image_preview.set_source_pixmap(QPixmap.fromImage(image))
        self.result_edit.clear()
        self._set_status(f"已载入：{source_name}", "normal")
        self._refresh_actions()
        self.start_recognition()

    @staticmethod
    def _encode_png(image: QImage) -> bytes:
        data = QByteArray()
        buffer = QBuffer(data)
        if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
            return b""
        ok = image.save(buffer, "PNG")
        buffer.close()
        return bytes(data) if ok else b""

    def start_recognition(self) -> None:
        if self._busy:
            return
        if not self._image_bytes:
            self._set_status("请先选择或粘贴一张公式图片。", "error")
            return

        self._busy = True
        self.result_edit.setPlaceholderText("正在准备识别…")
        self._refresh_actions()
        self.recognition_requested.emit(self._image_bytes)

    def _on_recognition_started(self, message: str) -> None:
        self._set_status(message, "normal")

    def _on_recognition_succeeded(self, latex: str) -> None:
        self._busy = False
        self.result_edit.setPlainText(latex)
        self._set_status("识别完成，可以复制或继续编辑 LaTeX。", "success")
        self._refresh_actions()
        self._save_history(latex)

    def _on_recognition_failed(self, message: str) -> None:
        self._busy = False
        self.result_edit.setPlaceholderText("识别结果会显示在这里，也可以手动修改…")
        self._set_status(message, "error")
        self._refresh_actions()

    def copy_latex(self) -> None:
        latex = self.result_edit.toPlainText().strip()
        if not latex:
            self._set_status("当前没有可复制的 LaTeX。", "error")
            return
        QApplication.clipboard().setText(latex)
        self._set_status("LaTeX 已复制到剪贴板。", "success")

    def clear_all(self) -> None:
        if self._busy:
            return
        self._image_bytes = None
        self._image_source = "上传图片"
        self.image_preview.clear_image()
        self.result_edit.clear()
        self._set_status("已清空，请选择新图片。", "normal")
        self._refresh_actions()

    def _refresh_actions(self) -> None:
        has_image = bool(self._image_bytes)
        has_result = bool(self.result_edit.toPlainText().strip())
        self.select_button.setEnabled(not self._busy)
        self.paste_button.setEnabled(not self._busy)
        self.retry_button.setEnabled(has_image and not self._busy)
        self.clear_button.setEnabled((has_image or has_result) and not self._busy)
        self.copy_button.setEnabled(has_result and not self._busy)

    def _set_status(self, text: str, kind: str) -> None:
        self.status_label.setText(text)
        self.status_label.setProperty("statusKind", kind)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

    def _save_history(self, latex: str) -> None:
        """在识别成功回调中异步保存，失败不影响识别结果本身。"""
        service = self._history_service
        image_bytes = self._image_bytes
        settings = self._settings_store.load_history()
        if (
            service is None
            or not settings.auto_save
            or not image_bytes
            or not latex.strip()
        ):
            return
        source = self._image_source
        task = HistoryTask(
            lambda: service.add_success(
                image_bytes,
                latex,
                source,
                save_original=settings.save_original,
                max_records=settings.max_records,
            )
        )
        self._history_tasks.add(task)

        def saved(result: object) -> None:
            _record, created = result  # type: ignore[misc]
            if self.history_page is not None:
                self.history_page.record_saved()
            if created:
                self._set_status("识别完成，已保存到历史记录。", "success")

        task.signals.succeeded.connect(saved)
        task.signals.failed.connect(
            lambda detail: self._set_status(
                f"识别成功，但历史记录保存失败：{detail}", "error"
            )
        )
        task.signals.finished.connect(lambda: self._history_tasks.discard(task))
        QThreadPool.globalInstance().start(task)

    def _restore_from_history(
        self, image_bytes: bytes, latex: str, recognize: bool
    ) -> None:
        image = QImage.fromData(image_bytes)
        if image.isNull():
            QMessageBox.warning(self, "无法加载", "历史记录中的原始图片已损坏。")
            return
        self.tabs.setCurrentIndex(0)
        if recognize:
            self._accept_image(image, "历史记录图片", "历史记录")
            return
        self._image_bytes = image_bytes
        self._image_source = "历史记录"
        self.image_preview.set_source_pixmap(QPixmap.fromImage(image))
        self.result_edit.setPlainText(latex)
        self._set_status("已从历史记录加载到主界面。", "success")
        self._refresh_actions()

    def _show_history_startup_notice(self) -> None:
        if self._history_error:
            QTimer.singleShot(
                0,
                lambda: QMessageBox.warning(
                    self,
                    "历史记录不可用",
                    f"{self._history_error}\n\n公式识别仍可正常使用。",
                ),
            )
            return
        if self._history_service and self._history_service.recovery_backup:
            backup = self._history_service.recovery_backup
            QTimer.singleShot(
                0,
                lambda: QMessageBox.warning(
                    self,
                    "历史数据库已恢复",
                    "检测到历史数据库损坏，程序已备份旧数据库并创建新数据库。\n\n"
                    f"备份位置：{backup}",
                ),
            )

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._busy:
            answer = QMessageBox.question(
                self,
                "识别尚未结束",
                "后台仍在加载模型或识别公式。确定要退出吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return

        self._recognition_thread.quit()
        self._recognition_thread.wait(5000)
        if self._history_service is not None:
            settings = self._settings_store.load_history()
            if settings.cleanup_on_exit:
                try:
                    self._history_service.enforce_limit(settings.max_records)
                except Exception:
                    # 退出清理失败不能阻止窗口关闭，下次启动仍可再次清理。
                    pass
        event.accept()
