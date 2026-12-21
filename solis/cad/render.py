"""Render SOLIS-1 orthographic CAD views with Blender 4.5 Cycles.
Usage using the bpy wheel (Python 3.11): python render.py full cut --size 2400
Requires render-mesh.json exported by solis_cad.py and Pillow (post-trim).
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / ".render"))
import bpy as b
from mathutils import Vector


def color(c):
    return tuple(
        ((int(c[i : i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in [0, 2, 4]
    ) + (1,)


def surface(name, base, metal, rough, coat=0):
    m = b.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    for key, value in [
        ("Base Color", color(base)),
        ("Metallic", metal),
        ("Roughness", rough),
        ("Coat Weight", coat),
        ("Coat Roughness", 0.15),
    ]:
        p.inputs[key].default_value = value
    m.diffuse_color = color(base)
    return m


# Rendering appearance, distinct from the thermal optical properties.
palette = {
    "rail": ("B7C7D3", 0.84, 0.27),
    "al": ("A4B5CB", 0.85, 0.27),
    "steel": ("CCD5DB", 0.84, 0.23),
    "darksteel": ("536076", 0.77, 0.27),
    "gold": ("F9B131", 0.85, 0.30),
    "bus": ("EBE0C1", 0.67, 0.31),
    "tin": ("BAC4D4", 0.68, 0.22),
    "copper": ("C98534", 0.73, 0.30),
    "cell": ("102260", 0.42, 0.29, 0.23),
    "cellB": ("1A1B57", 0.42, 0.32, 0.18),
    "cellC": ("132D73", 0.42, 0.27, 0.25),
    "collector": ("516CA4", 0.44, 0.38),
    "substrate": ("161F2A", 0.28, 0.47),
    "ceramic": ("EEE2CF", 0.12, 0.33),
    "battery": ("E2A436", 0.6, 0.37, 0.45),
    "blackwrap": ("15202C", 0.24, 0.39),
    "foil": ("A7B3B7", 0.28, 0.36),
    "chip": ("222733", 0.21, 0.46),
    "recess": ("0B1019", 0.08, 0.82),
    "tan": ("C4A88F", 0.21, 0.54),
    "pcb": ("136E5E", 0.19, 0.47, 0.12),
    "payload": ("18765F", 0.28, 0.48, 0.18),
    "eps": ("1D7965", 0.19, 0.42, 0.18),
    "pcbtrace": ("4DB491", 0.30, 0.46),
}


def object_to_scene(name, data):
    obj = b.data.objects.new(name, data)
    b.context.scene.collection.objects.link(obj)
    return obj


def light(name, position, watts, width, height, tint, target=(0, 0, 0), spec=1):
    ld = b.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.energy = watts
    ld.color = tint
    ld.size = width
    ld.size_y = height
    ld.specular_factor = spec
    obj = object_to_scene(name, ld)
    obj.location = Vector(position)
    obj.rotation_euler = (
        (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    )
    return obj


def setup(res, spp, device):
    b.ops.wm.read_factory_settings(use_empty=True)
    s = b.context.scene
    s.render.engine = "CYCLES"
    if device != "CPU":
        addon = b.context.preferences.addons["cycles"].preferences
        addon.compute_device_type = device
        addon.get_devices()
        for d in addon.devices:
            d.use = d.type == device
        if any(d.use for d in addon.devices):
            s.cycles.device = "GPU"
            print("Device", [d.name for d in addon.devices if d.use])
    s.cycles.samples = spp
    s.cycles.use_denoising = True
    s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.cycles.max_bounces = 5
    s.cycles.diffuse_bounces = 3
    s.cycles.glossy_bounces = 4
    s.cycles.sample_clamp_indirect = 4
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.03
    s.cycles.adaptive_min_samples = 4
    s.render.resolution_x = res
    s.render.resolution_y = res
    s.render.resolution_percentage = 100
    s.render.film_transparent = True
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.image_settings.color_depth = "8"
    s.render.image_settings.compression = 28
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = -0.40
    s.world = b.data.worlds.new("Softbox")
    s.world.use_nodes = True
    nodes = s.world.node_tree.nodes
    bg = nodes.get("Background")
    bg.inputs["Strength"].default_value = 0.62
    tex = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    lnk = s.world.node_tree.links
    lnk.new(tex.outputs["Normal"], sep.inputs[0])
    lnk.new(sep.outputs["Z"], ramp.inputs[0])
    ramp.color_ramp.elements[0].color = (0.81, 0.89, 1, 1)
    ramp.color_ramp.elements[1].color = (0.28, 0.31, 0.35, 1)
    ramp.color_ramp.elements.new(0.12).color = (0.34, 0.38, 0.45, 1)
    ramp.color_ramp.elements.new(0.6).color = (0.94, 0.97, 1, 1)
    lnk.new(ramp.outputs[0], bg.inputs["Color"])
    light("North", (-3.3, -4.7, 4.6), 460, 4.2, 4.8, (1, 0.965, 0.91))
    light("East", (4.3, -1.2, 1.5), 175, 3.4, 2.8, (0.79, 0.9, 1))
    light("Edge", (2.6, 4, 3.5), 310, 3.9, 1.3, (0.86, 0.94, 1))
    light("Top", (2.8, 1, 6), 100, 3.2, 3.8, (1, 0.97, 0.91))
    light("Tall", (2.4, -5.7, -1.3), 155, 1.8, 5.8, (1, 0.965, 0.89))
    # Narrow low softboxes in the rails' reflection paths.
    light("Ribbon", (-4.3, -4.5, -1.1), 102, 2.3, 0.7, (0.88, 0.97, 1))
    light("Soft edge", (5, 2.8, -1.1), 62, 2.4, 0.95, (0.82, 0.92, 1))
    c = b.data.cameras.new("Orthographic")
    c.type = "ORTHO"
    c.ortho_scale = 3.10
    s.camera = object_to_scene("CAD camera", c)
    return s


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("views", nargs="+", choices=["full", "cut", "stack"])
    ap.add_argument("--size", type=int, default=2400)
    ap.add_argument("--samples", type=int, default=20)
    ap.add_argument("--device", default="OPTIX")
    ap.add_argument("--prefix", default="")
    o = ap.parse_args()
    s = setup(o.size, o.samples, o.device)
    materials = {n: surface(n, *a) for n, a in palette.items()}
    parts = defaultdict(lambda: ([], []))
    for name, group, mat, verts, faces in json.loads(
        Path("render-mesh.json").read_text(encoding="utf-8")
    ):
        v, f = parts[(name, group, mat)]
        offset = len(v)
        v.extend((x / 60, y / 60, z / 60) for x, y, z in verts)
        f.extend((a + offset, b + offset, c + offset) for a, b, c in faces)
    objects = []
    for (name, group, mat), (v, f) in parts.items():
        data = b.data.meshes.new(name)
        data.from_pydata(v, [], f)
        data.materials.append(materials[mat])
        obj = object_to_scene(name, data)
        objects.append((name, group, obj))
    for view in o.views:
        for name, group, obj in objects:
            hide = group == "Top deck" or name in ("Solar -Y", "Solar +X", "Rail 2")
            obj.hide_render = (
                hide
                if view == "cut"
                else (
                    group
                    not in ("Payload", "Avionics", "Battery", "Power", "Standoffs")
                    if view == "stack"
                    else False
                )
            )
        s.camera.location = {
            "full": (4.8, -7, 4.25),
            "cut": (5.5, -7.3, 4.15),
            "stack": (5.5, -7.3, 4.15),
        }[view]
        s.camera.rotation_euler = (
            (-s.camera.location).to_track_quat("-Z", "Y").to_euler()
        )
        s.render.filepath = str(Path(o.prefix + view + ".png").resolve())
        b.ops.render.render(write_still=True)
        from PIL import Image

        im = Image.open(s.render.filepath).convert("RGBA")
        x0, y0, x1, y1 = im.getbbox()
        assert min(x0, y0, o.size - x1, o.size - y1) > 1
        im.crop((x0 - 2, y0 - 2, x1 + 2, y1 + 2)).save(
            s.render.filepath, compress_level=6
        )


if __name__ == "__main__":
    run()
