"""Widen face weights, pose the 52 ARKit shapes, bake them, export a GLB."""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, r"C:\Users\HP\3D Avatar\captureforge")
from captureforge.face.bake import bake_shapes
from captureforge.face.presets import ARKIT_52

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")
GLB = os.path.join(ROOT, "Ch21_arkit.glb")

bpy.ops.wm.open_mainfile(filepath=BLEND)
body = bpy.data.objects["Ch21_Body"]
lashes = bpy.data.objects["Ch21_Eyelasshes"]
arm = bpy.data.objects["FaceRig"]
scene = bpy.context.scene
ZCUT = 1.50


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def bone_point(name, which):
    bone = arm.data.bones[name]
    local = bone.head_local if which == "head" else bone.tail_local
    return np.array(arm.matrix_world @ local)


def assign(obj, weights):
    for name in list(arm.data.bones.keys()):
        vg = obj.vertex_groups.get(name)
        if vg is not None:
            obj.vertex_groups.remove(vg)
    for name, wt in weights.items():
        idx = np.flatnonzero(wt > 1e-3)
        if len(idx) == 0:
            continue
        vg = obj.vertex_groups.new(name=name)
        # One add() per distinct weight is slow; a few buckets are enough.
        buckets = {}
        for i in idx:
            key = round(float(wt[i]), 3)
            buckets.setdefault(key, []).append(int(i))
        for key, ids in buckets.items():
            vg.add(ids, key, "REPLACE")


def build_weights(co):
    mask = co[:, 2] >= ZCUT
    specs = []
    for side in ("L", "R"):
        specs += [
            (f"lid.T.{side}", "tail", 0.024),
            (f"lid.B.{side}", "tail", 0.020),
            (f"brow.in.{side}", "head", 0.032),
            (f"brow.mid.{side}", "head", 0.034),
            (f"brow.out.{side}", "head", 0.032),
            (f"mouth.corner.{side}", "head", 0.030),
            (f"lip.T.{side}", "head", 0.024),
            (f"lip.B.{side}", "head", 0.024),
            (f"cheek.{side}", "head", 0.050),
        ]
    specs += [("lip.T", "head", 0.022), ("lip.B", "head", 0.022),
              ("tongue", "head", 0.025), ("tongue.tip", "tail", 0.020)]
    w = {}
    for name, which, radius in specs:
        d = np.linalg.norm(co - bone_point(name, which), axis=1)
        wt = smooth(1.0 - d / radius) ** 2
        wt[~mask] = 0.0
        w[name] = wt
    lip = bone_point("lip.B", "head")
    hinge = bone_point("jaw", "head")
    jaw = smooth((lip[2] - co[:, 2]) / 0.035)
    jaw *= smooth((hinge[1] - co[:, 1]) / 0.045 + 0.5)
    jaw[~mask] = 0.0
    w["jaw"] = jaw
    names = list(w)
    stack = np.stack([w[n] for n in names], axis=1)
    total = stack.sum(axis=1, keepdims=True)
    stack = stack / np.maximum(total, 1.0)
    w = {n: stack[:, i] for i, n in enumerate(names)}
    for side in ("L", "R"):
        d = np.linalg.norm(co - bone_point(f"eye.{side}", "head"), axis=1)
        eye = ((d <= 0.016) & mask).astype(np.float64)
        w[f"eye.{side}"] = eye
        if eye.any():
            for n in names:
                w[n] = np.where(eye > 0, w[n] * 0.15, w[n])
    return w


body_co = np.array([(body.matrix_world @ v.co)[:] for v in body.data.vertices])
weights = build_weights(body_co)
assign(body, weights)
for name in ("lid.T.L", "jaw", "brow.mid.L", "mouth.corner.L", "eye.L"):
    vg = body.vertex_groups.get(name)
    n = 0
    if vg:
        for i in range(len(body.data.vertices)):
            try:
                if vg.weight(i) > 0.05:
                    n += 1
            except RuntimeError:
                pass
    print("WEIGHT", name, n)

