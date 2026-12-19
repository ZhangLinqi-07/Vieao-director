# Video Director · 视频导演

在 Windows 上用 Codex 编排镜头，在本地时间线里剪辑。一个工程可以组合 Cinetic / Skia、Manim、Three.js、Remotion、Sculta、Blender、实拍视频和图片。没有 Codex 也可以打开示例、导入素材、编辑和渲染。

![时间线编辑器显示山湖一日示例、镜头列表、预览、时长和字幕](docs/timeline.png)

## 第一次运行

1. 在 GitHub 选择 **Code → Download ZIP** 并解压，或用有仓库访问权限的账号克隆。
2. **双击 `Install.cmd` 安装完整版**，或双击 **`Install-Light.cmd` 跳过 Blender**。二选一。等待出现 `Ready`。安装器会校验依赖、检查 19 个 Skill、补齐缺失项并为当前用户添加命令入口。已有 Skill 保留原文件。中断后可以重跑。
3. **双击 `Timeline.cmd`** 打开《山湖一日》，或用 **`Product-Demo.cmd`** 打开 3D 旋钮示例。点「生成全部预览」，按空格播放，拖动镜头，点「导出视频」。使用时保留终端窗口。
4. 要在 Codex 中调用，重启 Codex 后输入 `使用 $video-director，根据我提供的资料做一条 20 秒产品演示，先给我分镜。`

**适用系统**　Windows 10/11 x64，建议预留 10 GB 以上空间，首次安装需要联网。使用系统自带的 Windows PowerShell 5.1、curl.exe 和 tar.exe，无须预装 Python、Node、FFmpeg 或 Blender。请使用支持 H.264 的浏览器，推荐 Edge。独显可选。此版安装器不支持 macOS、Linux 或 Windows ARM64。

```powershell
git clone https://github.com/ZhangLinqi-07/Vieao-director.git
cd Vieao-director
.\Install.cmd
.\Timeline.cmd
```

## 安装哪些 Skill

- **核心**　`video-director`、`cinetic-studio`。
- **设计与动效**　`ui-ux-pro-max`、`shadcn`、`design-taste-frontend`、`impeccable`、`motion-web`、`onetake`、`sculta`。
- **素材和声音**　`imagegen`、`diagram-design`、`speech`、`transcribe`、`playwright`、`screenshot`。
- **演示与研究**　`frontend-slides`、`pdf`、`academic-research-suite`、`paper-spine`。

新开终端运行 `video-director skills` 查看发现的位置与上次安装结果。安装器在下载前检查目标目录、Codex、系统和 `.agents` 技能目录，保留本地定制版。旧版用户再次运行完整或轻量安装即可更新独立命令行和编辑器。**只补 Skill** 可双击 `Install-Skills.cmd` 或运行 `.\Install.cmd -SkillsOnly`。详见[清单、来源、权限和可选依赖](docs/skills.md)。

## 苹果风格产品镜头

在 Codex 输入「用 $video-director，按苹果发布会风格展示我的产品。先给出分镜和设计依据。界面保留真实操作，模型用 Sculta。」也可以直接运行以下命令。

```powershell
video-director design apple
video-director init .\dial --turntable --style apple --size 1280x720 --fps 24
video-director edit .\dial
video-director render .\dial
```

![三个机位展示旋钮的侧面、分层结构和顶部刻度](docs/dial.png)

工程中的 `design.json` 给出风格依据、对比度、语义颜色、布局与动效建议。`apple` 采用 UI/UX Pro Max 的 Apple Native Experience 作为界面参考，按 Design Taste 的构图原则安排产品与留白，界面镜头按 shadcn 的组件和语义色规则设计。使用自有素材和本地字体。示例是原创的桌面旋钮概念模型。

`--turntable --source .\part.sculta` 或 `--turntable --source .\part.glb` 可生成自己的单镜头工程。Sculta 生成模型，Three.js 负责相机、灯光和装配动画。复杂骨骼、物理模拟或 Cycles 场景选完整版。轻量版不会转换或执行已有的 Blender Python 场景。

## 时间线

