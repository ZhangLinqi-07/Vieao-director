# 本机制作与复现

从 PowerShell 使用 `video-director`。如果 PATH 尚未刷新，用 `& "$env:LOCALAPPDATA\VideoDirector\studio-v1\bin\video-director.cmd"`。也可以从技能目录用 `cinetic-python .\scripts\director.py`。所有命令使用独立进程环境，工作目录可以是任意项目。用 `video-director doctor --json` 检查工具位置。检查不安装软件，运行示例才能验证整条渲染链。

## 镜头编辑与调度

- `video-director edit <目录>` 在本机浏览器打开时间线。可修改整镜字幕或各段字幕在镜头内的起止帧，拖动边缘改变时长。修改时长会按比例重排分段字幕，不能把某一条压缩成零帧。导出保留旧文件。仅为可信工程生成预览。
- `video-director hardware --size 1920x1080 --fps 60` 试编码并记录结果。GPU 视频编码与 3D 计算独立判断。渲染参数支持 `--jobs 0` 自动、`--jobs 1` 串行、`--device cpu` 全软件模式或 `--encoder cpu` 只强制软件编码。默认最终编码器为 auto，另有 nvenc、amf、qsv。硬件失败自动改用 libx264。
- 自动并发会根据空闲内存、CPU 数、分辨率和镜头数量决定，最多四个镜头。Blender 与 Manim 各自最多一个，Web 与 Remotion 共享两个浏览器名额。相互依赖的镜头先渲染出中间素材，写共享文件的镜头用串行模式。缓存与临时目录分镜隔离。

## 起步

```powershell
video-director init .\cut --kind website --style interface --mode auto --size 1920x1080 --fps 60 --source 'https://example.org'
video-director styles 02
```

同一项目可反复使用 `--source`。初始化只登记来源和建议，项目还没有画面。Codex 读取输入、选择合适的协作技能、完成取证与分镜，编写场景并填入 `project.json`。目录不为空时优先检查已有项目，避免重新初始化。可参考 [来源分工](routing.md) 与 [视觉方法](direction.md)。

### 剪辑表实例

以下片段说明约定，实际项目要有对应的文件。帧号从零开始，区间左闭右开。单段 caption 覆盖整段，或用分段内 cues。二者均写出独立 SRT，画内文字需在场景内绘制或导出时烧录。

```json
{
  "title": "一次修改",
  "mode": "auto", "kind": "website", "style": "interface",
  "size": [1920,1080], "fps": 60, "reduced": false,
  "audio": null,
  "shots": [
    {"id":"action","engine":"clip","file":"assets/capture.mp4","start":1.5,"frames":180,
     "cues":[{"start":12,"end":150,"text":"选中需要调整的片段。"}]},
    {"id":"result","engine":"cinetic","file":"scenes/result.py","frames":150,
     "deps":["assets/result.png"],"args":{"axis":0.42},"caption":"字幕和画面同时对齐。"}
  ]
}
```

- 以秒规划，把累计时点一次换为整数帧，相邻时点相减得到 frames。每镜 id 用拉丁字母、数字、短横线或下划线。文件、deps、可选 publicDir 均相对项目根目录。改动自定义模块、数据及字体时将文件列入 deps。选用 `--rebuild` 强制重算，避免遗漏外部依赖。
- 选用 `palette` 按 `ground / ink / accent / secondary` 覆盖 #RRGGBB，镜头值优先。代码可读 `job['look']`、`job['fps']`、`job['frames']`、`job['width']`、`job['height']`、`job['root']`、`job.get('args',{})` 和 `job['reduced']`。为画幅重排，按帧求值，避免定时器、真实时钟与未固定的随机性。
- 片段以硬切拼接。连续转场用共享构图、两端对齐，或把转场单独做成一镜并扣除重叠时长。每次测试至少跨一次真实交接。镜头只传画面，原片音轨不会自动保留。需要同步声音时先在项目内按授权制作符合总时长的音轨，填入顶层 audio，短则补静音，长则明确报错。

## 引擎适配

`render` 执行项目里的代码，先审查来源与依赖，只运行受信任的场景。第三方仓库或文章的代码示例不会因登记来源而执行。以下资产为最小可运行接口，先复制到项目并按真实内容改写。

