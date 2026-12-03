# 能力与类库发现规则

本文件在工程执行任务涉及「引入第三方能力」时读取：引入类库、skill、组件或服务前，先查有没有成熟方案，质检通过才引入，再按其逻辑实现。

## 适用范围

- 任务需要引入第三方类库（npm / pip 等包管理器）
- 任务需要引入 agent skill（`npx skills` 生态或 WorkBuddy 技能）
- 需要实现某功能，但不确定是否有成熟方案
- 用户问「有没有现成的库 / skill 能做 X」

## 流程

### 1. 查：先本地 → 再远程 → 去 GitHub

**第一步 · 先查本地已装**（优先复用，避免重复引入）：

- 本地 skill：`.agents/skills/` 已装的 skill
- 本地类库：项目 `node_modules`、`package.json`、`requirements.txt` 已声明的依赖

**第二步 · 再查远程**（本地没有时）：

| 能力类型 | 查询方式 |
| --- | --- |
| agent skill | `npx skills find <功能>` |
| 类库（JS / TS） | `npm search <功能>`、查官方文档与生态 |
| 类库（Python） | 查 PyPI、官方文档与生态 |
| 组件 / 服务 | 查官方生态、Awesome 列表、社区头部方案 |

**第三步 · 去 GitHub 找成熟方案**（skill / 类库都无合适方案时）：

- 搜 GitHub 开源项目、成熟实现、参考代码
- 有成熟开源方案就采用或参考，不要从零硬写（避免重复造轮子）
- 评估：star 数、维护活跃度、license、是否贴合需求

**都查不到时的默认推荐**：

1. **通用实现**：用通用能力手写，并向用户说明「未找到现成 skill / 类库 / 开源方案，已直接实现」。
2. **建议自建**：该任务会反复出现时，建议 `npx skills init <name>` 自建 skill 沉淀。

### 2. 质检：通过才引入

| 能力类型 | 质检标准 |
| --- | --- |
| agent skill | 安装量 ≥1K（<100 谨慎）、官方来源（vercel-labs / anthropics / microsoft）、GitHub stars ≥100 |
| 类库 | 周下载量、维护活跃度（最近更新时间）、star 数、license 合规、与当前技术栈兼容 |

### 3. 装：符合才装

- skill：`npx skills add <owner/repo@skill> -g -y`
- 类库：`npm install <pkg>@<version>` / `pip install <pkg>==<version>`（锁版本）

### 4. 实现：按它的逻辑走

- skill：按 SKILL.md 的流程执行
- 类库：按官方文档 + API 实现业务逻辑

## 原则

- 有成熟方案不重复造轮子
- 质检不过不引入，宁可手写或换方案
- 引入后锁版本，记录来源与版本

## 禁止行为

- 不查就手写，重复造轮子
- 只看名字或一句介绍就装，不做质检
- 引入后不锁版本
- 引入与需求不符的「大而全」库
