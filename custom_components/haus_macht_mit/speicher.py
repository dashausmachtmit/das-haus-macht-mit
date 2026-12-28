"""Versioned, validated storage for household settings."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN

STORE_VERSION = 1
FORMAT_VERSION = 2

SCHREIBVERZOEGERUNG = 2.0

MAX_BYTES = 256 * 1024
MAX_RAEUME = 200
MAX_STOCKWERKE = 30
MAX_PERSONEN = 200
MAX_RASTER = 400
MAX_NAME = 80

RASTER_CM = 50

ROLLEN = frozenset({
    "verwaltung",
    "erwachsen",
    "kind",
    "tablet",
})

FUNKTIONEN = frozenset({
    "licht",
    "rollladen",
    "heizung",
    "temperatur",
    "feuchte",
    "fenster",
    "tuer",
    "medien",
    "schloss",
    "waschmaschine",
    "grundriss",
})

# Room types decide furniture, floor covering and doors in the 3D view.
TYPEN = {
    "wasch": r"wasch|hauswirtschaft|laundry|trocken",
    "kueche": r"k(ü|ue)che|kitchen|koch",
    "bad": r"bad|wc|toilette|dusch|sauna|bath",
    "kind": r"kind|spielzimmer|nursery",
    "schlafen": r"schlaf|bedroom|g(ä|ae)ste(zimmer|bett)?$",
    "buero": r"b(ü|ue)ro|arbeits|office|studio|hobby",
    "technik": r"technik|heizung|server|hausanschluss|werkstatt|utility",
    "treppe": r"treppe|stairs|galerie",
    "keller": r"keller|vorrat|abstell|speicher|dachboden|lager|basement",
    "draussen": (
        r"garten|terrasse|balkon|hof|garage|carport|pool|einfahrt"
        r"|au(ß|ss)en|garden|outdoor"
    ),
    "wohnen": r"wohn|esszimmer|essen|living|kamin|stube",
    "flur": r"flur|diele|eingang|garderobe|hall|windfang",
}
TYPNAMEN = frozenset({*TYPEN, "sonst"})

# Key for rooms without a floor in Home Assistant.
OHNE_STOCKWERK = "_haus"

KENNUNG = re.compile(r"[a-zA-Z0-9_-]{1,128}")
BENUTZER_ID = re.compile(r"[a-fA-F0-9]{32}")


class SpeicherFehler(ValueError):
    """Invalid or unreadable household settings."""


def standarddaten() -> dict[str, Any]:
    """Return a fresh default configuration."""

    return {
        "version": FORMAT_VERSION,
        "revision": 0,
        "raeume": [],
        "grundrisse": {},
        "funktionen": sorted(FUNKTIONEN),
        "personen": {},
    }


def typ_erraten(name: str) -> str:
    """Guess the room type from its name. The user can change it."""

    for typ, muster in TYPEN.items():
        if re.search(muster, name.casefold()):
            return typ

    return "sonst"


def _felder(
    wert: Any,
    erwartet: set[str],
) -> dict[str, Any]:
    if type(wert) is not dict or set(wert) != erwartet:
        raise SpeicherFehler("Ungültige Objektfelder.")

    return wert


def _liste(wert: Any, maximum: int) -> list[Any]:
    if type(wert) is not list or len(wert) > maximum:
        raise SpeicherFehler("Ungültige Liste.")

    return wert


def _zahl(wert: Any, minimum: int, maximum: int) -> int:
    if type(wert) is not int or not minimum <= wert <= maximum:
        raise SpeicherFehler("Ungültige Ganzzahl.")

    return wert


def _kennung(wert: Any) -> str:
    if type(wert) is not str or KENNUNG.fullmatch(wert) is None:
        raise SpeicherFehler("Ungültige Kennung.")

    return wert


def _name(wert: Any) -> str:
    if (
        type(wert) is not str
        or not 1 <= len(wert) <= MAX_NAME
        or wert != wert.strip()
        or not wert.isprintable()
    ):
        raise SpeicherFehler("Ungültiger Name.")

    return wert


def _eindeutig(werte: list[str]) -> None:
    if len(werte) != len(set(werte)):
        raise SpeicherFehler("Doppelte Einträge.")


def _groesse_pruefen(daten: Any) -> None:
    try:
        inhalt = json.dumps(
            daten,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError, RecursionError) as err:
        raise SpeicherFehler("Ungültige JSON-Daten.") from err

    if len(inhalt) > MAX_BYTES:
        raise SpeicherFehler("Hausspeicher ist zu groß.")


def migrieren(daten: Any) -> dict[str, Any]:
    """Migrate older payloads without changing the source."""

    _groesse_pruefen(daten)

    if type(daten) is not dict:
        raise SpeicherFehler("Ungültiges Speicherformat.")

    version = daten.get("version")

    if type(version) is not int:
        raise SpeicherFehler("Speicherversion fehlt.")

    if version == FORMAT_VERSION:
        return pruefen(daten)

    if version != 1:
        raise SpeicherFehler("Unbekannte Speicherversion.")

    _felder(
        daten,
        {"version", "raeume", "funktionen", "personen"},
    )

    neu = standarddaten()

    neu["funktionen"] = deepcopy(daten["funktionen"])
    neu["personen"] = deepcopy(daten["personen"])

    for index, raum in enumerate(
        _liste(daten["raeume"], MAX_RAEUME)
    ):
        _felder(raum, {"id", "bereich_id", "name"})

        neu["raeume"].append({
            "id": raum["id"],
            "bereich_id": raum["bereich_id"],
            "name": raum["name"],
            "reihenfolge": index,
            "stockwerk_id": None,
            "ausgeblendet": False,
            "typ": typ_erraten(str(raum["name"])),
        })

    return pruefen(neu)


def pruefen(daten: Any) -> dict[str, Any]:
    """Validate all fields before accepting a configuration."""

    _groesse_pruefen(daten)

    _felder(
        daten,
        {
            "version",
            "revision",
            "raeume",
            "grundrisse",
            "funktionen",
            "personen",
        },
    )

    _zahl(daten["version"], FORMAT_VERSION, FORMAT_VERSION)
    _zahl(daten["revision"], 0, 2**53 - 1)

    raum_ids: set[str] = set()
    bereiche: set[str] = set()
    stockwerke: dict[str, str | None] = {}

    for raum in _liste(daten["raeume"], MAX_RAEUME):
        _felder(
            raum,
            {
                "id",
                "bereich_id",
                "name",
                "reihenfolge",
                "stockwerk_id",
                "ausgeblendet",
                "typ",
            },
        )

        raum_id = _kennung(raum["id"])
        bereich_id = _kennung(raum["bereich_id"])

        if raum_id in raum_ids or bereich_id in bereiche:
            raise SpeicherFehler("Raum oder Bereich doppelt.")

        raum_ids.add(raum_id)
        bereiche.add(bereich_id)

        _name(raum["name"])
        _zahl(raum["reihenfolge"], 0, 9999)

        if type(raum["ausgeblendet"]) is not bool:
            raise SpeicherFehler("Ungültige Sichtbarkeit.")

        if type(raum["typ"]) is not str or raum["typ"] not in TYPNAMEN:
            raise SpeicherFehler("Ungültiger Raumtyp.")

        stockwerk = raum["stockwerk_id"]

        if stockwerk is not None:
            _kennung(stockwerk)

        stockwerke[raum_id] = stockwerk or OHNE_STOCKWERK

    grundrisse = daten["grundrisse"]

    if (
        type(grundrisse) is not dict
        or len(grundrisse) > MAX_STOCKWERKE
    ):
        raise SpeicherFehler("Ungültige Grundrisse.")

    platzierte_raeume: set[str] = set()

    for stockwerk_id, rechtecke in grundrisse.items():
        _kennung(stockwerk_id)

        bisher: list[tuple[int, int, int, int]] = []

        for rechteck in _liste(rechtecke, MAX_RAEUME):
            _felder(
                rechteck,
                {"raum_id", "typ", "x", "y", "breite", "hoehe"},
            )

            raum_id = rechteck["raum_id"]

            # Stairs or storage may exist without a Home Assistant area.
            if raum_id is None:
                if (
                    type(rechteck["typ"]) is not str
                    or rechteck["typ"] not in TYPNAMEN
                ):
                    raise SpeicherFehler("Ungültiger Raumtyp.")
            elif (
                _kennung(raum_id) not in raum_ids
                or rechteck["typ"] is not None
                or raum_id in platzierte_raeume
                or stockwerke[raum_id] != stockwerk_id
            ):
                raise SpeicherFehler("Ungültige Raumplatzierung.")

            x = _zahl(rechteck["x"], 0, MAX_RASTER - 1)
            y = _zahl(rechteck["y"], 0, MAX_RASTER - 1)
            breite = _zahl(rechteck["breite"], 1, MAX_RASTER)
            hoehe = _zahl(rechteck["hoehe"], 1, MAX_RASTER)

            rechts = x + breite
            unten = y + hoehe

            if rechts > MAX_RASTER or unten > MAX_RASTER:
                raise SpeicherFehler("Grundriss außerhalb des Rasters.")

            for links2, oben2, rechts2, unten2 in bisher:
                if (
                    x < rechts2
                    and rechts > links2
                    and y < unten2
                    and unten > oben2
                ):
                    raise SpeicherFehler("Räume überschneiden sich.")

            bisher.append((x, y, rechts, unten))

            if raum_id is not None:
                platzierte_raeume.add(raum_id)

    funktionen = _liste(daten["funktionen"], len(FUNKTIONEN))

    for funktion in funktionen:
        if type(funktion) is not str or funktion not in FUNKTIONEN:
            raise SpeicherFehler("Unbekannte Funktion.")

    _eindeutig(funktionen)

    personen = daten["personen"]

    if type(personen) is not dict or len(personen) > MAX_PERSONEN:
        raise SpeicherFehler("Ungültige Personenliste.")

    for benutzer_id, person in personen.items():
        if (
            type(benutzer_id) is not str
            or BENUTZER_ID.fullmatch(benutzer_id) is None
        ):
            raise SpeicherFehler("Ungültige Benutzerkennung.")

        _felder(person, {"rolle", "raeume"})

        rolle = person["rolle"]

        if type(rolle) is not str or rolle not in ROLLEN:
            raise SpeicherFehler("Ungültige Rolle.")

        freigaben = _liste(person["raeume"], MAX_RAEUME)

        for raum_id in freigaben:
            if _kennung(raum_id) not in raum_ids:
                raise SpeicherFehler("Unbekannte Raumfreigabe.")

        _eindeutig(freigaben)

        if rolle in {"verwaltung", "erwachsen"} and freigaben:
            raise SpeicherFehler(
                "Diese Rolle benötigt keine Raumfreigaben."
            )

    return deepcopy(daten)


class Speicher:
    """Own validated settings and delayed persistence."""

    def __init__(
        self,
        hass: HomeAssistant,
        eintrag_id: str,
    ) -> None:
        self.hass = hass

        self.schluessel = f"{DOMAIN}.{eintrag_id}"

        self._store = Store[dict[str, Any]](
            hass,
            STORE_VERSION,
            self.schluessel,
        )

        self._daten = standarddaten()
        self._geaendert = False
        self._beendet = False
        self._eingeschraenkt = False
        self._sperre = asyncio.Lock()
        self._listener: set[Callable[[], None]] = set()

    @property
    def daten(self) -> dict[str, Any]:
        return deepcopy(self._daten)

    @property
    def ansicht(self) -> dict[str, Any]:
        """Return the live settings. Callers must never change them."""

        return self._daten

    @property
    def eingeschraenkt(self) -> bool:
        """Report lost settings, so roles are unknown until saved again."""

        return self._eingeschraenkt

    @property
    def revision(self) -> int:
        return self._daten["revision"]

    @callback
    def beobachten(
        self,
        funktion: Callable[[], None],
    ) -> Callable[[], None]:
        self._listener.add(funktion)

        @callback
        def entfernen() -> None:
            self._listener.discard(funktion)

        return entfernen

    async def async_laden(self) -> None:
        """Load and validate before exposing settings."""

        try:
            roh = await self._store.async_load()

            if roh is None:
                self._daten = standarddaten()
                self._eingeschraenkt = (
                    await self.hass.async_add_executor_job(
                        self._beschaedigt
                    )
                )
                return

            self._daten = migrieren(roh)

            if roh.get("version") != FORMAT_VERSION:
                self._vormerken()

        except SpeicherFehler:
            raise
        except (OSError, ValueError, TypeError, RecursionError) as err:
            raise SpeicherFehler(
                "Hausspeicher konnte nicht gelesen werden."
            ) from err

    def _beschaedigt(self) -> bool:
        """Find files Home Assistant set aside because of broken JSON."""

        datei = Path(self._store.path)

        return any(datei.parent.glob(f"{datei.name}.corrupt.*"))

    async def async_entfernen(self) -> None:
        """Delete the settings together with the config entry."""

        await self._store.async_remove()

    @callback
    def _lieferdaten(self) -> dict[str, Any]:
        return deepcopy(self._daten)

    @callback
    def _vormerken(self) -> None:
        self._geaendert = True

        self._store.async_delay_save(
            self._lieferdaten,
            SCHREIBVERZOEGERUNG,
        )

    async def async_ersetzen(
        self,
        daten: dict[str, Any],
        erwartete_revision: int,
    ) -> int:
        """Replace settings using optimistic concurrency control."""

        async with self._sperre:
            if self._beendet:
                raise SpeicherFehler("Speicher ist geschlossen.")

            _zahl(erwartete_revision, 0, 2**53 - 2)

            if erwartete_revision != self.revision:
                raise SpeicherFehler(
                    "Einstellungen wurden zwischenzeitlich geändert."
                )

            neu = pruefen(daten)

            if neu["revision"] != erwartete_revision:
                raise SpeicherFehler("Abweichende Revision.")

            neu["revision"] += 1
            _groesse_pruefen(neu)

            self._daten = neu
            self._eingeschraenkt = False
            self._vormerken()

            for funktion in tuple(self._listener):
                funktion()

            return neu["revision"]

    async def async_beenden(self) -> None:
        """Flush pending settings before releasing the entry."""

        async with self._sperre:
            self._beendet = True
            self._listener.clear()

            if self._geaendert:
                await self._store.async_save(self._lieferdaten())
                self._geaendert = False
