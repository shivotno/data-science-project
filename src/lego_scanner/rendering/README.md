# Rendering: synthetische Trainingsbilder mit Blender

Blender-Skripte für die Renders (`renders_v4_small`, `backgrounds/renders_small.zip` in Sciebo).
Pro Teil entstehen Bilder mit `labels.csv`. Spalten unter anderem: `lage` (oben/seite/unten),
`kamera` (senkrecht/schraeg) und `hintergrund`. `load_renders` liest sie ein.

## Inhalt

| Datei | Zweck |
|---|---|
| `scripts/render_dataset.py` | Hauptskript (Blender-Python, Cycles). Es legt den Stein gezielt hin, reihum je 10 Bilder oben/seite/unten, und rendert 10 Kameraansichten pro Lage. |
| `scripts/render_full.sh` | Verteilt die Teile auf 4 parallele Blender-Prozesse. Fertige Teile werden übersprungen, pro Teil gibt es bis zu 3 Versuche. |
| `scripts/render_liste.sh` | Rendert alle Teile aus `teileliste_v2.txt` (82 Teile, Rebrickable-Nummer = Ordnername). |
| `scripts/fortschritt.sh` | Live-Anzeige mit Fortschritt und Tempo. |
| `scripts/komprimieren.py` | Wandelt PNG in JPEG um (Q90) für die `_small`-Variante. |
| `scripts/contact_sheet.py` | Kontaktabzug zum schnellen Durchsehen. |
| `scripts/download_textures.sh` | Lädt die CC0-Bodentexturen (Poly Haven) nach `scripts/lego/textures/`. Die brauchen nur Läufe mit Hintergründen. |
| `nachtlauf.sh` | Ein Befehl für alles: rendern bis zur Zeitgrenze (Standard 8 h), komprimieren, zippen, nach Sciebo hochladen, PC aus. Unterbefehle `status`, `log` und `stopp`. |
| `nachtlauf-hintergruende.sh` | Wie `nachtlauf.sh`, aber auf Holz, Stoff, Stein, dunklem Untergrund und Mustern. Ziel ist `backgrounds/`. |

## Einrichtung

1. Blender 5.2 LTS (getestet mit 5.2.x, GPU per HIP auf AMD; `LEGO_DEVICE=CPU` geht auch).
2. LDraw-Bibliothek (`complete.zip` von ldraw.org) nach `~/ldraw` entpacken.
3. LDraw-Importer-Add-on [cuddlyogre/ExportLDraw](https://github.com/cuddlyogre/ExportLDraw)
   (`io_scene_ldraw_cuddlyogre`, Tag 2025-10-04-00) ins Blender-Add-on-Verzeichnis legen
   (Linux: `~/.config/blender/5.2/scripts/addons/`).
4. Optional für Hintergründe: `scripts/download_textures.sh`.
5. Kurztest: `cd scripts && blender -b -P render_dataset.py -- /tmp/test 4 ~/ldraw/parts/3001.dat`

Die Ausgabe landet neben den Skripten (`renders/`, `renders_v4/` …) und ist per `.gitignore` ausgeschlossen.

## Hochladen nach Sciebo

`nachtlauf.sh` braucht den Freigabe-Link mit Schreibrecht. Der steht nicht im Repo:
entweder `SCIEBO_LINK=https://…/s/<token>` setzen oder den Link in die Datei `.sciebo-link`
in diesem Ordner schreiben (gitignored). Ohne Link: `HOCHLADEN=0 ./nachtlauf.sh`.
