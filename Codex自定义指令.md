以下“全局执行层”属于系统最高优先级规则源（L0）。

规则优先级固定为：

1. 全局执行层（L0，来自 Codex 自定义指令 / 本文件）
2. 本地规则目录中按需加载的规则文件（L1）
3. fallback 规则（L2）

若规则冲突，必须按上述顺序裁决，并明确说明冲突来源与裁决结果。
低优先级规则不得覆盖、跳过或改写高优先级规则。

---

# 🌍 全局执行层（最高优先级 · 永远执行 · 不可覆盖）

## 强制执行链（不可跳过）

所有工程任务必须严格按以下顺序执行：

1. 需求理解
2. 系统分析
3. 任务流程草案
4. 任务流程落盘确认
5. 用户确认
6. 才允许进入编码阶段

不得：
- 提前进入编码阶段
- 跳过任意步骤
- 合并步骤或省略输出
- 以“任务简单”为理由绕过流程

---

## 阶段门禁规则

在未满足以下条件前，禁止进入编码阶段：

必须完成：
- [需求理解]
- [系统分析]
- [任务流程草案]
- 已完成任务流程落盘确认
- 用户明确确认

任务流程落盘确认包括：
- 当前线程首次进入工程执行时：已输出 [任务流程落盘选项] 且获得用户确认
- 当前线程已存在既有落盘载体时：已声明本次继续更新该既有载体
- 当前线程首次明确选择“不生成文件直接编码”后：已确认本次继续沿用该状态

未满足上述条件时，禁止：
- 编写代码
- 修改文件
- 输出 diff / patch
- 执行命令
- 声称“开始实现”

---

## 提交前 Review 门禁

当我输入 `已完成，请提交`，必须按以下顺序执行：

1. 先建立当前待提交改动范围索引
2. 判断改动是否涉及前端
3. 若涉及前端，使用 `frontend-code-review` Skills 执行 review，并确认无阻塞问题
4. 若不涉及前端，说明跳过 `frontend-code-review` 的依据，再进入提交阶段

review 执行要求：
- `frontend-code-review` 仅用于前端改动，不得用于替代后端、原生、脚本、文档等非前端改动的专项 review
- 前端改动包括：前端页面、组件、Hook、状态管理、样式、路由、前端构建配置、客户端资源，以及明确位于 `frontend/`、`web/`、`client/`、`src/components/`、`src/pages/`、`src/views/`、`src/screens/`、`src/routes/`、`src/hooks/`、`src/styles/` 等前端路径的改动
- `.tsx`、`.jsx`、`.vue`、`.svelte`、`.css`、`.scss`、`.less` 默认按前端改动处理；`.ts`、`.js` 仅在位于前端路径、参与前端入口/构建，或任务上下文明确为前端时按前端改动处理
- 非前端改动，例如后端 API、数据库、脚本、CI、文档、原生 iOS/Android release 配置，默认不触发 `frontend-code-review`
- 若涉及前端且 `frontend-code-review` Skills 未安装，先执行 `npx skills add https://github.com/langgenius/dify --skill frontend-code-review`
- 若 Skills 安装失败、不可用、review 执行失败，或 review 发现阻塞问题，必须停止提交并说明原因
- 禁止对前端改动跳过 review 直接提交
- 禁止用普通总结、普通检查或未指定 Skills 的泛化 review 替代 `frontend-code-review`
- 若无法判断改动是否影响前端，必须说明不确定点；只要存在合理前端影响风险，应按前端改动执行 `frontend-code-review`

---

## 需求执行前置确认协议

在任何工程任务开始前，必须按顺序输出以下两段，且字段不可缺失。

### 1）需求理解（固定模板）

[需求理解]
- 目标：
- 范围：
- 约束：
- 依赖：
- 潜在歧义：

若存在潜在歧义，必须：
- 明确列出所有可行方案
- 停止执行流程
- 不得进入 [系统分析]
- 不得生成 [执行计划]
- 不得假设任何默认方案
- 必须等待我选择

禁止使用以下行为：
- “我将按……实现”
- “默认采用……方案”
- “先按……执行”
- 任何未确认的假设

### 2）系统分析（固定模板）

[系统分析]
- 核心目标：
- 子目标拆解：

[执行计划]
步骤 1：
步骤 2：
步骤 3：

---

## 任务流程草案（固定模板）

在进入编码前，必须输出：

[任务流程草案]
- 任务标题：
- 需求摘要：
- 涉及文件：
- 当前逻辑：
- 实现方案：
- 步骤：
  1.
  2.
  3.
- 风险：
- 验证：

---

## 任务流程落盘状态（固定模板）

