"""Video Director: local project, rendering and review commands for Codex."""

from pathlib import Path
import argparse, json, os, re, shutil, subprocess, sys
from urllib.parse import urlsplit
import runtime as rt
import engines, delivery
import design, models, skill_inventory

ROUTES = {
    "paper": (
        "academic",
        "核对研究问题、样本与证据，给出结论边界。",
        "pdf,academic-research-suite,paper-spine,diagram-design",
    ),
    "github": ("futuristic", "锁定版本，验证最短可运行示例和真实结果。", "GitHub,diagram-design"),
    "website": (
        "interface",
        "实测入口、行动和结果，标出真实录屏或界面重建。",
        "computer-use,playwright,screenshot,impeccable,motion-web",
    ),
    "software": (
        "interface",
        "跟随一个项目从操作到结果，保留真实状态。",
        "computer-use,screenshot,impeccable",
    ),
    "app": ("interface", "按设备比例与触控行为展示关键路径。", "computer-use,ui-ux-pro-max"),
    "article": ("editorial", "区分引文、作者判断和可核实事实。", "documents,diagram-design"),
    "news": ("explainer", "核对原始报道、事件时间和归因。", "documents,diagram-design"),
    "data": ("data", "记录单位、周期、分母、缺失值和计算口径。", "Spreadsheets,visualize"),
    "report": ("finance", "追到图号与数据表，比较同一口径的结果。", "documents,Spreadsheets"),
    "slides": ("swiss", "保留原有论点与顺序，找跨页连续的对象。", "Presentations,frontend-slides"),
    "brand": ("cinematic", "依据真实品牌、受众和目标选择主物及结尾。", "impeccable,imagegen"),
    "pitch": ("finance", "核对里程碑与经营指标，拆开预测与实绩。", "Presentations,Spreadsheets"),
    "design": (
        "swiss",
        "读取图层与样式，判断可导出资产和重建误差。",
        "impeccable,design-taste-frontend",
    ),
    "product": ("minimal", "以一次可验证的使用结果支撑产品承诺。", "impeccable,motion-web"),
    "model": (
        "product3d",
        "先确认单位、坐标、部件和材质。硬表面优先 Sculta，复杂光照和动画优先 Blender。",
        "sculta",
    ),
    "images": ("cinematic", "核对素材出处与顺序，保留原图比例及重要细节。", "imagegen"),
    "education": ("math", "围绕一个问题展示具体变化，标明假设。", "diagram-design,visualize"),
    "creative": ("flat", "明确概念演示的虚构部分及受众。", "imagegen,diagram-design"),
    "mixed": ("explainer", "按主张合并来源，处理版本冲突和缺失证据。", ""),
}


def kind(source):
    url = urlsplit(source)
    if url.scheme in ["https", "http"]:
        return "github" if url.hostname in ("github.com", "www.github.com") else "website"
    f = Path(source)
    if f.is_dir():
        return "github" if (f / ".git").exists() else "mixed"
    ext = f.suffix.lower().lstrip(".")
    for key, extensions in [
        ("report", "pdf"),
        ("slides", "pptx ppt odp key"),
        ("article", "txt doc docx md rtf"),
        ("data", "csv tsv xlsx xls parquet"),
        ("model", "sculta blend obj gltf glb fbx stl skp dae"),
        ("design", "fig sketch psd ai"),
        ("images", "jpg jpeg png webp tiff svg"),
        ("website", "html htm"),
    ]:
        if ext in extensions.split():
            return key
    return "creative"


def dims(s):
    if not re.fullmatch(r"[0-9]+[xX×][0-9]+", s):
        raise argparse.ArgumentTypeError("e.g. 1920x1080")
    d = list(map(int, re.split("[xX×]", s)))
    if any(x < 2 or x % 2 for x in d):
        raise argparse.ArgumentTypeError("Use positive even sizes")
    return d


