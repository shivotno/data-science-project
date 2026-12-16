from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import duckdb
from PIL import Image, ImageOps
from ultralytics import YOLO

from lego_scanner.paths import DB_PATH, MODELS_DIR, RUNS_DIR
from lego_scanner.preprocessing.boxes import Box, suggest_box_image

_MODEL_CACHE: dict[tuple[str, int], YOLO] = {}
_MODEL_CACHE_LOCK = threading.Lock()


@dataclass
class Prediction:
    part_num: str
    confidence: float
    part_name: str | None = None


@dataclass
class InferenceResult:
    predictions: list[Prediction]
    model_path: str
    cropped: bool
    box: tuple[float, float, float, float] | None
    image_width: int
    image_height: int
    inference_ms: float
    cropped_image: Image.Image | None = None


def discover_models(extra_path: Path | None = None) -> list[Path]:
    candidates: list[tuple[int, int, str, Path]] = []
    seen: set[Path] = set()

    def add_candidate(path: Path, source_rank: int) -> None:
        if not path.is_file() or path.suffix != ".pt":
            return
        resolved = path.resolve()
        if resolved in seen:
            return
        seen.add(resolved)
        weight_rank = 0 if path.name == "last.pt" else (1 if path.name == "best.pt" else 2)
        candidates.append((source_rank, weight_rank, str(resolved), path))

    if extra_path is not None:
        add_candidate(extra_path, 0)

    env_model = os.environ.get("LEGO_MODEL_PATH")
    if env_model:
        add_candidate(Path(env_model).expanduser(), 1)

    if MODELS_DIR.is_dir():
        for p in sorted(MODELS_DIR.rglob("*.pt")):
            add_candidate(p, 2)

    classify_runs = RUNS_DIR / "classify"
    if classify_runs.is_dir():
        for p in sorted(classify_runs.rglob("weights/*.pt")):
            add_candidate(p, 3)

    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    return [item[3] for item in candidates]


def load_classifier(weights: Path) -> YOLO:
    resolved = weights.resolve()
    mtime_ns = resolved.stat().st_mtime_ns
    key = (str(resolved), mtime_ns)
    with _MODEL_CACHE_LOCK:
        model = _MODEL_CACHE.get(key)
        if model is None:
            model = YOLO(str(resolved))
            _MODEL_CACHE[key] = model
        return model


def crop_brick(image: Image.Image, box: Box, size: int = 224) -> Image.Image:
    img = image.convert("RGB")
    w, h = img.size
    x0, y0, x1, y1 = box.x_min * w, box.y_min * h, box.x_max * w, box.y_max * h
    side = min(max(x1 - x0, y1 - y0) * 1.2, w, h)
    cx = min(max((x0 + x1) / 2, side / 2), w - side / 2)
    cy = min(max((y0 + y1) / 2, side / 2), h - side / 2)
    cropped = img.crop(
        (round(cx - side / 2), round(cy - side / 2), round(cx + side / 2), round(cy + side / 2))
    )
    return cropped.resize((size, size), Image.LANCZOS)


def lookup_part_names(part_nums: list[str]) -> dict[str, str]:
    if not part_nums or not DB_PATH.is_file():
        return {}
    try:
        with duckdb.connect(str(DB_PATH), read_only=True) as con:
            placeholders = ", ".join(["?"] * len(part_nums))
            rows = con.execute(
                f"SELECT part_num, name FROM parts WHERE part_num IN ({placeholders})",
                part_nums,
            ).fetchall()
        return {str(part_num): str(name) for part_num, name in rows if name is not None}
    except Exception:
        return {}


def _extract_top_k(probs, names: dict | list, top_k: int) -> list[tuple[str, float]]:
    if probs is None or top_k <= 0:
        return []

    def class_name(idx: int) -> str:
        if isinstance(names, dict):
            return str(names.get(idx, idx))
        if isinstance(names, (list, tuple)) and 0 <= idx < len(names):
            return str(names[idx])
        return str(idx)

    data = getattr(probs, "data", None)
    if data is not None:
        scores = data.tolist() if hasattr(data, "tolist") else list(data)
        ranked = sorted(enumerate(scores), key=lambda pair: float(pair[1]), reverse=True)[:top_k]
        return [(class_name(int(idx)), float(conf)) for idx, conf in ranked]

    indices = getattr(probs, "top5", None)
    confs = getattr(probs, "top5conf", None)
    if indices is None or confs is None:
        return []
    if hasattr(indices, "tolist"):
        indices = indices.tolist()
    if hasattr(confs, "tolist"):
        confs = confs.tolist()
    pairs = list(zip(indices, confs))[:top_k]
    return [(class_name(int(idx)), float(conf)) for idx, conf in pairs]


def predict_image(
    weights: Path,
    image: Image.Image,
    top_k: int = 5,
    auto_crop: bool = True,
    imgsz: int = 224,
) -> InferenceResult:
    img = ImageOps.exif_transpose(image).convert("RGB")
    orig_w, orig_h = img.size

    cropped = False
    box_tuple: tuple[float, float, float, float] | None = None
    input_img = img

    if auto_crop:
        box = suggest_box_image(img)
        if box is not None:
            input_img = crop_brick(img, box, size=imgsz)
            cropped = True
            box_tuple = (box.x_min, box.y_min, box.x_max, box.y_max)

    model = load_classifier(weights)
    start = time.perf_counter()
    results = model.predict(input_img, imgsz=imgsz, verbose=False)
    inference_ms = (time.perf_counter() - start) * 1000.0

    first = results[0]
    raw_preds = _extract_top_k(getattr(first, "probs", None), getattr(first, "names", {}), top_k)
    part_names = lookup_part_names([part_num for part_num, _ in raw_preds])

    predictions = [
        Prediction(
            part_num=part_num,
            confidence=conf,
            part_name=part_names.get(part_num),
        )
        for part_num, conf in raw_preds
    ]

    return InferenceResult(
        predictions=predictions,
        model_path=str(weights),
        cropped=cropped,
        box=box_tuple,
        image_width=orig_w,
        image_height=orig_h,
        inference_ms=inference_ms,
        cropped_image=input_img if cropped else None,
    )
