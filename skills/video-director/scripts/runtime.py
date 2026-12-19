"""Resolve the private Windows runtimes. No registry changes or installs at run time."""

from pathlib import Path
import os, json, subprocess as sp, sys, re
from importlib import import_module

SCRIPTS = Path(__file__).resolve().parent
SKILL = SCRIPTS.parent
HOME = Path.home()
BASE = Path(
    os.getenv("VIDEO_DIRECTOR_HOME", Path(os.environ.get("LOCALAPPDATA", HOME)) / "VideoDirector")
)
CIN = Path(os.getenv("CINETIC_STUDIO", SKILL.parent / "cinetic-studio"))
WEB = BASE / "web"


def portable(name, legacy):
    p = BASE / name
    return p if p.exists() else BASE / legacy


NODE = portable("node", "node-v24.24.0-win-x64") / "node.exe"
BLENDER = portable("blender", "blender-4.5.18-windows-x64") / "blender.exe"
SCULTA = BASE / "sculta/sculta.exe"
FEATURES = (
    json.loads((BASE / "features.json").read_bytes()) if (BASE / "features.json").is_file() else {}
)
BLENDER_ENABLED = FEATURES.get("blender", True)
HAS_BLENDER = BLENDER_ENABLED and BLENDER.is_file()
MANIM = BASE / "manim" / "Scripts" / "python.exe"
TEX = BASE / "tex" / "bin" / "windows"
FFBIN = (
    Path(os.environ.get("LOCALAPPDATA", HOME))
    / "Cinetic"
    / "v3"
    / "ffmpeg-9.0.2-essentials_build"
    / "bin"
)
if (BASE / "ffmpeg/bin/ffmpeg.exe").is_file():
    FFBIN = BASE / "ffmpeg/bin"
CHROME = next(
    iter(sorted((WEB / "node_modules" / ".remotion").rglob("chrome-headless-shell.exe"))), None
)
if (BASE / "browser/chrome-headless-shell.exe").is_file():
    CHROME = BASE / "browser/chrome-headless-shell.exe"
BUNDLED_CHROME = next(
    (BASE / "browser").glob(
        "chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe"
    ),
    None,
)
if BUNDLED_CHROME:
    CHROME = BUNDLED_CHROME
