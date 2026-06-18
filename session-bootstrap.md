本次会话使用本地规则系统，不要修改我的个人 AGENTS.md，也不要把任何规则写入个人级配置。

规则优先级固定为：

1. 全局执行层（本会话中提供）
2. Repo Root 下的 AGENTS.md
3. 本地规则目录按需加载的规则文件
4. fallback 规则

本地规则目录：
/Users/zhangxiaowei/GitHub/Skills/

执行要求：
- 先遵循全局执行层
- 再读取 Repo Root 下的 AGENTS.md
- 先读取 `core/00-core.md` 与 `core/10-task-flow.md`，再按需加载其他本地规则（禁止全量加载）
- 未完成需求理解、系统分析、任务流程草案、任务流程落盘确认、用户确认前，禁止编码
- 当前线程首次进入工程执行时，必须输出任务流程落盘选项；若当前线程已有既有落盘载体，则必须继续维护该载体；若本次属于新需求、跨周新增工作、任务重开或历史补录，必须新增任务记录单元并同步维护 `docs/ai-task-time-index/YYYY/YYYY-MM.md`
- 未读取目标文件前，禁止输出 diff / patch
- 若 AGENTS.md 不存在，默认进入分析模式，只有在明确授权时才允许启用 fallback
