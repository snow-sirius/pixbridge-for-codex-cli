# PixBridge

[English](./README.md) | [简体中文](./README.zh-CN.md)

Windows clipboard image bridge for Codex CLI, Claude Code, and screenshot-heavy workflows.  
by **snowsirius**

PixBridge is a lightweight Windows tray utility that watches clipboard images in the background, saves them into a managed local folder, and lets you quickly reuse recent images through a floating orb UI.

Seamless mode is enabled by default. Even without opening the floating orb, PixBridge enhances `Ctrl+V` by turning clipboard images into usable local file paths in compatible CLI input boxes, making screenshots work more naturally in Codex CLI and Claude Code.

It is designed for workflows where screenshots, copied images, and image-file pastes need a stable local path, predictable history, and fast access across different apps.

The original motivation behind PixBridge was simple: make screenshots from Windows snipping tools immediately usable inside Codex and Claude Code without forcing you to choose a save path first, then open a folder later, and finally drag the file into the target tool.

## Features

- Background clipboard image monitoring
- Automatic image saving into a managed local directory
- Unified management for screenshots and copied existing image files
- Seamless mode enabled by default to enhance `Ctrl+V` for compatible CLI input boxes, even when the floating orb is not in use
- Floating orb with thumbnail preview and recent-history navigation
- Quick floating-orb toggle with `Ctrl+Shift+Z` by default, with a customizable hotkey in settings
- Drag the current image out as a local file
- Copy current image back to clipboard
- Copy managed local image path
- Open the current image in Windows Explorer
- Configurable history limit with automatic cleanup
- Seamless mode for apps that accept file paths but do not accept direct image paste
- Smart fallback to managed paths when the original copied image file no longer exists
- Metadata index for managed images, including original source-file linkage
- Rule learning for paste targets: always paste path, never paste path, or ask again later
- Tray menu, startup option, and settings UI

## Why PixBridge

Many Windows apps do not behave consistently with pasted images:

- Some apps accept bitmap paste directly
- Some apps only accept local file paths
- Some apps fail when the original copied file is moved or deleted

PixBridge solves this by turning clipboard images into managed files in its own save directory.  
That means the default `Ctrl+V` enhancement, floating window, history list, drag-out behavior, and managed-path fallback all point to stable local files instead of temporary or external source paths.

## How It Works

1. PixBridge watches for clipboard changes in the background.
2. If the clipboard contains image data, it saves the image into the configured directory.
3. If the clipboard contains a copied local image file from Windows Explorer, PixBridge imports that image into the same managed directory instead of relying on the original file path for history and preview.
4. PixBridge writes a metadata index file, `clip_orb_index.json`, alongside the managed images to record source type and original file linkage.
5. The app keeps only the most recent `N` images and automatically removes older files and their matching metadata entries.
6. The floating orb always works against the managed local history.

Duplicate detection is content-based for consecutive saves, so copying the exact same image twice in a row does not create a duplicate history item.

## Seamless Mode

Seamless mode is meant for targets that accept text or file paths but do not support direct image paste well, such as Codex CLI, Claude Code, other terminal-based AI tools, or custom input boxes.

Behavior:

1. Detect global `Ctrl+V`
2. Check whether the clipboard currently contains an image
3. Allow the original paste action to proceed
4. If the clipboard came from an existing local image file and that original path is still valid, PixBridge does not inject anything, so the system-native paste handles it by itself
5. If the original image path is no longer valid, PixBridge falls back to the managed local copy recorded in `clip_orb_index.json`
6. If the clipboard is regular bitmap image data without an original file path, PixBridge injects the managed local image path when the current target looks like a text-input context
7. Optionally learn a rule for that target

Notes:

- Seamless mode is enabled by default, so you can benefit from the `Ctrl+V` enhancement even when the floating orb stays hidden
- This avoids double paste in CLI-style inputs that would otherwise receive both the original file path and the managed fallback path
- Non-text targets such as folders or the desktop are ignored
- Detection is heuristic-based and intentionally conservative
- If you do not want this behavior, seamless mode can be disabled in settings

## Interface

PixBridge includes:

- A tray icon and context menu
- A floating orb that can be shown on startup or toggled with `Ctrl+Shift+Z` by default
- A customizable hotkey for quickly showing or hiding the floating orb
- Thumbnail preview for the current image
- Previous and next navigation through image history
- Settings for save directory, history size, startup, seamless mode, and hotkey

## Tech Stack

- Python 3.13
- PySide6
- PyInstaller
- Windows clipboard and input integration

## Current Limitations

- Windows only
- The current desktop UI text is Simplified Chinese
- Text-target detection in seamless mode is heuristic-based and intentionally conservative

## Project Structure

```text
PixBridge/
├─ main.py
├─ build_exe.bat
├─ requirements.txt
├─ requirements-build.txt
├─ README.md
├─ README.zh-CN.md
├─ img/
│  ├─ logo.png
│  └─ logo.ico
├─ scripts/
│  └─ build_exe.ps1
└─ clip_orb/
   ├─ config.py
   ├─ controller.py
   ├─ floating_ball.py
   ├─ icons.py
   ├─ rule_prompt_dialog.py
   ├─ rules.py
   ├─ settings_dialog.py
   ├─ storage.py
   └─ windows_integration.py
```

Runtime-managed output inside the configured save directory includes:

- image files such as `clip_20260503_....png`
- metadata index file `clip_orb_index.json`

## Requirements

- Windows 10 or Windows 11
- Python 3.13 recommended

Install dependencies:

```powershell
pip install -r requirements.txt
```

Install build dependencies when packaging the executable:

```powershell
pip install -r requirements-build.txt
```

## Run Locally

```powershell
python main.py
```

## Build

Build the Windows executable with:

```powershell
.\build_exe.bat
```

The build script will:

- package the app with `PyInstaller`
- regenerate `img/logo.ico` from `img/logo.png`
- embed the application icon
- include the runtime image asset from `img/logo.png`

The generated executable is typically:

```text
dist\PixBridge.exe
```

## Current Status

Implemented in the current version:

- managed import for copied existing image files from Windows Explorer
- metadata index for managed image history and original-path tracking
- seamless-mode skip logic to avoid double paste when the original file path is still valid
- fallback to the managed copy when the original file has been removed
- unified icon usage from `img/logo.png`
- Simplified Chinese desktop UI with English and Chinese documentation

## License

This project is licensed under the MIT License. See the [LICENSE](./LICENSE) file for details.
