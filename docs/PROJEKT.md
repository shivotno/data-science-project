# Lego-Scanner: Projektstand und Anleitung
 
## Was wir bisher gemacht haben
 
1. **Modellwahl:** YOLO26 s, zweistufig: erst Steine finden (Detektor), dann Teil bestimmen (Klassifikator)
2. **Echte Fotos sortiert:** 400 Fotos von 155 Steinen, 17 Teile, mit dem Sortier-Tool. Pro Stein oben/unten oder oben/Seite/unten, alle mit Farbe. Zusätzlich Gruppenfotos mit vielen Steinen (aktueller Stand unter 11.).
3. **Namen angeglichen** an Rebrickable und die Renders:
   - Farben: dark_gray → dark_bluish_gray, light_gray → light_bluish_gray, brown → reddish_brown
   - Teile: 4073 (durchsichtige runde 1×1-Platten, geschlossene Noppe) mit 6141 zusammengelegt
4. **Train/Test-Split pro Stein** (`brick_id`): Alle Fotos eines Steins liegen immer im selben Teil. Pro Teil kommen ca. 30 % der Steine in den Test, mindestens einer. Neue Fotos erweitern den Split, bereits zugeordnete Steine bleiben, wo sie sind. Ergebnis: 276 Fotos (107 Steine) train, 124 Fotos (48 Steine) test, jedes Teil hat Teststeine.
5. **Validierungssatz pro Stein:** `build_datasets` zweigt aus den echten Trainingsfotos einen Validierungssatz ab, ebenfalls pro Stein. Pro Teil ca. 20 % der Steine, mindestens einer. Teile mit weniger als 3 Steinen geben nichts ab (betrifft 3009, 3666, 54200, sie fehlen deshalb in der Validierung). Seed 42. Ergebnis: 222 Fotos (86 Steine) train, 54 Fotos (21 Steine, 14 Teile) val. Der Test bleibt unverändert. Entscheidungen beim Training (Epochen, Varianten) nur anhand von val treffen, das Testset erst am Ende einmal auswerten.
6. **Boxen:** Für jedes Foto wurde automatisch eine Box vorgeschlagen (ohne Schatten) und dann von Hand geprüft oder korrigiert. Alle 400 sind geprüft.
7. **Komprimiert:** Fotos von 3024 px auf 1600 px, 1 GB → 157 MB (Gruppenfotos 51 MB → 8,5 MB).
8. **Renders:** 82 Teile × 300 Bilder = 24 600 Renders, JPEG 1024 px, ca. 600 MB. Alle 17 Teile der echten Fotos sind enthalten. (Ein erster Render-Satz mit 50 Teilen × 1000 Bildern wurde ersetzt.)
9. **Datensätze für den Vergleich** (Stand 07.12., aktueller Datenstand unter 10.):
 
   | Modell | Training | Validierung | Test | Teile zur Auswahl | Zufallstreffer |
   |---|---|---|---|---|---|
   | A | nur echte Fotos (222) | 54 echte Fotos | 124 echte Testfotos | 17 | ca. 6 % |
   | B | nur Renders (24 600) | dieselben 54 | dieselben 124 | 82 | ca. 1,2 % |
   | C | Renders + echte Fotos (24 822) | dieselben 54 | dieselben 124 | 82 | ca. 1,2 % |
 
   C ist das Modell mit allen Steinen. B und C wählen aus deutlich mehr Teilen als A, die Aufgabe ist für sie also schwerer.
