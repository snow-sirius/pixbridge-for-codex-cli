from __future__ import annotations

import ctypes
import logging
import sys
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal

from .hotkeys import HotkeySpec, hotkey_spec_from_text


if sys.platform != "win32":
    raise RuntimeError("PixBridge Windows integration only supports win32")


user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
logger = logging.getLogger("clip_orb.windows")

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104
WM_CHAR = 0x0102
VK_CONTROL = 0x11
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_SHIFT = 0x10
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_MENU = 0x12
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_V = 0x56
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_KEYUP = 0x0002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
MAX_CLASS_NAME = 256
MAX_PATH = 1024
REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
REG_VALUE_NAME = "PixBridge"
HKEY_CURRENT_USER = wintypes.HKEY(0x80000001)
REG_SZ = 1
ERROR_SUCCESS = 0
ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", INPUT_UNION)]


HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

user32.SetWindowsHookExW.argtypes = (ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD)
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.UnhookWindowsHookEx.argtypes = (wintypes.HHOOK,)
user32.UnhookWindowsHookEx.restype = wintypes.BOOL
user32.CallNextHookEx.argtypes = (wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
user32.CallNextHookEx.restype = ctypes.c_long
user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetForegroundWindow.argtypes = ()
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetGUIThreadInfo.argtypes = (wintypes.DWORD, ctypes.POINTER(GUITHREADINFO))
user32.GetGUIThreadInfo.restype = wintypes.BOOL
user32.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
user32.GetClassNameW.restype = ctypes.c_int
user32.GetWindowTextLengthW.argtypes = (wintypes.HWND,)
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
user32.GetWindowTextW.restype = ctypes.c_int
user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.SendMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.SendMessageW.restype = ctypes.c_ssize_t

kernel32.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = (
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
)
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
kernel32.CloseHandle.restype = wintypes.BOOL


@dataclass(frozen=True)
class TargetInfo:
    focus_hwnd: int
    app_name: str
    process_name: str
    control_class: str
    window_class: str
    window_title: str

    def fingerprint(self) -> tuple[str, str]:
        return (self.process_name.lower(), self.control_class.lower())

    def is_text_input_candidate(self) -> bool:
        combined = " ".join([self.control_class, self.window_class, self.app_name, self.process_name]).lower()
        deny_tokens = ["cabinetwclass", "explorewclass", "progman", "workerw"]
        allow_tokens = ["edit", "richedit", "terminal", "consolewindowclass", "scintilla"]
        rich_client_tokens = ["code.exe", "cursor.exe", "windowsterminal.exe", "powershell", "cmd.exe", "wt.exe"]
        if any(token in combined for token in deny_tokens):
            return False
        if "chrome_widgetwin" in combined:
            return any(token in combined for token in rich_client_tokens)
        return any(token in combined for token in allow_tokens)


@dataclass(frozen=True)
class PasteRequest:
    target: TargetInfo
    path: Path
    prompt_eligible: bool


@dataclass(frozen=True)
class PasteDecision:
    path: Path | None
    prompt_eligible: bool
    skip_injection: bool = False


class StartupManager:
    def __init__(self, executable_path: str) -> None:
        self.executable_path = executable_path

    def is_enabled(self) -> bool:
        return self._read_value() == self.executable_path

    def set_enabled(self, enabled: bool) -> None:
        if enabled:
            self._write_value(self.executable_path)
        else:
            self._delete_value()

    def _read_value(self) -> str | None:
        key = wintypes.HKEY()
        result = advapi32.RegOpenKeyExW(HKEY_CURRENT_USER, REG_PATH, 0, 0x20019, ctypes.byref(key))
        if result != ERROR_SUCCESS:
            return None
        try:
            data_size = wintypes.DWORD(0)
            advapi32.RegQueryValueExW(key, REG_VALUE_NAME, None, None, None, ctypes.byref(data_size))
            if data_size.value == 0:
                return None
            buffer = ctypes.create_unicode_buffer(max(1, data_size.value // ctypes.sizeof(wintypes.WCHAR)))
            result = advapi32.RegQueryValueExW(
                key,
                REG_VALUE_NAME,
                None,
                None,
                ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)),
                ctypes.byref(data_size),
            )
            if result != ERROR_SUCCESS:
                return None
            return buffer.value
        finally:
            advapi32.RegCloseKey(key)

    def _write_value(self, value: str) -> None:
        key = wintypes.HKEY()
        result = advapi32.RegCreateKeyExW(
            HKEY_CURRENT_USER,
            REG_PATH,
            0,
            None,
            0,
            0x20006,
            None,
            ctypes.byref(key),
            None,
        )
        if result != ERROR_SUCCESS:
            raise OSError("Unable to open startup registry key")
        try:
            data = ctypes.create_unicode_buffer(value)
            result = advapi32.RegSetValueExW(
                key,
                REG_VALUE_NAME,
                0,
                REG_SZ,
                ctypes.cast(data, ctypes.POINTER(ctypes.c_byte)),
                ctypes.sizeof(data),
            )
            if result != ERROR_SUCCESS:
                raise OSError("Unable to write startup registry value")
        finally:
            advapi32.RegCloseKey(key)

    def _delete_value(self) -> None:
        key = wintypes.HKEY()
        result = advapi32.RegOpenKeyExW(HKEY_CURRENT_USER, REG_PATH, 0, 0x20006, ctypes.byref(key))
        if result != ERROR_SUCCESS:
            return
        try:
            advapi32.RegDeleteValueW(key, REG_VALUE_NAME)
        finally:
            advapi32.RegCloseKey(key)


class KeyboardPasteMonitor(QObject):
    ctrl_v_pressed = Signal()
    hotkey_pressed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._hook_handle = None
        self._callback = HOOKPROC(self._hook_proc)
        self._enabled = False
        self._pending_hotkeys: set[str] = set()
        self._registered_hotkeys: dict[str, HotkeySpec] = {}
        self._release_poll_interval_ms = 20

    def start(self) -> None:
        logger.info("KeyboardPasteMonitor.start enabled=%s hook_installed=%s", self._enabled, bool(self._hook_handle))
        if self._hook_handle is None:
            self._hook_handle = user32.SetWindowsHookExW(
                WH_KEYBOARD_LL,
                self._callback,
                kernel32.GetModuleHandleW(None),
                0,
            )
            if not self._hook_handle:
                raise OSError("Unable to install keyboard hook")
            logger.info("Keyboard hook installed handle=%s", self._hook_handle)
        self._enabled = True

    def stop(self) -> None:
        logger.info("KeyboardPasteMonitor.stop hook_installed=%s", bool(self._hook_handle))
        self._enabled = False
        self._pending_hotkeys.clear()
        if self._hook_handle is not None:
            user32.UnhookWindowsHookEx(self._hook_handle)
            self._hook_handle = None

    def set_enabled(self, enabled: bool) -> None:
        logger.info(
            "KeyboardPasteMonitor.set_enabled enabled=%s current_enabled=%s hook_installed=%s",
            enabled,
            self._enabled,
            bool(self._hook_handle),
        )
        self._enabled = enabled
        if not enabled:
            self._pending_hotkeys.clear()
        if enabled and self._hook_handle is None:
            self.start()

    def register_hotkey(self, hotkey_text: str) -> bool:
        spec = hotkey_spec_from_text(hotkey_text)
        if spec is None:
            return False
        self._registered_hotkeys[spec.text] = spec
        return True

    def unregister_hotkey(self, hotkey_text: str) -> None:
        spec = hotkey_spec_from_text(hotkey_text)
        if spec is None:
            return
        self._registered_hotkeys.pop(spec.text, None)
        self._pending_hotkeys.discard(spec.text)

    def _hook_proc(self, code: int, wparam: int, lparam: int) -> int:
        if code >= 0 and self._enabled and wparam in (WM_KEYDOWN, WM_SYSKEYDOWN):
            info = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            for hotkey_text, spec in self._registered_hotkeys.items():
                if hotkey_text in self._pending_hotkeys:
                    continue
                if self._matches_hotkey(info.vkCode, spec):
                    logger.info("Keyboard hook detected hotkey=%s code=%s wparam=%s", hotkey_text, code, wparam)
                    self._pending_hotkeys.add(hotkey_text)
                    QTimer.singleShot(0, lambda hotkey=hotkey_text: self._emit_after_release(hotkey))
        return user32.CallNextHookEx(self._hook_handle, code, wparam, lparam)

    def _emit_after_release(self, hotkey_text: str) -> None:
        if not self._enabled:
            logger.info("Release wait cancelled because keyboard monitor is disabled")
            self._pending_hotkeys.discard(hotkey_text)
            return
        spec = self._registered_hotkeys.get(hotkey_text)
        if spec is None:
            self._pending_hotkeys.discard(hotkey_text)
            return
        if _is_hotkey_still_pressed(spec):
            QTimer.singleShot(self._release_poll_interval_ms, lambda: self._emit_after_release(hotkey_text))
            return
        logger.info("Hotkey released; emitting signal hotkey=%s", hotkey_text)
        self._pending_hotkeys.discard(hotkey_text)
        if hotkey_text == "Ctrl+V":
            self.ctrl_v_pressed.emit()
        self.hotkey_pressed.emit(hotkey_text)

    @staticmethod
    def _matches_hotkey(vk_code: int, spec: HotkeySpec) -> bool:
        if vk_code != spec.vk_code:
            return False
        required = spec.modifiers
        return (
            _modifier_active("Ctrl") == ("Ctrl" in required)
            and _modifier_active("Alt") == ("Alt" in required)
            and _modifier_active("Shift") == ("Shift" in required)
            and _modifier_active("Win") == ("Win" in required)
        )


class WindowsPasteBridge(QObject):
    paste_requested = Signal(object)

    def __init__(self, decision_supplier: Callable[[], PasteDecision], delay_ms: int = 180) -> None:
        super().__init__()
        self._decision_supplier = decision_supplier
        self._delay_ms = delay_ms

    def schedule_for_current_target(self, target: TargetInfo, prompt_eligible: bool) -> None:
        logger.info(
            "Scheduling paste request delay_ms=%s prompt_eligible=%s target_process=%s target_class=%s",
            self._delay_ms,
            prompt_eligible,
            target.process_name,
            target.control_class,
        )
        QTimer.singleShot(self._delay_ms, lambda: self._emit_paste_request(target, prompt_eligible))

    def _emit_paste_request(self, target: TargetInfo, prompt_eligible: bool) -> None:
        decision = self._decision_supplier()
        if decision.skip_injection:
            logger.info("Paste request skipped because current clipboard source should use native paste")
            return
        path = decision.path
        if path is None or not path.exists():
            logger.info("Paste request skipped because resolved path is unavailable")
            return
        logger.info("Paste request emitted path=%s", path)
        self.paste_requested.emit(
            PasteRequest(
                target=target,
                path=path,
                prompt_eligible=prompt_eligible and decision.prompt_eligible,
            )
        )


class ForegroundTargetResolver:
    @staticmethod
    def current_target() -> TargetInfo | None:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            logger.info("Foreground target unavailable: no foreground window")
            return None

        focus_hwnd = hwnd
        process_id = wintypes.DWORD(0)
        thread_id = user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
        gui_info = GUITHREADINFO()
        gui_info.cbSize = ctypes.sizeof(GUITHREADINFO)
        if thread_id and user32.GetGUIThreadInfo(thread_id, ctypes.byref(gui_info)):
            if gui_info.hwndFocus:
                focus_hwnd = gui_info.hwndFocus

        process_name = _process_name_for_pid(process_id.value)
        app_name = Path(process_name).stem if process_name else ""
        control_class = _window_class_name(focus_hwnd)
        window_class = _window_class_name(hwnd)
        window_title = _window_title(hwnd)

        target = TargetInfo(
            focus_hwnd=int(focus_hwnd),
            app_name=app_name,
            process_name=process_name,
            control_class=control_class,
            window_class=window_class,
            window_title=window_title,
        )
        logger.info(
            "Resolved target process=%s app=%s control_class=%s window_class=%s title=%s",
            target.process_name,
            target.app_name,
            target.control_class,
            target.window_class,
            target.window_title,
        )
        return target


def inject_text(text: str, target: TargetInfo | None = None) -> bool:
    logger.info("Injecting text length=%s preview=%r", len(text), text[:120])
    inputs: list[INPUT] = []
    for char in text:
        key_down = INPUT(type=1)
        key_down.union.ki = KEYBDINPUT(0, ord(char), KEYEVENTF_UNICODE, 0, 0)
        key_up = INPUT(type=1)
        key_up.union.ki = KEYBDINPUT(0, ord(char), KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0)
        inputs.extend([key_down, key_up])

    if not inputs:
        logger.info("Inject text skipped because payload is empty")
        return False

    array_type = INPUT * len(inputs)
    ctypes.set_last_error(0)
    sent = user32.SendInput(len(inputs), array_type(*inputs), ctypes.sizeof(INPUT))
    success = sent == len(inputs)
    logger.info(
        "Inject text result success=%s sent=%s expected=%s input_size=%s last_error=%s",
        success,
        sent,
        len(inputs),
        ctypes.sizeof(INPUT),
        ctypes.get_last_error(),
    )
    if success:
        return True
    if target is None or not target.focus_hwnd:
        logger.info("Fallback WM_CHAR injection skipped because target focus hwnd is unavailable")
        return False
    return _inject_text_via_wm_char(text, target.focus_hwnd)


def _inject_text_via_wm_char(text: str, hwnd: int) -> bool:
    logger.info("Trying WM_CHAR fallback hwnd=%s length=%s", hwnd, len(text))
    if not hwnd:
        return False
    sent_count = 0
    for char in text:
        result = user32.SendMessageW(hwnd, WM_CHAR, ord(char), 0)
        sent_count += 1
        if result == 0 and ctypes.get_last_error():
            logger.info(
                "WM_CHAR fallback failed at index=%s char=%r last_error=%s",
                sent_count - 1,
                char,
                ctypes.get_last_error(),
            )
            return False
    logger.info("WM_CHAR fallback completed sent=%s", sent_count)
    return sent_count == len(text)


def _is_ctrl_pressed() -> bool:
    return any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in (VK_CONTROL, VK_LCONTROL, VK_RCONTROL))


