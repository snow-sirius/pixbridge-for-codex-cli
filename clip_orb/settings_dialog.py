from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .config import AppConfig
from .hotkeys import DEFAULT_FLOATING_BALL_TOGGLE_HOTKEY, PASTE_HOTKEY, hotkey_from_qt_event, normalize_hotkey_text
from .rules import ACTION_ALWAYS, ACTION_LABELS, ACTION_NEVER, ACTION_SUPPRESS, TargetRule


class HotkeyCaptureEdit(QLineEdit):
    def __init__(self, value: str, parent=None) -> None:
        super().__init__(parent)
        self._capturing = False
        self._stored_value = normalize_hotkey_text(value) or DEFAULT_FLOATING_BALL_TOGGLE_HOTKEY
        self.setReadOnly(True)
        self.setPlaceholderText("点击“修改”后按下组合键")
        self.setText(self._stored_value)

    def start_capture(self) -> None:
        self._stored_value = normalize_hotkey_text(self.text()) or self._stored_value
        self._capturing = True
        self.setText("请按下快捷键组合")
        self.setFocus(Qt.FocusReason.MouseFocusReason)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._capturing:
            super().keyPressEvent(event)
            return

        if event.key() == Qt.Key.Key_Escape:
            self._capturing = False
            self.clearFocus()
            self.setText(self._stored_value)
            return

        hotkey_text = hotkey_from_qt_event(event)
        if hotkey_text is None:
            event.accept()
            return

        self._capturing = False
        self._stored_value = hotkey_text
        self.setText(hotkey_text)
        self.clearFocus()
        event.accept()

    def focusOutEvent(self, event) -> None:
        if self._capturing:
            self._capturing = False
            self.setText(self._stored_value)
        super().focusOutEvent(event)


