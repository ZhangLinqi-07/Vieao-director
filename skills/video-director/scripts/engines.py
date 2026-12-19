"""Render local shots, cache validated intermediates, and assemble a frame-exact master."""

import hashlib, tempfile, sys, os, re, json, shutil
from fractions import Fraction
from pathlib import Path
import runtime as rt

import time
import subprocess
import scheduler
import models
import design

CODECS = scheduler.ENCODERS["cpu"] + scheduler.COLOR
FILES = {
    "cinetic": ".py",
    "manim": ".py",
    "blender": ".py",
    "sculta": ".sculta",
    "glb": ".glb",
    "remotion": (".tsx", ".ts", ".jsx", ".js"),
    "web": (".js", ".ts", ".jsx", ".tsx"),
    "clip": None,
    "still": None,
}


def relative(root, name):
    root = Path(root).resolve()
    p = (root / str(name)).resolve()
    if not p.is_relative_to(root):
        raise ValueError(f"Keep project files inside {root}: {name}")
    if not p.is_file():
        raise FileNotFoundError(p)
    return p


def validate(p, frames=None, w=None, h=None, fps=None, audio=None):
    info = rt.probe(p, True)
    v = rt.track(info)
    if not v:
        raise ValueError(f"No picture: {p}")
    a = rt.track(info, "audio")
    summary = {
        "width": v["width"],
        "height": v["height"],
        "fps": str(Fraction(v["avg_frame_rate"])),
        "frames": int(v["nb_read_frames"]),
        "seconds": float(v.get("duration") or info["format"]["duration"]),
        "audio": a["codec_name"] if a else None,
        "codec": v["codec_name"],
        "color": v.get("color_space"),
        "primaries": v.get("color_primaries"),
        "transfer": v.get("color_transfer"),
        "pixel_format": v["pix_fmt"],
    }
    if frames is not None:
        expected = dict(
            width=w,
            height=h,
            fps=str(fps),
            frames=frames,
            codec="h264",
            color="bt709",
            primaries="bt709",
            transfer="bt709",
            pixel_format="yuv420p",
        )
        if audio is not None:
            expected["audio"] = "aac" if audio else None
        bad = {k: (summary[k], val) for k, val in expected.items() if summary[k] != val}
        if abs(summary["seconds"] - frames / fps) > 0.51 / fps:
            bad["seconds"] = summary["seconds"]
        if bad:
            raise ValueError(f"{p.name} failed output checks: {bad}")
    return summary


def checked_jobs(root, project):
    root = Path(root).resolve()
    w, h = project["size"]
    f = project["fps"]
    if any(type(x) != int or x < 2 or x % 2 for x in (w, h)) or type(f) != int or not 1 <= f <= 240:
        raise ValueError("Use positive even pixel dimensions and an integer fps of 1..240.")
    if not project.get("shots"):
        raise ValueError("No shots yet. Add shots to project.json. See references/production.md.")
    used = set()
    for i, s in enumerate(project["shots"]):
        if type(s.get("frames")) != int or s["frames"] < 1:
            raise ValueError(f"Shot {i + 1} needs a positive frame count.")
        key = s.get("id", str(i + 1))
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", key) or key in used:
            raise ValueError(f"Unsafe or duplicate shot id {key}")
        used.add(key)
        file = relative(root, s["file"])
        engine = s["engine"]
        if engine not in FILES:
            raise ValueError(f"Unknown engine {engine}")
        if engine in models.ENGINES:
            models.check_args(s.get("args", {}))
        ex = FILES[engine]
        if ex and not file.name.lower().endswith(ex):
            raise ValueError(f"{engine} expects {ex}")
        look = rt.style(s.get("style", project["style"])).copy()
        look["palette"] = {**look["palette"], **project.get("palette", {}), **s.get("palette", {})}
        if not all(re.fullmatch("#[0-9A-Fa-f]{6}", c) for c in look["palette"].values()):
            raise ValueError("Palette entries must be #RRGGBB")
        job = dict(
            s,
            id=key,
            width=w,
            height=h,
            fps=f,
            file=str(file),
            look=look,
            tokens=design.semantic_colors(look["palette"]),
            root=str(root),
            reduced=bool(project.get("reduced", False)),
        )
        job["deps"] = [str(relative(root, a)) for a in s.get("deps", [])]
        if engine == "clip" and (
            "start" in s and (not isinstance(s["start"], (float, int)) or not 0 <= s["start"] < 1e8)
        ):
            raise ValueError("Invalid clip start")
        if "publicDir" in job:
            d = (root / job["publicDir"]).resolve()
            if (
                not d.is_dir()
                or not d.is_relative_to(root)
                or d == root
                or d.name in ("cache", "out")
            ):
                raise ValueError("publicDir must be a dedicated local assets directory")
            job["publicDir"] = str(d)
        yield job


