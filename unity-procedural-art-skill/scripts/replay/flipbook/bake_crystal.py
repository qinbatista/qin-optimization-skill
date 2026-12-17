"""Render the full reference and eight key views in a fresh background Blender process."""

import math
import os
from pathlib import Path

import bpy


def bake():
    output = Path(os.environ["UNITY_TASK_RUN"]) / "crystal-views"
    output.mkdir()
    scene = bpy.data.scenes.new("Crystal")
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False
    scene.cycles.use_animated_seed = False
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = 128
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"

    def link(data, position):
        obj = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(obj)
        obj.location = position
        return obj

    camera = link(bpy.data.cameras.new("Camera"), (0, 0, 6))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 3
    scene.camera = camera
    for position, energy in [((-2, 3, 3), 560), ((3, -1, 2), 200)]:
        light = link(bpy.data.lights.new("Light", "POINT"), position)
        light.data.energy = energy
    mesh = bpy.data.meshes.new("Shard")
    vertices = [(0, 1.24, 0), (0, -1.24, 0)]
    faces = []
    for i in range(6):
        angle = i * math.tau / 6
        vertices.append((0.84 * math.sin(angle), 0.14, 0.84 * math.cos(angle)))
        a, b = i + 2, (i + 1) % 6 + 2
        faces.extend([(0, a, b), (1, b, a)])
    mesh.from_pydata(vertices, [], faces)
    shard = link(mesh, (0, 0, 0))
    for color in [(0.04, 0.65, 1, 1), (0.16, 0.12, 0.8, 1), (0.65, 0.06, 0.9, 1)]:
        mat = bpy.data.materials.new("Facet")
        mat.use_nodes = True
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = color
        mesh.materials.append(mat)
    for face in mesh.polygons:
        face.material_index = face.index % 3
    # Rock around the vertical axis with a one-tick hold at both extremes.
    for tick in range(24):
        pose = min(tick, 15 - tick) if tick < 16 else tick - 16
        shard.rotation_euler.y = math.radians(-56 + 16 * pose)
        scene.render.filepath = str(output / f"{tick:02d}.png")
        bpy.ops.render.render(write_still=True, scene=scene.name)


if __name__ == "__main__":
    if not bpy.app.background:
        raise RuntimeError("Run in a disposable background process")
    bake()
