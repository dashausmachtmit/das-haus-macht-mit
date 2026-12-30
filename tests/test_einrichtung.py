"""Integration lifecycle tests."""

from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.haus_macht_mit.const import DOMAIN
from custom_components.haus_macht_mit.panel import (
    MODUL_URL,
    PANEL_PFAD,
    async_panel_anmelden,
    panel_abmelden,
)


async def test_laden_entladen_neuladen(
    hass: HomeAssistant,
    eintrag,
    panel_mock,
):
    anmelden, abmelden = panel_mock

    with patch(
        "custom_components.haus_macht_mit.befehle_anmelden"
    ) as befehle:
        assert await hass.config_entries.async_setup(
            eintrag.entry_id
        )

        await hass.async_block_till_done()

        assert eintrag.state is ConfigEntryState.LOADED

        erste_laufzeit = eintrag.runtime_data

        assert hass.data[DOMAIN]["laufzeit"] is erste_laufzeit

        assert await hass.config_entries.async_unload(
            eintrag.entry_id
        )

        await hass.async_block_till_done()

        assert eintrag.state is ConfigEntryState.NOT_LOADED
        assert "laufzeit" not in hass.data[DOMAIN]

        assert await hass.config_entries.async_setup(
            eintrag.entry_id
        )

        await hass.async_block_till_done()

        assert eintrag.runtime_data is not erste_laufzeit
        assert anmelden.await_count == 2
        assert abmelden.call_count == 1
        assert befehle.call_count == 1

        assert await hass.config_entries.async_unload(
            eintrag.entry_id
        )


async def test_panel_nur_einmal(
    hass: HomeAssistant,
    monkeypatch,
):
    http = AsyncMock()
    monkeypatch.setattr(hass, "http", http, raising=False)

    with (
        patch(
            "custom_components.haus_macht_mit.panel.Path.is_file",
            return_value=True,
        ),
        patch(
            "custom_components.haus_macht_mit.panel."
            "panel_custom.async_register_panel",
            new_callable=AsyncMock,
        ) as anmelden,
        patch(
            "custom_components.haus_macht_mit.panel."
            "frontend.async_remove_panel"
        ) as abmelden,
    ):
        await async_panel_anmelden(hass)
        await async_panel_anmelden(hass)

        assert anmelden.await_count == 1
        assert http.async_register_static_paths.await_count == 1

        argumente = anmelden.await_args.kwargs

        assert argumente["require_admin"] is False
        assert argumente["module_url"] == MODUL_URL
        assert argumente["sidebar_title"] == "Mein Haus"

        panel_abmelden(hass)
        panel_abmelden(hass)

        abmelden.assert_called_once_with(hass, PANEL_PFAD)

        await async_panel_anmelden(hass)

        assert anmelden.await_count == 2
        assert http.async_register_static_paths.await_count == 1


async def test_defekter_speicher_verhindert_setup(
    hass: HomeAssistant,
    eintrag,
    panel_mock,
    hass_storage,
):
    hass_storage[f"{DOMAIN}.{eintrag.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.{eintrag.entry_id}",
        "data": {"version": 999},
    }

    assert not await hass.config_entries.async_setup(eintrag.entry_id)

    await hass.async_block_till_done()

    assert eintrag.state is ConfigEntryState.SETUP_ERROR
    assert "laufzeit" not in hass.data.get(DOMAIN, {})
    assert hass_storage[f"{DOMAIN}.{eintrag.entry_id}"]["data"] == {
        "version": 999
    }


async def test_loeschen_entfernt_speicher(
    hass: HomeAssistant,
    eintrag,
    laufzeit,
    hass_storage,
):
    await laufzeit.speicher.async_ersetzen(laufzeit.speicher.daten, 0)
    await hass.config_entries.async_unload(eintrag.entry_id)

    assert laufzeit.speicher.schluessel in hass_storage

    await hass.config_entries.async_remove(eintrag.entry_id)

    assert laufzeit.speicher.schluessel not in hass_storage
