"""Trainiert den Detektor (Stufe 1): findet alle Steine auf einem Foto.

Der Detektor kennt nur eine Klasse ("lego"). Welches Teil es ist,
bestimmt danach der Klassifikator (Stufe 2).

Für die Bewertung ``best.pt`` verwenden, nicht ``last.pt``.

Start:
    uv run python -m lego_scanner.training.train_detector --modell c_schraeg
"""

import argparse
from pathlib import Path

from ultralytics import YOLO

from lego_scanner.paths import DATA_DIR, PROJECT_ROOT

BASE_MODEL = "yolo26s.pt"
RUNS_DIR = PROJECT_ROOT / "runs" / "detect"

# Gemeinsame Einstellungen für aller Modelle. Nur in Absprache mit der Gruppe ändern.
SETTINGS = {
    "imgsz": 640,
    "epochs": 10,
    "batch": 16,
    "seed": 42,
    "close_mosaic": 0
}


def train(modell: str, data: Path):
    """Trainiert den Klassifikator und gibt den Pfad zu best.pt zurück."""
    model = YOLO(BASE_MODEL)
    model.train(
        data=str(data), project=str(RUNS_DIR), name=f"detektor_{modell}", **SETTINGS
    )
    return Path(model.trainer.save_dir) / "weights" / "best.pt"


def main():
    parser = argparse.ArgumentParser(description="Modell A, B, C, C-senkrecht oder C-schräg trainieren.")
    parser.add_argument(
        "--modell", choices=["a", "b", "c", "c_senkrecht", "c_schraeg"], required=True, help="welches Modell?"
    )
    args = parser.parse_args()
    data = DATA_DIR / "datasets" / f"modell_{args.modell}" / "detect" / "data.yaml"
    if not data.is_file():
        raise SystemExit(f"{data} fehlt. Erst build_datasets ausführen.")

    weights = train(args.modell, data)
    print(f"\nFertig. Für die Bewertung verwenden: {weights}")


if __name__ == "__main__":
    main()
