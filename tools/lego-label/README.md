# Lego Label (Galaxy S26 Ultra)

Eigene Android-App fürs FH-Projekt Lego-Scanner (Repo `data-science-project`, dort unter `tools/lego-label`): **echte Fotos aufnehmen und
gleich am Handy labeln** – Teil, Farbe, Ansicht und Bounding-Box – und als ZIP im Format des Projekts in die
gemeinsame Sciebo-Freigabe laden.

## Was die App kann
- **Einzelstein:** Teil (7.599 Teile mit Vorschaubild: die 82 Projektteile der Liste v2 vorn, dazu alle unbedruckten
  LDraw-Teile über die Suche) und Farbe wählen, dann
  `oben · seite · unten` durchknipsen. Nach jedem Foto schlägt die App die Box vor; passt sie, ein Tipp auf
  „Passt ✓“. Nach `unten` ist der Stein fertig, der nächste Stein desselben Teils kann sofort folgen.
  Die Zahl an der Teilekachel zeigt, wie viele Steine davon schon aufgenommen sind.
- **Gruppenfoto:** viele Steine auf einem Foto. Boxen werden vorgeschlagen (nach Farbe getrennt); Box antippen →
  Teil und Farbe wählen. **Pinsel** an: jede angetippte Box bekommt das zuletzt gewählte Teil.
  „Teilen“ halbiert eine Box, die zwei Steine erwischt hat. Unbekannte Steine: „Unbekanntes Teil“ (`_unklar`).
- **Box-Editor:** öffnet eng auf die vorgeschlagene Box gezoomt. Kanten an beliebiger Stelle ihrer Länge ziehen
  (Ecken nur, wenn man sie genau trifft), Box verschieben, im Freien neu aufziehen; zwei Finger zoomen und
  verschieben das Bild; beim Ziehen zeigt eine Lupe die Stelle der Kante, an der der Finger ist.
- **Lampe:** Glühbirnen-Knopf unten rechts im Sucher schaltet die LED als Dauerlicht (nur bei Kameras, die eine haben; einen einzelnen
  Blitz beim Auslösen gibt es über den Browser-Teil nicht). Bleibt an, bis man sie ausschaltet oder die Kamera verlässt.
- **Galerie:** vorhandene Fotos holen – auf der Startseite als Gruppenfotos, im Einzelstein-Modus über „Galerie“.
- **Übersicht:** alles ansehen, Boxen/Ansicht/Teil korrigieren, löschen.
- **Hochladen:** ergänzt den Datenordner `real_small/` in der Sciebo-Freigabe **direkt**: Fotos nach
  `real_small/sorted/<teil>/` bzw. `real_small/gruppen/`, Zeilen an `sorted/labels.csv`, `sorted/boxes.csv` und
  `gruppen/boxes.csv`. Danach ist der Ordner auf Sciebo vollständig – kein Einsortieren am PC mehr.
  Sicherungen: Vor jeder Änderung geht eine Kopie der alten CSV nach `handy-uploads/sicherung/<Zeit>_…csv`; eine CSV
  wird nur überschrieben, wenn sie seit dem Lesen unverändert ist (If-Match, sonst neu lesen); Bilder werden nie
  überschrieben; fremde Zeilen bleiben unangetastet (Zeilenenden wie in der Datei). Kommt ein Foto korrigiert nochmal
  (andere Box, anderes Teil), ersetzt die App nur ihre eigenen Zeilen (`LL_…`) und räumt ihr Bild im alten Teile-Ordner weg.
  Fotos über 1600 px werden vor dem Hochladen verkleinert. Löschen am Handy löscht nichts in der Freigabe.
  Nach dem Hochladen am PC nur noch: `real_small` von Sciebo holen, `split` (mit `--previous`, damit der bisherige
  Testdatensatz bleibt) und `build_datasets`.
- **Als ZIP in Downloads** (`Download/LegoLabel/`): derselbe Inhalt als Datei, für den Weg ohne Sciebo (`einsortieren.py`).

