import csv
from collections import defaultdict
from pathlib import Path

from lego_scanner.preprocessing.sorting import IMAGE_SUFFIXES

BOXES_FILE = "boxes.csv"
DONE_FILE = "fertig.csv"
FIELDS = ["file", "x_min", "y_min", "x_max", "y_max", "part", "color"]
COORDS = ("x_min", "y_min", "x_max", "y_max")


def list_photos(group_dir: Path) -> list[Path]:
    if not group_dir.is_dir():
        return []
    return sorted(p for p in group_dir.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)


def load_boxes(group_dir: Path) -> dict[str, list[dict]]:
    result = defaultdict(list)
    path = group_dir / BOXES_FILE
    if path.is_file():
        with path.open(newline="") as f:
            for row in csv.DictReader(f):
                box = {k: float(row[k]) for k in COORDS}
                box["part"] = row.get("part") or ""
                box["color"] = row.get("color") or ""
                result[row["file"]].append(box)
    return result


def save_boxes(group_dir: Path, boxes: dict[str, list[dict]]) -> None:
    path = group_dir / BOXES_FILE
    tmp = path.with_name(path.name + ".part")
    with tmp.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for file, file_boxes in boxes.items():
            for b in file_boxes:
                writer.writerow({
                    "file": file,
                    **{k: f"{b[k]:.5f}" for k in COORDS},
                    "part": b.get("part", ""),
                    "color": b.get("color", ""),
                })
    tmp.replace(path)


def set_boxes(group_dir: Path, file: str, file_boxes: list[dict]) -> None:
    boxes = load_boxes(group_dir)
    boxes[file] = file_boxes
    if not file_boxes:
        del boxes[file]
    save_boxes(group_dir, boxes)


def add_box(group_dir: Path, file: str, box: dict) -> None:
    boxes = load_boxes(group_dir)
    boxes[file].append(box)
    save_boxes(group_dir, boxes)


def load_done(group_dir: Path) -> set[str]:
    path = group_dir / DONE_FILE
    if not path.is_file():
        return set()
    with path.open(newline="") as f:
        return {row["file"] for row in csv.DictReader(f)}


def set_done(group_dir: Path, file: str, done: bool) -> None:
    files = load_done(group_dir)
    if done:
        files.add(file)
    else:
        files.discard(file)
    with (group_dir / DONE_FILE).open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["file"])
        writer.writerows([name] for name in sorted(files))
