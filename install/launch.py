"""Relocatable command shim for the isolated install."""

import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent
skills = Path(json.loads((root / "skills.json").read_text(encoding="ascii")))
cinetic = skills / "cinetic-studio"
os.environ.update(
    VIDEO_DIRECTOR_HOME=str(root),
    CINETIC_STUDIO=str(cinetic),
    PYTHONPATH=str(cinetic / "scripts"),
    PYTHONNOUSERSITE="1",
    PYTHONDONTWRITEBYTECODE="1",
    PYTHONUTF8="1",
    PATH=os.pathsep.join([str(root / "ffmpeg/bin"), os.environ["PATH"]]),
)
entry = [sys.executable, "-B", "-X", "utf8"]
if sys.argv[1] == "video-director":
    entry.append(str(skills / "video-director/scripts/director.py"))
try:
    sys.exit(subprocess.call([*entry, *sys.argv[2:]]))
except KeyboardInterrupt:
    sys.exit(130)
