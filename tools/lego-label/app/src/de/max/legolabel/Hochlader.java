package de.max.legolabel;

import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.Socket;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.zip.Deflater;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

/**
 * ZIP bauen und in eine öffentliche Nextcloud-Freigabe (Sciebo) hochladen.
 * Bewusst ohne Android-Klassen, damit sich das am PC testen lässt (test/HochladerTest.java).
 *
 * Freigabe: https://<host>/s/<token> → WebDAV unter https://<host>/public.php/webdav/,
 * Anmeldung Basic mit <token> als Name und leerem Passwort.
 */
public final class Hochlader {
    public interface Fortschritt {
        void melde(long erledigt, long gesamt);
    }

    private Hochlader() {
    }

    /** dateien: {Quelle relativ zu wurzel, Pfad im ZIP}; texte: {Pfad im ZIP, Inhalt}. */
    public static void zip(File wurzel, File ziel, String[][] dateien, String[][] texte, Fortschritt f) throws IOException {
        long gesamt = 0, erledigt = 0;
        for (String[] d : dateien) gesamt += new File(wurzel, d[0]).length();
        byte[] puffer = new byte[1 << 16];
        try (ZipOutputStream z = new ZipOutputStream(new BufferedOutputStream(new FileOutputStream(ziel)))) {
            z.setLevel(Deflater.NO_COMPRESSION);   // JPEGs werden nicht kleiner
            for (String[] t : texte) {
                z.putNextEntry(new ZipEntry(t[0]));
                z.write(t[1].getBytes(StandardCharsets.UTF_8));
                z.closeEntry();
            }
            for (String[] d : dateien) {
                File quelle = new File(wurzel, d[0]);
                if (!quelle.isFile()) throw new IOException("Foto fehlt: " + d[0]);
                z.putNextEntry(new ZipEntry(d[1]));
                try (InputStream in = new FileInputStream(quelle)) {
                    int n;
                    while ((n = in.read(puffer)) > 0) {
                        z.write(puffer, 0, n);
                        erledigt += n;
                        if (f != null) f.melde(erledigt, gesamt);
                    }
                }
                z.closeEntry();
            }
        }
    }

    /** Lädt die Datei nach <basis>/<ordner>/<name>; legt den Ordner an, überschreibt nie etwas. */
    public static void lade(String basis, String token, String ordner, File datei, String name, Fortschritt f) throws IOException {
        String auth = "Basic " + Base64.getEncoder().encodeToString((token + ":").getBytes(StandardCharsets.UTF_8));
        String wurzel = basis.endsWith("/") ? basis.substring(0, basis.length() - 1) : basis;
        String pfad = wurzel;
        if (ordner != null && !ordner.isEmpty()) {
            pfad = wurzel + "/" + ordner;
            int code = mkcol(new URL(pfad), auth);
            // 201 = angelegt, 405 = gibt es schon
            if (code == 401 || code == 403) throw new IOException("Die Freigabe erlaubt kein Hochladen (HTTP " + code + ").");
            if (code == 404) throw new IOException("Freigabe nicht gefunden – stimmt der Link? (HTTP 404)");
            if (code != 201 && code != 405) throw new IOException("Ordner „" + ordner + "“ ließ sich nicht anlegen (HTTP " + code + ").");
        }
        HttpURLConnection c = (HttpURLConnection) new URL(pfad + "/" + name).openConnection();
        try {
            c.setRequestMethod("PUT");
            c.setConnectTimeout(20000);
            c.setReadTimeout(120000);
            c.setDoOutput(true);
            c.setRequestProperty("Authorization", auth);
            c.setRequestProperty("Content-Type", "application/zip");
            c.setRequestProperty("If-None-Match", "*");   // nichts Vorhandenes überschreiben
            long gesamt = datei.length(), erledigt = 0;
            c.setFixedLengthStreamingMode(gesamt);
            byte[] puffer = new byte[1 << 16];
            try (InputStream in = new FileInputStream(datei); OutputStream out = c.getOutputStream()) {
                int n;
                while ((n = in.read(puffer)) > 0) {
                    out.write(puffer, 0, n);
                    erledigt += n;
                    if (f != null) f.melde(erledigt, gesamt);
                }
            }
            int code = c.getResponseCode();
            if (code == 412) throw new IOException("Im Drive liegt schon eine Datei mit diesem Namen.");
            if (code == 507) throw new IOException("Der Drive ist voll (HTTP 507).");
            if (code == 401 || code == 403) throw new IOException("Die Freigabe erlaubt kein Hochladen (HTTP " + code + ").");
            if (code != 201 && code != 204) throw new IOException("Hochladen abgelehnt (HTTP " + code + ").");
        } finally {
            c.disconnect();
        }
    }

