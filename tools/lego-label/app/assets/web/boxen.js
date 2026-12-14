// Box-Vorschläge: Steine auf hellem Papier finden.
// einzeln(): Box-Netz (werkzeug/boxnetz) in zwei Blicken; ohne Netz der Nachbau von suggest_box aus dem Projekt
// (lego_scanner/preprocessing/boxes.py, hier einzelnAlt),
// gruppe(): viele Steine, zusätzlich nach Farbe getrennt, damit sich berührende Steine eigene Boxen bekommen.
// Eingabe ist immer RGBA (Uint8ClampedArray) in Arbeitsgröße; Ausgabe Boxen relativ 0..1 [x0, y0, x1, y1].
(function (root) {
  'use strict';

  const ARBEIT_EINZELN = 400, ARBEIT_GRUPPE = 640;

  // Gauß als drei Box-Filter hintereinander (wie PIL), Ränder werden fortgesetzt
  function weich(src, w, h, sigma) {
    const r = Math.max(1, Math.round(Math.sqrt(sigma * sigma * 12 / 3 + 1) / 2 - 0.5));
    let a = Float32Array.from(src), b = new Float32Array(w * h);
    for (let pass = 0; pass < 3; pass++) {
      boxZeilen(a, b, w, h, r);
      boxSpalten(b, a, w, h, r);
    }
    return a;
  }
  function boxZeilen(src, dst, w, h, r) {
    const n = 2 * r + 1;
    for (let y = 0; y < h; y++) {
      const o = y * w;
      let s = 0;
      for (let k = -r; k <= r; k++) s += src[o + Math.min(w - 1, Math.max(0, k))];
      for (let x = 0; x < w; x++) {
        dst[o + x] = s / n;
        s += src[o + Math.min(w - 1, x + r + 1)] - src[o + Math.max(0, x - r)];
      }
    }
  }
  function boxSpalten(src, dst, w, h, r) {
    const n = 2 * r + 1;
    for (let x = 0; x < w; x++) {
      let s = 0;
      for (let k = -r; k <= r; k++) s += src[Math.min(h - 1, Math.max(0, k)) * w + x];
      for (let y = 0; y < h; y++) {
        dst[y * w + x] = s / n;
        s += src[Math.min(h - 1, y + r + 1) * w + x] - src[Math.max(0, y - r) * w + x];
      }
    }
  }

  // Maximum (wachsen) bzw. Minimum (schrumpfen) im Quadrat mit Radius r
  function rang(mask, w, h, r, max) {
    const tmp = new Uint8Array(w * h), out = new Uint8Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      let v = max ? 0 : 1;
      for (let k = Math.max(0, x - r); k <= Math.min(w - 1, x + r); k++) {
        const m = mask[y * w + k];
        if (max ? m : !m) { v = max ? 1 : 0; break; }
      }
      tmp[y * w + x] = v;
    }
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      let v = max ? 0 : 1;
      for (let k = Math.max(0, y - r); k <= Math.min(h - 1, y + r); k++) {
        const m = tmp[k * w + x];
        if (max ? m : !m) { v = max ? 1 : 0; break; }
      }
      out[y * w + x] = v;
    }
    return out;
  }

  // Helligkeit, Sättigung, „dunkler als der Hintergrund“ und Kanten – die Zutaten beider Verfahren
  function merkmale(rgba, w, h, f) {
    const n = w * h;
    const hell = new Float32Array(n), satRoh = new Float32Array(n), ton = new Float32Array(n);
    for (let i = 0, p = 0; i < n; i++, p += 4) {
      const r = rgba[p], g = rgba[p + 1], b = rgba[p + 2];
      const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
      hell[i] = (r + g + b) / 3;
      satRoh[i] = d;
      let t = 0;
      if (d > 0) {
        if (mx === r) t = ((g - b) / d + 6) % 6;
        else if (mx === g) t = (b - r) / d + 2;
        else t = (r - g) / d + 4;
      }
      ton[i] = t * 60;
    }
    const grund = weich(hell, w, h, 40 * f);
    const satGrund = weich(satRoh, w, h, 40 * f);
    const glatt = weich(hell, w, h, 1.5 * f);
    const dunkler = new Float32Array(n), sat = new Float32Array(n), kante = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      dunkler[i] = (grund[i] - hell[i]) / Math.max(grund[i], 1);
      sat[i] = satRoh[i] - satGrund[i];
    }
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
      const i = y * w + x;
      const s = 8 * glatt[i] - glatt[i - 1] - glatt[i + 1] - glatt[i - w] - glatt[i + w]
        - glatt[i - w - 1] - glatt[i - w + 1] - glatt[i + w - 1] - glatt[i + w + 1];
      kante[i] = Math.min(255, Math.max(0, s));
    }
    return { hell, satRoh, ton, grund, dunkler, sat, kante };
  }

  function maske(m, w, h, kantenSchwelle) {
    const n = w * h, mask = new Uint8Array(n);
    const ry = Math.floor(h * 0.03), rx = Math.floor(w * 0.03);
    for (let y = ry; y < h - ry; y++) for (let x = rx; x < w - rx; x++) {
      const i = y * w + x;
      if (m.sat[i] > 30 || m.dunkler[i] > 0.5 || m.kante[i] > kantenSchwelle) mask[i] = 1;
    }
    return mask;
  }

  // Zusammenhängende Flächen (4er-Nachbarschaft). gleich(i, j) entscheidet, ob zwei Nachbarn zusammengehören.
  function flaechen(mask, w, h, gleich) {
    const n = w * h, marke = new Int32Array(n).fill(-1), liste = [], stapel = new Int32Array(n);
    for (let start = 0; start < n; start++) {
      if (!mask[start] || marke[start] >= 0) continue;
      const id = liste.length, pts = [];
      let oben = 0;
      stapel[oben++] = start;
      marke[start] = id;
      while (oben) {
        const i = stapel[--oben], x = i % w;
        pts.push(i);
        if (x > 0) besuche(i - 1, i);
        if (x < w - 1) besuche(i + 1, i);
        if (i >= w) besuche(i - w, i);
        if (i < n - w) besuche(i + w, i);
      }
      liste.push(pts);
      function besuche(j, von) {
        if (mask[j] && marke[j] < 0 && (!gleich || gleich(von, j))) { marke[j] = id; stapel[oben++] = j; }
      }
    }
    return liste;
  }

  function rahmen(pts, w) {
    let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1, sx = 0, sy = 0;
    for (const i of pts) {
      const x = i % w, y = (i - x) / w;
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
      sx += x; sy += y;
    }
    return { x0, y0, x1: x1 + 1, y1: y1 + 1, cx: sx / pts.length, cy: sy / pts.length, n: pts.length };
  }

  function relativ(r, w, h, rand) {
    return [Math.max(0, r.x0 / w - rand), Math.max(0, r.y0 / h - rand), Math.min(1, r.x1 / w + rand), Math.min(1, r.y1 / h + rand)];
  }

  // ---------------------------------------------------------------- Kanten-Verfahren (ein Stein)
  // Ein Stein hat scharfe Kanten (Umriss, Noppen), Schatten haben weiche. Gesucht wird der Haufen scharfer Kanten.
  function kanten(rgba, w, h, opt) {
    const n = w * h, f = Math.max(w, h) / 600;
    const kanal = [new Float32Array(n), new Float32Array(n), new Float32Array(n)];
    for (let i = 0, p = 0; i < n; i++, p += 4) { kanal[0][i] = rgba[p]; kanal[1][i] = rgba[p + 1]; kanal[2][i] = rgba[p + 2]; }
    const fein = new Float32Array(n), grob = new Float32Array(n);
    const steigung = (bild, ziel) => {
      for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
        const i = y * w + x, gx = bild[i + 1] - bild[i - 1], gy = bild[i + w] - bild[i - w];
        const g = Math.sqrt(gx * gx + gy * gy) / 2;
        if (g > ziel[i]) ziel[i] = g;
      }
    };
    for (const k of kanal) { steigung(weich(k, w, h, opt.sigmaFein * f), fein); steigung(weich(k, w, h, opt.sigmaGrob * f), grob); }
    // Rauschen: Median der Steigung (das meiste Bild ist Papier)
    const hist = new Uint32Array(512);
    for (let i = 0; i < n; i++) hist[Math.min(511, Math.round(fein[i] * 8))]++;
    let summe = 0, rauschen = 0;
    for (let k = 0; k < 512; k++) { summe += hist[k]; if (summe >= n / 2) { rauschen = k / 8; break; } }
    const hoch = Math.max(opt.hochMin, opt.hochRausch * rauschen), tief = Math.max(opt.tiefMin, opt.tiefRausch * rauschen);
    const rand = Math.round(Math.max(w, h) * 0.02);
    const schwach = new Uint8Array(n), stark = new Uint8Array(n);
    for (let y = rand; y < h - rand; y++) for (let x = rand; x < w - rand; x++) {
      const i = y * w + x, g = fein[i];
      if (g <= tief || g < opt.scharf * grob[i]) continue;
      schwach[i] = 1;
      if (g > hoch) stark[i] = 1;
    }
    return { schwach, stark, rand, rauschen, f };
  }

  // 8er-Nachbarschaft
  function flaechen8(mask, w, h) {
    const n = w * h, marke = new Int32Array(n).fill(-1), liste = [], stapel = new Int32Array(n);
    for (let start = 0; start < n; start++) {
      if (!mask[start] || marke[start] >= 0) continue;
      const id = liste.length, pts = [];
      let oben = 0;
      stapel[oben++] = start; marke[start] = id;
      while (oben) {
        const i = stapel[--oben], x = i % w, y = (i - x) / w;
        pts.push(i);
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          const xx = x + dx, yy = y + dy;
          if (xx < 0 || yy < 0 || xx >= w || yy >= h) continue;
          const j = yy * w + xx;
          if (mask[j] && marke[j] < 0) { marke[j] = id; stapel[oben++] = j; }
        }
      }
      liste.push(pts);
    }
    return { liste, marke };
  }

  // ---------------------------------------------------------------- Box-Netz (ein Stein)
  // Kleines Faltungsnetz, trainiert auf Renders und echten Fotos (werkzeug/boxnetz): Es hat gelernt, was Stein ist
  // und was Schatten, und liefert die Box grob. Die Kanten rücken sie danach pixelgenau zurecht.
  let NETZ = null;
  /** spec: Inhalt von boxnetz.json, puffer: ArrayBuffer von boxnetz.bin. */
  function ladeNetz(spec, puffer) { NETZ = { spec, g: new Float32Array(puffer) }; }

  // Faltung 3×3, Schrittweite 2, Rand 1, danach ReLU. Daten als Kanal-Zeile-Spalte.
  function falte(ein, cin, h, w, g, gewicht, bias, cout) {
    const ho = h >> 1, wo = w >> 1, fl = ho * wo, aus = new Float32Array(cout * fl);
    for (let co = 0; co < cout; co++) {
      const basis = co * fl;
      aus.fill(g[bias + co], basis, basis + fl);
      for (let ci = 0; ci < cin; ci++) {
        const e0 = ci * h * w, g0 = gewicht + (co * cin + ci) * 9;
        for (let ky = 0; ky < 3; ky++) for (let kx = 0; kx < 3; kx++) {
          const gw = g[g0 + ky * 3 + kx];
          for (let y = 0; y < ho; y++) {
            const yy = 2 * y + ky - 1;
            if (yy < 0 || yy >= h) continue;
            const zeile = e0 + yy * w + kx - 1, ziel = basis + y * wo;
            for (let x = (kx === 0 ? 1 : 0); x < wo; x++) aus[ziel + x] += gw * ein[zeile + 2 * x];
          }
        }
      }
    }
    for (let i = 0; i < aus.length; i++) if (aus[i] < 0) aus[i] = 0;
    return aus;
  }
  function voll(ein, g, s, relu) {
    const aus = new Float32Array(s.aus);
    for (let o = 0; o < s.aus; o++) {
      let v = g[s.bias + o];
      const g0 = s.gewicht + o * s.ein;
      for (let i = 0; i < s.ein; i++) v += g[g0 + i] * ein[i];
      aus[o] = relu && v < 0 ? 0 : v;
    }
    return aus;
  }
  /** eingabe: Float32Array, 3 Kanäle × G × G, Werte 0..1. Liefert {box: [x0, y0, x1, y1], sicher: 0..1}. */
  function netzVor(eingabe) {
    const { spec, g } = NETZ;
    let x = eingabe, kan = 3, seite = spec.groesse;
    const volle = [];
    for (const s of spec.schichten) {
      if (s.art === 'faltung') { x = falte(x, kan, seite, seite, g, s.gewicht, s.bias, s.aus); kan = s.aus; seite >>= 1; }
      else volle.push(s);
    }
    volle.forEach((s, i) => { x = voll(x, g, s, i < volle.length - 1); });
    const B = spec.stellen, box = [0, 0, 0, 0];
    let sicher = 1;
    for (let k = 0; k < 4; k++) {
      let mx = -Infinity;
      for (let b = 0; b < B; b++) mx = Math.max(mx, x[k * B + b]);
      let sum = 0, erw = 0, spitze = 0;
      for (let b = 0; b < B; b++) { const e = Math.exp(x[k * B + b] - mx); sum += e; erw += e * (b + 0.5) / B; }
      // wie viel der Verteilung liegt nah am Erwartungswert? (breit oder zweigipflig = unsicher)
      for (let b = 0; b < B; b++) if (Math.abs((b + 0.5) / B - erw / sum) < 2.5 / B) spitze += Math.exp(x[k * B + b] - mx);
      box[k] = erw / sum;
      sicher = Math.min(sicher, spitze / sum);
    }
    return { box, sicher };
  }
  /** Bild (RGBA, beliebige Größe) flächengemittelt auf G×G bringen und durchs Netz schicken. */
  function netzBox(rgba, w, h) {
    if (!NETZ) return null;
    const G = NETZ.spec.groesse, ein = new Float32Array(3 * G * G);
    for (let dy = 0; dy < G; dy++) {
      const y0 = Math.floor(dy * h / G), y1 = Math.max(y0 + 1, Math.floor((dy + 1) * h / G));
      for (let dx = 0; dx < G; dx++) {
        const x0 = Math.floor(dx * w / G), x1 = Math.max(x0 + 1, Math.floor((dx + 1) * w / G));
        let r = 0, gr = 0, b = 0;
        for (let y = y0; y < y1; y++) for (let x = x0, p = (y * w + x0) * 4; x < x1; x++, p += 4) { r += rgba[p]; gr += rgba[p + 1]; b += rgba[p + 2]; }
        const nn = (y1 - y0) * (x1 - x0) * 255, i = dy * G + dx;
        ein[i] = r / nn; ein[G * G + i] = gr / nn; ein[2 * G * G + i] = b / nn;
      }
    }
    return netzVor(ein);
  }

  const STANDARD = { sigmaFein: 1.0, sigmaGrob: 3.5, hochMin: 6, hochRausch: 6, tiefMin: 3, tiefRausch: 3.2, scharf: 1.5, luecke: 0.025, rand: 0.015, minStark: 3, tolBild: 0.012, tolStein: 0.08, anteil: 0.01, luft: 2.5, blicke: 2, modus: 'netz' };

  /** Ausschnitt (sx, sy, Seite ss in Pixeln, darf krumm sein) auf G×G bringen: je Zielpixel 3×3 bilineare Proben. */
  function netzAusschnitt(rgba, w, h, sx, sy, ss) {
    const G = NETZ.spec.groesse, ein = new Float32Array(3 * G * G), schritt = ss / G;
    for (let dy = 0; dy < G; dy++) for (let dx = 0; dx < G; dx++) {
      let r = 0, g = 0, b = 0;
      for (let py = 0; py < 3; py++) for (let px = 0; px < 3; px++) {
        const fx = Math.min(w - 1.001, Math.max(0, sx + (dx + (px + 0.5) / 3) * schritt - 0.5));
        const fy = Math.min(h - 1.001, Math.max(0, sy + (dy + (py + 0.5) / 3) * schritt - 0.5));
        const x0 = Math.floor(fx), y0 = Math.floor(fy), ax = fx - x0, ay = fy - y0;
        const p = (y0 * w + x0) * 4, q = p + w * 4;
        const g00 = (1 - ax) * (1 - ay), g10 = ax * (1 - ay), g01 = (1 - ax) * ay, g11 = ax * ay;
        r += rgba[p] * g00 + rgba[p + 4] * g10 + rgba[q] * g01 + rgba[q + 4] * g11;
        g += rgba[p + 1] * g00 + rgba[p + 5] * g10 + rgba[q + 1] * g01 + rgba[q + 5] * g11;
        b += rgba[p + 2] * g00 + rgba[p + 6] * g10 + rgba[q + 2] * g01 + rgba[q + 6] * g11;
      }
      const i = dy * G + dx;
      ein[i] = r / 2295; ein[G * G + i] = g / 2295; ein[2 * G * G + i] = b / 2295;   // 9 Proben × 255
    }
    return ein;
  }
  /**
   * Zwei Blicke: erst das ganze Bild, dann vergrößert der Bereich um den gefundenen Stein. Im zweiten Blick ist der
   * Stein groß im Bild, die Box wird entsprechend genauer. Liefert {box (relativ, eng), sicher} oder null.
   */
  function netzZweistufig(rgba, w, h, luft, blicke) {
    if (!NETZ) return null;
    let erg = netzBox(rgba, w, h);
    for (let n = 1; n < blicke; n++) {
      const b = erg.box, bw = (b[2] - b[0]) * w, bh = (b[3] - b[1]) * h;
      if (bw < 2 || bh < 2) break;
      const ss = Math.min(Math.max(w, h), Math.max(bw, bh) * luft, );
      let sx = (b[0] + b[2]) / 2 * w - ss / 2, sy = (b[1] + b[3]) / 2 * h - ss / 2;
      sx = Math.min(Math.max(0, sx), Math.max(0, w - ss)); sy = Math.min(Math.max(0, sy), Math.max(0, h - ss));
      const z = netzVor(netzAusschnitt(rgba, w, h, sx, sy, ss));
      erg = { box: [(sx + z.box[0] * ss) / w, (sy + z.box[1] * ss) / h, (sx + z.box[2] * ss) / w, (sy + z.box[3] * ss) / h], sicher: z.sicher, grob: erg };
    }
    return erg;
  }

  /** Scharfe Kanten als Maske (mit Hysterese). Liefert {kante, anzahl, k}. */
  function kantenMaske(rgba, w, h, opt) {
    const k = kanten(rgba, w, h, opt), n = w * h;
    const kante = new Uint8Array(n);
    let anzahl = 0;
    for (const z of flaechen8(k.schwach, w, h).liste) {
      let s = 0;
      for (const i of z) if (k.stark[i] && ++s >= opt.minStark) break;
      if (s < opt.minStark) continue;
      for (const i of z) kante[i] = 1;
      anzahl += z.length;
    }
    return { kante, anzahl, k };
  }

  /**
   * Netz + Kanten: Das Netz sagt, wo der Stein ist (ohne Schatten); jede Boxkante rückt dann auf die äußersten
   * scharfen Kanten in ihrer Nähe. opt.modus: 'netz' (nur Netz), 'kanten' (nur Kanten), sonst beides.
   */
  function einzelnNetz(rgba, w, h, optRoh) {
    const opt = Object.assign({}, STANDARD, optRoh || {});
    const netz = opt.modus === 'kanten' ? null : netzZweistufig(rgba, w, h, opt.luft, opt.blicke);
    if (!netz) return einzeln(rgba, w, h, optRoh);   // kein Netz geladen: altes Verfahren
    const N = [netz.box[0] * w, netz.box[1] * h, netz.box[2] * w, netz.box[3] * h];
    if (N[2] - N[0] < 2 || N[3] - N[1] < 2) return einzeln(rgba, w, h, optRoh);
    let box = { x0: N[0], y0: N[1], x1: N[2], y1: N[3] };
    if (opt.modus !== 'netz') {
      const m = kantenMaske(rgba, w, h, opt);
      const tol = opt.tolBild * Math.max(w, h) + opt.tolStein * Math.max(N[2] - N[0], N[3] - N[1]);
      const ax0 = Math.max(0, Math.floor(N[0] - tol)), ay0 = Math.max(0, Math.floor(N[1] - tol));
      const ax1 = Math.min(w - 1, Math.ceil(N[2] + tol)), ay1 = Math.min(h - 1, Math.ceil(N[3] + tol));
      const spalten = new Uint32Array(w), zeilen = new Uint32Array(h);
      let summe = 0;
      for (let y = ay0; y <= ay1; y++) for (let x = ax0; x <= ax1; x++) if (m.kante[y * w + x]) { spalten[x]++; zeilen[y]++; summe++; }
      if (summe >= 30 * m.k.f * m.k.f) {
        // äußerste Kanten, ohne die letzten paar Ausreißer-Pixel; nur so weit, wie die Toleranz um die Netz-Box reicht
        const schwelle = Math.max(2, opt.anteil * summe);
        const von = (zahl, a, b, schritt) => { let s = 0; for (let i = a; i !== b; i += schritt) { s += zahl[i]; if (s >= schwelle) return i; } return null; };
        const l = von(spalten, ax0, ax1 + 1, 1), r = von(spalten, ax1, ax0 - 1, -1), o = von(zeilen, ay0, ay1 + 1, 1), u = von(zeilen, ay1, ay0 - 1, -1);
        const nah = (wert, soll) => (wert !== null && Math.abs(wert - soll) <= tol ? wert : soll);
        box = { x0: nah(l, N[0]), y0: nah(o, N[1]), x1: nah(r === null ? null : r + 1, N[2]), y1: nah(u === null ? null : u + 1, N[3]) };
      }
    }
    return relativ(box, w, h, opt.rand);
  }

  function einzelnKanten(rgba, w, h, optRoh) {
    const opt = Object.assign({}, STANDARD, optRoh || {});
    const k = kanten(rgba, w, h, opt), n = w * h;
    // Hysterese: schwache Kantenzüge zählen nur, wenn starke Punkte darin liegen
    const zuege = flaechen8(k.schwach, w, h).liste;
    const kante = new Uint8Array(n);
    let gesamt = 0;
    for (const z of zuege) {
      let s = 0;
      for (const i of z) if (k.stark[i] && ++s >= opt.minStark) break;
      if (s < opt.minStark) continue;
      for (const i of z) kante[i] = 1;
      gesamt += z.length;
    }
    if (!gesamt) return null;
    // Haufen: Kanten, die näher als die Lücke beieinander liegen, gehören zusammen
    const r = Math.max(1, Math.round(opt.luecke * Math.max(w, h) / 2));
    const haufen = flaechen8(rang(kante, w, h, r, true), w, h);
    const info = haufen.liste.map(() => ({ x0: w, y0: h, x1: -1, y1: -1, n: 0, sx: 0, sy: 0 }));
    for (let i = 0; i < n; i++) {
      if (!kante[i]) continue;
      const a = info[haufen.marke[i]], x = i % w, y = (i - x) / w;
      if (x < a.x0) a.x0 = x; if (x > a.x1) a.x1 = x; if (y < a.y0) a.y0 = y; if (y > a.y1) a.y1 = y;
      a.n++; a.sx += x; a.sy += y;
    }
    let best = null, wert = 0;
    const diag = Math.hypot(w, h) / 2;
    for (const a of info) {
      if (!a.n) continue;
      const amRand = a.x0 <= k.rand + 1 || a.y0 <= k.rand + 1 || a.x1 >= w - k.rand - 2 || a.y1 >= h - k.rand - 2;
      const mitte = 1 - 0.6 * Math.hypot(a.sx / a.n - w / 2, a.sy / a.n - h / 2) / diag;
      const v = a.n * mitte * (amRand ? 0.25 : 1);
      if (v > wert) { wert = v; best = a; }
    }
    if (!best || best.n < 25 * k.f * k.f) return null;
    return relativ({ x0: best.x0, y0: best.y0, x1: best.x1 + 1, y1: best.y1 + 1 }, w, h, opt.rand);
  }

  /** Ein Stein pro Foto. Liefert eine Box oder null. */
  function einzeln(rgba, w, h) {
    const m = merkmale(rgba, w, h, 1), n = w * h;
    let mask = maske(m, w, h, 15);
    mask = rang(rang(mask, w, h, 2, true), w, h, 1, false);
    const stark = (i) => m.sat[i] > 30 || m.dunkler[i] > 0.5 || m.kante[i] > 60;
    const alle = flaechen(mask, w, h).filter((p) => p.length >= 30);
    let fest = alle.filter((p) => { let s = 0; for (const i of p) if (stark(i) && ++s >= 8) return true; return false; });
    const info = new Map(alle.map((p) => [p, rahmen(p, w)]));
    const groesse = Math.max(w, h);
    if (!fest.length) {
      const mitte = alle.filter((p) => Math.hypot(info.get(p).cx - w / 2, info.get(p).cy - h / 2) < 0.25 * groesse);
      if (!mitte.length) return null;
      fest = [mitte.reduce((a, b) => (b.length > a.length ? b : a))];
    }
    const haupt = fest.reduce((a, b) => (b.length > a.length ? b : a)), hi = info.get(haupt);
    const nah = (p, weit) => Math.hypot(info.get(p).cx - hi.cx, info.get(p).cy - hi.cy) < weit * groesse;
    const behalten = fest.filter((p) => p.length >= 0.05 * haupt.length && nah(p, 0.15));
    for (const p of alle) if (p !== haupt && !fest.includes(p) && nah(p, 0.04)) behalten.push(p);
    let pts = [].concat(...behalten);
    const kern = pts.filter((i) => m.sat[i] > 30 || m.dunkler[i] > 0.85 || m.kante[i] > 20);
    if (kern.length >= 20) pts = kern;
    return relativ(rahmen(pts, w), w, h, 0.02);
  }

  /** Viele Steine pro Foto. Liefert eine Liste von Boxen (kann leer sein). */
  function gruppe(rgba, w, h) {
    const f = Math.max(w, h) / ARBEIT_EINZELN, n = w * h;
    const m = merkmale(rgba, w, h, f);
    let mask = maske(m, w, h, 15);
    mask = rang(rang(mask, w, h, 2, true), w, h, 2, false);
    // Farbklasse: bunt (mit Farbton) oder unbunt (nur Helligkeit)
    const bunt = (i) => m.satRoh[i] > 38;
    // unbunt zerfällt in „schwarz“ und „grau/weiß“: Schatten sind nie so dunkel wie ein schwarzer Stein
    const klasse = (i) => (bunt(i) ? 2 : m.hell[i] < 0.42 * m.grund[i] ? 1 : 0);
    const RAD = Math.PI / 180;
    // Flächen wachsen von ruhigen Stellen (wenig Kante = mitten im Stein) aus und nehmen nur Nachbarn auf,
    // die zur mittleren Farbe der Fläche passen. So laufen sie nicht über Farbverläufe an Steinrändern hinweg.
    const reihenfolge = [];
    for (let i = 0; i < n; i++) if (mask[i]) reihenfolge.push(i);
    reihenfolge.sort((x, y) => m.kante[x] - m.kante[y]);
    const marke = new Uint8Array(n), stapel = new Int32Array(n);
    const minPix = 45 * f * f;
    let teile = [];
    for (const start of reihenfolge) {
      if (marke[start]) continue;
      const kl = klasse(start), istBunt = kl === 2;
      let cs = 0, sn = 0, sh = 0, anz = 0, oben = 0;
      let x0 = w, y0 = h, x1 = -1, y1 = -1;
      const nimm = (i) => {
        marke[i] = 1; stapel[oben++] = i; anz++;
        sh += m.hell[i];
        if (istBunt) { cs += Math.cos(m.ton[i] * RAD); sn += Math.sin(m.ton[i] * RAD); }
        const x = i % w, y = (i - x) / w;
        if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
      };
      const passt = (j) => {
        if (!mask[j] || marke[j] || klasse(j) !== kl) return false;
        if (!istBunt) return kl === 1 || Math.abs(m.hell[j] - sh / anz) < 30;
        const d = Math.abs(m.ton[j] - (Math.atan2(sn, cs) / RAD + 360) % 360);
        return Math.min(d, 360 - d) < 20;
      };
      nimm(start);
      while (oben) {
        const i = stapel[--oben], x = i % w;
        if (x > 0 && passt(i - 1)) nimm(i - 1);
        if (x < w - 1 && passt(i + 1)) nimm(i + 1);
        if (i >= w && passt(i - w)) nimm(i - w);
        if (i < n - w && passt(i + w)) nimm(i + w);
      }
      if (anz >= minPix) teile.push({ x0, y0, x1: x1 + 1, y1: y1 + 1, n: anz, bunt: istBunt, kl,
        ton: (Math.atan2(sn, cs) / RAD + 360) % 360, hell: sh / anz });
    }
    // zu groß = Schatten oder Papierrand
    teile = teile.filter((r) => (r.x1 - r.x0) * (r.y1 - r.y0) < 0.6 * n);
    teile.sort((a, b) => b.n - a.n);
    const aehnlich = (a, b) => {
      if (a.kl !== b.kl) return false;
      if (a.bunt) { const d = Math.abs(a.ton - b.ton); return Math.min(d, 360 - d) < 25; }
      return Math.abs(a.hell - b.hell) < 45;
    };
    const flaeche = (r) => (r.x1 - r.x0) * (r.y1 - r.y0);
    const schnitt = (a, b) => Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0)) * Math.max(0, Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0));
    // Bruchstücke desselben Steins (Noppen, Glanzlichter, Schattenseiten) in die größere Fläche aufnehmen
    const fertig = [];
    for (const r of teile) {
      let erledigt = false;
      for (const g of fertig) {
        const anteil = schnitt(r, g) / flaeche(r);
        if (anteil > 0.3 && aehnlich(r, g)) {
          g.x0 = Math.min(g.x0, r.x0); g.y0 = Math.min(g.y0, r.y0);
          g.x1 = Math.max(g.x1, r.x1); g.y1 = Math.max(g.y1, r.y1);
          erledigt = true; break;
        }
        if (anteil > 0.8 && r.n < 0.25 * g.n) { erledigt = true; break; }   // Loch, Röhre, Spiegelung im Stein
      }
      if (!erledigt && r.n >= 2.5 * minPix) fertig.push(r);
    }
    return fertig.map((r) => relativ(r, w, h, 0.004));
  }

  // Am PC (node) lassen sich Verfahren und Einstellungen für Messungen umschalten: ALT=1 bzw. OPT='{…}'
  const umgebung = typeof process !== 'undefined' && process.env ? process.env : {};
  const api = { einzeln: umgebung.ALT ? einzeln : (d, w, h) => einzelnNetz(d, w, h, umgebung.OPT ? JSON.parse(umgebung.OPT) : null), einzelnAlt: einzeln,
    hatNetz: () => !!NETZ, einzelnKanten, einzelnNetz, ladeNetz, netzVor, netzBox, gruppe, ARBEIT_EINZELN, ARBEIT_GRUPPE };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Boxen = api;
})(typeof self !== 'undefined' ? self : this);