class SettingsDialog(QDialog):
    def __init__(
        self,
        config: AppConfig,
        rules: list[TargetRule],
        on_save: Callable[[AppConfig, list[TargetRule]], bool] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("PixBridge 设置")
        self.setModal(True)
        self.resize(860, 560)
        self.setObjectName("settingsDialog")
        self._rules = list(rules)
        self._on_save = on_save
        self._current_config = config

        self.setStyleSheet(
            """
            QDialog#settingsDialog {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #f6f3ec,
                    stop:1 #efe9df);
            }
            QFrame#panel {
                background: rgba(255, 255, 255, 0.96);
                border: 1px solid #e7dccd;
                border-radius: 22px;
            }
            QLabel#heroTitle {
                color: #1f2937;
                font-size: 24px;
                font-weight: 700;
            }
            QLabel#heroBody {
                color: #526070;
                font-size: 13px;
            }
            QLabel#statusLabel {
                color: #047857;
                font-weight: 700;
            }
            QTabWidget::pane {
                border: none;
                background: transparent;
            }
            QTabBar::tab {
                background: rgba(255, 255, 255, 0.7);
                color: #6b7280;
                border: 1px solid #e6ded2;
                padding: 10px 18px;
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                margin-right: 8px;
                font-weight: 700;
            }
            QTabBar::tab:selected {
                background: #ffffff;
                color: #9a3412;
                border-color: #d9c9b2;
            }
            QFrame#sectionCard {
                background: #fffdfa;
                border: 1px solid #eadfce;
                border-radius: 16px;
            }
            QLabel#sectionTitle {
                color: #111827;
                font-size: 16px;
                font-weight: 700;
            }
            QLabel#sectionHint {
                color: #667085;
                font-size: 12px;
            }
            QLabel {
                color: #374151;
            }
            QLineEdit, QSpinBox, QComboBox, QTableWidget {
                background: white;
                color: #111827;
                border: 1px solid #d8dee7;
                border-radius: 10px;
                padding: 7px 10px;
            }
            QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
                border: 1px solid #dd6b20;
            }
            QCheckBox {
                spacing: 10px;
                color: #1f2937;
                font-size: 13px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
            QPushButton {
                min-height: 38px;
                border-radius: 12px;
                padding: 0 16px;
                font-size: 13px;
                font-weight: 700;
            }
            QPushButton#secondaryButton {
                background: white;
                color: #475569;
                border: 1px solid #d6dde7;
            }
            QPushButton#secondaryButton:hover {
                background: #f8fafc;
            }
            QPushButton#dangerButton {
                background: #fff1f2;
                color: #be123c;
                border: 1px solid #fecdd3;
            }
            QPushButton#dangerButton:hover {
                background: #ffe4e6;
            }
            QPushButton#primaryButton {
                background: #dd6b20;
                color: white;
                border: none;
            }
            QPushButton#primaryButton:hover {
                background: #c05621;
            }
            QHeaderView::section {
                background: #f8f5ef;
                color: #6b7280;
                border: none;
                border-bottom: 1px solid #e5ddd2;
                padding: 8px 10px;
                font-weight: 700;
            }
            QTableWidget {
                gridline-color: #efe8de;
                selection-background-color: #fff0e6;
                selection-color: #111827;
            }
            """
        )

        panel = QFrame(self)
        panel.setObjectName("panel")

        hero_title = QLabel("PixBridge 偏好设置")
        hero_title.setObjectName("heroTitle")

        hero_body = QLabel("管理保存目录、运行方式和规则决策。规则页可以把不同窗口的补贴策略统一收口，避免反复弹窗。")
        hero_body.setObjectName("heroBody")
        hero_body.setWordWrap(True)

        self.tabs = QTabWidget(self)
        self.tabs.addTab(self._build_general_tab(config), "常规")
        self.tabs.addTab(self._build_rules_tab(), "规则")

        self.status_label = QLabel("")
        self.status_label.setObjectName("statusLabel")

        buttons_row = QHBoxLayout()
        buttons_row.addStretch()

        cancel_button = QPushButton("取消")
        cancel_button.setObjectName("secondaryButton")
        cancel_button.clicked.connect(self.reject)

        save_button = QPushButton("保存")
        save_button.setObjectName("secondaryButton")
        save_button.clicked.connect(self.save_settings)

        save_close_button = QPushButton("保存并关闭")
        save_close_button.setObjectName("primaryButton")
        save_close_button.clicked.connect(self.save_and_accept)

        buttons_row.addWidget(cancel_button)
        buttons_row.addWidget(save_button)
        buttons_row.addWidget(save_close_button)

        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(24, 22, 24, 22)
        panel_layout.setSpacing(16)
        panel_layout.addWidget(hero_title)
        panel_layout.addWidget(hero_body)
        panel_layout.addWidget(self.tabs)
        panel_layout.addWidget(self.status_label)
        panel_layout.addLayout(buttons_row)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(18, 18, 18, 18)
        root_layout.addWidget(panel)

    def _build_general_tab(self, config: AppConfig) -> QWidget:
        tab = QWidget(self)

        card = self._create_section_card(
            "运行设置",
            "配置图片落盘目录、保留数量，以及悬浮球和无感模式的运行行为。",
        )
        card_layout = card.layout()

        self.save_dir_edit = QLineEdit(config.save_dir)
        browse_button = QPushButton("浏览...")
        browse_button.setObjectName("secondaryButton")
        browse_button.clicked.connect(self._browse_directory)

        save_dir_row = QHBoxLayout()
        save_dir_row.setSpacing(10)
        save_dir_row.addWidget(self.save_dir_edit)
        save_dir_row.addWidget(browse_button)

        self.max_images_spin = QSpinBox()
        self.max_images_spin.setRange(1, 500)
        self.max_images_spin.setValue(config.max_images)

        self.show_ball_checkbox = QCheckBox("启动时显示悬浮窗")
        self.show_ball_checkbox.setChecked(config.show_floating_ball_on_startup)

        self.toggle_hotkey_edit = HotkeyCaptureEdit(config.floating_ball_toggle_hotkey)
        capture_button = QPushButton("修改")
        capture_button.setObjectName("secondaryButton")
        capture_button.clicked.connect(self.toggle_hotkey_edit.start_capture)

        toggle_hotkey_row = QHBoxLayout()
        toggle_hotkey_row.setSpacing(10)
        toggle_hotkey_row.addWidget(self.toggle_hotkey_edit)
        toggle_hotkey_row.addWidget(capture_button)

        self.startup_checkbox = QCheckBox("开机自启动")
        self.startup_checkbox.setChecked(config.launch_at_startup)

        self.background_monitoring_checkbox = QCheckBox("后台监听剪贴板图片")
        self.background_monitoring_checkbox.setChecked(config.background_clipboard_monitoring)

        self.seamless_checkbox = QCheckBox("启用无感模式")
        self.seamless_checkbox.setChecked(config.seamless_mode_enabled)

        hint = QLabel("关闭后台监听后，程序不会在图片进入剪贴板时自动落盘；无感模式仍会在 Ctrl+V 时按需补存最近图片路径。")
        hint.setObjectName("sectionHint")
        hint.setWordWrap(True)

        hotkey_hint = QLabel("悬浮窗快捷键用于直接显示或关闭悬浮窗，不会收起到侧边。点击“修改”后按组合键录入。")
        hotkey_hint.setObjectName("sectionHint")
        hotkey_hint.setWordWrap(True)

        form_layout = QFormLayout()
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        form_layout.setHorizontalSpacing(18)
        form_layout.setVerticalSpacing(16)
        form_layout.addRow("图片保存目录", save_dir_row)
        form_layout.addRow("最多保留数量", self.max_images_spin)
        form_layout.addRow("", self.show_ball_checkbox)
        form_layout.addRow("悬浮窗快捷键", toggle_hotkey_row)
        form_layout.addRow("", hotkey_hint)
        form_layout.addRow("", self.startup_checkbox)
        form_layout.addRow("", self.background_monitoring_checkbox)
        form_layout.addRow("", self.seamless_checkbox)
        form_layout.addRow("", hint)

        card_layout.addLayout(form_layout)

        layout = QVBoxLayout(tab)
        layout.setContentsMargins(4, 10, 4, 4)
        layout.addWidget(card)
        layout.addStretch()
        return tab

    def _build_rules_tab(self) -> QWidget:
        tab = QWidget(self)

        card = self._create_section_card(
            "规则表",
            "把某个应用或输入控件标记为默认补贴、默认不补贴，或者保持仅静默忽略提示。",
        )
        card_layout = card.layout()

        self.rules_table = QTableWidget(0, 4, tab)
        self.rules_table.setHorizontalHeaderLabels(["应用", "进程", "输入控件", "规则动作"])
        self.rules_table.horizontalHeader().setStretchLastSection(True)
        self.rules_table.verticalHeader().setVisible(False)
        self.rules_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.rules_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.rules_table.setAlternatingRowColors(True)
        self._populate_rules_table()

        delete_button = QPushButton("删除选中规则")
        delete_button.setObjectName("dangerButton")
        delete_button.clicked.connect(self._delete_selected_rule)

        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(delete_button)

        card_layout.addWidget(self.rules_table)
        card_layout.addLayout(actions)

        layout = QVBoxLayout(tab)
        layout.setContentsMargins(4, 10, 4, 4)
        layout.addWidget(card)
        return tab

    def _create_section_card(self, title: str, hint: str) -> QFrame:
        card = QFrame(self)
        card.setObjectName("sectionCard")

        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")

        hint_label = QLabel(hint)
        hint_label.setObjectName("sectionHint")
        hint_label.setWordWrap(True)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)
        layout.addWidget(title_label)
        layout.addWidget(hint_label)
        return card

    def _populate_rules_table(self) -> None:
        self.rules_table.setRowCount(len(self._rules))
        for row, rule in enumerate(self._rules):
            self.rules_table.setItem(row, 0, QTableWidgetItem(rule.app_name or ""))
            self.rules_table.setItem(row, 1, QTableWidgetItem(rule.process_name or ""))
            self.rules_table.setItem(row, 2, QTableWidgetItem(rule.control_class or ""))

            combo = QComboBox(self.rules_table)
            combo.addItem(ACTION_LABELS[ACTION_ALWAYS], ACTION_ALWAYS)
            combo.addItem(ACTION_LABELS[ACTION_NEVER], ACTION_NEVER)
            combo.addItem(ACTION_LABELS[ACTION_SUPPRESS], ACTION_SUPPRESS)
            index = combo.findData(rule.action)
            combo.setCurrentIndex(max(index, 0))
            self.rules_table.setCellWidget(row, 3, combo)

        self.rules_table.resizeColumnsToContents()

    def _delete_selected_rule(self) -> None:
        rows = sorted({index.row() for index in self.rules_table.selectionModel().selectedRows()}, reverse=True)
        for row in rows:
            self.rules_table.removeRow(row)
            del self._rules[row]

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
        hotkey_text = normalize_hotkey_text(self.toggle_hotkey_edit.text())
        if hotkey_text is None:
            raise ValueError("悬浮窗快捷键格式无效，请使用至少一个修饰键加一个主键")
        if hotkey_text == PASTE_HOTKEY:
            raise ValueError("悬浮窗快捷键不能设置为 Ctrl+V，否则会与无感粘贴冲突")
        return AppConfig(
            save_dir=save_dir,
            max_images=self.max_images_spin.value(),
            show_floating_ball_on_startup=self.show_ball_checkbox.isChecked(),
            floating_ball_collapsed=current.floating_ball_collapsed,
            floating_ball_x=current.floating_ball_x,
            floating_ball_y=current.floating_ball_y,
            floating_ball_toggle_hotkey=hotkey_text,
            launch_at_startup=self.startup_checkbox.isChecked(),
            background_clipboard_monitoring=self.background_monitoring_checkbox.isChecked(),
            seamless_mode_enabled=self.seamless_checkbox.isChecked(),
        )

    def build_rules(self) -> list[TargetRule]:
        rules: list[TargetRule] = []
        for row, rule in enumerate(self._rules):
            combo = self.rules_table.cellWidget(row, 3)
            action = combo.currentData() if isinstance(combo, QComboBox) else rule.action
            rules.append(
                TargetRule(
                    app_name=rule.app_name,
                    process_name=rule.process_name,
                    control_class=rule.control_class,
                    action=action,
                    created_at=rule.created_at,
                    updated_at=rule.updated_at,
                )
            )
        return rules

    def save_settings(self) -> bool:
        config = self.build_config(self._current_config)
        rules = self.build_rules()
        if self._on_save is not None:
            try:
                if not self._on_save(config, rules):
                    return False
            except Exception as exc:
                QMessageBox.warning(self, "保存失败", f"设置保存失败：{exc}")
                return False
        self._current_config = config
        self.status_label.setText("设置已保存")
        return True

    def save_and_accept(self) -> None:
        if self.save_settings():
            self.accept()
