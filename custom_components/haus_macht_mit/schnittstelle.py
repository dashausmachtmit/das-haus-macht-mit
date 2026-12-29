"""WebSocket API for Haus macht mit."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import voluptuous as vol
from homeassistant.auth.models import User
from homeassistant.components import websocket_api
from homeassistant.components.climate import ClimateEntityFeature
from homeassistant.components.cover import CoverEntityFeature
from homeassistant.components.media_player import (
    MediaPlayerEntityFeature,
)
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Context, HomeAssistant, State, callback
from homeassistant.exceptions import (
    HomeAssistantError,
    Unauthorized,
)
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .haus import Haus
from .panel import FRONTEND_VERSION
from .rechte import Rechte, darf_schalten, darf_speichern
from .speicher import Speicher, SpeicherFehler, pruefen
from .vorhaben import BEFEHLE

ABO_INTERVALL = 0.2
MAX_ABOS_PRO_VERBINDUNG = 4

AKTIONEN = {
    "licht_an": ("licht", "light", "turn_on"),
    "licht_aus": ("licht", "light", "turn_off"),
    "licht_helligkeit": ("licht", "light", "turn_on"),
    "rollladen_auf": ("rollladen", "cover", "open_cover"),
    "rollladen_zu": ("rollladen", "cover", "close_cover"),
    "rollladen_position": (
        "rollladen",
        "cover",
        "set_cover_position",
    ),
    "heizung_soll": (
        "heizung",
        "climate",
        "set_temperature",
    ),
    "medien_start": (
        "medien",
        "media_player",
        "media_play",
    ),
    "medien_pause": (
        "medien",
        "media_player",
        "media_pause",
    ),
    "medien_lautstaerke": (
        "medien",
        "media_player",
        "volume_set",
    ),
}

MIT_WERT = frozenset({
    "licht_helligkeit",
    "rollladen_position",
    "heizung_soll",
    "medien_lautstaerke",
})


class AktionFehler(ValueError):
    """Invalid action or unsupported device capability."""


def _zahl(
    wert: Any,
    minimum: float,
    maximum: float,
) -> float | int:
    if (
        type(wert) not in {int, float}
        or not math.isfinite(wert)
        or not minimum <= wert <= maximum
    ):
        raise AktionFehler("Wert außerhalb des erlaubten Bereichs.")

    return wert


def _prozent(wert: Any) -> int:
    if type(wert) is not int:
        raise AktionFehler("Ganzzahliger Prozentwert erforderlich.")

    return int(_zahl(wert, 0, 100))


def _merkmal(
    zustand: State,
    merkmal: int,
) -> None:
    verfuegbar = zustand.attributes.get("supported_features")

    if (
        not isinstance(verfuegbar, int)
        or isinstance(verfuegbar, bool)
        or not verfuegbar & merkmal
    ):
        raise AktionFehler("Gerät unterstützt diese Aktion nicht.")


def _dienst_daten(
    aktion: str,
    nachricht: dict[str, Any],
    zustand: State,
) -> dict[str, Any]:
    """Translate a fixed action into validated service data."""

    if (aktion in MIT_WERT) != ("wert" in nachricht):
        raise AktionFehler("Fehlender oder unerwarteter Wert.")

    wert = nachricht.get("wert")

    if aktion == "licht_helligkeit":
        modi = zustand.attributes.get("supported_color_modes")

        if not isinstance(modi, (set, frozenset, list, tuple)):
            raise AktionFehler("Dimmbarkeit unbekannt.")

        if not any(
            modus in {
                "brightness",
                "color_temp",
                "hs",
                "xy",
                "rgb",
                "rgbw",
                "rgbww",
                "white",
            }
            for modus in modi
        ):
            raise AktionFehler("Licht ist nicht dimmbar.")

        return {"brightness_pct": _prozent(wert)}

    if aktion == "rollladen_auf":
        _merkmal(zustand, CoverEntityFeature.OPEN)

    elif aktion == "rollladen_zu":
        _merkmal(zustand, CoverEntityFeature.CLOSE)

    elif aktion == "rollladen_position":
        _merkmal(zustand, CoverEntityFeature.SET_POSITION)
        return {"position": _prozent(wert)}

    elif aktion == "heizung_soll":
        _merkmal(
            zustand,
            ClimateEntityFeature.TARGET_TEMPERATURE,
        )

        minimum = zustand.attributes.get("min_temp")
        maximum = zustand.attributes.get("max_temp")

        if (
            type(minimum) not in {int, float}
            or type(maximum) not in {int, float}
            or not math.isfinite(minimum)
            or not math.isfinite(maximum)
            or minimum >= maximum
        ):
            raise AktionFehler("Temperaturgrenzen fehlen.")

        temperatur = _zahl(wert, minimum, maximum)
        schritt = zustand.attributes.get("target_temp_step")

        if schritt is not None:
            if (
                type(schritt) not in {int, float}
                or not math.isfinite(schritt)
                or schritt <= 0
            ):
                raise AktionFehler("Ungültige Temperaturschrittweite.")

            anzahl = (temperatur - minimum) / schritt

            if not math.isfinite(anzahl) or not math.isclose(
                anzahl,
                round(anzahl),
                rel_tol=0,
                abs_tol=0.000001,
            ):
                raise AktionFehler("Ungültiger Temperaturschritt.")

        return {"temperature": temperatur}

    elif aktion == "medien_start":
        _merkmal(zustand, MediaPlayerEntityFeature.PLAY)

    elif aktion == "medien_pause":
        _merkmal(zustand, MediaPlayerEntityFeature.PAUSE)

    elif aktion == "medien_lautstaerke":
        _merkmal(
            zustand,
            MediaPlayerEntityFeature.VOLUME_SET,
        )

        return {"volume_level": _prozent(wert) / 100}

    return {}


@dataclass(slots=True, eq=False)
class Abo:
    verbindung: websocket_api.ActiveConnection
    nachricht_id: int
    beenden: Callable[[], None]


class Schnittstelle:
    """Manage subscriptions and service execution."""

    def __init__(
        self,
        hass: HomeAssistant,
        haus: Haus,
        speicher: Speicher,
    ) -> None:
        self.hass = hass
        self.haus = haus
        self.speicher = speicher

        self._abos: set[Abo] = set()
        # Loaded modules, each with a function that describes it to views.
        self.module: dict[str, Callable[[Rechte], dict[str, Any]]] = {}
        # Script files with the pages of other packages.
        self.seiten: list[str] = []

        self._aktiv = False
        self._speichern_sperre = asyncio.Lock()

    @callback
    def starten(self) -> None:
        self._aktiv = True

    @callback
    def beenden(self) -> None:
        self._aktiv = False

        for abo in tuple(self._abos):
            abo.verbindung.subscriptions.pop(
                abo.nachricht_id,
                None,
            )
            abo.beenden()

            # Tell open views to subscribe again once the entry is back.
            abo.verbindung.send_message(
                websocket_api.event_message(
                    abo.nachricht_id,
                    {"art": "ende"},
                )
            )

        self._abos.clear()

    @callback
    def startdaten(self, benutzer: User) -> dict[str, Any]:
        rechte = self.haus.rechte(benutzer)

        return {
            "version": FRONTEND_VERSION,
            "module": {
                name: beschreiben(rechte)
                for name, beschreiben in self.module.items()
            },
            "seiten": list(self.seiten),
            **self.haus.startdaten(benutzer),
        }

    @callback
    def abonnieren(
        self,
        verbindung: websocket_api.ActiveConnection,
        nachricht_id: int,
    ) -> None:
        """Batch events and check permissions immediately before sending."""

        anzahl = sum(
            abo.verbindung is verbindung
            for abo in self._abos
        )

        if anzahl >= MAX_ABOS_PRO_VERBINDUNG:
            verbindung.send_error(
                nachricht_id,
                "zu_viele_abos",
                "Zu viele Abonnements.",
            )
            return

        offen: set[str] = set()
        vollstaendig = False
        beendet = False
        timer: asyncio.TimerHandle | None = None

        @callback
        def senden() -> None:
            nonlocal timer, vollstaendig

            timer = None

            if beendet or not self._aktiv:
                return

            benutzer = verbindung.user

            if benutzer is None or not benutzer.is_active:
                verbindung.subscriptions.pop(nachricht_id, None)
                entfernen()
                return

            if vollstaendig:
                ereignis = {
                    "art": "vollstaendig",
                    "daten": self.startdaten(benutzer),
                }
            else:
                aenderungen = []

                rechte = self.haus.rechte(benutzer)

                for entity_id in sorted(offen):
                    eintrag = self.haus.eintrag_fuer(
                        benutzer,
                        entity_id,
                        rechte,
                    )

                    if eintrag is not None:
                        aenderungen.append(eintrag)

                if not aenderungen:
                    offen.clear()
                    return

                ereignis = {
                    "art": "aenderungen",
                    "entitaeten": aenderungen,
                }

            offen.clear()
            vollstaendig = False

            verbindung.send_message(
                websocket_api.event_message(
                    nachricht_id,
                    ereignis,
                )
            )

        @callback
        def vormerken(ids: set[str] | None) -> None:
            nonlocal timer, vollstaendig

            if beendet:
                return

            if ids is None:
                vollstaendig = True
                offen.clear()
            elif not vollstaendig:
                offen.update(ids)

            if timer is None:
                timer = self.hass.loop.call_later(
                    ABO_INTERVALL,
                    senden,
                )

        listener_entfernen = self.haus.beobachten(vormerken)

        @callback
        def entfernen() -> None:
            nonlocal beendet, timer

            if beendet:
                return

            beendet = True

            if timer is not None:
                timer.cancel()
                timer = None

            offen.clear()
            listener_entfernen()
            self._abos.discard(abo)

        abo = Abo(
            verbindung=verbindung,
            nachricht_id=nachricht_id,
            beenden=entfernen,
        )

        self._abos.add(abo)

        verbindung.subscriptions[nachricht_id] = entfernen
        verbindung.send_result(nachricht_id)

        # Close the gap between the initial snapshot and subscription.
        vormerken(None)

    async def async_aktion(
        self,
        benutzer: User,
        nachricht: dict[str, Any],
    ) -> None:
        """Resolve targets exclusively through the household model."""

        if not self._aktiv:
            raise HomeAssistantError("Integration ist entladen.")

        aktion = nachricht["aktion"]
        entity_id = nachricht["entity_id"]

        eintrag = self.haus.entitaet(entity_id)
        vorgabe = AKTIONEN.get(aktion)

        if (
            eintrag is None
            or vorgabe is None
            or eintrag.art != vorgabe[0]
        ):
            raise Unauthorized()

        rechte = self.haus.rechte(benutzer)

        if not darf_schalten(
            benutzer,
            rechte,
            eintrag.raum_id,
            entity_id,
        ):
            raise Unauthorized()

        zustand = self.hass.states.get(entity_id)

        if zustand is None or zustand.state in {
            STATE_UNKNOWN,
            STATE_UNAVAILABLE,
        }:
            raise AktionFehler("Gerät ist nicht verfügbar.")

        if "entity_id" in zustand.attributes:
            raise Unauthorized()

        _, domain, dienst = vorgabe

        dienst_daten = _dienst_daten(
            aktion,
            nachricht,
            zustand,
        )

        await self.hass.services.async_call(
            domain,
            dienst,
            service_data=dienst_daten,
            target={"entity_id": entity_id},
            blocking=True,
            context=Context(user_id=benutzer.id),
        )

    async def async_speichern(
        self,
        benutzer: User,
        daten: dict[str, Any],
    ) -> int:
        """Validate references and recheck administration rights."""

        async with self._speichern_sperre:
            if not self._aktiv:
                raise HomeAssistantError("Integration ist entladen.")

            if not darf_speichern(benutzer, self.speicher.ansicht):
                raise Unauthorized()

            neu = pruefen(daten)

            self.haus.referenzen_pruefen(neu)

            benutzerliste = {
                person.id: person
                for person in await self.hass.auth.async_get_users()
            }

            for benutzer_id, person in neu["personen"].items():
                ziel = benutzerliste.get(benutzer_id)

                if (
                    ziel is None
                    or ziel.system_generated
                    or not ziel.is_active
                ):
                    raise SpeicherFehler("Unbekannter HA-Benutzer.")

                if (
                    person["rolle"] == "verwaltung"
                    and not ziel.is_admin
                ):
                    raise SpeicherFehler(
                        "Verwaltung benötigt HA-Administratorrechte."
                    )

            aktuell = benutzerliste.get(benutzer.id)

            if (
                not self._aktiv
                or aktuell is None
                or not darf_speichern(
                    aktuell,
                    self.speicher.ansicht,
                )
            ):
                raise Unauthorized()

            if not darf_speichern(aktuell, neu):
                raise SpeicherFehler(
                    "Eigene Verwaltungsrechte dürfen nicht "
                    "entfernt werden."
                )

            return await self.speicher.async_ersetzen(
                neu,
                neu["revision"],
            )


@callback
def _schnittstelle(
    hass: HomeAssistant,
    verbindung: websocket_api.ActiveConnection,
    nachricht_id: int,
) -> Schnittstelle | None:
    laufzeit = hass.data.get(DOMAIN, {}).get("laufzeit")

    if laufzeit is None:
        verbindung.send_error(
            nachricht_id,
            "nicht_geladen",
            "Mein Haus ist nicht geladen.",
        )
        return None

    if verbindung.user is None or not verbindung.user.is_active:
        verbindung.send_error(
            nachricht_id,
            "unauthorized",
            "Zugriff verweigert.",
        )
        return None

    return laufzeit.schnittstelle


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/start",
})
@callback
def ws_start(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    api = _schnittstelle(hass, connection, msg["id"])

    if api is not None:
        connection.send_result(
            msg["id"],
            api.startdaten(connection.user),
        )


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/abo",
})
@callback
def ws_abo(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    api = _schnittstelle(hass, connection, msg["id"])

    if api is not None:
        api.abonnieren(connection, msg["id"])


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/aktion",
    vol.Required("aktion"): vol.In(tuple(AKTIONEN)),
    vol.Required("entity_id"): cv.entity_id,
    vol.Optional("wert"): vol.Any(int, float),
})
@websocket_api.async_response
async def ws_aktion(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    api = _schnittstelle(hass, connection, msg["id"])

    if api is None:
        return

    try:
        await api.async_aktion(connection.user, msg)

    except Unauthorized:
        connection.send_error(
            msg["id"],
            "unauthorized",
            "Zugriff verweigert.",
        )

    except AktionFehler as err:
        connection.send_error(
            msg["id"],
            "ungueltige_aktion",
            str(err),
        )

    except HomeAssistantError:
        connection.send_error(
            msg["id"],
            "dienst_fehler",
            "Aktion konnte nicht ausgeführt werden.",
        )

    else:
        connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/speichern",
    vol.Required("daten"): dict,
})
@websocket_api.async_response
async def ws_speichern(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    api = _schnittstelle(hass, connection, msg["id"])

    if api is None:
        return

    try:
        revision = await api.async_speichern(
            connection.user,
            msg["daten"],
        )

    except Unauthorized:
        connection.send_error(
            msg["id"],
            "unauthorized",
            "Verwaltungsrechte erforderlich.",
        )

    except ValueError as err:
        connection.send_error(
            msg["id"],
            "ungueltige_daten",
            str(err),
        )

    except HomeAssistantError:
        connection.send_error(
            msg["id"],
            "speicher_fehler",
            "Einstellungen konnten nicht gespeichert werden.",
        )

    else:
        connection.send_result(
            msg["id"],
            {"revision": revision},
        )


@callback
def befehle_anmelden(hass: HomeAssistant) -> None:
    """Register global WebSocket handlers once per HA instance."""

    for befehl in (
        ws_start,
        ws_abo,
        ws_aktion,
        ws_speichern,
        *BEFEHLE,
    ):
        websocket_api.async_register_command(hass, befehl)
