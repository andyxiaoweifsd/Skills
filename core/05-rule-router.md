# 专项规则路由

本文件只在工程执行任务已经成立，且需要判断专项规则时读取。非工程任务、只读分析任务、普通问答不读取本文件。

## 总原则

- 只读取命中触发条件的规则文件
- 禁止因为进入工程任务就默认读取全部专项规则
- fallback 默认禁用，只有用户明确授权时才允许读取

## 按本次影响的模块选择规则

1. 从用户明确的目标、受影响路径和最近的项目说明或构建配置确认模块及目标平台。仓库名称、文件后缀、框架名称或执行主机仅作为线索。
2. 各模块沿用通用任务流程，只加载下表命中的默认入口。入口内的专项规则按需读取。
3. 混合仓库按受影响模块和目标分别加载。共享代码按实际引用或构建范围判断，仅修改服务端时只加载后端入口。桌面改动涉及内嵌 Web 时，同时加载相应的桌面端入口和 Web 入口。

| 模块 | 默认入口 |
| --- | --- |
| React Native / APP | [移动端入口](technologies/react-native/README.md) |
| Web | [Web 入口](technologies/web/README.md) |
| macOS 桌面端 | [macOS 入口](technologies/macos/README.md) |
| Windows 桌面端 | [Windows 入口](technologies/windows/README.md) |
| 后端 | [后端入口](technologies/backend/README.md) |
| CLI | [CLI 入口](technologies/cli/README.md) |
| 脚本与自动化 | [脚本入口](technologies/scripts/README.md) |

未命中表中模块时，按通用流程和项目现有规则执行。库、框架、SDK、API、CLI 或云服务的当前用法按会话中的 Context7 要求查阅。

## 改动追溯

触发条件：

- 准备输出代码改动说明
- 准备输出 diff、patch、替换片段
- 准备执行 PR review、提交前审阅或代码审阅

读取：

- `/Users/zhangxiaowei/GitHub/Skills/core/20-diff-traceability.md`
- `/Users/zhangxiaowei/GitHub/Skills/templates/diff-template.md`

## fallback

默认禁止启用 fallback。只有同时满足以下条件才允许读取 fallback：

1. 当前项目规则不可用或不足以继续
2. 用户明确授权启用 fallback
3. fallback 文件可读取

读取：

- `/Users/zhangxiaowei/GitHub/Skills/core/30-fallback-policy.md`
- `/Users/zhangxiaowei/GitHub/Skills/fallback/GLOBAL_FALLBACK_ENGINEERING_RULE.md`
