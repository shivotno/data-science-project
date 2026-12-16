#!/usr/bin/env python3
"""Prüft boxen.js an den echten Fotos des Projekts.

Einzelsteine: Vorschlag gegen die von Hand geprüften Boxen (boxes.csv), Kennzahl IoU.
Gruppenfotos: malt die Vorschläge in Kopien nach test/aus/, zum Ansehen.
"""
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
from pfade import DATEN as _DATEN  # noqa: E402
DATEN = _DATEN / "real_small"
JS = HIER.parent / "app/assets/web/boxen.js"
NETZ_ORDNER = HIER.parent / "app/assets/web"
LAUF = """
const B = require(process.argv[2]); const fs = require('fs');
const netz = process.argv[4];
if (fs.existsSync(netz + '/boxnetz.bin')) {
  const bin = fs.readFileSync(netz + '/boxnetz.bin');
  B.ladeNetz(JSON.parse(fs.readFileSync(netz + '/boxnetz.json')), bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength));
}
const jobs = JSON.parse(fs.readFileSync(process.argv[3]));
const out = jobs.map(j => { const d = new Uint8ClampedArray(fs.readFileSync(j.roh));
  const t = Date.now(); const r = j.gruppe ? B.gruppe(d, j.w, j.h) : B.einzeln(d, j.w, j.h); return {box: r, ms: Date.now() - t}; });
console.log(JSON.stringify(out));
"""


def roh(pfad: Path, groesse: int, ziel: Path):
    img = Image.open(pfad).convert("RGBA")
    img.thumbnail((groesse, groesse), Image.BILINEAR)
    ziel.write_bytes(img.tobytes())
    return img.size


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    s = ix * iy
    return s / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - s)


def main():
    tmp = Path(tempfile.mkdtemp())
    with (DATEN / "sorted/boxes.csv").open() as f:
        soll = {r["file"]: [float(r[k]) for k in ("x_min", "y_min", "x_max", "y_max")] for r in csv.DictReader(f)}
    jobs = []
    for n, datei in enumerate(sorted(soll)):
        w, h = roh(DATEN / "sorted" / datei, 400, tmp / f"e{n}.raw")
        jobs.append({"roh": str(tmp / f"e{n}.raw"), "w": w, "h": h, "gruppe": False, "datei": datei})
    gruppen = sorted((DATEN / "gruppen").glob("*.jpg"))
    for n, p in enumerate(gruppen):
        w, h = roh(p, 640, tmp / f"g{n}.raw")
        jobs.append({"roh": str(tmp / f"g{n}.raw"), "w": w, "h": h, "gruppe": True, "datei": str(p)})
    (tmp / "jobs.json").write_text(json.dumps(jobs))
    (tmp / "lauf.js").write_text(LAUF)
    erg = json.loads(subprocess.run(["node", str(tmp / "lauf.js"), str(JS), str(tmp / "jobs.json"), str(NETZ_ORDNER)],
                                    capture_output=True, text=True, check=True).stdout)
    werte, schlecht = [], []
    aus = HIER / "aus"
    aus.mkdir(exist_ok=True)
    for j, e in zip(jobs, erg):
        if j["gruppe"]:
            img = Image.open(j["datei"]).convert("RGB")
            img.thumbnail((1000, 1000))
            d = ImageDraw.Draw(img)
            for b in e["box"]:
                d.rectangle([b[0] * img.width, b[1] * img.height, b[2] * img.width, b[3] * img.height], outline=(0, 255, 0), width=3)
            img.save(aus / Path(j["datei"]).name, quality=80)
            print(f"Gruppe {Path(j['datei']).name}: {len(e['box'])} Boxen, {e['ms']} ms")
        else:
            v = iou(e["box"], soll[j["datei"]]) if e["box"] else 0.0
            werte.append(v)
            if v < 0.6:
                schlecht.append((round(v, 2), j["datei"]))
    werte.sort()
    n = len(werte)
    print(f"Einzelsteine: {n} Fotos, IoU Mittel {sum(werte) / n:.3f}, Median {werte[n // 2]:.3f}, "
          f">=0.8: {sum(v >= 0.8 for v in werte) / n:.0%}, >=0.6: {sum(v >= 0.6 for v in werte) / n:.0%}")
    print("schlecht:", schlecht[:15], file=sys.stderr)


if __name__ == "__main__":
    main()
