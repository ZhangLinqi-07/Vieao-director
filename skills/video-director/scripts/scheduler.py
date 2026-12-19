"""Probe real codecs and schedule independent shot processes with bounded resources."""

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import ctypes
import os
import re
import subprocess
import tempfile
from pathlib import Path

import runtime as rt

ENCODERS = {
    "nvenc": ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "16", "-b:v", "0"],
    "qsv": ["-c:v", "h264_qsv", "-preset", "medium", "-global_quality", "16"],
    "amf": ["-c:v", "h264_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", "15", "-qp_p", "16"],
    "cpu": ["-c:v", "libx264", "-threads", "4", "-preset", "fast", "-crf", "15"],
}
COLOR = [
    "-pix_fmt",
    "yuv420p",
    "-color_range",
    "tv",
    "-colorspace",
    "bt709",
    "-color_trc",
    "bt709",
    "-color_primaries",
    "bt709",
    "-movflags",
    "+faststart",
]


def adapters():
    if os.name != "nt":
        return []
    try:
        output = rt.capture(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "[Console]::OutputEncoding=[Text.UTF8Encoding]::new();"
                "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name",
            ],
            timeout=8,
        )
        return [name.strip() for name in output.splitlines() if name.strip()]
    except (subprocess.SubprocessError, OSError, RuntimeError):
        return []


def available_mb():
    if os.name == "nt":

        class Memory(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_uint32),
                ("load", ctypes.c_uint32),
                ("total", ctypes.c_uint64),
                ("available", ctypes.c_uint64),
                ("rest", ctypes.c_uint64 * 5),
            ]

        mem = Memory()
        mem.length = ctypes.sizeof(mem)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            return mem.available // 1048576
    return 4096


def probe(key, w, h, fps):
    """The encoder list alone cannot prove a supported GPU, driver or frame size."""
    with tempfile.TemporaryDirectory(prefix="vd-codec-") as folder:
        target = Path(folder) / "test.mp4"
        rt.capture(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-f",
                "lavfi",
                "-i",
                f"color=c=red:s={w}x{h}:r={fps}",
                "-frames:v",
                "4",
                *ENCODERS[key],
                *COLOR,
                target,
            ],
            timeout=18,
        )
        stream = rt.track(rt.probe(target, True))
        if (
            not stream
            or stream.get("codec_name") != "h264"
            or int(stream.get("nb_read_frames", 0)) != 4
        ):
            raise ValueError("Encoder returned an incomplete probe.")


def hardware(device="auto", encoder="auto", size=(1280, 720), fps=30):
    if device not in ("cpu", "auto") or encoder not in ("auto", *ENCODERS):
        raise ValueError("Invalid accelerator selection")
    if device == "cpu" and encoder not in ("cpu", "auto"):
        raise ValueError("A hardware encoder conflicts with --device cpu.")
    names = adapters() if device == "auto" else []
    info = dict(
        adapters=names,
        cpu_threads=os.cpu_count() or 1,
        available_mb=available_mb(),
        device=device,
        encoder="cpu",
        probes={},
    )
    if device == "cpu" or encoder == "cpu":
        return info
    result = rt.capture(["ffmpeg", "-hide_banner", "-encoders"], timeout=12)
    candidates = ["nvenc", "amf", "qsv"]
    vendors = {"nvenc": "nvidia", "amf": "amd|radeon", "qsv": "intel"}
    candidates.sort(key=lambda k: not re.search(vendors[k], " ".join(names), re.I))
    for key in candidates if encoder == "auto" else [encoder]:
        if ENCODERS[key][1] not in result:
            info["probes"][key] = "not built into ffmpeg"
            continue
        try:
            probe(key, *size, fps)
            info["encoder"] = key
            info["probes"][key] = "ok"
            break
        except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as exc:
            info["probes"][key] = str(exc)[-360:]
    return info


def worker_count(n, size, requested, hardware):
    if type(requested) is not int or not 0 <= requested <= 32:
        raise ValueError("Use --jobs 1..32, or 0 for auto.")
    w, h = size
    reserve = max(1152, int(w * h * 0.00075))
    by_memory = max(1, (hardware["available_mb"] - 1024) // reserve)
    default = max(1, min(4, hardware["cpu_threads"] // 3, by_memory))
    return max(1, min(n, requested or default))


def schedule(jobs, workers, render_one):
    """Run one heavy 3D job, at most two browsers and one Manim job at once.

    Only isolated caches are written by workers. Manim's TeX tree and Blender's
    GPU can be shared across jobs, so serialize those classes independently.
    """

    def group(job):
        return "browser" if job["engine"] in ("web", "remotion", "sculta", "glb") else job["engine"]

    limits = dict(blender=1, browser=2, manim=1)
    remaining = list(range(len(jobs)))
    results = [None] * len(jobs)
    active = {}
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="shot") as pool:
        while remaining or active:
            for i in list(remaining):
                if len(active) >= workers:
                    break
                kind = group(jobs[i])
                if sum(group(jobs[j]) == kind for j in active.values()) >= limits.get(
                    kind, workers
                ):
                    continue
                remaining.remove(i)
                active[pool.submit(render_one, jobs[i])] = i
            done = wait(active, return_when=FIRST_COMPLETED).done
            for future in done:
                index = active.pop(future)
                try:
                    results[index] = future.result()
                except BaseException:
                    for f in active:
                        f.cancel()
                    raise
    return results
