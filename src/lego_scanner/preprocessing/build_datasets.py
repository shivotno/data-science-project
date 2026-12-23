import argparse
import csv
import os
import shutil
import random
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from lego_scanner.preprocessing import group_boxes as gb

from PIL import Image

from lego_scanner.preprocessing.boxes import load_boxes

LABEL_FIELDS = ["file", "part", "color", "source", "brick_id", "kamera"]
KAMERAS = {"senkrecht", "schraeg"}
# Renders ohne Spalte "kamera": ab dieser cam_elevation (Grad) gilt "senkrecht", darunter "schraeg"
KAMERA_SCHWELLE = 75.0


@dataclass
class Sample:
    image: Path
    rel: str
    part: str
    color: str
    source: str
    brick_id: str
    box: tuple[float, float, float, float]
    view: str
    kamera: str


def link(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def crop(src: Path, dst: Path, box: tuple[float, float, float, float], size: int) -> None:
    img = Image.open(src).convert("RGB")
    w, h = img.size
    x0, y0, x1, y1 = box[0] * w, box[1] * h, box[2] * w, box[3] * h
    side = min(max(x1 - x0, y1 - y0) * 1.2, w, h)
    cx = min(max((x0 + x1) / 2, side / 2), w - side / 2)
    cy = min(max((y0 + y1) / 2, side / 2), h - side / 2)
    img = img.crop((round(cx - side / 2), round(cy - side / 2), round(cx + side / 2), round(cy + side / 2)))
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.resize((size, size), Image.LANCZOS).save(dst, quality=90)


def _crop_job(args):
    crop(*args)


def render_kamera(r: dict) -> str:
    """Kamerawinkel eines Renders: Spalte "kamera", sonst aus cam_elevation abgeleitet."""
    if r.get("kamera"):
        return r["kamera"]
    return "senkrecht" if float(r["cam_elevation"]) >= KAMERA_SCHWELLE else "schraeg"


def load_renders(render_dir: Path) -> list[Sample]:
    labels_files = sorted(render_dir.glob("*/labels.csv"))
    if not labels_files:
        raise SystemExit(f"Keine labels.csv in {render_dir}/<teil>/ gefunden. Pfad zu den Renders prüfen.")
    samples = []
    for labels in labels_files:
        with labels.open(newline="") as f:
            for r in csv.DictReader(f):
                image = labels.parent / r["file"]
                if not image.is_file():
                    continue
                w, h = Image.open(image).size
                box = (float(r["x_min"]) / w, float(r["y_min"]) / h, float(r["x_max"]) / w, float(r["y_max"]) / h)
                samples.append(
                    Sample(image, f"{r['part']}/{Path(r['file']).name}", r["part"], r["color"], "render", "", box,
                           r.get("lage", ""), render_kamera(r))
                )
    return samples


def load_real(split_dir: Path, boxes_csv_dir: Path) -> list[Sample]:
    boxes = load_boxes(boxes_csv_dir)
    samples = []
    with (split_dir / "labels.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            b = boxes.get(r["file"])
            if b is None:
                raise SystemExit(f"Keine Box für {r['file']}. Erst im Tool 'Boxen markieren' prüfen.")
            samples.append(
                Sample(split_dir / r["file"], r["file"], r["part"], r["color"], "real", r["brick_id"],
                       (b.x_min, b.y_min, b.x_max, b.y_max), r["view"], r.get("kamera") or "senkrecht")
            )
    return samples


def split_val(
    samples: list[Sample], share: float = 0.2, min_bricks: int = 3, seed: int = 42
) -> tuple[list[Sample], list[Sample]]:
    """Teilt echte Trainingsfotos pro Stein in Training und Validierung."""
    bricks = defaultdict(set)
    for s in samples:
        bricks[s.part].add(s.brick_id)

    val_bricks = set()
    for part, ids in sorted(bricks.items()):
        ids = sorted(ids)
        n = max(1, round(share * len(ids))) if len(ids) >= min_bricks else 0
        chosen = random.Random(f"{seed}-{part}").sample(ids, n)
        val_bricks.update((part, b) for b in chosen)

    train = [s for s in samples if (s.part, s.brick_id) not in val_bricks]
    val = [s for s in samples if (s.part, s.brick_id) in val_bricks]
    return train, val


def write_detect(root: Path, split: str, samples: list[Sample]) -> None:
    for s in samples:
        link(s.image, root / "images" / split / s.rel)
        x0, y0, x1, y1 = s.box
        label = root / "labels" / split / Path(s.rel).with_suffix(".txt")
        label.parent.mkdir(parents=True, exist_ok=True)
        label.write_text(f"0 {(x0 + x1) / 2:.6f} {(y0 + y1) / 2:.6f} {x1 - x0:.6f} {y1 - y0:.6f}\n")

def write_group_test(root: Path, group_dir: Path) -> None:
    boxes = gb.load_boxes(group_dir)
    done = gb.load_done(group_dir)
    for d in done:
        zeilen = []
        for b in boxes[d]:
            x0, y0, x1, y1 = b["x_min"], b["y_min"], b["x_max"], b["y_max"]
            zeilen.append(f"0 {(x0 + x1) / 2:.6f} {(y0 + y1) / 2:.6f} {x1 - x0:.6f} {y1 - y0:.6f}\n")
        
        label = root / "labels" / "test" / Path(d).with_suffix(".txt")
        label.parent.mkdir(parents=True, exist_ok=True)
        label.write_text("".join(zeilen))
        link(group_dir / d, root / "images" / "test" / d)


def write_yaml(root: Path) -> None:
    (root / "data.yaml").write_text(
        f"# Stufe 1: Steine finden (eine Klasse)\n"
        f"path: {root.resolve()}\n"
        f"train: images/train\n"
        f"val: images/val\n"
        f"test: images/test\n"
        f"names:\n  0: lego\n"
    )


def write_classify_labels(split_dir: Path, samples: list[Sample]) -> None:
    split_dir.mkdir(parents=True, exist_ok=True)
    with (split_dir / "labels.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=LABEL_FIELDS)
        writer.writeheader()
        for s in samples:
            writer.writerow({"file": s.rel, "part": s.part, "color": s.color, "source": s.source,
                             "brick_id": s.brick_id, "kamera": s.kamera})


def filter_kamera(samples: list[Sample], wanted: set[str]) -> list[Sample]:
    """Behält nur Samples, deren Kamerawinkel in `wanted` liegt."""
    for k in wanted:
        if k not in KAMERAS:
            raise SystemExit(f"{k!r} ist kein gültiger Kamerawert. Erlaubt: {sorted(KAMERAS)}")
    for s in samples:
        if s.kamera not in KAMERAS:
            raise SystemExit(f"{s.kamera!r} ist kein gültiger Kamerawert. Bitte im Datensatz prüfen: {s.rel}")
    return [s for s in samples if s.kamera in wanted]


def balance_kamera(
    alle: list[Sample], nur_senkrecht: list[Sample], anteil_schraeg: float = 0.5, seed: int = 42
) -> list[Sample]:
    """Bringt `alle` pro Teil und Quelle auf dieselbe Bildzahl wie `nur_senkrecht`.

    Höchstens `anteil_schraeg` der Bilder sind schräg, der Rest wird zufällig mit
    senkrechten Bildern aufgefüllt. Pro Teil und Quelle, damit das Verhältnis
    Renders zu echten Fotos in beiden Varianten gleich bleibt.
    """
    ziel = Counter((s.part, s.source) for s in nur_senkrecht)
    gruppen = defaultdict(list)
    for s in alle:
        gruppen[(s.part, s.source)].append(s)

    ergebnis = []
    for (part, source), anzahl in sorted(ziel.items()):
        gruppe = sorted(gruppen[(part, source)], key=lambda s: s.rel)
        schraeg = [s for s in gruppe if s.kamera == "schraeg"]
        senkrecht = [s for s in gruppe if s.kamera == "senkrecht"]
        rng = random.Random(f"{seed}-{part}-{source}")
        n_schraeg = min(len(schraeg), round(anteil_schraeg * anzahl))
        ergebnis += rng.sample(schraeg, n_schraeg)
        ergebnis += rng.sample(senkrecht, anzahl - n_schraeg)
    return ergebnis


def build(render_dir: Path, real_split: Path, boxes_dir: Path, out: Path, crop_size: int, group_dir: Path) -> None:
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} ist nicht leer. Bitte einen neuen Zielordner angeben oder den alten umbenennen.")

    renders = load_renders(render_dir)
    real_train = load_real(real_split / "train", boxes_dir)
    real_test = load_real(real_split / "test", boxes_dir)
    real_train, real_val = split_val(real_train)
    train_alle = renders + real_train
    train_senkrecht = filter_kamera(train_alle, {"senkrecht"})
    train_schraeg = balance_kamera(train_alle, train_senkrecht)

    print(
        f"{len(renders)} Renders, {len(real_train)} echte Trainingsfotos, "
        f"{len(real_val)} echte Validierungsfotos, {len(real_test)} echte Testfotos"
    )

    for name, samples in (("alle", train_alle), ("c_senkrecht", train_senkrecht), ("c_schraeg", train_schraeg)):
        k = Counter((s.source, s.kamera) for s in samples)
        print(
            f"  Kamera {name:11}: {len(samples):6} Bilder | Renders {k['render', 'senkrecht']} senkrecht / "
            f"{k['render', 'schraeg']} schräg | echt {k['real', 'senkrecht']} senkrecht / {k['real', 'schraeg']} schräg"
        )

    a, b, c = out / "modell_a", out / "modell_b", out / "modell_c"
    c_senk, c_schr = out / "modell_c_senkrecht", out / "modell_c_schraeg"

    jobs = [(s.image, a / "classify/train" / s.rel, s.box, crop_size) for s in real_train]
    jobs += [(s.image, a / "classify/val" / s.rel, s.box, crop_size) for s in real_val]
    jobs += [(s.image, a / "classify/test" / s.rel, s.box, crop_size) for s in real_test]
    jobs += [(s.image, b / "classify/train" / s.rel, s.box, crop_size) for s in renders]
    print(f"Schneide {len(jobs)} Steine aus …")
    with ProcessPoolExecutor() as pool:
        for i, _ in enumerate(pool.map(_crop_job, jobs, chunksize=64), 1):
            if i % 5000 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)}", flush=True)
    for s in real_test:
        for model in (b, c, c_senk, c_schr):
            link(a / "classify/test" / s.rel, model / "classify/test" / s.rel)
    for s in real_val:
        for model in (b, c, c_senk, c_schr):
            link(a / "classify/val" / s.rel, model / "classify/val" / s.rel)

    def train_crop(s: Sample) -> Path:
        """Fertiger Ausschnitt eines Trainingsbilds: Renders liegen in B, echte Fotos in A."""
        return (b if s.source == "render" else a) / "classify/train" / s.rel

    for model, samples in ((c, train_alle), (c_senk, train_senkrecht), (c_schr, train_schraeg)):
        for s in samples:
            link(train_crop(s), model / "classify/train" / s.rel)

    print("Lege Detektor-Datensätze an …")
    plan = {
        a: (real_train, real_test),
        b: (renders, real_test),
        c: (train_alle, real_test),
        c_senk: (train_senkrecht, real_test),
        c_schr: (train_schraeg, real_test),
    }
    for model, (train, test) in plan.items():
        write_detect(model / "detect", "train", train)
        write_group_test(model / "detect", group_dir)
        write_detect(model / "detect", "val", real_val)
        write_yaml(model / "detect")
        write_classify_labels(model / "classify/train", train)
        write_classify_labels(model / "classify/val", real_val)
        write_classify_labels(model / "classify/test", test)

    rows = []
    for model, (train, test) in plan.items():
        for split, samples in (("train", train), ("val", real_val), ("test", test)):
            parts = Counter(s.part for s in samples)
            rows.append({"modell": model.name, "split": split, "teile": len(parts), "bilder": len(samples),
                         "renders": sum(s.source == "render" for s in samples),
                         "echte_fotos": sum(s.source == "real" for s in samples)})
    with (out / "uebersicht.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for r in rows:
        print(f"  {r['modell']} {r['split']:5}: {r['bilder']:6} Bilder, {r['teile']} Teile")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ordner für Modell A, B, C, C-senkrecht und C-schräg bauen (siehe docs/PROJEKT.md).")
    parser.add_argument("--renders", type=Path, default=Path("data/renders_small"), help="komprimierte Renders")
    parser.add_argument("--real", type=Path, default=Path("data/real_small/split"), help="echte Fotos, train/test")
    parser.add_argument("--boxes", type=Path, default=Path("data/real_small/sorted"), help="Ordner mit boxes.csv")
    parser.add_argument("--out", type=Path, default=Path("data/datasets"), help="Zielordner")
    parser.add_argument("--crop-size", type=int, default=224, help="Kantenlänge der Ausschnitte in Pixeln")
    parser.add_argument("--gruppen", type=Path, default=Path("data/real_small/gruppen"), help="Gruppenfotos")
    args = parser.parse_args()
    build(args.renders, args.real, args.boxes, args.out, args.crop_size, args.gruppen)


if __name__ == "__main__":
    main()
