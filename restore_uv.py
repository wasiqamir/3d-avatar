"""Copy UVs from the original Mixamo FBX onto the split body and eyes."""
import os

import bpy
from mathutils import kdtree

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")
FBX = os.path.join(ROOT, "Ch21_nonPBR.fbx")
GLB = os.path.join(ROOT, "Ch21_arkit.glb")

bpy.ops.wm.open_mainfile(filepath=BLEND)
body_mat = bpy.data.materials["Ch21_body"]
for node in body_mat.node_tree.nodes:
    if node.type == "UVMAP":
        print("MAT UV", node.uv_map)
    if node.type == "TEX_IMAGE":
        print("TEX", node.image.name if node.image else None)

before = {obj.name for obj in bpy.data.objects}
bpy.ops.import_scene.fbx(filepath=FBX)
imported = [obj for obj in bpy.data.objects if obj.name not in before]
src = None
for obj in imported:
    if obj.type == "MESH" and len(obj.data.vertices) == 10050:
        src = obj
        break
if src is None:
    raise SystemExit("original body not found")
print("SRC", src.name, "uv", [u.name for u in src.data.uv_layers])

src_uv = src.data.uv_layers[0].data
vert_uv = [None] * len(src.data.vertices)
for poly in src.data.polygons:
    for li in poly.loop_indices:
        vi = src.data.loops[li].vertex_index
        if vert_uv[vi] is None:
            vert_uv[vi] = src_uv[li].uv.copy()

kd = kdtree.KDTree(len(src.data.vertices))
for i, v in enumerate(src.data.vertices):
    kd.insert(src.matrix_world @ v.co, i)
kd.balance()


def copy_uv(obj):
    mesh = obj.data
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    layer = mesh.uv_layers.new(name="UVMap")
    worst = 0.0
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            _co, index, dist = kd.find(obj.matrix_world @ mesh.vertices[vi].co)
            worst = max(worst, dist)
            layer.data[li].uv = vert_uv[index]
    print("COPIED", obj.name, "worst", round(worst, 6))


for name in ("Ch21_Body", "Eye_L", "Eye_R"):
    copy_uv(bpy.data.objects[name])

for obj in imported:
    mesh = obj.data if obj.type == "MESH" else None
    bpy.data.objects.remove(obj, do_unlink=True)
    if mesh is not None and mesh.users == 0:
        bpy.data.meshes.remove(mesh)

face = bpy.data.objects["FaceRig"]
body = bpy.data.objects["Ch21_Body"]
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
print("UV RESTORED")
