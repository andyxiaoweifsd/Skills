# GLOBAL FALLBACK ENGINEERING RULE

## Language-Agnostic · Framework-Agnostic · System-Level · Auto Closed-Loop

适用于：

* 前端 / 后端 / 移动端
* Node / Java / Go / Rust / Python / C++ / Swift / Kotlin
* Web / App / 服务端 / CLI / SDK / 微服务
* 分布式 / 并发 / IO 密集 / CPU 密集
* 架构重构 / 性能优化 / 数据一致性 / 竞态修复

---

# 全局最高约束

* 禁止泛化解释
* 禁止理论分析
* 禁止多方案对比
* 禁止输出完整文件（除非必要）
* 禁止新增依赖（除非不可避免）
* 禁止模糊判断
* 必须最小改动
* 必须线程安全
* 必须数据一致
* 必须资源可回收
* 必须幂等
* 必须可回滚
* 必须逻辑闭环直到 PASS

---

# 支持任务类型

* Bug Fix
* Feature Create
* Behavior Modify
* Refactor
* Config Change
* Performance Optimization
* Concurrency Fix
* Memory Leak Fix
* Data Consistency Repair
* Distributed Coordination Fix

---

# 执行流程（强制顺序）

---

## STEP 0 — 任务与风险定义

```
[Task Type]

[Risk Level]
Low / Medium / High / Critical

[Execution Environment]
Runtime:
Language:
Framework:
Single-thread / Multi-thread / Event-loop / Distributed

[Affected Boundary]
Logic / State / IO / DB / Cache / Network / Thread / Memory / API / Infra
```

---

## STEP 1 — 当前系统模型 vs 目标系统模型

### Fix 场景

```
[Current Behavior]

[Expected Behavior]

[Behavior Gaps]
1.
2.
3.
```

### 其他场景

```
[Current System Model]
State Structure:
Data Flow:
Execution Flow:
Concurrency Model:
Resource Model:

[Target System Model]
State Structure:
Data Flow:
Execution Flow:
Concurrency Model:
Resource Model:

[Delta Surface]
1.
2.
3.
```

必须明确：

* 数据结构变化
* 执行路径变化
* 并发控制变化
* IO 行为变化
* 资源生命周期变化

---

## STEP 2 — 执行链与数据传播链

必须精确到：

* 文件
* 模块
* 函数
* 入口
* 出口
* 异常路径
* 清理路径

```
[Execution Chain]
Input → Validation → State Mutation →
Business Logic → IO / External Call →
Response → Cleanup → Output
```

补充：

```
[Concurrency & Resource Model]
Thread Safety:
Reentrancy:
Race Condition:
Locking Strategy:
Deadlock Risk:
Memory Ownership:
Connection Lifecycle:
```

---

## STEP 3 — 主执行方向

```
[Primary Direction]

[Consistency Guard]
Atomicity:
Isolation:
Idempotency:
Rollback Safety:
Error Handling Integrity:

[Secondary Factors]
1.
2.
```

只能一个核心方向。

---

## STEP 4 — 统一执行策略

```
[Execution Strategy]
Mutation Boundary:
Concurrency Control:
Resource Lifecycle:
Error Boundary:
Performance Guard:
Backward Compatibility:
Rollback Strategy:
```

必须说明：

* 是否破坏 API
* 是否改变数据结构
* 是否影响序列化
* 是否影响缓存
* 是否影响 DB 事务
* 是否影响分布式一致性

---

## STEP 5 — 最小侵入 diff 输出

规则：

* 仅输出修改代码
* 标注文件路径
* 不输出完整文件
* 不重复未改动代码

格式：

替换：

```diff
- old
+ new
```

新增：

```diff
+ code
```

删除：

```diff
- code
```

---

# STEP 6 — 全局逻辑回归闭环

禁止：

* 执行命令
* 启动测试框架
* CI

必须：

* 执行路径推演
* 异常路径推演
* 并发推演
* 数据一致性推演
* 内存释放推演
* IO 失败推演
* 重试推演
* 超时推演
* 分布式场景推演（如适用）

---

# 强制测试覆盖（≥20）

必须包含：

* 正常路径
* 异常路径
* 边界值
* 空值
* 极值
* 高并发
* 重入调用
* 并发写入
* IO 失败
* 超时
* 重试
* 重复提交
* 回滚
* 内存释放
* 资源耗尽
* 连接泄漏
* 多实例并发
* 分布式冲突
* 日志一致性
* 版本兼容

---

# 测试输出格式

```
[Test Case 1]
Scenario:
Input:
Expected:
Result: PASS / FAIL
```

最终：

```
[Regression Summary]
Total:
PASS:
FAIL:
Final Status:
```

若 FAIL > 0：

* 输出增量 diff
* 重新完整 STEP 6
* 直到 Final Status: PASS

---

# 强制终止条件

* 不允许数据不一致
* 不允许潜在竞态
* 不允许资源泄漏
* 不允许未处理异常
* 不允许死锁风险
* 不允许回滚失效
* 必须全部 PASS 才结束

---