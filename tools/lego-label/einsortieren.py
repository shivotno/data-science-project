#!/usr/bin/env python3
"""Holt die ZIPs der Handy-App „Lego Label“ aus der Sciebo-Freigabe und sortiert sie ins Projekt ein.

    ./einsortieren.py                 neue ZIPs aus der Freigabe holen und einsortieren: verkleinerte Fotos
                                      (App-Einstellung, 1600 px) nach data/real_small, volle nach data/real
    ./einsortieren.py --probe         nur zeigen, was passieren würde
    ./einsortieren.py a.zip b.zip     lokale ZIPs einsortieren (z. B. aus Downloads/LegoLabel vom Handy)

Einzelsteine landen wie beim Sortier-Tool in <ziel>/sorted/<teil>/ samt labels.csv und boxes.csv
(Status „ok“, die Boxen sind am Handy geprüft). Gruppenfotos landen in <ziel>/gruppen/ mit boxes.csv
(eine Zeile pro Stein: Box, part, color). Schon vorhandene Fotos werden nicht doppelt angelegt;
kommt ein Foto mit geänderter Box oder anderem Teil nochmal, gewinnt die neuere Fassung.
Gelöscht wird in der Freigabe nichts. Nur Standardbibliothek, läuft mit jedem Python 3.10+.
"""
import argparse
import base64
import os
import csv
import io
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HIER = Path(__file__).resolve().parent
# Daten: LEGO_DATEN, sonst data/ im Repo (tools/lego-label → ../../data), sonst Max' Zeug-Ordner
DATEN = Path(os.environ.get("LEGO_DATEN") or next(
    (d for d in (HIER.parents[1] / "data", HIER.parents[1] / "projekte/data-science-project/data") if d.is_dir()),
    HIER.parents[1] / "data"))
KLEIN = 1600   # compress --max-size: bis hierhin gilt ein ZIP als schon verkleinert
# Freigabe-Link (mit Schreibrecht, deshalb nicht im Repo): SCIEBO_LINK oder Datei .sciebo-link
_LINKDATEI = HIER / ".sciebo-link"
LINK = os.environ.get("SCIEBO_LINK") or (_LINKDATEI.read_text().strip() if _LINKDATEI.exists() else "")
ORDNER = "handy-uploads"
MERKER = ".lego-label-zips.txt"   # welche ZIPs schon einsortiert sind
LABEL_FELDER = ["file", "part", "color", "brick_id", "view", "kamera"]
BOX_FELDER = ["file", "x_min", "y_min", "x_max", "y_max", "status"]
GRUPPEN_FELDER = ["file", "x_min", "y_min", "x_max", "y_max", "part", "color"]
ERLAUBT = re.compile(r"(sorted/[A-Za-z0-9_]+|gruppen)/[A-Za-z0-9_.-]+\.jpg")


def freigabe(link: str):
    m = re.fullmatch(r"https://([^/]+)/(?:index\.php/)?s/([A-Za-z0-9]+)/?", link.strip())
    if not m:
        sys.exit(f"Kein Freigabe-Link: {link}")
    kopf = {"Authorization": "Basic " + base64.b64encode(f"{m[2]}:".encode()).decode()}
    return f"https://{m[1]}/public.php/webdav", kopf


def liste_zips(basis: str, kopf: dict, ordner: str) -> list[str]:
    anfrage = urllib.request.Request(f"{basis}/{ordner}/", method="PROPFIND", headers={**kopf, "Depth": "1"})
    try:
        with urllib.request.urlopen(anfrage, timeout=30) as r:
            baum = ET.fromstring(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return []
        raise
    namen = [urllib.parse.unquote(h.text.rstrip("/").rsplit("/", 1)[-1]) for h in baum.iter("{DAV:}href")]
    return sorted(n for n in namen if n.endswith(".zip"))


def lies_csv(pfad: Path) -> list[dict]:
    if not pfad.is_file():
        return []
    with pfad.open(newline="") as f:
        return list(csv.DictReader(f))


def schreib_csv(pfad: Path, felder: list[str], zeilen: list[dict]):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    neu = pfad.with_name(pfad.name + ".part")
    with neu.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=felder, restval="", extrasaction="ignore")
        w.writeheader()
        w.writerows(zeilen)
    neu.replace(pfad)