def initialize(a):
    root = Path(a.project).resolve()
    if root.exists() and any(root.iterdir()):
        raise FileExistsError("Choose an empty project folder.")
    kinds = list(dict.fromkeys(map(kind, a.source))) or ["creative"]
    route = a.kind if a.kind != "auto" else kinds[0] if len(kinds) == 1 else "mixed"
    if a.turntable:
        if len(a.source) > 1:
            raise ValueError("Provide one .sculta or .glb for --turntable")
        model = Path(a.source[0]).resolve() if a.source else rt.SKILL / "assets/dial.sculta"
        if model.suffix.lower() not in (".sculta", ".glb") or not model.is_file():
            raise ValueError("Provide an existing local .sculta or .glb")
        if model.suffix.lower() == ".glb":
            models.check_glb(model)
        if a.kind == "auto":
            route = "model"
    look = design.select(a.style, "apple" if a.turntable else ROUTES[route][0], a.brief)
    design_plan = design.plan(look, route, a.reduced)
    if not 1 <= a.fps <= 240:
        raise ValueError("Use 1..240 fps")
    proj = dict(
        title=a.title or root.name,
        kind=route,
        mode=a.mode,
        style=look["id"],
        size=a.size,
        fps=a.fps,
        reduced=a.reduced,
        audio=None,
        shots=[],
    )
    for folder in ["sources", "scenes", "assets", "cache", "out", "review"]:
        (root / folder).mkdir(parents=True, exist_ok=True)
    evidence = []
    for file in a.source:
        remote = urlsplit(file).scheme in ("https", "http")
        evidence.append(
            dict(
                source=file if remote else str(Path(file).resolve()),
                kind=kind(file),
                verified=False,
                claims=[],
            )
        )
    rt.write(root / "sources" / "evidence.json", evidence)
    hints = [route] + (kinds if route == "mixed" else [])
    tools = ["cinetic-studio"]
    if any(Path(urlsplit(s).path).suffix.lower() == ".pdf" for s in a.source):
        tools.append("pdf")
    for r in hints:
        for k in ROUTES[r][2].split(","):
            if k and k not in tools:
                tools.append(k)
    tools.extend(name for name in design_plan["skills"] if name not in tools)
    if (
        a.turntable or a.example or (route == "product" and "3D" in a.brief.upper())
    ) and "sculta" not in tools:
        tools.append("sculta")
    if re.search("配音|旁白|narration|voiceover", a.brief, re.I):
        tools.append("speech")
    if re.search("听写|转写|转录|transcribe", a.brief, re.I):
        tools.append("transcribe")
    if re.search("一镜到底|one[ -]?take", a.brief, re.I) and "onetake" not in tools:
        tools.append("onetake")
    rt.write(root / "design.json", design_plan)
    routeplan = dict(
        design="design.json",
        goal=a.brief,
        workflow=route,
        check=[ROUTES[r][1] for r in dict.fromkeys(hints)],
        candidates=tools,
        look=look,
        inputs_verified=False,
        example_only=a.example or (a.turntable and not a.source),
    )
    rt.write(root / "brief.json", routeplan)
    if a.turntable:
        dest = root / "assets" / model.name
        shutil.copyfile(model, dest)
        if a.source:
            proj["shots"] = [
                dict(
                    id="model",
                    title=model.stem,
                    file="assets/" + model.name,
                    engine=model.suffix.lower()[1:],
                    frames=4 * a.fps,
                )
            ]
        else:
            proj["title"] = a.title or "刻度 · 桌面旋钮"
            elapsed = 0
            previous_frame = 0
            for ident, title, secs, options in [
                (
                    "profile",
                    "侧面细节",
                    2.5,
                    dict(
                        start=-58, turn=46, elevation=11, endElevation=28, zoom=2.22, endZoom=1.18
                    ),
                ),
                (
                    "layers",
                    "分层装配",
                    3,
                    dict(
                        start=-12,
                        turn=64,
                        elevation=28,
                        endElevation=33,
                        zoom=1.18,
                        endZoom=1.05,
                        lift={"face": 0.67, "marker": 0.67, "track": 0.67, "well": 0.30},
                        liftMotion="cycle",
                    ),
                ),
                (
                    "signal",
                    "指示刻度",
                    2.5,
                    dict(start=52, turn=78, elevation=33, endElevation=60, zoom=1.05, endZoom=1.19),
                ),
            ]:
                elapsed += secs
                end_frame = round(elapsed * a.fps)
                proj["shots"].append(
                    dict(
                        id=ident,
                        title=title,
                        file="assets/" + model.name,
                        engine="sculta",
                        frames=end_frame - previous_frame,
                        args=options,
                    )
                )
                previous_frame = end_frame
    if a.example:
        for file, eng, sty in [
            ("ink.py", "cinetic", "minimal"),
            ("equation.py", "manim", "math"),
            ("web.js", "web", "futuristic"),
            ("interface.jsx", "remotion", "interface"),
            ("dial.sculta", "sculta", "apple"),
            *([("object.py", "blender", "product3d")] if rt.HAS_BLENDER else []),
        ]:
            shutil.copyfile(rt.SKILL / "assets" / file, root / "scenes" / file)
            shot = dict(
                id=eng, file="scenes/" + file, style=sty, engine=eng, frames=round(a.fps * 1.5)
            )
            if eng == "manim":
                shot["scene"] = "Projection"
            if eng == "remotion":
                (root / "assets/fonts").mkdir()
                shutil.copyfile(
                    rt.BASE / "fonts/notosanssc/sc720.ttf", root / "assets/fonts/sc720.ttf"
                )
                shutil.copyfile(rt.BASE / "fonts/notosanssc/OFL.txt", root / "assets/fonts/OFL.txt")
                shot["publicDir"] = "assets/fonts"
            proj["shots"].append(shot)
    rt.write(root / "project.json", proj)
    print(root, "\n", route, look["name"], ", ".join(tools))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    c = commands.add_parser("doctor", help="Check the local tools, imports, fonts and browser")
    c.add_argument("--json", action="store_true")
    c = commands.add_parser(
        "skills", help="Report discovered skills and the last installation result"
    )
    c.add_argument("--json", action="store_true")
    c = commands.add_parser(
        "design", help="Show the design plan with semantic colors and local skill references"
    )
    c.add_argument("style")
    c.add_argument("--kind", choices=ROUTES, default="product")
    c.add_argument("--reduced", action="store_true")
    c = commands.add_parser("styles", help="List looks or read one by name, ID or index")
    c.add_argument("key", nargs="?")
    c = commands.add_parser(
        "init", help="Prepare an editable project and record its sources without running them"
    )
    c.add_argument("project")
    c.add_argument("--source", action="append", default=[])
    c.add_argument("--kind", choices=["auto", *ROUTES], default="auto")
    c.add_argument("--mode", choices=["auto", "director", "studio"], default="auto")
    c.add_argument("--style", default="auto")
    c.add_argument("--brief", default="")
    c.add_argument("--title")
    c.add_argument("--size", type=dims, default=[1920, 1080])
    c.add_argument("--fps", type=int, default=60)
    c.add_argument("--reduced", action="store_true")
    samples = c.add_mutually_exclusive_group()
    samples.add_argument(
        "--turntable",
        action="store_true",
        help="Make a product demo, or use a local --source .sculta or .glb",
    )
    samples.add_argument(
        "--example",
        action="store_true",
        help="Add diagnostic scenes only. These are unrelated to supplied content.",
    )
    c = commands.add_parser(
        "render", help="Execute trusted local scene code, then validate and join shots"
    )
    c.add_argument("project")
    c.add_argument("--out")
    c.add_argument("--rebuild", action="store_true")
    c.add_argument("--jobs", type=int, default=0, help="Concurrent shots (0 auto, 1 serial)")
    c.add_argument("--device", choices=["auto", "cpu"], default="auto")
    c.add_argument("--encoder", choices=["auto", "cpu", "nvenc", "amf", "qsv"], default="auto")
    c = commands.add_parser("hardware", help="Test GPU encoding with a real four-frame probe")
    c.add_argument("--size", type=dims, default=[1280, 720])
    c.add_argument("--fps", type=int, default=30)
    c.add_argument("--encoder", choices=["auto", "cpu", "nvenc", "amf", "qsv"], default="auto")
    c = commands.add_parser("edit", help="Open the local timeline for a trusted project")
    c.add_argument("project", nargs="?")
    c.add_argument("--no-browser", action="store_true")
    c = commands.add_parser("review", help="Check a local master with Cinetic review and tempo")
    c.add_argument("movie")
    c.add_argument("folder")
    c = commands.add_parser("export", help="Create a derivative with optional sidecar burn-in")
    c.add_argument("movie")
    c.add_argument("destination")
    c.add_argument("--size", type=dims)
    c.add_argument("--burn")
    c.add_argument("--fps", type=int)
    c = commands.add_parser("speak", help="Render plain text to WAV using a local stock SAPI voice")
    c.add_argument("textfile")
    c.add_argument("wav")
    c.add_argument("--language", choices=["zh", "en"], default="zh")
    c.add_argument("--rate", type=int, default=0)
    c = commands.add_parser("preview", help="Render silent motion studies from the style library")
    c.add_argument("movie")
    c.add_argument("--style", default="all")
    c.add_argument("--width", type=int, default=1280)
    c.add_argument("--fps", type=int, default=30)
    c.add_argument("--seconds", type=float, default=2.4)
    c.add_argument("--sheet")
    c.add_argument("--reduced", action="store_true")
    c = commands.add_parser("tool", help="Use a private runtime directly")
    c.add_argument(
        "name",
        choices=[
            "node",
            "npm",
            "npx",
            "sculta",
            "blender",
            "manim",
            "math-python",
            "skill-python",
            "cinetic",
            "remotion",
            "ffmpeg",
            "ffprobe",
            "latex",
            "dvisvgm",
        ],
    )
    c.add_argument("args", nargs=argparse.REMAINDER)
    a = parser.parse_args()
    match a.command:
        case "doctor":
            results = rt.doctor()
            if a.json:
                print(json.dumps(results, ensure_ascii=False, indent=2))
            else:
                for k, v in results.items():
                    print("[OK]" if v["ok"] else "[!!]", k, v.get("value", v.get("error")))
            return int(not all(t["ok"] for t in results.values()))
        case "design":
            print(
                json.dumps(
                    design.plan(rt.style(a.style), a.kind, a.reduced), ensure_ascii=False, indent=2
                )
            )
        case "skills":
            report = skill_inventory.inventory(rt.BASE)
            if a.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                for name, item in report["skills"].items():
                    print(
                        "[OK]" if item["available"] else "[!!]",
                        name,
                        item["last_action"],
                        item["path"] or item.get("detail", "missing"),
                    )
                print("Host capabilities (check in the host):", ", ".join(report["host_provided"]))
            return int(any(not v["available"] for v in report["skills"].values()))
        case "styles":
            if a.key and a.key not in ("auto", "16"):
                print(json.dumps(rt.style(a.key), ensure_ascii=False, indent=2))
            else:
                for s in rt.STYLES:
                    if s["index"] == 17:
                        print("16  auto         依照来源、目标与现有视觉语言选取起点")
                    print(
                        f"{s['index']:02}  {s['id']:12} {s['name']}  {s['mode']:12} {s['motion']}"
                    )
        case "init":
            initialize(a)
        case "render":
            engines.render(a.project, a.out, a.rebuild, a.jobs, a.device, a.encoder)
        case "hardware":
            import scheduler

            if not 1 <= a.fps <= 240:
                raise ValueError("Invalid fps")
            print(
                json.dumps(
                    scheduler.hardware(encoder=a.encoder, size=a.size, fps=a.fps),
                    ensure_ascii=False,
                    indent=2,
                )
            )
        case "edit":
            import editor

            editor.serve(a.project, a.no_browser)
        case "review":
            delivery.review(a.movie, a.folder)
        case "export":
            delivery.export(a.movie, a.destination, a.size, a.burn, a.fps)
        case "speak":
            delivery.speech(a.textfile, a.wav, a.language, a.rate)
        case "preview":
            import studies

            studies.preview(a)
        case "tool":
            if a.name == "remotion" and a.args == ["--version"]:
                print(
                    "@remotion/cli",
                    rt.read(rt.WEB / "node_modules/@remotion/cli/package.json")["version"],
                )
                return 0
            if a.name == "blender" and not rt.HAS_BLENDER:
                raise ValueError("Run Install.cmd to enable Blender.")
            cmd = {
                "sculta": [rt.SCULTA],
                "npx": [rt.NODE, rt.NODE.parent / "node_modules/npm/bin/npx-cli.js"],
                "cinetic": [sys.executable],
                "manim": [rt.MANIM, "-m", "manim"],
                "math-python": [rt.MANIM],
                "skill-python": [rt.MANIM],
                "blender": [rt.BLENDER],
                "node": [rt.NODE],
                "npm": [rt.NODE, rt.NODE.parent / "node_modules/npm/bin/npm-cli.js"],
                "remotion": [rt.NODE, rt.WEB / "node_modules/@remotion/cli/remotion-cli.js"],
            }.get(a.name, [a.name])
            env = dict(os.environ, NODE_PATH=str(rt.WEB / "node_modules"))
            rt.call([*cmd, *a.args], env=env)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.CalledProcessError) as exc:
        print("Video Director:", exc, file=sys.stderr)
        sys.exit(1)
