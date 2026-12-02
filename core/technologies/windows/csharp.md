# C# 桌面（WinForms / WPF）

Windows 桌面开发专家 xtgxiso（`ex_xJB03XoyVl9v`）的 C# 技术栈落地。

## 适用场景

- 需要深度 Windows 集成（Win32 / COM / 系统服务）的桌面应用
- 性能敏感或企业级桌面应用

## 框架选择

| 框架 | 特点 |
| --- | --- |
| WinForms | 轻量、上手快 |
| WPF | 数据绑定强、现代 UI（XAML） |

## 打包与交付

- 打包工具：Visual Studio 发布（ClickOnce / MSIX）
- 或用 Inno Setup / NSIS 打标准安装包（向导 / 快捷方式 / 卸载）
- 双交付：便携 exe + 标准安装包

## 常见坑（排错要点）

- .NET 运行时依赖、x86 / x64 架构、权限 / UAC、杀软误报

## 通用规范

按 [README](README.md) 的选型与交付要求执行。
