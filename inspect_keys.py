import bpy
import numpy as np

bpy.ops.wm.open_mainfile(filepath=r"C:\Users\HP\3D Avatar\Ch21_face_rig.blend")
body = bpy.data.objects["Ch21_Body"]
keys = body.data.shape_keys
basis = np.empty(len(keys.reference_key.data) * 3)
keys.reference_key.data.foreach_get("co", basis)
basis = basis.reshape(-1, 3)
print("BASIS z", round(float(basis[:, 2].min()), 3), round(float(basis[:, 2].max()), 3))
for name in ("eyeBlinkLeft", "jawOpen", "mouthSmileLeft", "browInnerUp", "eyeLookUpLeft"):
    kb = keys.key_blocks[name]
    cur = np.empty(len(kb.data) * 3)
    kb.data.foreach_get("co", cur)
    cur = cur.reshape(-1, 3)
    d = np.linalg.norm(cur - basis, axis=1)
    i = int(d.argmax())
    moved = int((d > 0.002).sum())
    print(name, "max", round(float(d[i]), 4), "cm1", moved,
          "from", [round(float(v), 3) for v in basis[i]],
          "to", [round(float(v), 3) for v in cur[i]])
