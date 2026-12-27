"""Create and reconcile helpers, automations and scripts."""

import asyncio
import hashlib
import inspect
import json
import logging
import re
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from homeassistant import config as ha_config
from homeassistant.components.automation.config import (
    async_validate_config_item as automation_pruefen,
)
from homeassistant.components.script.config import (
    async_validate_config_item as skript_pruefen,
)
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.http import WebSocketAdapter
from homeassistant.helpers import entity_registry as er
from homeassistant.util.file import write_utf8_file_atomic
from homeassistant.util.yaml import dump, load_yaml

from .const import DOMAIN, HELFER, TAGE, WS_TIMEOUT
from .fuellen import fuelle
from .plan import passt

_LOGGER = logging.getLogger(__name__)

DATEIEN = {
    "automation": ha_config.AUTOMATION_CONFIG_PATH,
    "script": ha_config.SCRIPT_CONFIG_PATH,
}


class Fehler(Exception):
    """An installation error suitable for translation."""


class Offen(Exception):
    """A required field has no assignment."""


@dataclass
class Bericht:
    neu: list[str] = field(default_factory=list)
    aus: list[str] = field(default_factory=list)
    aktualisiert: list[str] = field(default_factory=list)
    vorhanden: list[str] = field(default_factory=list)
    offen: list[str] = field(default_factory=list)
    hand: list[str] = field(default_factory=list)
    zeitplan: list[str] = field(default_factory=list)
    geaendert: list[str] = field(default_factory=list)
    entfernt: list[str] = field(default_factory=list)


def _hash(wert):
    daten = json.dumps(
        wert,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
        default=str,
    )
    return hashlib.sha256(daten.encode()).hexdigest()


def automation_id(nummer, instanz, dateiname):
    kurz = hashlib.sha256(dateiname.encode()).hexdigest()[:12]
    return f"hmm_{nummer}_{instanz}_{kurz}"


def feld_id(nummer, instanz, feld):
    if feld.get("gem"):
        return f"gem:{feld['k']}"
    return f"{nummer}:{instanz}:{feld['k']}"


def instanzen(plan, auswahl):
    for projekt in plan["projekte"]:
        if str(projekt["n"]) in auswahl:
            for instanz in projekt["inst"]:
                yield projekt, instanz


def _vorlage(text):
    """Parse plain YAML without custom tags, aliases or duplicate keys."""
    try:
        tiefe = 0
        anzahl = 0

        for ereignis in yaml.parse(text, Loader=yaml.SafeLoader):
            anzahl += 1

            if (
                anzahl > 20_000
                or isinstance(ereignis, yaml.events.AliasEvent)
                or getattr(ereignis, "anchor", None)
                or getattr(ereignis, "tag", None)
            ):
                raise Fehler("yaml")

            if isinstance(ereignis, yaml.events.CollectionStartEvent):
                tiefe += 1
                if tiefe > 40:
                    raise Fehler("yaml")

            if isinstance(ereignis, yaml.events.CollectionEndEvent):
                tiefe -= 1

        class Leser(yaml.SafeLoader):
            def construct_mapping(self, node, deep=False):
                ergebnis = {}

                for links, rechts in node.value:
                    name = self.construct_object(links, deep=True)

                    if not isinstance(name, str) or name in ergebnis:
                        raise Fehler("yaml")

                    ergebnis[name] = self.construct_object(rechts, deep=True)

                return ergebnis

        wert = yaml.load(text, Loader=Leser)

        if not isinstance(wert, dict) or not wert:
            raise Fehler("yaml")

        if "use_blueprint" in wert:
            raise Fehler("yaml")

        json.dumps(wert, allow_nan=False)
        return wert

    except (yaml.YAMLError, ValueError, TypeError, RecursionError) as err:
        raise Fehler("yaml") from err


def _einbindung_pruefen(ordner, bereiche):
    """Accept direct includes in the main configuration."""
    try:
        text = (ordner / "configuration.yaml").read_text(encoding="utf-8")
        wurzel = yaml.compose(text, Loader=yaml.SafeLoader)

        if not isinstance(wurzel, yaml.MappingNode):
            raise Fehler("include")

        gefunden = set()

        for links, rechts in wurzel.value:
            if not isinstance(links, yaml.ScalarNode):
                continue

            bereich = links.value.split(" ", 1)[0]

            if (
                bereich in bereiche
                and isinstance(rechts, yaml.ScalarNode)
                and rechts.tag == "!include"
                and rechts.value
                in (
                    DATEIEN[bereich],
                    "./" + DATEIEN[bereich],
                )
            ):
                gefunden.add(bereich)

        if "automation" in bereiche - gefunden:
            raise Fehler("automation_include")

        if "script" in bereiche - gefunden:
            raise Fehler("script_include")

    except (OSError, yaml.YAMLError) as err:
        raise Fehler("include") from err


