"""SQLite 历史记录数据访问层。

所有连接都短时创建，因此仓储方法可以安全地从不同后台线程调用。所有用户输入
都通过参数化查询传给 SQLite，不在 SQL 字符串中拼接。
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterator, Sequence

from formulasnip.history.history_models import HistoryFilter, HistoryPage, HistoryRecord


CURRENT_SCHEMA_VERSION = 2


class HistoryRepository:
    """负责数据库迁移和 history_records 表的 CRUD。"""

    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        try:
            yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            # WAL 可减少列表读取与识别完成写入之间的相互阻塞。
            connection.execute("PRAGMA journal_mode = WAL")
            result = connection.execute("PRAGMA quick_check").fetchone()
            if result is None or result[0] != "ok":
                raise sqlite3.DatabaseError("历史数据库完整性检查失败")
            self._migrate(connection)

    @staticmethod
    def _migrate(connection: sqlite3.Connection) -> None:
        version = int(connection.execute("PRAGMA user_version").fetchone()[0])
        if version > CURRENT_SCHEMA_VERSION:
            raise sqlite3.DatabaseError("历史数据库版本高于当前程序支持的版本")

        with connection:
            if version < 1:
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS history_records (
                        id TEXT PRIMARY KEY,
                        latex TEXT NOT NULL,
                        image_path TEXT,
                        thumbnail_path TEXT,
                        source TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        is_favorite INTEGER NOT NULL DEFAULT 0,
                        note TEXT NOT NULL DEFAULT '',
                        image_hash TEXT NOT NULL DEFAULT ''
                    );
                    CREATE INDEX IF NOT EXISTS idx_history_created_at
                        ON history_records(created_at);
                    CREATE INDEX IF NOT EXISTS idx_history_favorite_created
                        ON history_records(is_favorite, created_at);
                    CREATE INDEX IF NOT EXISTS idx_history_image_hash
                        ON history_records(image_hash);
                    PRAGMA user_version = 1;
                    """
                )
                version = 1

            if version < 2:
                columns = {
                    row[1]
                    for row in connection.execute(
                        "PRAGMA table_info(history_records)"
                    ).fetchall()
                }
                if "recognition_success" not in columns:
                    connection.execute(
                        "ALTER TABLE history_records "
                        "ADD COLUMN recognition_success INTEGER NOT NULL DEFAULT 1"
                    )
                connection.execute("PRAGMA user_version = 2")

    def add(self, record: HistoryRecord) -> None:
        with self._connection() as connection, connection:
            connection.execute(
                """
                INSERT INTO history_records (
                    id, latex, image_path, thumbnail_path, source, created_at,
                    is_favorite, note, image_hash, recognition_success
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.latex,
                    record.image_path,
                    record.thumbnail_path,
                    record.source,
                    record.created_at.isoformat(timespec="seconds"),
                    int(record.is_favorite),
                    record.note,
                    record.image_hash,
                    int(record.recognition_success),
                ),
            )

    def get(self, record_id: str) -> HistoryRecord | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM history_records WHERE id = ?", (record_id,)
            ).fetchone()
        return self._to_record(row) if row else None

    def latest(self) -> HistoryRecord | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM history_records ORDER BY created_at DESC, rowid DESC LIMIT 1"
            ).fetchone()
        return self._to_record(row) if row else None

    def query(
        self,
        keyword: str = "",
        history_filter: HistoryFilter = HistoryFilter.ALL,
        newest_first: bool = True,
        page: int = 1,
        page_size: int = 30,
        now: datetime | None = None,
    ) -> HistoryPage:
        page = max(1, page)
        page_size = min(100, max(1, page_size))
        clauses: list[str] = ["recognition_success = 1"]
        params: list[object] = []

        keyword = keyword.strip()
        if keyword:
            escaped = (
                keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            )
            clauses.append("(latex LIKE ? ESCAPE '\\' OR note LIKE ? ESCAPE '\\')")
            params.extend((f"%{escaped}%", f"%{escaped}%"))

        current = now or datetime.now()
        if history_filter is HistoryFilter.FAVORITES:
            clauses.append("is_favorite = 1")
        elif history_filter is HistoryFilter.TODAY:
            start = current.replace(hour=0, minute=0, second=0, microsecond=0)
            clauses.append("created_at >= ?")
            params.append(start.isoformat(timespec="seconds"))
        elif history_filter is HistoryFilter.LAST_7_DAYS:
            start = current - timedelta(days=7)
            clauses.append("created_at >= ?")
            params.append(start.isoformat(timespec="seconds"))

        where_sql = " AND ".join(clauses)
        order_sql = "DESC" if newest_first else "ASC"
        offset = (page - 1) * page_size
        with self._connection() as connection:
            total = int(
                connection.execute(
                    f"SELECT COUNT(*) FROM history_records WHERE {where_sql}", params
                ).fetchone()[0]
            )
            rows = connection.execute(
                f"""
                SELECT * FROM history_records
                WHERE {where_sql}
                ORDER BY created_at {order_sql}, rowid {order_sql}
                LIMIT ? OFFSET ?
                """,
                (*params, page_size, offset),
            ).fetchall()
        return HistoryPage(
            records=[self._to_record(row) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    def update_favorite(self, record_id: str, favorite: bool) -> bool:
        return self._update_single(
            "UPDATE history_records SET is_favorite = ? WHERE id = ?",
            (int(favorite), record_id),
        )

    def update_note(self, record_id: str, note: str) -> bool:
        return self._update_single(
            "UPDATE history_records SET note = ? WHERE id = ?", (note, record_id)
        )

    def _update_single(self, sql: str, params: tuple[object, ...]) -> bool:
        with self._connection() as connection, connection:
            cursor = connection.execute(sql, params)
            return cursor.rowcount > 0

    def delete(self, record_id: str) -> HistoryRecord | None:
        with self._connection() as connection, connection:
            row = connection.execute(
                "SELECT * FROM history_records WHERE id = ?", (record_id,)
            ).fetchone()
            if row is None:
                return None
            connection.execute("DELETE FROM history_records WHERE id = ?", (record_id,))
        return self._to_record(row)

    def clear(self) -> list[HistoryRecord]:
        with self._connection() as connection, connection:
            rows = connection.execute("SELECT * FROM history_records").fetchall()
            connection.execute("DELETE FROM history_records")
        return [self._to_record(row) for row in rows]

    def all_records(self) -> list[HistoryRecord]:
        """返回全部记录，供清空前统一暂存关联文件。"""
        with self._connection() as connection:
            rows = connection.execute("SELECT * FROM history_records").fetchall()
        return [self._to_record(row) for row in rows]

    def count(self) -> int:
        with self._connection() as connection:
            return int(connection.execute("SELECT COUNT(*) FROM history_records").fetchone()[0])

    def oldest_unfavorite_ids(self, limit: int) -> list[str]:
        if limit <= 0:
            return []
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT id FROM history_records
                WHERE is_favorite = 0
                ORDER BY created_at ASC, rowid ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [str(row["id"]) for row in rows]

    def all_for_export(
        self,
        keyword: str = "",
        history_filter: HistoryFilter = HistoryFilter.ALL,
        newest_first: bool = True,
    ) -> list[HistoryRecord]:
        # 导出允许多条记录，因此分批查询以免一次构造超大的 SQLite 结果集。
        records: list[HistoryRecord] = []
        page = 1
        while True:
            result = self.query(
                keyword=keyword,
                history_filter=history_filter,
                newest_first=newest_first,
                page=page,
                page_size=100,
            )
            records.extend(result.records)
            if len(records) >= result.total:
                return records
            page += 1

    def delete_many(self, record_ids: Sequence[str]) -> list[HistoryRecord]:
        deleted: list[HistoryRecord] = []
        for record_id in record_ids:
            record = self.delete(record_id)
            if record is not None:
                deleted.append(record)
        return deleted

    @staticmethod
    def _to_record(row: sqlite3.Row) -> HistoryRecord:
        return HistoryRecord(
            id=str(row["id"]),
            latex=str(row["latex"]),
            image_path=row["image_path"],
            thumbnail_path=row["thumbnail_path"],
            source=str(row["source"]),
            created_at=datetime.fromisoformat(str(row["created_at"])),
            is_favorite=bool(row["is_favorite"]),
            note=str(row["note"]),
            image_hash=str(row["image_hash"]),
            recognition_success=bool(row["recognition_success"]),
        )
