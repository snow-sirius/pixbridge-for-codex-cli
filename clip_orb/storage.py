from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from .config import AppConfig

IMAGE_INDEX_FILENAME = "clip_orb_index.json"
SOURCE_CLIPBOARD_IMAGE = "clipboard_image"
SOURCE_EXPLORER_FILE = "explorer_file"


@dataclass
class ImageRecord:
    path: Path
    created_at: float
    digest: str | None = None


@dataclass
class ManagedImageMeta:
    managed_name: str
    created_at: float
    digest: str | None = None
    source_type: str = SOURCE_CLIPBOARD_IMAGE
    original_path: str | None = None


class ImageStore:
    def __init__(self) -> None:
        self._last_digest: str | None = None
        self._last_record: ImageRecord | None = None

    def list_images(self, config: AppConfig) -> list[ImageRecord]:
        save_dir = Path(config.save_dir)
        if not save_dir.exists():
            return []

        files = [
            file
            for file in save_dir.iterdir()
            if file.is_file() and file.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
        ]
        files.sort(key=lambda item: item.stat().st_mtime, reverse=True)
        return [ImageRecord(path=file, created_at=file.stat().st_mtime) for file in files]

    def save_new_image(
        self,
        image: QImage,
        config: AppConfig,
        source_type: str = SOURCE_CLIPBOARD_IMAGE,
        original_path: Path | None = None,
    ) -> ImageRecord | None:
        digest = self._image_digest(image)
        if digest is None:
            return None
        if digest == self._last_digest and self._last_record is not None:
            self._update_record_metadata(config, self._last_record, source_type, original_path)
            return None
        return self._persist_image(image, config, digest, source_type, original_path)

    def ensure_image_saved(
        self,
        image: QImage,
        config: AppConfig,
        source_type: str = SOURCE_CLIPBOARD_IMAGE,
        original_path: Path | None = None,
    ) -> ImageRecord | None:
        digest = self._image_digest(image)
        if digest is None:
            return None
        if (
            digest == self._last_digest
            and self._last_record is not None
            and self._last_record.path.exists()
        ):
            self._update_record_metadata(config, self._last_record, source_type, original_path)
            return self._last_record
        return self._persist_image(image, config, digest, source_type, original_path)

    def prune_images(self, config: AppConfig) -> None:
        records = self.list_images(config)
        for record in records[config.max_images :]:
            try:
                record.path.unlink(missing_ok=True)
            except OSError:
                continue
        self._sync_index(config)

    def find_managed_path_for_original_path(self, config: AppConfig, original_path: Path) -> Path | None:
        target = self._normalize_path(original_path)
        if target is None:
            return None

        save_dir = Path(config.save_dir)
        for entry in self._load_index_entries(config):
            if self._normalize_path(entry.original_path) != target:
                continue
            managed_path = save_dir / entry.managed_name
            if managed_path.exists():
                return managed_path
        return None

    def _persist_image(
        self,
        image: QImage,
        config: AppConfig,
        digest: str,
        source_type: str,
        original_path: Path | None,
    ) -> ImageRecord | None:
        if image.isNull():
            return None

        save_dir = Path(config.save_dir)
        save_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        file_path = save_dir / f"clip_{timestamp}.png"
        if not image.save(str(file_path), "PNG"):
            return None

        record = ImageRecord(path=file_path, created_at=file_path.stat().st_mtime, digest=digest)
        self._last_digest = digest
        self._last_record = record
        self._update_record_metadata(config, record, source_type, original_path)
        self.prune_images(config)
        return record

    def _update_record_metadata(
        self,
        config: AppConfig,
        record: ImageRecord,
        source_type: str,
        original_path: Path | None,
    ) -> None:
        entries = self._load_index_entries(config)
        updated = ManagedImageMeta(
            managed_name=record.path.name,
            created_at=record.created_at,
            digest=record.digest,
            source_type=source_type,
            original_path=str(original_path) if original_path is not None else None,
        )

        filtered = [entry for entry in entries if entry.managed_name != updated.managed_name]
        filtered.insert(0, updated)
        self._write_index_entries(config, filtered[: config.max_images])

    def _sync_index(self, config: AppConfig) -> None:
        records = self.list_images(config)
        existing = {entry.managed_name: entry for entry in self._load_index_entries(config)}
        synced: list[ManagedImageMeta] = []

        for record in records[: config.max_images]:
            entry = existing.get(record.path.name)
            if entry is None:
                entry = ManagedImageMeta(
                    managed_name=record.path.name,
                    created_at=record.created_at,
                    digest=record.digest,
                )
            else:
                entry.created_at = record.created_at
                if record.digest is not None:
                    entry.digest = record.digest
            synced.append(entry)

        self._write_index_entries(config, synced)

    def _index_path(self, config: AppConfig) -> Path:
        return Path(config.save_dir) / IMAGE_INDEX_FILENAME

    def _load_index_entries(self, config: AppConfig) -> list[ManagedImageMeta]:
        index_path = self._index_path(config)
        if not index_path.exists():
            return []

        try:
            payload = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []

        raw_entries = payload.get("images", []) if isinstance(payload, dict) else []
        if not isinstance(raw_entries, list):
            return []

        entries: list[ManagedImageMeta] = []
        for raw in raw_entries:
            if not isinstance(raw, dict):
                continue
            managed_name = raw.get("managed_name")
            created_at = raw.get("created_at")
            if not isinstance(managed_name, str) or not managed_name:
                continue
            if not isinstance(created_at, (int, float)):
                continue
            entries.append(
                ManagedImageMeta(
                    managed_name=managed_name,
                    created_at=float(created_at),
                    digest=raw.get("digest") if isinstance(raw.get("digest"), str) else None,
                    source_type=raw.get("source_type") if isinstance(raw.get("source_type"), str) else SOURCE_CLIPBOARD_IMAGE,
                    original_path=raw.get("original_path") if isinstance(raw.get("original_path"), str) else None,
                )
            )
        return entries

    def _write_index_entries(self, config: AppConfig, entries: list[ManagedImageMeta]) -> None:
        index_path = self._index_path(config)
        index_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "images": [asdict(entry) for entry in entries],
        }
        index_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _normalize_path(path: Path | str | None) -> str | None:
        if path is None:
            return None
        return os.path.normcase(os.path.normpath(str(path)))

    @staticmethod
    def _image_digest(image: QImage) -> str | None:
        if image.isNull():
            return None
        image_bytes = ImageStore._image_to_png_bytes(image)
        return hashlib.sha1(image_bytes).hexdigest()

    @staticmethod
    def _image_to_png_bytes(image: QImage) -> bytes:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        return bytes(buffer.data())
