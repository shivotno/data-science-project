#!/usr/bin/env python3
"""Liste aller LDraw-Teile, die die App anbieten soll → werkzeug/alle-teile.tsv (id, LDraw-Datei, Name, projekt).

Drin: alle echten Teile und Baugruppen (Shortcuts) ohne Aufdruck. Draußen: bedruckte Varianten und Sticker
(gleiche Form wie das Grundteil), Unterteile (~), Farbvarianten (_), Aliase und verschobene Nummern.
Die 82 Projektteile (teileliste_v2.txt) stehen vorn und behalten ihre Rebrickable-Nummer als id.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pfade import LDRAW, RENDERING  # noqa: E402

PARTS = LDRAW / "parts"
LISTE = RENDERING / "teileliste_v2.txt"
ZIEL = Path(__file__).with_name("alle-teile.tsv")


def kopf(pfad):
    with pfad.open(errors="replace") as f:
        zeilen = [next(f, "") for _ in range(14)]
    name = zeilen[0][2:].strip()
    typ = next((z for z in zeilen if "LDRAW_ORG" in z), "")
    return name, typ


def main():
    aus = []
    projekt_dateien = set()
    for zeile in LISTE.read_text().splitlines():
        if zeile.startswith("#") or "|" not in zeile:
            continue
        nummer, datei, name = (t.strip() for t in zeile.split("|"))
        aus.append((nummer, datei, re.sub(r"^=", "", name), "1"))
        projekt_dateien.add(datei)
    ids = {a[0] for a in aus}
    rest = []
    for pfad in PARTS.glob("*.dat"):
        stamm = pfad.stem
        if stamm in projekt_dateien or stamm in ids:
            continue
        name, typ = kopf(pfad)
        if not name or not name[0].isalnum():          # ~Unterteil, _Farbvariante, =Alias, |…
            continue
        if "Alias" in typ or not ("Part" in typ or "Shortcut" in typ):
            continue
        if re.search(r"\d[a-z]?p[0-9a-z]{2,}$", stamm) or re.search(r"\bPattern\b|\bSticker\b|Needs Work|Obsolete", name):
            continue
        rest.append((stamm, stamm, re.sub(r"\s+", " ", name), "0"))

    def schluessel(t):
        m = re.match(r"\d+", t[0])
        return (int(m.group()) if m else 10**9, t[0])

    rest.sort(key=schluessel)
    ZIEL.write_text("".join("\t".join(t) + "\n" for t in aus + rest))
    print(len(aus), "Projektteile +", len(rest), "weitere")


if __name__ == "__main__":
    main()
