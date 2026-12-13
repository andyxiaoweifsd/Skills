# 共享专项技能

本目录位于 `Codex自定义指令.md` 所在规则仓库的 `.agents/skills/`。从任意业务项目使用时，先按用户所需的结果查下表。表中没有匹配项时，按需检查本目录实际存在的 `*/SKILL.md` 的 `name` 和 `description`，新加入但尚未列入表格的技能同样可以选用。命中后直接读取并使用共享包，仅加载本次所需的正文和参考资料。无需远程查询、复制到业务项目或再次安装。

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

## 评审能力选择示例

- **页面设计**。需要对照原型核对既有 Web 页面时，可由 [UI 设计专家](../experts/ui-designer/agents/ui-designer.md) 使用共享 [Impeccable](impeccable/SKILL.md) 检查布局、控件、交互反馈和异常状态。需要另选风格、字体或配色时，再检索 UI UX Pro Max。
- **业务逻辑**。涉及默认值、边界、状态分支或跨端协作时，可用仓库中的[产品需求评审](../../skills/product-pm/SKILL.md)提取验收条件，由[高级开发专家](../experts/senior-developer/agents/senior-developer.md)沿实际代码核对实现、数据传递与异常路径。区分用户明确的约束、既有实现的选择和需要确认的行为。

## 调用与维护

- 新页面可先用 UI UX Pro Max 确定设计参考，再在需要实现或评审时用 Impeccable；只打磨一个组件时直接选对应技能，不默认同时加载两个。
- 绘图、写作和只读分析按各自任务处理。调用技能本身不等于进入工程执行；实际涉及代码、配置或执行路径变化时，仍按仓库规则判断。
- 专家和项目入口使用相对链接引用共享技能。命令中的技能路径解析到共享包，产物写入用户指定项目或输出位置，避免写入已安装的技能目录。
- 依赖或工具不可用时说明限制；fallback 仍须用户明确授权。技能不扩大当前请求范围或改变已有工程确认、验证要求。
- UI UX Pro Max、Impeccable、Archify 的来源、版本和本地适配记录见 [sources.lock.json](sources.lock.json)。更新时核对上游差异，保留许可证并重新验证；专家侧只维护引用和职责。
