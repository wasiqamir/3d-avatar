"""Close and side renders with bright teeth so the open mouth can be judged."""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, r"C:\Users\HP\3D Avatar\captureforge")
from captureforge.face import autofit

ROOT = r"C:\Users\HP\3D Avatar"
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "Ch21_face_rig.blend"))
scene = bpy.context.scene

colors = {
    "Teeth_Upper": (0.05, 0.85, 0.95, 1),
    "Teeth_Lower": (0.95, 0.85, 0.1, 1),
    "Tongue": (0.9, 0.1, 0.45, 1),
}
for name, color in colors.items():
    mat = bpy.data.objects[name].data.materials[0]
    mat.diffuse_color = color
    node = mat.node_tree.nodes.get("Principled BSDF")
    if node:
        node.inputs["Base Color"].default_value = color

parts = [
    bpy.data.objects["Ch21_Body"],
    bpy.data.objects["Ch21_Eyelasshes"],
    bpy.data.objects["Eye_L"],
    bpy.data.objects["Eye_R"],
    bpy.data.objects["Teeth_Upper"],
    bpy.data.objects["Teeth_Lower"],
    bpy.data.objects["Tongue"],
]
front = {"cx": 0.0, "cz": 1.555, "scale": 0.10, "y": -0.45, "depth": 0.25}
autofit.render_front(scene, parts, os.path.join(ROOT, "proof_mouth_rest.png"), front, size=640, color_type="MATERIAL")
for name in ("jawOpen",):
    for obj in parts:
        kb = obj.data.shape_keys.key_blocks.get(name) if obj.data.shape_keys else None
        if kb:
            kb.value = 1.0
bpy.context.view_layer.update()
autofit.render_front(scene, parts, os.path.join(ROOT, "proof_mouth_front.png"), front, size=640, color_type="MATERIAL")

# Side view from +X.
data = bpy.data.cameras.new("SideCam")
data.type, data.ortho_scale = "ORTHO", 0.22
data.clip_start, data.clip_end = 0.01, 2.0
cam = bpy.data.objects.new("SideCam", data)
scene.collection.objects.link(cam)
cam.location = (0.55, -0.12, 1.56)
cam.rotation_euler = (Vector((-1, 0, 0))).to_track_quat("-Z", "Y").to_euler()
for o in scene.objects:
    o.hide_render = o not in parts and o != cam
scene.camera = cam
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x = scene.render.resolution_y = 640
scene.display.shading.color_type = "MATERIAL"
scene.display.shading.light = "STUDIO"
scene.render.filepath = os.path.join(ROOT, "proof_mouth_side.png")
bpy.ops.render.render(write_still=True)
print("WROTE close and side")
