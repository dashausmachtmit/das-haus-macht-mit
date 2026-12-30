"""The way a plan takes into Home Assistant, with the real editor API."""

import asyncio
import json
import random
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.haus_macht_mit.const import DOMAIN, HELFER

QUELLE = Path(__file__).parents[1] / "custom_components" / "haus_macht_mit"


def _plan(uhr="08:00:00", schalter="Urlaub"):
    return {
        "art": "das-haus-macht-mit-plan",
        "v": 1,
        "name": "Mein Haus",
        "projekte": [
            {
                "n": 4,
                "titel": "Heizung",
                "inst": [
                    {
                        "id": "ab12",
                        "name": "Wohnzimmer",
                        "felder": [],
                        "helfer": [
                            {
                                "typ": "Schalter",
                                "name": schalter,
                                "id": "input_boolean.urlaub",
                            }
                        ],
                        "skripte": [
                            {
                                "f": "heizung_aus",
                                "art": "Skript",
                                "name": "Heizung aus",
                                "t": (
                                    "alias: Heizung aus\n"
                                    "sequence:\n"
                                    "  - action: climate.turn_off\n"
                                    "  - delay: 1.0\n"
                                ),
                            },
                            {
                                "f": "heizung",
                                "art": "Automation",
                                "name": "Heizung an",
                                "t": (
                                    "alias: Heizung an\n"
                                    "triggers:\n"
                                    "  - trigger: time\n"
                                    f"    at: '{uhr}'\n"
                                    "conditions:\n"
                                    "  - condition: state\n"
                                    "    entity_id: input_boolean.urlaub\n"
                                    "    state: 'off'\n"
                                    "actions:\n"
                                    "  - action: script.heizung_aus\n"
                                ),
                            },
                        ],
                    }
                ],
            }
        ],
    }


class Panel:
    """Does what uebernehmen.js does, with the same calls."""

    def __init__(self, hass, ws, http):
        self.hass, self.ws, self.http = hass, ws, http

    async def __call__(self, typ, **daten):
        await self.ws.send_json_auto_id({"type": typ, **daten})
        antwort = await self.ws.receive_json()
        return antwort["result"] if antwort["success"] else antwort["error"]["code"]

    async def vorschau(self, entfernen=False):
        helfer = {art: await self(f"{art}/list") for art in HELFER.values()}
        return helfer, await self(
            f"{DOMAIN}/plan/vorschau", helfer=helfer, entfernen=entfernen
        )

    async def beginnen(self, entfernen=False):
        helfer, v = await self.vorschau(entfernen)
        antwort = await self(
            f"{DOMAIN}/plan/beginnen",
            helfer=helfer,
            entfernen=entfernen,
            summe=v["summe"],
        )
        return v["schritte"], antwort["lauf"]

    async def editor(self, s, daten=None):
        pfad = f"/api/config/{s['bereich']}/config/{s['id']}"
        antwort = await (
            self.http.post(pfad, json=daten) if daten else self.http.delete(pfad)
        )
        assert antwort.status == 200, await antwort.text()
        await self.hass.async_block_till_done()

    async def ausfuehren(self, s, lauf=None):
        art = s["bereich"]

        if art not in ("automation", "script"):
            kennung = {f"{art}_id": s["id"]}
            if s["aktion"] == "neu":
                return await self(f"{art}/create", **s["daten"])
            if s["aktion"] == "uebernehmen" and s["vorher_daten"] == s["daten"]:
                return {"id": s["id"], **s["daten"]}
            if s["aktion"] != "entfernen":
                return await self(f"{art}/update", **kennung, **s["daten"])
            await self(f"{art}/delete", **kennung)
            return None

        # JSON in the browser knows no difference between 1.0 and 1
        daten = json.loads(json.dumps(s["daten"]).replace("1.0", "1"))

        if art == "automation" and s["aktion"] in ("neu", "uebernehmen"):
            await self.editor(s, {**daten, "initial_state": False})
            if lauf:
                assert await self.frei(lauf, s, ausgeschaltet=True) == {"ok": True}

        await self.editor(s, daten)
        return None

    async def frei(self, lauf, s, **mehr):
        art = s["bereich"]
        datei = art in ("automation", "script")
        return await self(
            f"{DOMAIN}/plan/freigeben",
            lauf=lauf,
            nr=s["nr"],
            **mehr,
            **({} if datei else {"helfer": await self(f"{art}/list")}),
        )

    async def melden(self, lauf, s, helfer=None):
        return await self(
            f"{DOMAIN}/plan/melden",
            lauf=lauf,
            nr=s["nr"],
            **({"helfer": helfer} if helfer else {}),
        )

    async def alles(self, entfernen=False):
        schritte, lauf = await self.beginnen(entfernen)
        for s in schritte:
            assert await self.frei(lauf, s) == {"ok": True}, s["name"]
            helfer = await self.ausfuehren(s, lauf)
            antwort = await self.melden(lauf, s, helfer)
            if um := antwort.get("umbenennen"):
                await self(
                    "config/entity_registry/update",
                    entity_id=um["von"],
                    new_entity_id=um["nach"],
                )
                await self.hass.async_block_till_done()
                antwort = await self.melden(lauf, s, helfer)
            assert antwort == {"ok": True}, (s["name"], antwort)
        return await self(f"{DOMAIN}/plan/beenden", lauf=lauf)


