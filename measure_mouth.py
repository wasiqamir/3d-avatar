"""Print lip, tooth, and tongue positions at rest and with the jaw open."""
import os

import bpy
import numpy as np

ROOT = r"C:\Users\HP\3D Avatar"
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "Ch21_face_rig.blend"))
body = bpy.data.objects["Ch21_Body"]
dg = bpy.context.evaluated_depsgraph_get()


def bounds(obj, mask=None):
    ev = obj.evaluated_get(dg)
    co = np.empty(len(ev.data.vertices) * 3, dtype=np.float64)
    ev.data.vertices.foreach_get("co", co)
    local = co.reshape(-1, 3)
    m = np.array(obj.matrix_world)
    world = local @ m[:3, :3].T + m[:3, 3]
    if mask is not None:
        world = world[mask]
    lo, hi = world.min(0), world.max(0)
    return lo, hi, world.mean(0), len(world)


def zero():
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.data.shape_keys:
            for kb in obj.data.shape_keys.key_blocks:
                kb.value = 0.0


def show(label):
    bpy.context.view_layer.update()
    global dg
    dg = bpy.context.evaluated_depsgraph_get()
    base = np.empty(len(body.data.vertices) * 3, dtype=np.float64)
    body.data.shape_keys.reference_key.data.foreach_get("co", base)
    m = np.array(body.matrix_world)
    bw = base.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    lips = (bw[:, 2] > 1.50) & (bw[:, 2] < 1.60) & (bw[:, 1] < -0.11) & (np.abs(bw[:, 0]) < 0.04)
    lo, hi, mean, n = bounds(body, lips)
    print(label, "LIPS", n, "y", round(lo[1], 4), round(hi[1], 4), "z", round(lo[2], 4), round(hi[2], 4))
    for name in ("Teeth_Upper", "Teeth_Lower", "Tongue"):
        lo, hi, mean, n = bounds(bpy.data.objects[name])
        print(label, name, "center", [round(v, 4) for v in mean], "y", round(lo[1], 4), round(hi[1], 4), "z", round(lo[2], 4), round(hi[2], 4))


zero()
show("REST")
for obj in (body, bpy.data.objects["Teeth_Lower"], bpy.data.objects["Tongue"], bpy.data.objects["Ch21_Eyelasshes"]):
    kb = obj.data.shape_keys.key_blocks.get("jawOpen")
    if kb:
        kb.value = 1.0
show("OPEN")
bpy.data.objects["Tongue"].data.shape_keys.key_blocks["tongueOut"].value = 1.0
show("TONGUE")
