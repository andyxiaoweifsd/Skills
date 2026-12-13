# 能力索引

从[主入口](../../Codex自定义指令.md)按目标、已有实现和风险选最少够用的能力。所有链接相对本文件，业务代码与任务记录从目标项目查。先匹配下表，仅读取命中项。重叠时优先复用共享版本，专家包内同名项按归属选一个。没有命中时按需查规则仓库的 `skills/*/SKILL.md`、`.agents/skills/*/SKILL.md`、`.agents/experts/*/{agents/*.md,skills/*/SKILL.md}` 中的名称和描述，再核对项目与当前环境。无需复制、重复安装或让用户选工具。

## 工程与评审

| 需求信号 | 选用入口 | 关键判断 |
| --- | --- | --- |
| 行为未明确、比较方案、评审需求 | [产品需求](../../skills/product-pm/SKILL.md) | 提炼本版验收条件，只提出会影响取舍的问题。 |
| 默认值、状态、异常、并发或缓存 | [业务逻辑](../../skills/business-logic-review/SKILL.md) | 沿实现找反例。涉及写入竞争或多份状态时单列数据一致性。 |
| API、事件、跨端消息或联调差异 | [接口契约](../../skills/api-contract-review/SKILL.md) | 对照双方及版本，说明缺失一端的限制。 |
| 设计验收、边界和回归场景 | [测试用例设计](../../skills/test-case-design/SKILL.md) | 明确输入和断言，区分设计与执行。 |
| 报错、偶发故障、历史问题复发 | [缺陷诊断与修复](../../skills/defect-diagnosis-and-fix/SKILL.md) | 关联历史、复现与根因。只问原因时仅分析。 |
| 准备改写、恢复或回滚 | [变更备份与回滚](../../skills/change-backup-and-rollback/SKILL.md) | 按范围保护写入，恢复须有对应授权。 |
| 权限、资金、不受信任的输入、外部依赖变更或敏感数据 | [安全审查](../../skills/security-review/SKILL.md) | 核对信任边界与阻断问题。只读时仅做风险分析，交付时才查候选。 |
| 验证实现、复验或明确要求提交 | [测试验证](../../skills/test-verification/SKILL.md) | 按候选执行必测项。提交另按[交付规则](../../core/20-diff-traceability.md#候选版本与交付证据)核对范围与适用审查。 |

## 共享专项技能

| 技能 | 何时选用 | 职责边界 |
| --- | --- | --- |
| [UI UX Pro Max](ui-ux-pro-max/SKILL.md) | 为新页面、改版或设计系统选择配色、字体、风格和交互规范；需要具体平台设计参考时 | 提供本地可检索的设计参考。已有品牌、组件和平台规范优先；局部问题只检索相关领域。 |
| [Impeccable](impeccable/SKILL.md) | Web 界面需要设计、评审、排版、动效、响应式或细节打磨时 | 沿用现有中文适配版。已有界面先保留其品牌与功能；按具体问题读取参考文件。原生 UI 实现和性能交给对应平台技能。 |
| [Archify](archify/SKILL.md) | 审查项目结构、分析模块耦合，或需要架构图、流程图、时序图、交互式诊断报告或一页讲解时 | 只问问题或改进建议时，只读源码并在对话中回复。需要图或报告文件时才生成对应产物。用户要求落实修改时进入工程流程。 |
| [Vercel React Native Skills](vercel-react-native-skills/SKILL.md) | 实现 React Native 或 Expo 页面、列表、动画或原生模块时 | 提供组件实现与平台用法参考。 |
| [React Native Best Practices](react-native-best-practices/SKILL.md) | 诊断 React Native 掉帧、启动慢、包体膨胀、内存泄漏或频繁重渲染时 | 按具体性能问题选择测量方法，优化后复测。 |
| [WinUI App](winui-app/SKILL.md) | 创建、配置或改进 C#、WinUI 3 与 Windows App SDK 桌面应用时 | 提供 WinUI 环境检查、XAML、控件及桌面交互指导。 |
| [WorkBuddy Skill Finder](workbuddy-skill-finder/SKILL.md) | 用户指定查找 WorkBuddy 专家，或现有技能无法完成所需的专门工作流时 | 按需查找并核对候选能力的兼容性，按用户所求交付候选或继续完成任务。 |
| [Frontend Code Review](frontend-code-review/SKILL.md) | 需要前端代码审查，或用户明确提交且[命中前端改动](../../core/technologies/web/frontend-review.md)时 | 依据目标项目规范审查 Web、React Native、WebView 和桌面渲染层。提供分级发现与证据缺口。见[版本和本地适配](sources.lock.json)。 |

## 专家及包内能力

复杂方案、跨专业分歧或独立复核能显著降低风险时，再按需选择专家。存在角色说明文件仅证明有职责参考。能否实际委派取决于会话授权、工具和运行环境。只读时不因专家自身的开发、打包或出图流程扩大权限。

| 专家 | 适用任务 | 该角色可用的包内入口 |
| --- | --- | --- |
| [UI 设计](../experts/ui-designer/agents/ui-designer.md) | 交互、状态反馈、原型与界面差异 | [前端实现](../experts/ui-designer/skills/frontend-dev/SKILL.md)、[浏览器操作](../experts/ui-designer/skills/browser-use/SKILL.md) |
| [高级开发](../experts/senior-developer/agents/senior-developer.md) | 调用链、架构取舍、跨端契约与数据一致性 | [全栈开发](../experts/senior-developer/skills/fullstack-dev/SKILL.md)、[前端实现](../experts/senior-developer/skills/frontend-dev/SKILL.md)、[浏览器操作](../experts/senior-developer/skills/browser-use/SKILL.md) |
| [Windows 桌面开发](../experts/windows-desktop-dev/agents/windows-desktop-dev.md) | Windows 平台集成、部署与安装兼容性 | WinUI 3 按需使用上表共享入口，其他框架按实际技术栈判断。 |

## 协作与复核

1. 主模型统一验收编号、本次版本与后续决策。按方向划分互不重复的问题，每项指定一个负责人，独立交叉检查时说明要验证的假设。仅传递必要的目标项目路径、证据、允许操作、禁止项和输出要求。无委派权限或能力时，由主模型在原授权内完成可做的检查，标明未完成的独立复核。
2. 受邀专家只处理分配的范围，按“验收点和范围 / 发现或已排除的问题 / 证据位置 / 影响程度 / 建议 / 未验证项”返回。缺少资料先向主模型反馈，不各自询问用户、改写同一文件或自行扩展任务。
3. 主模型按验收点合并重复发现，回查关键文件、实际调用方或测试输出，区分事实与推断。冲突先核对版本、环境、对象和预期，再查最小反例。历史决定与本次要求按[需求版本](../../Codex自定义指令.md#核对本次需求版本)裁决，不按人数投票。仍影响实现或验收的分歧集中向用户确认，标明受阻范围，其余继续。
4. 实施后按最终改动与验收点复核，列出采纳、排除依据与未覆盖场景。评审方向和人员分别登记，不能把多个方向合成一句“专家通过”。候选变化时重新核对相关结论。

## 评审能力选择示例

- “新增 Web 页面并通过 App 回传半径”涉及设计、业务边界与桥接契约。先查已有实现，再设计跨端用例。只改一个标点时检查受影响的显示即可。
- “接口偶尔重复扣款”先关联历史，沿请求和重试查契约与写入一致性，核对资金风险。只问原因时不触发写入、真实扣款或发布。
- “看看模块依赖”可只读诊断，未要求图解文件时不生成产物。“能否提交”仅评估，“请提交”才进入提交检查。

## 调用与维护

- 新页面可先用 UI UX Pro Max 确定设计参考，再在需要实现或评审时用 Impeccable；只打磨一个组件时直接选对应技能，不默认同时加载两个。
- 绘图、写作和只读分析按各自任务处理。调用技能本身不等于进入工程执行；实际涉及代码、配置或执行路径变化时，仍按仓库规则判断。
- 专家和项目入口使用相对链接引用共享技能。命令中的技能路径解析到共享包，产物写入用户指定项目或输出位置，避免写入已安装的技能目录。
- 依赖或工具不可用时说明限制；fallback 仍须用户明确授权。技能不扩大当前请求范围或改变已有工程确认、验证要求。
- UI UX Pro Max、Impeccable、Archify 的来源、版本和本地适配记录见 [sources.lock.json](sources.lock.json)。更新时核对上游差异，保留许可证并重新验证；专家侧只维护引用和职责。
