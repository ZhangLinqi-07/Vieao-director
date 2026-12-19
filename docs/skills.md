# 19 个 Skill 和使用条件

两个核心 Skill 随仓库提供。安装器从 12 个上游项目获取另外 17 个 Skill，只下载含缺失项的项目。各版本的完整提交号、目录和内容 SHA-256 记录在 [skills.lock.json](../install/skills.lock.json)。下载后仅提取清单对应的目录、许可和声明。安装过程中不调用下载到的 Skill 脚本。

| 技能 | 用在什么地方 | 来源 |
| --- | --- | --- |
| video-director | 分镜、时间线、并行渲染 | [本仓库](../skills/video-director/SKILL.md) |
| cinetic-studio | Skia 绘制、动效、节奏分析 | [随附副本](../skills/cinetic-studio/SKILL.md) |
| ui-ux-pro-max | 风格数据库、设计系统、可读性、色彩对比 | [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) |
| design-taste-frontend | 产品主次、比例、版式与真实网页质量检查 | [Taste Skill 2.5.1](https://github.com/Leonxlnx/taste-skill/tree/v2.5.1) |
| shadcn | 项目语义色、控件结构、交互状态 | [shadcn/ui](https://github.com/shadcn-ui/ui/tree/main/skills/shadcn) |
| impeccable | 视觉目标、信息设计和动效复查 | [Impeccable](https://github.com/pbakaus/impeccable) |
| sculta | 硬表面建模、导出 GLB 和几何检查 | [Sculta v0.4.7](https://github.com/wrong-nebula/sculta/tree/v0.4.7) |
| motion-web | 以动效为主的网站镜头 | [motion-web](https://github.com/feitangyuan/motion-web) |
| onetake | 单镜头产品演示和发布片 | [onetake](https://github.com/feitangyuan/onetake) |
| diagram-design | 流程图和技术示意图 | [diagram-design](https://github.com/cathrynlavery/diagram-design) |
| frontend-slides | 提取已有 PPTX，制作网页演示 | [frontend-slides](https://github.com/zarazhangrui/frontend-slides) |
| academic-research-suite | 论文阅读、证据查找和文献综述 | [ARS Codex](https://github.com/Imbad0202/academic-research-skills-codex) |
| paper-spine | 研究叙事与论证组织 | [PaperSpine](https://github.com/WUBING2023/PaperSpine) |
| imagegen | 插图和静态素材。优先使用已有系统 Skill | [OpenAI Skills](https://github.com/openai/skills/tree/main/skills/.system/imagegen) |
| pdf | 阅读和核对 PDF 图文 | [OpenAI Skills](https://github.com/openai/skills/tree/main/skills/.curated/pdf) |
| playwright、screenshot | 经授权的页面自动化、截图 | [OpenAI Skills](https://github.com/openai/skills/tree/main/skills/.curated) |
| speech、transcribe | 语音生成和转录 | [OpenAI Skills](https://github.com/openai/skills/tree/main/skills/.curated) |

## 首次安装与重跑

安装后重启 Codex。打开新终端，输入以下命令。

```powershell
video-director skills
video-director skills --json
video-director design apple --kind product
video-director doctor
```

安装器扫描 `-SkillsDir`、`%CODEX_HOME%\skills`、`%USERPROFILE%\.agents\skills`、`%USERPROFILE%\.codex\skills` 及它们的 `.system` 子目录。识别文件夹名和 SKILL.md 的 name 字段，包括有效目录链接。即使 `-SkillsDir` 改变，也会跳过其他标准位置已有的版本。已有的注册项保留本机内容，版本可与锁文件不同。

- `installed` 表示安装到目标目录，`skipped` 表示保留已有版本。使用 `-Repair` 也遵守跳过规则。
- `failed` 或 `conflict` 表示未完成。安装会继续处理其他技能，最后以非零状态退出。遇到无 SKILL.md 的同名路径，请核实该路径归属或改用独立的 `-SkillsDir`。下载中断、校验失败时重跑安装器即可。其他已成功项会跳过。
- 最近一次结果在安装根目录的 `skill-report.json`。该文件只保存在本机，含本机路径。命令 `video-director skills` 会重新检查实际位置。仅需检查补装时运行 `.\Install.cmd -SkillsOnly`。此选项引导独立 Python 和安装 Skill 文件，不配置渲染环境、依赖、命令入口和 PATH。
- 仓库升级后运行 `Install.cmd` 或 `Install-Light.cmd`，程序使用安装根目录的 `runtime-skills`。用户目录中的旧版说明依然保留。遇到新旧说明不一致时可直接使用最新命令行和仓库中的 [视频导演说明](../skills/video-director/SKILL.md)。

## 设计工具与素材脚本

`skill-python` 使用专用的 Python、Playwright、Chrome Headless Shell、FFmpeg 和文档库。原有 `cinetic-python` 继续运行 Skia 和视频工具。以下 PowerShell 示例先读出实际的安装目录，再用本地数据库检索。运行本地脚本前请确认它的来源。

```powershell
$installed = (video-director skills --json | ConvertFrom-Json).skills
$ux = $installed.'ui-ux-pro-max'.path
skill-python "$ux\scripts\search.py" "Apple native experience" --domain style -n 1
skill-python "$ux\scripts\search.py" "minimal hardware launch" --design-system --variance 2 --motion 3 --density 2
$slides = $installed.'frontend-slides'.path
skill-python "$slides\scripts\extract-pptx.py" .\source.pptx .\deck
$diagram = $installed.'diagram-design'.path
skill-python "$diagram\scripts\export_png.py" .\diagram.html .\diagram.png 2
```

用 `video-director tool node` 运行 Node 脚本，用 `video-director tool npx` 访问随 Node 附带的 npm 工具。在已有 npm 管理的 shadcn 项目中可以执行 `video-director tool npx shadcn@latest info --json`，这一步按需访问 npm。使用 pnpm 或 Bun 的工程按项目原有工具执行。安装器不会改写你的前端项目、初始化主题或覆盖组件。

## 仍需由使用者提供的能力

- 账号、外部应用和宿主插件需要各自授权。GitHub、computer-use、documents、Spreadsheets、Presentations、visualize、video-understanding 和 Zotero 在报告中单独列出，具体可用性以宿主为准。没有办公插件时，`skill-python` 可以本地读写 PPTX、DOCX、XLSX 和 PDF。
- 安装 imagegen、speech 和 transcribe 的说明及脚本不会开通服务。图像、配音或转录需宿主提供能力，或按相应 Skill 的要求配置 API 权限和额度。安装器不索要密钥。离线配音可使用 Windows 已安装的 SAPI 声音。
- 安装器覆盖视频工作流和常用辅助库。第三方可选工作流还可能依赖其他工具，例如 Poppler、Unix shell、项目自己的包管理器、外部数据库、MCP、Kokoro、Whisper 及语音模型权重。Sculta 的本地 CLI 可直接调用，不主动更改 MCP 配置。
- 请查看[第三方许可](../NOTICE.md)。motion-web 与 onetake 带有非商业许可条件，商业项目使用前应核对授权。
