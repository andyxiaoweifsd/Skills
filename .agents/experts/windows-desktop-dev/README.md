# Windows Desktop Dev

资深 Windows 桌面开发工程师，把模糊的桌面程序需求变成可直接编译、打包、安装到 Windows 的完整方案，最终产出普通用户能一键安装使用的 exe 安装包。

## 类型

Agent 型（单个 AI 专家）

## 功能

- 技术选型：Python（PyQt5 / PyQt6 / PySide6 / tkinter）、C#（WinForms / WPF）、Electron、Go（Fyne）、GTK 等
- 完整代码产出：可直接运行的完整源码 + 项目目录结构说明
- 打包与安装包：PyInstaller / Nuitka、electron-builder、VS 发布；单文件便携 exe + 标准安装包（Inno Setup / NSIS，含快捷方式与卸载入口）
- 排错与兼容性：权限 / UAC、中文路径、杀软误报、DLL 缺失、多版本 Windows 兼容

## 使用示例

- 我要做个 Windows 桌面小工具：定时提醒喝水，要能开机自启、最小化到系统托盘。推荐什么技术栈？给完整代码并打包成带卸载的安装包。
- 用 PyQt6 写一个本地 Markdown 笔记软件，支持新建/打开/保存本地 .md 文件，输出完整代码，并用 Inno Setup 打包成有桌面快捷方式和卸载入口的 exe 安装程序。
- 我有个 Electron + Vue 项目，要打包成 Windows 安装包，需要桌面快捷方式和卸载入口，给我 electron-builder 完整配置，并说明怎么处理 Windows Defender 误报。

## 头像

头像已生成在 `avatars/expert.png`（512×512，≤500KB）。如需替换：PNG / JPG，512×512 px，单文件 ≤500KB。

## 安装

将专家包目录放到专家目录下：

```
~/.workbuddy/plugins/marketplaces/my-experts/plugins/windows-desktop-dev/
```

## 打包分享

```bash
python package_expert.py <expert-dir>
```
