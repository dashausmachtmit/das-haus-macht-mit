/* Das Haus macht mit: Mein Haus. MIT License, Copyright (c) 2026 Rene Staude */

import uebernehmen from './uebernehmen-1.2.0.js';

const FASSUNG = '1.2.0',
  D = 'haus_macht_mit',
  ORT = new URL('.', import.meta.url).href;
const e = t => String(t ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const zahl = (v, n = 1) => Number(v).toLocaleString('de-DE', { minimumFractionDigits: 0, maximumFractionDigits: n });
const klon = x => JSON.parse(JSON.stringify(x));
const IK = {
  haus: 'M3 11 12 4l9 7v9H3zM9 20v-6h6v6',
  rad: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 4.5v5M9 14.500v5',
  fenster: 'M4 3h16v18H4zM12 3v18M4 12h16',
  achtung: 'M12 4 2.500 20h19zM12 10v4M12 17h.01',
  licht: 'M9 18h6M10 21h4M8 14a6 6 0 1 1 8 0q-1 1-1 4H9q0-3-1-4',
  tuer: 'M6 21V3h12v18M3 21h18M14.500 12h.01',
  zurueck: 'M15 5l-7 7 7 7',
  vor: 'M9 5l7 7-7 7',
  play: 'M7 4l13 8-13 8z',
  pause: 'M7 5v14M17 5v14',
  hoch: 'M6 14l6-6 6 6',
  runter: 'M6 10l6 6 6-6',
  plus: 'M12 5v14M5 12h14',
  musik: 'M9 18V5l11-2v13M9 18a3 2.600 0 1 1-6 0 3 2.600 0 0 1 6 0M20 16a3 2.600 0 1 1-6 0 3 2.600 0 0 1 6 0',
  wasch: 'M5 3h14v18H5zM5 7h14M12 10a4.500 4.500 0 1 0 .1 0',
  wasser: 'M12 3q7 8 7 12a7 7 0 0 1-14 0q0-4 7-12',
  heiz: 'M5 6v13M9.500 6v13M14.500 6v13M19 6v13M3 9h18M3 16h18',
  rolle: 'M4 3h16v18H4zM4 7h16M4 11h16M4 15h16',
  schloss: 'M5 11h14v10H5zM8 11V8a4 4 0 0 1 8 0v3M12 15v2',
  menue: 'M4 7h16M4 12h16M4 17h16',
  ton: 'M4 9v6h4l5 4V5L8 9zM16.500 8.500q3.500 3.500 0 7M19.500 5.500q6 6.500 0 13',
  ok: 'M4 12l6 6L20 6',
  familie: 'M9 4a3.500 3.500 0 1 0 .1 0M2.500 20q0-6 6.500-6t6.500 6M17 6.500a2.700 2.700 0 1 0 .1 0M17 14.500q4.500 0 4.500 5',
  puls: 'M3 12h4l3-7 4 14 3-7h4',
  mappe: 'M6 3h9l4 4v14H6zM15 3v4h4M9 12h7M9 16h5',
  server: 'M4 4h16v6H4zM4 14h16v6H4zM7.500 7h.01M7.500 17h.01M11 7h6M11 17h6',
  wolke: 'M7 18a4 4 0 0 1-.500-8 6 6 0 0 1 11.500 1.500A3.500 3.500 0 0 1 17 18z',
  vertrag: 'M5 3h14v18H5zM8 8h8M8 12h8M8 16h3',
  batterie: 'M3 8h15v8H3zM21 11v2M6 11v2',
  uhr: 'M12 3a9 9 0 1 0 .1 0M12 7v5l3 3',
};
const ik = n => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${IK[n] || IK.haus}"/></svg>`;
const K = (a, t, k = '', d = '') => `<button type="button" class="k ${k}" data-a="${a}" ${d}>${t}</button>`;
const TYPEN = {
  wohnen: 'Wohnen',
  kueche: 'Küche',
  flur: 'Flur',
  schlafen: 'Schlafen',
  kind: 'Kinderzimmer',
  bad: 'Bad',
  buero: 'Büro',
  wasch: 'Waschküche',
  technik: 'Technik',
  treppe: 'Treppe',
  keller: 'Keller, Abstellraum',
  draussen: 'Draußen',
  sonst: 'Anderer Raum',
};
const ROLLEN = { verwaltung: 'Verwaltung', erwachsen: 'Erwachsen', kind: 'Kind', tablet: 'Tablet an der Wand' };
const FUNK = {
  licht: 'Licht',
  rollladen: 'Rollläden',
  heizung: 'Heizung',
  temperatur: 'Temperatur',
  feuchte: 'Luftfeuchte',
  fenster: 'Fenster',
  tuer: 'Türen',
  medien: 'Musik und Fernseher',
  schloss: 'Schloss (nur anzeigen)',
  waschmaschine: 'Waschmaschine',
  grundriss: 'Haus in 3D',
};
const FEHLER = {
  unauthorized: 'Das darfst du hier nicht.',
  ungueltige_aktion: 'Das Gerät kann das nicht oder ist nicht erreichbar.',
  dienst_fehler: 'Das Gerät hat nicht reagiert.',
  ungueltige_daten: 'Die Einstellungen passen nicht zusammen.',
  nicht_geladen: 'Die Erweiterung ist gerade nicht geladen.',
};
const OHNE = '_haus',
  GX = 30,
  GY = 22,
  F = 30;
const GROSS = {
  wohnen: 10,
  kueche: 8,
  flur: 6,
  schlafen: 9,
  kind: 8,
  bad: 6,
  buero: 8,
  wasch: 7,
  technik: 6,
  treppe: 5,
  keller: 7,
  sonst: 7,
};

/* ---------- Grundriss ---------- */
// Bereiche ohne feste Technik (leer, Auto, „Allgemein“) gehören nicht ungefragt ins Haus
const FEST = ['licht', 'heizung', 'rollladen', 'fenster', 'tuer', 'waschmaschine'];
// Ein Schlafzimmer, in dem nur ein Thermometer steht, ist trotzdem ein Raum
const istRaum = r => r.entitaeten.some(x => FEST.includes(x.art)) || (r.entitaeten.length > 0 && r.typ && r.typ !== 'sonst');
const insHaus = l => {
  const t = l.filter(r => !r.entitaeten || istRaum(r));
  return t.length ? t : l;
};
// Räume eines Stockwerks in Reihen legen, damit jeder sofort ein Haus sieht
export function anordnen(raeume, breit = 0) {
  const l = raeume.filter(r => r.typ !== 'draussen').map(r => ({ r, b: GROSS[r.typ] || 7 }));
  if (!l.length) return [];
  const flur = l.filter(x => ['flur', 'treppe'].includes(x.r.typ)),
    rest = l.filter(x => !flur.includes(x)).sort((a, b) => b.b - a.b),
    sum = a => a.reduce((s, x) => s + x.b, 0),
    R = l.length > 12 ? 4 : l.length > 6 ? 3 : 2,
    H = { 2: [8, 6], 3: [7, 7, 6], 4: [6, 5, 5, 5] }[R],
    alle = Array.from({ length: R }, () => []);
  alle[R - 1].push(...flur.slice(0, 6));
  rest.push(...flur.slice(6));
  for (const x of rest) alle.reduce((a, b) => (sum(b) < sum(a) ? b : a)).push(x);
  if (!alle[1].length && alle[0].length > 1) alle[1].push(alle[0].pop());
  const reihen = alle.filter(a => a.length),
    W = Math.max(6, breit, Math.min(GX, Math.max(...reihen.map(a => Math.max(sum(a), a.length * 3))))),
    aus = [];
  let y = 0;
  reihen.forEach((a, j) => {
    const h = H[j];
    let x = 0;
    a.forEach((q, i) => {
      const uebrig = a.length - i - 1,
        b = uebrig ? Math.max(3, Math.min(W - x - uebrig * 3, Math.round((q.b / sum(a)) * W))) : W - x;
      aus.push({ raum_id: q.r.id, typ: null, x, y, breite: b, hoehe: h });
      x += b;
    });
    y += h;
  });
  return aus.filter(q => q.breite >= 3 && q.x + q.breite <= GX);
}
// Gleiche Breite für alle Stockwerke, sonst passt das Haus nicht aufeinander
export const hausbreite = gruppen => Math.max(0, ...gruppen.map(g => Math.max(0, ...anordnen(g).map(q => q.x + q.breite))));
const ueber = (q, l) => l.some(o => o !== q && o.x < q.x + q.breite && q.x < o.x + o.breite && o.y < q.y + q.hoehe && q.y < o.y + o.hoehe);
// Stockwerke sortieren und durchzählen: 0 ist das unterste über der Erde
export function stockwerke(raeume) {
  const m = new Map();
  for (const r of raeume)
    if (r.typ !== 'draussen') {
      const k = r.stockwerk_id || OHNE;
      if (!m.has(k)) m.set(k, { id: k, name: r.stockwerk || (r.stockwerk_id ? 'Stockwerk' : 'Haus'), ebene: r.ebene ?? 0 });
    }
  const l = [...m.values()].sort((a, b) => a.ebene - b.ebene || a.name.localeCompare(b.name));
  let i0 = l.findIndex(x => x.ebene >= 0);
  if (i0 < 0) i0 = l.length;
  return l.map((x, i) => ({ ...x, s: i - i0 }));
}
/* ---------- Zustand eines Raums ---------- */
const kurz = (x, r) => {
  const n = r.name.toLowerCase();
  return x.name.toLowerCase().startsWith(n + ' ') && x.name.length > n.length + 1
    ? x.name.slice(n.length + 1).replace(/^./, c => c.toUpperCase())
    : x.name;
};
const da = x => x.status === 'verfuegbar';
const natur = new Intl.Collator('de', { numeric: true, sensitivity: 'base' }),
  sortiert = l => [...l].sort((a, b) => da(b) - da(a) || natur.compare(a.name, b.name));
// Zuerst zählt das Thermostat. Druckbett, Backofen oder Kühlschrank sind keine Raumtemperatur.
const FREMD = /druck|kühl|gefrier|ofen|herd|wasser|vorlauf|rücklauf|cpu|prozessor|chip|pool|aquarium/i;
export function raumtemperatur(heizung, fuehler) {
  const h = heizung.map(x => x.attribute.current_temperature).filter(v => v != null);
  if (h.length) return h[0];
  const l = fuehler.map(x => [x, parseFloat(x.wert)]).filter(([, v]) => v >= -10 && v <= 45),
    gut = l.filter(([x]) => /raum|innen|zimmer|^temperatur( \(|$)/i.test(x.name) && !FREMD.test(x.name)),
    w = (gut.length ? gut : l.filter(([x]) => !FREMD.test(x.name))).map(([, v]) => v).sort((a, b) => a - b);
  return w[Math.floor((w.length - 1) / 2)];
}
export function lage(r) {
  const n = a => r.entitaeten.filter(x => x.art === a),
    l = n('licht').filter(da),
    an = l.filter(x => x.wert === 'on'),
    hell = x => (x.wert !== 'on' ? 0 : x.attribute.brightness != null ? Math.max(1, Math.round(x.attribute.brightness / 2.55)) : 100);
  const ro = n('rollladen').filter(da),
    pos = x => x.attribute.current_position ?? (x.wert === 'closed' ? 0 : 100),
    f = n('feuchte').find(da);
  const temp = raumtemperatur(n('heizung').filter(da), n('temperatur').filter(da));
  return {
    licht: an.length ? Math.max(...an.map(hell)) : 0,
    lampen: l.length,
    an: an.length,
    rollladen: ro.length ? Math.round(ro.reduce((s, x) => s + pos(x), 0) / ro.length) : null,
    fenster: n('fenster').some(x => da(x) && x.wert === 'on'),
    tuer: n('tuer').some(x => da(x) && x.wert === 'on'),
    offen: [...n('fenster'), ...n('tuer')].filter(x => da(x) && x.wert === 'on'),
    temp: temp ?? null,
    feuchte: f && !Number.isNaN(parseFloat(f.wert)) ? parseFloat(f.wert) : null,
    musik: n('medien').some(x => x.wert === 'playing'),
    weg: r.entitaeten.filter(x => x.status === 'nicht_erreichbar'),
    hell,
  };
}

const CSS = `
:host{--glut:#ff6a1f;--knopft:#2a0f00;display:block;height:100%;min-height:100dvh;overflow:auto;font:16px/1.5 "Mein Haus Inter",Inter,system-ui,sans-serif;color:var(--ink);background:var(--grund);-webkit-text-size-adjust:100%;
--grund:linear-gradient(155deg,#f6f8fb 0%,#e6ecf3 55%,#d6e0ea 100%);--ink:#13202d;--leise:#4a5968;--fl:rgba(255,255,255,.62);--k2:rgba(255,255,255,.8);--ra:rgba(255,255,255,.95);--fl2:rgba(30,70,110,.15);--linie:rgba(25,55,85,.14);--rand:rgba(25,55,85,.3);--petrol:#1f5f99;--kupfer:#b23f06;--warm:#ffe9dc;--gut:#08603d;--rot:#a01734;--rotfl:#fbe3e6;--nav:rgba(255,255,255,.92);--fest:#f7fafc;--sch:0 12px 34px rgba(45,80,115,.13);--balk:#2f8fe0;color-scheme:light}
:host([dunkel]){--grund:linear-gradient(155deg,#1a212c 0%,#10151d 55%,#0a0d13 100%);--ink:#f2f6fa;--leise:#a9b6c3;--fl:rgba(255,255,255,.075);--k2:rgba(255,255,255,.13);--ra:rgba(255,255,255,.15);--fl2:rgba(170,205,240,.15);--linie:rgba(190,215,240,.16);--rand:rgba(190,215,240,.34);--petrol:#7cc0ff;--kupfer:#ffa468;--warm:#3a2415;--gut:#65e5b3;--rot:#ff9aab;--rotfl:#47202a;--nav:rgba(24,31,41,.94);--fest:#202935;--sch:0 14px 36px rgba(0,0,0,.35);--balk:#5aaef2;color-scheme:dark}
*{box-sizing:border-box;min-width:0}h1,h2,h3,p{margin:0}h1{font-size:clamp(28px,5vw,42px);font-weight:600;line-height:1.1;text-wrap:balance}h2{font-size:22px;font-weight:600;line-height:1.2;margin-bottom:12px}
svg.i{width:24px;height:24px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;flex:none}button,input,select,textarea{font:inherit;color:inherit}:focus-visible{outline:3px solid var(--glut);outline-offset:2px}
main{max-width:1240px;margin:auto;padding:16px max(16px,3vw) calc(40px + env(safe-area-inset-bottom,0px))}.leise{color:var(--leise)}small{color:var(--leise);font-size:14px}
.kopf{display:flex;align-items:center;gap:10px;padding:4px 0 16px}.kopf h1{flex:1}.kopf .k{min-width:46px;padding:0 12px}
.k{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:46px;padding:9px 18px;border:0;border-radius:14px;background:var(--glut);color:var(--knopft);font-weight:600;cursor:pointer}.k.z{background:var(--k2);color:var(--ink);box-shadow:inset 0 0 0 1px var(--linie)}.k.t{background:none;color:var(--petrol);padding-inline:10px}.k.rot{color:var(--rot)}.k[disabled]{opacity:.45;cursor:default}
.karte{background:var(--fl);border:1px solid var(--ra);border-radius:24px;padding:16px 18px;box-shadow:var(--sch)}.zwei{display:grid;gap:18px}@media(min-width:1000px){.zwei{grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);align-items:start}}.stapel{display:grid;gap:18px}
.drei{position:relative;overflow:hidden;padding:0}#g3p{height:min(88vw,58vh,600px);touch-action:pan-y}#g3p canvas{display:block;width:100%;height:100%;cursor:grab;touch-action:pan-y}#g3m{position:absolute;inset:0;pointer-events:none;overflow:hidden}.dreh{position:absolute;right:12px;bottom:12px;display:flex;gap:8px}.dreh .k{min-width:46px;padding:0}
.hm{position:absolute;transform:translate(-50%,-50%);display:flex;align-items:center;gap:7px;min-height:44px;padding:4px 13px 4px 11px;border:1px solid var(--ra);border-radius:17px;background:var(--nav);color:var(--ink);box-shadow:0 4px 14px #14283c2e;font-size:14px;font-weight:600;line-height:1.15;text-align:left;cursor:pointer;white-space:nowrap;pointer-events:auto}.hm>i{width:10px;height:10px;border-radius:50%;background:#91a2b3;flex:none}.hm.an>i{background:var(--glut);box-shadow:0 0 0 4px #ff6a1f33}.hm small{display:block;font-weight:400;font-size:13px}.hm.li{transform:translate(0,-50%)}.hm.kz{min-height:32px;padding:3px 10px 3px 9px}.hm.kz small{display:none}.hm.pk{min-height:26px;padding:6px;border-radius:50%}.hm.pk span,.hm.pk .eq{display:none}.hm.pk:hover{z-index:3}.hm:hover{border-color:var(--glut)}
.wahl{display:flex;gap:4px;padding:4px;margin:0 0 12px;background:var(--fl);border:1px solid var(--ra);border-radius:20px;overflow-x:auto;scrollbar-width:none}.wahl button{flex:1 0 auto;min-height:44px;border:0;border-radius:16px;background:none;font-size:14.5px;font-weight:600;color:var(--leise);cursor:pointer;padding:0 14px;display:flex;align-items:center;justify-content:center;gap:7px}.wahl button[aria-pressed=true]{background:var(--fest);color:var(--ink);box-shadow:0 1px 5px #14283c26}.wahl i{width:8px;height:8px;border-radius:50%;background:var(--glut)}
.zahlen{display:flex;gap:4px 22px;flex-wrap:wrap;padding:12px 18px 14px}.zahlen b{display:block;font-size:20px;font-weight:600;font-variant-numeric:tabular-nums}.zahlen div{color:var(--leise);font-size:14px;line-height:1.25}.zahlen b{color:var(--ink)}
.raster{display:grid;grid-template-columns:repeat(auto-fill,minmax(158px,1fr));gap:12px}.rk{position:relative;display:grid;gap:10px;align-content:space-between;min-height:118px;padding:14px;border:1px solid var(--ra);border-radius:20px;background:var(--fl);box-shadow:var(--sch)}.rk .n{all:unset;cursor:pointer;font-weight:600;font-size:17px;line-height:1.2;overflow-wrap:anywhere}.rk .n::after{content:"";position:absolute;inset:0;border-radius:20px}.rk .n:focus-visible::after{outline:3px solid var(--glut)}.rk .u{display:flex;align-items:center;justify-content:space-between;gap:8px}.rk .u span{font-size:14px;color:var(--leise);line-height:1.3}.rk .la{position:relative;z-index:1;width:46px;height:46px;border:0;border-radius:50%;display:grid;place-items:center;background:var(--k2);cursor:pointer;color:var(--leise)}.rk .la[aria-pressed=true]{background:var(--glut);color:var(--knopft)}
.liste{list-style:none;margin:0;padding:0}.liste li{display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid var(--linie)}.liste li:last-child{border:0;padding-bottom:0}.liste li>div{flex:1;line-height:1.35}.liste li>div b{display:block;font-weight:600}.liste li>svg{color:var(--kupfer)}
.ger{padding:12px 0;border-bottom:1px solid var(--linie)}.ger:last-child{border:0}.ger .o{display:flex;align-items:center;gap:12px;min-height:46px}.ger .o>div{flex:1;line-height:1.3}.ger .ln{display:block;text-align:left}.ger b{font-weight:600;display:block;overflow-wrap:break-word;hyphens:auto}.ger .o .k{min-width:46px;padding:0}.weg{opacity:.6}
.schalt{appearance:none;width:54px;height:32px;margin:0;border-radius:99px;background:var(--leise);position:relative;flex:none;cursor:pointer}.schalt::after{content:"";position:absolute;left:4px;top:4px;width:24px;height:24px;border-radius:50%;background:#fff;transition:left .16s}.schalt:checked{background:var(--glut)}.schalt:checked::after{left:26px}.schalt[disabled]{opacity:.45;cursor:default}
input[type=range]{appearance:none;display:block;width:100%;height:44px;margin:0;background:none;cursor:pointer}input[type=range]::-webkit-slider-runnable-track{height:14px;border-radius:9px;background:linear-gradient(90deg,var(--rf,var(--glut)) var(--v,50%),var(--fl2) var(--v,50%))}input[type=range]::-moz-range-track{height:14px;border-radius:9px;background:linear-gradient(90deg,var(--rf,var(--glut)) var(--v,50%),var(--fl2) var(--v,50%))}input[type=range]::-webkit-slider-thumb{appearance:none;width:28px;height:28px;margin-top:-7px;border-radius:50%;background:#fff;box-shadow:0 2px 8px #0005}input[type=range]::-moz-range-thumb{width:28px;height:28px;border:0;border-radius:50%;background:#fff}.kalt{--rf:var(--balk)}
.ger .o>.therm{flex:none}.therm{display:flex;align-items:center;gap:6px}.therm output{min-width:66px;text-align:center;font-size:24px;font-weight:600;font-variant-numeric:tabular-nums}
.feld{display:grid;gap:5px;font-size:14.5px;font-weight:600}.feld input,.feld select,.txt{min-height:46px;width:100%;padding:8px 12px;border:1.5px solid var(--rand);border-radius:12px;background:var(--fest);font-size:16px;font-weight:400}
.rz{display:grid;gap:10px;padding:14px 0;border-bottom:1px solid var(--linie)}.rz .f{display:grid;gap:10px}@media(min-width:720px){.rz .f{grid-template-columns:1.3fr 1fr 1fr}}.reihe{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.reihe .sp{flex:1}.ck{display:flex;align-items:center;gap:10px;min-height:44px;cursor:pointer}.ck input{width:24px;height:24px;margin:0;accent-color:var(--glut);flex:none}
.sich{position:sticky;bottom:12px;z-index:5;display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:18px;padding:12px 16px;border-radius:20px;background:var(--fest);box-shadow:0 10px 40px #0004}.sich span{flex:1}
#g3b{display:block;width:100%;height:auto;touch-action:none;user-select:none;-webkit-user-select:none}#g3b .ras{stroke:var(--linie);fill:none}#g3b rect{fill:color-mix(in srgb,var(--balk) 22%,transparent);stroke:var(--petrol);stroke-width:4;cursor:move}#g3b .w rect{fill:#ff6a1f44;stroke:var(--kupfer)}#g3b .ueb rect{stroke:var(--rot);stroke-dasharray:12 8}#g3b text{font:600 23px Inter,sans-serif;fill:var(--ink);text-anchor:middle;pointer-events:none}#g3b .kl{font-weight:400;font-size:18px;fill:var(--leise)}#g3b circle{fill:var(--glut);stroke:#fff;stroke-width:4;cursor:nwse-resize}
.kind{max-width:720px;margin:auto}.kind .gr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:14px 0 26px}.kind .gr button{min-height:136px;border:0;border-radius:24px;padding:16px;display:grid;gap:8px;justify-items:start;align-content:space-between;text-align:left;font-weight:600;font-size:20px;line-height:1.15;cursor:pointer;background:var(--fl);box-shadow:var(--sch)}.kind .gr svg{width:42px;height:42px;color:var(--kupfer)}.kind .gr button[aria-pressed=true]{background:var(--glut);color:var(--knopft)}.kind .gr button[aria-pressed=true] svg{color:inherit}
.uhr{font-size:clamp(54px,10vw,96px);line-height:1;font-weight:600;font-variant-numeric:tabular-nums}#ton{position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:40;background:#13202d;color:#fff;border-radius:14px;padding:11px 18px;max-width:calc(100vw - 32px);box-shadow:0 8px 34px #0006}#ton:empty{display:none}
.eq{display:inline-flex;align-items:flex-end;gap:2px;height:16px;flex:none}.eq b{display:block;width:3px;height:100%;border-radius:2px;background:var(--glut);transform-origin:bottom;animation:tanz .9s ease-in-out infinite alternate}.eq b:nth-child(2){animation-duration:.62s;animation-delay:-.4s}.eq b:nth-child(3){animation-duration:1.1s;animation-delay:-.75s}.eq b:nth-child(4){animation-duration:.74s;animation-delay:-.2s}@keyframes tanz{0%{transform:scaleY(.22)}45%{transform:scaleY(.8)}70%{transform:scaleY(.42)}100%{transform:scaleY(1)}}
.kopf{min-height:66px}nav{max-width:1240px;margin:auto;padding:14px max(16px,3vw) 0;display:flex;gap:6px;flex-wrap:wrap}nav:empty{display:none}nav button{position:relative;display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:6px 16px 6px 12px;border:0;border-radius:14px;background:none;color:var(--leise);font-weight:600;cursor:pointer}nav button svg{width:22px;height:22px}nav button[aria-current=page]{background:var(--k2);color:var(--ink);box-shadow:inset 0 0 0 1px var(--linie)}nav button:hover{color:var(--ink)}nav u{text-decoration:none;min-width:22px;height:22px;padding:0 6px;border-radius:11px;background:var(--fl2);color:var(--ink);font-size:13px;line-height:22px;text-align:center}nav u.d{background:var(--rot);color:var(--fest)}
.k.eng{min-width:46px;padding:0}.k.an{box-shadow:inset 0 0 0 2px var(--glut)}.sp{flex:1}.paar{display:grid;gap:12px}@media(min-width:480px){.paar{grid-template-columns:repeat(2,minmax(0,1fr))}}textarea.txt{min-height:0;resize:vertical;line-height:1.45}h3{font-size:17px;font-weight:600;margin:18px 0 6px}.liste.ekl li{padding:4px 0}.ekl small,.ck small{display:block;font-weight:400}.ekl .weg b{text-decoration:line-through}.chips{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px}.chips button{display:inline-flex;align-items:center;gap:7px;min-height:40px;padding:4px 14px;border:1.5px solid var(--linie);border-radius:20px;background:none;font-weight:600;font-size:14.5px;cursor:pointer}.chips button[aria-pressed=true]{background:var(--fest);border-color:var(--ink)}.fp{display:inline-block;width:11px;height:11px;border-radius:50%;flex:none}
.wo{list-style:none;margin:0;padding:0}.wo li{display:grid;grid-template-columns:92px minmax(0,1fr);gap:12px;padding:12px 0;border-top:1px solid var(--linie)}.wo li:first-child{border:0}.wo .dt b{display:block;font-weight:600;line-height:1.3}.wo .heute .dt b{color:var(--kupfer)}.tm{display:flex;gap:10px;align-items:baseline;padding:3px 0;line-height:1.35}.tm time{min-width:76px;color:var(--leise);font-variant-numeric:tabular-nums;font-size:15px}.tm b{font-weight:600;overflow-wrap:anywhere}.tm small{display:block}
.befunde,.spalten{display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(min(100%,380px),1fr));align-items:start}article.karte{display:grid;gap:12px}article h2{margin:0;font-size:19px;overflow-wrap:anywhere}article .o{display:flex;gap:12px}article .o svg{color:var(--kupfer);margin-top:1px}.drg{border:2px solid var(--rot)}.drg .o svg{color:var(--rot)}.folge{background:var(--fl2);border-radius:14px;padding:12px 14px}.liste li>div,.punkte li,.folge li,article p,.ger .o>div{overflow-wrap:anywhere}.folge ul,.punkte,.schritte{margin:6px 0 0;padding-left:20px}.punkte li,.schritte li{margin-bottom:6px}.schritte{margin-top:12px}.gutk{display:flex;align-items:center;gap:14px}.gutk svg{color:var(--gut);width:34px;height:34px}.gutk b{display:block}.bat{width:54px;height:20px;padding:3px;border:1.5px solid var(--rand);border-radius:7px;flex:none}.bat i{display:block;height:100%;min-width:3px;border-radius:3px;background:var(--gut)}.bat.leer i{background:var(--rot)}
.ring{display:flex;align-items:center;gap:18px}.ring h2{margin:0 0 4px}.ring svg{width:104px;flex:none}.ring circle{fill:none;stroke:var(--fl2);stroke-width:10}.ring .v{stroke:var(--glut);stroke-linecap:round;transform:rotate(-90deg);transform-origin:center}.ring text{font:600 23px Inter,sans-serif;fill:var(--ink);text-anchor:middle}.fehlt{display:block;color:var(--kupfer)}details.mehr>summary{gap:10px;min-height:52px;color:var(--ink);list-style:none}details.mehr>summary::-webkit-details-marker{display:none}details.mehr>summary::after{content:"";width:9px;height:9px;margin:-5px 6px 0 2px;border:solid var(--leise);border-width:0 2px 2px 0;transform:rotate(45deg);flex:none}details.mehr[open]>summary::after{transform:rotate(-135deg);margin-top:5px}details.mehr>summary b{flex:1;font-weight:600;line-height:1.3}details.mehr>summary svg{color:var(--kupfer)}details.karte.mehr{padding:4px 16px;border-bottom:1px solid var(--ra)}details.mehr>summary small{margin-left:auto;font-weight:400}details{border-bottom:1px solid var(--linie)}.rz.zu{gap:0;padding:4px 0}.rz .o{display:flex;align-items:center;gap:10px}.rz .o .ln{flex:1;padding:8px 0;line-height:1.3}.rz .o .ln b{display:block;font-weight:600;overflow-wrap:anywhere}details:last-child{border:0}.det{margin:0 0 14px}.det div{display:grid;gap:2px;padding:5px 0}.det dt{color:var(--leise);font-size:14px}.det dd{margin:0;overflow-wrap:anywhere}@media(min-width:560px){.det div{grid-template-columns:140px minmax(0,1fr);gap:12px}}a.k{text-decoration:none}
@media(max-width:560px){.wo li{grid-template-columns:92px minmax(0,1fr);gap:6px}.tm{gap:8px}.tm time{min-width:62px;font-size:14px}}@media(max-width:760px){nav{position:fixed;z-index:20;left:0;right:0;bottom:0;padding:5px 4px calc(5px + env(safe-area-inset-bottom,0px));gap:0;flex-wrap:nowrap;background:var(--fest);box-shadow:0 -1px 0 var(--linie),0 -8px 26px #0000001c}nav button{flex:1 1 0;flex-direction:column;gap:1px;padding:5px 0;font-size:12px;border-radius:12px;min-height:52px;justify-content:center}nav button[aria-current=page]{background:none;box-shadow:none;color:var(--kupfer)}nav u{position:absolute;top:1px;left:calc(50% + 6px);min-width:19px;height:19px;line-height:19px;padding:0 4px;font-size:11.5px}:host([leiste]) main{padding-bottom:calc(96px + env(safe-area-inset-bottom,0px))}:host([leiste]) #ton,:host([leiste]) .sich{bottom:calc(78px + env(safe-area-inset-bottom,0px))}}
.yaml{margin:8px 0 14px;padding:12px 0;border-radius:12px;background:var(--fest);border:1px solid var(--linie);overflow-x:auto;font:13.5px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;tab-size:2}.yaml span{display:block;width:max-content;min-width:100%;padding:0 14px;white-space:pre}.yaml .rein{background:color-mix(in srgb,var(--gut) 16%,transparent)}.yaml .raus{background:color-mix(in srgb,var(--rot) 14%,transparent)}.plart{display:block}progress{width:100%;height:14px;accent-color:var(--glut)}
.ln{all:unset;cursor:pointer}.ln:hover b{text-decoration:underline}.ln:focus-visible{outline:3px solid var(--glut);border-radius:6px}.tage{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}.tage button{min-width:44px;min-height:44px;border:1.5px solid var(--linie);border-radius:14px;background:none;cursor:pointer;font-weight:600}.tage button[aria-pressed=true]{background:var(--glut);border-color:var(--glut);color:var(--knopft)}summary{min-height:44px;display:flex;align-items:center;cursor:pointer;color:var(--petrol);font-weight:600}.warn{background:var(--warm);border-radius:14px;padding:12px 14px}@media(max-width:560px){.kopf .k span{display:none}.kopf h1{font-size:26px}.hm{font-size:12.5px;padding:3px 9px 3px 8px;min-height:38px;gap:6px;border-radius:14px}.hm small{font-size:12px}.hm.kz{min-height:28px}.karte{border-radius:20px;padding:14px 15px}.drei{padding:0}}@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}`;
const EQ = '<span class="eq" aria-hidden="true"><b></b><b></b><b></b><b></b></span>';

let h3 = null; // das 3D-Haus wird erst geladen, wenn es gebraucht wird
const lade3 = () =>
  (h3 =
    h3 ||
    new Promise((ok, nein) => {
      if (window.H3) return ok(window.H3);
      const s = document.createElement('script');
      s.src = `${ORT}haus3d-${FASSUNG}.js`;
      s.onload = () => (window.H3 && window.H3.geht() ? ok(window.H3) : nein(new Error('ohne WebGL')));
      s.onerror = nein;
      document.head.append(s);
    }));

class MeinHaus extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.shadowRoot.innerHTML = `<style>${CSS}</style><nav aria-label="Bereiche"></nav><main lang="de"></main><div id="ton" role="status"></div>`;
    this.$ = s => this.shadowRoot.querySelector(s);
    this.haupt = this.$('main');
    this.s = { seite: 'haus', raum: '', st: null, dreh: -0.49, kipp: 0.88, tab: 'raeume', bst: null, bw: -1, auf: new Set() };
    this.m = null;
    this.k = null;
    this.zieh = null;
    this.fehlt = '';
    this.kein3 = false;
    if (!document.getElementById('mein-haus-schrift')) {
      const s = document.createElement('style');
      s.id = 'mein-haus-schrift';
      s.textContent = `@font-face{font-family:"Mein Haus Inter";font-weight:100 900;src:url(${ORT}inter.woff2) format("woff2");font-display:swap}`;
      document.head.append(s);
    }
    const R = this.shadowRoot;
    R.addEventListener('click', ev => {
      const b = ev.target.closest('[data-a]');
      if (!b || !this['a_' + b.dataset.a]) return;
      if (b.closest('nav') && this.offen()) return this.ton('Erst speichern oder abbrechen');
      this['a_' + b.dataset.a](b);
    });
    R.addEventListener(
      'toggle',
      ev => {
        const k = ev.target.dataset?.auf;
        if (k) this.s.auf[ev.target.open ? 'add' : 'delete'](k);
      },
      true,
    );
    R.addEventListener('submit', ev => {
      ev.preventDefault();
      this['f_' + ev.target.dataset.form]?.(ev.target);
    });
    R.addEventListener('focusout', () => this.spaeter && setTimeout(() => this.spaeter && !this.tippt() && this.male(), 120));
    R.addEventListener('input', ev => this.eingabe(ev.target));
    R.addEventListener('change', ev => this.aenderung(ev.target));
    R.addEventListener('pointerdown', ev => this.runter(ev));
    this.bewegt = this.bewegt.bind(this);
    this.hoch = this.hoch.bind(this);
    this.neu = () => this.zeichne();
  }
  set hass(h) {
    const alt = this._h;
    this._h = h;
    const d = !!h.themes?.darkMode;
    if (d !== this.hasAttribute('dunkel')) this.toggleAttribute('dunkel', d);
    const n = this.istNacht();
    if (n !== this.nacht) {
      this.nacht = n;
      if (this.m) this.zeichne();
    }
    if (!alt && this.isConnected) this.verbinde();
  }
  get hass() {
    return this._h;
  }
  // /mein-haus/plan öffnet gleich die Liste der Automationen
  set route(v) {
    this.ziel = v?.path === '/plan';
    this.hin();
  }
  hin() {
    if (!this.ziel || !this.m) return;
    this.ziel = false;
    if (this.m.rechte.verwaltung) {
      this.s.tab = 'vorlagen';
      this.a_einrichten();
    }
  }
  set narrow(v) {
    if (v !== this._n) {
      this._n = v;
      if (this.m) this.male();
    }
  }
  connectedCallback() {
    addEventListener('pointermove', this.bewegt);
    addEventListener('pointerup', this.hoch);
    addEventListener('pointercancel', this.hoch);
    this.ro = new ResizeObserver(this.neu);
    this.ro.observe(this);
    this.uhr = setInterval(() => {
      const u = this.$('.uhr');
      if (u) u.textContent = this.zeit();
    }, 5000);
    if (this._h) this.verbinde();
  }
  disconnectedCallback() {
    removeEventListener('pointermove', this.bewegt);
    removeEventListener('pointerup', this.hoch);
    removeEventListener('pointercancel', this.hoch);
    this.ro.disconnect();
    clearInterval(this.uhr);
    clearTimeout(this.nochmal);
    this.modulAb();
    if (this.ab) {
      this.ab.then(f => f && f()).catch(() => {});
      this.ab = null;
    }
  }
  istNacht() {
    const s = this._h?.states?.['sun.sun'];
    if (s) return s.state === 'below_horizon';
    const h = new Date().getHours();
    return h < 7 || h > 19;
  }
  zeit() {
    return new Date().toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
  }

  /* ---------- Verbindung ---------- */
  verbinde() {
    if (this.ab) return;
    this.ab = this._h.connection.subscribeMessage(x => this.nachricht(x), { type: `${D}/abo` });
    this.ab
      .then(() => {
        this.fehlt = '';
      })
      .catch(x => {
        this.ab = null;
        this.fehlt = FEHLER[x?.code] || 'Keine Verbindung zur Erweiterung.';
        if (!this.m) this.male();
        this.nochmal = setTimeout(() => this.isConnected && this.verbinde(), 4000);
      });
  }
  async nachricht(x) {
    // Solange Seiten nachladen, warten kleine Änderungen, damit nichts verloren geht
    if (x.art === 'vollstaendig') {
      const nr = (this.neuste = (this.neuste || 0) + 1),
        neu = (x.daten.seiten || []).filter(u => !SEITEN.get(u)?.fertig);
      if (neu.length) {
        this.warten = [];
        try {
          await Promise.all(neu.map(ladeSeite));
        } catch {
          x.daten.module = {};
          this.ton('Die Module ließen sich nicht laden. Lade die Seite neu.');
        }
        if (this.neuste !== nr || !this.ab) return;
      }
    } else if (this.warten && x.art !== 'ende') return void this.warten.push(x);
    if (x.art === 'ende') {
      this.ab = null;
      this.warten = null;
      this.modulAb();
      clearTimeout(this.nochmal);
      this.nochmal = setTimeout(() => this.isConnected && this.verbinde(), 2500);
      return;
    }
    if (x.art === 'vollstaendig') {
      const arten = m =>
        Object.keys(m?.module || {})
          .sort()
          .join();
      if (this.m && arten(this.m) !== arten(x.daten)) this.modulAb();
      this.m = x.daten;
      this.idx = new Map();
      for (const r of this.m.raeume) for (const q of r.entitaeten) this.idx.set(q.entity_id, q);
      if (this.s.raum && !this.raum(this.s.raum)) {
        this.s.raum = '';
        this.s.seite = 'haus';
      }
      if (
        this.m.module &&
        !this.m.module[this.s.seite] &&
        this['s_' + this.s.seite] &&
        ['ansagen', 'familie', 'zustand', 'mappe'].includes(this.s.seite)
      )
        this.s.seite = 'haus';
      this.modulAn();
    } else
      for (const q of x.entitaeten) {
        const a = this.idx?.get(q.entity_id);
        if (a) Object.assign(a, q);
      }
    if (this.ziel) this.hin();
    if (this.warten) {
      const w = this.warten;
      this.warten = null;
      for (const y of w)
        for (const q of y.entitaeten || []) {
          const a = this.idx?.get(q.entity_id);
          if (a) Object.assign(a, q);
        }
    }
    if (
      this.zieh ||
      this.regelt ||
      (this.s.seite === 'einrichten' && this.k && this.s.tab !== 'module') ||
      this.anDurch ||
      this.offen() ||
      this.tippt()
    ) {
      this.spaeter = true;
      return;
    }
    this.male();
  }
  // Entwürfe und angefangene Eingaben nie durch neue Daten aus dem Haus überschreiben
  offen() {
    return !!(
      this.pl?.lauf ||
      (this.s.seite === 'einrichten' && this.neuK) ||
      (this.s.seite === 'ansagen' && this.anEd) ||
      (this.s.seite === 'familie' && this.faEd) ||
      (this.s.seite === 'mappe' && (this.maEd || this.maI))
    );
  }
  tippt() {
    const a = this.shadowRoot.activeElement;
    return (
      !!a?.matches?.('input:not([type=checkbox]):not([type=range]):not([type=file]),select,textarea') && !(a.id === 'faek' && !a.value)
    );
  }
  sanft() {
    if (this.zieh || this.regelt || this.offen() || this.tippt()) {
      this.spaeter = true;
      return;
    }
    if (this.isConnected) this.male();
  }
  modulAn() {
    // je Modul ein Abo, das nur sagt: Es gibt etwas Neues
    if (this.mabo) return;
    const M = this.m.module || {},
      an = (n, f) => this._h.connection.subscribeMessage(f, { type: `${D}/${n}/abo`, eintrag_id: M[n].eintrag_id }).catch(() => null),
      rolle = this.m.rechte.rolle,
      klein = ['kind', 'tablet'].includes(rolle);
    this.mabo = [];
    if (M.familie?.aktiv) {
      this.mabo.push(
        an('familie', x => {
          if (this.s.seite === 'familie' || klein) this.faLaden(x.was);
        }),
      );
      if (klein) this.faLaden();
    }
    if (M.zustand?.darf_sehen) this.mabo.push(an('zustand', () => this.zuLaden()));
    if (M.mappe?.darf_ansehen) this.mabo.push(an('mappe', () => this.s.seite === 'mappe' && this.maLaden()));
    ({
      familie: () => this.faLaden(),
      zustand: () => this.zuLaden(),
      mappe: () => this.maLaden(),
      ansagen: () => !this.anEd && this.anLaden(),
    })[this.s.seite]?.();
  }
  modulAb() {
    for (const p of this.mabo || []) p.then(f => f && f()).catch(() => {});
    this.mabo = null;
  }
  leiste() {
    const n = this.$('nav'),
      M = this.m?.module || {},
      s = this.s.seite === 'raum' ? 'haus' : this.s.seite,
      z = M.zustand,
      l =
        !this.m || ['kind', 'tablet'].includes(this.m.rechte.rolle)
          ? []
          : [
              ['haus', 'haus', 'Haus'],
              M.familie?.aktiv && ['familie', 'familie', 'Familie'],
              M.ansagen && ['ansagen', 'ton', 'Ansagen'],
              z?.darf_sehen && ['zustand', 'puls', 'Zustand', z.anzahl, z.dringend],
              M.mappe?.darf_ansehen && ['mappe', 'mappe', 'Mappe'],
              this.m.rechte.verwaltung && ['einrichten', 'rad', 'Einrichten'],
            ].filter(Boolean);
    this.toggleAttribute('leiste', l.length > 1);
    const h =
      l.length < 2
        ? ''
        : l
            .map(
              x =>
                `<button type="button" data-a="${x[0]}" ${x[0] === s ? 'aria-current="page"' : ''}>${ik(x[1])}<span>${x[2]}</span>${x[3] ? `<u class="${x[4] ? 'd' : ''}" aria-label="${x[3]} offen">${x[3]}</u>` : ''}</button>`,
            )
            .join('');
    if (n.dataset.h !== h) {
      n.dataset.h = h;
      n.innerHTML = h;
    }
  }
  async tu(aktion, id, wert) {
    try {
      await this._h.callWS({ type: `${D}/aktion`, aktion, entity_id: id, ...(wert == null ? {} : { wert }) });
      return true;
    } catch (x) {
      this.ton(FEHLER[x?.code] || 'Das hat nicht geklappt.');
      this.zurueck(id);
      this.male();
      return false;
    }
  }
  // Der Knopf springt sofort um. Klappt es nicht, gilt wieder, was Home Assistant sagt.
  zurueck(id) {
    const q = this.idx?.get(id),
      s = this._h.states?.[id];
    if (!q) return;
    if (!s || ['unavailable', 'unknown'].includes(s.state)) {
      q.status = s?.state === 'unknown' ? 'unbekannt' : 'nicht_erreichbar';
      return;
    }
    q.wert = s.state;
    for (const k of ['brightness', 'current_position', 'volume_level', 'temperature'])
      if (k in q.attribute || k in s.attributes) q.attribute[k] = s.attributes[k];
  }
  raum(id) {
    return this.m?.raeume.find(r => r.id === id);
  }
  ton(t) {
    const x = this.$('#ton');
    x.textContent = t;
    clearTimeout(this.tt);
    this.tt = setTimeout(() => {
      x.textContent = '';
    }, 3600);
  }

  /* ---------- Malen ---------- */
  male(oben) {
    this.spaeter = false;
    this.leiste();
    const akt = this.shadowRoot.activeElement,
      key = akt?.dataset?.f,
      wo = akt?.matches?.('input[maxlength],textarea') ? akt.selectionStart : null,
      cv = this.$('#g3c');
    if (cv) cv.remove();
    this.haupt.innerHTML = !this.m
      ? `<div class="kopf">${this.menue()}<h1>Mein Haus</h1></div><p class="karte">${e(this.fehlt || 'Einen Moment, dein Haus wird geladen.')}</p>`
      : this.m.rechte.rolle === 'kind'
        ? this.s_kind()
        : this['s_' + this.s.seite]();
    const ziel = key && this.$(`[data-f="${CSS_(key)}"]`);
    if (ziel) {
      ziel.focus({ preventScroll: true });
      if (wo != null) ziel.setSelectionRange(wo, wo);
    }
    for (const w of this.shadowRoot.querySelectorAll('.wahl')) {
      const a = w.querySelector('[aria-pressed=true]');
      if (a && w.scrollWidth > w.clientWidth) w.scrollLeft = a.offsetLeft - w.offsetLeft - (w.clientWidth - a.offsetWidth) / 2;
    }
    if (oben) {
      this.scrollTo(0, 0);
      this.scrollIntoView({ block: 'start' });
    }
    this.zeichne();
  }
  menue() {
    return this._n ? K('menue', ik('menue'), 'z', 'aria-label="Menü von Home Assistant"') : '';
  }
  gruss() {
    const h = new Date().getHours(),
      n = (this._h.user?.name || '').split(' ')[0];
    return `${h < 5 ? 'Hallo' : h < 11 ? 'Guten Morgen' : h < 18 ? 'Hallo' : 'Guten Abend'}${n ? `, ${e(n)}` : ''}`;
  }
  etagen() {
    return stockwerke(this.m.raeume);
  }
  plan() {
    // gespeicherter Grundriss, sonst eine erste Anordnung
    const aus = [],
      von = g => insHaus(this.m.raeume.filter(r => (r.stockwerk_id || OHNE) === g.id)),
      W = hausbreite(this.etagen().map(von));
    for (const g of this.etagen()) {
      const l = this.m.grundrisse[g.id] || anordnen(von(g), W);
      for (const q of l)
        aus.push({ s: g.s, r: q.raum_id || '', t: q.raum_id ? this.raum(q.raum_id)?.typ : q.typ, x: q.x, y: q.y, w: q.breite, h: q.hoehe });
    }
    return aus;
  }
  mit3() {
    return !this.kein3 && this.m.funktionen.includes('grundriss') && this.etagen().length > 0;
  }
  s_haus() {
    const m = this.m,
      tab = m.rechte.rolle === 'tablet',
      et = this.etagen(),
      L = m.raeume.map(r => [r, lage(r)]),
      offen = L.flatMap(([r, l]) => l.offen.map(x => [r, x])),
      weg = L.flatMap(([r, l]) => l.weg.map(x => [r, x])),
      mitL = L.filter(([, l]) => l.lampen),
      an = mitL.filter(([, l]) => l.licht).length;
    if (this.s.st == null || (this.s.st !== 'alle' && !et.some(x => x.s === this.s.st)))
      this.s.st = et.some(x => x.s === 0) ? 0 : (et[0]?.s ?? 0);
    const w = [
        ...offen.map(
          ([r, x]) =>
            `<li>${ik(x.art === 'tuer' ? 'tuer' : 'fenster')}<div><b>${x.art === 'tuer' ? 'Tür' : 'Fenster'} offen: ${e(r.name)}</b><small>${e(x.name)}</small></div>${K('raum', 'Ansehen', 'z', `data-id="${e(r.id)}"`)}</li>`,
        ),
        ...(weg.length
          ? [
              `<li>${ik('achtung')}<div><b>${weg.length === 1 ? 'Ein Gerät antwortet nicht' : `${weg.length} Geräte antworten nicht`}</b><small>${
                weg.length < 4
                  ? weg.map(([r, x]) => `${e(x.name)} (${e(r.name)})`).join(', ')
                  : L.filter(([, l]) => l.weg.length)
                      .sort((a, b) => b[1].weg.length - a[1].weg.length)
                      .map(([r, l]) => `${e(r.name)} ${l.weg.length}`)
                      .join(', ')
              }${weg.length > 1 && weg.every(([, x]) => x.art === 'licht') ? '. Vielleicht ist nur der Wandschalter aus.' : ''}</small></div></li>`,
            ]
          : []),
      ],
      leer = m.raeume.filter(r => !r.entitaeten.length),
      voll = leer.length < m.raeume.length ? L.filter(([r]) => r.entitaeten.length) : L;
    const haus = this.mit3()
      ? `<div>${et.length > 1 ? `<div class="wahl" role="group" aria-label="Stockwerk">${et.map(x => `<button type="button" data-a="st" data-id="${x.s}" data-f="st${x.s}" aria-pressed="${this.s.st === x.s}">${e(x.name)}${L.some(([r, l]) => (r.stockwerk_id || OHNE) === x.id && l.licht) ? '<i title="Hier brennt Licht"></i>' : ''}</button>`).join('')}<button type="button" data-a="st" data-id="alle" data-f="stalle" aria-pressed="${this.s.st === 'alle'}">Alles</button></div>` : ''}<div class="karte drei"><div id="g3p"></div><div id="g3m"></div><div class="dreh">${K('dreh', ik('zurueck'), 'z', 'data-d="-0.785" data-f="d1" aria-label="Nach links drehen"')}${K('dreh', ik('vor'), 'z', 'data-d="0.785" data-f="d2" aria-label="Nach rechts drehen"')}</div></div></div>`
      : '';
    const info = `<div class="stapel">${tab ? `<div class="uhr">${this.zeit()}</div>` : ''}<div class="karte zahlen"><div><b>${an ? `${an} von ${mitL.length}` : 'Keins'}</b>${an ? 'Räumen mit Licht' : 'der Lichter brennt'}</div><div><b>${offen.length || 'Alle'}</b>${offen.length ? 'offen' : 'Fenster zu'}</div>${
      L.some(([, l]) => l.musik)
        ? `<div><b>${L.filter(([, l]) => l.musik)
            .map(([r]) => e(r.name))
            .join(', ')}</b>Musik läuft ${EQ}</div>`
        : ''
    }</div>${w.length ? `<section class="karte"><h2>Jetzt wichtig</h2><ul class="liste">${w.join('')}</ul></section>` : ''}${tab && m.module?.familie ? this.fa_woche(2, 1) + this.fa_einkauf(1) : ''}${m.eingeschraenkt ? '<p class="warn">Die Einstellungen waren beschädigt. Nur die Verwaltung hat Zugang, bis du unter „Einrichten“ neu speicherst.</p>' : ''}</div>`;
    return `<div class="kopf">${this.menue()}<h1>${tab ? 'Unser Haus' : this.gruss()}</h1></div>${m.raeume.length ? `<div class="zwei">${haus || info}${haus ? info : ''}</div><h2 style="margin-top:26px">Räume</h2><div class="raster">${voll.map(([r, l]) => this.kachel(r, l)).join('')}</div>${voll.length < L.length && m.rechte.verwaltung ? `<p class="leise" style="margin-top:14px">${leer.length === 1 ? 'Ein Bereich hat' : `${leer.length} Bereiche haben`} keine passenden Geräte und ${leer.length === 1 ? 'fehlt' : 'fehlen'} hier: ${leer.map(r => e(r.name)).join(', ')}.</p>` : ''}` : `<p class="karte">${m.rechte.verwaltung ? 'Leg in Home Assistant unter „Einstellungen, Bereiche“ deine Räume an und ordne die Geräte zu. Dann erscheinen sie hier von selbst.' : 'Für dich ist noch kein Raum freigegeben.'}</p>`}`;
  }
  kachel(r, l) {
    const t = [
        l.temp != null ? `${zahl(l.temp)}°` : '',
        l.fenster ? 'Fenster offen' : '',
        l.tuer ? 'Tür offen' : '',
        l.rollladen != null && l.rollladen < 10 ? 'Rollladen zu' : '',
      ]
        .filter(Boolean)
        .join(', '),
      st = r.entitaeten.some(x => x.art === 'licht' && x.steuerbar && da(x));
    return `<div class="rk"><button type="button" class="n" data-a="raum" data-id="${e(r.id)}" data-f="r${e(r.id)}">${e(r.name)}</button><div class="u"><span>${t || (r.entitaeten.length ? `${r.entitaeten.length} ${r.entitaeten.length === 1 ? 'Gerät' : 'Geräte'}` : 'Keine Geräte')}${l.musik ? ` ${EQ}` : ''}</span>${l.lampen ? `<button type="button" class="la" data-a="raumlicht" data-id="${e(r.id)}" data-f="l${e(r.id)}" aria-pressed="${l.licht > 0}" ${st ? '' : 'disabled'} aria-label="Licht ${e(r.name)}">${ik('licht')}</button>` : ''}</div></div>`;
  }
  s_raum() {
    const r = this.raum(this.s.raum);
    if (!r) {
      this.s.seite = 'haus';
      return this.s_haus();
    }
    const n = a => sortiert(r.entitaeten.filter(x => x.art === a)),
      l = lage(r),
      links = [],
      rechts = [],
      L = n('licht'),
      dim = L.filter(x => x.attribute.dimmbar && x.steuerbar && da(x)),
      rv = Math.max(0, ...dim.map(l.hell));
    const mehr = (k, t, z, ab, x) =>
      x.length > ab
        ? [
            `<details class="mehr" data-auf="${k}${e(r.id)}" ${this.s.auf.has(k + r.id) ? 'open' : ''}><summary data-f="auf${k}">${t}<small>${z}</small></summary>${x.join('')}</details>`,
          ]
        : x;
    if (L.length > 1)
      links.push(
        `<div class="ger"><div class="o">${ik('licht')}<div><b>Licht im Raum</b><small>${l.an ? `${l.an} von ${L.length} an` : 'Aus'}</small></div><input type="checkbox" class="schalt" data-s="raumlicht" data-f="rl" ${l.licht ? 'checked' : ''} aria-label="Alle Lichter im Raum"></div>${dim.length > 1 ? `<input type="range" min="0" max="100" step="1" value="${rv}" style="--v:${rv}%" data-r="raum_helligkeit" data-id="${e(r.id)}" data-f="rv" aria-label="Helligkeit im ganzen Raum">` : ''}</div>`,
      );
    const einzeln = [],
      heiz = [],
      werte = [];
    for (const x of L)
      einzeln.push(
        this.geraet(
          x,
          'licht',
          x.wert === 'on' ? (x.attribute.dimmbar && x.attribute.brightness != null ? `${l.hell(x)} %` : 'An') : 'Aus',
          `<input type="checkbox" class="schalt" data-s="licht" data-id="${e(x.entity_id)}" data-f="s${e(x.entity_id)}" ${x.wert === 'on' ? 'checked' : ''} ${x.steuerbar && da(x) ? '' : 'disabled'} aria-label="${e(x.name)}">`,
          x.attribute.dimmbar && x.steuerbar ? this.regler('licht_helligkeit', x, l.hell(x), 'Helligkeit') : '',
        ),
      );
    links.push(...mehr('l', 'Lampen einzeln', L.length, 4, einzeln));
    for (const x of n('heizung'))
      heiz.push(
        this.geraet(
          x,
          'heiz',
          `${x.attribute.current_temperature != null ? `Jetzt ${zahl(x.attribute.current_temperature)} Grad` : ''}${l.fenster ? `${x.attribute.current_temperature != null ? ', ' : ''}Fenster offen` : ''}`,
          x.attribute.temperature != null
            ? `<div class="therm">${x.steuerbar ? K('warm', '−', 'z', `data-id="${e(x.entity_id)}" data-d="-1" data-f="k${e(x.entity_id)}" aria-label="Kühler"`) : ''}<output>${zahl(x.attribute.temperature)}°</output>${x.steuerbar ? K('warm', '+', 'z', `data-id="${e(x.entity_id)}" data-d="1" data-f="w${e(x.entity_id)}" aria-label="Wärmer"`) : ''}</div>`
            : '',
        ),
      );
    links.push(...(heiz.length > 2 ? [heiz[0], ...mehr('h', 'Weitere Heizungen', heiz.length - 1, 0, heiz.slice(1))] : heiz));
    for (const x of n('rollladen')) {
      const p = x.attribute.current_position,
        st = x.steuerbar && da(x);
      rechts.push(
        this.geraet(
          x,
          'rolle',
          x.wert === 'opening'
            ? 'Fährt hoch'
            : x.wert === 'closing'
              ? 'Fährt runter'
              : p != null
                ? p >= 100
                  ? 'Ganz offen'
                  : p <= 0
                    ? 'Geschlossen'
                    : `${p} % offen`
                : x.wert === 'closed'
                  ? 'Geschlossen'
                  : 'Offen',
          st
            ? K(
                'roll',
                ik('hoch'),
                'z',
                `data-id="${e(x.entity_id)}" data-v="auf" data-f="h${e(x.entity_id)}" aria-label="${e(x.name)} öffnen"`,
              ) +
                K(
                  'roll',
                  ik('runter'),
                  'z',
                  `data-id="${e(x.entity_id)}" data-v="zu" data-f="z${e(x.entity_id)}" aria-label="${e(x.name)} schließen"`,
                )
            : '',
          st && p != null ? this.regler('rollladen_position', x, p, 'Offen', 'kalt') : '',
        ),
      );
    }
    for (const x of n('medien')) {
      const sp = x.wert === 'playing',
        st = x.steuerbar && da(x);
      rechts.push(
        this.geraet(
          x,
          'musik',
          sp ? `Läuft ${EQ}` : x.wert === 'paused' ? 'Pause' : 'Aus',
          st
            ? K(
                'musik',
                ik(sp ? 'pause' : 'play'),
                'z',
                `data-id="${e(x.entity_id)}" data-f="m${e(x.entity_id)}" aria-label="${sp ? 'Pause' : 'Abspielen'}"`,
              )
            : '',
          st && x.attribute.volume_level != null
            ? this.regler('medien_lautstaerke', x, Math.round(x.attribute.volume_level * 100), 'Lautstärke', 'kalt')
            : '',
        ),
      );
    }
    for (const a of ['fenster', 'tuer']) for (const x of n(a)) rechts.push(this.geraet(x, a, x.wert === 'on' ? 'Offen' : 'Geschlossen'));
    for (const x of n('schloss'))
      rechts.push(
        this.geraet(
          x,
          'schloss',
          { locked: 'Abgeschlossen', unlocked: 'Aufgeschlossen', open: 'Offen', jammed: 'Klemmt' }[x.wert] || 'Bewegt sich',
        ),
      );
    for (const x of n('temperatur'))
      werte.push(this.geraet(x, 'heiz', `${zahl(parseFloat(x.wert))} ${e(x.attribute.unit_of_measurement || '°C')}`));
    for (const x of n('feuchte')) werte.push(this.geraet(x, 'wasser', `${zahl(parseFloat(x.wert), 0)} % Luftfeuchte`));
    rechts.push(
      ...mehr(
        'w',
        'Messwerte',
        [l.temp != null ? `${zahl(l.temp)}°` : '', l.feuchte != null ? `${zahl(l.feuchte, 0)} %` : ''].filter(Boolean).join(', '),
        2,
        werte,
      ),
    );
    for (const x of n('waschmaschine'))
      rechts.push(
        this.geraet(
          x,
          'wasch',
          { run: 'Läuft', running: 'Läuft', in_use: 'Läuft', finished: 'Fertig', program_ended: 'Fertig', off: 'Aus', idle: 'Aus' }[
            x.wert
          ] || e(x.wert),
        ),
      );
    return `<div class="kopf">${K('haus', ik('zurueck'), 'z', 'data-f="zur" aria-label="Zurück zum Haus"')}<h1>${e(r.name)}</h1></div><div class="wahl">${this.m.raeume
      .filter(x => x.entitaeten.length || x.id === r.id)
      .map(
        x =>
          `<button type="button" data-a="raum" data-id="${e(x.id)}" data-f="c${e(x.id)}" aria-pressed="${x.id === r.id}">${e(x.name)}</button>`,
      )
      .join('')}</div>${
      links.length + rechts.length
        ? `<div class="zwei" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr))">${[links, rechts]
            .filter(x => x.length)
            .map(x => `<div class="karte">${x.join('')}</div>`)
            .join('')}</div>`
        : '<p class="karte">Diesem Raum sind in Home Assistant noch keine passenden Geräte zugeordnet.</p>'
    }`;
  }
  geraet(x, i, text, rechts = '', unten = '') {
    const g = da(x);
    return `<div class="ger${g ? '' : ' weg'}"><div class="o">${ik(i)}<div><b>${e(kurz(x, this.raum(x.raum_id)))}</b><small>${g ? text : x.status === 'unbekannt' ? 'Noch kein Wert' : 'Nicht erreichbar'}</small></div>${g ? rechts : ''}</div>${g ? unten : ''}</div>`;
  }
  regler(a, x, v, name, k = '') {
    return `<input type="range" class="${k}" min="0" max="100" step="1" value="${v}" style="--v:${v}%" data-r="${a}" data-id="${e(x.entity_id)}" data-f="v${e(x.entity_id)}" aria-label="${e(`${x.name}, ${name}`)}">`;
  }
  s_kind() {
    const m = this.m,
      b = (a, i, t, an, r, k = '') =>
        `<button type="button" class="${k}" data-a="${a}" data-id="${e(r.id)}" data-f="${a}${e(r.id)}" ${an == null ? '' : `aria-pressed="${an}"`}>${ik(i)}<span>${t}</span></button>`;
    return `<div class="kind"><div class="kopf">${this.menue()}<h1>Hallo, ${e((this._h.user?.name || '').split(' ')[0])}</h1></div>${
      m.raeume
        .map(r => {
          const l = lage(r),
            st = a => r.entitaeten.some(x => x.art === a && x.steuerbar && da(x));
          const t = [
            st('licht') ? b('raumlicht', 'licht', l.licht ? 'Mein Licht ist an' : 'Mein Licht ist aus', l.licht > 0, r) : '',
            st('medien') ? b('raummusik', 'musik', l.musik ? 'Musik läuft' : 'Musik starten', l.musik, r) : '',
            st('rollladen') ? b('raumroll', 'rolle', l.rollladen > 50 ? 'Rollladen zu' : 'Rollladen auf', null, r) : '',
          ].join('');
          return `${m.raeume.length > 1 ? `<h2>${e(r.name)}</h2>` : ''}<div class="gr">${t || '<p>Hier gibt es noch nichts zum Schalten.</p>'}</div>${l.fenster ? '<p class="warn">Dein Fenster ist offen.</p>' : ''}`;
        })
        .join('') +
        (m.raeume.length && m.module?.ansagen?.ruf
          ? `<div class="gr" style="grid-template-columns:1fr"><button type="button" data-a="ruf" data-f="ruf" style="min-height:96px">${ik('ton')}<span>Mama und Papa rufen</span></button></div>`
          : '') || '<p class="karte">Für dich ist noch kein Raum freigegeben. Frag deine Eltern.</p>'
    }${m.module?.familie ? `<div class="stapel">${this.fa_woche(3, 1)}${this.fa_einkauf(1)}</div>` : ''}</div>`;
  }

  /* ---------- Einrichten ---------- */
  s_einrichten() {
    const k = this.k,
      t = this.s.tab,
      T = [
        ['raeume', 'Räume'],
        ['plan', 'Grundriss'],
        ['leute', 'Personen'],
        ['funk', 'Funktionen'],
        ['vorlagen', 'Automationen'],
        ['module', 'Module'],
      ];
    if (!k) {
      this.s.seite = 'haus';
      return this.s_haus();
    }
    return `<div class="kopf">${this.menue()}<h1>Einrichten</h1></div><div class="wahl">${T.map(x => `<button type="button" data-a="tab" data-id="${x[0]}" data-f="t${x[0]}" aria-pressed="${t === x[0]}">${x[1]}</button>`).join('')}</div><div class="karte">${this['e_' + t]()}</div>${this.neuK ? `<div class="sich"><span>${this.kFehler() || 'Noch nicht gespeichert'}</span>${K('verwerfen', 'Verwerfen', 't', 'data-f="verw"')}${K('speichern', 'Speichern', '', `data-f="spei" ${this.kFehler() ? 'disabled' : ''}`)}</div>` : ''}`;
  }
  kFehler() {
    for (const l of Object.values(this.k.grundrisse)) if (l.some(q => ueber(q, l))) return 'Im Grundriss liegen Räume übereinander.';
    if (this.k.raeume.some(r => !r.name.trim())) return 'Ein Raum hat keinen Namen.';
    return '';
  }
  e_raeume() {
    const k = this.k,
      st = this.m.stockwerke || [],
      frei = (this.m.bereiche || []).filter(b => !k.raeume.some(r => r.bereich_id === b.id)),
      wieviel = r => this.raum(r.id)?.entitaeten.length,
      zahlen = r => {
        const n = wieviel(r);
        return r.ausgeblendet ? 'ausgeblendet' : n == null ? 'neu' : n ? `${n} ${n === 1 ? 'Gerät' : 'Geräte'}` : 'keine Geräte';
      },
      leer = k.raeume.filter(r => !r.ausgeblendet && wieviel(r) === 0);
    return `<p class="leise">Die Räume kommen aus den Bereichen in Home Assistant. Namen und Reihenfolge hier ändern nichts an deinen Bereichen. Tippe auf einen Raum, um ihn zu ändern.</p>${leer.length ? `<div class="reihe" style="margin:12px 0 4px">${K('leerweg', `${leer.length === 1 ? 'Einen Bereich' : `${leer.length} Bereiche`} ohne Geräte ausblenden`, 'z', 'data-f="lw"')}</div>` : ''}${k.raeume
      .map((r, i) =>
        this.s.offen !== r.id
          ? `<div class="rz zu"><div class="o"><button type="button" class="ln" data-a="rauf" data-id="${e(r.id)}" data-f="ra${e(r.id)}" aria-expanded="false"><b>${e(r.name)}</b><small>${TYPEN[r.typ]}, ${zahlen(r)}</small></button><input type="checkbox" class="schalt" data-k="zeigen" data-i="${i}" data-f="x${i}" ${r.ausgeblendet ? '' : 'checked'} aria-label="${e(r.name)} anzeigen"></div></div>`
          : `<div class="rz"><div class="f"><label class="feld">Name<input data-k="name" data-i="${i}" data-f="n${i}" maxlength="80" value="${e(r.name)}"></label><label class="feld">Art<select data-k="typ" data-i="${i}" data-f="y${i}">${Object.entries(
              TYPEN,
            )
              .map(([a, b]) => `<option value="${a}" ${r.typ === a ? 'selected' : ''}>${b}</option>`)
              .join(
                '',
              )}</select></label>${st.length ? `<label class="feld">Stockwerk<select data-k="stockwerk_id" data-i="${i}" data-f="o${i}"><option value="">Ohne</option>${st.map(x => `<option value="${e(x.id)}" ${r.stockwerk_id === x.id ? 'selected' : ''}>${e(x.name)}</option>`).join('')}</select></label>` : ''}</div><div class="reihe"><label class="ck"><input type="checkbox" data-k="zeigen" data-i="${i}" data-f="x${i}" ${r.ausgeblendet ? '' : 'checked'}>Anzeigen</label><span class="sp"></span>${K('rhoch', ik('hoch'), 'z', `data-i="${i}" data-f="rh${i}" ${i ? '' : 'disabled'} aria-label="${e(r.name)} nach oben"`)}${K('rrunter', ik('runter'), 'z', `data-i="${i}" data-f="rr${i}" ${i < k.raeume.length - 1 ? '' : 'disabled'} aria-label="${e(r.name)} nach unten"`)}${K('rauf', 'Fertig', 'z', 'data-id="" data-f="rzu"')}</div></div>`,
      )
      .join(
        '',
      )}${frei.length ? `<h2 style="margin-top:20px">Neue Bereiche</h2><div class="reihe">${frei.map(b => K('rneu', ik('plus') + e(b.name), 'z', `data-id="${e(b.id)}"`)).join('')}</div>` : ''}`;
  }
  kEtagen() {
    const st = new Map((this.m.stockwerke || []).map(x => [x.id, x]));
    return stockwerke(
      this.k.raeume
        .filter(r => !r.ausgeblendet)
        .map(r => ({ ...r, stockwerk: st.get(r.stockwerk_id)?.name, ebene: st.get(r.stockwerk_id)?.ebene })),
    );
  }
  kPlan(id) {
    const k = this.k,
      von = i =>
        insHaus(
          k.raeume
            .filter(r => !r.ausgeblendet && (r.stockwerk_id || OHNE) === i)
            .map(r => ({ ...r, entitaeten: this.raum(r.id)?.entitaeten })),
        );
    if (!k.grundrisse[id]) k.grundrisse[id] = anordnen(von(id), hausbreite(this.kEtagen().map(x => von(x.id))));
    return k.grundrisse[id];
  }
  kSauber() {
    // Räume, die umgezogen, ausgeblendet oder draußen sind, aus den Grundrissen nehmen
    const k = this.k,
      wo = new Map(k.raeume.filter(r => !r.ausgeblendet && r.typ !== 'draussen').map(r => [r.id, r.stockwerk_id || OHNE]));
    for (const [id, l] of Object.entries(k.grundrisse)) {
      const n = l.filter(q => q.raum_id == null || wo.get(q.raum_id) === id);
      if (n.some(q => q.raum_id != null)) k.grundrisse[id] = n;
      else delete k.grundrisse[id];
    }
  }
  kName(q) {
    return q.raum_id ? this.k.raeume.find(r => r.id === q.raum_id)?.name : TYPEN[q.typ];
  }
  e_plan() {
    const et = this.kEtagen();
    if (!et.length) return '<p>Es gibt noch keinen Raum für einen Grundriss.</p>';
    if (!et.some(x => x.id === this.s.bst)) this.s.bst = (et.find(x => x.s === 0) || et[0]).id;
    const id = this.s.bst,
      l = this.kPlan(id),
      fehlt = this.k.raeume.filter(
        r => !r.ausgeblendet && r.typ !== 'draussen' && (r.stockwerk_id || OHNE) === id && !l.some(q => q.raum_id === r.id),
      ),
      q = l[this.s.bw];
    return `<p class="leise">Zieh einen Raum an seinen Platz. Am Punkt unten rechts änderst du die Größe. Ein Kästchen sind 50 Zentimeter.</p>${et.length > 1 ? `<div class="wahl" style="margin-top:12px">${et.map(x => `<button type="button" data-a="bst" data-id="${e(x.id)}" data-f="b${e(x.id)}" aria-pressed="${x.id === id}">${e(x.name)}</button>`).join('')}</div>` : ''}${this.bauplan()}<div class="reihe" style="margin-top:12px">${fehlt.map(r => K('dazu', ik('plus') + e(r.name), 'z', `data-id="${e(r.id)}"`)).join('')}${K('treppe', ik('plus') + 'Treppe', 'z')}${q ? K('raus', 'Aus dem Grundriss nehmen', 't rot') : ''}<span class="sp"></span>${K('ordnen', 'Neu anordnen', 't')}</div>`;
  }
  bauplan() {
    const l = this.kPlan(this.s.bst);
    return `<svg id="g3b" viewBox="-6 -6 ${GX * F + 12} ${GY * F + 12}" role="application" aria-label="Grundriss, Räume lassen sich ziehen"><path class="ras" d="${Array.from({ length: GX + 1 }, (_, i) => `M${i * F} 0V${GY * F}`).join('')}${Array.from({ length: GY + 1 }, (_, i) => `M0 ${i * F}H${GX * F}`).join('')}"/>${l.map((q, i) => `<g data-q="${i}" class="${i === this.s.bw ? 'w' : ''}${ueber(q, l) ? ' ueb' : ''}"><rect x="${q.x * F}" y="${q.y * F}" width="${q.breite * F}" height="${q.hoehe * F}"/><text x="${(q.x + q.breite / 2) * F}" y="${(q.y + q.hoehe / 2) * F}" style="font-size:${Math.min(23, Math.max(11, (q.breite * F - 10) / ((this.kName(q) || '').length * 0.6 || 1))).toFixed(1)}px">${e(this.kName(q))}</text><text class="kl" x="${(q.x + q.breite / 2) * F}" y="${(q.y + q.hoehe / 2) * F + 25}">${zahl(q.breite / 2)} × ${zahl(q.hoehe / 2)} m</text>${i === this.s.bw ? `<circle data-z="1" cx="${(q.x + q.breite) * F}" cy="${(q.y + q.hoehe) * F}" r="17"/>` : ''}</g>`).join('')}</svg>`;
  }
  e_leute() {
    const k = this.k;
    if (!this.leute) return '<p>Einen Moment …</p>';
    if (!this.leute.length) return '<p>Die Konten ließen sich nicht laden.</p>';
    return `<p class="leise">Jeder meldet sich mit seinem Konto in Home Assistant an. Kinder und Wandtablets sehen und schalten hier nur die Räume, die du freigibst.</p><p class="leise" style="margin-top:8px">Das gilt für „Mein Haus“. Andere Seiten von Home Assistant blendest du für ein Kind im Kinderkonto selbst aus.</p>${this.leute
      .map((u, i) => {
        const p = k.personen[u.id],
          ro = p?.rolle || (u.admin ? 'verwaltung' : 'erwachsen'),
          eng = ['kind', 'tablet'].includes(ro),
          ich = u.id === this._h.user?.id;
        return `<div class="rz"><div class="reihe"><b class="sp">${e(u.name)}${ich ? ' (du)' : ''}</b><label class="feld" style="min-width:200px"><select data-k="rolle" data-id="${u.id}" data-f="p${i}" ${ich ? 'disabled' : ''} aria-label="Rolle für ${e(u.name)}">${Object.entries(
          ROLLEN,
        )
          .filter(([a]) => a !== 'verwaltung' || u.admin)
          .map(([a, b]) => `<option value="${a}" ${ro === a ? 'selected' : ''}>${b}</option>`)
          .join('')}</select></label></div>${
          eng
            ? `<div class="reihe">${k.raeume
                .filter(r => !r.ausgeblendet)
                .map(
                  r =>
                    `<label class="ck" style="margin-right:12px"><input type="checkbox" data-k="frei" data-id="${u.id}" data-r2="${e(r.id)}" ${p.raeume.includes(r.id) ? 'checked' : ''}>${e(r.name)}</label>`,
                )
                .join('')}</div>`
            : ''
        }</div>`;
      })
      .join('')}`;
  }
  e_funk() {
    return `<p class="leise">Was du ausschaltest, verschwindet bei allen. In Home Assistant ändert sich nichts.</p>${Object.entries(FUNK)
      .map(
        ([a, b]) =>
          `<div class="ger"><div class="o"><div><b>${b}</b></div><input type="checkbox" class="schalt" data-k="funk" data-id="${a}" data-f="u${a}" ${this.k.funktionen.includes(a) ? 'checked' : ''} aria-label="${b}"></div></div>`,
      )
      .join('')}`;
  }
  // Steht hier, solange das Paket mit den Modulen fehlt
  e_module() {
    return `<div class="stapel"><div><h2>Mehr für dein Haus</h2><p>Haus und Räume sind kostenlos und bleiben es. Vier weitere Module gibt es als eigenes Paket, einmal bezahlt und ohne Abo.</p></div><ul class="liste">${[
      ['ton', 'Ansagen', 'Dein Haus spricht über deine Lautsprecher.'],
      ['familie', 'Familie', 'Termine, Müll und Einkaufsliste.'],
      ['puls', 'Hauszustand', 'Was ausgefallen ist und bald leer wird.'],
      ['mappe', 'Wenn ich ausfalle', 'Die Mappe für den Ernstfall.'],
    ]
      .map(([i, n, t]) => `<li>${ik(i)}<div><b>${n}</b><span class="leise">${t}</span></div></li>`)
      .join(
        '',
      )}</ul><div class="reihe"><a class="k" href="https://dashausmachtmit.de/mein-haus/" target="_blank" rel="noopener">Ansehen</a></div><p class="leise">Schon gekauft? In der E-Mail zu deinem Schlüssel steht, wie du das Paket installierst.</p></div>`;
  }
  gemerkt() {
    this.neuK = true;
    this.male();
  }

  /* ---------- Knöpfe ---------- */
  a_menue() {
    this.dispatchEvent(new CustomEvent('hass-toggle-menu', { bubbles: true, composed: true }));
  }
  a_haus() {
    this.s.seite = 'haus';
    this.male(1);
  }
  a_raum(b) {
    this.s.seite = 'raum';
    this.s.raum = b.dataset.id;
    this.male(1);
  }
  a_st(b) {
    this.s.st = b.dataset.id === 'alle' ? 'alle' : +b.dataset.id;
    this.male();
  }
  a_raumlicht(b) {
    this.raumlicht(b.dataset.id);
  }
  raumlicht(id, soll) {
    const r = this.raum(id);
    if (!r) return this.male();
    const l = r.entitaeten.filter(x => x.art === 'licht' && x.steuerbar && da(x)),
      an = soll ?? !l.some(x => x.wert === 'on');
    for (const x of l)
      if ((x.wert === 'on') !== an) {
        x.wert = an ? 'on' : 'off';
        this.tu(an ? 'licht_an' : 'licht_aus', x.entity_id);
      }
    this.male();
  }
  // Beim Dimmen gehen nur die Lampen mit, die schon brennen. Brennt gar kein Licht, gehen alle dimmbaren an.
  raumhell(id, v) {
    if (!v) return this.raumlicht(id, false);
    const alle = (this.raum(id)?.entitaeten || []).filter(x => x.art === 'licht' && da(x)),
      l = alle.filter(x => x.steuerbar && x.attribute.dimmbar),
      brennt = alle.some(x => x.wert === 'on');
    for (const x of brennt ? l.filter(y => y.wert === 'on') : l) {
      x.wert = 'on';
      x.attribute.brightness = Math.round(v * 2.55);
      this.tu('licht_helligkeit', x.entity_id, v);
    }
    this.male();
  }
  a_raummusik(b) {
    const l = this.raum(b.dataset.id).entitaeten.filter(x => x.art === 'medien' && x.steuerbar && da(x)),
      sp = l.filter(x => x.wert === 'playing');
    if (sp.length) sp.forEach(x => this.tu('medien_pause', x.entity_id));
    else if (l[0]) this.tu('medien_start', l[0].entity_id);
  }
  a_raumroll(b) {
    const r = this.raum(b.dataset.id),
      zu = lage(r).rollladen > 50;
    r.entitaeten
      .filter(x => x.art === 'rollladen' && x.steuerbar && da(x))
      .forEach(x => this.tu(zu ? 'rollladen_zu' : 'rollladen_auf', x.entity_id));
  }
  a_roll(b) {
    this.tu(`rollladen_${b.dataset.v}`, b.dataset.id);
  }
  a_musik(b) {
    this.tu(this.idx.get(b.dataset.id).wert === 'playing' ? 'medien_pause' : 'medien_start', b.dataset.id);
  }
  a_warm(b) {
    // mehrere Tipper zusammenfassen
    const x = this.idx.get(b.dataset.id),
      a = x.attribute,
      s = a.target_temp_step || 0.5,
      von = a.min_temp ?? 5,
      n = Math.round((a.temperature - von) / s) + +b.dataset.d,
      v = Math.min(a.max_temp ?? 30, Math.max(von, +(von + n * s).toFixed(2)));
    a.temperature = v;
    this.regelt = true;
    this.male();
    clearTimeout(this.tw);
    this.tw = setTimeout(() => {
      this.tw = 0;
      this.regelt = false;
      this.tu('heizung_soll', x.entity_id, v);
    }, 700);
  }
  a_dreh(b) {
    const g = this.s,
      a = g.dreh,
      z = a + +b.dataset.d,
      t0 = performance.now(),
      ruhig = matchMedia('(prefers-reduced-motion:reduce)').matches,
      lauf = t => {
        const k = ruhig ? 1 : Math.min(1, Math.max(0, (t - t0) / 380));
        g.dreh = a + (z - a) * (1 - (1 - k) ** 3);
        this.zeichne();
        if (k < 1 && this.isConnected) requestAnimationFrame(lauf);
      };
    requestAnimationFrame(lauf);
  }
  async a_einrichten() {
    if (!this.pl?.lauf) this.pl = null;
    this.k = klon(this.m.einstellungen);
    this.k.raeume.sort((a, b) => a.reihenfolge - b.reihenfolge);
    this.neuK = false;
    this.s.seite = 'einrichten';
    this.s.bw = -1;
    this.male(1);
    await this.konten();
    if (this.s.tab === 'leute') this.male();
  }
  async konten() {
    try {
      const l = await this._h.callWS({ type: 'config/auth/list' });
      this.leute = l
        .filter(u => !u.system_generated && u.is_active)
        .map(u => ({ id: u.id, name: u.name || 'Ohne Namen', admin: u.is_owner || (u.group_ids || []).includes('system-admin') }));
    } catch {
      this.leute = [];
    }
  }
  a_geh(b) {
    history.pushState(null, '', b.dataset.id);
    window.dispatchEvent(new CustomEvent('location-changed', { detail: { replace: false } }));
  }
  a_fertig() {
    if (this.neuK) return this.ton('Erst speichern oder verwerfen');
    this.k = null;
    this.s.seite = 'haus';
    this.male(1);
  }
  a_verwerfen() {
    this.neuK = false;
    this.k = klon(this.m.einstellungen);
    this.k.raeume.sort((a, b) => a.reihenfolge - b.reihenfolge);
    this.s.bw = -1;
    this.male();
  }
  async a_speichern() {
    this.kSauber();
    this.k.raeume.forEach((r, i) => {
      r.reihenfolge = i;
      r.name = r.name.trim();
    });
    try {
      const x = await this._h.callWS({ type: `${D}/speichern`, daten: this.k });
      this.k.revision = x.revision;
      this.neuK = false;
      this.ton('Gespeichert');
      this.male();
    } catch (x) {
      this.ton(x?.code === 'ungueltige_daten' ? x.message : FEHLER[x?.code] || 'Speichern hat nicht geklappt.');
    }
  }
  a_tab(b) {
    this.s.tab = b.dataset.id;
    this.s.bw = -1;
    if (!this.pl?.lauf) this.pl = null;
    this.male(1);
  }
  tausch(i, j) {
    const l = this.k.raeume;
    [l[i], l[j]] = [l[j], l[i]];
    this.gemerkt();
  }
  a_rhoch(b) {
    this.tausch(+b.dataset.i, +b.dataset.i - 1);
  }
  a_rrunter(b) {
    this.tausch(+b.dataset.i, +b.dataset.i + 1);
  }
  a_rauf(b) {
    this.s.offen = b.dataset.id;
    this.male();
  }
  a_leerweg() {
    for (const r of this.k.raeume) if (this.raum(r.id)?.entitaeten.length === 0) r.ausgeblendet = true;
    this.kSauber();
    this.gemerkt();
  }
  a_rneu(b) {
    const x = this.m.bereiche.find(q => q.id === b.dataset.id);
    this.k.raeume.push({
      id: x.id,
      bereich_id: x.id,
      name: x.name.trim().slice(0, 80),
      reihenfolge: this.k.raeume.length,
      stockwerk_id: x.stockwerk_id,
      ausgeblendet: false,
      typ: x.typ,
    });
    this.gemerkt();
  }
  a_bst(b) {
    this.s.bst = b.dataset.id;
    this.s.bw = -1;
    this.male();
  }
  platz(q) {
    const l = this.kPlan(this.s.bst);
    for (const [w, h] of [
      [8, 6],
      [6, 6],
      [5, 4],
      [4, 4],
      [3, 3],
    ])
      for (let y = 0; y + h <= GY; y++)
        for (let x = 0; x + w <= GX; x++) {
          const n = { ...q, x, y, breite: w, hoehe: h };
          if (!ueber(n, l)) {
            l.push(n);
            this.s.bw = l.length - 1;
            return this.gemerkt();
          }
        }
    this.ton('Auf dem Raster ist kein Platz mehr. Mach erst einen Raum kleiner.');
  }
  a_dazu(b) {
    this.platz({ raum_id: b.dataset.id, typ: null });
  }
  a_treppe() {
    this.platz({ raum_id: null, typ: 'treppe' });
  }
  a_raus() {
    this.kPlan(this.s.bst).splice(this.s.bw, 1);
    this.s.bw = -1;
    this.gemerkt();
  }
  a_ordnen() {
    delete this.k.grundrisse[this.s.bst];
    this.kPlan(this.s.bst);
    this.s.bw = -1;
    this.gemerkt();
  }

  /* ---------- Eingaben ---------- */
  eingabe(x) {
    const d = x.dataset;
    if (d.y) return this['y_' + d.y](x, true);
    if (d.x) return this.x_ein(x);
    if (d.r) {
      this.regelt = true;
      x.style.setProperty('--v', x.value + '%');
    } else if (d.k === 'name') {
      this.k.raeume[+d.i].name = x.value;
      if (!this.neuK) this.gemerkt();
    }
  }
  aenderung(x) {
    const d = x.dataset;
    if (d.y) return this['y_' + d.y](x, false);
    if (d.x) return this.x_aus(x);
    if (d.r === 'raum_helligkeit') {
      this.regelt = false;
      return this.raumhell(d.id, +x.value);
    }
    if (d.r) {
      this.regelt = false;
      const v = +x.value,
        q = this.idx.get(d.id);
      if (d.r === 'licht_helligkeit') {
        q.wert = v ? 'on' : 'off';
        q.attribute.brightness = Math.round(v * 2.55);
        this.tu(v ? d.r : 'licht_aus', d.id, v || undefined);
      } else {
        if (d.r === 'rollladen_position') q.attribute.current_position = v;
        else q.attribute.volume_level = v / 100;
        this.tu(d.r, d.id, v);
      }
      return this.male();
    }
    if (d.s === 'licht') {
      const q = this.idx.get(d.id);
      q.wert = x.checked ? 'on' : 'off';
      this.tu(x.checked ? 'licht_an' : 'licht_aus', d.id);
      return this.male();
    }
    if (d.s === 'raumlicht') return this.raumlicht(this.s.raum, x.checked);
    if (!d.k || d.k === 'name') return;
    const k = this.k,
      r = k.raeume[+d.i];
    if (d.k === 'typ') r.typ = x.value;
    else if (d.k === 'stockwerk_id') r.stockwerk_id = x.value || null;
    else if (d.k === 'zeigen') r.ausgeblendet = !x.checked;
    else if (d.k === 'funk') k.funktionen = x.checked ? [...k.funktionen, d.id] : k.funktionen.filter(a => a !== d.id);
    else if (d.k === 'rolle') {
      const eng = ['kind', 'tablet'].includes(x.value),
        alt = k.personen[d.id];
      k.personen[d.id] = {
        rolle: x.value,
        raeume: eng
          ? alt?.raeume?.length
            ? alt.raeume
            : x.value === 'tablet'
              ? k.raeume.filter(q => !q.ausgeblendet).map(q => q.id)
              : []
          : [],
      };
    } else if (d.k === 'frei') {
      const p = k.personen[d.id];
      p.raeume = x.checked ? [...p.raeume, d.r2] : p.raeume.filter(a => a !== d.r2);
    }
    if (['typ', 'stockwerk_id', 'zeigen'].includes(d.k)) this.kSauber();
    this.gemerkt();
  }

  /* ---------- 3D und Ziehen ---------- */
  zeichne() {
    const pl = this.$('#g3p');
    if (!pl) return;
    if (!window.H3 || !h3) {
      lade3()
        .then(() => this.zeichne())
        .catch(() => {
          this.kein3 = true;
          this.male();
        });
      return;
    }
    const H = window.H3;
    if (!H.geht()) return;
    const g = this.s,
      et = this.etagen(),
      plan = this.plan(),
      cv = H.leinwand(),
      Z = new Map(this.m.raeume.map(r => [r.id, lage(r)])),
      zu = id => {
        const l = Z.get(id);
        return l && { licht: l.licht, rollladen: l.rollladen, fenster: l.fenster };
      };
    if (cv.parentNode !== pl) pl.prepend(cv);
    H.zeige({
      plan,
      s: g.st,
      st: et.map(x => x.s),
      wahl: -1,
      dreh: g.dreh,
      kipp: g.kipp,
      nacht: this.istNacht(),
      raum: zu,
      zustand: [...Z.values()].map(l => [Math.round(l.licht / 5), l.rollladen != null && l.rollladen < 40, l.fenster]),
    });
    const schild = (id, a, n, t, p, an, mu, li) =>
      `<button type="button" class="hm${an ? ' an' : ''}${li ? ' li' : ''}" data-a="${a}" data-id="${e(id)}" data-f="g${e(id)}" style="left:${p[0].toFixed(1)}px;top:${p[1].toFixed(1)}px"><i></i><span>${e(n)}${t ? `<small>${t}</small>` : ''}</span>${mu ? EQ : ''}</button>`;
    const akt = this.shadowRoot.activeElement?.dataset?.f;
    this.$('#g3m').innerHTML =
      g.st === 'alle'
        ? et
            .map(x => {
              const q = plan.filter(v => v.s === x.s);
              if (!q.length) return '';
              const m = (f, a) => (Math.min(...q.map(v => v[f])) + Math.max(...q.map(v => v[f] + v[a]))) / 2,
                l = q.map(v => Z.get(v.r)).filter(Boolean);
              return schild(
                x.s,
                'st',
                x.name,
                '',
                [12, H.punkt(m('x', 'w'), m('y', 'h'), x.s * H.AB + 0.6)[1]],
                l.some(v => v.licht),
                l.some(v => v.musik),
                1,
              );
            })
            .join('')
        : plan
            .filter(q => q.s === g.st && q.r)
            .map(q => {
              const r = this.raum(q.r),
                l = Z.get(q.r);
              return r
                ? schild(
                    r.id,
                    'raum',
                    r.name,
                    [l.temp != null ? `${zahl(l.temp, 0)}°` : '', l.fenster ? 'Fenster offen' : ''].filter(Boolean).join(', '),
                    H.punkt(q.x + q.w / 2, q.y + q.h / 2, 0.5),
                    l.licht,
                    l.musik,
                  )
                : '';
            })
            .join('');
    if (g.st !== 'alle') this.entzerre(Z);
    if (akt?.startsWith('g')) this.$(`#g3m [data-f="${CSS_(akt)}"]`)?.focus({ preventScroll: true });
  }
  // Schilder dürfen sich nie verdecken: erst verschieben, dann kürzen, zuletzt bleibt ein Punkt
  entzerre(Z) {
    const f = this.$('#g3m'),
      W = f.clientWidth,
      H = f.clientHeight,
      rang = b => {
        const l = Z.get(b.dataset.id);
        return (l?.licht ? 4 : 0) + (l?.fenster ? 8 : 0) + (l?.musik ? 2 : 0);
      };
    const l = [...f.children].map(b => ({ b, m: {}, x: parseFloat(b.style.left), y: parseFloat(b.style.top), r: rang(b) }));
    // Erst alle umstellen, dann alle messen, sonst rechnet der Browser für jedes Schild neu
    for (const k of ['', 'kz', 'pk']) {
      for (const { b } of l) {
        b.classList.remove('kz', 'pk');
        if (k) b.classList.add(k);
      }
      for (const q of l) q.m[k] = [q.b.offsetWidth, q.b.offsetHeight];
    }
    l.sort((a, b) => b.r - a.r || a.y - b.y);
    // Punkte zuerst reservieren, damit jeder Raum sichtbar bleibt
    let fest;
    const VER = [
        [0, 0],
        [0, -14],
        [0, 14],
        [-16, 0],
        [16, 0],
        [0, -26],
        [0, 26],
        [-28, -12],
        [28, -12],
        [-28, 12],
        [28, 12],
        [0, -38],
        [0, 38],
        [-38, 0],
        [38, 0],
        [-34, -26],
        [34, -26],
        [-34, 26],
        [34, 26],
      ],
      frei = (a, ohne) =>
        !fest.some(c => a[0] < c[2] && c[0] < a[2] && a[1] < c[3] && c[1] < a[3]) &&
        !l.some(q => q !== ohne && !q.fertig && a[0] < q.x + 7 && q.x - 7 < a[2] && a[1] < q.y + 7 && q.y - 7 < a[3]);
    // Mit Temperatur, wenn Platz ist. Sonst lieber alle Namen ohne Temperatur als viele Punkte
    const lege = stufen => {
      fest = [[W - 118, H - 70, W, H]];
      let punkte = 0;
      for (const q of l) q.fertig = false;
      for (const q of l) {
        let ok = false;
        for (const k of stufen) {
          const [w, h] = q.m[k],
            n = w / 2 - 15;
          for (const [dx, dy] of k === 'pk'
            ? VER
            : [...VER.slice(0, 5), [n, 0], [-n, 0], [n, -14], [-n, -14], [n, 14], [-n, 14], ...VER.slice(5)]) {
            const x = Math.max(w / 2 + 4, Math.min(W - w / 2 - 4, q.x + dx)),
              y = Math.max(h / 2 + 4, Math.min(H - h / 2 - 4, q.y + dy)),
              a = [x - w / 2 - 2, y - h / 2 - 2, x + w / 2 + 2, y + h / 2 + 2];
            if (!frei(a, q)) continue;
            q.b.classList.remove('kz', 'pk');
            if (k) q.b.classList.add(k);
            q.b.style.left = `${x.toFixed(1)}px`;
            q.b.style.top = `${y.toFixed(1)}px`;
            fest.push(a);
            ok = true;
            punkte += k === 'pk';
            break;
          }
          if (ok) break;
        }
        if (!ok) {
          punkte++;
          q.b.classList.remove('kz');
          q.b.classList.add('pk');
          const [x, y] = RING.map(([a, b]) => [q.x + a, q.y + b]).find(
            ([a, b]) =>
              a > 16 &&
              a < W - 16 &&
              b > 16 &&
              b < H - 16 &&
              !fest.some(c => a - 14 < c[2] && c[0] < a + 14 && b - 14 < c[3] && c[1] < b + 14),
          ) || [q.x, q.y];
          q.b.style.left = `${x.toFixed(1)}px`;
          q.b.style.top = `${y.toFixed(1)}px`;
          fest.push([x - 14, y - 14, x + 14, y + 14]);
        }
        q.fertig = true;
        if (q.b.classList.contains('pk')) q.b.title = q.b.querySelector('span').firstChild.data;
      }
      return punkte;
    };
    const n = lege(['', 'kz', 'pk']);
    if (n && lege(['kz', 'pk']) >= n) lege(['', 'kz', 'pk']);
  }
  runter(ev) {
    const t = ev.target,
      b = t.closest?.('#g3b');
    if (t.type === 'range') this.regelt = true;
    if (b) {
      const g = t.closest('[data-q]');
      if (!g) {
        this.s.bw = -1;
        return this.male();
      }
      const i = +g.dataset.q,
        p = this.kPlan(this.s.bst)[i];
      this.s.bw = i;
      this.zieh = {
        art: t.dataset.z ? 'gr' : 'ort',
        p,
        k: (GX * F + 12) / b.getBoundingClientRect().width / F,
        x: ev.clientX,
        y: ev.clientY,
        a: { ...p },
        w: 0,
      };
      ev.preventDefault();
      this.bauNeu();
    } else if (t.id === 'g3c') {
      if (window.H3) window.H3.schnell = true;
      this.zieh = { art: 'dreh', x: ev.clientX, y: ev.clientY, d: this.s.dreh, k: this.s.kipp, w: 0 };
    }
  }
  bauNeu() {
    const b = this.$('#g3b');
    if (b) b.outerHTML = this.bauplan();
  }
  bewegt(ev) {
    const z = this.zieh;
    if (!z) return;
    const dx = ev.clientX - z.x,
      dy = ev.clientY - z.y;
    z.w = Math.max(z.w, Math.hypot(dx, dy));
    if (z.art === 'dreh') {
      this.s.dreh = z.d + dx * 0.009;
      if (ev.pointerType === 'mouse') this.s.kipp = Math.max(0.45, Math.min(1.35, z.k + dy * 0.005));
      this.bild ||= requestAnimationFrame(() => {
        this.bild = 0;
        this.zeichne();
      });
      return;
    }
    const rx = Math.round(dx * z.k),
      ry = Math.round(dy * z.k),
      p = z.p,
      a = z.a;
    if (z.art === 'ort') {
      p.x = Math.max(0, Math.min(GX - p.breite, a.x + rx));
      p.y = Math.max(0, Math.min(GY - p.hoehe, a.y + ry));
    } else {
      p.breite = Math.max(3, Math.min(GX - p.x, a.breite + rx));
      p.hoehe = Math.max(3, Math.min(GY - p.y, a.hoehe + ry));
    }
    this.bauNeu();
  }
  hoch(ev) {
    const z = this.zieh;
    if (!z) {
      if (this.regelt && !this.tw) {
        this.regelt = false;
      }
      if (this.spaeter && !this.regelt && this.s.seite !== 'einrichten') setTimeout(() => this.spaeter && !this.regelt && this.male(), 50);
      return;
    }
    this.zieh = null;
    if (window.H3) window.H3.schnell = false;
    if (z.art !== 'dreh') {
      if (JSON.stringify(z.p) !== JSON.stringify(z.a)) this.neuK = true;
      return this.male();
    }
    if (z.w <= 7 && ev.type === 'pointerup') {
      const cv = this.$('#g3c'),
        b = cv?.getBoundingClientRect(),
        H = window.H3;
      if (b)
        for (const s of this.s.st === 'alle'
          ? this.etagen()
              .map(x => x.s)
              .reverse()
          : [this.s.st]) {
          const [x, y] = H.strahl(ev.clientX - b.left, ev.clientY - b.top, this.s.st === 'alle' ? s * H.AB : 0),
            q = this.plan().find(v => v.s === s && x > v.x && x < v.x + v.w && y > v.y && y < v.y + v.h);
          if (q) {
            if (this.s.st === 'alle') {
              this.s.st = s;
              return this.male();
            }
            if (q.r) {
              this.s.seite = 'raum';
              this.s.raum = q.r;
              return this.male(1);
            }
          }
        }
    }
    if (this.spaeter) this.male();
  }
}
// Weitere Pakete dürfen Seiten mitbringen. Jede Datei wird nur einmal geladen.
const SEITEN = new Map();
const ladeSeite = url => {
  if (!SEITEN.has(url))
    SEITEN.set(
      url,
      import(url)
        .then(x => {
          Object.assign(MeinHaus.prototype, x.default({ e, klon, ik, K, D }));
          SEITEN.get(url).fertig = true;
        })
        .catch(f => {
          SEITEN.delete(url);
          throw f;
        }),
    );
  return SEITEN.get(url);
};
// Plätze rund um einen Raum, vom nächsten zum weitesten
const RING = [0, 24, 40, 56, 72, 90].flatMap(r =>
  r ? Array.from({ length: 12 }, (_, i) => [r * Math.cos((i * Math.PI) / 6), r * Math.sin((i * Math.PI) / 6)]) : [[0, 0]],
);
const CSS_ = s => (window.CSS?.escape ? window.CSS.escape(s) : s);
for (const n of Object.keys(IK)) IK[n] = IK[n].replace(/(\d\.\d)00/g, '$1');
Object.assign(MeinHaus.prototype, uebernehmen({ e, ik, K, D }));
if (!customElements.get('haus-macht-mit-panel')) customElements.define('haus-macht-mit-panel', MeinHaus);
