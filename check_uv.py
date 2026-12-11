import os
import bpy

bpy.ops.wm.open_mainfile(filepath=r"C:\Users\HP\3D Avatar\Ch21_face_rig.blend")
for name in ("Ch21_Body", "Eye_L", "Eye_R", "Ch21_Hair", "Teeth_Upper"):
    obj = bpy.data.objects[name]
    uv = obj.data.uv_layers[:]
    mats = [m.name if m else None for m in obj.data.materials]
    print(name, "uv", [u.name for u in uv], "mats", mats, "verts", len(obj.data.vertices))
