"""Restore Mixamo smooth normals and keep only the four strongest bone weights."""
import os
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Vector

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")
FBX = os.path.join(ROOT, "Ch21_nonPBR.fbx")
GLB = os.path.join(ROOT, "Ch21_arkit.glb")

bpy.ops.wm.open_mainfile(filepath=BLEND)


def corner_normals(mesh):
    arr = np.empty(len(mesh.loops) * 3, dtype=np.float32)
    mesh.corner_normals.foreach_get("vector", arr)
    return arr.reshape(-1, 3)


def normal_matrix(obj):
    return obj.matrix_world.to_3x3().inverted().transposed()


def pos_key(co):
    return (round(co.x, 5), round(co.y, 5), round(co.z, 5))


before = {obj.name for obj in bpy.data.objects}
bpy.ops.import_scene.fbx(filepath=FBX)
imported = [obj for obj in bpy.data.objects if obj.name not in before]
src = next(obj for obj in imported if obj.type == "MESH" and len(obj.data.vertices) == 10050)
print("SRC", src.name, "custom", src.data.has_custom_normals)

src_loops = corner_normals(src.data)
src_nm = normal_matrix(src)
buckets = defaultdict(list)
for poly in src.data.polygons:
    face_n = (src_nm @ poly.normal).normalized()
    for li in poly.loop_indices:
        vi = src.data.loops[li].vertex_index
        world = src.matrix_world @ src.data.vertices[vi].co
        corner_n = (src_nm @ Vector(src_loops[li])).normalized()
        buckets[pos_key(world)].append((face_n, corner_n))


def restore_normals(obj):
    mesh = obj.data
    nm = normal_matrix(obj)
    to_local = obj.matrix_world.to_3x3().transposed()
    out = [Vector((0, 0, 1))] * len(mesh.loops)
    missed = 0
    for poly in mesh.polygons:
        face_n = (nm @ poly.normal).normalized()
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            world = obj.matrix_world @ mesh.vertices[vi].co
            cands = buckets.get(pos_key(world))
            if not cands:
                missed += 1
                chosen = (nm @ mesh.vertices[vi].normal).normalized()
            else:
                chosen = max(cands, key=lambda item: face_n.dot(item[0]))[1]
            out[li] = (to_local @ chosen).normalized()
    mesh.normals_split_custom_set(out)
    print("NORMALS", obj.name, "loops", len(out), "missed", missed, "custom", mesh.has_custom_normals)


for name in ("Ch21_Body", "Eye_L", "Eye_R"):
    restore_normals(bpy.data.objects[name])

body = bpy.data.objects["Ch21_Body"]
if body.data.shape_keys:
    basis_n = body.data.shape_keys.key_blocks[0].normals_split_get()
    custom_n = corner_normals(body.data)[0]
    print("BASIS0", [round(v, 4) for v in basis_n[:3]], "CUSTOM0", [round(float(v), 4) for v in custom_n])


def limit_weights(obj, keep=4):
    mesh = obj.data
    names = [vg.name for vg in obj.vertex_groups]
    if not names:
        return
    chosen = []
    over = 0
    for v in mesh.vertices:
        items = [(g.group, g.weight) for g in v.groups if g.weight > 1e-6]
        if len(items) > keep:
            over += 1
        items.sort(key=lambda item: -item[1])
        items = items[:keep]
        total = sum(weight for _, weight in items) or 1.0
        chosen.append([(index, weight / total) for index, weight in items])
    for vg in list(obj.vertex_groups):
        obj.vertex_groups.remove(vg)
    groups = [obj.vertex_groups.new(name=name) for name in names]
    buckets_w = defaultdict(list)
    for vi, items in enumerate(chosen):
        for index, weight in items:
            buckets_w[(index, round(weight, 4))].append(vi)
    for (index, weight), vis in buckets_w.items():
        groups[index].add(vis, weight, "REPLACE")
    print("WEIGHTS", obj.name, "trimmed", over)


for obj in bpy.data.objects:
    if obj.type == "MESH" and obj.vertex_groups and any(m.type == "ARMATURE" for m in obj.modifiers):
        limit_weights(obj)


def soften(mat, floor):
    node = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if mat.node_tree else None
    if node is None:
        print("MAT", mat.name, "no principled")
        return
    rough = node.inputs["Roughness"]
    spec = node.inputs.get("Specular IOR Level")
    print(
        "MAT", mat.name,
        "rough", round(rough.default_value, 3),
        "linked" if rough.is_linked else "plain",
        "spec", None if spec is None else round(spec.default_value, 3),
    )
    if (not rough.is_linked) and rough.default_value < floor:
        rough.default_value = floor
        print("  raised roughness to", floor)


for obj in bpy.data.objects:
    if obj.type != "MESH":
        continue
    floor = 0.55 if obj.name in {"Ch21_Shirt", "Ch21_Pants", "Ch21_Shoes"} else None
    if floor is None:
        continue
    for mat in obj.data.materials:
        if mat:
            soften(mat, floor)

for obj in imported:
    mesh = obj.data if obj.type == "MESH" else None
    bpy.data.objects.remove(obj, do_unlink=True)
    if mesh is not None and mesh.users == 0:
        bpy.data.meshes.remove(mesh)

face = bpy.data.objects["FaceRig"]
bpy.ops.object.select_all(action="DESELECT")
for obj in bpy.data.objects:
    if obj.type in {"MESH", "ARMATURE"} and obj != face:
        obj.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("SAVED")
bpy.ops.export_scene.gltf(
    filepath=GLB,
    export_format="GLB",
    use_selection=True,
    export_skins=True,
    export_morph=True,
    export_morph_normal=False,
    export_animations=False,
)
print("EXPORTED", GLB)