| engine | 接口 | 参考 |
|---|---|---|
| cinetic | Python `draw(canvas,t,i,job)` 使用 Skia 画布，或 `create(job)` 返回 `(t,i) -> H×W×3 uint8 RGB`。前者自动清底，后者可用原生 fx。t 是秒，i 是帧号。 | [ink.py](../assets/ink.py) |
| manim | Python Scene 名由镜头 `scene` 指定，默认 Film。在 `construct` 读 `json.loads(os.environ['VD_JOB'])`。总动画必须与 frames 对齐。MathTex 处理公式，示例用 register_font 加载本机安装的 Noto Sans SC。 | [equation.py](../assets/equation.py) 的 Projection |
| blender | Python `build(scene,job)` 配置几何、相机、灯光与动画，驱动器渲染第 1 至 frames 帧。默认自动检测 Cycles 支持的设备，失败时回到 CPU。Blender 自带 Python，与 Cinetic 虚拟环境分开。 | [object.py](../assets/object.py) |
| web | JS/TS 导出 `create(canvas,job)`，返回可异步的 `(seconds,frame) => …`。Three.js 保留绘图缓冲，GSAP 用暂停进度，D3 绑定真实数据。支持本地打包的图像及字体，外部网络已关闭。 | [web.js](../assets/web.js) |
| remotion | 注册组合，`composition` 默认为 Film。job 作为 inputProps。useCurrentFrame / useVideoConfig 驱动，渲染尺寸与时长由项目控制。用专用的 publicDir 或显式导入本地文件。 | [interface.jsx](../assets/interface.jsx) |
| clip / still | 项目内影片或图片文件。clip 的 start 为可选起始秒数。素材不足会报错。适配比例时留边，避免隐式裁切。 | 用于实录、产品图及来自其他引擎的中间结果 |

调试时可执行 `video-director tool blender --version`、`video-director tool manim --version`、`video-director tool node -v`、`video-director tool math-python script.py` 或 `video-director tool cinetic film.py`。Manim 环境另有 pandas、matplotlib、NetworkX、openpyxl。私有 JS 依赖在 `%LOCALAPPDATA%\VideoDirector\studio-v1\web`。浏览器场景使用内置打包器，单独跑 ESM 时要遵循项目自己的模块解析。Remotion 使用前按 [官方许可](https://www.remotion.dev/license) 核对使用场景，安装不含额外商业授权。

## 交付

```powershell
video-director speak .\cut\narration.txt .\cut\assets\voice.wav --language zh
video-director render .\cut
video-director render .\cut --out .\cut\out\film-v2.mp4
video-director review .\cut\out\film.mp4 .\cut\review\pass-1
video-director export .\cut\out\film.mp4 .\cut\out\captioned.mp4 --burn .\cut\out\film.srt
video-director export .\cut\out\film.mp4 .\cut\out\web.webm --size 1280x720
video-director export .\cut\out\film.mp4 .\cut\out\loop.gif --size 640x360 --fps 15
```

只运行符合需求的命令。speak 读取 UTF-8 纯文本，可选 zh 或 en 与 rate（-10 至 10），输出本机系统语音。先试听并按实际语速、停顿分段，切勿用猜测时间轴冒充对齐。用户要求无声时不放音轨。配乐、音效按本次要求和可用素材处理，保留来源。

render 复用通过校验的缓存，输出 H.264、BT.709、yuv420p、可选 AAC 立体声 48 kHz，及技术报告、可选 SRT。review 生成 Cinetic 报告、概览图及适用时的节奏记录。找出读不完、停滞、跳帧和孤立闪帧，逐项看实际画面。自动检查无法替代事实、字体、授权与节奏审查。衍生版 export 等比适配；横竖切换优先在新工程重新构图。交付源工程时包含场景、项目文件、可转交素材、来源和复现命令，排除缓存、密钥和无分发权素材。

## 回归测试

新建空目录，使用 `video-director init proof --example --size 640x360 --fps 24`，然后 `video-director render proof`。该测试包含所有五条代码渲染路径，预计 180 帧。仅单看某种风格可用 `video-director preview test.mp4 --style data --sheet data.png`。完整风格演示用 `video-director preview reel.mp4 --seconds 2.6 --sheet reel.png`，第一次需要实际渲染 3D。少动样板 `--reduced` 展示静态选帧，正式少动版需另行设计信息等价的镜头。
