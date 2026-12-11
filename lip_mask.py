"""See which lip vertices the jaw mask actually moves."""
import os

import bpy
import numpy as np

bpy.ops.wm.open_mainfile(filepath=r"C:\Users\HP\3D Avatar\Ch21_face_rig.blend")
body = bpy.data.objects["Ch21_Body"]
basis = np.empty(len(body.data.vertices) * 3, dtype=np.float64)
body.data.shape_keys.reference_key.data.foreach_get("co", basis)
base_l = basis.reshape(-1, 3)
m = np.array(body.matrix_world)
base_w = base_l @ m[:3, :3].T + m[:3, 3]
band = (np.abs(base_w[:, 0]) < 0.03) & (base_w[:, 1] < -0.09) & (base_w[:, 2] > 1.45) & (base_w[:, 2] < 1.62)
print("BAND", int(band.sum()))
for z0 in np.linspace(1.46, 1.60, 15):
    sel = band & (np.abs(base_w[:, 2] - z0) < 0.005)
    if not sel.any():
        continue
    ys = base_w[sel, 1]
    print(f"z {z0:.3f} n {sel.sum():3d} y {ys.min():.3f} {ys.max():.3f}")

# Compare rest vs jawOpen evaluated center profile, same as before.
for kb in body.data.shape_keys.key_blocks:
    kb.value = 0.0
body.data.shape_keys.key_blocks["jawOpen"].value = 1.0
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ev = body.evaluated_get(dg)
co = np.empty(len(ev.data.vertices) * 3, dtype=np.float64)
ev.data.vertices.foreach_get("co", co)
mw = np.array(body.matrix_world)
w = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
print("OPEN DELTA")
moved = np.linalg.norm(w - base_w, axis=1)
print("moved verts", int((moved > 0.002).sum()), "max", round(float(moved.max()), 4))
center = (np.abs(base_w[:, 0]) < 0.012)
for z0 in (1.50, 1.52, 1.54, 1.56, 1.58):
    sel = center & (np.abs(base_w[:, 2] - z0) < 0.008)
    if sel.any():
        print(f"  rest z {z0:.2f} mean move {moved[sel].mean():.4f} max {moved[sel].max():.4f}")
