"""Sidebar panel and static frontend resources."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN

PANEL_PFAD = "mein-haus"
PANEL_ELEMENT = "haus-macht-mit-panel"

FRONTEND_VERSION = "1.1.2"
FRONTEND_DATEI = f"mein-haus-{FRONTEND_VERSION}.js"

STATIK_PFAD = f"/{DOMAIN}/frontend"
MODUL_URL = f"{STATIK_PFAD}/{FRONTEND_DATEI}"

FRONTEND_ORDNER = Path(__file__).parent / "frontend"


async def async_panel_anmelden(hass: HomeAssistant) -> None:
    """Register static resources once and the panel per entry."""

    daten = hass.data.setdefault(DOMAIN, {})

    if daten.get("panel_angemeldet"):
        return

    if not daten.get("statik_angemeldet"):
        datei = FRONTEND_ORDNER / FRONTEND_DATEI

        if not await hass.async_add_executor_job(datei.is_file):
            raise HomeAssistantError(
                f"Frontend-Datei fehlt: {FRONTEND_DATEI}"
            )

        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    STATIK_PFAD,
                    str(FRONTEND_ORDNER),
                    cache_headers=True,
                )
            ]
        )

        daten["statik_angemeldet"] = True

    await panel_custom.async_register_panel(
        hass,
        webcomponent_name=PANEL_ELEMENT,
        frontend_url_path=PANEL_PFAD,
        sidebar_title="Mein Haus",
        sidebar_icon="mdi:home-heart",
        module_url=MODUL_URL,
        embed_iframe=False,
        require_admin=False,
        config={
            "domain": DOMAIN,
            "version": FRONTEND_VERSION,
        },
    )

    daten["panel_angemeldet"] = True


@callback
def panel_abmelden(hass: HomeAssistant) -> None:
    """Remove only the panel registered by this integration."""

    daten = hass.data.get(DOMAIN, {})

    if daten.pop("panel_angemeldet", False):
        frontend.async_remove_panel(hass, PANEL_PFAD)
