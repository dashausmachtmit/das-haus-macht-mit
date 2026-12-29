"""Preview a plan and keep track of what the panel has carried out.

The panel makes every change itself, with the connection of the signed in
administrator and through the API of the Home Assistant editors. This module
lists the steps beforehand and afterwards checks each one before it is
remembered as created by this integration.
"""

from __future__ import annotations

import asyncio
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components import persistent_notification, websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .anlegen import (
    DATEIEN,
    Fehler,
    Planung,
    Schritt,
    _hash,
    _ohne_id,
    aktueller,
    entitaet,
    helfer_hash,
    lesen,
)
from .const import DOMAIN, HELFER

# A run without any sign of life for this long is over.
LAUF_ZEIT = 120

# In both cases an automation has to be switched off in the end.
NEU = ("neu", "uebernehmen")

HELFER_EINTRAG = vol.Schema({vol.Required("id"): str}, extra=vol.ALLOW_EXTRA)
HELFER_LISTEN = vol.Schema({vol.In(tuple(HELFER.values())): [HELFER_EINTRAG]})


@dataclass(slots=True)
class Lauf:
    """Steps an administrator has seen in full and confirmed."""

    marke: str
    benutzer: str
    plan: str
    schritte: list[Schritt]
    kommentare: dict[str, list[str]]
    zuletzt: float
    fertig: set[int] = field(default_factory=set)


def _eintrag(hass: HomeAssistant) -> ConfigEntry:
    for eintrag in hass.config_entries.async_loaded_entries(DOMAIN):
        return eintrag

    raise Fehler("nicht_geladen")


@callback
def _merken(hass: HomeAssistant, eintrag: ConfigEntry, **daten: Any) -> None:
    hass.config_entries.async_update_entry(eintrag, data={**eintrag.data, **daten})


async def _planen(
    hass: HomeAssistant,
    eintrag: ConfigEntry,
    helfer: dict[str, list[dict[str, Any]]],
    entfernen: bool,
) -> Planung:
    daten = eintrag.data
    planung = Planung(hass, daten.get("bestand", {}), helfer, daten.get("begonnen"))

    if entfernen:
        await planung.entfernen()
    else:
        await planung.installieren(daten["plan"], daten["auswahl"], daten["werte"])

    return planung


async def vorschau(
    hass: HomeAssistant,
    helfer: dict[str, list[dict[str, Any]]],
    entfernen: bool,
) -> dict[str, Any]:
    """Describe every change without making one."""
    eintrag = _eintrag(hass)

    if "auswahl" not in eintrag.data:
        return {"plan": None}

    planung = await _planen(hass, eintrag, helfer, entfernen)

    return {
        "plan": eintrag.data["plan"]["name"],
        "summe": planung.summe,
        "schritte": [
            schritt.als_dict(nummer) for nummer, schritt in enumerate(planung.schritte)
        ],
        "bericht": vars(planung.bericht),
        "kommentare": list(planung.kommentare),
        "angelegt": len(planung.bestand),
    }


def _abgelaufen(hass: HomeAssistant, lauf: Lauf) -> bool:
    return hass.loop.time() - lauf.zuletzt > LAUF_ZEIT


def _stand(eintrag: ConfigEntry) -> str:
    """A run belongs to one entry with one plan and its devices."""
    daten = eintrag.data
    return _hash(
        [eintrag.entry_id, *(daten.get(name) for name in ("plan", "auswahl", "werte"))]
    )


