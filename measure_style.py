"""Measure head scalp and torso so the new hair and jacket fit this same girl."""
import bpy
import numpy as np

bpy.ops.wm.open_mainfile(filepath=r"C:\Users\HP\3D Avatar\Ch21_face_rig.blend")
body = bpy.data.objects["Ch21_Body"]
hair = bpy.data.objects["Ch21_Hair"]
shirt = bpy.data.objects["Ch21_Shirt"]
m = np.array(body.matrix_world)

def world(obj):
    co = np.empty(len(obj.data.vertices) * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    local = co.reshape(-1, 3)
    mw = np.array(obj.matrix_world)
    return local @ mw[:3, :3].T + mw[:3, 3]

bw = world(body)
hw = world(hair)
sw = world(shirt)
scalp = bw[(bw[:, 2] > 1.62) & (bw[:, 1] < 0.05)]
torso = bw[(bw[:, 2] > 1.05) & (bw[:, 2] < 1.48) & (np.abs(bw[:, 0]) < 0.22)]
print("SCALP", scalp.min(0).round(3), scalp.max(0).round(3), "n", len(scalp))
print("HAIR", hw.min(0).round(3), hw.max(0).round(3))
print("SHIRT", sw.min(0).round(3), sw.max(0).round(3))
print("TORSO", torso.min(0).round(3), torso.max(0).round(3))
arm = bpy.data.objects["Armature"]
for name in ("mixamorig:Head", "mixamorig:Spine2", "mixamorig:LeftArm", "mixamorig:RightArm", "mixamorig:Hips"):
    b = arm.data.bones[name]
    p = arm.matrix_world @ b.head_local
    print(name, [round(v, 3) for v in p])
