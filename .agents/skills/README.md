# 能力索引

用[读取工具](../../scripts/read_rules.py)取 `skills`，按需补 `shared`、`experts`。`ability 名称…` 对命中入口去重，可逐项传 `--seen 指纹`。

按[主入口](../../Codex自定义指令.md)先定授权，再逐项匹配实际行为。业务事实从目标项目核对。相同输入沿用选择依据，范围或风险变化重判。Skill 和专家分别判断。

## 工程与评审

**必选**按实际职责取并集，**条件选用**须有触发依据，**可选**默认省略。职责重叠优先共享专项，未命中查本地说明和可用性。普通文案只核对差异和显示，交付及安全要求照常。

| 级别与条件 | 入口 | 执行边界 |
| --- | --- | --- |
| 必选 · 新 L0、工程请求、单独润色 | [提示词优化](../../skills/prompt-optimization/SKILL.md) | 新请求预览。采纳方案直接九步，单纯 Git 直接检查，润色只交正文。 |
| 必选 · 默认值、边界、状态、缓存、异常 | [业务逻辑](../../skills/business-logic-review/SKILL.md) | 沿实现核对反例，竞争或多份状态另查数据一致性。 |
| 必选 · 接口、事件、跨端协议变化 | [接口契约](../../skills/api-contract-review/SKILL.md) | 对照两端、单位、错误、版本，注明缺失端。 |
| 必选 · 权限、资金、敏感数据、不可信输入、依赖变更 | [安全审查](../../skills/security-review/SKILL.md) | 按 ID 取私有对象也查访问范围。只读仅评估风险。 |
| 必选 · 专项验证、复验、交付及可行性评估 | [测试验证](../../skills/test-verification/SKILL.md) | 评估仅读证据。实际交付按[提交与推送检查](../../core/00-core.md#提交与推送检查)执行。 |
| 必选 · 写入保护或恢复 | [变更备份与回滚](../../skills/change-backup-and-rollback/SKILL.md) | 改前建恢复点，恢复另核授权。 |
| 条件选用 · 需设计用例，或行为变更有分支、异常、并发风险 | [测试用例设计](../../skills/test-case-design/SKILL.md) | 设计与实测分开。只读分析不预选实施和交付能力。 |
| 条件选用 · 报错、偶发、复发或需复现 | [缺陷诊断与修复](../../skills/defect-diagnosis-and-fix/SKILL.md) | 关联历史。已有性能专项且无独立故障时仅用专项。 |
| 条件选用 · 目标不明、方案取舍或需求评审 | [产品需求](../../skills/product-pm/SKILL.md) | 只追问影响验收的取舍。 |

复杂架构、跨端协议变化、全新页面、L4 或有独立产出时补读 `experts`。行为变更规划验证。前端审查按评审请求或提交范围触发。新 Web 页优先 Impeccable，独立设计系统再选 UI UX Pro Max。只读架构诊断优先 Archify。交付不授权修复或发布。

## 共享专项技能

| 技能 | 何时选用 | 职责边界 |
| --- | --- | --- |
| [UI UX Pro Max](ui-ux-pro-max/SKILL.md) | 页面配色、字体、交互规范或平台设计参考 | 按需检索，优先已有品牌、组件和平台规范。 |
| [Impeccable](impeccable/SKILL.md) | Web 设计、评审、排版、动效和响应式 | 保留品牌与功能，按需读参考。原生交由平台专项。 |
| [Archify](archify/SKILL.md) | 架构、耦合、流程和时序图解或诊断报告 | 咨询只读并在对话中答复。指定产物才生成文件，修改走工程流程。 |
| [Vercel React Native Skills](vercel-react-native-skills/SKILL.md) | 实现 React Native 或 Expo 页面、列表、动画或原生模块时 | 提供组件实现与平台用法参考。 |
| [React Native Best Practices](react-native-best-practices/SKILL.md) | RN 掉帧、启动、包体、内存、重渲染 | 按问题测量，优化后复测。 |
| [WinUI App](winui-app/SKILL.md) | 创建、配置或改进 C#、WinUI 3 与 Windows App SDK 桌面应用时 | 提供 WinUI 环境检查、XAML、控件及桌面交互指导。 |
| [WorkBuddy Skill Finder](workbuddy-skill-finder/SKILL.md) | 指定查找或缺少专项能力 | 查兼容性，按需列候选或继续执行。 |
| [Frontend Code Review](frontend-code-review/SKILL.md) | 审查前端或提交[前端改动](../../core/technologies/web/frontend-review.md) | 按项目规范核对 Web、RN、WebView 和桌面渲染层。分级列问题和缺口。见[版本](sources.lock.json)。 |
| [Frontend Dev](frontend-dev/SKILL.md) | 整页实现、复杂动效、交互图形或营销页面 | 复用项目规范和素材，按需查制作参考。 |
| [Browser Use](browser-use/SKILL.md) | 需要实际浏览器操作、复现、截图或数据提取 | 先确认宿主允许和运行条件，只读源码分析无需启动。 |

## 专家及包内能力

常规任务专家可选。单处文案、普通单模块改动和无争议的只读说明默认不选。指定角色、跨专业分歧或独立产出按职责选。

实施时按影响规划独立复核，复杂架构、改变跨端协议、支付/鉴权/开锁等 L4 控制逻辑选高级开发，全新页面选 UI 设计，Windows 系统集成选 Windows 桌面开发。多方向取并集，不因已有 Skill 或改动行数少而漏选。核实授权及可用性，仅读角色说明不算委派。只读不扩权。L4 无独立复核证据不得放行。

| 专家 | 适用任务 | 该角色可用的包内入口 |
| --- | --- | --- |
| [UI 设计](../experts/ui-designer/agents/ui-designer.md) | 交互、状态反馈、原型与界面差异 | 按职责复用上表共享能力 |
| [高级开发](../experts/senior-developer/agents/senior-developer.md) | 调用链、架构取舍、跨端契约与数据一致性 | [全栈开发](../experts/senior-developer/skills/fullstack-dev/SKILL.md) |
| [Windows 桌面开发](../experts/windows-desktop-dev/agents/windows-desktop-dev.md) | Windows 平台集成、部署与安装兼容性 | WinUI 3 按需使用上表共享入口，其他框架按实际技术栈判断。 |

## 协作与复核

1. 主模型统一版本、验收编号及最新决定。同任务、阶段、版本、验收点、输入及职责一致只调用一次。不同方向、独立复核、设计与实测分别保留。仅读入口不算调用。
2. 指定负责人，只给必要路径、证据、权限及输出要求。专家返回范围、假设、发现、依据、影响、建议和缺口，不扩权、不另问用户、不并写同一文件。不能委派时主模型按授权核查并注明未独立复核。
3. 按验收点合并发现，回查文件、调用方或测试，区分事实与推断。冲突先核对版本、环境、对象和预期，再找最小反例。按[需求版本](../../Codex自定义指令.md#核对本次需求版本)裁决，不能投票。仍有关键分歧时集中确认，其他项继续。
4. 最终按验收点列采纳、排除依据和缺口。方向与人员分记，不合写“专家通过”。输入变化或缺证时重查受影响项。

## 评审能力选择示例

- “新增 Web 页面并通过 App 回传半径”涉及设计、业务边界与桥接契约。先查已有实现，再设计跨端用例。只改一个标点时检查受影响的显示即可。
- “接口偶尔重复扣款”先关联历史，沿请求和重试查契约与写入一致性，核对资金风险。只问原因时不触发写入、真实扣款或发布。
- “看看模块依赖”可只读诊断，未要求图解文件时不生成产物。“能否提交”仅评估，“请提交”才进入提交检查。

## 调用与维护

入口和产物路径分别以规则仓库与目标项目为准。外部依赖不可用时报告影响，未经授权不启用 fallback。新增或更新共享包时维护[来源与版本](sources.lock.json)，保留许可，运行 `python3 -B scripts/check_skills.py` 检查入口、引用和资源。核实变更后用 `--refresh <包名>` 更新对应内容指纹，再运行检查。只更新本次变更的包。
