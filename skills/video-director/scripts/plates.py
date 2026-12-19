"""Prepare two real 3D studies. Keep the encoded images out of the skill folder."""

import runtime as rt
import engines, hashlib, tempfile
from pathlib import Path


def plate(key, w, h, n, fps):
    spec = {"product3d": ("object.py", "blender"), "futuristic": ("web.js", "web")}
    file, engine = spec[key]
    src = rt.SKILL / "assets" / file
    job = dict(
        file=str(src),
        engine=engine,
        frames=n,
        fps=fps,
        width=w,
        height=h,
        look=rt.style(key),
        args={"samples": 10},
        root=str(src.parent),
        deps=[],
    )
    folder = rt.BASE / "studies"
    folder.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(
        src.read_bytes() + str((job["look"], w, h, n, fps, job["args"])).encode()
    ).hexdigest()[:20]
    target = folder / (digest + ".mp4")
    if target.is_file():
        try:
            engines.validate(target, n, w, h, fps, False)
            return target
        except (ValueError, RuntimeError, KeyError):
            pass
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        movie = engines.generate(job, Path(temp))
        movie.replace(target)
    return target
