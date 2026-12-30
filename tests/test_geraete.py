"""Test the planner inventory."""

import json

import pytest
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_FRIENDLY_NAME,
    ATTR_UNIT_OF_MEASUREMENT,
    EntityCategory,
    __version__,
)
from homeassistant.core import HomeAssistant, ServiceCall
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
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.haus_macht_mit.const import DOMAIN
from custom_components.haus_macht_mit.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.haus_macht_mit.geraete import (
    BEREICHE,
    geraeteliste,
    zaehlen,
)


@pytest.fixture
def config_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Register a source integration."""
    entry = MockConfigEntry(domain="test")
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def device(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
) -> dr.DeviceEntry:
    """Create a device with private identifiers."""
    return dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={("test", "PRIVATE_DEVICE_IDENTIFIER")},
        connections={("mac", "AA:BB:CC:DD:EE:FF")},
        name="Steckdose",
        model="Plug Mini",
        serial_number="PRIVATE_SERIAL_982734",
    )


async def test_area_inheritance_and_override(
    hass: HomeAssistant,
    device: dr.DeviceEntry,
) -> None:
    """Prefer the entity area over the device area."""
    areas = ar.async_get(hass)
    floors = fr.async_get(hass)
    devices = dr.async_get(hass)
    entities = er.async_get(hass)

    floor = floors.async_create("Erdgeschoss")
    kitchen = areas.async_create("Küche")
    office = areas.async_create("Büro")
    areas.async_create("Unbenutzt")
    areas.async_update(kitchen.id, floor_id=floor.floor_id)
    devices.async_update_device(device.id, area_id=kitchen.id)

    inherited = entities.async_get_or_create(
        "switch",
        "test",
        "inherited",
        suggested_object_id="kaffee",
        device_id=device.id,
    )
    overridden = entities.async_get_or_create(
        "light",
        "test",
        "overridden",
        suggested_object_id="schreibtisch",
        device_id=device.id,
        original_name="Licht",
        has_entity_name=True,
    )
    entities.async_update_entity(overridden.entity_id, area_id=office.id)

    result = geraeteliste(hass, ["licht", "schalter"])
    items = {item["id"]: item for item in result["geraete"]}

    assert items[inherited.entity_id]["raum"] == kitchen.id
    assert items[overridden.entity_id]["raum"] == office.id
    assert result["raeume"] == [
        {"id": office.id, "name": "Büro", "etage": ""},
        {"id": kitchen.id, "name": "Küche", "etage": "Erdgeschoss"},
    ]

    result = geraeteliste(hass, ["licht"])
    assert result["raeume"] == [
        {"id": office.id, "name": "Büro", "etage": ""},
    ]


async def test_child_device(
    hass: HomeAssistant,
    device: dr.DeviceEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A child device takes room and model from its parent."""
    room = ar.async_get(hass).async_create("Werkstatt")
    office = ar.async_get(hass).async_create("Arbeitszimmer")
    registry = dr.async_get(hass)
    registry.async_update_device(device.id, area_id=room.id)
    ids = {}
    for number, area in ((1, None), (2, office.id)):
        child = registry.async_get_or_create_child(
            config_entry_id=device.config_entry_id,
            identifiers={("test", f"channel-{number}")},
            name=f"Kanal {number}",
            parent_device_id=device.id,
        )
        if area:
            registry.async_update_child_device(child.id, area_id=area)
        ids[number] = er.async_get(hass).async_get_or_create(
            "switch",
            "test",
            f"channel-{number}",
            suggested_object_id=f"kanal_{number}",
            device_id=child.id,
        ).entity_id

    items = {
        item["id"]: item for item in geraeteliste(hass, ["schalter"])["geraete"]
    }

    assert items[ids[1]]["raum"] == room.id
    assert items[ids[1]]["geraet"] == "Kanal 1"
    assert items[ids[1]]["modell"] == "Plug Mini"
    assert items[ids[2]]["raum"] == office.id
    assert "ChildDeviceEntry" not in caplog.text


