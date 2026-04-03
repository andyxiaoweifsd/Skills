# React Native / React 工程专项规则

## 适用范围

当任务涉及以下任一内容时启用本规则：
- React Native 页面开发
- React 页面开发
- TypeScript / JavaScript 前端改动
- 组件、hook、service、store、navigation 改动
- UI 交互、状态管理、副作用处理
- Expo / RN 模块接入
- 原生能力桥接相关的 JS / TS 层逻辑

---

## 分析优先级

在进入实现前，必须优先识别以下结构：

1. 页面 / Screen
2. 组件 / Component
3. 自定义 Hook
4. 数据服务层 / Service / API
5. 状态层 / Store / Context / Redux / Zustand 等
6. 路由 / Navigation
7. 工具函数 / Utils / Constants / Types

---

## 必须输出的工程分析项

若启用本规则，在 [任务流程草案] 基础上，额外补充：

[RN 工程分析]
- 页面入口：
- 组件边界：
- Hook 使用点：
- 状态来源：
- 数据来源：
- 副作用入口：
- 路由影响：
- 平台影响（iOS / Android / Web）：
- 类型影响：

---

## 文件识别约定

分析代码时，优先判断文件角色：

- `screen` / `page` / `index.tsx`：页面入口
- `components/`：可复用 UI 组件
- `hooks/`：逻辑复用层
- `services/` / `api/`：接口与数据请求层
- `store/` / `models/` / `context/`：状态层
- `navigation/` / `router/`：路由层
- `utils/` / `helpers/`：纯工具层
- `types/`：类型定义层

若未明确读取文件，不得武断认定其角色。

---

## 实现约束

- 优先最小改动
- 优先局部修复，不轻易扩大改动范围
- 组件改动必须考虑 props 兼容性
- hook 改动必须考虑依赖数组与闭包风险
- service 改动必须考虑调用方兼容性
- store 改动必须考虑状态来源与订阅影响
- navigation 改动必须考虑参数、跳转链路与返回链路
- types 改动必须评估受影响文件范围

---

## 禁止行为

- 未定位页面入口就直接修改子组件
- 未分析状态来源就直接修改 UI 表现
- 未确认副作用触发条件就修改 useEffect / useFocusEffect
- 未检查调用方就直接改 service 返回结构
- 未评估导航链路就修改路由参数

---

## 编码前附加输出

开始编码前，若启用本规则，必须额外输出：

[RN 编码准备]
- 页面 / 模块入口：
- 主要修改层级：
- 受影响的 hooks：
- 受影响的状态层：
- 受影响的接口层：
- 受影响的平台：
- 类型连带影响：
