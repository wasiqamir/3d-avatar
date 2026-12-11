import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, r"C:\Users\HP\3D Avatar\captureforge")

bpy.ops.wm.open_mainfile(filepath=r"C:\Users\HP\3D Avatar\Ch21_face_rig.blend")
body = bpy.data.objects["Ch21_Body"]
arm = bpy.data.objects["FaceRig"]
scene = bpy.context.scene

def coords():
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(depsgraph)
    mesh = ev.to_mesh()
    co = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    co = co.reshape(-1, 3)
    m = np.array(ev.matrix_world)
    return co @ m[:3, :3].T + m[:3, 3]

def pose(ops):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.scale = (1, 1, 1)
    for bone, axis, deg in ops:
        pb = arm.pose.bones[bone]
        rest = pb.matrix.copy()
        head = rest.to_translation()
        R = Matrix.Rotation(math.radians(deg), 4, Vector(axis))
        pb.matrix = Matrix.Translation(head) @ R @ Matrix.Translation(-head) @ rest
    bpy.ops.object.mode_set(mode="OBJECT")

pose([])
neutral = coords()
# lid weight counts
for name in ("lid.T.L", "lid.B.L", "jaw", "brow.mid.L", "mouth.corner.L"):
    vg = body.vertex_groups.get(name)
    n = 0
    if vg:
        for i in range(len(body.data.vertices)):
            try:
                if vg.weight(i) > 0.05:
                    n += 1
            except RuntimeError:
                pass
    print(f"WEIGHT {name} {n}")

pose([("lid.T.L", (1, 0, 0), 70), ("lid.B.L", (1, 0, 0), 70),
      ("lid.T.R", (1, 0, 0), 70), ("lid.B.R", (1, 0, 0), 70)])
d = np.linalg.norm(coords() - neutral, axis=1)
print("BLINK max", round(float(d.max()), 5), "moved", int((d > 0.001).sum()))

pose([("jaw", (1, 0, 0), 25)])
d = np.linalg.norm(coords() - neutral, axis=1)
print("JAW max", round(float(d.max()), 5), "moved", int((d > 0.001).sum()))
