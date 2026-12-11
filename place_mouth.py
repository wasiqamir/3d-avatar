"""Open the lips by moving only the lower face, and sit teeth and tongue in that opening."""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")
GLB = os.path.join(ROOT, "Ch21_arkit.glb")

bpy.ops.wm.open_mainfile(filepath=BLEND)
body = bpy.data.objects["Ch21_Body"]
lashes = bpy.data.objects["Ch21_Eyelasshes"]
mixamo = bpy.data.objects["Armature"]
face = bpy.data.objects["FaceRig"]
parent = body.parent

basis = np.empty(len(body.data.vertices) * 3, dtype=np.float64)
body.data.shape_keys.reference_key.data.foreach_get("co", basis)
base_l = basis.reshape(-1, 3)
m = np.array(body.matrix_world)
inv = np.array(body.matrix_world.inverted())
base_w = base_l @ m[:3, :3].T + m[:3, 3]
hinge = np.array(face.matrix_world @ face.data.bones["jaw"].head_local)
outer = (
    (base_w[:, 2] < 1.552)
    & (base_w[:, 2] > 1.46)
    & (base_w[:, 1] < -0.10)
    & (np.abs(base_w[:, 0]) < 0.085)
)
print("LOWER FACE", int(outer.sum()), "HINGE", [round(float(v), 4) for v in hinge])


def jaw_local(degrees, slide):
    R = Matrix.Rotation(math.radians(degrees), 4, Vector((1, 0, 0)))
    c = Vector(hinge)
    out = base_w.copy()
    for i in np.flatnonzero(outer):
        out[i] = (c + R @ (Vector(base_w[i]) - c) + Vector(slide))[:]
    homo = np.concatenate([out, np.ones((len(out), 1))], axis=1)
    return (homo @ inv.T)[:, :3]


for name, deg, slide in (
    ("jawOpen", 22, (0, 0, 0)),
    ("jawForward", 6, (0, -0.008, 0)),
    ("jawLeft", 0, (0.01, 0, 0)),
    ("jawRight", 0, (-0.01, 0, 0)),
):
    kb = body.data.shape_keys.key_blocks[name]
    kb.data.foreach_set("co", np.asarray(jaw_local(deg, slide), np.float32).ravel())
    kb.value = 0.0

# Lashes keep blinks and smiles. Jaw, tongue, and eye-look stay on the new parts.
lash_basis = np.empty(len(lashes.data.vertices) * 3, dtype=np.float64)
lashes.data.shape_keys.reference_key.data.foreach_get("co", lash_basis)
for kb in lashes.data.shape_keys.key_blocks:
    if kb.name.startswith(("jaw", "tongue", "eyeLook")):
        kb.data.foreach_set("co", lash_basis.astype(np.float32))
        kb.value = 0.0

for name in ("Teeth_Upper", "Teeth_Lower", "Tongue"):
    obj = bpy.data.objects.get(name)
    if obj is None:
        continue
    mesh = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if mesh.users == 0:
        bpy.data.meshes.remove(mesh)


def make_prop(name, color, build):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.matrix_world = Matrix.Identity(4)
    bm = bmesh.new()
    build(bm)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = color
    node = mat.node_tree.nodes.get("Principled BSDF")
    if node:
        node.inputs["Base Color"].default_value = color
        node.inputs["Roughness"].default_value = 0.35
    mesh.materials.clear()
    mesh.materials.append(mat)
    vg = obj.vertex_groups.new(name="mixamorig:Head")
    vg.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    mod = obj.modifiers.new("MixamoArmature", "ARMATURE")
    mod.object = mixamo
    return obj


def row(bm, z, y):
    # Six teeth. The middle of the row is further forward than the corners.
    for i in range(-2, 4):
        x = (i - 0.5) * 0.0032
        forward = 0.008 * max(0.0, 1 - (x / 0.009) ** 2)
        geom = bmesh.ops.create_cube(bm, size=1.0)
        for v in geom["verts"]:
            v.co.x = v.co.x * 0.0026 + x
            v.co.y = v.co.y * 0.0036 + (y - forward)
            v.co.z = v.co.z * 0.0055 + z


# Upper teeth sit in the opened lip gap. Lower teeth slide forward into that same gap.
# Authored Y is about 1.1cm behind the skinned result.
# Upper row stays put, low enough to show once the lower lip drops.
# Lower row starts behind the closed lip and slides forward into the gap.
upper = make_prop("Teeth_Upper", (0.96, 0.94, 0.9, 1), lambda bm: row(bm, 1.566, -0.140))
lower = make_prop("Teeth_Lower", (0.94, 0.91, 0.86, 1), lambda bm: row(bm, 1.562, -0.134))
tongue = make_prop("Tongue", (0.74, 0.3, 0.34, 1), lambda bm: (
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.011),
    bmesh.ops.scale(bm, verts=bm.verts, vec=(1.15, 1.2, 0.32)),
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, -0.132, 1.558)),
)[-1])


def pose_key(obj, name, degrees, extra):
    co = np.empty(len(obj.data.vertices) * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    world = co.reshape(-1, 3)
    R = Matrix.Rotation(math.radians(degrees), 4, Vector((1, 0, 0)))
    c = Vector(hinge)
    moved = np.array([(c + R @ (Vector(p) - c) + Vector(extra))[:] for p in world])
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    kb = obj.shape_key_add(name=name, from_mix=False)
    kb.data.foreach_set("co", np.asarray(moved, np.float32).ravel())
    kb.value = 0.0


pose_key(lower, "jawOpen", 0, (0, -0.010, -0.014))
pose_key(tongue, "jawOpen", 0, (0, -0.010, -0.012))
# tongueOut adds to jawOpen, so this is only the extra reach from rest.
pose_key(tongue, "tongueOut", 0, (0, -0.016, -0.006))

bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("SAVED")
bpy.ops.object.select_all(action="DESELECT")
for obj in bpy.data.objects:
    if obj.type in {"MESH", "ARMATURE"} and obj.name != "FaceRig":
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
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("PLACED", len(upper.data.vertices), len(lower.data.vertices), len(tongue.data.vertices))
