"""Render the repaired face shapes so the eyes, jaw, teeth, and tongue can be checked."""
import os
import sys

import bpy

sys.path.insert(0, r"C:\Users\HP\3D Avatar\captureforge")
from captureforge.face import autofit

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")

bpy.ops.wm.open_mainfile(filepath=BLEND)
scene = bpy.context.scene
body = bpy.data.objects["Ch21_Body"]
parts = [
    body,
    bpy.data.objects["Ch21_Hair"],
    bpy.data.objects["Ch21_Eyelasshes"],
    bpy.data.objects["Eye_L"],
    bpy.data.objects["Eye_R"],
    bpy.data.objects["Teeth_Upper"],
    bpy.data.objects["Teeth_Lower"],
    bpy.data.objects["Tongue"],
]

pts = [body.matrix_world @ v.co for v in body.data.vertices if (body.matrix_world @ v.co).z >= 1.50]
xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
size = max(max(xs) - min(xs), max(zs) - min(zs)) * 1.25
cam = {
    "cx": (min(xs) + max(xs)) / 2,
    "cz": (min(zs) + max(zs)) / 2,
    "scale": size,
    "y": min(ys) - size,
    "depth": max(ys) - min(ys),
}


def meshes():
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.data.shape_keys:
            yield obj


def zero():
    for obj in meshes():
        for kb in obj.data.shape_keys.key_blocks:
            kb.value = 0.0


def set_keys(names):
    zero()
    for name in names:
        hit = []
        for obj in meshes():
            kb = obj.data.shape_keys.key_blocks.get(name)
            if kb:
                kb.value = 1.0
                hit.append(obj.name)
        print("KEY", name, hit)
    bpy.context.view_layer.update()


shots = {
    "proof_neutral": [],
    "proof_blink": ["eyeBlinkLeft"],
    "proof_jaw": ["jawOpen"],
    "proof_smile": ["mouthSmileLeft"],
    "proof_brow": ["browInnerUp"],
    "proof_lookup": ["eyeLookUpLeft", "eyeLookUpRight"],
    "proof_tongue": ["jawOpen", "tongueOut"],
}
for name, keys in shots.items():
    set_keys(keys)
    path = os.path.join(ROOT, f"{name}.png")
    autofit.render_front(scene, parts, path, cam, size=720, color_type="MATERIAL")
    print("WROTE", path)
