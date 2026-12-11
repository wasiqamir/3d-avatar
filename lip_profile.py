"""Side profile of the lips so the teeth can sit in the opening."""
import os

import bpy
import numpy as np

ROOT = r"C:\Users\HP\3D Avatar"
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "Ch21_face_rig.blend"))
body = bpy.data.objects["Ch21_Body"]


def profile(label):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    co = np.empty(len(ev.data.vertices) * 3, dtype=np.float64)
    ev.data.vertices.foreach_get("co", co)
    m = np.array(body.matrix_world)
    w = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    center = (np.abs(w[:, 0]) < 0.012) & (w[:, 2] > 1.49) & (w[:, 2] < 1.64) & (w[:, 1] < -0.04)
    print(label)
    for z in np.linspace(1.50, 1.63, 27):
        sel = center & (np.abs(w[:, 2] - z) < 0.0025)
        if not sel.any():
            continue
        ys = w[sel, 1]
        print(f"  z {z:.3f} front {ys.min():.4f} back {ys.max():.4f} n {sel.sum()}")


for obj in bpy.data.objects:
    if obj.type == "MESH" and obj.data.shape_keys:
        for kb in obj.data.shape_keys.key_blocks:
            kb.value = 0.0
profile("REST")
for name in ("Ch21_Body", "Teeth_Lower", "Tongue", "Ch21_Eyelasshes"):
    kb = bpy.data.objects[name].data.shape_keys.key_blocks.get("jawOpen")
    if kb:
        kb.value = 1.0
profile("OPEN")
