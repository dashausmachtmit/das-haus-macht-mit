"""Build a device inventory for the planner."""

import re
from collections import Counter
from collections.abc import Collection
from typing import Any

from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_FRIENDLY_NAME,
    ATTR_UNIT_OF_MEASUREMENT,
    EntityCategory,
    __version__,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr
from homeassistant.util import dt as dt_util

from .const import DOMAIN

BEREICHE: dict[str, tuple[str, ...]] = {
    "licht": ("light",),
    "schalter": ("switch",),
    "rollladen": ("cover",),
    "heizung": ("climate",),
    "melder": ("binary_sensor",),
    "taster": ("event",),
    "messwerte": ("sensor",),
    "szenen": ("scene",),
    "personen": ("person",),
    "kalender": ("calendar", "weather"),
    "werte": ("number",),
    "weitere": (
        "fan",
        "input_boolean",
        "lock",
        "media_player",
        "vacuum",
        "valve",
    ),
    "handys": (),
}

_BEREICH_PRO_DOMAIN = {
    domain: bereich for bereich, domains in BEREICHE.items() for domain in domains
}

_MESSKLASSEN = frozenset(
    {
        "power",
        "energy",
        "temperature",
        "humidity",
        "illuminance",
        "battery",
        "moisture",
    }
)

_KENNUNG = re.compile(r"[a-z_]+\.[a-z0-9_]+")
_MAX_GERAETE = 5000
_MAX_TEXT = 150


def _text(value: object) -> str:
    """Return bounded text without coercing arbitrary objects."""
    return value[:_MAX_TEXT] if isinstance(value, str) else ""


@callback
def _handys(hass: HomeAssistant) -> list[str]:
    """Return mobile notification service IDs."""
    return sorted(
        f"notify.{service}"
        for service in hass.services.async_services().get("notify", {})
        if service.startswith("mobile_app_")
        and len(service) > len("mobile_app_")
        and len(f"notify.{service}") <= _MAX_TEXT
        and _KENNUNG.fullmatch(f"notify.{service}")
    )


@callback
def _entitaeten(
    hass: HomeAssistant,
    bereiche: Collection[str],
) -> list[tuple[str, str, str]]:
    """Return eligible entity IDs, groups and device classes."""
    registry = er.async_get(hass)
    entity_ids = set(registry.entities)
    entity_ids.update(hass.states.async_entity_ids())

    result: list[tuple[str, str, str]] = []

    for entity_id in sorted(entity_ids):
        if len(entity_id) > _MAX_TEXT or not _KENNUNG.fullmatch(entity_id):
            continue

        domain = entity_id.partition(".")[0]
        bereich = _BEREICH_PRO_DOMAIN.get(domain)
        if bereich is None or bereich not in bereiche:
            continue

        entry = registry.async_get(entity_id)
        if entry is not None and (
            entry.disabled_by is not None
            or entry.hidden_by is not None
            or entry.platform == DOMAIN
        ):
            continue

        state = hass.states.get(entity_id)
        attributes = state.attributes if state is not None else {}

        klasse = _text(
            (entry.device_class or entry.original_device_class if entry else None)
            or attributes.get(ATTR_DEVICE_CLASS)
        )

        if domain == "sensor" and klasse not in _MESSKLASSEN:
            continue

        if (
            entry is not None
            and entry.entity_category
            in (EntityCategory.CONFIG, EntityCategory.DIAGNOSTIC)
            and not (domain == "sensor" and klasse == "battery")
        ):
            continue

        result.append((entity_id, bereich, klasse))

    return result


@callback
def geraeteliste(
    hass: HomeAssistant,
    bereiche: Collection[str],
) -> dict[str, Any]:
    """Export selected entity metadata without state values."""
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    areas = ar.async_get(hass)
    floors = fr.async_get(hass)

    raeume: dict[str, dict[str, str]] = {}
    geraete: list[dict[str, str]] = []

    for entity_id, _, klasse in _entitaeten(hass, bereiche):
        entry = entities.async_get(entity_id)
        state = hass.states.get(entity_id)
        attributes = state.attributes if state is not None else {}

        device = (
            devices.async_get(entry.device_id)
            if entry is not None and entry.device_id
            else None
        )

        geraet = _text(device.name_by_user or device.name) if device else ""
        # A child device has no model of its own and inherits its parent's room.
        quelle = (
            devices.async_get(device.parent_device_id)
            if isinstance(device, dr.ChildDeviceEntry)
            else device
        )
        modell = _text(quelle.model) if quelle else ""

        area_id = er.async_get_effective_area_id(hass, entry) if entry else None
        area = areas.async_get_area(area_id) if area_id else None
        raum = ""

        if area is not None and len(area.id) <= _MAX_TEXT:
            raum = area.id
            if raum not in raeume:
                floor = floors.async_get_floor(area.floor_id) if area.floor_id else None
                raeume[raum] = {
                    "id": raum,
                    "name": _text(area.name),
                    "etage": _text(floor.name) if floor else "",
                }

        name = _text(entry.name) if entry else ""
        if not name:
            name = _text(attributes.get(ATTR_FRIENDLY_NAME))

        if not name and entry is not None:
            original_name = _text(entry.original_name)
            if entry.has_entity_name and geraet:
                name = _text(f"{geraet} {original_name}".strip())
            else:
                name = original_name

        einheit = ""
        if entity_id.partition(".")[0] in ("sensor", "number"):
            einheit = _text(
                attributes.get(ATTR_UNIT_OF_MEASUREMENT)
                or (entry.unit_of_measurement if entry else None)
            )

        geraete.append(
            {
                "id": entity_id,
                "name": name or entity_id,
                "raum": raum,
                "klasse": klasse,
                "einheit": einheit,
                "geraet": geraet,
                "modell": modell,
            }
        )

    geraete.sort(key=lambda item: (item["name"].casefold(), item["id"]))
    geraete = geraete[:_MAX_GERAETE]

    used_areas = {item["raum"] for item in geraete if item["raum"]}

    return {
        "art": "das-haus-macht-mit-geraete",
        "v": 1,
        "ha": __version__,
        "erzeugt": dt_util.now().date().isoformat(),
        "raeume": sorted(
            (raeume[area_id] for area_id in used_areas),
            key=lambda item: (item["name"].casefold(), item["id"]),
        ),
        "geraete": geraete,
        "handys": _handys(hass) if "handys" in bereiche else [],
    }


@callback
def zaehlen(hass: HomeAssistant) -> dict[str, int]:
    """Count eligible entities and notification services by group."""
    counts = Counter(bereich for _, bereich, _ in _entitaeten(hass, BEREICHE))
    counts["handys"] = len(_handys(hass))
    return {bereich: counts[bereich] for bereich in BEREICHE}
