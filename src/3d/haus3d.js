/* Das Haus macht mit: Haus in 3D. MIT License, Copyright (c) 2026 Rene Staude

   Das Haus in echtem 3D. Sonne, Himmel und Lampen werden über viele Einzelbilder gemittelt, dadurch entstehen weiche Schatten.
   Boden, Wände, Fenster und Möbel entstehen aus dem Grundriss, den der Kunde zieht.

   Ablauf: zeige() nimmt den Plan, baue() setzt daraus das Haus zusammen, takt() zeichnet Bild für Bild.
   Nach außen gibt es nur window.H3, siehe ganz unten. Gebaut wird die Datei mit build.mjs, die Möbel
   kommen aus furniture/build_furniture.py. */
import * as T from 'three';
import M3 from './furniture.json';
const Z = 0.5, // Meter je Rasterfeld
  H = 1.25, // so hoch sind die aufgeschnittenen Wände
  AB = 3.8, // Abstand der Stockwerke, wenn alle zu sehen sind
  // Halton-Folge: gleichmäßig verteilte Zufallswerte für die Einzelbilder
  hal = (i, b) => {
    let f = 1,
      r = 0;
    while (i > 0) {
      f /= b;
      r += f * (i % b);
      i = Math.floor(i / b);
    }
    return r;
  };
let R, // Zeichner von three.js
  sz, // Szene
  cam, // Kamera
  cv, // Leinwand
  ziel, // ein Einzelbild
  summe, // alle Einzelbilder zusammengezählt
  quad, // Fläche über das ganze Bild, dazu qs und qc
  qs,
  qc,
  mMisch, // zählt ein Bild dazu
  mAus, // zeigt den Durchschnitt
  welt, // das fertige Haus
  sonne,
  himmel,
  amb,
  lampen = [],
  n = 0, // gezeichnete Einzelbilder
  lauf = 0, // laufende Anforderung an den Browser
  schl = '', // Schlüssel des gebauten Hauses
  o = null, // was gezeigt werden soll
  mitte = new T.Vector3(),
  rad = 6, // Umkreis des Hauses
  mats = {},
  PROBEN = 72, // so viele Einzelbilder ergeben das fertige Bild
  geht = null;
