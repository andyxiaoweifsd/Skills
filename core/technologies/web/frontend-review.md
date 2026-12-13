# 前端审查触发规则（frontend-code-review）

按实际模块判断，覆盖独立 Web、React Native、WebView 内的网页及 Electron 等桌面渲染层。混合项目只审查涉及前端的改动及其直接契约。

## 触发条件

按[提交请求触发协议](../../00-core.md#提交请求触发协议)识别提交意图。用户要求提交且命中前端改动时，必须使用 `frontend-code-review`。单独要求审查时按指定范围只读评审，保留实际发现和未验证项。

## 执行顺序

1. 建立当前待提交改动范围索引
2. 核对暂存内容属于本次交付，读取候选版本并判断是否涉及前端
3. 涉及前端时，调用现有 `frontend-code-review` 审查候选差异，保留原始输出格式；纯后端等明确非前端改动记录不适用的范围依据
4. 汇总审查、适用测试、缺陷复验证据和待验证项
5. 提交前重新读取候选，证据均对应当前版本且必过项已通过时，才允许进入提交阶段

## 前端改动识别口径

- 前端页面、组件、Hook、状态管理、样式、路由、前端构建配置、客户端资源
- 明确位于 `frontend/`、`web/`、`client/`、`src/components/`、`src/pages/`、`src/views/`、`src/screens/`、`src/routes/`、`src/hooks/`、`src/styles/` 等前端路径的改动
- `.tsx`、`.jsx`、`.vue`、`.svelte`、`.css`、`.scss`、`.less` 默认按前端改动处理
- `.ts`、`.js` 仅在位于前端路径、参与前端入口/构建，或任务上下文明确为前端时按前端改动处理
- 桌面项目中实际参与 Web 渲染的改动按前端处理
- 后端 API、数据库、CLI、脚本、CI、文档、原生 iOS/Android release 配置及原生 macOS/Windows UI 等非前端改动按项目现有审查规则执行
- 若无法判断改动是否影响前端，必须说明不确定点；只要存在合理前端影响风险，应按前端改动执行 `frontend-code-review`

## Skills 要求

- 前端改动必须使用指定的 `frontend-code-review`。先按[共享专项技能索引](../../../.agents/skills/README.md)在规则仓库查找该名称，命中即直接调用。共享目录没有时，再核对业务项目及当前环境中已安装的同名技能。
- 核对所选版本支持目标平台，按目标项目约定审查。缺少可用版本时，按[来源记录](../../../.agents/skills/sources.lock.json)和[能力引入规则](../../15-dependency-discovery.md)恢复已适配的共享包并验证引用。上游原版的路径和适用范围与本地适配版有差异。
- 若安装失败、Skills 不可用或 review 无法完成，必须停止提交并说明阻塞原因
- 禁止使用未指定 Skills 的普通 review 代替本规则
- 禁止前端改动先提交再 review

## 交付细节

候选版本、交付证据、恢复点、安全审查等交付层面的完整规则见 [改动追溯规则](../../20-diff-traceability.md#提交前-frontend-code-review-条件触发规则)。