async def test_user_name(
    hass: HomeAssistant,
    device: dr.DeviceEntry,
) -> None:
    """Prefer user-defined entity and device names."""
    dr.async_get(hass).async_update_device(
        device.id,
        name_by_user="Kaffeemaschine",
    )
    registry = er.async_get(hass)
    entry = registry.async_get_or_create(
        "switch",
        "test",
        "renamed",
        suggested_object_id="kaffee",
        device_id=device.id,
        original_name="Schalter",
        has_entity_name=True,
    )
    registry.async_update_entity(entry.entity_id, name="Morgenkaffee")
    hass.states.async_set(
        entry.entity_id,
        "on",
        {
            ATTR_FRIENDLY_NAME: "Alter Name",
            ATTR_UNIT_OF_MEASUREMENT: "W",
        },
    )

    assert geraeteliste(hass, ["schalter"])["geraete"] == [
        {
            "id": entry.entity_id,
            "name": "Morgenkaffee",
            "raum": "",
            "klasse": "",
            "einheit": "",
            "geraet": "Kaffeemaschine",
            "modell": "Plug Mini",
        }
    ]


async def test_display_name(
    hass: HomeAssistant,
    device: dr.DeviceEntry,
) -> None:
    """Use the displayed name without duplicating the device name."""
    entry = er.async_get(hass).async_get_or_create(
        "sensor",
        "test",
        "power",
        suggested_object_id="leistung",
        device_id=device.id,
        original_name="Leistung",
        original_device_class="power",
        has_entity_name=True,
    )

    result = geraeteliste(hass, ["messwerte"])
    assert result["geraete"][0]["name"] == "Steckdose Leistung"

    hass.states.async_set(
        entry.entity_id,
        "42.7",
        {
            ATTR_FRIENDLY_NAME: "Steckdose Wirkleistung",
            ATTR_UNIT_OF_MEASUREMENT: "W",
        },
    )

    item = geraeteliste(hass, ["messwerte"])["geraete"][0]
    assert item["name"] == "Steckdose Wirkleistung"
    assert item["einheit"] == "W"


@pytest.mark.parametrize(
    "options",
    [
        {"hidden_by": er.RegistryEntryHider.USER},
        {"disabled_by": er.RegistryEntryDisabler.USER},
        {"entity_category": EntityCategory.CONFIG},
        {"entity_category": EntityCategory.DIAGNOSTIC},
    ],
)
async def test_excluded_registry_entries(
    hass: HomeAssistant,
    options: dict,
) -> None:
    """Exclude filtered entries even when a state exists."""
    entry = er.async_get(hass).async_get_or_create(
        "sensor",
        "test",
        "filtered",
        suggested_object_id="filtered",
        original_device_class="temperature",
        **options,
    )
    hass.states.async_set(
        entry.entity_id,
        "21.4",
        {ATTR_DEVICE_CLASS: "temperature"},
    )

    assert geraeteliste(hass, ["messwerte"])["geraete"] == []
    assert zaehlen(hass)["messwerte"] == 0


@pytest.mark.parametrize(
    "category",
    [EntityCategory.CONFIG, EntityCategory.DIAGNOSTIC],
)
async def test_battery_exception(
    hass: HomeAssistant,
    category: EntityCategory,
) -> None:
    """Include battery sensors regardless of entity category."""
    entry = er.async_get(hass).async_get_or_create(
        "sensor",
        "test",
        "battery",
        suggested_object_id="batterie",
        original_device_class="battery",
        entity_category=category,
    )
    hass.states.async_set(
        entry.entity_id,
        "83",
        {ATTR_UNIT_OF_MEASUREMENT: "%"},
    )

    items = geraeteliste(hass, ["messwerte"])["geraete"]
    assert len(items) == 1
    assert items[0]["klasse"] == "battery"
    assert items[0]["einheit"] == "%"
    assert zaehlen(hass)["messwerte"] == 1