@pytest.fixture
def ordner(hass, tmp_path):
    (tmp_path / "configuration.yaml").write_text(
        "automation: !include automations.yaml\nscript: !include scripts.yaml\n"
    )
    (tmp_path / "automations.yaml").write_text("- id: eigene\n  alias: Meine\n")
    (tmp_path / "scripts.yaml").write_text("")

    def lade(*_args, **_kw):
        return {
            "automation": yaml.safe_load((tmp_path / "automations.yaml").read_text()),
            "script": yaml.safe_load((tmp_path / "scripts.yaml").read_text()) or {},
        }

    async def konfiguration(_hass):
        return lade()

    with (
        patch.object(hass.config, "config_dir", str(tmp_path)),
        patch("homeassistant.config.async_hass_config_yaml", konfiguration),
        patch(
            "custom_components.haus_macht_mit.anlegen.fuelle",
            side_effect=lambda text, *_: text,
        ),
    ):
        yield tmp_path


@pytest.fixture
async def eintrag(hass, ordner, panel_mock):
    for teil in ("http", "config", "automation", "script", *HELFER.values()):
        assert await async_setup_component(hass, teil, {})
    eintrag = MockConfigEntry(
        domain=DOMAIN,
        title="Mein Haus",
        data={"plan": _plan(), "auswahl": ["4"], "werte": {}, "bestand": {}},
    )
    eintrag.add_to_hass(hass)
    assert await hass.config_entries.async_setup(eintrag.entry_id)
    await hass.async_block_till_done()
    return eintrag


@pytest.fixture
async def panel(hass, eintrag, hass_ws_client, hass_client):
    yield Panel(hass, await hass_ws_client(hass), await hass_client())
    an = hass.states.async_entity_ids("automation")
    if an:
        await hass.services.async_call(
            "automation", "turn_off", {"entity_id": an}, blocking=True
        )


def _neu_planen(hass, eintrag, **plan):
    hass.config_entries.async_update_entry(
        eintrag, data={**eintrag.data, "plan": _plan(**plan)}
    )


def _automationen(ordner):
    return yaml.safe_load((ordner / "automations.yaml").read_text())


async def test_vorschau_zeigt_alles_und_aendert_nichts(hass, ordner, panel):
    vorher = {x.name: x.read_bytes() for x in ordner.glob("*.yaml*")}
    _, v = await panel.vorschau()

    assert [(s["bereich"], s["aktion"]) for s in v["schritte"]] == [
        ("input_boolean", "neu"),
        ("script", "neu"),
        ("automation", "neu"),
    ]
    automation = v["schritte"][2]
    assert yaml.safe_load(automation["yaml"]) == automation["daten"]
    assert "input_boolean.urlaub" in automation["yaml"]
    assert automation["dienste"] == ["script.heizung_aus"]
    assert v["kommentare"] == []
    assert {x.name: x.read_bytes() for x in ordner.glob("*.yaml*")} == vorher
    assert hass.states.get("input_boolean.urlaub") is None


async def test_anlegen_aendern_entfernen(hass, ordner, eintrag, panel):
    assert await panel.alles() == {"fertig": True, "anzahl": 3}

    zustand = hass.states.get("automation.heizung_an")
    assert zustand.state == "off"
    meine, neu = _automationen(ordner)
    assert meine["alias"] == "Meine"
    assert "initial_state" not in neu
    assert hass.states.get("script.heizung_aus")
    assert set(eintrag.data["bestand"]) == {
        "helper:input_boolean.urlaub",
        "script:heizung_aus",
        f"automation:{neu['id']}",
    }
    assert eintrag.data["begonnen"] == {}
    assert not list(ordner.glob("*.bak"))

    _, v = await panel.vorschau()
    assert v["schritte"] == []
    assert len(v["bericht"]["vorhanden"]) == 3

    # An automation in use stays switched on, and the preview says so.
    await hass.services.async_call(
        "automation", "turn_on", {"entity_id": "automation.heizung_an"}, blocking=True
    )
    _neu_planen(hass, eintrag, uhr="09:30:00", schalter="Wir sind weg")
    _, v = await panel.vorschau()
    helfer, automation = v["schritte"]
    assert helfer["aktion"] == automation["aktion"] == "aendern"
    assert automation["an"] is True
    assert "08:00:00" in automation["vorher"]
    assert "09:30:00" in automation["yaml"]

    await panel.alles()
    assert hass.states.get("automation.heizung_an").state == "on"
    assert hass.states.get("input_boolean.urlaub").name == "Wir sind weg"
    assert _automationen(ordner)[1]["triggers"][0]["at"] == "09:30:00"

    _, v = await panel.vorschau(entfernen=True)
    assert [s["bereich"] for s in v["schritte"]] == [
        "automation",
        "script",
        "input_boolean",
    ]
    assert all(s["aktion"] == "entfernen" and s["vorher"] for s in v["schritte"])
    await panel.alles(entfernen=True)
    assert eintrag.data["bestand"] == {}
    assert [a["alias"] for a in _automationen(ordner)] == ["Meine"]
    for name in (
        "automation.heizung_an",
        "script.heizung_aus",
        "input_boolean.urlaub",
    ):
        assert hass.states.get(name) is None


