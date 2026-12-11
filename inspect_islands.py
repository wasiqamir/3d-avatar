import bpy
import bmesh
import numpy as np

bpy.ops.wm.open_mainfile(filepath=r"C:\Users\HP\3D Avatar\Ch21_face_rig.blend")
body = bpy.data.objects["Ch21_Body"]
bm = bmesh.new()
bm.from_mesh(body.data)
bm.verts.ensure_lookup_table()
seen = set()
islands = []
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

mw = body.matrix_world
co = np.array([(mw @ v.co)[:] for v in body.data.vertices])
print("count", len(islands))
for n, island in enumerate(sorted(islands, key=len, reverse=True)):
    pts = co[island]
    c = pts.mean(axis=0)
    lo = pts.min(axis=0)
    hi = pts.max(axis=0)
    size = hi - lo
    print(
        f"I{n} n={len(island):5} center={[round(float(x),3) for x in c]} "
        f"size={[round(float(x),3) for x in size]} z={round(float(lo[2]),3)}-{round(float(hi[2]),3)}"
    )
