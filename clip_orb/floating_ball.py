from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QMimeData, QUrl, Signal
from PySide6.QtGui import QColor, QDrag, QMouseEvent, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)

from .icons import create_placeholder_pixmap


def _rounded_rect_path(rect: QRect, top_left: int, top_right: int, bottom_right: int, bottom_left: int) -> QPainterPath:
    left = float(rect.left())
    top = float(rect.top())
    right = float(rect.right()) + 1.0
    bottom = float(rect.bottom()) + 1.0

    tl = min(float(top_left), (right - left) / 2.0, (bottom - top) / 2.0)
    tr = min(float(top_right), (right - left) / 2.0, (bottom - top) / 2.0)
    br = min(float(bottom_right), (right - left) / 2.0, (bottom - top) / 2.0)
    bl = min(float(bottom_left), (right - left) / 2.0, (bottom - top) / 2.0)

    path = QPainterPath()
    path.moveTo(left + tl, top)
    path.lineTo(right - tr, top)
    if tr:
        path.quadTo(right, top, right, top + tr)
    path.lineTo(right, bottom - br)
    if br:
        path.quadTo(right, bottom, right - br, bottom)
    path.lineTo(left + bl, bottom)
    if bl:
        path.quadTo(left, bottom, left, bottom - bl)
    path.lineTo(left, top + tl)
    if tl:
        path.quadTo(left, top, left + tl, top)
    path.closeSubpath()
    return path


class ThumbnailLabel(QLabel):
    double_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._path: Path | None = None
        self._pixmap = create_placeholder_pixmap(64)
        self._drag_start = QPoint()
        self.setFixedSize(64, 64)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMouseTracking(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

    def set_image(self, pixmap: QPixmap, path: Path | None) -> None:
        self._pixmap = pixmap if not pixmap.isNull() else create_placeholder_pixmap(64)
        self._path = path
        self.setToolTip(str(path) if path else "等待剪贴板图片")
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect()
        clip_path = _rounded_rect_path(rect, 17, 0, 0, 17)
        painter.setClipPath(clip_path)

        scaled = self._pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)
        painter.setClipping(False)

        painter.setPen(QPen(QColor(255, 255, 255, 34), 1))
        painter.drawPath(clip_path)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        if self._path is None or not self._path.exists() or self._pixmap.isNull():
            return
        if (event.position().toPoint() - self._drag_start).manhattanLength() < 8:
            return

        drag = QDrag(self)
        mime_data = QMimeData()
        mime_data.setUrls([QUrl.fromLocalFile(str(self._path))])
        drag.setMimeData(mime_data)
        drag.setPixmap(self._drag_pixmap())
        drag.setHotSpot(event.position().toPoint())
        drag.exec(Qt.DropAction.CopyAction)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._path is not None:
            self.double_clicked.emit()
        super().mouseDoubleClickEvent(event)

    def _drag_pixmap(self) -> QPixmap:
        drag_pixmap = QPixmap(self.size())
        drag_pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(drag_pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = _rounded_rect_path(self.rect(), 17, 0, 0, 17)
        painter.setClipPath(path)

        scaled = self._pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)
        painter.end()
        return drag_pixmap