async def test_hidden_battery(hass: HomeAssistant) -> None:
    """Keep hidden battery sensors excluded."""
    er.async_get(hass).async_get_or_create(
        "sensor",
        "test",
        "hidden_battery",
        original_device_class="battery",
        entity_category=EntityCategory.DIAGNOSTIC,
        hidden_by=er.RegistryEntryHider.USER,
    )

    assert geraeteliste(hass, ["messwerte"])["geraete"] == []


async def test_own_integration(hass: HomeAssistant) -> None:
    """Exclude entities provided by this integration."""
    entry = er.async_get(hass).async_get_or_create(
        "switch",
        DOMAIN,
        "internal",
        suggested_object_id="intern",
    )
    hass.states.async_set(entry.entity_id, "on")

    assert geraeteliste(hass, ["schalter"])["geraete"] == []
    assert zaehlen(hass)["schalter"] == 0


async def test_state_only_entities(hass: HomeAssistant) -> None:
    """Include unregistered entities without assigning an area."""
    hass.states.async_set(
        "light.flur",
        "off",
        {ATTR_FRIENDLY_NAME: "Flurlicht", "area_id": "private_area"},
    )
    hass.states.async_set("switch.pumpe", "on")

    result = geraeteliste(hass, ["licht", "schalter"])

    assert result["raeume"] == []
    assert result["geraete"] == [
        {
            "id": "light.flur",
            "name": "Flurlicht",
            "raum": "",
            "klasse": "",
            "einheit": "",
            "geraet": "",
            "modell": "",
        },
        {
            "id": "switch.pumpe",
            "name": "switch.pumpe",
            "raum": "",
            "klasse": "",
            "einheit": "",
            "geraet": "",
            "modell": "",
        },
    ]


@pytest.mark.parametrize(
    "device_class",
    [
        "power",
        "energy",
        "temperature",
        "humidity",
        "illuminance",
        "battery",
        "moisture",
    ],
)
async def test_allowed_sensor_classes(
    hass: HomeAssistant,
    device_class: str,
) -> None:
    """Include supported measurement classes."""
    hass.states.async_set(
        "sensor.messung",
        "18",
        {ATTR_DEVICE_CLASS: device_class},
    )

    items = geraeteliste(hass, ["messwerte"])["geraete"]
    assert len(items) == 1
    assert items[0]["klasse"] == device_class


@pytest.mark.parametrize("device_class", [None, "timestamp", "voltage", "signal_strength"])
async def test_unsupported_sensor_classes(
    hass: HomeAssistant,
    device_class: str | None,
) -> None:
    """Exclude sensors without an allowed device class."""
    attributes = {ATTR_DEVICE_CLASS: device_class} if device_class else {}
    hass.states.async_set("sensor.intern", "123", attributes)

    assert geraeteliste(hass, ["messwerte"])["geraete"] == []
    assert zaehlen(hass)["messwerte"] == 0


async def test_device_class_override(hass: HomeAssistant) -> None:
    """Prefer the registry override over the original class."""
    registry = er.async_get(hass)
    entry = registry.async_get_or_create(
        "sensor",
        "test",
        "override",
        original_device_class="power",
    )
    registry.async_update_entity(entry.entity_id, device_class="energy")
    hass.states.async_set(
        entry.entity_id,
        "125",
        {ATTR_DEVICE_CLASS: "power"},
    )

    items = geraeteliste(hass, ["messwerte"])["geraete"]
    assert items[0]["klasse"] == "energy"


async def test_units(hass: HomeAssistant) -> None:
    """Export units only for sensors and numbers."""
    hass.states.async_set(
        "number.sollwert",
        "21",
        {ATTR_UNIT_OF_MEASUREMENT: "°C"},
    )
    hass.states.async_set(
        "climate.heizung",
        "heat",
        {ATTR_UNIT_OF_MEASUREMENT: "°C"},
    )

    items = {
        item["id"]: item
        for item in geraeteliste(hass, ["werte", "heizung"])["geraete"]
    }

    assert items["number.sollwert"]["einheit"] == "°C"
    assert items["climate.heizung"]["einheit"] == ""


