# Renders synthetic training images of LDraw parts lying on white paper, as in the
# project's test setup (white sheet, phone camera from above, desk lamp/window light).
# Each drop: part dropped with random orientation (rigid body physics) onto the
# paper, then photographed VIEWS_PER_DROP times, each with its own paper tint,
# brick color, lighting and camera. v1 (textured floors, oblique camera) is
# render_dataset_v1.py.
#
# Usage: blender -b -P render_dataset.py -- <out_dir> <images_per_part> <part.dat>[=<name>] [...]
# <name> (default: file name) names the output folder, e.g. 3023b.dat=3023 for the
# Rebrickable number used in the photos and the database.
# Writes <out_dir>/<name>/<name>_NNNN.png plus <out_dir>/<name>/labels.csv
# (bounding box in pixels, color, camera and lighting parameters per image).
import csv
import glob
import math
import os
import random
import sys

import addon_utils
import bpy
import numpy as np
import OpenImageIO as oiio
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Quaternion, Vector

args = sys.argv[sys.argv.index("--") + 1:]
out_dir, images_per_part, parts = args[0], int(args[1]), args[2:]
# One per process, several renders may share out_dir (render_full.sh)
PREVIEW_PATH = os.path.join(out_dir, f".exposure_preview_{os.getpid()}.png")

RES = int(os.environ.get("LEGO_RES", 1024))  # photos: 1600 px; at 512 a 1x1 part was ~45 px
SAMPLES = 32
# Photos per simulated drop (same resting pose, everything else re-randomized)
VIEWS_PER_DROP = int(os.environ.get("LEGO_VIEWS_PER_DROP", 10))
# First image number: extra rounds (nachtlauf.sh) continue a part's numbering with
# their own random seed, so their images differ from the first round's
START = int(os.environ.get("LEGO_START", 0))
SIM_MIN_FRAMES = 40  # the drop itself
SIM_MAX_FRAMES = 300  # safety limit for parts that keep rolling
REST_WINDOW = 10  # frames the part must stay still to count as resting
REST_TOLERANCE = 0.001  # movement (units, 1 unit = 20 mm) allowed within that window
# Bullet has no rolling friction; extra angular damping lets round parts (heads,
# cylinders) roll out and stop, as they would on a real desk
ANGULAR_DAMPING = 0.6

