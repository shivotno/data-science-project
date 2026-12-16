# Renders -> JPEG (Qualität 90, Größe bleibt), wie compress.py im Projekt-Repo.
# Usage: python3 komprimieren.py <renders> <ziel>
import csv, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image

def conv(job):
    src, dst = job
    if not dst.exists():
        Image.open(src).convert("RGB").save(dst, "JPEG", quality=90, optimize=True)

def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    jobs = []
    for labels in sorted(src.glob("*/labels.csv")):
        out = dst / labels.parent.name
        out.mkdir(parents=True, exist_ok=True)
        rows = list(csv.DictReader(labels.open(newline="")))
        for r in rows:
            jobs.append((labels.parent / r["file"], out / Path(r["file"]).with_suffix(".jpg").name))
            r["file"] = Path(r["file"]).with_suffix(".jpg").name
        with (out / "labels.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    with ProcessPoolExecutor() as pool:
        for i, _ in enumerate(pool.map(conv, jobs, chunksize=64), 1):
            if i % 2000 == 0 or i == len(jobs): print(f"{i}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
