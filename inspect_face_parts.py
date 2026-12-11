"""Find whether the eyes and mouth interior can be split off the body mesh."""
import bpy
import bmesh
import numpy as np
from mathutils import Vector

bpy.ops.wm.open_mainfile(filepath=r"C:\Users\HP\3D Avatar\Ch21_face_rig.blend")
body = bpy.data.objects["Ch21_Body"]
arm = bpy.data.objects["FaceRig"]

print("MODS", [(m.name, m.type, getattr(m, "object", None) and m.object.name) for m in body.modifiers])
print("GROUPS", len(body.vertex_groups))
print("SHAPEKEYS", 0 if body.data.shape_keys is None else len(body.data.shape_keys.key_blocks))
print("MATERIALS", [m.name for m in body.data.materials])
print("FACERIG", arm is not None, "bones", len(arm.data.bones) if arm else 0)

bm = bmesh.new()
bm.from_mesh(body.data)
bm.verts.ensure_lookup_table()
# loose islands
islands = []
seen = set()
for v in bm.verts:
    if v.index in seen:
        continue
    stack = [v]
    seen.add(v.index)
    island = []
    while stack:
        cur = stack.pop()
        island.append(cur.index)
        for e in cur.link_edges:
            o = e.other_vert(cur)
            if o.index not in seen:
                seen.add(o.index)
                stack.append(o)
    islands.append(island)
islands.sort(key=len, reverse=True)
print("ISLANDS", len(islands), "sizes", [len(i) for i in islands[:12]])

mw = body.matrix_world
co = np.array([(mw @ v.co)[:] for v in body.data.vertices])

def bone_head(name):
    b = arm.data.bones[name]
    return np.array(arm.matrix_world @ b.head_local)

for side in ("L", "R"):
    c = bone_head(f"eye.{side}")
    d = np.linalg.norm(co - c, axis=1)
    for r in (0.012, 0.018, 0.025, 0.035):
        print(f"EYE {side} r={r} verts={int((d <= r).sum())} center={[round(float(x), 3) for x in c]}")

# mouth: vertices in front of the face, around the lip bones, inside the oral cavity (behind the lips, +Y from lip)
lip = bone_head("lip.B")
jaw = bone_head("jaw")
print("LIP", [round(float(x), 3) for x in lip], "JAW", [round(float(x), 3) for x in jaw])
print("BODY scale", [round(float(v), 4) for v in body.scale], "loc", [round(float(v), 4) for v in body.location])
print("DONE")
