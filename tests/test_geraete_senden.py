"""Send the device list to the planner."""

import json
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.haus_macht_mit.anlegen import Fehler
from custom_components.haus_macht_mit.config_flow import liste_senden
from custom_components.haus_macht_mit.const import BASIS, DOMAIN
from custom_components.haus_macht_mit.krypto import (
    LISTE,
    PlanUnlesbar,
    ableiten,
    entschluesseln,
)


@pytest.fixture(autouse=True)
def _laenge(monkeypatch):
    """The mocked response knows no content length."""
    monkeypatch.setattr(
        AiohttpClientMockResponse, "content_length", None, raising=False
    )


CODE = "HAUS-ABCD-EFGH-JKMN"
URL = f"{BASIS}/api/geraete"


async def _start(hass):
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert "inventory" in flow["menu_options"]
    return await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"next_step_id": "inventory"}
    )


def _geraete(hass):
    hass.states.async_set("light.flur", "GEHEIMER_ZUSTAND", {"friendly_name": "Flur"})
    hass.states.async_set("person.anna", "GEHEIMER_ORT", {"friendly_name": "Anna"})


async def test_senden_mit_code(hass, aioclient_mock):
    """The server only sees ciphertext, persons are not preselected."""
    _geraete(hass)
    aioclient_mock.post(URL, json={"ok": True})
    form = await _start(hass)
    assert form["type"] is FlowResultType.FORM
    felder = {str(k): k for k in form["data_schema"].schema}
    assert felder["areas"].default() == ["licht"]

    ende = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"code": CODE.lower(), "areas": ["licht"]}
    )
    assert ende["type"] is FlowResultType.ABORT
    assert ende["reason"] == "inventory_sent"
    assert ende["description_placeholders"]["devices"] == "1"

    gesendet = aioclient_mock.mock_calls[0][2]
    kennung, material = ableiten(CODE)
    assert gesendet["zugang"] == kennung
    assert set(gesendet) == {"zugang", "daten"}
    roh = json.dumps(gesendet)
    assert "flur" not in roh and "ABCD" not in roh
    liste = entschluesseln(gesendet["daten"], material, LISTE)
    with pytest.raises(PlanUnlesbar):
        entschluesseln(gesendet["daten"], material)
    assert [g["id"] for g in liste["geraete"]] == ["light.flur"]
    assert "GEHEIM" not in json.dumps(liste) and "Anna" not in json.dumps(liste)
    assert not hass.config_entries.async_entries(DOMAIN)


@pytest.mark.parametrize(
    ("status", "fehler"),
    [(401, "unknown_code"), (413, "list_too_large"), (429, "rate_limit"), (500, "connect")],
)
async def test_antworten(hass, aioclient_mock, status, fehler):
    _geraete(hass)
    aioclient_mock.post(URL, status=status, json={})
    form = await _start(hass)
    ende = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"code": CODE, "areas": ["licht"]}
    )
    assert ende["type"] is FlowResultType.FORM
    assert ende["errors"] == {"base": fehler}


async def test_eingaben(hass, aioclient_mock):
    _geraete(hass)
    form = await _start(hass)
    for eingabe, fehler in (
        ({"code": "falsch", "areas": ["licht"]}, "invalid_code"),
        ({"code": CODE, "areas": []}, "select_areas"),
    ):
        form = await hass.config_entries.flow.async_configure(form["flow_id"], eingabe)
        assert form["errors"] == {"base": fehler}
    assert not aioclient_mock.mock_calls


async def test_leeres_haus(hass):
    ende = await _start(hass)
    assert ende["type"] is FlowResultType.ABORT
    assert ende["reason"] == "no_devices"


async def test_eingerichtet_ohne_code(hass, aioclient_mock):
    """An existing entry already holds the key, nothing else changes."""
    _geraete(hass)
    kennung, material = ableiten(CODE)
    daten = {"kennung": kennung, "material": material.hex(), "plan": {"name": "x"}}
    eintrag = MockConfigEntry(domain=DOMAIN, data=daten)
    eintrag.add_to_hass(hass)
    aioclient_mock.post(URL, json={"ok": True})
    menue = await eintrag.start_reconfigure_flow(hass)
    form = await hass.config_entries.flow.async_configure(
        menue["flow_id"], {"next_step_id": "inventory"}
    )
    assert [str(k) for k in form["data_schema"].schema] == ["areas"]
    ende = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"areas": ["licht", "personen"]}
    )
    assert ende["reason"] == "inventory_sent"
    liste = entschluesseln(
        aioclient_mock.mock_calls[0][2]["daten"], material, LISTE
    )
    assert [g["id"] for g in liste["geraete"]] == ["person.anna", "light.flur"]
    assert dict(eintrag.data) == daten


async def test_zu_gross(hass):
    _, material = ableiten(CODE)
    with (
        patch(
            "custom_components.haus_macht_mit.config_flow._anfrage", AsyncMock()
        ) as anfrage,
        pytest.raises(Fehler, match="list_too_large"),
    ):
        await liste_senden(hass, "a" * 64, material, {"x": "y" * 800_000})
    anfrage.assert_not_called()


@pytest.mark.parametrize("sprache", ["de", "en"])
async def test_texte(hass, sprache):
    """Every step, area and reason has a text in both languages."""
    from pathlib import Path

    from custom_components.haus_macht_mit import geraete

    d = json.loads(
        (Path(geraete.__file__).parent / f"translations/{sprache}.json").read_text()
    )
    assert set(d["selector"]["areas"]["options"]) == set(geraete.BEREICHE)
    for schritt in ("user", "reconfigure"):
        assert "inventory" in d["config"]["step"][schritt]["menu_options"]
    assert {"inventory_sent", "no_devices"} <= set(d["config"]["abort"])
    assert {"select_areas", "list_too_large"} <= set(d["config"]["error"])
