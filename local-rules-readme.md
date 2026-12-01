# 本地规则系统说明

本规则系统用于在不修改个人 `AGENTS.md` 的前提下，为工程执行任务提供可按需加载的规则。

## 目录结构

```text
/Users/zhangxiaowei/GitHub/Skills/
├── Codex自定义指令.md
├── core/
│   ├── 00-core.md
│   ├── 05-rule-router.md
│   ├── 10-task-flow.md
│   ├── 20-diff-traceability.md
│   ├── 30-fallback-policy.md
│   └── technologies/
│       ├── react-native/
│       │   ├── README.md
│       │   ├── 40-rn-engineering.md
│       │   ├── 41-rn-performance.md
│       │   ├── 42-rn-state-effects.md
│       │   └── 43-rn-api-dataflow.md
│       ├── web/README.md
│       ├── macos/README.md
│       ├── windows/README.md
│       ├── backend/README.md
│       ├── cli/README.md
│       └── scripts/README.md
├── templates/
│   ├── task-flow-template.md
│   ├── diff-template.md
│   ├── rn-analysis-template.md
│   └── rn-risk-checklist.md
└── fallback/
    └── GLOBAL_FALLBACK_ENGINEERING_RULE.md
```

## 加载规则

### 主入口

优先读取：

- `Codex自定义指令.md`

主入口只负责任务分类和按需加载，不代表要继续读取所有规则。

### 非工程任务

普通问答、娱乐文件夹问题、翻译、改写、总结用户已提供文本等，不加载工程流程规则。

### 只读分析任务

只读取必要目标文件，不修改文件，不要求落盘。用户后续要求修改时，再进入工程执行流程。

### 工程执行任务

只有需要修改代码、配置、脚本、规则文件、执行路径，或需要提交 / 发布 / 回滚时，才读取：

- `core/00-core.md`
- `core/10-task-flow.md`
- `templates/task-flow-template.md`

### 专项规则路由

工程执行任务需要按项目模块或目标平台选择专项规则，或判断改动追溯与 fallback 时，再读取：

- `core/05-rule-router.md`

未触发专项判断时，不读取该文件。

七类技术目录统一以 `README.md` 为默认入口，映射见 [专项规则路由](core/05-rule-router.md#按本次影响的模块选择规则)。混合仓库按本次实际影响的模块和目标平台分别加载入口。

### 输出改动 / review / diff

准备输出代码改动说明、diff、patch、替换片段、PR review 或提交前审阅时，再读取：

- `core/20-diff-traceability.md`
- `templates/diff-template.md`

### React Native / APP

命中移动端路由时，从 [移动端入口](core/technologies/react-native/README.md) 按主题读取同目录的四份专项规则正文和对应模板。

### fallback

默认禁止自动启用 fallback。只有同时满足以下条件才读取：

1. 项目规则不可用或不足以继续
2. 用户明确授权
3. fallback 文件可读取

文件：

- `core/30-fallback-policy.md`
- `fallback/GLOBAL_FALLBACK_ENGINEERING_RULE.md`

## 执行原则

- 先分类，再加载
- 最小必要上下文
- 非工程任务不落盘
- RN 专项规则按本次受影响的移动端模块与任务主题加载
- fallback 默认禁用
- 未读取目标文件不得臆测实现
