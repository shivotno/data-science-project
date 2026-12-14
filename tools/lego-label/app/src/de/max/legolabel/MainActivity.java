package de.max.legolabel;

import android.Manifest;
import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Map;

/**
 * Lego Label: echte Fotos von LEGO-Steinen aufnehmen und gleich labeln (Teil, Farbe, Ansicht, Box).
 * Die Oberfläche ist eine Webseite aus assets/web, geladen unter einer festen https-Adresse,
 * die nie ins Netz geht: Alles darunter beantwortet die App selbst (Seite aus dem APK, Fotos aus
 * dem Datenordner). https braucht es, weil der Browser die Kamera nur „sicheren“ Seiten gibt.
 */
public class MainActivity extends Activity {
    static final String HOST = "appassets.androidplatform.net";
    static final String START = "https://" + HOST + "/index.html";
    static final int KAMERA = 1, AUSWAHL = 2;

    WebView web;
    File daten;
    PermissionRequest wartend;
    ValueCallback<Uri[]> auswahl;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        daten = getExternalFilesDir(null);
        if (daten == null) daten = getFilesDir();

        // Erlaubt, die Oberfläche am PC über USB-Debugging zu untersuchen (chrome://inspect, test/am-handy.mjs)
        WebView.setWebContentsDebuggingEnabled(true);
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#17181c"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);   // Kamerabild soll von selbst laufen
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setTextZoom(100);
        web.setOverScrollMode(WebView.OVER_SCROLL_NEVER);
        web.addJavascriptInterface(new Bruecke(this, daten), "Native");
        web.setWebViewClient(new Kunde(this));
        web.setWebChromeClient(new Chrom(this));
        setContentView(web);
        if (state == null) web.loadUrl(START);
        else web.restoreState(state);
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        web.saveState(state);
    }

    void anJs(JSONObject meldung) {
        String js = "window.vonNative&&window.vonNative(" + meldung + ")";
        web.post(() -> web.evaluateJavascript(js, null));
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("window.zurueck?window.zurueck():0", wert -> {
            if (!"1".equals(wert)) moveTaskToBack(true);
        });
    }

    @Override
    protected void onPause() {
        super.onPause();
        web.evaluateJavascript("window.pausiert&&window.pausiert(true)", null);
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.evaluateJavascript("window.pausiert&&window.pausiert(false)", null);
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] rechte, int[] ergebnis) {
        if (code != KAMERA || wartend == null) return;
        PermissionRequest r = wartend;
        wartend = null;
        if (ergebnis.length > 0 && ergebnis[0] == PackageManager.PERMISSION_GRANTED)
            r.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
        else r.deny();
    }

    @Override
    protected void onActivityResult(int code, int ergebnis, Intent data) {
        if (code != AUSWAHL || auswahl == null) return;
        ValueCallback<Uri[]> cb = auswahl;
        auswahl = null;
        Uri[] uris = null;
        if (ergebnis == RESULT_OK && data != null) {
            ClipData clip = data.getClipData();
            if (clip != null && clip.getItemCount() > 0) {
                uris = new Uri[clip.getItemCount()];
                for (int i = 0; i < uris.length; i++) uris[i] = clip.getItemAt(i).getUri();
            } else if (data.getData() != null) {
                uris = new Uri[]{data.getData()};
            }
        }
        cb.onReceiveValue(uris);
    }

    /** Beantwortet alles unter https://HOST/ selbst: /daten/… aus dem Datenordner, der Rest aus assets/web. */
    static class Kunde extends WebViewClient {
        static final Map<String, String> ARTEN = new HashMap<>();

        static {
            ARTEN.put("html", "text/html");
            ARTEN.put("js", "text/javascript");
            ARTEN.put("css", "text/css");
            ARTEN.put("json", "application/json");
            ARTEN.put("jpg", "image/jpeg");
            ARTEN.put("png", "image/png");
            ARTEN.put("webp", "image/webp");
            ARTEN.put("bin", "application/octet-stream");   // Gewichte des Box-Netzes
            ARTEN.put("svg", "image/svg+xml");
            ARTEN.put("woff2", "font/woff2");   // Schrift Inter (schrift/)
        }

        final MainActivity a;

        Kunde(MainActivity a) {
            this.a = a;
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest anfrage) {
            Uri u = anfrage.getUrl();
            if (!HOST.equals(u.getHost())) return fehlt();   // die Seite braucht nichts aus dem Netz
            String pfad = u.getPath() == null ? "" : u.getPath();
            if (pfad.contains("..")) return fehlt();
            String endung = pfad.substring(pfad.lastIndexOf('.') + 1).toLowerCase();
            String art = ARTEN.get(endung);
            if (art == null) return fehlt();
            try {
                InputStream in;
                if (pfad.startsWith("/daten/")) {
                    File f = new File(a.daten, pfad.substring(7));
                    if (!f.isFile()) return fehlt();
                    in = new FileInputStream(f);
                } else {
                    in = a.getAssets().open("web" + pfad);
                }
                boolean text = !art.startsWith("image/") && !art.startsWith("font/") && !art.equals("application/octet-stream");
                WebResourceResponse r = new WebResourceResponse(art, text ? "utf-8" : null, in);
                Map<String, String> kopf = new HashMap<>();
                kopf.put("Cache-Control", pfad.startsWith("/daten/") ? "max-age=31536000, immutable" : "no-cache");
                r.setResponseHeaders(kopf);
                return r;
            } catch (Exception e) {
                return fehlt();
            }
        }

        static WebResourceResponse fehlt() {
            return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", new HashMap<>(), new ByteArrayInputStream(new byte[0]));
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest anfrage) {
            return !HOST.equals(anfrage.getUrl().getHost());   // die App verlässt ihre Seite nie
        }
    }

    /** Kamera-Erlaubnis für die Seite und die Fotoauswahl („Aus Galerie“). */
    static class Chrom extends WebChromeClient {
        final MainActivity a;

        Chrom(MainActivity a) {
            this.a = a;
        }

        @Override
        public void onPermissionRequest(PermissionRequest r) {
            boolean kamera = false;
            for (String was : r.getResources()) kamera |= PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(was);
            if (!kamera || !HOST.equals(r.getOrigin().getHost())) {
                r.deny();
                return;
            }
            if (a.checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
                r.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
            } else {
                if (a.wartend != null) a.wartend.deny();
                a.wartend = r;
                a.requestPermissions(new String[]{Manifest.permission.CAMERA}, KAMERA);
            }
        }

        @Override
        public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> cb, FileChooserParams p) {
            if (a.auswahl != null) a.auswahl.onReceiveValue(null);
            a.auswahl = cb;
            Intent i = new Intent(Intent.ACTION_GET_CONTENT);
            i.addCategory(Intent.CATEGORY_OPENABLE);
            i.setType("image/*");
            i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, p.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
            try {
                a.startActivityForResult(Intent.createChooser(i, "Fotos wählen"), AUSWAHL);
            } catch (RuntimeException e) {
                a.auswahl = null;
                return false;
            }
            return true;
        }
    }
}
