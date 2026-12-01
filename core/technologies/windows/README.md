# Windows 桌面端

根据 Windows 应用目标、原生入口或实际打包配置确认本次影响范围。

在可用的 Windows 环境或项目既有 CI 执行适用验证。改动涉及安装、签名或系统集成时，检查对应配置，并记录实际执行环境与待验证项。涉及内嵌 Web 界面时，同时读取 [Web 入口](../web/README.md)。

## Electron + TypeScript

Electron 的渲染进程沿用项目已有的 Web 框架、组件库和测试。主进程负责窗口、菜单、托盘等桌面能力，`preload` 通过 `contextBridge` 提供范围明确的接口。涉及 IPC 时定义 TypeScript 接口，并在主进程校验调用来源与输入。 [Electron 进程模型](https://www.electronjs.org/docs/latest/tutorial/process-model) · [Electron 安全指南](https://www.electronjs.org/docs/latest/tutorial/security)

### 开发与 UI/UX

| 场景 | WorkBuddy 专家 | 使用方式 |
| --- | --- | --- |
| 前端架构与 TypeScript 编写 | **高级开发工程师 · 吴八哥**，`ex_aG1kvKbq8lPx`，专家包 `senior-developer` | 以专家角色入口 `agents/senior-developer.md` 规划模块、组件、状态与进程边界，按项目现有命令做类型检查、构建和冒烟验证。涉及复杂动效或媒体时按需加载 `frontend-dev`，其中 MiniMax 媒体生成步骤需要对应凭证和授权。 |
| UI/UX 设计与评审 | **UI 设计师 · 像素君**，`ex_eWDRfCKP9AY2`，专家包 `ui-designer` | 按需加载 `impeccable`，用于设计系统、组件状态、界面布局与可访问性评审。桌面界面重点验证最小窗口尺寸、Windows 缩放、浅色与深色主题、键盘导航及焦点。 |

吴八哥的 `ex_` ID 已通过本机专家映射核对。像素君的专家名称、包名和 `impeccable` 已通过公开专家包核对，`ex_` ID 采用用户提供的值，当前索引尚未独立确认该映射。

### Windows 打包与验证

| 场景 | Skill 或工具 | 使用方式 |
| --- | --- | --- |
| 生成 Windows 安装包 | 社区 Skill [desktop-packaging-electron-forge](https://github.com/agents-inc/skills/blob/main/dist/plugins/desktop-packaging-electron-forge/skills/desktop-packaging-electron-forge/SKILL.md) | 项目采用 Forge 时，按已配置的 maker 生成安装包，并以官方文档核对构建和签名选项。项目采用 electron-builder 时，沿用已有 Windows target。 [Forge 构建流程](https://www.electronforge.io/core-concepts/build-lifecycle) · [electron-builder Windows 配置](https://www.electron.build/docs/win/) · [Electron 签名指南](https://www.electronjs.org/docs/latest/tutorial/code-signing) |
| 应用内端到端回归 | 项目已有 Electron 测试，或 [Playwright 的 Electron 支持](https://playwright.dev/docs/api/class-electron) | 验证应用启动、窗口和渲染界面中的关键路径。Playwright 的 Electron 接口仍为实验性，采用前核对项目版本与现有测试方式。 |
| 已安装应用及系统界面冒烟 | 微软 Skill [winapp-ui-automation](https://github.com/microsoft/WinAppCli/blob/main/plugins/winapp/skills/winapp-ui-automation/SKILL.md) | 在可交互的 Windows 会话中，通过 WinApp CLI 和 UI Automation 定位实际窗口和可访问控件，按项目场景验证系统对话框、键盘操作和安装后的启动。 |

用项目已有的 Windows 构建环境或 CI 生成目标架构的安装包，在干净的 Windows 环境验证安装、首次启动和卸载。启用签名或更新时，分别核对签名和从旧版本升级。记录 Windows 版本、目标架构、产物及尚未执行的场景。

## 按任务选择 Skill

先确认项目的实际 UI 框架和交付物，再按需加载对应 Skill。WPF、WinForms、Electron 和 Tauri 项目沿用各自的框架及构建入口。

| 场景 | Skill | 使用条件 |
| --- | --- | --- |
| WinUI 3 开发 | [winui-dev-workflow](https://github.com/microsoft/WinAppCli/blob/main/plugins/winui/agent-plugin/skills/winui-dev-workflow/SKILL.md) | 新建项目、构建、启动和排查 XAML 或启动错误。执行时核对 Windows 环境、WinApp CLI 和项目所需 SDK。 |
| WinUI 3 原生 UI 设计 | [winui-design](https://github.com/microsoft/WinAppCli/blob/main/plugins/winui/agent-plugin/skills/winui-design/SKILL.md) | 选择原生控件、布局、导航、主题和无障碍实现，结合 [微软 Windows 设计指南](https://learn.microsoft.com/en-us/windows/apps/design/guidelines-overview) 与 WinUI Gallery。 |
| Windows 桌面 UI 回归 | [winui-ui-testing](https://github.com/microsoft/WinAppCli/blob/main/plugins/winui/agent-plugin/skills/winui-ui-testing/SKILL.md) | 在可交互的 Windows 会话中用 WinApp CLI 和 UI Automation 验证控件、键盘操作、对话框和截图，适用于 WinUI 3、WPF、WinForms 和 Win32。 |
| WinUI 3 打包和签名 | [winui-packaging](https://github.com/microsoft/WinAppCli/blob/main/plugins/winui/agent-plugin/skills/winui-packaging/SKILL.md) | 适用于 MSIX、签名和发布准备。沿用项目的打包方式、目标架构和签名配置。 |
| Web UI 设计与评审 | `impeccable`（WorkBuddy「像素君」专家包 `ui-designer`） | 适用于 WebView 等实际使用 Web 技术渲染的界面。可按需查看排版、色彩、交互、设计系统和可访问性参考。 |
| 高保真交互原型 | `make-prototype`（WorkBuddy「小花创意」专家包 `design-prototype-expert`） | 已确定设计方向并有设计规范时，可用 HTML 原型验证布局和交互。Windows 原生实现按项目框架另行落地。 |

原生 UI 设计应结合实际页面检查窗口缩放和高 DPI、浅色与深色主题、键盘焦点与导航、屏幕阅读器可访问性。报告运行结果时注明 Windows 环境和待验证场景。

## 查找和调用 WorkBuddy Skill

Codex 和 DeepSeek Harness（DSH）都能从项目根目录的 `.agents/skills/` 发现本仓库内置的 finder。如果在另一个项目中引用本指南，将 finder 的完整目录放到该项目根目录的 `.agents/skills/` 下，保留 `references/` 和 `scripts/`。 [finder 入口](../../../.agents/skills/workbuddy-skill-finder/SKILL.md) · [Codex 扫描目录](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills) · [DSH 扫描目录](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/skill/skill-filesystem/README.zh.md)

| 环境 | 在对话中输入 |
| --- | --- |
| Codex | `$workbuddy-skill-finder 查找适合 Electron 设置页评审的 WorkBuddy Skill` |
| DSH | `/workbuddy-skill-finder 查找适合 Electron 设置页评审的 WorkBuddy Skill` |

finder 支持按专家名称、包名或交付物搜索，例如 `吴八哥`、`ui-designer` 或 `Electron Windows 打包`。没有本机 WorkBuddy 缓存时，可在允许联网的环境查公开专家索引。在 WorkBuddy 客户端中，可从「专家·技能·连接器」按名称打开专家或技能。 [finder 检索说明](../../../.agents/skills/workbuddy-skill-finder/references/discovery.md) · [WorkBuddy 专家说明](https://open.workbuddy.cn/docs/expert) · [技能市场说明](https://open.workbuddy.cn/docs/skill)

用专家包的 `plugin.json` 和实际 `SKILL.md` 核对 Skill 名称、用途和入口。调用前检查引用资源、平台、脚本、工具和授权。通用设计参考可按需使用，依赖 WorkBuddy 专用工具的步骤在具备相应能力时执行。

### 按 `skill_id` 映射调用

如果上层项目的任务字段叫 `skill_id`，可以维护一张明确的映射。下面用已核实的吴八哥专家 ID 演示如何为动效任务选定其包内的 `frontend-dev`。

```json
{
  "ex_aG1kvKbq8lPx": {
    "expert_package": "senior-developer",
    "skill_name": "frontend-dev"
  }
}
```

1. 收到 `skill_id: "ex_aG1kvKbq8lPx"` 后，查映射得到 `senior-developer` 包和 `frontend-dev`。如果项目还没有这个 Skill，先用 finder 按包名定位并核对完整 Skill 目录，再让当前环境发现它。找不到映射时，先从市场详情页或已知包名核对来源。`ex_xJB03XoyVl9v` 的名称、来源和 Windows 适用范围待核实。
2. Skill 可用后，在 Codex 输入 `$frontend-dev 评审这个 Electron 界面的转场动效`，或在 DSH 输入 `/frontend-dev 评审这个 Electron 界面的转场动效`。DSH 的模型工具按同一个 Skill 名加载，即 `skill({"name":"frontend-dev"})`。 [DSH 调用说明](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/skill/tool-skill/README.md)

WinUI 3 项目也可直接按 Skill 名指定任务，例如「使用 `winui-design` 评审这个设置页，给出原生控件选择，并检查窗口缩放、键盘焦点、主题和无障碍」。
