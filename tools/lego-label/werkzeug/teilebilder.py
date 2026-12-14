#!/usr/bin/env python3
"""Baut die Teileliste der App aus alle-teile.tsv und den gerenderten Vorschaubildern (_vorschau-roh/):
app/assets/web/teile/<id>.webp, teile.json ([id, name, projekt]) und farben.json.

Reihenfolge:  python3 alle-teile-liste.py  →  ./vorschau-alle.sh  →  python3 teilebilder.py
Teile ohne Bild (Render gescheitert) kommen nicht in die Liste. Pillow mit WebP nötig.
"""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

HIER = Path(__file__).resolve().parent
ROH = HIER / "_vorschau-roh"
ZIEL = HIER.parent / "app/assets/web"
GROESSE = 144
GRUND = (237, 237, 234)

# sRGB aus projekte/lego-renders/scripts/render_dataset.py (LDraw-Farbtabelle)
FARBEN = {
    "white": "F4F4F4", "black": "1B2A34", "red": "C91A09", "blue": "0055BF",
    "yellow": "F2CD37", "green": "237841", "bright_green": "4B9F4A", "orange": "FE8A18",
    "light_bluish_gray": "A0A5A9", "dark_bluish_gray": "6C6E68", "tan": "E4CD9E",
    "reddish_brown": "582A12", "dark_blue": "0A3463", "lime": "BBE90B",
    "medium_azure": "36AEBF", "dark_red": "720E0F",
    "transparent_clear": "FCFCFC", "transparent_light_blue": "AEEFEC", "transparent_blue": "0020A0",
    "transparent_red": "C91A09", "transparent_yellow": "F5CD2F", "transparent_green": "84B68D",
    "transparent_orange": "F08F1C",
}


def wandle(tid: str) -> bool:
    quelle = ROH / f"{tid}.png"
    if not quelle.is_file():
        return False
    try:
        roh = Image.open(quelle).convert("RGBA")
        if roh.getchannel("A").getextrema()[1] < 30:      # nichts zu sehen
            return False
        bild = Image.new("RGB", roh.size, GRUND)
        bild.paste(roh, mask=roh)
        bild.resize((GROESSE, GROESSE), Image.LANCZOS).save(ZIEL / "teile" / f"{tid}.webp", quality=78, method=6)
        return True
    except Exception:
        return False


def main():
    teile = [z.split("\t") for z in (HIER / "alle-teile.tsv").read_text().splitlines() if z.strip()]
    ordner = ZIEL / "teile"
    ordner.mkdir(exist_ok=True)
    for alt in ordner.iterdir():
        alt.unlink()
    with ProcessPoolExecutor() as pool:
        ok = list(pool.map(wandle, [t[0] for t in teile], chunksize=64))
    liste = [[t[0], t[2], int(t[3])] for t, gut in zip(teile, ok) if gut]
    (ZIEL / "teile.json").write_text(json.dumps(liste, ensure_ascii=False, separators=(",", ":")))
    farben = [{"id": k, "hex": "#" + v, "trans": k.startswith("transparent")} for k, v in FARBEN.items()]
    (ZIEL / "farben.json").write_text(json.dumps(farben, indent=0))
    fehlen = [t[0] for t, gut in zip(teile, ok) if not gut]
    groesse = sum(f.stat().st_size for f in ordner.iterdir()) / 1e6
    print(f"{len(liste)} Teile mit Bild ({sum(t[2] for t in liste)} Projektteile), {groesse:.1f} MB, ohne Bild: {len(fehlen)}")
    if fehlen:
        print("ohne Bild:", " ".join(fehlen[:40]), "…" if len(fehlen) > 40 else "")


if __name__ == "__main__":
    main()