async def test_eigene_aenderung_bleibt(hass, ordner, eintrag, panel):
    schritte, _ = await panel.beginnen()
    hass.data[DOMAIN].pop("lauf")
    await panel.alles()

    s = schritte[2]
    await panel.editor(s, {**s["daten"], "alias": "Von mir"})
    _neu_planen(hass, eintrag, uhr="10:00:00")
    _, v = await panel.vorschau()
    assert v["schritte"] == []
    assert v["bericht"]["geaendert"] == ["Heizung an"]

    # What it uses stays as well.
    _, v = await panel.vorschau(entfernen=True)
    assert v["schritte"] == []
    assert v["bericht"]["geaendert"] == ["Heizung an"]
    assert v["bericht"]["gebraucht"] == ["Heizung aus", "Urlaub"]


@pytest.mark.parametrize("fertig", [False, True])
async def test_abbruch_geht_beim_naechsten_mal_weiter(
    hass, ordner, eintrag, panel, fertig
):
    """The browser vanished after the first or second save of the automation."""
    _neu_planen(hass, eintrag, schalter="Wir sind weg")
    schritte, lauf = await panel.beginnen()

    for s in schritte:
        assert await panel.frei(lauf, s) == {"ok": True}
    for s in schritte[:2]:
        await panel.ausfuehren(s)
    s = schritte[2]
    await panel.editor(s, {**s["daten"], **({} if fertig else {"initial_state": False})})
    assert hass.states.get("automation.heizung_an").state == ("on" if fertig else "off")

    _, v = await panel.vorschau()
    assert eintrag.data["bestand"] == {}  # looking changes nothing
    assert [s["aktion"] for s in v["schritte"]] == ["uebernehmen"] * 3
    assert "initial_state" not in v["schritte"][2]["yaml"]

    hass.data[DOMAIN].pop("lauf")
    await panel.alles()
    assert hass.states.get("automation.heizung_an").state == "off"
    assert hass.states.get("input_boolean.urlaub")
    assert not hass.states.get("input_boolean.wir_sind_weg")
    assert len(await panel("input_boolean/list")) == 1
    assert eintrag.data["begonnen"] == {}
    await panel.alles(entfernen=True)
    assert eintrag.data["bestand"] == {}


async def test_abbruch_nach_dem_umbenennen(hass, eintrag, panel):
    _neu_planen(hass, eintrag, schalter="Wir sind weg")
    schritte, lauf = await panel.beginnen()
    await panel.frei(lauf, schritte[0])
    await panel.melden(lauf, schritte[0], await panel.ausfuehren(schritte[0]))
    await panel(
        "config/entity_registry/update",
        entity_id="input_boolean.wir_sind_weg",
        new_entity_id="input_boolean.urlaub",
    )
    await hass.async_block_till_done()

    _, v = await panel.vorschau()
    assert v["bericht"]["vorhanden"] == ["input_boolean.urlaub"]
    _, v = await panel.vorschau(entfernen=True)
    assert [s["entity_id"] for s in v["schritte"]] == ["input_boolean.urlaub"]


async def test_eigener_helfer_nach_abbruch(hass, eintrag, panel):
    """Confirmed, but not a single step started. Then the person makes one."""
    await panel.beginnen()
    await panel("input_boolean/create", name="Urlaub")
    _, v = await panel.vorschau()
    assert v["bericht"]["vorhanden"] == ["input_boolean.urlaub"]
    assert [s["bereich"] for s in v["schritte"]] == ["script", "automation"]
    assert eintrag.data["bestand"] == {}


