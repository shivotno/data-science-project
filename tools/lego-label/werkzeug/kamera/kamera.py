#!/usr/bin/env python3
"""Kamera labeln: zeigt die echten Fotos aus der Sciebo-Freigabe (real_small/sorted) nacheinander,
darunter zwei Knöpfe „senkrecht“ / „schräg“. Ein Klick schreibt den Wert in die Spalte `kamera`
aller labels.csv, in denen das Foto steht (sorted, split/train, split/test) – direkt in Sciebo.

Ablauf beim Schreiben: Klicks sammeln sich kurz und werden gebündelt geschrieben (alle 2 s).
Pro Tabelle: frisch lesen (mit ETag), Spalte kamera notfalls anlegen, Zeile setzen, mit If-Match
zurückschreiben; hat jemand anders (z. B. die Handy-App) dazwischen geschrieben, wird neu gelesen.
Vor der ersten Änderung je Tabelle und Sitzung liegt eine Sicherungskopie in handy-uploads/sicherung/.

Start: ./starten.sh (Server auf 127.0.0.1:8769 + Browser). Zum Testen: KAMERA_DAV=<basis> KAMERA_TOKEN=<token>.
"""
import base64
import csv
import io
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HIER = Path(__file__).resolve().parent
_LINKDATEI = next((d / ".sciebo-link" for d in (HIER, HIER.parents[1]) if (d / ".sciebo-link").exists()), None)
LINK = os.environ.get("SCIEBO_LINK") or (_LINKDATEI.read_text().strip() if _LINKDATEI else "")
if not LINK:
    sys.exit("Sciebo-Link fehlt: SCIEBO_LINK setzen oder in .sciebo-link (lego-label-Ordner) ablegen")
m = re.fullmatch(r"https://([^/]+)/s/([A-Za-z0-9]+)", LINK)
BASIS = os.environ.get("KAMERA_DAV", f"https://{m[1]}/public.php/webdav")
TOKEN = os.environ.get("KAMERA_TOKEN", m[2])
AUTH = {"Authorization": "Basic " + base64.b64encode(f"{TOKEN}:".encode()).decode(), "Accept-Encoding": "identity"}
WURZEL = "real_small"
TABELLEN = ["sorted/labels.csv", "split/train/labels.csv", "split/test/labels.csv"]
SICHERUNG = "handy-uploads/sicherung"
WERTE = {"senkrecht", "schraeg", ""}
SPALTE = "kamera"
PORT = int(os.environ.get("KAMERA_PORT", 8769))
CACHE = HIER / "cache"

offen: dict[str, str] = {}  # file → Wert, noch nicht geschrieben
gesichert: set[str] = set()  # Tabellen mit Sicherungskopie in dieser Sitzung
zustand = {"fehler": "", "geschrieben": 0, "schreibt": False}
sperre = threading.Lock()
STEMPEL = time.strftime("%Y%m%d_%H%M%S")


def url(pfad: str) -> str:
    return f"{BASIS}/{urllib.parse.quote(pfad)}"


def anfrage(methode: str, pfad: str, daten: bytes | None = None, kopf: dict | None = None):
    """→ (status, bytes, etag); 404/412 kommen als Status zurück, andere Fehler als Ausnahme."""
    r = urllib.request.Request(url(pfad), data=daten, method=methode, headers={**AUTH, **(kopf or {})})
    try:
        with urllib.request.urlopen(r, timeout=60) as a:
            return a.status, a.read(), a.headers.get("ETag")
    except urllib.error.HTTPError as e:
        if e.code in (404, 412):
            return e.code, b"", None
        raise RuntimeError(f"{methode} {pfad}: HTTP {e.code}") from None


def lese_tabelle(pfad: str):
    """→ (zeilen als Listen inkl. Kopf, Zeilenende, ETag, Rohbytes) oder None, wenn es sie nicht gibt."""
    status, roh, etag = anfrage("GET", f"{WURZEL}/{pfad}")
    if status == 404:
        return None
    text = roh.decode("utf-8-sig")
    ende = "\r\n" if "\r\n" in text else "\n"
    zeilen = [z for z in csv.reader(io.StringIO(text)) if z]
    return zeilen, ende, etag, roh


