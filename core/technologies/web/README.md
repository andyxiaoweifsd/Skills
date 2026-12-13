# Web 工程

## 工程识别与验证

根据页面、浏览器入口或 Web 构建配置确认本次涉及的 Web 模块。桌面应用中实际参与 Web 渲染的界面也适用。

验证阶段使用项目已有且适用的浏览器、构建或回归检查。

## 按场景选用的专家和 Skill

| 调用阶段 | 可选专家或 Skill | 适用场景和职责 |
| --- | --- | --- |
| 设计参考与规范 | [像素君 Sam（`ui-designer`）](../../../.agents/experts/ui-designer/agents/ui-designer.md)、[UI UX Pro Max](../../../.agents/skills/ui-ux-pro-max/SKILL.md) | 新建或改版页面、选择配色字体或建立设计系统时，先复用项目规范，再检索适用的设计参考。 |
| 界面设计与打磨 | [Impeccable](../../../.agents/skills/impeccable/SKILL.md) | 需要专门处理响应式布局、阅读层级、导航、空状态、可访问性或细节评审时选用；局部打磨保留现有设计身份和功能。 |
| 架构与流程图解 | [Archify](../../../.agents/skills/archify/SKILL.md) | 当前请求需要架构、流程、调用链或一页式讲解时选用；不作为所有 Web 任务的默认步骤。 |
| 技术方案与实现 | [吴八哥 Will（`senior-developer`）](../../../.agents/experts/senior-developer/agents/senior-developer.md) | 新建 Web 模块、涉及多页面流程或较复杂交互时，负责模块拆分、实现和构建验证。 |
| 动效与媒体实现 | [`frontend-dev`](../../../.agents/experts/senior-developer/skills/frontend-dev/SKILL.md) | 页面需要复杂动效或生成式媒体时，用于实现动效或生成所需素材。 |
| 接口设计与前后端联调 | [`fullstack-dev`](../../../.agents/experts/senior-developer/skills/fullstack-dev/SKILL.md) | 同时涉及 API、鉴权或服务端集成时，用于接口设计和联调。按本次实际影响加载适用的[后端规则](../backend/README.md)。 |
| 浏览器验证 | [`browser-use`](../../../.agents/experts/senior-developer/skills/browser-use/SKILL.md) | 运行依赖可用且需要自动执行浏览器操作、截图或复现界面问题时，在验证阶段调用。 |

在任务草案中写明计划选用的专家或 Skill、调用阶段和用途。按[工程模式登记规则](../../00-core.md#工程模式)登记计划项和实际调用情况。

## 提交前必用的 Skill

用户要求提交且待提交改动涉及前端时，按[前端审查触发规则](frontend-review.md)调用 `frontend-code-review`，核对实际候选及同版本证据。
