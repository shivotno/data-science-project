"""Selbsttest für split.py (--test-fest, Spalte kamera).

Start im Projektordner:
    uv run python tests/split_selbsttest.py

Teil 1 baut kleine künstliche Datensätze in einem Temp-Ordner und prüft
alle Fälle. Teil 2 läuft nur, wenn ein echter Split da ist
(data/real_small/split oder data/real_v2_small/split): Er baut daraus
einen sorted-Ordner im Temp-Ordner und prüft, dass --test-fest den Test
unverändert lässt. An den echten Daten wird nichts geändert.
"""

import csv
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from lego_scanner.paths import DATA_DIR

FIELDS = ["file", "part", "color", "brick_id", "view"]
ergebnisse = []


def split(work: Path, *args: str) -> tuple[int, str]:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, "-m", "lego_scanner.preprocessing.split", *args],
                       cwd=work, capture_output=True, text=True, encoding="utf-8", env=env)
    return p.returncode, p.stdout + p.stderr


def write_sorted(d: Path, rows: list[dict], ohne_bild: set[str] = frozenset()) -> None:
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    for r in rows:
        if r["file"] not in ohne_bild:
            (d / r["file"]).parent.mkdir(parents=True, exist_ok=True)
            (d / r["file"]).write_bytes(b"x")
    names = FIELDS + (["kamera"] if any("kamera" in r for r in rows) else [])
    with (d / "labels.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=names, extrasaction="ignore", restval="")
        w.writeheader()
        w.writerows(rows)


def files(d: Path) -> set[str]:
    with (d / "labels.csv").open(newline="") as f:
        return {r["file"] for r in csv.DictReader(f)}


def kamera(d: Path) -> dict[str, str]:
    with (d / "labels.csv").open(newline="") as f:
        return {r["file"]: r.get("kamera") for r in csv.DictReader(f)}


def row(part: str, brick: str, n: int, view: str = "oben", kam: str | None = None) -> dict:
    r = {"file": f"{part}/{brick}_{n}.jpg", "part": part, "color": "red", "brick_id": brick, "view": view}
    if kam is not None:
        r["kamera"] = kam
    return r


def check(name: str, ok: bool, out: str = "") -> None:
    ergebnisse.append(ok)
    print(("OK      " if ok else "FEHLER  ") + name)
    if not ok:
        print("        " + out.strip().replace("\n", "\n        "))


def kuenstlich(work: Path) -> None:
    print("Teil 1: künstliche Daten")
    alt = [row(p, f"IMG_{p}_{i}", n, v) for p in ("3001", "3002") for i in range(6)
           for n, v in ((1, "oben"), (2, "unten"))]
    write_sorted(work / "sorted", alt)
    code, out = split(work, "--sorted", "sorted", "--out", "split_alt")
    check("frischer Split ohne --previous", code == 0, out)
    alt_test, alt_train = files(work / "split_alt" / "test"), files(work / "split_alt" / "train")

    tfile = sorted(alt_test)[0]
    tpart, tbrick = tfile.split("/")[0], Path(tfile).stem.rsplit("_", 1)[0]
    neu = alt + [row(p, f"IMG_NEU_{p}_{i}", 1, "seite") for p in ("3001", "3002") for i in range(6)]
    neu += [row(tpart, tbrick, 3, "seite")]
    write_sorted(work / "sorted", neu)

    code, out = split(work, "--sorted", "sorted", "--out", "split_ohne", "--previous", "split_alt")
    n_ohne = len(files(work / "split_ohne" / "test")) if code == 0 else 0
    check(f"ohne --test-fest wächst der Test ({len(alt_test)} -> {n_ohne})", n_ohne > len(alt_test), out)

    code, out = split(work, "--sorted", "sorted", "--out", "split_neu", "--previous", "split_alt", "--test-fest")
    train = files(work / "split_neu" / "train") if code == 0 else set()
    test = files(work / "split_neu" / "test") if code == 0 else set()
    check(f"mit --test-fest bleibt der Test gleich ({len(test)} Fotos)", test == alt_test, out)
    check("alte Trainingsfotos bleiben im Training", alt_train <= train, out)
    check("neue Steine landen im Training",
          all(f"{p}/IMG_NEU_{p}_{i}_1.jpg" in train for p in ("3001", "3002") for i in range(6)), out)
    check("neues senkrechtes Foto eines Teststeins wird aussortiert",
          f"{tpart}/{tbrick}_3.jpg" not in train | test, out)

    write_sorted(work / "sorted", neu + [row("3001", "IMG_LEER", 1, "")])
    code, out = split(work, "--sorted", "sorted", "--out", "split_v", "--previous", "split_alt", "--test-fest")
    check("leere Ansicht -> Abbruch", code != 0 and "Ansicht" in out, out)

    write_sorted(work / "sorted", neu, ohne_bild={sorted(alt_train)[0]})
    code, out = split(work, "--sorted", "sorted", "--out", "split_m", "--previous", "split_alt", "--test-fest")
    check("fehlendes Bild -> Abbruch, nichts geschrieben",
          code != 0 and "fehlen" in out and not any((work / "split_m").rglob("*.jpg")), out)

    write_sorted(work / "sorted", [r for r in neu if r["file"] != tfile])
    code, out = split(work, "--sorted", "sorted", "--out", "split_t", "--previous", "split_alt", "--test-fest")
    check("altes Testfoto fehlt -> Abbruch, nichts geschrieben",
          code != 0 and "alte Testfotos" in out and not any((work / "split_t").rglob("*.jpg")), out)

    umbenannt = [dict(r, part="9999", file=r["file"].replace(f"{tpart}/", "9999/"))
                 if r["brick_id"] == tbrick else r for r in neu]
    write_sorted(work / "sorted", umbenannt)
    code, out = split(work, "--sorted", "sorted", "--out", "split_r", "--previous", "split_alt", "--test-fest")
    rtest = files(work / "split_r" / "test") if code == 0 else set()
    check("umbenanntes Teil: Teststein bleibt im Test",
          len(rtest) == len(alt_test) and any(f.startswith("9999/") for f in rtest), out)

    code, out = split(work, "--sorted", "sorted", "--out", "split_p", "--test-fest")
    check("--test-fest ohne --previous -> Fehlermeldung", code != 0 and "--previous" in out, out)

    write_sorted(work / "sorted", neu)
    code, out = split(work, "--sorted", "fehlt", "sorted", "--out", "split_y1", "split_y2",
                      "--previous", "split_alt", "--test-fest")
    check("fehlender sorted-Ordner wird übersprungen", code == 0 and "Übersprungen" in out, out)

    print("\nTeil 1b: Kamera-Experiment (senkrecht/schraeg)")
    # alte Fotos ohne Angabe, dazu: schräges + senkrechtes Foto eines Teststeins, neuer schräger Stein
    kam = neu[:-1] + [row(tpart, tbrick, 4, "oben", "schraeg"), row(tpart, tbrick, 5, "oben", "senkrecht"),
                      row("3001", "IMG_SCHRAEG", 1, "oben", "schraeg")]
    write_sorted(work / "sorted", kam)
    code, out = split(work, "--sorted", "sorted", "--out", "split_k", "--previous", "split_alt", "--test-fest")
    ktest = files(work / "split_k" / "test") if code == 0 else set()
    ktrain = files(work / "split_k" / "train") if code == 0 else set()
    check("schräges Foto eines Teststeins kommt in den Test", f"{tpart}/{tbrick}_4.jpg" in ktest, out)
    check("alter Test bleibt komplett drin (Test = alt + schräg)",
          ktest == alt_test | {f"{tpart}/{tbrick}_4.jpg"}, out)
    check("senkrechtes neues Foto eines Teststeins wird aussortiert", f"{tpart}/{tbrick}_5.jpg" not in ktest | ktrain, out)
    check("neuer schräger Stein landet im Training", "3001/IMG_SCHRAEG_1.jpg" in ktrain, out)
    werte = kamera(work / "split_k" / "train") | kamera(work / "split_k" / "test") if code == 0 else {}
    check("Spalte kamera wird mitgeschrieben, leere Werte = senkrecht",
          werte.get(f"{tpart}/{tbrick}_4.jpg") == "schraeg" and werte.get(sorted(alt_train)[0]) == "senkrecht", out)

    write_sorted(work / "sorted", kam + [row("3001", "IMG_UMLAUT", 1, "oben", "schräg")])
    code, out = split(work, "--sorted", "sorted", "--out", "split_u", "--previous", "split_alt", "--test-fest")
    check("ungültige Kamera (schräg mit ä) -> Abbruch",
          code != 0 and "Kamera" in out and not (work / "split_u").exists(), out)


def echt(work: Path) -> None:
    quelle = next((d for d in (DATA_DIR / "real_small" / "split", DATA_DIR / "real_v2_small" / "split")
                   if (d / "test" / "labels.csv").is_file() and len(files(d / "test")) >= 100), None)
    if quelle is None:
        print("\nTeil 2 übersprungen: kein echter Split mit Testfotos unter data/ gefunden")
        return
    print(f"\nTeil 2: echte Daten aus {quelle}")
    rows = []
    for teil in ("train", "test"):
        with (quelle / teil / "labels.csv").open(newline="") as f:
            rows += [dict(r, teil=teil) for r in csv.DictReader(f)]
    fehlend = [r["file"] for r in rows if not (quelle / r["teil"] / r["file"]).is_file()]
    if fehlend:
        print(f"Teil 2 übersprungen: {len(fehlend)} Bilder fehlen in {quelle} (z. B. {fehlend[0]}).")
        print("Erst den Split aus einem vollständigen sorted-Ordner neu bauen.")
        return
    for r in rows:
        bild, ziel = quelle / r["teil"] / r["file"], work / "echt_sorted" / r["file"]
        ziel.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(bild, ziel)
        except OSError:
            shutil.copy2(bild, ziel)
    with (work / "echt_sorted" / "labels.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    code, out = split(work, "--sorted", "echt_sorted", "--out", "echt_split", "--previous", str(quelle), "--test-fest")
    ok = code == 0 and files(work / "echt_split" / "test") == files(quelle / "test")
    check(f"echter Test bleibt identisch ({len(files(quelle / 'test'))} Fotos)", ok, out)
    ok = code == 0 and files(work / "echt_split" / "train") == files(quelle / "train")
    check(f"echtes Training bleibt identisch ({len(files(quelle / 'train'))} Fotos)", ok, out)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        kuenstlich(work)
        echt(work)
    fehler = ergebnisse.count(False)
    print(f"\n{len(ergebnisse) - fehler} von {len(ergebnisse)} Tests OK")
    sys.exit(1 if fehler else 0)


if __name__ == "__main__":
    main()
