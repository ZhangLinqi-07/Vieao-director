"""Relocatable command shim for the isolated install."""

import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent
skills = root / "runtime-skills"
cinetic = skills / "cinetic-studio"
os.environ.update(
    VIDEO_DIRECTOR_HOME=str(root),
    CINETIC_STUDIO=str(cinetic),
    PYTHONPATH=str(cinetic / "scripts"),
    PLAYWRIGHT_BROWSERS_PATH=str(root / "browser"),
    PYTHONNOUSERSITE="1",
    PYTHONDONTWRITEBYTECODE="1",
    PYTHONUTF8="1",
    PATH=os.pathsep.join(
        [str(root / "ffmpeg/bin"), str(root / "node"), str(root / "sculta"), os.environ["PATH"]]
    ),
)
entry = [sys.executable, "-B", "-X", "utf8"]
if sys.argv[1] == "video-director":
    entry.append(str(skills / "video-director/scripts/director.py"))
elif sys.argv[1] == "skill-python":
    entry[0] = str(root / "manim/Scripts/python.exe")
    os.environ.pop("PYTHONPATH", None)
    os.environ["PATH"] = str(Path(entry[0]).parent) + os.pathsep + os.environ["PATH"]
try:
    sys.exit(subprocess.call([*entry, *sys.argv[2:]]))
except KeyboardInterrupt:
    sys.exit(130)
