"""Server-side authorization for household operations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.auth.models import User
from homeassistant.auth.permissions.const import (
    POLICY_CONTROL,
    POLICY_READ,
)


@dataclass(frozen=True, slots=True)
class Rechte:
    """Effective permissions for one authenticated user."""

    rolle: str
    raeume: frozenset[str]
    verwaltung: bool
    aktiv: bool
    user_id: str | None = None

    def darf_raum(self, raum_id: str) -> bool:
        if not self.aktiv:
            return False

        if self.rolle in {"kind", "tablet"}:
            return raum_id in self.raeume

        return self.rolle in {"verwaltung", "erwachsen"}

    def als_dict(self) -> dict[str, Any]:
        return {
            "rolle": self.rolle,
            "verwaltung": self.verwaltung,
            "raeume": sorted(self.raeume),
        }


def ermitteln(
    benutzer: User,
    daten: dict[str, Any],
    eingeschraenkt: bool = False,
) -> Rechte:
    """Resolve the role without granting HA administrator rights.

    With lost settings nobody knows which accounts belong to children, so
    only administrators get access until the settings are saved again.
    """

    if not benutzer.is_active or (
        eingeschraenkt and not benutzer.is_admin
    ):
        return Rechte(
            rolle="gesperrt",
            raeume=frozenset(),
            verwaltung=False,
            aktiv=False,
        )

    person = daten["personen"].get(benutzer.id)

    if person is None:
        rolle = "verwaltung" if benutzer.is_admin else "erwachsen"
        raeume = frozenset()
    else:
        rolle = person["rolle"]
        raeume = frozenset(person["raeume"])

    if rolle == "verwaltung" and not benutzer.is_admin:
        rolle = "erwachsen"

    return Rechte(
        rolle=rolle,
        raeume=raeume,
        verwaltung=rolle == "verwaltung" and benutzer.is_admin,
        aktiv=True,
        user_id=benutzer.id,
    )


def darf_lesen(
    benutzer: User,
    rechte: Rechte,
    raum_id: str,
    entity_id: str,
) -> bool:
    """Require both room access and HA read permission."""

    return (
        rechte.darf_raum(raum_id)
        and benutzer.permissions.check_entity(
            entity_id,
            POLICY_READ,
        )
    )


def darf_schalten(
    benutzer: User,
    rechte: Rechte,
    raum_id: str,
    entity_id: str,
) -> bool:
    """Require read and control permission for the same entity."""

    return (
        darf_lesen(benutzer, rechte, raum_id, entity_id)
        and benutzer.permissions.check_entity(
            entity_id,
            POLICY_CONTROL,
        )
    )


def darf_speichern(
    benutzer: User,
    daten: dict[str, Any],
) -> bool:
    return ermitteln(benutzer, daten).verwaltung
