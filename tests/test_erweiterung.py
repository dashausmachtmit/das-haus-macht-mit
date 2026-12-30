"""Tests for Das Haus macht mit."""

import json
from copy import deepcopy
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.haus_macht_mit.anlegen import (
    Fehler,
    Offen,
    _einbindung_pruefen,
    _fuellen,
    _vorlage,
    automation_id,
    feld_id,
)
from custom_components.haus_macht_mit.config_flow import abholen
from custom_components.haus_macht_mit.const import DOMAIN, MAX_BYTES
from custom_components.haus_macht_mit.plan import (
    PlanUngueltig,
    json_lesen,
    plan_pruefen,
)

FLOW = "custom_components.haus_macht_mit.config_flow"
ANLEGEN = "custom_components.haus_macht_mit.anlegen"

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.fixture
def plan():
    return {
        "art": "das-haus-macht-mit-plan",
        "v": 1,
        "name": "Mein Haus",
        "erzeugt": "2026-12-27",
        "projekte": [
            {
                "n": 4,
                "titel": "Heizung",
                "inst": [
                    {
                        "id": "ab12",
                        "name": "Wohnzimmer",
                        "felder": [
                            {
                                "k": "climate.wohnzimmer",
                                "o": ["climate.wohnzimmer"],
                                "t": "id",
                                "label": "Thermostat",
                                "hint": "Wähle dein Thermostat.",
                                "dom": ["climate"],
                                "gem": False,
                                "helfer": False,
                                "wert": "",
                            }
                        ],
                        "helfer": [],
                        "skripte": [
                            {
                                "f": "projekt_04_heizung_wohnzimmer",
                                "art": "Automation",
                                "name": "Heizung",
                                "t": (
                                    "alias: Heizung\n"
                                    "triggers:\n"
                                    "  - trigger: time\n"
                                    "    at: '08:00:00'\n"
                                    "actions:\n"
                                    "  - action: climate.turn_on\n"
                                    "    target:\n"
                                    "      entity_id: climate.wohnzimmer\n"
                                ),
                            }
                        ],
                    }
                ],
            }
        ],
    }


@pytest.fixture
def daten(plan):
    return {
        "plan": plan,
        "auswahl": ["4"],
        "werte": {"4:ab12:climate.wohnzimmer": "climate.wohnzimmer"},
        "bestand": {},
    }


@pytest.fixture
def dateien(tmp_path):
    (tmp_path / "configuration.yaml").write_text(
        "automation: !include automations.yaml\n"
        "script: !include scripts.yaml\n",
        encoding="utf-8",
    )
    (tmp_path / "automations.yaml").write_text("[]\n", encoding="utf-8")
    (tmp_path / "scripts.yaml").write_text("{}\n", encoding="utf-8")
    return tmp_path


def test_plan_gueltig(plan):
    assert plan_pruefen(plan) == plan


@pytest.mark.parametrize(
    ("name", "wert"),
    [
        ("v", 2),
        ("v", True),
        ("art", "anderer-plan"),
        ("name", "x" * 151),
        ("projekte", []),
        ("unbekannt", 123),
    ],
)
def test_plan_abgelehnt(plan, name, wert):
    plan[name] = wert

    with pytest.raises(PlanUngueltig):
        plan_pruefen(plan)


@pytest.mark.parametrize(
    "dateiname",
    [
        "../../configuration",
        "/tmp/datei",
        "script.yaml",
        "a\nb",
        "Test",
        "",
    ],
)
def test_dateiname_abgelehnt(plan, dateiname):
    plan["projekte"][0]["inst"][0]["skripte"][0]["f"] = dateiname

    with pytest.raises(PlanUngueltig):
        plan_pruefen(plan)


def test_falscher_bereich(plan):
    feld = plan["projekte"][0]["inst"][0]["felder"][0]
    feld["wert"] = "switch.wohnzimmer"

    with pytest.raises(PlanUngueltig):
        plan_pruefen(plan)


def test_doppelte_instanz(plan):
    projekt = plan["projekte"][0]
    projekt["inst"].append(deepcopy(projekt["inst"][0]))

    with pytest.raises(PlanUngueltig):
        plan_pruefen(plan)


