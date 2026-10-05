"""历史记录的数据模型。

模型层只描述数据，不依赖 Qt，方便数据库层和测试独立使用。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class HistoryFilter(str, Enum):
    """历史列表支持的时间和收藏筛选。"""

    ALL = "all"
    FAVORITES = "favorites"
    TODAY = "today"
    LAST_7_DAYS = "last_7_days"


@dataclass(frozen=True, slots=True)
class HistoryRecord:
    """一条公式识别历史。图片路径均相对于用户数据根目录。"""

    id: str
    latex: str
    image_path: str | None
    thumbnail_path: str | None
    source: str
    created_at: datetime
    is_favorite: bool = False
    note: str = ""
    image_hash: str = ""
    recognition_success: bool = True


@dataclass(frozen=True, slots=True)
class HistoryPage:
    """分页查询结果。"""

    records: list[HistoryRecord]
    total: int
    page: int
    page_size: int

    @property
    def page_count(self) -> int:
        return max(1, (self.total + self.page_size - 1) // self.page_size)
