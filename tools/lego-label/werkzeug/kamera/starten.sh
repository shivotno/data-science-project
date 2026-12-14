#!/bin/bash
# Kamera labeln: Server (nur 127.0.0.1:8769) im Hintergrund + Browser. Läuft er schon, nur Browser.
# Beenden: pkill -f werkzeug/kamera/kamera.py (offene Klicks werden vorher noch gespeichert)
HIER="$(dirname "$(readlink -f "$0")")"
PORT=8769
if ! curl -fs "http://127.0.0.1:$PORT/api/status" -o /dev/null; then
  nohup python3 "$HIER/kamera.py" >"$HIER/kamera.log" 2>&1 &
  for _ in $(seq 30); do curl -fs "http://127.0.0.1:$PORT/api/status" -o /dev/null && break; sleep 0.2; done
fi
exec xdg-open "http://127.0.0.1:$PORT/"