const farbe = h => new T.Color(h);
// Bilder für Holzboden und Fliesen
function bretter(c1, c2, fug) {
  const k = document.createElement('canvas');
  k.width = k.height = 512;
  const c = k.getContext('2d');
  let s = 7;
  const z = () => (s = (s * 16807) % 2147483647) / 2147483647;
  const a = farbe(c1),
    b = farbe(c2);
  for (let r = 0; r < 10; r++) {
    let x = -z() * 260;
    while (x < 512) {
      const w = 250,
        f = a.clone().lerp(b, z());
      c.fillStyle = '#' + f.getHexString(T.SRGBColorSpace);
      c.fillRect(x, r * 51.2, w, 51.2);
      c.globalAlpha = 0.07;
      for (let i = 0; i < 26; i++) {
        c.fillStyle = z() > 0.5 ? '#000' : '#fff';
        c.fillRect(x + z() * w, r * 51.2 + z() * 50, 40 + z() * 150, 1);
      }
      c.globalAlpha = 1;
      c.fillStyle = fug;
      c.fillRect(x, r * 51.2, 1.4, 51.2);
      x += w;
    }
    c.fillStyle = fug;
    c.fillRect(0, r * 51.2, 512, 1.4);
  }
  const t = new T.CanvasTexture(k);
  t.colorSpace = T.SRGBColorSpace;
  t.wrapS = t.wrapT = T.RepeatWrapping;
  t.anisotropy = 8;
  return t;
}
function fliesen(c1, fug) {
  const k = document.createElement('canvas');
  k.width = k.height = 256;
  const c = k.getContext('2d');
  c.fillStyle = c1;
  c.fillRect(0, 0, 256, 256);
  c.fillStyle = fug;
  for (const i of [0, 128]) {
    c.fillRect(i, 0, 2, 256);
    c.fillRect(0, i, 256, 2);
  }
  const t = new T.CanvasTexture(k);
  t.colorSpace = T.SRGBColorSpace;
  t.wrapS = t.wrapT = T.RepeatWrapping;
  t.anisotropy = 8;
  return t;
}
// Material nach Namen, jedes nur einmal
function mat(k) {
  if (mats[k]) return mats[k];
  const d = M3.materials[k] || ['#ffffff', 0.6],
    p = { color: farbe(d[0]), roughness: d[1] };
  if (k === 'steel') Object.assign(p, { metalness: 0.5, roughness: 0.35 });
  if (k === 'glass') Object.assign(p, { transparent: true, opacity: 0.32, roughness: 0.08, depthWrite: false });
  if (k === 'water') p.roughness = 0.12;
  if (k === 'holz')
    Object.assign(p, { color: farbe('#fff'), map: bretter('#cba982', '#b58f66', '#8d6c49'), roughness: 0.5 });
  if (k === 'dunkel') Object.assign(p, { color: farbe('#fff'), map: fliesen('#54565a', '#3d3f43'), roughness: 0.35 });
  if (k === 'hellf') Object.assign(p, { color: farbe('#fff'), map: fliesen('#cdd2d5', '#aeb4b8'), roughness: 0.4 });
  if (k === 'beton') p.color = farbe('#aeb2b6');
  if (k === 'rollo') p.color = farbe('#9aa1a8');
  if (k === 'akz') return (mats[k] = new T.MeshBasicMaterial({ color: farbe('#ff6a1f'), toneMapped: false }));
  if (k === 'kappe') p.color = farbe('#cfd3d7');
  if (k === 'rasen') p.color = farbe('#a9bd98');
  const m = new T.MeshStandardMaterial(p);
  m.envMapIntensity = 0.35;
  return (mats[k] = m);
}
// Sammler: je Material eine Geometrie, damit nur wenige Zeichenaufrufe nötig sind
function sammler() {
  const g = {};
  const hol = m => (g[m] = g[m] || { p: [], n: [], u: [], i: [] });
  return {
    g,
    kiste(m, x0, y0, z0, x1, y1, z1, oben) {
      if (x1 - x0 < 0.001 || y1 - y0 < 0.001 || z1 - z0 < 0.001) return;
      const F = [
        [
          [1, 0, 0],
          [
            [x1, y0, z1],
            [x1, y0, z0],
            [x1, y1, z0],
            [x1, y1, z1],
          ],
        ],
        [
          [-1, 0, 0],
          [
            [x0, y0, z0],
            [x0, y0, z1],
            [x0, y1, z1],
            [x0, y1, z0],
          ],
        ],
        [
          [0, 0, 1],
          [
            [x0, y0, z1],
            [x1, y0, z1],
            [x1, y1, z1],
            [x0, y1, z1],
          ],
        ],
        [
          [0, 0, -1],
          [
            [x1, y0, z0],
            [x0, y0, z0],
            [x0, y1, z0],
            [x1, y1, z0],
          ],
        ],
        [
          [0, 1, 0],
          [
            [x0, y1, z1],
            [x1, y1, z1],
            [x1, y1, z0],
            [x0, y1, z0],
          ],
        ],
        [
          [0, -1, 0],
          [
            [x0, y0, z0],
            [x1, y0, z0],
            [x1, y0, z1],
            [x0, y0, z1],
          ],
        ],
      ];
      for (const [nn, q] of F) {
        const G = hol(nn[1] === 1 && oben ? oben : m),
          b = G.p.length / 3;
        for (const v of q) {
          G.p.push(...v);
          G.n.push(...nn);
          G.u.push(v[0] / 2.4, v[2] / 2.4);
        }
        G.i.push(b, b + 1, b + 2, b, b + 2, b + 3);
      }
    },
    form(m, sh, y0, y1) {
      const e = new T.ExtrudeGeometry(sh, {
        depth: y1 - y0,
        bevelEnabled: true,
        bevelSize: 0.03,
        bevelThickness: 0.03,
        bevelSegments: 2,
        curveSegments: 10,
      });
      e.rotateX(Math.PI / 2);
      e.translate(0, y1, 0);
      const G = hol(m),
        b = G.p.length / 3,
        p = e.attributes.position,
        q = e.attributes.normal;
      for (let i = 0; i < p.count; i++) {
        G.p.push(p.getX(i), p.getY(i), p.getZ(i));
        G.n.push(q.getX(i), q.getY(i), q.getZ(i));
        G.u.push(0, 0);
        G.i.push(b + i);
      }
    },
    ding(d, x, y, z, k = 1) {
      for (const [m, vo, vn, io, ni, w] of d.p) {
        const G = hol(m),
          b = G.p.length / 3,
          p = new Int16Array(roh, vo, vn * 3),
          q = new Int8Array(roh, vo + vn * 6, vn * 3),
          ix = w === 2 ? new Uint16Array(roh, io, ni) : new Uint32Array(roh, io, ni);
        for (let i = 0; i < vn; i++) {
          G.p.push((p[i * 3] / 2000) * k + x, (p[i * 3 + 1] / 2000) * k + y, (p[i * 3 + 2] / 2000) * k + z);
          G.n.push(q[i * 3] / 127, q[i * 3 + 1] / 127, q[i * 3 + 2] / 127);
          G.u.push(0, 0);
        }
        for (const i of ix) G.i.push(b + i);
      }
    },
    fertig(gr) {
      for (const [m, G] of Object.entries(g)) {
        const e = new T.BufferGeometry();
        e.setAttribute('position', new T.Float32BufferAttribute(G.p, 3));
        e.setAttribute('normal', new T.Float32BufferAttribute(G.n, 3));
        e.setAttribute('uv', new T.Float32BufferAttribute(G.u, 2));
        e.setIndex(G.i);
        const me = new T.Mesh(e, mat(m));
        me.castShadow = m !== 'glass' && m !== 'akz';
        me.receiveShadow = m !== 'akz';
        if (m === 'glass') me.renderOrder = 2;
        gr.add(me);
      }
    },
  };
}
let roh = null;
const GR = {
  eg: { wohnen: [5, 7], kueche: [4, 4], flur: [4, 3] },
  og: { schlafen: [4.5, 4], kind: [4.5, 4], bad: [3, 3], treppe: [6, 3] },
  dg: { buero: [6.4, 4.6] },
  kg: { wasch: [5, 4], technik: [4, 4], keller: [9, 3] },
};
const art = q => ({ sonst: '', draussen: '' })[q.t] ?? q.t ?? '',
  BOD = { kueche: 'dunkel', bad: 'dunkel', wasch: 'hellf', technik: 'beton', keller: 'beton' };