    /** Eine CSV in der Freigabe, an die Zeilen angehängt werden. */
    public static final class Tabelle {
        public final String pfad, kopf;      // relativ zum Wurzelordner, z. B. sorted/labels.csv; erwartete Kopfzeile
        public final boolean raeumt;         // Foto zieht in einen anderen Teile-Ordner um → altes Bild in der Freigabe löschen
        public final boolean sortiert;       // Zeilen nach der ersten Spalte ordnen (boxes.csv des Projekts ist so)
        public final String[][] zeilen;      // {Schlüssel = erste Spalte (Bildpfad), ganze CSV-Zeile}

        public Tabelle(String pfad, String kopf, boolean raeumt, boolean sortiert, String[][] zeilen) {
            this.pfad = pfad;
            this.kopf = kopf;
            this.raeumt = raeumt;
            this.sortiert = sortiert;
            this.zeilen = zeilen;
        }
    }

    static String auth(String token) {
        return "Basic " + Base64.getEncoder().encodeToString((token + ":").getBytes(StandardCharsets.UTF_8));
    }

    static String name(String pfad) {
        return pfad.substring(pfad.lastIndexOf('/') + 1);
    }

    static HttpURLConnection oeffne(String url, String methode, String auth) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setRequestMethod(methode);
        c.setConnectTimeout(20000);
        c.setReadTimeout(120000);
        c.setRequestProperty("Authorization", auth);
        c.setRequestProperty("Accept-Encoding", "identity");   // sonst hängt der Server „-gzip“ an den ETag
        return c;
    }

    /** PUT. bedingung: {Kopfname, Wert} oder null. Liefert den HTTP-Status. */
    static int put(String url, String auth, byte[] inhalt, String art, String[] bedingung) throws IOException {
        HttpURLConnection c = oeffne(url, "PUT", auth);
        try {
            c.setDoOutput(true);
            c.setRequestProperty("Content-Type", art);
            if (bedingung != null) c.setRequestProperty(bedingung[0], bedingung[1]);
            c.setFixedLengthStreamingMode(inhalt.length);
            try (OutputStream out = c.getOutputStream()) {
                out.write(inhalt);
            }
            return c.getResponseCode();
        } finally {
            c.disconnect();
        }
    }

    static void pruefe(int code, String was) throws IOException {
        if (code == 401 || code == 403) throw new IOException("Die Freigabe erlaubt das nicht (HTTP " + code + "): " + was);
        if (code == 507) throw new IOException("Der Drive ist voll (HTTP 507).");
        if (code != 200 && code != 201 && code != 204) throw new IOException(was + " abgelehnt (HTTP " + code + ").");
    }

    /**
     * Ergänzt einen Datenordner der Freigabe direkt (z. B. real_small): Bilder an ihren Platz, Zeilen an die CSVs.
     * Sicher gegen gleichzeitige Änderungen: Eine CSV wird nur überschrieben, wenn sie seit dem Lesen unverändert ist
     * (If-Match), sonst neu gelesen. Vorher geht eine Kopie des alten Stands nach <sicherung>/. Bilder werden nie
     * überschrieben; die Bilder kommen zuerst, damit keine Zeile auf ein fehlendes Bild zeigt.
     * dateien: {Quelle relativ zu lokal, Ziel relativ zu wurzel}. Liefert eine kurze Zusammenfassung.
     */
    public static String ergaenze(String basis, String token, String wurzel, String sicherung, String stempel, File lokal,
                                  String[][] dateien, Tabelle[] tabellen, Fortschritt f) throws IOException {
        String auth = auth(token);
        String b = basis.endsWith("/") ? basis.substring(0, basis.length() - 1) : basis;
        String ziel = b + "/" + wurzel;

        // Ordner anlegen, von oben nach unten (405 = gibt es schon)
        java.util.TreeSet<String> ordner = new java.util.TreeSet<>();
        java.util.List<String> pfade = new java.util.ArrayList<>();
        for (String[] d : dateien) pfade.add(wurzel + "/" + d[1]);
        for (Tabelle t : tabellen) pfade.add(wurzel + "/" + t.pfad);
        pfade.add(sicherung + "/x");
        for (String p : pfade) for (int i = p.indexOf('/'); i > 0; i = p.indexOf('/', i + 1)) ordner.add(p.substring(0, i));
        for (String o : ordner) {
            int code = mkcol(new URL(b + "/" + o), auth);
            if (code == 404) throw new IOException("Freigabe nicht gefunden – stimmt der Link? (HTTP 404)");
            if (code != 201 && code != 405) pruefe(code, "Ordner " + o);
        }

        long gesamt = 0, erledigt = 0;
        for (String[] d : dateien) gesamt += new File(lokal, d[0]).length();
        int neu = 0;
        for (String[] d : dateien) {
            File quelle = new File(lokal, d[0]);
            if (!quelle.isFile()) throw new IOException("Foto fehlt: " + d[0]);
            byte[] inhalt = java.nio.file.Files.readAllBytes(quelle.toPath());
            int code = put(ziel + "/" + d[1], auth, inhalt, "image/jpeg", new String[]{"If-None-Match", "*"});
            if (code != 412) {   // 412 = liegt schon dort (früher hochgeladen, jetzt nur neu beschriftet)
                pruefe(code, "Foto " + name(d[1]));
                neu++;
            }
            erledigt += inhalt.length;
            if (f != null) f.melde(erledigt, gesamt);
        }

        int zeilen = 0;
        for (Tabelle t : tabellen) {
            if (t.zeilen.length == 0) continue;
            zeilen += t.zeilen.length;
            schreibeTabelle(b, ziel, auth, sicherung, stempel, t);
        }
        return neu + " neue Fotos, " + zeilen + " Zeilen in " + wurzel;
    }

    /** Liest eine Textdatei aus der Freigabe; null, wenn es sie (noch) nicht gibt. */
    public static String lies(String basis, String token, String pfad) throws IOException {
        String b = basis.endsWith("/") ? basis.substring(0, basis.length() - 1) : basis;
        HttpURLConnection c = oeffne(b + "/" + pfad, "GET", auth(token));
        try {
            int code = c.getResponseCode();
            if (code == 404) return null;
            pruefe(code, "Lesen von " + pfad);
            try (InputStream in = c.getInputStream()) {
                java.io.ByteArrayOutputStream puffer = new java.io.ByteArrayOutputStream();
                byte[] stueck = new byte[1 << 16];
                int n;
                while ((n = in.read(stueck)) > 0) puffer.write(stueck, 0, n);
                return puffer.toString(StandardCharsets.UTF_8.name());
            }
        } finally {
            c.disconnect();
        }
    }

    static void schreibeTabelle(String b, String ziel, String auth, String sicherung, String stempel, Tabelle t) throws IOException {
        String url = ziel + "/" + t.pfad;
        java.util.Set<String> neueNamen = new java.util.HashSet<>(), neueSchluessel = new java.util.HashSet<>();
        for (String[] z : t.zeilen) {
            neueNamen.add(name(z[0]));
            neueSchluessel.add(z[0]);
        }
        for (int versuch = 0; versuch < 5; versuch++) {
            byte[] alt = null;
            String etag = null;
            HttpURLConnection c = oeffne(url, "GET", auth);
            try {
                int code = c.getResponseCode();
                if (code == 200) {
                    etag = c.getHeaderField("ETag");
                    try (InputStream in = c.getInputStream()) {
                        java.io.ByteArrayOutputStream puffer = new java.io.ByteArrayOutputStream();
                        byte[] stueck = new byte[1 << 16];
                        int n;
                        while ((n = in.read(stueck)) > 0) puffer.write(stueck, 0, n);
                        alt = puffer.toByteArray();
                    }
                } else if (code != 404) {
                    pruefe(code, "Lesen von " + t.pfad);
                }
            } finally {
                c.disconnect();
            }

            String ende = "\r\n";   // so schreibt Pythons csv-Modul, mit dem das Projekt die Dateien anlegt
            java.util.List<String> behalten = new java.util.ArrayList<>();
            java.util.List<String> verwaist = new java.util.ArrayList<>();
            if (alt != null) {
                String text = new String(alt, StandardCharsets.UTF_8);
                if (!text.contains("\r\n")) ende = "\n";
                String[] alle = text.split("\r?\n");
                String alterKopf = alle.length == 0 ? "" : alle[0].replace("﻿", "").trim();
                // Ältere Tabelle ohne die neuen Spalten am Ende (z. B. kamera): Zeilen mit leeren Feldern auffüllen
                String auffuellen = "";
                if (!alterKopf.equals(t.kopf)) {
                    if (alterKopf.isEmpty() || !t.kopf.startsWith(alterKopf + ","))
                        throw new IOException(t.pfad + " hat andere Spalten als erwartet – nichts geändert.");
                    auffuellen = ",".repeat(t.kopf.split(",", -1).length - alterKopf.split(",", -1).length);
                }
                for (int i = 1; i < alle.length; i++) {
                    if (alle[i].trim().isEmpty()) continue;
                    alle[i] = alle[i] + auffuellen;
                    int komma = alle[i].indexOf(',');
                    String schluessel = komma < 0 ? alle[i] : alle[i].substring(0, komma);
                    // dasselbe Foto kommt korrigiert wieder: alte Zeilen raus (auch wenn es im Ordner eines anderen Teils lag)
                    if (neueNamen.contains(name(schluessel))) {
                        if (!neueSchluessel.contains(schluessel)) verwaist.add(schluessel);
                    } else {
                        behalten.add(alle[i]);
                    }
                }
            }
            for (String[] z : t.zeilen) behalten.add(z[1]);
            if (t.sortiert) java.util.Collections.sort(behalten);
            StringBuilder neu = new StringBuilder(t.kopf).append(ende);
            for (String z : behalten) neu.append(z).append(ende);
            byte[] inhalt = neu.toString().getBytes(StandardCharsets.UTF_8);
            if (alt != null && java.util.Arrays.equals(alt, inhalt)) return;

            if (alt != null) {
                String kopie = b + "/" + sicherung + "/" + stempel + "_" + t.pfad.replace('/', '_');
                int code = put(kopie, auth, alt, "text/csv", null);
                pruefe(code, "Sicherungskopie von " + t.pfad);
            }
            String[] bedingung = alt == null ? new String[]{"If-None-Match", "*"} : etag == null ? null : new String[]{"If-Match", etag};
            int code = put(url, auth, inhalt, "text/csv", bedingung);
            if (code == 412) continue;   // jemand war schneller: neu lesen und nochmal
            pruefe(code, "Schreiben von " + t.pfad);

            if (t.raeumt) {
                String ordner = t.pfad.contains("/") ? t.pfad.substring(0, t.pfad.lastIndexOf('/') + 1) : "";
                for (String v : new java.util.HashSet<>(verwaist)) {
                    HttpURLConnection d = oeffne(ziel + "/" + ordner + v, "DELETE", auth);
                    try {
                        d.getResponseCode();   // schon weg ist auch recht
                    } finally {
                        d.disconnect();
                    }
                }
            }
            return;
        }
        throw new IOException(t.pfad + " wurde gerade von jemand anderem geändert – bitte gleich nochmal hochladen.");
    }

    /** MKCOL kennt HttpURLConnection nicht, deshalb von Hand über einen Socket. Liefert den HTTP-Status. */
    static int mkcol(URL u, String auth) throws IOException {
        boolean tls = u.getProtocol().equals("https");
        int port = u.getPort() > 0 ? u.getPort() : (tls ? 443 : 80);
        String host = u.getHost();
        try (Socket s = tls ? SSLSocketFactory.getDefault().createSocket(host, port) : new Socket(host, port)) {
            s.setSoTimeout(20000);
            if (tls) {
                // Ein nackter SSLSocket prüft den Namen im Zertifikat nicht von selbst
                SSLSocket ssl = (SSLSocket) s;
                SSLParameters p = ssl.getSSLParameters();
                p.setEndpointIdentificationAlgorithm("HTTPS");
                ssl.setSSLParameters(p);
                ssl.startHandshake();
            }
            String anfrage = "MKCOL " + u.getPath() + " HTTP/1.1\r\n"
                    + "Host: " + host + (u.getPort() > 0 ? ":" + u.getPort() : "") + "\r\n"
                    + "Authorization: " + auth + "\r\n"
                    + "Content-Length: 0\r\nConnection: close\r\n\r\n";
            OutputStream out = s.getOutputStream();
            out.write(anfrage.getBytes(StandardCharsets.US_ASCII));
            out.flush();
            InputStream in = s.getInputStream();
            StringBuilder zeile = new StringBuilder();
            int b;
            while ((b = in.read()) >= 0 && b != '\n' && zeile.length() < 200) zeile.append((char) b);
            String[] teile = zeile.toString().trim().split(" ");
            if (teile.length < 2) throw new IOException("Unerwartete Antwort vom Server.");
            try {
                return Integer.parseInt(teile[1]);
            } catch (NumberFormatException e) {
                throw new IOException("Unerwartete Antwort vom Server.");
            }
        }
    }
}
