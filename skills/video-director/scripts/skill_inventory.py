"""Locate Codex skills without executing them, including aliases and linked folders."""

import json
import os
import re
from pathlib import Path

CORE = ("video-director", "cinetic-studio")
HOST = (
    "computer-use",
    "GitHub",
    "documents",
    "Spreadsheets",
    "Presentations",
    "visualize",
    "video-understanding",
    "Zotero",
)


def roots(target=None):
    home = Path.home()
    codex = Path(os.environ.get("CODEX_HOME") or home / ".codex") / "skills"
    normal = home / ".codex/skills"
    locations = [Path(target)] if target else []
    locations.extend([codex, home / ".agents/skills", normal])
    return list(dict.fromkeys(p for parent in locations for p in (parent, parent / ".system")))


def declared(file):
    """Read only the simple scalar 'name' at the top of a SKILL.md."""
    try:
        with file.open("r", encoding="utf-8-sig", errors="replace") as f:
            lines = f.read(16384).splitlines()
        if lines and lines[0].strip() == "---":
            for line in lines[1:]:
                if line.strip() == "---":
                    break
                match = re.fullmatch(r"""name:\s*['"]?([\w.-]+)['"]?\s*(?:#.*)?""", line)
                if match:
                    return match[1].lower()
    except OSError:
        pass
    return None


def discover(locations):
    known = {}
    for base in locations:
        if not base.is_dir():
            continue
        for folder in sorted(base.iterdir()):
            entry = folder / "SKILL.md"
            if folder.name.startswith(".") or not entry.is_file():
                continue
            name = declared(entry)
            if name:
                known.setdefault(name, folder)
            # Also preserve existing skills without standardized frontmatter.
            known.setdefault(folder.name.lower(), folder)
    return known


def current(base):
    report = Path(base) / "skill-report.json"
    previous = json.loads(report.read_bytes()) if report.is_file() else {}
    known = discover(roots(previous.get("destination")))
    return previous, known


def inventory(base):
    previous, known = current(base)
    records = previous.get("skills", {})
    if not records:
        records = dict.fromkeys(CORE, {})
    return {
        "skills": {
            name: {
                "available": name in known,
                "path": str(known[name]) if name in known else None,
                "last_action": item.get("action", "unknown"),
                **({"detail": item["detail"]} if item.get("detail") else {}),
            }
            for name, item in records.items()
        },
        "host_provided": list(HOST),
    }