def _lesen(ordner, bereiche):
    _einbindung_pruefen(ordner, bereiche)
    original = {}
    inhalt = {}

    for bereich in bereiche:
        pfad = ordner / DATEIEN[bereich]

        if not pfad.is_file() or pfad.is_symlink():
            raise Fehler("files")

        original[bereich] = pfad.read_bytes()

        # Avoid expanding includes or secrets during a rewrite.
        for ereignis in yaml.parse(original[bereich], Loader=yaml.SafeLoader):
            if getattr(ereignis, "tag", None) or isinstance(
                ereignis, yaml.events.AliasEvent
            ):
                raise Fehler("files")

        wert = load_yaml(str(pfad))

        if bereich == "automation":
            if wert is None or (wert == {} and not original[bereich].strip()):
                wert = []

            if not isinstance(wert, list) or not all(
                isinstance(eintrag, dict) for eintrag in wert
            ):
                raise Fehler("files")

            ids = [str(eintrag["id"]) for eintrag in wert if "id" in eintrag]

            if len(ids) != len(set(ids)):
                raise Fehler("files")

        else:
            if wert is None:
                wert = {}

            if not isinstance(wert, dict):
                raise Fehler("files")

        inhalt[bereich] = wert

    return original, inhalt


def _schreiben(pfad, erwartet, inhalt, sichern):
    if pfad.read_bytes() != erwartet:
        raise Fehler("concurrent")

    if sichern:
        write_utf8_file_atomic(
            str(pfad) + ".haus_macht_mit.bak",
            erwartet.decode("utf-8"),
        )

    text = dump(inhalt)
    write_utf8_file_atomic(str(pfad), text)
    return text.encode("utf-8")


def _zurueckschreiben(pfad, erwartet, original):
    if pfad.read_bytes() != erwartet:
        raise Fehler("concurrent")

    write_utf8_file_atomic(
        str(pfad),
        original.decode("utf-8"),
    )


def _aktueller(inhalt, bereich, kennung):
    if bereich == "script":
        return inhalt[bereich].get(kennung)

    return next(
        (wert for wert in inhalt[bereich] if str(wert.get("id", "")) == kennung),
        None,
    )


def _setzen(inhalt, bereich, kennung, wert):
    if bereich == "script":
        if wert is None:
            inhalt[bereich].pop(kennung, None)
        else:
            inhalt[bereich][kennung] = wert
        return

    liste = inhalt[bereich]

    for index, eintrag in enumerate(liste):
        if str(eintrag.get("id", "")) == kennung:
            if wert is None:
                liste.pop(index)
            else:
                liste[index] = wert
            return

    if wert is not None:
        liste.append(wert)


def _helfer_daten(helfer):
    daten = {"name": helfer["name"]}
    bereich = HELFER[helfer["typ"]]

    if bereich == "input_select":
        daten["options"] = helfer["ein"]

    elif bereich == "input_datetime":
        daten.update(has_date=True, has_time=True)

    elif bereich == "schedule":
        daten.update({tag: [] for tag in TAGE})

    return daten


def _helfer_hash(wert):
    return _hash({name: daten for name, daten in wert.items() if name != "id"})


