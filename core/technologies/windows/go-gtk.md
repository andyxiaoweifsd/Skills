# Go / GTK 桌面

Windows 桌面开发专家 xtgxiso（`ex_xJB03XoyVl9v`）的 Go / GTK 技术栈落地。

## 适用场景

- 追求单文件、低内存、高性能的桌面应用
- Go（Fyne）跨平台 GUI；GTK 用于 Linux 优先、亦可用于 Windows

## 打包与交付

- Go 静态编译单文件 exe
- Fyne 自带打包；GTK 需携带运行时

## 常见坑（排错要点）

- GTK 运行时依赖、DLL 缺失、主题 / 缩放

## 通用规范

按 [README](README.md) 的选型与交付要求执行。
