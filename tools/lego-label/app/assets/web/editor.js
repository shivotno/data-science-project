// Box-Editor auf einem Canvas: Boxen mit dem Finger ziehen, verschieben, neu aufziehen.
// Ein Finger bearbeitet, zwei Finger zoomen und verschieben das Bild. Beim Ziehen zeigt eine Lupe,
// was unter dem Finger liegt. Boxen sind relativ zum Bild (0..1): {b: [x0, y0, x1, y1], teil, farbe}.
(function (root) {
  'use strict';

  const GRIFF = 30;        // Fangradius der Kanten in CSS-Pixeln (die ganze Kante ist Griff, nicht nur die Mitte)
  const ECKE = 16;         // Ecken greifen nur, wenn man sie ziemlich genau trifft – meist will man eine Kante
  const MIN = 0.006;       // kleinste Kantenlänge einer Box, relativ
  const GRIFFE = { nw: [0, 1], n: [null, 1], ne: [2, 1], e: [2, null], se: [2, 3], s: [null, 3], sw: [0, 3], w: [0, null] };

  /**
   * opt: { canvas, bild (Image/Canvas), w, h, boxen, mehrere (bool),
   *        beschriftung(box) → Text, farbe(box) → CSS-Farbe für den Farbpunkt,
   *        beiAenderung(), beiTipp(index) }
   */
  function Editor(opt) {
    const cv = opt.canvas, ctx = cv.getContext('2d');
    const st = {
      boxen: opt.boxen, wahl: opt.mehrere ? -1 : (opt.boxen.length ? 0 : -1),
      s: 1, ox: 0, oy: 0, bw: 1, bh: 1, zeiger: new Map(), aktion: null, lupe: null, geplant: false,
    };
    const W = opt.w, H = opt.h;

    // -- Geometrie: Bildpixel ↔ Canvas (CSS-Pixel)
    const zuSchirm = (nx, ny) => [st.ox + nx * W * st.s, st.oy + ny * H * st.s];
    const zuBild = (x, y) => [(x - st.ox) / (W * st.s), (y - st.oy) / (H * st.s)];
    const klemm = (v) => Math.min(1, Math.max(0, v));
    const passend = () => Math.min(st.bw / W, st.bh / H);

    function messen() {
      const r = cv.getBoundingClientRect(), dpr = root.devicePixelRatio || 1;
      st.bw = r.width; st.bh = r.height;
      cv.width = Math.round(r.width * dpr); cv.height = Math.round(r.height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    function ganz() {
      st.s = passend();
      st.ox = (st.bw - W * st.s) / 2; st.oy = (st.bh - H * st.s) / 2;
      plane();
    }
    /** Auf eine Box zoomen, nur wenig Luft drumherum: die Box füllt fast das Fenster, Fehler an den Kanten fallen auf. */
    function zoomAuf(b) {
      const bw = (b[2] - b[0]) * W, bh = (b[3] - b[1]) * H;
      const rand = Math.max(bw, bh) * 0.12 + 0.006 * Math.max(W, H);
      st.s = Math.min(st.bw / (bw + 2 * rand), st.bh / (bh + 2 * rand), passend() * 12);
      st.s = Math.max(st.s, passend());
      st.ox = st.bw / 2 - (b[0] + b[2]) / 2 * W * st.s;
      st.oy = st.bh / 2 - (b[1] + b[3]) / 2 * H * st.s;
      begrenze(); plane();
    }
    function begrenze() {
      // Das Bild darf nicht ganz aus dem Fenster rutschen
      const bw = W * st.s, bh = H * st.s, luft = 60;
      st.ox = bw <= st.bw ? (st.bw - bw) / 2 : Math.min(luft, Math.max(st.bw - bw - luft, st.ox));
      st.oy = bh <= st.bh ? (st.bh - bh) / 2 : Math.min(luft, Math.max(st.bh - bh - luft, st.oy));
    }

    // -- Zeichnen
    function plane() {
      if (st.geplant) return;
      st.geplant = true;
      requestAnimationFrame(() => { st.geplant = false; male(); });
    }
    function male() {
      ctx.clearRect(0, 0, st.bw, st.bh);
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(opt.bild, st.ox, st.oy, W * st.s, H * st.s);
      st.boxen.forEach((box, i) => { if (i !== st.wahl) maleBox(box, false); });
      if (st.wahl >= 0 && st.boxen[st.wahl]) maleBox(st.boxen[st.wahl], true);
      if (st.lupe) maleLupe();
    }
    function maleBox(box, gewaehlt) {
      const [x0, y0] = zuSchirm(box.b[0], box.b[1]), [x1, y1] = zuSchirm(box.b[2], box.b[3]);
      const fertig = !opt.mehrere || !!box.teil;
      ctx.lineWidth = gewaehlt ? 3 : 2;
      ctx.setLineDash(fertig ? [] : [7, 5]);
      ctx.strokeStyle = '#000a';
      ctx.strokeRect(x0 - 1, y0 - 1, x1 - x0 + 2, y1 - y0 + 2);
      ctx.strokeStyle = gewaehlt ? '#F5C518' : fertig ? '#4FCB83' : '#F3F3F0';
      ctx.strokeRect(x0, y0, x1 - x0, y1 - y0);
      ctx.setLineDash([]);
      const text = opt.beschriftung ? opt.beschriftung(box) : '';
      if (text) {
        ctx.font = '600 12px Inter, system-ui, sans-serif';
        const punkt = opt.farbe && opt.farbe(box);
        const tw = ctx.measureText(text).width + (punkt ? 26 : 10);
        const ty = y0 > 22 ? y0 - 20 : y0 + 2;
        ctx.fillStyle = '#4FCB83';
        ctx.fillRect(x0, ty, tw, 18);
        if (punkt) {
          ctx.fillStyle = punkt;
          ctx.beginPath(); ctx.arc(x0 + 10, ty + 9, 5, 0, 7); ctx.fill();
          ctx.strokeStyle = '#0B2416'; ctx.lineWidth = 1; ctx.stroke();
        }
        ctx.fillStyle = '#0B2416';
        ctx.textBaseline = 'middle';
        ctx.fillText(text, x0 + (punkt ? 20 : 5), ty + 9.5);
      }
      if (gewaehlt) {
        for (const [gx, gy, name] of griffPunkte(box)) {
          ctx.fillStyle = '#F3F3F0'; ctx.strokeStyle = '#F5C518'; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.arc(gx, gy, name.length === 2 ? 5 : 8, 0, 7); ctx.fill(); ctx.stroke();
        }
      }
    }
    function griffPunkte(box) {
      const [x0, y0] = zuSchirm(box.b[0], box.b[1]), [x1, y1] = zuSchirm(box.b[2], box.b[3]);
      const xm = (x0 + x1) / 2, ym = (y0 + y1) / 2;
      const alle = [[x0, y0, 'nw'], [xm, y0, 'n'], [x1, y0, 'ne'], [x1, ym, 'e'], [x1, y1, 'se'], [xm, y1, 's'], [x0, y1, 'sw'], [x0, ym, 'w']];
      // kleine Boxen bekommen nur Eckgriffe, sonst liegen die Griffe übereinander
      return alle.filter(([, , name]) => name.length === 2 || (name === 'n' || name === 's' ? x1 - x0 : y1 - y0) >= 70);
    }
    /** Griff unter dem Finger: Ecke nur ganz nah dran, sonst die nächste Kante irgendwo auf ihrer Länge → [gx, gy, name]. */
    function griffBei(box, p) {
      const [x0, y0] = zuSchirm(box.b[0], box.b[1]), [x1, y1] = zuSchirm(box.b[2], box.b[3]);
      let best = null, bd = ECKE;
      for (const [gx, gy, name] of [[x0, y0, 'nw'], [x1, y0, 'ne'], [x1, y1, 'se'], [x0, y1, 'sw']]) {
        const d = Math.hypot(p[0] - gx, p[1] - gy);
        if (d < bd) { bd = d; best = [gx, gy, name]; }
      }
      if (best) return best;
      bd = GRIFF;
      const auf = (v, a, b) => v >= a - 10 && v <= b + 10, kl = (v, a, b) => Math.min(b, Math.max(a, v));
      const kanten = [
        [auf(p[0], x0, x1), Math.abs(p[1] - y0), kl(p[0], x0, x1), y0, 'n'],
        [auf(p[0], x0, x1), Math.abs(p[1] - y1), kl(p[0], x0, x1), y1, 's'],
        [auf(p[1], y0, y1), Math.abs(p[0] - x0), x0, kl(p[1], y0, y1), 'w'],
        [auf(p[1], y0, y1), Math.abs(p[0] - x1), x1, kl(p[1], y0, y1), 'e'],
      ];
      for (const [ok, d, gx, gy, name] of kanten) if (ok && d < bd) { bd = d; best = [gx, gy, name]; }
      return best;
    }
    function maleLupe() {
      // Vergrößerter Ausschnitt um den Punkt, an dem gezogen wird – der Finger verdeckt ihn sonst
      const R = 62, Z = 2.6, [nx, ny] = st.lupe.punkt;
      const links = st.lupe.finger[0] > st.bw / 2 || st.lupe.finger[1] > R * 2 + 40;
      const cx = links ? R + 10 : st.bw - R - 10, cy = R + 10;
      const z = st.s * Z;
      ctx.save();
      ctx.beginPath(); ctx.arc(cx, cy, R, 0, 7); ctx.clip();
      ctx.fillStyle = '#0c0d0f'; ctx.fillRect(cx - R, cy - R, 2 * R, 2 * R);
      ctx.drawImage(opt.bild, cx - nx * W * z, cy - ny * H * z, W * z, H * z);
      const box = st.boxen[st.wahl];
      if (box) {
        ctx.strokeStyle = '#fff'; ctx.lineWidth = 1.5;
        ctx.strokeRect(cx + (box.b[0] - nx) * W * z, cy + (box.b[1] - ny) * H * z, (box.b[2] - box.b[0]) * W * z, (box.b[3] - box.b[1]) * H * z);
      }
      ctx.restore();
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(cx, cy, R, 0, 7); ctx.stroke();
    }

    // -- Finger
    function ort(e) {
      const r = cv.getBoundingClientRect();
      return [e.clientX - r.left, e.clientY - r.top];
    }
    function runter(e) {
      e.preventDefault();
      try { cv.setPointerCapture(e.pointerId); } catch (x) { /* nur Komfort */ }
      const p = ort(e);
      st.zeiger.set(e.pointerId, p);
      if (st.zeiger.size === 2) {
        abbrechen();
        const [a, b] = [...st.zeiger.values()];
        st.aktion = { art: 'zwei', d: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, m: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], s: st.s, ox: st.ox, oy: st.oy };
        return;
      }
      if (st.zeiger.size > 2) return;
      const box = st.boxen[st.wahl];
      if (box) {
        const best = griffBei(box, p);
        if (best) {
          st.aktion = { art: 'griff', griff: best[2], start: p, versatz: [best[0] - p[0], best[1] - p[1]], vorher: box.b.slice(), index: st.wahl, bewegt: false };
          return;
        }
        const [nx, ny] = zuBild(p[0], p[1]);
        if (nx >= box.b[0] && nx <= box.b[2] && ny >= box.b[1] && ny <= box.b[3]) {
          st.aktion = { art: 'schieb', start: p, vorher: box.b.slice(), index: st.wahl, bewegt: false };
          return;
        }
      }
      st.aktion = { art: 'offen', start: p };
    }
    function bewegt(e) {
      if (!st.zeiger.has(e.pointerId)) return;
      const p = ort(e);
      st.zeiger.set(e.pointerId, p);
      const a = st.aktion;
      if (!a) return;
      if (a.art === 'zwei') {
        if (st.zeiger.size < 2) return;
        const [f, g] = [...st.zeiger.values()];
        const d = Math.hypot(f[0] - g[0], f[1] - g[1]) || 1, m = [(f[0] + g[0]) / 2, (f[1] + g[1]) / 2];
        const neu = Math.min(passend() * 12, Math.max(passend() * 0.8, a.s * d / a.d));
        // Der Bildpunkt unter der Fingermitte bleibt unter der Fingermitte
        st.ox = m[0] - (a.m[0] - a.ox) * neu / a.s;
        st.oy = m[1] - (a.m[1] - a.oy) * neu / a.s;
        st.s = neu;
        begrenze(); plane();
        return;
      }
      if (a.art === 'offen') {
        if (Math.hypot(p[0] - a.start[0], p[1] - a.start[1]) < 12) return;
        // Ziehen im Freien = neue Box aufziehen
        const anker = zuBild(a.start[0], a.start[1]).map(klemm);
        let index = 0, vorher = null, angelegt = true;
        if (opt.mehrere || !st.boxen.length) { st.boxen.push({ b: [anker[0], anker[1], anker[0], anker[1]], teil: '', farbe: '' }); index = st.boxen.length - 1; }
        else { vorher = st.boxen[0].b.slice(); angelegt = false; }
        st.wahl = index;
        st.aktion = { art: 'neu', anker, index, vorher, neuAngelegt: angelegt };
      }
      const akt = st.aktion, box = st.boxen[akt.index];
      if (akt.art === 'neu') {
        const [nx, ny] = zuBild(p[0], p[1]).map(klemm);
        box.b = [Math.min(akt.anker[0], nx), Math.min(akt.anker[1], ny), Math.max(akt.anker[0], nx), Math.max(akt.anker[1], ny)];
        st.lupe = { punkt: [nx, ny], finger: p };
      } else if (akt.art === 'griff') {
        if (!akt.bewegt && Math.hypot(p[0] - akt.start[0], p[1] - akt.start[1]) < 6) return;
        akt.bewegt = true;
        const [nx, ny] = zuBild(p[0] + akt.versatz[0], p[1] + akt.versatz[1]).map(klemm);
        const [ix, iy] = GRIFFE[akt.griff], b = box.b;
        if (ix === 0) b[0] = Math.min(nx, b[2] - MIN); else if (ix === 2) b[2] = Math.max(nx, b[0] + MIN);
        if (iy === 1) b[1] = Math.min(ny, b[3] - MIN); else if (iy === 3) b[3] = Math.max(ny, b[1] + MIN);
        // Lupe auf die Stelle der Kante, an der der Finger ist (nicht die Kantenmitte)
        const [fx, fy] = zuBild(p[0], p[1]).map(klemm);
        st.lupe = { punkt: [ix === null ? Math.min(b[2], Math.max(b[0], fx)) : b[ix], iy === null ? Math.min(b[3], Math.max(b[1], fy)) : b[iy]], finger: p };
      } else if (akt.art === 'schieb') {
        const dx = (p[0] - akt.start[0]) / (W * st.s), dy = (p[1] - akt.start[1]) / (H * st.s);
        if (!akt.bewegt && Math.hypot(p[0] - akt.start[0], p[1] - akt.start[1]) < 6) return;
        akt.bewegt = true;
        const v = akt.vorher, bw = v[2] - v[0], bh = v[3] - v[1];
        const x0 = Math.min(1 - bw, Math.max(0, v[0] + dx)), y0 = Math.min(1 - bh, Math.max(0, v[1] + dy));
        box.b = [x0, y0, x0 + bw, y0 + bh];
      }
      plane();
    }
    function hoch(e) {
      if (!st.zeiger.has(e.pointerId)) return;
      const p = st.zeiger.get(e.pointerId);
      st.zeiger.delete(e.pointerId);
      const a = st.aktion;
      if (!a) return;
      if (a.art === 'zwei') { if (st.zeiger.size < 2) st.aktion = st.zeiger.size ? { art: 'ruhe' } : null; return; }
      if (a.art === 'ruhe') { if (!st.zeiger.size) st.aktion = null; return; }
      st.aktion = null; st.lupe = null;
      if (a.art === 'offen' || ((a.art === 'schieb' || a.art === 'griff') && !a.bewegt)) {
        tipp(p);
      } else if (a.art === 'neu') {
        const b = st.boxen[a.index].b;
        if (b[2] - b[0] < MIN || b[3] - b[1] < MIN) {
          if (a.neuAngelegt) { st.boxen.splice(a.index, 1); st.wahl = -1; }
          else if (a.vorher) st.boxen[a.index].b = a.vorher;
        } else geaendert();
      } else geaendert();
      plane();
    }
    function abbrechen() {
      const a = st.aktion;
      if (!a) return;
      if (a.art === 'neu' && a.neuAngelegt) { st.boxen.splice(a.index, 1); st.wahl = -1; }
      else if (a.vorher && st.boxen[a.index]) st.boxen[a.index].b = a.vorher;
      st.aktion = null; st.lupe = null;
      plane();
    }
    function tipp(p) {
      if (!opt.mehrere) return;
      const [nx, ny] = zuBild(p[0], p[1]);
      const treffer = [];
      st.boxen.forEach((box, i) => { if (nx >= box.b[0] && nx <= box.b[2] && ny >= box.b[1] && ny <= box.b[3]) treffer.push(i); });
      // kleinste zuerst; nochmal tippen wandert zur nächstgrößeren darunter
      const fl = (i) => (st.boxen[i].b[2] - st.boxen[i].b[0]) * (st.boxen[i].b[3] - st.boxen[i].b[1]);
      treffer.sort((x, y) => fl(x) - fl(y));
      const stelle = treffer.indexOf(st.wahl);
      st.wahl = treffer.length ? treffer[(stelle + 1) % treffer.length] : -1;
      if (opt.beiTipp) opt.beiTipp(st.wahl);
      if (opt.beiAenderung) opt.beiAenderung();
    }
    function geaendert() { if (opt.beiAenderung) opt.beiAenderung(); }

    cv.addEventListener('pointerdown', runter);
    cv.addEventListener('pointermove', bewegt);
    cv.addEventListener('pointerup', hoch);
    cv.addEventListener('pointercancel', (e) => { st.zeiger.delete(e.pointerId); abbrechen(); });
    const beobachter = new ResizeObserver(() => { messen(); begrenze(); male(); });
    beobachter.observe(cv);
    messen(); ganz();

    return {
      get wahl() { return st.wahl; },
      set wahl(i) { st.wahl = i; plane(); },
      get boxen() { return st.boxen; },
      setze(boxen) { st.boxen = boxen; st.wahl = opt.mehrere ? -1 : (boxen.length ? 0 : -1); plane(); },
      ganz, zoomAuf, neu: plane,
      ende() { beobachter.disconnect(); },
    };
  }

  root.Editor = Editor;
})(window);