// Ein Stockwerk: Böden, Wände, Fenster, Türen, Möbel
function stockwerk(S, s, y, garten) {
  const Q = o.plan.filter(q => q.s === s),
    wem = (x, z) => Q.findIndex(q => x > q.x * Z && x < (q.x + q.w) * Z && z > q.y * Z && z < (q.y + q.h) * Z);
  if (!Q.length) return;
  for (const q of Q)
    (S.kiste('beton', q.x * Z - 0.3, y - 0.3, q.y * Z - 0.3, (q.x + q.w) * Z + 0.3, y - 0.001, (q.y + q.h) * Z + 0.3),
      S.kiste(BOD[art(q)] || 'holz', q.x * Z, y - 0.02, q.y * Z, (q.x + q.w) * Z, y + 0.02, (q.y + q.h) * Z));
  // Wandkanten sammeln, zu Zügen verbinden
  const K = new Map(),
    rein = (wa, a, b) => {
      const k = `${wa}|${a}|${b}`;
      if (!K.has(k)) {
        const m = 0.1,
          x = a * Z,
          z = b * Z,
          p = wa ? wem(x + 0.25, z - m) : wem(x - m, z + 0.25),
          q = wa ? wem(x + 0.25, z + m) : wem(x + m, z + 0.25);
        if (p !== q) K.set(k, { wa, l: wa ? b : a, t: wa ? a : b, p, q });
      }
    };
  for (const q of Q) {
    for (let i = 0; i < q.w; i++) {
      rein(1, q.x + i, q.y);
      rein(1, q.x + i, q.y + q.h);
    }
    for (let i = 0; i < q.h; i++) {
      rein(0, q.x, q.y + i);
      rein(0, q.x + q.w, q.y + i);
    }
  }
  const zug = [],
    gr = {};
  for (const k of K.values()) (gr[`${k.wa}|${k.l}|${k.p}|${k.q}`] = gr[`${k.wa}|${k.l}|${k.p}|${k.q}`] || []).push(k);
  for (const l of Object.values(gr)) {
    l.sort((a, b) => a.t - b.t);
    let c = null;
    for (const k of l) {
      if (c && k.t === c.b) c.b++;
      else zug.push((c = { wa: k.wa, l: k.l, a: k.t, b: k.t + 1, p: k.p, q: k.q }));
    }
  }
  const wand = (z, a, b, y0, y1, m, d0, d1, kap) => {
    const l = z.l * Z;
    if (z.wa) S.kiste(m, a, y + y0, l + d0, b, y + y1, l + d1, kap);
    else S.kiste(m, l + d0, y + y0, a, l + d1, y + y1, b, kap);
  };
  const laengste = {};
  for (const z of zug)
    if (z.p < 0 || z.q < 0) {
      const i = Math.max(z.p, z.q);
      if (!laengste[i] || z.b - z.a > laengste[i].b - laengste[i].a) laengste[i] = z;
    }
  const innen = zug.filter(z => z.p >= 0 && z.q >= 0),
    WEG = ['flur', 'treppe', 'keller', ''],
    offen = z => {
      const pa = [art(Q[z.p]), art(Q[z.q])];
      return z.b - z.a >= 3 && (WEG.some(x => pa.includes(x)) || (pa.includes('wohnen') && pa.includes('kueche')));
    };
  const mitTuer = new Set();
  for (const z of innen)
    if (offen(z)) {
      z.auf = 1;
      mitTuer.add(z.p);
      mitTuer.add(z.q);
    }
  Q.forEach((q, i) => {
    if (mitTuer.has(i)) return;
    const z = innen.filter(z => (z.p === i || z.q === i) && z.b - z.a >= 2).sort((a, b) => b.b - b.a - a.b + a.a)[0];
    if (z) {
      z.auf = 1;
      mitTuer.add(z.p);
      mitTuer.add(z.q);
    }
  });
  for (const z of zug) {
    const a = z.a * Z,
      b = z.b * Z,
      len = z.b - z.a;
    if (z.p >= 0 && z.q >= 0) {
      const A1 = art(Q[z.p]),
        B1 = art(Q[z.q]),
        pa = [A1, B1],
        off = pa.includes('wohnen') && pa.includes('kueche') && len >= 3;
      let t0 = 0,
        t1 = 0;
      if (z.auf) {
        const n2 = off ? Math.min(4, len - 2) : 2;
        let s0 = Math.floor((len - n2) / 2);
        if (pa.includes('kind') || pa.includes('technik')) s0 = 0;
        t0 = a + s0 * Z + (off ? 0 : 0.06);
        t1 = a + (s0 + n2) * Z - (off ? 0 : 0.06);
      }
      if (t1) {
        wand(z, a - 0.06, t0, 0, H, 'iwall', -0.06, 0.06, 'kappe');
        wand(z, t1, b + 0.06, 0, H, 'iwall', -0.06, 0.06, 'kappe');
        wand(z, t0, t1, 0, 0.025, 'oak', -0.06, 0.06);
      } else wand(z, a - 0.06, b + 0.06, 0, H, 'iwall', -0.06, 0.06, 'kappe');
      continue;
    }
    const aus = z.p < 0 ? -1 : 1,
      d0 = aus < 0 ? -0.3 : 0,
      d1 = aus < 0 ? 0 : 0.3,
      i = Math.max(z.p, z.q),
      q = Q[i],
      rm = art(q),
      frei = (t, v) => (z.wa ? wem(t, z.l * Z + v) : wem(z.l * Z + v, t)) < 0,
      a2 = frei(a - 0.15, aus * 0.15) && frei(a - 0.15, -aus * 0.15) ? a - 0.3 : a,
      b2 = frei(b + 0.15, aus * 0.15) && frei(b + 0.15, -aus * 0.15) ? b + 0.3 : b;
    let f0 = 0,
      f1 = 0,
      sill = 0.85,
      tuer = 0;
    const unten = z.wa && aus > 0;
    if (rm === 'flur' && s === 0 && unten && len >= 5 && Q.findIndex(x => art(x) === 'flur') === i) {
      f0 = a + 1;
      f1 = f0 + 1;
      tuer = 1;
    } else if (rm === 'wohnen' && laengste[i] === z) {
      f0 = (a + b) / 2 - 1.1 + (len > 9 ? 1.1 : 0);
      f1 = f0 + 2.4;
      f1 = Math.min(f1, b - 0.4);
      sill = 0.03;
    } else if ((rm !== 'flur' || s !== 0) && len >= 5 && !(s < 0 && !(z.wa && aus < 0)) && rm !== 'keller') {
      f0 = (a + b) / 2 - 0.75;
      f1 = f0 + 1.5;
      if (s < 0) sill = 1;
    }
    if (!f1) {
      wand(z, a2, b2, -0.02, H, 'wall', d0, d1, 'kappe');
      continue;
    }
    wand(z, a2, f0, -0.02, H, 'wall', d0, d1, 'kappe');
    wand(z, f1, b2, -0.02, H, 'wall', d0, d1, 'kappe');
    const m1 = aus * 0.15;
    if (tuer) {
      wand(z, f0, f1, -0.02, 0.02, 'stone', d0, d1);
      wand(z, f0 + 0.02, f1 - 0.02, 0.02, H, 'oak', m1 - 0.035, m1 + 0.035);
      wand(z, f1 - 0.2, f1 - 0.16, 0.55, 1.0, 'steel', m1 + 0.04, m1 + 0.08);
      continue;
    }
    if (sill > 0.1) wand(z, f0, f1, -0.02, sill, 'wall', d0, d1, 'white');
    else wand(z, f0, f1, -0.02, 0.02, 'stone', d0, d1);
    const st = o.raum(q.r),
      zu = st && st.rollladen != null && st.rollladen < 40,
      auf = st && st.fenster && laengste[i] === z,
      fm = auf ? 'akz' : 'frame';
    if (zu) wand(z, f0, f1, sill, H - 0.01, 'rollo', m1 + aus * 0.06 - 0.015, m1 + aus * 0.06 + 0.015);
    else if (!auf) wand(z, f0, f1, sill, H - 0.01, 'glass', m1 - 0.012, m1 + 0.012);
    const nf = f1 - f0 > 2 ? 3 : 2;
    for (let j = 0; j <= nf; j++) {
      const t = f0 + 0.025 + (j * (f1 - f0 - 0.05)) / nf;
      wand(z, t - 0.025, t + 0.025, sill, H + 0.002, fm, m1 - 0.03, m1 + 0.03);
    }
    wand(z, f0, f1, sill, sill + 0.05, fm, m1 - 0.03, m1 + 0.03);
  }
  // Möbel: am Rand bleiben sie am Rand, in der Mitte wandern sie mit. Was nicht mehr passt, bleibt weg.
  for (const q of Q) {
    const k = art(q),
      haus = Object.keys(GR).find(f => GR[f][k]);
    const g = haus && GR[haus][k];
    if (!g) continue;
    const W = q.w * Z,
      D = q.h * Z;
    for (const d of M3.items) {
      if (d.r !== k) continue;
      const [b0, b1, b2, b3] = d.b,
        pos = (v, lo, hi, a0, a1) => (v + lo < 0.8 ? v : a0 - (v + hi) < 0.8 ? a1 - (a0 - v) : (v * a1) / a0),
        x = pos(d.x, b0, b2, g[0], W),
        z = pos(d.y, b1, b3, g[1], D);
      if (x + b0 < -0.08 || x + b2 > W + 0.08 || z + b1 < -0.08 || z + b3 > D + 0.08) continue;
      S.ding(d, q.x * Z + x, y + 0.02, q.y * Z + z);
    }
  }
  if (garten) {
    const x0 = Math.min(...Q.map(q => q.x)) * Z - 3.6,
      x1 = Math.max(...Q.map(q => q.x + q.w)) * Z + 1.4,
      z0 = Math.min(...Q.map(q => q.y)) * Z - 1.4,
      z1 = Math.max(...Q.map(q => q.y + q.h)) * Z + 2.1,
      r = 0.9,
      eck = (a, b, c, d, r2) => {
        const f = new T.Shape();
        f.moveTo(a + r2, b);
        f.lineTo(c - r2, b);
        f.absarc(c - r2, b + r2, r2, -Math.PI / 2, 0);
        f.lineTo(c, d - r2);
        f.absarc(c - r2, d - r2, r2, 0, Math.PI / 2);
        f.lineTo(a + r2, d);
        f.absarc(a + r2, d - r2, r2, Math.PI / 2, Math.PI);
        f.lineTo(a, b + r2);
        f.absarc(a + r2, b + r2, r2, Math.PI, Math.PI * 1.5);
        return f;
      };
    S.form('kappe', eck(x0, z0, x1, z1, r), y - 0.62, y - 0.34);
    S.form('rasen', eck(x0 + 0.16, z0 + 0.16, x1 - 0.16, z1 - 0.16, r - 0.1), y - 0.36, y - 0.2);
    const w = Q.find(q => art(q) === 'wohnen'),
      fl = Q.find(q => art(q) === 'flur'),
      D = k => M3.items.find(d => d.k === k),
      hl = x0 + 3.3;
    if (w && w.x * Z - hl < 0.5) {
      const tz = (w.y + w.h) * Z;
      S.kiste('deck', x0 + 0.45, y - 0.22, Math.max(z0 + 0.6, tz - 4.4), hl, y - 0.1, tz);
      const mx = x0 + 1.9,
        mz = tz - 2.2;
      S.ding(D('gtable90'), mx, y - 0.1, mz);
      for (const v of [-0.42, 0.42]) {
        S.ding(D('gchair270'), mx - 0.72, y - 0.1, mz + v);
        S.ding(D('gchair90'), mx + 0.72, y - 0.1, mz + v);
      }
    }
    if (fl) {
      const fx = fl.x * Z + 1;
      S.kiste('stone', fx - 0.1, y - 0.22, (fl.y + fl.h) * Z + 0.3, fx + 1.1, y - 0.12, z1 - 0.1);
    }
    S.kiste('hedge', x0 + 0.3, y - 0.25, z0 + 0.3, x1 - 3, y + 0.55, z0 + 0.62);
    S.kiste('hedge', x0 + 0.3, y - 0.25, z0 + 0.62, x0 + 0.62, y + 0.55, z0 + 3);
    for (const [bx, bz, bk] of [
      [x1 - 0.8, z0 + 0.8, 0.8],
      [x0 + 1.3, z1 - 1.1, 1.05],
      [x0 + 7, z1 - 0.8, 0.65],
    ])
      S.ding(D('baum'), bx, y - 0.22, bz, bk);
  }
}
// Setzt alle gezeigten Stockwerke zusammen
function baue() {
  if (welt) {
    sz.remove(welt);
    welt.traverse(x => x.geometry && x.geometry.dispose());
  }
  welt = new T.Group();
  lampen.forEach(l => {
    sz.remove(l, l.target);
    l.dispose();
  });
  lampen = [];
  const alle = o.s === 'alle',
    st = alle ? o.st : [o.s],
    S = sammler();
  for (const s of st) stockwerk(S, s, alle ? s * AB : 0, !alle && s === 0);
  const w = o.plan[o.wahl];
  if (w && st.includes(w.s)) {
    const y = alle ? w.s * AB : 0,
      a = w.x * Z,
      b = w.y * Z,
      c = a + w.w * Z,
      d = b + w.h * Z,
      k = 0.05;
    S.kiste('akz', a, y + 0.03, b, c, y + 0.05, b + k);
    S.kiste('akz', a, y + 0.03, d - k, c, y + 0.05, d);
    S.kiste('akz', a, y + 0.03, b, a + k, y + 0.05, d);
    S.kiste('akz', c - k, y + 0.03, b, c, y + 0.05, d);
  }
  S.fertig(welt);
  sz.add(welt);
  const box = new T.Box3().setFromObject(welt),
    v = box.getSize(new T.Vector3());
  box.getCenter(mitte);
  rad = v.length() / 2;
  mitte.y = alle ? mitte.y : 0.1;
  for (const q of o.plan.filter(q => st.includes(q.s) && q.r)) {
    const r = o.raum(q.r);
    if (!r || !r.licht) continue;
    const y = alle ? q.s * AB : 0,
      l = new T.SpotLight(farbe('#ffb877'), 0, alle ? 3.3 : 0, 1.3, 0.6, alle ? 1 : 1.7);
    l.userData = {
      x: (q.x + q.w / 2) * Z,
      y: y + 2.35,
      z: (q.y + q.h / 2) * Z,
      i: (r.licht / 100) * Math.min(1.5, (Math.sqrt(q.w * q.h) * Z) / 4.4),
    };
    l.position.set(l.userData.x, l.userData.y, l.userData.z);
    l.target.position.set(l.userData.x, y, l.userData.z);
    if (!alle) {
      l.castShadow = true;
      l.shadow.mapSize.set(1024, 1024);
      l.shadow.bias = -0.0015;
      l.shadow.normalBias = 0.02;
      l.shadow.camera.near = 0.3;
      l.shadow.camera.far = 12;
    }
    sz.add(l, l.target);
    lampen.push(l);
  }
  for (const l of [sonne, himmel]) {
    const c = l.shadow.camera;
    c.left = c.bottom = -rad;
    c.right = c.top = rad;
    c.near = 0.1;
    c.far = rad * 4;
    c.updateProjectionMatrix();
  }
}
// Sonne, Himmel und Lampen passend zur Tageszeit
function licht() {
  const t = !o.nacht;
  sonne.color.set(t ? '#fff0db' : '#a9c4ff');
  himmel.color.set(t ? '#d6e6ff' : '#6f86b4');
  sonne.userData.i = t ? 2.5 : 0.3;
  himmel.userData.i = t ? 4.2 : 1.05;
  amb.color.set(t ? '#f3efe9' : '#5c6c8c');
  amb.intensity = t ? 0.75 : 0.42;
  lampen.forEach(l => {
    l.userData.k = (t ? 5.5 : 17) * l.userData.i;
  });
}
// Richtet three.js einmal ein. Ohne WebGL 2 bleibt es bei der Liste der Räume
function anlegen() {
  if (geht !== null) return geht;
  try {
    cv = document.createElement('canvas');
    cv.id = 'g3c';
    cv.setAttribute('role', 'img');
    R = new T.WebGLRenderer({
      canvas: cv,
      alpha: true,
      antialias: false,
      premultipliedAlpha: true,
      preserveDrawingBuffer: true,
      powerPreference: 'high-performance',
    });
    if (!R.capabilities.isWebGL2) throw 0;
  } catch (x) {
    return (geht = false);
  }
  const b = atob(M3.geometry),
    u = new Uint8Array(b.length);
  for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i);
  roh = u.buffer;
  R.shadowMap.enabled = true;
  R.shadowMap.type = T.PCFShadowMap;
  R.toneMapping = T.AgXToneMapping;
  R.toneMappingExposure = 1.4;
  R.setClearColor(0, 0);
  R.autoClear = true;
  sz = new T.Scene();
  cam = new T.PerspectiveCamera(20, 1, 1, 200);
  sonne = new T.DirectionalLight();
  himmel = new T.DirectionalLight();
  for (const l of [sonne, himmel]) {
    l.castShadow = true;
    l.shadow.mapSize.set(2048, 2048);
    l.shadow.bias = -0.0006;
    l.shadow.normalBias = 0.025;
    sz.add(l, l.target);
  }
  amb = new T.AmbientLight();
  sz.add(amb);
  qs = new T.Scene();
  qc = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const vs = 'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}';
  mMisch = new T.ShaderMaterial({
    uniforms: { t: { value: null }, w: { value: 1 } },
    vertexShader: vs,
    fragmentShader:
      'uniform sampler2D t;uniform float w;varying vec2 v;void main(){vec4 c=min(texture2D(t,v),vec4(40.));gl_FragColor=c*w;}',
    blending: T.CustomBlending,
    blendSrc: T.OneFactor,
    blendDst: T.OneFactor,
    blendSrcAlpha: T.OneFactor,
    blendDstAlpha: T.OneFactor,
    depthTest: false,
    depthWrite: false,
    toneMapped: false,
  });
  mAus = new T.ShaderMaterial({
    uniforms: { t: { value: null }, w: { value: 1 } },
    vertexShader: vs,
    fragmentShader:
      'uniform sampler2D t;uniform float w;varying vec2 v;void main(){vec4 c=texture2D(t,v)*w;float a=clamp(c.a,0.,1.);gl_FragColor=vec4(c.rgb/max(a,.001),1.);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\nfloat y=dot(gl_FragColor.rgb,vec3(.3,.59,.11));gl_FragColor.rgb=clamp(mix(vec3(y),gl_FragColor.rgb,1.18),0.,1.);gl_FragColor=vec4(gl_FragColor.rgb*a,a);}',
    depthTest: false,
    depthWrite: false,
    blending: T.NoBlending,
  });
  quad = new T.Mesh(new T.PlaneGeometry(2, 2), mMisch);
  quad.frustumCulled = false;
  qs.add(quad);
  return (geht = true);
}
// Passt die Bildgröße an die Seite an
function groesse() {
  const B = cv.clientWidth,
    Ho = cv.clientHeight,
    dp = Math.min(2, devicePixelRatio || 1);
  if (!B || !Ho) return false;
  const w = Math.round(B * dp),
    h = Math.round(Ho * dp);
  if (!ziel || ziel.width !== w || ziel.height !== h) {
    R.setPixelRatio(1);
    R.setSize(w, h, false);
    if (ziel) {
      ziel.dispose();
      summe.dispose();
    }
    ziel = new T.WebGLRenderTarget(w, h, { type: T.HalfFloatType });
    summe = new T.WebGLRenderTarget(w, h, { type: T.FloatType, depthBuffer: false });
    if (!R.extensions.has('EXT_float_blend')) {
      summe.dispose();
      summe = new T.WebGLRenderTarget(w, h, { type: T.HalfFloatType, depthBuffer: false });
    }
    n = 0;
  }
  return true;
}
// Stellt die Kamera so, dass das ganze Haus zu sehen ist
function blick() {
  const E = o.kipp,
    a = cv.clientWidth / cv.clientHeight,
    f = (cam.fov * Math.PI) / 180,
    di = new T.Vector3(Math.cos(E) * Math.sin(o.dreh), Math.sin(E), Math.cos(E) * Math.cos(o.dreh));
  cam.aspect = a;
  cam.position.copy(mitte).addScaledVector(di, 40);
  cam.lookAt(mitte);
  cam.updateMatrixWorld();
  cam.updateProjectionMatrix();
  // so weit heran, dass das Haus gerade hineinpasst
  let mx = 0;
  const b = new T.Box3().setFromObject(welt),
    v = new T.Vector3();
  for (let i = 0; i < 8; i++) {
    v.set(i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z).applyMatrix4(
      cam.matrixWorldInverse,
    );
    const t = Math.tan(f / 2);
    mx = Math.max(mx, Math.abs(v.x) / (t * a) + v.z + 40, Math.abs(v.y) / t + v.z + 40);
  }
  cam.position.copy(mitte).addScaledVector(di, mx * 1.0);
  cam.near = Math.max(0.5, mx - rad * 2);
  cam.far = mx + rad * 2;
  cam.updateMatrixWorld();
  cam.updateProjectionMatrix();
}
// Ein Einzelbild mit leicht versetzter Sonne, Himmel und Lampen
function probe() {
  const i = n + 1,
    w = ziel.width,
    h = ziel.height;
  cam.setViewOffset(w, h, hal(i, 2) - 0.5, hal(i, 3) - 0.5, w, h);
  const s0 = o.nacht ? [-0.45, 0.8, 0.5] : [-0.55, 0.74, 0.3],
    j = 0.07;
  sonne.position
    .set(s0[0] + (hal(i, 5) - 0.5) * j * 2, s0[1], s0[2] + (hal(i, 7) - 0.5) * j * 2)
    .normalize()
    .multiplyScalar(rad * 2)
    .add(mitte);
  sonne.target.position.copy(mitte);
  sonne.intensity = sonne.userData.i;
  const u = 0.06 + 0.94 * hal(i, 2),
    p = hal(i, 3) * Math.PI * 2,
    k = Math.sqrt(1 - u * u);
  himmel.position
    .set(k * Math.cos(p), u, k * Math.sin(p))
    .multiplyScalar(rad * 2)
    .add(mitte);
  himmel.target.position.copy(mitte);
  himmel.intensity = himmel.userData.i;
  for (const l of lampen) {
    const d = l.userData;
    l.position.set(d.x + (hal(i, 5) - 0.5) * 0.5, d.y, d.z + (hal(i, 7) - 0.5) * 0.5);
    l.intensity = d.k;
  }
  R.toneMapping = T.NoToneMapping;
  R.setRenderTarget(ziel);
  R.clear();
  R.render(sz, cam);
  mMisch.uniforms.t.value = ziel.texture;
  quad.material = mMisch;
  R.setRenderTarget(summe);
  if (!n) {
    R.clear();
  }
  R.autoClear = false;
  R.render(qs, qc);
  R.autoClear = true;
  n++;
}
// Bringt den Durchschnitt aller Einzelbilder auf die Leinwand
function zeigen() {
  R.toneMapping = T.AgXToneMapping;
  quad.material = mAus;
  mAus.uniforms.t.value = summe.texture;
  mAus.uniforms.w.value = 1 / n;
  R.setRenderTarget(null);
  R.render(qs, qc);
}
let letzt = 0,
  tempo = 4;
