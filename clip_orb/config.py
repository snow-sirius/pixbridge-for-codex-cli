from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .hotkeys import DEFAULT_FLOATING_BALL_TOGGLE_HOTKEY, normalize_hotkey_text

APP_NAME = "PixBridge"
APP_DATA_DIR = Path(os.getenv("APPDATA", Path.home())) / APP_NAME
CONFIG_PATH = APP_DATA_DIR / "config.json"
DEFAULT_SAVE_DIR = Path.home() / "Pictures" / APP_NAME


@dataclass
class AppConfig:
    save_dir: str = str(DEFAULT_SAVE_DIR)
    max_images: int = 20
    show_floating_ball_on_startup: bool = False
    floating_ball_collapsed: bool = False
    floating_ball_x: int = 100
    floating_ball_y: int = 100
    floating_ball_toggle_hotkey: str = DEFAULT_FLOATING_BALL_TOGGLE_HOTKEY
    launch_at_startup: bool = False
    background_clipboard_monitoring: bool = True
    seamless_mode_enabled: bool = True


class ConfigStore:
    def __init__(self, path: Path = CONFIG_PATH) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> AppConfig:
        if not self.path.exists():
            config = AppConfig()
            self.save(config)
            return config

        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            config = AppConfig()
            self.save(config)
            return config

        config = AppConfig()
        for field_name, field_value in data.items():
            if hasattr(config, field_name):
                setattr(config, field_name, field_value)
            elif field_name == "floating_ball_visible":
                config.show_floating_ball_on_startup = bool(field_value)

        config.max_images = max(1, min(int(config.max_images), 500))
        config.show_floating_ball_on_startup = bool(config.show_floating_ball_on_startup)
        config.floating_ball_collapsed = bool(config.floating_ball_collapsed)
        config.floating_ball_toggle_hotkey = (
            normalize_hotkey_text(str(config.floating_ball_toggle_hotkey)) or DEFAULT_FLOATING_BALL_TOGGLE_HOTKEY
        )
        config.launch_at_startup = bool(config.launch_at_startup)
        config.background_clipboard_monitoring = bool(config.background_clipboard_monitoring)
        config.seamless_mode_enabled = bool(config.seamless_mode_enabled)
        return config

    def save(self, config: AppConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(asdict(config), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
