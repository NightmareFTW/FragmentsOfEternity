"""Generate a stylized elemental-crystal character bust portrait as a
transparent PNG, ready for Unity's RPG -> Import Portraits menu
(Assets/Editor/PortraitSetup.cs), which expects files named after the
HeroData asset (spaces stripped) in Assets/Art/Portraits/.

Run headless with Blender (built/tested against 4.0, written to also
tolerate 4.2+ Eevee Next renames):

    blender --background --python Tools/Blender/generate_portrait.py -- \
        --name "Mage" --element Fire --hero-class Mage --seed 1

--out overrides the default output path (Assets/Art/Portraits/<name>.png).
"""
import argparse
import math
import random
import sys
from pathlib import Path

import bpy

ELEMENT_COLORS = {
    "Fire":  (1.00, 0.28, 0.05),
    "Ice":   (0.30, 0.75, 1.00),
    "Earth": (0.35, 0.75, 0.22),
    "Light": (1.00, 0.92, 0.60),
    "Dark":  (0.55, 0.15, 0.85),
}

# (shard_count, cluster region) per class - drives silhouette variety.
CLASS_SHARD_PROFILE = {
    "Warrior":  (7, "shoulders"),
    "Mage":     (5, "head"),
    "Ranger":   (6, "side"),
    "Knight":   (9, "shoulders"),
    "Thief":    (4, "side"),
    "Manauser": (6, "head"),
}


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True)
    p.add_argument("--element", required=True, choices=list(ELEMENT_COLORS))
    p.add_argument("--hero-class", dest="hero_class", default="Warrior",
                    choices=list(CLASS_SHARD_PROFILE))
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--size", type=int, default=768)
    p.add_argument("--out", default=None)
    return p.parse_args(argv)


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for block in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.materials):
        for item in list(block):
            if item.users == 0:
                block.remove(item)


def make_material(name, color, emission_strength=0.0, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission_strength > 0:
        color_key = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
        bsdf.inputs[color_key].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def add_shard(index, total, rng, region, radius, length, parent):
    sides = rng.choice([3, 4, 5])
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=radius, radius2=0.0, depth=length)
    shard = bpy.context.active_object
    shard.name = f"Shard_{index}"

    t = index / max(1, total - 1)
    if region == "shoulders":
        angle = math.pi * (0.1 + 0.8 * t) + rng.uniform(-0.06, 0.06)
        r = 1.05 + rng.uniform(-0.05, 0.12)
        base = (math.cos(angle) * r, -0.5 + rng.uniform(-0.12, 0.08), 0.5 + rng.uniform(-0.1, 0.4))
        tilt = (math.radians(55 + rng.uniform(-10, 10)), 0, angle)
    elif region == "head":
        x = -0.42 + 0.84 * t + rng.uniform(-0.04, 0.04)
        arch = math.sin(t * math.pi)  # peaks in the middle, tapers at the edges
        base = (x, -0.12 - 0.08 * arch + rng.uniform(-0.05, 0.05), 1.55 + 0.22 * arch + rng.uniform(-0.05, 0.1))
        lean = math.copysign(1.0, x) if x != 0 else 1.0
        tilt = (math.radians(18 + rng.uniform(-6, 10)), 0, lean * math.radians(12 + abs(x) * 70))
    else:  # side
        side_sign = 1 if index % 2 == 0 else -1
        base = (side_sign * (0.9 + rng.uniform(-0.1, 0.15)), -0.1 + rng.uniform(-0.15, 0.15), 0.9 + rng.uniform(-0.3, 0.3))
        tilt = (math.radians(90), 0, side_sign * math.radians(70 + rng.uniform(-15, 15)))

    shard.location = base
    shard.rotation_euler = tilt
    shard.parent = parent
    return shard


