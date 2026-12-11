"""Restyle this same girl: long layered blonde hair + dark jacket, in Mixamo mesh space."""
import math
import os
import random

import bmesh
import bpy
from mathutils import Vector

ROOT = r"C:\Users\HP\3D Avatar"
BLEND = os.path.join(ROOT, "Ch21_face_rig.blend")
GLB = os.path.join(ROOT, "Ch21_arkit.glb")
rng = random.Random(21)

bpy.ops.wm.open_mainfile(filepath=BLEND)
scene = bpy.context.scene
arm = bpy.data.objects["Armature"]
body = bpy.data.objects["Ch21_Body"]
old_hair = bpy.data.objects["Ch21_Hair"]
old_shirt = bpy.data.objects["Ch21_Shirt"]
face = bpy.data.objects.get("FaceRig")

for obj in (old_hair, old_shirt):
    obj.hide_render = True
    obj.hide_viewport = True
    obj.hide_set(True)

for name in ("Hair_Long", "Jacket"):
    obj = bpy.data.objects.get(name)
    if obj:
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh and mesh.users == 0:
            bpy.data.meshes.remove(mesh)

to_body = body.matrix_world.inverted()


def mat(name, color, rough=0.45, spec=0.35):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color[:3], 1.0)
    node = m.node_tree.nodes.get("Principled BSDF")
    if node:
        node.inputs["Base Color"].default_value = (*color[:3], 1.0)
        node.inputs["Roughness"].default_value = rough
        if "Specular IOR Level" in node.inputs:
            node.inputs["Specular IOR Level"].default_value = spec
    return m


def finalize(obj, material):
    """Put the object into the same transform space as the body, then skin it."""
    mesh = obj.data
    for v in mesh.vertices:
        world = Vector(v.co)  # authored in world metres
        v.co = to_body @ world
    mesh.update()
    # Match the body exactly. Do not parent in a way that applies Armature scale twice.
    obj.parent = body.parent
    obj.matrix_parent_inverse = body.matrix_parent_inverse.copy()
    obj.matrix_basis = body.matrix_basis.copy()
    for mod in list(obj.modifiers):
        if mod.type == "ARMATURE":
            obj.modifiers.remove(mod)
    mod = obj.modifiers.new("MixamoArmature", "ARMATURE")
    mod.object = arm
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.materials.clear()
    mesh.materials.append(material)
    return obj


def add_mesh(name):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj, mesh


def hair_card(bm, p0, p1, p2, width0, width1, width2):
    def side_of(a, b, width):
        tangent = (b - a).normalized()
        side = tangent.cross(Vector((0, 0, 1)))
        if side.length < 1e-4:
            side = tangent.cross(Vector((1, 0, 0)))
        return side.normalized() * width

    s0 = side_of(p0, p1, width0)
    s1 = side_of(p0, p2, width1)
    s2 = side_of(p1, p2, width2)
    verts = [
        bm.verts.new(p0 - s0), bm.verts.new(p0 + s0),
        bm.verts.new(p1 - s1), bm.verts.new(p1 + s1),
        bm.verts.new(p2 - s2), bm.verts.new(p2 + s2),
    ]
    bm.faces.new((verts[0], verts[1], verts[3], verts[2]))
    bm.faces.new((verts[2], verts[3], verts[5], verts[4]))


