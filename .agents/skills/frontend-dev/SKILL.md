---
name: frontend-dev
description: 实现整页 Web 体验、复杂动效、互动图形和营销内容。适合原型落地、媒体丰富的页面和可视化仪表盘。局部样式、普通表单或纯设计评审无需调用。
license: MIT
metadata:
  version: "1.1.0"
---

# 前端实现

按当前任务选择步骤。只读评审仅核查代码与交互，不创建工程或生成资源。已有项目的主入口、设计系统、依赖与构建方式优先。下列路径相对本包，交付物放在目标项目。

1. 确定页面分区和状态，复用现有组件。布局、品牌覆盖和视觉约束见[设计规则](references/design-rules.md)。需要新建目录结构、完善文案或制作生成艺术时查[制作参考](references/production.md)，其中含 HTML、React、Vue 和 Astro 示例。
2. 按交互选择动效工具，复用[动效示例](references/motion-recipes.md)，按制作参考核对强度、弹簧、清理逻辑和无障碍设置。减少动态效果时保留功能和必要反馈。
3. 优先使用已有素材。确需新增媒体时先核实授权、服务与输出位置。按需查[环境](references/env-setup.md)、[提示词](references/asset-prompt-guide.md)、[参数](references/minimax-cli-reference.md)和[排错](references/troubleshooting.md)。不因加载本包启用付费调用、上传素材或安装依赖。
4. 按交付目标完成文案与实现。生成艺术可复用[画布](templates/viewer.html)、[生成器](templates/generator_template.js)和 `canvas-fonts/`。验证移动端、加载/空白/错误状态、焦点、实际素材路径、动效清理及构建结果。

## Motion Tool Selection Matrix

| 场景 | 工具 |
|------|------|
| UI 进出/布局动画 | **Framer Motion** |
| 滚动叙事（pin, scrub）| **GSAP + ScrollTrigger** |
| 循环图标| **Lottie**（懒加载）|
| 3D/WebGL | **Three.js / R3F**（隔离 Canvas）|
| Hover/Focus 状态 | **纯 CSS** |
| 原生滚动驱动 | **CSS** `animation-timeline: scroll()` |

**冲突规则：**
- ❌ 同一组件不混用 GSAP + Framer Motion
- R3F 必须隔离在 Canvas wrapper中
- ❌ 重型库（Lottie/GSAP/Three.js）必须懒加载

---

## Asset Generation Quick Reference

| 类型 | 脚本 | 模式 |
|------|------|------|
| 图片 | `python3 scripts/minimax_image.py` | 同步 |
| TTS | `python3 scripts/minimax_tts.py` | 同步 |
| 音乐 | `python3 scripts/minimax_music.py` | 同步 |
| 视频 | `python3 scripts/minimax_video.py` | 异步（创建→轮询→下载）|

仅调用对应媒体脚本时需要 `MINIMAX_API_KEY`。

**资产命名规范：** `{type}-{descriptor}-{timestamp}.{ext}`

**预设快捷键：**
| 快捷键 | 规格 |
|--------|------|
| `hero` | 16:9, 电影感, 文字安全区 |
| `thumb` | 1:1, 主体居中 |
| `icon` | 1:1, 扁平, 干净背景 |
| `bg-video` | 768P, 6s, 静态镜头 |
| `bgm` | 30s, 无人声, 可循环 |

---

## Performance Rules

**只动画GPU 属性：** `transform`, `opacity`, `filter`, `clip-path`

**绝不动画：** `width`, `height`, `top`, `left`, `margin`, `padding`

**移动端：**
- 尊重 `prefers-reduced-motion`
- 粗指针设备禁用视差/3D
- 粒子上限：桌面800/ 平板300/ 手机100
