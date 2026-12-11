"""eyeLookUp did not move. Mirror the working eyeLookDown keys and export again."""
import os

import bpy
import numpy as np

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")
GLB = os.path.join(ROOT, "Ch21_arkit.glb")

bpy.ops.wm.open_mainfile(filepath=BLEND)

def mirror(obj, source_name, dest_name):
    keys = obj.data.shape_keys
    if keys is None or source_name not in keys.key_blocks:
        print("SKIP", obj.name, source_name)
        return
    basis = keys.reference_key
    src = keys.key_blocks[source_name]
    dst = keys.key_blocks.get(dest_name) or obj.shape_key_add(name=dest_name, from_mix=False)
    b = np.empty(len(basis.data) * 3)
    s = np.empty(len(src.data) * 3)
    basis.data.foreach_get("co", b)
    src.data.foreach_get("co", s)
    b = b.reshape(-1, 3)
    s = s.reshape(-1, 3)
    dst.data.foreach_set("co", (2 * b - s).astype(np.float32).ravel())
    moved = float(np.linalg.norm((s - b), axis=1).max())
    print(obj.name, dest_name, "from", source_name, "src_max", round(moved, 4))

for obj_name in ("Ch21_Body", "Ch21_Eyelasshes"):
    obj = bpy.data.objects[obj_name]
    mirror(obj, "eyeLookDownLeft", "eyeLookUpLeft")
    mirror(obj, "eyeLookDownRight", "eyeLookUpRight")

body = bpy.data.objects["Ch21_Body"]
arm = bpy.data.objects.get("FaceRig")
bpy.ops.object.select_all(action="DESELECT")
for obj in bpy.data.objects:
    if obj.type in {"MESH", "ARMATURE"} and obj != arm:
        obj.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.export_scene.gltf(
    filepath=GLB,
    export_format="GLB",
    use_selection=True,
    export_skins=True,
    export_morph=True,
    export_animations=False,
)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("EXPORTED", GLB)

import sys
sys.path.insert(0, os.path.join(ROOT, "captureforge"))
from captureforge.face import autofit
scene = bpy.context.scene
lashes = bpy.data.objects["Ch21_Eyelasshes"]
hair = bpy.data.objects["Ch21_Hair"]
for kb in body.data.shape_keys.key_blocks:
    kb.value = 0.0
body.data.shape_keys.key_blocks["eyeLookUpLeft"].value = 1.0
pts = [body.matrix_world @ v.co for v in body.data.vertices if (body.matrix_world @ v.co).z >= 1.50]
xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
size = max(max(xs) - min(xs), max(zs) - min(zs)) * 1.4
cam = {"cx": (min(xs) + max(xs)) / 2, "cz": (min(zs) + max(zs)) / 2, "scale": size,
       "y": min(ys) - size, "depth": max(ys) - min(ys)}
autofit.render_front(scene, [body, hair, lashes], os.path.join(ROOT, "shape_eyeLookUpLeft.png"), cam, size=640)
print("PROOF")
