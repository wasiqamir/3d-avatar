"""Split eyeballs out by vertex index, rebuild the jaw, add teeth and a tongue."""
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
mixamo = bpy.data.objects["Armature"]
face = bpy.data.objects["FaceRig"]


def islands(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    seen = set()
    found = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack = [v]
        seen.add(v.index)
        group = []
        while stack:
            cur = stack.pop()
            group.append(cur.index)
            for e in cur.link_edges:
                other = e.other_vert(cur)
                if other.index not in seen:
                    seen.add(other.index)
                    stack.append(other)
        found.append(group)
    bm.free()
    return found


def read_keys(obj):
    keys = obj.data.shape_keys
    if keys is None:
        return {}
    out = {}
    for kb in keys.key_blocks:
        co = np.empty(len(obj.data.vertices) * 3, dtype=np.float64)
        kb.data.foreach_get("co", co)
        out[kb.name] = co.reshape(-1, 3)
    return out


def read_groups(obj):
    groups = {}
    for vg in obj.vertex_groups:
        weights = np.zeros(len(obj.data.vertices), dtype=np.float64)
        for i in range(len(obj.data.vertices)):
            try:
                weights[i] = vg.weight(i)
            except RuntimeError:
                pass
        groups[vg.name] = weights
    return groups


def build_object(name, local_verts, faces, group_weights, shape_keys, parent, matrix):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([Vector(v) for v in local_verts], [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.matrix_world = matrix
    for gname, weights in group_weights.items():
        idx = np.flatnonzero(weights > 1e-4)
        if len(idx) == 0:
            continue
        vg = obj.vertex_groups.new(name=gname)
        buckets = {}
        for i in idx:
            buckets.setdefault(round(float(weights[i]), 3), []).append(int(i))
        for w, ids in buckets.items():
            vg.add(ids, w, "REPLACE")
    if any(m.type == "ARMATURE" for m in []):
        pass
    mod = obj.modifiers.new("MixamoArmature", "ARMATURE")
    mod.object = mixamo
    if shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)
        basis = shape_keys.get("Basis")
        if basis is not None:
            obj.data.shape_keys.reference_key.data.foreach_set("co", np.asarray(basis, np.float32).ravel())
        for kname, co in shape_keys.items():
            if kname == "Basis":
                continue
            kb = obj.shape_key_add(name=kname, from_mix=False)
            kb.data.foreach_set("co", np.asarray(co, np.float32).ravel())
            kb.value = 0.0
    if body.data.materials:
        mesh.materials.append(body.data.materials[0])
    return obj


# Capture source data before editing the body.
src_keys = read_keys(body)
src_groups = read_groups(body)
local = np.empty(len(body.data.vertices) * 3, dtype=np.float64)
body.data.vertices.foreach_get("co", local)
local = local.reshape(-1, 3)
polys = [list(p.vertices) for p in body.data.polygons]
eye_sets = {}
mw = body.matrix_world
for group in islands(body.data):
    if len(group) != 449:
        continue
    xs = [(mw @ Vector(local[i])).x for i in group]
    eye_sets["L" if sum(xs) / len(xs) > 0 else "R"] = group
print("EYES", {k: len(v) for k, v in eye_sets.items()})

eye_all = set(eye_sets["L"]) | set(eye_sets["R"])
keep = [i for i in range(len(local)) if i not in eye_all]
remap = {old: new for new, old in enumerate(keep)}

def subset_faces(index_set, index_remap):
    out = []
    for poly in polys:
        if all(v in index_set for v in poly):
            out.append([index_remap[v] for v in poly])
    return out

def subset_keys(indices):
    out = {}
    for name, co in src_keys.items():
        out[name] = co[indices]
    return out

def subset_groups(indices):
    return {name: w[indices] for name, w in src_groups.items()}

# New body mesh without the eyeballs. Shape keys come along, minus the eye rows.
body_faces = subset_faces(set(keep), remap)
body_keys = subset_keys(keep)
body_groups = subset_groups(keep)
old_mw = body.matrix_world.copy()
old_parent = body.parent

# Replace the body mesh in place so the object, parenting, and modifier stay.
body.shape_key_clear()
new_mesh = bpy.data.meshes.new("Ch21_Body_mesh")
new_mesh.from_pydata([Vector(v) for v in local[keep]], [], body_faces)
new_mesh.update()
if body.data.materials:
    new_mesh.materials.append(body.data.materials[0])
old_mesh = body.data
body.data = new_mesh
bpy.data.meshes.remove(old_mesh)
# Restore groups and keys.
for name, weights in body_groups.items():
    idx = np.flatnonzero(weights > 1e-4)
    if len(idx) == 0:
        continue
    vg = body.vertex_groups.new(name=name)
    buckets = {}
    for i in idx:
        buckets.setdefault(round(float(weights[i]), 3), []).append(int(i))
    for w, ids in buckets.items():
        vg.add(ids, w, "REPLACE")
old_basis = body_keys["Basis"]
new_basis = local[keep]
print("BASIS DIFF", float(np.max(np.abs(old_basis - new_basis))))
body.shape_key_add(name="Basis", from_mix=False)
body.data.shape_keys.reference_key.data.foreach_set("co", np.asarray(new_basis, np.float32).ravel())
for name, co in body_keys.items():
    if name == "Basis":
        continue
    kb = body.shape_key_add(name=name, from_mix=False)
    kb.data.foreach_set("co", np.asarray(new_basis + (co - old_basis), np.float32).ravel())
    kb.value = 0.0
print("BODY VERTS", len(body.data.vertices))

side_label = {"L": "Left", "R": "Right"}
for side, indices in eye_sets.items():
    remap_e = {old: new for new, old in enumerate(indices)}
    faces = subset_faces(set(indices), remap_e)
    # Eyes keep the head bone only. Lid weights were crushing them.
    groups = {"mixamorig:Head": np.ones(len(indices))}
    eye = build_object(
        f"Eye_{side}", local[indices], faces, groups, {}, old_parent, old_mw,
    )
    center = world_of = None
    elocal = local[indices]
    eworld = np.array([(old_mw @ Vector(p))[:] for p in elocal])
    center = eworld.mean(axis=0)
    sign = 1 if side == "L" else -1
    poses = {
        f"eyeLookUp{side_label[side]}": ((1, 0, 0), -14),
        f"eyeLookDown{side_label[side]}": ((1, 0, 0), 14),
        f"eyeLookOut{side_label[side]}": ((0, 0, 1), -18 * sign),
        f"eyeLookIn{side_label[side]}": ((0, 0, 1), 18 * sign),
    }
    eye.shape_key_add(name="Basis", from_mix=False)
    for name, (axis, deg) in poses.items():
        R = Matrix.Rotation(math.radians(deg), 4, Vector(axis))
        c = Vector(center)
        moved_w = np.array([(c + R @ (Vector(p) - c))[:] for p in eworld])
        inv = np.array(eye.matrix_world.inverted())
        homo = np.concatenate([moved_w, np.ones((len(moved_w), 1))], axis=1)
        moved_l = (homo @ inv.T)[:, :3]
        kb = eye.shape_key_add(name=name, from_mix=False)
        kb.data.foreach_set("co", np.asarray(moved_l, np.float32).ravel())
        kb.value = 0.0
    print("EYE", side, len(indices))

# The face skin must not slide for eye-look. Those shapes now live on the eyes.
basis = np.empty(len(body.data.vertices) * 3, dtype=np.float64)
body.data.shape_keys.reference_key.data.foreach_get("co", basis)
for kb in body.data.shape_keys.key_blocks:
    if kb.name.startswith("eyeLook"):
        kb.data.foreach_set("co", basis.astype(np.float32))

# Jaw: rotate only the outer lower face. Leave the mouth cavity where it is.
base_l = basis.reshape(-1, 3)
m = np.array(body.matrix_world)
inv = np.array(body.matrix_world.inverted())
base_w = base_l @ m[:3, :3].T + m[:3, 3]
hinge = np.array(face.matrix_world @ face.data.bones["jaw"].head_local)
outer = (
    (base_w[:, 2] < 1.575)
    & (base_w[:, 2] > 1.48)
    & (base_w[:, 1] < -0.10)
    & (np.abs(base_w[:, 0]) < 0.09)
)
print("JAW VERTS", int(outer.sum()))

def jaw_local(degrees, slide):
    R = Matrix.Rotation(math.radians(degrees), 4, Vector((1, 0, 0)))
    c = Vector(hinge)
    out = base_w.copy()
    for i in np.flatnonzero(outer):
        moved = c + R @ (Vector(base_w[i]) - c) + Vector(slide)
        out[i] = moved[:]
    homo = np.concatenate([out, np.ones((len(out), 1))], axis=1)
    return (homo @ inv.T)[:, :3]

for name, deg, slide in (
    ("jawOpen", 18, (0, 0, 0)),
    ("jawForward", 8, (0, -0.006, 0)),
    ("jawLeft", 0, (0.01, 0, 0)),
    ("jawRight", 0, (-0.01, 0, 0)),
):
    kb = body.data.shape_keys.key_blocks[name]
    kb.data.foreach_set("co", np.asarray(jaw_local(deg, slide), np.float32).ravel())
    print("SET", name)

def make_prop(name, color, build):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = old_parent
    obj.matrix_world = Matrix.Identity(4)
    bm = bmesh.new()
    build(bm)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = mat.node_tree.nodes.get("Principled BSDF")
    if node:
        node.inputs["Base Color"].default_value = color
        node.inputs["Roughness"].default_value = 0.4
    mesh.materials.append(mat)
    vg = obj.vertex_groups.new(name="mixamorig:Head")
    vg.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    mod = obj.modifiers.new("MixamoArmature", "ARMATURE")
    mod.object = mixamo
    return obj

def row(bm, z, y):
    for i in range(-4, 5):
        geom = bmesh.ops.create_cube(bm, size=0.0045)
        bmesh.ops.scale(bm, verts=geom["verts"], vec=(0.65, 1.0, 1.35))
        bmesh.ops.translate(bm, verts=geom["verts"], vec=(i * 0.0036, y, z))

upper = make_prop("Teeth_Upper", (0.93, 0.91, 0.86, 1), lambda bm: row(bm, 1.566, -0.124))
lower = make_prop("Teeth_Lower", (0.9, 0.88, 0.82, 1), lambda bm: row(bm, 1.546, -0.122))
tongue = make_prop("Tongue", (0.75, 0.36, 0.38, 1), lambda bm: (
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.011),
    bmesh.ops.scale(bm, verts=bm.verts, vec=(1.35, 1.7, 0.4)),
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, -0.114, 1.542)),
)[-1])

