from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QAction, QGuiApplication, QImage, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from .config import APP_NAME, AppConfig, ConfigStore
from .floating_ball import FloatingBall
from .icons import create_placeholder_pixmap, create_tray_icon
from .settings_dialog import SettingsDialog
from .storage import ImageRecord, ImageStore


class ClipOrbController(QObject):
    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.config_store = ConfigStore()
        self.config = self.config_store.load()
        self.image_store = ImageStore()
        self.history: list[ImageRecord] = []
        self.history_index = -1
        self._ignore_next_clipboard_change = False

        self.floating_ball = FloatingBall()
        self.floating_ball.previous_requested.connect(self.show_previous)
        self.floating_ball.next_requested.connect(self.show_next)
        self.floating_ball.position_changed.connect(self._save_ball_position)
        self.floating_ball.collapsed_changed.connect(self._save_collapsed_state)
        self.floating_ball.copy_requested.connect(self.copy_current_image)
        self.floating_ball.copy_path_requested.connect(self.copy_current_image_path)
        self.floating_ball.reveal_requested.connect(self.reveal_current_image)
        self.floating_ball.move(self.config.floating_ball_x, self.config.floating_ball_y)
        self.floating_ball.set_collapsed(self.config.floating_ball_collapsed)

        self.tray_icon = QSystemTrayIcon(create_tray_icon(), self.app)
        self.tray_icon.setToolTip(APP_NAME)
        self.tray_icon.activated.connect(self._handle_tray_activated)

        self.toggle_ball_action = QAction("", self)
        self.toggle_ball_action.triggered.connect(self.toggle_ball_visibility)
        self.settings_action = QAction("设置", self)
        self.settings_action.triggered.connect(self.open_settings)
        self.open_folder_action = QAction("打开图片目录", self)
        self.open_folder_action.triggered.connect(self.open_save_directory)
        self.quit_action = QAction("退出", self)
        self.quit_action.triggered.connect(self.shutdown)

        tray_menu = QMenu()
        tray_menu.addAction(self.toggle_ball_action)
        tray_menu.addAction(self.settings_action)
        tray_menu.addAction(self.open_folder_action)
        tray_menu.addSeparator()
        tray_menu.addAction(self.quit_action)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.show()

        self.clipboard = QGuiApplication.clipboard()
        self.clipboard.dataChanged.connect(self.handle_clipboard_change)

        self.reload_history()
        self._sync_visibility()

    def handle_clipboard_change(self) -> None:
        if self._ignore_next_clipboard_change:
            self._ignore_next_clipboard_change = False
            return

        if not self.config.floating_ball_visible:
            return

        mime_data = self.clipboard.mimeData()
        if mime_data is None or not mime_data.hasImage():
            return

        image = self.clipboard.image()
        if image.isNull():
            pixmap = self.clipboard.pixmap()
            if pixmap.isNull():
                return
            image = pixmap.toImage()

        record = self.image_store.save_image(image, self.config)
        if record is None:
            return

        self.reload_history(select_path=record.path)
        self.floating_ball.show()

    def reload_history(self, select_path: Path | None = None) -> None:
        current_path = select_path
        if current_path is None and 0 <= self.history_index < len(self.history):
            current_path = self.history[self.history_index].path

        self.history = self.image_store.list_images(self.config)
        if not self.history:
            self.history_index = -1
            self.floating_ball.set_thumbnail(create_placeholder_pixmap(), None)
            self.floating_ball.set_navigation_enabled(False, False)
            return

        if current_path is not None:
            for index, record in enumerate(self.history):
                if record.path == current_path:
                    self.history_index = index
                    break
            else:
                self.history_index = 0
        else:
            self.history_index = 0

        self._render_current_image()

    def show_previous(self) -> None:
        if self.history_index < 0 or self.history_index >= len(self.history) - 1:
            return
        self.history_index += 1
        self._render_current_image()

    def show_next(self) -> None:
        if self.history_index <= 0:
            return
        self.history_index -= 1
        self._render_current_image()

    def toggle_ball_visibility(self) -> None:
        self.config.floating_ball_visible = not self.config.floating_ball_visible
        self.config_store.save(self.config)
        self._sync_visibility()

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.config, self.floating_ball)
        if dialog.exec() == SettingsDialog.DialogCode.Accepted:
            updated = dialog.build_config(self.config)
            self.config = updated
            Path(self.config.save_dir).mkdir(parents=True, exist_ok=True)
            self.image_store.prune_images(self.config)
            self.config_store.save(self.config)
            self.reload_history()
            self._sync_visibility()

    def open_save_directory(self) -> None:
        save_dir = Path(self.config.save_dir)
        save_dir.mkdir(parents=True, exist_ok=True)
        os.startfile(save_dir)  # type: ignore[attr-defined]

    def copy_current_image(self) -> None:
        record = self._current_record()
        if record is None or not record.path.exists():
            return

        image = QImage(str(record.path))
        if image.isNull():
            return

        self._ignore_next_clipboard_change = True
        self.clipboard.setImage(image)
        QTimer.singleShot(1000, self._clear_clipboard_ignore)

        record.path.touch()
        self.reload_history(select_path=record.path)
        self.floating_ball.show()

    def reveal_current_image(self) -> None:
        record = self._current_record()
        if record is None or not record.path.exists():
            return

        subprocess.Popen(["explorer", f"/select,{record.path}"])

    def copy_current_image_path(self) -> None:
        record = self._current_record()
        if record is None or not record.path.exists():
            return
        self.clipboard.setText(str(record.path))

    def shutdown(self) -> None:
        self.config_store.save(self.config)
        self.tray_icon.hide()
        self.floating_ball.close()
        self.app.quit()

    def _render_current_image(self) -> None:
        if self.history_index < 0 or self.history_index >= len(self.history):
            self.floating_ball.set_thumbnail(create_placeholder_pixmap(), None)
            self.floating_ball.set_navigation_enabled(False, False)
            return

        record = self.history[self.history_index]
        pixmap = QPixmap(str(record.path))
        if pixmap.isNull():
            self.reload_history()
            return

        self.floating_ball.set_thumbnail(pixmap, record.path)
        self.floating_ball.set_navigation_enabled(
            can_previous=self.history_index < len(self.history) - 1,
            can_next=self.history_index > 0,
        )

    def _save_ball_position(self, x: int, y: int) -> None:
        self.config.floating_ball_x = x
        self.config.floating_ball_y = y
        self.config_store.save(self.config)

    def _save_collapsed_state(self, collapsed: bool) -> None:
        self.config.floating_ball_collapsed = collapsed
        self.config_store.save(self.config)

    def _sync_visibility(self) -> None:
        if self.config.floating_ball_visible:
            self.floating_ball.set_collapsed(self.config.floating_ball_collapsed)
            self.floating_ball.show()
        else:
            self.floating_ball.hide()
        self.toggle_ball_action.setText("隐藏悬浮球" if self.config.floating_ball_visible else "显示悬浮球")

    def _handle_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_ball_visibility()

    def _current_record(self) -> ImageRecord | None:
        if self.history_index < 0 or self.history_index >= len(self.history):
            return None
        return self.history[self.history_index]

    def _clear_clipboard_ignore(self) -> None:
        self._ignore_next_clipboard_change = False


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(None, APP_NAME, "当前系统不可用系统托盘，程序无法启动。")
        return 1

    controller = ClipOrbController(app)
    app.aboutToQuit.connect(lambda: controller.config_store.save(controller.config))
    return app.exec()