def build_hair():
    obj, mesh = add_mesh("Hair_Long")
    bm = bmesh.new()
    roots = []
    # Crown and back of head only. Skip the face hemisphere so cards do not cover her features.
    for i in range(140):
        ang = (i / 140) * math.tau
        # Prefer back/sides: keep front roots only at temples.
        front = math.sin(ang) < -0.35
        if front and abs(math.cos(ang)) < 0.55:
            continue
        r = 0.062 + 0.03 * abs(math.sin(ang * 2))
        roots.append(Vector((
            math.cos(ang) * r * 0.98,
            -0.02 + math.sin(ang) * r * 0.7,
            1.69 + 0.035 * math.cos(ang * 2),
        )))
    for _ in range(60):
        ang = rng.uniform(-0.2, math.tau - 0.2)
        if math.sin(ang) < -0.45 and abs(math.cos(ang)) < 0.5:
            continue
        r = rng.uniform(0.01, 0.055)
        roots.append(Vector((math.cos(ang) * r, 0.01 + math.sin(ang) * r * 0.55, 1.71 + rng.uniform(0, 0.025))))
    # Dense crown cap so the top of the head is not bald.
    for _ in range(90):
        ang = rng.random() * math.tau
        r = rng.uniform(0.0, 0.06)
        roots.append(Vector((
            math.cos(ang) * r,
            -0.01 + math.sin(ang) * r * 0.45,
            1.725 + 0.02 * math.sqrt(max(0.0, 1 - (r / 0.06) ** 2)),
        )))
    # Soft side-swept fringe: stays beside the face, not over the nose.
    for i in range(16):
        t = i / 15
        roots.append(Vector((-0.045 - 0.04 * t, -0.11 - 0.01 * t, 1.695 - 0.01 * t)))
        roots.append(Vector((0.05 + 0.03 * t, -0.10 - 0.01 * t, 1.69 - 0.008 * t)))

    for root in roots:
        side = 1.0 if root.x >= 0 else -1.0
        back = max(0.0, root.y + 0.02)
        length = rng.uniform(0.48, 0.66) if back > 0 else rng.uniform(0.34, 0.48)
        if root.z > 1.72 and abs(root.x) < 0.06 and abs(root.y) < 0.06:
            length = rng.uniform(0.22, 0.40)  # crown fill
        if root.y < -0.09:
            length = rng.uniform(0.12, 0.22)
        sway = side * (0.04 + back * 0.2) + rng.uniform(-0.01, 0.01)
        mid = Vector((
            root.x * 1.15 + sway * 0.4,
            root.y + 0.02 - length * 0.18,
            root.z - length * 0.40,
        ))
        tip = Vector((
            root.x * 1.25 + sway,
            max(root.y + 0.04 - length * 0.05, -0.08),
            max(root.z - length, 1.08),
        ))
        # Keep every control point out of the face box.
        for p in (root, mid, tip):
            if p.y < -0.08 and abs(p.x) < 0.045 and 1.50 < p.z < 1.68:
                p.y = -0.06
                p.x = math.copysign(max(abs(p.x), 0.055), p.x if p.x else side)
        w0 = rng.uniform(0.01, 0.016)
        hair_card(bm, root, mid, tip, w0, w0 * 0.85, w0 * 0.28)

    bm.to_mesh(mesh)
    bm.free()
    finalize(obj, mat("Hair_Long_mat", (0.90, 0.74, 0.46), rough=0.32, spec=0.28))
    obj.vertex_groups.new(name="mixamorig:Head").add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    zs = [(obj.matrix_world @ v.co).z for v in mesh.vertices]
    print("HAIR", len(mesh.vertices), "worldz", min(zs), max(zs))
    return obj


