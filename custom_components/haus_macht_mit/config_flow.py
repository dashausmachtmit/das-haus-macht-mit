"""Configuration and reconfiguration flows."""

import asyncio
import html
import re
from copy import deepcopy

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import persistent_notification
from homeassistant.components.file_upload import process_uploaded_file
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.translation import async_get_translations

from .anlegen import Fehler, ausfuehren, feld_id, instanzen
from .const import BASIS, DOMAIN, HTTP_TIMEOUT, MAX_BYTES, MAX_LISTE, NAME
from .geraete import BEREICHE, geraeteliste, zaehlen
from .krypto import (
    LISTE,
    PlanUnlesbar,
    ableiten,
    code_normalisieren,
    entschluesseln,
    verschluesseln,
)
from .plan import PlanUngueltig, geraet_pruefen, json_lesen, plan_oeffnen


def _datei_lesen(hass, kennung):
    with process_uploaded_file(hass, kennung) as pfad, pfad.open("rb") as datei:
        daten = datei.read(MAX_BYTES + 1)

    return plan_oeffnen(json_lesen(daten))


def _antwort_lesen(daten, material):
    antwort = json_lesen(daten)

    if (
        not isinstance(antwort, dict)
        or not {"daten", "version"} <= set(antwort)
        or type(antwort["version"]) is not int
        or antwort["version"] < 1
    ):
        raise PlanUngueltig()

    paket = antwort["daten"]

    if (
        not isinstance(paket, dict)
        or set(paket) != {"v", "iv", "ct"}
        or type(paket["v"]) is not int
        or paket["v"] != 1
        or not isinstance(paket["iv"], str)
        or not 1 <= len(paket["iv"]) <= 128
        or not isinstance(paket["ct"], str)
        or not 1 <= len(paket["ct"]) <= MAX_BYTES
    ):
        raise PlanUngueltig()

    # The website stores its own state next to the plan for Home Assistant.
    plan = plan_oeffnen(entschluesseln(paket, material).get("plan"))
    return plan, antwort["version"]


async def _anfrage(hass, weg, inhalt, meldungen):
    """Post JSON to the website and return the body of a successful answer."""
    sitzung = async_get_clientsession(hass)

    try:
        async with asyncio.timeout(HTTP_TIMEOUT):
            async with sitzung.post(
                f"{BASIS}/api/{weg}",
                json=inhalt,
                allow_redirects=False,
                headers={"Accept-Encoding": "identity"},
                auto_decompress=False,
            ) as antwort:
                meldung = {
                    401: "unknown_code",
                    429: "rate_limit",
                    **meldungen,
                }.get(antwort.status)

                if meldung:
                    raise Fehler(meldung)

                if antwort.status != 200:
                    raise Fehler("connect")

                if (
                    antwort.headers.get("Content-Encoding", "identity").lower()
                    != "identity"
                ):
                    raise Fehler("invalid_plan")

                if (antwort.content_length or 0) > MAX_BYTES:
                    raise Fehler("too_large")

                daten = bytearray()

                async for teil in antwort.content.iter_chunked(65536):
                    if len(daten) + len(teil) > MAX_BYTES:
                        raise Fehler("too_large")

                    daten.extend(teil)

                return bytes(daten)

    except (aiohttp.ClientError, TimeoutError) as err:
        raise Fehler("connect") from err


async def abholen(hass, kennung, material):
    daten = await _anfrage(hass, "abholen", {"zugang": kennung}, {404: "no_plan"})

    try:
        return await hass.async_add_executor_job(_antwort_lesen, daten, material)
    except PlanUnlesbar as err:
        raise Fehler("decrypt") from err
    except PlanUngueltig as err:
        raise Fehler("invalid_plan") from err


async def liste_senden(hass, kennung, material, liste):
    """Encrypt the device list locally and hand it to the website."""
    try:
        paket = await hass.async_add_executor_job(
            verschluesseln, liste, material, LISTE
        )
    except PlanUnlesbar as err:
        raise Fehler("list_too_large") from err

    if len(paket["ct"]) > MAX_LISTE:
        raise Fehler("list_too_large")

    await _anfrage(
        hass,
        "geraete",
        {"zugang": kennung, "daten": paket},
        {413: "list_too_large"},
    )


