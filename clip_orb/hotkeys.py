from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent


DEFAULT_FLOATING_BALL_TOGGLE_HOTKEY = "Ctrl+Shift+Z"
PASTE_HOTKEY = "Ctrl+V"
MODIFIER_ORDER = ("Ctrl", "Alt", "Shift", "Win")
_MODIFIER_ALIASES = {
    "CTRL": "Ctrl",
    "CONTROL": "Ctrl",
    "ALT": "Alt",
    "SHIFT": "Shift",
    "WIN": "Win",
    "META": "Win",
    "SUPER": "Win",
    "WINDOWS": "Win",
}
_SPECIAL_KEY_ALIASES = {
    "ESC": "Escape",
    "RETURN": "Enter",
    "DEL": "Delete",
    "INS": "Insert",
    "PGUP": "PageUp",
    "PGDN": "PageDown",
}
_SPECIAL_QT_KEYS = {
    int(Qt.Key.Key_Space): "Space",
    int(Qt.Key.Key_Tab): "Tab",
    int(Qt.Key.Key_Backtab): "Tab",
    int(Qt.Key.Key_Return): "Enter",
    int(Qt.Key.Key_Enter): "Enter",
    int(Qt.Key.Key_Escape): "Escape",
    int(Qt.Key.Key_Backspace): "Backspace",
    int(Qt.Key.Key_Delete): "Delete",
    int(Qt.Key.Key_Insert): "Insert",
    int(Qt.Key.Key_Home): "Home",
    int(Qt.Key.Key_End): "End",
    int(Qt.Key.Key_PageUp): "PageUp",
    int(Qt.Key.Key_PageDown): "PageDown",
    int(Qt.Key.Key_Left): "Left",
    int(Qt.Key.Key_Right): "Right",
    int(Qt.Key.Key_Up): "Up",
    int(Qt.Key.Key_Down): "Down",
}
_VK_BY_KEY = {
    "Space": 0x20,
    "Tab": 0x09,
    "Enter": 0x0D,
    "Escape": 0x1B,
    "Backspace": 0x08,
    "Delete": 0x2E,
    "Insert": 0x2D,
    "Home": 0x24,
    "End": 0x23,
    "PageUp": 0x21,
    "PageDown": 0x22,
    "Left": 0x25,
    "Up": 0x26,
    "Right": 0x27,
    "Down": 0x28,
}
_MODIFIER_QT_KEYS = {
    int(Qt.Key.Key_Control),
    int(Qt.Key.Key_Shift),
    int(Qt.Key.Key_Alt),
    int(Qt.Key.Key_Meta),
}


@dataclass(frozen=True)
class HotkeySpec:
    text: str
    modifiers: frozenset[str]
    key: str
    vk_code: int


def normalize_hotkey_text(text: str) -> str | None:
    parts = [part.strip() for part in text.split("+") if part.strip()]
    if not parts:
        return None

    modifiers: set[str] = set()
    keys: list[str] = []
    for part in parts:
        normalized = _MODIFIER_ALIASES.get(part.upper()) or _SPECIAL_KEY_ALIASES.get(part.upper()) or part.upper()
        if normalized in MODIFIER_ORDER:
            modifiers.add(normalized)
            continue
        key_name = _normalize_key_name(normalized)
        if key_name is None:
            return None
        keys.append(key_name)
    if len(keys) != 1:
        return None
    if not modifiers:
        return None
    return _format_hotkey_text(modifiers, keys[0])


def hotkey_from_qt_event(event: QKeyEvent) -> str | None:
    key = int(event.key())
    if key in _MODIFIER_QT_KEYS:
        return None

    key_name = _qt_key_to_name(key)
    if key_name is None:
        return None

    modifiers: set[str] = set()
    qt_modifiers = event.modifiers()
    if qt_modifiers & Qt.KeyboardModifier.ControlModifier:
        modifiers.add("Ctrl")
    if qt_modifiers & Qt.KeyboardModifier.AltModifier:
        modifiers.add("Alt")
    if qt_modifiers & Qt.KeyboardModifier.ShiftModifier:
        modifiers.add("Shift")
    if qt_modifiers & Qt.KeyboardModifier.MetaModifier:
        modifiers.add("Win")
    if not modifiers:
        return None
    return _format_hotkey_text(modifiers, key_name)


def hotkey_spec_from_text(text: str) -> HotkeySpec | None:
    normalized = normalize_hotkey_text(text)
    if normalized is None:
        return None

    parts = normalized.split("+")
    modifiers = frozenset(parts[:-1])
    key = parts[-1]
    vk_code = _VK_BY_KEY.get(key)
    if vk_code is None:
        if len(key) == 1 and key.isalpha():
            vk_code = ord(key.upper())
        elif len(key) == 1 and key.isdigit():
            vk_code = ord(key)
        elif key.startswith("F") and key[1:].isdigit():
            index = int(key[1:])
            if 1 <= index <= 24:
                vk_code = 0x6F + index
    if vk_code is None:
        return None

    return HotkeySpec(text=normalized, modifiers=modifiers, key=key, vk_code=vk_code)


def _format_hotkey_text(modifiers: set[str], key_name: str) -> str:
    ordered = [name for name in MODIFIER_ORDER if name in modifiers]
    ordered.append(key_name)
    return "+".join(ordered)


def _normalize_key_name(name: str) -> str | None:
    token = name.strip()
    if not token:
        return None
    if len(token) == 1 and token.isalpha():
        return token.upper()
    if len(token) == 1 and token.isdigit():
        return token
    if token.startswith("F") and token[1:].isdigit():
        index = int(token[1:])
        if 1 <= index <= 24:
            return f"F{index}"
        return None
    return token if token in _VK_BY_KEY else None


def _qt_key_to_name(key: int) -> str | None:
    if int(Qt.Key.Key_A) <= key <= int(Qt.Key.Key_Z):
        return chr(key)
    if int(Qt.Key.Key_0) <= key <= int(Qt.Key.Key_9):
        return chr(key)
    if int(Qt.Key.Key_F1) <= key <= int(Qt.Key.Key_F24):
        return f"F{key - int(Qt.Key.Key_F1) + 1}"
    return _SPECIAL_QT_KEYS.get(key)
