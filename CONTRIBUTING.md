# 参与贡献

感谢你对泉译的兴趣。提交 Issue 或 Pull Request 前，请先阅读下面的约定。

## 提交 Issue

- 先搜索现有 Issue，避免重复。
- Bug 请附上：Windows 版本、泉译版本、复现步骤、预期结果、实际结果，以及 `%LOCALAPPDATA%\QuanYi\logs\quanyi.log` 中相关片段（不要上传包含敏感内容的截图）。
- 反馈 OCR 问题时，请附上可复现的纯文字截图或脱敏后的截图。

## 提交 Pull Request

1. 从 `main` 创建分支，例如 `fix/window-mode-focus`。
2. 保持改动聚焦；不要混入无关的格式化或资源替换。
3. 运行语法检查：

   ```powershell
   python -m compileall -q app.py quanyi
   ```

4. 涉及 UI 的改动请附截图；涉及截图模式的改动请说明测试的 Windows 版本和显示器环境。
5. 在 PR 描述中写清动机、实现方式和验证方式。

## 代码风格

- Python 使用 4 空格缩进，尽量保持与现有模块一致的类型标注和命名。
- 网络/OCR 等耗时工作必须放在工作线程，避免阻塞 UI。
- 不提交 `dist/`、`build/`、`tests/`、本机配置或日志。

## 提交信息

使用简短、明确的祈使句，例如：

```text
fix: keep overlay focused after window selection
docs: add OCR language pack troubleshooting
```
