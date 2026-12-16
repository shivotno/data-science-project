// Fährt die Oberfläche in einem Chromium durch (Handy-Format, Touch, simulierte Kamera) und legt Screenshots nach test/aus/.
// Aufruf: node test/oberflaeche.mjs   (braucht playwright, siehe README → Testen)
import { createRequire } from 'module';
import { spawn } from 'child_process';
import fs from 'fs';
import os from 'os';
import path from 'path';
import { fileURLToPath } from 'url';

const hier = path.dirname(fileURLToPath(import.meta.url));
const pw = createRequire(process.env.PW_ORT || '/tmp/ll-test/')('playwright');
// Daten wie in pfade.py: LEGO_DATEN, sonst .lego-pfade, sonst data/ im Repo (tools/lego-label → ../../data)
const lokal = (() => {
  try { return Object.fromEntries(fs.readFileSync(path.join(hier, '../.lego-pfade'), 'utf8').split('\n')
    .filter((z) => z.includes('=') && !z.trim().startsWith('#')).map((z) => [z.split('=')[0].trim(), z.slice(z.indexOf('=') + 1).trim()])); }
  catch { return {}; }
})();
const datenOrt = (process.env.LEGO_DATEN || lokal.LEGO_DATEN || path.resolve(hier, '../../../data')).replace(/^~/, os.homedir());
const DATEN = path.join(datenOrt, 'real_small');
const AUS = path.join(hier, 'aus');
const PORT = 8791;

const server = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: path.resolve(hier, '../app/assets/web'), stdio: 'ignore' });
await new Promise((r) => setTimeout(r, 700));
const browser = await pw.chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
  `--use-file-for-fake-video-capture=${process.env.VIDEO || '/tmp/ll-test/stein.y4m'}`] });
