"""历史记录数据层与文件生命周期测试。

全部测试使用 pytest 的临时目录，不会接触真实用户的 history.db。
"""

from __future__ import annotations

import io
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from PIL import Image

from formulasnip.history.history_models import HistoryFilter, HistoryRecord
from formulasnip.history.history_repository import (
    CURRENT_SCHEMA_VERSION,
    HistoryRepository,
)
from formulasnip.history.history_service import (
    HistoryService,
    HistoryStorageError,
    InvalidHistoryImage,
)
from formulasnip.settings import HistorySettings, SettingsStore


def image_bytes(color: tuple[int, int, int] = (255, 255, 255)) -> bytes:
    image = Image.new("RGB", (160, 60), color)
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def make_service(tmp_path: Path) -> HistoryService:
    return HistoryService.open(tmp_path / "FormulaSnip")


def add_record(
    service: HistoryService,
    latex: str = r"x^2+y^2=z^2",
    color: tuple[int, int, int] = (255, 255, 255),
):
    return service.add_success(
        image_bytes(color), latex, "上传图片", max_records=500
    )[0]


def test_database_is_created_on_first_use(tmp_path: Path) -> None:
    service = make_service(tmp_path)

    assert service.repository.database_path.is_file()
    with sqlite3.connect(service.repository.database_path) as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
    assert version == CURRENT_SCHEMA_VERSION


def test_missing_user_data_directories_are_created(tmp_path: Path) -> None:
    root = tmp_path / "missing" / "nested" / "FormulaSnip"

    service = HistoryService.open(root)

    assert service.images_dir.is_dir()
    assert service.thumbnails_dir.is_dir()
    assert (root / "data" / "history.db").is_file()


def test_add_and_get_history_record(tmp_path: Path) -> None:
    service = make_service(tmp_path)

    record = add_record(service)
    loaded = service.get(record.id)

    assert loaded is not None
    assert loaded.latex == r"x^2+y^2=z^2"
    assert loaded.source == "上传图片"
    assert loaded.recognition_success is True
    assert service.read_original(loaded).startswith(b"\x89PNG")
    assert service.read_thumbnail(loaded).startswith(b"\xff\xd8")


