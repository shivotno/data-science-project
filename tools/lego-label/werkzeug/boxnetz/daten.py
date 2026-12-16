#!/usr/bin/env python3
"""Trainingsdaten fürs Box-Netz: Renders (exakte Boxen) und echte Fotos (geprüfte Boxen) als kleine Bilder.

    .venv/bin/python daten.py        → daten/renders.npz (v2), daten/renders_v4.npz, daten/echt.npz
Bilder 144 px (quadratisch gestaucht), Boxen relativ 0..1 als x0, y0, x1, y1.

Renders: renders_v2_small (senkrecht) + alle fertigen Teile aus renders_v4 (mit labels.csv; schräg/senkrecht, drei Lagen).
Echte Fotos: direkt aus der Sciebo-Freigabe (real_small/sorted, Link aus .sciebo-link), zwischengespeichert in _echt-cache/.
Zu jedem Foto steht in echt.npz der Rand seiner Box: alte Projektfotos (IMG_…, Vorschlag von suggest_box) haben ca. 1,2 %,
Fotos aus der App (LL_…) sind eng gezogen (0).
"""
import csv
import importlib.util
import io
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parents[1]))
from pfade import RENDERING  # noqa: E402

RENDERS_V2 = RENDERING / "renders_v2_small/renders_small"
RENDERS_V4 = RENDERING / "renders_v4"
ZIEL = HIER / "daten"
CACHE = HIER / "_echt-cache"
G = 144
RAND_ALT = 0.012
ARBEITER = int(os.environ.get("ARBEITER", 6))


def lade(arg):
    pfad, box = arg
    try:
        img = Image.open(pfad)
        img.draft("RGB", (G * 2, G * 2))
        img = img.convert("RGB")
    except Exception as e:  # z. B. Render, das gerade geschrieben wird
        print("übersprungen:", pfad, e)
        return None
    w, h = img.size
    rel = [box[0] / w, box[1] / h, box[2] / w, box[3] / h] if box[2] > 1.5 else box
    return np.asarray(img.resize((G, G), Image.BILINEAR), dtype=np.uint8), rel


def renders(ordner, muster, aus):
    jobs = []
    for labels in sorted(ordner.glob(muster)):
        with labels.open(newline="") as f:
            for r in csv.DictReader(f):
                p = labels.parent / r["file"]
                if p.is_file():
                    jobs.append((p, [float(r[k]) for k in ("x_min", "y_min", "x_max", "y_max")]))
    with ProcessPoolExecutor(ARBEITER) as pool:
        erg = [e for e in pool.map(lade, jobs, chunksize=64) if e is not None]
    np.savez(aus, x=np.stack([e[0] for e in erg]), y=np.array([e[1] for e in erg], dtype=np.float32))
    print(aus.name, len(erg), flush=True)


def sciebo():
    pfad = HIER.parent / "kamera/kamera.py"
    spec = importlib.util.spec_from_file_location("kamera", pfad)
    k = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k)
    return k


def echt():
    k = sciebo()

    def tabelle(p):
        status, roh, _ = k.anfrage("GET", p)
        if status != 200:
            raise SystemExit(f"{p}: HTTP {status}")
        return list(csv.DictReader(io.StringIO(roh.decode("utf-8-sig"))))

    boxen = {r["file"]: r for r in tabelle("real_small/sorted/boxes.csv")}
    zeilen = [r for r in tabelle("real_small/sorted/labels.csv") if r["file"] in boxen]
    for r in zeilen:
        p = CACHE / r["file"]
        if not p.exists():
            status, roh, _ = k.anfrage("GET", f"real_small/sorted/{r['file']}")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(roh)
    erg = [lade((CACHE / r["file"], [float(boxen[r["file"]][c]) for c in ("x_min", "y_min", "x_max", "y_max")])) for r in zeilen]
    np.savez(ZIEL / "echt.npz", x=np.stack([e[0] for e in erg]), y=np.array([e[1] for e in erg], dtype=np.float32),
             datei=np.array([r["file"] for r in zeilen]), stein=np.array([r["part"] + "/" + r["brick_id"] for r in zeilen]),
             farbe=np.array([r["color"] for r in zeilen]), kamera=np.array([r.get("kamera", "") for r in zeilen]),
             rand=np.array([0.0 if Path(r["file"]).name.startswith("LL_") else RAND_ALT for r in zeilen], dtype=np.float32))
    print("echt.npz", len(erg), flush=True)


def main():
    ZIEL.mkdir(exist_ok=True)
    echt()
    if not (ZIEL / "renders.npz").exists():
        renders(RENDERS_V2, "*/labels.csv", ZIEL / "renders.npz")
    renders(RENDERS_V4, "*/labels.csv", ZIEL / "renders_v4.npz")


if __name__ == "__main__":
    main()