lash_co = np.array([(lashes.matrix_world @ v.co)[:] for v in lashes.data.vertices])
nn = [int(np.linalg.norm(body_co - p, axis=1).argmin()) for p in lash_co]
lash_w = {name: wt[nn] for name, wt in weights.items()}
assign(lashes, lash_w)

def ensure_face_mod(obj):
    for mod in obj.modifiers:
        if mod.type == "ARMATURE" and mod.object == arm:
            return mod
    mod = obj.modifiers.new("FaceArmature", "ARMATURE")
    mod.object = arm
    return mod


def apply_pose(ops):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    for kind, bone, payload in ops:
        pb = arm.pose.bones[bone]
        rest = pb.matrix.copy()
        if kind == "rot":
            axis, deg = payload
            head = rest.to_translation()
            R = Matrix.Rotation(math.radians(deg), 4, Vector(axis))
            pb.matrix = Matrix.Translation(head) @ R @ Matrix.Translation(-head) @ rest
        else:
            pb.matrix = Matrix.Translation(Vector(payload)) @ rest
    for pb in arm.pose.bones:
        pb.keyframe_insert(data_path="location", frame=scene.frame_current)
        pb.keyframe_insert(data_path="rotation_quaternion", frame=scene.frame_current)
        pb.keyframe_insert(data_path="scale", frame=scene.frame_current)
    bpy.ops.object.mode_set(mode="OBJECT")