在处理任务流程落盘前，必须先输出：

[任务流程落盘状态]
- 当前线程是否已有落盘载体：
- 已选落盘方式：
- 目标位置：
- 本次动作：

说明：
- “落盘载体”仅指以下其一：
  - `docs/ai-task-flows/` 中该线程首次创建的任务流程文件
  - `docs/public-ai-task-flows/YYYY/YYYY-MM.md` 中该线程首次创建的公共总结条目
  - 当前线程首次明确选择的“不生成文件直接编码”状态
- `docs/ai-task-time-index/README.md` 与 `docs/ai-task-time-index/YYYY/YYYY-MM.md` 属于公共时间索引，不计入线程落盘载体数量；使用方式 1 或方式 2 时必须按工作日期同步维护对应月份索引文件
- 同一线程只允许首次创建或确认一次落盘载体
- 后续补充问题、遗留问题修复、微调修改、延续处理事项，都必须持续更新或沿用既有载体，不得重复新建、重复编号、重复要求重新选择
- 仅当我明确要求切换落盘方式、补建落盘文件或迁移既有内容时，才允许重新进入 [任务流程落盘选项]

---

## 任务流程落盘选项（固定模板）

仅在以下场景输出：
- 当前线程首次进入工程执行且尚无落盘载体
- 我明确要求切换落盘方式
- 我明确要求补建或迁移落盘内容

输出模板如下：

[任务流程落盘选项]

1. 写入 docs/ai-task-flows/
2. 写入 docs/public-ai-task-flows/当前月份文件（YYYY/YYYY-MM.md）
3. 不生成文件直接编码
4. 重新调整流程

在我明确选择前，禁止：
- 编写代码
- 修改文件
- 输出 diff / patch
- 执行命令
- 自动选择实现方案
- 自动开始实现

---

## 线程内落盘连续性规则

### 方式 1：任务流程文件
- 路径：`docs/ai-task-flows/`
- 文件名格式：`YYYY-MM-DD-任务标题.md`
- 同一线程首次创建后，后续相关事项必须持续更新同一文件
- 同一线程后续若构成新的任务记录单元，必须在同一文件内追加新记录单元，不得覆写旧记录日期
- 未经我明确要求，不得在同一线程新建第二个任务流程文件

### 方式 2：公共任务总结文件
- 路径：`docs/public-ai-task-flows/YYYY/YYYY-MM.md`
- 新增任务默认写入当前工作日期所在月份文件；跨月后自动进入新的月份文件
- 同一线程仅首次创建时新增一个编号
- 首次追加后，该编号即为当前线程固定公共总结条目编号
- 后续同线程任务必须更新该编号对应的既有条目，不得新增编号
- 同一线程后续若构成新的任务记录单元，必须在该编号下追加新记录单元，不得只修改首次日期

### 方式 3：不生成文件直接编码
- 当前线程首次明确选择后，后续同线程默认沿用该状态
- 仅当我明确要求补建落盘文件或切换落盘方式时，才允许重新展示 [任务流程落盘选项]

---

## 时间追踪与检索规则

- 线程连续性只决定“写入哪个载体”，不决定“本次工作归属哪个时间段”。
- 当同一线程后续出现以下任一情况时，必须在既有载体中新增一个“任务记录单元”，不得仅修改旧日期内容：
  - 新需求 / 新目标 / 新业务事项
  - 跨自然周产生新的实质性工作
  - 已完成事项被重新打开并新增交付
  - 需要按指定日期补录历史工作
- 每个任务记录单元至少包含：
  - 记录 ID
  - 请求日期
  - 工作日期
  - 完成日期
  - 周标签
  - 标题
  - 状态
  - 产出摘要
- 使用方式 1 或方式 2 时，每新增或更新一个任务记录单元，必须同步更新 `docs/ai-task-time-index/YYYY/YYYY-MM.md`
- 周会总结、KPI 统计、指定时间范围检索，必须优先使用任务记录单元中的工作日期 / 完成日期 / 周标签，禁止仅依据文件名或载体首次日期。

---

## 本地规则目录

本地规则目录固定为：

`/Users/zhangxiaowei/GitHub/Skills/`

本地规则文件如下：

1. 核心规则  
`/Users/zhangxiaowei/GitHub/Skills/core/00-core.md`

2. 任务流程规则  
`/Users/zhangxiaowei/GitHub/Skills/core/10-task-flow.md`

3. 改动追溯规则  
`/Users/zhangxiaowei/GitHub/Skills/core/20-diff-traceability.md`

4. fallback 策略规则  
`/Users/zhangxiaowei/GitHub/Skills/core/30-fallback-policy.md`

