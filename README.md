# Das Haus macht mit

Gibt deinem Home Assistant eine Oberfläche, die jeder in der Familie versteht, und bringt deinen Plan von [dashausmachtmit.de](https://dashausmachtmit.de) ins Haus.

*English summary below.*

## Was die Erweiterung macht

**Mein Haus.** Ein Eintrag in der Seitenleiste mit deinem Haus in 3D, allen Räumen und einer eigenen Ansicht für Eltern, Kinder und Wandtablet. Die Räume kommen aus deinen Bereichen. Du kannst sie sofort nutzen, auch ohne Zugangscode.

**Plan übernehmen.** Du planst auf der Webseite deine Projekte und gibst hier deinen Zugangscode ein. Die Erweiterung fragt dich nach den passenden Geräten, zeigt dir alles, was sie anlegen will, und legt danach Helfer, Skripte und Automationen an. Neue Automationen starten ausgeschaltet. Du prüfst sie und schaltest sie selbst ein.

**Geräteliste senden.** Der Planer kann dir deine eigenen Geräte zur Auswahl anbieten. Du entscheidest vorher, welche Arten von Geräten in der Liste stehen.

**Aufräumen.** Über „Neu konfigurieren“ holst du deinen Plan neu ab, ordnest Geräte anders zu oder entfernst alles wieder, was die Erweiterung angelegt hat. Was du selbst geändert hast, bleibt stehen.

## Deine Daten

- Plan und Geräteliste werden auf deiner Seite verschlüsselt, mit einem Schlüssel aus deinem Zugangscode. Der Server speichert nur den verschlüsselten Text.
- In der Geräteliste stehen Namen, Kennungen, Räume, Art und Modell. Zustände und Messwerte sind nie dabei. Personen und Handys sind nicht vorausgewählt.
- Nach dem Übernehmen löscht der Server die Geräteliste, spätestens nach sieben Tagen.
- Angenommen werden nur Vorlagen mit gültiger Unterschrift. Ein veränderter Plan wird abgelehnt.
- Keine KI, keine Statistik, keine Verbindung zu anderen Diensten.

## Voraussetzungen

- Home Assistant 2026.10.4 oder neuer
- nur für den Planer: ein Zugang zu dashausmachtmit.de. Im Buch *Das Haus macht mit* ist er enthalten.

## Installieren

1. In Home Assistant **Einstellungen > Marketplace** öffnen. Bis Version 2026.10 heißt dieser Bereich HACS.
2. **Über Link hinzufügen** wählen und `https://github.com/dashausmachtmit/das-haus-macht-mit` eintragen. Für diesen Schritt fragt Home Assistant nach einem GitHub-Konto.
3. **Das Haus macht mit** installieren und Home Assistant neu starten.
4. **Einstellungen > Geräte & Dienste > Integration hinzufügen** öffnen und **Das Haus macht mit** auswählen.

Leg vorher eine Sicherung deines Home Assistant an.

## Entfernen

Öffne die Integration, wähl **Neu konfigurieren** und dann **Angelegtes entfernen**. Danach löschst du die Integration selbst. Im Marketplace kannst du die Erweiterung anschließend deinstallieren.

## Weitere Module

Ansagen, Familie, Hauszustand und „Wenn ich ausfalle“ gibt es als [eigenes, kostenpflichtiges Paket](https://dashausmachtmit.de/mein-haus/). Diese Erweiterung funktioniert ohne das Paket vollständig und enthält keine gesperrten Teile.

## Hilfe

Fehler meldest du über [Issues](https://github.com/dashausmachtmit/das-haus-macht-mit/issues). Schreib dort nie deinen Zugangscode hinein. Die Diagnosedatei dieser Erweiterung kannst du anhängen, sie enthält nur Anzahlen und keine Namen.

Dies ist ein unabhängiges Projekt. Es gehört nicht zu Home Assistant oder zur Open Home Foundation.

---

## English

Adds a sidebar view of your home for the whole family: a 3D house, all rooms, and separate views for adults, children and wall tablets. It is built from your areas and works without an account. It also imports your plan from [dashausmachtmit.de](https://dashausmachtmit.de), the companion site of the German book *Das Haus macht mit*, and creates the helpers, scripts and automations you confirm. New automations start switched off. It can also send a list of your devices to the planner.

Plans and device lists are encrypted end to end with a key derived from your access code. The list holds names, entity IDs, areas and models, never states or readings. Templates are only accepted with a valid signature. No AI, no analytics.

Requires Home Assistant 2026.10.4 or newer. Importing a plan needs an access code. The website and the sidebar view are in German, the setup is available in German and English. Further modules are sold as a separate package. This integration is complete without them and contains no locked parts. Independent project, not affiliated with Home Assistant or the Open Home Foundation.

## License

[MIT](LICENSE). Bundled third-party work: three.js (MIT) and the Inter typeface (SIL Open Font License 1.1), see [lizenzen](custom_components/haus_macht_mit/frontend/lizenzen).
