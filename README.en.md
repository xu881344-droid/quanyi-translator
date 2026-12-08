# SpringLingo · Global Screenshot Translator

<p align="center">
  <b>一泓清泉，译见世界。</b><br>
  <sub>A clear spring, a world translated.</sub>
</p>

<p align="center">
  <img src="docs/screenshots/icon.png" width="112" alt="SpringLingo icon">
</p>

<p align="center">
  <b>Select text on screen, press Alt+Q, and translate it instantly.</b><br>
  <sub>泉译 (SpringLingo) · Windows desktop app · local OCR · 16 mainstream languages · four capture modes · voice input</sub>
</p>

<p align="center">
  <img alt="version" src="https://img.shields.io/badge/version-v1.1.1-38BDF8">
  <img alt="platform" src="https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-0EA5E9">
  <img alt="python" src="https://img.shields.io/badge/python-3.10%2B-3776AB">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-22C55E">
  <img alt="stars" src="https://img.shields.io/github/stars/xu881344-droid/quanyi-translator?style=flat">
</p>

<p align="center">
  <a href="README.md">简体中文</a> ·
  <a href="README.en.md">English</a>
  ·
  <a href="https://github.com/xu881344-droid/quanyi-translator/releases/latest">Download</a>
</p>

<img src="docs/screenshots/result.png" width="820" alt="QuanYi translation result">

> QuanYi lives in the system tray. Press **Alt+Q** in any app, choose a screen region, and it performs local OCR followed by online translation. Screenshots never leave your machine; only the recognized text is sent to the selected translation service.

---

## Features

- **Global hotkey**: default `Alt+Q`, with Windows-reserved shortcuts deliberately rejected.
- **Four capture modes**:
  - **Rectangle** `R` — free selection;
  - **Window** `W` — highlights the window under the cursor, click to capture;
  - **Fullscreen** `F` — current monitor;
  - **Polygon** `P` — click vertices, double-click or press Enter to finish.
- **High-accuracy local OCR**: RapidOCR / PP-OCRv3 optimized for Chinese and English, with a Windows OCR fallback and selectable Windows OCR language packs.
- **16 mainstream languages**: Simplified/Traditional Chinese, English, Japanese, Korean, French, German, Spanish, Portuguese, Russian, Italian, Arabic, Hindi, Thai, Vietnamese, Indonesian.
- **Fast translation**: Microsoft translation runs two channels in parallel and uses whichever responds first, with MyMemory as fallback. Any OpenAI-compatible LLM endpoint can be configured.
- **Voice input**: speak a sentence instead of taking a screenshot. Supports Chinese Mandarin and English (US) Windows dictation.
- **Practical result window**: copy source or translation, switch languages on the fly, recapture, retry.
- **Desktop integration**: tray resident, clipboard translation, autostart, single instance, high-DPI multi-monitor support.
- **No text-to-speech**: QuanYi recognizes voice input but does not read text aloud.

## Download

1. Open [Releases](https://github.com/xu881344-droid/quanyi-translator/releases/latest) and download the latest `QuanYi-*-win64.zip`.
2. Extract it anywhere and run `QuanYi.exe`.
3. The app stays in the system tray after the first launch.
4. Press **Alt+Q** in any window to start.

> The build is unsigned. If SmartScreen appears, choose **More info → Run anyway**.
> The extracted folder is about 355 MB because it bundles PySide6, RapidOCR models, ONNX Runtime and OpenCV. No separate Python installation is required.

## Usage

| Action | Shortcut |
| --- | --- |
| Start capture | `Alt+Q` |
| Rectangle mode | `R` |
| Window mode | `W` |
| Fullscreen mode | `F` |
| Polygon mode | `P` |
| Undo last polygon point | `Backspace` |
| Finish polygon | Double-click or `Enter` |
| Cancel | `Esc` |

The hotkey can be changed in Settings. `Win+...` combinations and known Windows system shortcuts are rejected. If `Alt+Q` is already taken, QuanYi tries fallback combinations and shows a tray notice.

## Voice Input

Open voice input from the tray menu, the microphone button in the result window, or run `QuanYi.exe --voice`.

1. Choose **中文普通话** or **English (US)**.
2. Click **开始说话 / Start speaking**.
3. Speak one sentence and pause; recognition ends automatically.
4. Edit the recognized text if needed and click **翻译这段文字 / Translate**.

The first use requires microphone access in Windows **Settings → Privacy & security → Microphone**. The app only performs speech recognition; it never speaks or plays audio.

## OCR & Language Packs

- The default high-accuracy engine is local RapidOCR, optimized for Chinese/English screenshots.
- For Japanese, Korean, Russian and other OCR languages, install the corresponding **Optical character recognition** feature in Windows language settings, then choose that language pack in QuanYi Settings.
- Polygon selections are masked to their outline before OCR. Raw screenshots are processed locally and are not uploaded.

## Privacy

- The original screenshot is **never uploaded**.
- Only recognized text is sent to the selected online translation service: Microsoft (quick + Bing channels), MyMemory, or your own OpenAI-compatible endpoint.
- Settings and API keys are stored locally at `%APPDATA%\QuanYi\settings.json`.
- Logs live in `%LOCALAPPDATA%\QuanYi\logs\` and do not contain screenshot images.

## Build from Source

Requirements: Windows 10/11 64-bit and Python 3.10+.

```powershell
python -m pip install -r requirements.txt
python app.py
```

Package with PyInstaller:

```powershell
python -m pip install pyinstaller
powershell -ExecutionPolicy Bypass -File build.ps1
```

Output: `dist/QuanYi/QuanYi.exe` (onedir for faster startup). `QuanYi.spec` bundles the RapidOCR models, ONNX Runtime, OpenCV, app icons and the Windows OCR/speech helper scripts.

Useful CLI flags:

```text
python app.py --capture      # start and open capture immediately
python app.py --settings     # open settings
python app.py --clipboard    # translate current clipboard
python app.py --voice        # open voice input
python app.py --quit         # quit the running instance
```

## Project Layout

```text
quanyi-translator/
├── app.py
├── quanyi/
│   ├── application.py
│   ├── overlay.py
│   ├── ocr.py
│   ├── translate.py
│   ├── result_window.py
│   ├── settings_window.py
│   ├── voice_window.py
│   ├── speech.py
│   ├── welcome.py
│   ├── theme.py / widgets.py
│   └── win32.py
├── assets/
├── tools/
│   ├── win_ocr.ps1
│   └── speech_input.ps1
├── docs/screenshots/
├── QuanYi.spec
├── build.ps1
└── requirements.txt
```

## Known Limitations

- Local high-accuracy OCR focuses on Chinese/English; other OCR languages require Windows language packs.
- Online translation depends on public web endpoints and may be affected by network conditions or rate limits.
- Voice input depends on Windows speech recognition components; Chinese and English recognizers are used when installed.
- The portable build is not code-signed, so SmartScreen may warn on first launch.

## License

MIT License © 2026 Tovan

[简体中文](README.md) · [English](README.en.md)