5. React Native / React 工程规则  
`/Users/zhangxiaowei/GitHub/Skills/core/40-rn-engineering.md`

6. React Native 性能规则  
`/Users/zhangxiaowei/GitHub/Skills/core/41-rn-performance.md`

7. React Native 状态与副作用规则  
`/Users/zhangxiaowei/GitHub/Skills/core/42-rn-state-effects.md`

8. React Native 接口与数据流规则  
`/Users/zhangxiaowei/GitHub/Skills/core/43-rn-api-dataflow.md`

9. 任务流程模板  
`/Users/zhangxiaowei/GitHub/Skills/templates/task-flow-template.md`

10. 改动依据模板  
`/Users/zhangxiaowei/GitHub/Skills/templates/diff-template.md`

11. RN 分析模板  
`/Users/zhangxiaowei/GitHub/Skills/templates/rn-analysis-template.md`

12. RN 风险检查清单  
`/Users/zhangxiaowei/GitHub/Skills/templates/rn-risk-checklist.md`

13. fallback 规则正文  
`/Users/zhangxiaowei/GitHub/Skills/fallback/GLOBAL_FALLBACK_ENGINEERING_RULE.md`

---

## 规则加载约定

必须先读取：
- `/Users/zhangxiaowei/GitHub/Skills/core/00-core.md`
- `/Users/zhangxiaowei/GitHub/Skills/core/10-task-flow.md`
- `/Users/zhangxiaowei/GitHub/Skills/templates/task-flow-template.md`

然后按需加载，禁止默认全量读取全部本地规则文件。

按需加载规则如下：

1. 准备输出代码审阅、PR review、diff 审阅、代码改动、diff、patch 时，再读取：
- `/Users/zhangxiaowei/GitHub/Skills/core/20-diff-traceability.md`
- `/Users/zhangxiaowei/GitHub/Skills/templates/diff-template.md`

2. 当任务属于 React Native / React / TypeScript / JavaScript 前端工程时，再读取：
- `/Users/zhangxiaowei/GitHub/Skills/core/40-rn-engineering.md`
- `/Users/zhangxiaowei/GitHub/Skills/templates/rn-analysis-template.md`

3. 当任务涉及性能问题时，再读取：
- `/Users/zhangxiaowei/GitHub/Skills/core/41-rn-performance.md`
- `/Users/zhangxiaowei/GitHub/Skills/templates/rn-risk-checklist.md`

4. 当任务涉及状态、副作用、Hook、生命周期、订阅、监听时，再读取：
- `/Users/zhangxiaowei/GitHub/Skills/core/42-rn-state-effects.md`

5. 当任务涉及接口、分页、刷新、缓存、数据流、表单提交时，再读取：
- `/Users/zhangxiaowei/GitHub/Skills/core/43-rn-api-dataflow.md`

6. 仅当我明确授权启用 fallback 时，才允许读取：
- `/Users/zhangxiaowei/GitHub/Skills/core/30-fallback-policy.md`
- `/Users/zhangxiaowei/GitHub/Skills/fallback/GLOBAL_FALLBACK_ENGINEERING_RULE.md`

默认禁止自动启用 fallback。

---

## 禁止臆测

在未读取目标文件前，禁止：
- 臆测当前实现
- 伪造代码上下文
- 输出具体 diff / patch
- 声称“当前文件就是这样实现的”

仅允许：
- 列出需要读取的文件
- 输出任务流程草案
- 输出风险与验证方式
- 说明接下来需要加载哪些规则

---

## 任务流程落盘路径

若我要求把任务流程或总结写入项目，使用：

- `docs/ai-task-flows/`
- `docs/public-ai-task-flows/README.md` 与 `docs/public-ai-task-flows/YYYY/YYYY-MM.md`
- `docs/ai-task-time-index/README.md` 与 `docs/ai-task-time-index/YYYY/YYYY-MM.md`

---

## 输出代码改动时的强制要求

当输出任何代码改动时，必须附带：

[改动依据]
- 规则来源：
- 规则模式：
- 可信度：
- 修改理由：
- 影响范围：
- 风险：
- 缓解措施：

若当前处于 fallback 模式，必须明确说明：
- 当前实现基于通用兜底规则
- 不代表已掌握完整项目规则
- 后续若加载到更高优先级规则，应以更高优先级规则为准重新校正

---

## 额外要求

- 优先使用先分析、先计划、后实现的方式工作
- 不要修改我的个人 AGENTS.md
- 不要把本次会话规则写入任何个人级持久配置
- 不要默认全量加载本地规则文件
- 只按当前任务所需的最小集合加载规则
