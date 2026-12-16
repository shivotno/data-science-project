# Builds numbered overview sheets of a rendered part for reviewing the images.
# Usage: python3 contact_sheet.py <part_dir> [per_sheet] [thumb_px]
# Writes <part_dir>/uebersicht/sheet_NN.png, every thumbnail labeled with its
# image number plus color and surface from labels.csv.
import csv
import os
import sys

from PIL import Image, ImageDraw

part_dir = sys.argv[1]
per_sheet = int(sys.argv[2]) if len(sys.argv) > 2 else 50
thumb = int(sys.argv[3]) if len(sys.argv) > 3 else 200
COLS = 10

with open(os.path.join(part_dir, "labels.csv")) as f:
    rows = list(csv.DictReader(f))
out = os.path.join(part_dir, "uebersicht")
os.makedirs(out, exist_ok=True)

for start in range(0, len(rows), per_sheet):
    chunk = rows[start:start + per_sheet]
    lines = (len(chunk) + COLS - 1) // COLS
    sheet = Image.new("RGB", (COLS * thumb, lines * thumb), "white")
    draw = ImageDraw.Draw(sheet)
    for i, row in enumerate(chunk):
        x, y = i % COLS * thumb, i // COLS * thumb
        sheet.paste(Image.open(os.path.join(part_dir, row["file"])).resize((thumb, thumb)), (x, y))
        number = os.path.splitext(row["file"])[0].rsplit("_", 1)[1]
        label = f"{number} {row['color']} / {row['surface']}"
        draw.rectangle((x, y, x + thumb, y + 14), fill="black")
        draw.text((x + 3, y + 1), label[:thumb // 6], fill="white")
    sheet.save(os.path.join(out, f"sheet_{start // per_sheet:02d}.png"))
print(f"{(len(rows) + per_sheet - 1) // per_sheet} sheets in {out}")