# Common LEGO colors (sRGB hex, from the LDraw color table)
BRICK_COLORS = {
    "white": "F4F4F4", "black": "1B2A34", "red": "C91A09", "blue": "0055BF",
    "yellow": "F2CD37", "green": "237841", "bright_green": "4B9F4A", "orange": "FE8A18",
    "light_bluish_gray": "A0A5A9", "dark_bluish_gray": "6C6E68", "tan": "E4CD9E",
    "reddish_brown": "582A12", "dark_blue": "0A3463", "lime": "BBE90B",
    "medium_azure": "36AEBF", "dark_red": "720E0F",
}
# Transparent colors (names as in the photo labels), rendered as tinted plastic glass
TRANS_COLORS = {
    "transparent_clear": "FCFCFC", "transparent_light_blue": "AEEFEC", "transparent_blue": "0020A0",
    "transparent_red": "C91A09", "transparent_yellow": "F5CD2F", "transparent_green": "84B68D",
    "transparent_orange": "F08F1C",
}
TRANS_SHARE = float(os.environ.get("LEGO_TRANS_SHARE", 0.15))
# Photo textures from download_textures.sh; without them only plain surfaces are used
TEXTURE_DIR = os.environ.get("LEGO_TEXTURE_DIR") or \
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "lego", "textures")
# Test setup is a white sheet of paper only (LEGO_PLAIN_SHARE=0.15 brings back the v1 mix)
PLAIN_SURFACE_SHARE = float(os.environ.get("LEGO_PLAIN_SHARE", 1.0))
PLAIN_SURFACES = {"white_paper": "EDEDEA"}
# LEGO_HINTERGRUND=mix: background run (backgrounds/renders) – each drop gets one of these categories
# in turn, names as in the photo app (column "hintergrund"); default white_paper = normal run
BACKGROUND_MODE = os.environ.get("LEGO_HINTERGRUND", "white_paper")
BACKGROUND_CATEGORIES = ("wood", "fabric", "stone", "dark", "pattern")
TEXTURE_CATEGORIES = {
    "american_walnut_veneer": "wood", "ash_veneer": "wood", "grey_oak_veneer_01": "wood", "kitchen_wood": "wood",
    "lacquered_cherry_wood": "wood", "oak_veneer_01": "wood", "plywood": "wood",
    "denim_fabric_03": "fabric", "hessian_230": "fabric", "jersey_melange": "fabric", "rough_linen": "fabric",
    "concrete_floor_worn_001": "stone", "scuffed_cement": "stone", "plastered_wall_04": "stone", "granite_tile": "stone",
    "leather_white": "other",
}
# Dark plain surfaces (sRGB): black paper/desk, dark grey, navy, dark brown, dark green
DARK_SURFACES = ["161616", "2B2B2D", "1C2333", "2E2119", "1D2A22", "0C0C0E"]
# Field of view at the paper in mm (photos: a 2x4 brick spans about a third of the frame)
FRAME_MM = (60, 120)
# Lowest camera elevation above the paper in degrees (v3 and earlier: 72, from above)
CAM_ELEVATION_MIN = float(os.environ.get("LEGO_CAM_MIN", 25))
# Column "kamera" as in the photo labels: "senkrecht" from this elevation up, else "schraeg"
# (ASCII on purpose: the project opens CSVs without an encoding, Windows would garble "ä")
CAM_STEEP_FROM = float(os.environ.get("LEGO_CAM_SENKRECHT", 75))
BLENDER_UNIT_MM = 20  # LDraw import scale 0.02: 1 unit = 50 LDU = 20 mm
# Render device: "HIP" (AMD), "CUDA", "OPTIX", "METAL", "ONEAPI" or "CPU"
DEVICE = os.environ.get("LEGO_DEVICE", "HIP").upper()
VIEW_TRANSFORM = os.environ.get("LEGO_VIEW", "Khronos PBR Neutral")


def srgb_to_linear(hex_color):
    def channel(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (*(channel(hex_color[i:i + 2]) for i in (0, 2, 4)), 1.0)


def light_color(rng):
    # Rough color temperature range from warm (~3000K) to cool (~8000K)
    # Narrower than v1: the phone's white balance takes out most of the tint
    t = rng.uniform(-0.6, 0.6)
    if t > 0:  # warm
        return (1.0, 1.0 - 0.25 * t, 1.0 - 0.45 * t)
    return (1.0 + 0.2 * t, 1.0 + 0.1 * t, 1.0)  # cool


def random_direction(rng, el_min, el_max):
    el, az = math.radians(rng.uniform(el_min, el_max)), math.radians(rng.uniform(0, 360))
    return Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))


def use_gpu():
    """Enables the GPUs of type DEVICE; returns False (CPU rendering) if there are none."""
    if DEVICE == "CPU":
        return False
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = DEVICE
    except TypeError:
        print(f"WARNING: device type {DEVICE} not supported, rendering on CPU")
        return False
    prefs.refresh_devices()
    gpus = [d for d in prefs.devices if d.type == DEVICE]
    for d in prefs.devices:
        d.use = d.type == DEVICE
    if not gpus:
        print(f"WARNING: no {DEVICE} device found, rendering on CPU")
        return False
    print("Rendering on", ", ".join(d.name for d in gpus))
    return True


