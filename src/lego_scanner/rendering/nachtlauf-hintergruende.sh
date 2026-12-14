#!/bin/bash
# Nachtlauf mit anderen Hintergründen (Holz, Stoff, Stein/Beton, dunkel, Muster – je Fall reihum):
# rendert nach renders_bg/, lädt backgrounds/renders_small.zip in die Sciebo-Freigabe, dann PC aus.
# Gleiche Befehle wie nachtlauf.sh: [status|log|stopp]
HINTERGRUND=mix exec "$(dirname "$(readlink -f "$0")")/nachtlauf.sh" "$@"
