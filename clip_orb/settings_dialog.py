from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from .config import AppConfig


class SettingsDialog(QDialog):
    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("ClipOrb 设置")
        self.setModal(True)
        self.resize(420, 180)

        self.save_dir_edit = QLineEdit(config.save_dir)
        browse_button = QPushButton("浏览...")
        browse_button.clicked.connect(self._browse_directory)

        save_dir_row = QHBoxLayout()
        save_dir_row.addWidget(self.save_dir_edit)
        save_dir_row.addWidget(browse_button)

        self.max_images_spin = QSpinBox()
        self.max_images_spin.setRange(1, 500)
        self.max_images_spin.setValue(config.max_images)

        self.visible_checkbox = QCheckBox("显示悬浮球时才监听并保存剪贴板图片")
        self.visible_checkbox.setChecked(config.floating_ball_visible)

        form_layout = QFormLayout()
        form_layout.addRow("图片保存目录", save_dir_row)
        form_layout.addRow("最多保留数量", self.max_images_spin)
        form_layout.addRow("", self.visible_checkbox)

        buttons_row = QHBoxLayout()
        buttons_row.addStretch()
        cancel_button = QPushButton("取消")
        cancel_button.clicked.connect(self.reject)
        save_button = QPushButton("保存")
        save_button.clicked.connect(self.accept)
        buttons_row.addWidget(cancel_button)
        buttons_row.addWidget(save_button)

        root_layout = QVBoxLayout(self)
        root_layout.addLayout(form_layout)
        root_layout.addStretch()
        root_layout.addLayout(buttons_row)

    def _browse_directory(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "选择保存目录",
            self.save_dir_edit.text() or str(Path.home()),
        )
        if selected:
            self.save_dir_edit.setText(selected)

    def build_config(self, current: AppConfig) -> AppConfig:
        save_dir = self.save_dir_edit.text().strip() or current.save_dir
        return AppConfig(
            save_dir=save_dir,
            max_images=self.max_images_spin.value(),
            floating_ball_visible=self.visible_checkbox.isChecked(),
            floating_ball_collapsed=current.floating_ball_collapsed,
            floating_ball_x=current.floating_ball_x,
            floating_ball_y=current.floating_ball_y,
        )
