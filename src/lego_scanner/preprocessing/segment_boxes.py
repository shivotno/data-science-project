from pathlib import Path

from PIL import Image

from lego_scanner.paths import DATA_DIR

FASTSAM_PATH = DATA_DIR / "hilfsmodelle" / "FastSAM-s.pt"
MIN_CONF = 0.5
MIN_AREA = 0.0015
MAX_AREA = 0.08
GROUP_PART = 0.15
INSIDE = 0.5

Box = tuple[float, float, float, float]


def load_fastsam(path: Path = FASTSAM_PATH):
    from ultralytics import FastSAM
    from ultralytics.utils.downloads import attempt_download_asset

    path.parent.mkdir(parents=True, exist_ok=True)
    return FastSAM(attempt_download_asset(str(path)))


def _area(b: Box) -> float:
    return (b[2] - b[0]) * (b[3] - b[1])


def _inter(a: Box, b: Box) -> float:
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _iou(a: Box, b: Box) -> float:
    i = _inter(a, b)
    u = _area(a) + _area(b) - i
    return i / u if u else 0.0


def filter_segments(segments: list[tuple[Box, float]]) -> list[Box]:
    boxes = [b for b, conf in segments if conf >= MIN_CONF and MIN_AREA <= _area(b) <= MAX_AREA]
    boxes.sort(key=_area, reverse=True)
    groups = set()
    for i, b in enumerate(boxes):
        parts = [k for k in boxes if k is not b and _area(k) < _area(b)
                 and _inter(k, b) > 0.8 * _area(k) and _area(k) > GROUP_PART * _area(b)]
        if len(parts) >= 2:
            groups.add(i)
    kept: list[Box] = []
    for i, b in enumerate(boxes):
        if i in groups:
            continue
        if any(_inter(b, k) > INSIDE * _area(b) or _iou(b, k) > 0.5 for k in kept):
            continue
        kept.append(b)
    return kept


def suggest_boxes_fastsam(model, img: Image.Image, existing: list[Box] | None = None) -> list[Box]:
    img = img.convert("RGB")
    w, h = img.size
    result = model(img, imgsz=1024, conf=0.25, iou=0.7, verbose=False)[0]
    xyxy = result.boxes.xyxy.cpu().numpy()
    conf = result.boxes.conf.cpu().numpy()
    segments = [((b[0] / w, b[1] / h, b[2] / w, b[3] / h), float(c)) for b, c in zip(xyxy, conf)]
    return [b for b in filter_segments(segments)
            if not any(_inter(b, e) > 0.3 * min(_area(b), _area(e)) for e in existing or [])]
