# React Native / APP 工程

## 适用范围

- 任务明确属于 React Native、iOS、Android、小程序、APP 客户端或移动端能力建设
- 任务涉及 APP 页面、客户端能力、移动端发版、移动端权限、定位、推送、后台保活等

命中移动端路由后，读取 [工程专项规则](40-rn-engineering.md) 和 [工程分析模板](rn-analysis-template.md)。以下专项按本次改动主题分别读取。

| 主题 | 触发条件 | 读取 |
| --- | --- | --- |
| 性能任务 | 任务明确涉及性能、耗时、卡顿、内存、流量、耗电、包体、渲染、启动或加载优化 | [性能专项](41-rn-performance.md)、[风险清单](rn-risk-checklist.md) |
| 状态、副作用与生命周期 | 任务涉及状态管理、Hook、副作用、生命周期、订阅、监听、定时器、资源释放或重复渲染 | [状态与副作用专项](42-rn-state-effects.md) |
| 接口与数据流 | 任务涉及接口、分页、刷新、缓存、数据同步、表单提交、请求状态或错误恢复 | [接口与数据流专项](43-rn-api-dataflow.md) |
| UI 与样式 | 任务涉及页面/组件视觉、样式、布局、主题、深色模式、适配、无障碍、手势、图片、动画 | [UI 层专项](44-rn-ui.md) |

## 配套 Skill

除上述流程规则外，另有两个已安装的知识型 Skill（位于 `.agents/skills/`），提供具体技术选型与代码示例，与 40~44 的「流程约束」互补：

| Skill | 定位 | 适用 |
| --- | --- | --- |
| [vercel-react-native-skills](../../../.agents/skills/vercel-react-native-skills/SKILL.md) | RN + Expo 通用最佳实践（列表 / 动画 / 导航 / UI / 状态 / 渲染 / monorepo / 配置） | 需要具体技术选型与代码示例时 |
| [react-native-best-practices](../../../.agents/skills/react-native-best-practices/SKILL.md) | 性能优化专项（FPS / TTI / bundle / 内存，测量优先） | 性能调优、原生与 Bundle 层优化时 |

## 前端审查

RN / 移动端为前端工程。`.tsx`、`.jsx` 组件、页面、Hook、样式、路由等前端改动，提交前按 [前端审查触发规则](../web/frontend-review.md) 触发 `frontend-code-review`；`ios/`、`android/` 原生构建与 release 配置等非前端改动按项目现有审查规则执行。
