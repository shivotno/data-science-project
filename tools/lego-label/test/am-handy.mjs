// Führt JavaScript in der laufenden App am Handy aus (USB-Debugging) und gibt das Ergebnis aus.
//   node test/am-handy.mjs '<ausdruck>'      oder      node test/am-handy.mjs @datei.js
// Baut die Weiterleitung zum WebView selbst auf; die App muss im Vordergrund laufen.
import { execSync } from 'child_process';
import { readFileSync } from 'fs';

const arg = process.argv[2] || 'document.title';
const code = arg.startsWith('@') ? readFileSync(arg.slice(1), 'utf8') : arg;
const pid = execSync('adb shell pidof de.max.legolabel').toString().trim();
if (!pid) { console.error('Die App läuft nicht.'); process.exit(1); }
execSync(`adb forward tcp:9222 localabstract:webview_devtools_remote_${pid}`);
const seiten = await (await fetch('http://127.0.0.1:9222/json')).json();
const ws = new WebSocket(seiten.find((s) => s.type === 'page').webSocketDebuggerUrl);
await new Promise((ok, fehler) => { ws.onopen = ok; ws.onerror = fehler; });
ws.onmessage = (m) => {
  const a = JSON.parse(m.data);
  if (a.id !== 1) return;
  const r = a.result || {};
  if (r.exceptionDetails) console.error('FEHLER:', r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  else console.log(typeof r.result?.value === 'string' ? r.result.value : JSON.stringify(r.result?.value, null, 1));
  ws.close();
};
ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: `(async () => { ${code} })()`, awaitPromise: true, returnByValue: true, userGesture: true } }));
