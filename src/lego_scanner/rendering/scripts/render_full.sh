#!/bin/bash
# Starts a long dataset render without the PC going to sleep. The parts are spread
# round-robin over LEGO_WORKERS parallel workers (default 4): a single process
# leaves the GPU idle about two thirds of the time while it does physics, scene
# sync and Python on the CPU. 4 was measured fastest on the RX 9070 XT
# (0.27 s/image vs 0.72 s); 6 is no faster and fills the 16 GB VRAM.
# Each worker starts a fresh Blender per part, so memory cannot pile up over many
# parts, and parts that already have a labels.csv are skipped (restart = resume).
# Usage: ./render_full.sh <images_per_part> <part.dat>[=<name>] [...]
# Example: ./render_full.sh 500 ~/ldraw/parts/3001.dat ~/ldraw/parts/3023b.dat=3023
# Whole list (teileliste_v2.txt): ./render_liste.sh <images_per_part>
# Output: ../renders/<part>/ (projekte/lego-renders/renders, LEGO_OUT overrides),
# one log per worker in worker_N.log there. Progress: ./fortschritt.sh
set -e
cd "$(dirname "$0")"
if [ -z "$LEGO_INHIBITED" ]; then
    LEGO_INHIBITED=1 exec systemd-inhibit --what=sleep:idle --why="LEGO dataset render" "$0" "$@"
fi
IMAGES=$1; shift
WORKERS=${LEGO_WORKERS:-4}
OUT=${LEGO_OUT:-../renders}
mkdir -p "$OUT"

worker() {
    for part in "$@"; do
        name=${part#*=}
        [ "$name" = "$part" ] && name=$(basename "$part" .dat)
        if [ -f "$OUT/$name/labels.csv" ]; then
            echo "SKIP $name: already done"
            continue
        fi
        # A GPU fault (HIP "Illegal address", seen 2026-12-14) kills only this Blender:
        # retry the part twice with a fresh process, then move on to the next part
        # instead of ending the whole worker (set -e used to do that)
        for try in 1 2 3; do
            rm -rf "${OUT:?}/$name"  # leftovers of an aborted run
            blender -b -P render_dataset.py -- "$OUT" "$IMAGES" "$part" && [ -f "$OUT/$name/labels.csv" ] && break
            echo "FAILED $name (try $try)"
            sleep 20
        done
    done
}

PIDS=()
for ((w = 0; w < WORKERS; w++)); do
    PARTS=()
    for ((i = w; i < $#; i += WORKERS)); do PARTS+=("${@:i+1:1}"); done
    [ ${#PARTS[@]} -eq 0 ] && continue
    echo "worker $w: ${#PARTS[@]} parts"
    worker "${PARTS[@]}" > "$OUT/worker_$w.log" 2>&1 &
    PIDS+=($!)
done
wait "${PIDS[@]}"
echo "done: $(ls "$OUT"/*/labels.csv 2>/dev/null | wc -l) parts in $OUT"
