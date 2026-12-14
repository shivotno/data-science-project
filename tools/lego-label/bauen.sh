#!/usr/bin/env bash
# Baut lego-label.apk ohne Gradle (aapt2 + javac + d8 + apksigner), wie handy/router-remote.
set -euo pipefail
cd "$(dirname "$0")"

SDK=~/Android/Sdk
BT=$SDK/build-tools/34.0.0
JAR=$SDK/platforms/android-34/android.jar
OUT=build

# Vorgabe-Link für neue Installationen aus .sciebo-link (nicht im Repo); ohne Datei leer → in der App eintragen
LINK=$(cat .sciebo-link 2>/dev/null || true)
echo "window.VORGABE_LINK = '${LINK}';" > app/assets/web/vorgabe.js
rm -rf "$OUT" && mkdir -p "$OUT/res" "$OUT/gen" "$OUT/classes" "$OUT/dex"

"$BT/aapt2" compile --dir app/res -o "$OUT/res/res.zip"
"$BT/aapt2" link -I "$JAR" --manifest app/AndroidManifest.xml -A app/assets \
    --java "$OUT/gen" -o "$OUT/roh.apk" "$OUT/res/res.zip"

javac --release 17 -Xlint:-options -cp "$JAR" -d "$OUT/classes" \
    $(find app/src "$OUT/gen" -name '*.java')
"$BT/d8" --min-api 29 --lib "$JAR" --output "$OUT/dex" $(find "$OUT/classes" -name '*.class')

cp "$OUT/roh.apk" "$OUT/unsigniert.apk"
(cd "$OUT/dex" && zip -q ../unsigniert.apk classes.dex)
"$BT/zipalign" -f 4 "$OUT/unsigniert.apk" "$OUT/ausgerichtet.apk"

# Eigener Schlüssel: Updates per `adb install -r` gehen nur mit demselben
if [ ! -f schluessel.jks ]; then
    keytool -genkeypair -keystore schluessel.jks -alias legolabel -keyalg RSA -keysize 2048 \
        -validity 10000 -storepass legolabel -keypass legolabel -dname "CN=Lego Label" >/dev/null
fi
"$BT/apksigner" sign --ks schluessel.jks --ks-pass pass:legolabel \
    --out lego-label.apk "$OUT/ausgerichtet.apk"
echo "fertig: $(pwd)/lego-label.apk"
