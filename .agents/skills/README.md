# 能力索引

用[读取工具](../../scripts/read_rules.py)取 `skills`，按需补 `shared`、`experts`。`ability 名称…` 对命中入口去重，可逐项传 `--seen 指纹`。

按[主入口](../../Codex自定义指令.md)选最少够用的能力。链接相对本文件。业务证据查目标项目。仅改普通文案且不涉及提交或专项风险时，直接核对差异和显示，无需额外 Skill 或专家。交付检查照常。职责重叠优先共享版本，未命中时先查本地技能和专家的名称、描述及可用性，勿重复安装或让用户选工具。

## 工程与评审

| 需求信号 | 选用入口 | 关键判断 |
| --- | --- | --- |
| 新 L0、工程请求或单独润色 | [提示词优化](../../skills/prompt-optimization/SKILL.md) | 新请求先预览。仅提交或推送直接检查，采纳方案直接展示九步。独立改写只交正文。 |
| 行为未明确、比较方案、评审需求 | [产品需求](../../skills/product-pm/SKILL.md) | 提炼本版验收条件，只提出会影响取舍的问题。 |
| 默认值、状态、异常、并发或缓存 | [业务逻辑](../../skills/business-logic-review/SKILL.md) | 沿实现找反例。涉及写入竞争或多份状态时单列数据一致性。 |
| API、事件、跨端消息或联调差异 | [接口契约](../../skills/api-contract-review/SKILL.md) | 对照双方及版本，说明缺失一端的限制。 |
| 设计验收、边界和回归场景 | [测试用例设计](../../skills/test-case-design/SKILL.md) | 明确输入和断言，区分设计与执行。 |
| 报错、偶发故障、历史问题复发 | [缺陷诊断与修复](../../skills/defect-diagnosis-and-fix/SKILL.md) | 关联历史、复现与根因。只问原因时仅分析。 |
| 准备改写、恢复或回滚 | [变更备份与回滚](../../skills/change-backup-and-rollback/SKILL.md) | 按范围保护写入，恢复须有对应授权。 |
| 权限、资金、不受信任的输入、外部依赖变更或敏感数据 | [安全审查](../../skills/security-review/SKILL.md) | 核对信任边界与阻断问题。只读时仅做风险分析，交付时才查候选。 |
| 专项验证、复验、提交或推送 | [测试验证](../../skills/test-verification/SKILL.md) | 按[提交与推送检查](../../core/00-core.md#提交与推送检查)核对范围、目标、必测项与同版本证据。 |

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
| [Frontend Dev](frontend-dev/SKILL.md) | 整页实现、复杂动效、交互图形或营销页面 | 复用项目规范和素材，按需查制作参考。 |
| [Browser Use](browser-use/SKILL.md) | 需要实际浏览器操作、复现、截图或数据提取 | 先确认宿主允许和运行条件，只读源码分析无需启动。 |

## 专家及包内能力

复杂方案、跨专业分歧或独立复核能显著降低风险时，再按需选择专家。存在角色说明文件仅证明有职责参考。能否实际委派取决于会话授权、工具和运行环境。只读时不因专家自身的开发、打包或出图流程扩大权限。

| 专家 | 适用任务 | 该角色可用的包内入口 |
| --- | --- | --- |
| [UI 设计](../experts/ui-designer/agents/ui-designer.md) | 交互、状态反馈、原型与界面差异 | 按职责复用上表共享能力 |
| [高级开发](../experts/senior-developer/agents/senior-developer.md) | 调用链、架构取舍、跨端契约与数据一致性 | [全栈开发](../experts/senior-developer/skills/fullstack-dev/SKILL.md) |
| [Windows 桌面开发](../experts/windows-desktop-dev/agents/windows-desktop-dev.md) | Windows 平台集成、部署与安装兼容性 | WinUI 3 按需使用上表共享入口，其他框架按实际技术栈判断。 |

## 协作与复核

1. 主模型统一验收编号、版本及最新决定。同任务、阶段、版本、验收点、输入与职责相同只调用一次，重叠部分引用已核结果。不同方向、独立复核、用例设计与实际验证分别保留。只读入口不算调用。
2. 每项指定负责人，独立复核注明假设。仅提供必要路径、证据、权限边界及输出要求。无权或无法委派时主模型在授权内核查，注明未完成的独立复核。专家按分工返回范围、发现、证据、影响、建议和缺口，缺资料报主模型，不自行扩展、询问用户或改写同一文件。
3. 按验收点合并发现，回查文件、调用方或测试，区分事实与推断。冲突先核对版本、环境、对象和预期，再找最小反例。按[需求版本](../../Codex自定义指令.md#核对本次需求版本)裁决，不能投票。仍有关键分歧时集中确认，其他项继续。
4. 最终按验收点列采纳、排除依据和缺口。方向与人员分记，不合写“专家通过”。输入变化或缺证时重查受影响项。

## 评审能力选择示例

- “新增 Web 页面并通过 App 回传半径”涉及设计、业务边界与桥接契约。先查已有实现，再设计跨端用例。只改一个标点时检查受影响的显示即可。
- “接口偶尔重复扣款”先关联历史，沿请求和重试查契约与写入一致性，核对资金风险。只问原因时不触发写入、真实扣款或发布。
- “看看模块依赖”可只读诊断，未要求图解文件时不生成产物。“能否提交”仅评估，“请提交”才进入提交检查。

## 调用与维护

入口和产物路径分别以规则仓库与目标项目为准。外部依赖不可用时报告影响，未经授权不启用 fallback。新增或更新共享包时维护[来源与版本](sources.lock.json)，保留许可，运行 `python3 -B scripts/check_skills.py` 检查入口、引用和资源。核实变更后用 `--refresh <包名>` 更新对应内容指纹，再运行检查。只更新本次变更的包。
