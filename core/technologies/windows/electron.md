# Electron（JS / TS + HTML）

Windows 桌面开发专家 xtgxiso（`ex_xJB03XoyVl9v`）的 Electron 技术栈落地。

## 适用场景

- 已有 Web 技术栈，想复用前端能力
- 跨平台（Windows / macOS / Linux）需求

## 工程规范

- 渲染进程沿用项目已有的 Web 框架、组件库和测试。
- 主进程负责窗口、菜单、托盘等桌面能力；`preload` 通过 `contextBridge` 提供范围明确的接口。
- 涉及 IPC 时定义 TypeScript 接口，并在主进程校验调用来源与输入。
- 参考：[Electron 进程模型](https://www.electronjs.org/docs/latest/tutorial/process-model) · [Electron 安全指南](https://www.electronjs.org/docs/latest/tutorial/security)

## 开发与 UI/UX

| 场景 | WorkBuddy 专家 | 使用方式 |
| --- | --- | --- |
| 前端架构与 TypeScript 编写 | 高级开发工程师 · 吴八哥（`ex_aG1kvKbq8lPx`，包 `senior-developer`） | 规划模块、组件、状态与进程边界 |
| UI/UX 设计与评审 | UI 设计师 · 像素君（`ex_eWDRfCKP9AY2`，包 `ui-designer`） | 设计系统、布局、可访问性评审，验证最小窗口、缩放、主题、键盘焦点 |

## 打包与交付

- 打包工具：electron-builder（Windows target），或项目采用 Forge 时用已配置的 maker。
- 双交付：便携 exe + 标准安装包（向导 / 快捷方式 / 卸载）。
- 验证：应用内端到端用 Playwright Electron；安装后系统界面冒烟用微软 winapp-ui-automation。
- 参考：[electron-builder Windows 配置](https://www.electron.build/docs/win/) · [Electron 签名指南](https://www.electronjs.org/docs/latest/tutorial/code-signing)

## 常见坑（排错要点）

- 体积大、内存占用、Windows Defender 误报、代码签名、外部资源嵌入

## 通用规范

通用交付要求见 [README](README.md)。
