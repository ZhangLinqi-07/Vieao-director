"""Validate local model data and generate one static mesh per animated take."""

import json
import math
from pathlib import Path
import struct
import runtime as rt

ENGINES = ("sculta", "glb")
# Browser transfer uses a single in-memory payload. External fetches are disabled.
MAX_GLB = 48 * 1024**2


def check_args(args):
    limits = {
        "start": (-3600, 3600),
        "turn": (-3600, 3600),
        "elevation": (1, 89),
        "endElevation": (1, 89),
        "zoom": (0.25, 3),
        "endZoom": (0.25, 3),
        "focus": (-2, 2),
    }

    def number(n, low, high):
        return type(n) in (float, int) and low <= n <= high and math.isfinite(n)

    if not isinstance(args, dict) or set(args) - {*limits, "lift", "liftMotion"}:
        raise ValueError("Invalid turntable options. See references/production.md")
    for key, bounds in limits.items():
        if key in args and not number(args[key], *bounds):
            raise ValueError(f"Invalid {key}, expected {bounds}")
    lift = args.get("lift", {})
    if not isinstance(lift, dict) or not all(
        isinstance(k, str) and number(v, -4, 4) for k, v in lift.items()
    ):
        raise ValueError("lift must map part names to offsets in model radii.")
    if args.get("liftMotion", "open") not in ("open", "close", "cycle"):
        raise ValueError("liftMotion must be open, close or cycle")


def check_glb(path):
    n = path.stat().st_size
    if n < 28 or n > MAX_GLB:
        raise ValueError("Expected a self-contained GLB, at most 48 MiB.")
    with path.open("rb") as f:
        magic, version, size, length, kind = struct.unpack("<4sIII4s", f.read(20))
        if (magic, version, size, kind) != (b"glTF", 2, n, b"JSON") or not 2 <= length <= n - 20:
            raise ValueError("Expected a GLB 2.0 with a JSON header.")
        data = json.loads(f.read(length))
    if not isinstance(data, dict) or not data.get("meshes"):
        raise ValueError("GLB contains no mesh.")
    for part in data.get("buffers", []) + data.get("images", []):
        if "uri" in part and not str(part["uri"]).startswith("data:"):
            raise ValueError(
                "External resources are unsupported. Embed textures and buffers in the GLB."
            )
    if set(data.get("extensionsRequired", [])) & {
        "KHR_draco_mesh_compression",
        "EXT_meshopt_compression",
        "KHR_texture_basisu",
    }:
        raise ValueError("Export an uncompressed GLB with embedded PNG/JPEG textures.")
    return data


def prepare(job, temp):
    src = Path(job["file"])
    if job["engine"] == "sculta":
        path = temp / "model.glb"
        rt.capture(
            [
                rt.SCULTA,
                "eval",
                "--strict",
                "--no-fs",
                "--scene",
                "--smooth",
                "34",
                "--out",
                path,
                src,
            ],
            cwd=temp,
            timeout=120,
        )
    else:
        path = src
    info = check_glb(path)
    required = set(job.get("args", {}).get("lift", {}))
    names = {part.get("name") for part in info.get("nodes", [])}
    if required - names:
        raise ValueError(
            "Model missing requested lift nodes: " + ", ".join(sorted(required - names))
        )
    return dict(job, _mesh=str(path), _entry=str(rt.SCRIPTS / "turntable.js"))
