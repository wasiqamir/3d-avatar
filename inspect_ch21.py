import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=r"C:\Users\HP\3D Avatar\Ch21_nonPBR.fbx")

print("=== OBJECTS ===")
for obj in bpy.data.objects:
    extra = ""
    if obj.type == "MESH":
        extra = f" verts={len(obj.data.vertices)} polys={len(obj.data.polygons)}"
    elif obj.type == "ARMATURE":
        extra = f" bones={len(obj.data.bones)}"
    loc = tuple(round(v, 3) for v in obj.location)
    print(f"{obj.type:10} {obj.name} loc={loc}{extra}")

print("=== MESH BOUNDS ===")
for obj in bpy.data.objects:
    if obj.type != "MESH":
        continue
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    # world bbox via matrix
    mw = obj.matrix_world
    corners = []
    for x in (min(xs), max(xs)):
        for y in (min(ys), max(ys)):
            for z in (min(zs), max(zs)):
                corners.append(mw @ __import__("mathutils").Vector((x, y, z)))
    minc = [min(c[i] for c in corners) for i in range(3)]
    maxc = [max(c[i] for c in corners) for i in range(3)]
    print(obj.name, "world", [round(v, 3) for v in minc], [round(v, 3) for v in maxc])

print("=== MATERIALS ===")
for mat in bpy.data.materials:
    print(mat.name)
print("DONE")
