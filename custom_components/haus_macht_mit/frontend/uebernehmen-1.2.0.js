/* Das Haus macht mit: Einrichten, Automationen. MIT License, Copyright (c) 2026 Rene Staude

   Zeigt jede Automation, jedes Skript und jeden Helfer aus dem Plan im vollen Wortlaut.
   Erst nach der Bestätigung legt diese Seite sie an, und zwar mit der Verbindung des
   angemeldeten Administrators und über dieselbe Schnittstelle wie die Editoren von
   Home Assistant. Die Erweiterung prüft jeden Schritt und merkt sich, was von ihr ist. */

const HELFER = ['input_boolean', 'input_select', 'schedule', 'input_datetime'];

const ART = {
  automation: 'Automation',
  script: 'Skript',
  input_boolean: 'Schalter',
  input_select: 'Auswahl',
  schedule: 'Zeitplan',
  input_datetime: 'Zeitpunkt',
};

const FEHLER = {
  automation_include: 'In deiner configuration.yaml fehlt die Zeile „automation: !include automations.yaml“.',
  script_include: 'In deiner configuration.yaml fehlt die Zeile „script: !include scripts.yaml“.',
  include: 'Deine configuration.yaml ließ sich nicht prüfen.',
  files:
    'Deine automations.yaml oder scripts.yaml enthält etwas, das beim Speichern verloren ginge, zum Beispiel „!secret“ oder „!include“. Deshalb wird hier nichts geändert.',
  helper_missing: 'Eine Art von Helfer fehlt in deinem Home Assistant. Meist fehlt „default_config:“ in der configuration.yaml.',
  yaml: 'Eine Vorlage in deinem Plan ist ungültig. Hol den Plan neu ab.',
  validation: 'Home Assistant nimmt eine Automation oder ein Skript aus deinem Plan nicht an. Prüf die zugeordneten Geräte.',
  veraltet: 'In deinem Haus hat sich inzwischen etwas geändert. Schau dir die Liste bitte noch einmal an.',
  laeuft: 'Gerade läuft schon eine Übernahme, vielleicht auf einem anderen Gerät. Versuch es in einer Minute noch einmal.',
  nicht_bestaetigt: 'Gespeichert wurde etwas anderes als geplant.',
  nicht_aus: 'Die neue Automation ist nicht ausgeschaltet.',
  nicht_geladen: 'Die Erweiterung ist gerade nicht geladen.',
  unauthorized: 'Das darf nur ein Administrator von Home Assistant.',
  doppelt: 'In deinem Plan kommt ein Eintrag zweimal vor. Hol den Plan neu ab.',
  zeit: 'Home Assistant hat nicht rechtzeitig geantwortet.',
  kaputt: 'Home Assistant konnte den Eintrag nicht laden.',
};

const BERICHT = {
  offen: ['Hier fehlt noch ein Gerät', 'Ordne es unter „Geräte neu zuordnen“ zu, dann erscheint der Eintrag oben.'],
  hand: ['Das legst du von Hand an', 'Dafür gibt es keinen automatischen Weg.'],
  zeitplan: ['Hier fehlen noch deine Zeiten', 'Die Zeitpläne sind am Anfang leer.'],
  geaendert: ['Bleibt, wie es ist', 'Das hast du selbst geändert, gelöscht oder schon vorher gehabt.'],
  gebraucht: [
    'Wird noch gebraucht',
    'Eine andere Automation oder ein Skript benutzt es. Dashboards und Vorlagen in anderen Dateien werden hier nicht durchsucht.',
  ],
  vorhanden: ['Schon da', 'Hier ist nichts zu tun.'],
};

const SEITE = '/config/integrations/integration/haus_macht_mit';

