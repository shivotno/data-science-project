import argparse
import csv
import os
import random
import shutil
from collections import defaultdict
from pathlib import Path

from lego_scanner.preprocessing.sorting import LABEL_FIELDS, LABELS_FILE, UNCLEAR, load_labels, part_sort_key

SPLITS = ("train", "test")
VIEWS = {"oben", "seite", "unten"}


def previous_assignment(split_dir: Path) -> tuple[dict[tuple[str, str], str], dict[str, str], set[str]]:
    """Alter Split: Zuordnung (Teil, Stein) -> train/test, dasselbe nur nach Stein
    (falls ein Teil umbenannt wurde) und die Dateinamen, die im Test lagen."""
    result, by_brick, test_names = {}, {}, set()
    for split in SPLITS:
        for row in load_labels(split_dir / split):
            result[(row["part"], row["brick_id"])] = split
            by_brick[row["brick_id"]] = split
            if split == "test":
                test_names.add(Path(row["file"]).name)
    if not result:
        raise SystemExit(f"{split_dir} enthält keinen Split (labels.csv in train/test fehlt).")
    return result, by_brick, test_names


def check_views(rows: list[dict[str, str]]) -> None:
    bad = [r["file"] for r in rows if r["part"] != UNCLEAR and r.get("view") not in VIEWS]
    if bad:
        raise SystemExit(f"{len(bad)} Fotos ohne gültige Ansicht (oben/seite/unten), z. B. {bad[:5]}")


def assign(rows: list[dict[str, str]], previous: dict, test_share: float = 0.3, seed: int = 42,
           test_fest: bool = False, by_brick: dict[str, str] | None = None) -> dict:
    """Mit test_fest bleibt der alte Test genau so, alle neuen Steine gehen ins Training."""
    bricks = defaultdict(set)
    for row in rows:
        if row["part"] != UNCLEAR:
            bricks[row["part"]].add(row["brick_id"])
    result = {}
    for part, ids in sorted(bricks.items()):
        ids = sorted(ids)
        if test_fest:
            for b in ids:
                result[(part, b)] = previous.get((part, b)) or (by_brick or {}).get(b) or "train"
            continue
        known_test = [b for b in ids if previous.get((part, b)) == "test"]
        new = [b for b in ids if (part, b) not in previous]
        target = max(1, round(test_share * len(ids))) if len(ids) >= 2 else 0
        need = max(0, target - len(known_test))
        chosen = set(random.Random(f"{seed}-{part}").sample(new, min(need, len(new))))
        for b in ids:
            keep = previous.get((part, b))
            result[(part, b)] = keep or ("test" if b in chosen else "train")
    return result


def link(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def write_split(sorted_dir: Path, out_dir: Path, assignment: dict,
                fixed_test: set[str] | None = None) -> dict[str, int]:
    """fixed_test: nur Fotos mit diesen Dateinamen dürfen in den Test (neue Fotos alter Teststeine
    bleiben draußen) und es müssen genau so viele sein. Alles wird geprüft, bevor etwas geschrieben wird."""
    if out_dir.exists() and any(out_dir.iterdir()):
        raise SystemExit(f"{out_dir} ist nicht leer. Bitte vorher umbenennen.")
    rows = [r for r in load_labels(sorted_dir) if r["part"] != UNCLEAR]
    plan, skipped, missing = [], [], []
    for row in rows:
        split = assignment.get((row["part"], row["brick_id"]))
        if split is None:
            raise SystemExit(f"Stein {row['part']}/{row['brick_id']} ({row['file']}) fehlt in der Zuordnung.")
        if fixed_test is not None and split == "test" and Path(row["file"]).name not in fixed_test:
            skipped.append(row["file"])
            continue
        if not (sorted_dir / row["file"]).is_file():
            missing.append(row["file"])
            continue
        plan.append((row, split))
    if missing:
        raise SystemExit(f"{len(missing)} Bilder aus labels.csv fehlen in {sorted_dir}, z. B. {missing[:3]}")
    n_test = sum(split == "test" for _, split in plan)
    if fixed_test is not None and n_test != len(fixed_test):
        raise SystemExit(f"Test hätte {n_test} statt {len(fixed_test)} Fotos. "
                         f"Fehlen Teststeine in {sorted_dir} oder wurden sie umsortiert?")

    per_split = defaultdict(list)
    for row, split in plan:
        link(sorted_dir / row["file"], out_dir / split / row["file"])
        per_split[split].append(row)
    for split in SPLITS:
        (out_dir / split).mkdir(parents=True, exist_ok=True)
        with (out_dir / split / LABELS_FILE).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=LABEL_FIELDS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(per_split[split])
    if skipped:
        print(f"  {len(skipped)} neue Fotos von Teststeinen nicht übernommen, z. B. {skipped[:3]}")
    return {split: len(per_split[split]) for split in SPLITS}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train/Test-Split pro Stein (siehe docs/PROJEKT.md).")
    parser.add_argument("--sorted", type=Path, nargs="+", default=[Path("data/real/sorted"), Path("data/real_small/sorted")])
    parser.add_argument("--out", type=Path, nargs="+", default=[Path("data/real/split"), Path("data/real_small/split")])
    parser.add_argument("--previous", type=Path, default=None, help="alter Split, dessen Zuordnung erhalten bleibt")
    parser.add_argument("--test-share", type=float, default=0.3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--test-fest", action="store_true",
                        help="Test aus --previous unverändert lassen, alle neuen Steine ins Training")
    args = parser.parse_args()

    pairs = []
    for sorted_dir, out_dir in zip(args.sorted, args.out):
        if (sorted_dir / LABELS_FILE).is_file():
            pairs.append((sorted_dir, out_dir))
        else:
            print(f"Übersprungen (keine labels.csv): {sorted_dir}")
    if not pairs:
        raise SystemExit("Kein sorted-Ordner mit labels.csv gefunden.")
    # Zuordnung aus allen Ordnern zusammen: neue Fotos liegen oft nur in real_small.
    rows = [r for sorted_dir, _ in pairs for r in load_labels(sorted_dir)]
    check_views(rows)

    if args.test_fest and not args.previous:
        raise SystemExit("--test-fest braucht --previous (den alten Split).")
    previous, by_brick, old_test = previous_assignment(args.previous) if args.previous else ({}, {}, set())
    assignment = assign(rows, previous, args.test_share, args.seed, args.test_fest, by_brick)
    fixed_test = old_test if args.test_fest else None
    for sorted_dir, out_dir in pairs:
        counts = write_split(sorted_dir, out_dir, assignment, fixed_test)
        print(f"{out_dir}: {counts['train']} train, {counts['test']} test")
    bricks = defaultdict(lambda: defaultdict(int))
    for (part, _), split in assignment.items():
        bricks[part][split] += 1
    for part, c in sorted(bricks.items(), key=lambda x: part_sort_key(x[0])):
        print(f"  {part:6} {c['train']:3} train  {c['test']:3} test Steine")


if __name__ == "__main__":
    main()
