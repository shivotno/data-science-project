"""Wo Daten, Renders und LDraw liegen.

Standard ist der Aufbau im Repo: tools/lego-label neben tools/rendering, data/ im Hauptordner des Repos,
LDraw-Bibliothek unter ~/ldraw. Abweichend per Umgebungsvariable oder in .lego-pfade neben dieser Datei
(eine Zeile NAME=Pfad pro Eintrag, ~ erlaubt; lokal, kommt nicht ins Repo):

    LEGO_DATEN=~/irgendwo/data
    LEGO_RENDERING=~/irgendwo/rendering
    LDRAW=~/ldraw
"""
import os
from pathlib import Path

APP = Path(__file__).resolve().parent
_DATEI = APP / ".lego-pfade"
_LOKAL = {}
if _DATEI.exists():
    for zeile in _DATEI.read_text().splitlines():
        name, gleich, wert = zeile.partition("=")
        if gleich and not name.lstrip().startswith("#"):
            _LOKAL[name.strip()] = wert.strip()


def pfad(name, standard):
    wert = os.environ.get(name) or _LOKAL.get(name)
    return Path(wert).expanduser() if wert else Path(standard).expanduser()


DATEN = pfad("LEGO_DATEN", APP.parents[1] / "data")
RENDERING = pfad("LEGO_RENDERING", APP.parent / "rendering")
LDRAW = pfad("LDRAW", "~/ldraw")