X, Z = (1, 0, 0), (0, 0, 1)
POSES = {
    "eyeBlinkLeft": [("rot", "lid.T.L", (X, 70)), ("rot", "lid.B.L", (X, 45))],
    "eyeBlinkRight": [("rot", "lid.T.R", (X, 70)), ("rot", "lid.B.R", (X, 45))],
    "eyeLookDownLeft": [("move", "eye.L", (0.0, 0.0, -0.006))],
    "eyeLookInLeft": [("move", "eye.L", (-0.005, 0.0, 0.0))],
    "eyeLookOutLeft": [("move", "eye.L", (0.005, 0.0, 0.0))],
    "eyeLookUpLeft": [("move", "eye.L", (0.0, 0.0, 0.006))],
    "eyeSquintLeft": [("rot", "lid.T.L", (X, 28)), ("rot", "lid.B.L", (X, 18)), ("move", "cheek.L", (0.004, -0.004, 0.006))],
    "eyeWideLeft": [("rot", "lid.T.L", (X, -28)), ("rot", "lid.B.L", (X, -18))],
    "eyeLookDownRight": [("move", "eye.R", (0.0, 0.0, -0.006))],
    "eyeLookInRight": [("move", "eye.R", (0.005, 0.0, 0.0))],
    "eyeLookOutRight": [("move", "eye.R", (-0.005, 0.0, 0.0))],
    "eyeLookUpRight": [("move", "eye.R", (0.0, 0.0, 0.006))],
    "eyeSquintRight": [("rot", "lid.T.R", (X, 28)), ("rot", "lid.B.R", (X, 18)), ("move", "cheek.R", (-0.004, -0.004, 0.006))],
    "eyeWideRight": [("rot", "lid.T.R", (X, -28)), ("rot", "lid.B.R", (X, -18))],
    "jawForward": [("move", "jaw", (0.0, -0.012, 0.0))],
    "jawLeft": [("rot", "jaw", (Z, 14))],
    "jawRight": [("rot", "jaw", (Z, -14))],
    "jawOpen": [("rot", "jaw", (X, 20))],
    "mouthClose": [("move", "lip.T", (0.0, -0.002, -0.006)), ("move", "lip.B", (0.0, -0.002, 0.006))],
    "mouthFunnel": [("move", "lip.T", (0.0, -0.012, 0.002)), ("move", "lip.B", (0.0, -0.012, -0.002)),
                    ("move", "mouth.corner.L", (-0.006, -0.008, 0.0)), ("move", "mouth.corner.R", (0.006, -0.008, 0.0))],
    "mouthPucker": [("move", "lip.T", (0.0, -0.014, 0.0)), ("move", "lip.B", (0.0, -0.014, 0.0)),
                    ("move", "mouth.corner.L", (-0.01, -0.01, 0.0)), ("move", "mouth.corner.R", (0.01, -0.01, 0.0))],
    "mouthLeft": [("move", "lip.T", (0.01, 0.0, 0.0)), ("move", "lip.B", (0.01, 0.0, 0.0)),
                  ("move", "mouth.corner.L", (0.012, 0.0, 0.0)), ("move", "mouth.corner.R", (0.008, 0.0, 0.0))],
    "mouthRight": [("move", "lip.T", (-0.01, 0.0, 0.0)), ("move", "lip.B", (-0.01, 0.0, 0.0)),
                   ("move", "mouth.corner.L", (-0.008, 0.0, 0.0)), ("move", "mouth.corner.R", (-0.012, 0.0, 0.0))],
    "mouthSmileLeft": [("move", "mouth.corner.L", (0.01, -0.004, 0.012))],
    "mouthSmileRight": [("move", "mouth.corner.R", (-0.01, -0.004, 0.012))],
    "mouthFrownLeft": [("move", "mouth.corner.L", (0.004, 0.002, -0.01))],
    "mouthFrownRight": [("move", "mouth.corner.R", (-0.004, 0.002, -0.01))],
    "mouthDimpleLeft": [("move", "mouth.corner.L", (0.008, 0.006, 0.004))],
    "mouthDimpleRight": [("move", "mouth.corner.R", (-0.008, 0.006, 0.004))],
    "mouthStretchLeft": [("move", "mouth.corner.L", (0.014, 0.0, 0.0))],
    "mouthStretchRight": [("move", "mouth.corner.R", (-0.014, 0.0, 0.0))],
    "mouthRollLower": [("rot", "lip.B", (X, -25))],
    "mouthRollUpper": [("rot", "lip.T", (X, 25))],
    "mouthShrugLower": [("move", "lip.B", (0.0, -0.004, 0.008))],
    "mouthShrugUpper": [("move", "lip.T", (0.0, -0.004, 0.008))],
    "mouthPressLeft": [("move", "mouth.corner.L", (-0.006, 0.004, -0.002))],
    "mouthPressRight": [("move", "mouth.corner.R", (0.006, 0.004, -0.002))],
    "mouthLowerDownLeft": [("move", "lip.B.L", (0.0, 0.0, -0.01))],
    "mouthLowerDownRight": [("move", "lip.B.R", (0.0, 0.0, -0.01))],
    "mouthUpperUpLeft": [("move", "lip.T.L", (0.0, -0.002, 0.01))],
    "mouthUpperUpRight": [("move", "lip.T.R", (0.0, -0.002, 0.01))],
    "browDownLeft": [("move", "brow.mid.L", (0.0, 0.0, -0.012)), ("move", "brow.in.L", (0.002, 0.0, -0.008))],
    "browDownRight": [("move", "brow.mid.R", (0.0, 0.0, -0.012)), ("move", "brow.in.R", (-0.002, 0.0, -0.008))],
    "browInnerUp": [("move", "brow.in.L", (0.0, -0.002, 0.014)), ("move", "brow.in.R", (0.0, -0.002, 0.014))],
    "browOuterUpLeft": [("move", "brow.out.L", (0.0, -0.002, 0.014))],
    "browOuterUpRight": [("move", "brow.out.R", (0.0, -0.002, 0.014))],
    "cheekPuff": [("move", "cheek.L", (0.008, -0.012, 0.0)), ("move", "cheek.R", (-0.008, -0.012, 0.0))],
    "cheekSquintLeft": [("move", "cheek.L", (0.004, -0.004, 0.01))],
    "cheekSquintRight": [("move", "cheek.R", (-0.004, -0.004, 0.01))],
    "noseSneerLeft": [("move", "cheek.L", (0.002, -0.006, 0.008))],
    "noseSneerRight": [("move", "cheek.R", (-0.002, -0.006, 0.008))],
    "tongueOut": [("move", "tongue.tip", (0.0, -0.022, -0.004)), ("move", "tongue", (0.0, -0.01, -0.002))],
}
missing = [n for n in ARKIT_52 if n not in POSES]
if missing:
    raise SystemExit("missing poses " + ",".join(missing))

