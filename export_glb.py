"""Export one GLB: meshes, Mixamo skeleton, and the 52 face shapes on the head and teeth."""
import os

import numpy as np
import bpy

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")
GLB = os.path.join(ROOT, "Ch21_arkit.glb")

ARKIT_52 = [
    "eyeBlinkLeft", "eyeLookDownLeft", "eyeLookInLeft", "eyeLookOutLeft",
    "eyeLookUpLeft", "eyeSquintLeft", "eyeWideLeft",
    "eyeBlinkRight", "eyeLookDownRight", "eyeLookInRight", "eyeLookOutRight",
    "eyeLookUpRight", "eyeSquintRight", "eyeWideRight",
    "jawForward", "jawLeft", "jawRight", "jawOpen",
    "mouthClose", "mouthFunnel", "mouthPucker", "mouthLeft", "mouthRight",
    "mouthSmileLeft", "mouthSmileRight", "mouthFrownLeft", "mouthFrownRight",
    "mouthDimpleLeft", "mouthDimpleRight", "mouthStretchLeft", "mouthStretchRight",
    "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper",
    "mouthPressLeft", "mouthPressRight", "mouthLowerDownLeft", "mouthLowerDownRight",
    "mouthUpperUpLeft", "mouthUpperUpRight",
    "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight",
    "cheekPuff", "cheekSquintLeft", "cheekSquintRight",
    "noseSneerLeft", "noseSneerRight", "tongueOut",
]

bpy.ops.wm.open_mainfile(filepath=BLEND)


def ensure_shapes(obj):
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    basis = obj.data.shape_keys.reference_key
    co = np.empty(len(basis.data) * 3, dtype=np.float32)
    basis.data.foreach_get("co", co)
    have = {kb.name for kb in obj.data.shape_keys.key_blocks}
    added = []
    for name in ARKIT_52:
        if name in have:
            continue
        kb = obj.shape_key_add(name=name, from_mix=False)
        kb.data.foreach_set("co", co)
        kb.value = 0.0
        added.append(name)
    names = [kb.name for kb in obj.data.shape_keys.key_blocks if kb.name != "Basis"]
    print(obj.name, "SHAPES", len(names), "ADDED", len(added))
    missing = [name for name in ARKIT_52 if name not in names]
    if missing:
        raise SystemExit(f"{obj.name} missing {missing}")


for name in ("Ch21_Body", "Teeth_Upper", "Teeth_Lower"):
    ensure_shapes(bpy.data.objects[name])

face = bpy.data.objects["FaceRig"]
body = bpy.data.objects["Ch21_Body"]
bpy.ops.object.select_all(action="DESELECT")
for obj in bpy.data.objects:
    if obj.type in {"MESH", "ARMATURE"} and obj != face:
        obj.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("SAVED")
try:
    bpy.ops.export_scene.gltf(
        filepath=GLB,
        export_format="GLB",
        use_selection=True,
        export_skins=True,
        export_morph=True,
        export_animations=False,
    )
except Exception:
    import traceback
    traceback.print_exc()
    raise
print("EXPORTED", GLB)
