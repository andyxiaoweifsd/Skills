# 查找与取包

下面的 `<finder>` 指本 Skill 根目录。执行命令时用实际路径替换它。在本机环境中，WorkBuddy 数据默认位于 `~/.workbuddy`。

## 根据任务检索

```bash
python3 "<finder>/scripts/find_workbuddy.py" search 销售 报告 KPI 'data analytics'
python3 "<finder>/scripts/find_workbuddy.py" search --public 销售 报告 KPI 'data analytics'
```

搜索词优先体现交付物，例如品牌文案任务使用 `品牌文案 文案 广告语 copywriting`。正文偶然提到文案的前端或海报 Skill 可能只把文案当输入。按名称和描述确认候选负责写作、诊断或修改文案。

第一条读取本机的独立安装目录、专家插件和版本缓存、内置写作专家、Skill 缓存索引和专家目录。第二条补查 WorkBuddy 客户端使用的公开专家索引，并保留本机结果。每个词是一个匹配条件，可以换同义词或用专家名、Skill 名。输出按相关度排序，检索词只在本机用于筛选。初次检索结果是候选，按用户任务复核匹配度。对已给出的 Skill 名可直接搜索本机 Skill 和公开发布渠道。对匹配的专家先查看 `expert_packages` 里的 `local_manifests`，需要下载时再看 `bundle`。

## 核对公开专家包

- `bundle` 使用客户端的公开 CDN 地址。先用 `curl -fsSIL --max-time 15 "$bundle"` 查看状态与大小。10 MB 以内用 `curl -fL -O "$bundle"` 下载到当前任务独有的临时目录。超过 10 MB、大小未知或 URL 属于 GitHub 或 Hugging Face 时，用 `ghd probe`、`ghd add "$bundle" -o "$download_dir"` 和 `ghd wait <taskId>`，以 `wait` 的退出码验证完成。终端找不到 `ghd` 时可用 `/usr/local/bin/ghd`。遇到 404 查本机副本或其他候选。
- 下列第一条命令只核对包内清单和文件路径。需要读取完整内容时才运行第二条，它把已通过路径检查的普通文件复制到新的临时目录。使用 JSON 输出里的 `directory` 和相对路径读取选中的 Skill。保留关联的 `references/`、`scripts/` 和 `assets/`。任务结束后清理本次生成的临时文件和目录。

```bash
python3 "<finder>/scripts/find_workbuddy.py" package /absolute/path/to/expert.tar.gz
python3 "<finder>/scripts/find_workbuddy.py" package --stage /absolute/path/to/expert.tar.gz
```

`declared_skills` 来自插件清单，`skill_files` 来自包内实有文件。带多个子流程的 Skill 可能有嵌套的 `SKILL.md`。以清单指定的入口为准，再按指令读取子流程。缺少清单时对照文件目录判断。

## 判断能否使用

- 查看 `SKILL.md` 的工作步骤及依赖声明。只读与当前任务有关的依赖文件。对命令验证 `command -v`、版本和可读路径，对 MCP、连接器、身份和权限查询当前会话中实际可用的接口。
- 若流程需要 WorkBuddy 特有的工具名、运行时变量、已登录服务或专用插件，逐项判断当前 Codex 是否有等效能力。例如普通 Markdown 报告可用本地文件工具，腾讯文档在线写入需要已授权的在线写入工具。任务未授权时，使用本地或只读部分。
- 脚本和引用随包保留。运行前检查入口及其实际调用链。执行范围限于任务所需的已知操作，遇到缺失依赖就选可用候选或继续用 Codex 现有能力。
