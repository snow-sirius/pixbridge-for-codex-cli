from __future__ import annotations

from dataclasses import dataclass
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

from PySide6.QtCore import QMimeData, QObject, QPoint, QTimer
from PySide6.QtGui import QAction, QCursor, QGuiApplication, QImage, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from .config import APP_NAME, AppConfig, ConfigStore
from .floating_ball import FloatingBall
from .hotkeys import DEFAULT_FLOATING_BALL_TOGGLE_HOTKEY, PASTE_HOTKEY, normalize_hotkey_text
from .icons import create_placeholder_pixmap, create_tray_icon, load_app_icon
from .rule_prompt_dialog import RulePromptDialog
from .rules import ACTION_ALWAYS, ACTION_NEVER, RuleStore, TargetRule
from .settings_dialog import SettingsDialog
from .storage import (
    SOURCE_CLIPBOARD_IMAGE,
    SOURCE_EXPLORER_FILE,
    ImageRecord,
    ImageStore,
)
from .windows_integration import (
    ForegroundTargetResolver,
    KeyboardPasteMonitor,
    PasteDecision,
    PasteRequest,
    StartupManager,
    WindowsPasteBridge,
    inject_text,
)

logger = logging.getLogger("clip_orb.controller")
SUPPORTED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


@dataclass(frozen=True)
class ClipboardImageSource:
    image: QImage
    file_path: Path | None = None

    def describe(self) -> str:
        if self.file_path is None:
            return "clipboard image data"
        return f"clipboard file {self.file_path}"

    @property
    def source_type(self) -> str:
        if self.file_path is not None:
            return SOURCE_EXPLORER_FILE
        return SOURCE_CLIPBOARD_IMAGE

    @property
    def original_path(self) -> Path | None:
        return self.file_path