class HelferAPI:
    """Isolate Home Assistant's internal WebSocket adapter."""

    def __init__(self, hass):
        self.hass = hass
        self.benutzer = None

    async def aufruf(self, bereich, aktion, daten=None):
        if self.benutzer is None:
            benutzer = await self.hass.auth.async_get_users()
            self.benutzer = next(
                (
                    person
                    for person in benutzer
                    if person.is_active
                    and person.is_admin
                    and not person.system_generated
                ),
                None,
            )

            if self.benutzer is None:
                raise Fehler("admin")

        befehl = f"{bereich}/{aktion}"
        registriert = self.hass.data.get("websocket_api", {}).get(befehl)

        if registriert is None:
            raise Fehler("helper_missing")

        handler, schema = registriert
        antwort = asyncio.get_running_loop().create_future()

        def empfangen(nachricht):
            if antwort.done():
                return

            try:
                if isinstance(nachricht, (str, bytes)):
                    nachricht = json.loads(nachricht)

                if (
                    isinstance(nachricht, dict)
                    and nachricht.get("id") == 1
                    and nachricht.get("type") == "result"
                ):
                    antwort.set_result(nachricht)

            except (TypeError, ValueError):
                antwort.set_exception(Fehler("helper"))

        verbindung = ActiveConnection(
            WebSocketAdapter(_LOGGER, {"connid": DOMAIN}),
            self.hass,
            empfangen,
            self.benutzer,
            None,
            None,
        )

        try:
            async with asyncio.timeout(WS_TIMEOUT):
                nachricht = schema(
                    {
                        **(daten or {}),
                        "id": 1,
                        "type": befehl,
                    }
                )

                ergebnis = handler(self.hass, verbindung, nachricht)

                if inspect.isawaitable(ergebnis):
                    await ergebnis

                wert = await antwort

                if wert.get("success") is not True:
                    raise Fehler("helper")

                return wert.get("result")

        except Fehler:
            raise
        except TimeoutError as err:
            raise Fehler("helper_timeout") from err
        except Exception as err:
            raise Fehler("helper") from err

    async def liste(self, bereich):
        daten = await self.aufruf(bereich, "list")

        if not isinstance(daten, list):
            raise Fehler("helper")

        return {wert["id"]: wert for wert in daten}

    async def erstellen(self, bereich, daten):
        wert = await self.aufruf(bereich, "create", daten)

        if not isinstance(wert, dict) or not wert.get("id"):
            raise Fehler("helper")

        return wert

    async def aendern(self, bereich, kennung, daten):
        return await self.aufruf(
            bereich,
            "update",
            {**daten, f"{bereich}_id": kennung},
        )

    async def loeschen(self, bereich, kennung):
        await self.aufruf(
            bereich,
            "delete",
            {f"{bereich}_id": kennung},
        )


def _ersetzen(text, zuordnung):
    if not zuordnung:
        return text

    muster = re.compile(
        r"(?<![a-zA-Z0-9_.])("
        + "|".join(re.escape(name) for name in sorted(zuordnung, reverse=True))
        + r")(?![a-zA-Z0-9_])"
    )

    return muster.sub(lambda treffer: zuordnung[treffer.group()], text)


def _fuellen(projekt, instanz, skript, werte, zuordnung):
    felder = deepcopy(instanz["felder"])
    nach_name = {feld["k"]: feld for feld in felder}

    for feld in felder:
        # A value the customer still has to look up, such as an entry id.
        if (
            feld.get("pruef")
            and not passt(feld, feld["wert"])
            and any(regel[0] in skript["t"] for regel in feld.get("r", []))
        ):
            raise Offen()

        if feld["t"] not in ("id", "liste") or feld.get("helfer"):
            continue

        kennung = feld_id(projekt["n"], instanz["id"], feld)
        feld["wert"] = werte.get(kennung, feld["wert"])
        feld["bewusstLeer"] = (
            feld["t"] == "liste" and feld.get("min", 1) == 0 and not feld["wert"]
        )

        # Only devices this script really uses can keep it from being created.
        if (
            not feld["wert"]
            and not feld["bewusstLeer"]
            and any(
                re.search(
                    r"(?<![a-z0-9_.])" + re.escape(original) + r"(?![a-z0-9_])",
                    skript["t"],
                )
                for original in feld["o"]
            )
        ):
            raise Offen()

    def hole_wert(feld):
        if isinstance(feld, str):
            feld = nach_name[feld]

        wert = feld["wert"]

        if isinstance(wert, list):
            return [zuordnung.get(eintrag, eintrag) for eintrag in wert]

        if isinstance(wert, str):
            return zuordnung.get(wert, wert)

        return wert

    text = fuelle(skript["t"], felder, hole_wert)
    text = _ersetzen(text, zuordnung)
    wert = _vorlage(text)

    if skript["art"] == "Automation":
        wert["id"] = automation_id(projekt["n"], instanz["id"], skript["f"])
        wert.pop("initial_state", None)

    return wert


def _rest_text(ordner, inhalt):
    """Return what remains in the automation and script files."""
    teile = []

    for bereich, datei in DATEIEN.items():
        if bereich in inhalt:
            teile.append(json.dumps(inhalt[bereich], default=str))
        elif (ordner / datei).is_file():
            teile.append((ordner / datei).read_text(encoding="utf-8"))

    return "\n".join(teile)


