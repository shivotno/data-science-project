// Lego Label – Abläufe der App: Start, Teil-/Farbwahl, Kamera, Box prüfen, Gruppenfotos, Übersicht, Hochladen.
// Zustand liegt als db.json im Datenordner der App, Fotos unter bilder/ (voll) und klein/ (Vorschau).
(function () {
  'use strict';

  // ---------------------------------------------------------------- Gerät (oder Ersatz im Browser am PC)
  const echt = !!window.Native;
  const ersatzBilder = new Map();
  const N = echt ? window.Native : {
    lies: (n) => localStorage.getItem('ll:' + n) || '',
    schreib: (n, t) => { localStorage.setItem('ll:' + n, t); return true; },
    speicherBild: (n, b64) => { ersatzBilder.set(n, 'data:image/jpeg;base64,' + b64); return true; },
    loesche: (n) => { ersatzBilder.delete(n); return true; },
    wach: () => {},
    info: () => JSON.stringify({ version: 'Browser', ordner: '(Arbeitsspeicher)', freiMB: 0 }),
    liesFreigabe: (auftrag) => {
      const o = JSON.parse(auftrag), texte = {};
      o.pfade.forEach((p) => { texte[p] = (window.__freigabe || {})[p] || null; });
      setTimeout(() => window.vonNative({ art: 'gelesen', id: o.id, texte }), 20);
    },
    exportiere: (auftrag) => {
      (window.__auftraege = window.__auftraege || []).push(JSON.parse(auftrag));
      window.__auftrag = JSON.parse(auftrag);
      setTimeout(() => window.vonNative({ art: 'export', stand: 'fertig', name: window.__auftrag.name, bytes: 0 }), 50);
    },
  };
  const bildUrl = (datei) => (echt ? '/daten/' + datei : ersatzBilder.get(datei) || '');

  // ---------------------------------------------------------------- kleine Helfer
  const app = document.getElementById('app');
  function h(tag, eig, ...kinder) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(eig || {})) {
      if (v == null || v === false) continue;
      if (k === 'class') e.className = v;
      else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
      else if (k === 'style') e.style.cssText = v;
      else if (k in e) e[k] = v;
      else e.setAttribute(k, v);
    }
    for (const kind of kinder.flat()) if (kind != null && kind !== false) e.append(kind);
    return e;
  }
  // Strich-Icons aus dem Redesign (24er-Raster, Farbe = currentColor)
  const IKONEN = {
    zurueck: '<path d="m15 18-6-6 6-6"/>',
    weiter: '<path d="m9 6 6 6-6 6"/>',
    zahnrad: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    galerie: '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/>',
    raster: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    wolke: '<path d="M7 18a4.5 4.5 0 0 1-.6-9A6 6 0 0 1 18 9.5a4 4 0 0 1-.5 8.5"/><path d="M12 12v8M9 15l3-3 3 3"/>',
    suche: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    wechsel: '<path d="M20 12a8 8 0 0 1-14.3 4.9M4 12a8 8 0 0 1 14.3-4.9"/><path d="M18.5 3v4.2h-4.2M5.5 21v-4.2h4.2"/>',
    haken: '<path d="M5 12.5 10 17l9-10"/>',
    nochmal: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>',
    auto: '<path d="m4 20 11-11M14 4v3M19 9h-3M17.5 5.5l-2 2M11 4.5V6M19.5 13H18"/>',
    teilen: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M12 3v18" stroke-dasharray="2.5 2.5"/>',
    muell: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
    pinsel: '<path d="M18 3 9 12l3 3 9-9a2.1 2.1 0 0 0-3-3zM9 12c-3 0-5 2-5 5 0 1.5-1 2.5-2 3 4 1 9 0 10-5"/>',
    lampe: '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.4 1 1.1 1 1.8V16h5v-.3c0-.7.4-1.4 1-1.8A6 6 0 0 0 12 3z"/>',
    ecken: '<path d="M4 4h6M4 4v6M20 20h-6M20 20v-6"/>',
    aufziehen: '<rect x="4" y="4" width="16" height="16" rx="2" stroke-dasharray="3 3"/>',
    lupe: '<circle cx="11" cy="11" r="7"/><path d="M11 8v6M8 11h6M20 20l-4-4"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    stein: '<rect x="3" y="9" width="18" height="11" rx="2"/><rect x="6" y="5" width="4" height="4" rx="1"/><rect x="14" y="5" width="4" height="4" rx="1"/>',
    frage: '<path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6V14"/><path d="M12 17.5v.01"/>',
    // 44er-Raster für die großen Kacheln der Startseite
    stein44: '<rect x="6" y="16" width="32" height="20" rx="3"/><rect x="11" y="10" width="8" height="6" rx="1.5"/><rect x="25" y="10" width="8" height="6" rx="1.5"/>',
    gruppe44: '<rect x="5" y="7" width="14" height="11" rx="2"/><rect x="24" y="11" width="15" height="10" rx="2"/><rect x="9" y="25" width="18" height="12" rx="2"/><rect x="31" y="27" width="8" height="8" rx="2"/>',
  };
  function ikon(name, groesse = 22, staerke = 1.8) {
    const raster = name.endsWith('44') ? 44 : 24;
    const t = document.createElement('template');
    t.innerHTML = `<svg width="${groesse}" height="${groesse}" viewBox="0 0 ${raster} ${raster}" fill="none" stroke="currentColor" stroke-width="${staerke}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${IKONEN[name]}</svg>`;
    return t.content.firstChild;
  }
  function logo() {
    const t = document.createElement('template');
    t.innerHTML = '<svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true"><rect x="2" y="10" width="36" height="26" rx="5" fill="#F5C518"/><rect x="8" y="4" width="10" height="8" rx="2.5" fill="#F5C518"/><rect x="22" y="4" width="10" height="8" rx="2.5" fill="#F5C518"/><path d="M11 23h18M11 28h11" stroke="#1A1505" stroke-width="2.4" stroke-linecap="round"/></svg>';
    return t.content.firstChild;
  }
  const fuelle = (e, ...kinder) => e.replaceChildren(...kinder.flat(Infinity).filter((k) => k != null && k !== false));
  const z2 = (n) => String(n).padStart(2, '0');
  function stempel(d = new Date()) {
    return `${d.getFullYear()}${z2(d.getMonth() + 1)}${z2(d.getDate())}_${z2(d.getHours())}${z2(d.getMinutes())}${z2(d.getSeconds())}`;
  }
  const schoen = (id) => (id === '_unklar' ? 'unbekannt' : String(id).replace(/_/g, ' '));
  const sauber = (s) => s.trim().toLowerCase().replace(/[\s-]+/g, '_').replace(/[^a-z0-9_]/g, '');

  let toastUhr = 0;
  function toast(text, ms = 1700) {
    const t = document.getElementById('toast');
    t.textContent = text; t.hidden = false;
    clearTimeout(toastUhr);
    toastUhr = setTimeout(() => { t.hidden = true; }, ms);
  }

  // Blatt von unten: Rückfrage mit Knöpfen oder Texteingabe. Liefert den gewählten Wert, null bei „zurück“.
  const grund = document.getElementById('blatt-grund');
  let blattZu = null;
  function blatt(text, knoepfe, feld) {
    return new Promise((fertig) => {
      const eingabe = feld ? h('input', { type: 'text', placeholder: feld, autocapitalize: 'off', autocomplete: 'off' }) : null;
      const zu = (wert) => { grund.hidden = true; grund.replaceChildren(); blattZu = null; fertig(wert); };
      blattZu = () => zu(null);
      fuelle(grund, h('div', { class: 'blatt', onclick: (e) => e.stopPropagation() },
        h('p', { textContent: text }), eingabe,
        knoepfe.map(([name, wert, klasse]) => h('button', { class: klasse || '', textContent: name, onclick: () => zu(eingabe && wert === true ? eingabe.value : wert) }))));
      grund.onclick = () => zu(null);
      grund.hidden = false;
      if (eingabe) eingabe.focus();
    });
  }
  const frage = (text, ja, klasse) => blatt(text, [[ja, true, klasse || 'haupt'], ['Abbrechen', null]]);

  // ---------------------------------------------------------------- Zustand
  const LEER = {
    v: 1, zaehler: 0, steine: [], gruppen: [], zuletztTeile: [], zuletztFarben: [], zuletztPaare: [],
    eigeneTeile: [], eigeneFarben: [], pinsel: null,
    einst: { link: window.VORGABE_LINK || '', ordner: 'handy-uploads', wurzel: 'real_small', kamera: '', klein: true },
  };
  let db = JSON.parse(JSON.stringify(LEER));
  let TEILE = [], FARBEN = [];
  function lade() {
    try {
      const roh = N.lies('db.json');
      if (roh) db = Object.assign(JSON.parse(JSON.stringify(LEER)), JSON.parse(roh));
      db.einst = Object.assign({}, LEER.einst, db.einst);
      // Vor der Testdaten-Auswahl hochgeladen: deren Split macht split.py, nicht die App
      for (const s of db.steine) if (s.export && !s.split) s.split = 'alt';
    } catch (e) {
      // kaputte Datei nicht überschreiben, sondern beiseitelegen
      N.schreib('db-kaputt-' + stempel() + '.json', N.lies('db.json'));
      toast('Zustand war beschädigt und wurde beiseitegelegt', 5000);
    }
  }
  function speichere() {
    if (!N.schreib('db.json', JSON.stringify(db))) toast('Speichern fehlgeschlagen – Speicher voll?', 5000);
  }
  function neuerName() {
    db.zaehler++;
    return `LL_${stempel()}_${db.zaehler.toString(36)}`;
  }
  // TEILE: {id, name, projekt, bild, such}; die Projektteile (Liste v2) stehen vorn, danach alle übrigen LDraw-Teile
  const teilVerzeichnis = new Map();
  // ---- Suche: nachsichtig bei Schreibweise. „2x4“, „2 x 4“, „2×4“, „2*4“ und „4x2“ meinen dasselbe,
  // deutsche Wörter werden auf die englischen Teilenamen abgebildet, die Reihenfolge der Wörter ist egal.
  const suchform = (text) => {
    let t = text.toLowerCase().replace(/[×*]/g, 'x').replace(/[,;()\/-]+/g, ' ');
    t = t.replace(/(\d)\s*x\s*(?=\d)/g, '$1x');   // Vorausschau statt Verbrauch, damit auch „1 x 2 x 3“ ganz zusammenrückt
    return t.replace(/\s+/g, ' ').trim();
  };
  const DEUTSCH = {
    stein: 'brick', baustein: 'brick', platte: 'plate', fliese: 'tile', kachel: 'tile', glatt: 'tile', schräg: 'slope', schraeg: 'slope',
    dach: 'slope', rund: 'round', ecke: 'corner', bogen: 'arch', rad: 'wheel', reifen: 'tyre', tür: 'door', tuer: 'door', fenster: 'window',
    achse: 'axle', loch: 'hole', löcher: 'holes', noppe: 'stud', kopf: 'head', scharnier: 'hinge', gelenk: 'hinge', winkel: 'bracket',
    kegel: 'cone', zylinder: 'cylinder', keil: 'wedge', flügel: 'wing', fluegel: 'wing', umgekehrt: 'inverted', invertiert: 'inverted',
    gebogen: 'curved', kurve: 'curved', zaun: 'fence', pflanze: 'plant', blume: 'flower', tier: 'animal', figur: 'minifig', haar: 'hair',
    helm: 'helmet', technik: 'technic', balken: 'beam', zahnrad: 'gear', stange: 'bar', antenne: 'antenna', schüssel: 'dish', schuessel: 'dish',
    gitter: 'grille', griff: 'handle', leiter: 'ladder', kette: 'chain', schlauch: 'hose', magnet: 'magnet', baum: 'tree', flagge: 'flag',
    fahne: 'flag', säule: 'support', stütze: 'support', paneel: 'panel', wand: 'panel', grundplatte: 'baseplate', torso: 'torso', bein: 'leg',
    beine: 'legs', arm: 'arm', hand: 'hand', hut: 'hat', mütze: 'cap', schwert: 'sword', waffe: 'weapon', propeller: 'propeller', clip: 'clip',
    klammer: 'clip', stift: 'pin', verbinder: 'connector', doppelt: 'double', mitte: 'centre', seite: 'side', seitlich: 'side',
  };
  /** Baut aus der Eingabe eine Prüffunktion für t.such und sagt, wie gut ein Treffer ist (kleiner = besser). */
  function suchplan(eingabe) {
    const q = suchform(eingabe);
    const esc = (w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const pruefer = q.split(' ').filter(Boolean).map((w) => {
      if (/^\d+(\.\d+)?(x\d+(\.\d+)?)+$/.test(w)) {
        // Maße: als ganzes Maß treffen (nicht „12x4“), bei zwei Zahlen auch andersherum
        const formen = [w], teile = w.split('x');
        if (teile.length === 2 && teile[0] !== teile[1]) formen.push(teile[1] + 'x' + teile[0]);
        const re = new RegExp('(^|[^0-9.x])(' + formen.map(esc).join('|') + ')($|[^0-9.])');
        return (such) => re.test(such);
      }
      const en = DEUTSCH[w];
      return (such) => such.includes(en || w);   // deutsches Wort: nur die Übersetzung suchen („rad“ steckt sonst in „radar“, „grade“ …)
    });
    return {
      q,
      passt: (t) => pruefer.every((f) => f(t.such)),
      // Rang: Nummer genau getroffen, Nummer fängt so an, sonst je kürzer der Name desto „einfacher“ das Teil
      rang: (t) => (t.id.toLowerCase() === q ? 0 : t.id.toLowerCase().startsWith(q) ? 1 : 2) * 1000 + (t.projekt ? 0 : 200) + Math.min(199, t.name.length),
    };
  }
  const eigenesTeil = (id) => ({ id, name: 'eigenes Teil', projekt: false, bild: false, such: suchform(id + ' eigenes teil') });
  const alleTeile = () => TEILE.concat(db.eigeneTeile.filter((id) => !teilVerzeichnis.has(id)).map(eigenesTeil));
  const alleFarben = () => FARBEN.concat(db.eigeneFarben.map((id) => ({ id, hex: '#888888', trans: false })));
  const teilInfo = (id) => teilVerzeichnis.get(id) || { id, name: id === '_unklar' ? 'unbekanntes Teil' : db.eigeneTeile.includes(id) ? 'eigenes Teil' : '', bild: false };
  const farbHex = (id) => (alleFarben().find((f) => f.id === id) || {}).hex || '';
  function merke(teil, farbe) {
    const vorn = (liste, wert, max) => { const i = liste.indexOf(wert); if (i >= 0) liste.splice(i, 1); liste.unshift(wert); liste.length = Math.min(liste.length, max); };
    if (teil !== '_unklar') vorn(db.zuletztTeile, teil, 6);
    if (farbe) vorn(db.zuletztFarben, farbe, 8);
    if (teil !== '_unklar' && farbe) vorn(db.zuletztPaare, teil + '|' + farbe, 6);
  }

  // ---------------------------------------------------------------- Seitenstapel
  const stapel = [];
  const oben = () => stapel[stapel.length - 1];
  function oeffne(seite) {
    if (oben()) oben().el.hidden = true;
    stapel.push(seite);
    app.append(seite.el);
    if (seite.zeigen) seite.zeigen();
  }
  function schliesse() {
    const s = stapel.pop();
    if (s.weg) s.weg();
    s.el.remove();
    if (oben()) { oben().el.hidden = false; if (oben().zeigen) oben().zeigen(); }
  }
  window.zurueck = () => {
    if (blattZu) { blattZu(); return 1; }
    const s = oben();
    if (s && s.zurueck) { s.zurueck(); return 1; }
    if (stapel.length > 1) { schliesse(); return 1; }
    return 0;
  };
  const zurueckKnopf = () => h('button', { class: 'rund', 'aria-label': 'Zurück', onclick: () => window.zurueck() }, ikon('zurueck', 24, 2));
  // Kopfzeile: ‹ · Titel (+ Unterzeile) · Knöpfe rechts. unter darf ein Element sein, das später neu beschriftet wird.
  const kopf = (titel, unter, ...rechts) => h('div', { class: 'kopf' },
    stapel.length ? zurueckKnopf() : null,
    h('div', { class: 'titel' }, h('h1', {}, titel), unter == null ? null : typeof unter === 'string' ? h('span', { class: 'unter', textContent: unter }) : unter), rechts);
  const fleck = (farbe, groesse) => {
    const f = alleFarben().find((x) => x.id === farbe);
    return h('span', { class: 'fleck' + (f && f.trans ? ' trans' : ''), style: `background:${f ? f.hex : '#555'};${groesse ? `width:${groesse}px;height:${groesse}px` : ''}` });
  };
  const teilBild = (id) => h('span', { class: 'bildfeld' }, teilInfo(id).bild ? h('img', { src: 'teile/' + id + '.webp', loading: 'lazy', alt: '' })
    : h('span', { class: 'ohne' }, ikon(id === '_unklar' ? 'frage' : 'stein', 26)));

  // ---------------------------------------------------------------- Bilder
  function ladeBild(url) {
    return new Promise((ok, fehler) => {
      const img = new Image();
      img.onload = () => ok(img);
      img.onerror = () => fehler(new Error('Bild lässt sich nicht laden'));
      img.src = url;
    });
  }
  function leinwand(w, hh) { const c = document.createElement('canvas'); c.width = w; c.height = hh; return c; }
  function verkleinert(quelle, qw, qh, max) {
    const f = Math.min(1, max / Math.max(qw, qh));
    const c = leinwand(Math.max(1, Math.round(qw * f)), Math.max(1, Math.round(qh * f)));
    const ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(quelle, 0, 0, c.width, c.height);
    return c;
  }
  const b64 = (c, q) => c.toDataURL('image/jpeg', q).split(',')[1];
  // „Verkleinern“ ist das compress-Skript des Projekts (längste Seite 1600 px, JPEG-Qualität 90), nur schon beim Speichern:
  // Die Fotos kommen so an, wie sie in data/real_small liegen sollen. Aus: volle Auflösung (bis 2400 px) für data/real.
  const maxSeite = () => (db.einst.klein ? 1600 : 2400);
  const jpegGuete = () => (db.einst.klein ? 0.9 : 0.92);
  function speichereBild(c, name) {
    return N.speicherBild(`bilder/${name}.jpg`, b64(c, jpegGuete())) && N.speicherBild(`klein/${name}.jpg`, b64(verkleinert(c, c.width, c.height, 320), 0.8));
  }
  function loescheBild(name) { N.loesche(`bilder/${name}.jpg`); N.loesche(`klein/${name}.jpg`); }
  function vorschlag(c, gruppe) {
    const k = verkleinert(c, c.width, c.height, gruppe ? Boxen.ARBEIT_GRUPPE : Boxen.ARBEIT_EINZELN);
    const d = k.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, k.width, k.height);
    return gruppe ? Boxen.gruppe(d.data, k.width, k.height) : Boxen.einzeln(d.data, k.width, k.height);
  }
  async function ausDatei(datei) {
    let quelle;
    try { quelle = await createImageBitmap(datei, { imageOrientation: 'from-image' }); }
    catch (e) { const url = URL.createObjectURL(datei); try { quelle = await ladeBild(url); } finally { URL.revokeObjectURL(url); } }
    return verkleinert(quelle, quelle.width, quelle.height, maxSeite());
  }
  function waehleDateien() {
    return new Promise((ok) => {
      const feld = document.getElementById('galerie');
      feld.value = '';
      feld.onchange = () => ok([...feld.files]);
      feld.click();
    });
  }

  // ---------------------------------------------------------------- Start
  function startSeite() {
    const inhalt = h('div', { class: 'inhalt start' });
    const seite = {
      el: h('div', { class: 'seite' },
        h('div', { class: 'startkopf' }, logo(),
          h('div', { class: 'titel' }, h('h1', { textContent: 'Lego Label' }), h('div', { class: 'leise', textContent: 'Fotos aufnehmen & labeln' })),
          h('button', { class: 'rund voll', 'aria-label': 'Einstellungen', onclick: () => oeffne(hochladeSeite()) }, ikon('zahnrad'))), inhalt),
      zeigen() {
        const fotos = db.steine.reduce((s, x) => s + x.fotos.length, 0);
        const offen = db.gruppen.filter((g) => !g.fertig);
        const neu = db.steine.filter((s) => !s.export && s.fotos.length).length + db.gruppen.filter((g) => g.fertig && !g.export).length;
        fuelle(inhalt,
          h('section', { class: 'zahlen', 'aria-label': 'Bestand' },
            h('div', { class: 'zahl' }, h('b', { textContent: db.steine.length }), h('span', { textContent: 'Steine' })),
            h('div', { class: 'zahl' }, h('b', { textContent: fotos }), h('span', { textContent: 'Einzelfotos' })),
            h('div', { class: 'zahl' }, h('b', { textContent: db.gruppen.length }), h('span', { textContent: 'Gruppenfotos' }))),
          offen.length ? h('button', { class: 'hinweis', onclick: () => oeffneGruppe(offen[0]) },
            h('span', { textContent: `${offen.length} Gruppenfoto${offen.length > 1 ? 's' : ''} noch nicht fertig gelabelt` }), h('b', { textContent: 'Weiter' })) : null,
          h('h2', { textContent: 'Aufnehmen' }),
          h('div', { class: 'kacheln' },
            h('button', { class: 'kachel gelb', onclick: async () => {
              const w = await waehleTeil('Welcher Stein?');
              if (w) oeffne(kameraSeite('einzel', w.teil, w.farbe));
            } }, ikon('stein44', 44, 2.2), h('div', {}, h('b', { textContent: 'Einzelstein' }), h('span', { textContent: 'Teil & Farbe wählen, dann oben · seite · unten' }))),
            h('button', { class: 'kachel', onclick: () => oeffne(kameraSeite('gruppe')) },
              ikon('gruppe44', 44, 2), h('div', {}, h('b', { textContent: 'Gruppenfoto' }), h('span', { textContent: 'Viele Steine, Boxen kommen automatisch' })))),
          h('div', { class: 'liste' },
            listenzeile('galerie', 'Aus der Galerie', 'Vorhandene Fotos als Gruppenfotos', galerieGruppen),
            listenzeile('raster', 'Übersicht', 'Ansehen, korrigieren, löschen', () => oeffne(uebersichtSeite()))),
          h('div', { class: 'hochladeleiste' }, ikon('wolke', 24),
            h('div', { class: 'mitte' }, h('b', { textContent: neu ? `${neu} neu` : 'Alles hochgeladen' }),
              h('span', { textContent: neu ? 'seit dem letzten Hochladen' : 'Nichts Neues seit dem letzten Mal' })),
            h('button', { class: 'haupt', textContent: 'Hochladen', onclick: () => oeffne(hochladeSeite()) })));
      },
    };
    return seite;
  }
  const listenzeile = (bild, titel, text, tun) => h('button', { class: 'listenzeile', onclick: tun },
    ikon(bild), h('span', { class: 'mitte' }, h('b', { textContent: titel }), h('span', { textContent: text })),
    h('span', { style: 'color:var(--stumm)' }, ikon('weiter', 18, 2)));

  // ---------------------------------------------------------------- Teil und Farbe wählen
  // Liefert {teil, farbe} oder null. mitUnklar: „unbekannt“ anbieten (für Boxen in Gruppenfotos).
  function waehleTeil(titel, mitUnklar, vorwahl) {
    return new Promise((fertig) => {
      let erledigt = false, teil = null;
      const ende = (wert) => { if (erledigt) return; erledigt = true; if (wert) { merke(wert.teil, wert.farbe); speichere(); } schliesse(); fertig(wert); };
      const SEITE = 60;   // so viele Kacheln auf einmal; bei ein paar tausend Teilen wird die Seite sonst zäh
      let grenze = SEITE, kopfArt = '', liste = 'projekt';
      const suche = h('input', { type: 'search', placeholder: 'Nummer oder Name, z. B. 3001 oder 2 x 4', 'aria-label': 'Teil suchen', autocapitalize: 'off', autocomplete: 'off',
        oninput: () => { grenze = SEITE; male(); inhalt.scrollTop = 0; } });
      const inhalt = h('div', { class: 'inhalt' });
      const kopfzeile = h('div', {}), fusszeile = h('div', { class: 'fuss', hidden: true });
      const zahl = {};
      for (const s of db.steine) zahl[s.teil] = (zahl[s.teil] || 0) + 1;
      const segment = h('div', { class: 'segment', role: 'tablist', 'aria-label': 'Teileliste' });

      const kachel = (t) => h('button', { class: 'teil' + (vorwahl && vorwahl.teil === t.id ? ' gewaehlt' : ''), 'data-teil': t.id, onclick: () => { teil = t.id; male(); } },
        teilBild(t.id), h('b', { textContent: schoen(t.id) }), h('span', { class: 'name', textContent: t.name }), zahl[t.id] ? h('i', { textContent: `${zahl[t.id]}×` }) : null);

      function male() {
        if (teil) {
          if (kopfArt !== 'farbe') {
            fuelle(kopfzeile, kopf('Welche Farbe?', 'Schritt 2 von 2 · Farbe'));
            fuelle(fusszeile, h('button', { class: 'breit', onclick: async () => {
              const name = sauber(await blatt('Name der Farbe (wie bei Rebrickable, z. B. dark_tan)', [['Anlegen', true, 'haupt'], ['Abbrechen', null]], 'dark_tan') || '');
              if (!name) return;
              if (!alleFarben().some((f) => f.id === name)) db.eigeneFarben.push(name);
              ende({ teil, farbe: name });
            } }, ikon('plus', 18, 2), 'Eigene Farbe'));
            fusszeile.hidden = false;
            kopfArt = 'farbe';
          }
          const zuletzt = db.zuletztFarben.filter((f) => farbHex(f));
          const kachelF = (f) => h('button', { class: 'farbe' + (vorwahl && vorwahl.farbe === f.id ? ' gewaehlt' : ''), 'data-farbe': f.id, onclick: () => ende({ teil, farbe: f.id }) }, fleck(f.id), schoen(f.id));
          const info = teilInfo(teil);
          fuelle(inhalt,
            h('button', { class: 'gewaehltes-teil', onclick: () => { teil = null; male(); } }, teilBild(teil),
              h('span', { class: 'mitte' }, h('b', { textContent: schoen(teil) }),
                h('span', { textContent: [info.name, zahl[teil] ? `${zahl[teil]} Stein${zahl[teil] > 1 ? 'e' : ''} aufgenommen` : ''].filter(Boolean).join(' · ') })),
              h('span', { textContent: 'Ändern' })),
            zuletzt.length ? h('h2', { textContent: 'Zuletzt' }) : null,
            zuletzt.length ? h('div', { class: 'farben' }, zuletzt.slice(0, 4).map((id) => kachelF({ id }))) : null,
            h('h2', { textContent: 'Alle Farben' }),
            h('div', { class: 'farben' }, alleFarben().map(kachelF)));
          inhalt.scrollTop = 0;
          return;
        }
        // Kopf nur beim Wechsel neu bauen: Das Suchfeld verliert sonst bei jedem Buchstaben die Tastatur
        if (kopfArt !== 'teile') {
          fuelle(kopfzeile, kopf(titel, 'Schritt 1 von 2 · Teil'),
            h('div', { style: 'padding:8px 20px 12px' }, h('label', { class: 'suchfeld' }, ikon('suche', 20, 2), suche), segment));
          fusszeile.hidden = true;
          kopfArt = 'teile';
        }
        const plan = suchplan(suche.value), q = plan.q;
        const alle = alleTeile();
        const projektAlle = alle.filter((t) => t.projekt);
        const reiter = (wert, name, n) => h('button', { role: 'tab', 'aria-selected': String(liste === wert), class: liste === wert ? 'an' : '',
          onclick: () => { liste = wert; grenze = SEITE; male(); inhalt.scrollTop = 0; } }, name, ' ', h('small', { textContent: n.toLocaleString('de-DE') }));
        fuelle(segment, reiter('projekt', 'Projektteile', projektAlle.length), reiter('alle', 'Alle', alle.length));
        segment.hidden = !!q;   // die Suche geht immer über alle Teile
        const zeigeProjekt = !q && liste === 'projekt';
        const treffer = q ? alle.filter(plan.passt) : zeigeProjekt ? [] : alle.filter((t) => !t.projekt);
        if (q) treffer.sort((a, b) => plan.rang(a) - plan.rang(b));
        const paare = zeigeProjekt ? db.zuletztPaare.map((p) => p.split('|')).filter(([, f]) => farbHex(f)) : [];
        const zuletzt = zeigeProjekt ? db.zuletztTeile.map(teilInfo) : [];
        const neuId = sauber(suche.value), mehr = treffer.length - grenze;
        fuelle(inhalt,
          paare.length ? h('h2', { textContent: 'Nochmal dasselbe' }) : null,
          paare.length ? h('div', { class: 'paare' }, paare.map(([t, f]) =>
            h('button', { onclick: () => ende({ teil: t, farbe: f }) }, fleck(f, 16), h('span', { class: 'mono', textContent: schoen(t) }), `· ${schoen(f)}`))) : null,
          zuletzt.length ? h('h2', { textContent: 'Zuletzt' }) : null,
          zuletzt.length ? h('div', { class: 'raster' }, zuletzt.map(kachel)) : null,
          zeigeProjekt ? h('h2', { textContent: 'Projektteile · häufigste zuerst' }) : null,
          zeigeProjekt ? h('div', { class: 'raster' }, projektAlle.map(kachel)) : null,
          !zeigeProjekt ? h('h2', { textContent: q ? `${treffer.length} Treffer` : `Alle anderen Teile (${treffer.length}) – am schnellsten per Suche` }) : null,
          !zeigeProjekt ? h('div', { class: 'raster' }, treffer.slice(0, grenze).map(kachel)) : null,
          mehr > 0 ? h('button', { class: 'klein', style: 'margin-top:12px;width:100%', textContent: `Mehr zeigen (noch ${mehr})`, onclick: () => { const oben = inhalt.scrollTop; grenze += 3 * SEITE; male(); inhalt.scrollTop = oben; } }) : null,
          /^\d+[a-z0-9]*$/.test(neuId) && !teilVerzeichnis.has(neuId) && !db.eigeneTeile.includes(neuId) ? h('button', { class: 'klein', style: 'margin-top:14px', textContent: `Teil „${neuId}“ neu anlegen`, onclick: () => { db.eigeneTeile.push(neuId); teil = neuId; male(); } }) : null,
          mitUnklar ? h('button', { class: 'klein', style: 'margin:14px 0 0 8px', onclick: () => ende({ teil: '_unklar', farbe: '' }) }, ikon('frage', 18, 2), 'Unbekanntes Teil') : null);
      }
      const seite = {
        el: h('div', { class: 'seite' }, kopfzeile, inhalt, fusszeile),
        zurueck() { if (teil) { teil = null; male(); } else ende(null); },   // Farbwahl → zurück zur Teileliste
      };
      oeffne(seite);
      male();
    });
  }

  // ---------------------------------------------------------------- Kamera
  const Kamera = {
    strom: null, video: null, spur: null, name: '', laeuft: null, aus: true, licht: false,
    async start(video) {
      this.video = video;
      this.aus = false;
      // Nur ein Öffnen gleichzeitig: Während Android nach der Kamera-Erlaubnis fragt, pausiert die App
      // und kommt zurück – das darf keine zweite Kamera aufmachen.
      if (!this.strom) {
        if (!this.laeuft) this.laeuft = this.oeffne().finally(() => { this.laeuft = null; });
        await this.laeuft;
      }
      if (this.aus) { this.stopp(); return; }   // inzwischen verlassen
      if (this.video.srcObject !== this.strom) this.video.srcObject = this.strom;
      N.wach(true);
    },
    /** Alle Kameras mit lesbarem Namen: Rückseite zuerst, nach Android-Nummer (Kamera 0 ist die Hauptkamera). */
    async liste() {
      const alle = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === 'videoinput' && d.label);
      const nr = (d) => +(/(\d+)/.exec(d.label) || [0, 99])[1];
      const hinten = (d) => /back|rear|environment/i.test(d.label), vorn = (d) => /front|user/i.test(d.label);
      alle.sort((x, y) => (hinten(y) - hinten(x)) || (nr(x) - nr(y)));
      let h = 0, v = 0;
      return alle.map((d) => ({
        id: d.deviceId, label: d.label,
        // Am S26 Ultra bietet Android dem Browser-Teil zwei Rückkameras an: 0 = Hauptkamera (24 mm), 2 = Ultraweitwinkel (13 mm)
        name: hinten(d) ? (++h === 1 ? 'Hauptkamera' : h === 2 ? 'Ultraweitwinkel' : 'Rückkamera ' + h) : vorn(d) ? (++v === 1 ? 'Frontkamera' : 'Frontkamera ' + v) : d.label,
      }));
    },
    async oeffne() {
      const mass = { width: { ideal: 2880 }, height: { ideal: 2160 } };
      const hole = async (wunsch) => {
        const versuche = [];
        if (wunsch) versuche.push({ deviceId: { exact: wunsch.id }, ...mass });
        versuche.push({ facingMode: { ideal: 'environment' }, ...mass }, true);
        let fehler;
        for (const v of versuche) {
          try { return await navigator.mediaDevices.getUserMedia({ audio: false, video: v }); } catch (e) { fehler = e; }
        }
        throw fehler;
      };
      // Gemerkt wird der Name der Kamera (db.einst.kamera), sonst gilt die Hauptkamera. Ohne Vorgabe nimmt
      // Android „irgendeine“ Rückkamera – am S26 Ultra das Ultraweitwinkel, das verzerrt.
      const waehle = (liste) => liste.find((k) => k.label === db.einst.kamera) || liste[0];
      let liste = await this.liste().catch(() => []);
      let strom = await hole(waehle(liste));
      if (!liste.length) {
        // Vor der ersten Erlaubnis verrät der Browser keine Kameranamen: jetzt nachsehen und nötigenfalls umschalten
        liste = await this.liste().catch(() => []);
        const wunsch = waehle(liste);
        if (wunsch && strom.getVideoTracks()[0].label !== wunsch.label) {
          strom.getTracks().forEach((t) => t.stop());
          strom = await hole(wunsch);
        }
      }
      this.strom = strom;
      this.spur = strom.getVideoTracks()[0];
      this.name = (liste.find((k) => k.label === this.spur.label) || {}).name || this.spur.label || 'Kamera';
      try { await this.spur.applyConstraints({ advanced: [{ focusMode: 'continuous' }] }); } catch (e) { /* nicht jede Kamera kann das */ }
      if (this.licht) await this.lampe(true);
    },
    stopp() {
      this.aus = true;
      if (this.strom) this.strom.getTracks().forEach((t) => t.stop());
      this.strom = this.spur = null;
      if (this.video) this.video.srcObject = null;
      N.wach(false);
    },
    /** Schaltet zur nächsten Kamera und merkt sie sich. false = es gibt nur eine. */
    async wechsle() {
      const liste = await this.liste();
      if (liste.length < 2) return false;
      const i = liste.findIndex((k) => k.label === (this.spur && this.spur.label));
      db.einst.kamera = liste[(i + 1) % liste.length].label;
      speichere();
      const video = this.video;
      this.stopp();
      await this.start(video);
      return true;
    },
    zoom() {
      const f = this.spur && this.spur.getCapabilities ? this.spur.getCapabilities() : {};
      return f.zoom ? { min: f.zoom.min, max: Math.min(f.zoom.max, 8), schritt: f.zoom.step || 0.1, wert: this.spur.getSettings().zoom || f.zoom.min } : null;
    },
    setzeZoom(v) { if (this.spur) this.spur.applyConstraints({ advanced: [{ zoom: v }] }).catch(() => {}); },
    /** Hat diese Kamera eine Lampe (LED als Dauerlicht)? */
    hatLampe() { return !!(this.spur && this.spur.getCapabilities && this.spur.getCapabilities().torch); },
    /** Lampe an/aus. Sie geht mit der Kamera aus und wird beim nächsten Start wieder eingeschaltet (licht bleibt gemerkt). */
    async lampe(an) {
      this.licht = an;
      if (!this.hatLampe()) return false;
      try { await this.spur.applyConstraints({ advanced: [{ torch: an }] }); return true; } catch (e) { return false; }
    },
    /** Quadrat aus der Bildmitte – genau der Ausschnitt, den der Sucher zeigt. */
    foto() {
      const v = this.video, s = Math.min(v.videoWidth, v.videoHeight);
      if (!s) return null;
      const seite = Math.min(s, maxSeite()), c = leinwand(seite, seite);
      const ctx = c.getContext('2d', { willReadFrequently: true });
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(v, (v.videoWidth - s) / 2, (v.videoHeight - s) / 2, s, s, 0, 0, seite, seite);
      return c;
    },
  };
  window.pausiert = (ja) => {
    const s = oben();
    if (ja) Kamera.stopp();
    else if (s && s.kamera) s.zeigen();
  };

  const ANSICHTEN = ['oben', 'seite', 'unten', 'andere'];
  // Von wo die Kamera aufs Foto schaut (Spalte kamera in labels.csv); Wert schraeg ohne ä wie im Projekt
  const KAMERAS = [['senkrecht', 'senkrecht'], ['schraeg', 'schräg']];
  const kameraText = (k) => (KAMERAS.find((x) => x[0] === k) || [, '–'])[1];
  // Worauf der Stein liegt; Namen wie die Renders (Spalte hintergrund). Alles außer white_paper kommt nach backgrounds/real.
  const HINTERGRUENDE = [['white_paper', 'Weißes Papier'], ['wood', 'Holz'], ['dark', 'Dunkel'], ['fabric', 'Stoff'],
    ['stone', 'Stein / Beton'], ['pattern', 'Muster'], ['other', 'Sonstiges']];
  const hgText = (k) => (HINTERGRUENDE.find((x) => x[0] === k) || [, k])[1];
  const BG_WURZEL = 'backgrounds/real';
  const steinWurzel = (s) => (s.hintergrund && s.hintergrund !== 'white_paper' ? BG_WURZEL : db.einst.wurzel);

  function kameraSeite(modus, teil, farbe) {
    const einzel = modus === 'einzel';
    let stein = null, ansicht = 'oben', beschaeftigt = false;
    const video = h('video', { autoplay: true, playsInline: true, muted: true });
    const meldung = h('div', { class: 'meldung', textContent: 'Kamera startet …' });
    const ecke = h('div', { class: 'ecke' });
    const blitz = h('div', { class: 'blitz' });
    const lampe = h('button', { class: 'lampe', hidden: true, 'aria-label': 'Lampe', onclick: async () => {
      const an = !Kamera.licht;
      if (!(await Kamera.lampe(an)) && an) { Kamera.licht = false; toast('Die Lampe lässt sich nicht einschalten'); }
      lampe.classList.toggle('an', Kamera.licht);
    } }, ikon('lampe', 22));
    const anleitung = h('div', { class: 'anleitung' });
    const winkel = einzel ? ['lo', 'ro', 'lu', 'ru'].map((w) => h('span', { class: 'winkel ' + w })) : null;
    const sucher = h('div', { class: 'sucher' }, video, winkel, einzel ? anleitung : null, meldung, ecke, lampe, blitz);
    const chips = h('div', { class: 'ansichten', role: 'group', 'aria-label': 'Ansichten' });
    const kameraChips = h('div', { class: 'kameras', role: 'group', 'aria-label': 'Kamera' });
    const hgKnopf = h('button', { class: 'hgknopf', onclick: async () => {
      const k = await blatt('Worauf liegt der Stein?', HINTERGRUENDE.map(([x, text]) => [text, x, x === (db.hintergrund || 'white_paper') ? 'haupt' : '']));
      if (!k) return;
      db.hintergrund = k; speichere();
      if (stein && stein.hintergrund !== k) toast('Gilt ab dem nächsten Stein', 2500);
      maleKopf();
    } });
    const zoomZeile = h('div', { class: 'zoom' });
    const fertigKnopf = h('button', { class: 'fertig-knopf', textContent: 'Stein fertig', onclick: () => steinFertig(true) });
    const letztes = h('div', { class: 'letztes', hidden: true });
    const teilKnopf = h('button', { class: 'teilknopf', onclick: wechsleTeil });
    const titel = h('div', { class: 'kopf', style: 'gap:8px;padding-bottom:12px' }, zurueckKnopf(),
      einzel ? teilKnopf : h('div', { class: 'titel' }, h('h1', { textContent: 'Gruppenfoto' }), h('span', { class: 'unter', textContent: 'Boxen kommen automatisch' })),
      h('button', { class: 'rund', 'aria-label': 'Kamera wechseln', onclick: async () => {
        try { if (!(await Kamera.wechsle())) toast('Nur eine Kamera gefunden'); else { kameraBereit(); toast(Kamera.name); } } catch (e) { kameraFehler(e); }
      } }, ikon('wechsel')));
    const ANLEITUNG = { oben: 'Noppen nach oben', seite: 'Stein auf die Seite legen', unten: 'Stein umdrehen', andere: 'beliebige Lage' };

    function maleKopf() {
      if (!einzel) return;
      const nr = db.steine.filter((s) => s.teil === teil).length + (stein ? 0 : 1);
      fuelle(teilKnopf, teilBild(teil), h('span', { class: 'text' },
        h('b', {}, h('span', { class: 'mono', textContent: schoen(teil) }), teilInfo(teil).name ? ` · ${teilInfo(teil).name}` : ''),
        h('span', { class: 'zweit' }, fleck(farbe), `${schoen(farbe)} · Stein ${nr} dieses Teils`)));
      fuelle(chips, ANSICHTEN.map((a) => {
        const fertig = stein && stein.fotos.some((f) => f.ansicht === a);
        return h('button', { class: a === ansicht ? 'an' : fertig ? 'fertig' : '', 'aria-pressed': String(a === ansicht), onclick: () => { ansicht = a; maleKopf(); } },
          fertig && a !== ansicht ? ikon('haken', 16, 3) : null, a);
      }));
      fuelle(kameraChips, h('span', { textContent: 'Kamera' }), KAMERAS.map(([k, text]) =>
        h('button', { class: k === (db.kamera || 'senkrecht') ? 'an' : '', 'aria-pressed': String(k === (db.kamera || 'senkrecht')),
          onclick: () => { db.kamera = k; speichere(); maleKopf(); } }, text)));
      const hg = db.hintergrund || 'white_paper';
      fuelle(hgKnopf, h('span', { textContent: 'Hintergrund' }), h('b', { textContent: hgText(hg) }),
        h('span', { class: 'leise', textContent: hg === 'white_paper' ? 'real_small' : 'backgrounds' }));
      hgKnopf.classList.toggle('anders', hg !== 'white_paper');
      anleitung.textContent = `Ansicht: ${ansicht} – ${ANLEITUNG[ansicht]} · Kamera ${kameraText(db.kamera || 'senkrecht')}`
        + (hg !== 'white_paper' ? ` · ${hgText(hg)}` : '');
      const zuletzt = stein && stein.fotos[stein.fotos.length - 1];
      letztes.hidden = !zuletzt;
      if (zuletzt) fuelle(letztes, h('img', { src: bildUrl(`klein/${zuletzt.datei}.jpg`), alt: `Letztes Foto: ${zuletzt.ansicht}` }));
      fertigKnopf.disabled = !stein;
      fuelle(fertigKnopf, 'Stein', h('br'), stein ? `fertig (${stein.fotos.length})` : 'fertig');
    }
    function kameraBereit() {
      meldung.hidden = true;
      const z = Kamera.zoom();
      fuelle(zoomZeile, z ? [h('span', { textContent: 'Zoom' }), h('input', { type: 'range', min: z.min, max: z.max, step: z.schritt, value: z.wert, oninput: (e) => Kamera.setzeZoom(+e.target.value) })] : []);
      const zeige = () => { const s = Math.min(video.videoWidth, video.videoHeight); ecke.textContent = Kamera.name + (s ? ` · ${Math.min(s, maxSeite())} px` : ''); };
      video.onloadedmetadata = zeige; zeige();
      lampe.hidden = !Kamera.hatLampe();   // Frontkameras und manche Linsen haben keine
      lampe.classList.toggle('an', Kamera.licht && Kamera.hatLampe());
    }
    function kameraFehler(e) {
      meldung.hidden = false;
      meldung.textContent = e && e.name === 'NotAllowedError'
        ? 'Die App darf die Kamera nicht benutzen. In den Android-Einstellungen der App die Kamera erlauben – oder Fotos aus der Galerie holen.'
        : 'Kamera lässt sich nicht starten' + (e && e.message ? ` (${e.message})` : '') + '. Fotos aus der Galerie gehen trotzdem.';
    }
    function naechsteAnsicht() {
      const frei = ['oben', 'seite', 'unten'].filter((a) => !stein.fotos.some((f) => f.ansicht === a));
      if (!frei.length) return steinFertig(false);
      ansicht = frei[0];
      maleKopf();
    }
    function steinFertig(vonHand) {
      if (stein) toast(`Stein gespeichert (${stein.fotos.length} Foto${stein.fotos.length > 1 ? 's' : ''}) – nächster Stein`);
      else if (vonHand) return;
      stein = null; ansicht = 'oben';
      maleKopf();
    }
    async function wechsleTeil() {
      const w = await waehleTeil('Welcher Stein?', false, { teil, farbe });
      if (!w) return;
      if (stein && (w.teil !== teil || w.farbe !== farbe)) stein = null;   // anderer Stein: der begonnene ist abgeschlossen
      teil = w.teil; farbe = w.farbe; ansicht = stein ? ansicht : 'oben';
      maleKopf();
    }
    // Ein Foto (aus Kamera oder Galerie) verarbeiten
    async function nimm(c) {
      if (einzel) {
        let box = vorschlag(c, false);
        if (!box) { box = [0.3, 0.3, 0.7, 0.7]; toast('Keinen Stein gefunden – Box bitte selbst ziehen', 3000); }
        const nr = ['oben', 'seite', 'unten'].indexOf(ansicht) + 1;
        const erg = await pruefeBox(c, box, `Box prüfen · ${ansicht}`, { marke: nr ? `${nr}/3` : '' });
        if (!erg) return false;
        const name = neuerName();
        if (!speichereBild(c, name)) { toast('Foto ließ sich nicht speichern – Speicher voll?', 5000); return false; }
        if (!stein) { stein = { id: name, teil, farbe, hintergrund: db.hintergrund || 'white_paper', fotos: [], zeit: Date.now(), export: null }; db.steine.push(stein); }
        stein.fotos.push({ datei: name, ansicht, kamera: db.kamera || 'senkrecht', box: erg, w: c.width, h: c.height });
        stein.export = null;
        speichere();
        naechsteAnsicht();
        return true;
      }
      const g = neueGruppe(c);
      if (g) oeffneGruppe(g);
      return !!g;
    }
    async function ausloesen() {
      if (beschaeftigt) return;
      beschaeftigt = true;
      let c = Kamera.foto();
      for (let i = 0; !c && i < 10; i++) { await new Promise((r) => setTimeout(r, 100)); c = Kamera.foto(); }   // Kamera läuft gerade erst an
      if (!c) { beschaeftigt = false; toast('Kamerabild ist noch nicht da'); return; }
      blitz.style.opacity = 0.8; setTimeout(() => { blitz.style.opacity = 0; }, 60);
      try { await nimm(c); } finally { beschaeftigt = false; }
    }
    async function ausGalerie() {
      if (beschaeftigt) return;
      const dateien = await waehleDateien();
      if (!dateien.length) return;
      beschaeftigt = true;
      try {
        if (!einzel) { await gruppenAusDateien(dateien); return; }
        for (const d of dateien) if (!(await nimm(await ausDatei(d)))) break;
      } catch (e) { toast('Foto ließ sich nicht lesen'); } finally { beschaeftigt = false; }
    }

    const seite = {
      kamera: true,
      el: h('div', { class: 'seite dunkel' }, titel, sucher, h('div', { class: 'kamerafuss' },
        einzel ? chips : h('div', { class: 'leise', style: 'text-align:center', textContent: 'Steine auf helles Papier legen, möglichst ohne dass sie sich berühren.' }),
        einzel ? kameraChips : null,
        einzel ? hgKnopf : null,
        zoomZeile,
        h('div', { class: 'ausloeser-zeile' },
          h('div', {}, einzel ? letztes : null),
          h('div', {}, h('button', { class: 'ausloeser', 'aria-label': 'Foto aufnehmen', onclick: ausloesen })),
          h('div', {}, einzel ? fertigKnopf : null)),
        h('div', { class: 'nebenzeile' }, h('button', { onclick: ausGalerie }, ikon('galerie', 18), 'Aus Galerie')))),
      zeigen() {
        maleKopf();
        Kamera.start(video).then(kameraBereit, kameraFehler);
      },
      weg() { Kamera.stopp(); },
    };
    return seite;
  }

  // ---------------------------------------------------------------- Box prüfen (ein Stein)
  // Liefert die Box [x0, y0, x1, y1] oder null (verworfen). extra: zusätzliche Knöpfe für die Fußzeile.
  function pruefeBox(bild, box, titel, opt = {}) {
    return new Promise((fertig) => {
      let erledigt = false, ed = null;
      const ende = (wert) => { if (erledigt) return; erledigt = true; ed.ende(); schliesse(); fertig(wert); };
      const canvas = h('canvas');
      const boxen = [{ b: box.slice() }];
      const seite = {
        el: h('div', { class: 'seite dunkel' },
          kopf(titel, 'Eng um den ganzen Stein, ohne Schatten', opt.marke ? h('span', { class: 'marke-zahl', textContent: opt.marke }) : null),
          h('div', { class: 'flaeche' }, canvas),
          h('div', { class: 'tipps' },
            h('span', {}, ikon('ecken', 14, 2), 'Kanten ziehen'), h('span', {}, ikon('aufziehen', 14, 2), 'Neu aufziehen'), h('span', {}, ikon('lupe', 14, 2), '2 Finger zoomen')),
          h('div', { class: 'fuss ohne-linie' },
            h('button', { class: 'gross-knopf' + (opt.gefahr ? ' gefahr' : ''), onclick: () => ende(opt.gefahr ? 'loeschen' : null) },
              ikon(opt.gefahr ? 'muell' : 'nochmal', 18, 2), opt.verwerfen || 'Nochmal'),
            h('button', { class: 'gross-knopf', onclick: () => {
              const v = vorschlag(bild, false);
              if (!v) return toast('Keinen Stein gefunden');
              ed.setze([{ b: v }]); ed.zoomAuf(v);
            } }, ikon('auto', 18, 2), 'Auto'),
            h('button', { class: 'gut breit gross-knopf', onclick: () => ende(ed.boxen[0] ? ed.boxen[0].b.map((v) => +v.toFixed(5)) : null) },
              ikon('haken', 20, 2.6), opt.ok || 'Passt'))),
        zurueck() { ende(null); },
      };
      oeffne(seite);
      ed = Editor({ canvas, bild, w: bild.width, h: bild.height, boxen, mehrere: false });
      ed.zoomAuf(box);
    });
  }

  // ---------------------------------------------------------------- Gruppenfotos
  function neueGruppe(c) {
    const name = neuerName();
    if (!speichereBild(c, name)) { toast('Foto ließ sich nicht speichern – Speicher voll?', 5000); return null; }
    const g = { id: name, datei: name, w: c.width, h: c.height, boxen: vorschlag(c, true).map((b) => ({ b: b.map((v) => +v.toFixed(5)), teil: '', farbe: '' })), fertig: false, zeit: Date.now(), export: null };
    db.gruppen.push(g);
    speichere();
    return g;
  }
  async function gruppenAusDateien(dateien) {
    let erste = null, n = 0;
    for (const d of dateien) {
      toast(`Foto ${++n} von ${dateien.length} wird vorbereitet …`, 60000);
      await new Promise((r) => setTimeout(r, 30));   // Toast zeigen lassen
      const g = neueGruppe(await ausDatei(d));
      if (!g) break;
      erste = erste || g;
    }
    toast(n > 1 ? `${n} Gruppenfotos geholt` : 'Gruppenfoto geholt');
    if (erste) oeffneGruppe(erste);
  }
  async function galerieGruppen() {
    const dateien = await waehleDateien();
    if (!dateien.length) return;
    try { await gruppenAusDateien(dateien); } catch (e) { toast('Foto ließ sich nicht lesen'); }
  }
  async function oeffneGruppe(g) {
    let bild;
    try { bild = await ladeBild(bildUrl(`bilder/${g.datei}.jpg`)); } catch (e) { toast('Das Foto fehlt'); return; }
    let ed = null, pinsel = false;
    const canvas = h('canvas');
    const unter = h('span', { class: 'unter' });
    const fortschritt = h('div', {});
    const karte = h('div', { class: 'boxkarte' }), werkzeuge = h('div', { class: 'werkzeuge' });
    const hilfe = h('div', { class: 'leise', style: 'text-align:center;font-size:12px' });
    const geaendert = () => { g.export = null; speichere(); male(); };
    const setze = (box, w) => { box.teil = w.teil; box.farbe = w.farbe; db.pinsel = { teil: w.teil, farbe: w.farbe }; };
    const pinselText = () => (db.pinsel ? `${schoen(db.pinsel.teil)}${db.pinsel.farbe ? ' · ' + schoen(db.pinsel.farbe) : ''}` : '');
    const punkt = (farbe) => h('span', { class: 'punkt', style: `background:${farbHex(farbe) || '#555'}` });

    function male() {
      const ohne = g.boxen.filter((b) => !b.teil).length;
      unter.textContent = `${g.boxen.length} Boxen` + (ohne ? ` · ${ohne} ohne Teil` : ' · alle gelabelt');
      fortschritt.style.width = `${g.boxen.length ? Math.round(100 * (g.boxen.length - ohne) / g.boxen.length) : 0}%`;
      const box = g.boxen[ed.wahl];
      // Die Karte bleibt immer stehen (sonst springt das Foto bei jedem Antippen); ohne gewählte Box sind die Knöpfe aus.
      fuelle(karte,
        h('div', { class: 'zeile1' },
          h('span', { class: 'nr', textContent: box ? ed.wahl + 1 : '–' }),
          h('span', { class: 'was' }, box ? (box.teil ? [h('span', { class: 'mono', style: 'color:var(--text);font-weight:500', textContent: schoen(box.teil) }), box.farbe ? ` · ${schoen(box.farbe)}` : '']
            : ['Ausgewählte Box ', h('span', { textContent: '· noch kein Teil' })])
            : h('span', { textContent: pinsel ? `Pinsel an: Box antippen = ${pinselText()}` : 'Keine Box gewählt' })),
          h('button', { class: 'symbolknopf', 'aria-label': 'Box teilen', disabled: !box, onclick: () => {
            const b = box.b, quer = (b[2] - b[0]) * g.w >= (b[3] - b[1]) * g.h, m = quer ? (b[0] + b[2]) / 2 : (b[1] + b[3]) / 2;
            const zwei = { b: quer ? [m, b[1], b[2], b[3]] : [b[0], m, b[2], b[3]], teil: box.teil, farbe: box.farbe };
            box.b = quer ? [b[0], b[1], m, b[3]] : [b[0], b[1], b[2], m];
            g.boxen.push(zwei); geaendert(); ed.neu();
          } }, ikon('teilen', 20)),
          h('button', { class: 'symbolknopf gefahr', 'aria-label': 'Box löschen', disabled: !box, onclick: () => { g.boxen.splice(ed.wahl, 1); ed.wahl = -1; geaendert(); } }, ikon('muell', 20))),
        h('div', { class: 'zeile2' },
          h('button', { class: 'haupt', disabled: !box, textContent: box && box.teil ? 'Teil ändern' : 'Teil wählen', onclick: async () => {
            const w = await waehleTeil('Welches Teil ist das?', true, box.teil ? box : null);
            if (w) { setze(box, w); geaendert(); ed.neu(); }
          } }),
          db.pinsel ? h('button', { class: 'leer', disabled: !box || (box.teil === db.pinsel.teil && box.farbe === db.pinsel.farbe),
            onclick: () => { setze(box, db.pinsel); geaendert(); ed.neu(); } },
          db.pinsel.farbe ? punkt(db.pinsel.farbe) : null, 'wie ', h('span', { class: 'mono', textContent: schoen(db.pinsel.teil) })) : null));
      fuelle(werkzeuge,
        h('button', { class: 'pille' + (pinsel ? ' an' : ''), 'aria-pressed': String(pinsel), onclick: async () => {
          if (!db.pinsel) { const w = await waehleTeil('Pinsel: welches Teil?', true); if (!w) return; db.pinsel = w; speichere(); pinsel = true; } else pinsel = !pinsel;
          male();
        } }, ikon('pinsel', 16), db.pinsel ? `Pinsel: ${pinselText()}` : 'Pinsel'),
        pinsel ? h('button', { class: 'pille', textContent: 'anderes Teil', onclick: async () => { const w = await waehleTeil('Pinsel: welches Teil?', true, db.pinsel); if (w) { db.pinsel = w; speichere(); male(); } } }) : null,
        h('button', { class: 'pille', textContent: 'Ganzes Bild', onclick: () => ed.ganz() }),
        h('button', { class: 'pille', textContent: 'Auto neu', onclick: async () => {
          if (g.boxen.some((b) => b.teil) && !(await frage('Alle Boxen neu vorschlagen? Die bisherigen Zuordnungen gehen verloren.', 'Neu vorschlagen', 'gefahr'))) return;
          g.boxen = vorschlag(bild, true).map((b) => ({ b: b.map((v) => +v.toFixed(5)), teil: '', farbe: '' }));
          ed.setze(g.boxen); geaendert();
        } }));
      hilfe.textContent = pinsel ? 'Pinsel an: jede angetippte Box bekommt das Pinsel-Teil' : 'Box antippen zum Wählen · im Freien ziehen = neue Box';
    }
    async function fertig() {
      const ohne = g.boxen.filter((b) => !b.teil);
      if (!g.boxen.length && !(await frage('Dieses Foto hat keine einzige Box. Trotzdem als fertig speichern?', 'Ja, fertig'))) return;
      if (ohne.length) {
        const w = await blatt(`${ohne.length} Box${ohne.length > 1 ? 'en haben' : ' hat'} noch kein Teil.`,
          [['Als „unbekannt“ markieren und fertig', 'unklar', 'haupt'], ['Später weitermachen', 'spaeter'], ['Zurück zum Foto', null]]);
        if (!w) return;
        if (w === 'spaeter') { schliesse(); return; }
        ohne.forEach((b) => { b.teil = '_unklar'; b.farbe = ''; });
      }
      g.fertig = true; g.export = null;
      speichere();
      schliesse();
      const offen = db.gruppen.filter((x) => !x.fertig);
      toast(offen.length ? `Gespeichert – noch ${offen.length} offen` : 'Gruppenfoto gespeichert');
      if (offen.length) oeffneGruppe(offen[0]);
    }
    const seite = {
      el: h('div', { class: 'seite dunkel' },
        h('div', { class: 'kopf' }, zurueckKnopf(),
          h('div', { class: 'titel' }, h('h1', { textContent: 'Gruppenfoto' }), unter),
          h('button', { class: 'rund gefahr', 'aria-label': 'Foto löschen', onclick: async () => {
            if (!(await frage('Dieses Gruppenfoto mit allen Boxen löschen?', 'Löschen', 'gefahr'))) return;
            db.gruppen.splice(db.gruppen.indexOf(g), 1); loescheBild(g.datei); speichere(); schliesse();
          } }, ikon('muell', 20)),
          h('button', { class: 'textknopf', textContent: 'Fertig', onclick: fertig })),
        h('div', { class: 'fortschritt' }, fortschritt),
        h('div', { class: 'flaeche' }, canvas),
        h('div', { class: 'gruppenfuss' }, karte, werkzeuge, hilfe)),
      weg() { ed.ende(); },
    };
    oeffne(seite);
    ed = Editor({
      canvas, bild, w: bild.width, h: bild.height, boxen: g.boxen, mehrere: true,
      beschriftung: (b) => (b.teil ? schoen(b.teil) : ''),
      farbe: (b) => farbHex(b.farbe),
      beiTipp: (i) => { const b = g.boxen[i]; if (pinsel && b && db.pinsel) setze(b, db.pinsel); },
      beiAenderung: geaendert,
    });
    male();
  }

  // ---------------------------------------------------------------- Übersicht
  function uebersichtSeite() {
    let reiter = 'steine';
    const inhalt = h('div', { class: 'inhalt' }), leiste = h('div', { class: 'reiter' });
    const marke = (x, offen) => (offen ? h('span', { class: 'marke offen', textContent: 'offen' })
      : x.export ? h('span', { class: 'marke', textContent: 'hochgeladen' }) : h('span', { class: 'marke neu', textContent: 'neu' }));
    function male() {
      const tab = (wert, name, n) => h('button', { role: 'tab', 'aria-selected': String(reiter === wert), class: reiter === wert ? 'an' : '', onclick: () => { reiter = wert; male(); } },
        name, ' ', h('small', { textContent: n }));
      fuelle(leiste, h('div', { class: 'segment', role: 'tablist' }, tab('steine', 'Steine', db.steine.length), tab('gruppen', 'Gruppenfotos', db.gruppen.length)));
      const liste = reiter === 'steine'
        ? db.steine.slice().reverse().map((s) => h('div', { class: 'zeile', onclick: () => oeffne(steinSeite(s)) },
          h('img', { src: s.fotos[0] ? bildUrl(`klein/${s.fotos[0].datei}.jpg`) : '', loading: 'lazy', alt: '' }),
          h('div', { class: 'mitte' }, h('b', {}, `${schoen(s.teil)} · ${schoen(s.farbe)}`, marke(s)),
            h('span', { textContent: `${s.fotos.length} Foto${s.fotos.length === 1 ? '' : 's'}: ${s.fotos.map((f) => f.ansicht + (f.kamera ? ` (${kameraText(f.kamera)})` : '')).join(', ')}`
              + (s.hintergrund && s.hintergrund !== 'white_paper' ? ` · ${hgText(s.hintergrund)}` : '') + (s.split === 'test' ? ' · Test' : '') })), fleck(s.farbe, 22)))
        : db.gruppen.slice().reverse().map((g) => h('div', { class: 'zeile', onclick: () => oeffneGruppe(g) },
          h('img', { src: bildUrl(`klein/${g.datei}.jpg`), loading: 'lazy', alt: '' }),
          h('div', { class: 'mitte' }, h('b', {}, `${g.boxen.length} Boxen`, marke(g, !g.fertig)),
            h('span', { textContent: new Date(g.zeit).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }) }))));
      fuelle(inhalt, liste.length ? liste : h('p', { class: 'leise', textContent: 'Noch nichts aufgenommen.' }));
    }
    return { el: h('div', { class: 'seite' }, kopf('Übersicht', 'Ansehen, korrigieren, löschen'), leiste, inhalt), zeigen: male };
  }

  function steinSeite(s) {
    const inhalt = h('div', { class: 'inhalt' }), kopfzeile = h('div', {});
    function loesche() {
      s.fotos.forEach((f) => loescheBild(f.datei));
      db.steine.splice(db.steine.indexOf(s), 1);
      speichere();
    }
    function male() {
      fuelle(kopfzeile, kopf(`${schoen(s.teil)} · ${schoen(s.farbe)}`, teilInfo(s.teil).name));
      fuelle(inhalt, 
        h('div', { class: 'fotos' }, s.fotos.map((f) => {
          const c = h('canvas', { width: 320, height: 320 });
          ladeBild(bildUrl(`klein/${f.datei}.jpg`)).then((img) => {
            c.width = img.width; c.height = img.height;
            const x = c.getContext('2d');
            x.drawImage(img, 0, 0);
            x.strokeStyle = '#4FCB83'; x.lineWidth = 3;
            x.strokeRect(f.box[0] * c.width, f.box[1] * c.height, (f.box[2] - f.box[0]) * c.width, (f.box[3] - f.box[1]) * c.height);
          }, () => {});
          return h('button', { class: 'foto', onclick: () => bearbeite(f) }, c, h('span', { textContent: f.ansicht + (f.kamera ? ' · ' + kameraText(f.kamera) : '') }));
        })),
        h('p', { class: 'leise', textContent: 'Foto antippen: Box korrigieren, Ansicht ändern oder Foto löschen.' }),
        h('div', { style: 'display:flex;gap:10px;margin-top:8px' },
          h('button', { class: 'breit', textContent: 'Teil / Farbe ändern', onclick: async () => {
            const w = await waehleTeil('Welcher Stein?', false, s);
            if (w) { s.teil = w.teil; s.farbe = w.farbe; s.export = null; speichere(); male(); }
          } }),
          h('button', { class: 'gefahr', textContent: 'Stein löschen', onclick: async () => {
            if (await frage(`Diesen Stein mit ${s.fotos.length} Foto${s.fotos.length === 1 ? '' : 's'} löschen?`, 'Löschen', 'gefahr')) { loesche(); schliesse(); }
          } })));
    }
    async function bearbeite(f) {
      let bild;
      try { bild = await ladeBild(bildUrl(`bilder/${f.datei}.jpg`)); } catch (e) { toast('Das Foto fehlt'); return; }
      const erg = await pruefeBox(bild, f.box, `${schoen(s.teil)} · ${f.ansicht}`, { verwerfen: 'Foto löschen', gefahr: true, ok: 'Speichern' });
      if (erg === 'loeschen') {
        if (!(await frage('Dieses Foto löschen?', 'Löschen', 'gefahr'))) return;
        loescheBild(f.datei);
        s.fotos.splice(s.fotos.indexOf(f), 1);
        s.export = null;
        if (!s.fotos.length) { loesche(); schliesse(); return; }
        // brick_id ist der Name des ersten Fotos
        s.id = s.fotos[0].datei;
      } else if (erg) {
        f.box = erg;
        const a = await blatt('Welche Ansicht zeigt das Foto?', ANSICHTEN.map((x) => [x, x, x === f.ansicht ? 'haupt' : '']));
        if (a) f.ansicht = a;
        const k = await blatt('Von wo kam die Kamera?', KAMERAS.map(([x, text]) => [text, x, x === f.kamera ? 'haupt' : '']));
        if (k) f.kamera = k;
        s.export = null;
      } else return;
      speichere(); male();
    }
    return { el: h('div', { class: 'seite' }, kopfzeile, inhalt), zeigen: male };
  }

  // ---------------------------------------------------------------- Hochladen
  const csv = (zeilen) => zeilen.map((z) => z.join(',')).join('\n') + '\n';
  const zahl5 = (v) => Number(v).toFixed(5);
  /** Baut den Auftrag fürs ZIP im Format des Projekts (data/real/sorted + gruppen).
   *  wurzel: nur Steine dieses Datenordners (real_small oder backgrounds/real); ohne = alles (nur zum Zählen).
   *  Steine mit split (train/test) landen zusätzlich in split/<split>/ samt labels.csv, wie split.py es anlegt. */
  function exportAuftrag(alles, wurzel) {
    const bg = wurzel === BG_WURZEL;
    const steine = db.steine.filter((s) => s.fotos.length && (alles || !s.export) && (!wurzel || steinWurzel(s) === wurzel));
    const gruppen = !wurzel || wurzel === db.einst.wurzel ? db.gruppen.filter((g) => g.fertig && (alles || !g.export)) : [];
    const kopf = ['file', 'part', 'color', 'brick_id', 'view', 'kamera'].concat(bg ? ['hintergrund'] : []);
    const dateien = [], labels = [kopf], boxen = [['file', 'x_min', 'y_min', 'x_max', 'y_max', 'status']];
    const split = { train: [kopf], test: [kopf] };
    const gboxen = [['file', 'x_min', 'y_min', 'x_max', 'y_max', 'part', 'color']];
    let maxPx = 0;
    for (const s of steine) for (const f of s.fotos) {
      maxPx = Math.max(maxPx, f.w, f.h);
      const ziel = `${s.teil}/${f.datei}.jpg`;
      const zeile = [ziel, s.teil, s.farbe, s.id, f.ansicht, f.kamera || ''].concat(bg ? [s.hintergrund] : []);
      dateien.push([`bilder/${f.datei}.jpg`, `sorted/${ziel}`]);
      labels.push(zeile);
      boxen.push([ziel, ...f.box.map(zahl5), 'ok']);
      if (split[s.split]) { dateien.push([`bilder/${f.datei}.jpg`, `split/${s.split}/${ziel}`]); split[s.split].push(zeile); }
    }
    for (const g of gruppen) {
      maxPx = Math.max(maxPx, g.w, g.h);
      dateien.push([`bilder/${g.datei}.jpg`, `gruppen/${g.datei}.jpg`]);
      for (const b of g.boxen) gboxen.push([`${g.datei}.jpg`, ...b.b.map(zahl5), b.teil, b.farbe]);
    }
    const fotos = steine.reduce((n, s) => n + s.fotos.length, 0) + gruppen.length;
    const texte = [];
    if (steine.length) texte.push(['sorted/labels.csv', csv(labels)], ['sorted/boxes.csv', csv(boxen)]);
    if (gruppen.length) texte.push(['gruppen/boxes.csv', csv(gboxen)]);
    // max_px sagt dem Einsortier-Skript, ob das nach data/real_small (≤ 1600) oder data/real gehört
    texte.push(['info.json', JSON.stringify({ app: 'lego-label', max_px: maxPx })]);
    texte.push(['LIESMICH.txt', 'Aus der Handy-App „Lego Label“.\nsorted/ = Einzelsteine wie data/real/sorted (labels.csv, boxes.csv), gruppen/ = Gruppenfotos,\n'
      + 'gruppen/boxes.csv: eine Zeile pro Stein (Box relativ zur Bildgröße, part, color; part _unklar = unbekannt).\n'
      + 'Einsortieren am PC: einsortieren.py im Lego-Label-Ordner (Repo: tools/lego-label)\n']);
    // Fürs direkte Ergänzen des Datenordners in der Freigabe: dieselben Zeilen, einzeln mit ihrem Schlüssel (Bildpfad)
    const tabelle = (pfad, liste, raeumt) => ({ pfad, kopf: liste[0].join(','), raeumt, sortiert: false, zeilen: liste.slice(1).map((z) => [z[0], z.join(',')]) });
    const tabellen = [tabelle('sorted/labels.csv', labels, true), tabelle('sorted/boxes.csv', boxen, false)];
    for (const sp of ['train', 'test']) if (split[sp].length > 1) tabellen.push(tabelle(`split/${sp}/labels.csv`, split[sp], true));
    if (gruppen.length) tabellen.push(tabelle('gruppen/boxes.csv', gboxen, false));
    return { steine, gruppen, fotos, maxPx, auftrag: { name: `lego-label_${stempel()}.zip`, dateien: dateien.filter((d) => !d[1].startsWith('split/')), texte, tabellen, alleDateien: dateien } };
  }

  // ---------------------------------------------------------------- Testdaten auswählen
  // Jeder neue Stein (alle seine Fotos zusammen, sonst sähe das Modell denselben Stein im Training) kommt nach
  // train oder test. Fest zuerst: jeder Stein (Teil + Farbe) muss in train UND test vorkommen, danach auch jede
  // Kamera pro Stein (train vor test). Erst wenn das erfüllt ist, entscheidet der Ausgleich: gewählt wird, was die
  // Test-Anteile von Teil, Farbe, Ansicht, Kamera und Hintergrund näher an TEST_ANTEIL bringt – gezählt über alles,
  // was schon in der Freigabe liegt.
  const TEST_ANTEIL = 0.3;   // wie split.py
  const MERKMALE = ['part', 'color', 'view', 'kamera', 'hintergrund'];
  function zaehleSplit(texte) {
    const z = new Map(), abdeckung = new Map();
    for (const sp of ['train', 'test']) {
      const zeilen = (texte[sp] || '').split(/\r?\n/).filter((x) => x.trim());
      if (!zeilen.length) continue;
      const kopf = zeilen[0].replace('﻿', '').split(',');
      for (const zeile of zeilen.slice(1)) {
        const r = Object.fromEntries(kopf.map((k, i) => [k, zeile.split(',')[i] || '']));
        for (const m of MERKMALE) if (r[m]) zaehl(z, `${m}=${r[m]}`, sp, 1);
        for (const k of abdeckSchluessel(r.part, r.color, r.kamera)) merkeAbdeckung(abdeckung, k, sp, r.brick_id);
      }
    }
    return { z, abdeckung };
  }
  // Stufen der Pflicht-Abdeckung: erst Stein (Teil+Farbe), dann Stein+Kamera
  const abdeckSchluessel = (teil, farbe, kamera) => [`${teil}|${farbe}`, ...(kamera ? [`${teil}|${farbe}|${kamera}`] : [])];
  function merkeAbdeckung(a, k, sp, id) {
    if (!a.has(k)) a.set(k, { train: new Set(), test: new Set() });
    a.get(k)[sp].add(id);
  }
  function zaehl(z, k, sp, n) {
    if (!z.has(k)) z.set(k, { train: 0, test: 0 });
    z.get(k)[sp] += n;
  }
  function merkmaleVon(s, bg) {
    const m = new Map();
    for (const f of s.fotos) {
      const werte = { part: s.teil, color: s.farbe, view: f.ansicht, kamera: f.kamera, hintergrund: bg ? s.hintergrund : '' };
      for (const k of MERKMALE) if (werte[k]) m.set(`${k}=${werte[k]}`, (m.get(`${k}=${werte[k]}`) || 0) + 1);
    }
    return m;
  }
  function teileSplitZu(steine, stand, bg) {
    const { z, abdeckung } = stand;
    for (const s of steine) {
      const m = merkmaleVon(s, bg);
      const kosten = (sp) => {
        let summe = 0;
        for (const [k, n] of m) {
          const c = z.get(k) || { train: 0, test: 0 };
          const test = c.test + (sp === 'test' ? n : 0), gesamt = c.train + c.test + n;
          summe += Math.abs(test / gesamt - TEST_ANTEIL);
        }
        return summe;
      };
      const kamera = (s.fotos.find((f) => f.kamera) || {}).kamera || '';
      const stufen = abdeckSchluessel(s.teil, s.farbe, kamera);
      // Erste fehlende Pflicht entscheidet (train vor test); ist alles abgedeckt, der Anteils-Ausgleich
      let pflicht = null;
      for (const k of stufen) {
        const a = abdeckung.get(k);
        if (!a || !a.train.size) { pflicht = 'train'; break; }
        if (!a.test.size) { pflicht = 'test'; break; }
      }
      s.split = pflicht || (kosten('test') < kosten('train') ? 'test' : 'train');
      for (const [k, n] of m) zaehl(z, k, s.split, n);
      for (const k of stufen) merkeAbdeckung(abdeckung, k, s.split, s.id);
    }
  }
  const leseWartend = new Map();
  function liesFreigabe(ort, pfade) {
    return new Promise((ok, fehler) => {
      const id = 'l' + Date.now() + Math.random().toString(36).slice(2, 6);
      leseWartend.set(id, (m) => (m.fehler ? fehler(new Error(m.fehler)) : ok(m.texte)));
      N.liesFreigabe(JSON.stringify({ id, basis: ort.basis, token: ort.token, pfade }));
    });
  }
  // Steine dieses Datenordners, die noch keinen Split haben, zuordnen (bleibt danach fest, auch bei „Alles mitnehmen“)
  async function splitFuer(ort, wurzel, steine) {
    const neu = steine.filter((s) => !s.split);
    if (!neu.length) return 0;
    const texte = await liesFreigabe(ort, [`${wurzel}/split/train/labels.csv`, `${wurzel}/split/test/labels.csv`]);
    const stand = zaehleSplit({ train: texte[`${wurzel}/split/train/labels.csv`], test: texte[`${wurzel}/split/test/labels.csv`] });
    teileSplitZu(neu.sort((a, b) => a.zeit - b.zeit), stand, wurzel === BG_WURZEL);
    speichere();
    return neu.filter((s) => s.split === 'test').length;
  }
  /** In die Freigabe kommen nur Fotos im Format von real_small (compress: längste Seite 1600 px, JPEG 90). */
  async function verkleinereFuerFreigabe(e) {
    const zuGross = [...e.steine.flatMap((s) => s.fotos), ...e.gruppen].filter((f) => Math.max(f.w, f.h) > 1600);
    for (const f of zuGross) {
      const bild = await ladeBild(bildUrl(`bilder/${f.datei}.jpg`));
      const c = verkleinert(bild, bild.width, bild.height, 1600);
      if (!N.speicherBild(`bilder/${f.datei}.jpg`, b64(c, 0.9))) throw new Error('Speicher voll?');
      f.w = c.width; f.h = c.height;
    }
    if (zuGross.length) speichere();
    return zuGross.length;
  }
  function linkTeile(link) {
    const m = /^https:\/\/([^/\s]+)\/(?:index\.php\/)?s\/([A-Za-z0-9]+)\/?$/.exec(link.trim());
    return m ? { basis: `https://${m[1]}/public.php/webdav`, token: m[2] } : null;
  }
  let exportHoerer = null;
  window.vonNative = (m) => {
    if (m.art === 'export' && exportHoerer) exportHoerer(m);
    else if (m.art === 'gelesen' && leseWartend.has(m.id)) { const f = leseWartend.get(m.id); leseWartend.delete(m.id); f(m); }
  };

  function hochladeSeite() {
    let alles = false, laeuft = false;
    const inhalt = h('div', { class: 'inhalt' });
    const balken = h('div', {}), standText = h('div', { class: 'leise' });
    const link = h('input', { type: 'url', value: db.einst.link, placeholder: 'https://…/s/…', onchange: () => { db.einst.link = link.value.trim(); speichere(); } });
    const wurzel = h('input', { type: 'text', class: 'mono', value: db.einst.wurzel, placeholder: 'real_small', autocapitalize: 'off',
      onchange: () => { db.einst.wurzel = wurzel.value.trim().replace(/[^A-Za-z0-9_.\/-]/g, '').replace(/^\/+|\/+$|\.\./g, ''); wurzel.value = db.einst.wurzel; speichere(); } });
    const ordner = h('input', { type: 'text', class: 'mono', value: db.einst.ordner, placeholder: 'handy-uploads', autocapitalize: 'off',
      onchange: () => { db.einst.ordner = ordner.value.trim().replace(/[^A-Za-z0-9_.-]/g, ''); ordner.value = db.einst.ordner; speichere(); } });
    // Ein Auftrag an die Native-Seite; löst mit der Abschlussmeldung auf
    function laufe(a, beschreibung) {
      return new Promise((ok, fehler) => {
        exportHoerer = (m) => {
          if (m.stand === 'packen' || m.stand === 'senden') {
            balken.style.width = `${Math.round(100 * m.erledigt / Math.max(1, m.gesamt))}%`;
            standText.textContent = m.stand === 'packen' ? 'ZIP wird gepackt …'
              : `${beschreibung}: Fotos hochladen … ${(m.erledigt / 1048576).toFixed(1)} von ${(m.gesamt / 1048576).toFixed(1)} MB`;
            return;
          }
          exportHoerer = null;
          if (m.stand === 'fertig') ok(m); else fehler(new Error(m.grund));
        };
        N.exportiere(JSON.stringify(a));
      });
    }
    async function starte(ziel) {
      if (laeuft) return;
      const gesamt = exportAuftrag(alles);
      if (!gesamt.fotos) return toast('Es gibt nichts Neues zum Hochladen');
      if (ziel === 'downloads') {
        // ZIP wie bisher nur mit dem normalen Datenordner; Hintergrund-Fotos gehen nur direkt in die Freigabe
        const e = exportAuftrag(alles, db.einst.wurzel);
        if (!e.fotos) return toast('Hintergrund-Fotos gehen nur per „Zu Sciebo hochladen“', 4000);
        laeuft = true; male();
        try {
          const m = await laufe(Object.assign({}, e.auftrag, { ziel }), 'ZIP');
          e.steine.forEach((s) => { s.export = m.name; });
          e.gruppen.forEach((g) => { g.export = m.name; });
          db.letzterExport = { name: m.name, zeit: Date.now(), ziel, fotos: e.fotos };
          toast('ZIP liegt in Downloads/LegoLabel ✓', 3500);
        } catch (x) { db.letzterFehler = x.message; toast('Fehlgeschlagen: ' + x.message, 6000); }
        laeuft = false; speichere(); male();
        return;
      }
      const ort = linkTeile(db.einst.link);
      if (!ort) return toast('Der Freigabe-Link sieht nicht richtig aus (https://…/s/…)', 4000);
      if (!db.einst.wurzel) return toast('Der Datenordner fehlt (z. B. real_small)', 4000);
      try {
        if (gesamt.maxPx > 1600) { toast('Fotos werden auf 1600 px verkleinert …', 60000); await new Promise((r) => setTimeout(r, 30)); }
        await verkleinereFuerFreigabe(gesamt);
      } catch (x) { return toast('Verkleinern fehlgeschlagen: ' + x.message, 5000); }
      laeuft = true; male();
      const st = stempel(), berichte = [];
      let fotos = 0, test = 0;
      try {
        for (const wurzel of [db.einst.wurzel, BG_WURZEL]) {
          let e = exportAuftrag(alles, wurzel);
          if (!e.fotos) continue;
          standText.textContent = `${wurzel}: Testdaten auswählen …`;
          test += await splitFuer(ort, wurzel, e.steine);
          e = exportAuftrag(alles, wurzel);   // jetzt mit split/
          const a = Object.assign({}, e.auftrag, ort, { ziel, dateien: e.auftrag.alleDateien, wurzel,
            sicherung: (db.einst.ordner || 'handy-uploads') + '/sicherung', stempel: st });
          delete a.alleDateien;
          const m = await laufe(a, wurzel);
          e.steine.forEach((s) => { s.export = `${wurzel} ${st}`; });
          e.gruppen.forEach((g) => { g.export = `${wurzel} ${st}`; });
          berichte.push(m.bericht || wurzel);
          fotos += e.fotos;
          speichere();
        }
        db.letzterExport = { name: berichte.join(' · '), zeit: Date.now(), ziel, fotos };
        toast(`Hochgeladen ✓ (${fotos} Fotos${test ? `, ${test} Stein${test > 1 ? 'e' : ''} als Testdaten` : ''})`, 4000);
      } catch (x) {
        db.letzterFehler = x.message;
        toast('Fehlgeschlagen: ' + x.message, 6000);
      }
      laeuft = false; speichere(); male();
    }
    function male() {
      const e = exportAuftrag(alles), offen = db.gruppen.filter((g) => !g.fertig).length;
      let info = {};
      try { info = JSON.parse(N.info()); } catch (x) { /* nur Anzeige */ }
      balken.style.width = '0';
      standText.textContent = laeuft ? 'Wird vorbereitet …' : '';
      const feld = (titel, eingabe) => h('label', {}, h('span', { textContent: titel }), eingabe);
      fuelle(inhalt,
        h('section', { class: 'hochladekarte' },
          h('div', { class: 'leise', textContent: alles ? 'Alles Aufgenommene, auch schon Hochgeladenes' : 'Neu seit dem letzten Hochladen' }),
          h('div', { class: 'grosszahlen' },
            h('span', {}, h('b', { textContent: e.steine.length }), ' ', h('span', { textContent: 'Steine' })),
            h('span', {}, h('b', { textContent: e.fotos }), ' ', h('span', { textContent: 'Fotos' })),
            h('span', {}, h('b', { textContent: e.gruppen.length }), ' ', h('span', { textContent: 'Gruppen' }))),
          offen ? h('div', { class: 'hinweis klein', textContent: `${offen} Gruppenfoto${offen > 1 ? 's sind' : ' ist'} noch nicht fertig und bleib${offen > 1 ? 'en' : 't'} hier.` }) : null,
          h('button', { class: 'haupt gross-knopf', disabled: laeuft || !e.fotos, onclick: () => starte('sciebo') }, ikon('wolke', 20, 2.2), 'Zu Sciebo hochladen'),
          h('div', { class: 'reihe' },
            h('button', { class: 'breit klein leer', disabled: laeuft || !e.fotos, textContent: 'Als ZIP in Downloads', onclick: () => starte('downloads') }),
            h('button', { class: 'breit klein leer' + (alles ? ' an' : ''), 'aria-pressed': String(alles), disabled: laeuft, textContent: 'Alles mitnehmen', onclick: () => { alles = !alles; male(); } })),
          h('div', { class: 'balken', hidden: !laeuft }, balken), laeuft ? standText : null,
          h('div', { class: 'leise', style: 'font-size:12px;line-height:1.45' },
            `Ergänzt „${db.einst.wurzel}“ in der Freigabe direkt: Fotos in die Teile-Ordner, Zeilen an labels.csv und boxes.csv (vorher Sicherungskopie). `
            + `Fotos auf anderem Hintergrund kommen nach „${BG_WURZEL}“. Etwa ${Math.round(TEST_ANTEIL * 100)} % der neuen Steine gehen ausgeglichen in die Testdaten (split/test).`,
            db.letzterExport ? [h('br'), 'Zuletzt: ', h('span', { class: 'mono', textContent: db.letzterExport.name }),
              ` (${db.letzterExport.fotos} Fotos, ${new Date(db.letzterExport.zeit).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' })})`] : null)),
        h('h2', { textContent: 'Ziel' }),
        h('div', { class: 'felder' },
          feld('Freigabe-Link (Sciebo / Nextcloud, mit Hochladen-Recht)', link),
          feld('Datenordner in der Freigabe, der ergänzt wird', wurzel),
          feld('Ordner für Sicherungskopien der CSVs', ordner)),
        h('h2', { textContent: 'Fotos' }),
        h('div', { class: 'schalterzeile' },
          h('div', { class: 'mitte' }, h('b', { textContent: 'Auf 1600 px verkleinern' }),
            h('p', {}, db.einst.klein
              ? ['Wie das compress-Skript: JPEG 90, gehört nach ', h('span', { class: 'mono', style: 'font-size:12px', textContent: 'data/real_small' }), '. Gilt ab dem nächsten Foto.']
              : 'Aus: volle Auflösung (bis 2400 px), sinnvoll nur für „Als ZIP in Downloads“ – in die Freigabe kommen trotzdem 1600 px. Gilt ab dem nächsten Foto.')),
          h('button', { class: 'schalter', role: 'switch', 'aria-checked': String(!!db.einst.klein), 'aria-label': 'Auf 1600 px verkleinern',
            onclick: () => { db.einst.klein = !db.einst.klein; speichere(); male(); } })),
        h('div', { class: 'fusszeile', textContent: `Version ${info.version || '?'} · ${info.freiMB > 1024 ? (info.freiMB / 1024).toFixed(1) + ' GB' : (info.freiMB || 0) + ' MB'} frei` }),
        h('div', { class: 'fusszeile', style: 'margin-top:4px', textContent: `Daten: ${info.ordner || ''}` }));
    }
    return { el: h('div', { class: 'seite' }, kopf('Hochladen'), inhalt), zeigen: male, zurueck() { if (laeuft) toast('Hochladen läuft noch …'); else schliesse(); } };
  }

  // ---------------------------------------------------------------- los
  async function start() {
    lade();
    try {
      const [roh, farben] = await Promise.all([fetch('teile.json').then((r) => r.json()), fetch('farben.json').then((r) => r.json())]);
      // teile.json ist platzsparend: [id, name, projekt 0/1]
      TEILE = roh.map(([id, name, projekt]) => ({ id, name, projekt: !!projekt, bild: true, such: suchform(id + ' ' + name) }));
      TEILE.forEach((t) => teilVerzeichnis.set(t.id, t));
      FARBEN = farben;
    } catch (e) {
      toast('Teileliste fehlt', 5000);
    }
    try {
      // Box-Netz für Einzelsteine; ohne es bleibt der Vorschlag rein über Kanten
      const [spec, gewichte] = await Promise.all([fetch('boxnetz.json').then((r) => r.json()), fetch('boxnetz.bin').then((r) => r.arrayBuffer())]);
      Boxen.ladeNetz(spec, gewichte);
    } catch (e) {
      toast('Box-Netz fehlt – Vorschläge nur über Kanten', 4000);
    }
    oeffne(startSeite());
  }
  window.__ll = { db: () => db, suche: (text, n = 5) => { const p = suchplan(text); return [alleTeile().filter(p.passt).sort((a, b) => p.rang(a) - p.rang(b))].map((l) => [l.length, ...l.slice(0, n).map((t) => t.id + ' ' + t.name)])[0]; }, exportAuftrag, linkTeile };
  start();
})();