class PixBridgeController(QObject):
    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.config_store = ConfigStore()
        self.config = self.config_store.load()
        self.image_store = ImageStore()
        self.rule_store = RuleStore()
        self.history: list[ImageRecord] = []
        self.history_index = -1
        self._ignore_next_clipboard_change = False
        self._last_saved_record: ImageRecord | None = None
        self._last_clipboard_source: ClipboardImageSource | None = None
        self._rule_prompt_open = False
        self._rule_prompt_cooldowns: dict[tuple[str, str], float] = {}
        self._floating_ball_visible = self.config.show_floating_ball_on_startup
        self.startup_manager = StartupManager(self._startup_command())
        self.config.launch_at_startup = self.startup_manager.is_enabled()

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
        self.toggle_ball_action.triggered.connect(lambda: self.toggle_ball_visibility(False))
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

        self.keyboard_monitor = KeyboardPasteMonitor()
        self.keyboard_monitor.ctrl_v_pressed.connect(self.handle_global_paste)
        self.keyboard_monitor.hotkey_pressed.connect(self._handle_registered_hotkey)
        self.keyboard_monitor.register_hotkey(PASTE_HOTKEY)
        self._floating_ball_toggle_hotkey = self._normalize_toggle_hotkey(self.config.floating_ball_toggle_hotkey)
        self.keyboard_monitor.register_hotkey(self._floating_ball_toggle_hotkey)
        self.paste_bridge = WindowsPasteBridge(self._latest_paste_decision)
        self.paste_bridge.paste_requested.connect(self._handle_paste_request)
        self.keyboard_monitor.start()

        self.reload_history()
        self._sync_visibility()
        self.config_store.save(self.config)

    def handle_clipboard_change(self) -> None:
        if self._ignore_next_clipboard_change:
            logger.info("Clipboard change ignored because app just wrote to clipboard")
            self._ignore_next_clipboard_change = False
            return

        if not self.config.background_clipboard_monitoring:
            logger.info("Clipboard change ignored because background monitoring is disabled")
            return

        source = self._clipboard_image_source()
        if source is None:
            logger.info("Clipboard change ignored because clipboard has no image")
            return

        record = self.image_store.save_new_image(
            source.image,
            self.config,
            source_type=source.source_type,
            original_path=source.original_path,
        )
        self._last_clipboard_source = source
        if record is None:
            logger.info("Clipboard image save skipped or failed")
            return

        logger.info("Clipboard image saved source=%s path=%s", source.describe(), record.path)
        self._last_saved_record = record
        self.reload_history(select_path=record.path)
        if self._floating_ball_visible:
            self.floating_ball.show()

    def handle_global_paste(self) -> None:
        logger.info("handle_global_paste triggered seamless_enabled=%s", self.config.seamless_mode_enabled)
        if not self.config.seamless_mode_enabled:
            logger.info("Global paste ignored because seamless mode is disabled")
            return

        source = self._clipboard_image_source()
        if source is None:
            logger.info("Global paste ignored because clipboard has no image")
            return

        record = self.image_store.ensure_image_saved(
            source.image,
            self.config,
            source_type=source.source_type,
            original_path=source.original_path,
        )
        self._last_clipboard_source = source
        if record is None:
            logger.info("Global paste ignored because ensure_image_saved returned no record")
            return

        logger.info("Global paste using source=%s managed_path=%s", source.describe(), record.path)
        self._last_saved_record = record
        target = ForegroundTargetResolver.current_target()
        if target is None:
            logger.info("Global paste ignored because target resolution failed")
            return

        action = self.rule_store.rule_action_for_target(target)
        logger.info("Rule lookup result action=%s fingerprint=%s", action, target.fingerprint())
        if action == ACTION_NEVER:
            logger.info("Global paste suppressed by ACTION_NEVER")
            return

        should_paste = action == ACTION_ALWAYS or target.is_text_input_candidate()
        logger.info("Target text-candidate=%s should_paste=%s", target.is_text_input_candidate(), should_paste)
        if not should_paste:
            logger.info("Global paste skipped because target is not eligible")
            return

        prompt_eligible = action is None
        logger.info("Scheduling global paste prompt_eligible=%s", prompt_eligible)
        self.paste_bridge.schedule_for_current_target(target, prompt_eligible)

    def reload_history(self, select_path: Path | None = None) -> None:
        current_path = select_path
        if current_path is None and 0 <= self.history_index < len(self.history):
            current_path = self.history[self.history_index].path

        self.history = self.image_store.list_images(self.config)
        if self.history:
            self._last_saved_record = self.history[0]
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

    def toggle_ball_visibility(self, reposition_near_cursor: bool = False, expand_on_show: bool = False) -> None:
        was_visible = self._floating_ball_visible
        self._floating_ball_visible = not self._floating_ball_visible
        if not was_visible and self._floating_ball_visible:
            if expand_on_show and self.config.floating_ball_collapsed:
                self.floating_ball.set_collapsed(False)
            if reposition_near_cursor:
                self._move_ball_near_cursor()
        self._sync_visibility()

    def open_settings(self) -> None:
        dialog = SettingsDialog(
            self.config,
            self.rule_store.list_rules(),
            on_save=self._save_settings_payload,
            # Keep the dialog independent from the floating ball so it does not
            # inherit the floating ball's global QPushButton stylesheet.
            parent=None,
        )
        dialog.exec()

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
        self.keyboard_monitor.stop()
        self.config_store.save(self.config)
        self.tray_icon.hide()
        self.floating_ball.close()
        self.app.quit()

    def _handle_paste_request(self, request: PasteRequest) -> None:
        logger.info(
            "Handling paste request path=%s exists=%s prompt_eligible=%s",
            request.path,
            request.path.exists(),
            request.prompt_eligible,
        )
        if not request.path.exists():
            logger.info("Paste request aborted because path does not exist")
            return
        if not inject_text(str(request.path), request.target):
            logger.info("Paste request aborted because inject_text returned False")
            return
        logger.info("Paste request injected successfully")
        if request.prompt_eligible:
            self._maybe_prompt_rule(request.target)

    def _maybe_prompt_rule(self, target) -> None:
        if self._rule_prompt_open:
            return

        fingerprint = target.fingerprint()
        now = time.monotonic()
        cooldown_until = self._rule_prompt_cooldowns.get(fingerprint, 0.0)
        if cooldown_until > now:
            return

        self._rule_prompt_open = True
        try:
            dialog = RulePromptDialog(target, self.floating_ball)
            if dialog.exec() == dialog.DialogCode.Accepted:
                action = dialog.selected_action()
                if action is not None:
                    self.rule_store.upsert_rule(target, action)
        finally:
            self._rule_prompt_open = False
            self._rule_prompt_cooldowns[fingerprint] = time.monotonic() + 15.0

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
        if self._floating_ball_visible:
            self.floating_ball.set_collapsed(self.config.floating_ball_collapsed)
            self.floating_ball.show()
        else:
            self.floating_ball.hide()
        self.toggle_ball_action.setText("隐藏悬浮球" if self._floating_ball_visible else "显示悬浮球")

    def _move_ball_near_cursor(self) -> None:
        cursor_pos = QCursor.pos()
        screen = QGuiApplication.screenAt(cursor_pos) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        offset = QPoint(24, -18)
        target = cursor_pos + offset
        ball_size = self.floating_ball.size()
        x = max(available.left(), min(target.x(), available.right() - ball_size.width() + 1))
        y = max(available.top(), min(target.y(), available.bottom() - ball_size.height() + 1))
        self.floating_ball.move(x, y)

    def _sync_seamless_mode(self) -> None:
        logger.info("Sync seamless mode enabled=%s", self.config.seamless_mode_enabled)
        self.keyboard_monitor.set_enabled(True)

    def _handle_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_ball_visibility(False, False)

    def _handle_registered_hotkey(self, hotkey_text: str) -> None:
        if hotkey_text == self._floating_ball_toggle_hotkey:
            self.toggle_ball_visibility(True, True)

    def _current_record(self) -> ImageRecord | None:
        if self.history_index < 0 or self.history_index >= len(self.history):
            return None
        return self.history[self.history_index]

    def _clear_clipboard_ignore(self) -> None:
        self._ignore_next_clipboard_change = False

    def _clipboard_image_source(self) -> ClipboardImageSource | None:
        mime_data = self.clipboard.mimeData()
        if mime_data is None:
            logger.info("Clipboard probe: mime data is unavailable")
            return None

        file_source = self._clipboard_file_source(mime_data)
        if file_source is not None:
            return file_source

        if not mime_data.hasImage():
            logger.info("Clipboard probe: no image in mime data")
            return None

        image = self.clipboard.image()
        if image.isNull():
            pixmap = self.clipboard.pixmap()
            if pixmap.isNull():
                logger.info("Clipboard probe: image and pixmap are both null")
                return None
            image = pixmap.toImage()
        logger.info("Clipboard probe: image available size=%sx%s", image.width(), image.height())
        return ClipboardImageSource(image=image) if not image.isNull() else None

    def _clipboard_file_source(self, mime_data: QMimeData) -> ClipboardImageSource | None:
        if not mime_data.hasUrls():
            return None

        for url in mime_data.urls():
            if not url.isLocalFile():
                continue

            file_path = Path(url.toLocalFile())
            if file_path.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES:
                continue
            if not file_path.is_file():
                logger.info("Clipboard probe: local image file missing path=%s", file_path)
                continue

            image = QImage(str(file_path))
            if image.isNull():
                logger.info("Clipboard probe: failed to load local image file path=%s", file_path)
                continue

            logger.info(
                "Clipboard probe: local image file path=%s size=%sx%s",
                file_path,
                image.width(),
                image.height(),
            )
            return ClipboardImageSource(image=image, file_path=file_path)

        logger.info("Clipboard probe: urls present but no supported local image file found")
        return None

    def _latest_saved_path(self) -> Path | None:
        if self._last_saved_record is not None and self._last_saved_record.path.exists():
            return self._last_saved_record.path
        if self.history:
            return self.history[0].path
        return None

    def _latest_paste_decision(self) -> PasteDecision:
        source = self._last_clipboard_source
        current_source = self._clipboard_image_source()
        if current_source is not None:
            source = current_source
            self._last_clipboard_source = current_source
        if source is None:
            path = self._latest_saved_path()
            return PasteDecision(path=path, prompt_eligible=path is not None, skip_injection=False)

        original_path = source.original_path
        if original_path is not None and original_path.exists():
            return PasteDecision(path=None, prompt_eligible=False, skip_injection=True)

        if original_path is not None:
            managed_path = self.image_store.find_managed_path_for_original_path(self.config, original_path)
            if managed_path is not None:
                return PasteDecision(path=managed_path, prompt_eligible=True, skip_injection=False)

        path = self._latest_saved_path()
        return PasteDecision(path=path, prompt_eligible=path is not None, skip_injection=False)

    def _apply_startup_setting(self) -> None:
        try:
            self.startup_manager.set_enabled(self.config.launch_at_startup)
        except OSError as exc:
            self.config.launch_at_startup = self.startup_manager.is_enabled()
            QMessageBox.warning(self.floating_ball, APP_NAME, f"更新开机自启动失败：{exc}")

    def _save_settings_payload(self, config: AppConfig, rules: list[TargetRule]) -> bool:
        Path(config.save_dir).mkdir(parents=True, exist_ok=True)
        self.image_store.prune_images(config)
        old_hotkey = self._floating_ball_toggle_hotkey
        current_visibility = self._floating_ball_visible
        self.config = config
        self.rule_store.replace_rules(rules)
        self._apply_startup_setting()
        self._floating_ball_visible = current_visibility
        self._floating_ball_toggle_hotkey = self._normalize_toggle_hotkey(self.config.floating_ball_toggle_hotkey)
        if old_hotkey != self._floating_ball_toggle_hotkey:
            self.keyboard_monitor.unregister_hotkey(old_hotkey)
            self.keyboard_monitor.register_hotkey(self._floating_ball_toggle_hotkey)
        self.config_store.save(self.config)
        self.reload_history()
        self._sync_visibility()
        return True

    @staticmethod
    def _normalize_toggle_hotkey(hotkey_text: str) -> str:
        normalized = normalize_hotkey_text(hotkey_text)
        return normalized or DEFAULT_FLOATING_BALL_TOGGLE_HOTKEY

    @staticmethod
    def _startup_command() -> str:
        if getattr(sys, "frozen", False):
            return f'"{Path(sys.executable).resolve()}"'
        entry = Path(sys.argv[0]).resolve()
        return f'"{Path(sys.executable).resolve()}" "{entry}"'


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(load_app_icon())
    app.setQuitOnLastWindowClosed(False)

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(None, APP_NAME, "当前系统不可用系统托盘，程序无法启动。")
        return 1

    controller = PixBridgeController(app)
    app.aboutToQuit.connect(lambda: controller.config_store.save(controller.config))
    return app.exec()