class Lauf:
    """Apply one installation under a shared lock."""

    def __init__(self, hass, bestand):
        self.hass = hass
        self.bestand = deepcopy(bestand)
        self.api = HelferAPI(hass)
        self.bericht = Bericht()
        self.ordner = Path(hass.config.config_dir)
        self.register = er.async_get(hass)
        self.original = {}
        self.geschrieben = {}
        self.inhalt = {}
        self.neue_helfer = []
        self.alte_helfer = []
        self.geloeschte_helfer = []
        self.neue_automationen = []
        self.aenderungen = set()
        self.zuordnung = {}
        self.listen = {}
        self.entfernte_ids = []
        self.neue_skripte = []

    async def _liste(self, bereich):
        if bereich not in self.listen:
            self.listen[bereich] = await self.api.liste(bereich)
        return self.listen[bereich]

    def _entitaet(self, bereich, kennung):
        return (
            self.register.async_get_entity_id(bereich, bereich, kennung)
            or f"{bereich}.{kennung}"
        )

    def _existiert(self, kennung):
        return (
            self.hass.states.get(kennung) is not None
            or self.register.async_get(kennung) is not None
        )

    async def _helfer(self, helfer, vorschau):
        geplant = helfer["id"]
        typ = helfer["typ"]
        name = helfer["name"]

        if typ not in HELFER:
            info = helfer.get("info", "")
            self.bericht.hand.append(f"{name} ({geplant}) {info}".strip())
            return

        bereich = HELFER[typ]
        referenz = f"helper:{geplant}"
        alt = self.bestand.get(referenz)
        daten = _helfer_daten(helfer)

        if alt:
            liste = await self._liste(bereich)
            aktuell = liste.get(alt["id"])

            if aktuell is None:
                self.bericht.geaendert.append(geplant)
                self.zuordnung[geplant] = None
                return

            echt = self._entitaet(bereich, alt["id"])
            self.zuordnung[geplant] = echt

            if _helfer_hash(aktuell) != alt["hash"] or echt != alt["entity_id"]:
                self.bericht.geaendert.append(echt)
                return

            if alt["plan_hash"] == _hash(daten):
                self.bericht.vorhanden.append(echt)
                return

            self.bericht.aktualisiert.append(echt)

            if not vorschau:
                self.alte_helfer.append((bereich, deepcopy(aktuell)))
                await self.api.aendern(bereich, alt["id"], daten)
                aktuell = (await self.api.liste(bereich))[alt["id"]]
                liste[alt["id"]] = aktuell

                alt.update(
                    hash=_helfer_hash(aktuell),
                    plan_hash=_hash(daten),
                )

            return

        if self._existiert(geplant):
            self.zuordnung[geplant] = geplant
            self.bericht.vorhanden.append(geplant)
            return

        if vorschau:
            self.zuordnung[geplant] = geplant
            self.bericht.neu.append(geplant)
        else:
            erstellt = await self.api.erstellen(bereich, daten)
            kennung = erstellt["id"]
            self.neue_helfer.append((bereich, kennung))
            echt = self._entitaet(bereich, kennung)

            self.zuordnung[geplant] = echt
            self.bericht.neu.append(echt)

            aktuell = (await self.api.liste(bereich))[kennung]

            if bereich in self.listen:
                self.listen[bereich][kennung] = aktuell

            self.bestand[referenz] = {
                "bereich": bereich,
                "id": kennung,
                "entity_id": echt,
                "hash": _helfer_hash(aktuell),
                "plan_hash": _hash(daten),
            }

        if bereich == "schedule":
            self.bericht.zeitplan.append(self.zuordnung[geplant])

    async def _dateien_lesen(self, bereiche):
        if bereiche:
            self.original, self.inhalt = await self.hass.async_add_executor_job(
                _lesen, self.ordner, bereiche
            )

    async def _datei_schreiben(self, bereich):
        pfad = self.ordner / DATEIEN[bereich]
        erwartet = self.geschrieben.get(bereich, self.original[bereich])

        self.geschrieben[bereich] = await self.hass.async_add_executor_job(
            _schreiben,
            pfad,
            erwartet,
            self.inhalt[bereich],
            bereich not in self.geschrieben,
        )

    async def _reload(self, bereich, kennung=None):
        await self.hass.services.async_call(
            bereich,
            "reload",
            {"id": kennung} if kennung is not None else {},
            blocking=True,
        )

    async def _pruefen(self, bereich, kennung, wert):
        pruefer = automation_pruefen if bereich == "automation" else skript_pruefen

        try:
            ergebnis = await pruefer(self.hass, kennung, deepcopy(wert))

            if ergebnis is None:
                raise Fehler("validation")

        except Exception as err:
            raise Fehler("validation") from err

    def _aus_pruefen(self, kennung):
        entitaet = self.register.async_get_entity_id(
            "automation", "automation", kennung
        )

        if entitaet is None:
            raise Fehler("not_off")

        zustand = self.hass.states.get(entitaet)

        if zustand is None or zustand.state != "off":
            raise Fehler("not_off")

    async def _skript(self, projekt, instanz, skript, werte, vorschau):
        name = skript["name"]

        if skript["art"] == "ESPHome":
            self.bericht.hand.append(f"ESPHome: {name}")
            return

        bereich = "automation" if skript["art"] == "Automation" else "script"

        kennung = (
            automation_id(projekt["n"], instanz["id"], skript["f"])
            if bereich == "automation"
            else skript["f"]
        )

        referenz = f"{bereich}:{kennung}"
        alt = self.bestand.get(referenz)
        aktuell = _aktueller(self.inhalt, bereich, kennung)

        if alt and (aktuell is None or _hash(aktuell) != alt["hash"]):
            self.bericht.geaendert.append(name)
            return

        if not alt and (
            aktuell is not None
            or self.register.async_get_entity_id(bereich, bereich, kennung)
            or (bereich == "script" and self._existiert(f"script.{kennung}"))
        ):
            self.bericht.geaendert.append(name)
            return

        zuordnung = {
            geplant: echt
            for geplant, echt in self.zuordnung.items()
            if echt is not None
        }

        try:
            wert = await self.hass.async_add_executor_job(
                _fuellen,
                projekt,
                instanz,
                skript,
                werte,
                zuordnung,
            )

            text = json.dumps(wert, ensure_ascii=False)

            if any(
                echt is None and geplant in text
                for geplant, echt in self.zuordnung.items()
            ):
                raise Offen()

        except Offen:
            self.bericht.offen.append(name)
            return

        if alt and _hash(wert) == alt["hash"]:
            self.bericht.vorhanden.append(name)
            return

        await self._pruefen(bereich, kennung, wert)

        if alt:
            self.bericht.aktualisiert.append(name)
        elif bereich == "automation":
            self.bericht.aus.append(name)
        else:
            self.bericht.neu.append(name)

        if vorschau:
            return

        self.bestand[referenz] = {
            "bereich": bereich,
            "id": kennung,
            "hash": _hash(wert),
            "name": name,
        }

        if not alt and bereich == "automation":
            self.neue_automationen.append(kennung)
            wert = {**wert, "initial_state": False}
            await self._pruefen(bereich, kennung, wert)

        if not alt and bereich == "script":
            self.neue_skripte.append(kennung)

        _setzen(self.inhalt, bereich, kennung, wert)
        self.aenderungen.add((bereich, kennung))

    async def _speichern(self):
        if any(b == "script" for b, _ in self.aenderungen):
            await self._datei_schreiben("script")
            await self._reload("script")

        automationen = sorted(
            kennung for bereich, kennung in self.aenderungen if bereich == "automation"
        )

        if not automationen:
            return

        await self._datei_schreiben("automation")

        for kennung in automationen:
            await self._reload("automation", kennung)

            if kennung in self.neue_automationen:
                self._aus_pruefen(kennung)

        if self.neue_automationen:
            for kennung in self.neue_automationen:
                wert = _aktueller(self.inhalt, "automation", kennung)
                wert.pop("initial_state", None)

            await self._datei_schreiben("automation")

            for kennung in self.neue_automationen:
                await self._reload("automation", kennung)
                self._aus_pruefen(kennung)

    async def installieren(self, plan, auswahl, werte, vorschau):
        gruppen = list(instanzen(plan, auswahl))

        bereiche = {
            "automation" if skript["art"] == "Automation" else "script"
            for _, instanz in gruppen
            for skript in instanz["skripte"]
            if skript["art"] != "ESPHome"
        }

        await self._dateien_lesen(bereiche)

        bearbeitet = set()

        for _, instanz in gruppen:
            for helfer in instanz["helfer"]:
                if helfer["id"] not in bearbeitet:
                    bearbeitet.add(helfer["id"])
                    await self._helfer(helfer, vorschau)

        for projekt, instanz in gruppen:
            for skript in instanz["skripte"]:
                await self._skript(projekt, instanz, skript, werte, vorschau)

        if not vorschau:
            await self._speichern()

    async def entfernen(self, vorschau):
        bereiche = {
            wert["bereich"]
            for wert in self.bestand.values()
            if wert["bereich"] in DATEIEN
        }

        await self._dateien_lesen(bereiche)
        helfer = []
        rest = None

        # Files first, so that helpers still used by a kept automation remain.
        for referenz, alt in sorted(
            self.bestand.items(),
            key=lambda paar: paar[1]["bereich"] not in DATEIEN,
        ):
            bereich = alt["bereich"]
            kennung = alt["id"]
            name = alt.get("name", alt.get("entity_id", kennung))

            if bereich in DATEIEN:
                aktuell = _aktueller(self.inhalt, bereich, kennung)

                if aktuell is None or _hash(aktuell) != alt["hash"]:
                    self.bericht.geaendert.append(name)
                    continue

                _setzen(self.inhalt, bereich, kennung, None)
                self.aenderungen.add((bereich, kennung))
                self.entfernte_ids.append((bereich, kennung))

            else:
                aktuell = (await self._liste(bereich)).get(kennung)

                if (
                    aktuell is None
                    or _helfer_hash(aktuell) != alt["hash"]
                    or self._entitaet(bereich, kennung) != alt["entity_id"]
                ):
                    self.bericht.geaendert.append(name)
                    continue

                if rest is None:
                    rest = await self.hass.async_add_executor_job(
                        _rest_text, self.ordner, self.inhalt
                    )

                if re.search(
                    r"(?<![a-z0-9_.])" + re.escape(alt["entity_id"]) + r"(?![a-z0-9_])",
                    rest,
                ):
                    self.bericht.geaendert.append(name)
                    continue

                helfer.append((bereich, kennung, aktuell))

            self.bericht.entfernt.append(name)
            del self.bestand[referenz]

        if vorschau:
            return

        await self._speichern()

        for bereich, kennung, aktuell in helfer:
            await self.api.loeschen(bereich, kennung)
            self.geloeschte_helfer.append((bereich, aktuell))

        for bereich, kennung in self.entfernte_ids:
            entitaet = self.register.async_get_entity_id(bereich, bereich, kennung)

            if entitaet:
                self.register.async_remove(entitaet)

    async def rollback(self):
        fehler = False

        for bereich, aktuell in reversed(self.geloeschte_helfer):
            try:
                daten = {name: wert for name, wert in aktuell.items() if name != "id"}
                neu = await self.api.erstellen(bereich, daten)

                if neu["id"] != aktuell["id"]:
                    fehler = True

            except Exception:
                fehler = True

        for bereich, aktuell in reversed(self.alte_helfer):
            try:
                await self.api.aendern(
                    bereich,
                    aktuell["id"],
                    {name: wert for name, wert in aktuell.items() if name != "id"},
                )
            except Exception:
                fehler = True

        for bereich, erwartet in self.geschrieben.items():
            try:
                await self.hass.async_add_executor_job(
                    _zurueckschreiben,
                    self.ordner / DATEIEN[bereich],
                    erwartet,
                    self.original[bereich],
                )
            except Exception:
                fehler = True

        for bereich in self.geschrieben:
            try:
                await self._reload(bereich)
            except Exception:
                fehler = True

        for bereich, kennungen in (
            ("automation", self.neue_automationen),
            ("script", self.neue_skripte),
        ):
            for kennung in kennungen:
                try:
                    entitaet = self.register.async_get_entity_id(
                        bereich, bereich, kennung
                    )

                    if entitaet:
                        self.register.async_remove(entitaet)

                except Exception:
                    fehler = True

        for bereich, kennung in reversed(self.neue_helfer):
            try:
                await self.api.loeschen(bereich, kennung)
            except Exception:
                fehler = True

        if fehler:
            raise Fehler("rollback")


async def ausfuehren(
    hass,
    daten,
    *,
    vorschau=False,
    entfernen=False,
):
    sperre = hass.data.setdefault(DOMAIN, {}).setdefault("lock", asyncio.Lock())

    async with sperre:
        lauf = Lauf(hass, daten.get("bestand", {}))

        try:
            if entfernen:
                await lauf.entfernen(vorschau)
            else:
                await lauf.installieren(
                    daten["plan"],
                    daten["auswahl"],
                    daten["werte"],
                    vorschau,
                )

            return lauf.bestand, lauf.bericht

        except (Exception, asyncio.CancelledError) as err:
            if not vorschau:
                await asyncio.shield(lauf.rollback())

            if isinstance(err, (Fehler, asyncio.CancelledError)):
                raise

            raise Fehler("install") from err
