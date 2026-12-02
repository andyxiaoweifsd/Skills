# Windows 桌面端

Windows 桌面应用的技术选型入口。确认目标平台为 Windows（Win10 / Win11）后，按下表选择技术栈，进入对应入口。

## 技术栈选择

| 技术栈 | 框架 | 适用场景 |
| --- | --- | --- |
| [Python](python.md) | PyQt5 / PyQt6 / PySide6 / tkinter | 快速交付小工具、本地工具；UI 组件丰富、迭代快 |
| [C#](csharp.md) | WinForms / WPF | 深度 Windows 集成（Win32 / COM）、企业级、性能敏感 |
| [WinUI 3](winui.md) | C# + Windows App SDK | 现代原生 Windows 应用，微软最新 UI 体系 |
| [Electron](electron.md) | JS / TS + HTML | 复用现有 Web 技术栈、跨平台 |
| [Go / GTK](go-gtk.md) | Fyne / GTK | 单文件、低内存、高性能 |

## 选型要点

- 默认由 Windows 桌面开发专家 xtgxiso（`ex_xJB03XoyVl9v`）执行：把模糊需求变成可编译、打包、安装的完整方案。
- 未指定技术栈时，按需求复杂度、性能、体积、开发成本推荐并说明利弊。
- 通用交付要求：输出完整可运行代码 + 双交付（单文件便携 exe + 标准安装包含卸载）。
- 涉及内嵌 Web 界面时，同时读取 [Web 入口](../web/README.md)。

## 打包与验证

用 Windows 构建环境或项目 CI 生成目标架构安装包，在干净 Windows 环境验证安装、首次启动、卸载。改动涉及安装、签名、系统集成时，检查对应配置并记录实际执行环境与待验证项。

## 相关入口

- Electron 工程规范（进程模型、IPC、打包验证）见 [electron.md](electron.md)。
- WinUI 开发 / 设计 / 测试 / 打包的微软 Skill 见 [winui.md](winui.md)。
- 通用 Skill 查找见 [finder](../../../.agents/skills/workbuddy-skill-finder/SKILL.md)。
