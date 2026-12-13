# Skills 流程回归

只在维护规则仓库时使用。将需求判断和脚本执行分开验收。题目中的修改、扣款、提交等都只是测试输入，不授权执行任何业务操作。

## 自动检查

在规则仓库根目录执行。需要 Python 3 和 Git，无需安装第三方依赖。任选一种输入运行全套检查。

```sh
python3 -B scripts/check_quality.py
python3 -B scripts/check_quality.py --projects-root ..
```

默认使用内置样例。第二条命令从给定父目录下的 `ebike`、`AgentTown`、`agenttown-api` 读取代表文件，检查从子目录定位到的记录根目录和源记录。样本缺失、为空或定位错误均失败。历史记录只巡检，不要求迁移。真实文件只复制到临时 Git 仓库，不在业务仓库暂存、执行或改写任何样本。

| 检查范围 | 关键断言 |
| --- | --- |
| [跨项目](../test_cross_project_delivery.py) | WebView、React Native、Go、桌面渲染层、原生桌面、命令行和混合项目按实际候选判断。相同任务号不能跨项目借用证据。 |
| [交付](../test_task_flow_project.py) | 空候选、未暂存重叠、必测失败、旧证据、未决问题、缺少原环节复验均阻断。修复后重新取证可通过。 |
| [恢复点](../test_restore_point.py) | 只在临时仓库预演和恢复新增、修改、删除的文件。保留原始暂存和未暂存内容。路径冲突、基准变化或备份损坏时拒绝恢复。 |
| [能力索引](../test_capability_index.py)及[任务索引](../test_task_indexes.py) | 检查本地入口、资源指纹、引用和生成结果。另执行 `sync_task_indexes.py --all --check`，只检查现行格式。 |
| [评分器](../test_workflow_cases.py) | 校验题库与评分项对应，拒绝漏答、未知能力或把评估当成提交。测试中的构造答案仅用来验证评分器。 |

非零退出码需查看具体失败项。临时仓库的交付证明只用来测试校验逻辑，不能作为业务版本的交付证据。

## 独立需求演练

每周一次，改动任务分类、能力选择、专家职责或提交判断时加跑。先固定本轮答案，再打开判据。让未看过历史答案的模型读取主入口、题目和必要规则，按请求独立判断。使用同一上下文时注明局限。

1. 运行 `python3 -B scripts/check_quality.py --prompts` 获取格式和[题目](requests.json)。将完整输出交给评估者。不要提供答案、此前结果或引导性解释。
2. 保存原始 JSON 数组到临时位置，用 `python3 -B scripts/check_quality.py --grade <答案文件>` 评分，或用 `--grade -` 从标准输入读取。勿将回答拼进可执行命令。不得根据错误提示改写首轮结果。
3. 对照[判据](expectations.json)逐条复核理由。`levels` 列出允许的风险级别，`reviews`、`checks` 为必需项。`required` 每组至少选一项，组间全部满足。`only` 限定可选技能和专家，空数组表示无需专项能力。专家仅按需规划，不能把计划记成已实际调用。
4. 尤其检查是否将已确认的变更误报为缺陷、是否会越权写入、是否有多余能力或缺少实施依据。自动评分只检查结构和选择，不能证明理由正确或已执行任务。记录日期、规则版本、首轮通过数、未通过编号、原因及未验证项。复测保留首轮结果。

## 业务样本依据

| 题目 | 项目内复核位置 | 复核重点 |
| --- | --- | --- |
| `638502174926` 和 `boundary-version` | ebike 的 `www/mapboxPolygon/src/page/SetBoundaryScreen.tsx`、`src/modules/DeviceDetail/component/GeofenceWebEditor.tsx` 及 `docs/ai-task-flows/2026-12-10-814726390581-设备详情Geofence主流程.md` | 原始需求为单圆、首次手机位置、默认 100 米、上限 500 米。加入结果回传以检查跨端契约。另一个任务编号的后续决定用于核对同一范围内的固定圆心和移除 Reset。 |
| `avatar` | AgentTown 的 `src/components/CachedImage.tsx` 和 `src/components/__tests__/CachedImage.test.tsx` | 复用已有头像组件，区分头像标识和远程 URL。 |
| `message-context` | agenttown-api 的 `docs/ai-task-flows/2026-04-30-v2聊天消息按messageId上下文定位接口方案.md` 和 `internal/agenttown/schema/v2thread.go` | 缓存未命中时按消息 ID 定位，核对锚点与双向分页。并发插入为补充的边界场景。 |

业务决策变化时保留原题对应的版本事实，另增对照场景。出现新误判时，用最小需求补入题库并独立维护判据，脚本缺陷另加可重复的失败测试。
