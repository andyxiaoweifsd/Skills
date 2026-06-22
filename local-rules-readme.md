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
│   ├── 40-rn-engineering.md
│   ├── 41-rn-performance.md
│   ├── 42-rn-state-effects.md
│   └── 43-rn-api-dataflow.md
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

工程执行任务需要判断改动追溯、React Native / APP、性能、状态副作用、接口数据流、Web 技术栈或 fallback 时，再读取：

- `core/05-rule-router.md`

未触发专项判断时，不读取该文件。

### 输出改动 / review / diff

准备输出代码改动说明、diff、patch、替换片段、PR review 或提交前审阅时，再读取：

- `core/20-diff-traceability.md`
- `templates/diff-template.md`

### React Native / APP

仅当任务明确属于 React Native、iOS、Android、小程序、APP 客户端或移动端能力建设时，再读取：

- `core/40-rn-engineering.md`
- `templates/rn-analysis-template.md`

### 性能问题

仅当任务明确涉及性能、耗时、卡顿、内存、流量、耗电、包体、渲染或启动优化时，再读取：

- `core/41-rn-performance.md`
- `templates/rn-risk-checklist.md`

### 状态 / 副作用

仅当任务涉及状态管理、Hook、副作用、生命周期、订阅、监听、定时器或资源释放时，再读取：

- `core/42-rn-state-effects.md`

### 数据流 / API

仅当任务涉及接口、分页、刷新、缓存、数据同步、表单提交或请求状态时，再读取：

- `core/43-rn-api-dataflow.md`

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
- Web / 后端 / 脚本项目不自动加载 RN 专项规则
- fallback 默认禁用
- 未读取目标文件不得臆测实现
