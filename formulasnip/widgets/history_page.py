"""识别历史页面。"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from formulasnip.history.history_models import HistoryFilter, HistoryPage, HistoryRecord
from formulasnip.history.history_service import HistoryService
from formulasnip.history.history_workers import HistoryTask
from formulasnip.settings import HistorySettings, SettingsStore
from formulasnip.widgets.image_preview import ImagePreview


FILTERS = {
    "全部": HistoryFilter.ALL,
    "已收藏": HistoryFilter.FAVORITES,
    "今天": HistoryFilter.TODAY,
    "最近 7 天": HistoryFilter.LAST_7_DAYS,
}


class HistorySettingsDialog(QDialog):
    """历史自动保存与数量限制设置。"""

    def __init__(self, settings: HistorySettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("历史记录设置")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.auto_save = QCheckBox("成功识别后自动保存")
        self.auto_save.setChecked(settings.auto_save)
        form.addRow("自动保存", self.auto_save)

        self.max_records = QSpinBox()
        self.max_records.setRange(1, 10000)
        self.max_records.setValue(settings.max_records)
        self.max_records.setSuffix(" 条")
        form.addRow("最大保存数量", self.max_records)

        self.save_original = QCheckBox("保存原始图片（关闭后无法恢复或重新识别）")
        self.save_original.setChecked(settings.save_original)
        form.addRow("原始图片", self.save_original)

        self.cleanup_on_exit = QCheckBox("退出时清理超过数量限制的旧记录")
        self.cleanup_on_exit.setChecked(settings.cleanup_on_exit)
        form.addRow("自动清理", self.cleanup_on_exit)
        layout.addLayout(form)

        hint = QLabel("自动清理只删除最早的未收藏记录，收藏记录不会被自动删除。")
        hint.setObjectName("hintLabel")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def value(self) -> HistorySettings:
        return HistorySettings(
            auto_save=self.auto_save.isChecked(),
            max_records=self.max_records.value(),
            save_original=self.save_original.isChecked(),
            cleanup_on_exit=self.cleanup_on_exit.isChecked(),
        )


class HistoryPage(QWidget):
    """分页历史列表、详情和管理操作。"""

    restore_requested = Signal(bytes, str, bool)
    status_message = Signal(str, str)

    PAGE_SIZE = 30

    def __init__(
        self,
        service: HistoryService,
        settings_store: SettingsStore,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.settings_store = settings_store
        self._records: dict[str, HistoryRecord] = {}
        self._thumbnail_cache: dict[str, QPixmap] = {}
        self._selected_id: str | None = None
        self._selected_image: bytes | None = None
        self._page = 1
        self._page_count = 1
        self._request_token = 0
        self._tasks: set[HistoryTask] = set()
        self._thread_pool = QThreadPool.globalInstance()
        self._build_ui()

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(300)
        self._search_timer.timeout.connect(self._reset_and_refresh)
        self.search_edit.textChanged.connect(lambda: self._search_timer.start())
        self.refresh()

    def _build_ui(self) -> None:
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(12)

        toolbar = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索 LaTeX 或备注…")
        self.search_edit.setClearButtonEnabled(True)
        toolbar.addWidget(self.search_edit, 1)

        self.filter_combo = QComboBox()
        self.filter_combo.addItems(FILTERS)
        self.filter_combo.currentIndexChanged.connect(self._reset_and_refresh)
        toolbar.addWidget(self.filter_combo)

        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["最新优先", "最早优先"])
        self.sort_combo.currentIndexChanged.connect(self._reset_and_refresh)
        toolbar.addWidget(self.sort_combo)

        refresh_button = QPushButton("刷新")
        refresh_button.clicked.connect(self.refresh)
        toolbar.addWidget(refresh_button)
        settings_button = QPushButton("历史设置")
        settings_button.clicked.connect(self.open_settings)
        toolbar.addWidget(settings_button)
        export_csv_button = QPushButton("导出 CSV")
        export_csv_button.clicked.connect(self.export_csv)
        toolbar.addWidget(export_csv_button)
        clear_button = QPushButton("清空历史")
        clear_button.setObjectName("dangerButton")
        clear_button.clicked.connect(self.clear_history)
        toolbar.addWidget(clear_button)
        page.addLayout(toolbar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_list_panel())
        splitter.addWidget(self._build_detail_panel())
        splitter.setSizes([430, 650])
        page.addWidget(splitter, 1)

    def _build_list_panel(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(8)
        title_row = QHBoxLayout()
        title = QLabel("识别历史")
        title.setObjectName("cardTitle")
        self.count_label = QLabel("0 条")
        self.count_label.setObjectName("hintLabel")
        title_row.addWidget(title)
        title_row.addStretch()
        title_row.addWidget(self.count_label)
        layout.addLayout(title_row)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("historyList")
        self.list_widget.viewport().setProperty("glassRole", "list")
        self.list_widget.setIconSize(QSize(112, 64))
        self.list_widget.currentItemChanged.connect(self._on_selection_changed)
        layout.addWidget(self.list_widget, 1)

        pagination = QHBoxLayout()
        self.prev_button = QPushButton("上一页")
        self.prev_button.clicked.connect(self._previous_page)
        self.page_label = QLabel("第 1 / 1 页")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.next_button = QPushButton("下一页")
        self.next_button.clicked.connect(self._next_page)
        pagination.addWidget(self.prev_button)
        pagination.addWidget(self.page_label, 1)
        pagination.addWidget(self.next_button)
        layout.addLayout(pagination)
        return card

    def _build_detail_panel(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        detail_title = QLabel("记录详情")
        detail_title.setObjectName("cardTitle")
        layout.addWidget(detail_title)

        self.detail_preview = ImagePreview()
        self.detail_preview.setMinimumSize(320, 190)
        self.detail_preview.setMaximumHeight(280)
        layout.addWidget(self.detail_preview)

        self.meta_label = QLabel("请选择一条历史记录")
        self.meta_label.setObjectName("hintLabel")
        self.meta_label.setWordWrap(True)
        layout.addWidget(self.meta_label)

        self.detail_latex = QPlainTextEdit()
        self.detail_latex.viewport().setProperty("glassRole", "editor")
        self.detail_latex.setReadOnly(True)
        self.detail_latex.setPlaceholderText("完整 LaTeX 会显示在这里")
        self.detail_latex.setMaximumHeight(150)
        layout.addWidget(self.detail_latex)

        self.note_edit = QPlainTextEdit()
        self.note_edit.viewport().setProperty("glassRole", "editor")
        self.note_edit.setPlaceholderText("添加可搜索的备注…")
        self.note_edit.setMaximumHeight(85)
        layout.addWidget(self.note_edit)

        first_actions = QHBoxLayout()
        self.copy_button = QPushButton("复制 LaTeX")
        self.copy_button.clicked.connect(self.copy_selected)
        self.load_button = QPushButton("加载到主界面")
        self.load_button.clicked.connect(lambda: self._restore_selected(False))
        self.recognize_button = QPushButton("重新识别")
        self.recognize_button.clicked.connect(lambda: self._restore_selected(True))
        self.favorite_button = QPushButton("收藏")
        self.favorite_button.setObjectName("favoriteButton")
        self.favorite_button.setProperty("favorite", False)
        self.favorite_button.clicked.connect(self.toggle_favorite)
        first_actions.addWidget(self.copy_button)
        first_actions.addWidget(self.load_button)
        first_actions.addWidget(self.recognize_button)
        first_actions.addWidget(self.favorite_button)
        layout.addLayout(first_actions)

        second_actions = QHBoxLayout()
        self.save_note_button = QPushButton("保存备注")
        self.save_note_button.clicked.connect(self.save_note)
        self.export_record_button = QPushButton("导出图片和 TXT")
        self.export_record_button.clicked.connect(self.export_selected)
        self.delete_button = QPushButton("删除记录")
        self.delete_button.setObjectName("dangerButton")
        self.delete_button.clicked.connect(self.delete_selected)
        second_actions.addWidget(self.save_note_button)
        second_actions.addWidget(self.export_record_button)
        second_actions.addStretch()
        second_actions.addWidget(self.delete_button)
        layout.addLayout(second_actions)
        self._set_detail_enabled(False)
        return card

    def refresh(self) -> None:
        """后台读取一页元数据和缩略图，完成后在主线程创建列表项。"""
        self._request_token += 1
        token = self._request_token
        keyword = self.search_edit.text()
        history_filter = FILTERS[self.filter_combo.currentText()]
        newest_first = self.sort_combo.currentIndex() == 0
        page = self._page
        cached_ids = set(self._thumbnail_cache)

        def load() -> tuple[int, HistoryPage, list[tuple[str, bytes]]]:
            result = self.service.query(
                keyword,
                history_filter,
                newest_first,
                page,
                self.PAGE_SIZE,
            )
            thumbnails: list[tuple[str, bytes]] = []
            for record in result.records:
                if record.id in cached_ids:
                    continue
                content = self.service.read_thumbnail(record)
                if content:
                    thumbnails.append((record.id, content))
            return token, result, thumbnails

        self.count_label.setText("正在加载…")
        self._start_task(load, self._apply_page)

    def _apply_page(
        self, payload: tuple[int, HistoryPage, list[tuple[str, bytes]]]
    ) -> None:
        token, result, thumbnails = payload
        if token != self._request_token:
            return
        for record_id, content in thumbnails:
            pixmap = QPixmap()
            if pixmap.loadFromData(content):
                self._thumbnail_cache[record_id] = pixmap

        selected = self._selected_id
        self._records = {record.id: record for record in result.records}
        self.list_widget.clear()
        for record in result.records:
            summary = " ".join(record.latex.split())
            if len(summary) > 54:
                summary = f"{summary[:51]}…"
            favorite = "★ " if record.is_favorite else ""
            text = (
                f"{favorite}{summary}\n"
                f"{record.created_at:%Y-%m-%d %H:%M}  ·  {record.source}"
            )
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, record.id)
            item.setSizeHint(QSize(340, 82))
            pixmap = self._thumbnail_cache.get(record.id)
            if pixmap:
                item.setIcon(QIcon(pixmap))
            self.list_widget.addItem(item)
            if record.id == selected:
                self.list_widget.setCurrentItem(item)

        self._page_count = result.page_count
        if self._page > self._page_count:
            self._page = self._page_count
            self.refresh()
            return
        self.count_label.setText(f"{result.total} 条")
        self.page_label.setText(f"第 {self._page} / {self._page_count} 页")
        self.prev_button.setEnabled(self._page > 1)
        self.next_button.setEnabled(self._page < self._page_count)
        if not result.records:
            self._clear_detail()

    def _on_selection_changed(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        if current is None:
            self._clear_detail()
            return
        record_id = str(current.data(Qt.ItemDataRole.UserRole))
        record = self._records.get(record_id)
        if record is None:
            return
        self._selected_id = record_id
        self._selected_image = None
        self.detail_latex.setPlainText(record.latex)
        self.note_edit.setPlainText(record.note)
        self.meta_label.setText(
            f"创建时间：{record.created_at:%Y-%m-%d %H:%M:%S}    "
            f"来源：{record.source}"
        )
        self.favorite_button.setText("取消收藏" if record.is_favorite else "收藏")
        self._set_favorite_style(record.is_favorite)
        self._set_detail_enabled(True, has_original=bool(record.image_path))
        self.detail_preview.clear_image()
        selected_id = record_id

        def load_image() -> tuple[str, bytes | None]:
            latest = self.service.get(selected_id)
            return selected_id, self.service.read_original(latest) if latest else None

        self._start_task(load_image, self._apply_detail_image)

    def _apply_detail_image(self, payload: tuple[str, bytes | None]) -> None:
        record_id, content = payload
        if record_id != self._selected_id:
            return
        self._selected_image = content
        if not content:
            self.detail_preview.clear_image()
            self.detail_preview.setText("未保存原始图片")
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(content):
            self.detail_preview.set_source_pixmap(pixmap)
        else:
            self.detail_preview.clear_image()
            self.detail_preview.setText("原始图片已损坏或无法读取")
            self._selected_image = None

    def record_saved(self) -> None:
        self._page = 1
        self.refresh()

    def copy_selected(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        QApplication.clipboard().setText(record.latex)
        self.status_message.emit("历史 LaTeX 已复制到剪贴板。", "success")

    def _restore_selected(self, recognize: bool) -> None:
        record = self._selected_record()
        if record is None:
            return
        if not self._selected_image:
            QMessageBox.warning(self, "无法恢复", "这条记录没有可用的原始图片。")
            return
        self.restore_requested.emit(self._selected_image, record.latex, recognize)

    def toggle_favorite(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        favorite = not record.is_favorite
        record_id = record.id

        def done(changed: bool) -> None:
            if changed:
                self.status_message.emit(
                    "已收藏。" if favorite else "已取消收藏。", "success"
                )
                self.refresh()

        self._start_task(
            lambda: self.service.set_favorite(record_id, favorite), done
        )

    def save_note(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        note = self.note_edit.toPlainText().strip()
        record_id = record.id

        def done(changed: bool) -> None:
            if changed:
                self.status_message.emit("备注已保存。", "success")
                self.refresh()

        self._start_task(lambda: self.service.set_note(record_id, note), done)

    def delete_selected(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        answer = QMessageBox.question(
            self,
            "删除历史记录",
            "确定删除这条记录吗？原图和缩略图也会同时删除。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        record_id = record.id

        def done(deleted: bool) -> None:
            if deleted:
                self._thumbnail_cache.pop(record_id, None)
                self._selected_id = None
                self._clear_detail()
                self.status_message.emit("历史记录及图片已删除。", "success")
                self.refresh()

        self._start_task(lambda: self.service.delete(record_id), done)

    def clear_history(self) -> None:
        answer = QMessageBox.warning(
            self,
            "清空全部历史",
            "此操作会永久删除全部历史记录、原图和缩略图，且无法撤销。确定继续吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        def done(count: int) -> None:
            self._thumbnail_cache.clear()
            self._selected_id = None
            self._clear_detail()
            self.status_message.emit(f"已清空 {count} 条历史记录。", "success")
            self.refresh()

        self._start_task(self.service.clear, done)

    def export_selected(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        if not record.image_path:
            QMessageBox.warning(self, "无法导出", "这条记录没有保存原始图片。")
            return
        folder = QFileDialog.getExistingDirectory(self, "选择导出文件夹", str(Path.home()))
        if not folder:
            return
        base = Path(folder) / f"FormulaSnip-{record.created_at:%Y%m%d-%H%M%S}"
        image_target = base.with_suffix(".png")
        latex_target = base.with_suffix(".txt")

        def done(_result: object) -> None:
            self.status_message.emit(
                f"已导出：{image_target.name} 和 {latex_target.name}", "success"
            )

        self._start_task(
            lambda: self.service.export_record(
                record.id, image_target, latex_target
            ),
            done,
        )

    def export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出历史记录 CSV",
            str(Path.home() / "FormulaSnip-history.csv"),
            "CSV 文件 (*.csv)",
        )
        if not path:
            return
        target = Path(path)
        if target.suffix.lower() != ".csv":
            target = target.with_suffix(".csv")
        keyword = self.search_edit.text()
        history_filter = FILTERS[self.filter_combo.currentText()]
        newest_first = self.sort_combo.currentIndex() == 0

        def done(count: int) -> None:
            self.status_message.emit(f"已导出 {count} 条历史记录到 CSV。", "success")

        self._start_task(
            lambda: self.service.export_csv(
                target, keyword, history_filter, newest_first
            ),
            done,
        )

    def open_settings(self) -> None:
        dialog = HistorySettingsDialog(self.settings_store.load_history(), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        value = dialog.value()
        self.settings_store.save_history(value)
        self.status_message.emit("历史记录设置已保存。", "success")
        if value.cleanup_on_exit:
            self._start_task(
                lambda: self.service.enforce_limit(value.max_records),
                lambda _count: self.refresh(),
            )

    def _selected_record(self) -> HistoryRecord | None:
        if self._selected_id is None:
            return None
        return self._records.get(self._selected_id)

    def _set_detail_enabled(self, enabled: bool, has_original: bool = False) -> None:
        for widget in (
            self.copy_button,
            self.favorite_button,
            self.save_note_button,
            self.delete_button,
        ):
            widget.setEnabled(enabled)
        for widget in (
            self.load_button,
            self.recognize_button,
            self.export_record_button,
        ):
            widget.setEnabled(enabled and has_original)
        self.note_edit.setEnabled(enabled)

    def _clear_detail(self) -> None:
        self._selected_id = None
        self._selected_image = None
        self.detail_preview.clear_image()
        self.detail_latex.clear()
        self.note_edit.clear()
        self.meta_label.setText("请选择一条历史记录")
        self.favorite_button.setText("收藏")
        self._set_favorite_style(False)
        self._set_detail_enabled(False)

    def _set_favorite_style(self, favorite: bool) -> None:
        self.favorite_button.setProperty("favorite", favorite)
        self.favorite_button.style().unpolish(self.favorite_button)
        self.favorite_button.style().polish(self.favorite_button)

    def _reset_and_refresh(self) -> None:
        self._page = 1
        self.refresh()

    def _previous_page(self) -> None:
        if self._page > 1:
            self._page -= 1
            self.refresh()

    def _next_page(self) -> None:
        if self._page < self._page_count:
            self._page += 1
            self.refresh()

    def _start_task(
        self, operation: Callable[[], Any], callback: Callable[[Any], None]
    ) -> None:
        task = HistoryTask(operation)
        self._tasks.add(task)
        task.signals.succeeded.connect(callback)
        task.signals.failed.connect(self._show_error)
        task.signals.finished.connect(lambda: self._tasks.discard(task))
        self._thread_pool.start(task)

    def _show_error(self, detail: str) -> None:
        QMessageBox.warning(
            self,
            "历史记录操作失败",
            f"历史记录操作失败：{detail}\n\n请检查用户数据目录是否可写。",
        )
        self.status_message.emit("历史记录操作失败，请查看提示。", "error")
