#!/bin/bash
# Nachtlauf: alle Teile aus teileliste_v2.txt neu rendern (mit Spalte "lage"),
# als JPEG komprimieren, als renders_v4_small.zip in die Sciebo-Freigabe hochladen,
# danach den PC ausschalten.
#
#   ./nachtlauf.sh            startet den Lauf im Hintergrund (Terminal darf zu)
#   ./nachtlauf.sh status     Fortschrittsanzeige (Strg+C beendet nur die Anzeige)
#   ./nachtlauf.sh log        Protokoll ansehen
#   ./nachtlauf.sh stopp      Lauf abbrechen (PC bleibt an)
#
# Ablauf beim Rendern: erst BILDER pro Teil (Standard 650). Danach misst das Skript das
# Tempo und hängt so lange Runden mit weiteren Bildern pro Teil an (eigener Zufall,
# Nummerierung geht weiter), bis GESAMT (Standard 8h) minus 30 min fürs Hochladen um ist.
# Notbremse: 15 min nach diesem Zeitpunkt wird das Rendern abgebrochen, unfertige Teile
# einer Runde fallen dann weg.
# Zum Testen per Umgebung: NACHTLAUF_DIR, ZIEL, BILDER, GESAMT, NACHARBEIT,
# AUSSCHALTEN=0 (PC bleibt an), HOCHLADEN=0 (kein Upload).
# Abgebrochen? Einfach neu starten: fertige Teile werden übersprungen.
set -uo pipefail
HIER=$(cd "$(dirname "$0")" && pwd)
# HINTERGRUND=mix (bzw. nachtlauf-hintergruende.sh): Lauf mit Holz/Stoff/Stein/dunkel/Muster statt weißem Papier,
# eigener Ordner und Ziel backgrounds/ in Sciebo
HINTERGRUND=${HINTERGRUND:-white_paper}
if [ "$HINTERGRUND" = mix ]; then
    OUT=${NACHTLAUF_DIR:-$HIER/renders_bg}
    ZIEL=${ZIEL:-backgrounds/renders_small.zip}
    # Textur-Böden machen die JPEGs ~8x größer (≈ 200 KB): mehr Zeit fürs Hochladen einplanen
    NACHARBEIT=${NACHARBEIT:-60m}
else
    OUT=${NACHTLAUF_DIR:-$HIER/renders_v4}
fi
KLEIN="$OUT-small"
ZIP="$OUT-small.zip"
ZIEL=${ZIEL:-renders_v4_small.zip}  # Name in Sciebo
LOG="$OUT/nachtlauf.log"
BILDER=${BILDER:-650}
GESAMT=${GESAMT:-8h}
NACHARBEIT=${NACHARBEIT:-30m}  # Komprimieren, Zip, Hochladen, Ausschalten
SCIEBO="https://fh-dortmund.sciebo.de/public.php/webdav"
# Token = letzter Teil des Freigabe-Links (Schreibrecht, deshalb nicht im Repo): SCIEBO_LINK oder Datei .sciebo-link
LINK=${SCIEBO_LINK:-$(cat "$HIER/.sciebo-link" 2>/dev/null || true)}
TOKEN=${LINK##*/s/}
if [ "${1:-}" = start ] && [ "${HOCHLADEN:-1}" = 1 ] && [ -z "$TOKEN" ]; then
    echo "Sciebo-Link fehlt: SCIEBO_LINK setzen oder in $HIER/.sciebo-link ablegen (oder HOCHLADEN=0)"; exit 1
fi
UNIT=lego-nachtlauf

case "${1:-}" in
    status)
        read -r dir n < "$OUT/.runde" 2>/dev/null || { dir=$OUT; n=$BILDER; }
        LEGO_OUT="$dir" exec "$HIER/scripts/fortschritt.sh" "$n" "$HIER/teileliste_v2.txt" ;;
    log) exec less +F "$LOG" ;;
    # Blender läuft als Snap in einer eigenen systemd-Scope, stirbt also nicht mit der Unit: per Muster beenden
    stopp) systemctl --user stop "$UNIT"; pkill -f "render_dataset.py -- $HIER/"; echo "gestoppt"; exit ;;
    lauf) ;;  # intern: der eigentliche Lauf
    "")
        if systemctl --user is-active -q "$UNIT"; then
            echo "Läuft schon. Fortschritt: $0 status"; exit 1
        fi
        systemctl --user reset-failed "$UNIT" 2>/dev/null
        mkdir -p "$OUT"; touch "$OUT/.trackerignore"  # GNOME-Suche fernhalten
        systemd-run --user --unit="$UNIT" --collect -E BILDER="$BILDER" -E GESAMT="$GESAMT" -E NACHARBEIT="$NACHARBEIT" \
            -E AUSSCHALTEN="${AUSSCHALTEN:-1}" -E HOCHLADEN="${HOCHLADEN:-1}" -E PATH="$PATH" \
            -E NACHTLAUF_DIR="$OUT" -E ZIEL="$ZIEL" -E HINTERGRUND="$HINTERGRUND" -E MIN_NACHSCHLAG="${MIN_NACHSCHLAG:-30}" \
            systemd-inhibit --what=sleep:idle --why="LEGO-Nachtlauf" "$HIER/nachtlauf.sh" lauf >/dev/null || exit 1
        echo "Nachtlauf gestartet: erst $BILDER Bilder × $(grep -cE '^[0-9a-z]' "$HIER/teileliste_v2.txt") Teile, dann Nachschlag bis $GESAMT."
        [ "${AUSSCHALTEN:-1}" = 1 ] && echo "Danach wird hochgeladen und der PC geht aus."
        echo "Terminal darf zu, Bildschirme dürfen aus. Nur nicht abmelden."
        echo "Fortschritt: $0 status    Protokoll: $0 log    Abbrechen: $0 stopp"
        if [ -t 1 ]; then  # im Terminal gleich die Anzeige zeigen
            echo "Gleich kommt die Fortschrittsanzeige. Strg+C oder Terminal zu beendet nur die Anzeige, der Lauf geht weiter."
            sleep 15; exec "$0" status
        fi
        exit ;;
    *) sed -n 2,15p "$0"; exit 1 ;;
