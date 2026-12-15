# 提交前自动 frontend-code-review 规则

- 载体创建日期：2026-06-02 19:40
- 作者：Xiaowei Zhang
- 载体状态：已完成
- 载体说明：当前文件用于维护线程连续性；时间检索以任务记录单元和 `docs/ai-task-time-index/YYYY/YYYY-MM.md` 为准。

## 任务记录单元

### REC-2026-06-02-01
- 记录类型：新需求
- 请求日期：2026-06-02
- 工作日期：2026-06-02
- 完成日期：2026-06-02
- 周标签：2026-W23
- 标题：提交前自动 frontend-code-review 规则
- 成果名称：提交前自动 frontend-code-review 规则
- 开始时间：2026-06-02
- 背景/目标：
  - 用户希望当输入 `已完成，请提交` 时，工程执行流程不直接提交，而是先通过指定 Skills review 当前改动。
  - 本次目标是把提交动作前置为质量门禁：先使用 `frontend-code-review` Skills 审阅当前改动，确认无阻塞问题后再提交。
- 本周动作：
  - 已读取 `Codex自定义指令.md`、`core/00-core.md`、`core/10-task-flow.md` 与 `templates/task-flow-template.md`，确认工程任务必须先完成需求理解、系统分析、任务流程草案、落盘确认和用户确认。
  - 已确认方案 A：输入 `已完成，请提交` 后，先 review 当前改动，确认无问题后再提交。
  - 已确认 review 来源为 `npx skills add https://github.com/langgenius/dify --skill frontend-code-review` 对应的 `frontend-code-review` Skills。
  - 已选择方式 1，将任务流程写入 `docs/ai-task-flows/` 并同步维护 `docs/ai-task-time-index/YYYY/YYYY-MM.md`。
  - 已在主入口、核心执行规则和改动追溯规则中补充提交前 review 门禁。
- 当前结果：
  - `Codex自定义指令.md` 已新增 L0 提交前 Review 门禁，要求输入 `已完成，请提交` 后先 review 再提交。
  - `core/00-core.md` 已新增提交请求触发协议，明确该请求不等同于直接提交。
  - `core/20-diff-traceability.md` 已新增提交前 `frontend-code-review` 规则，明确 Skills 安装命令、执行顺序和阻断条件。
- 价值影响：
  - 将“完成后提交”升级为“提交前先审阅”的质量门禁，降低未审查改动进入提交历史的风险。
  - 通过固定使用 `frontend-code-review` Skills，提升前端代码审阅的一致性与可追溯性。
- 风险问题：
  - 若 `frontend-code-review` Skills 未安装或不可用，后续提交动作应被阻断并提示先安装或修复该 Skills。
- 需要协助：
  - 无
- 关联文档：
  - Codex自定义指令.md
  - core/00-core.md
  - core/10-task-flow.md
  - core/20-diff-traceability.md
  - templates/task-flow-template.md
  - docs/ai-task-time-index/
- 关联图片：
  - 无
- 关联任务：
  - 无
- APP端/平台：
  - 不适用
- 技术场景：
  - 规则治理 / 代码审阅 / 提交流程
- 涉及文件：
  - Codex自定义指令.md
  - core/00-core.md
  - core/20-diff-traceability.md
  - docs/ai-task-flows/2026-06-02-提交前自动frontend-code-review规则.md
  - docs/ai-task-time-index/
- 当前逻辑分析：
  - 已确认现有规则具备工程任务前置流程、落盘机制和代码审阅按需规则加载机制。
  - 原规则中没有 `已完成，请提交` 的提交前自动 review 触发协议，容易出现用户要求提交时直接进入提交阶段。
- 实现方案：
  - 在 L0 主入口新增提交前 Review 门禁，锁定最高优先级触发规则。
  - 在核心执行规则新增提交请求触发协议，要求 `已完成，请提交` 先 review 当前待提交改动。
  - 在改动追溯规则新增提交前 `frontend-code-review` 细则，明确 Skills 安装命令、review 输出和失败阻断。
- 执行步骤：
  1. 创建本线程任务流程载体，并同步新增时间索引记录。
  2. 等待用户确认进入规则实现阶段。
  3. 读取目标规则文件，补充提交前自动 review 规则并验证。
- 风险点：
  - 若 `frontend-code-review` Skills 安装失败或不可用，提交动作会被规则阻断。
  - 当前仓库存在其他未归属本次任务的既有未提交改动，本次未回滚也未重写这些改动。