async def test_zwischendurch_geaendert(hass, eintrag, panel):
    """Somebody else uses the editor while a run is going on."""
    await panel.alles()
    _neu_planen(hass, eintrag, uhr="09:30:00", schalter="Wir sind weg")
    schritte, lauf = await panel.beginnen()
    helfer, automation = schritte
    await panel.editor(automation, {**automation["daten"], "alias": "Von mir"})
    assert await panel.frei(lauf, automation) == "veraltet"
    await panel("input_boolean/update", input_boolean_id="urlaub", name="Von mir")
    assert await panel.frei(lauf, helfer) == "veraltet"
    assert hass.states.get("automation.heizung_an").name == "Von mir"


async def test_zwischen_den_beiden_speichervorgaengen(hass, panel):
    """A new automation may only lose initial_state: false while it is off."""
    schritte, lauf = await panel.beginnen()
    s = schritte[2]
    aus = {**s["daten"], "initial_state": False}
    assert await panel.frei(lauf, s, ausgeschaltet=True) == "nicht_aus"
    await panel.frei(lauf, s)
    await panel.editor(s, aus)
    assert await panel.frei(lauf, s, ausgeschaltet=True) == {"ok": True}
    await panel.editor(s, {**aus, "alias": "Von mir"})
    assert await panel.frei(lauf, s, ausgeschaltet=True) == "veraltet"
    await panel.editor(s, aus)
    await hass.services.async_call(
        "automation", "turn_on", {"entity_id": "automation.heizung_an"}, blocking=True
    )
    assert await panel.frei(lauf, s, ausgeschaltet=True) == "nicht_aus"


async def test_abbruch_beim_aendern(hass, ordner, eintrag, panel):
    """Saved, but never reported: it must not count as a change by the person."""
    await panel.alles()
    await hass.services.async_call(
        "automation", "turn_on", {"entity_id": "automation.heizung_an"}, blocking=True
    )
    _neu_planen(hass, eintrag, uhr="09:30:00", schalter="Wir sind weg")
    schritte, lauf = await panel.beginnen()
    for s in schritte:
        assert await panel.frei(lauf, s) == {"ok": True}
        await panel.ausfuehren(s)
    hass.data[DOMAIN].pop("lauf")

    _, v = await panel.vorschau(entfernen=True)
    assert len(v["schritte"]) == 3
    _, v = await panel.vorschau()
    assert v["bericht"]["geaendert"] == []
    assert [s["aktion"] for s in v["schritte"]] == ["aendern"] * 2
    await panel.alles()
    assert hass.states.get("automation.heizung_an").state == "on"
    assert eintrag.data["begonnen"] == {}
    assert (await panel.vorschau())[1]["schritte"] == []


async def test_abbruch_beim_entfernen(hass, ordner, eintrag, panel):
    await panel.alles()
    schritte, lauf = await panel.beginnen(entfernen=True)
    for s in schritte:
        assert await panel.frei(lauf, s) == {"ok": True}, s["name"]
        await panel.ausfuehren(s)
        hass.data[DOMAIN]["lauf"].fertig.add(s["nr"])
    hass.data[DOMAIN].pop("lauf")
    _, v = await panel.vorschau(entfernen=True)
    assert v["schritte"] == [] and v["bericht"]["geaendert"] == []
    _, v = await panel.vorschau()
    assert [s["aktion"] for s in v["schritte"]] == ["neu"] * 3
    await panel.alles()
    assert len(eintrag.data["bestand"]) == 3


async def test_beim_entfernen_ploetzlich_gebraucht(hass, panel):
    await panel.alles()
    schritte, lauf = await panel.beginnen(entfernen=True)
    antwort = await panel.http.post(
        "/api/config/automation/config/neu",
        json={
            "alias": "Neu",
            "triggers": [],
            "actions": [{"action": "script.heizung_aus"}],
        },
    )
    assert antwort.status == 200
    await hass.async_block_till_done()
    # Not even what the script itself could use may go now
    for s in schritte:
        assert await panel.frei(lauf, s) == "veraltet"


async def test_neuer_kommentar_haelt_an(ordner, panel):
    schritte, lauf = await panel.beginnen()
    pfad = ordner / "scripts.yaml"
    pfad.write_text("# erst jetzt\n" + pfad.read_text())
    assert await panel.frei(lauf, schritte[1]) == "veraltet"


async def test_noch_ein_kommentar_haelt_an(ordner, panel):
    pfad = ordner / "automations.yaml"
    pfad.write_text("# bekannt\n" + pfad.read_text())
    schritte, lauf = await panel.beginnen()
    vorher = pfad.read_text()
    pfad.write_text(vorher + "# noch einer\n")
    assert await panel.frei(lauf, schritte[2]) == "veraltet"
    pfad.write_text(vorher)
    assert await panel.frei(lauf, schritte[2]) == {"ok": True}
    # The save itself removes the comment, the second step still works
    await panel.ausfuehren(schritte[2], lauf)
    assert "#" not in pfad.read_text()


