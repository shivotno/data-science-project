#!/usr/bin/env python3
"""Trainingsdaten fürs Box-Netz: Renders (exakte Boxen) und echte Fotos (geprüfte Boxen) als kleine Bilder.

    .venv/bin/python daten.py        → daten/renders.npz, daten/echt.npz   (ca. 1,6 GB)
Bilder 144 px (quadratisch gestaucht), Boxen relativ 0..1 als x0, y0, x1, y1.
"""
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

ZEUG = Path(__file__).resolve().parents[4]
RENDERS = ZEUG / "projekte/lego-renders/renders_v2_small/renders_small"
ECHT = ZEUG / "projekte/data-science-project/data/real_small/sorted"
ZIEL = Path(__file__).resolve().parent / "daten"
G = 144


def lade(arg):
    pfad, box = arg
    img = Image.open(pfad)
    img.draft("RGB", (G * 2, G * 2))
    img = img.convert("RGB")
    w, h = img.size
    return np.asarray(img.resize((G, G), Image.BILINEAR), dtype=np.uint8), box


def main():
    ZIEL.mkdir(exist_ok=True)
    jobs = []
    for labels in sorted(RENDERS.glob("*/labels.csv")):
        with labels.open(newline="") as f:
            for r in csv.DictReader(f):
                p = labels.parent / r["file"]
                if p.is_file():
                    jobs.append((p, [float(r[k]) / 1024 for k in ("x_min", "y_min", "x_max", "y_max")]))
    with ProcessPoolExecutor() as pool:
        erg = list(pool.map(lade, jobs, chunksize=256))
    np.savez(ZIEL / "renders.npz", x=np.stack([e[0] for e in erg]), y=np.array([e[1] for e in erg], dtype=np.float32))
    print("Renders:", len(erg))

    with (ECHT / "boxes.csv").open(newline="") as f:
        boxen = {r["file"]: [float(r[k]) for k in ("x_min", "y_min", "x_max", "y_max")] for r in csv.DictReader(f)}
    with (ECHT / "labels.csv").open(newline="") as f:
        zeilen = [r for r in csv.DictReader(f) if r["file"] in boxen]
    erg = [lade((ECHT / r["file"], boxen[r["file"]])) for r in zeilen]
    np.savez(ZIEL / "echt.npz", x=np.stack([e[0] for e in erg]), y=np.array([e[1] for e in erg], dtype=np.float32),
             datei=np.array([r["file"] for r in zeilen]), stein=np.array([r["part"] + "/" + r["brick_id"] for r in zeilen]),
             farbe=np.array([r["color"] for r in zeilen]))
    print("Echt:", len(erg))


if __name__ == "__main__":
    main()
