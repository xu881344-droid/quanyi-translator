# 泉译 QuanYi · 全局截图翻译

<p align="center">
  <b>一泓清泉，译见世界。</b>
</p>

<p align="center">
  <b>英文名 / English name: SpringLingo</b>
</p>

<p align="center">
  <a href="README.md">简体中文</a> ·
  <a href="README.en.md">English</a>
</p>

<p align="center">
  <img src="docs/screenshots/icon.png" width="112" alt="泉译图标">
</p>

<p align="center">
  <b>选中屏幕上的文字，按 Alt+Q，立刻识别并翻译。</b><br>
  <sub>Windows 全局截图翻译 · 本地高精度 OCR · 16 种常用语言 · 四种选区 · 语音输入</sub>
</p>

<p align="center">
  <sub>QuanYi is a Windows screenshot translator with local OCR, 16 mainstream languages and voice input. <a href="README.en.md">Read in English →</a></sub>
</p>

<p align="center">
  <img alt="version" src="https://img.shields.io/badge/version-v1.1.1-38BDF8">
  <img alt="platform" src="https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-0EA5E9">
  <img alt="python" src="https://img.shields.io/badge/python-3.10%2B-3776AB">
  <img alt="ocr" src="https://img.shields.io/badge/OCR-RapidOCR%20本地-06B6D4">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-22C55E">
  <img alt="stars" src="https://img.shields.io/github/stars/xu881344-droid/quanyi-translator?style=flat">
</p>

<p align="center">
  <a href="https://github.com/xu881344-droid/quanyi-translator/releases/latest"><b>下载最新版</b></a>
  ·
  <a href="#-快速开始">快速开始</a>
  ·
  <a href="#-截图选区">截图选区</a>
  ·
  <a href="#-从源码构建">从源码构建</a>
</p>

<img src="docs/screenshots/result.png" width="820" alt="泉译翻译结果界面">

> 泉译常驻系统托盘，在浏览器、PDF、图片、视频或游戏里，选中任意文字就能完成「截图 → 本地 OCR → 在线翻译」。
> 截图不会上传，只有识别出的文字会发送给在线翻译服务。

---

## ✨ 功能

- **全局唤起**：默认 `Alt+Q`，在任意前台程序上直接进入截图模式；不占用 Windows 系统保留快捷键。
- **四种选区**：
  - **矩形** `R`：最常用的自由框选；
  - **窗口** `W`：自动高亮窗口，单击即可截取整个窗口；
  - **全屏** `F`：截取当前显示器；
  - **多边形** `P`：逐点勾出任意形状，双击或 Enter 完成。
- **本地高精度 OCR**：内置 RapidOCR / PP-OCRv3，对中文、英文和常见符号的识别效果优先于 Windows 内置 OCR；多边形选区会先做轮廓遮罩。
- **Windows OCR 兜底**：可切换到 Windows 内置 OCR，并选择系统已安装的识别语言包（日文、韩文、俄文等）。
- **16 种常用语言**：简体中文、繁體中文、英语、日语、韩语、法语、德语、西班牙语、葡萄牙语、俄语、意大利语、阿拉伯语、印地语、泰语、越南语、印度尼西亚语。Microsoft 翻译快速/质量双通道自动竞速，异常时回退 MyMemory；支持配置任意 OpenAI 兼容大模型接口。
- **语音输入**：识别 Windows 语音后直接发起翻译，支持中文普通话和 English (US) 听写；不用截图，也不用复制文字。
- **结果随手可用**：原文/译文复制、结果内直接切换源语言/目标语言、重新截图。
- **桌面级细节**：托盘常驻、开机自启、单实例、剪贴板翻译、高 DPI 多显示器适配、天蓝/海蓝/湖蓝浅色界面。
- **响应速度**：热键到覆盖层约 0.1 秒；常见截图从选区完成到译文出现约 1.3–2 秒（取决于网络）。

## 📦 快速开始

### 方式一：下载打包版（推荐）

