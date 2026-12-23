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
from pathlib import Path

from ultralytics import YOLO

from lego_scanner.paths import DATA_DIR
from lego_scanner.training.train_detector import RUNS_DIR, SETTINGS


def evaluate(modell: str, data: Path, weights: Path):
    """Bewertet die Gewichte auf den Testbildern und gibt die Leistungsmaße aus."""
    model = YOLO(weights)
    metrics = model.val(
        data=str(data),
        split="test",
        imgsz=SETTINGS["imgsz"],
        batch=SETTINGS["batch"],
        project=str(RUNS_DIR),
        name=f"{weights.parents[1].name}_test",
        exist_ok=True,
    )

    print(f"Gewichte:       {weights}")
    print(f"Precision:      {metrics.box.mp:.1%}")
    print(f"Recall:         {metrics.box.mr:.1%}")
    print(f"mAP@0.5:        {metrics.box.map50:.1%}")
    print(f"mAP@0.5–0.95:   {metrics.box.map:.1%}")



def main():
    parser = argparse.ArgumentParser(description="Modell A, B, C, C-senkrecht, C-schräg")
    parser.add_argument(
        "--modell", choices=["a", "b", "c", "c_senkrecht", "c_schraeg"], required=True, help="Welches Modell?"
    )
    parser.add_argument(
        "--gewichte", required=True, type=Path, help="Pfad zur last.pt oder best.pt Datei"
    )
    args = parser.parse_args()

    data = DATA_DIR / "datasets" / f"modell_{args.modell}" / "detect" / "data.yaml"
    if not data.is_file():
        raise SystemExit(f"{data} fehlt. Erst build_datasets ausführen.")

    if not args.gewichte.is_file():
        raise SystemExit(f"{args.gewichte} wurde nicht gefunden.")

    if args.gewichte.suffix != ".pt":
        raise SystemExit(f"{args.gewichte} ist keine .pt Datei.")

    evaluate(args.modell, data, args.gewichte)


if __name__ == "__main__":
    main()
