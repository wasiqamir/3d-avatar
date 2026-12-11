"""See whether the rebuilt body lost smooth normals and has too many bone weights."""
import bpy
import numpy as np

bpy.ops.wm.open_mainfile(filepath=r"C:\Users\HP\3D Avatar\Ch21_face_rig.blend")

def report(obj):
    mesh = obj.data
    sharp = sum(1 for e in mesh.edges if e.use_edge_sharp)
    over = 0
    worst = 0
    for v in mesh.vertices:
        n = len(v.groups)
        worst = max(worst, n)
        if n > 4:
            over += 1
    print(
        obj.name,
        "verts", len(mesh.vertices),
        "custom_normals", bool(mesh.has_custom_normals),
        "sharp_edges", sharp,
        "verts_over_4_weights", over,
        "max_weights", worst,
        "materials", [m.name for m in mesh.materials if m],
    )

for name in ("Ch21_Body", "Ch21_Shirt", "Ch21_Eyelasshes"):
    report(bpy.data.objects[name])