1. 打开 [Releases](https://github.com/xu881344-droid/quanyi-translator/releases/latest)，下载最新的 `QuanYi-*-win64.zip`；
2. 解压到任意目录（例如 `D:\Apps\QuanYi`），双击 `QuanYi.exe`；
3. 首次启动会展示欢迎页，之后程序留在系统托盘；
4. 在任意窗口按 **Alt+Q** 开始截图。

> 这是未签名的本地打包程序。如果 Windows SmartScreen 拦截，请选择「更多信息 → 仍要运行」。
>
> 解压后的目录约 355MB，包含 PySide6、RapidOCR 模型、ONNX Runtime 和 OpenCV，因此无需另外安装 Python。

### 方式二：从源码运行

需要 Windows 10/11 64 位、Python 3.10+。

```powershell
python -m pip install -r requirements.txt
python app.py
```

首次运行如需直接打开某个页面：

```powershell
python app.py --capture      # 启动后立即截图
python app.py --settings     # 打开设置
python app.py --clipboard    # 翻译当前剪贴板
python app.py --voice        # 打开语音输入
python app.py --quit         # 退出正在运行的实例
```

## ⌨️ 截图选区

| 操作 | 快捷键 / 方式 |
| --- | --- |
| 唤起泉译 | `Alt+Q`（可在设置中修改） |
| 矩形选区 | `R` |
| 窗口选区 | `W`，移动鼠标高亮窗口，单击确认 |
| 全屏 | `F` |
| 多边形 | `P`，逐点单击，双击或 `Enter` 完成 |
| 撤销多边形上一个点 | `Backspace` |
| 取消截图 | `Esc` |
| 确认截图 | 鼠标松开，或 `Enter`（多边形） |

`Alt+Q` 被占用时，泉译会尝试备用快捷键并在托盘中提示；也可以在「设置 → 唤起与目标语言」中自行录制。出于兼容性考虑，设置界面会拒绝 `Win+...` 组合和已知的 Windows 系统保留快捷键。

## 🎙 语音输入

不想截图时，可以直接说话：

- 托盘菜单 → **语音输入**；
- 翻译结果窗右上角的麦克风按钮；
- 或运行 `QuanYi.exe --voice`。

在「识别语言」中选择中文普通话或 English (US)，点击「开始说话」，停顿一下会自动结束。识别结果可以修改，点击「翻译这段文字」即可生成译文。首次使用请在 Windows「设置 → 隐私和安全性 → 麦克风」中允许桌面应用访问麦克风。

> 本程序只做语音识别，不会让电脑朗读或播放声音。

## 📸 界面

| 欢迎页 | 设置 |
| --- | --- |
| <img src="docs/screenshots/welcome.png" width="420"> | <img src="docs/screenshots/settings.png" width="420"> |

<img src="docs/screenshots/voice.png" width="560" alt="泉译语音输入">

- 界面字体跟随当前 Windows 系统 UI 字体；
- 颜色以天蓝为主，辅以海蓝、湖蓝；
- 主窗口使用柔和渐变、水面涟漪和轻量动效，不抢占系统资源。

## 🔍 OCR 与语言包

- 默认使用 **RapidOCR 高精度自动模式**，针对中文/英文截图优化，模型全部在本地运行。
- 需要识别日文、韩文、俄文、阿拉伯文等语言时：
  1. 打开 Windows「设置 → 时间和语言 → 语言和区域」；
  2. 为目标语言添加**光学字符识别**功能；
  3. 回到泉译设置，在「截图文字识别」中选择对应的 Windows OCR 语言包。
- 当前机器已安装的 Windows OCR 语言包会在设置页明确列出，也可点击「刷新」重新检测。
- 多边形选区会先按轮廓遮挡背景，再交给 OCR；截图图像只在内存中处理。

## 🔐 翻译与隐私

| 模式 | 行为 |
| --- | --- |
| 智能模式（默认） | 截图在本机识别；识别出的文字发送给 Microsoft 翻译的快速通道和 Bing 通道，采用先返回的结果，均失败时回退 MyMemory |
| 仅 MyMemory | 识别出的文字发送给 MyMemory |
| 大模型接口 | 识别出的文字发送到你配置的 OpenAI 兼容接口 |

- **原始截图不会上传**；识别文字只发送给当前选中的翻译服务。
- API Key、MyMemory 邮箱和所有设置只保存在本机：`%APPDATA%\QuanYi\settings.json`。
- 日志位于 `%LOCALAPPDATA%\QuanYi\logs\`，不包含截图图像。
- 在线翻译使用公开的网页接口，可能因服务方调整、限额或网络问题暂时不可用；泉译会显示错误并提供重试入口。

## 🛠️ 从源码构建

```powershell
python -m pip install -r requirements.txt pyinstaller
powershell -ExecutionPolicy Bypass -File build.ps1
```

产物：`dist/QuanYi/QuanYi.exe`。`QuanYi.spec` 会自动收集：

- RapidOCR 的 ONNX 模型与配置文件；
- ONNX Runtime、OpenCV、Shapely 等运行库；
- `assets/icon.ico`、`assets/icon.png`；
- Windows OCR / 语音识别辅助脚本 `tools/win_ocr.ps1`、`tools/speech_input.ps1`。

打包采用 **onedir** 形式，启动速度比 onefile 快；发布时请将 `dist/QuanYi/` 整个目录压缩分发。

如果要生成 Windows 安装程序（winget 使用）：

```powershell
powershell -ExecutionPolicy Bypass -File build_installer.ps1
```

产物：`release/QuanYi-Setup-<version>.exe`。仓库里的 `winget/` 目录包含提交到 `microsoft/winget-pkgs` 的清单。

## 🧩 项目结构

```text
quanyi-translator/
├── app.py                    # 入口、单实例转发、启动参数
├── quanyi/
│   ├── application.py        # 托盘、热键、截图流程编排
│   ├── overlay.py            # 四种截图覆盖层与窗口选择
│   ├── ocr.py                # RapidOCR / Windows OCR 混合识别
│   ├── translate.py           # Microsoft 双通道、MyMemory、LLM
│   ├── result_window.py      # 翻译结果窗口
│   ├── settings_window.py    # 设置页
│   ├── voice_window.py       # 语音输入窗口
│   ├── speech.py             # Windows 语音识别桥接
│   ├── welcome.py            # 首次启动欢迎页
│   ├── theme.py / widgets.py # 主题、卡片、平滑动效
│   └── win32.py              # GDI 截图、显示器、窗口、热键
├── assets/                   # 应用图标
├── tools/                    # Windows OCR / 语音辅助脚本
├── docs/screenshots/         # README 截图
├── QuanYi.spec               # PyInstaller 配置
├── build.ps1                 # 一键打包
└── requirements.txt
```

## ❓ 常见问题

<details>
<summary>为什么快捷键不是 Win+...？</summary>

Windows 键组合中有大量系统保留项，容易和系统截图、贴靠、游戏栏等冲突。默认使用 `Alt+Q`；设置中会拒绝保留组合，避免注册成功但按了没反应。
</details>

<details>
<summary>为什么部分语言识别效果一般？</summary>

本地 RapidOCR 优先保证中文/英文；其它语种需要安装并选择对应 Windows OCR 语言包。安装方法见上文「OCR 与语言包」。
</details>

<details>
<summary>为什么第一次 OCR 稍慢？</summary>

扫描引擎和模型会在启动后后台预热；第一次截图如果紧接着启动，可能还在加载模型，稍等片刻即可。
</details>

<details>
<summary>可以离线使用吗？</summary>

OCR 和界面完全本地；翻译需要联网。可以只使用 Windows OCR 和本地模型，但译文仍需要在线翻译或你自建的大模型接口。
</details>

<details>
<summary>语音输入没反应怎么办？</summary>

先在 Windows「设置 → 隐私和安全性 → 麦克风」中确认允许桌面应用访问麦克风；语音识别还需要 Windows 当前语言的语音识别组件。泉译会列出本机可用的识别语言，默认优先中文普通话。当前版本只负责识别语音，不会让电脑朗读文字。
</details>

## 🤝 参与贡献

欢迎提交 Issue 和 Pull Request。提交前请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)；涉及 UI 的改动请附截图，涉及 OCR/翻译的改动请说明测试样本和结果。

## 📄 许可

MIT License © 2026 Tovan

## 🙏 致谢

- [PySide6](https://doc.qt.io/qtforpython-6/) / Qt
- [RapidOCR](https://github.com/RapidAI/RapidOCR) 与 PaddleOCR
- [ONNX Runtime](https://onnxruntime.ai/)、OpenCV
- Microsoft 翻译 / Bing、MyMemory
- 以及在 DeepSeek Harness 中协作完成这个项目的开发过程