class PreviewImageLabel(QLabel):
    double_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMouseTracking(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit()
        super().mouseDoubleClickEvent(event)


class DragRail(QFrame):
    drag_started = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_finished = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._dragging = False
        self.setObjectName("dragRail")
        self.setMouseTracking(True)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self.drag_started.emit(event.globalPosition().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging and event.buttons() & Qt.MouseButton.LeftButton:
            self.drag_moved.emit(event.globalPosition().toPoint())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.drag_finished.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class PreviewOverlay(QWidget):
    context_menu_requested = Signal(QPoint)

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._current_path: Path | None = None
        self._max_preview_size = QSize(1600, 1200)
        self._context_menu_open = False

        self.image_label = PreviewImageLabel(self)
        self.image_label.double_clicked.connect(self.hide)
        self.image_label.customContextMenuRequested.connect(self._emit_context_menu)
        self.image_label.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.image_label)

    def show_preview(self, pixmap: QPixmap, anchor_rect: QRect, path: Path | None) -> None:
        source = pixmap
        self._current_path = path
        if path is not None and path.exists():
            loaded = QPixmap(str(path))
            if not loaded.isNull():
                source = loaded

        if source.isNull():
            self.hide()
            return

        screen = QGuiApplication.screenAt(anchor_rect.center()) or QGuiApplication.primaryScreen()
        if screen is None:
            return

        available = screen.availableGeometry()
        max_width = min(int(available.width() * 0.82), self._max_preview_size.width())
        max_height = min(int(available.height() * 0.88), self._max_preview_size.height())

        if source.width() > max_width or source.height() > max_height:
            display = source.scaled(
                QSize(max_width, max_height),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        else:
            display = source

        self.image_label.setPixmap(display)
        self.image_label.resize(display.size())
        self.resize(display.size())

        x = anchor_rect.left() - self.width() - 10
        if x < available.left():
            x = anchor_rect.right() + 10

        y = anchor_rect.center().y() - self.height() // 2
        y = max(available.top(), min(y, available.bottom() - self.height() + 1))
        x = max(available.left(), min(x, available.right() - self.width() + 1))

        self.move(x, y)
        self.show()
        self.raise_()

    def leaveEvent(self, event) -> None:
        if not self._context_menu_open:
            self.hide()
        super().leaveEvent(event)

    def _emit_context_menu(self, pos: QPoint) -> None:
        self._context_menu_open = True
        self.context_menu_requested.emit(self.image_label.mapToGlobal(pos))

    def set_context_menu_open(self, open_state: bool) -> None:
        self._context_menu_open = open_state


class FloatingBall(QWidget):
    previous_requested = Signal()
    next_requested = Signal()
    position_changed = Signal(int, int)
    collapsed_changed = Signal(bool)
    copy_requested = Signal()
    copy_path_requested = Signal()
    reveal_requested = Signal()

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self._drag_offset = QPoint()
        self._dragging_window = False
        self._expanded_position = QPoint(100, 100)
        self._expanded_size = QSize(96, 64)
        self._collapsed_size = QSize(22, 46)
        self._collapsed = False
        self._current_pixmap = create_placeholder_pixmap(64)
        self._current_path: Path | None = None
        self.preview_overlay = PreviewOverlay()
        self.preview_overlay.context_menu_requested.connect(self._show_context_menu)

        self.setWindowTitle("PixBridge")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.setStyleSheet(
            """
            QFrame#container {
                background: transparent;
            }
            QFrame#dragRail {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 rgba(17, 24, 39, 0.96),
                    stop:1 rgba(30, 41, 59, 0.92));
                border-top-right-radius: 16px;
                border-bottom-right-radius: 16px;
            }
            QPushButton {
                background: rgba(255, 255, 255, 0.12);
                color: rgba(255, 255, 255, 0.96);
                border: none;
                border-radius: 7px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.22);
            }
            QPushButton:disabled {
                color: rgba(255, 255, 255, 0.28);
                background: rgba(255, 255, 255, 0.06);
            }
            """
        )

        root_layout = QStackedLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        self._stack = root_layout

        expanded_page = QWidget(self)
        expanded_layout = QVBoxLayout(expanded_page)
        expanded_layout.setContentsMargins(0, 0, 0, 0)

        container = QFrame(expanded_page)
        container.setObjectName("container")
        expanded_layout.addWidget(container)

        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        self.thumbnail = ThumbnailLabel()
        self.thumbnail.set_image(self._current_pixmap, None)
        self.thumbnail.double_clicked.connect(self.toggle_preview)
        self.thumbnail.customContextMenuRequested.connect(
            lambda pos: self._show_context_menu(self.thumbnail.mapToGlobal(pos))
        )

        self.drag_rail = DragRail()
        self.drag_rail.setFixedWidth(32)
        self.drag_rail.drag_started.connect(self._start_window_drag)
        self.drag_rail.drag_moved.connect(self._move_window_drag)
        self.drag_rail.drag_finished.connect(self._finish_window_drag)

        actions = QVBoxLayout()
        actions.setContentsMargins(5, 5, 9, 5)
        actions.setSpacing(3)

        self.previous_button = QPushButton("◀")
        self.previous_button.setFixedSize(15, 15)
        self.previous_button.setToolTip("上一张")
        self.previous_button.clicked.connect(self.previous_requested.emit)

        self.next_button = QPushButton("▶")
        self.next_button.setFixedSize(15, 15)
        self.next_button.setToolTip("下一张")
        self.next_button.clicked.connect(self.next_requested.emit)

        self.collapse_button = QPushButton("×")
        self.collapse_button.setFixedSize(15, 15)
        self.collapse_button.setToolTip("收起到右侧")
        self.collapse_button.clicked.connect(lambda: self.set_collapsed(True))

        actions.addWidget(self.previous_button)
        actions.addWidget(self.next_button)
        actions.addWidget(self.collapse_button)
        actions.addStretch()

        row.addWidget(self.thumbnail)
        row.addWidget(self.drag_rail)
        self.drag_rail.setLayout(actions)

        collapsed_page = QWidget(self)
        collapsed_layout = QVBoxLayout(collapsed_page)
        collapsed_layout.setContentsMargins(0, 0, 0, 0)
        self.expand_button = QPushButton("◀")
        self.expand_button.setFixedSize(self._collapsed_size)
        self.expand_button.setToolTip("展开悬浮球")
        self.expand_button.setStyleSheet(
            """
            QPushButton {
                background: rgba(15, 23, 42, 0.92);
                color: white;
                border: 1px solid rgba(148, 163, 184, 0.18);
                border-top-left-radius: 10px;
                border-bottom-left-radius: 10px;
                border-top-right-radius: 0;
                border-bottom-right-radius: 0;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: rgba(30, 41, 59, 0.96);
            }
            """
        )
        self.expand_button.clicked.connect(lambda: self.set_collapsed(False))
        collapsed_layout.addWidget(self.expand_button)

        self._stack.addWidget(expanded_page)
        self._stack.addWidget(collapsed_page)
        self._apply_state_geometry()

    def set_thumbnail(self, pixmap: QPixmap, path: Path | None) -> None:
        self._current_pixmap = pixmap if not pixmap.isNull() else create_placeholder_pixmap(64)
        self._current_path = path
        self.thumbnail.set_image(self._current_pixmap, path)
        if self.preview_overlay.isVisible() and path is not None:
            self._show_preview()

    def set_navigation_enabled(self, can_previous: bool, can_next: bool) -> None:
        self.previous_button.setEnabled(can_previous)
        self.next_button.setEnabled(can_next)

    def set_collapsed(self, collapsed: bool) -> None:
        if self._collapsed == collapsed:
            return
        self._collapsed = collapsed
        if collapsed:
            self.preview_overlay.hide()
            self._dock_to_right_edge()
            self._stack.setCurrentIndex(1)
        else:
            self._restore_from_edge()
            self._stack.setCurrentIndex(0)
        self._apply_state_geometry()
        self.collapsed_changed.emit(collapsed)

    def is_collapsed(self) -> bool:
        return self._collapsed

    def toggle_preview(self) -> None:
        if self.preview_overlay.isVisible():
            self.preview_overlay.hide()
            return
        self._show_preview()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._collapsed:
            self._dragging_window = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging_window and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging_window:
            self._dragging_window = False
            self._expanded_position = self.pos()
            self.position_changed.emit(self.x(), self.y())
        super().mouseReleaseEvent(event)

    def move(self, *args) -> None:
        if len(args) == 1 and isinstance(args[0], QPoint):
            point = args[0]
            self._expanded_position = QPoint(point.x(), point.y())
            super().move(point)
            return
        if len(args) == 2:
            x = int(args[0])
            y = int(args[1])
            self._expanded_position = QPoint(x, y)
            super().move(x, y)
            return
        raise TypeError("move expects QPoint or x, y")

    def hide(self) -> None:
        self.preview_overlay.hide()
        super().hide()

    def close(self) -> bool:
        self.preview_overlay.close()
        return super().close()

    def _apply_state_geometry(self) -> None:
        size = self._collapsed_size if self._collapsed else self._expanded_size
        self.setFixedSize(size)

    def _show_preview(self) -> None:
        if self._current_path is None or self._current_pixmap.isNull():
            return
        self.preview_overlay.show_preview(self._current_pixmap, self.thumbnail_global_rect(), self._current_path)

    def thumbnail_global_rect(self) -> QRect:
        top_left = self.thumbnail.mapToGlobal(QPoint(0, 0))
        return QRect(top_left, self.thumbnail.size())

    def _dock_to_right_edge(self) -> None:
        screen = QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        y = max(available.top(), min(self._expanded_position.y(), available.bottom() - self._collapsed_size.height() + 1))
        x = available.right() - self._collapsed_size.width() + 1
        super().move(x, y)

    def _restore_from_edge(self) -> None:
        screen = QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        if screen is None:
            super().move(self._expanded_position)
            return
        available = screen.availableGeometry()
        x = min(self._expanded_position.x(), available.right() - self._expanded_size.width() + 1)
        y = min(self._expanded_position.y(), available.bottom() - self._expanded_size.height() + 1)
        x = max(available.left(), x)
        y = max(available.top(), y)
        super().move(x, y)

    def _start_window_drag(self, global_pos: QPoint) -> None:
        self._dragging_window = True
        self._drag_offset = global_pos - self.frameGeometry().topLeft()

    def _move_window_drag(self, global_pos: QPoint) -> None:
        if not self._dragging_window:
            return
        target = global_pos - self._drag_offset
        self.move(target.x(), target.y())

    def _finish_window_drag(self) -> None:
        if not self._dragging_window:
            return
        self._dragging_window = False
        self._expanded_position = self.pos()
        self.position_changed.emit(self.x(), self.y())

    def _show_context_menu(self, global_pos: QPoint) -> None:
        if self._current_path is None or not self._current_path.exists():
            return

        self.preview_overlay.set_context_menu_open(True)
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        menu.setStyleSheet(
            """
            QMenu {
                background: rgba(255, 255, 255, 0.98);
                border: 1px solid rgba(15, 23, 42, 0.08);
                border-radius: 12px;
                padding: 6px;
            }
            QMenu::item {
                color: #111827;
                background: transparent;
                padding: 8px 12px;
                border-radius: 8px;
                margin: 1px 0;
                font-size: 12px;
            }
            QMenu::item:selected {
                background: rgba(15, 23, 42, 0.07);
                color: #111827;
            }
            QMenu::separator {
                height: 1px;
                margin: 4px 8px;
                background: rgba(148, 163, 184, 0.18);
            }
            """
        )
        copy_action = menu.addAction("复制原图到剪贴板")
        copy_path_action = menu.addAction("复制图片路径")
        menu.addSeparator()
        reveal_action = menu.addAction("在资源管理器中打开")
        chosen = menu.exec(global_pos)
        self.preview_overlay.set_context_menu_open(False)
        if chosen == copy_action:
            self.copy_requested.emit()
            self.preview_overlay.hide()
        elif chosen == copy_path_action:
            self.copy_path_requested.emit()
            self.preview_overlay.hide()
        elif chosen == reveal_action:
            self.reveal_requested.emit()
            self.preview_overlay.hide()