ensure_face_mod(body)
ensure_face_mod(lashes)
if body.data.shape_keys:
    body.shape_key_clear()
if lashes.data.shape_keys:
    lashes.shape_key_clear()
arm.animation_data_clear()

scene.frame_start = 0
scene.frame_end = len(ARKIT_52)
scene.frame_set(0)
apply_pose([])
for pb in arm.pose.bones:
    pb.keyframe_insert(data_path="location", frame=0)
    pb.keyframe_insert(data_path="rotation_quaternion", frame=0)
    pb.keyframe_insert(data_path="scale", frame=0)

frames = []
for i, name in enumerate(ARKIT_52, start=1):
    scene.frame_set(i)
    apply_pose(POSES[name])
    frames.append((name, i))

baked = bake_shapes(scene, [(body, body), (lashes, lashes)], frames, 0, overwrite=True, skip_empty=False)
print("BAKED", len(baked))

keys = body.data.shape_keys
report = []
for name in ARKIT_52:
    kb = keys.key_blocks.get(name)
    if kb is None:
        report.append((name, 0.0))
        continue
    basis = np.empty(len(kb.data) * 3)
    cur = np.empty(len(kb.data) * 3)
    keys.reference_key.data.foreach_get("co", basis)
    kb.data.foreach_get("co", cur)
    delta = np.linalg.norm((cur - basis).reshape(-1, 3), axis=1).max()
    report.append((name, float(delta)))
report.sort(key=lambda item: item[1])
for name, delta in report:
    print(f"DELTA {name} {delta:.5f}")

# Keep the Mixamo skeleton. The face rig was only a tool for the bake.
for obj in (body, lashes):
    for mod in list(obj.modifiers):
        if mod.type == "ARMATURE" and mod.object == arm:
            obj.modifiers.remove(mod)

bpy.ops.object.select_all(action="DESELECT")
keep = [o for o in bpy.data.objects if o.type in {"MESH", "ARMATURE"} and o != arm]
for obj in keep:
    obj.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.export_scene.gltf(
    filepath=GLB,
    export_format="GLB",
    use_selection=True,
    export_skins=True,
    export_morph=True,
    export_animations=False,
)
print("GLB", GLB)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("SAVED")

from captureforge.face import autofit
pts = [body.matrix_world @ v.co for v in body.data.vertices if (body.matrix_world @ v.co).z >= 1.50]
xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
size = max(max(xs) - min(xs), max(zs) - min(zs)) * 1.4
cam = {"cx": (min(xs) + max(xs)) / 2, "cz": (min(zs) + max(zs)) / 2, "scale": size,
       "y": min(ys) - size, "depth": max(ys) - min(ys)}
hair = bpy.data.objects["Ch21_Hair"]
for name in ("eyeBlinkLeft", "jawOpen", "mouthSmileLeft", "eyeLookUpLeft"):
    for kb in body.data.shape_keys.key_blocks:
        kb.value = 0.0
    body.data.shape_keys.key_blocks[name].value = 1.0
    path = os.path.join(ROOT, f"shape_{name}.png")
    autofit.render_front(scene, [body, hair, lashes], path, cam, size=640)
    print("PROOF", path)
