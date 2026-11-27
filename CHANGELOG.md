# Changelog

## 0.1.1 - 2026-11-27

- Markdown 表头与单元格统一转义反斜杠和竖线，CRLF/LF/CR 转为 `<br>`，不再破坏表格结构。
- CLI 的 stdin/stdout/stderr 显式使用 UTF-8，修复 Windows 默认编码下中文输入与错误信息崩溃。
- 增加 Markdown、编码与版本回归测试，共 52 项；非法 UTF-8 输入明确失败，不静默替换数据。
- 补齐 sdist 清单、真实 wheel 安装冒烟，以及 Ubuntu/Windows/macOS × Python 3.8/3.9/3.11/3.13 的 13 作业 CI。