/** Vergleicht zwei Texte Zeile für Zeile. Ergebnis: [' ' | '-' | '+', Zeile] */
export function vergleich(alt, neu) {
  const a = alt.split('\n');
  const b = neu.split('\n');
  const gleich = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0));

  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      gleich[i][j] = a[i] === b[j] ? gleich[i + 1][j + 1] + 1 : Math.max(gleich[i + 1][j], gleich[i][j + 1]);
    }
  }

  const aus = [];
  let i = 0;
  let j = 0;

  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) {
      aus.push([' ', a[i]]);
      i++;
      j++;
    } else if (j >= b.length || (i < a.length && gleich[i + 1][j] >= gleich[i][j + 1])) {
      aus.push(['-', a[i++]]);
    } else {
      aus.push(['+', b[j++]]);
    }
  }

  return aus;
}

/** Gleicher Inhalt, egal in welcher Reihenfolge die Namen stehen */
const fest = x =>
  Array.isArray(x)
    ? `[${x.map(fest).join()}]`
    : x && typeof x === 'object'
      ? `{${Object.keys(x)
          .sort()
          .map(k => `${JSON.stringify(k)}:${fest(x[k])}`)
          .join()}}`
      : JSON.stringify(x);

const pause = ms => new Promise(ok => setTimeout(ok, ms));

async function warte(pruefe, ms = 15000) {
  const ende = Date.now() + ms;

  for (;;) {
    const x = await pruefe();
    if (x) return x;
    if (Date.now() > ende) return null;
    await pause(200);
  }
}

// Während des Neuladens zeigt Home Assistant kurz einen Platzhalter
const geladen = x => (x && !x.attributes.restored ? x : null);

/** Kein einzelner Aufruf darf die Übernahme für immer anhalten */
const frist = (ruf, ms = 30000) => {
  let uhr;
  const ende = new Promise((_, nein) => {
    uhr = setTimeout(() => nein(abbruch('zeit')), ms);
  });
  return Promise.race([ruf, ende]).finally(() => clearTimeout(uhr));
};

const abbruch = code => Object.assign(new Error(code), { code });