def signature(job):
    digest = hashlib.sha256(json.dumps(job, sort_keys=True, ensure_ascii=False).encode())
    paths = [
        Path(job["file"]),
        *map(Path, job["deps"]),
        Path(__file__),
        rt.SCRIPTS / "runtime.py",
        rt.BASE / "versions.json",
    ]
    engine = job["engine"]
    if engine in models.ENGINES:
        paths.extend([rt.SCRIPTS / "turntable.js", rt.SCRIPTS / "models.py"])
    if engine in ("web", "remotion", *models.ENGINES):
        paths.extend([rt.SCRIPTS / "browser.cjs", rt.WEB / "package-lock.json"])
    if engine == "blender":
        paths.append(rt.SCRIPTS / "blender_runner.py")
    if engine == "cinetic":
        paths.extend([rt.SCRIPTS / "skia_runner.py", rt.CIN / "scripts/stage.py"])
    if job.get("publicDir"):
        paths.extend(sorted(p for p in Path(job["publicDir"]).rglob("*") if p.is_file()))
    for p in paths:
        if not p.exists():
            continue
        digest.update(str(p).encode())
        with p.open("rb") as fp:
            while b := fp.read(2**20):
                digest.update(b)
    return digest.hexdigest()[:22]


def generate(job, d):
    w, h, f, n = (job[k] for k in ("width", "height", "fps", "frames"))
    src = Path(job["file"])
    engine = job["engine"]
    conf = d / "config.json"
    if engine in models.ENGINES:
        job = models.prepare(job, d)
    rt.write(conf, job)
    raw = d / "input.mp4"
    images = d / "images"
    if engine in ("web", "blender", *models.ENGINES):
        images.mkdir()
    if engine == "cinetic":
        rt.call([sys.executable, rt.SCRIPTS / "skia_runner.py", conf, raw], cwd=src.parent)
    elif engine == "manim":
        env = dict(os.environ, VD_JOB=json.dumps(job, ensure_ascii=False), LC_ALL="C", LANG="C")
        env.pop("PYTHONPATH", None)
        # Some Kpathsea builds misread a non-ASCII Windows user profile.
        # Anchor paths to our disposable working directory, next to TinyTeX.
        with tempfile.TemporaryDirectory(dir=rt.BASE, prefix="math-") as mathdir:
            if os.name == "nt" and (rt.BASE / "tex/texmf-dist").is_dir():
                env.update(
                    TEXMFROOT="../tex",
                    TEXMFCNF="../tex;../tex/texmf-dist/web2c",
                    TEXFORMATS="../tex/texmf-var/web2c//",
                    TEXMF="{../tex/texmf-config,../tex/texmf-var,../tex/texmf-local,../tex/texmf-dist}",
                )
            rt.call(
                [
                    rt.MANIM,
                    "-m",
                    "manim",
                    "render",
                    "--disable_caching",
                    "-v",
                    "ERROR",
                    "--progress_bar",
                    "none",
                    "-r",
                    f"{w},{h}",
                    "--fps",
                    f,
                    "--format",
                    "mp4",
                    "--media_dir",
                    "media",
                    "-o",
                    "take",
                    src,
                    job.get("scene", "Film"),
                ],
                cwd=mathdir,
                env=env,
            )
            matches = list((Path(mathdir) / "media").rglob("take.mp4"))
            if len(matches) != 1:
                raise RuntimeError("Manim did not create a unique take.mp4")
            shutil.copyfile(matches[0], raw)
    elif engine == "blender":
        if not rt.HAS_BLENDER:
            raise ValueError(
                "This scene needs Blender. Run Install.cmd for a full installation. A .py scene cannot run as Sculta."
            )
        rt.call(
            [
                rt.BLENDER,
                "--background",
                "--quiet",
                "--factory-startup",
                "--disable-autoexec",
                "--threads",
                "4",
                "--python-exit-code",
                "1",
                "--python",
                rt.SCRIPTS / "blender_runner.py",
                "--",
                conf,
                images,
            ],
            cwd=d,
        )
    elif engine in ("remotion", "web", *models.ENGINES):
        rt.call(
            [rt.NODE, rt.SCRIPTS / "browser.cjs", conf, raw if engine == "remotion" else images],
            cwd=rt.WEB,
        )
    else:
        raw = src
    if engine in ("blender", "web", *models.ENGINES):
        inp = [
            "-framerate",
            f,
            "-start_number",
            int(engine == "blender"),
            "-i",
            images / "%06d.png",
        ]
    elif engine == "still":
        inp = ["-loop", "1", "-framerate", f, "-i", raw]
    else:
        inp = [*(["-ss", job["start"]] if engine == "clip" and job.get("start") else []), "-i", raw]
        if engine not in ("clip", "cinetic"):
            v = rt.track(rt.probe(raw, True))
            if int(v["nb_read_frames"]) != n or Fraction(v["avg_frame_rate"]) != f:
                raise ValueError(
                    f"{engine} rendered {v['nb_read_frames']} frames at {v['avg_frame_rate']}, expected {n} @ {f}"
                )
    target = d / "normalized.mp4"
    if engine == "cinetic":
        validate(raw, n, w, h, f, False)
        return raw
    # Preserve aspect. An intentional freeze or crop belongs in the source scene.
    vf = f"fps={f},scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2:out_color_matrix=bt709:out_range=tv,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x{job['look']['palette']['ground'][1:]},setsar=1,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
    rt.ff(*inp, "-map", "0:v:0", "-an", "-frames:v", n, "-vf", vf, *CODECS, target)
    validate(target, n, w, h, f, False)
    return target


