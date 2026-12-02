# WinUI 3 / Windows App SDK

WinUI 3 桌面应用的开发、设计与交付规则。配套 skill `winui-app`（来源 openai/skills）已安装到 `.agents/skills/winui-app/`，详细参考见该 skill 的 `references/`。

## 适用场景

- 新建 WinUI 3 桌面应用、准备 WinUI 开发环境
- WinUI 3 的评审、重构、规划、排错、环境检查
- XAML、控件、导航、窗口、主题、无障碍、响应式、性能、部署

## 技术栈

C# + Windows App SDK（WinUI 3）。C++ / C++/WinRT 仅在差异实质性时提及。

## 关键流程

1. **任务分类**：环境搭建 / 新应用脚手架 / 设计 / 实现 / 评审 / 排错。
2. **环境准备**：用 skill 自带 `config.yaml`（WinGet DSC）启用 Developer Mode、安装 Visual Studio Community 2026 与 Windows App SDK C# 组件：
   ```powershell
   winget configure -f config.yaml --accept-configuration-agreements --disable-interactivity
   ```
3. **新应用脚手架**：`dotnet new winui -o <AppName>`，随后 `dotnet build` 验证。
4. **打包模型**：默认 packaged（Store 类 / VS 部署 F5）；需要可重复 CLI 构建循环或直接 `.exe` 启动时用 unpackaged。
5. **启动验证**：构建 + 启动，确认真实顶层窗口与响应，进程拉起本身不算通过。

## 常见路由

| 需求 | 参考文件（skill 内） |
| --- | --- |
| 检查本机能否构建 WinUI | `references/foundation-environment-audit-and-remediation.md` |
| 新建 packaged / unpackaged 应用 | `references/foundation-setup-and-project-selection.md` |
| 构建 / 运行 / 启动验证 | `references/build-run-and-launch-verification.md` |
| 选择 shell / 导航 / 多窗口 | `references/shell-navigation-and-windowing.md` |
| 控件 / 响应式布局 | `references/controls-layout-and-adaptive-ui.md` |
| Mica / 主题 / 字体 / 图标 | `references/styling-theming-materials-and-icons.md` |
| 无障碍 / 键盘 / 本地化 | `references/accessibility-input-and-localization.md` |
| 性能 / UI 线程诊断 | `references/performance-diagnostics-and-responsiveness.md` |
| CommunityToolkit 取舍 | `references/community-toolkit-controls-and-helpers.md` |
| 生命周期 / 通知 / 部署 | `references/windows-app-sdk-lifecycle-notifications-and-deployment.md` |

参考文件位于 `.agents/skills/winui-app/references/`。

## 自动识别 WinUI 项目

处理桌面开发或代码修改请求时，即使未明说「WinUI」，也按以下客观信号自动判定，命中即加载 `winui-app` skill：

- `.csproj` 含 `<UseWinUI>true</UseWinUI>`，或引用 `Microsoft.WindowsAppSDK` / `Microsoft.Windows.SDK.BuildTools`
- `.csproj` 的 `TargetFramework` 形如 `net8.0-windows10.0.xxxxx`
- 源码 `using Microsoft.UI.Xaml;`
- `App.xaml` + `MainWindow.xaml` 结构，或 `Package.appxmanifest`，或 unpackaged `WindowsPackageType=None`

区分：WPF 是 `UseWPF` / `System.Windows` / `PresentationFramework`；WinForms 是 `UseWindowsForms` / `System.Windows.Forms`——这两种不加载 winui-app。

## 关键规则

- 环境就绪、打包选择、启动验证三者分开检查，通过其一不等于其余通过。
- C# 为主路径；浅色 / 深色模式默认都支持，单主题需用户显式要求。
- 优先内置 WinUI 控件与系统资源，CommunityToolkit 仅在内置不满足时引入。
- 启动验证以「真实顶层窗口 + 响应 + 预期标题」为准，进程拉起不算。
- 不臆测环境是否就绪，用 config.yaml 或手动核验确认。

## 微软 WinUI Skill

除本入口对应的 `winui-app` skill（openai/skills）外，微软 WinAppCli 还提供以下 WinUI 专项 Skill，可按需选用：

| 场景 | Skill | 用途 |
| --- | --- | --- |
| WinUI 3 开发 | [winui-dev-workflow](https://github.com/microsoft/WinAppCli/blob/main/plugins/winui/agent-plugin/skills/winui-dev-workflow/SKILL.md) | 新建项目、构建、启动、排查 XAML 或启动错误 |
| WinUI 3 原生 UI 设计 | [winui-design](https://github.com/microsoft/WinAppCli/blob/main/plugins/winui/agent-plugin/skills/winui-design/SKILL.md) | 原生控件、布局、导航、主题、无障碍 |
| Windows 桌面 UI 回归 | [winui-ui-testing](https://github.com/microsoft/WinAppCli/blob/main/plugins/winui/agent-plugin/skills/winui-ui-testing/SKILL.md) | WinApp CLI + UI Automation 验证控件、键盘、对话框 |
| WinUI 3 打包和签名 | [winui-packaging](https://github.com/microsoft/WinAppCli/blob/main/plugins/winui/agent-plugin/skills/winui-packaging/SKILL.md) | MSIX、签名、发布准备 |
