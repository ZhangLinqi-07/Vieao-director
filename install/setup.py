"""Per-user installer. Runs under the checksum-pinned standalone Python."""

import argparse
from concurrent.futures import ThreadPoolExecutor, wait
import ctypes
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid
import winreg

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "skills"
DOWNLOADS = json.loads((HERE / "downloads.json").read_text())
VERSIONS = json.loads((HERE / "versions.json").read_text())
SYSTEM = Path(os.environ["SystemRoot"]) / "System32"
FONTS = dict(
    barlowcondensed="Barlow.ttf",
    ibmplexmono="PlexMono.ttf",
    spacegrotesk="SpaceGrotesk.ttf",
    fraunces="Fraunces.ttf",
    notosanssc="NotoSansSC.ttf",
)


def run(*args, cwd=None, env=None, timeout=1800):
    subprocess.run(list(map(str, args)), cwd=cwd, env=env, check=True, timeout=timeout)


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def fetch(cache, key):
    spec = DOWNLOADS[key]
    dest = cache / spec["file"]
    if dest.is_file() and digest(dest) == spec["sha256"]:
        print("  Cached", key)
        return dest
    part = dest.with_suffix(dest.suffix + ".part")
    print("  Downloading", key)
    for url in spec["urls"]:
        for attempt in range(2):
            try:
                run(
                    SYSTEM / "curl.exe",
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--connect-timeout",
                    "15",
                    "--max-time",
                    "3600",
                    "--speed-limit",
                    "4096",
                    "--speed-time",
                    "60",
                    "--header",
                    "Accept: " + spec.get("accept", "*/*"),
                    "-o",
                    part,
                    url,
                    timeout=3660,
                )
                if digest(part) == spec["sha256"]:
                    part.replace(dest)
                    print("  Verified", key)
                    return dest
                print("  SHA-256 mismatch:", key, url)
            except (subprocess.SubprocessError, OSError) as exc:
                print(" ", key, "attempt", attempt + 1, exc)
    raise RuntimeError(f"Cannot download {key}. Retry, or place the matching file at {dest}")


def replace_dir(source, destination):
    """Both paths live on the same volume. Restore the old copy on rename failure."""
    previous = destination.with_name(destination.name + ".previous-" + uuid.uuid4().hex)
    if destination.is_symlink() or destination.is_junction():
        raise ValueError(f"Refusing to replace a linked directory: {destination}")
    existed = destination.exists()
    if existed:
        destination.rename(previous)
    try:
        source.rename(destination)
    except BaseException:
        if existed:
            previous.rename(destination)
        raise
    if existed:
        shutil.rmtree(previous)


def unpack(root, archive, name, expected, repair):
    dest = root / name
    marker = dest / ".vd-build"
    sha = digest(archive)
    if not repair and (dest / expected).is_file() and marker.exists() and marker.read_text() == sha:
        return
    print("  Extracting", name)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        if name == "tex":
            subprocess.run(
                [archive, "-y"], cwd=temp, check=True, timeout=900, stdout=subprocess.DEVNULL
            )
        else:
            run(SYSTEM / "tar.exe", "-xf", archive, "-C", temp)
        folders = [d for d in Path(temp).iterdir() if d.is_dir() and (d / expected).is_file()]
        if len(folders) != 1:
            raise ValueError(f"Missing {expected} in {archive}")
        (folders[0] / ".vd-build").write_text(sha)
        replace_dir(folders[0], dest)


def setup_python(root, name, repair):
    venv = root / name
    python = venv / "Scripts/python.exe"
    requirements = HERE / (name + "-requirements.txt")
    marker = venv / ".vd-build"
    sha = digest(requirements) + VERSIONS["python"]
    if repair or not python.is_file() or not marker.is_file() or marker.read_text() != sha:
        run(sys.executable, "-I", "-m", "venv", venv)
        run(
            python,
            "-I",
            "-m",
            "pip",
            "--isolated",
            "--disable-pip-version-check",
            "install",
            "--cache-dir",
            root / "pip-cache",
            "--require-hashes",
            "--no-deps",
            "--only-binary=:all:",
            "--no-binary=srt",
            "--retries",
            "4",
            "--timeout",
            "90",
            "--progress-bar",
            "off",
            *(["--force-reinstall"] if repair else []),
            "-r",
            requirements,
        )
        run(python, "-I", "-m", "pip", "--isolated", "check")
        marker.write_text(sha)
    return python


