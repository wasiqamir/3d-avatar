"""Remove the restyle and restore the original Mixamo hair and shirt."""
import os

import bpy

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")
GLB = os.path.join(ROOT, "Ch21_arkit.glb")

bpy.ops.wm.open_mainfile(filepath=BLEND)
face = bpy.data.objects.get("FaceRig")
body = bpy.data.objects["Ch21_Body"]

for name in ("Hair_Long", "Jacket"):
    obj = bpy.data.objects.get(name)
    if obj is None:
        continue
    mesh = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if mesh is not None and mesh.users == 0:
        bpy.data.meshes.remove(mesh)
    print("REMOVED", name)

for name in ("Ch21_Hair", "Ch21_Shirt"):
    obj = bpy.data.objects[name]
    obj.hide_render = False
    obj.hide_viewport = False
    obj.hide_set(False)
    print("RESTORED", name)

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
