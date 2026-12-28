"""Connection point for packages which extend the house view.

Another integration may describe itself to the views and bring its own
pages. It is told when the house starts and before it stops.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)

from .const import DOMAIN

if TYPE_CHECKING:
    from .haus import Haus
    from .rechte import Rechte
    from .schnittstelle import Schnittstelle

SIGNAL = f"{DOMAIN}_bereit"

type Beschreiben = Callable[[Rechte], dict[str, Any]]


@dataclass(slots=True)
class Anschluss:
    """Access to the running house."""

    haus: Haus
    _schnittstelle: Schnittstelle
    _ende: list[Callable[[], Awaitable[None]]]

    @callback
    def beschreibung(self, name: str, funktion: Beschreiben | None) -> None:
        """Add or remove what the views know about a module."""

        if funktion is None:
            self._schnittstelle.module.pop(name, None)
        else:
            self._schnittstelle.module[name] = funktion

    @callback
    def seite(self, url: str) -> Callable[[], None]:
        """Offer a script file with further pages."""

        seiten = self._schnittstelle.seiten
        seiten.append(url)

        @callback
        def entfernen() -> None:
            if url in seiten:
                seiten.remove(url)

        return entfernen

    @callback
    def vor_ende(
        self, funktion: Callable[[], Awaitable[None]]
    ) -> Callable[[], None]:
        """Run a function before the house stops."""

        self._ende.append(funktion)

        @callback
        def entfernen() -> None:
            if funktion in self._ende:
                self._ende.remove(funktion)

        return entfernen

    @callback
    def auffrischen(self) -> None:
        """Send everything to the views again."""

        self.haus.auffrischen()


@callback
def anschluss(hass: HomeAssistant) -> Anschluss | None:
    """Return the running house, if there is one."""

    laufzeit = hass.data.get(DOMAIN, {}).get("laufzeit")

    if laufzeit is None:
        return None

    return Anschluss(laufzeit.haus, laufzeit.schnittstelle, laufzeit.vor_ende)


@callback
def bei_start(
    hass: HomeAssistant, funktion: Callable[[], None]
) -> Callable[[], None]:
    """Call a function whenever the house was started."""

    return async_dispatcher_connect(hass, SIGNAL, funktion)


@callback
def gestartet(hass: HomeAssistant) -> None:
    """Tell all packages that the house is ready."""

    async_dispatcher_send(hass, SIGNAL)