def setup_scene():
    bpy.ops.wm.read_homefile(use_empty=True)
    addon_utils.enable("io_scene_ldraw_cuddlyogre", default_set=True)
    scene = bpy.context.scene

    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU" if use_gpu() else "CPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    scene.cycles.denoising_use_gpu = True  # CPU denoising took half the time per image
    # Keep scene data on the device between renders, only changes get re-synced
    # Off to be safe: with it on, the process grew faster still (the main leak was
    # the exposure, see render_exposed), it saved only ~8 % time
    scene.render.use_persistent_data = False
    scene.render.resolution_x = scene.render.resolution_y = RES
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    # "Standard" clips hard (white bricks and highlights blow out, dark colors drift
    # toward their bright counterpart); AgX washes the colors out
    scene.view_settings.view_transform = VIEW_TRANSFORM

    # Real environment photos (bundled with Blender) for natural light and reflections
    world = bpy.data.worlds.new("Environment")
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    env = nodes.new("ShaderNodeTexEnvironment")
    links.new(coords.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    # Mostly desaturated: the phone's white balance keeps the paper neutral in the photos
    desat = node(nodes, "ShaderNodeHueSaturation", "Desaturate")
    links.new(env.outputs["Color"], desat.inputs["Color"])
    links.new(desat.outputs["Color"], nodes["Background"].inputs["Color"])
    scene.world = world

    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    fill = bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", "AREA"))
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    for obj in (sun, fill, cam):
        scene.collection.objects.link(obj)
    scene.camera = cam
    cam.data.sensor_fit = "HORIZONTAL"
    return scene, cam, sun, fill


def import_part(path):
    bpy.ops.ldraw_exporter.import_operator(filepath=path, bevel_edges=True, display_logo=True)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    brick = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")

    mat = make_brick_material(brick)
    radius = brick.dimensions.length / 2  # bounding sphere
    return brick, mat, radius


def node(nodes, kind, name):
    n = nodes.new(kind)
    n.name = name
    return n


def add_grain_bump(mat):
    """Fine bump noise in object space (surface grain, scratches, molding marks)."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    coords = node(nodes, "ShaderNodeTexCoord", "Coords")
    grain = node(nodes, "ShaderNodeTexNoise", "Grain")
    bump = node(nodes, "ShaderNodeBump", "Bump")
    links.new(coords.outputs["Object"], grain.inputs["Vector"])
    links.new(grain.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], nodes["Principled BSDF"].inputs["Normal"])
    return coords


def make_brick_material(brick):
    mat = bpy.data.materials.new("Brick")
    mat.use_nodes = True
    add_grain_bump(mat)
    brick.data.materials.clear()
    brick.data.materials.append(mat)
    return mat


def make_ground(scene, radius):
    """Large plane plus one material per surface: photo textures and a few plain ones."""
    bpy.ops.mesh.primitive_plane_add(size=radius * 400)
    ground = bpy.context.active_object
    ground.data.materials.append(None)
    surfaces = {}
    use_textures = PLAIN_SURFACE_SHARE < 1 or BACKGROUND_MODE == "mix"
    folders = glob.glob(os.path.join(TEXTURE_DIR, "*", "rough.jpg")) if use_textures else []
    for folder in sorted(folders):
        folder = os.path.dirname(folder)
        surfaces[os.path.basename(folder)] = make_texture_material(folder)
    for name, color in PLAIN_SURFACES.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        add_grain_bump(mat)
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = srgb_to_linear(color)
        surfaces[name] = mat
    if BACKGROUND_MODE == "mix":
        for name in ("dark", "pattern"):
            mat = bpy.data.materials.new(name)
            mat.use_nodes = True
            add_grain_bump(mat)
            surfaces[name] = mat
        make_pattern_nodes(surfaces["pattern"])
    return ground, surfaces


def make_pattern_nodes(mat):
    """Patterned cloth/paper/tablecloth: one of four procedural textures through a two-color ramp."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    coords = node(nodes, "ShaderNodeTexCoord", "PCoords")
    mapping = node(nodes, "ShaderNodeMapping", "PMapping")
    links.new(coords.outputs["Object"], mapping.inputs["Vector"])
    for kind, name in (("ShaderNodeTexChecker", "checker"), ("ShaderNodeTexWave", "wave"),
                       ("ShaderNodeTexVoronoi", "voronoi"), ("ShaderNodeTexBrick", "brick")):
        tex = node(nodes, kind, name)
        links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    ramp = node(nodes, "ShaderNodeValToRGB", "Ramp")
    links.new(ramp.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])


def random_color(rng, v_min, v_max):
    """Random sRGB color as linear RGBA (any hue, given brightness range)."""
    import colorsys
    r, g, b = colorsys.hsv_to_rgb(rng.random(), rng.uniform(0.2, 0.9), rng.uniform(v_min, v_max))
    return srgb_to_linear("%02X%02X%02X" % (int(r * 255), int(g * 255), int(b * 255)))


