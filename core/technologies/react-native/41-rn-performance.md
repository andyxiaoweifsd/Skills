# React Native 性能专项规则

## 适用范围

当任务涉及以下任一内容时启用本规则：
- 页面卡顿
- 列表性能问题
- 重复渲染
- 动画掉帧
- 大量 state 更新
- Hook 依赖导致频繁执行
- Map / 图表 / 长列表 / 图片 / 手势相关性能问题

---

## 性能分析优先级

必须优先检查：

1. 是否存在不必要的重新渲染
2. 是否存在重复创建对象 / 回调 / 数组
3. 是否存在 useEffect / useMemo / useCallback 使用不当
4. 是否存在列表 key / renderItem / extraData 问题
5. 是否存在高频 state 更新
6. 是否存在父组件状态导致子树整体重渲染
7. 是否存在 bridge 压力或频繁原生通信
8. 是否存在动画与渲染抢占主线程
9. 是否存在图片、地图、WebView、图表等高成本节点

---

## 必须输出的性能分析项

[性能分析]
- 渲染热点：
- 状态更新热点：
- 列表风险：
- Hook 依赖风险：
- 原生通信风险：
- UI 阻塞风险：
- 可优先优化项：
- 不建议过度优化项：

---

## 优化原则

- 优先定位问题来源，再决定优化手段
- 优先消除明显无效渲染
- 优先减少无意义 state 变更
- 优先稳定 props / callback / memo 边界
- 不为理论性能做复杂重构
- 不在缺少证据时滥用 memo / useCallback / useMemo

---

## 常见风险清单

- 依赖数组缺失导致 effect 高频触发
- 闭包引用旧值导致重复修复失败
- FlatList / SectionList 的 key 与渲染策略不当
- 内联对象 / 内联函数造成子组件频繁更新
- 巨大组件承担过多状态
- 动画逻辑与请求逻辑耦合
- 地图、图表、视频、图片等重组件与普通视图混杂刷新

---

## 禁止行为

- 在未分析前机械添加 memo
- 盲目把所有函数都包 useCallback
- 未确认瓶颈就重构整页
- 用复杂缓存逻辑替代简单问题修复

---

## 配套参考

性能深度优化参考 [react-native-best-practices](../../../.agents/skills/react-native-best-practices/SKILL.md) 的 `js-*` / `native-*` / `bundle-*` 细则（FPS 测量、TTI、bundle 体积、内存泄漏、Turbo Modules 等），遵循其「测量 → 优化 → 复测 → 验证」工作流。