// So viele Einzelbilder je Bildschirmbild, wie das Gerät schafft
function takt(z) {
  lauf = 0;
  if (!cv.isConnected || !groesse()) return;
  const dt = z - letzt;
  letzt = z;
  if (n && dt < 400) tempo = Math.max(1, Math.min(6, tempo + (dt > 34 ? -1 : dt < 19 ? 0.25 : 0)));
  const m = Math.max(1, Math.floor(tempo) + (H3.schnell ? 1 : 0));
  if (n < PROBEN) {
    for (let i = 0; i < m && n < PROBEN; i++) probe();
    zeigen();
  }
  if (n < PROBEN) lauf = requestAnimationFrame(takt);
}
const H3 = (window.H3 = {
  geht: () => anlegen(),
  leinwand: () => cv,
  schnell: false,
  stand: () => n,
  zeige(neu) {
    if (!anlegen()) return false;
    o = neu;
    const alle = o.s,
      k = JSON.stringify([o.plan, alle, o.wahl, o.zustand]);
    if (k !== schl) {
      schl = k;
      baue();
    }
    licht();
    if (!groesse()) return true;
    blick();
    n = 0;
    if (!lauf) lauf = requestAnimationFrame(takt);
    return true;
  },
  sofort(z = 24) {
    groesse();
    n = 0;
    blick();
    while (n < z) probe();
    zeigen();
  },
  // Punkt im Haus (Rasterfelder, Höhe in Metern) -> Bildpunkt und zurück
  punkt(x, y, h) {
    const v = new T.Vector3(x * Z, h, y * Z).project(cam);
    return [((v.x + 1) / 2) * cv.clientWidth, ((1 - v.y) / 2) * cv.clientHeight];
  },
  strahl(px, py, h) {
    const v = new T.Vector3((px / cv.clientWidth) * 2 - 1, 1 - (py / cv.clientHeight) * 2, 0.5).unproject(cam),
      d = v.sub(cam.position),
      t = (h - cam.position.y) / d.y;
    return [(cam.position.x + d.x * t) / Z, (cam.position.z + d.z * t) / Z];
  },
  AB,
});
