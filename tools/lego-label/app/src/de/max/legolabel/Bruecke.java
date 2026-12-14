package de.max.legolabel;

import android.content.ContentValues;
import android.net.Uri;
import android.os.StatFs;
import android.provider.MediaStore;
import android.util.Base64;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.regex.Pattern;

/**
 * Was die Oberfläche (assets/web) vom Gerät braucht: Dateien im Datenordner der App,
 * ZIP bauen, zu Sciebo hochladen oder in „Downloads“ ablegen. In JS als window.Native.
 */
public class Bruecke {
    static final Pattern NAME = Pattern.compile("[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*");
    final MainActivity a;
    final File wurzel;

    Bruecke(MainActivity a, File wurzel) {
        this.a = a;
        this.wurzel = wurzel;
    }

    File datei(String name) {
        if (name == null || name.contains("..") || !NAME.matcher(name).matches()) throw new IllegalArgumentException("Name: " + name);
        return new File(wurzel, name);
    }

    @JavascriptInterface
    public String lies(String name) {
        try {
            File f = datei(name);
            if (!f.isFile()) return "";
            return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8);
        } catch (Exception e) {
            return "";
        }
    }

    /** Erst daneben schreiben, dann umbenennen: ein Absturz mittendrin lässt die alte Datei heil. */
    @JavascriptInterface
    public boolean schreib(String name, String text) {
        return ablegen(name, text.getBytes(StandardCharsets.UTF_8));
    }

    @JavascriptInterface
    public boolean speicherBild(String name, String base64) {
        try {
            return ablegen(name, Base64.decode(base64, Base64.DEFAULT));
        } catch (IllegalArgumentException e) {
            return false;
        }
    }

    boolean ablegen(String name, byte[] inhalt) {
        try {
            File f = datei(name);
            File ordner = f.getParentFile();
            if (ordner != null) ordner.mkdirs();
            File neu = new File(f.getPath() + ".neu");
            try (FileOutputStream out = new FileOutputStream(neu)) {
                out.write(inhalt);
                out.getFD().sync();
            }
            Files.move(neu.toPath(), f.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    @JavascriptInterface
    public boolean loesche(String name) {
        try {
            File f = datei(name);
            return !f.exists() || f.delete();
        } catch (Exception e) {
            return false;
        }
    }

    @JavascriptInterface
    public void wach(boolean an) {
        a.runOnUiThread(() -> {
            if (an) a.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            else a.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        });
    }

    @JavascriptInterface
    public String info() {
        try {
            JSONObject o = new JSONObject();
            o.put("version", a.getPackageManager().getPackageInfo(a.getPackageName(), 0).versionName);
            o.put("ordner", wurzel.getPath());
            o.put("freiMB", new StatFs(wurzel.getPath()).getAvailableBytes() / (1 << 20));
            return o.toString();
        } catch (Exception e) {
            return "{}";
        }
    }

    /**
     * auftrag: {name, dateien:[[quelle, ziel]…], ziel:"sciebo"|"downloads"} und dazu
     *   downloads: texte:[[zielImZip, inhalt]…]  → ZIP nach Download/LegoLabel
     *   sciebo:    basis, token, wurzel, sicherung, stempel, tabellen:[{pfad, kopf, raeumt, sortiert, zeilen:[[schlüssel, zeile]…]}]
     * Läuft im Hintergrund; meldet über window.vonNative({art:"export", …}) Fortschritt und Ergebnis.
     */
    @JavascriptInterface
    public void exportiere(String auftrag) {
        new Thread(() -> {
            File zip = null;
            try {
                JSONObject o = new JSONObject(auftrag);
                String name = o.getString("name");
                if (!NAME.matcher(name).matches() || name.contains("/")) throw new IOException("Dateiname ungültig");
                String[][] dateien = paare(o.getJSONArray("dateien"));
                for (String[] d : dateien) datei(d[0]);
                JSONObject fertig = new JSONObject().put("art", "export").put("stand", "fertig").put("name", name);
                if ("downloads".equals(o.getString("ziel"))) {
                    zip = new File(a.getCacheDir(), name);
                    Hochlader.zip(wurzel, zip, dateien, paare(o.getJSONArray("texte")), (e, g) -> fortschritt("packen", e, g));
                    inDownloads(zip, name);
                } else {
                    // Direkt in den Datenordner der Freigabe (real_small): Bilder an ihren Platz, Zeilen an die CSVs
                    for (String[] d : dateien) if (!NAME.matcher(d[1]).matches() || d[1].contains("..")) throw new IOException("Zielname ungültig: " + d[1]);
                    JSONArray tj = o.getJSONArray("tabellen");
                    Hochlader.Tabelle[] tabellen = new Hochlader.Tabelle[tj.length()];
                    for (int i = 0; i < tabellen.length; i++) {
                        JSONObject t = tj.getJSONObject(i);
                        tabellen[i] = new Hochlader.Tabelle(t.getString("pfad"), t.getString("kopf"), t.optBoolean("raeumt"),
                                t.optBoolean("sortiert"), paare(t.getJSONArray("zeilen")));
                    }
                    String bericht = Hochlader.ergaenze(o.getString("basis"), o.getString("token"), o.getString("wurzel"),
                            o.getString("sicherung"), o.getString("stempel"), wurzel, dateien, tabellen, (e, g) -> fortschritt("senden", e, g));
                    fertig.put("bericht", bericht);
                }
                a.anJs(fertig);
            } catch (Exception e) {
                try {
                    String grund = e instanceof java.net.UnknownHostException ? "Kein Internet oder Server nicht gefunden."
                            : e.getMessage() == null ? e.getClass().getSimpleName() : e.getMessage();
                    a.anJs(new JSONObject().put("art", "export").put("stand", "fehler").put("grund", grund));
                } catch (Exception egal) {
                    // JSON aus festen Schlüsseln scheitert nicht
                }
            } finally {
                if (zip != null) zip.delete();
            }
        }, "export").start();
    }

    /**
     * Liest Textdateien aus der Freigabe (für die Train/Test-Zählung): auftrag {id, basis, token, pfade:[…]}.
     * Antwort über window.vonNative({art:"gelesen", id, texte:{pfad: text oder null}} bzw. {…, fehler}).
     */
    @JavascriptInterface
    public void liesFreigabe(String auftrag) {
        new Thread(() -> {
            String id = "";
            try {
                JSONObject o = new JSONObject(auftrag);
                id = o.getString("id");
                JSONArray pfade = o.getJSONArray("pfade");
                JSONObject texte = new JSONObject();
                for (int i = 0; i < pfade.length(); i++) {
                    String p = pfade.getString(i);
                    if (!NAME.matcher(p).matches() || p.contains("..")) throw new IOException("Pfad ungültig: " + p);
                    String t = Hochlader.lies(o.getString("basis"), o.getString("token"), p);
                    texte.put(p, t == null ? JSONObject.NULL : t);
                }
                a.anJs(new JSONObject().put("art", "gelesen").put("id", id).put("texte", texte));
            } catch (Exception e) {
                try {
                    String grund = e instanceof java.net.UnknownHostException ? "Kein Internet oder Server nicht gefunden."
                            : e.getMessage() == null ? e.getClass().getSimpleName() : e.getMessage();
                    a.anJs(new JSONObject().put("art", "gelesen").put("id", id).put("fehler", grund));
                } catch (Exception egal) {
                    // feste Schlüssel
                }
            }
        }, "lesen").start();
    }

    long letzteMeldung;

    void fortschritt(String phase, long erledigt, long gesamt) {
        long jetzt = System.currentTimeMillis();
        if (erledigt < gesamt && jetzt - letzteMeldung < 150) return;
        letzteMeldung = jetzt;
        try {
            a.anJs(new JSONObject().put("art", "export").put("stand", phase).put("erledigt", erledigt).put("gesamt", gesamt));
        } catch (Exception egal) {
            // nur Anzeige
        }
    }

    static String[][] paare(JSONArray liste) throws Exception {
        String[][] p = new String[liste.length()][];
        for (int i = 0; i < p.length; i++) {
            JSONArray e = liste.getJSONArray(i);
            p[i] = new String[]{e.getString(0), e.getString(1)};
        }
        return p;
    }

    void inDownloads(File zip, String name) throws IOException {
        ContentValues w = new ContentValues();
        w.put(MediaStore.Downloads.DISPLAY_NAME, name);
        w.put(MediaStore.Downloads.MIME_TYPE, "application/zip");
        w.put(MediaStore.Downloads.RELATIVE_PATH, "Download/LegoLabel");
        Uri ziel = a.getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, w);
        if (ziel == null) throw new IOException("Konnte in „Downloads“ nichts anlegen.");
        byte[] puffer = new byte[1 << 16];
        try (InputStream in = new FileInputStream(zip); OutputStream out = a.getContentResolver().openOutputStream(ziel)) {
            if (out == null) throw new IOException("Konnte in „Downloads“ nicht schreiben.");
            int n;
            while ((n = in.read(puffer)) > 0) out.write(puffer, 0, n);
        }
    }
}
