# 改动追溯规则

## 适用范围

当准备输出：
- 代码审阅
- PR review
- diff 审阅
- 代码改动说明
- diff
- patch
- 替换片段
- 逐文件修改计划

---

## 所有改动必须包含

[改动依据]
- 规则来源：
  - AGENTS.md
  或
  - GLOBAL_FALLBACK_ENGINEERING_RULE.md
- 规则模式：
  - 主规则模式
  - 兜底规则模式
- 可信度：
  - 高 / 中 / 低
- 修改理由：
- 影响范围：
- 风险：
- 缓解措施：

---

## 输出约束

- 不允许无来源改动
- 在未读取目标文件前，不得输出具体 diff / patch
- 若处于兜底规则模式，必须明确标记为“通用规则实现”
- 若处于阻断分析模式，禁止输出任何改动

---

## 提交前 frontend-code-review 条件触发规则

当用户输入 `已完成，请提交` 时，必须先判断当前待提交改动是否涉及前端；只有涉及前端时，提交前 review 才使用 `frontend-code-review` Skills。

执行顺序：

1. 建立当前待提交改动范围索引
2. 判断每个改动文件是否属于前端改动
3. 若存在前端改动，调用 `frontend-code-review` Skills 审阅当前前端相关改动
4. 输出 review 结论、阻塞问题、测试缺口和未检查范围
5. 仅当 review 无阻塞问题时，才允许进入提交阶段
6. 若不存在前端改动，说明跳过 `frontend-code-review` 的文件范围依据，再进入提交阶段

前端改动识别口径：
- 前端页面、组件、Hook、状态管理、样式、路由、前端构建配置、客户端资源
- 明确位于 `frontend/`、`web/`、`client/`、`src/components/`、`src/pages/`、`src/views/`、`src/screens/`、`src/routes/`、`src/hooks/`、`src/styles/` 等前端路径的改动
- `.tsx`、`.jsx`、`.vue`、`.svelte`、`.css`、`.scss`、`.less` 默认按前端改动处理
- `.ts`、`.js` 仅在位于前端路径、参与前端入口/构建，或任务上下文明确为前端时按前端改动处理
- 后端 API、数据库、脚本、CI、文档、原生 iOS/Android release 配置等非前端改动默认不触发 `frontend-code-review`
- 若无法判断改动是否影响前端，必须说明不确定点；只要存在合理前端影响风险，应按前端改动执行 `frontend-code-review`

Skills 要求：
- 若存在前端改动且本地未安装 `frontend-code-review` Skills，先执行 `npx skills add https://github.com/langgenius/dify --skill frontend-code-review`
- 若安装失败、Skills 不可用或 review 无法完成，必须停止提交并说明阻塞原因
- 禁止使用未指定 Skills 的普通 review 代替本规则
- 禁止前端改动先提交再 review

---

## 改动范围说明

输出改动前，优先说明：
- 将修改哪些文件
- 每个文件修改目的
- 是否涉及跨模块影响
- 是否需要额外上下文

---

## 风险说明要求

每个改动块都应说明：
- 行为影响
- 兼容性风险
- 可回滚性
- 测试重点
