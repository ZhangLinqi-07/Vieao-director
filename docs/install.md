# 安装、迁移和验证

## 新电脑

解压项目后双击根目录的 `Install.cmd`。安装器使用当前用户的权限工作。安装窗口可能持续几分钟至更久，取决于软件源、网速和磁盘。保持网络连接，等到打印 `Ready` 再打开 `Timeline.cmd`。完整版包含 Blender 和 Sculta。轻量版运行 `Install-Light.cmd`，跳过 Blender 的下载和检查。两种安装方式使用同一目录。切换到轻量版会停用已有的专用 Blender，保留文件，再次运行完整版可恢复。建议为安装预留至少 10 GB，另外留出渲染空间。

安装从 PowerShell 引导开始，不依赖系统 Python。所有工具都下载至当前用户的专用目录。安装器为固定的 Python 包和大型工具检查 SHA-256，使用 npm 锁文件校验 Web 依赖。Skill 清单按上游提交和内容 SHA-256 锁定。已发现的 Skill 一律跳过，`-Repair` 也不会覆盖。不会合并无 SKILL.md 的同名路径。请查阅[技能清单和冲突处理](skills.md)。

### 启动入口

| 内容 | 默认位置 |
| --- | --- |
| 安装根目录 | `%LOCALAPPDATA%\VideoDirector\studio-v1` |
| 命令入口 | 安装根目录下的 `bin\video-director.cmd`、`bin\cinetic-python.cmd`、`bin\skill-python.cmd`、`bin\sculta.cmd` |
| Skill 默认目标 | `%CODEX_HOME%\skills`，若未设置则用 `%USERPROFILE%\.codex\skills` |
| 首次打开的示例工程 | 安装根目录下的 `projects\Lake` 或 `projects\Dial` |
| 独立程序与报告 | 安装根目录下的 `runtime-skills`、`skill-report.json` 和 `features.json` |
| 安装缓存 | 安装根目录下的 `downloads`、`pip-cache`、`npm-cache` |
| 画面缓存、保存历史、导出 | 每个工程内的 `cache`、`backups`、`out` |

从已有电脑迁移时，复制项目中的 `project.json`、场景、依赖、可转交素材、brief 和来源记录。在新电脑再次运行安装器。工程尽量只引用相对路径。不要搬运旧机的 Python 虚拟环境。

### 命令行安装选项

```powershell
# 额外跑一次多引擎测试并检查成片，成功后完成安装
.\Install.cmd -TestRender

# 轻量安装并跑五个镜头
.\Install.cmd -NoBlender -TestRender

# 仅补缺失的 Skill，等同双击 Install-Skills.cmd。会引导独立 Python，不更新渲染程序
.\Install.cmd -SkillsOnly

# 重新校验下载，重新解压并修复依赖
.\Install.cmd -Repair -TestRender

# 隔离安装示例，不修改 PATH 和已安装的 Codex Skill
.\Install.cmd -Root "D:\VD\runtime" -SkillsDir "D:\VD\skills" -NoPath
& "D:\VD\runtime\bin\video-director.cmd" edit
```

使用专用的空目录，不要将 `-Root` 指向现有 Python、工作区或 Codex 目录。自定义根目录时，直接使用该位置的入口。仓库中的 `Timeline.cmd` 使用默认根目录。无交互运行可设 `$env:VD_NO_PAUSE='1'`，并通过 `$LASTEXITCODE` 判断成功或失败。启动脚本仅为本次 PowerShell 进程设置执行策略，不更改机器的永久策略。

## 使用与排查

**命令找不到或命中了旧版本**　关掉旧终端后重新打开。PowerShell 里运行以下命令，检查实际命中的文件。

```powershell
Get-Command video-director -All
& "$env:LOCALAPPDATA\VideoDirector\studio-v1\bin\video-director.cmd" doctor --json
```