@pytest.mark.parametrize("symbol", [False, True])
async def test_helfer_nach_abbruch_selbst_geaendert(hass, eintrag, panel, symbol):
    await panel.alles()
    _neu_planen(hass, eintrag, schalter="Wir sind weg")
    [s], lauf = await panel.beginnen()
    await panel.frei(lauf, s)
    await panel.ausfuehren(s)
    if symbol:
        antwort = await panel(
            "input_boolean/update",
            input_boolean_id="urlaub",
            name="Wir sind weg",
            icon="mdi:beach",
        )
        assert antwort["icon"] == "mdi:beach"
    _, v = await panel.vorschau(entfernen=True)
    namen = [s["bereich"] for s in v["schritte"]]
    assert ("input_boolean" in namen) is not symbol
    assert bool(v["bericht"]["geaendert"]) is symbol


@pytest.mark.parametrize("gespeichert", [False, True])
@pytest.mark.parametrize("schon_da", [False, True])
async def test_zwei_abbrueche_mit_anderem_plan(
    hass, eintrag, panel, gespeichert, schon_da
):
    """Interrupted, plan changed, interrupted again: nothing may get stuck."""
    if schon_da:
        await panel.alles()

    for uhr, name, speichern in (
        ("09:30:00", "Eins", True),
        ("10:30:00", "Zwei", gespeichert),
    ):
        _neu_planen(hass, eintrag, uhr=uhr, schalter=name)
        schritte, lauf = await panel.beginnen()
        assert {"input_boolean", "automation"} <= {s["bereich"] for s in schritte}
        for s in schritte:
            assert await panel.frei(lauf, s) == {"ok": True}
            if speichern:
                await panel.ausfuehren(s)

    _neu_planen(hass, eintrag, uhr="11:30:00", schalter="Drei")
    _, v = await panel.vorschau()
    assert v["bericht"]["geaendert"] == []
    assert not any(s["aktion"] == "neu" for s in v["schritte"])
    await panel.alles()
    assert len(eintrag.data["bestand"]) == 3
    assert eintrag.data["begonnen"] == {}
    assert len(await panel("input_boolean/list")) == 1
    assert hass.states.get("input_boolean.urlaub").name == "Drei"
    assert hass.states.get("automation.heizung_an").state == "off"
    assert (await panel.vorschau())[1]["schritte"] == []
    await panel.alles(entfernen=True)
    assert eintrag.data["bestand"] == {}


def _stimmt_mit_plan(eintrag, helfer, ordner):
    inst = eintrag.data["plan"]["projekte"][0]["inst"][0]
    assert [h["name"] for h in helfer] == [inst["helfer"][0]["name"]]
    soll = [yaml.safe_load(s["t"]) for s in inst["skripte"]]
    skripte = yaml.safe_load((ordner / "scripts.yaml").read_text())
    assert skripte["heizung_aus"] == soll[0]
    automation = _automationen(ordner)[1]
    del automation["id"]
    assert automation == soll[1]


@pytest.mark.parametrize("start", range(40))
async def test_zufaellige_abbrueche(hass, ordner, eintrag, panel, start):
    """Whatever stops whenever: the person changed nothing, so nothing is stuck."""
    zufall = random.Random(start)
    verlauf = []

    for runde in range(8):
        entfernen = zufall.random() < 0.35
        if zufall.random() < 0.7:
            uhr = f"{zufall.randrange(24):02}:00:00"
            _neu_planen(hass, eintrag, uhr=uhr, schalter=zufall.choice("ABC"))
        _, v = await panel.vorschau(entfernen)
        assert v["bericht"]["geaendert"] == [], (start, runde, verlauf)
        if not v["schritte"]:
            if not entfernen:
                _stimmt_mit_plan(eintrag, await panel("input_boolean/list"), ordner)
            continue

        schritte, lauf = await panel.beginnen(entfernen)
        halt = zufall.randrange(len(schritte) + 1)
        wo = zufall.choice(["vor", "frei", "zwischen", "gespeichert"])
        verlauf.append((entfernen, halt, wo, [s["aktion"] for s in schritte]))

        for nr, s in enumerate(schritte):
            letzter = nr == halt
            if letzter and wo == "vor":
                break
            assert await panel.frei(lauf, s) == {"ok": True}, (start, verlauf)
            if letzter and wo == "frei":
                break
            if letzter and wo == "zwischen":
                if s["bereich"] == "automation" and s["aktion"] != "entfernen":
                    if s["aktion"] != "aendern":
                        await panel.editor(s, {**s["daten"], "initial_state": False})
                break
            helfer = await panel.ausfuehren(s, lauf)
            if letzter:
                break
            antwort = await panel.melden(lauf, s, helfer)
            if um := antwort.get("umbenennen"):
                await panel(
                    "config/entity_registry/update",
                    entity_id=um["von"],
                    new_entity_id=um["nach"],
                )
                await hass.async_block_till_done()
                if zufall.random() < 0.3:
                    break
                antwort = await panel.melden(lauf, s, helfer)
            assert antwort == {"ok": True}, (start, verlauf)

        for name in hass.states.async_entity_ids("automation"):
            assert hass.states.get(name).state != "on" or name.endswith("meine")

    for entfernen in (False, True):
        _, v = await panel.vorschau(entfernen)
        assert v["bericht"]["geaendert"] == [], (start, verlauf)
        if v["schritte"]:
            await panel.alles(entfernen)
        if not entfernen:
            assert (await panel.vorschau())[1]["schritte"] == [], (start, verlauf)
            assert len(await panel("input_boolean/list")) == 1, (start, verlauf)
            assert len(eintrag.data["bestand"]) == 3
            _stimmt_mit_plan(eintrag, await panel("input_boolean/list"), ordner)

    assert await panel("input_boolean/list") == [], (start, verlauf)
    assert [a["alias"] for a in _automationen(ordner)] == ["Meine"]


