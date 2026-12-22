---
name: impeccable
description: "设计、评审和打磨 Web 界面，处理排版、布局、配色、响应式、动效、无障碍和 UX 文案。用于新建或优化页面与组件；纯业务逻辑、后端和原生性能优化使用对应专项技能。"
license: Apache-2.0
metadata:
  version: "2.0.0"
  source: "https://github.com/pbakaus/impeccable"
  distribution: "existing-workbuddy-adaptation"

---

# Impeccable — 高品质前端设计工具集

基于 [Impeccable](https://impeccable.style) 的现有中文适配版，提供 Web 界面设计与评审方法。共享目录只维护这一份，来源与适配记录见 [sources.lock.json](../sources.lock.json)。

## 本地调用范围

按当前请求选择下方参考文件，不默认加载整套资料。既有界面打磨应保留已确认品牌、组件、文案和功能；只有明确改版时才选择新的视觉方向。先复用项目设计规范，缺少设计参考时再按需使用 UI UX Pro Max。

当前请求与项目工程规则决定可修改范围；工具不可用时报告限制，fallback 仍须用户明确授权。技能安装目录只存放维护资源，产物和项目上下文写入当前目标项目。

---

## 设计上下文（开始前必读）

设计技能在没有项目上下文时会产生泛化输出。**开始任何设计工作前，必须确认设计上下文。**

**必需上下文**：
- **Target audience**：谁使用这个产品？在什么情境下？
- **Use cases**：他们要完成什么任务？
- **Brand personality/tone**：界面应该给人什么感觉？

优先读取用户说明、项目文档、现有设计上下文和组件，区分已确认事实与推测。不要把代码中的既有实现当成目标用户或品牌意图的确认依据；只询问会影响本次设计且仍缺失的信息。

**收集顺序**：
1. 如果当前指令中已有 **Design Context** 部分，直接使用
2. 读取项目根目录的 `.impeccable.md` 文件
3. 缺少影响本次设计的上下文时，读取 [teach-impeccable.md](references/teach-impeccable.md)；已有信息足够时直接使用，不重复初始化。

---

## 核心美学原则

### 设计方向

新建或明确改版时选择符合受众和品牌的美学方向；已有页面的局部优化沿用既定方向。设计应有意图，而不是为追求不同而改变。

**编码前的草图对照。** 新页面或明确改版且布局尚未确定时，在会话草案中用简单线框摆出真实内容、首要信息和主要操作。说明用户第一眼需要看到什么、下一步要做什么；有实质不同的布局时，用同一个任务比较。若换成另一种产品仍能原样套用，检查哪些布局选择缺少需求依据并调整。已有明确原型时直接列还原重点，局部修改只核对受影响处。进入验证时，用可取得的实际界面对照选定布局或原型，并单独操作验证关键交互。

- **Purpose**：解决什么问题？谁在使用？
- **Tone**：选一个极端：极简、混沌极大化、复古未来、有机自然、奢华精致、玩具般俏皮、杂志编辑风、野兽派、装饰艺术、柔和粉彩、工业实用风……
- **Constraints**：技术要求（框架、性能、可访问性）
- **Differentiation**：让人记住的一个点是什么？

实现的代码必须是：生产级且可用 · 视觉惊艳且令人难忘 · 具有清晰美学观点的统一风格 · 每个细节都经过精心打磨。

### The AI Slop Test

> 如果你把这个界面展示给某人并说"这是 AI 做的"，他们会立刻相信吗？如果是，那就是问题所在。
> 独特的界面应该让人问"这是怎么做出来的？"，而不是"哪个 AI 做的？"

### DO / DON'T 速查

| 维度 | ✅ DO | ❌ DON'T | 深入阅读 |
|------|-------|---------|---------|
| **字体** | 独特展示字体 + 精致正文字体；模块化比例；clamp() 流体尺寸 | Inter/Roboto/Arial/Open Sans；等宽当"技术感"；标题上方大图标+圆角 | [typography.md](references/typography.md) |
| **色彩** | oklch/color-mix/light-dark；中性色调偏向品牌色 | 纯黑 #000 / 纯白 #fff；AI 配色（青+深色、紫蓝渐变、霓虹点缀）；默认深色+发光 | [color-and-contrast.md](references/color-and-contrast.md) |
| **空间** | 变化间距创造节奏；clamp() 流式间距 | 万物皆卡片 / 卡片套卡片；英雄指标模板；居中一切 | [spatial-design.md](references/spatial-design.md) |
| **动效** | 状态变化动效；指数缓动 (ease-out-quart/expo) | 动画化布局属性；回弹/弹性缓动 | [motion-design.md](references/motion-design.md) |
| **交互** | 渐进式披露；有教育意义的空状态 | 重复信息；所有按钮都设为主要 | [interaction-design.md](references/interaction-design.md) |
| **响应** | 容器查询 @container | 移动端隐藏关键功能 | [responsive-design.md](references/responsive-design.md) |
| **文案** | 每个词都有存在价值 | 重复用户已能看到的信息 | [ux-writing.md](references/ux-writing.md) |
| **细节** | 有意图的装饰强化品牌 | 毛玻璃滥用；圆角+通用阴影；无意义火花线 | — |

### 实现原则

- 实现复杂度匹配美学愿景
- 做出意想不到的创意选择，绝不趋同
- 同一产品保持一致的品牌与组件语言；仅在需求支持时探索不同方向
- AI 有能力做出非凡的创意工作——不要保留

---

## 场景化能力导航

当你识别到用户需求属于以下场景时，**读取对应的参考文件**获取详细工作流程和指令。

### 🎨 视觉风格调整

| 场景 | 何时使用 | 参考文件 |
|------|---------|---------|
| 增强视觉冲击力 | 设计看起来平淡、安全、缺乏个性 | [bolder.md](references/bolder.md) |
| 降低视觉攻击性 | 设计过于大胆、刺眼、令人不安 | [quieter.md](references/quieter.md) |
| 策略性添加色彩 | 界面单调、灰暗、缺乏色彩表达 | [colorize.md](references/colorize.md) |
| 非凡视觉效果 | 需要 shader、scroll-driven、60fps 等炫酷实现 | [overdrive.md](references/overdrive.md) |

### 📐 布局与排版

| 场景 | 何时使用 | 参考文件 |
|------|---------|---------|
| 修复布局和间距 | 布局不对、间距不一致、视觉层次弱 | [arrange.md](references/arrange.md) |
| 改进字体排版 | 字体选择不当、层次不清、大小失调 | [typeset.md](references/typeset.md) |
| 响应式适配 | 需要跨设备、跨屏幕尺寸适配 | [adapt.md](references/adapt.md) |

### ✨ 动效与体验

| 场景 | 何时使用 | 参考文件 |
|------|---------|---------|
| 添加动效和微交互 | 界面需要动画、过渡、悬浮效果 | [animate.md](references/animate.md) |
| 添加愉悦感和个性 | 界面功能正确但缺乏灵魂和记忆点 | [delight.md](references/delight.md) |
| 新用户引导设计 | 需要设计引导流程、空状态、首次体验 | [onboard.md](references/onboard.md) |

### 🔍 质量保障

| 场景 | 何时使用 | 参考文件 |
|------|---------|---------|
| 全面技术审查 | 需要 a11y/性能/响应式/反模式检查 | [audit.md](references/audit.md) |
| UX 设计评审 | 需要视觉层次/信息架构/认知负载评估 | [critique.md](references/critique.md) |
| 最终上线打磨 | 发布前对齐、间距、一致性最终检查 | [polish.md](references/polish.md) |
| 生产环境加固 | 错误处理、i18n、溢出、边缘情况 | [harden.md](references/harden.md) |
| 前端性能优化 | 加载慢、渲染卡顿、包体积过大 | [optimize.md](references/optimize.md) |

### 🏗 设计系统化

| 场景 | 何时使用 | 参考文件 |
|------|---------|---------|
| 提取设计系统 | 需要提取组件、token、可复用模式 | [extract.md](references/extract.md) |
| 规范化到设计系统 | 界面偏离设计系统标准需要纠正 | [normalize.md](references/normalize.md) |
| 精简到本质 | 界面过于复杂需要简化和去噪 | [distill.md](references/distill.md) |
| 改进 UX 文案 | 文案不清晰、错误信息不友好 | [clarify.md](references/clarify.md) |

### 🔧 项目设置

| 场景 | 何时使用 | 参考文件 |
|------|---------|---------|
| 初始化设计上下文 | 项目首次使用 impeccable，需收集设计上下文 | [teach-impeccable.md](references/teach-impeccable.md) |

---

### 设计领域深入参考

当需要某个设计领域的深入理论和实践指导时，读取以下参考文件：

| 领域 | 参考文件 |
|------|---------|
| 排版系统 | [typography.md](references/typography.md) |
| 颜色与对比度 | [color-and-contrast.md](references/color-and-contrast.md) |
| 空间设计 | [spatial-design.md](references/spatial-design.md) |
| 动效设计 | [motion-design.md](references/motion-design.md) |
| 交互设计 | [interaction-design.md](references/interaction-design.md) |
| 响应式设计 | [responsive-design.md](references/responsive-design.md) |
| UX 文案 | [ux-writing.md](references/ux-writing.md) |
| 启发式评分 | [heuristics-scoring.md](references/heuristics-scoring.md) |
| 用户画像 | [personas.md](references/personas.md) |
| 认知负载 | [cognitive-load.md](references/cognitive-load.md) |

---

## 来源

- [Impeccable 项目](https://github.com/pbakaus/impeccable) by Paul Bakaus
- [Impeccable 官网](https://impeccable.style)
- 基于 Anthropic 的 [frontend-design](https://github.com/anthropics/skills/tree/main/skills/frontend-design) 技能
- License: Apache 2.0
