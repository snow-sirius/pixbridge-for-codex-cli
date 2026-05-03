from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

ASSET_DIR = Path(__file__).resolve().parent.parent / "img"
APP_ICON_PATH = ASSET_DIR / "logo.png"


def load_app_icon() -> QIcon:
    if APP_ICON_PATH.exists():
        icon = QIcon(str(APP_ICON_PATH))
        if not icon.isNull():
            return icon
    return create_tray_icon()


def create_tray_icon() -> QIcon:
    icon = load_app_icon()
    if not icon.isNull():
        return icon

    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    painter.setBrush(QColor("#1f6feb"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QRectF(6, 6, 52, 52))

    painter.setBrush(QColor("#ffffff"))
    painter.drawEllipse(QRectF(16, 16, 32, 32))

    painter.setBrush(QColor("#1f6feb"))
    painter.drawRoundedRect(QRectF(24, 24, 16, 16), 4, 4)

    painter.end()
    return QIcon(pixmap)


def create_placeholder_pixmap(size: int = 84) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#f3f4f6"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(QRectF(0, 0, size, size), 18, 18)

    painter.setPen(QPen(QColor("#9ca3af"), 3))
    painter.drawRoundedRect(QRectF(16, 18, size - 32, size - 36), 10, 10)
    painter.drawLine(24, size - 28, size // 2 - 4, size // 2 + 4)
    painter.drawLine(size // 2 - 4, size // 2 + 4, size - 24, size - 34)
    painter.drawEllipse(QPointF(size - 28, 28), 5, 5)
    painter.end()
    return pixmap
