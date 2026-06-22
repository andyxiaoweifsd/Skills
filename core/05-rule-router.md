# 专项规则路由

本文件只在工程执行任务已经成立，且需要判断专项规则时读取。非工程任务、只读分析任务、普通问答不读取本文件。

## 总原则

- 只读取命中触发条件的规则文件
- 禁止因为进入工程任务就默认读取全部专项规则
- Web、后端、脚本和其他技术栈不自动加载 React Native / APP 专项规则
- fallback 默认禁用，只有用户明确授权时才允许读取

## 改动追溯

触发条件：

- 准备输出代码改动说明
- 准备输出 diff、patch、替换片段
- 准备执行 PR review、提交前审阅或代码审阅

读取：

- `/Users/zhangxiaowei/GitHub/Skills/core/20-diff-traceability.md`
- `/Users/zhangxiaowei/GitHub/Skills/templates/diff-template.md`

## React Native / APP 工程

触发条件：

- 任务明确属于 React Native、iOS、Android、小程序、APP 客户端或移动端能力建设
- 任务涉及 APP 页面、客户端能力、移动端发版、移动端权限、定位、推送、后台保活等

读取：

- `/Users/zhangxiaowei/GitHub/Skills/core/40-rn-engineering.md`
- `/Users/zhangxiaowei/GitHub/Skills/templates/rn-analysis-template.md`

## 性能任务

触发条件：

- 任务明确涉及性能、耗时、卡顿、内存、流量、耗电、包体、渲染、启动或加载优化

读取：

- `/Users/zhangxiaowei/GitHub/Skills/core/41-rn-performance.md`
- `/Users/zhangxiaowei/GitHub/Skills/templates/rn-risk-checklist.md`

## 状态、副作用与生命周期

触发条件：

- 任务涉及状态管理、Hook、副作用、生命周期、订阅、监听、定时器、资源释放或重复渲染

读取：

- `/Users/zhangxiaowei/GitHub/Skills/core/42-rn-state-effects.md`

## 接口与数据流

触发条件：

- 任务涉及接口、分页、刷新、缓存、数据同步、表单提交、请求状态或错误恢复

读取：

- `/Users/zhangxiaowei/GitHub/Skills/core/43-rn-api-dataflow.md`

## Web / 其他技术栈

触发条件：

- 当前项目是 Web、后端、脚本、CLI、桌面端、服务端或其他非 APP 技术栈

处理：

- 不读取 RN / APP 专项规则
- 优先读取当前项目自身规则、目标文件、`package.json`、配置文件、README 或脚本说明等最小上下文
- 若用户询问库、框架、SDK、API、CLI 或云服务的当前用法，按会话中的 Context7 要求获取最新官方文档

## fallback

默认禁止启用 fallback。只有同时满足以下条件才允许读取 fallback：

1. 当前项目规则不可用或不足以继续
2. 用户明确授权启用 fallback
3. fallback 文件可读取

读取：

- `/Users/zhangxiaowei/GitHub/Skills/core/30-fallback-policy.md`
- `/Users/zhangxiaowei/GitHub/Skills/fallback/GLOBAL_FALLBACK_ENGINEERING_RULE.md`