const ctx = await browser.newContext({ viewport: { width: 412, height: 880 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true, permissions: ['camera'] });
const page = await ctx.newPage();
const fehler = [];
page.on('pageerror', (e) => fehler.push('pageerror: ' + e.message));
page.on('console', (m) => { if (m.type() === 'error') fehler.push('console: ' + m.text()); });
let nr = 0;
const bild = async (name) => { await page.waitForTimeout(350); await page.screenshot({ path: path.join(AUS, `ui-${String(++nr).padStart(2, '0')}-${name}.png`) }); };
const pruefe = (bedingung, text) => { if (!bedingung) { fehler.push('FEHLT: ' + text); console.log('  ✗', text); } else console.log('  ✓', text); };
const db = () => page.evaluate(() => JSON.parse(JSON.stringify(window.__ll.db())));
const sichtbar = (text) => page.locator('.seite:not([hidden])').getByText(text, { exact: false }).first();

try {
  await page.goto(`http://127.0.0.1:${PORT}/index.html`);
  await page.evaluate(() => { localStorage.clear(); });
  await page.reload();
  await page.waitForSelector('.kachel');
  await bild('start');

  console.log('Einzelstein');
  await page.locator('.seite:not([hidden]) .kachel.gelb').tap();
  await page.waitForSelector('[data-teil="3001"]');
  await bild('teile');
  await page.locator('input[type=search]').fill('2 x 4');
  await bild('suche');
  await page.locator('input[type=search]').fill('');
  await page.locator('.seite:not([hidden]) [data-teil="3001"]').first().tap();
  await page.waitForSelector('[data-farbe="black"]');
  await bild('farben');
  await page.locator('.seite:not([hidden]) [data-farbe="black"]').first().tap();
  await page.waitForFunction(() => { const v = document.querySelector('video'); return v && v.videoWidth > 0; });
  await bild('kamera');
  for (const ansicht of ['oben', 'seite', 'unten']) {
    await page.locator('.ausloeser').tap();
    await page.waitForSelector('.flaeche canvas');
    if (ansicht === 'oben') await bild('box-pruefen');
    await sichtbar('Passt').tap();
    await page.waitForSelector('.flaeche canvas', { state: 'detached' });
  }
  let d = await db();
  pruefe(d.steine.length === 1 && d.steine[0].fotos.length === 3, 'ein Stein mit drei Fotos');
  pruefe(d.steine[0].fotos.map((f) => f.ansicht).join() === 'oben,seite,unten', 'Ansichten oben, seite, unten');
  pruefe(d.steine[0].id === d.steine[0].fotos[0].datei, 'brick_id = Name des ersten Fotos');
  const b = d.steine[0].fotos[0].box;
  console.log('    Box:', b, 'Bild', d.steine[0].fotos[0].w);
  pruefe(b[2] - b[0] > 0.1 && b[2] - b[0] < 0.6, 'Box hat plausible Größe');
  await bild('kamera-naechster');

  console.log('Box von Hand ziehen (Griff unten rechts, Maus)');
  await page.locator('.ausloeser').tap();
  await page.waitForSelector('.flaeche canvas');
  const cv = await page.locator('.flaeche canvas').boundingBox();
  // Der Editor zoomt auf die Box: die Griffe findet man über eine Probe mit der Seite selbst
  const vorher = await page.evaluate(() => null);
  await page.mouse.move(cv.x + 30, cv.y + 30);
  await page.mouse.down();
  await page.mouse.move(cv.x + 120, cv.y + 140, { steps: 4 });
  await bild('box-ziehen-lupe');
  await page.mouse.move(cv.x + 300, cv.y + 320, { steps: 6 });
  await page.mouse.up();
  await bild('box-neu-gezogen');
  await sichtbar('Passt').tap();
  await page.waitForSelector('.flaeche canvas', { state: 'detached' });
  d = await db();
  const neu = d.steine[1].fotos[0].box;
  console.log('    neue Box:', neu);
  pruefe(d.steine.length === 2 && neu[0] < neu[2] && neu[1] < neu[3], 'zweiter Stein, von Hand gezogene Box gespeichert');
  void vorher;
  await page.evaluate(() => window.zurueck());

  console.log('Gruppenfotos aus der Galerie');
  const [wahl] = await Promise.all([page.waitForEvent('filechooser'), sichtbar('Aus der Galerie').tap()]);
  await wahl.setFiles([path.join(DATEN, 'gruppen/IMG_3900.jpg'), path.join(DATEN, 'gruppen/IMG_4244.jpg')]);
  await page.waitForSelector('.flaeche canvas', { timeout: 20000 });
  await bild('gruppe');
  d = await db();
  pruefe(d.gruppen.length === 2 && d.gruppen[0].boxen.length > 5, `zwei Gruppenfotos, ${d.gruppen[0].boxen.length} Boxen vorgeschlagen`);
  // Mitte der ersten Box antippen
  const g = d.gruppen[0], fl = await page.locator('.flaeche canvas').boundingBox();
  const s = Math.min(fl.width / g.w, fl.height / g.h), ox = fl.x + (fl.width - g.w * s) / 2, oy = fl.y + (fl.height - g.h * s) / 2;
  const mitte = (bx) => [ox + (bx.b[0] + bx.b[2]) / 2 * g.w * s, oy + (bx.b[1] + bx.b[3]) / 2 * g.h * s];
  const klein = g.boxen.map((x, i) => [i, (x.b[2] - x.b[0]) * (x.b[3] - x.b[1])]).sort((a, c) => a[1] - c[1]);
  const ziel = g.boxen[klein[0][0]];
  await page.touchscreen.tap(...mitte(ziel));
  await bild('gruppe-box-gewaehlt');
  await sichtbar('Teil wählen').tap();
  await page.locator('.seite:not([hidden]) [data-teil="3005"]').first().tap();
  await page.locator('.seite:not([hidden]) [data-farbe="yellow"]').first().tap();
  d = await db();
  pruefe(d.gruppen[0].boxen[klein[0][0]].teil === '3005' && d.gruppen[0].boxen[klein[0][0]].farbe === 'yellow', 'Box hat Teil 3005 gelb');
  // Pinsel: an und zweite Box antippen
  await sichtbar('Pinsel:').tap();
  const zweite = g.boxen[klein[1][0]];
  await page.touchscreen.tap(...mitte(zweite));
  d = await db();
  pruefe(d.gruppen[0].boxen[klein[1][0]].teil === '3005', 'Pinsel überträgt das Teil beim Antippen');
  await bild('gruppe-pinsel');
  // Zwei-Finger-Zoom per CDP
  const cdp = await ctx.newCDPSession(page);
  const zwei = (typ, a, c) => cdp.send('Input.dispatchTouchEvent', { type: typ, touchPoints: typ === 'touchEnd' ? [] : [{ x: a[0], y: a[1], id: 1 }, { x: c[0], y: c[1], id: 2 }] });
  const m = [fl.x + fl.width / 2, fl.y + fl.height / 2];
  await zwei('touchStart', [m[0] - 30, m[1]], [m[0] + 30, m[1]]);
  for (let i = 1; i <= 6; i++) await zwei('touchMove', [m[0] - 30 - i * 18, m[1]], [m[0] + 30 + i * 18, m[1]]);
  await zwei('touchEnd');
  await bild('gruppe-gezoomt');
  const nachZoom = await db();
  pruefe(nachZoom.gruppen[0].boxen.length === d.gruppen[0].boxen.length, 'Zoomen legt keine Box an');
  await sichtbar('Ganzes Bild').tap();
  await sichtbar('Fertig').tap();
  await bild('gruppe-fertig-frage');
  await page.getByText('Als „unbekannt“').tap();
  await page.waitForTimeout(600);
  d = await db();
  pruefe(d.gruppen[0].fertig && d.gruppen[0].boxen.every((x) => x.teil), 'Gruppenfoto fertig, alle Boxen haben ein Teil');
  await bild('gruppe-naechstes');
  await page.evaluate(() => window.zurueck());

  console.log('Übersicht und Hochladen');
  await sichtbar('Übersicht').tap();
  await bild('uebersicht');
  await page.locator('.zeile').first().tap();
  await bild('stein');
  await page.evaluate(() => { window.zurueck(); window.zurueck(); });
  await page.locator('.seite:not([hidden]) .hochladeleiste button').tap();
  await bild('hochladen');
  await sichtbar('Zu Sciebo hochladen').tap();
  await page.waitForTimeout(400);
  const auftrag = await page.evaluate(() => window.__auftrag);
  console.log('    Auftrag:', auftrag.dateien.length, 'Dateien →', auftrag.basis, '/', auftrag.wurzel);
  for (const [zielname, inhalt] of auftrag.texte) if (zielname.endsWith('.csv')) console.log(`--- ${zielname}\n${inhalt.split('\n').slice(0, 4).join('\n')}`);
  pruefe(auftrag.dateien.length === 5 && auftrag.dateien[0][1].startsWith('sorted/3001/'), 'ZIP: 4 Einzelfotos + 1 Gruppenfoto im Projektformat');
  for (const tb of auftrag.tabellen) console.log(`--- ${tb.pfad}: ${tb.kopf} | ${tb.zeilen.length} Zeilen, z. B. ${JSON.stringify(tb.zeilen[0])}`);
  pruefe(auftrag.wurzel === 'real_small' && auftrag.tabellen.length === 3 && auftrag.tabellen[0].zeilen.length === 4 && auftrag.sicherung === 'handy-uploads/sicherung', 'Auftrag ergänzt real_small: 3 Tabellen, 4 Label-Zeilen, Sicherungsordner');
  pruefe(auftrag.basis === 'https://fh-dortmund.sciebo.de/public.php/webdav' && auftrag.token.length > 8, 'Freigabe-Link richtig zerlegt');
  d = await db();
  pruefe(d.steine.every((x) => x.export) && d.gruppen[0].export && !d.gruppen[1].export, 'Hochgeladenes ist markiert, offenes Gruppenfoto nicht');
  await bild('hochgeladen');
} catch (e) {
  fehler.push('Abbruch: ' + e.message.split('\n')[0]);
  await page.screenshot({ path: path.join(AUS, 'ui-abbruch.png') });
} finally {
  await browser.close();
  server.kill();
}
console.log(fehler.length ? '\nFEHLER:\n' + fehler.join('\n') : '\nalles in Ordnung');
process.exit(fehler.length ? 1 : 0);