def timecode(frame, fps):
    ms = round(frame * 1000 / fps)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def subtitles(jobs, fps):
    offset = 0
    records = []
    for job in jobs:
        end = offset + job["frames"]
        cues = job.get("cues", [])
        if job.get("caption"):
            if cues:
                raise ValueError("Choose one caption or a list of cues per shot.")
            cues = [dict(start=0, end=job["frames"], text=job["caption"])]
        prev = 0
        for cue in cues:
            a, b = cue["start"], cue["end"]
            text = cue["text"].replace("\r\n", "\n").replace("\r", "\n").strip()
            if (
                not all(type(x) == int for x in (a, b))
                or not prev <= a < b <= job["frames"]
                or not text
                or any(not line.strip() for line in text.split("\n"))
            ):
                raise ValueError(f"Invalid or overlapping subtitle in {job['id']}")
            records.append(
                f"{len(records) + 1}\n{timecode(offset + a, fps)} --> {timecode(offset + b, fps)}\n{text}\n"
            )
            prev = b
        offset = end
    return "\n".join(records)


def cached_shot(job, cache, rebuild=False, device="auto", only_cached=False):
    """Return a validated video, reusing only a complete artifact."""
    start = time.monotonic()
    accelerated = job["engine"] in ("blender", "web", "remotion", *models.ENGINES)
    job = dict(job, _device=device if accelerated else "cpu")
    key = signature(job)
    item = cache / (key + ".mp4")
    meta = cache / (key + ".json")
    if item.is_file() and not rebuild:
        try:
            validate(item, job["frames"], job["width"], job["height"], job["fps"], False)
            previous = rt.read(meta) if meta.is_file() else {}
            print(job["id"], job["engine"], "cached", flush=True)
            return dict(
                cache=key,
                cached=True,
                device=previous.get("device", "cache"),
                elapsed=round(time.monotonic() - start, 3),
            )
        except (ValueError, RuntimeError, KeyError, OSError):
            pass
    if only_cached:
        return None
    print(job["id"], job["engine"], "rendering", flush=True)
    for mode in ["auto", "cpu"] if accelerated and device == "auto" else [job["_device"]]:
        with tempfile.TemporaryDirectory(dir=cache, prefix="shot-") as folder:
            tmp = Path(folder)
            try:
                artifact = generate(dict(job, _device=mode), tmp)
            except (subprocess.CalledProcessError, ValueError, RuntimeError) as exc:
                if mode == "cpu":
                    raise RuntimeError(f"{job['id']} failed: {exc}") from exc
                print(f"{job['id']}: accelerated render failed, retrying on CPU", flush=True)
                continue
            marker = tmp / "device.txt"
            used = marker.read_text(encoding="utf-8") if marker.is_file() else "CPU"
            record = dict(
                cache=key, cached=False, device=used, elapsed=round(time.monotonic() - start, 3)
            )
            artifact.replace(item)
            rt.write(tmp / "report.json", record)
            (tmp / "report.json").replace(meta)
            return record


