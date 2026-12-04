# Web 工程

## 工程识别与验证

根据页面、浏览器入口或 Web 构建配置确认本次涉及的 Web 模块。桌面应用中实际参与 Web 渲染的界面也适用。

验证阶段使用项目已有且适用的浏览器、构建或回归检查。

## 按场景选用的专家和 Skill

| 调用阶段 | 可选专家或 Skill | 适用场景和职责 |
| --- | --- | --- |
| 界面设计 | [像素君 Sam（`ui-designer`）](../../../.agents/experts/ui-designer/agents/ui-designer.md)、[`impeccable`](../../../.agents/experts/ui-designer/skills/impeccable/SKILL.md) | 新建或改版页面，或需要专门处理响应式布局、阅读层级、导航、空状态和可访问性时，在实现前确定设计方案。 |
| 技术方案与实现 | [吴八哥 Will（`senior-developer`）](../../../.agents/experts/senior-developer/agents/senior-developer.md) | 新建 Web 模块、涉及多页面流程或较复杂交互时，负责模块拆分、实现和构建验证。 |
| 动效与媒体实现 | [`frontend-dev`](../../../.agents/experts/senior-developer/skills/frontend-dev/SKILL.md) | 页面需要复杂动效或生成式媒体时，用于实现动效或生成所需素材。 |
| 接口设计与前后端联调 | [`fullstack-dev`](../../../.agents/experts/senior-developer/skills/fullstack-dev/SKILL.md) | 同时涉及 API、鉴权或服务端集成时，用于接口设计和联调。按本次实际影响加载适用的[后端规则](../backend/README.md)。 |
| 浏览器验证 | [`browser-use`](../../../.agents/experts/senior-developer/skills/browser-use/SKILL.md) | 运行依赖可用且需要自动执行浏览器操作、截图或复现界面问题时，在验证阶段调用。 |

在任务草案中写明计划选用的专家或 Skill、调用阶段和用途。按[工程模式登记规则](../../00-core.md#工程模式)登记计划项和实际调用情况。

## 提交前必用的 Skill

当用户输入「已完成，请提交」，且当前待提交改动涉及前端时，提交前必须调用 `frontend-code-review`。核对待提交范围后审查实际候选差异，确认审查和验证证据均对应当前候选版本。执行顺序及提交条件见 [前端审查触发规则](frontend-review.md)。
