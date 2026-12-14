#!/bin/bash
# Live progress of a render_full.sh run: one bar per part, overall rate and ETA,
# plus GPU, VRAM, RAM and swap. Refreshes every 5 s, Ctrl-C ends only the display.
# Usage: ./fortschritt.sh [images_per_part=1000] [part_list=../teileliste_top50.txt]
cd "$(dirname "$0")"
IMAGES=${1:-1000}
LIST=${2:-../teileliste_top50.txt}
OUT=${LEGO_OUT:-../renders}
PARTS=($(grep -E '^[0-9a-z]' "$LIST" | cut -d' ' -f1))
TARGET=$(( ${#PARTS[@]} * IMAGES ))
GPU=$(dirname "$(ls /sys/class/drm/card*/device/gpu_busy_percent | head -1)")
HIST=()  # "seconds images" samples of the last minute

bar() {  # bar <done> <total> <width>
    local n=$(( $1 * $3 / $2 )) i s=""
    for ((i = 0; i < $3; i++)); do [ $i -lt $n ] && s+="█" || s+="░"; done
    printf '%s' "$s"
}

while true; do
    done_parts=0; running=(); total=0
    for p in "${PARTS[@]}"; do
        if [ -f "$OUT/$p/labels.csv" ]; then
            done_parts=$((done_parts + 1)); total=$((total + IMAGES))
        elif [ -d "$OUT/$p" ]; then
            n=$(find "$OUT/$p" -maxdepth 1 -name '*.png' | wc -l)
            running+=("$p $n"); total=$((total + n))
        fi
    done
    now=$(date +%s)
    HIST+=("$now $total")
    while [ $(( now - ${HIST[0]%% *} )) -gt 60 ]; do HIST=("${HIST[@]:1}"); done
    span=$(( now - ${HIST[0]%% *} )); made=$(( total - ${HIST[0]##* } ))

    clear
    printf '\e[1mLEGO-Render\e[0m  %s\n\n' "$(date +%H:%M:%S)"
    printf 'Gesamt  %s  %d / %d Bilder (%d%%)\n' "$(bar $total $TARGET 40)" $total $TARGET $(( total * 100 / TARGET ))
    printf 'Teile   %d / %d fertig\n\n' $done_parts ${#PARTS[@]}
    for r in "${running[@]}"; do
        set -- $r
        printf '  %-7s %s  %4d / %d\n' "$1" "$(bar $2 $IMAGES 30)" $2 $IMAGES
    done
    [ ${#running[@]} -eq 0 ] && echo "  (gerade kein Teil in Arbeit)"
    echo
    if [ $made -gt 0 ] && [ $span -gt 0 ]; then
        rest=$(( (TARGET - total) * span / made ))
        printf 'Tempo   %s s/Bild  (%d Bilder/min)   Rest ca. %dh %02dmin  → fertig ~%s\n' \
            "$(echo "scale=2; $span / $made" | bc | sed 's/^\./0./')" $(( made * 60 / span )) \
            $(( rest / 3600 )) $(( rest % 3600 / 60 )) "$(date -d "+$rest sec" +%H:%M)"
    else
        echo "Tempo   (wird gemessen …)"
    fi
    read -r _ tot _ _ _ _ avail < <(free -m | sed -n 2p)
    read -r _ stot sused _ < <(free -m | sed -n 3p)
    printf 'GPU     %3d %%   VRAM %s / %s GB\n' "$(cat $GPU/gpu_busy_percent)" \
        "$(echo "scale=1; $(cat $GPU/mem_info_vram_used) / 1073741824" | bc)" \
        "$(echo "scale=0; $(cat $GPU/mem_info_vram_total) / 1073741824" | bc)"
    printf 'RAM     %s / %s GB belegt   Swap %s / %s GB\n' \
        "$(echo "scale=1; ($tot - $avail) / 1024" | bc)" "$(echo "scale=1; $tot / 1024" | bc)" \
        "$(echo "scale=1; $sused / 1024" | bc | sed 's/^\./0./')" "$(( (stot + 512) / 1024 ))"
    pgrep -x blender > /dev/null || echo -e "\n\e[33mKein Blender aktiv – Lauf fertig oder abgebrochen.\e[0m"
    sleep 5
done
