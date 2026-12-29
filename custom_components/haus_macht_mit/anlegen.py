"""Work out which helpers, automations and scripts a plan needs.

Nothing in here changes Home Assistant. The result is a list of steps which
the panel shows in full. After the confirmation the panel carries them out
with the connection of the signed in administrator, through the same API as
the editors of Home Assistant. See vorhaben.py for the bookkeeping.
"""

import hashlib
import json
import re
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from homeassistant import config as ha_config
from homeassistant.components.automation import automations_with_entity
from homeassistant.components.automation.config import (
    async_validate_config_item as automation_pruefen,
)
from homeassistant.components.script import scripts_with_entity
from homeassistant.components.script.config import (
    async_validate_config_item as skript_pruefen,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.util.yaml import dump, load_yaml

from .const import HELFER, TAGE
from .fuellen import fuelle
from .plan import passt

DATEIEN = {
    "automation": ha_config.AUTOMATION_CONFIG_PATH,
    "script": ha_config.SCRIPT_CONFIG_PATH,
}

REIHENFOLGE = (
    "id",
    "alias",
    "description",
    "triggers",
    "conditions",
    "actions",
    "sequence",
)


class Fehler(Exception):
    """An installation error suitable for translation."""


class Offen(Exception):
    """A required field has no assignment."""


@dataclass
class Bericht:
    """What stays as it is or is left to the person."""

    vorhanden: list[str] = field(default_factory=list)
    offen: list[str] = field(default_factory=list)
    hand: list[str] = field(default_factory=list)
    zeitplan: list[str] = field(default_factory=list)
    geaendert: list[str] = field(default_factory=list)
    gebraucht: list[str] = field(default_factory=list)


@dataclass
class Schritt:
    """One change, small enough to be shown and carried out on its own."""

    referenz: str
    aktion: str
    bereich: str
    id: str | None
    entity_id: str
    name: str
    gruppe: str = ""
    daten: dict[str, Any] | None = None
    vorher: dict[str, Any] | None = None
    an: bool | None = None
    von: str | None = None

    def als_dict(self, nummer):
        """Describe the step for the panel, with its content as YAML."""
        return {
            "nr": nummer,
            "aktion": self.aktion,
            "bereich": self.bereich,
            "id": self.id,
            "entity_id": self.entity_id,
            "name": self.name,
            "gruppe": self.gruppe,
            "daten": self.daten,
            "yaml": _yaml(self.daten),
            "vorher": _yaml(self.vorher),
            "vorher_daten": self.vorher,
            "an": self.an,
            "von": self.von,
            "dienste": sorted(_dienste(self.daten)),
        }


def _yaml(wert):
    """Write the content as YAML, in the order of the automation editor."""
    if wert is None:
        return None

    oben = [name for name in REIHENFOLGE if name in wert]
    return dump({name: wert[name] for name in dict.fromkeys((*oben, *wert))})


def _dienste(wert):
    """Collect every action which is called anywhere in the content."""
    if isinstance(wert, dict):
        gefunden = {
            wert[name]
            for name in ("action", "service")
            if isinstance(wert.get(name), str)
        }
        return gefunden.union(*(_dienste(teil) for teil in wert.values()))

    if isinstance(wert, list):
        return set().union(*(_dienste(teil) for teil in wert))

    return set()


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


def _kommentare(text):
    """Collect every comment, so that a new one is noticed."""
    ende = 0
    gefunden = []

    for zeichen in yaml.scan(text, Loader=yaml.SafeLoader):
        gefunden.append(text[ende : zeichen.start_mark.index])
        ende = max(ende, zeichen.end_mark.index)

        # A comment behind | or > belongs to the token itself.
        if getattr(zeichen, "style", None) in ("|", ">"):
            gefunden.append(text[zeichen.start_mark.index : ende].partition("\n")[0])

    return [teil.strip() for teil in gefunden if "#" in teil]


def lesen(ordner, bereiche):
    """Read the files of the editors, never write them."""
    _einbindung_pruefen(ordner, bereiche)
    original = {}
    inhalt = {}

    for bereich in bereiche:
        pfad = ordner / DATEIEN[bereich]

        if not pfad.is_file() or pfad.is_symlink():
            raise Fehler("files")

        original[bereich] = pfad.read_bytes()

        # The editor of Home Assistant would lose includes, secrets and
        # aliases when it saves the file.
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

    return inhalt, {
        DATEIEN[bereich]: gefunden
        for bereich in sorted(bereiche)
        if (gefunden := _kommentare(original[bereich].decode("utf-8")))
    }


def aktueller(inhalt, bereich, kennung):
    if bereich == "script":
        return inhalt[bereich].get(kennung)

    return next(
        (wert for wert in inhalt[bereich] if str(wert.get("id", "")) == kennung),
        None,
    )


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


def _ohne_id(wert):
    return {name: daten for name, daten in wert.items() if name != "id"}


def helfer_hash(wert):
    return _hash(_ohne_id(wert))


def entitaet(register, bereich, kennung):
    """Return the entity ID, also when the person has changed it."""
    return (
        register.async_get_entity_id(bereich, bereich, kennung)
        or f"{bereich}.{kennung}"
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


def _ist_angefangen(aktuell, anfang):
    """Compare with what was about to be saved, also in its switched off form."""
    if aktuell is None or aktuell.get("initial_state", False) is not False:
        return False

    # A second attempt may have stopped before it replaced the first one.
    return _ohne_start(aktuell) in (
        anfang["daten"],
        _ohne_start(anfang["ganz"] or {}),
    )


def _ohne_start(wert):
    return {name: teil for name, teil in wert.items() if name != "initial_state"}


def braucht(text, kennung):
    return re.search(r"(?<![a-z0-9_])" + re.escape(kennung) + r"(?![a-z0-9_])", text)


class Planung:
    """Compare a plan with what exists and list the steps in between."""

    def __init__(self, hass, bestand, helfer, begonnen=None):
        self.hass = hass
        self.bestand = deepcopy(bestand)
        self.helfer = {
            bereich: {eintrag["id"]: eintrag for eintrag in liste}
            for bereich, liste in helfer.items()
        }
        # Saving had started, but the browser never reported it as done.
        # {reference: {"aktion", "daten", "vorher": helpers there before}}
        self.begonnen = begonnen or {}
        self.bericht = Bericht()
        self.schritte = []
        self.kommentare = {}
        self.ordner = Path(hass.config.config_dir)
        self.register = er.async_get(hass)
        self.inhalt = {}
        self.zuordnung = {}
        self.ziele = set()

    @property
    def summe(self):
        return _hash([[vars(s) for s in self.schritte], self.kommentare])

    def _liste(self, bereich):
        if bereich not in self.helfer:
            raise Fehler("helper_missing")
        return self.helfer[bereich]

    def _entitaet(self, bereich, kennung):
        return entitaet(self.register, bereich, kennung)

    def _unterbrochen(self, referenz, aktion):
        """Return a step of this kind which was never reported as done."""
        anfang = self.begonnen.get(referenz)
        return anfang if anfang and anfang["aktion"] == aktion else None

    def _alt(self, referenz, aktuell):
        """Return what is remembered, unless its removal was interrupted."""
        if aktuell is None and self._unterbrochen(referenz, "entfernen"):
            return None
        return self.bestand.get(referenz)

    def _schon_geaendert(self, referenz, aktuell):
        """The change was saved, only the report is missing."""
        anfang = self._unterbrochen(referenz, "aendern")

        if not anfang or aktuell is None:
            return False

        # The state before counts too, if a second attempt stopped early.
        if not referenz.startswith("helper:"):
            return aktuell in (anfang["daten"], anfang["ganz"])

        # The editor keeps what the plan does not mention, such as an icon.
        # Anything else was changed by the person afterwards.
        return _ohne_id(aktuell) in (
            anfang["daten"],
            anfang["ganz"],
            {**anfang["ganz"], **anfang["daten"]},
        )

    def _existiert(self, kennung):
        return (
            self.hass.states.get(kennung) is not None
            or self.register.async_get(kennung) is not None
        )

    def _helfer(self, helfer, gruppe):
        geplant = helfer["id"]
        typ = helfer["typ"]
        name = helfer["name"]

        if typ not in HELFER:
            info = helfer.get("info", "")
            self.bericht.hand.append(f"{name} ({geplant}) {info}".strip())
            return

        bereich = HELFER[typ]
        referenz = f"helper:{geplant}"
        daten = _helfer_daten(helfer)
        liste = self._liste(bereich)

        alt = self.bestand.get(referenz)
        aktuell = liste.get(alt["id"]) if alt else None

        if alt := self._alt(referenz, aktuell):
            if aktuell is None:
                self.bericht.geaendert.append(geplant)
                self.zuordnung[geplant] = None
                return

            echt = self._entitaet(bereich, alt["id"])
            self.zuordnung[geplant] = echt

            schon = self._schon_geaendert(referenz, aktuell)

            if (helfer_hash(aktuell) != alt["hash"] and not schon) or echt not in (
                alt["entity_id"],
                geplant,
            ):
                self.bericht.geaendert.append(echt)
                return

            if alt["plan_hash"] == _hash(daten) and not schon:
                self.bericht.vorhanden.append(echt)
                return

            self.schritte.append(
                Schritt(
                    referenz,
                    "aendern",
                    bereich,
                    alt["id"],
                    echt,
                    name,
                    gruppe,
                    daten,
                    _ohne_id(aktuell),
                )
            )
            return

        self.zuordnung[geplant] = geplant
        anfang = self._unterbrochen(referenz, "neu")

        if anfang:
            gleiche = [
                kennung
                for kennung, wert in liste.items()
                if kennung not in anfang["vorher"]
                and _ohne_id(wert) in (anfang["daten"], anfang["ganz"])
            ]

            # With two of them nobody knows which one was left behind.
            if len(gleiche) == 1:
                [kennung] = gleiche
                self.schritte.append(
                    Schritt(
                        referenz,
                        "uebernehmen",
                        bereich,
                        kennung,
                        geplant,
                        name,
                        gruppe,
                        daten,
                        _ohne_id(liste[kennung]),
                        von=self._entitaet(bereich, kennung),
                    )
                )
                return

        if self._existiert(geplant):
            self.bericht.vorhanden.append(geplant)
            return

        self.schritte.append(
            Schritt(referenz, "neu", bereich, None, geplant, name, gruppe, daten)
        )

        if bereich == "schedule":
            self.bericht.zeitplan.append(name)

    async def lesen(self, bereiche):
        if bereiche:
            self.inhalt, self.kommentare = await self.hass.async_add_executor_job(
                lesen, self.ordner, bereiche
            )

    async def _pruefen(self, bereich, kennung, wert):
        pruefer = automation_pruefen if bereich == "automation" else skript_pruefen

        try:
            ergebnis = await pruefer(self.hass, kennung, deepcopy(wert))
        except Exception as err:
            raise Fehler("validation") from err

        if ergebnis is None:
            raise Fehler("validation")

    async def _skript(self, projekt, instanz, skript, werte, gruppe):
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

        if referenz in self.ziele:
            raise Fehler("doppelt")

        self.ziele.add(referenz)
        aktuell = aktueller(self.inhalt, bereich, kennung)
        alt = self._alt(referenz, aktuell)
        schon = self._schon_geaendert(referenz, aktuell)
        anfang = self._unterbrochen(referenz, "neu") if alt is None else None
        angefangen = anfang is not None and _ist_angefangen(aktuell, anfang)

        if alt and (aktuell is None or (_hash(aktuell) != alt["hash"] and not schon)):
            self.bericht.geaendert.append(name)
            return

        if (
            not alt
            and not angefangen
            and (
                aktuell is not None
                or self.register.async_get_entity_id(bereich, bereich, kennung)
                or (bereich == "script" and self._existiert(f"script.{kennung}"))
            )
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

        if aktuell == wert and not angefangen and not schon:
            self.bericht.vorhanden.append(name)
            return

        await self._pruefen(bereich, kennung, wert)

        echt = self._entitaet(bereich, kennung)
        zustand = self.hass.states.get(echt)

        self.schritte.append(
            Schritt(
                referenz,
                "uebernehmen"
                if angefangen
                else "neu"
                if aktuell is None
                else "aendern",
                bereich,
                kennung,
                echt,
                name,
                gruppe,
                wert,
                aktuell,
                {"on": True, "off": False}.get(zustand.state)
                if bereich == "automation" and aktuell is not None and zustand
                else None,
            )
        )

    async def installieren(self, plan, auswahl, werte):
        gruppen = [
            (
                projekt,
                instanz,
                ", ".join(filter(None, (projekt["titel"], instanz["name"]))),
            )
            for projekt, instanz in instanzen(plan, auswahl)
        ]

        await self.lesen(
            {
                "automation" if skript["art"] == "Automation" else "script"
                for _, instanz, _ in gruppen
                for skript in instanz["skripte"]
                if skript["art"] != "ESPHome"
            }
        )

        bearbeitet = set()

        for _, instanz, gruppe in gruppen:
            for helfer in instanz["helfer"]:
                if helfer["id"] not in bearbeitet:
                    bearbeitet.add(helfer["id"])
                    self._helfer(helfer, gruppe)

        for projekt, instanz, gruppe in gruppen:
            for skript in instanz["skripte"]:
                await self._skript(projekt, instanz, skript, werte, gruppe)

        # Helpers before the scripts using them, scripts before automations.
        self.schritte.sort(
            key=lambda schritt: {"script": 1, "automation": 2}.get(schritt.bereich, 0)
        )

    async def entfernen(self):
        """List what can go. Changed things stay, and so does what they need."""
        await self.lesen(
            {
                wert["bereich"]
                for wert in self.bestand.values()
                if wert["bereich"] in DATEIEN
            }
        )

        weg = {}

        for referenz, alt in sorted(
            self.bestand.items(),
            key=lambda paar: {"automation": 0, "script": 1}.get(paar[1]["bereich"], 2),
        ):
            bereich = alt["bereich"]
            kennung = alt["id"]
            name = alt.get("name", alt.get("entity_id", kennung))
            echt = self._entitaet(bereich, kennung)
            vorher = None

            if bereich in DATEIEN:
                aktuell = aktueller(self.inhalt, bereich, kennung)

                if aktuell is not None and (
                    _hash(aktuell) == alt["hash"]
                    or self._schon_geaendert(referenz, aktuell)
                ):
                    vorher = aktuell

            else:
                aktuell = self._liste(bereich).get(kennung)

                if (
                    aktuell is not None
                    and (
                        helfer_hash(aktuell) == alt["hash"]
                        or self._schon_geaendert(referenz, aktuell)
                    )
                    and echt in (alt["entity_id"], referenz.removeprefix("helper:"))
                ):
                    name = aktuell.get("name", name)
                    vorher = _ohne_id(aktuell)

            if self._alt(referenz, aktuell) is None:
                continue

            if vorher is None:
                self.bericht.geaendert.append(name)
                continue

            weg[referenz] = Schritt(
                referenz, "entfernen", bereich, kennung, echt, name, vorher=vorher
            )

        # Keeping one thing may mean keeping what it uses, so look again.
        while noetig := await self.noch_gebraucht(weg):
            for referenz in noetig:
                self.bericht.gebraucht.append(weg.pop(referenz).name)

        self.schritte = list(weg.values())

    async def noch_gebraucht(self, weg):
        """Find what is used by something that stays."""
        rest = deepcopy(self.inhalt)

        for schritt in weg.values():
            if schritt.bereich == "script":
                del rest["script"][schritt.id]
            elif schritt.bereich == "automation":
                rest["automation"].remove(schritt.vorher)

        text = await self.hass.async_add_executor_job(_rest_text, self.ordner, rest)
        gehen = {schritt.entity_id for schritt in weg.values()}

        return [
            referenz
            for referenz, schritt in weg.items()
            if braucht(text, schritt.entity_id)
            # Automations and scripts from other files, as Home Assistant sees them
            or {
                *automations_with_entity(self.hass, schritt.entity_id),
                *scripts_with_entity(self.hass, schritt.entity_id),
            }
            - gehen
        ]


def _rest_text(ordner, inhalt):
    """Return what remains in the automation and script files."""
    teile = []

    for bereich, datei in DATEIEN.items():
        if bereich in inhalt:
            teile.append(json.dumps(inhalt[bereich], default=str))
        elif (ordner / datei).is_file():
            teile.append((ordner / datei).read_text(encoding="utf-8"))

    return "\n".join(teile)