async def test_stable_order(hass: HomeAssistant) -> None:
    """Sort names alphabetically and break ties by entity ID."""
    for entity_id, name in (
        ("light.z", "Zulu"),
        ("switch.b", "Alpha"),
        ("light.a", "Alpha"),
        ("light.m", "beta"),
    ):
        hass.states.async_set(entity_id, "on", {ATTR_FRIENDLY_NAME: name})

    first = geraeteliste(hass, ["licht", "schalter"])
    second = geraeteliste(hass, ["schalter", "licht"])

    assert first == second
    assert [item["id"] for item in first["geraete"]] == [
        "light.a",
        "switch.b",
        "light.m",
        "light.z",
    ]


async def test_privacy(
    hass: HomeAssistant,
    device: dr.DeviceEntry,
) -> None:
    """Keep state values and private metadata out of the entire JSON."""
    entry = er.async_get(hass).async_get_or_create(
        "sensor",
        "test",
        "PRIVATE_ENTITY_IDENTIFIER",
        suggested_object_id="leistung",
        device_id=device.id,
        original_device_class="power",
    )
    hass.states.async_set(
        entry.entity_id,
        "918273645.123456",
        {
            ATTR_FRIENDLY_NAME: "Leistung",
            ATTR_UNIT_OF_MEASUREMENT: "W",
            "latitude": 51.123456789,
            "longitude": 8.987654321,
            "address": "PRIVATE_ADDRESS",
            "ip_address": "192.0.2.123",
            "serial_number": "PRIVATE_ATTRIBUTE_SERIAL",
            "access_token": "PRIVATE_ACCESS_TOKEN",
            "user_id": "PRIVATE_USER_ID",
            "history": ["PRIVATE_HISTORY"],
            "entity_picture": "/api/camera_proxy/PRIVATE_CAMERA",
        },
    )

    result = geraeteliste(hass, BEREICHE)
    payload = json.dumps(result, ensure_ascii=False)

    assert set(result) == {
        "art",
        "v",
        "ha",
        "erzeugt",
        "raeume",
        "geraete",
        "handys",
    }
    assert result["art"] == "das-haus-macht-mit-geraete"
    assert result["v"] == 1
    assert result["ha"] == __version__
    assert result["erzeugt"] == dt_util.now().date().isoformat()
    assert len(result["geraete"]) == 1
    assert set(result["geraete"][0]) == {
        "id",
        "name",
        "raum",
        "klasse",
        "einheit",
        "geraet",
        "modell",
    }

    for forbidden in (
        "918273645.123456",
        "51.123456789",
        "8.987654321",
        "192.0.2.123",
        "AA:BB:CC:DD:EE:FF",
        "PRIVATE_SERIAL_982734",
        "PRIVATE_DEVICE_IDENTIFIER",
        "PRIVATE_ENTITY_IDENTIFIER",
        "PRIVATE_ATTRIBUTE_SERIAL",
        "PRIVATE_ADDRESS",
        "PRIVATE_ACCESS_TOKEN",
        "PRIVATE_USER_ID",
        "PRIVATE_HISTORY",
        "PRIVATE_CAMERA",
    ):
        assert forbidden not in payload


async def test_mobile_services(hass: HomeAssistant) -> None:
    """Include only selected mobile notification services."""

    async def notify(call: ServiceCall) -> None:
        pytest.fail("The inventory must never call notification services")

    for service in ("mobile_app_zwei", "mobile_app_eins", "telegram", "notify"):
        hass.services.async_register("notify", service, notify)

    hass.services.async_register("test", "mobile_app_fremd", notify)

    assert geraeteliste(hass, ["licht"])["handys"] == []
    assert geraeteliste(hass, ["handys"])["handys"] == [
        "notify.mobile_app_eins",
        "notify.mobile_app_zwei",
    ]
    assert zaehlen(hass)["handys"] == 2


