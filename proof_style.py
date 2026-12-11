"""Front render of the restyled girl."""
import os
import sys

import bpy

sys.path.insert(0, r"C:\Users\HP\3D Avatar\captureforge")
from captureforge.face import autofit

ROOT = r"C:\Users\HP\3D Avatar"
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "Ch21_face_rig.blend"))
scene = bpy.context.scene
parts = []
for name in (
    "Ch21_Body", "Ch21_Eyelasshes", "Ch21_Pants", "Ch21_Shoes",
    "Eye_L", "Eye_R", "Teeth_Upper", "Teeth_Lower", "Tongue",
    "Hair_Long", "Jacket",
):
    obj = bpy.data.objects.get(name)
    if obj:
        obj.hide_render = False
        parts.append(obj)
cam = {"cx": 0.0, "cz": 1.35, "scale": 1.05, "y": -1.6, "depth": 0.8}
autofit.render_front(scene, parts, os.path.join(ROOT, "proof_style.png"), cam, size=720, color_type="MATERIAL")
cam2 = {"cx": 0.0, "cz": 1.55, "scale": 0.55, "y": -1.0, "depth": 0.5}
autofit.render_front(scene, parts, os.path.join(ROOT, "proof_style_bust.png"), cam2, size=720, color_type="MATERIAL")
print("WROTE proofs")