def make_texture_material(folder):
    mat = bpy.data.materials.new(os.path.basename(folder))
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes["Principled BSDF"]
    coords = node(nodes, "ShaderNodeTexCoord", "Coords")
    mapping = node(nodes, "ShaderNodeMapping", "Mapping")
    links.new(coords.outputs["Object"], mapping.inputs["Vector"])
    with open(os.path.join(folder, "size_mm.txt")) as f:
        size_mm = float(f.read())
    mapping["size_mm"] = size_mm  # real-world size of one texture tile

    def image(name, non_color):
        tex = node(nodes, "ShaderNodeTexImage", name)
        tex.image = bpy.data.images.load(os.path.join(folder, f"{name}.jpg"), check_existing=True)
        if non_color:
            tex.image.colorspace_settings.name = "Non-Color"
        links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        return tex

    hsv = node(nodes, "ShaderNodeHueSaturation", "HSV")
    links.new(image("diff", False).outputs["Color"], hsv.inputs["Color"])
    links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    normal_map = node(nodes, "ShaderNodeNormalMap", "NormalMap")
    links.new(image("nor", True).outputs["Color"], normal_map.inputs["Color"])
    links.new(normal_map.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(image("rough", True).outputs["Color"], bsdf.inputs["Roughness"])
    return mat


def randomize_materials(rng, brick_mat, ground, surfaces):
    params = {}
    trans = rng.random() < TRANS_SHARE
    table = TRANS_COLORS if trans else BRICK_COLORS
    params["color"] = rng.choice(list(table))
    nodes = brick_mat.node_tree.nodes
    bsdf = nodes["Principled BSDF"]
    base = srgb_to_linear(table[params["color"]])
    # Slight per-brick color variation (batches, aging, camera white balance)
    bsdf.inputs["Base Color"].default_value = \
        (*(min(c * rng.uniform(0.9, 1.1), 1.0) for c in base[:3]), 1.0)
    bsdf.inputs["Transmission Weight"].default_value = 1.0 if trans else 0.0
    bsdf.inputs["IOR"].default_value = 1.58  # polycarbonate
    bsdf.inputs["Roughness"].default_value = rng.uniform(0.02, 0.15) if trans else rng.uniform(0.2, 0.45)
    nodes["Grain"].inputs["Scale"].default_value = rng.uniform(50, 300)
    nodes["Bump"].inputs["Strength"].default_value = rng.uniform(0.02, 0.12)
    nodes["Bump"].inputs["Distance"].default_value = 0.005

    textured = [n for n in surfaces if n in TEXTURE_CATEGORIES]
    if BACKGROUND_MODE == "mix":
        category = BACKGROUND_CATEGORIES[DROP_INDEX[0] % len(BACKGROUND_CATEGORIES)]
        params["hintergrund"] = category
        if category in ("dark", "pattern"):
            params["surface"] = category
        else:
            params["surface"] = rng.choice([n for n in textured if TEXTURE_CATEGORIES[n] == category])
    elif textured and rng.random() > PLAIN_SURFACE_SHARE:
        params["surface"] = rng.choice(textured)
        params["hintergrund"] = TEXTURE_CATEGORIES[params["surface"]]
    else:
        params["surface"] = rng.choice(list(PLAIN_SURFACES))
        params["hintergrund"] = params["surface"]
    params["muster"] = ""  # pattern texture, only for hintergrund "pattern"
    mat = surfaces[params["surface"]]
    ground.data.materials[0] = mat
    nodes = mat.node_tree.nodes
    if "Mapping" in nodes:
        mapping = nodes["Mapping"]
        # About real-world size (texture shrunk up to 2x for finer detail),
        # random rotation and position on the texture
        scale = BLENDER_UNIT_MM / mapping["size_mm"] * rng.uniform(1.0, 2.0)
        mapping.inputs["Scale"].default_value = (scale, scale, scale)
        mapping.inputs["Rotation"].default_value = (0, 0, rng.uniform(0, 2 * math.pi))
        mapping.inputs["Location"].default_value = (rng.random(), rng.random(), 0)
        nodes["HSV"].inputs["Value"].default_value = rng.uniform(0.8, 1.2)
        nodes["HSV"].inputs["Saturation"].default_value = rng.uniform(0.85, 1.15)
        nodes["NormalMap"].inputs["Strength"].default_value = rng.uniform(0.5, 1.5)
    elif params["surface"] == "pattern":
        kind = rng.choice(["checker", "wave", "voronoi", "brick"])
        params["muster"] = kind
        ramp = nodes["Ramp"]
        for link in list(ramp.inputs["Fac"].links):
            mat.node_tree.links.remove(link)
        out = nodes[kind].outputs["Distance" if kind == "voronoi" else "Fac"]
        mat.node_tree.links.new(out, ramp.inputs["Fac"])
        ramp.color_ramp.interpolation = "CONSTANT" if kind in ("checker", "brick") else rng.choice(["LINEAR", "CONSTANT"])
        light = rng.random() < 0.5  # light or dark base
        ramp.color_ramp.elements[0].color = random_color(rng, 0.6, 0.95) if light else random_color(rng, 0.1, 0.4)
        ramp.color_ramp.elements[1].color = random_color(rng, 0.2, 0.9)
        ramp.color_ramp.elements[1].position = rng.uniform(0.3, 0.7)
        size_mm = rng.uniform(4, 30)  # pattern repeat
        scale = BLENDER_UNIT_MM / size_mm
        nodes["PMapping"].inputs["Scale"].default_value = (scale, scale, scale)
        nodes["PMapping"].inputs["Rotation"].default_value = (0, 0, rng.uniform(0, 2 * math.pi))
        nodes["Principled BSDF"].inputs["Roughness"].default_value = rng.uniform(0.5, 0.95)
        nodes["Grain"].inputs["Scale"].default_value = rng.uniform(20, 120)
        nodes["Bump"].inputs["Strength"].default_value = rng.uniform(0.0, 0.1)
        nodes["Bump"].inputs["Distance"].default_value = 0.01
    else:
        if params["surface"] == "dark":
            base = srgb_to_linear(rng.choice(DARK_SURFACES))
            v = rng.uniform(0.8, 1.3)
            nodes["Principled BSDF"].inputs["Base Color"].default_value = (*(min(c * v, 1.0) for c in base[:3]), 1.0)
        if params["surface"] == "white_paper":
            # Paper brands differ a little in whiteness and tint
            base = srgb_to_linear(PLAIN_SURFACES["white_paper"])
            v, tint = rng.uniform(0.92, 1.05), rng.uniform(-0.02, 0.02)
            nodes["Principled BSDF"].inputs["Base Color"].default_value = \
                (min(base[0] * v * (1 + tint), 1.0), min(base[1] * v, 1.0), min(base[2] * v * (1 - tint), 1.0), 1.0)
        nodes["Principled BSDF"].inputs["Roughness"].default_value = rng.uniform(0.4, 0.9)
        nodes["Grain"].inputs["Scale"].default_value = rng.uniform(20, 120)
        nodes["Bump"].inputs["Strength"].default_value = rng.uniform(0.0, 0.1)
        nodes["Bump"].inputs["Distance"].default_value = 0.01
    return params


def drop_brick(scene, rng, brick, ground, radius):
    """Simulates the brick falling onto the ground and leaves it in its resting pose."""
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.rigidbody.world_add()
    world = scene.rigidbody_world
    world.substeps_per_frame = 20
    world.solver_iterations = 20
    world.point_cache.frame_start = 1
    world.point_cache.frame_end = SIM_MAX_FRAMES

    for obj, kind in ((ground, "PASSIVE"), (brick, "ACTIVE")):
        bpy.context.view_layer.objects.active = obj
        bpy.ops.rigidbody.object_add(type=kind)
        obj.rigid_body.friction = 0.6
        obj.rigid_body.restitution = 0.1
        obj.rigid_body.collision_margin = 0.0
    brick.rigid_body.collision_shape = "CONVEX_HULL"
    brick.rigid_body.angular_damping = ANGULAR_DAMPING

    scene.frame_set(1)
    brick.rotation_mode = "QUATERNION"
    # Uniformly random rotation (Shoemake)
    u1, u2, u3 = rng.random(), rng.random(), rng.random()
    brick.rotation_quaternion = Quaternion((
        math.sqrt(u1) * math.cos(2 * math.pi * u3), math.sqrt(1 - u1) * math.sin(2 * math.pi * u2),
        math.sqrt(1 - u1) * math.cos(2 * math.pi * u2), math.sqrt(u1) * math.sin(2 * math.pi * u3)))
    brick.location = (0, 0, radius * rng.uniform(1.1, 2.0))
    # Step until the part has not moved for REST_WINDOW frames (corner points
    # catch rotation as well as translation)
    history = []
    for frame in range(1, SIM_MAX_FRAMES + 1):
        scene.frame_set(frame)
        history.append([brick.matrix_world @ Vector(c) for c in brick.bound_box])
        if frame >= SIM_MIN_FRAMES and len(history) > REST_WINDOW:
            moved = max((a - b).length for a, b in zip(history[-1], history[-1 - REST_WINDOW]))
            if moved < REST_TOLERANCE:
                break
    rest = brick.matrix_world.copy()

    for obj in (ground, brick):
        bpy.context.view_layer.objects.active = obj
        bpy.ops.rigidbody.object_remove()
    bpy.ops.rigidbody.world_remove()
    scene.frame_set(1)
    brick.matrix_world = rest
    # Recenter on the origin so the camera logic stays simple
    brick.location.x = brick.location.y = 0
    return {"settle_frames": frame, **resting_pose(rest)}


# Poses in turn, one per drop (VIEWS_PER_DROP images each), as in the photos.
# LEGO_POSE=drop brings back the physics drop (thin parts then almost never lie on
# their side).
POSES = ("oben", "seite", "unten")
DROP_INDEX = [0]  # current drop, picks the background category in turn (LEGO_HINTERGRUND=mix)
POSE_MODE = os.environ.get("LEGO_POSE", "place")
# Studs up / upside down / on one of the four sides (rotation of the part's own axes)
POSE_ROTATIONS = {
    "oben": [Euler((0, 0, 0))],
    "unten": [Euler((math.pi, 0, 0))],
    "seite": [Euler((math.pi / 2, 0, 0)), Euler((-math.pi / 2, 0, 0)),
              Euler((0, math.pi / 2, 0)), Euler((0, -math.pi / 2, 0))],
}


def place_brick(scene, rng, brick, lage):
    """Puts the part in the wanted pose (random side for "seite", random turn about
    the vertical axis) and sets it down on the ground at its lowest point."""
    tilt = rng.choice(POSE_ROTATIONS[lage]).to_quaternion()
    yaw = Quaternion((0, 0, 1), rng.uniform(0, 2 * math.pi))
    brick.rotation_mode = "QUATERNION"
    brick.rotation_quaternion = yaw @ tilt
    brick.location = (0, 0, 0)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = brick.evaluated_get(depsgraph).to_mesh()
    low = min((brick.matrix_world @ v.co).z for v in mesh.vertices)
    brick.evaluated_get(depsgraph).to_mesh_clear()
    brick.location.z = -low + 0.0005  # 0.01 mm gap, no z-fighting with the paper
    bpy.context.view_layer.update()
    pose = resting_pose(brick.matrix_world)
    assert pose["lage"] == lage, (lage, pose)
    return {"settle_frames": 0, **pose}


def resting_pose(rest):
    """How the part lies: angle between its stud axis (local +Z after import) and
    world up. Up to 50 deg = "oben" (studs up), from 130 = "unten" (upside down, as in the photo labels),
    in between = "seite". The angle is kept so the thresholds can be changed later."""
    up = (rest.to_3x3().normalized() @ Vector((0, 0, 1))).normalized()
    angle = math.degrees(math.acos(max(-1.0, min(1.0, up.z))))
    lage = "oben" if angle <= 50 else "unten" if angle >= 130 else "seite"
    return {"lage": lage, "lage_winkel": round(angle, 1)}


def randomize_lighting(rng, scene, sun, fill, radius):
    params = {}
    d = random_direction(rng, 35, 80)
    sun.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    sun.data.energy = rng.uniform(1.5, 5.0)
    # Desk lamp to window: hard to fairly soft, there is always a visible contact shadow
    sun.data.angle = math.radians(rng.uniform(1.5, 20))
    sun.data.color = light_color(rng)
    params.update(sun_energy=sun.data.energy, sun_softness_deg=math.degrees(sun.data.angle))

    fill.hide_render = rng.random() < 0.7
    fill.location = random_direction(rng, 10, 80) * radius * rng.uniform(3, 8)
    fill.rotation_euler = (-fill.location).to_track_quat("-Z", "Y").to_euler()
    fill.data.size = radius * rng.uniform(1, 5)
    fill.data.energy = rng.uniform(20, 150) * radius ** 2
    fill.data.color = light_color(rng)
    params["fill_on"] = not fill.hide_render

    nodes = scene.world.node_tree.nodes
    params["environment"] = rng.choice(list(ENVIRONMENTS))
    nodes["Environment Texture"].image = ENVIRONMENTS[params["environment"]]
    nodes["Mapping"].inputs["Rotation"].default_value = (0, 0, rng.uniform(0, 2 * math.pi))
    nodes["Desaturate"].inputs["Saturation"].default_value = rng.uniform(0.0, 0.3)
    nodes["Background"].inputs["Strength"].default_value = rng.uniform(0.4, 1.5)
    params["environment_strength"] = nodes["Background"].inputs["Strength"].default_value
    return params


def load_environments():
    folder = bpy.utils.system_resource("DATAFILES", path="studiolights/world")
    return {os.path.splitext(f)[0]: bpy.data.images.load(os.path.join(folder, f))
            for f in sorted(os.listdir(folder)) if f.endswith(".exr")}


def render_exposed(rng, scene, filepath):
    """Like a phone camera: set exposure so the image lands at a plausible
    brightness (with some random over/under exposure). Exposure is part of the
    view transform, so the render is done once and only saved twice: unexposed
    to measure the brightness, then with the corrected exposure."""
    view = scene.view_settings
    view.exposure = 0
    bpy.ops.render.render()
    result = bpy.data.images["Render Result"]
    result.save_render(PREVIEW_PATH, scene=scene)

    # Read with OIIO, not bpy.data.images: load + remove leaked ~7 MB per image
    px = oiio.ImageBuf(PREVIEW_PATH).get_pixels(oiio.FLOAT)
    luma = float((px[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)).mean())
    # The paper fills the frame; in the photos it lands at a light gray (~0.6-0.8)
    target = rng.uniform(0.6, 0.8)
    # PNG values are display-encoded (~gamma 2.2), exposure is in linear stops.
    full = 2.2 * math.log2(target / max(luma, 1e-3))
    # Rounded to 0.05 stops: Blender caches something per distinct exposure value
    # and never frees it, with free floats that grew each process ~3 MB per image
    view.exposure = round(max(-2.0, min(2.0, 0.8 * full)) * 20) / 20
    result.save_render(filepath, scene=scene)
    return {"exposure": view.exposure}


def randomize_camera(rng, cam, brick, radius):
    params = {}
    lens = rng.uniform(26, 60)
    cam.data.lens = lens
    fov = cam.data.angle
    # Phone held above the sheet: real frame width, so small parts stay small
    frame = rng.uniform(*FRAME_MM) / BLENDER_UNIT_MM
    fill_frac = min(2 * radius / frame, 0.9)
    dist = frame / 2 / math.tan(fov / 2)
    center = brick.matrix_world @ Vector((0, 0, 0))
    # Oblique views as in the photos (no longer only from above), but never so flat
    # that the top edge of the image looks past the paper at the horizon
    el_min = max(CAM_ELEVATION_MIN, math.degrees(fov / 2) + 12)
    direction = random_direction(rng, el_min, 90)
    cam.location = center + direction * dist
    roll = rng.uniform(0, 2 * math.pi)
    cam.rotation_euler = ((-direction).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), roll)).to_euler()
    max_shift = (1 - fill_frac) / 2 * 0.8
    cam.data.shift_x = rng.uniform(-max_shift, max_shift)
    cam.data.shift_y = rng.uniform(-max_shift, max_shift)

    # Perspective makes the bounding sphere estimate imperfect: pull the shift
    # back toward the center, then move the camera away, until the brick fits.
    for _ in range(20):
        bpy.context.view_layer.update()
        box = bounding_box(scene, cam, brick, clamp=False)
        if box["x_min"] >= 0.02 * RES and box["y_min"] >= 0.02 * RES and \
                box["x_max"] <= 0.98 * RES and box["y_max"] <= 0.98 * RES:
            break
        if cam.data.shift_x or cam.data.shift_y:
            cam.data.shift_x *= 0.5
            cam.data.shift_y *= 0.5
            if abs(cam.data.shift_x) + abs(cam.data.shift_y) < 0.01:
                cam.data.shift_x = cam.data.shift_y = 0
        else:
            dist *= 1.1
            cam.location = center + direction * dist

    cam.data.dof.use_dof = rng.random() < 0.1  # photos are sharp; slight blur now and then
    cam.data.dof.focus_distance = dist
    cam.data.dof.aperture_fstop = rng.uniform(4.0, 11.0)
    elevation = math.degrees(math.asin(direction.z))
    params["kamera"] = "senkrecht" if elevation >= CAM_STEEP_FROM else "schraeg"
    params.update(lens_mm=lens, frame_mm=frame * BLENDER_UNIT_MM, cam_elevation=elevation,
                  dof=cam.data.dof.use_dof)
    return params


