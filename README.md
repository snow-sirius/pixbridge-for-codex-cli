# ClipOrb

一个面向 Windows 的剪贴板图片悬浮球工具。

它的目标很直接：当截图软件或 `Ctrl+C` 把图片写入系统剪贴板后，程序自动把图片保存到指定目录，在桌面右上角附近用一个小悬浮球显示最新缩略图，并允许把这张图片像文件一样直接拖到聊天输入框、资源管理器或其他支持文件拖放的程序里。

## 已实现能力

- 托盘图标与右键菜单
- 悬浮球显示/隐藏切换
- 监听系统剪贴板图片变化
- 自动保存图片到指定目录
- 最多保留最近 `N` 张图片，超出后自动删除旧图
- 悬浮球内上一张/下一张历史切换
- 通过拖拽缩略图把本地图片文件路径传给外部程序
- 设置窗口：保存目录、最大保留数量、默认悬浮球状态

## 实现思路

### 1. 为什么不单独钩 `Ctrl+C`

你的需求本质上并不是“抓键盘”，而是“只要系统剪贴板里出现图片，就把它落盘并展示”。

直接监听 `QClipboard.dataChanged` 有几个好处：

- 不依赖具体截图软件
- 不需要全局键盘钩子，兼容性更稳
- `Win + Shift + S`、微信截图、QQ 截图、Snipaste 等只要最后把图片写进剪贴板，都会命中

### 2. 如何把图片拖到其他输入框

悬浮球里显示的是已经保存到本地的一张图片文件。拖拽时程序不是传原始位图，而是发出一个本地文件 URL：

- `QMimeData.setUrls([QUrl.fromLocalFile(path)])`

这样目标程序会把它识别为“用户拖了一个文件过来”。这一点对文件夹、聊天框、网页上传控件都更通用。

### 3. 历史与自动清理

图片保存后按文件修改时间倒序读取，默认最新一张为当前展示项。

- 左箭头：切到更旧的一张
- 右箭头：切回更新的一张
- 超出设置数量后，从最旧开始删除

## 项目结构

```text
tool12/
├─ main.py
├─ build_exe.bat
├─ requirements.txt
├─ README.md
├─ scripts/
│  └─ build_exe.ps1
└─ clip_orb/
   ├─ config.py
   ├─ controller.py
   ├─ floating_ball.py
   ├─ icons.py
   ├─ settings_dialog.py
   └─ storage.py
```

## 本地运行

```powershell
cd D:\codes\claudecode\tool12
python main.py
```

## 打包为 exe

```powershell
cd D:\codes\claudecode\tool12
.\build_exe.bat
```

默认会走 `PyInstaller --onefile --windowed`。

生成结果通常在：

- `dist\ClipOrb.exe`

## 后续可继续增强的点

- 开机自启动
- 保存文件格式切换为 `PNG/JPG`
- 悬浮球吸附屏幕边缘
- 最近图片列表窗口
- OCR 或“发送到当前聊天窗口”的二次动作