def test_query_history_newest_first(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    first = add_record(service, "a", (240, 240, 240))
    second = add_record(service, "b", (230, 230, 230))

    result = service.query()

    assert result.total == 2
    assert [item.id for item in result.records] == [second.id, first.id]


def test_update_favorite(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    record = add_record(service)

    assert service.set_favorite(record.id, True)
    assert service.get(record.id).is_favorite is True  # type: ignore[union-attr]


def test_update_note(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    record = add_record(service)

    assert service.set_note(record.id, "勾股定理")
    assert service.get(record.id).note == "勾股定理"  # type: ignore[union-attr]


def test_delete_record_also_deletes_image_files(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    record = add_record(service)
    image_path = service.resolve_path(record.image_path)
    thumbnail_path = service.resolve_path(record.thumbnail_path)

    assert service.delete(record.id)

    assert service.get(record.id) is None
    assert image_path is not None and not image_path.exists()
    assert thumbnail_path is not None and not thumbnail_path.exists()


def test_delete_database_failure_restores_staged_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = make_service(tmp_path)
    record = add_record(service)
    image_path = service.resolve_path(record.image_path)
    thumbnail_path = service.resolve_path(record.thumbnail_path)

    def fail_delete(_record_id: str):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(service.repository, "delete", fail_delete)

    with pytest.raises(sqlite3.OperationalError, match="locked"):
        service.delete(record.id)

    assert image_path is not None and image_path.is_file()
    assert thumbnail_path is not None and thumbnail_path.is_file()
    assert not list(service.images_dir.glob(".deleting-*"))
    assert not list(service.thumbnails_dir.glob(".deleting-*"))


def test_clear_history_deletes_all_files(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    records = [
        add_record(service, "a", (250, 250, 250)),
        add_record(service, "b", (240, 240, 240)),
    ]
    paths = [
        service.resolve_path(path)
        for record in records
        for path in (record.image_path, record.thumbnail_path)
    ]

    assert service.clear() == 2

    assert service.repository.count() == 0
    assert all(path is not None and not path.exists() for path in paths)


def test_searches_latex_and_note(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    first = add_record(service, r"\frac{a}{b}", (250, 250, 250))
    second = add_record(service, r"\sqrt{x}", (240, 240, 240))
    service.set_note(second.id, "根式例题")

    latex_result = service.query(keyword="frac")
    note_result = service.query(keyword="根式")

    assert [item.id for item in latex_result.records] == [first.id]
    assert [item.id for item in note_result.records] == [second.id]


def test_time_filters_today_and_last_seven_days(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    now = datetime(2026, 7, 29, 16, 0, 0)
    repository = service.repository
    for suffix, created in (
        ("today", now - timedelta(hours=2)),
        ("week", now - timedelta(days=5)),
        ("old", now - timedelta(days=10)),
    ):
        repository.add(
            HistoryRecord(
                id=suffix,
                latex=suffix,
                image_path=None,
                thumbnail_path=None,
                source="测试",
                created_at=created,
                image_hash=suffix,
            )
        )

    today = repository.query(history_filter=HistoryFilter.TODAY, now=now)
    week = repository.query(history_filter=HistoryFilter.LAST_7_DAYS, now=now)

    assert [item.id for item in today.records] == ["today"]
    assert {item.id for item in week.records} == {"today", "week"}


def test_max_record_limit_removes_oldest_unfavorite(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    records = [
        add_record(service, str(index), (240 + index, 240, 240))
        for index in range(3)
    ]

    assert service.enforce_limit(2) == 1

    assert service.get(records[0].id) is None
    assert service.repository.count() == 2


def test_favorite_is_not_removed_by_automatic_cleanup(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    records = [
        add_record(service, str(index), (240 + index, 240, 240))
        for index in range(3)
    ]
    service.set_favorite(records[0].id, True)

    service.enforce_limit(2)

    assert service.get(records[0].id) is not None
    assert service.get(records[1].id) is None
    assert service.repository.count() == 2


def test_consecutive_identical_result_is_deduplicated(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    first, first_created = service.add_success(
        image_bytes(), "x+y", "上传图片", max_records=500
    )
    second, second_created = service.add_success(
        image_bytes(), "x+y", "上传图片", max_records=500
    )

    assert first_created is True
    assert second_created is False
    assert first.id == second.id
    assert service.repository.count() == 1


def test_invalid_image_is_rejected_without_database_row(tmp_path: Path) -> None:
    service = make_service(tmp_path)

    with pytest.raises(InvalidHistoryImage, match="损坏|不支持"):
        service.add_success(b"not an image", "x", "上传图片")

    assert service.repository.count() == 0


def test_schema_version_one_is_migrated_without_data_loss(tmp_path: Path) -> None:
    database = tmp_path / "history.db"
    with sqlite3.connect(database) as connection:
        connection.executescript(
            """
            CREATE TABLE history_records (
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
            INSERT INTO history_records VALUES (
                'old-id', 'x', NULL, NULL, '旧版本', '2026-07-01T12:00:00',
                0, '', 'hash'
            );
            PRAGMA user_version = 1;
            """
        )

    repository = HistoryRepository(database)

    assert repository.get("old-id").recognition_success is True  # type: ignore[union-attr]
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 2


def test_corrupt_database_is_backed_up_and_recreated(tmp_path: Path) -> None:
    root = tmp_path / "FormulaSnip"
    database = root / "data" / "history.db"
    database.parent.mkdir(parents=True)
    database.write_bytes(b"this is not sqlite")

    service = HistoryService.open(root)

    assert service.recovery_backup is not None
    assert service.recovery_backup.read_bytes() == b"this is not sqlite"
    assert service.repository.count() == 0


def test_original_can_be_disabled_while_thumbnail_remains(tmp_path: Path) -> None:
    service = make_service(tmp_path)

    record, _ = service.add_success(
        image_bytes(), "x", "剪贴板粘贴", save_original=False
    )

    assert record.image_path is None
    assert service.read_original(record) is None
    assert service.read_thumbnail(record) is not None


def test_export_csv_uses_utf8_bom_and_current_filter(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    record = add_record(service, r"\alpha", (250, 250, 250))
    service.set_note(record.id, "希腊字母")
    target = tmp_path / "history.csv"

    count = service.export_csv(target, keyword="希腊")

    content = target.read_bytes()
    assert count == 1
    assert content.startswith(b"\xef\xbb\xbf")
    assert "希腊字母" in content.decode("utf-8-sig")


def test_export_selected_record_to_png_and_txt(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    record = add_record(service, r"E=mc^2")
    png = tmp_path / "formula.png"
    txt = tmp_path / "formula.txt"

    service.export_record(record.id, png, txt)

    assert png.read_bytes().startswith(b"\x89PNG")
    assert txt.read_text(encoding="utf-8") == r"E=mc^2"


def test_settings_round_trip_in_temporary_directory(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path)
    expected = HistorySettings(
        auto_save=False,
        max_records=42,
        save_original=False,
        cleanup_on_exit=False,
    )

    store.save_history(expected)

    assert store.load_history() == expected


def test_relative_path_cannot_escape_user_data_root(tmp_path: Path) -> None:
    service = make_service(tmp_path)

    with pytest.raises(HistoryStorageError, match="不安全"):
        service.resolve_path("../../outside.png")
