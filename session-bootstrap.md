# 会话启动规则

本次会话使用 `/Users/zhangxiaowei/GitHub/Skills/Codex自定义指令.md` 作为本地规则入口。不要修改用户个人 `AGENTS.md`，也不要把本次会话规则写入个人级持久配置。

## 启动顺序

1. 先读取主入口：`/Users/zhangxiaowei/GitHub/Skills/Codex自定义指令.md`
2. 根据主入口判断任务类型
3. 非工程任务直接回答，不加载工程流程
4. 只读分析任务只读取必要目标文件
5. 工程执行任务才读取：
   - `core/00-core.md`
   - `core/10-task-flow.md`
   - `templates/task-flow-template.md`
6. 需要判断专项规则时，再读取 `core/05-rule-router.md`
7. 其他规则按触发条件最小加载

## 禁止默认行为

- 禁止默认全量加载规则文件
- 禁止非工程任务要求任务流程落盘
- 禁止默认启用 fallback
- 禁止把 React Native 专项规则套用到普通 Web 项目

## fallback

若项目规则不存在或不可读取，不能自动启用 fallback。只有用户明确授权时，才允许读取 fallback 策略和 fallback 正文。