- 产出摘要：
  - 完成提交前自动 frontend-code-review 规则落地，在主入口、核心执行规则和改动追溯规则中明确 `已完成，请提交` 触发后必须先用指定 Skills 审阅当前改动且无阻塞问题后才允许提交，降低未审查变更进入提交历史的风险；下一步已闭环。

### REC-2026-06-03-01
- 记录类型：延续优化
- 请求日期：2026-06-03
- 工作日期：2026-06-03
- 完成日期：2026-06-03
- 周标签：2026-W23
- 标题：提交前 frontend-code-review 触发范围收窄
- 成果名称：提交前 frontend-code-review 触发范围收窄
- 开始时间：2026-06-03
- 背景/目标：
  - 用户确认 `frontend-code-review` 是前端审阅 Skills，不应在后端、脚本、文档、原生 release 配置等非前端改动中强制触发。
  - 本次目标是把 `已完成，请提交` 的 review 门禁从无条件前端 review 改为条件触发，避免非前端任务被错误阻断。
- 本周动作：
  - 已继续沿用本线程既有任务流程载体，未新建第二个任务流程文件。
  - 已重新读取主入口、核心规则、任务流程规则、任务流程模板、改动追溯规则和 diff 模板。
  - 已在 `Codex自定义指令.md`、`core/00-core.md`、`core/20-diff-traceability.md` 中补充前端改动识别口径。
  - 已明确非前端改动默认不触发 `frontend-code-review`，但不代表跳过项目内其他适用的 review、测试、lint 或提交前检查。
- 当前结果：
  - `已完成，请提交` 现在会先建立待提交改动范围索引，再判断是否涉及前端。
  - 前端页面、组件、Hook、状态管理、样式、路由、前端构建配置、客户端资源及明确前端路径改动会触发 `frontend-code-review`。
  - 后端 API、数据库、脚本、CI、文档、原生 iOS/Android release 配置等非前端改动默认跳过 `frontend-code-review`。
  - `.ts`、`.js` 不再无条件按前端处理，只有位于前端路径、参与前端入口/构建，或任务上下文明确为前端时才按前端改动处理。
- 价值影响：
  - 降低非前端 release、后端、脚本、文档等改动被前端 review 误拦截的概率。
  - 保留前端改动的提交前质量门禁，让 review 成本与改动类型匹配。
- 风险问题：
  - 前端识别口径仍可能在复杂 monorepo 或共享包场景中存在边界不清；规则已要求无法判断且存在合理前端影响风险时按前端改动处理。
- 需要协助：
  - 无
- 关联文档：
  - Codex自定义指令.md
  - core/00-core.md
  - core/20-diff-traceability.md
  - docs/ai-task-time-index/
- 关联图片：
  - 无
- 关联任务：
  - 无
- APP端/平台：
  - 不适用
- 技术场景：
  - 规则治理 / 代码审阅 / 提交流程
- 涉及文件：
  - Codex自定义指令.md
  - core/00-core.md
  - core/20-diff-traceability.md
  - docs/ai-task-flows/2026-06-02-提交前自动frontend-code-review规则.md
  - docs/ai-task-time-index/
- 当前逻辑分析：
  - 原提交前 review 规则无条件触发 `frontend-code-review`，会导致非前端任务也被前端 Skills 拦截。
  - `frontend-code-review` 的适用边界应收敛到前端页面、组件、Hook、样式、路由、构建和客户端资源等改动。
- 实现方案：
  - 在 L0 主入口中加入“先建索引、再判断前端、命中才 review”的提交门禁。
  - 在核心执行规则中同步条件触发协议，避免工程层误把提交请求等同于无条件前端 review。
  - 在改动追溯规则中补充前端改动识别口径和非前端跳过说明。
- 执行步骤：
  1. 修改三处规则文本，收窄 `frontend-code-review` 触发范围。
  2. 在既有任务流程文件中追加本记录单元。
  3. 同步更新时间索引并验证。
- 风险点：
  - 若项目结构命名不规范，前端识别可能需要结合任务上下文补充判断。
  - 若共享 `.ts` / `.js` 包同时影响前端和后端，应按合理前端影响风险触发前端 review。
- 产出摘要：
  - 完成提交前 frontend-code-review 触发范围收窄，将 `已完成，请提交` 调整为先识别改动范围、仅前端改动触发指定 Skills、非前端改动说明依据后跳过该前端 review，降低非前端任务被误拦截的风险；下一步已闭环。
