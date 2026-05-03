from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .rules import ACTION_ALWAYS, ACTION_NEVER, ACTION_SUPPRESS
from .windows_integration import TargetInfo


class RulePromptDialog(QDialog):
    def __init__(self, target: TargetInfo, parent=None) -> None:
        super().__init__(parent)
        self._selected_action: str | None = None
        self.setWindowTitle("PixBridge 规则提示")
        self.setModal(True)
        self.resize(540, 320)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setObjectName("rulePromptDialog")
        self.setStyleSheet(
            """
            QDialog#rulePromptDialog {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #f7f4ed,
                    stop:1 #f2efe8);
            }
            QFrame#card {
                background: rgba(255, 255, 255, 0.96);
                border: 1px solid #e8ddd0;
                border-radius: 20px;
            }
            QFrame#metaRow {
                background: #faf5ee;
                border: 1px solid #eadfce;
                border-radius: 12px;
            }
            QLabel#eyebrow {
                color: #9a3412;
                font-size: 12px;
                font-weight: 700;
                letter-spacing: 0.6px;
            }
            QLabel#title {
                color: #1f2937;
                font-size: 22px;
                font-weight: 700;
            }
            QLabel#body {
                color: #475569;
                font-size: 13px;
                line-height: 1.5;
            }
            QLabel#metaLabel {
                color: #9ca3af;
                font-size: 11px;
                font-weight: 700;
            }
            QLabel#metaValue {
                color: #111827;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton {
                min-height: 38px;
                border-radius: 12px;
                padding: 0 16px;
                font-size: 13px;
                font-weight: 700;
            }
            QPushButton#ghostButton {
                background: #ffffff;
                color: #475569;
                border: 1px solid #d8dee7;
            }
            QPushButton#ghostButton:hover {
                background: #f8fafc;
                border-color: #c3ccd8;
            }
            QPushButton#dangerButton {
                background: #fff1f2;
                color: #be123c;
                border: 1px solid #fecdd3;
            }
            QPushButton#dangerButton:hover {
                background: #ffe4e6;
                border-color: #fda4af;
            }
            QPushButton#accentButton {
                background: #dd6b20;
                color: white;
                border: none;
            }
            QPushButton#accentButton:hover {
                background: #c05621;
            }
            """
        )

        card = QFrame(self)
        card.setObjectName("card")

        eyebrow = QLabel("RULE DECISION")
        eyebrow.setObjectName("eyebrow")

        title = QLabel("是否记住这个窗口的图片路径补贴策略？")
        title.setObjectName("title")
        title.setWordWrap(True)

        body = QLabel("当前目标刚刚触发了路径补贴。你可以将这类窗口固定为默认补贴、默认不补贴，或仅忽略这次提示。")
        body.setObjectName("body")
        body.setWordWrap(True)

        meta_layout = QVBoxLayout()
        meta_layout.setSpacing(10)
        meta_layout.addWidget(self._build_meta_row("应用", target.app_name or target.process_name or "未知"))
        meta_layout.addWidget(self._build_meta_row("进程", target.process_name or "未知"))
        meta_layout.addWidget(self._build_meta_row("输入控件", target.control_class or target.window_class or "未知"))

        ignore_button = QPushButton("暂时忽略")
        ignore_button.setObjectName("ghostButton")
        ignore_button.clicked.connect(self._accept_ignore)

        never_button = QPushButton("设为不补贴")
        never_button.setObjectName("dangerButton")
        never_button.clicked.connect(self._accept_never)

        always_button = QPushButton("设为默认补贴")
        always_button.setObjectName("accentButton")
        always_button.clicked.connect(self._accept_always)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addWidget(ignore_button)
        buttons.addWidget(never_button)
        buttons.addStretch()
        buttons.addWidget(always_button)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 22, 24, 22)
        card_layout.setSpacing(14)
        card_layout.addWidget(eyebrow)
        card_layout.addWidget(title)
        card_layout.addWidget(body)
        card_layout.addSpacing(4)
        card_layout.addLayout(meta_layout)
        card_layout.addSpacing(10)
        card_layout.addLayout(buttons)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(18, 18, 18, 18)
        root_layout.addWidget(card)

    def _build_meta_row(self, label: str, value: str) -> QFrame:
        frame = QFrame(self)
        frame.setObjectName("metaRow")

        label_widget = QLabel(label)
        label_widget.setObjectName("metaLabel")

        value_widget = QLabel(value)
        value_widget.setObjectName("metaValue")
        value_widget.setWordWrap(True)
        value_widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)
        layout.addWidget(label_widget)
        layout.addWidget(value_widget)
        return frame

    def selected_action(self) -> str | None:
        return self._selected_action

    def _accept_always(self) -> None:
        self._selected_action = ACTION_ALWAYS
        self.accept()

    def _accept_never(self) -> None:
        self._selected_action = ACTION_NEVER
        self.accept()

    def _accept_ignore(self) -> None:
        self._selected_action = ACTION_SUPPRESS
        self.accept()