async def beginnen(
    hass: HomeAssistant,
    benutzer: str,
    helfer: dict[str, list[dict[str, Any]]],
    entfernen: bool,
    summe: str,
) -> dict[str, Any]:
    """Start a run, but only with exactly the steps which were shown."""
    eintrag = _eintrag(hass)
    daten = hass.data[DOMAIN]
    lauf: Lauf | None = daten.get("lauf")

    # Your own run may be replaced at once, its next step is then refused.
    if lauf and lauf.benutzer != benutzer and not _abgelaufen(hass, lauf):
        raise Fehler("laeuft")

    if "auswahl" not in eintrag.data:
        raise Fehler("veraltet")

    planung = await _planen(hass, eintrag, helfer, entfernen)

    if not planung.schritte or planung.summe != summe:
        raise Fehler("veraltet")

    # Forget attempts which left nothing behind. Those of projects which are
    # not selected at the moment may have, so they are kept.
    leer = {s.referenz for s in planung.schritte if s.aktion == "neu"}

    if not entfernen:
        _merken(
            hass,
            eintrag,
            begonnen={
                name: wert
                for name, wert in planung.begonnen.items()
                if name not in leer or name in planung.bestand
            },
        )

    lauf = Lauf(
        secrets.token_hex(8),
        benutzer,
        _stand(eintrag),
        planung.schritte,
        planung.kommentare,
        hass.loop.time(),
    )
    daten["lauf"] = lauf
    return {"lauf": lauf.marke}


def _lauf(hass: HomeAssistant, benutzer: str, marke: str) -> Lauf:
    lauf: Lauf | None = hass.data[DOMAIN].get("lauf")

    if (
        lauf is None
        or lauf.marke != marke
        or lauf.benutzer != benutzer
        or lauf.plan != _stand(_eintrag(hass))
    ):
        raise Fehler("veraltet")

    return lauf


def _schritt(lauf: Lauf, nummer: int) -> Schritt:
    if not 0 <= nummer < len(lauf.schritte) or nummer in lauf.fertig:
        raise Fehler("veraltet")

    return lauf.schritte[nummer]


async def freigeben(
    hass: HomeAssistant,
    benutzer: str,
    marke: str,
    nummer: int,
    helfer: list[dict[str, Any]],
    ausgeschaltet: bool,
) -> dict[str, Any]:
    """Allow one save if everything is still as it was shown.

    The panel asks right before each save. The editor API of Home Assistant
    has no version check, so only this short moment remains unguarded.

    A new automation is saved twice, first with initial_state: false. Before
    the second time it has to be loaded and switched off.
    """
    lauf = _lauf(hass, benutzer, marke)

    if _abgelaufen(hass, lauf):
        raise Fehler("veraltet")

    schritt = _schritt(lauf, nummer)
    vorhanden = {eintrag["id"]: eintrag for eintrag in helfer}
    erwartet = schritt.vorher

    if ausgeschaltet:
        if schritt.bereich != "automation" or schritt.aktion not in NEU:
            raise Fehler("veraltet")

        erwartet = {**schritt.daten, "initial_state": False}
        _ist_aus(hass, schritt)

    if schritt.bereich in DATEIEN:
        aktuell, kommentare = await _datei_pruefen(hass, schritt)

        # Comments are lost with the first save. A new one would be lost
        # without anybody having been told.
        if any(
            gefunden != lauf.kommentare.get(datei)
            for datei, gefunden in kommentare.items()
        ):
            raise Fehler("veraltet")
    else:
        aktuell = vorhanden.get(schritt.id)
        aktuell = None if aktuell is None else _ohne_id(aktuell)

    if aktuell != erwartet:
        raise Fehler("veraltet")

    register = er.async_get(hass)

    if schritt.aktion == "neu" and not ausgeschaltet:
        if (
            hass.states.get(schritt.entity_id) is not None
            or register.async_get(schritt.entity_id) is not None
        ):
            raise Fehler("veraltet")

    elif not ausgeschaltet and entitaet(register, schritt.bereich, schritt.id) != (
        schritt.von or schritt.entity_id
    ):
        # Renamed in the meantime, so other things may use the new name.
        raise Fehler("veraltet")

    if schritt.aktion == "entfernen":
        await _abhaengigkeiten_pruefen(hass, lauf)

    if not ausgeschaltet:
        # If the browser disappears now, the next preview finds what it left.
        eintrag = _eintrag(hass)
        begonnen = eintrag.data.get("begonnen", {})
        weiter = schritt.aktion == "uebernehmen"
        _merken(
            hass,
            eintrag,
            begonnen={
                **begonnen,
                schritt.referenz: {
                    "aktion": "neu" if weiter else schritt.aktion,
                    "daten": schritt.daten,
                    "vorher": begonnen[schritt.referenz]["vorher"]
                    if weiter
                    else sorted(vorhanden),
                    "ganz": schritt.vorher,
                },
            },
            bestand=_bestand_davor(eintrag, schritt),
        )

    lauf.zuletzt = hass.loop.time()
    return {"ok": True}


