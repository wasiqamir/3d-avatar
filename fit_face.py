"""Import Ch21, fit a CaptureForge face rig, and save a front render plus the blend."""
import os
import sys

import bpy
from mathutils import Vector

ROOT = r"C:\Users\HP\3D Avatar"
sys.path.insert(0, os.path.join(ROOT, "captureforge"))

FBX = os.path.join(ROOT, "Ch21_nonPBR.fbx")
PY = os.path.join(ROOT, ".venv-mocap", "Scripts", "python.exe")
MODEL = os.path.join(ROOT, "models", "face_landmarker.task")
OUT_BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")
OUT_FRONT = os.path.join(ROOT, "ch21_front.png")

from captureforge.face import autofit


def rename_body_armature(obj):
    for mod in obj.modifiers:
        if mod.type == "ARMATURE" and mod.name == "Armature":
            mod.name = "MixamoArmature"


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=FBX)

body = bpy.data.objects["Ch21_Body"]
lashes = bpy.data.objects["Ch21_Eyelasshes"]
for obj in (body, lashes):
    rename_body_armature(obj)
    print("MODS", obj.name, [(m.name, m.type) for m in obj.modifiers])

scene = bpy.context.scene

def head_camera(obj, zmin=1.50, margin=1.4):
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices if (obj.matrix_world @ v.co).z >= zmin]
    if len(pts) < 50:
        raise RuntimeError(f"head crop has {len(pts)} vertices")
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    size = max(max(xs) - min(xs), max(zs) - min(zs)) * margin
    cam = {
        "cx": (min(xs) + max(xs)) / 2,
        "cz": (min(zs) + max(zs)) / 2,
        "scale": size,
        "y": min(ys) - size,
        "depth": max(ys) - min(ys),
    }
    print("HEAD_CAM", {k: round(v, 4) for k, v in cam.items()}, "pts", len(pts))
    return cam

cam = head_camera(body)
autofit.render_front(scene, [body], OUT_FRONT, cam, size=768)
print("FRONT", OUT_FRONT)
from captureforge.face import video
lm = video.landmarks(PY, MODEL, OUT_FRONT)["landmarks"]
print("LANDMARKS", len(lm))
arm = autofit.fit_from_landmarks(lm, cam, body, [], mode="FACEFORGE", name="FaceRig")
print("RIG_BONES", [b.name for b in arm.data.bones])

jaw = arm.data.bones["jaw"]
zcut = jaw.tail_local.z - 0.02
print("ZCUT", round(zcut, 4), "chin", tuple(round(v, 4) for v in jaw.tail_local))

face_bones = {b.name for b in arm.data.bones}

def mask_below(obj, zcut):
    mw = obj.matrix_world
    below = [i for i, v in enumerate(obj.data.vertices) if (mw @ v.co).z < zcut]
    print(obj.name, "below", len(below), "of", len(obj.data.vertices))
    for name in face_bones:
        vg = obj.vertex_groups.get(name)
        if vg and below:
            vg.remove(below)

mask_below(body, zcut)

# Eyelashes follow the nearest body vertex's face weights.
import numpy as np
body_co = np.array([(body.matrix_world @ v.co)[:] for v in body.data.vertices])
lash_co = np.array([(lashes.matrix_world @ v.co)[:] for v in lashes.data.vertices])
# chunked nearest
nn = []
for p in lash_co:
    d = np.linalg.norm(body_co - p, axis=1)
    nn.append(int(d.argmin()))
# copy weights
groups = {}
for name in face_bones:
    vg = body.vertex_groups.get(name)
    if vg is None:
        continue
    weights = np.zeros(len(body.data.vertices))
    for i in range(len(body.data.vertices)):
        try:
            weights[i] = vg.weight(i)
        except RuntimeError:
            pass
    groups[name] = weights
for name, weights in groups.items():
    vg = lashes.vertex_groups.get(name) or lashes.vertex_groups.new(name=name)
    for li, bi in enumerate(nn):
        w = float(weights[bi])
        if w > 1e-4:
            vg.add([li], w, "REPLACE")
mod = lashes.modifiers.get("Armature")
if mod is None or mod.name == "MixamoArmature":
    face_mod = lashes.modifiers.new("FaceArmature", "ARMATURE")
else:
    face_mod = mod
face_mod.object = arm
# body face modifier
for m in body.modifiers:
    if m.type == "ARMATURE" and m.object == arm:
        print("BODY_FACE_MOD", m.name)

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
print("SAVED", OUT_BLEND)