def build_jacket():
    obj, mesh = add_mesh("Jacket")
    bm = bmesh.new()
    rings, segs = 10, 20
    for ri in range(rings):
        t = ri / (rings - 1)
        z = 1.10 + t * 0.37
        waist = 0.92 + 0.14 * math.sin(t * math.pi)
        shoulder = 1.0 + 0.12 * t
        rx, ry = 0.178 * waist * shoulder, 0.135 * waist
        for si in range(segs):
            a = (si / segs) * math.tau
            bm.verts.new((math.cos(a) * rx, math.sin(a) * ry - 0.01, z))
    bm.verts.ensure_lookup_table()
    for ri in range(rings - 1):
        for si in range(segs):
            bm.faces.new((
                bm.verts[ri * segs + si],
                bm.verts[ri * segs + (si + 1) % segs],
                bm.verts[(ri + 1) * segs + (si + 1) % segs],
                bm.verts[(ri + 1) * segs + si],
            ))
    kill = [f for f in bm.faces if (c := f.calc_center_median()).y < -0.085 and abs(c.x) < 0.048 and c.z > 1.22]
    if kill:
        bmesh.ops.delete(bm, geom=kill, context="FACES")

    # Low standing collar around the neck.
    collar = []
    for i in range(14):
        a = -0.85 + 1.7 * (i / 13)
        collar.append(bm.verts.new((math.sin(a) * 0.078, -0.05 - 0.04 * math.cos(a), 1.448)))
    for i in range(14):
        a = -0.85 + 1.7 * (i / 13)
        collar.append(bm.verts.new((math.sin(a) * 0.086, -0.055 - 0.045 * math.cos(a), 1.478)))
    for i in range(13):
        bm.faces.new((collar[i], collar[i + 1], collar[i + 15], collar[i + 14]))

    for side in (-1.0, 1.0):
        prev = None
        for si in range(10):
            t = si / 9
            # Start under the shoulder so the sleeve joins the torso.
            x = side * (0.12 + t * 0.36)
            z = 1.40 - t * 0.02
            y = 0.0
            rad = 0.062 - t * 0.016
            ring = [bm.verts.new((x, y + math.cos(a) * rad, z + math.sin(a) * rad)) for a in (k / 10 * math.tau for k in range(10))]
            if prev is not None:
                for k in range(10):
                    bm.faces.new((prev[k], prev[(k + 1) % 10], ring[(k + 1) % 10], ring[k]))
            prev = ring

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    finalize(obj, mat("Jacket_mat", (0.18, 0.12, 0.09), rough=0.38, spec=0.42))

    # Weights from world positions.
    for vg in list(obj.vertex_groups):
        obj.vertex_groups.remove(vg)
    names = [
        "mixamorig:Spine", "mixamorig:Spine1", "mixamorig:Spine2",
        "mixamorig:LeftShoulder", "mixamorig:RightShoulder",
        "mixamorig:LeftArm", "mixamorig:RightArm",
        "mixamorig:LeftForeArm", "mixamorig:RightForeArm",
    ]
    groups = {n: obj.vertex_groups.new(name=n) for n in names}
    for i, v in enumerate(mesh.vertices):
        p = obj.matrix_world @ v.co
        x, _, z = p.x, p.y, p.z
        if abs(x) > 0.20:
            side = "Left" if x > 0 else "Right"
            if abs(x) > 0.38:
                groups[f"mixamorig:{side}ForeArm"].add([i], 1.0, "REPLACE")
            elif abs(x) > 0.27:
                groups[f"mixamorig:{side}Arm"].add([i], 0.7, "REPLACE")
                groups[f"mixamorig:{side}ForeArm"].add([i], 0.3, "REPLACE")
            else:
                groups[f"mixamorig:{side}Shoulder"].add([i], 0.35, "REPLACE")
                groups[f"mixamorig:{side}Arm"].add([i], 0.65, "REPLACE")
        elif z < 1.22:
            groups["mixamorig:Spine"].add([i], 0.55, "REPLACE")
            groups["mixamorig:Spine1"].add([i], 0.45, "REPLACE")
        elif z < 1.36:
            groups["mixamorig:Spine1"].add([i], 0.55, "REPLACE")
            groups["mixamorig:Spine2"].add([i], 0.45, "REPLACE")
        else:
            groups["mixamorig:Spine2"].add([i], 1.0, "REPLACE")
    print("JACKET", len(mesh.vertices), "worldz", min((obj.matrix_world @ v.co).z for v in mesh.vertices), max((obj.matrix_world @ v.co).z for v in mesh.vertices))
    return obj


hair = build_hair()
jacket = build_jacket()

bpy.ops.object.select_all(action="DESELECT")
for obj in bpy.data.objects:
    if obj.type in {"MESH", "ARMATURE"} and obj not in (face, old_hair, old_shirt):
        obj.hide_set(False)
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