export default ({ e, ik, K, D }) => ({
  /* ---------- Verbindung ---------- */
  plWs(nachricht) {
    return frist(this._h.callWS(nachricht));
  },

  plDienst(bereich, dienst, daten) {
    return frist(this._h.callService(bereich, dienst, daten));
  },

  plRuf(was, x = {}) {
    return this.plWs({ type: `${D}/plan/${was}`, ...x });
  },

  async plHelfer() {
    const aus = {};

    for (const art of HELFER) {
      try {
        aus[art] = await this.plWs({ type: `${art}/list` });
      } catch (x) {
        if (x?.code !== 'unknown_command') throw x;
      }
    }

    return aus;
  },

  plText(x) {
    if (FEHLER[x?.code]) return FEHLER[x.code];
    // 3 kommt vom WebSocket, TypeError von fetch
    if (x?.code === 3 || x instanceof TypeError) return 'Die Verbindung zu Home Assistant ist abgebrochen.';
    return `Home Assistant meldet: ${x?.body?.message || x?.message || 'unbekannter Fehler'}`;
  },

  plMalen() {
    if (this.s.seite === 'einrichten' && this.s.tab === 'vorlagen') this.male();
  },

  async plLaden(entfernen = false) {
    const nr = (this.plNr = (this.plNr || 0) + 1);
    this.pl = { ...this.pl, laedt: true, entfernen, ok: false };
    this.plMalen();

    try {
      const v = await this.plRuf('vorschau', { helfer: await this.plHelfer(), entfernen });
      if (nr !== this.plNr) return;
      this.pl = { ...this.pl, laedt: false, v, fehler: '' };
      // Wenige Einträge stehen gleich offen da
      if (v.schritte?.length <= 3) v.schritte.forEach(s => this.s.auf.add(`pl${s.nr}`));
    } catch (x) {
      if (nr !== this.plNr) return;
      this.pl = { ...this.pl, laedt: false, v: null, fehler: this.plText(x) };
    }

    this.plMalen();
  },

  /* ---------- Ansicht ---------- */
  plInhalt(s) {
    if (s.html) return s.html;
    const neu = s.yaml?.trimEnd();
    const alt = s.vorher?.trimEnd();
    const zeile = (klasse, text) => `<span class="${klasse}">${e(text) || ' '}</span>`;
    const block = text => `<pre class="yaml" tabindex="0">${text}</pre>`;
    const ganz = text =>
      block(
        text
          .split('\n')
          .map(z => zeile('', z))
          .join(''),
      );

    if (neu == null || alt == null || neu === alt) s.html = ganz(neu ?? alt);
    else if (alt.split('\n').length * neu.split('\n').length > 4e6) {
      s.html = `<p class="leise">Vorher</p>${ganz(alt)}<p class="leise">Nachher</p>${ganz(neu)}`;
    } else {
      const klasse = { '-': 'raus', '+': 'rein', ' ': '' };
      s.html = `<p class="leise">Minus fällt weg, Plus kommt dazu.</p>${block(
        vergleich(alt, neu)
          .map(([art, z]) => zeile(klasse[art], `${art} ${z}`))
          .join(''),
      )}`;
    }

    return s.html;
  },

  plSchrittHtml(s) {
    const an =
      s.an == null
        ? 'ob sie eingeschaltet ist, weiß Home Assistant gerade nicht'
        : s.an
          ? 'ist eingeschaltet und bleibt es'
          : 'bleibt ausgeschaltet';
    const folge = {
      entfernen: 'wird gelöscht',
      uebernehmen: `ist vom letzten Versuch schon da${s.bereich === 'automation' ? ', wird ausgeschaltet' : ''}`,
      neu: { automation: 'neu, bleibt ausgeschaltet', script: 'neu, sofort benutzbar' }[s.bereich] || 'neu',
      aendern: { automation: `wird geändert, ${an}`, script: 'wird geändert, gilt sofort' }[s.bereich] || 'wird geändert',
    }[s.aktion];
    const auf = `pl${s.nr}`;

    return `<details class="mehr" data-auf="${auf}" ${this.s.auf.has(auf) ? 'open' : ''}>
      <summary data-f="${auf}"><b>${e(s.name)}<small class="plart">${ART[s.bereich]}, ${folge}</small></b></summary>
      ${s.gruppe ? `<p class="leise">${e(s.gruppe)}</p>` : ''}
      <p class="leise">${e(s.entity_id)}${s.von && s.von !== s.entity_id ? `, heißt jetzt noch ${e(s.von)}` : ''}</p>
      ${s.aktion === 'uebernehmen' ? '<p class="leise">Beim letzten Mal brach die Übernahme hier ab. Mit der Bestätigung gehört der Eintrag zu „Mein Haus“. Hast du ihn selbst angelegt, gib ihm vorher einen anderen Namen.</p>' : ''}
      ${s.dienste.length ? `<p class="leise">Ruft auf: ${s.dienste.map(e).join(', ')}</p>` : ''}
      ${s.bereich === 'automation' && s.aktion !== 'aendern' && s.aktion !== 'entfernen' ? '<p class="leise">Damit sie sicher aus bleibt, wird sie zuerst mit „initial_state: false“ gespeichert und danach genau so, wie es hier steht.</p>' : ''}
      ${this.plInhalt(s)}
    </details>`;
  },

  plBerichtHtml(b) {
    return Object.entries(BERICHT)
      .filter(([k]) => b[k]?.length)
      .map(
        ([k, [titel, text]]) => `<details class="mehr" data-auf="plb${k}" ${this.s.auf.has(`plb${k}`) ? 'open' : ''}>
          <summary data-f="plb${k}"><b>${titel}</b><small>${b[k].length}</small></summary>
          <p class="leise">${text}</p>
          <ul class="punkte">${b[k].map(x => `<li>${e(x)}</li>`).join('')}</ul>
        </details>`,
      )
      .join('');
  },

  e_vorlagen() {
    const p = this.pl;

    if (!p) {
      this.plLaden();
      return '<p>Einen Moment …</p>';
    }

    if (p.lauf) {
      const s = p.lauf.schritt;
      return `<div class="stapel"><h2>${p.entfernen ? 'Wird entfernt' : 'Wird angelegt'}</h2>
        <progress max="${p.lauf.von}" value="${p.lauf.nr}"></progress>
        <p role="status">${p.lauf.nr + 1} von ${p.lauf.von}: ${e(s.name)}</p>
        <p class="leise">Lass diese Seite so lange offen.</p></div>`;
    }

    if (p.laedt) return '<p>Einen Moment, dein Plan wird mit deinem Haus verglichen …</p>';

    const meldung = p.meldung ? `<p class="${p.meldung.gut ? 'folge' : 'warn'}" role="status">${p.meldung.text}</p>` : '';

    const entf = K('plweg', 'Angelegtes entfernen', 't rot');

    if (p.fehler) {
      return `<div class="stapel">${meldung}<p class="warn">${e(p.fehler)}</p>
        <div class="reihe">${K('plneu', 'Noch einmal prüfen', 'z', 'data-f="pln"')}${p.entfernen ? K('plzurueck', 'Zurück', 't') : entf}</div></div>`;
    }

    const v = p.v;

    if (!v.plan) {
      return `<div class="stapel"><h2>Noch kein Plan</h2>
        <p>Auf dashausmachtmit.de planst du deine Projekte. Danach holst du den Plan in den Einstellungen dieser Erweiterung ab, mit deinem Zugangscode oder als Datei.</p>
        <p class="leise">Hier siehst du dann jede Automation im vollen Wortlaut, bevor etwas angelegt wird.</p>
        <div class="reihe">${K('geh', 'Plan holen', '', `data-id="${SEITE}"`)}</div></div>`;
    }

    const n = v.schritte.length;
    const weg = p.entfernen;
    const kopf = weg
      ? n
        ? `<h2>${n === 1 ? 'Ein Eintrag wird' : `${n} Einträge werden`} gelöscht</h2><p>Entfernt wird nur, was über „Mein Haus“ angelegt wurde und was du seitdem nicht geändert hast.</p>`
        : '<h2>Hier gibt es nichts zu entfernen</h2>'
      : n
        ? `<h2>${n === 1 ? 'Eine Änderung' : `${n} Änderungen`} aus „${e(v.plan)}“</h2><p>${p.meldung || v.angelegt ? '' : 'Noch ist nichts passiert. '}Öffne die Einträge und lies, was sie tun. Angelegt wird erst nach deiner Bestätigung.</p>`
        : ['offen', 'hand', 'geaendert'].some(k => v.bericht[k].length)
          ? `<h2>Gerade ist nichts anzulegen</h2><p>Ein Teil von „${e(v.plan)}“ fehlt noch oder bleibt, wie er ist. Unten steht, was und warum.</p>`
          : `<h2>Alles auf dem Stand deines Plans</h2><p>Aus „${e(v.plan)}“ ist nichts mehr anzulegen.</p>`;

    return `<div class="stapel">${meldung}<div>${kopf}</div>
      ${n > 1 ? `<div class="reihe">${K('plauf', v.schritte.every(s => this.s.auf.has(`pl${s.nr}`)) ? 'Alles zuklappen' : 'Alles aufklappen', 'z', 'data-f="plauf"')}</div>` : ''}
      ${n ? `<div>${v.schritte.map(s => this.plSchrittHtml(s)).join('')}</div>` : ''}
      ${n && v.kommentare.length ? `<p class="warn">In ${v.kommentare.map(e).join(' und ')} stehen Kommentare. Home Assistant entfernt sie beim Speichern, genauso wie bei seinem eigenen Editor.</p>` : ''}
      ${
        n
          ? `<label class="ck"><input type="checkbox" data-y="plok" data-f="plok" ${p.ok ? 'checked' : ''}>Ich habe die Einträge geprüft und ein aktuelles Backup.</label>
        <div class="reihe">${K('pllos', weg ? 'Jetzt entfernen' : 'Jetzt anlegen', '', `data-f="pllos" ${p.ok ? '' : 'disabled'}`)}${weg ? K('plzurueck', 'Abbrechen', 't') : ''}</div>`
          : ''
      }
      ${weg && !n ? `<div class="reihe">${K('plzurueck', 'Zurück', 'z')}</div>` : ''}
      <div>${this.plBerichtHtml(v.bericht)}</div>
      ${weg ? '' : `<div class="reihe">${K('geh', 'Plan neu abholen oder Geräte zuordnen', 't', `data-id="${SEITE}"`)}${v.angelegt ? entf : ''}</div>`}</div>`;
  },

  /* ---------- Knöpfe ---------- */
  y_plok(x) {
    this.pl.ok = x.checked;
    this.plMalen();
  },

  a_plauf() {
    const alle = this.pl.v.schritte.map(s => `pl${s.nr}`);
    const zu = alle.every(k => this.s.auf.has(k));
    alle.forEach(k => this.s.auf[zu ? 'delete' : 'add'](k));
    this.plMalen();
  },

  a_plneu() {
    this.pl.meldung = null;
    this.plLaden(this.pl.entfernen);
  },

  a_plweg() {
    this.plZu();
    this.plLaden(true);
  },

  a_plzurueck() {
    this.plZu();
    this.plLaden();
  },

  plZu() {
    this.pl.meldung = null;
    for (const k of [...this.s.auf]) if (/^pl\d+$/.test(k)) this.s.auf.delete(k);
  },

  async a_pllos() {
    const { v, entfernen, ok, lauf } = this.pl;
    if (!ok || lauf || !v?.schritte.length) return;

    let marke = '';
    let schritt = null;
    let meldung;

    this.pl.lauf = { nr: 0, von: v.schritte.length, schritt: v.schritte[0] };
    this.plMalen();

    try {
      // Der Server rechnet neu und beginnt nur mit genau den gezeigten Einträgen
      ({ lauf: marke } = await this.plRuf('beginnen', { helfer: await this.plHelfer(), entfernen, summe: v.summe }));

      for (schritt of v.schritte) {
        this.pl.lauf = { nr: schritt.nr, von: v.schritte.length, schritt };
        this.plMalen();
        await this.plSchritt(schritt, marke);
      }

      schritt = null;
      const { fertig } = await this.plRuf('beenden', { lauf: marke });
      marke = '';
      if (!fertig) throw abbruch('nicht_bestaetigt');

      const an = v.schritte.filter(s => s.bereich === 'automation' && s.aktion === 'neu').length;
      meldung = {
        gut: true,
        text: entfernen
          ? 'Fertig. Alles aus der Liste ist entfernt.'
          : `Fertig.${an ? ` ${an === 1 ? 'Die neue Automation ist' : `Die ${an} neuen Automationen sind`} ausgeschaltet. Schalte sie in Home Assistant unter „Einstellungen, Automationen“ nacheinander ein und probier jede aus.` : ''}`,
      };
    } catch (x) {
      const text = e(this.plText(x));
      meldung = {
        text: schritt
          ? `Bei „${e(schritt.name)}“ ging es nicht weiter. ${text} ${schritt.nr} von ${v.schritte.length} ${v.schritte.length === 1 ? 'Eintrag ist' : 'Einträgen sind'} fertig. Den Rest siehst du hier.`
          : text,
      };
    }

    if (marke) await this.plRuf('beenden', { lauf: marke }).catch(() => {});
    this.plZu();
    this.pl = { meldung };
    await this.plLaden(entfernen && !meldung.gut);
  },

  /* ---------- Anlegen, ändern, entfernen ---------- */
  /** Unmittelbar vor jedem Speichern: Ist noch alles so, wie es gezeigt wurde? */
  async plFrei(s, lauf, ausgeschaltet = false) {
    const helfer = HELFER.includes(s.bereich) ? await this.plWs({ type: `${s.bereich}/list` }) : [];
    await this.plRuf('freigeben', { lauf, nr: s.nr, helfer, ausgeschaltet });
  },

  async plSchritt(s, lauf) {
    await this.plFrei(s, lauf);

    const helfer = await (s.bereich === 'automation'
      ? this.plAutomation(s, lauf)
      : s.bereich === 'script'
        ? this.plSkript(s)
        : this.plHilfe(s));
    const melde = () => this.plRuf('melden', { lauf, nr: s.nr, ...(helfer ? { helfer } : {}) });
    const { umbenennen } = await melde();

    if (umbenennen) {
      // Home Assistant hat eine andere Kennung vergeben, als in den gezeigten Skripten steht
      await this.plWs({
        type: 'config/entity_registry/update',
        entity_id: umbenennen.von,
        new_entity_id: umbenennen.nach,
      });
      if (!(await warte(() => this._h.states[umbenennen.nach]))) throw abbruch('zeit');
      if ((await melde()).umbenennen) throw abbruch('nicht_bestaetigt');
    }
  },

  async plHilfe(s) {
    const kennung = { [`${s.bereich}_id`]: s.id };
    if (s.aktion === 'neu') return this.plWs({ type: `${s.bereich}/create`, ...s.daten });
    if (s.aktion === 'uebernehmen' && fest(s.vorher_daten) === fest(s.daten)) return { id: s.id, ...s.daten };
    if (s.aktion !== 'entfernen') return this.plWs({ type: `${s.bereich}/update`, ...kennung, ...s.daten });
    await this.plWs({ type: `${s.bereich}/delete`, ...kennung });
    return null;
  },

  plEditor(s, daten) {
    const pfad = `config/${s.bereich}/config/${encodeURIComponent(s.id)}`;
    return frist(daten ? this._h.callApi('POST', pfad, daten) : this._h.callApi('DELETE', pfad));
  },

  /** Wartet, bis Home Assistant genau diesen Inhalt geladen hat */
  async plGeladen(finde, s, daten) {
    const soll = fest(daten);

    const x = await warte(async () => {
      const da = geladen(finde());
      if (!da) return null;
      const antwort = await this.plWs({ type: `${s.bereich}/config`, entity_id: da.entity_id }).catch(() => null);
      return fest(antwort?.config) === soll ? geladen(finde()) : null;
    });

    if (!x) throw abbruch('zeit');
    if (x.state === 'unavailable') throw abbruch('kaputt');
    return x;
  },

  async plAutomation(s, lauf) {
    const finde = () => Object.values(this._h.states).find(x => x.entity_id.startsWith('automation.') && x.attributes.id === s.id);

    if (s.aktion === 'entfernen') {
      await this.plEditor(s);
      if (!(await warte(() => !finde()))) throw abbruch('zeit');
      return;
    }

    if (s.aktion === 'aendern') {
      await this.plEditor(s, s.daten);
      await this.plGeladen(finde, s, s.daten);
      return;
    }

    // Erst ausgeschaltet laden und diesen Zustand sichern. Er gilt danach weiter, auch nach einem Stromausfall.
    const aus = { ...s.daten, initial_state: false };
    await this.plEditor(s, aus);
    if ((await this.plGeladen(finde, s, aus)).state !== 'off') throw abbruch('nicht_aus');
    await this.plDienst('homeassistant', 'save_persistent_states', {});

    // Der Server lässt den zweiten Schritt nur zu, wenn sie wirklich aus ist und niemand sie angefasst hat
    await this.plFrei(s, lauf, true);
    await this.plEditor(s, s.daten);
    const x = await this.plGeladen(finde, s, s.daten);

    if (x.state !== 'off') {
      await this.plDienst('automation', 'turn_off', { entity_id: x.entity_id });
      if (!(await warte(() => geladen(finde())?.state === 'off'))) throw abbruch('nicht_aus');
    }
  },

  async plSkript(s) {
    const finde = () => this._h.states[s.entity_id];

    if (s.aktion === 'entfernen') {
      await this.plEditor(s);
      if (!(await warte(() => !finde()))) throw abbruch('zeit');
      return;
    }

    await this.plEditor(s, s.daten);
    await this.plGeladen(finde, s, s.daten);
  },
});