def sun_angles(sun, cam, brick):
    """Label only, the sun stays where it is: its elevation and its horizontal
    angle to the camera direction (near 0 = sun behind the camera, shadow hidden)."""
    to_sun = sun.matrix_world.to_quaternion() @ Vector((0, 0, 1))
    to_cam = cam.location - brick.matrix_world.translation
    diff = math.degrees(math.atan2(to_sun.y, to_sun.x) - math.atan2(to_cam.y, to_cam.x))
    return {"sun_elevation": math.degrees(math.asin(to_sun.z)),
            "sun_to_cam_deg": abs((diff + 180) % 360 - 180)}


def bounding_box(scene, cam, brick, clamp=True):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = brick.evaluated_get(depsgraph).to_mesh()
    xs, ys = [], []
    for v in mesh.vertices:
        p = world_to_camera_view(scene, cam, brick.matrix_world @ v.co)
        xs.append(p.x)
        ys.append(1 - p.y)
    brick.evaluated_get(depsgraph).to_mesh_clear()
    limit = (lambda v: min(max(v, 0.0), 1.0)) if clamp else (lambda v: v)
    return {k: round(limit(v) * RES, 1) for k, v in
            (("x_min", min(xs)), ("y_min", min(ys)), ("x_max", max(xs)), ("y_max", max(ys)))}


