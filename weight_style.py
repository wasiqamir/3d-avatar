"""Manually skin the new hair and jacket to this girl's Mixamo bones, then re-export."""
import os

import bpy
import numpy as np

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")
GLB = os.path.join(ROOT, "Ch21_arkit.glb")

bpy.ops.wm.open_mainfile(filepath=BLEND)
arm = bpy.data.objects["Armature"]
hair = bpy.data.objects["Hair_Long"]
jacket = bpy.data.objects["Jacket"]
body = bpy.data.objects["Ch21_Body"]
old_hair = bpy.data.objects["Ch21_Hair"]
old_shirt = bpy.data.objects["Ch21_Shirt"]
face = bpy.data.objects.get("FaceRig")


def clear_groups(obj):
    for vg in list(obj.vertex_groups):
        obj.vertex_groups.remove(vg)


def ensure_mod(obj):
    obj.parent = arm
    for mod in list(obj.modifiers):
        if mod.type == "ARMATURE":
            obj.modifiers.remove(mod)
    mod = obj.modifiers.new("MixamoArmature", "ARMATURE")
    mod.object = arm


def world_co(obj):
    co = np.empty(len(obj.data.vertices) * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    local = co.reshape(-1, 3)
    m = np.array(obj.matrix_world)
    return local @ m[:3, :3].T + m[:3, 3]


# Hair follows the head.
clear_groups(hair)
ensure_mod(hair)
hair.vertex_groups.new(name="mixamorig:Head").add(list(range(len(hair.data.vertices))), 1.0, "REPLACE")
print("HAIR", len(hair.vertex_groups), len(hair.data.vertices))

# Jacket: torso on spine chain, sleeves on arms.
clear_groups(jacket)
ensure_mod(jacket)
jw = world_co(jacket)
n = len(jacket.data.vertices)
groups = {
    "mixamorig:Spine": jacket.vertex_groups.new(name="mixamorig:Spine"),
    "mixamorig:Spine1": jacket.vertex_groups.new(name="mixamorig:Spine1"),
    "mixamorig:Spine2": jacket.vertex_groups.new(name="mixamorig:Spine2"),
    "mixamorig:LeftShoulder": jacket.vertex_groups.new(name="mixamorig:LeftShoulder"),
    "mixamorig:RightShoulder": jacket.vertex_groups.new(name="mixamorig:RightShoulder"),
    "mixamorig:LeftArm": jacket.vertex_groups.new(name="mixamorig:LeftArm"),
    "mixamorig:RightArm": jacket.vertex_groups.new(name="mixamorig:RightArm"),
    "mixamorig:LeftForeArm": jacket.vertex_groups.new(name="mixamorig:LeftForeArm"),
    "mixamorig:RightForeArm": jacket.vertex_groups.new(name="mixamorig:RightForeArm"),
}
for i, p in enumerate(jw):
    x, y, z = p
    if abs(x) > 0.20:
        # Sleeve
        side = "Left" if x > 0 else "Right"
        if abs(x) > 0.36:
            groups[f"mixamorig:{side}ForeArm"].add([i], 1.0, "REPLACE")
        elif abs(x) > 0.26:
            groups[f"mixamorig:{side}Arm"].add([i], 0.75, "REPLACE")
            groups[f"mixamorig:{side}ForeArm"].add([i], 0.25, "REPLACE")
        else:
            groups[f"mixamorig:{side}Shoulder"].add([i], 0.35, "REPLACE")
            groups[f"mixamorig:{side}Arm"].add([i], 0.65, "REPLACE")
    else:
        # Torso
        if z < 1.22:
            groups["mixamorig:Spine"].add([i], 0.55, "REPLACE")
            groups["mixamorig:Spine1"].add([i], 0.45, "REPLACE")
        elif z < 1.36:
            groups["mixamorig:Spine1"].add([i], 0.55, "REPLACE")
            groups["mixamorig:Spine2"].add([i], 0.45, "REPLACE")
        else:
            groups["mixamorig:Spine2"].add([i], 1.0, "REPLACE")
print("JACKET", len(jacket.vertex_groups), n)

bpy.ops.object.select_all(action="DESELECT")
for obj in bpy.data.objects:
    if obj.type in {"MESH", "ARMATURE"} and obj not in (face, old_hair, old_shirt):
        obj.hide_set(False)
        obj.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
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