def encode_master(inputs, dest, n, w, h, f, audio, plan):
    preferred = plan["encoder"]
    for enc in [preferred, "cpu"] if preferred != "cpu" else ["cpu"]:
        try:
            rt.ff(*inputs, *scheduler.ENCODERS[enc], *scheduler.COLOR, dest)
            summary = validate(dest, n, w, h, f, bool(audio))
            rt.ff("-i", dest, "-f", "null", "-")
            plan["encoder"] = enc
            return summary
        except (subprocess.CalledProcessError, ValueError, RuntimeError) as exc:
            if enc == "cpu":
                raise
            plan["fallback"] = f"{enc} failed validation or encoding: {type(exc).__name__}"
            print(plan["fallback"], "retrying with libx264", flush=True)
            dest.unlink(missing_ok=True)


def render(root, out=None, rebuild=False, workers=0, device="auto", encoder="auto"):
    root = Path(root).resolve()
    project = rt.read(root / "project.json")
    jobs = list(checked_jobs(root, project))
    w, h = project["size"]
    f = project["fps"]
    n = sum(j["frames"] for j in jobs)
    subs = subtitles(jobs, f)
    out = Path(out).resolve() if out else root / "out" / "film.mp4"
    if out.suffix.lower() != ".mp4":
        raise ValueError("The master must be .mp4. Use export for other containers.")
    deliver = [out, out.with_suffix(".json")] + ([out.with_suffix(".srt")] if subs else [])
    if any(a.exists() for a in deliver):
        raise FileExistsError(f"Supply a new --out path. An output already exists for {out}")
    audio = relative(root, project["audio"]) if project.get("audio") else None
    if audio:
        meta = rt.probe(audio)
        if not rt.track(meta, "audio") or float(meta["format"]["duration"]) > n / f + 0.02:
            raise ValueError(
                "The audio needs an audio stream and must fit the cut. Edit the track or extend the picture."
            )
    cache = root / "cache"
    cache.mkdir(exist_ok=True)
    out.parent.mkdir(exist_ok=True, parents=True)
    plan = scheduler.hardware(device, encoder, (w, h), f)
    count = scheduler.worker_count(len(jobs), (w, h), workers, plan)
    plan["workers"] = count
    print(f"Workers: {count}  H.264: {plan['encoder']}  Device: {device}", flush=True)
    import threading

    progress_lock = threading.Lock()
    finished = 0

    def complete(job):
        nonlocal finished
        result = cached_shot(job, cache, rebuild, device)
        with progress_lock:
            finished += 1
            print(f"VD_PROGRESS {finished}/{len(jobs)} {count} {plan['encoder']}", flush=True)
        return result

    records = scheduler.schedule(jobs, count, complete)
    keys = [record["cache"] for record in records]
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="master-") as temp:
        tmp = Path(temp)
        dest = tmp / "film.mp4"
        # Cache filenames use digests only. Decode, then count by index to avoid duration rounding at cuts.
        with tempfile.TemporaryDirectory(dir=cache) as td:
            playlist = Path(td) / "timeline.ffconcat"
            playlist.write_text(
                "ffconcat version 1.0\n" + "".join(f"file '../{k}.mp4'\n" for k in keys),
                encoding="ascii",
            )
            ac = (
                [
                    "-i",
                    audio,
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-af",
                    f"apad,atrim=end={n / f:.10f},asetpts=PTS-STARTPTS",
                    "-ar",
                    48000,
                    "-ac",
                    2,
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                ]
                if audio
                else ["-map", "0:v:0", "-an"]
            )
            # FFmpeg 9.1 may restart setpts=N on incidental metadata changes.
            # All geometry, time bases and colour fields were validated above.
            inputs = [
                "-reinit_filter",
                "0",
                "-f",
                "concat",
                "-safe",
                0,
                "-i",
                playlist,
                *ac,
                "-vf",
                f"settb=1/{f},setpts=N",
                "-r",
                f,
                "-fps_mode",
                "cfr",
            ]
            summary = encode_master(inputs, dest, n, w, h, f, audio, plan)
        summary["hardware"] = plan
        summary["cuts"] = [
            dict(id=j["id"], engine=j["engine"], frames=j["frames"], **r)
            for j, r in zip(jobs, records)
        ]
        with dest.open("rb") as file:
            summary["sha256"] = hashlib.file_digest(file, "sha256").hexdigest()
        if subs:
            (tmp / "film.srt").write_text(subs, encoding="utf-8-sig")
        rt.write(tmp / "film.json", summary)
        for a in deliver:
            (tmp / ("film" + a.suffix)).rename(a)
    print(out, flush=True)
    return out