def setup_web(root, repair):
    web = root / "web"
    node = root / "node/node.exe"
    marker = web / ".vd-build"
    sha = digest(HERE / "package-lock.json") + digest(HERE / "package.json")
    if (
        not repair
        and marker.is_file()
        and marker.read_text() == sha
        and (web / "node_modules/remotion").is_dir()
    ):
        return
    with tempfile.TemporaryDirectory(dir=root) as folder:
        staging = Path(folder) / "web"
        staging.mkdir()
        for name in ["package.json", "package-lock.json"]:
            shutil.copyfile(HERE / name, staging / name)
        run(
            node,
            node.parent / "node_modules/npm/bin/npm-cli.js",
            "ci",
            "--ignore-scripts",
            "--no-fund",
            "--no-audit",
            "--include=optional",
            "--cache",
            root / "npm-cache",
            "--registry=https://registry.npmjs.org",
            cwd=staging,
            env=dict(os.environ, PATH=str(node.parent) + os.pathsep + os.environ["PATH"]),
        )
        (staging / ".vd-build").write_text(sha)
        replace_dir(staging, web)


def setup_fonts(root, files, math_python, repair):
    for key, filename in FONTS.items():
        folder = root / "fonts" / key
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(files[key], folder / filename)
        shutil.copyfile(HERE / "licenses" / key / "OFL.txt", folder / "OFL.txt")
    folder = root / "fonts/notosanssc"
    for weight in (450, 720):
        out = folder / f"sc{weight}.ttf"
        if not out.is_file() or repair:
            run(
                math_python,
                "-I",
                "-m",
                "fontTools.varLib.instancer",
                "NotoSansSC.ttf",
                f"wght={weight}",
                "-o",
                out.name,
                "--quiet",
                cwd=folder,
            )


def put_path(folder):
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE
    ) as key:
        try:
            old, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            old, kind = "", winreg.REG_EXPAND_SZ
        target = os.path.normcase(str(folder))
        items = [
            s for s in old.split(";") if s and os.path.normcase(os.path.expandvars(s)) != target
        ]
        new = ";".join([str(folder), *items])
        if new != old:
            winreg.SetValueEx(key, "Path", 0, kind, new)
            ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 3000, None)


def same_tree(src, dest):
    def checksums(folder):
        return {
            p.relative_to(folder): digest(p)
            for p in folder.rglob("*")
            if p.is_file() and p.suffix != ".pyc" and "__pycache__" not in p.parts
        }

    return checksums(src) == checksums(dest)