- **打开工程**　将工程文件夹或 `project.json` 拖到 `Timeline.cmd` 上，也可以在编辑器里点「打开工程」。点「新建」并选择空目录可以从头制作。
- **添加素材**　点「＋ 素材」可多选视频、图片、`.sculta` 和内嵌资源的 `.glb`。文件会复制进工程的 `assets`，图片初始时长为 3 秒，模型转台为 4 秒。视频默认只取画面，配音或混音在工程顶层指定 `audio`。
- **预览和剪辑**　点击镜头，生成当前预览或全部预览。拖动镜头排序，拖右边缘或填写秒数、帧数改变时长。预览为静音代理，最终导出按工程分辨率运行。
- **字幕**　直接输入整段字幕，也可定位播放头后点「分段」。分段字幕以镜头内帧号为准，包含起始帧，不包含结束帧。调整镜头长度时字幕按比例缩放，分段不能重叠。
- **保存和导出**　保存只修改剪辑表，旧版在 `backups`。如果另一个编辑器改了工程，本页会拒绝覆盖。导出写入 `out`，包括 MP4、JSON 技术报告、渲染日志和可选 SRT。勾选画面字幕可另存一份带字幕 MP4。
- **快捷键**　空格播放或暂停，左右键逐帧，Ctrl+S 保存，Ctrl+Z 撤销，Ctrl+Shift+Z 重做。选中镜头后可用 Alt+左右键移动。

> **仅运行可信工程。** 镜头可以包含 Python、JS、Sculta 与 Blender 场景，生成预览及导出会以当前用户权限执行它们。编辑器只监听 `127.0.0.1`，每次启动使用随机地址。不要转发编辑器地址或公开端口。按 Ctrl+C 结束本地服务。

## 智能渲染

以下命令创建多引擎测试工程。完整版含六个镜头，轻量版含五个。

```powershell
video-director doctor
video-director hardware --size 1920x1080 --fps 60
video-director init .\proof --example --size 640x360 --fps 24
video-director render .\proof
video-director review .\proof\out\film.mp4 .\proof\review\first
video-director edit .\proof
```

![六个引擎实际渲染帧，依次为 Skia、Manim、WebGL、Remotion、Sculta、Blender](docs/engines.png)

| 场景 | 行为 |
| --- | --- |
| 默认自动模式 | 读取显卡名称，并按目标尺寸和帧率实际试编码。优先测试匹配的 NVENC、AMF 或 QSV。编码或输出校验失败时用 libx264 重做母版。 |
| 计算与绘图 | Blender 按可用设备选择 OptiX、CUDA、HIP 或 oneAPI。WebGL 使用 ANGLE。硬件路径报错会重试软件模式。Skia、Manim 和部分中间编码仍使用 CPU。 |
| 并行 | 按 CPU、可用内存、分辨率和镜头数设置 1–4 个工作线程。Blender、Manim 各最多同时 1 个，Web、Remotion 和模型转台合计最多 2 个。按原时间线合成。 |
| 复用 | 缓存命中时校验中间文件，复用有效画面。在 `deps` 声明额外的数据、字体、模块。场景写入公共文件时请改为独立目录或指定 `--jobs 1`。 |
| 核实 | 阅读输出 JSON 的 `hardware` 和 `cuts`。可查看实际选用的编码器、并发数、各镜头设备和缓存命中情况。 |

```powershell
# 软件兼容模式，使用新输出名保留前一版
video-director render .\proof --device cpu --jobs 1 --out .\proof\out\cpu.mp4
# 限制并发，同时保留 GPU 绘图，母版使用软件编码
video-director render .\proof --jobs 2 --encoder cpu --out .\proof\out\v2.mp4
```

## 预览风格

运行 `video-director styles` 查看风格目录，或用 `video-director preview .\styles.mp4 --sheet .\styles.png` 生成动态样片与概览。自定义场景需读取风格参数才能随预设变化。

<details>
<summary>展开查看 16 种风格的实测画面</summary>

![风格预览](docs/styles.png)
</details>

## 进一步使用

- [安装目录、升级、离线限制、排错和测试](docs/install.md)
- [工程格式、字幕和各个渲染引擎的开发接口](skills/video-director/references/production.md)
- [16 种动效风格](skills/video-director/references/direction.md) · [内容来源与技能分工](skills/video-director/references/routing.md)
- [依赖来源与第三方许可](NOTICE.md)

未加 `--turntable` 时，`init --source` 只登记来源和建议。正式内容分析、取证、分镜及场景代码由 Codex 或制作者完成。安装器不安装 Codex 客户端、外部服务账号、第三方连接器、显卡驱动或 Windows 语言包。可选 `speak` 使用系统已安装的 SAPI 声音。