async def test_zurueck_zum_alten_plan(hass, eintrag, panel):
    """Change saved, removal allowed, both never reported, then the old plan."""
    await panel.alles()
    _neu_planen(hass, eintrag, schalter="Neu")
    [s], lauf = await panel.beginnen()
    await panel.frei(lauf, s)
    await panel.ausfuehren(s)
    schritte, lauf = await panel.beginnen(entfernen=True)
    for s in schritte:
        await panel.frei(lauf, s)
    _neu_planen(hass, eintrag)
    await panel.alles()
    assert [h["name"] for h in await panel("input_boolean/list")] == ["Urlaub"]


async def test_abbruch_und_anderes_projekt(hass, eintrag, panel):
    """What was left behind is found again, also after a run without it."""
    plan = _plan()
    zwei = json.loads(json.dumps(plan["projekte"][0]).replace("urlaub", "ferien"))
    zwei.update(n=5, titel="Zweites")
    zwei["inst"][0]["id"] = "cd34"
    zwei["inst"][0]["helfer"][0]["name"] = "Ferien"
    for s in zwei["inst"][0]["skripte"]:
        s["f"] += "_zwei"
        s["t"] = s["t"].replace("Heizung", "Zweite Heizung")
    plan["projekte"].append(zwei)

    def waehlen(*auswahl):
        hass.config_entries.async_update_entry(
            eintrag, data={**eintrag.data, "plan": plan, "auswahl": list(auswahl)}
        )

    waehlen("4")
    schritte, lauf = await panel.beginnen()
    for s in schritte:
        await panel.frei(lauf, s)
        await panel.ausfuehren(s, lauf)

    waehlen("5")
    await panel.alles()
    waehlen("4", "5")
    _, v = await panel.vorschau()
    assert v["bericht"]["geaendert"] == []
    assert [s["aktion"] for s in v["schritte"]] == ["uebernehmen"] * 3
    await panel.alles()
    assert len(eintrag.data["bestand"]) == 6
    await panel.alles(entfernen=True)
    assert eintrag.data["bestand"] == {}


async def test_beim_entfernen_umbenannt(hass, panel):
    await panel.alles()
    schritte, lauf = await panel.beginnen(entfernen=True)
    for s in schritte:
        bereich = s["bereich"]
        await panel(
            "config/entity_registry/update",
            entity_id=s["entity_id"],
            new_entity_id=f"{bereich}.von_mir",
        )
        await hass.async_block_till_done()
        assert await panel.frei(lauf, s) == "veraltet"


async def test_zwei_abbrueche_nach_dem_entfernen(hass, eintrag, panel):
    await panel.alles()
    schritte, lauf = await panel.beginnen(entfernen=True)
    await panel.frei(lauf, schritte[0])
    await panel.ausfuehren(schritte[0])  # never reported
    schritte, lauf = await panel.beginnen()
    [s] = schritte
    assert (s["bereich"], s["aktion"]) == ("automation", "neu")
    await panel.frei(lauf, s)  # never saved
    _, v = await panel.vorschau()
    assert [s["aktion"] for s in v["schritte"]] == ["neu"]
    await panel.alles()
    assert len(eintrag.data["bestand"]) == 3


@pytest.mark.parametrize(
    ("typ", "bereich", "ein"),
    [
        ("Schalter", "input_boolean", []),
        ("Dropdown-Menü", "input_select", ["A", "B"]),
        ("Zeitplan", "schedule", []),
        ("Zeitpunkt-Eingabe mit Datum und Uhrzeit", "input_datetime", []),
    ],
)
async def test_jeder_helfer_wird_wiedergefunden(hass, eintrag, panel, typ, bereich, ein):
    plan = _plan()
    plan["projekte"][0]["inst"][0].update(
        helfer=[{"typ": typ, "name": "Probe", "id": f"{bereich}.probe", "ein": ein}],
        skripte=[],
    )
    hass.config_entries.async_update_entry(eintrag, data={**eintrag.data, "plan": plan})
    [s], lauf = await panel.beginnen()
    await panel.frei(lauf, s)
    await panel.ausfuehren(s)
    _, v = await panel.vorschau()
    assert [s["aktion"] for s in v["schritte"]] == ["uebernehmen"]
    await panel.alles()
    assert (await panel.vorschau())[1]["schritte"] == []
    await panel.alles(entfernen=True)
    assert await panel(f"{bereich}/list") == []