def copy_skills(root, skills):
    skills.mkdir(parents=True, exist_ok=True)
    backup = root / "backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    for name in ("cinetic-studio", "video-director"):
        src, dest = SOURCE / name, skills / name
        if src.resolve() == dest.resolve():
            continue
        if (
            dest.is_symlink()
            or dest.is_junction()
            or (dest.exists() and not (dest / "SKILL.md").is_file())
        ):
            raise ValueError(f"Cannot safely update {dest}. Select another -SkillsDir.")
        if dest.is_dir() and same_tree(src, dest):
            print("  Already current:", name)
            continue
        with tempfile.TemporaryDirectory(dir=skills) as tmp:
            staging = Path(tmp) / name
            shutil.copytree(src, staging, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            if dest.exists():
                backup.mkdir(exist_ok=True, parents=True)
                shutil.copytree(dest, backup / name, symlinks=True)
                print("  Saved previous skill:", backup / name)
            replace_dir(staging, dest)
    bin_dir = root / "bin"
    bin_dir.mkdir(exist_ok=True)
    (root / "skills.json").write_text(json.dumps(str(skills)), encoding="ascii")
    for name in ["video-director", "cinetic-python"]:
        # Avoid embedding user names and machine-specific paths in batch files.
        lines = [
            "@echo off",
            "setlocal",
            'set "PYTHONPATH="',
            'set "PYTHONHOME="',
            'set "PYTHONUTF8=1"',
            'set "PYTHONNOUSERSITE=1"',
            'set "PYTHONDONTWRITEBYTECODE=1"',
            '"%~dp0..\\cinetic\\Scripts\\python.exe" -I -B -X utf8 "%~dp0..\\launch.py" '
            + name
            + " %*",
            "exit /b %errorlevel%",
        ]
        (bin_dir / (name + ".cmd")).write_text("\n".join(lines) + "\n", encoding="ascii")
    shutil.copyfile(HERE / "launch.py", root / "launch.py")
    return bin_dir


def main():
    root = args.root.resolve()
    skills = args.skills.resolve()
    cache = root / "downloads"
    print("[2/7] Fetching verified dependencies. Rerun to reuse this cache.")
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch, cache, k): k for k in DOWNLOADS}
        remaining = set(futures)
        while remaining:
            _, remaining = wait(remaining, timeout=30)
            if remaining:
                pending = ", ".join(sorted(futures[f] for f in remaining))
                print(
                    f"  Waiting for {pending} ({len(futures) - len(remaining)}/{len(futures)} finished)"
                )
        files = {name: f.result() for f, name in futures.items()}
    print("[3/7] Portable tools")
    for key, expected in [
        ("ffmpeg", "bin/ffmpeg.exe"),
        ("node", "node.exe"),
        ("browser", "chrome-headless-shell.exe"),
        ("blender", "blender.exe"),
        ("tex", "bin/windows/latex.exe"),
    ]:
        unpack(root, files[key], key, expected, args.repair)
    if args.repair or not (root / "tex/bin/windows/dvisvgm.exe").exists():
        run(SYSTEM / "tar.exe", "-xf", files["dvisvgm"], "-C", root / "tex")
    shutil.copyfile(HERE / "versions.json", root / "versions.json")
    # On a clean Windows profile some Python extension modules need the C++
    # runtime. Use a private copy from the verified x64 browser when missing.
    if not (SYSTEM / "msvcp140.dll").exists():
        for filename in ("msvcp140.dll", "msvcp140_atomic_wait.dll"):
            shutil.copyfile(root / "browser" / filename, root / "python" / filename)
    print("[4/7] Isolated Cinetic and Manim environments")
    python = setup_python(root, "cinetic", args.repair)
    math_python = setup_python(root, "manim", args.repair)
    print("[5/7] Fonts, React, Remotion and WebGL")
    setup_fonts(root, files, math_python, args.repair)
    setup_web(root, args.repair)
    print("[6/7] Preflight")
    env = dict(
        os.environ,
        VIDEO_DIRECTOR_HOME=str(root),
        CINETIC_STUDIO=str(SOURCE / "cinetic-studio"),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH="",
        PYTHONNOUSERSITE="1",
    )
    env.pop("VD_BROWSER", None)
    cli = [python, SOURCE / "video-director/scripts/director.py"]
    run(*cli, "doctor", env=env)
    if args.test_render:
        with tempfile.TemporaryDirectory(dir=root) as temp:
            run(*cli, "init", temp, "--example", "--size", "640x360", "--fps", 12, env=env)
            run(*cli, "render", temp, env=env)
            run(*cli, "review", Path(temp) / "out/film.mp4", Path(temp) / "review/test", env=env)
    print("[7/7] Installing both skills and launchers")
    bin_dir = copy_skills(root, skills)
    run(python, "-I", "-B", "-X", "utf8", root / "launch.py", "video-director", "hardware", env=env)
    if not args.no_path:
        put_path(bin_dir)
    print(
        'Ready. Run the CLI below with "edit" to open the timeline.'
        if args.no_path
        else "Ready. Open Timeline.cmd, or start a new terminal and run video-director doctor."
    )
    print("CLI:", bin_dir / "video-director.cmd")
    print("Skills:", skills)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--skills", type=Path, required=True)
    parser.add_argument("--no-path", action="store_true")
    parser.add_argument("--repair", action="store_true")
    parser.add_argument("--test-render", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    main()
