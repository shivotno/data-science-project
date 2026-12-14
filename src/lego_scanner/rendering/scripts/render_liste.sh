#!/bin/bash
# Renders every part in ../teileliste_v2.txt (folder name = Rebrickable number).
# Usage: ./render_liste.sh <images_per_part> [<name> ...]   (names: only those parts)
set -e
cd "$(dirname "$0")"
IMAGES=$1; shift
ARGS=()
while IFS='|' read -r name file _; do
    name=$(echo "$name" | xargs); file=$(echo "$file" | xargs)
    [[ -z "$name" || "$name" == \#* ]] && continue
    if [ $# -gt 0 ] && [[ ! " $* " == *" $name "* ]]; then continue; fi
    ARGS+=("$HOME/ldraw/parts/$file.dat=$name")
done < ../teileliste_v2.txt
echo "${#ARGS[@]} Teile"
exec ./render_full.sh "$IMAGES" "${ARGS[@]}"
