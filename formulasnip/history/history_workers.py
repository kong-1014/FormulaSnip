"""历史记录后台任务工具，避免 SQLite 和磁盘图片读取阻塞界面。"""

from __future__ import annotations

import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, Signal, Slot


class TaskSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()


class HistoryTask(QRunnable):
    """在线程池中执行一个无参数函数，并把结果送回 Qt 主线程。"""

    def __init__(self, operation: Callable[[], Any]) -> None:
        super().__init__()
        self.operation = operation
        self.signals = TaskSignals()

    @Slot()
    def run(self) -> None:
        try:
            result = self.operation()
        except Exception as exc:
            traceback.print_exc()
            detail = str(exc).strip() or exc.__class__.__name__
            self.signals.failed.emit(detail)
        else:
            self.signals.succeeded.emit(result)
        finally:
            self.signals.finished.emit()