EDGE = (
    Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"))
    / "Microsoft/Edge/Application/msedge.exe"
)
BROWSER = Path(os.environ.get("VD_BROWSER", CHROME or EDGE))
os.environ.update(
    PYTHONUTF8="1",
    PYTHONDONTWRITEBYTECODE="1",
    VD_HOME=str(BASE),
    CINETIC_STUDIO=str(CIN),
    VD_BROWSER=str(BROWSER),
    PLAYWRIGHT_BROWSERS_PATH=str(BASE / "browser"),
    PATH=os.pathsep.join(
        map(
            str,
            [
                FFBIN,
                SCULTA.parent,
                TEX,
                NODE.parent,
                WEB / "node_modules" / ".bin",
                *([BLENDER.parent] if HAS_BLENDER else []),
                MANIM.parent,
                os.environ["PATH"],
            ],
        )
    ),
)
sys.path.insert(0, str(CIN / "scripts"))


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def write(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def call(args, cwd=None, echo=False, timeout=None, env=None):
    a = list(map(str, args))
    if echo:
        print(sp.list2cmdline(a), flush=True)
    return sp.run(a, cwd=cwd, check=True, timeout=timeout, env=env)


def capture(args, **kw):
    a = list(map(str, args))
    r = sp.run(a, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode:
        raise RuntimeError(f"{a[0]} failed ({r.returncode})\n{(r.stdout + r.stderr)[-1800:]}")
    return r.stdout.strip()


def ff(*args, cwd=None):
    call(
        ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-xerror", "-n", *args],
        cwd=cwd,
    )


def probe(path, count=False):
    return json.loads(
        capture(
            [
                "ffprobe",
                "-v",
                "error",
                *(["-count_frames"] if count else []),
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                path,
            ]
        )
    )


def track(info, kind="video"):
    return next(
        (
            v
            for v in info["streams"]
            if v.get("codec_type") == kind and not v.get("disposition", {}).get("attached_pic")
        ),
        None,
    )


STYLES = read(SKILL / "references/styles.json")


def style(key):
    key = str(key).strip().lower()
    for s in STYLES:
        if str(key).lower() in (
            s["id"],
            str(s["index"]),
            f"{s['index']:02d}",
            s["name"],
            *s.get("aliases", ()),
        ):
            return s
    raise ValueError(f"Unknown style {key!r}. Use styles for IDs.")


def doctor():
    results = {}

    def check(k, fn):
        try:
            value = fn()
            if not value:
                raise ValueError("not found")
            results[k] = {"ok": True, "value": str(value)}
        except Exception as e:
            results[k] = {"ok": False, "error": str(e)[:450]}

    def cmd(*args):
        return capture(args, timeout=75).splitlines()[0]

    def studio():
        for module in (
            "stage",
            "fx",
            "review",
            "tempo",
            "lettering",
            "kinetic",
            "skia",
            "cv2",
            "numpy",
            "scipy",
            "uharfbuzz",
        ):
            import_module(module)
        assert (CIN / "SKILL.md").is_file() and "# Cinetic v3" in (CIN / "SKILL.md").read_text(
            encoding="utf-8"
        )
        return f"v3 • {CIN}"

    check("Cinetic", studio)
    check("Python", lambda: sys.version.split()[0])
    check("FFmpeg", lambda: cmd("ffmpeg", "-version"))
    check(
        "libx264",
        lambda: (
            re.search(r"\blibx264\b", capture(["ffmpeg", "-v", "error", "-encoders"])) and "H.264"
        ),
    )
    check("ffprobe", lambda: cmd("ffprobe", "-version"))
    if BLENDER_ENABLED:
        check("Blender", lambda: cmd(BLENDER, "--version"))
    check("Sculta", lambda: cmd(SCULTA, "--version"))
    check(
        "Skill tools",
        lambda: cmd(
            MANIM,
            "-I",
            "-c",
            "import pptx,docx,openpyxl,pdfplumber,pypdf,reportlab,pymupdf,openai,playwright.sync_api,soundfile,cv2;"
            "print('PPTX, DOCX, XLSX, PDF, OpenAI SDK, Playwright, audio and OpenCV')",
        ),
    )
    check("Manim", lambda: cmd(MANIM, "-c", "import manim;print(manim.__version__)"))
    for name in ["latex", "dvisvgm"]:
        check(name, lambda: cmd(name, "--version"))
    check("Node", lambda: cmd(NODE, "-v"))
    for name in [
        "@remotion/cli",
        "@remotion/renderer",
        "@remotion/bundler",
        "remotion",
        "react",
        "react-dom",
        "three",
        "gsap",
        "d3",
        "esbuild",
        "playwright-core",
    ]:
        check(name, lambda: read(WEB / "node_modules" / name / "package.json")["version"])
    check("Chromium", lambda: BROWSER.is_file() and BROWSER)
    check(
        "CJK",
        lambda: (
            "Microsoft YaHei"
            if (Path(os.environ.get("SystemRoot", "C:/Windows")) / "Fonts/msyh.ttc").is_file()
            else ((BASE / "fonts/notosanssc/sc450.ttf").is_file() and "Noto Sans SC")
        ),
    )

    def typography():
        import skia

        names = [
            "spacegrotesk/SpaceGrotesk.ttf",
            "barlowcondensed/Barlow.ttf",
            "ibmplexmono/PlexMono.ttf",
            "fraunces/Fraunces.ttf",
            "notosanssc/sc450.ttf",
            "notosanssc/sc720.ttf",
        ]
        for name in names:
            path = BASE / "fonts" / name
            face = skia.Typeface.MakeFromFile(str(path))
            if not face or not all(
                face.unicharsToGlyphs(
                    [ord(x) for x in ("动画" if name.startswith("noto") else "Aa9")]
                )
            ):
                raise ValueError(name)
        return f"{len(names)} local font faces"

    check("Preview typography", typography)
    check(
        "styles",
        lambda: (
            len(STYLES)
            if len(set(s["id"] for s in STYLES)) == len(STYLES) and style("apple")
            else None
        ),
    )
    return results
