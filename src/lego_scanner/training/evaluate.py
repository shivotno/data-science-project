"""Bewertet einen Trainingslauf eines Modells.

Gibt die Leistungsmaße aus: Top-1 Accuracy, Top-5 Accuracy und
Macro-Recall, zusätzlich Top-1/Top-5 getrennt nach Kamerawinkel
(senkrecht/schräg). Die Konfusionsmatrix speichert Ultralytics als
Grafik im Ergebnisordner, die Vorhersage pro Testbild steht in
vorhersagen.csv im selben Ordner (Grundlage für den McNemar-Test).

Für den Vergleich best.pt bewerten.

Ultralytics überspringt Testbilder von Teilen, die das Modell nicht kennt.
Deshalb wird die Zahl der bewerteten Testbilder mit ausgegeben. Sie muss
bei allen Modellen gleich sein, sonst sind die Ergebnisse nicht vergleichbar.

Start:
    uv run python -m lego_scanner.training.evaluate --modell a --gewichte pfad/zu/best.pt
"""

import argparse
import csv
from pathlib import Path

from ultralytics import YOLO

from lego_scanner.paths import DATA_DIR
from lego_scanner.training.train import RUNS_DIR, SETTINGS


def evaluate(modell: str, data: Path, weights: Path):
    """Bewertet die Gewichte auf den Testbildern und gibt die Leistungsmaße aus."""
    model = YOLO(weights)
    metrics = model.val(
        data=str(data),
        split="test",
        imgsz=SETTINGS["imgsz"],
        batch=SETTINGS["batch"],
        project=str(RUNS_DIR),
        name=f"modell_{modell}_test",
        exist_ok=True,
    )

    matrix = metrics.confusion_matrix.matrix
    testbilder = int(matrix.sum())
    tabelle = vorhersagen(model, data)

    print(f"Gewichte:       {weights}")
    print(f"Testbilder:     {testbilder}")
    print(f"Top-1 Accuracy: {metrics.top1:.1%}")
    print(f"Top-5 Accuracy: {metrics.top5:.1%}")
    print(f"Macro-Recall:   {macro_recall(matrix):.1%}")

    gegenprobe = sum(z["top1_richtig"] for z in tabelle) / len(tabelle)
    assert abs(gegenprobe - metrics.top1) < 0.005, (
        f"Gegenprobe {gegenprobe:.1%} weicht von Top-1 {metrics.top1:.1%} ab. Zuordnung der Klassen prüfen."
    )

    ziel = Path(metrics.save_dir) / "vorhersagen.csv"
    with ziel.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(tabelle[0]))
        writer.writeheader()
        writer.writerows(tabelle)
    print(f"Vorhersagen:    {ziel}")

    for kamera in ("senkrecht", "schraeg"):
        teil = [z for z in tabelle if z["kamera"] == kamera]
        if not teil:
            continue
        top1 = sum(z["top1_richtig"] for z in teil) / len(teil)
        top5 = sum(z["top5_richtig"] for z in teil) / len(teil)
        print(f"  {kamera:9} ({len(teil):3} Bilder): Top-1 {top1:.1%}, Top-5 {top5:.1%}")


def macro_recall(matrix):
    """Berechnet den Macro-Recall aus einer Konfusionsmatrix.

    Die Matrix ist wie bei Ultralytics als [vorhergesagt, wahr] aufgebaut,
    die Spalten sind also die wahren Teile. Pro Teil wird der Recall
    (richtig erkannt / Testbilder des Teils) berechnet und dann gemittelt.
    Teile ohne Testbilder werden ausgelassen, sonst würde durch 0 geteilt.
    """
    testbilder_pro_teil = matrix.sum(axis=0)
    richtig_pro_teil = matrix.diagonal()
    im_test = testbilder_pro_teil > 0
    recall_pro_teil = richtig_pro_teil[im_test] / testbilder_pro_teil[im_test]
    return recall_pro_teil.mean()


def vorhersagen(model, data: Path) -> list[dict]:
    """Sagt jedes Testbild einzeln vorher und gibt pro Bild eine Zeile zurück."""
    labels = data / "test" / "labels.csv"
    with labels.open(newline="") as f:
        zeilen = list(csv.DictReader(f))
    pfade = [data / "test" / z["file"] for z in zeilen]
    ergebnisse = model.predict([str(p) for p in pfade], imgsz=SETTINGS["imgsz"], verbose=False)

    tabelle = []
    for zeile, ergebnis in zip(zeilen, ergebnisse):
        vorhersage = model.names[ergebnis.probs.top1]
        top5 = [model.names[i] for i in ergebnis.probs.top5]
        tabelle.append({
            "file": zeile["file"],
            "part": zeile["part"],
            "kamera": zeile["kamera"],
            "vorhersage": vorhersage,
            "top1_richtig": int(vorhersage == zeile["part"]),
            "top5_richtig": int(zeile["part"] in top5),
        })
    return tabelle
    tabelle = []
    for zeile, ergebnis in zip(zeilen, ergebnisse):
        vorhersage = model.names[ergebnis.probs.top1]
        top5 = [model.names[i] for i in ergebnis.probs.top5]
        tabelle.append({
            "file": zeile["file"],
            "part": zeile["part"],
            "kamera": zeile["kamera"],
            "vorhersage": vorhersage,
            "top1_richtig": int(vorhersage == zeile["part"]),
            "top5_richtig": int(zeile["part"] in top5),
        })
    return tabelle


def main():
    parser = argparse.ArgumentParser(description="Modell A, B, C, C-senkrecht, C-schräg")
    parser.add_argument(
        "--modell", choices=["a", "b", "c", "c_senkrecht", "c_schraeg"], required=True, help="Welches Modell?"
    )
    parser.add_argument(
        "--gewichte", required=True, type=Path, help="Pfad zur last.pt oder best.pt Datei"
    )
    args = parser.parse_args()

    data = DATA_DIR / "datasets" / f"modell_{args.modell}" / "classify"
    if not data.is_dir():
        raise SystemExit(f"{data} fehlt. Erst build_datasets ausführen.")

    if not args.gewichte.is_file():
        raise SystemExit(f"{args.gewichte} wurde nicht gefunden.")

    if args.gewichte.suffix != ".pt":
        raise SystemExit(f"{args.gewichte} ist keine .pt Datei.")

    evaluate(args.modell, data, args.gewichte)


if __name__ == "__main__":
    main()