esac

exec >>"$LOG" 2>&1
log() { echo "[$(date '+%d.%m. %H:%M:%S')] $*"; }
fertig() {
    log "$1"
    if [ "${AUSSCHALTEN:-1}" = 1 ]; then
        log "PC wird in 60 s ausgeschaltet (abbrechen: systemctl --user stop $UNIT)"
        sleep 60
        systemctl poweroff || log "Ausschalten hat nicht geklappt"
    fi
    exit 0
}

sekunden() { systemd-analyze timespan "$1" | awk '/μs:/{print int($2/1000000)}'; }
START_ZEIT=$(date +%s)
RENDER_ENDE=$(( START_ZEIT + $(sekunden "$GESAMT") - $(sekunden "$NACHARBEIT") ))
NOTBREMSE=$(( RENDER_ENDE + 900 ))
log "=== Start: erst $BILDER Bilder pro Teil, Rendern bis $(date -d @$RENDER_ENDE '+%H:%M'), Notbremse $(date -d @$NOTBREMSE '+%H:%M') ==="
export LEGO_INHIBITED=1
fertige_bilder() { cat "$OUT"/*/labels.csv 2>/dev/null | grep -c '\.png,'; }

# Eine Runde rendern: runde <ordner> <bilder_pro_teil> <startnummer>
# (eigene Prozessgruppe, damit die Notbremse alles erwischt)
runde() {
    echo "$1 $2" > "$OUT/.runde"
    LEGO_OUT="$1" LEGO_START="$3" LEGO_HINTERGRUND="$HINTERGRUND" setsid "$HIER/scripts/render_liste.sh" "$2" >>"$OUT/render.log" 2>&1 &
    local pgid=$!
    while kill -0 "$pgid" 2>/dev/null; do
        if [ "$(date +%s)" -ge "$NOTBREMSE" ]; then
            log "Notbremse: Rendern abgebrochen, nehme die fertigen Teile"
            kill -TERM -- "-$pgid"; sleep 10; kill -KILL -- "-$pgid" 2>/dev/null
            break
        fi
        sleep 30
    done
    wait "$pgid" 2>/dev/null
}

# Runde 1
vorher=$(fertige_bilder); t0=$(date +%s)
runde "$OUT" "$BILDER" 0
TEILE=$(ls "$OUT"/*/labels.csv 2>/dev/null | wc -l)
log "Runde 1 vorbei: $TEILE Teile, $(fertige_bilder) Bilder"
[ "$TEILE" -eq 0 ] && fertig "Keine fertigen Teile, nichts hochgeladen"

# Nachschlag-Runden, solange die Zeit reicht
nr=1; naechster=$BILDER
while :; do
    neu=$(( $(fertige_bilder) - vorher )); dauer=$(( $(date +%s) - t0 ))
    rest=$(( RENDER_ENDE - $(date +%s) ))
    [ "$neu" -gt 0 ] || break
    # Bilder pro Teil, die in 90 % der Restzeit passen, auf 10er abgerundet
    n=$(python3 -c "print(int($rest * 0.9 / ($dauer / $neu) / $TEILE) // 10 * 10)")
    log "Tempo $(python3 -c "print(f'{$dauer / $neu:.3f}')") s/Bild, noch $((rest / 60)) min → Nachschlag $n Bilder pro Teil"
    [ "$n" -ge "${MIN_NACHSCHLAG:-30}" ] || break
    nr=$((nr + 1)); dir="$OUT/_runde_$nr"
    rm -rf "$dir"; mkdir -p "$dir"
    vorher=$(fertige_bilder); t0=$(date +%s)
    runde "$dir" "$n" "$naechster"
    # Fertige Teile der Runde einsortieren (Bilder + Zeilen an labels.csv anhängen)
    python3 - "$dir" "$OUT" <<'PY'
