"""Runtime management for Haus macht mit."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import config_validation as cv
from homeassistant.setup import async_setup_component

from .anschluss import gestartet
from .const import DOMAIN
from .haus import Haus
from .panel import async_panel_anmelden, panel_abmelden
from .schnittstelle import Schnittstelle, befehle_anmelden
from .speicher import Speicher, SpeicherFehler

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


@dataclass(slots=True)
class Laufzeitdaten:
    """Runtime data owned by one config entry."""

    speicher: Speicher
    haus: Haus
    schnittstelle: Schnittstelle
    # Packages which depend on the house stop before it.
    vor_ende: list[Callable[[], Awaitable[None]]] = field(default_factory=list)


type HausEintrag = ConfigEntry[Laufzeitdaten]


async def async_setup(
    hass: HomeAssistant,
    config: dict[str, Any],
) -> bool:
    """Initialize integration-wide resources."""

    daten = hass.data.setdefault(DOMAIN, {})

    if not daten.get("befehle_angemeldet"):
        befehle_anmelden(hass)
        daten["befehle_angemeldet"] = True

    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HausEintrag,
) -> bool:
    """Set up a config entry."""

    daten = hass.data.setdefault(DOMAIN, {})

    if daten.get("laufzeit") is not None:
        raise ConfigEntryError("Es ist bereits ein Haus eingerichtet.")

    if not daten.get("befehle_angemeldet"):
        befehle_anmelden(hass)
        daten["befehle_angemeldet"] = True

    if not await async_setup_component(hass, "frontend", {}):
        raise ConfigEntryError("Frontend konnte nicht geladen werden.")

    if not await async_setup_component(hass, "panel_custom", {}):
        raise ConfigEntryError("Custom Panel konnte nicht geladen werden.")

    speicher = Speicher(hass, entry.entry_id)

    try:
        await speicher.async_laden()
    except SpeicherFehler as err:
        raise ConfigEntryError(
            "Der Hausspeicher ist ungültig. "
            "Die vorhandenen Daten wurden nicht überschrieben."
        ) from err

    haus = Haus(hass, speicher)
    schnittstelle = Schnittstelle(hass, haus, speicher)

    laufzeit = Laufzeitdaten(
        speicher=speicher,
        haus=haus,
        schnittstelle=schnittstelle,
    )

    entry.runtime_data = laufzeit

    try:
        haus.starten()
        schnittstelle.starten()
        await async_panel_anmelden(hass)
        daten["laufzeit"] = laufzeit

    except BaseException:
        schnittstelle.beenden()
        haus.beenden()
        await speicher.async_beenden()
        raise

    gestartet(hass)

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: HausEintrag,
) -> bool:
    """Unload a config entry and flush pending changes."""

    laufzeit = entry.runtime_data
    daten = hass.data[DOMAIN]

    if daten.get("laufzeit") is not laufzeit:
        return True

    for funktion in tuple(laufzeit.vor_ende):
        try:
            await funktion()
        except Exception:
            _LOGGER.exception("Ein Paket ließ sich nicht sauber beenden")

    laufzeit.vor_ende.clear()
    daten.pop("laufzeit", None)
    daten.pop("lauf", None)

    laufzeit.schnittstelle.beenden()
    laufzeit.haus.beenden()

    panel_abmelden(hass)

    await laufzeit.speicher.async_beenden()

    return True


async def async_remove_entry(
    hass: HomeAssistant,
    entry: HausEintrag,
) -> None:
    """Delete stored household settings with the entry."""

    await Speicher(hass, entry.entry_id).async_entfernen()