def _bestand_davor(eintrag: ConfigEntry, schritt: Schritt) -> dict[str, Any]:
    """Remember the state which was just checked, before it is replaced.

    Whatever an earlier interrupted attempt left behind is settled with this.
    From now on an entry is ours if it is as before or as planned.
    """
    bestand = dict(eintrag.data.get("bestand", {}))
    alt = bestand.pop(schritt.referenz, None)

    if alt is not None and schritt.vorher is not None:
        neu = {**alt, "hash": _hash(schritt.vorher)}

        if "entity_id" in alt:
            neu["entity_id"] = schritt.entity_id

            # It no longer is what this plan had made of it.
            if neu["hash"] != alt["hash"]:
                neu["plan_hash"] = None

        bestand[schritt.referenz] = neu

    return bestand


def _ist_aus(hass: HomeAssistant, schritt: Schritt) -> None:
    zustand = hass.states.get(entitaet(er.async_get(hass), schritt.bereich, schritt.id))

    if zustand is None or zustand.state != "off":
        raise Fehler("nicht_aus")


async def _abhaengigkeiten_pruefen(hass: HomeAssistant, lauf: Lauf) -> None:
    """Look again, somebody may have started to use one of the rest.

    Then nothing more is removed, because the rest may depend on each other.
    """
    weg = {
        s.referenz: s
        for nummer, s in enumerate(lauf.schritte)
        if nummer not in lauf.fertig
    }
    planung = Planung(hass, {}, {})
    await planung.lesen({s.bereich for s in weg.values()} & set(DATEIEN))

    try:
        noetig = await planung.noch_gebraucht(weg)
    except (KeyError, ValueError):
        raise Fehler("veraltet") from None

    if noetig:
        raise Fehler("veraltet")


async def _datei_pruefen(
    hass: HomeAssistant, schritt: Schritt
) -> tuple[dict[str, Any] | None, dict[str, list[str]]]:
    """Return what the editor API has really saved."""
    inhalt, kommentare = await hass.async_add_executor_job(
        lesen, Path(hass.config.config_dir), {schritt.bereich}
    )
    return aktueller(inhalt, schritt.bereich, schritt.id), kommentare


async def melden(
    hass: HomeAssistant,
    benutzer: str,
    marke: str,
    nummer: int,
    helfer: dict[str, Any] | None,
) -> dict[str, Any]:
    """Check a finished step and remember it."""
    lauf = _lauf(hass, benutzer, marke)
    schritt = _schritt(lauf, nummer)
    eintrag = _eintrag(hass)
    register = er.async_get(hass)
    antwort: dict[str, Any] = {"ok": True}
    neu: dict[str, Any] | None

    if schritt.bereich in DATEIEN:
        aktuell, _ = await _datei_pruefen(hass, schritt)

        if aktuell != (None if schritt.aktion == "entfernen" else schritt.daten):
            raise Fehler("nicht_bestaetigt")

        if schritt.bereich == "automation" and schritt.aktion in NEU:
            _ist_aus(hass, schritt)

        neu = (
            None
            if aktuell is None
            else {
                "bereich": schritt.bereich,
                "id": schritt.id,
                "hash": _hash(aktuell),
                "name": schritt.name,
            }
        )

    elif schritt.aktion == "entfernen":
        if hass.states.get(schritt.entity_id) is not None:
            raise Fehler("nicht_bestaetigt")

        neu = None

    else:
        if helfer is None or not schritt.daten.items() <= helfer.items():
            raise Fehler("nicht_bestaetigt")

        kennung = helfer["id"]
        echt = entitaet(register, schritt.bereich, kennung)

        if schritt.id not in (None, kennung) or hass.states.get(echt) is None:
            raise Fehler("nicht_bestaetigt")

        neu = {
            "bereich": schritt.bereich,
            "id": kennung,
            "entity_id": echt,
            "hash": helfer_hash(helfer),
            "plan_hash": _hash(schritt.daten),
        }

        # The following steps were shown with the planned entity ID.
        if echt != schritt.entity_id:
            antwort["umbenennen"] = {"von": echt, "nach": schritt.entity_id}

    # Read the entry only now, after everything that could have waited.
    bestand = {
        name: wert
        for name, wert in eintrag.data.get("bestand", {}).items()
        if name != schritt.referenz
    }

    if neu is not None:
        bestand[schritt.referenz] = neu

    _merken(
        hass,
        eintrag,
        bestand=bestand,
        begonnen={
            name: wert
            for name, wert in eintrag.data.get("begonnen", {}).items()
            if name != schritt.referenz
        },
    )

    # What was saved counts, but a late report does not revive the run.
    if not _abgelaufen(hass, lauf):
        lauf.zuletzt = hass.loop.time()

    if "umbenennen" not in antwort:
        lauf.fertig.add(nummer)

    return antwort


