"""Diagnostics that are safe to post in public."""

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .geraete import zaehlen


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> dict[str, Any]:
    """Return counts only. No names, no entity IDs, no key material."""
    return {"entities_per_group": zaehlen(hass)}