def rotate_obj_key(obj, name, degrees, extra):
    co = np.empty(len(obj.data.vertices) * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    world = co.reshape(-1, 3)  # object matrix is identity
    R = Matrix.Rotation(math.radians(degrees), 4, Vector((1, 0, 0)))
    c = Vector((hinge[0], hinge[1], hinge[2]))
    moved = np.array([(c + R @ (Vector(p) - c) + Vector(extra))[:] for p in world])
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    kb = obj.shape_key_add(name=name, from_mix=False)
    kb.data.foreach_set("co", np.asarray(moved, np.float32).ravel())
    kb.value = 0.0

for obj in (lower, tongue):
    rotate_obj_key(obj, "jawOpen", 18, (0, 0, 0))
rotate_obj_key(tongue, "tongueOut", 8, (0, -0.014, -0.003))
print("PROPS", len(upper.data.vertices), len(lower.data.vertices), len(tongue.data.vertices))

# Body tongueOut was a face slide. Leave a near-rest key so the skin does not poke out.
tb = body.data.shape_keys.key_blocks.get("tongueOut")
if tb:
    tb.data.foreach_set("co", basis.astype(np.float32))

bpy.ops.object.select_all(action="DESELECT")
for obj in bpy.data.objects:
    if obj.type in {"MESH", "ARMATURE"} and obj != face:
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
print("EXPORTED", GLB)