async def beenden(hass: HomeAssistant, benutzer: str, marke: str) -> dict[str, Any]:
    """Close a run, whether it was completed or not."""
    lauf = _lauf(hass, benutzer, marke)
    hass.data[DOMAIN].pop("lauf", None)
    fertig = len(lauf.fertig) == len(lauf.schritte)

    if fertig:
        persistent_notification.async_dismiss(hass, DOMAIN)

    return {"fertig": fertig, "anzahl": len(lauf.fertig)}


def _befehl(name: str, felder: dict[Any, Any], funktion: Any) -> Any:
    """Build a WebSocket command which only administrators may use."""

    @websocket_api.websocket_command(
        {vol.Required("type"): f"{DOMAIN}/plan/{name}", **felder}
    )
    @websocket_api.require_admin
    @websocket_api.async_response
    async def befehl(
        hass: HomeAssistant,
        connection: websocket_api.ActiveConnection,
        msg: dict[str, Any],
    ) -> None:
        sperre = hass.data[DOMAIN].setdefault("plan_sperre", asyncio.Lock())

        try:
            async with sperre:
                ergebnis = await funktion(hass, connection.user.id, msg)

        except Fehler as err:
            connection.send_error(msg["id"], str(err), "Nicht möglich.")

        else:
            connection.send_result(msg["id"], ergebnis)

    return befehl


_AUSWAHL = {
    vol.Required("helfer"): HELFER_LISTEN,
    vol.Optional("entfernen", default=False): bool,
}

BEFEHLE = (
    _befehl(
        "vorschau",
        _AUSWAHL,
        lambda hass, _, msg: vorschau(hass, msg["helfer"], msg["entfernen"]),
    ),
    _befehl(
        "beginnen",
        {**_AUSWAHL, vol.Required("summe"): str},
        lambda hass, wer, msg: beginnen(
            hass, wer, msg["helfer"], msg["entfernen"], msg["summe"]
        ),
    ),
    _befehl(
        "freigeben",
        {
            vol.Required("lauf"): str,
            vol.Required("nr"): int,
            vol.Optional("helfer", default=list): [HELFER_EINTRAG],
            vol.Optional("ausgeschaltet", default=False): bool,
        },
        lambda hass, wer, msg: freigeben(
            hass, wer, msg["lauf"], msg["nr"], msg["helfer"], msg["ausgeschaltet"]
        ),
    ),
    _befehl(
        "melden",
        {
            vol.Required("lauf"): str,
            vol.Required("nr"): int,
            vol.Optional("helfer"): HELFER_EINTRAG,
        },
        lambda hass, wer, msg: melden(
            hass, wer, msg["lauf"], msg["nr"], msg.get("helfer")
        ),
    ),
    _befehl(
        "beenden",
        {vol.Required("lauf"): str},
        lambda hass, wer, msg: beenden(hass, wer, msg["lauf"]),
    ),
)