10. **Kamerawinkel-Experiment** (Issue #26, Präsentation 17.12.):
    - Frage: Lohnt es sich für die App, mit schrägen Aufnahmen zu trainieren? Wie viel verliert ein Modell nur mit senkrechten Aufnahmen auf schrägen Fotos, und kostet schräges Training etwas auf senkrechten Fotos?
    - Neue Spalte **`kamera`** mit `senkrecht` / `schraeg` (klein, ohne Umlaut). Echte Fotos: von Hand gesetzt; Fotos ohne Eintrag gelten als `senkrecht`. Renders: ab `cam_elevation` 75° `senkrecht`, darunter `schraeg` (fehlt die Spalte, wird der Wert daraus abgeleitet). Andere Werte führen zu einem Fehler.
    - `oben` / `seite` / `unten` beschreibt dagegen die **Lage des Steins** (echte Fotos: Spalte `view`, Renders: Spalte `lage`), nicht den Kamerawinkel.
    - Datenstand 15.12.: 804 sortierte Fotos (475 senkrecht, 329 schräg), Split 444 train / 282 test (128 senkrecht, 154 schräg), daraus val 96 Fotos mit allen 17 Teilen. Schräge und senkrechte Fotos stammen nie vom selben Stein. Renders: 82 Teile × 740 = 60 680 (17 007 senkrecht, 43 673 schräg).
    - Zwei Varianten von C mit gleich vielen Trainingsbildern, damit nur der Kamerawinkel verglichen wird und nicht die Datenmenge:

      | Modell | Training | Validierung | Test |
      |---|---|---|---|
      | C-senkrecht | nur senkrechte Aufnahmen: 17 007 Renders + 233 echte Fotos | 96 echte Fotos | 282 echte Fotos |
      | C-schraeg | gleich viele Bilder pro Teil und Quelle (Render/echt), davon höchstens 50 % schräg: 8 500 + 8 507 Renders, 138 + 95 echte Fotos | dieselben 96 | dieselben 282 |

    - Bewertet wird `best.pt` (beste Epoche auf val). `evaluate_classifier.py` gibt Top-1/Top-5 zusätzlich getrennt nach Kamera aus und speichert pro Testbild die Vorhersage in `vorhersagen.csv` (Grundlage für den McNemar-Test).
    - Ergebnis auf dem Testset (`best.pt`, senkrecht/schräg = Top-1 auf diesen Fotos):

      | Modell | senkrecht (128) | schräg (154) | Top-1 Accuracy | Top-5 Accuracy |
      |---|---|---|---|---|
      | C-senkrecht | 74,2 % | 47,4 % | 59,6 % | 91,8 % |
      | C-schraeg | 82,0 % | 92,9 % | 87,9 % | 99,6 % |
      | C, alle Daten (61 028) | 85,2 % | 95,5 % | 90,8 % | 99,6 % |

      C mit allen Daten gehört nicht zum Vergleich (mehr Bilder), es ist der Stand für die App.
11. **Detektor, Probelauf** (Stufe 1, Issue #38, Stand 23.12., noch nicht fertig):
    - Ziel: auf einem Foto alle Steine finden, je eine Box pro Stein. Eine Klasse („lego“), das Teil bestimmt danach der Klassifikator.
    - Training mit den vorhandenen Bildern aus C-schraeg (17 240, auf jedem genau **ein** Stein), Validierung auf 96 echten Einzelfotos, Test auf Gruppenfotos. Von 24 Gruppenfotos sind bisher 2 vollständig markiert (28 Steine).
    - Zwei Läufe mit je 10 Epochen, einziger Unterschied ist das Mosaik (Ultralytics setzt im Training vier Bilder zu einem zusammen). Standardmäßig ist es in den letzten 10 Epochen aus, im ersten Lauf also die ganze Zeit. Mit `close_mosaic=0` bleibt es an.
    - Ergebnis auf den Gruppenfotos (`best.pt`):

      | Lauf | Precision | Recall | mAP@0.5 | mAP@0.5–0.95 |
      |---|---|---|---|---|
      | ohne Mosaik | 77,1 % | 25,0 % | 20,7 % | 20,4 % |
      | mit Mosaik | 73,4 % | 32,1 % | 31,1 % | 28,2 % |

    - Der Unterschied beim Recall sind 2 von 28 Steinen, also höchstens eine Tendenz.
    - Auf den Einzelfotos (Validierung) findet derselbe Detektor rund 90 % der Steine. In Gruppen zieht er dagegen oft eine große Box um mehrere Steine, weil er im Training nie Steine dicht nebeneinander gesehen hat.
    - Nächster Schritt: Trainingsbilder mit mehreren, auch berührenden Steinen (#37) und mehr markierte Gruppenfotos (#36), dann neu trainieren und auswerten.
 
## Ordner (`data/`, nicht in Git)
 
```
data/
├── renders_small/<teil>/        Renders als JPEG + labels.csv (Box, Farbe, Lage, kamera, cam_elevation …)
├── real/sorted/<teil>/          sortierte Originalfotos, labels.csv, boxes.csv (nur zum Sortieren nötig)
├── real/split/{train,test}/     Split der Originalfotos
├── real_small/                  dasselbe auf 1600 px (sorted inkl. boxes.csv, split, gruppen)
└── datasets/modell_{a,b,c,c_senkrecht,c_schraeg}/
    ├── detect/                  Stufe 1: images/, labels/ (YOLO-Format), data.yaml; test = Gruppenfotos
    └── classify/                Stufe 2: {train,val,test}/<teil>/ ausgeschnittene Steine (224 px)
```
 
Für Training und Auswertung reichen `renders_small` und `real_small`.
 
## Anleitung
 
**Einrichten (einmalig):** [uv](https://docs.astral.sh/uv/) installieren, dann im Projektordner:
 
```bash
uv sync
```
 
Daten aus der Cloud herunterladen und so ablegen wie oben unter `data/`.
 
**Sortier-Tool** (echte Fotos Teilen zuordnen, Boxen prüfen):
 
```bash
uv run streamlit run app/sortier_tool.py
```
 
Danach öffnet sich http://localhost:8501.
 
- **Seite „sortier tool“:** neue Fotos liegen in `data/real/unsorted`.
  1. Die Fotos desselben Steins anhaken.
  2. Optional eine Farbe wählen.
  3. Das Teil anklicken. Die Kacheln zeigen jedes Teil von oben und, falls vorhanden, von der Seite.
  - Neue Teile und Farben kann man über die aufklappbaren Felder anlegen. „Rückgängig“ legt den letzten Stein zurück.
  - Das Ergebnis landet in `data/real/sorted/<teil>/` und in `labels.csv`.
  - Die Spalte `kamera` setzt das Tool noch nicht. Neue Fotos stehen danach ohne Eintrag in `labels.csv` und gelten als `senkrecht`. Schräge Fotos müssen in `labels.csv` von Hand auf `schraeg` gesetzt werden.
- **Seite „Boxen markieren“:** Die Box-Vorschläge seitenweise prüfen. Passt alles, „Alle passen“ klicken. Passt eine Box nicht, „Korrigieren“ klicken und mit der Maus ein Rechteck ziehen. Gespeichert wird in `data/real/sorted/boxes.csv`, relativ zur Bildgröße, also auch gültig für die verkleinerten Fotos.
- **Seite „Gruppen markieren“** (Testdaten für den Detektor, #36): mehrere Boxen pro Foto, Standardordner `data/real_small/gruppen`.
  1. Teil und Farbe oben auswählen (bleiben für die nächste Box stehen). Wer die Nummer nicht kennt: „Teil mit Bild wählen“ zeigt alle Teile als Kacheln, ein Klick übernimmt das Teil. Ein kleines Bild neben dem Feld zeigt das gewählte Teil zur Kontrolle.
  2. Im Bild ein Rechteck um einen Stein ziehen, „Box hinzufügen“.
  - Schneller: „Boxen vorschlagen“ setzt automatisch Boxen um noch nicht markierte Steine (ohne Teil). Die Auswahl springt dann zur ersten Box ohne Teil, ein Ausschnitt zeigt den Stein vergrößert. Teil/Farbe wählen, „Teil/Farbe übernehmen“, es geht automatisch zur nächsten. Falsche Vorschläge mit „Box löschen“ oder am Ende „Alle ohne Teil löschen“ entfernen.
  - Die Vorschläge kommen vom vortrainierten Segmentierungsmodell **FastSAM-s** (Ultralytics, ohne eigenes Training), gefiltert gegen Noppen, Schatten und Steingruppen. Test an 3 markierten Fotos: 49 von 50 Steinen gefunden, keine falschen Boxen (Filter an diesen Fotos eingestellt, also eher optimistisch). Das Modell liegt in `data/hilfsmodelle/FastSAM-s.pt` (nicht in `models/`, damit die App es nicht für einen Klassifikator hält) und wird beim ersten Klick automatisch heruntergeladen (ca. 23 MB). Ist es nicht verfügbar, nutzt der Knopf die einfache Bildverarbeitung.
  3. Korrigieren:
     - „↶ Letzte Box entfernen“ nimmt die zuletzt gesetzte Box wieder weg.
     - Unter „Box bearbeiten“ eine Box wählen (wird im Bild gelb markiert). Dann: neues Rechteck ziehen und „Position ersetzen“, Teil/Farbe oben ändern und „Teil/Farbe übernehmen“, oder „Box löschen“.
     - Alternativ in der Tabelle unter dem Bild Teil und Farbe ändern oder Boxen löschen (Zeile anhaken, Papierkorb), danach „Änderungen speichern“.
  4. Ist jeder Stein markiert, „Foto vollständig markiert“ anhaken.
  - Gespeichert wird in `gruppen/boxes.csv` (eine Zeile pro Stein: `file, x_min, y_min, x_max, y_max, part, color`, relativ zur Bildgröße) und `gruppen/fertig.csv` (vollständig markierte Fotos).
  - Passt das Bild nicht ins Fenster, links die Anzeigegröße verkleinern.
 
**Komprimieren** (legt immer einen neuen Ordner an, die Originale bleiben; fertige Bilder werden übersprungen):
 
```bash
uv run python -m lego_scanner.preprocessing.compress data/real/sorted data/real_small/sorted --max-size 1600
```
 
**Train/Test-Split erweitern** (nach neuen Fotos; alter Split vorher umbenennen, seine Zuordnung bleibt erhalten):
 
```bash
mv data/real/split data/real/split_alt
mv data/real_small/split data/real_small/split_alt
uv run python -m lego_scanner.preprocessing.split --previous data/real_small/split_alt
```
 
Wer nur `real_small` hat (ohne den großen Ordner `data/real`):
 
```bash
mv data/real_small/split data/real_small/split_alt
uv run python -m lego_scanner.preprocessing.split --sorted data/real_small/sorted --out data/real_small/split --previous data/real_small/split_alt
```

**Testset festhalten** (für den Vergleich C-senkrecht/C-schraeg): mit `--test-fest` bleiben alle alten Testfotos aus `--previous` im Test (124), alle neuen Steine kommen ins Training. Neue Fotos von Steinen, die schon im Test liegen:

- `kamera=schraeg` → kommen in den Test (der Stein war nie im Training, also kein Leakage)
- `kamera=senkrecht` → werden aussortiert, damit der senkrechte Test gleich bleibt

Die Spalte `kamera` (`senkrecht`/`schraeg`, ohne ä) wird in den Split mitgeschrieben. Leere Werte gelten als `senkrecht` (alle Fotos vor dem Kamera-Experiment). Das Skript prüft vor dem Schreiben, dass jedes Foto eine gültige Ansicht (oben/seite/unten) und Kamera hat, alle Bilder da sind und kein altes Testfoto fehlt, und bricht sonst ab. Selbsttest: `uv run python tests/split_selbsttest.py`.

```bash
mv data/real_small/split data/real_small/split_alt
uv run python -m lego_scanner.preprocessing.split --sorted data/real_small/sorted --out data/real_small/split --previous data/real_small/split_alt --test-fest
```
 
**Datensätze bauen** (A, B, C, C-senkrecht, C-schraeg; dauert mit allen Renders einige Minuten; einen vorhandenen Ordner `data/datasets` vorher umbenennen oder löschen):
 
```bash
uv run python -m lego_scanner.preprocessing.build_datasets
```
 
- Gleiche Bilder werden per Hardlink geteilt und belegen kaum zusätzlichen Platz.
- Den Ordner `data/datasets` nicht in die Cloud hochladen. Jede Person baut ihn selbst, weil in `data.yaml` lokale Pfade stehen.
- Der Klassifikator nutzt `classify/val` automatisch zur Validierung. Der Detektor (`detect/data.yaml`) nutzt dieselben Validierungsfotos als ganze Bilder.
- Test des Detektors sind die Gruppenfotos aus `data/real_small/gruppen` (änderbar mit `--gruppen`). Übernommen werden nur Fotos, die im Tool als „vollständig markiert“ angehakt sind (`fertig.csv`). Ohne `fertig.csv` hat der Detektor keinen Test, das Skript meldet das nicht.
- Am Anfang stehen die Bildzahlen pro Kamera für C, C-senkrecht und C-schraeg. C-senkrecht und C-schraeg müssen gleich viele Bilder haben.
- `--renders` muss auf den Ordner zeigen, in dem die Teile-Ordner liegen. Findet das Skript dort keine `labels.csv`, bricht es ab.
 
**Klassifikator trainieren** (`--modell a|b|c|c_senkrecht|c_schraeg`, liest aus `data/datasets/modell_<x>/classify`, Ergebnis in `runs/classify/modell_<x>`):
 
```bash
uv run python -m lego_scanner.training.train --modell c_schraeg
```
 
Existiert der Run-Ordner schon, legt Ultralytics `modell_<x>2` an. Alten Ordner vorher umbenennen.
 
**Klassifikator auswerten** (auf dem Testset, mit `best.pt`):
 
```bash
uv run python -m lego_scanner.training.evaluate_classifier --modell c_schraeg --gewichte runs/classify/modell_c_schraeg/weights/best.pt
```
 
- Ausgabe: Zahl der Testbilder, Top-1, Top-5, Macro-Recall, dazu Top-1/Top-5 getrennt nach `senkrecht` und `schraeg`.
- In `runs/classify/modell_<x>_test/` liegen die Konfusionsmatrix und `vorhersagen.csv` (eine Zeile pro Testbild: `file, part, kamera, vorhersage, top1_richtig, top5_richtig`). Beide Modelle werden auf denselben Bildern getestet, die Dateien lassen sich also über `file` zusammenführen (McNemar-Test).
- Das Skript prüft, ob die selbst gezählte Top-1 mit der von Ultralytics übereinstimmt, und bricht sonst ab.

**Zwei Modelle vergleichen (McNemar-Test)** (getrennt nach senkrecht/schräg; Eingabe sind die `vorhersagen.csv` aus `evaluate_classifier.py`, zuerst Modell A, dann Modell B):

```bash
uv run python -m lego_scanner.training.mcnemar pfad/zu/modell_a/vorhersagen.csv pfad/zu/modell_b/vorhersagen.csv
```

Ausgabe pro Kamerawinkel: Top-1 beider Modelle, b (nur A richtig), c (nur B richtig) und der p-Wert des exakten McNemar-Tests. Unter 0,05 ist der Unterschied signifikant. Die Namen in der Ausgabe sind standardmäßig C-senkrecht (A) und C-schraeg (B), änderbar mit `--name-a` und `--name-b`.

**Detektor trainieren** (liest `data/datasets/modell_<x>/detect/data.yaml`, Ergebnis in `runs/detect/detektor_<x>`; 10 Epochen mit C-schraeg dauern auf einer RTX 4070 SUPER ca. 25 Minuten):

```bash
uv run python -m lego_scanner.training.train_detector --modell c_schraeg
```

**Detektor auswerten** (auf den markierten Gruppenfotos, mit `best.pt`):

```bash
uv run python -m lego_scanner.training.evaluate_detector --modell c_schraeg --gewichte runs/detect/detektor_c_schraeg/weights/best.pt
```

- Precision: Anteil der Boxen, die wirklich ein Stein sind. Recall: Anteil der Steine, die gefunden wurden. mAP@0.5 fasst beides zusammen, eine Box zählt ab 50 % Überlappung (IoU) als Treffer.
- Ultralytics gibt Precision und Recall bei der Konfidenz mit dem besten F1-Wert an.
- Grafiken und Beispielbilder liegen in `runs/detect/<lauf>_test/`.
 
**Code:**
 
| Datei | Inhalt |
|---|---|
| `src/lego_scanner/preprocessing/sorting.py` | Logik des Sortier-Tools: Fotos verschieben, `labels.csv`, Rückgängig |
| `src/lego_scanner/preprocessing/boxes.py` | Box-Vorschlag (Farbe, Helligkeit und Kanten gegenüber dem weißen Papier, ohne Schatten) und `boxes.csv` |
| `src/lego_scanner/preprocessing/compress.py` | Komprimieren |
| `src/lego_scanner/preprocessing/split.py` | Train/Test-Split pro Stein |
| `src/lego_scanner/preprocessing/build_datasets.py` | Ordner für Modell A/B/C, C-senkrecht und C-schraeg, inkl. Validierungssatz pro Stein (`split_val`), Gruppenfotos als Detektor-Test (`write_group_test`), Filter und Angleichen nach Kamera (`filter_kamera`, `balance_kamera`) |
| `src/lego_scanner/training/train.py` | Training des Klassifikators, gemeinsame Einstellungen `SETTINGS` (nur in Absprache ändern) |
| `src/lego_scanner/training/evaluate_classifier.py` | Auswertung des Klassifikators auf dem Testset, nach Kamera getrennt, `vorhersagen.csv` |
| `src/lego_scanner/training/train_detector.py` | Training des Detektors, eigene `SETTINGS` |
| `src/lego_scanner/training/evaluate_detector.py` | Auswertung des Detektors auf den Gruppenfotos |
| `app/sortier_tool.py` | Oberfläche Sortieren |
| `app/pages/Boxen_markieren.py` | Oberfläche Boxen |
| `src/lego_scanner/preprocessing/group_boxes.py` | Mehrere Boxen pro Gruppenfoto lesen und speichern (`gruppen/boxes.csv`, `fertig.csv`) |
| `src/lego_scanner/preprocessing/segment_boxes.py` | Box-Vorschläge für Gruppenfotos mit FastSAM (inkl. Filter) |
| `app/pages/Gruppen_markieren.py` | Oberfläche Gruppenfotos markieren |
| `app/vorschaubilder.csv` | Pro Teil ein von Hand gewähltes Render, das den Stein von oben zeigt (Beispielbild im Tool, falls es kein eigenes Foto „oben“ gibt) |
| `src/lego_scanner/training/mcnemar.py` | McNemar-Test: zwei Modelle Bild für Bild vergleichen, getrennt nach Kamerawinkel |
 
## Einsatz von KI
 
Wir haben **Claude** (Anthropic, Modell Opus 5.5) über Claude Code in der Claude-Desktop-App genutzt.
 
**Wofür:**
- **Beratung:** Modellwahl und Vergleich der YOLO-Varianten, Kompression, Aufbau des fairen A/B/C-Vergleichs (Split pro Stein, gemeinsamer Testdatensatz), Validierungssatz
- **Code:** Sortier-Tool, Box-Seite mit automatischen Vorschlägen, Kompressions-, Split- und Datensatz-Skripte, Angleichung der Farb- und Teilenamen, Funktion `split_val` für den Validierungssatz. Beim Kamerawinkel-Experiment: Einbau von `filter_kamera` / `balance_kamera` in `build_datasets`, Teile von `vorhersagen()` in `evaluate_classifier.py`. Beim Detektor: Anleitung und Vorschläge für einzelne Codezeilen, der Abschnitt in dieser Doku.
- **Prüfen:** Daten gezählt und abgeglichen (z. B. Teile und Farben in Fotos vs. Renders, Ansichten pro Stein, Kamerawerte und Boxen der neuen Fotos und Renders), Box-Vorschläge an allen Fotos angesehen, alles erst an Kopien getestet.
 
**Warum:** Damit wir die Werkzeuge rund um die Daten schnell bauen konnten und mehr Zeit für Datenerhebung und Auswertung bleibt.
 
**Was von uns kam:**
- alle Fotos, die Renders und alle Zuordnungen (Teil, Farbe, Ansicht)
- die Prüfung bzw. Korrektur aller Boxen
- die inhaltlichen Entscheidungen: Testumgebung, Teilenummern, Vergleich A/B/C, Regeln für den Validierungssatz, Umstellung von Seitenlage auf Kamerawinkel, Spalte `kamera` und 75°-Grenze, Bewertung mit `best.pt`
 
**Wie geprüft:** Jede Änderung wurde an Testkopien ausprobiert, bevor sie auf unsere Daten angewendet wurde. Die Ergebnisse (Boxen, Ausschnitte, Zählungen) haben wir stichprobenartig angesehen.
 