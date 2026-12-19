"""Background Blender driver for a trusted project build(scene,job) function."""

import json, runpy, sys
from pathlib import Path
import bpy

config, frames = sys.argv[sys.argv.index("--") + 1 :]
job = json.loads(Path(config).read_text(encoding="utf-8"))
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 12
scene.cycles.use_denoising = True
sys.path.insert(0, str(Path(job["file"]).parent))
runpy.run_path(job["file"])["build"](scene, job)
device = "CPU"
if scene.render.engine == "CYCLES":
    scene.cycles.device = "CPU"
    if job.get("_device") == "auto":
        preferences = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
            try:
                preferences.compute_device_type = backend
                preferences.refresh_devices()
                devices = list(preferences.devices)
                if not any(d.type == backend for d in devices):
                    continue
                for dev in devices:
                    dev.use = dev.type == backend
                scene.cycles.device = "GPU"
                device = backend
                break
            except (TypeError, RuntimeError, ValueError, AttributeError):
                continue
Path(config).with_name("device.txt").write_text(device, encoding="ascii")
print("Video Director / Cycles:", device, flush=True)
if scene.camera is None:
    raise ValueError("Set scene.camera inside build().")
scene.render.resolution_x = job["width"]
scene.render.resolution_y = job["height"]
scene.render.resolution_percentage = 100
scene.render.fps = job["fps"]
scene.render.fps_base = 1
scene.frame_start = 1
scene.frame_end = job["frames"]
scene.render.filepath = str(Path(frames) / "######")
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.use_file_extension = True
bpy.ops.render.render(animation=True)
