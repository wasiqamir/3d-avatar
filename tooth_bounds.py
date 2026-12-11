"""World bounds of the teeth with the jaw open and closed."""
import os

import bpy
import numpy as np

bpy.ops.wm.open_mainfile(filepath=r"C:\Users\HP\3D Avatar\Ch21_face_rig.blend")


obj0 = bpy.data.objects["Teeth_Upper"]
print("PARENT", obj0.parent.name if obj0.parent else None)
print("WORLD", [round(v, 4) for v in obj0.matrix_world.translation])
print("LOCAL", [round(v, 4) for v in obj0.matrix_local.translation])


raw = np.empty(len(obj0.data.vertices) * 3, dtype=np.float64)
obj0.data.vertices.foreach_get("co", raw)
print("RAW YZ", [round(float(v), 4) for v in raw.reshape(-1, 3).mean(0)])


def bounds(name):
    obj = bpy.data.objects[name]
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    co = np.empty(len(ev.data.vertices) * 3, dtype=np.float64)
    ev.data.vertices.foreach_get("co", co)
    m = np.array(obj.matrix_world)
    w = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    lo, hi = w.min(0), w.max(0)
    print(name, "x", round(lo[0], 4), round(hi[0], 4), "y", round(lo[1], 4), round(hi[1], 4), "z", round(lo[2], 4), round(hi[2], 4))


def zero():
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.data.shape_keys:
            for kb in obj.data.shape_keys.key_blocks:
                kb.value = 0.0


zero()
print("REST")
bounds("Teeth_Upper")
bounds("Teeth_Lower")
for name in ("Ch21_Body", "Teeth_Lower", "Tongue"):
    kb = bpy.data.objects[name].data.shape_keys.key_blocks.get("jawOpen")
    if kb:
        kb.value = 1.0
print("OPEN")
bounds("Teeth_Upper")
bounds("Teeth_Lower")
bounds("Tongue")
