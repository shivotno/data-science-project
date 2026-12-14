#!/usr/bin/env python3
"""Winziger WebDAV-Ersatz für den Hochlader-Test: MKCOL und PUT mit Basic-Anmeldung, legt nach argv[2] ab."""
import base64
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ZIEL, TOKEN = Path(sys.argv[2]), "geheim123"


class H(BaseHTTPRequestHandler):
    def ok(self):
        erwartet = "Basic " + base64.b64encode(f"{TOKEN}:".encode()).decode()
        if self.headers.get("Authorization") != erwartet:
            self.antwort(401)
            return False
        return True

    def antwort(self, code):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def pfad(self):
        return ZIEL / self.path.removeprefix("/public.php/webdav/")

    def do_MKCOL(self):
        if not self.ok():
            return
        p = self.pfad()
        if p.exists():
            return self.antwort(405)
        p.mkdir(parents=True)
        self.antwort(201)

    def do_PUT(self):
        daten = self.rfile.read(int(self.headers["Content-Length"]))
        if not self.ok():
            return
        p = self.pfad()
        if self.headers.get("If-None-Match") == "*" and p.exists():
            return self.antwort(412)
        if not p.parent.is_dir():
            return self.antwort(409)
        p.write_bytes(daten)
        self.antwort(201)

    def log_message(self, *a):
        print("  server:", a[0] % a[1:])


HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
