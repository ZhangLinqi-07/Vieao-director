"""Optional online smoke test. Run with cinetic-python after a successful installation."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "install"))
from companions import extended

SYSTEM = Path(os.environ["SystemRoot"])
HOME = Path(os.environ["VIDEO_DIRECTOR_HOME"]).resolve()
TEX_PROOF = (
    "tex/texmf-dist/tex/generic/pgf/frontendlayer/tikz/libraries/datavisualization/"
    "tikzlibrarydatavisualization.formats.functions.code.tex"
)


def copy_downloads(cache):
    """Reuse downloads only. All executables and environments are freshly installed."""
    specs = json.loads((REPO / "install/downloads.json").read_bytes())
    files = [s["file"] for k, s in specs.items() if k != "blender"]
    lock = json.loads((REPO / "install/skills.lock.json").read_bytes())
    for item in lock["sources"]:
        files.append(
            "skills/" + item["repo"].replace("/", "-") + "-" + item["commit"][:12] + ".zip"
        )
    for name in ["py.tar.gz", *files]:
        src = HOME / "downloads" / name
        dst = cache / name
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
    for dirname in ("pip-cache", "npm-cache"):
        if (HOME / dirname).is_dir():
            shutil.copytree(
                extended(HOME / dirname), extended(cache.parent / dirname), symlinks=True
            )


def check(tmp):
    profile = tmp / "换机 测试"
    install = Path("Local/VideoDirector/studio-v1")
    if len(str(profile / install)) < 111:
        profile = profile / ("x" * max(1, 110 - len(str(profile / install))))
    root = profile / install
    for name in ("Local", "Roaming", "Temp"):
        (profile / name).mkdir(parents=True, exist_ok=True)
    target = profile / ".codex/skills"
    known = {}
    for name in ("screenshot", "speech", "imagegen", "transcribe"):
        base = target / ".system" if name == "imagegen" else profile / ".agents/skills"
        file = base / name / "SKILL.md"
        file.parent.mkdir(parents=True)
        file.write_bytes(f"---\nname: {name}\n---\nLocal user copy.\n".encode())
        known[name] = (file, file.stat().st_mtime_ns, file.read_bytes())
    copy_downloads(root / "downloads")
    env = dict(os.environ)
    for key in (
        "CODEX_HOME",
        "PYTHONPATH",
        "PYTHONHOME",
        "VIDEO_DIRECTOR_HOME",
        "CINETIC_STUDIO",
        "VD_BROWSER",
        "VD_HOME",
        "VIRTUAL_ENV",
        "CONDA_PREFIX",
        "NODE_PATH",
        "PLAYWRIGHT_BROWSERS_PATH",
    ):
        env.pop(key, None)
    env.update(
        LOCALAPPDATA=str(profile / "Local"),
        APPDATA=str(profile / "Roaming"),
        TMP=str(profile / "Temp"),
        TEMP=str(profile / "Temp"),
        HOME=str(profile),
        USERPROFILE=str(profile),
        VD_NO_PAUSE="1",
        PYTHONUTF8="1",
        PSModuleAnalysisCachePath=str(profile / "Local/modules"),
        PATH=os.pathsep.join(
            str(p)
            for p in (
                SYSTEM / "System32",
                SYSTEM,
                SYSTEM / "System32/Wbem",
                SYSTEM / "System32/WindowsPowerShell/v1.0",
            )
        ),
    )

    def run(*args, read=False):
        return subprocess.run(
            [SYSTEM / "System32/cmd.exe", "/d", "/c", *args],
            cwd=root / "bin" if read else REPO,
            env=env,
            check=True,
            timeout=7200,
            stdout=subprocess.PIPE if read else None,
        ).stdout

    print("Testing on a clean profile. Install path length:", len(str(root)), flush=True)
    run("Install-Light.cmd", "-NoPath", "-TestRender")
    assert not (root / "blender").exists() and (root / TEX_PROOF).is_file()
    report = json.loads((root / "skill-report.json").read_bytes())
    assert Path(report["destination"]) == target
    items = report["skills"]
    assert {name for name, item in items.items() if item["action"] == "skipped"} == set(known)
    assert sum(item["action"] == "installed" for item in items.values()) == 15
    assert len(items) == 19
    design = json.loads(run("video-director.cmd", "design", "apple", read=True))
    assert design["profile"]["matched"]
    assert all(v["available"] and v["references"] for v in design["skills"].values())
    run("Install-Skills.cmd", "-NoPath")
    state = json.loads(run("video-director.cmd", "skills", "--json", read=True))["skills"]
    assert len(state) == 19
    assert all(v["available"] and v["last_action"] == "skipped" for v in state.values())
    for name, (file, mtime, content) in known.items():
        assert file.stat().st_mtime_ns == mtime and file.read_bytes() == content
        assert Path(state[name]["path"]) == file.parent
    print("PASS long Chinese path / clean runtime / 4 kept + 15 added / rerun skipped all 19")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=extended(HOME.parent), prefix="vd-test-") as temp:
        check(HOME.parent / Path(temp).name)