**下载失败或校验不符**　检查网络能否访问 GitHub Releases、codeload.github.com、PyPI、npm、Node.js、Blender、CTAN、Gyan、Chrome for Testing 及 Playwright CDN。已验证的文件会保留。可从 [下载清单](../install/downloads.json) 中选择对应地址，把同名且校验一致的文件放入 `downloads` 再重试。引导 Python 的地址与校验值在 [bootstrap.ps1](../install/bootstrap.ps1)。不要跳过校验。完整首次安装还要获取 Python 与 npm 包，项目 ZIP 本身不含这些运行库。

**画面变黑、显卡不可用或内存紧张**　运行 `video-director hardware` 查看探测结果。尝试 `video-director render .\cut --device cpu --jobs 1 --rebuild --out .\cut\out\retry.mp4`。若自定义场景强制指定硬件，需检查其代码。Web 镜头需要本地打包素材。无头浏览器无法创建 WebGL 时，可尝试设置 `VD_BROWSER` 指向兼容的 Chromium 可执行文件。

**打不开编辑器**　使用 `video-director edit .\cut --no-browser`，将终端给出的完整地址粘贴到本机 Edge。不要修改域名、端口或路径。关闭终端会停止本地服务。关闭浏览器标签页后服务最多空闲 8 小时。编辑器不上传工程。第三方场景代码有独立的文件及网络访问能力。

**字幕、声音或时长**　工程帧数必须为正整数。片段不能超过源视频可用时长。源片音轨不会自动拼接。顶层 `audio` 为独立音轨，过短会补静音，过长会提示调整。字幕必须有内容且不能互相重叠。可用 `video-director speak` 调用 Windows 的本地 SAPI 语音，中文或英文需要对应语言声音。输出默认保留独立 SRT，导出时可勾选烧录。

**更新与移除**　拉取新版后再次运行 `Install.cmd` 或 `Install-Light.cmd`。安装器更新自己的运行目录，旧 Skill 原文保留。卸载前先把示例工程、自编场景和备份另存，关闭所有编辑器与渲染进程。可以在用户环境变量中移除本次新增的 bin 条目，根据首次安装报告与个人记录核实哪些 Skill 由本项目新增，保留之前已安装和仍由其他项目使用的 Skill。检查后再移除不需要的文件。

## 开发者回归测试

从仓库根目录在安装后的新终端运行。测试仅使用临时工程。浏览器测试调用电脑上的 Edge 和安装器内置的 Playwright。

```powershell
cinetic-python tests/test_core.py
cinetic-python tests/test_skills.py
cinetic-python tests/turntable.py
cinetic-python tests/media.py
skill-python tests/skill_tools.py
cinetic-python tests/browser.py
cinetic-python tests/browser.py --screenshots .\build\shots
```

- 核心测试检查渲染顺序、并行上限、硬件回退、字幕、编辑冲突、备份、范围请求和下载锁定。
- 素材测试导入真实图片和视频，检查字幕、缓存、冲突保护、WebM 与 GIF 输出以及短素材的拒绝处理。
- 浏览器测试实际播放示例，拖放镜头、撤销重做、改时长和分段字幕，刷新页面，拖动右边缘并导出两个 MP4，最后复核帧数和 SRT。
- 转台测试实际执行 Sculta、检查 8 个部件、导入两种模型并通过编辑器预览和导出。`skill_tools.py` 在使用默认安装的可信技能时执行检索、PPTX 提取和图表导出。
- 多引擎回归测试使用 `Install.cmd -TestRender`。也可以按首页的命令保留工程以检查每一镜。
- 可选换机测试运行 `cinetic-python tests/portability.py`。它在独立的中文长路径下模拟新用户，复用已下载的压缩包和包管理器缓存，重新安装轻量版并实际渲染五个镜头。只保留 Windows 系统命令的搜索路径，检查已有 4 个技能、补装 15 个、重跑时跳过全部 19 个。测试需要联网和额外的临时磁盘空间，结束后移除临时目录，不改用户 PATH。
