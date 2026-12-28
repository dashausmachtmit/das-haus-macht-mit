"""Build a household model from Home Assistant registries."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from homeassistant.auth.models import User
from homeassistant.const import (
    EVENT_STATE_CHANGED,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers import (
    area_registry as ar,
)
from homeassistant.helpers import (
    device_registry as dr,
)
from homeassistant.helpers import (
    entity_registry as er,
)
from homeassistant.helpers import (
    floor_registry as fr,
)

from .rechte import Rechte, darf_lesen, darf_schalten, ermitteln
from .speicher import (
    OHNE_STOCKWERK,
    RASTER_CM,
    Speicher,
    typ_erraten,
)


@dataclass(frozen=True, slots=True)
class HausEntitaet:
    entity_id: str
    raum_id: str
    art: str
    name: str


def _zahl(wert: Any) -> bool:
    return (
        type(wert) in {int, float}
        and math.isfinite(wert)
    )


# Nozzle, print bed and chamber light say nothing about the room.
DRUCKER = frozenset({"bambu_lab", "moonraker", "octoprint", "prusalink"})


def _art(
    eintrag: er.RegistryEntry,
    zustand: State | None,
) -> str | None:
    """Classify entities using explicit registry metadata."""

    if eintrag.platform in DRUCKER:
        return None

    domain = eintrag.entity_id.partition(".")[0]
    attribute = zustand.attributes if zustand is not None else {}

    klasse = (
        eintrag.device_class
        or eintrag.original_device_class
        or attribute.get("device_class")
    )

    if domain == "light":
        return "licht"

    if domain == "cover" and klasse in {
        "shutter",
        "blind",
        "shade",
        "curtain",
    }:
        return "rollladen"

    if domain == "climate":
        return "heizung"

    if domain == "media_player":
        return "medien"

    if domain == "lock":
        return "schloss"

    if domain == "sensor":
        if klasse == "temperature":
            return "temperatur"

        if klasse == "humidity":
            return "feuchte"

        if (
            klasse == "enum"
            and eintrag.translation_key in {
                "washing_machine_operation_state",
                "washing_machine_status",
            }
        ):
            return "waschmaschine"

    if domain == "binary_sensor":
        if klasse == "window":
            return "fenster"

        if klasse == "door":
            return "tuer"

    return None


def _zustand(
    zustand: State | None,
    art: str,
) -> dict[str, Any]:
    """Export a small allowlist of state attributes."""

    if zustand is None or zustand.state == STATE_UNAVAILABLE:
        return {
            "status": "nicht_erreichbar",
            "wert": None,
            "attribute": {},
        }

    if zustand.state == STATE_UNKNOWN:
        return {
            "status": "unbekannt",
            "wert": None,
            "attribute": {},
        }

    attribute: dict[str, Any] = {}

    erlaubte_zahlen = {
        "licht": ("brightness",),
        "rollladen": ("current_position",),
        "heizung": (
            "temperature",
            "current_temperature",
            "min_temp",
            "max_temp",
            "target_temp_step",
        ),
        "medien": ("volume_level",),
    }

    for name in erlaubte_zahlen.get(art, ()):
        wert = zustand.attributes.get(name)

        if _zahl(wert):
            attribute[name] = wert

    if art in {"temperatur", "feuchte", "heizung"}:
        einheit = zustand.attributes.get("unit_of_measurement")

        if type(einheit) is str and len(einheit) <= 16:
            attribute["unit_of_measurement"] = einheit

    if art == "licht":
        modi = zustand.attributes.get("supported_color_modes")

        if isinstance(modi, (list, tuple, set, frozenset)):
            attribute["dimmbar"] = any(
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
            )

    return {
        "status": "verfuegbar",
        "wert": zustand.state,
        "attribute": attribute,
    }


def _unterscheiden(
    modell: dict[str, HausEntitaet], geraetenamen: dict[str, str]
) -> dict[str, HausEntitaet]:
    """Add the device name where a room shows the same name twice."""

    anzahl = Counter(
        (e.raum_id, e.name.casefold()) for e in modell.values()
    )

    ergebnis = {
        kennung: replace(e, name=f"{e.name} ({geraetenamen[kennung]})")
        if anzahl[(e.raum_id, e.name.casefold())] > 1
        and geraetenamen.get(kennung, e.name).casefold()
        != e.name.casefold()
        else e
        for kennung, e in modell.items()
    }

    # Two devices of the same name are still alike, so number them.
    gleiche = defaultdict(list)
    for kennung in sorted(ergebnis):
        e = ergebnis[kennung]
        gleiche[(e.raum_id, e.name.casefold())].append(kennung)
    belegt = set(gleiche)
    for kennungen in gleiche.values():
        nummer = 2
        for kennung in kennungen[1:]:
            e = ergebnis[kennung]
            while (e.raum_id, f"{e.name} {nummer}".casefold()) in belegt:
                nummer += 1
            name = f"{e.name} {nummer}"
            belegt.add((e.raum_id, name.casefold()))
            ergebnis[kennung] = replace(e, name=name)

    return ergebnis


class Haus:
    """Maintain the registry-derived household model."""

    def __init__(
        self,
        hass: HomeAssistant,
        speicher: Speicher,
    ) -> None:
        self.hass = hass
        self.speicher = speicher

        self._bereiche = ar.async_get(hass)
        self._geraete = dr.async_get(hass)
        self._entitaeten = er.async_get(hass)
        self._stockwerke = fr.async_get(hass)

        self._modell: dict[str, HausEntitaet] = {}
        self._raeume: dict[str, dict[str, Any]] = {}

        self._listener: set[
            Callable[[set[str] | None], None]
        ] = set()

        self._abmelden: list[Callable[[], None]] = []
        self._aktiv = False

    @callback
    def starten(self) -> None:
        if self._aktiv:
            return

        self._aktiv = True

        self._abmelden.append(
            self.speicher.beobachten(self.neu_aufbauen)
        )

        for ereignis in (
            ar.EVENT_AREA_REGISTRY_UPDATED,
            dr.EVENT_DEVICE_REGISTRY_UPDATED,
            er.EVENT_ENTITY_REGISTRY_UPDATED,
            fr.EVENT_FLOOR_REGISTRY_UPDATED,
        ):
            self._abmelden.append(
                self.hass.bus.async_listen(
                    ereignis,
                    self._register_geaendert,
                )
            )

        self._abmelden.append(
            self.hass.bus.async_listen(
                EVENT_STATE_CHANGED,
                self._zustand_geaendert,
            )
        )

        self.neu_aufbauen()

    @callback
    def beenden(self) -> None:
        self._aktiv = False

        for entfernen in self._abmelden:
            entfernen()

        self._abmelden.clear()
        self._listener.clear()
        self._modell.clear()
        self._raeume.clear()

    @callback
    def beobachten(
        self,
        funktion: Callable[[set[str] | None], None],
    ) -> Callable[[], None]:
        self._listener.add(funktion)

        @callback
        def entfernen() -> None:
            self._listener.discard(funktion)

        return entfernen

    @callback
    def auffrischen(self) -> None:
        """Send everything again, for example after a module was set up."""
        self._melden(None)

    @callback
    def _melden(self, ids: set[str] | None) -> None:
        for funktion in tuple(self._listener):
            funktion(ids)

    @callback
    def _register_geaendert(self, ereignis: Event) -> None:
        self.neu_aufbauen()

    @callback
    def _zustand_geaendert(self, ereignis: Event) -> None:
        entity_id = ereignis.data.get("entity_id")

        if entity_id in self._modell:
            self._melden({entity_id})
            return

        if (
            ereignis.data.get("old_state") is None
            and self._entitaeten.async_get(entity_id) is not None
        ):
            self.neu_aufbauen()

    @callback
    def konfigurationsraeume(self) -> list[dict[str, Any]]:
        """Use HA areas as defaults before the first saved layout."""

        daten = self.speicher.daten

        if daten["revision"] != 0 or daten["raeume"]:
            return daten["raeume"]

        bereiche = sorted(
            self._bereiche.async_list_areas(),
            key=lambda bereich: bereich.name.casefold(),
        )

        return [
            {
                "id": bereich.id,
                "bereich_id": bereich.id,
                "name": bereich.name,
                "reihenfolge": index,
                "stockwerk_id": bereich.floor_id,
                "ausgeblendet": False,
                "typ": typ_erraten(bereich.name),
            }
            for index, bereich in enumerate(bereiche)
        ]

    @callback
    def neu_aufbauen(self) -> None:
        """Rebuild the model from current registry contents."""

        if not self._aktiv:
            return

        daten = self.speicher.daten
        funktionen = set(daten["funktionen"])

        modell: dict[str, HausEntitaet] = {}
        geraetenamen: dict[str, str] = {}
        raeume: dict[str, dict[str, Any]] = {}
        zuordnung: dict[str, str] = {}

        for raum in self.konfigurationsraeume():
            bereich = self._bereiche.async_get_area(
                raum["bereich_id"]
            )

            if bereich is None or raum["ausgeblendet"]:
                continue

            stockwerk_id = raum["stockwerk_id"]

            stockwerk = (
                self._stockwerke.async_get_floor(stockwerk_id)
                if stockwerk_id is not None
                else None
            )

            raeume[raum["id"]] = {
                "id": raum["id"],
                "name": raum["name"],
                "reihenfolge": raum["reihenfolge"],
                "stockwerk_id": (
                    stockwerk.floor_id if stockwerk else None
                ),
                "stockwerk": stockwerk.name if stockwerk else None,
                "ebene": stockwerk.level if stockwerk else None,
                "typ": raum["typ"],
            }

            zuordnung[bereich.id] = raum["id"]

        for eintrag in self._entitaeten.entities.values():
            if (
                eintrag.hidden_by is not None
                or eintrag.disabled_by is not None
                or eintrag.entity_category is not None
            ):
                continue

            geraet = (
                self._geraete.async_get(eintrag.device_id)
                if eintrag.device_id
                else None
            )

            if geraet is not None and geraet.disabled_by is not None:
                continue

            bereich_id = eintrag.area_id or (
                geraet.area_id if geraet else None
            )

            raum_id = zuordnung.get(bereich_id)

            if raum_id is None:
                continue

            zustand = self.hass.states.get(eintrag.entity_id)

            # Exclude known group entities from direct control.
            if eintrag.platform == "group":
                continue

            if (
                zustand is not None
                and "entity_id" in zustand.attributes
            ):
                continue

            art = _art(eintrag, zustand)

            if art is None or art not in funktionen:
                continue

            name = (
                eintrag.name
                or eintrag.original_name
                or (zustand.name if zustand else None)
                or eintrag.entity_id
            )

            modell[eintrag.entity_id] = HausEntitaet(
                entity_id=eintrag.entity_id,
                raum_id=raum_id,
                art=art,
                name=name,
            )

            if geraet is not None and (
                geraetename := geraet.name_by_user or geraet.name
            ):
                geraetenamen[eintrag.entity_id] = geraetename

        self._modell = _unterscheiden(modell, geraetenamen)
        self._raeume = raeume

        self._melden(None)

    @callback
    def entitaet(self, entity_id: str) -> HausEntitaet | None:
        return self._modell.get(entity_id)

    @callback
    def ort(self, entity_id: str) -> dict[str, str]:
        """Name device and room, also for entities outside the model."""

        eintrag = self._modell.get(entity_id)

        if eintrag is not None:
            return {
                "geraet": eintrag.name,
                "raum": self._raeume[eintrag.raum_id]["name"],
            }

        ergebnis: dict[str, str] = {}
        zustand = self.hass.states.get(entity_id)

        if zustand is not None:
            ergebnis["geraet"] = zustand.name

        register = self._entitaeten.async_get(entity_id)

        if register is None:
            return ergebnis

        bereich_id = register.area_id

        if bereich_id is None and register.device_id:
            geraet = self._geraete.async_get(register.device_id)
            bereich_id = geraet.area_id if geraet else None

        bereich = (
            self._bereiche.async_get_area(bereich_id)
            if bereich_id
            else None
        )

        if bereich is not None:
            ergebnis["raum"] = bereich.name

        return ergebnis

    @callback
    def rechte(self, benutzer: User) -> Rechte:
        return ermitteln(
            benutzer,
            self.speicher.ansicht,
            self.speicher.eingeschraenkt,
        )

    @callback
    def eintrag_fuer(
        self,
        benutzer: User,
        entity_id: str,
        rechte: Rechte | None = None,
    ) -> dict[str, Any] | None:
        eintrag = self._modell.get(entity_id)

        if eintrag is None:
            return None

        if rechte is None:
            rechte = self.rechte(benutzer)

        if not darf_lesen(
            benutzer,
            rechte,
            eintrag.raum_id,
            entity_id,
        ):
            return None

        return {
            "entity_id": entity_id,
            "raum_id": eintrag.raum_id,
            "art": eintrag.art,
            "name": eintrag.name,
            "steuerbar": (
                eintrag.art in {
                    "licht",
                    "rollladen",
                    "heizung",
                    "medien",
                }
                and darf_schalten(
                    benutzer,
                    rechte,
                    eintrag.raum_id,
                    entity_id,
                )
            ),
            **_zustand(
                self.hass.states.get(entity_id),
                eintrag.art,
            ),
        }

    @callback
    def startdaten(self, benutzer: User) -> dict[str, Any]:
        """Build a user-specific snapshot."""

        daten = self.speicher.daten
        rechte = self.rechte(benutzer)

        raeume: dict[str, dict[str, Any]] = {}

        for raum_id, raum in self._raeume.items():
            if rechte.darf_raum(raum_id):
                raeume[raum_id] = {
                    **raum,
                    "entitaeten": [],
                }

        for entity_id, eintrag in self._modell.items():
            if eintrag.raum_id not in raeume:
                continue

            sichtbar = self.eintrag_fuer(
                benutzer,
                entity_id,
                rechte,
            )

            if sichtbar is not None:
                raeume[eintrag.raum_id]["entitaeten"].append(
                    sichtbar
                )

        for raum in raeume.values():
            raum["entitaeten"].sort(
                key=lambda eintrag: (
                    eintrag["art"],
                    eintrag["name"].casefold(),
                )
            )

        grundrisse: dict[str, list[dict[str, Any]]] = {}

        if "grundriss" in daten["funktionen"]:
            for stockwerk_id, rechtecke in daten["grundrisse"].items():
                sichtbar = [
                    rechteck
                    for rechteck in rechtecke
                    if rechteck["raum_id"] in raeume
                    or rechteck["raum_id"] is None
                ]

                if any(
                    rechteck["raum_id"] is not None
                    for rechteck in sichtbar
                ):
                    grundrisse[stockwerk_id] = sichtbar

        ergebnis = {
            "rechte": rechte.als_dict(),
            "revision": daten["revision"],
            "raeume": sorted(
                raeume.values(),
                key=lambda raum: (
                    raum["reihenfolge"],
                    raum["name"].casefold(),
                ),
            ),
            "funktionen": daten["funktionen"],
            "grundrisse": grundrisse,
            "raster_cm": RASTER_CM,
            "eingeschraenkt": self.speicher.eingeschraenkt,
        }

        if rechte.verwaltung:
            daten["raeume"] = self.konfigurationsraeume()
            ergebnis["einstellungen"] = daten
            ergebnis["stockwerke"] = [
                {
                    "id": stockwerk.floor_id,
                    "name": stockwerk.name,
                    "ebene": stockwerk.level,
                }
                for stockwerk in self._stockwerke.async_list_floors()
            ]
            ergebnis["bereiche"] = [
                {
                    "id": bereich.id,
                    "name": bereich.name,
                    "stockwerk_id": bereich.floor_id,
                    "typ": typ_erraten(bereich.name),
                }
                for bereich in self._bereiche.async_list_areas()
            ]

        return ergebnis

    @callback
    def referenzen_pruefen(
        self,
        daten: dict[str, Any],
    ) -> None:
        """Reject unknown area and floor references."""

        for raum in daten["raeume"]:
            if self._bereiche.async_get_area(
                raum["bereich_id"]
            ) is None:
                raise ValueError("Unbekannter HA-Bereich.")

            stockwerk_id = raum["stockwerk_id"]

            if (
                stockwerk_id is not None
                and self._stockwerke.async_get_floor(
                    stockwerk_id
                ) is None
            ):
                raise ValueError("Unbekanntes HA-Stockwerk.")

        for stockwerk_id in daten["grundrisse"]:
            if (
                stockwerk_id != OHNE_STOCKWERK
                and self._stockwerke.async_get_floor(
                    stockwerk_id
                ) is None
            ):
                raise ValueError("Unbekanntes HA-Stockwerk.")
