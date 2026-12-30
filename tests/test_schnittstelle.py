"""Subscription lifecycle and WebSocket tests."""

from __future__ import annotations

import asyncio
from unittest.mock import Mock

import pytest

from custom_components.haus_macht_mit.const import DOMAIN


def verbindung():
    connection = Mock()

    connection.user.id = "c" * 32
    connection.user.is_admin = False
    connection.user.is_active = True
    connection.user.permissions.check_entity.return_value = True

    connection.subscriptions = {}

    return connection


async def naechstes_ereignis(connection):
    schleife = asyncio.get_running_loop()
    ergebnis = schleife.create_future()

    def empfangen(nachricht):
        if not ergebnis.done():
            ergebnis.set_result(nachricht)

    connection.send_message.side_effect = empfangen

    return await asyncio.wait_for(ergebnis, timeout=2)


async def test_abo_buendelt_aenderungen(
    hass,
    laufzeit,
    modell,
):
    connection = verbindung()

    laufzeit.schnittstelle.abonnieren(connection, 11)

    connection.send_result.assert_called_once_with(11)

    start = await naechstes_ereignis(connection)

    assert start["event"]["art"] == "vollstaendig"

    connection.send_message.reset_mock()

    for helligkeit in range(10, 100):
        hass.states.async_set(
            modell["licht_links"],
            "on",
            {"brightness": helligkeit},
        )

    await hass.async_block_till_done()

    nachricht = await naechstes_ereignis(connection)

    assert nachricht["id"] == 11
    assert nachricht["event"]["art"] == "aenderungen"

    entitaeten = nachricht["event"]["entitaeten"]

    assert len(entitaeten) == 1
    assert entitaeten[0]["attribute"]["brightness"] == 99

    assert connection.send_message.call_count == 1

    connection.subscriptions.pop(11)()

    assert not laufzeit.schnittstelle._abos


async def test_abmeldung_verwirft_timer(
    hass,
    laufzeit,
    modell,
):
    connection = verbindung()

    laufzeit.schnittstelle.abonnieren(connection, 12)

    hass.states.async_set(
        modell["licht_links"],
        "on",
    )

    await hass.async_block_till_done()

    connection.subscriptions.pop(12)()

    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.35):
            await naechstes_ereignis(connection)

    connection.send_message.assert_not_called()


async def test_abo_entzieht_raeume(
    hass,
    laufzeit,
    modell,
):
    connection = verbindung()

    laufzeit.schnittstelle.abonnieren(connection, 13)

    await naechstes_ereignis(connection)

    hass.states.async_set(
        modell["licht_rechts"],
        "on",
    )

    daten = laufzeit.speicher.daten
    daten["raeume"] = laufzeit.haus.konfigurationsraeume()

    daten["personen"][connection.user.id] = {
        "rolle": "kind",
        "raeume": [modell["links"]],
    }

    await laufzeit.speicher.async_ersetzen(daten, 0)

    nachricht = await naechstes_ereignis(connection)

    ereignis = nachricht["event"]

    assert ereignis["art"] == "vollstaendig"

    assert [
        raum["id"]
        for raum in ereignis["daten"]["raeume"]
    ] == [modell["links"]]

    assert modell["licht_rechts"] not in str(ereignis)

    connection.subscriptions.pop(13)()


async def test_abo_ignoriert_fremde_entitaeten(
    hass,
    laufzeit,
    modell,
):
    connection = verbindung()

    daten = laufzeit.speicher.daten
    daten["raeume"] = laufzeit.haus.konfigurationsraeume()

    daten["personen"][connection.user.id] = {
        "rolle": "kind",
        "raeume": [modell["links"]],
    }

    await laufzeit.speicher.async_ersetzen(daten, 0)

    laufzeit.schnittstelle.abonnieren(connection, 14)

    await naechstes_ereignis(connection)

    connection.send_message.reset_mock()

    hass.states.async_set(
        modell["licht_rechts"],
        "on",
    )

    await hass.async_block_till_done()

    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.35):
            await naechstes_ereignis(connection)

    connection.send_message.assert_not_called()

    connection.subscriptions.pop(14)()


async def test_entladen_entfernt_abos(
    hass,
    laufzeit,
):
    connection = verbindung()

    laufzeit.schnittstelle.abonnieren(connection, 15)

    laufzeit.schnittstelle.beenden()

    assert connection.subscriptions == {}
    assert not laufzeit.schnittstelle._abos

    connection.send_message.assert_called_once()
    assert connection.send_message.call_args.args[0]["event"] == {
        "art": "ende"
    }


async def test_websocket_start(
    hass,
    laufzeit,
    hass_ws_client,
):
    client = await hass_ws_client(hass)

    await client.send_json({
        "id": 1,
        "type": f"{DOMAIN}/start",
    })

    antwort = await client.receive_json()

    assert antwort["success"] is True

    daten = antwort["result"]

    assert "version" in daten
    assert "rechte" in daten
    assert "raeume" in daten
    assert "funktionen" in daten


async def test_websocket_verbietet_freie_dienste(
    hass,
    laufzeit,
    hass_ws_client,
    modell,
):
    client = await hass_ws_client(hass)

    await client.send_json({
        "id": 1,
        "type": f"{DOMAIN}/aktion",
        "aktion": "lock.unlock",
        "entity_id": modell["licht_links"],
    })

    antwort = await client.receive_json()

    assert antwort["success"] is False


async def test_websocket_abo_und_abmeldung(
    hass,
    laufzeit,
    hass_ws_client,
):
    client = await hass_ws_client(hass)

    await client.send_json({
        "id": 1,
        "type": f"{DOMAIN}/abo",
    })

    antwort = await client.receive_json()

    assert antwort["success"] is True

    ereignis = await client.receive_json()

    assert ereignis["type"] == "event"
    assert ereignis["event"]["art"] == "vollstaendig"

    await client.send_json({
        "id": 2,
        "type": "unsubscribe_events",
        "subscription": 1,
    })

    antwort = await client.receive_json()

    assert antwort["success"] is True

    await hass.async_block_till_done()

    assert not laufzeit.schnittstelle._abos