## Format (in der Freigabe und im ZIP)
```
sorted/<teil>/LL_<datum>_<zeit>_<n>.jpg     wie data/real/sorted
sorted/labels.csv    file,part,color,brick_id,view      (brick_id = Name des ersten Fotos des Steins)
sorted/boxes.csv     file,x_min,y_min,x_max,y_max,status  (relativ 0..1, status „ok“ = am Handy geprüft)
gruppen/LL_….jpg
gruppen/boxes.csv    file,x_min,y_min,x_max,y_max,part,color   (eine Zeile pro Stein – neu, gab es bisher nicht)
```
Fotos aus der App sind quadratisch (Bildmitte des Kamerabilds), importierte behalten ihr Seitenverhältnis.
**Verkleinern** (Hochladen → Fotos, Standard an) ist das `compress`-Skript des Projekts, nur schon beim Speichern:
längste Seite 1600 px, JPEG 90 – die Fotos sind damit fertig für `data/real_small`. Aus: volle Auflösung (bis 2400 px,
am S26 2160 px) für `data/real`. Der Schalter gilt für neue Fotos; `info.json` im ZIP nennt die größte Bildseite.

## Am PC einsortieren
Pfade (Daten, Renders, LDraw) stehen in `pfade.py`: Standard ist der Repo-Aufbau (`data/` im Repo, `tools/rendering`,
`~/ldraw`), abweichend per `LEGO_DATEN`/`LEGO_RENDERING`/`LDRAW` oder lokal in `.lego-pfade` (nicht im Repo).

```bash
./einsortieren.py --probe     # zeigen, was käme
./einsortieren.py             # neue ZIPs aus der Freigabe → data/real_small (verkleinerte
                              # Fotos, ≤ 1600 px) oder data/real (volle Auflösung, auch bei gemischten ZIPs)
./einsortieren.py x.zip       # lokales ZIP
```
Hängt an `labels.csv`/`boxes.csv` an, legt nichts doppelt an (merkt sich die ZIPs in `.lego-label-zips.txt` im Zielordner);
kommt ein Foto korrigiert nochmal, gewinnt die neuere Fassung. Bei verkleinerten Fotos entfällt `compress`; sonst danach wie gewohnt `compress`, dann `build_datasets`
(das seine `boxes.csv` standardmäßig in `data/real/sorted` sucht → bei real_small `--boxes data/real_small/sorted`).
Die Gruppen-`boxes.csv` wertet `build_datasets.py` noch nicht aus.

## Bauen & installieren
```bash
./bauen.sh                        # aapt2 + javac + d8 + apksigner, kein Gradle
adb install -r lego-label.apk
```
`schluessel.jks` (Passwort `legolabel`) signiert die App; Updates per `adb install -r` nur damit.

## Aufbau
- `app/src/…/MainActivity.java` – WebView-Hülle. Die Oberfläche lädt unter `https://appassets.androidplatform.net/`,
  geht aber nie ins Netz: Die App beantwortet alles selbst (Seite aus dem APK, `/daten/…` aus dem Datenordner).
  https ist nötig, weil die Kamera nur „sicheren“ Seiten gegeben wird.
- `Bruecke.java` – `window.Native`: Dateien im Datenordner, ZIP, Upload, Downloads.
- `Hochlader.java` – ZIP + WebDAV-Upload ohne Android-Klassen (am PC testbar). MKCOL läuft von Hand über einen
  Socket, weil `HttpURLConnection` die Methode nicht kennt.
- Gestaltung nach dem Redesign in Claude Design (Canvas „Lego Label – App-Redesign“, 2026-11-30): dunkel, Lego-Gelb als
  Akzent, Grün = geprüft; Farben als Variablen oben in `stil.css`, Icons als Strich-SVGs in `app.js` (`IKONEN`), Schrift Inter
  liegt im APK (`schrift/Inter.woff2`, aus Blender), Überschriften ebenfalls Inter, Nummern in Systemmono.
