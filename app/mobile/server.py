from __future__ import annotations

import argparse
import base64
import io
import socket
from dataclasses import asdict
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError

from lego_scanner.inference import discover_models, predict_image
from lego_scanner.paths import PROJECT_ROOT

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
NO_MODEL_HINT = (
    "Kein trainiertes Modell (.pt) gefunden. Lege eine .pt-Datei in `models/` ab, "
    "trainiere ein Modell mit `uv run python -m lego_scanner.training.train --modell c` "
    "oder starte den Server mit `--model pfad/zu/last.pt`."
)


def _model_entry(path: Path, seen_ids: set[str]) -> tuple[str, str]:
    resolved = path.resolve()
    root = PROJECT_ROOT.resolve()
    try:
        rel = resolved.relative_to(root).as_posix()
        base_id = rel
        label = rel
    except ValueError:
        base_id = path.name
        label = f"{path.name} ({path.parent.name})"

    model_id = base_id
    counter = 2
    while model_id in seen_ids:
        model_id = f"{base_id}#{counter}"
        counter += 1
    seen_ids.add(model_id)
    return model_id, label


def _allowed_models(default_model: Path | None) -> list[tuple[str, str, Path]]:
    seen_ids: set[str] = set()
    entries: list[tuple[str, str, Path]] = []
    for path in discover_models(default_model):
        model_id, label = _model_entry(path, seen_ids)
        entries.append((model_id, label, path))
    return entries


def _encode_jpeg_data_url(image: Image.Image) -> str:
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="JPEG", quality=88)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def create_app(default_model: Path | None = None) -> FastAPI:
    app = FastAPI(title="Lego-Scanner", version="0.1.0")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/manifest.json")
    def manifest() -> FileResponse:
        return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")

    @app.get("/api/health")
    def health() -> dict:
        models = _allowed_models(default_model)
        return {"status": "ok", "models_found": len(models)}

    @app.get("/api/models")
    def list_models() -> dict:
        models = _allowed_models(default_model)
        return {
            "models": [{"id": mid, "label": label} for mid, label, _ in models],
            "default": models[0][0] if models else None,
            "hint": "" if models else NO_MODEL_HINT,
        }

    @app.post("/api/predict")
    def predict(
        file: UploadFile = File(...),
        model: str | None = Form(None),
        auto_crop: bool = Form(True),
        top_k: int = Form(5),
    ) -> dict:
        models = _allowed_models(default_model)
        if not models:
            raise HTTPException(status_code=503, detail=NO_MODEL_HINT)

        by_id = {mid: path for mid, _, path in models}
        if model:
            if model not in by_id:
                raise HTTPException(status_code=400, detail=f"Unbekanntes Modell: {model}")
            selected_id = model
            selected_path = by_id[model]
        else:
            selected_id, _, selected_path = models[0]

        data = file.file.read(MAX_UPLOAD_BYTES + 1)
        if not data:
            raise HTTPException(status_code=400, detail="Leere Datei hochgeladen.")
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Bild ist zu groß (maximal 20 MB erlaubt).",
            )

        try:
            with Image.open(io.BytesIO(data)) as raw_img:
                raw_img.load()
                image = raw_img.copy()
        except (UnidentifiedImageError, OSError, ValueError, ModuleNotFoundError):
            raise HTTPException(
                status_code=400,
                detail="Datei konnte nicht als Bild gelesen werden (erlaubt sind JPG/PNG/WebP).",
            )

        clamped_k = max(1, min(int(top_k), 20))
        result = predict_image(
            weights=selected_path,
            image=image,
            top_k=clamped_k,
            auto_crop=auto_crop,
        )

        predictions = [asdict(p) for p in result.predictions]
        crop_preview = (
            _encode_jpeg_data_url(result.cropped_image)
            if result.cropped_image is not None
            else None
        )

        return {
            "top1": predictions[0] if predictions else None,
            "predictions": predictions,
            "model": selected_id,
            "cropped": result.cropped,
            "box": list(result.box) if result.box is not None else None,
            "crop_preview": crop_preview,
            "inference_ms": round(result.inference_ms, 1),
        }

    return app


app = create_app()


def get_lan_ip() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            return ip if ip and not ip.startswith("127.") else None
    except OSError:
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Startet den mobilen Lego-Scanner (FastAPI).")
    parser.add_argument("--host", default="0.0.0.0", help="Bind-Adresse (Standard: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="Port (Standard: 8000)")
    parser.add_argument("--model", type=Path, default=None, help="Pfad zu einer .pt-Modelldatei")
    args = parser.parse_args()

    if args.model is not None and not args.model.is_file():
        raise SystemExit(f"Modelldatei nicht gefunden: {args.model}")

    lan_ip = get_lan_ip()
    print("\nLego-Scanner Web-App startet …")
    print(f"  Lokal:  http://localhost:{args.port}")
    if lan_ip and args.host in ("0.0.0.0", "::"):
        print(f"  Handy:  http://{lan_ip}:{args.port}  (im selben WLAN)")
    print()

    uvicorn.run(create_app(args.model), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
