"""Load the fitted rig, weight the eyes, and render a few test poses."""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, r"C:\Users\HP\3D Avatar\captureforge")

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")

bpy.ops.wm.open_mainfile(filepath=BLEND)
body = bpy.data.objects["Ch21_Body"]
hair = bpy.data.objects["Ch21_Hair"]
lashes = bpy.data.objects["Ch21_Eyelasshes"]
arm = bpy.data.objects["FaceRig"]
scene = bpy.context.scene

# Weight a small ball of vertices around each eye bone so eye-look can move the iris.
for side in ("L", "R"):
    bone = arm.data.bones[f"eye.{side}"]
    center = arm.matrix_world @ bone.head_local
    radius = 0.018
    vg = body.vertex_groups.get(f"eye.{side}") or body.vertex_groups.new(name=f"eye.{side}")
    idxs = []
    for i, v in enumerate(body.data.vertices):
        if ((body.matrix_world @ v.co) - center).length <= radius:
            idxs.append(i)
    if idxs:
        vg.add(idxs, 1.0, "REPLACE")
    print("EYE", side, "radius", round(radius, 4), "verts", len(idxs))

def set_pose(ops):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    for bone, axis, deg in ops:
        pb = arm.pose.bones[bone]
        rest = pb.matrix.copy()
        head = rest.to_translation()
        R = Matrix.Rotation(math.radians(deg), 4, Vector(axis))
        pb.matrix = Matrix.Translation(head) @ R @ Matrix.Translation(-head) @ rest
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

def render(path, cam):
    from captureforge.face import autofit
    autofit.render_front(scene, [body, hair, lashes], path, cam, size=640)

# Head camera from the saved body, same crop as the fit.
pts = [body.matrix_world @ v.co for v in body.data.vertices if (body.matrix_world @ v.co).z >= 1.50]
xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
size = max(max(xs) - min(xs), max(zs) - min(zs)) * 1.4
cam = {
    "cx": (min(xs) + max(xs)) / 2,
    "cz": (min(zs) + max(zs)) / 2,
    "scale": size,
    "y": min(ys) - size,
    "depth": max(ys) - min(ys),
}

tests = {
    "blink_x70": [("lid.T.L", (1, 0, 0), 70), ("lid.B.L", (1, 0, 0), 70),
                  ("lid.T.R", (1, 0, 0), 70), ("lid.B.R", (1, 0, 0), 70)],
    "blink_xneg": [("lid.T.L", (1, 0, 0), -70), ("lid.B.L", (1, 0, 0), -70),
                   ("lid.T.R", (1, 0, 0), -70), ("lid.B.R", (1, 0, 0), -70)],
    "blink_z": [("lid.T.L", (0, 0, 1), 50), ("lid.B.L", (0, 0, 1), -50),
                ("lid.T.R", (0, 0, 1), -50), ("lid.B.R", (0, 0, 1), 50)],
}
for name, ops in tests.items():
    set_pose(ops)
    path = os.path.join(ROOT, f"preview_{name}.png")
    render(path, cam)
    print("WROTE", path)

bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("SAVED")