def _is_key_pressed(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def _modifier_active(name: str) -> bool:
    vk_codes = {
        "Ctrl": (VK_CONTROL, VK_LCONTROL, VK_RCONTROL),
        "Shift": (VK_SHIFT, VK_LSHIFT, VK_RSHIFT),
        "Alt": (VK_MENU, VK_LMENU, VK_RMENU),
        "Win": (VK_LWIN, VK_RWIN),
    }
    return any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in vk_codes[name])


def _is_hotkey_still_pressed(spec: HotkeySpec) -> bool:
    if _is_key_pressed(spec.vk_code):
        return True
    return any(_modifier_active(name) for name in spec.modifiers)


def _window_class_name(hwnd: int) -> str:
    if not hwnd:
        return ""
    buffer = ctypes.create_unicode_buffer(MAX_CLASS_NAME)
    user32.GetClassNameW(hwnd, buffer, len(buffer))
    return buffer.value


def _window_title(hwnd: int) -> str:
    if not hwnd:
        return ""
    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, len(buffer))
    return buffer.value


def _process_name_for_pid(process_id: int) -> str:
    if not process_id:
        return ""

    process_handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, process_id)
    if not process_handle:
        return ""

    try:
        size = wintypes.DWORD(MAX_PATH)
        buffer = ctypes.create_unicode_buffer(MAX_PATH)
        if kernel32.QueryFullProcessImageNameW(process_handle, 0, buffer, ctypes.byref(size)):
            return buffer.value
        return ""
    finally:
        kernel32.CloseHandle(process_handle)
