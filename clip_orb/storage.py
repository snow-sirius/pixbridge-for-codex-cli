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


class ImageStore:
    def __init__(self) -> None:
        self._last_digest: str | None = None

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

    def save_image(self, image: QImage, config: AppConfig) -> ImageRecord | None:
        if image.isNull():
            return None

        image_bytes = self._image_to_png_bytes(image)
        digest = hashlib.sha1(image_bytes).hexdigest()
        if digest == self._last_digest:
            return None

        save_dir = Path(config.save_dir)
        save_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        file_path = save_dir / f"clip_{timestamp}.png"
        if not image.save(str(file_path), "PNG"):
            return None

        self._last_digest = digest
        self.prune_images(config)
        return ImageRecord(path=file_path, created_at=file_path.stat().st_mtime)

    def prune_images(self, config: AppConfig) -> None:
        records = self.list_images(config)
        for record in records[config.max_images :]:
            try:
                record.path.unlink(missing_ok=True)
            except OSError:
                continue

    @staticmethod
    def _image_to_png_bytes(image: QImage) -> bytes:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        return bytes(buffer.data())