async def test_counts(hass: HomeAssistant) -> None:
    """Count all groups using the export filters."""
    for entity_id in (
        "light.lampe",
        "switch.pumpe",
        "cover.fenster",
        "climate.heizung",
        "binary_sensor.tuer",
        "event.taster",
        "scene.abend",
        "person.beispiel",
        "calendar.termine",
        "weather.haus",
        "number.sollwert",
        "sensor.ignoriert",
        "camera.ignoriert",
    ):
        hass.states.async_set(entity_id, "unknown")

    hass.states.async_set(
        "sensor.temperatur",
        "21",
        {ATTR_DEVICE_CLASS: "temperature"},
    )

    counts = zaehlen(hass)

    assert list(counts) == list(BEREICHE)
    assert counts == {
        "licht": 1,
        "schalter": 1,
        "rollladen": 1,
        "heizung": 1,
        "melder": 1,
        "taster": 1,
        "messwerte": 1,
        "szenen": 1,
        "personen": 1,
        "kalender": 2,
        "werte": 1,
        "weitere": 0,
        "handys": 0,
    }


async def test_text_limit(hass: HomeAssistant) -> None:
    """Limit exported text to 150 characters."""
    hass.states.async_set(
        "number.lang",
        "23",
        {
            ATTR_FRIENDLY_NAME: "A" * 200,
            ATTR_UNIT_OF_MEASUREMENT: "B" * 200,
        },
    )

    item = geraeteliste(hass, ["werte"])["geraete"][0]

    assert item["name"] == "A" * 150
    assert item["einheit"] == "B" * 150


async def test_device_limit(hass: HomeAssistant) -> None:
    """Apply the export limit after sorting."""
    for index in reversed(range(5001)):
        hass.states.async_set(f"light.lampe_{index:04d}", "off")

    result = geraeteliste(hass, ["licht"])

    assert len(result["geraete"]) == 5000
    assert result["geraete"][0]["id"] == "light.lampe_0000"
    assert result["geraete"][-1]["id"] == "light.lampe_4999"
    assert zaehlen(hass)["licht"] == 5001


async def test_empty_selection(hass: HomeAssistant) -> None:
    """Return an empty inventory when no group is selected."""
    hass.states.async_set("light.lampe", "on")

    result = geraeteliste(hass, [])

    assert result["geraete"] == []
    assert result["raeume"] == []
    assert result["handys"] == []


async def test_diagnostics(hass: HomeAssistant) -> None:
    """Return counts only, so the file can be posted in public."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"access_token": "PRIVATE_CONFIG_TOKEN"},
        options={"username": "PRIVATE_CONFIG_USER"},
    )
    entry.add_to_hass(hass)

    hass.states.async_set(
        "person.privat",
        "PRIVATE_LOCATION",
        {
            ATTR_FRIENDLY_NAME: "PRIVATE_PERSON_NAME",
            "user_id": "PRIVATE_PERSON_USER",
            "latitude": 51.123456789,
        },
    )
    hass.states.async_set("light.flur", "PRIVATE_LIGHT_STATE")
    hass.states.async_set("calendar.termine", "PRIVATE_CALENDAR_STATE")

    async def notify(call: ServiceCall) -> None:
        pytest.fail("Diagnostics must never send notifications")

    hass.services.async_register("notify", "mobile_app_tablet", notify)

    result = await async_get_config_entry_diagnostics(hass, entry)

    assert result == {"entities_per_group": zaehlen(hass)}
    assert result["entities_per_group"]["licht"] == 1

    payload = json.dumps(result, ensure_ascii=False)
    for geheim in ("PRIVATE_", "flur", "termine", "privat", "tablet", "51.1"):
        assert geheim not in payload
