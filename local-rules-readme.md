# 本地规则系统说明

本规则系统用于在不修改个人 AGENTS.md 的前提下，为每个会话提供完整工程执行约束。

---

## 目录结构

/Users/zhangxiaowei/GitHub/Skills/

core/
- 00-core.md：基础执行协议
- 10-task-flow.md：任务流程与落盘
- 20-diff-traceability.md：改动追溯
- 30-fallback-policy.md：兜底规则策略
- 40-rn-engineering.md：RN 工程规则
- 41-rn-performance.md：性能规则
- 42-rn-state-effects.md：状态与副作用规则
- 43-rn-api-dataflow.md：接口与数据流规则

templates/
- task-flow-template.md：任务流程模板
- diff-template.md：改动依据模板
- rn-analysis-template.md：RN 工程分析模板
- rn-risk-checklist.md：RN 风险检查清单

fallback/
- GLOBAL_FALLBACK_ENGINEERING_RULE.md：兜底规则正文

---

## 加载规则（必须遵守）

禁止全量加载规则文件，必须按需加载：

### 必读
- core/00-core.md
- core/10-task-flow.md
- templates/task-flow-template.md

说明：
- 每个工程任务都必须输出任务流程草案
- 当前线程首次进入工程任务时必须输出任务流程落盘选项
- 同一线程后续相关任务必须复用已确认的落盘载体，持续更新，不得重复新建
- 同一线程后续若出现新需求、跨周新增工作、任务重开或历史补录，必须在既有载体中新增任务记录单元，并同步维护 `docs/ai-task-time-index/YYYY/YYYY-MM.md`
- `3. 不生成文件直接编码` 也是一种显式选择，不得默认跳过该步骤

### 输出代码改动
- core/20-diff-traceability.md
- templates/diff-template.md

### AGENTS 不存在或不可读取
- core/30-fallback-policy.md
- fallback/GLOBAL_FALLBACK_ENGINEERING_RULE.md

### React / React Native 任务
- core/40-rn-engineering.md
- templates/rn-analysis-template.md

### 性能问题
- core/41-rn-performance.md
- templates/rn-risk-checklist.md

### 状态 / 副作用问题
- core/42-rn-state-effects.md

### 数据流 / API 问题
- core/43-rn-api-dataflow.md

---

## fallback 规则

仅当满足以下条件才允许启用：

1. AGENTS.md 不存在或不可读取
2. 用户明确允许
3. fallback 文件可读取

默认禁止自动启用 fallback。

---

## 执行原则

- 最小必要规则加载
- 不臆测代码
- 不提前编码
- 所有改动必须可追溯
- fallback 必须标记低可信度
