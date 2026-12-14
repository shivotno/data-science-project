#!/bin/bash
# Downloads CC0 surface textures from Poly Haven (https://polyhaven.com) for the
# render floors: color, normal and roughness map, about 400 MB in total.
# Textures covering a large area (>= 600 mm, e.g. wood veneers) are loaded in 4k,
# otherwise they get blurry next to a 32 mm brick; small ones (fabrics) in 2k.
# Usage: ./download_textures.sh   (already downloaded textures are skipped)
set -u
D="$(dirname "$0")/lego/textures"
mkdir -p "$D"
TEXTURES="oak_veneer_01 american_walnut_veneer kitchen_wood plywood lacquered_cherry_wood
grey_oak_veneer_01 ash_veneer rough_linen denim_fabric_03 leather_white jersey_melange
hessian_230 scuffed_cement plastered_wall_04 concrete_floor_worn_001 granite_tile"

for t in $TEXTURES; do
    if [ -f "$D/$t/rough.jpg" ]; then echo "skip $t"; continue; fi
    echo "loading $t"
    json=""
    for try in 1 2 3; do json=$(curl -sf "https://api.polyhaven.com/files/$t") && break; sleep 3; done
    [ -z "$json" ] && { echo "FAILED $t"; continue; }
    size_mm=$(curl -sf "https://api.polyhaven.com/info/$t" |
        python3 -I -c "import json,sys; print(json.load(sys.stdin)['dimensions'][0])")
    [ -z "$size_mm" ] && { echo "FAILED $t"; continue; }
    res=$(python3 -I -c "print('4k' if float('$size_mm') >= 600 else '2k')")
    mkdir -p "$D/$t.part"
    echo "$size_mm" > "$D/$t.part/size_mm.txt"
    ok=1
    for m in Diffuse:diff nor_gl:nor Rough:rough; do
        url=$(echo "$json" | python3 -I -c "import json,sys; print(json.load(sys.stdin)['${m%%:*}']['$res']['jpg']['url'])")
        curl -sfL --retry 3 -o "$D/$t.part/${m##*:}.jpg" "$url" || ok=0
    done
    if [ $ok = 1 ]; then rm -rf "${D:?}/$t"; mv "$D/$t.part" "$D/$t"; else echo "FAILED $t"; rm -rf "$D/$t.part"; fi
done
echo "Textures from Poly Haven (https://polyhaven.com), license CC0." > "$D/LICENSE.txt"
echo "done: $(ls -d "$D"/*/ 2>/dev/null | wc -l) textures in $D"
