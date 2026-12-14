#!/usr/bin/env bash
# Rendert die Vorschaubilder aller Teile aus alle-teile.tsv nach _vorschau-roh/ (PNG, 288 px, durchsichtiger Grund).
# Läuft mit mehreren Blender-Prozessen, überspringt Vorhandenes, ist also jederzeit fortsetzbar.
# Aufruf: ./vorschau-alle.sh [Prozesse]   – danach: python3 teilebilder.py
set -u
cd "$(dirname "$0")"
N=${1:-6}
mkdir -p _vorschau-roh
arbeiter() {
    while :; do
        rest=$(blender -b -P vorschau-rendern.py -- alle-teile.tsv _vorschau-roh "$1" "$N" 250 2>&1 | grep -a "VORSCHAU rest" | awk '{print $3}')
        [ "${rest:-0}" -gt 0 ] || break
    done
}
for i in $(seq 0 $((N - 1))); do arbeiter "$i" & done
wait
echo "fertig: $(ls _vorschau-roh/*.png | wc -l) Bilder, $(ls _vorschau-roh/*.fehler 2>/dev/null | wc -l) Fehler"