for part in parts:
    part, _, name = part.partition("=")
    name = name or os.path.splitext(os.path.basename(part))[0]
    rng = random.Random(name if START == 0 else f"{name}#{START}")  # reproducible per part
    scene, cam, sun, fill = setup_scene()
    brick, brick_mat, radius = import_part(part)
    ground, surfaces = make_ground(scene, radius)
    ENVIRONMENTS = load_environments()
    os.makedirs(os.path.join(out_dir, name), exist_ok=True)
    rows = []
    for i in range(START, START + images_per_part):
        if i % VIEWS_PER_DROP == 0:
            DROP_INDEX[0] = i // VIEWS_PER_DROP
            if POSE_MODE == "drop":
                settle = drop_brick(scene, rng, brick, ground, radius)
            else:
                settle = place_brick(scene, rng, brick, POSES[(i // VIEWS_PER_DROP) % len(POSES)])
            settle["drop"] = i // VIEWS_PER_DROP
        params = randomize_materials(rng, brick_mat, ground, surfaces)
        params.update(settle)
        params.update(randomize_lighting(rng, scene, sun, fill, radius))
        params.update(randomize_camera(rng, cam, brick, radius))
        params.update(sun_angles(sun, cam, brick))
        filename = f"{name}_{i:04d}.png"
        params.update(render_exposed(rng, scene, os.path.join(out_dir, name, filename)))
        rows.append({"file": filename, "part": name, **bounding_box(scene, cam, brick), **params})
    with open(os.path.join(out_dir, name, "labels.csv"), "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"DONE {name}: {images_per_part} images")
if os.path.exists(PREVIEW_PATH):
    os.remove(PREVIEW_PATH)
