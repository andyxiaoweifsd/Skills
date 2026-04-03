# 兜底规则策略

## 适用范围

当 Repo Root 下的 AGENTS.md 不存在、不可读取或无法确认时。

---

## 启用条件（必须全部满足）

1. AGENTS.md 不存在或不可读取
2. 用户明确允许继续执行
3. fallback 文件可读取

---

## 默认行为

- 不自动启用 fallback
- 优先等待用户授权
- 在未授权前，保持阻断分析模式

---

## fallback 启用后的要求

必须输出：

[兜底规则安全声明]
- 当前未检测到可用的项目专属 AGENTS.md，或无法完成读取
- 当前执行基于 GLOBAL_FALLBACK_ENGINEERING_RULE.md
- 此模式仅提供通用工程约束，不代表已掌握完整项目规范
- 当前所有实现建议均视为低于项目专属规则可信度的临时方案
- 若后续获得 AGENTS.md，必须以 AGENTS.md 为准重新校正实现方案

---

## 禁止行为

- AGENTS 存在时使用 fallback
- 未授权使用 fallback
- 混用 AGENTS 与 fallback
- 将 fallback 描述为项目专属规则
