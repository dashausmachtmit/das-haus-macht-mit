# Das Haus macht mit

Gibt deinem Home Assistant eine Oberfläche, die jeder in der Familie versteht, und bringt deinen Plan von [dashausmachtmit.de](https://dashausmachtmit.de) ins Haus.

*English summary below.*

## Was die Erweiterung macht

**Mein Haus.** Ein Eintrag in der Seitenleiste mit deinem Haus in 3D, allen Räumen und einer eigenen Ansicht für Eltern, Kinder und Wandtablet. Die Räume kommen aus deinen Bereichen. Du kannst sie sofort nutzen, auch ohne Zugangscode.

**Plan übernehmen.** Du planst auf der Webseite deine Projekte und gibst hier deinen Zugangscode ein. Die Erweiterung fragt dich nach den passenden Geräten und merkt sich den Plan. Geändert ist damit noch nichts. In „Mein Haus“ unter **Einrichten > Automationen** steht jede Automation, jedes Skript und jeder Helfer im vollen Wortlaut, bei Änderungen mit dem Unterschied zu vorher. Erst wenn du bestätigst, wird angelegt. Neue Automationen starten ausgeschaltet, und du schaltest sie selbst ein.

**Geräteliste senden.** Der Planer kann dir deine eigenen Geräte zur Auswahl anbieten. Du entscheidest vorher, welche Arten von Geräten in der Liste stehen.

**Aufräumen.** Über „Neu konfigurieren“ holst du deinen Plan neu ab oder ordnest Geräte anders zu. Unter **Einrichten > Automationen** entfernst du alles wieder, was die Erweiterung angelegt hat. Was du selbst geändert hast, bleibt stehen.

## So wird angelegt

Die Seite „Mein Haus“ legt alles mit deiner eigenen Anmeldung an, über dieselbe Schnittstelle wie die Editoren von Home Assistant. Das darf nur ein Administrator. Die Erweiterung schreibt deine automations.yaml und scripts.yaml nicht selbst. Vor jedem Schritt prüft sie, ob noch alles so ist, wie du es gesehen hast, und danach, ob genau das gespeichert wurde. Bricht es unterwegs ab, geht es beim nächsten Mal dort weiter.

Stehen Kommentare in deiner automations.yaml oder scripts.yaml, entfernt Home Assistant sie beim Speichern, genauso wie bei seinem eigenen Editor. Die Seite sagt dir das vorher.

## Deine Daten

- Plan und Geräteliste werden auf deiner Seite verschlüsselt, mit einem Schlüssel aus deinem Zugangscode. Der Server speichert nur den verschlüsselten Text.
- In der Geräteliste stehen Namen, Kennungen, Räume, Art und Modell. Zustände und Messwerte sind nie dabei. Personen und Handys sind nicht vorausgewählt.
- Nach dem Übernehmen löscht der Server die Geräteliste, spätestens nach sieben Tagen.
- Automationen und Skripte werden nur aus Vorlagen mit gültiger Unterschrift angenommen. Eine veränderte Vorlage wird abgelehnt.
- Keine KI, keine Statistik, keine Verbindung zu anderen Diensten.

## Voraussetzungen

- Home Assistant 2026.10.4 oder neuer
- nur für den Planer: ein Zugang zu dashausmachtmit.de. Im Buch *Das Haus macht mit* ist er enthalten.

## Installieren

1. In Home Assistant **Einstellungen > Marketplace** öffnen und nach **Das Haus macht mit** suchen. Bis Version 2026.10 suchst du in HACS.
2. **Das Haus macht mit** installieren und Home Assistant neu starten.
3. **Einstellungen > Geräte & Dienste > Integration hinzufügen** öffnen und **Das Haus macht mit** auswählen.

Leg vorher eine Sicherung deines Home Assistant an.

## Entfernen

Öffne „Mein Haus“, geh zu **Einrichten > Automationen** und wähl **Angelegtes entfernen**. Danach löschst du die Integration selbst. Im Marketplace kannst du die Erweiterung anschließend deinstallieren.

## Weitere Module

Ansagen, Familie, Hauszustand und „Wenn ich ausfalle“ gibt es als [eigenes, kostenpflichtiges Paket](https://dashausmachtmit.de/mein-haus/). Diese Erweiterung funktioniert ohne das Paket vollständig und enthält keine gesperrten Teile.

## Hilfe

Fehler meldest du über [Issues](https://github.com/dashausmachtmit/das-haus-macht-mit/issues). Schreib dort nie deinen Zugangscode hinein. Die Diagnosedatei dieser Erweiterung kannst du anhängen, sie enthält nur Anzahlen und keine Namen.

Dies ist ein unabhängiges Projekt. Es gehört nicht zu Home Assistant oder zur Open Home Foundation.

---

## English

Adds a sidebar view of your home for the whole family: a 3D house, all rooms, and separate views for adults, children and wall tablets. It is built from your areas and works without an account. It also imports your plan from [dashausmachtmit.de](https://dashausmachtmit.de), the companion site of the German book *Das Haus macht mit*, and shows every helper, script and automation in full before anything is created. After you confirm, the panel creates them with your own administrator session through the same API as the Home Assistant editors. The integration itself never writes to automations.yaml or scripts.yaml. New automations start switched off. It can also send a list of your devices to the planner.

Plans and device lists are encrypted end to end with a key derived from your access code. The list holds names, entity IDs, areas and models, never states or readings. Templates are only accepted with a valid signature. No AI, no analytics.

To install, open **Settings > Marketplace** (HACS up to version 2026.10), search for **Das Haus macht mit**, install it and restart Home Assistant. Then add it under **Settings > Devices & services**.

Requires Home Assistant 2026.10.4 or newer. Importing a plan needs an access code. The website and the sidebar view are in German, the setup is available in German and English. Further modules are sold as a separate package. This integration is complete without them and contains no locked parts. Independent project, not affiliated with Home Assistant or the Open Home Foundation.

The 3D view is bundled with three.js. Its readable source and the build are in [src/3d](src/3d).

## License

[MIT](LICENSE). Bundled third-party work: three.js (MIT) and the Inter typeface (SIL Open Font License 1.1), see [lizenzen](custom_components/haus_macht_mit/frontend/lizenzen).
