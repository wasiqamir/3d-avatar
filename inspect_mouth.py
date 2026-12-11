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
islands.sort(key=len)

# smallest two at head height are eyes: 449 verts
eyes = [i for i in islands if len(i) == 449]
head = max(islands, key=len)
mw = body.matrix_world
co = np.array([(mw @ body.data.vertices[i].co)[:] for i in range(len(body.data.vertices))])

# dominant mixamo group on one eye vert
eye_idx = eyes[0][0]
vg_weights = []
for vg in body.vertex_groups:
    try:
        w = vg.weight(eye_idx)
    except RuntimeError:
        continue
    if w > 0.01:
        vg_weights.append((round(w, 3), vg.name))
vg_weights.sort(reverse=True)
print("EYE VERT GROUPS", vg_weights[:8])

head_co = co[head]
# mouth box
sel = head_co[(head_co[:, 2] > 1.50) & (head_co[:, 2] < 1.62) & (np.abs(head_co[:, 0]) < 0.04)]
print("MOUTH BOX", len(sel), "y", round(float(sel[:, 1].min()), 3), round(float(sel[:, 1].max()), 3))
# split front lip vs back cavity by y
for ycut in (-0.12, -0.11, -0.10, -0.09):
    front = np.sum(sel[:, 1] < ycut)
    back = np.sum(sel[:, 1] >= ycut)
    print(f"ycut {ycut} front {front} back {back}")