async def test_zwei_gleiche_helfer_nach_abbruch(hass, eintrag, panel):
    _neu_planen(hass, eintrag, schalter="Wir sind weg")
    schritte, lauf = await panel.beginnen()
    await panel.frei(lauf, schritte[0])
    await panel("input_boolean/create", name="Wir sind weg")
    _, v = await panel.vorschau()
    assert v["schritte"][0]["aktion"] == "uebernehmen"
    assert v["schritte"][0]["von"] == "input_boolean.wir_sind_weg"
    await panel("input_boolean/create", name="Wir sind weg")
    _, v = await panel.vorschau()
    assert v["schritte"][0]["aktion"] == "neu"


async def test_inzwischen_belegt(hass, panel):
    schritte, lauf = await panel.beginnen()
    await panel("input_boolean/create", name="Urlaub")
    assert await panel.frei(lauf, schritte[0]) == "veraltet"
    await panel.editor(schritte[1], schritte[1]["daten"])
    assert await panel.frei(lauf, schritte[1]) == "veraltet"


async def test_lauf_endet(hass, eintrag, panel):
    schritte, lauf = await panel.beginnen()

    # Too long without a sign of life. A late report counts, but revives nothing.
    hass.data[DOMAIN]["lauf"].zuletzt -= 121
    assert await panel.frei(lauf, schritte[0]) == "veraltet"
    helfer = await panel.ausfuehren(schritte[0])
    assert await panel.melden(lauf, schritte[0], helfer) == {"ok": True}
    assert await panel.frei(lauf, schritte[1]) == "veraltet"
    hass.data[DOMAIN]["lauf"].zuletzt += 121
    assert await panel.frei(lauf, schritte[1]) == {"ok": True}

    # Another person
    hass.data[DOMAIN]["lauf"].benutzer = "andere"
    assert await panel.frei(lauf, schritte[1]) == "veraltet"
    hass.data[DOMAIN].pop("lauf")

    # Another plan
    schritte, lauf = await panel.beginnen()
    _neu_planen(hass, eintrag, uhr="12:00:00")
    assert await panel.frei(lauf, schritte[0]) == "veraltet"

    # Reloaded integration
    hass.data[DOMAIN].pop("lauf")
    _, lauf = await panel.beginnen()
    assert await hass.config_entries.async_reload(eintrag.entry_id)
    assert "lauf" not in hass.data[DOMAIN]


async def test_skript_in_anderer_datei_gebraucht(hass, eintrag, panel):
    await panel.alles()
    with patch(
        "custom_components.haus_macht_mit.anlegen.automations_with_entity",
        side_effect=lambda _, x: ["automation.paket"] if x.startswith("script") else [],
    ):
        _, v = await panel.vorschau(entfernen=True)
    assert v["bericht"]["gebraucht"] == ["Heizung aus"]
    assert len(v["schritte"]) == 2


async def test_doppelter_eintrag(hass, eintrag, panel):
    plan = _plan()
    skripte = plan["projekte"][0]["inst"][0]["skripte"]
    skripte.append({**skripte[1], "name": "Noch eine"})
    hass.config_entries.async_update_entry(eintrag, data={**eintrag.data, "plan": plan})
    assert (await panel.vorschau())[1] == "doppelt"


async def test_fremdes_wird_nicht_uebernommen(hass, ordner, eintrag, panel):
    """The same script, but written by the person and never confirmed here."""
    _, v = await panel.vorschau()
    await panel.editor(v["schritte"][1], v["schritte"][1]["daten"])
    _, v = await panel.vorschau()
    assert v["bericht"]["geaendert"] == ["Heizung aus"]
    assert eintrag.data["bestand"] == {}


async def test_nur_was_gezeigt_wurde(hass, eintrag, panel):
    helfer, v = await panel.vorschau()
    _neu_planen(hass, eintrag, uhr="11:00:00")
    ruf = {"helfer": helfer, "summe": v["summe"]}
    assert await panel(f"{DOMAIN}/plan/beginnen", **ruf) == "veraltet"
    assert "begonnen" not in eintrag.data