def _sicher(text):
    text = html.escape(str(text))
    text = re.sub(r"([\\`*_{}\[\]()#+!|>~])", r"\\\1", text)
    return " ".join(text.split())


def _beschriftung(index, feld):
    return f"{index}. {' '.join(feld['label'].split())}"


def _dienste(hass):
    return sorted(
        f"notify.{name}"
        for name in hass.services.async_services().get("notify", {})
        if name.startswith("mobile_app_")
    )


def _auswahlfeld(feld, dienste):
    mehrfach = feld["t"] == "liste"

    if feld.get("art") == "handy":
        return selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=dienste,
                multiple=True,
                custom_value=True,
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        )

    einstellungen = {"multiple": mehrfach}

    if feld.get("dom"):
        einstellungen["filter"] = [{"domain": feld["dom"]}]

    return selector.EntitySelector(selector.EntitySelectorConfig(**einstellungen))


async def _bericht_text(hass, bericht, sprache):
    texte = await async_get_translations(hass, sprache, "selector", {DOMAIN})

    prefix = f"component.{DOMAIN}.selector.report.options."
    teile = []

    for name, werte in vars(bericht).items():
        if not werte:
            continue

        titel = texte.get(prefix + name, name)
        liste = "\n".join(f"* {_sicher(wert)}" for wert in werte)
        teile.append(f"**{titel}**\n\n{liste}")

    return "\n\n".join(teile) or texte.get(prefix + "empty", "✓")


class HausFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle initial setup and reconfiguration."""

    VERSION = 1

    def __init__(self):
        self.daten = {}
        self.eintrag = None
        self.gruppen = []
        self.position = 0
        self.entfernen = False
        self.vorschau = ""

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        return self.async_show_menu(
            step_id="user",
            menu_options=["house", "code", "file", "inventory"],
        )

    async def async_step_house(self, user_input=None):
        """Set up the household view without a plan from the website."""
        return self.async_create_entry(title=NAME, data={})

    async def async_step_reconfigure(self, user_input=None):
        self.eintrag = self._get_reconfigure_entry()
        self.daten = deepcopy(dict(self.eintrag.data))
        self.entfernen = False

        return self.async_show_menu(
            step_id="reconfigure",
            menu_options=(
                ["refresh", "assign", "inventory", "remove"]
                if "plan" in self.daten
                else ["code", "file", "inventory"]
            ),
        )

    async def async_step_refresh(self, user_input=None):
        if not self.daten.get("kennung"):
            return await self.async_step_file()

        try:
            plan, version = await abholen(
                self.hass,
                self.daten["kennung"],
                bytes.fromhex(self.daten["material"]),
            )
        except Fehler as err:
            return self.async_abort(reason=str(err))

        self.daten.update(plan=plan, version=version)
        return await self.async_step_projects()

    async def async_step_assign(self, user_input=None):
        return await self.async_step_projects()

    async def async_step_remove(self, user_input=None):
        self.entfernen = True
        return await self._zusammenfassung()

    async def async_step_inventory(self, user_input=None):
        """Send names, IDs and rooms to the planner. Never states."""
        zahlen = zaehlen(self.hass)
        moeglich = [name for name in BEREICHE if zahlen[name]]
        fehler = {}

        if not moeglich:
            return self.async_abort(reason="no_devices")

        if user_input is not None:
            bereiche = user_input["areas"]

            try:
                if not bereiche or not set(bereiche) <= set(moeglich):
                    raise Fehler("select_areas")

                if self.daten.get("kennung"):
                    kennung = self.daten["kennung"]
                    material = bytes.fromhex(self.daten["material"])
                else:
                    kennung, material = await self.hass.async_add_executor_job(
                        ableiten, code_normalisieren(user_input["code"])
                    )

                liste = geraeteliste(self.hass, bereiche)
                await liste_senden(self.hass, kennung, material, liste)

            except ValueError:
                fehler["base"] = "invalid_code"
            except Fehler as err:
                fehler["base"] = str(err)
            else:
                return self.async_abort(
                    reason="inventory_sent",
                    description_placeholders={
                        "devices": str(len(liste["geraete"])),
                        "rooms": str(len(liste["raeume"])),
                    },
                )

        felder = {}

        if not self.daten.get("kennung"):
            felder[vol.Required("code")] = selector.TextSelector()

        felder[
            vol.Required(
                "areas",
                default=[
                    name for name in moeglich if name not in ("personen", "handys")
                ],
            )
        ] = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=moeglich,
                multiple=True,
                mode=selector.SelectSelectorMode.LIST,
                translation_key="areas",
            )
        )

        return self.async_show_form(
            step_id="inventory",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(felder), user_input
            ),
            errors=fehler,
        )

    async def async_step_code(self, user_input=None):
        fehler = {}

        if user_input is not None:
            try:
                code = code_normalisieren(user_input["code"])

                kennung, material = await self.hass.async_add_executor_job(
                    ableiten, code
                )

                plan, version = await abholen(self.hass, kennung, material)

                self.daten.update(
                    kennung=kennung,
                    material=material.hex(),
                    plan=plan,
                    version=version,
                )

                return await self.async_step_projects()

            except ValueError:
                fehler["base"] = "invalid_code"
            except Fehler as err:
                fehler["base"] = str(err)

        return self.async_show_form(
            step_id="code",
            data_schema=vol.Schema({vol.Required("code"): selector.TextSelector()}),
            errors=fehler,
        )

    async def async_step_file(self, user_input=None):
        fehler = {}

        if user_input is not None:
            try:
                plan = await self.hass.async_add_executor_job(
                    _datei_lesen, self.hass, user_input["file"]
                )

                self.daten.update(plan=plan)
                self.daten.pop("kennung", None)
                self.daten.pop("material", None)
                self.daten.pop("version", None)

                return await self.async_step_projects()

            except (ValueError, OSError, PlanUngueltig):
                fehler["base"] = "invalid_plan"

        return self.async_show_form(
            step_id="file",
            data_schema=vol.Schema(
                {
                    vol.Required("file"): selector.FileSelector(
                        selector.FileSelectorConfig(accept=".json")
                    )
                }
            ),
            errors=fehler,
        )

    async def async_step_projects(self, user_input=None):
        projekte = self.daten["plan"]["projekte"]

        optionen = [
            {
                "value": str(projekt["n"]),
                "label": projekt["titel"],
            }
            for projekt in projekte
        ]

        alle = [option["value"] for option in optionen]
        vorher = [wert for wert in self.daten.get("auswahl", alle) if wert in alle]

        fehler = {}

        if user_input is not None:
            auswahl = user_input.get("projects", [])

            if (
                auswahl
                and len(auswahl) == len(set(auswahl))
                and set(auswahl) <= set(alle)
            ):
                self.daten["auswahl"] = auswahl
                self.daten.setdefault("werte", {})
                self.daten.setdefault("bestand", {})
                self._gruppen_erstellen()
                return await self.async_step_devices()

            fehler["base"] = "select_projects"

        return self.async_show_form(
            step_id="projects",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "projects", default=vorher or alle
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=optionen,
                            multiple=True,
                            mode=selector.SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
            description_placeholders={"name": _sicher(self.daten["plan"]["name"])},
            errors=fehler,
        )

    def _gruppen_erstellen(self):
        self.gruppen = []
        self.position = 0
        gefragt = set()

        for projekt, instanz in instanzen(self.daten["plan"], self.daten["auswahl"]):
            felder = []

            for feld in instanz["felder"]:
                if feld["t"] not in ("id", "liste") or feld.get("helfer"):
                    continue

                kennung = feld_id(projekt["n"], instanz["id"], feld)

                if kennung in gefragt:
                    continue

                gefragt.add(kennung)
                felder.append((kennung, feld))

            if felder:
                self.gruppen.append((projekt, instanz, felder))

    def _vorbelegung(self, kennung, feld, dienste):
        wert = self.daten["werte"].get(kennung, feld["wert"])

        def vorhanden(eintrag):
            try:
                geraet_pruefen(feld, eintrag)
            except PlanUngueltig:
                return False

            if feld.get("art") == "handy":
                return eintrag in dienste

            return self.hass.states.get(eintrag) is not None

        if feld["t"] == "liste":
            if not isinstance(wert, list):
                return []
            return [eintrag for eintrag in wert if vorhanden(eintrag)]

        return wert if wert and vorhanden(wert) else ""

    async def async_step_devices(self, user_input=None):
        if self.position >= len(self.gruppen):
            return await self._zusammenfassung()

        projekt, instanz, felder = self.gruppen[self.position]
        dienste = _dienste(self.hass)
        schema = {}
        hinweise = []
        fehler = {}
        werte = {}

        for index, (kennung, feld) in enumerate(felder, 1):
            name = _beschriftung(index, feld)
            vorbelegung = self._vorbelegung(kennung, feld, dienste)

            marker = vol.Optional(name)

            if vorbelegung:
                marker = vol.Optional(
                    name,
                    description={"suggested_value": vorbelegung},
                )

            schema[marker] = _auswahlfeld(feld, dienste)

            if feld.get("hint"):
                hinweise.append(f"**{_sicher(name)}**  \n{_sicher(feld['hint'])}")

            if user_input is None:
                continue

            mehrfach = feld["t"] == "liste"
            wert = user_input.get(name, [] if mehrfach else "")

            if wert is None:
                wert = [] if mehrfach else ""

            try:
                if mehrfach:
                    if not isinstance(wert, list) or len(wert) > 100:
                        raise PlanUngueltig()

                    for eintrag in wert:
                        geraet_pruefen(feld, eintrag)

                    if len(wert) != len(set(wert)):
                        raise PlanUngueltig()

                elif wert:
                    geraet_pruefen(feld, wert)

                werte[kennung] = wert

            except PlanUngueltig:
                fehler[name] = "invalid_device"

        if user_input is not None and not fehler:
            self.daten["werte"].update(werte)
            self.position += 1
            return await self.async_step_devices()

        return self.async_show_form(
            step_id="devices",
            data_schema=vol.Schema(schema),
            description_placeholders={
                "project": _sicher(projekt["titel"]),
                "instance": _sicher(instanz["name"]),
                "hints": "\n\n".join(hinweise),
            },
            errors=fehler,
        )

    async def _zusammenfassung(self):
        try:
            _, bericht = await ausfuehren(
                self.hass,
                self.daten,
                vorschau=True,
                entfernen=self.entfernen,
            )

            self.vorschau = await _bericht_text(
                self.hass,
                bericht,
                self.context.get("language") or self.hass.config.language,
            )

        except Fehler as err:
            return self.async_abort(reason=str(err))

        return await self.async_step_summary()

    async def async_step_summary(self, user_input=None):
        fehler = {}

        if user_input is not None:
            if user_input.get("backup") is not True:
                fehler["base"] = "backup"
            else:
                try:
                    bestand, bericht = await ausfuehren(
                        self.hass,
                        self.daten,
                        entfernen=self.entfernen,
                    )
                    self.daten["bestand"] = bestand

                except Fehler as err:
                    fehler["base"] = str(err)

                else:
                    text = await _bericht_text(
                        self.hass,
                        bericht,
                        self.context.get("language") or self.hass.config.language,
                    )

                    persistent_notification.async_create(
                        self.hass,
                        text,
                        title=NAME,
                        notification_id=DOMAIN,
                    )

                    if self.eintrag is not None:
                        return self.async_update_reload_and_abort(
                            self.eintrag,
                            data=self.daten,
                            title=self.daten["plan"]["name"],
                            reason="reconfigure_successful",
                        )

                    return self.async_create_entry(
                        title=self.daten["plan"]["name"],
                        data=self.daten,
                    )

        return self.async_show_form(
            step_id="summary",
            data_schema=vol.Schema(
                {vol.Required("backup", default=False): selector.BooleanSelector()}
            ),
            description_placeholders={"summary": self.vorschau},
            errors=fehler,
            last_step=True,
        )