def test_doppelte_json_namen():
    with pytest.raises(PlanUngueltig):
        json_lesen(b'{"v":1,"v":2}')


def test_groessenlimit():
    with pytest.raises(PlanUngueltig):
        json_lesen(b" " * (MAX_BYTES + 1))


@pytest.mark.parametrize(
    "text",
    [
        "alias: !include configuration.yaml",
        "alias: !secret test",
        "a: &a [1]\nb: *a",
        "alias: Eins\nalias: Zwei",
        "!!python/object/apply:os.system ['echo test']",
        "use_blueprint:\n  path: test.yaml",
        "- alias: Falsch",
    ],
)
def test_unsichere_vorlagen(text):
    with pytest.raises(Fehler):
        _vorlage(text)


def test_stabile_kennung():
    erste = automation_id(4, "ab12", "heizung")
    zweite = automation_id(4, "ab12", "heizung")

    assert erste == zweite
    assert erste.startswith("hmm_4_ab12_")
    assert erste != automation_id(4, "ab12", "licht")


def test_gemeinsames_feld():
    feld = {"gem": True, "k": "person.anna"}

    assert feld_id(4, "ab12", feld) == feld_id(5, "ef34", feld)


def test_fehlendes_pflichtfeld(plan):
    projekt = plan["projekte"][0]
    instanz = projekt["inst"][0]

    def nachschlagen(text, felder, hole_wert):
        hole_wert(felder[0])
        return text

    with (
        patch(f"{ANLEGEN}.fuelle", side_effect=nachschlagen),
        pytest.raises(Offen),
    ):
        _fuellen(projekt, instanz, instanz["skripte"][0], {}, {})


def test_optionale_leere_liste(plan):
    projekt = plan["projekte"][0]
    instanz = projekt["inst"][0]
    feld = instanz["felder"][0]
    feld.update(t="liste", min=0, wert=[])

    def nachschlagen(text, felder, hole_wert):
        assert felder[0]["bewusstLeer"] is True
        assert hole_wert(felder[0]) == []
        return text

    with patch(f"{ANLEGEN}.fuelle", side_effect=nachschlagen):
        wert = _fuellen(
            projekt, instanz, instanz["skripte"][0], {}, {}
        )

    assert wert["alias"] == "Heizung"


def test_anderer_helfername(plan):
    projekt = plan["projekte"][0]
    instanz = projekt["inst"][0]
    skript = instanz["skripte"][0]
    skript["t"] = "alias: Test\nentity_id: schedule.wohnzimmer"

    with patch(
        f"{ANLEGEN}.fuelle",
        side_effect=lambda text, *_: text,
    ):
        wert = _fuellen(
            projekt,
            instanz,
            skript,
            {},
            {"schedule.wohnzimmer": "schedule.wohnzimmer_2"},
        )

    assert wert["entity_id"] == "schedule.wohnzimmer_2"


def test_einbindung(dateien):
    _einbindung_pruefen(dateien, {"automation", "script"})


def test_fehlende_einbindung(dateien):
    (dateien / "configuration.yaml").write_text(
        "automation: []\n",
        encoding="utf-8",
    )

    with pytest.raises(Fehler, match="automation_include"):
        _einbindung_pruefen(dateien, {"automation"})


async def test_menue(hass):
    ergebnis = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )

    assert ergebnis["type"] is FlowResultType.MENU
    assert ergebnis["menu_options"] == ["house", "code", "file", "inventory"]