- `app/assets/web/` – Oberfläche: `app.js` (Abläufe), `editor.js` (Box-Editor), `boxen.js` (Box-Vorschläge),
  `teile.json`/`farben.json`/`teile/*.webp` – erzeugt in drei Schritten (zusammen ca. 15 Minuten):
  `werkzeug/alle-teile-liste.py` (Liste aus der LDraw-Bibliothek `~/ldraw`: echte Teile und Baugruppen ohne Aufdruck;
  bedruckte Varianten, Sticker, Unterteile, Aliase bleiben draußen), `werkzeug/vorschau-alle.sh` (Blender/Eevee,
  `vorschau-rendern.py`: Noppen oben, schräg von vorn-oben, formatfüllend; unter vier Blickrichtungen die mit den
  meisten sichtbaren Einzelheiten; Zwischenbilder in `werkzeug/_vorschau-roh/`, ca. 460 MB, danach löschbar) und
  `werkzeug/teilebilder.py` (144-px-WebP, zusammen knapp 10 MB).
  Teile außerhalb der Projektliste heißen wie ihre LDraw-Datei; das weicht vereinzelt von Rebrickable ab (Buchstaben-Endung).
- Daten am Handy: `/sdcard/Android/data/de.max.legolabel/files/` – `db.json` (Zustand), `bilder/`, `klein/`.
  Notfalls komplett per `adb pull` zu retten.

## Testen (am PC, ohne Handy)
```bash
python3 test/boxen_pruefen.py     # Box-Vorschlag gegen die 400 geprüften Boxen (IoU) + Gruppenfotos nach test/aus/
mkdir -p /tmp/ll-test && (cd /tmp/ll-test && npm init -y && npm i playwright && npx playwright install chromium)
python3 test/testvideo.py <foto.jpg> /tmp/ll-test/stein.y4m       # Kamerabild für den Test
node test/oberflaeche.mjs         # fährt die ganze Oberfläche durch, Screenshots nach test/aus/
```
`test/HochladerTest.java` + `test/webdav_attrappe.py` prüfen ZIP und Upload gegen einen lokalen WebDAV-Ersatz.
Im Browser ersetzt `app.js` das Gerät (Dateien im Arbeitsspeicher, Upload wird nur protokolliert).

## Wissenswert
- Box-Vorschlag für Einzelsteine: ein kleines Faltungsnetz (`boxnetz.bin`/`.json`, 2,6 MB, läuft in `boxen.js` ohne
  Bibliothek, ca. 100 ms am PC). Es hat gelernt, was Stein und was Schatten ist: erst grob übers ganze Bild, dann ein
  zweiter Blick auf den Ausschnitt um den Stein. Ohne Netz (Datei fehlt) nimmt die App den alten Weg (`einzelnAlt`,
  Nachbau von `suggest_box` aus dem Projekt). Gemessen an 173 geprüften Fotos, die das Netz beim Testtraining nicht
  gesehen hat (2026-12-01): IoU Mittel 0,89 statt 0,87, Box gut (IoU ≥ 0,8) bei 89 % statt 83 %, Totalausfälle
  (< 0,6) 1 statt 11; weiße und hellgraue Steine bleiben am schwächsten. Erwartet helles Papier als Untergrund.
- Box-Netz neu trainieren (`werkzeug/boxnetz/`, GPU über ROCm in `.venv-gpu`, ca. 12 s pro Epoche):
  `daten.py` (Renders aus `tools/rendering` + geprüfte echte Fotos → `daten/`), `training.py --epochen 90 --alles
  --breite 24,48,72,96,128 --versteckt 192 --aus netz.pt` (ohne `--alles` bleiben 173 echte Fotos zum Messen draußen),
  `export.py netz.pt` → `app/assets/web/`. Die venvs sind groß (`.venv` 5 GB CPU, `.venv-gpu` 14 GB), bei Platznot löschbar.
- Gruppenfotos: Steine, die sich berühren und dieselbe Farbe haben, landen in einer Box (→ „Teilen“). Schwarze,
  graue und weiße Steine trifft der Vorschlag schlechter als bunte. Am besten mit etwas Abstand legen.
- Die Kamera kommt aus dem Browser-Teil (getUserMedia), nicht aus der Samsung-Kamera-App: Videobild statt Foto-Pipeline,
  Autofokus durchgehend, kein Tippen zum Scharfstellen, kein Zoom. Am S26 Ultra gemessen (2026-11-30): Android bietet
  zwei Rückkameras an – `camera 0` = Hauptkamera (24 mm, scharf ab 10 cm) und `camera 2` = Ultraweitwinkel (13 mm, ab 5 cm) –
  plus zwei Frontkameras; die Telelinsen nicht. Bild 2160×2880, also 2160 px im Quadrat. Ohne Vorgabe nähme Android das
  Ultraweitwinkel, deshalb wählt die App die Rückkamera mit der kleinsten Nummer. Name und Auflösung stehen unten links
  im Sucher, ⟲ wechselt (wird gemerkt). Mit der Hauptkamera in 10 cm Abstand ist der Bildausschnitt gut 11 cm breit.
