"""Prepare real 3D studies. Keep the encoded images out of the skill folder."""

import runtime as rt
import engines
import design


def plate(key, w, h, n, fps):
    spec = {"product3d": ("object.py", "blender"), "futuristic": ("web.js", "web")}
    spec["apple"] = ("dial.sculta", "sculta")
    if not rt.HAS_BLENDER:
        spec["product3d"] = spec["apple"]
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
        tokens=design.semantic_colors(rt.style(key)["palette"]),
        args={"samples": 10} if engine == "blender" else {},
        _device="auto",
        root=str(src.parent),
        deps=[],
    )
    folder = rt.BASE / "studies"
    folder.mkdir(parents=True, exist_ok=True)
    result = engines.cached_shot(dict(job, id="study-" + key), folder)
    return folder / (result["cache"] + ".mp4")