def build_character(element, hero_class, seed):
    rng = random.Random(seed)
    accent = ELEMENT_COLORS[element]
    body_mat = make_material("Body_Obsidian", (0.045, 0.045, 0.06), metallic=0.05, roughness=0.75)
    accent_mat = make_material("Accent_" + element, accent, emission_strength=6.0)
    core_mat = make_material("Core_" + element, accent, emission_strength=9.0)

    root = bpy.data.objects.new("Character", None)
    bpy.context.collection.objects.link(root)

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=(0, 0, 0.55))
    torso = bpy.context.active_object
    torso.name = "Torso"
    torso.scale = (1.0, 0.78, 1.15)
    torso.data.materials.append(body_mat)
    torso.parent = root

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.52, location=(0, -0.05, 1.55))
    head = bpy.context.active_object
    head.name = "Head"
    head.scale = (1.0, 0.95, 1.05)
    head.data.materials.append(body_mat)
    head.parent = root

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.22, location=(0, -1.0, 0.65))
    core = bpy.context.active_object
    core.name = "CoreGlow"
    core.data.materials.append(core_mat)
    core.parent = root

    for side in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.045, depth=0.12,
                                             location=(side * 0.16, -0.62, 1.62))
        eye = bpy.context.active_object
        eye.name = "Eye"
        eye.rotation_euler = (math.radians(90), 0, 0)
        eye.data.materials.append(core_mat)
        eye.parent = root

    shard_count, region = CLASS_SHARD_PROFILE[hero_class]
    for i in range(shard_count):
        shard = add_shard(i, shard_count, rng, region, radius=0.12 + rng.uniform(0, 0.06),
                           length=0.5 + rng.uniform(0, 0.4), parent=root)
        shard.data.materials.append(accent_mat)

    return root


def setup_lighting(accent):
    key_data = bpy.data.lights.new("Key", type="AREA")
    key_data.energy = 180
    key_data.size = 2.2
    key = bpy.data.objects.new("Key", key_data)
    key.location = (2.4, -3.2, 3.0)
    bpy.context.collection.objects.link(key)

    fill_data = bpy.data.lights.new("Fill", type="AREA")
    fill_data.energy = 45
    fill_data.size = 2.5
    fill_data.color = (0.75, 0.82, 1.0)
    fill = bpy.data.objects.new("Fill", fill_data)
    fill.location = (-2.8, -2.0, 1.4)
    bpy.context.collection.objects.link(fill)

    rim_data = bpy.data.lights.new("Rim", type="AREA")
    rim_data.energy = 110
    rim_data.size = 1.6
    rim_data.color = accent
    rim = bpy.data.objects.new("Rim", rim_data)
    rim.location = (0, 2.6, 1.6)
    bpy.context.collection.objects.link(rim)


def setup_camera():
    target = bpy.data.objects.new("Target", None)
    target.location = (0, 0, 1.1)
    bpy.context.collection.objects.link(target)

    cam_data = bpy.data.cameras.new("PortraitCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 3.0
    cam = bpy.data.objects.new("PortraitCam", cam_data)
    cam.location = (0, -6.0, 1.1)
    bpy.context.collection.objects.link(cam)

    con = cam.constraints.new(type="TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"

    bpy.context.scene.camera = cam


def setup_render(size, out_path):
    scene = bpy.context.scene
    engine_items = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engine_items else "BLENDER_EEVEE"
    scene.render.film_transparent = True
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = str(out_path)
    scene.view_settings.view_transform = "Standard"

    eevee = scene.eevee
    if hasattr(eevee, "use_bloom"):
        eevee.use_bloom = True
        eevee.bloom_intensity = 0.04
    if hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = 64


def main():
    args = parse_args()
    accent = ELEMENT_COLORS[args.element]

    repo_root = Path(__file__).resolve().parents[2]
    out_path = Path(args.out) if args.out else repo_root / "Assets" / "Art" / "Portraits" / f"{args.name.replace(' ', '')}.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    clear_scene()
    build_character(args.element, args.hero_class, args.seed)
    setup_lighting(accent)
    setup_camera()
    setup_render(args.size, out_path)

    bpy.ops.render.render(write_still=True)
    print(f"[generate_portrait] wrote {out_path}")


if __name__ == "__main__":
    main()