def sortiere_ein(zf: zipfile.ZipFile, ziel: Path, probe: bool) -> str:
    namen = set(zf.namelist())

    def tabelle(name):
        return list(csv.DictReader(io.StringIO(zf.read(name).decode("utf-8")))) if name in namen else []

    labels, boxen, gruppen = tabelle("sorted/labels.csv"), tabelle("sorted/boxes.csv"), tabelle("gruppen/boxes.csv")
    bilder = [n for n in namen if n.endswith(".jpg")]
    for n in bilder:
        if not ERLAUBT.fullmatch(n):
            raise ValueError(f"unerwarteter Dateiname im ZIP: {n}")
    neu = 0
    for n in sorted(bilder):
        dst = ziel / n
        if dst.exists():
            continue
        neu += 1
        if not probe:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(zf.read(n))

    if not probe:
        if labels:
            # Ein Foto kann mit anderem Teil wiederkommen: alte Zeile und altes Bild im alten Teil-Ordner räumen
            stamm = {Path(r["file"]).name: r["file"] for r in labels}
            alt = lies_csv(ziel / "sorted/labels.csv")
            for r in alt:
                neu_pfad = stamm.get(Path(r["file"]).name)
                if neu_pfad and neu_pfad != r["file"]:
                    (ziel / "sorted" / r["file"]).unlink(missing_ok=True)
            weg = set(stamm)
            behalten = [r for r in alt if Path(r["file"]).name not in weg]
            schreib_csv(ziel / "sorted/labels.csv", LABEL_FELDER, behalten + labels)
            alte_boxen = [r for r in lies_csv(ziel / "sorted/boxes.csv") if Path(r["file"]).name not in weg]
            schreib_csv(ziel / "sorted/boxes.csv", BOX_FELDER, sorted(alte_boxen + boxen, key=lambda r: r["file"]))
        if gruppen:
            fotos = {r["file"] for r in gruppen}
            alt = [r for r in lies_csv(ziel / "gruppen/boxes.csv") if r["file"] not in fotos]
            schreib_csv(ziel / "gruppen/boxes.csv", GRUPPEN_FELDER, alt + gruppen)
    steine = len({r["brick_id"] for r in labels})
    return (f"{steine} Steine / {len(labels)} Einzelfotos, {len({r['file'] for r in gruppen})} Gruppenfotos "
            f"mit {len(gruppen)} Boxen, {neu} neue Bilddateien")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("zips", nargs="*", type=Path, help="lokale ZIPs statt der Freigabe")
    p.add_argument("--ziel", type=Path, default=None,
                   help=f"Zielordner (Standard: {DATEN}/real_small für verkleinerte ZIPs, sonst …/real)")
    p.add_argument("--link", default=LINK, help="Freigabe-Link")
    p.add_argument("--ordner", default=ORDNER, help="Unterordner in der Freigabe")
    p.add_argument("--probe", action="store_true", help="nichts schreiben, nur berichten")
    p.add_argument("--nochmal", action="store_true", help="auch ZIPs nehmen, die schon einsortiert wurden")
    a = p.parse_args()

    def ziel_fuer(zf) -> Path:
        """Die App vermerkt die größte Bildseite: verkleinerte Fotos (wie nach compress) gehören nach real_small."""
        if a.ziel:
            return a.ziel
        try:
            max_px = json.loads(zf.read("info.json")).get("max_px", 0)
        except (KeyError, ValueError):
            max_px = 10**6
        return DATEN / ("real_small" if 0 < max_px <= KLEIN else "real")

    def erledigte(ziel: Path) -> set:
        merker = ziel / MERKER
        return set(merker.read_text().split()) if merker.is_file() else set()

    quellen = []
    if a.zips:
        quellen = [(z.name, z.read_bytes) for z in a.zips]
    else:
        basis, kopf = freigabe(a.link)
        for name in liste_zips(basis, kopf, a.ordner):
            url = f"{basis}/{a.ordner}/{urllib.parse.quote(name)}"
            quellen.append((name, lambda url=url: urllib.request.urlopen(urllib.request.Request(url, headers=kopf), timeout=600).read()))
    getan = 0
    for name, hol in quellen:
        # schon bekannte ZIPs gar nicht erst herunterladen
        bekannt = erledigte(a.ziel) if a.ziel else erledigte(DATEN / "real") | erledigte(DATEN / "real_small")
        if name in bekannt and not a.nochmal:
            continue
        with zipfile.ZipFile(io.BytesIO(hol())) as zf:
            ziel = ziel_fuer(zf)
            erledigt = erledigte(ziel)
            if name in erledigt and not a.nochmal:
                continue
            print(f"{name} → {ziel}: {sortiere_ein(zf, ziel, a.probe)}")
        getan += 1
        if not a.probe:
            ziel.mkdir(parents=True, exist_ok=True)
            (ziel / MERKER).write_text("\n".join(sorted(erledigt | {name})) + "\n")
    if not getan:
        print(f"Nichts Neues ({len(quellen)} ZIPs gesehen, alle schon einsortiert).")
    elif a.probe:
        print("(Probe – nichts geschrieben)")


if __name__ == "__main__":
    main()