async def test_code_und_zuordnung(hass, plan):
    hass.states.async_set("climate.wohnzimmer", "heat")

    with (
        patch(f"{FLOW}.code_normalisieren", return_value="ABC123"),
        patch(f"{FLOW}.ableiten", return_value=("ab" * 32, b"x" * 32)),
        patch(
            f"{FLOW}.abholen",
            new=AsyncMock(return_value=(plan, 3)),
        ),
        patch(f"{FLOW}.persistent_notification.async_create") as meldung,
    ):
        ergebnis = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
        )

        async def weiter(eingabe):
            return await hass.config_entries.flow.async_configure(
                ergebnis["flow_id"], eingabe
            )

        ergebnis = await weiter({"next_step_id": "code"})
        assert ergebnis["step_id"] == "code"
        feld = ergebnis["data_schema"].schema["code"]
        assert feld.config["type"] == "password"

        ergebnis = await weiter({"code": "ABC123"})
        assert ergebnis["step_id"] == "projects"

        ergebnis = await weiter({"projects": ["4"]})
        assert ergebnis["step_id"] == "devices"

        ergebnis = await weiter({
            "1. Thermostat": "climate.wohnzimmer"
        })
        assert ergebnis["type"] is FlowResultType.CREATE_ENTRY

        daten = ergebnis["data"]

        assert daten["kennung"] == "ab" * 32
        assert daten["material"] == (b"x" * 32).hex()
        assert "ABC123" not in json.dumps(daten)
        assert daten["bestand"] == {}
        assert "/mein-haus/plan" in meldung.call_args.args[1]


async def test_datei_flow(hass, plan):
    with patch(f"{FLOW}._datei_lesen", return_value=plan):
        ergebnis = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
        )

        ergebnis = await hass.config_entries.flow.async_configure(
            ergebnis["flow_id"], {"next_step_id": "file"}
        )

        assert ergebnis["step_id"] == "file"

        ergebnis = await hass.config_entries.flow.async_configure(
            ergebnis["flow_id"], {"file": "0123456789abcdef" * 2}
        )

        assert ergebnis["step_id"] == "projects"


@pytest.mark.parametrize(
    ("status", "meldung"),
    [
        (401, "unknown_code"),
        (404, "no_plan"),
        (429, "rate_limit"),
        (302, "connect"),
        (500, "connect"),
    ],
)
async def test_http_fehler(hass, status, meldung):
    sitzung = MagicMock()
    antwort = MagicMock()
    antwort.status = status
    sitzung.post.return_value.__aenter__.return_value = antwort

    with (
        patch(f"{FLOW}.async_get_clientsession", return_value=sitzung),
        pytest.raises(Fehler, match=meldung),
    ):
        await abholen(hass, "abc", b"x" * 32)

    argumente = sitzung.post.call_args.kwargs
    assert argumente["json"] == {"zugang": "abc"}
    assert argumente["allow_redirects"] is False


async def test_http_groessenlimit(hass):
    sitzung = MagicMock()
    antwort = MagicMock()
    antwort.status = 200
    antwort.headers = {}
    antwort.content_length = None

    async def teile(_groesse):
        yield b"x" * MAX_BYTES
        yield b"x"

    antwort.content.iter_chunked = teile
    sitzung.post.return_value.__aenter__.return_value = antwort

    with (
        patch(f"{FLOW}.async_get_clientsession", return_value=sitzung),
        pytest.raises(Fehler, match="too_large"),
    ):
        await abholen(hass, "abc", b"x" * 32)


async def test_eintrag_loeschen_behaelt_dateien(hass, daten, dateien):
    eintrag = MockConfigEntry(
        domain=DOMAIN,
        title="Mein Haus",
        data=daten,
    )
    eintrag.add_to_hass(hass)

    pfad = dateien / "automations.yaml"
    vorher = await hass.async_add_executor_job(pfad.read_bytes)

    with patch.object(hass.config, "config_dir", str(dateien)):
        assert await hass.config_entries.async_setup(eintrag.entry_id)
        await hass.async_block_till_done()
        await hass.config_entries.async_remove(eintrag.entry_id)
        await hass.async_block_till_done()

    assert await hass.async_add_executor_job(pfad.read_bytes) == vorher


async def test_nur_haus_ansicht(hass):
    ergebnis = await hass.config_entries.flow.async_init(
        "haus_macht_mit", context={"source": "user"}
    )
    ergebnis = await hass.config_entries.flow.async_configure(
        ergebnis["flow_id"], {"next_step_id": "house"}
    )
    assert ergebnis["type"] == "create_entry"
    await hass.async_block_till_done()
    eintrag = ergebnis["result"]
    assert eintrag.state.value == "loaded"

    ergebnis = await hass.config_entries.flow.async_init(
        "haus_macht_mit",
        context={"source": "reconfigure", "entry_id": eintrag.entry_id},
    )
    assert ergebnis["menu_options"] == ["code", "file", "inventory"]
