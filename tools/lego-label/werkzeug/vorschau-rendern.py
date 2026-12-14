# Rendert für jedes Teil der Liste ein Vorschaubild: Noppen oben, schräg von vorn-oben, formatfüllend.
# Unter vier Blickrichtungen gewinnt die, von der aus die meisten Einzelheiten (kleine Flächen) zu sehen sind.
#
#   blender -b -P vorschau-rendern.py -- <alle-teile.tsv> <zielordner> <i> <n> [<max>]
# rendert jedes n-te Teil ab Zeile i, überspringt vorhandene Bilder, hört nach <max> Teilen auf
# (der Importer sammelt Speicher an; die Schleife in vorschau-alle.sh startet dann neu).
import math
import os
import sys

import addon_utils
import bpy
from mathutils import Vector

liste, ziel, i, n = sys.argv[sys.argv.index("--") + 1:][:4]
MAX = int((sys.argv[sys.argv.index("--") + 1:] + ["250"])[4])
PARTS = os.path.expanduser("~/ldraw/parts")
PX = 288
FARBE = (0.98, 0.50, 0.05, 1.0)   # kräftiges Gelborange: Kanten und Schattierung bleiben gut sichtbar
HOEHE = math.radians(38)


def szene():
    bpy.ops.wm.read_homefile(use_empty=True)
    addon_utils.enable("io_scene_ldraw_cuddlyogre", default_set=True)
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x = s.render.resolution_y = PX
    s.render.film_transparent = True
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.view_settings.view_transform = "Standard"
    try:
        s.eevee.taa_render_samples = 24
    except Exception:
        pass
    welt = bpy.data.worlds.new("w")
    welt.use_nodes = True
    welt.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    welt.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    s.world = welt
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    s.collection.objects.link(cam)
    s.camera = cam
    sonne = bpy.data.objects.new("sonne", bpy.data.lights.new("sonne", "SUN"))
    sonne.data.energy = 3.2
    sonne.data.angle = math.radians(12)
    s.collection.objects.link(sonne)
    mat = bpy.data.materials.new("stein")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = FARBE
    b.inputs["Roughness"].default_value = 0.42
    return s, cam, sonne, mat


def leeren():
    for o in [o for o in bpy.data.objects if o.type not in ("CAMERA", "LIGHT")]:
        bpy.data.objects.remove(o, do_unlink=True)
    for m in [m for m in bpy.data.meshes if m.users == 0]:
        bpy.data.meshes.remove(m)
    for m in [m for m in bpy.data.materials if m.name != "stein" and m.users == 0]:
        bpy.data.materials.remove(m)


def hole(datei, mat):
    bpy.ops.ldraw_exporter.import_operator(filepath=os.path.join(PARTS, datei + ".dat"), bevel_edges=False, display_logo=False)
    netze = [o for o in bpy.data.objects if o.type == "MESH"]
    if not netze:
        return []
    for o in netze:
        o.data.materials.clear()
        o.data.materials.append(mat)
        for p in o.data.polygons:
            p.material_index = 0
    return netze


def richtung(az):
    return Vector((math.cos(HOEHE) * math.cos(az), math.cos(HOEHE) * math.sin(az), math.sin(HOEHE)))


def beste_richtung(netze):
    """Blickrichtung mit den meisten sichtbaren Einzelheiten: kleine Flächen zählen mehr als große."""
    flaechen = []
    for o in netze:
        dreh = o.matrix_world.to_3x3()
        skala = abs(dreh.determinant()) ** (2 / 3)
        for p in o.data.polygons:
            flaechen.append(((dreh @ p.normal).normalized(), (p.area * skala) ** 0.25))
    if len(flaechen) > 60000:
        flaechen = flaechen[:: len(flaechen) // 60000 + 1]
    beste, wert = None, -1
    for grad in (-55, -125, 55, 125):   # vorn rechts, vorn links, hinten rechts, hinten links
        v = richtung(math.radians(grad))
        w = sum(g * max(0.0, nrm.dot(v)) for nrm, g in flaechen)
        if w > wert * 1.03:               # bei Gleichstand bleibt die erste (vorn rechts)
            beste, wert = v, w
    return beste


def stelle_kamera(cam, sonne, netze, v):
    punkte = [o.matrix_world @ Vector(e) for o in netze for e in o.bound_box]
    if sum(len(o.data.vertices) for o in netze) < 200000:
        punkte = [o.matrix_world @ vert.co for o in netze for vert in o.data.vertices]
    quat = v.to_track_quat("Z", "Y")   # Kamera schaut entlang -Z, also Z zeigt zum Betrachter
    rechts, hoch = quat @ Vector((1, 0, 0)), quat @ Vector((0, 1, 0))
    xs, ys, zs = [p.dot(rechts) for p in punkte], [p.dot(hoch) for p in punkte], [p.dot(v) for p in punkte]
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    weite = max(max(xs) - min(xs), max(ys) - min(ys), 1e-4)
    cam.rotation_euler = quat.to_euler()
    cam.location = rechts * mx + hoch * my + v * (max(zs) + weite * 2 + 1)
    cam.data.ortho_scale = weite * 1.14
    cam.data.clip_start = 0.001
    cam.data.clip_end = (max(zs) - min(zs)) + weite * 4 + 10
    # Licht von links oben, relativ zur Kamera – so sehen alle Bilder gleich beleuchtet aus
    licht = (v + hoch * 0.9 - rechts * 0.7).normalized()
    sonne.rotation_euler = licht.to_track_quat("Z", "Y").to_euler()


def main():
    with open(liste) as f:
        teile = [z.rstrip("\n").split("\t") for z in f if z.strip()]
    meine = [t for k, t in enumerate(teile) if k % int(n) == int(i) and not os.path.exists(os.path.join(ziel, t[0] + ".png"))]
    os.makedirs(ziel, exist_ok=True)
    s, cam, sonne, mat = szene()
    for nr, (tid, datei, *_rest) in enumerate(meine[:MAX]):
        aus = os.path.join(ziel, tid + ".png")
        try:
            leeren()
            netze = hole(datei, mat)
            if not netze or not any(len(o.data.polygons) for o in netze):
                raise RuntimeError("leer")
            bpy.context.view_layer.update()
            stelle_kamera(cam, sonne, netze, beste_richtung(netze))
            s.render.filepath = aus
            bpy.ops.render.render(write_still=True)
            print(f"VORSCHAU ok {tid} ({nr + 1}/{len(meine)})", flush=True)
        except Exception as e:
            open(aus + ".fehler", "w").write(str(e))
            print(f"VORSCHAU FEHLER {tid}: {e}", flush=True)
    print(f"VORSCHAU rest {max(0, len(meine) - MAX)}", flush=True)


main()
