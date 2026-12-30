"""Registry and state handling tests."""

from unittest.mock import Mock

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.haus_macht_mit.schnittstelle import (
    AktionFehler,
)


def person():
    benutzer = Mock()
    benutzer.id = "b" * 32
    benutzer.is_admin = False
    benutzer.is_active = True
    benutzer.permissions.check_entity.return_value = True
    return benutzer


@pytest.mark.parametrize(
    ("zustand", "erwartet"),
    [
        ("unavailable", "nicht_erreichbar"),
        ("unknown", "unbekannt"),
    ],
)
async def test_unbekannte_zustaende(
    hass,
    laufzeit,
    modell,
    zustand,
    erwartet,
):
    entity_id = modell["licht_links"]

    hass.states.async_set(entity_id, zustand)
    await hass.async_block_till_done()

    daten = laufzeit.haus.eintrag_fuer(
        person(),
        entity_id,
    )

    assert daten["status"] == erwartet
    assert daten["wert"] is None
    assert daten["attribute"] == {}

    with pytest.raises(AktionFehler):
        await laufzeit.schnittstelle.async_aktion(
            person(),
            {
                "aktion": "licht_an",
                "entity_id": entity_id,
            },
        )


async def test_fehlender_zustand(
    hass,
    laufzeit,
    modell,
):
    entity_id = modell["licht_links"]

    hass.states.async_remove(entity_id)

    await hass.async_block_till_done()

    daten = laufzeit.haus.eintrag_fuer(person(), entity_id)

    assert daten["status"] == "nicht_erreichbar"
    assert daten["wert"] is None


async def test_versteckte_entitaet(
    hass,
    laufzeit,
    modell,
):
    register = er.async_get(hass)

    register.async_update_entity(
        modell["licht_links"],
        hidden_by=er.RegistryEntryHider.USER,
    )

    await hass.async_block_till_done()

    assert laufzeit.haus.entitaet(
        modell["licht_links"]
    ) is None


async def test_deaktivierte_entitaet(
    hass,
    laufzeit,
    modell,
):
    register = er.async_get(hass)

    register.async_update_entity(
        modell["licht_links"],
        disabled_by=er.RegistryEntryDisabler.USER,
    )

    await hass.async_block_till_done()

    assert laufzeit.haus.entitaet(
        modell["licht_links"]
    ) is None


async def test_bereichswechsel(
    hass,
    laufzeit,
    modell,
):
    register = er.async_get(hass)

    register.async_update_entity(
        modell["licht_links"],
        area_id=modell["rechts"],
    )

    await hass.async_block_till_done()

    eintrag = laufzeit.haus.entitaet(
        modell["licht_links"]
    )

    assert eintrag.raum_id == modell["rechts"]


async def test_ausgeblendeter_raum(
    laufzeit,
    modell,
):
    daten = laufzeit.speicher.daten
    daten["raeume"] = laufzeit.haus.konfigurationsraeume()

    for raum in daten["raeume"]:
        if raum["id"] == modell["links"]:
            raum["ausgeblendet"] = True

    await laufzeit.speicher.async_ersetzen(daten, 0)

    assert laufzeit.haus.entitaet(
        modell["licht_links"]
    ) is None


async def test_gleiche_namen_im_raum():
    from custom_components.haus_macht_mit.haus import (
        HausEntitaet,
        _unterscheiden,
    )

    def e(kennung, raum="a", name="Luftfeuchtigkeit"):
        return kennung, HausEntitaet(kennung, raum, "feuchte", name)

    ergebnis = _unterscheiden(
        dict([e("s.1"), e("s.2"), e("s.3"), e("s.4", "b"), e("s.5", name="Lampe")]),
        {"s.1": "Thermostat", "s.2": "Fenster", "s.4": "Bad", "s.5": "Shelly"},
    )

    assert [x.name for x in ergebnis.values()] == [
        "Luftfeuchtigkeit (Thermostat)",
        "Luftfeuchtigkeit (Fenster)",
        "Luftfeuchtigkeit",
        "Luftfeuchtigkeit",
        "Lampe",
    ]

    # Nothing to tell them apart: number them, but never onto a taken name.
    ergebnis = _unterscheiden(
        dict([e("l.1", name="Lampe"), e("l.2", name="Lampe"), e("l.3", name="Lampe 2")]),
        {},
    )
    assert [x.name for x in ergebnis.values()] == ["Lampe", "Lampe 3", "Lampe 2"]


@pytest.mark.parametrize(
    ("plattform", "erwartet"), [("hue", "licht"), ("bambu_lab", None)]
)
def test_drucker_ist_kein_raumlicht(plattform, erwartet):
    from custom_components.haus_macht_mit.haus import _art

    eintrag = Mock(entity_id="light.kammer", platform=plattform, device_class=None)

    assert _art(eintrag, None) == erwartet
