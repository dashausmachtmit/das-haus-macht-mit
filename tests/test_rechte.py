"""Authorization and service allowlist tests."""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.auth.permissions.const import (
    POLICY_CONTROL,
    POLICY_READ,
)
from homeassistant.exceptions import Unauthorized

from custom_components.haus_macht_mit.rechte import ermitteln
from custom_components.haus_macht_mit.schnittstelle import (
    AKTIONEN,
    AktionFehler,
    _dienst_daten,
)
from custom_components.haus_macht_mit.speicher import standarddaten


def benutzer(admin=False):
    person = Mock()
    person.id = "a" * 32
    person.is_admin = admin
    person.is_active = True
    person.permissions.check_entity.return_value = True
    return person


def test_standardrollen():
    daten = standarddaten()

    assert ermitteln(benutzer(True), daten).verwaltung
    assert ermitteln(benutzer(), daten).rolle == "erwachsen"
    assert not ermitteln(benutzer(), daten).verwaltung


def test_rolle_eskaliert_keine_ha_rechte():
    person = benutzer()

    daten = standarddaten()
    daten["personen"][person.id] = {
        "rolle": "verwaltung",
        "raeume": [],
    }

    assert not ermitteln(person, daten).verwaltung


async def test_kind_darf_nur_eigenen_raum(
    hass,
    laufzeit,
    modell,
):
    kind = benutzer()

    daten = laufzeit.speicher.daten
    daten["raeume"] = laufzeit.haus.konfigurationsraeume()

    daten["personen"][kind.id] = {
        "rolle": "kind",
        "raeume": [modell["links"]],
    }

    await laufzeit.speicher.async_ersetzen(daten, 0)

    start = laufzeit.schnittstelle.startdaten(kind)

    assert [raum["id"] for raum in start["raeume"]] == [
        modell["links"]
    ]

    assert "einstellungen" not in start

    with patch(
        "homeassistant.core.ServiceRegistry.async_call",
        new_callable=AsyncMock,
    ) as dienst:
        with pytest.raises(Unauthorized):
            await laufzeit.schnittstelle.async_aktion(
                kind,
                {
                    "aktion": "licht_an",
                    "entity_id": modell["licht_rechts"],
                },
            )

        dienst.assert_not_awaited()

        await laufzeit.schnittstelle.async_aktion(
            kind,
            {
                "aktion": "licht_an",
                "entity_id": modell["licht_links"],
            },
        )

        dienst.assert_awaited_once()

        assert dienst.await_args.args == ("light", "turn_on")
        assert dienst.await_args.kwargs["target"] == {
            "entity_id": modell["licht_links"]
        }

        assert (
            dienst.await_args.kwargs["context"].user_id
            == kind.id
        )


async def test_nicht_admin_darf_nicht_speichern(laufzeit):
    with pytest.raises(Unauthorized):
        await laufzeit.schnittstelle.async_speichern(
            benutzer(),
            standarddaten(),
        )


async def test_entitaet_ausserhalb_des_modells(
    hass,
    laufzeit,
):
    hass.states.async_set("light.fremd", "off")

    with patch(
        "homeassistant.core.ServiceRegistry.async_call",
        new_callable=AsyncMock,
    ) as dienst:
        with pytest.raises(Unauthorized):
            await laufzeit.schnittstelle.async_aktion(
                benutzer(True),
                {
                    "aktion": "licht_an",
                    "entity_id": "light.fremd",
                },
            )

        dienst.assert_not_awaited()


async def test_ha_rechte_werden_beachtet(
    laufzeit,
    modell,
):
    person = benutzer()

    person.permissions.check_entity.side_effect = (
        lambda entity_id, recht: recht == POLICY_READ
    )

    eintrag = laufzeit.haus.eintrag_fuer(
        person,
        modell["licht_links"],
    )

    assert eintrag is not None
    assert eintrag["steuerbar"] is False

    with pytest.raises(Unauthorized):
        await laufzeit.schnittstelle.async_aktion(
            person,
            {
                "aktion": "licht_an",
                "entity_id": modell["licht_links"],
            },
        )

    person.permissions.check_entity.side_effect = (
        lambda entity_id, recht: recht == POLICY_CONTROL
    )

    assert laufzeit.haus.eintrag_fuer(
        person,
        modell["licht_links"],
    ) is None


async def test_keine_fremde_aktionsart(
    laufzeit,
    modell,
):
    with pytest.raises(Unauthorized):
        await laufzeit.schnittstelle.async_aktion(
            benutzer(True),
            {
                "aktion": "rollladen_auf",
                "entity_id": modell["licht_links"],
            },
        )


def test_keine_schlossdienste():
    assert all(
        domain != "lock"
        for _, domain, _ in AKTIONEN.values()
    )


@pytest.mark.parametrize(
    "wert",
    [-1, 101, True, 50.5, float("nan"), float("inf")],
)
async def test_ungueltige_helligkeit(
    hass,
    laufzeit,
    modell,
    wert,
):
    with pytest.raises(AktionFehler):
        await laufzeit.schnittstelle.async_aktion(
            benutzer(),
            {
                "aktion": "licht_helligkeit",
                "entity_id": modell["licht_links"],
                "wert": wert,
            },
        )


def test_temperaturgrenzen():
    from homeassistant.components.climate import (
        ClimateEntityFeature,
    )
    from homeassistant.core import State

    zustand = State(
        "climate.test",
        "heat",
        {
            "min_temp": 5,
            "max_temp": 30,
            "target_temp_step": 0.5,
            "supported_features": int(
                ClimateEntityFeature.TARGET_TEMPERATURE
            ),
        },
    )

    assert _dienst_daten(
        "heizung_soll",
        {"wert": 21.5},
        zustand,
    ) == {"temperature": 21.5}

    for wert in (4, 31, 21.3, True, float("nan")):
        with pytest.raises(AktionFehler):
            _dienst_daten(
                "heizung_soll",
                {"wert": wert},
                zustand,
            )


def test_verlorene_einstellungen_sperren_alle_ausser_verwaltung():
    daten = standarddaten()

    assert not ermitteln(benutzer(), daten, True).aktiv
    assert not ermitteln(benutzer(), daten, True).darf_raum("zimmer")
    assert ermitteln(benutzer(True), daten, True).verwaltung


async def test_schloss_laesst_sich_nicht_schalten():
    assert not [
        name
        for name, (art, domain, _) in AKTIONEN.items()
        if art == "schloss" or domain == "lock"
    ]
