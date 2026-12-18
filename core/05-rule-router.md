# 专项规则路由

本文件只在工程执行任务已经成立，且需要判断专项规则时读取。非工程任务、只读分析任务、普通问答不读取本文件。

## 总原则

- 只读取命中触发条件的规则文件
- 禁止因为进入工程任务就默认读取全部专项规则
- fallback 默认禁用，只有用户明确授权时才允许读取

## 按本次影响的模块选择规则

1. 从用户明确的目标、受影响路径和最近的项目说明或构建配置确认模块及目标平台。仓库名称、文件后缀、框架名称或执行主机仅作为线索。
2. 各模块沿用通用任务流程，只加载下表命中的默认入口。入口内的专项规则按需读取。
3. 首次判断、切换模块或影响范围变化后，按下表读取命中的入口正文，第 4 步登记工程与入口，第 5 步登记实际命中项。仅读取本表不算完成专项加载。关键入口不可读时停止受影响的实现，不自动启用 fallback。
4. 混合仓库按受影响模块和目标分别加载。共享代码按实际引用或构建范围判断，仅修改服务端时只加载后端入口。桌面改动涉及内嵌 Web 时，同时加载相应的桌面端入口和 Web 入口。

| 模块 | 识别信号（项目清单文件与构建配置） | 默认入口 |
| --- | --- | --- |
| React Native / APP | `package.json` 依赖含 `react-native` 或 `expo`；或同时存在 `android/`、`ios/` 与 `app.json` | [移动端入口](technologies/react-native/README.md) |
| Web | `package.json` 依赖含 `next`、`nuxt`、`vite`、`react-dom`、`vue`、`svelte` 之一，且未命中 React Native | [Web 入口](technologies/web/README.md) |
| macOS 桌面端 | `Package.swift`；`*.xcodeproj` / `*.xcworkspace` 的 target 为 macOS；`package.json` 含 `electron` 且 `electron-builder` 配置含 mac 目标 | [macOS 入口](technologies/macos/README.md) |
| Windows 桌面端 | `*.csproj` 含 `UseWinUI`、`UseWPF` 或 `UseWindowsForms`；`*.sln`；`package.json` 含 `electron` 且有 Windows 打包配置；`go.mod` 含 `fyne` / `gtk`；`requirements.txt` / `pyproject.toml` 含 `PyQt` / `PySide` | [Windows 入口](technologies/windows/README.md) |
| 后端 | `pom.xml`、`build.gradle`、`go.mod`、`requirements.txt`、`pyproject.toml`、`Cargo.toml` 且含服务端框架（Spring、Gin、FastAPI、Express、Axum 等） | [后端入口](technologies/backend/README.md) |
| CLI | `package.json` 含 `bin`；`pyproject.toml` 含 `[project.scripts]`；`Cargo.toml` 含 `[[bin]]` | [CLI 入口](technologies/cli/README.md) |
| 脚本与自动化 | 本次改动主体为 `scripts/`、`Makefile`、`*.ps1`、`*.sh`、`*.bat` | [脚本入口](technologies/scripts/README.md) |
| 规则与文档仓库 | 根目录无项目清单文件；排除 `.agents/` 等 vendored 资源后，主体为 `docs/`、`core/`、`templates/` 下的 Markdown，`scripts/` 仅含运维脚本 | [核心工程规则](00-core.md)（无技术栈专项） |

例如规则仓库仅修改 Markdown 时按核心规则执行。直接修改脚本参数、写入或回滚行为时，还须读取脚本入口。仅改动某个端的文案不因仓库包含其他端而全量加载。

识别约定：

- 只按上表的清单文件与构建配置判定，不以仓库名、文件后缀、执行主机或框架名称作为唯一依据。
- 命中多个信号时以本次受影响路径确定主模块；仅修改服务端时只取后端入口，桌面端内嵌 Web 改动同时取 Web 入口。
- 识别结果写入 `[工程模式]` 的「识别工程 / 工程入口」，Skill 与专家使用情况在同一块登记，判定规则见 [核心工程规则](00-core.md#工程模式)。
- 未命中时按通用流程执行，在 `[工程模式]` 标记「未识别」，并先向用户确认工程类型。

未命中表中模块时，按通用流程和项目现有规则执行。库、框架、SDK、API、CLI 或云服务的当前用法按会话中的 Context7 要求查阅。

## 改动追溯

触发条件：

- 准备输出代码改动说明
- 准备输出 diff、patch、替换片段
- 准备执行 PR review、提交前审阅或代码审阅

读取：

- [改动追溯规则](20-diff-traceability.md)
- [改动说明模板](../templates/diff-template.md)

## fallback

默认禁止启用 fallback。只有同时满足以下条件才允许读取 fallback：

1. 当前项目规则不可用或不足以继续
2. 用户明确授权启用 fallback
3. fallback 文件可读取

读取：

- [fallback 使用规则](30-fallback-policy.md)
- [通用兜底工程规则](../fallback/GLOBAL_FALLBACK_ENGINEERING_RULE.md)