def schreibe_tabelle(pfad: str, aenderungen: dict[str, str]) -> int:
    """Setzt kamera für die Dateien in aenderungen; → Zahl geänderter Zeilen."""
    for _ in range(5):
        t = lese_tabelle(pfad)
        if t is None:
            return 0
        zeilen, ende, etag, roh = t
        kopf = zeilen[0]
        if "file" not in kopf:
            raise RuntimeError(f"{pfad}: keine Spalte file")
        if SPALTE not in kopf:
            kopf.append(SPALTE)
        i_file, i_kam = kopf.index("file"), kopf.index(SPALTE)
        n = 0
        for z in zeilen[1:]:
            z.extend([""] * (len(kopf) - len(z)))
            if z[i_file] in aenderungen and z[i_kam] != aenderungen[z[i_file]]:
                z[i_kam] = aenderungen[z[i_file]]
                n += 1
        neu = io.StringIO()
        csv.writer(neu, lineterminator=ende).writerows(zeilen)
        inhalt = neu.getvalue().encode()
        if inhalt == roh:
            return 0
        if pfad not in gesichert:
            name = f"{SICHERUNG}/{STEMPEL}_kamera_{WURZEL}_{pfad.replace('/', '_')}"
            if anfrage("PUT", name, roh, {"Content-Type": "text/csv"})[0] not in (200, 201, 204):
                raise RuntimeError(f"Sicherungskopie von {pfad} ging nicht")
            gesichert.add(pfad)
        status, _, _ = anfrage("PUT", f"{WURZEL}/{pfad}", inhalt,
                               {"Content-Type": "text/csv", **({"If-Match": etag} if etag else {})})
        if status == 412:
            time.sleep(1)
            continue  # jemand war schneller: neu lesen
        return n
    raise RuntimeError(f"{pfad} wird gerade dauernd von woanders geändert")


def schreiber():
    while True:
        time.sleep(2)
        with sperre:
            if not offen:
                continue
            stapel = dict(offen)
            zustand["schreibt"] = True
        try:
            for pfad in TABELLEN:
                schreibe_tabelle(pfad, stapel)
            with sperre:
                for k, v in stapel.items():
                    if offen.get(k) == v:
                        del offen[k]
                zustand["geschrieben"] += len(stapel)
                zustand["fehler"] = ""
        except Exception as e:  # beim nächsten Durchlauf nochmal
            zustand["fehler"] = str(e)
        finally:
            zustand["schreibt"] = False


def liste():
    t = lese_tabelle(TABELLEN[0])
    if t is None:
        raise RuntimeError(f"{WURZEL}/{TABELLEN[0]} fehlt")
    kopf, *zeilen = t[0]
    fotos = []
    for z in zeilen:
        r = dict(zip(kopf, z))
        with sperre:
            kam = offen.get(r["file"], r.get(SPALTE, ""))
        fotos.append({"file": r["file"], "part": r.get("part", ""), "color": r.get("color", ""),
                      "view": r.get("view", ""), "kamera": kam})
    return fotos


class H(BaseHTTPRequestHandler):
    def senden(self, code, daten: bytes, typ="application/json", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(daten)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(daten)

    def json(self, obj, code=200):
        self.senden(code, json.dumps(obj, ensure_ascii=False).encode())

    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        try:
            if p.path == "/":
                self.senden(200, (HIER / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif p.path == "/api/liste":
                self.json(liste())
            elif p.path == "/api/status":
                with sperre:
                    self.json({**zustand, "offen": len(offen)})
            elif p.path.startswith("/bild/"):
                datei = urllib.parse.unquote(p.path[len("/bild/"):])
                if ".." in datei or not re.fullmatch(r"[\w./-]+\.jpe?g", datei):
                    return self.senden(400, b"")
                ziel = CACHE / datei
                if not ziel.exists():
                    status, roh, _ = anfrage("GET", f"{WURZEL}/sorted/{datei}")
                    if status != 200:
                        return self.senden(404, b"")
                    ziel.parent.mkdir(parents=True, exist_ok=True)
                    ziel.write_bytes(roh)
                self.senden(200, ziel.read_bytes(), "image/jpeg", {"Cache-Control": "max-age=86400"})
            else:
                self.senden(404, b"")
        except Exception as e:
            self.json({"fehler": str(e)}, 502)

    def do_POST(self):
        if self.path != "/api/setzen":
            return self.senden(404, b"")
        daten = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if daten.get("kamera") not in WERTE or not daten.get("file"):
            return self.json({"fehler": "ungültig"}, 400)
        with sperre:
            offen[daten["file"]] = daten["kamera"]
        self.json({"ok": True})

    def log_message(self, *a):
        pass


def main():
    threading.Thread(target=schreiber, daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"Kamera labeln: http://127.0.0.1:{PORT}/  (Strg+C beendet, offene Klicks werden vorher gespeichert)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    for _ in range(30):  # offene Klicks noch wegschreiben
        with sperre:
            if not offen and not zustand["schreibt"]:
                break
        time.sleep(1)
    if offen:
        print(f"ACHTUNG: {len(offen)} Klicks nicht gespeichert: {zustand['fehler']}", file=sys.stderr)


if __name__ == "__main__":
    main()
