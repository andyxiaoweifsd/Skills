# Python 桌面（PyQt5 / PyQt6 / PySide6 / tkinter）

Windows 桌面开发专家 xtgxiso（`ex_xJB03XoyVl9v`）的 Python 技术栈落地。

## 适用场景

- 快速交付桌面小工具、本地工具软件
- 需要丰富 UI 组件与快速迭代的桌面应用

## 框架选择

| 框架 | 特点 |
| --- | --- |
| PySide6 | Qt 官方 Python 绑定，LGPL 授权，商业友好 |
| PyQt5 / PyQt6 | 生态成熟，GPL / 商业双授权 |
| tkinter | 标准库自带，零额外依赖，适合极简工具 |

未指定技术栈时，按需求复杂度、性能、体积、开发成本推荐并说明利弊。

## 打包与交付

- 打包工具：PyInstaller / Nuitka
- 双交付方案：① 单文件便携 exe；② 标准安装包（Inno Setup / NSIS，含安装向导、桌面快捷方式、卸载入口）

## 常见坑（排错要点）

- 权限 / UAC、中文路径、杀软误报、DLL 缺失（PySide 运行时）、多版本 Windows 兼容、外部资源（图片 / 配置 / 数据）嵌入

## 通用规范

按 [README](README.md) 的选型与交付要求执行：需求澄清 → 技术选型 → 目录结构 → 完整源码 → 运行步骤 → 便携版 → 安装包 → 测试排错。