import csv, shutil, sys
from pathlib import Path
src, dst = Path(sys.argv[1]), Path(sys.argv[2])
for labels in sorted(src.glob("*/labels.csv")):
    ziel = dst / labels.parent.name / "labels.csv"
    if not ziel.exists():
        continue
    rows = list(csv.DictReader(labels.open(newline="")))
    for r in rows:
        shutil.move(labels.parent / r["file"], ziel.parent / r["file"])
    with ziel.open(newline="") as f:
        felder = csv.DictReader(f).fieldnames
    with ziel.open("a", newline="") as f:
        csv.DictWriter(f, fieldnames=felder, extrasaction="ignore").writerows(rows)
PY
    rm -rf "$dir"
    log "Runde $nr vorbei: jetzt $(fertige_bilder) Bilder"
    naechster=$((naechster + n))
    [ "$(date +%s)" -ge "$NOTBREMSE" ] && break
done
echo "$OUT $naechster" > "$OUT/.runde"
TEILE=$(ls "$OUT"/*/labels.csv 2>/dev/null | wc -l)
log "Rendern vorbei: $TEILE Teile, $(fertige_bilder) Bilder"

# 2. Komprimieren (JPEG Q90 wie compress.py im Projekt) und zippen: renders_small/<teil>/...
log "Komprimiere …"
rm -rf "$KLEIN" "$ZIP"; mkdir -p "$KLEIN"; touch "$KLEIN/.trackerignore"  # GNOME-Suche fernhalten
python3 "$HIER/scripts/komprimieren.py" "$OUT" "$KLEIN/renders_small" | tail -1
BILDZAHL=$(find "$KLEIN/renders_small" -name '*.jpg' | wc -l)
(cd "$KLEIN" && zip -q -0 -r "$ZIP" renders_small) || fertig "zip fehlgeschlagen"
GROESSE=$(stat -c %s "$ZIP")
log "Zip: $BILDZAHL Bilder, $((GROESSE / 1024 / 1024)) MB"

# 3. Hochladen (bis zu 3 Versuche, Größe danach prüfen)
[ "${HOCHLADEN:-1}" = 1 ] || fertig "Hochladen abgeschaltet, Zip liegt in $ZIP"
remote_groesse() {
    curl -s -u "$TOKEN:" -X PROPFIND -H 'Depth: 0' "$SCIEBO/$1" | grep -o '<d:getcontentlength>[0-9]*' | grep -o '[0-9]*$'
}
# Unterordner im Ziel (backgrounds/) anlegen; 405 = gibt es schon
if [[ "$ZIEL" == */* ]]; then
    curl -s -o /dev/null -u "$TOKEN:" -X MKCOL "$SCIEBO/${ZIEL%/*}"
fi
# Über 3 GB gleich in Stücken (ein einzelner PUT dieser Größe ist zu wackelig)
[ "$GROESSE" -gt 3000000000 ] && versuche="" || versuche="1 2 3"
for versuch in $versuche; do
    log "Lade hoch (Versuch $versuch) …"
    code=$(curl -s -o /dev/null -w '%{http_code}' --retry 2 -u "$TOKEN:" -T "$ZIP" "$SCIEBO/$ZIEL")
    if [ "$(remote_groesse "$ZIEL")" = "$GROESSE" ]; then
        fertig "Fertig: $ZIEL in Sciebo ($((GROESSE / 1024 / 1024)) MB, $BILDZAHL Bilder, $TEILE Teile)"
    fi
    log "Upload nicht vollständig (HTTP $code)"
    sleep 60
done

# Notlösung: in 400-MB-Stücken (zusammensetzen: cat renders_v4_small.zip.* > renders_v4_small.zip)
log "Lade stattdessen in Stücken hoch …"
rm -rf "$HIER/zip-teile"; mkdir -p "$HIER/zip-teile"
split -b 400M -d -a 2 "$ZIP" "$HIER/zip-teile/${ZIEL##*/}."
for teil in "$HIER"/zip-teile/*; do
    name=$(basename "$teil"); [[ "$ZIEL" == */* ]] && name="${ZIEL%/*}/$name"
    for versuch in 1 2 3; do
        curl -s -o /dev/null --retry 2 -u "$TOKEN:" -T "$teil" "$SCIEBO/$name"
        [ "$(remote_groesse "$name")" = "$(stat -c %s "$teil")" ] && break
        [ $versuch = 3 ] && fertig "Upload von $name fehlgeschlagen, Zip liegt in $ZIP"
    done
    log "  $name hochgeladen"
done
fertig "Fertig in Stücken: $ZIEL.00 … (mit cat zusammensetzen)"