- Am Handy untersuchen: `node test/am-handy.mjs '<JavaScript>'` führt Code in der laufenden App aus (WebView-Debugging
  über USB ist dafür eingeschaltet; ohne USB-Debugging am Handy kommt da niemand ran).
- d8 34 stürzt bei anonymen Klassen aus javac 25 ab → keine anonymen Klassen (Lambdas gehen).
- Der Freigabe-Link (Sciebo, mit Schreibrecht) steht **nicht im Code**, sondern in `.sciebo-link` (eine Zeile, nicht
  im Repo) oder in der Umgebungsvariable `SCIEBO_LINK`. `bauen.sh` schreibt ihn als Vorgabe in `vorgabe.js` (ohne Datei
  bleibt er leer und wird in der App unter Hochladen eingetragen); `einsortieren.py` und `werkzeug/kamera` lesen ihn
  von dort. Wer den Link hat, kann in die Freigabe schreiben – also nicht committen.

## Spalte `kamera` (seit 14.12.2026)

`labels.csv` hat eine sechste Spalte `kamera`: `senkrecht` (Kamera von oben) oder `schraeg` (ohne ä, weil das Projekt
CSVs ohne Encoding öffnet; unter Windows würde sonst „Ã¤“ daraus). Leer = noch nicht gelabelt.

- **Handy-App:** Auf der Fotoseite (Einzelstein) unter den Ansichten der Umschalter *Kamera senkrecht / schräg*; gilt für
  alle folgenden Fotos und bleibt gespeichert. In der Übersicht lässt sich der Wert pro Foto nachträglich ändern.
  Der Hochlader verträgt ältere Tabellen ohne die Spalte und füllt deren Zeilen leer auf.
- **Vorhandene Fotos am PC:** `werkzeug/kamera/starten.sh` → Browser mit Foto + Knöpfen (Tasten 1/2, Pfeile).
  Schreibt gebündelt alle 2 s in `real_small/sorted`, `split/train` und `split/test` (mit ETag, Sicherungskopie
  pro Sitzung in `handy-uploads/sicherung/`). Beenden: `pkill -f werkzeug/kamera/kamera.py`.
- **Renders:** `render_dataset.py` setzt `kamera` selbst (`senkrecht` ab 75° Kamerahöhe, `LEGO_CAM_SENKRECHT`).

## Hintergründe und Testdaten (seit 14.12.2026, App 0.7)

- **Hintergrund:** Auf der Fotoseite unter Kamera der Knopf *Hintergrund* (weißes Papier, Holz, Dunkel, Stoff,
  Stein/Beton, Muster, Sonstiges; Werte wie die Renders: `white_paper`, `wood`, `dark`, `fabric`, `stone`, `pattern`,
  `other`). Gilt ab dem nächsten Stein. Weißes Papier → wie bisher nach `real_small/`, alles andere nach
  `backgrounds/real/` (gleicher Aufbau: `sorted/`, `split/`, dazu Spalte `hintergrund` in labels.csv).
- **Testdaten:** Beim Hochladen bekommt jeder neue Stein (alle Fotos zusammen) `train` oder `test` und landet
  zusätzlich in `split/<train|test>/` samt labels.csv – so wie `split.py` es anlegt; ein späteres
  `split.py --previous` behält die Zuordnung. Ausgewählt wird nicht zufällig: Die App liest die vorhandenen
  `split/*/labels.csv` und nimmt jeweils, was die Test-Anteile von Teil, Farbe, Ansicht, Kamera und Hintergrund
  näher an 30 % bringt (wie `split.py`). Der erste Stein eines Teils geht immer ins Training.
  Steine, die vor 0.7 hochgeladen wurden, bekommen keinen Split (split = „alt“).
- „Als ZIP in Downloads“ nimmt nur die Fotos auf weißem Papier mit.