async def test_nur_ein_lauf(panel, hass):
    _, lauf = await panel.beginnen()
    helfer, v = await panel.vorschau()
    ruf = {"helfer": helfer, "summe": v["summe"]}
    hass.data[DOMAIN]["lauf"].benutzer, ich = "andere", hass.data[DOMAIN]["lauf"].benutzer
    assert await panel(f"{DOMAIN}/plan/beginnen", **ruf) == "laeuft"
    hass.data[DOMAIN]["lauf"].benutzer = ich
    antwort = await panel(f"{DOMAIN}/plan/beenden", lauf=lauf)
    assert antwort == {"fertig": False, "anzahl": 0}
    neu = (await panel(f"{DOMAIN}/plan/beginnen", **ruf))["lauf"]
    # The same person on another device takes over
    assert (await panel(f"{DOMAIN}/plan/beginnen", **ruf))["lauf"] != neu
    assert await panel.frei(neu, v["schritte"][0]) == "veraltet"
    assert await panel(f"{DOMAIN}/plan/beenden", lauf=lauf) == "veraltet"


async def test_meldung_wird_nachgeprueft(hass, eintrag, panel):
    schritte, lauf = await panel.beginnen()
    for s in schritte:
        assert await panel.melden(lauf, s) == "nicht_bestaetigt"
    assert await panel.melden(
        lauf, schritte[0], {"id": "urlaub", "name": "Urlaub"}
    ) == "nicht_bestaetigt"
    assert await panel.melden(lauf, {"nr": 9}) == "veraltet"

    # Saved, but switched on: this must never count as done.
    s = schritte[2]
    await panel.editor(s, s["daten"])
    assert hass.states.get("automation.heizung_an").state == "on"
    assert await panel.melden(lauf, s) == "nicht_aus"
    assert eintrag.data["bestand"] == {}
    await panel.editor(s)


async def test_andere_kennung_wird_umbenannt(hass, eintrag, panel):
    """Home Assistant builds the ID from the name, the plan may differ."""
    _neu_planen(hass, eintrag, schalter="Wir sind weg")
    await panel.alles()
    gemerkt = eintrag.data["bestand"]["helper:input_boolean.urlaub"]
    assert gemerkt["entity_id"] == "input_boolean.urlaub"
    assert gemerkt["id"] == "wir_sind_weg"


@pytest.mark.parametrize("name", ["vorschau", "beginnen", "freigeben", "melden", "beenden"])
async def test_nur_administratoren(hass, panel, hass_ws_client, hass_read_only_access_token, name):
    daten = {
        "vorschau": {"helfer": {}},
        "beginnen": {"helfer": {}, "summe": "x"},
        "freigeben": {"lauf": "x", "nr": 0},
        "melden": {"lauf": "x", "nr": 0},
        "beenden": {"lauf": "x"},
    }[name]
    kind = await hass_ws_client(hass, hass_read_only_access_token)
    await kind.send_json_auto_id({"type": f"{DOMAIN}/plan/{name}", **daten})
    assert (await kind.receive_json())["error"]["code"] == "unauthorized"


@pytest.mark.parametrize(
    ("datei", "text", "fehler"),
    [
        ("automations.yaml", "- id: a\n  alias: !secret x\n", "files"),
        ("scripts.yaml", "a: !include b.yaml\n", "files"),
        ("configuration.yaml", "automation: []\n", "automation_include"),
    ],
)
async def test_was_der_editor_verlieren_wuerde(ordner, panel, datei, text, fehler):
    (ordner / datei).write_text(text)
    assert (await panel.vorschau())[1] == fehler


@pytest.mark.parametrize(
    ("text", "ja"),
    [
        ("# von mir\n- id: a\n  alias: A\n", True),
        ("- id: a\n  alias: A # wichtig\n", True),
        ("- id: a\n  description: | # hier\n    Text\n", True),
        ("- id: a\n  alias: 'A # B'\n  description: |\n    # so gewollt\n", False),
        ("- id: a\n  alias: A#1\n", False),
    ],
)
async def test_kommentare_werden_genannt(ordner, panel, text, ja):
    vorher = (await panel.vorschau())[1]["summe"]
    (ordner / "automations.yaml").write_text(text)
    v = (await panel.vorschau())[1]
    assert v["kommentare"] == (["automations.yaml"] if ja else [])
    assert (v["summe"] != vorher) is ja


async def test_ohne_plan(hass, eintrag, panel):
    hass.config_entries.async_update_entry(eintrag, data={})
    assert (await panel.vorschau())[1] == {"plan": None}


async def test_kein_schreibzugriff_im_quelltext():
    """No writing and no borrowed administrator, whatever is added later."""
    text = await asyncio.to_thread(
        lambda: "\n".join(x.read_text() for x in QUELLE.rglob("*.py"))
    )
    for verboten in (
        "write_utf8_file",
        ".write_text",
        ".write_bytes",
        "ActiveConnection(",
        "WebSocketAdapter",
        'hass.data["websocket_api"]',
    ):
        assert verboten not in text
