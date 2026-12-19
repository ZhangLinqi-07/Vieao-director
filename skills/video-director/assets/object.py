"""Cycles sample. millimetre-like stacked annuli with coordinated lateral separation."""

import bpy, math
from mathutils import Vector


def build(scene, job):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene.world.color = (0.008, 0.012, 0.020)
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.024, 0.033, 0.051, 1)
    scene.cycles.samples = job.get("args", {}).get("samples", 8)

    def material(name, c, metal):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*c, 1)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = 0.24
        return m

    gold = material("Copper", (0.86, 0.28, 0.075), 0.70)
    ice = material("Aluminium", (0.56, 0.69, 0.8), 0.78)
    for k in range(-2, 3):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=1.16, minor_radius=0.155, major_segments=88, minor_segments=24
        )
        obj = bpy.context.object
        obj.data.materials.append(gold if k == 0 else ice)
        bpy.ops.object.shade_smooth()
        for frame in range(1, job["frames"] + 1):
            t = (frame - 1) / max(1, job["frames"] - 1)
            e = math.sin(math.pi * t) ** 2
            obj.location = (k * 0.25 * e, 0, k * (0.32 + 0.44 * e))
            obj.rotation_euler = (0.09 * k * e, 0.07 * k * e, 0)
            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)

    def aim(ob):
        ob.rotation_euler = (-Vector(ob.location)).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.camera_add(location=(5, -8, 5.1))
    scene.camera = bpy.context.object
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 4.25 * max(
        job["width"] / job["height"], job["height"] / job["width"]
    )
    aim(scene.camera)
    for pos, col, energy, size in [
        ((-2, -4, 6), (1, 0.85, 0.72), 1100, 4),
        ((3, 4, 3), (0.65, 0.83, 1), 1650, 4),
        ((0, -3, -3), (0.9, 0.94, 1), 360, 3),
    ]:
        bpy.ops.object.light_add(type="AREA", location=pos)
        light = bpy.context.object
        aim(light)
        light.data.energy = energy
        light.data.color = col
        light.data.shape = "DISK"
        light.data.size = size
