from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from .config import AppConfig


@dataclass
class ImageRecord:
    path: Path
    created_at: float
    digest: str | None = None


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

    def save_new_image(self, image: QImage, config: AppConfig) -> ImageRecord | None:
        digest = self._image_digest(image)
        if digest is None:
            return None
        if digest == self._last_digest and self._last_record is not None:
            return None
        return self._persist_image(image, config, digest)

    def ensure_image_saved(self, image: QImage, config: AppConfig) -> ImageRecord | None:
        digest = self._image_digest(image)
        if digest is None:
            return None
        if (
            digest == self._last_digest
            and self._last_record is not None
            and self._last_record.path.exists()
        ):
            return self._last_record
        return self._persist_image(image, config, digest)

    def prune_images(self, config: AppConfig) -> None:
        records = self.list_images(config)
        for record in records[config.max_images :]:
            try:
                record.path.unlink(missing_ok=True)
            except OSError:
                continue

    def _persist_image(self, image: QImage, config: AppConfig, digest: str) -> ImageRecord | None:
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
        self.prune_images(config)
        return record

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
