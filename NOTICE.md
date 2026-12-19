# 来源和许可说明

## 仓库中的代码

- `skills/video-director` 是本项目的视频制作工具，包含导演工作流、时间线、渲染调度和自带测试场景。
- `skills/cinetic-studio` 来源于 [Leonxlnx/Cinetic](https://github.com/Leonxlnx/Cinetic)。保留原作者版权与 [MIT 许可](skills/cinetic-studio/LICENSE.txt)。安装说明针对本项目的 Windows 启动器作了调整。
- 字体在运行安装器时从 Google Fonts 获取。仓库保留 [各字体对应的 OFL 文件](install/licenses)。包括 Space Grotesk、IBM Plex Mono、Barlow Condensed、Fraunces 和 Noto Sans SC。Noto Sans SC 的两个字重由本机 FontTools 生成。传递包含字体的工程时一并保留对应许可。

## 由安装器下载的第三方组件

组件依照各自的条款使用。本项目没有附送外部软件或服务的商业授权。使用 Remotion 制作商业内容前请核对其[许可条件](https://www.remotion.dev/license)。自有品牌、素材、字体和音轨另行确认可用范围。

- [CPython standalone](https://github.com/astral-sh/python-build-standalone)、[Python 包索引](https://pypi.org/)、[Manim Community](https://www.manim.community/)
- [FFmpeg](https://ffmpeg.org/) 的 [Gyan Windows 构建](https://www.gyan.dev/ffmpeg/builds/)、[Blender](https://www.blender.org/)、[TinyTeX](https://github.com/rstudio/tinytex-releases)、[dvisvgm](https://dvisvgm.de/)
- [Node.js](https://nodejs.org/)、[npm](https://www.npmjs.com/)、[Remotion](https://www.remotion.dev/)、[Chromium](https://www.chromium.org/)、[Three.js](https://threejs.org/)、[GSAP](https://gsap.com/)、[D3](https://d3js.org/)、[Playwright](https://playwright.dev/)

具体版本和完整性信息见 [工具版本](install/versions.json)、[下载清单](install/downloads.json)、[Cinetic 环境](install/cinetic-requirements.txt)、[Manim 环境](install/manim-requirements.txt)、[辅助技能 Python 库](install/skill-requirements.txt) 和 [npm 锁文件](install/package-lock.json)。

- [Sculta 0.4.7](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.7) 作为独立程序从上游下载。源码与 GPL 许可见[项目仓库](https://github.com/wrong-nebula/sculta/tree/v0.4.7)。本项目通过命令行调用 Sculta，转台由 Three.js 绘制。
- [Chrome for Testing](https://developer.chrome.com/docs/chromedriver/downloads) 的无头浏览器与 Playwright 支持文件在安装时下载，由 Node 和 Python 共用。

## 配套 Skill

17 个配套 Skill 从各自上游下载。见[来源清单与适用条件](docs/skills.md)和[版本锁文件](install/skills.lock.json)。安装后请在对应技能目录或 `_upstream` 下查看随附的许可和声明。motion-web 使用 CC BY-NC 4.0，onetake 使用 PolyForm Noncommercial 1.0.0。商业用途请先取得适用的授权。安装脚本不提供第三方服务的账号、额度或模型权重。
