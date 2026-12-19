"""Cinetic v3 frame contract with optional Skia convenience wrapper."""

import sys, runpy, json
from pathlib import Path
import runtime  # noqa: F401  # Resolves the companion studio before importing stage.
import numpy as np
import skia
import stage


def main():
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    w, h = job["width"], job["height"]
    sys.path.insert(0, str(Path(job["file"]).parent))
    scene = runpy.run_path(job["file"])
    if "create" in scene:
        frame = scene["create"](job)
    else:
        draw = scene["draw"]
        surface = skia.Surface(w, h)

        def frame(t, i):
            canvas = surface.getCanvas()
            canvas.save()
            canvas.clear(0xFF000000 | int(job["look"]["palette"]["ground"][1:], 16))
            draw(canvas, t, i, job)
            canvas.restore()
            return np.ascontiguousarray(
                surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, :3]
            )

    stage.render(
        frame,
        sys.argv[2],
        job["frames"] / job["fps"],
        width=w,
        height=h,
        fps=job["fps"],
        threads=4,
        samples=job.get("samples", 1),
        crf=14,
    )


if __name__ == "__main__":
    main()
