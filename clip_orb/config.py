from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


APP_NAME = "ClipOrb"
APP_DATA_DIR = Path(os.getenv("APPDATA", Path.home())) / APP_NAME
CONFIG_PATH = APP_DATA_DIR / "config.json"
DEFAULT_SAVE_DIR = Path.home() / "Pictures" / APP_NAME


@dataclass
class AppConfig:
    save_dir: str = str(DEFAULT_SAVE_DIR)
    max_images: int = 20
    floating_ball_visible: bool = True
    floating_ball_collapsed: bool = False
    floating_ball_x: int = 100
    floating_ball_y: int = 100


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

        config.max_images = max(1, min(int(config.max_images), 500))
        return config

    def save(self, config: AppConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(asdict(config), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
