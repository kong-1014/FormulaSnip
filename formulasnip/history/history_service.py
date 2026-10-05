"""历史记录业务层：图片文件、去重、清理、导出与损坏恢复。"""

from __future__ import annotations

import csv
import hashlib
import io
import os
import shutil
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from formulasnip.history.history_models import HistoryFilter, HistoryPage, HistoryRecord
from formulasnip.history.history_repository import HistoryRepository


class HistoryStorageError(RuntimeError):
    """转换为界面可展示的本地历史存储错误。"""


class InvalidHistoryImage(ValueError):
    """历史图片无法解码。"""


class HistoryService:
    """协调 SQLite 元数据与用户目录中的图片文件。

    选择“文件 + 相对路径”而非 BLOB：大图不会让 SQLite/WAL 快速膨胀，备份时
    数据库更稳定；所有相对路径都以同一个 FormulaSnip 用户数据根目录解析，
    安装位置变化不会导致路径失效。
    """

    def __init__(self, data_root: Path, repository: HistoryRepository) -> None:
        self.data_root = Path(data_root).resolve()
        self.repository = repository
        self.images_dir = self.data_root / "data" / "history_images"
        self.thumbnails_dir = self.data_root / "cache" / "history_thumbnails"
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.thumbnails_dir.mkdir(parents=True, exist_ok=True)
        self._cleanup_abandoned_deletions()
        self.recovery_backup: Path | None = None

    @classmethod
    def open(cls, data_root: Path) -> "HistoryService":
        """打开数据库；损坏时先备份，再重建一个可用数据库。"""
        root = Path(data_root).resolve()
        database = root / "data" / "history.db"
        try:
            repository = HistoryRepository(database)
            return cls(root, repository)
        except (sqlite3.DatabaseError, sqlite3.OperationalError) as exc:
            timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup = database.with_name(f"history.db.corrupt-{timestamp}.bak")
            try:
                if database.exists():
                    database.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(database), str(backup))
                for suffix in ("-wal", "-shm"):
                    sidecar = Path(f"{database}{suffix}")
                    if sidecar.exists():
                        sidecar.unlink()
                service = cls(root, HistoryRepository(database))
                service.recovery_backup = backup if backup.exists() else None
                return service
            except OSError as recovery_exc:
                raise HistoryStorageError(
                    f"历史数据库无法打开，也无法备份重建：{recovery_exc}"
                ) from exc

    def add_success(
        self,
        image_bytes: bytes,
        latex: str,
        source: str,
        *,
        save_original: bool = True,
        max_records: int = 500,
    ) -> tuple[HistoryRecord, bool]:
        """保存成功识别；返回 ``(记录, 是否新建)``。"""
        latex = latex.strip()
        if not latex:
            raise ValueError("LaTeX 为空，不保存历史记录。")

        image, image_hash = self._decode_and_hash(image_bytes)
        latest = self.repository.latest()
        if latest and latest.image_hash == image_hash and latest.latex == latex:
            return latest, False

        record_id = str(uuid.uuid4())
        image_relative: str | None = None
        thumbnail_relative: str | None = None
        written_files: list[Path] = []
        try:
            if save_original:
                original = self.images_dir / f"{record_id}.png"
                self._save_image_atomic(image, original, "PNG")
                written_files.append(original)
                image_relative = self._relative(original)

            thumbnail = image.copy()
            thumbnail.thumbnail((320, 180), Image.Resampling.LANCZOS)
            if thumbnail.mode not in ("RGB", "L"):
                background = Image.new("RGB", thumbnail.size, "white")
                if "A" in thumbnail.getbands():
                    background.paste(thumbnail, mask=thumbnail.getchannel("A"))
                else:
                    background.paste(thumbnail)
                thumbnail = background
            else:
                thumbnail = thumbnail.convert("RGB")
            thumb_file = self.thumbnails_dir / f"{record_id}.jpg"
            self._save_image_atomic(thumbnail, thumb_file, "JPEG", quality=85)
            written_files.append(thumb_file)
            thumbnail_relative = self._relative(thumb_file)

            record = HistoryRecord(
                id=record_id,
                latex=latex,
                image_path=image_relative,
                thumbnail_path=thumbnail_relative,
                source=source,
                created_at=datetime.now(),
                image_hash=image_hash,
                recognition_success=True,
            )
            self.repository.add(record)
        except Exception:
            for path in written_files:
                path.unlink(missing_ok=True)
            raise

        self.enforce_limit(max_records)
        return record, True

    def query(
        self,
        keyword: str = "",
        history_filter: HistoryFilter = HistoryFilter.ALL,
        newest_first: bool = True,
        page: int = 1,
        page_size: int = 30,
        now: datetime | None = None,
    ) -> HistoryPage:
        return self.repository.query(
            keyword, history_filter, newest_first, page, page_size, now
        )

    def get(self, record_id: str) -> HistoryRecord | None:
        return self.repository.get(record_id)

    def set_favorite(self, record_id: str, favorite: bool) -> bool:
        return self.repository.update_favorite(record_id, favorite)

    def set_note(self, record_id: str, note: str) -> bool:
        return self.repository.update_note(record_id, note)

    def delete(self, record_id: str) -> bool:
        record = self.repository.get(record_id)
        if record is None:
            return False
        staged = self._stage_record_files([record])
        try:
            deleted = self.repository.delete(record_id)
        except Exception:
            self._restore_staged_files(staged)
            raise
        if deleted is None:
            self._restore_staged_files(staged)
            return False
        self._finalize_staged_files(staged)
        return True

    def clear(self) -> int:
        records = self.repository.all_records()
        staged = self._stage_record_files(records)
        try:
            deleted = self.repository.clear()
        except Exception:
            self._restore_staged_files(staged)
            raise
        self._finalize_staged_files(staged)
        return len(deleted)

    def enforce_limit(self, max_records: int) -> int:
        max_records = max(1, int(max_records))
        excess = self.repository.count() - max_records
        if excess <= 0:
            return 0
        ids = self.repository.oldest_unfavorite_ids(excess)
        deleted = 0
        for record_id in ids:
            if self.delete(record_id):
                deleted += 1
        return deleted

    def read_original(self, record: HistoryRecord) -> bytes | None:
        path = self.resolve_path(record.image_path)
        if path is None or not path.is_file():
            return None
        return path.read_bytes()

    def read_thumbnail(self, record: HistoryRecord) -> bytes | None:
        path = self.resolve_path(record.thumbnail_path)
        if path is None or not path.is_file():
            return None
        return path.read_bytes()

    def export_record(self, record_id: str, image_target: Path, latex_target: Path) -> None:
        record = self.repository.get(record_id)
        if record is None:
            raise HistoryStorageError("找不到要导出的历史记录。")
        image = self.read_original(record)
        if image is None:
            raise HistoryStorageError("这条记录没有保存原始图片，无法导出 PNG。")
        Path(image_target).write_bytes(image)
        Path(latex_target).write_text(record.latex, encoding="utf-8")

    def export_csv(
        self,
        target: Path,
        keyword: str = "",
        history_filter: HistoryFilter = HistoryFilter.ALL,
        newest_first: bool = True,
    ) -> int:
        records = self.repository.all_for_export(
            keyword, history_filter, newest_first
        )
        # utf-8-sig 会写入 BOM，中文 Windows Excel 可直接正确识别。
        with Path(target).open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["ID", "LaTeX", "创建时间", "来源", "收藏状态", "备注"])
            for record in records:
                writer.writerow(
                    [
                        record.id,
                        record.latex,
                        record.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                        record.source,
                        "是" if record.is_favorite else "否",
                        record.note,
                    ]
                )
        return len(records)

    def resolve_path(self, relative: str | None) -> Path | None:
        if not relative:
            return None
        candidate = (self.data_root / relative).resolve()
        try:
            candidate.relative_to(self.data_root)
        except ValueError as exc:
            raise HistoryStorageError("历史记录包含不安全的图片路径。") from exc
        return candidate

    def _relative(self, path: Path) -> str:
        return path.resolve().relative_to(self.data_root).as_posix()

    def _stage_record_files(
        self, records: list[HistoryRecord]
    ) -> list[tuple[Path, Path]]:
        """先原子改名，确保文件被占用时不会提前删除数据库记录。"""
        staged: list[tuple[Path, Path]] = []
        try:
            for record in records:
                for relative in (record.image_path, record.thumbnail_path):
                    original = self.resolve_path(relative)
                    if original is None or not original.exists():
                        continue
                    pending = original.with_name(
                        f".deleting-{uuid.uuid4().hex}-{original.name}"
                    )
                    os.replace(original, pending)
                    staged.append((original, pending))
        except OSError as exc:
            self._restore_staged_files(staged)
            raise HistoryStorageError(
                f"图片文件正在被占用或无法删除，历史记录未删除：{exc}"
            ) from exc
        return staged

    @staticmethod
    def _restore_staged_files(staged: list[tuple[Path, Path]]) -> None:
        for original, pending in reversed(staged):
            if pending.exists():
                try:
                    os.replace(pending, original)
                except OSError:
                    # 极少数回滚失败会在下次启动由待删除文件清理处理。
                    pass

    @staticmethod
    def _finalize_staged_files(staged: list[tuple[Path, Path]]) -> None:
        errors: list[OSError] = []
        for _original, pending in staged:
            try:
                pending.unlink(missing_ok=True)
            except OSError as exc:
                errors.append(exc)
        if errors:
            raise HistoryStorageError(
                "记录已删除，但部分临时图片清理失败；程序下次启动会再次清理。"
            )

    def _cleanup_abandoned_deletions(self) -> None:
        """清理由异常退出留下的待删除图片，不读取或记录图片内容。"""
        for directory in (self.images_dir, self.thumbnails_dir):
            for pending in directory.glob(".deleting-*"):
                try:
                    pending.unlink()
                except OSError:
                    pass

    @staticmethod
    def _decode_and_hash(image_bytes: bytes) -> tuple[Image.Image, str]:
        if not image_bytes:
            raise InvalidHistoryImage("图片数据为空。")
        try:
            with Image.open(io.BytesIO(image_bytes)) as source:
                source.verify()
            with Image.open(io.BytesIO(image_bytes)) as source:
                image = source.convert("RGBA")
                image.load()
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise InvalidHistoryImage("无法保存损坏或不支持的历史图片。") from exc
        digest = hashlib.sha256()
        digest.update(f"{image.width}x{image.height}:RGBA".encode("ascii"))
        digest.update(image.tobytes())
        return image, digest.hexdigest()

    @staticmethod
    def _save_image_atomic(
        image: Image.Image, target: Path, image_format: str, **options: object
    ) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        try:
            image.save(temporary, format=image_format, **options)
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
